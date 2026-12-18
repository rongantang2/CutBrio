"""The numbered contract routes onto the same API and transactions as named operations."""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import uuid
from . import store, sequence
from .media import output_file

CATALOG = json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf-8"))
READS = set("P05 A04 A05 A08 Q05 Q06 Q07 Q08 Q09 Q10 Q11 Q12 Q21 C06 C21 L14 K01 K02 K05 E10 U16 U17 U18 U19 U20 T10 T22".split())
SERVICE = set("P01 P02 P03 P04 P07 P08 P09 P10 A01 A03 A13 A14 A15 A16 A17 A19 T09 Y09 Y10".split())
SERVICE.update(k for k in CATALOG if k[0] in "WBO")
WRITES = set(CATALOG)-READS-SERVICE


def catalog(code=None):
    """List design IDs or provide one ID to get a runnable parameter example and operation class."""
    if not code or len(code)==1:
        return {k:v["name"] for k,v in CATALOG.items() if not code or k.startswith(code)}
    def fields(obj):
        types = {bool:"boolean",float:"number",int:"integer",str:"string",list:"array"}
        return {k:fields(v) if isinstance(v,dict) else types[type(v)] for k,v in obj.items()}
    return dict(CATALOG[code],code=code,batch=code in WRITES,example_types=fields(CATALOG[code]["params"]),
                units={"timeline":"frames","source":"seconds","gain":"dB","position":"px","angle":"deg"},
                mode="edit" if code in WRITES else "read" if code in READS else "service")


def mutate(code,s,p,alloc):
    if code not in WRITES:
        raise ValueError(f"{code} 不可作为批次编辑，请用 call")
    from . import layers,filters,sound
    group = code[0]
    if group in "PAQCDS":
        return sequence.edit(code,s,p,alloc)
    return {"L":layers.layers,"K":layers.keys,"H":layers.shape,"T":layers.titles,
            "E":filters.processor,"F":filters.processor,"Y":filters.processor,"N":filters.processor,
            "X":filters.motion,"U":sound.edit}[group](code,s,p,alloc)


def history(code,project,p,expected,request):
    if code in ("B01","B02","B04"):
        return store.edit(project,p["operations"],expected,request,code!="B02",p.get("label","批次"),
                          draft=uuid.uuid4().hex if code=="B04" else None)
    if code in ("B03","B06","B09"):
        with store.connection(project,code!="B03") as db:
            if code=="B03":
                row = db.execute("SELECT result FROM receipts WHERE request=?",(p["request"],)).fetchone()
                if not row:
                    raise KeyError(p["request"])
                return json.loads(row[0])
            if code=="B06":
                return {"deleted":db.execute("DELETE FROM drafts WHERE token=?",(p["token"],)).rowcount}
            rev = p.get("revision") or db.execute("SELECT current FROM head").fetchone()[0]
            store.snapshot(db,rev)
            db.execute("CREATE TABLE IF NOT EXISTS snapshots(name TEXT PRIMARY KEY, revision INTEGER)")
            db.execute("INSERT INTO snapshots VALUES(?,?)",(p["name"],rev))
            return dict(name=p["name"],revision=rev)
    if code=="B10":
        return store.history(project,p.get("limit",30))
    if code=="B12":
        return store.difference(store.read(project,p["before"])[1],store.read(project,p["after"])[1])
    if code=="B11" and "name" in p:
        with store.connection(project) as db:
            p = {"revision":db.execute("SELECT revision FROM snapshots WHERE name=?",(p["name"],)).fetchone()[0]}
    if code in ("B13","B14","B15"):
        from .jobs import manage
        return manage(project,code,p)
    op = {"B05":"B05","B07":"undo","B08":"redo","B11":"restore"}[code]
    return store.edit(project,[dict(p,op=op)],expected,request)


def call(code,project=None,params=None,expected=None,request=None,revision=None,draft=None):
    """Run a numbered action. Use cutbrio_catalog(code) for example params. Project uses absolute .cutbrio path.
    Reads and renders accept revision. For atomic writes use cutbrio_edit with op equal to the design ID."""
    from . import layers,filters,sound,delivery
    if code not in CATALOG:
        raise KeyError(code)
    p = deepcopy(params or {})
    if code=="P01":
        return catalog(p.get("group"))
    if code=="P02":
        return catalog(p["code"])
    if code in ("P10","A01","O08","O09"):
        return delivery.external(code,p)
    if not project:
        raise ValueError("需要 project")
    if code=="P03":
        return store.create(project,**p)
    if draft and code not in READS and not code.startswith("W"):
        raise ValueError("临时版本只可查询和预览")
    if code in WRITES:
        if revision is not None:
            raise ValueError("编辑请使用 expected")
        return store.edit(project,[dict(p,op=code)],expected,request)
    if code.startswith("B"):
        return history(code,project,p,expected,request)
    if draft:
        with store.connection(project) as db:
            rev,raw = db.execute("SELECT base,data FROM drafts WHERE token=?",(draft,)).fetchone()
            s = json.loads(raw)["state"]
    else:
        rev,s = store.read(project,revision)
    if code in ("P04","P07","P09"):
        # All writes commit immediately. Each API call closes its own database handle.
        return dict(revision=rev,project=str(Path(project).resolve()),saved=True,closed=code=="P09")
    if code=="P08":
        with output_file(p["output"],{".cutbrio"}) as tmp:
            with store.connection(project) as db:
                other = sqlite3.connect(tmp)
                try:
                    db.backup(other)
                finally:
                    other.close()
        return {"path":str(Path(p["output"]).resolve())}
    s = sequence.view(s,p.pop("sequence_id",None))
    if code in READS:
        handler = {"K":layers.keys,"T":layers.titles,"L":layers.layers,"E":filters.processor}.get(code[0])
        if handler:
            data = handler(code,s,p,None)
        elif code.startswith("U"):
            data = sound.measure(code,s,p)
        else:
            data = sequence.query(code,s,p)
        return dict(revision=rev,data=data)
    return delivery.perform(project,rev,s,code,p)
