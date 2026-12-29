# Backup and Restore Guide

## Automatic Pre-Migration Backup
- `start.bat` executes `WastageTracker/backend/ensure_mysql_db.py` before running `manage.py migrate`.
- Verified snapshots are saved to `WastageTracker/backend/backups/veg_pre_migrate_<TIMESTAMP>.sql`.
- Recent verified snapshots include `backups\veg_pre_migrate_20261226_155148.sql` and `backups\veg_pre_migrate_20261226_160305.sql`.

## Manual Backup Command
```cmd
cd WastageTracker\backend
call .local_env.bat
.venv\Scripts\python.exe ensure_mysql_db.py
```

## Restoring a Snapshot Safely
1. Stop running Django/Expo servers (`stop.bat`).
2. Take a safety snapshot of current state first (`mysqldump` or `ensure_mysql_db.py`).
3. Restore the target `.sql` file into `veg` via MySQL client:
   ```cmd
   mysql -h localhost -P 3306 -u root -p veg < WastageTracker\backend\backups\<backup_file>.sql
   ```
4. Verify schema consistency:
   ```cmd
   cd WastageTracker\backend
   call .local_env.bat
   .venv\Scripts\python.exe manage.py showmigrations
   .venv\Scripts\python.exe manage.py check
   ```
