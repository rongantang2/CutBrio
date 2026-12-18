"""Sequences share a media pool. A switch swaps only timeline-local fields."""
from copy import deepcopy
from pathlib import Path
from . import timeline as t
from .media import number, probe

LOCAL = "width height fps background clips tracks markers work objects groups buses cameras lights".split()


def check_graph(s):
    """Reject broken references and feedback before committing an edit."""
    pool = {**s.get("sequences",{}),s.get("active","Q1"):s}
    def acyclic(edges):
        done = set()
        def visit(k,path):
            if k in path:
                raise ValueError(f"循环引用 {k}")
            if k in done:
                return
            for dependency in edges[k]:
                visit(dependency,path | {k})
            done.add(k)
        for k in edges:
            visit(k,set())
    acyclic({k:[c["sequence"] for c in q["clips"].values() if c.get("layer")=="nested"] for k,q in pool.items()})
    refs = {k:[] for k in s["clips"]}
    for k,c in s["clips"].items():
        if c.get("parent"):
            refs[k].append(c["parent"])
        if c.get("matte"):
            refs[k].append(c["matte"]["source"])
        for curve in c.get("parameter_curves",{}).values():
            if curve.get("path") and curve["path"] not in s.get("objects",{}):
                raise ValueError("参数曲线引用了不存在的路径")
        for item in c.get("vfx",[]):
            if item["source"]:
                from .presets import reference
                reference(s,c,item)
                refs[k].append(item["source"])
        for item in c.get("effects",[]):
            if item.get("name")=="F16":
                refs[k].append(item["params"]["source"])
        for path in c.get("shapes",[]):
            obj = s["objects"][path]
            if obj["kind"]=="H21":
                refs[k].append(obj["source"])
            if any(i not in s["objects"] for i in obj.get("paths",[])):
                raise ValueError("找不到路径")
            if obj["kind"]=="H12" and obj["path"] not in s["objects"]:
                raise ValueError("找不到蒙版路径")
    acyclic(refs)
    buses = s.get("buses",{})
    acyclic({k:[n for n in [b.get("route","master"),*[v["bus"] for v in b.get("sends",{}).values()]]
                if n!="master"] for k,b in buses.items()})


def snapshot(s):
    return {k: deepcopy(s[k]) for k in LOCAL if k in s}


def view(s, key):
    if not key or key == s.get("active", "Q1"):
        return s
    return {**{k: v for k, v in s.items() if k not in LOCAL}, **s["sequences"][key], "active": key}


def activate(s, key):
    old = s.get("active", "Q1")
    if key == old:
        return key
    pool = s.setdefault("sequences", {})
    other = pool.pop(key)
    pool[old] = snapshot(s)
    for k in LOCAL:
        s.pop(k, None)
    s.update(other, active=key)
    return key


def assign(s, bucket, key, data):
    group = s.setdefault(bucket, {})
    if not t.ID.fullmatch(key) or key in group:
        raise ValueError(f"编号无效或已存在 {key}")
    group[key] = deepcopy(data)
    return key


