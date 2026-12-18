"""A project is one SQLite file. Every edit produces an immutable snapshot."""
import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .media import number, output_file
from .timeline import apply_batch, validate, summary


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def create(project, width=1920, height=1080, fps=30):
    for side in (width, height):
        number(side, 16, 8192, True)
        if side % 2:
            raise ValueError("画布宽高必须为偶数")
    number(fps, 1, 120, True)
    tracks = [{"id": key, "kind": kind, "locked": False, "muted": False, "gain": 0}
              for key, kind in (("V1", "video"), ("V2", "video"), ("A1", "audio"),
                                ("A2", "audio"), ("T1", "text"))]
    state = dict(width=width, height=height, fps=fps, background="000000",
                 tracks=tracks, assets={}, clips={}, markers={})
    with output_file(project, {".cutbrio"}) as tmp:
        db = sqlite3.connect(tmp)
        try:
            db.executescript("""
                PRAGMA user_version=1;
                CREATE TABLE revisions(id INTEGER PRIMARY KEY, content TEXT NOT NULL,
                    parent INTEGER, label TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE head(current INTEGER, redo TEXT, counter INTEGER);
                CREATE TABLE receipts(request TEXT PRIMARY KEY, digest TEXT, result TEXT);
                INSERT INTO head VALUES(1, '[]', 0);
            """)
            db.execute("INSERT INTO revisions(id,content,label) VALUES(1,?,?)",
                       (encode(state), "新建"))
            db.commit()
        finally:
            db.close()
    return dict(project=str(Path(project).resolve()), revision=1, **summary(state))


@contextmanager
def connection(path, write=False):
    file = Path(path).resolve(strict=True)
    if file.suffix.lower() not in {".cutbrio", ".aicut"}:
        raise ValueError("工程扩展名应为 .cutbrio")
    db = sqlite3.connect(file.as_uri() + ("?mode=rw" if write else "?mode=ro"),
                         timeout=15, uri=True)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA user_version").fetchone()[0] != 1:
            raise ValueError("工程格式或版本无效")
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db
        if write:
            db.commit()
    finally:
        db.close()


def revision_data(db, revision):
    row = db.execute("SELECT content FROM revisions WHERE id=?", (revision,)).fetchone()
    if not row:
        raise ValueError(f"版本不存在 {revision}")
    return row[0]


def snapshot(db, revision):
    return load_snapshot(db, revision_data(db, revision))


def load_snapshot(db, data):
    state = json.loads(data)
    if state.get("portable"):
        root = Path(db.execute("PRAGMA database_list").fetchone()[2]).parent
        for params in lut_paths(state):
            params["path"] = str(root/params["path"])
    manifest = None
    for key, asset in state["assets"].items():
        relative = Path(asset["path"])
        if not relative.is_absolute():
            # 0.7.0 stored digests only in the adjacent O10 manifest.
            if state.get("portable") and "package_sha256" not in asset and relative.parent == Path("media"):
                if manifest is None:
                    try:
                        manifest = json.loads((root/"manifest.json").read_text("utf-8-sig"))
                    except (ValueError, OSError):
                        manifest = {}
                entry = manifest.get(key) if isinstance(manifest, dict) else None
                if (isinstance(entry, dict) and isinstance(entry.get("path"), str)
                        and Path(entry["path"]) == relative and isinstance(entry.get("sha256"), str)):
                    asset["package_sha256"] = entry["sha256"]
            root = Path(db.execute("PRAGMA database_list").fetchone()[2]).parent
            asset["path"] = str((root/asset["path"]).resolve())
    return state


def lut_paths(state):
    for q in [state,*state.get("sequences",{}).values()]:
        for c in q["clips"].values():
            for fx in c.get("effects",[]):
                if fx["name"]=="Y07":
                    yield fx["params"]


def read(project, revision=None):
    with connection(project) as db:
        if revision is None:
            revision = db.execute("SELECT current FROM head").fetchone()[0]
        return revision, snapshot(db, revision)


def history(project, limit=30):
    with connection(project) as db:
        rows = db.execute("SELECT id,parent,label,created FROM revisions ORDER BY id DESC LIMIT ?",
                          (number(limit, 1, 1000, True),))
        return [dict(revision=r, parent=p, label=l, utc=d) for r, p, l, d in rows]


def difference(a, b):
    diff = {}
    for key in ("assets", "clips", "markers"):
        before, after = a[key], b[key]
        diff[key] = dict(added=sorted(after.keys() - before.keys()),
                         removed=sorted(before.keys() - after.keys()),
                         changed=sorted(k for k in before.keys() & after.keys()
                                        if before[k] != after[k]))
    diff["settings"] = sorted(key for key in a.keys() | b.keys()
                              if key not in diff and a.get(key) != b.get(key))
    return diff


