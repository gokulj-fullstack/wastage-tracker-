"""Safe MySQL connectivity verification, database creation (utf8mb4), and pre-migration backup."""
from datetime import datetime
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


def _valid_ident(name: str) -> str:
    if not name or not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError(f"Unsafe MySQL database identifier: {name!r}")
    return name


def _python_sql_backup(conn, db_name: str, out_path: Path) -> None:
    """Pure-Python schema + row SQL dump fallback when mysqldump is not on PATH."""
    with conn.cursor() as cur, out_path.open("w", encoding="utf-8") as fh:
        fh.write(f"-- Pre-migration backup of `{db_name}` created {datetime.now().isoformat()}\n")
        fh.write("SET FOREIGN_KEY_CHECKS=0;\n\n")
        cur.execute("SHOW TABLES")
        tables = [row[0] for row in cur.fetchall()]
        for tbl in tables:
            cur.execute(f"SHOW CREATE TABLE `{tbl}`")
            create_stmt = cur.fetchone()[1]
            fh.write(f"DROP TABLE IF EXISTS `{tbl}`;\n{create_stmt};\n\n")
            cur.execute(f"SELECT * FROM `{tbl}`")
            rows = cur.fetchall()
            if rows:
                cols = [desc[0] for desc in cur.description]
                col_sql = ", ".join(f"`{c}`" for c in cols)
                for chunk_start in range(0, len(rows), 200):
                    chunk = rows[chunk_start : chunk_start + 200]
                    vals_sql = ",\n  ".join(
                        "(" + ", ".join(conn.escape(v) for v in row) + ")"
                        for row in chunk
                    )
                    fh.write(f"INSERT INTO `{tbl}` ({col_sql}) VALUES\n  {vals_sql};\n")
                fh.write("\n")
        fh.write("SET FOREIGN_KEY_CHECKS=1;\n")


def main() -> int:
    engine = os.getenv("DB_ENGINE", "").strip().lower()
    if engine != "mysql":
        print("[INFO] DB_ENGINE is not mysql; skipping MySQL setup check.")
        return 0

    try:
        import pymysql
    except ImportError:
        print("[ERROR] PyMySQL is not installed in the Python environment.")
        return 1

    host = os.getenv("DB_HOST", "localhost").strip() or "localhost"
    port = int(os.getenv("DB_PORT", "3306") or "3306")
    user = os.getenv("DB_USER", "root").strip() or "root"
    password = os.getenv("DB_PASSWORD", "")
    db_name = _valid_ident(os.getenv("DB_NAME", "veg").strip() or "veg")

    try:
        conn = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            charset="utf8mb4",
            connect_timeout=8,
        )
    except Exception as exc:
        print(f"[ERROR] Could not connect to MySQL at {host}:{port} as '{user}': {exc.__class__.__name__}")
        print("        Ensure the MySQL service is running and .local_env.bat credentials are valid.")
        return 1

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT VERSION()")
            version = cur.fetchone()[0]
            print(f"[OK] Connected to MySQL {version} at {host}:{port}.")

            cur.execute(
                "SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = %s",
                (db_name,),
            )
            exists = cur.fetchone() is not None
            if not exists:
                cur.execute(
                    f"CREATE DATABASE `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
                conn.commit()
                print(f"[INFO] Created MySQL database '{db_name}' (utf8mb4).")
                return 0

            cur.execute(f"USE `{db_name}`")
            cur.execute(
                "SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = %s",
                (db_name,),
            )
            table_count = int(cur.fetchone()[0] or 0)
            print(f"[OK] Existing MySQL database '{db_name}' found ({table_count} table(s)).")

        if table_count > 0:
            backup_dir = Path(__file__).resolve().parent / "backups"
            backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = backup_dir / f"{db_name}_pre_migrate_{stamp}.sql"

            mysqldump = shutil.which("mysqldump")
            if mysqldump:
                env = os.environ.copy()
                if password:
                    env["MYSQL_PWD"] = password
                cmd = [
                    mysqldump,
                    f"--host={host}",
                    f"--port={port}",
                    f"--user={user}",
                    "--single-transaction",
                    "--default-character-set=utf8mb4",
                    "--routines",
                    "--triggers",
                    db_name,
                ]
                with backup_file.open("wb") as out_fh:
                    res = subprocess.run(cmd, env=env, stdout=out_fh, stderr=subprocess.PIPE)
                if res.returncode != 0:
                    err = res.stderr.decode("utf-8", errors="replace").strip()
                    print(f"[WARN] mysqldump failed ({err}); falling back to Python SQL backup...")
                    _python_sql_backup(conn, db_name, backup_file)
            else:
                _python_sql_backup(conn, db_name, backup_file)

            if not backup_file.exists() or backup_file.stat().st_size == 0:
                print("[ERROR] Backup verification failed; aborting migrations to protect existing data.")
                return 1
            print(f"[OK] Verified backup saved: backups\\{backup_file.name}")
    finally:
        conn.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