def position(c, edge):
    return {"start": c["start"], "end": t.end(c), "middle": c["start"]+c["length"]//2}[edge]


def resolve_bindings(s):
    done = set()

    def align(k, path):
        if k in path:
            raise ValueError("绑定循环")
        c = s["clips"][k]
        if k in done or "bind" not in c:
            return
        b = c["bind"]
        align(b["target"], path | {k})
        dest = position(s["clips"][b["target"]], b.get("to", "end")) + b.get("offset", 0)
        delta = dest-position(c, b.get("edge", "start"))
        if delta:
            t.get(s, k)["start"] += delta
        done.add(k)

    for k in s["clips"]:
        align(k, set())


def source_at(s, c, frame):
    f = frame - c["start"]
    if "mapping" in c:
        pts = c["mapping"]
        f += c["phase"] - c.get("map_phase", 0)
        for (a, x), (b, y) in zip(pts, pts[1:]):
            if f <= b:
                return x + max(0, f-a)*(y-x)/(b-a)
        return pts[-1][1]
    return c["offset"] + (c["length"]-1-f if c["reverse"] else f)*c["speed"]/s["fps"]


def intervals(s, track, overlap=False):
    cursor = 0
    out = []
    for c in t.members(s, track):
        start, end = c["start"], t.end(c)
        if start > cursor and not overlap:
            out.append([cursor, start])
        if start < cursor and overlap:
            out.append([start, min(cursor, end)])
        cursor = max(cursor, end)
    if cursor < t.duration(s) and not overlap:
        out.append([cursor, t.duration(s)])
    return out


def query(code, s, p):
    clips, assets = s["clips"], s["assets"]
    at, track = p.get("at", 0), p.get("track", "V1")
    if code == "P05":
        return {k: v for k, v in s.items() if k not in ("assets","clips","objects","sequences")}
    if code == "A04":
        used = {c.get("asset") for c in clips.values()}
        return {k: a for k, a in assets.items() if p.get("kind", a["kind"]) == a["kind"]
                and p.get("used", k in used) == (k in used)}
    if code == "A05":
        return assets[p["asset"]]
    if code == "A08":
        from .lettering import references
        return {q: [k for k, c in v["clips"].items() if c.get("asset") == p["asset"] or p["asset"] in references(c)]
                for q, v in {s.get("active","Q1"):s, **s.get("sequences", {})}.items()}
    if code in ("Q05", "Q06", "Q12"):
        start = at if code == "Q06" else p.get("start", 0)
        stop = start+1 if code == "Q06" else p.get("stop", t.duration(s))
        found = {k:c for k,c in clips.items() if c["track"] in p.get("tracks",[c["track"]])
                 and c["start"] < stop and t.end(c) > start
                 and (not p.get("after") or c["start"] >= start)}
        if code == "Q12":
            return list(found)
        if code == "Q06":
            return found
        return {**t.summary(s), "clips":found, "markers":s["markers"], "work":s.get("work"),
                "active":s.get("active","Q1"), "other":list(s.get("sequences",{}))}
    if code == "Q07":
        pool = {**assets, **s["markers"], **s.get("objects",{}), **clips}
        return {k:pool[k] for k in p["ids"]}
    if code == "Q08":
        items = t.members(s, track)
        return [{"left":a["id"], "right":b["id"], "at":b["start"]}
                for a,b in zip(items,items[1:]) if t.end(a) == b["start"]
                and ("at" not in p or b["start"] == at)]
    if code == "Q09":
        return intervals(s, track, p.get("overlap",False))
    if code == "Q10":
        c = clips[p["id"]]
        if not c["start"] <= at < t.end(c):
            raise ValueError("点不在片段内")
        return dict(asset=c["asset"], seconds=source_at(s,c,at))
    if code == "Q11":
        result = []
        for k,c in clips.items():
            if c.get("asset") == p["asset"]:
                for n in range(c["start"], t.end(c)):
                    if abs(source_at(s,c,n)-p["seconds"]) < .5*c["speed"]/s["fps"]:
                        result.append(dict(id=k,at=n))
        return result
    if code == "Q21":
        points = [s["markers"][v]["at"] if isinstance(v,str) else v for v in p["points"]]
        return min((v for v in points if abs(v-at)<=p["distance"]), key=lambda v:abs(v-at), default=at)
    if code == "C06":
        fields = ["source", "until", "start", "stop"]
        missing, = [k for k in fields if k not in p]
        weights = [-s["fps"], s["fps"], 1, -1]
        values = {k:p[k] for k in fields if k in p}
        values[missing] = -sum(values.get(k,0)*w for k,w in zip(fields, weights))/weights[fields.index(missing)]
        if missing in ("start","stop"):
            values[missing] = round(values[missing])
        if min(values.values())<0 or values["stop"]<=values["start"]:
            raise ValueError("无效区间")
        return values
    if code == "C21":
        return {"frames":round((p["b"]-p["a"])*s["fps"]), "seconds":p["b"]-p["a"]}
    raise KeyError(code)


def edit(code, s, p, alloc):
    key, asset = p.get("id"), p.get("asset")
    clips, assets = s["clips"], s["assets"]
    track, fps = p.get("track","V1"), s["fps"]
    def do(action, **args):
        return t.ACTIONS[action](s,alloc,**args)

    if code == "P06":
        if "sample_rate" in p:
            s["sample_rate"] = number(p.pop("sample_rate"),8000,192000,True)
        return do("canvas", **p)
    if code in ("P11","P12") and p.get("kind")=="fx":
        from .presets import fx_save,fx_load
        if code=="P11":return fx_save(s,alloc,key,p["name"])
        return [fx_load(s,alloc,k,p["name"],p.get("bindings")) for k in p["ids"]]
    if code == "P11":
        c = clips[key]
        return assign(s,"presets",p["name"],{k:c["props"][k] for k in p["fields"]})
    if code == "P12":
        return [do("set",id=k,values=s["presets"][p["name"]]) for k in p["ids"]]
    if code == "A02" and "paths" in p:
        return [do("import",path=path) for path in p["paths"]]
    if code == "A06":
        a = assets[asset]
        from fractions import Fraction
        native = float(Fraction(a["frame_rate"]))
        a["rate"] = number(p["fps"],1,240)/native
        a["original_seconds"] = a.get("original_seconds",a["seconds"])
        a["seconds"] = a["original_seconds"]/a["rate"]
        return a
    if code == "A07":
        assets[asset].setdefault("tags",{})[p["key"]] = p["value"]
        return assets[asset]["tags"]
    if code in ("A11","A12"):
        if code == "A12":
            asset = s["ranges"][key]["asset"]
        a = number(p["source"],0)
        b = number(p["until"],a+1e-9,assets[asset]["seconds"])
        data = dict(asset=asset, source=a, until=b)
        if code == "A11":
            return assign(s,"ranges",key or alloc("R"),data)
        s["ranges"][key] = data
        return data
    if code == "A18":
        proxy = probe(p["path"])
        if abs(proxy["seconds"]-assets[asset]["seconds"]) > 1/fps or proxy["video"] is None:
            raise ValueError("代理不匹配")
        assets[asset]["proxy"] = proxy
        return proxy
    if code == "A20":
        return assign(s,"bins",key or alloc("BIN"),p["name"])
    if code == "A21":
        if p["bin"] not in s["bins"]:
            raise KeyError(p["bin"])
        for k in p["assets"]:
            assets[k]["bin"] = p["bin"]
        return p["assets"]
    if code in ("Q01","Q02"):
        name = key or alloc("SEQ")
        if name == s.get("active","Q1"):
            raise ValueError("重复的序列号")
        q = snapshot(view(s,p.get("from")))
        if code == "Q01":
            q = {k:q[k] for k in ("width","height","fps","background","tracks")}
            q.update(clips={},markers={})
            for tr in q["tracks"]:
                tr.update(locked=False,muted=False)
        q["assets"] = assets
        t.canvas(q,alloc,p.get("width"),p.get("height"))
        del q["assets"]
        q["fps"] = number(p.get("fps",q["fps"]),1,120,True)
        return assign(s,"sequences",name,q)
    if code == "Q03":
        if key:
            activate(s,key)
        if "fps" in p:
            new = number(p["fps"],1,120,True)
            for c in s["clips"].values():
                stop = round(t.end(c)*new/fps)
                c["start"] = round(c["start"]*new/fps)
                c["length"] = stop-c["start"]
            s["fps"] = new
        return t.canvas(s,alloc,p.get("width"),p.get("height"),p.get("background"))
    if code == "Q04":
        if any(c.get("sequence")==key for q in [s,*s["sequences"].values()] for c in q["clips"].values()):
            raise ValueError("子序列仍有引用")
        del s["sequences"][key]
        return key
    if code == "Q17":
        if "streams" in p:
            from .native import describe as inspect_media
            rows = inspect_media(assets[asset]["path"])["streams"]
            result = []
            for k,idx in p["streams"].items():
                kind = t.track_by_id(s,k)["kind"]
                if rows[number(idx,0,len(rows)-1,True)]["codec_type"]!=kind:
                    raise ValueError("流与轨道类型不符")
                selected = dict(assets[asset], **{kind: idx})
                if kind == "video":
                    from .color import describe
                    selected.update(color=describe(rows[idx]), width=rows[idx]["width"], height=rows[idx]["height"],
                                    frame_rate=rows[idx].get("avg_frame_rate"), video_codec=rows[idx].get("codec_name"))
                    selected.pop("proxy", None)
                alias = assign(s,"assets",alloc("STREAM"),selected)
                result.append(do("place",asset=alias,track=k,audio=kind=="audio",
                                 start=p.get("start",0),length=p.get("length")))
            return result
        return [do("place",asset=asset,track=k,audio=t.track_by_id(s,k)["kind"]=="audio",
                   start=p.get("start",0),length=p.get("length")) for k in p["tracks"]]
    if code == "Q19":
        return do("marker",**{**s["markers"][key],**p})
    if code == "Q20":
        return do("marker",id=key)
    if code in ("C01","C02","C03","C04","C14"):
        if asset in s.get("ranges",{}):
            r = s["ranges"][asset]
            p.update(asset=r["asset"],source=r["source"])
            if code!="C14":
                p.setdefault("length",round((r["until"]-r["source"])*fps/p.get("speed",1)))
        if code == "C14":
            return do("replace",**p)
        if code == "C02":
            p.pop("start",None)
        result = do("place",**p,mode={"C03":"insert","C04":"overwrite"}.get(code,"place"))
        return result
    if code == "C05":
        at = p.get("start")
        placed = []
        for item in p["items"]:
            row = item if isinstance(item,dict) else {"asset":item}
            r = edit("C01",s,dict(track=track,start=at,**row),alloc)
            placed.append(r)
            at = r["start"]+r["length"]
        return placed
    if code=="C07" and "at" in p and p.pop("linked",True):
        group = next((g for g in s.get("groups",{}).values() if g.get("kind")=="D08" and key in g["ids"]),None)
        if group:
            old = clips[key]["start"]
            right = [do("split",id=k,at=p["at"]-old+clips[k]["start"],right=p.get("right") if k==key else None)
                     for k in group["ids"]]
            new_id = assign(s,"groups",alloc("GR"),dict(kind="D08",ids=[v["id"] for v in right]))
            return dict(group=new_id,clips=right)
    if code == "C07" and "points" in p:
        ids = p.get("ids",[key]) if "tracks" not in p else [k for k,c in clips.items() if c["track"] in p["tracks"]]
        return [do("split",id=k,at=n) for k in ids for n in sorted(set(p["points"]),reverse=True)
                if clips[k]["start"]<n<t.end(clips[k])]
    if code in ("C08","C09"):
        return do("cut",**p,ripple=code=="C09")
    if code == "C10":
        a,b = next(((a,b) for a,b in intervals(s,track) if a<=p["at"]<b),(None,None))
        if a is None:
            raise ValueError("不在间隙内")
        t.shift_from(s,[track],b,a-b)
        return b-a
    if code == "C11":
        group = s.get("groups",{}).get(key)
        if not group and p.pop("linked",True):
            group = next((v for v in s.get("groups",{}).values() if v.get("kind")=="D08" and key in v["ids"]),None)
        if group:
            delta = p["start"]-clips[key if key in clips else group["ids"][0]]["start"]
            return [do("move",id=k,start=clips[k]["start"]+delta) for k in group["ids"]]
    if code == "C13":
        a,b = t.get(s,key), t.get(s,p["other"])
        for f in ("start","track"):
            a[f],b[f] = b[f],a[f]
        return [key,p["other"]]
    if code == "C15":
        return do("set",id=key,values={"enabled":p["enabled"]})
    if code in ("C16","C18"):
        items = [t.get(s,k) for k in p["ids"]]
        ordered = sorted(items,key=lambda c:c["start"])
        if any(t.end(a)!=b["start"] or a["track"]!=b["track"] for a,b in zip(ordered,ordered[1:])):
            raise ValueError("必须同轨连续")
        if code=="C18":
            at = ordered[0]["start"]
            for c in items:
                c["start"],at = at,at+c["length"]
            return p["ids"]
        first = ordered[0]
        for c in ordered[1:]:
            if (first["asset"]!=c["asset"] or first["reverse"] or c["reverse"] or first["speed"]!=c["speed"]
                    or abs(source_at(s,first,t.end(first))-c["offset"])>1e-6):
                raise ValueError("需要连续同源正放片段")
            first["length"] += c["length"]
            del clips[c["id"]]
        return first["id"]
    if code in ("C17","T21") and "ids" in p:
        return [do("remove",id=k) for k in p["ids"]]
    if code == "C19":
        source = view(s,p.get("sequence"))
        result = []
        for c in deepcopy(list(source["clips"].values())):
            lo,hi = max(c["start"],p["start"]),min(t.end(c),p["stop"])
            if hi<=lo or c["track"] not in p["tracks"]:
                continue
            t.adjust(c,lo,hi,fps)
            c.update(track=p["tracks"][c["track"]],start=lo-p["start"]+p["at"])
            result.append(t.put(s,alloc,c))
        return result
    if code == "C20":
        if "start" not in p:
            return s.pop("work",None)
        s["work"] = [number(p["start"],0,integer=True),number(p["stop"],p["start"]+1,t.duration(s),True)]
        return s["work"]
    if code == "D03":
        c = clips[key]
        edge = p["edge"]
        return do("trim",id=key,ripple=True,**{edge:(c["start"] if edge=="start" else t.end(c))+p["delta"]})
    if code in ("D08","D13"):
        for k in p["ids"]:
            t.get(s,k)
        return assign(s,"groups",key or alloc("GR"),dict(ids=p["ids"],kind=code))
    if code in ("D09","D14"):
        return s["groups"].pop(key)
    if code in ("D10","D11","D12"):
        c = t.get(s,key)
        if code=="D12":
            return c.pop("bind")
        c["bind"] = p
        resolve_bindings(s)
        if code=="D10":
            del c["bind"]
        return c["start"]
    if code=="D16":
        for k,v in p["angles"].items():
            number(v,integer=True)
            if assets[k]["video"] is None:
                raise ValueError(k)
        return assign(s,"groups",key or alloc("MC"),dict(angles=p["angles"],audio=p.get("audio_source")))
    if code=="D17":
        group = s["groups"][p["group"]]
        c = t.get(s,key)
        start,stop = p["start"],p["stop"]
        number(start,c["start"],t.end(c)-1,True)
        number(stop,start+1,t.end(c),True)
        if group.get("audio") and c["audio"]:
            voice = do("detach",id=key)["id"]
            clips[voice]["asset"] = group["audio"]
        if stop<t.end(c):
            do("split",id=key,at=stop)
        if start>c["start"]:
            key = do("split",id=key,at=start)["id"]
        c = clips[key]
        previous = group["angles"].get(c["asset"],0) if c.get("angle_group")==p["group"] else 0
        c.update(asset=asset,angle_group=p["group"],offset=c["offset"]+(group["angles"][asset]-previous)/fps)
        return key
    if code=="D18":
        angles = s["groups"][key]["angles"]
        for c in clips.values():
            if c.get("angle_group")==key and c["asset"]==asset:
                c["offset"] += (p["offset"]-angles[asset])/fps
        angles[asset] = p["offset"]
        return angles
    if code=="S03":
        return do("retime",id=key,reverse=p.get("reverse",True))
    if code=="S04":
        out = do("place",asset=asset,id=key,track=track,start=p["start"],length=1,audio=False)
        c = clips[out["id"]]
        c["length"] = out["length"] = p["length"]
        c["mapping"] = [[0,number(p["source"],0,assets[asset]["seconds"])]]
        return out
    if code in ("S05","S06","S07","S08"):
        c = t.get(s,key)
        if code=="S08":
            c.pop("mapping",None)
            c.pop("sampling",None)
            c["audio"] = c.pop("before_map_audio",c["audio"])
            return do("retime",id=key,speed=1,reverse=False)
        if code=="S07":
            if p["sampling"] not in ("nearest","blend","flow"):
                raise ValueError("nearest / blend / flow")
            c["sampling"] = p["sampling"]
            return p["sampling"]
        pts = p["points"]
        if pts[0][0]!=0 or pts[-1][0]!=c["length"]:
            raise ValueError("映射需覆盖 0 到片长")
        mapped = []
        seconds = c["offset"]
        for (a,x),(b,y) in zip(pts,pts[1:]):
            number(b,a+1,c["length"],True)
            if code=="S06":
                number(x,.001,32)
                number(y,.001,32)
                for f in range(a,b):
                    mapped.append([f,seconds])
                    seconds += (x+(y-x)*(f-a+.5)/(b-a))/fps
            else:
                mapped.append([a,x])
        mapped.append([pts[-1][0],seconds if code=="S06" else pts[-1][1]])
        for _,value in mapped:
            number(value,0,assets[c["asset"]]["seconds"]+1e-7)
        c.setdefault("before_map_audio",c["audio"])
        c.update(mapping=mapped,map_phase=c["phase"],audio=False)
        return mapped
    aliases = {"A02":"import","A09":"relink","A10":"forget","Q13":"add_track","Q14":"remove_track",
               "Q15":"track","Q16":"track","Q18":"marker","C07":"split","C11":"move","C12":"duplicate",
               "C17":"remove","T21":"remove","D01":"trim","D02":"trim","D04":"roll","D05":"slip",
               "D06":"slide","D07":"detach","D15":"trim","S01":"retime","S02":"retime"}
    return do(aliases[code],**p)
