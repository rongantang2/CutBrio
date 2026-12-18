"""A queue has one isolated worker process. Only explicit rendering requests may be queued."""
import json
from pathlib import Path
import subprocess
import sys
import uuid
from . import store

OUTPUTS = {"O02","O03","O04","O05","O06"}


def manage(project,code,p):
    if code=="O07":
        ids = []
        with store.connection(project,True) as db:
            db.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,status TEXT,payload TEXT,result TEXT)")
            for job in p["jobs"]:
                if job["code"] not in OUTPUTS:
                    raise ValueError("只允许输出请求")
                jid = uuid.uuid4().hex
                db.execute("INSERT INTO jobs VALUES(?,?,?,NULL)",(jid,"queued",store.encode(job)))
                ids.append(jid)
    else:
        jid = p["job"]
        with store.connection(project,code!="B13") as db:
            status,payload,result = db.execute("SELECT status,payload,result FROM jobs WHERE id=?",(jid,)).fetchone()
            if code=="B13":
                return dict(job=jid,status=status,result=json.loads(result) if result else None)
            if code=="B14":
                db.execute("UPDATE jobs SET status='cancelled' WHERE id=? AND status IN ('queued','running')",(jid,))
                return {"job":jid,"cancelled":status in ("queued","running")}
            if status not in ("failed","cancelled"):
                raise ValueError("只能重试失败或已取消任务")
        params = json.loads(payload)
        if "output" in p:
            params["params"]["output"] = p["output"]
        return manage(project,"O07",{"jobs":[params]})
    subprocess.Popen([sys.executable,"-I","-B",str(Path(__file__).parents[1]/"scripts"/"worker.py"),
                      str(Path(project).resolve()),*ids],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    return dict(jobs=ids)


def worker(project,ids):
    from .numbered import call
    from . import media
    for jid in ids:
        with store.connection(project,True) as db:
            if not db.execute("UPDATE jobs SET status='running' WHERE id=? AND status='queued'",(jid,)).rowcount:
                continue
            job = json.loads(db.execute("SELECT payload FROM jobs WHERE id=?",(jid,)).fetchone()[0])
        def cancelled():
            with store.connection(project) as db:
                return db.execute("SELECT status FROM jobs WHERE id=?",(jid,)).fetchone()[0]=="cancelled"
        media.cancelled = cancelled
        try:
            if job["code"] not in OUTPUTS:
                raise ValueError("invalid worker command")
            data = call(job["code"],project,job["params"],revision=job.get("revision"))
            status = "done"
        except Exception as exc:
            data,status = {"error":str(exc)},"failed"
        with store.connection(project,True) as db:
            db.execute("UPDATE jobs SET result=?,status=? WHERE id=? AND status='running'",(store.encode(data),status,jid))
