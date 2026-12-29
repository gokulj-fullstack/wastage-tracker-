"""Generic CSV & local SQLite POS relay. Never confirms hardware."""
import argparse, csv, io, json, os, sqlite3, time, urllib.request, pathlib, uuid, sys, hashlib
from datetime import date

def send(base,device,token,data,sales=False):
    url=base.rstrip("/")+"/retail/agent/"+str(device)+"/"
    if sales:url+="sales/"
    req=urllib.request.Request(url,data=json.dumps(data).encode(),headers={"Content-Type":"application/json","Authorization":"Device "+token})
    with urllib.request.urlopen(req,timeout=25) as res: return json.load(res)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--api",required=True,help="https://server/api")
    p.add_argument("--device",required=True,type=int)
    p.add_argument("--folder",required=True,help="Existing local/USB folder")
    p.add_argument("--sales-folder",help="Optional folder containing completed sales-YYYY-MM-DD.csv files")
    p.add_argument("--sqlite-db",help="Optional local POS SQLite database path")
    p.add_argument("--sqlite-query",default="SELECT code, SUM(sold_quantity) AS sold_quantity, SUM(sales_revenue) AS sales_revenue FROM sales WHERE date = ? GROUP BY code",help="SQL query returning code, sold_quantity, sales_revenue for ? = YYYY-MM-DD")
    p.add_argument("--interval",type=int,default=30)
    p.add_argument("--once",action="store_true")
    p.add_argument("--allow-local-http",action="store_true")
    a=p.parse_args()
    if not a.api.startswith("https://") and not (a.allow_local_http and a.api.startswith(("http://127.0.0.1:","http://localhost:"))):
        p.error("Use HTTPS (local loopback HTTP only for development).")
    token=os.environ.get("WASTAGE_DEVICE_TOKEN")
    if not token: p.error("Set WASTAGE_DEVICE_TOKEN securely in the environment.")
    folder=pathlib.Path(a.folder).resolve()
    inbound=pathlib.Path(a.sales_folder).resolve() if a.sales_folder else None
    sqlite_path=pathlib.Path(a.sqlite_db).resolve() if a.sqlite_db else None
    sent={}
    while True:
        if sqlite_path and sqlite_path.is_file():
            try:
                today=date.today().isoformat()
                conn=sqlite3.connect(f"file:{sqlite_path}?mode=ro",uri=True)
                rows=conn.execute(a.sqlite_query,(today,)).fetchall()
                conn.close()
                if rows:
                    buf=io.StringIO()
                    w=csv.writer(buf)
                    w.writerow(["code","sold_quantity","sales_revenue"])
                    w.writerows(rows)
                    csv_text=buf.getvalue()
                    checksum=hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
                    if sent.get("sqlite:"+today)!=checksum:
                        result=send(a.api,a.device,token,{"date":today,"csv":csv_text},sales=True)
                        sent["sqlite:"+today]=checksum
                        print("SQLite",today,"received:",result["status"],flush=True)
            except Exception as e:
                print("SQLite POS sync failed:",type(e).__name__,file=sys.stderr,flush=True)
        if inbound:
            for f in sorted(inbound.glob("sales-????-??-??.csv")):
                try:
                    day=date.fromisoformat(f.stem[6:]).isoformat()
                    if f.is_symlink() or f.stat().st_size>500000:continue
                    blob=f.read_bytes(); checksum=hashlib.sha256(blob).hexdigest()
                    if sent.get(str(f))==checksum:continue
                    # Place completed files via rename, never stream a report still being written.
                    result=send(a.api,a.device,token,{"date":day,"csv":blob.decode("utf-8-sig")},sales=True)
                    sent[str(f)]=checksum
                    print(f.name,"received:",result["status"],"(owner review required if staged)",flush=True)
                except Exception as e:
                    print("Sales report upload failed:",f.name,type(e).__name__,file=sys.stderr,flush=True)
        try:
            job=send(a.api,a.device,token,{})
            if job.get("job"):
                jid=str(uuid.UUID(job["job"]))
                status="exported"; detail="CSV written; hardware acknowledgement unavailable."
                tmp=folder/f".{jid}.tmp"; dest=folder/f"catalogue-{jid}.csv"
                try:
                    if not folder.is_dir(): raise OSError("Destination folder missing")
                    with tmp.open("w",encoding="utf-8-sig",newline="") as f:
                        f.write(job["csv"]);f.flush();os.fsync(f.fileno())
                    os.replace(tmp,dest)
                except OSError:
                    status="failed"; detail="Could not write destination folder."
                send(a.api,a.device,token,{"job_id":jid,"digest":job["digest"],"status":status,"detail":detail})
                print(jid,status,flush=True)
            else: print("Heartbeat; no queued job.",flush=True)
        except Exception as e:
            print("Agent request failed:",type(e).__name__,file=sys.stderr,flush=True)
        if a.once: break
        time.sleep(max(5,a.interval))
if __name__=="__main__": main()