def edit(project, operations, expected=None, request=None, dry_run=False, label="编辑",draft=None):
    if type(dry_run) is not bool or not isinstance(label, str):
        raise ValueError("dry_run 须为布尔值，label 须为字符串")
    if expected is not None:
        number(expected, 1, integer=True)
    if request is not None and (not isinstance(request, str) or not request.strip()):
        raise ValueError("request 须为非空字符串")
    if not isinstance(operations, list) or not operations:
        raise ValueError("operations 需要非空数组")
    with connection(project, write=True) as db:
        if request and not dry_run:
            digest = hashlib.sha256(encode([expected, operations, label]).encode()).hexdigest()
            found = db.execute("SELECT digest,result FROM receipts WHERE request=?",
                               (request,)).fetchone()
            if found:
                if found[0] != digest:
                    raise ValueError("请求编号已用于不同操作")
                return json.loads(found[1])
        current, redo, counter = db.execute("SELECT * FROM head").fetchone()
        if expected is not None and current != expected:
            raise ValueError(f"版本冲突，当前版本为 {current}")
        original = revision_data(db, current)
        before = load_snapshot(db, original)
        redo = json.loads(redo)
        parent = current
        action = operations[0].get("op") if isinstance(operations[0], dict) else None
        if action in ("undo", "redo", "restore"):
            if len(operations) != 1:
                raise ValueError("历史命令须单独调用")
            if operations[0].keys() != ({"op", "revision"} if action == "restore" else {"op"}):
                raise ValueError("历史命令参数无效")
            if action == "undo":
                parent = db.execute("SELECT parent FROM revisions WHERE id=?", (current,)).fetchone()[0]
                if parent is None:
                    raise ValueError("已到初始版本")
                redo.append(current)
                target = parent
            elif action == "redo":
                if not redo:
                    raise ValueError("没有可重做的版本")
                target = redo.pop()
            else:
                target = number(operations[0]["revision"], 1, integer=True)
                redo = []
            state = snapshot(db, target)
            if action == "undo":
                parent = db.execute("SELECT parent FROM revisions WHERE id=?", (target,)).fetchone()[0]
            results = [{"restored": target}]
            label = action
        else:
            redo = []
            if action == "B05":
                if len(operations)!=1:
                    raise ValueError("请单独采用临时版本")
                token = operations[0]["token"]
                base, data = db.execute("SELECT base,data FROM drafts WHERE token=?", (token,)).fetchone()
                if current != base:
                    raise ValueError("临时版本基线已变化")
                existing = json.loads(data)
                state = existing["state"]
                counter = existing["counter"]
                results = existing["results"]
                if not dry_run:
                    db.execute("DELETE FROM drafts WHERE token=?", (token,))

            def allocate(prefix):
                nonlocal counter
                while True:
                    counter += 1
                    key = f"{prefix}{counter}"
                    if not any(key in state[k] for k in ("assets", "clips", "markers")):
                        return key

            if action!="B05":
                state = load_snapshot(db, original)
                results = apply_batch(state, operations, allocate)
        validate(state)
        rev = current
        if not dry_run:
            if state.get("portable"):
                root = Path(project).resolve().parent
                for params in lut_paths(state):
                    if Path(params["path"]).is_relative_to(root):
                        params["path"] = str(Path(params["path"]).relative_to(root))
                for asset in state["assets"].values():
                    if Path(asset["path"]).is_relative_to(root):
                        asset["path"] = str(Path(asset["path"]).relative_to(root))
            rev = db.execute("INSERT INTO revisions(content,parent,label) VALUES(?,?,?)",
                             (encode(state), parent, label)).lastrowid
            db.execute("UPDATE head SET current=?,redo=?,counter=?", (rev, encode(redo), counter))
        result = dict(revision=rev, previous=current, dry_run=dry_run, results=results,
                      changes=difference(before, state), summary=summary(state))
        if draft:
            db.execute("CREATE TABLE IF NOT EXISTS drafts(token TEXT PRIMARY KEY, base INTEGER, data TEXT)")
            data = encode(dict(state=state,counter=counter,results=results))
            db.execute("INSERT INTO drafts VALUES (?,?,?)",(draft,current,data))
            result["token"] = draft
        changed = result["changes"]["clips"]
        keys = changed["changed"] + changed["added"] + changed["removed"]
        touched = [q["clips"][k] for q in (before, state) for k in keys if k in q["clips"]]
        if touched:
            result["range"] = [min(c["start"] for c in touched),
                               max(c["start"]+c["length"] for c in touched)]
        if request and not dry_run:
            db.execute("INSERT INTO receipts VALUES(?,?,?)", (request, digest, encode(result)))
        return result
