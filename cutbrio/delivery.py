"""File, media, inspection and output services. No editor mutation during a read."""
from copy import deepcopy
import io
import json
import hashlib
import uuid
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from PIL import Image
from . import color, store, timeline as t
from .media import MEDIA, check_asset, ffmpeg, number, output_file, probe, read_source
from .render import render, contact_sheet
from .raster import Canvas


def external(code,p):
    from .api import verify
    if code=="O08":
        return verify(p["path"])
    if code=="O09":
        return read_source(**p)
    if code=="P10":
        kind = p["kind"]
        if kind=="fonts":
            items = [x.name for x in (Path(os.environ["WINDIR"])/"Fonts").iterdir()]
        else:
            from .native import capabilities
            items = capabilities(kind)
        return [x for x in items if p.get("keyword","").lower() in x.lower()]
    root = Path(p["path"]).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("需要目录")
    depth = number(p.get("depth",1),1,64,True)
    endings = set(p.get("suffixes",MEDIA))
    files = []
    for folder,dirs,names in os.walk(root):
        folder = Path(folder)
        if len(folder.relative_to(root).parts)+1>=depth:
            dirs.clear()
        files.extend(str(folder/x) for x in names if Path(x).suffix.lower() in endings)
    return sorted(files)


def isolate(s,p):
    if not any(k in p for k in ("tracks","id","bus")):
        return s
    state = deepcopy(s)
    if "bus" in p:
        if p["bus"] not in s.get("buses",{}):
            raise KeyError(p["bus"])
        state["_solo_bus"] = p["bus"]
        state["buses"][p["bus"]].update(route="master",sends={})
    if "id" in p:
        target=state["clips"][p["id"]]
        if target.get("vfx"):
            state["_solo_visual"]=p["id"]
        else:
            state["clips"] = {p["id"]:target}
    if "tracks" in p:
        for tr in state["tracks"]:
            tr["muted"] = tr["id"] not in p["tracks"]
    return state


def checksum(path):
    with Path(path).open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest()


def pack(project,rev,s,output,all_assets=False):
    dest = Path(output).resolve()
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        root = Path(tmp)/"project"
        files = root/"media"
        files.mkdir(parents=True)
        manifest = {}
        used = {c.get("asset") for q in [s,*s.get("sequences",{}).values()] for c in q["clips"].values()}
        used.update(v["asset"] for v in s.get("ranges",{}).values())
        for q in [s,*s.get("sequences",{}).values()]:
            for group in q.get("groups",{}).values():
                used.update(group.get("angles",{}))
                used.add(group.get("audio"))
            for c in q["clips"].values():
                from .lettering import references
                used.update(references(c))
                for fx in c.get("effects",[]):
                    if fx["name"]=="Y07":
                        src = Path(fx["params"]["path"])
                        dst = files/(checksum(src)+".cube")
                        shutil.copy2(src,dst)
                        fx["params"]["path"] = str(dst.relative_to(root))
                        manifest[dst.name] = dict(path=str(dst.relative_to(root)),sha256=checksum(dst))
        for entry in s.get("headlines",{}).values():
            from .lettering import references
            used.update(references(entry))
        if not all_assets:
            s["assets"] = {k:v for k,v in s["assets"].items() if k in used}
        for i,(k,a) in enumerate(s["assets"].items()):
            check_asset(a)
            src = Path(a["path"])
            dst = files/(str(i)+"-"+src.name)
            shutil.copy2(src,dst)
            a["path"] = str(dst.relative_to(root))
            a["package_sha256"] = checksum(dst)
            manifest[k] = dict(path=a["path"],sha256=a["package_sha256"])
            a.pop("proxy",None)
        (root/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf8")
        s["portable"] = True
        new = root/"Project.cutbrio"
        store.create(new,s["width"],s["height"],s["fps"])
        with store.connection(new,True) as db:
            db.execute("UPDATE revisions SET content=?,label=? WHERE id=1",(store.encode(s),f"归档 v{rev}"))
            with store.connection(project) as original:
                count = original.execute("SELECT counter FROM head").fetchone()[0]
            db.execute("UPDATE head SET counter=?",(count,))
        root.rename(dest)
    return dict(path=str(dest/"Project.cutbrio"),revision=rev,files=len(s["assets"]))


@color.retry_on_cpu
def samples(s,p):
    points = p["points"]
    cols = min(number(p.get("columns",3),1,12,True),len(points))
    width = number(p.get("width",240),16,1024,True)
    height = max(2,round(width*9/16))
    if not 1<=len(points)<=100 or not cols:
        raise ValueError("取样数量需在 1–100 之间")
    out = Image.new("RGB",(cols*width,((len(points)+cols-1)//cols)*height))
    for i,(key,seconds) in enumerate(points):
        asset = s["assets"][key]
        check_asset(asset)
        vf = [f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2", *color.filters(asset),
              color.PNG, f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"]
        data = ffmpeg([*color.device_args(vf),"-ss",number(seconds,0),"-protocol_whitelist","file","-i",asset["path"],
                       "-map",f"0:{asset['video']}","-frames:v",1,"-vf",",".join(vf),
                       "-f","image2pipe","-vcodec","png","pipe:1"],binary=True)
        out.paste(Image.open(io.BytesIO(data)),(i%cols*width,i//cols*height))
    with output_file(p["output"],{".png"}) as tmp:
        out.save(tmp)
    return dict(path=str(Path(p["output"]).resolve()),points=points,columns=cols)


@color.retry_on_cpu
def make_proxy(a,side,path):
    with output_file(path,{".mp4"}) as tmp:
        vf = [*color.resize(side), *color.filters(a), "format=rgba", color.ENCODE]
        profile = color.proxy_profile(a)
        ffmpeg([*color.device_args(vf),"-protocol_whitelist","file","-i",a["path"],
                "-map",f"0:{a['video']}","-map","0:a:0?","-vf",",".join(vf),
                "-metadata","comment="+profile,
                *color.TAGS,"-c:v","libx264","-crf",26,"-c:a","aac",tmp])
        result = probe(tmp)
        if not color.tagged_sdr(result) or result.get("proxy_profile")!=profile:
            raise ValueError("代理未通过 SDR BT.709 色彩标记检查")
    return result


def perform(project,rev,s,code,p):
    from .api import preflight
    if code=="O07":
        from .jobs import manage
        for item in p["jobs"]:
            item.setdefault("revision",rev)
        return manage(project,code,p)
    if code=="O10":
        return pack(project,rev,s,p["output"],p.get("all_assets",False))
    if code=="O01":
        dest = Path(p["output"]).resolve()
        if dest.exists() or dest.suffix.lower() not in (".mp4",".wav",".png",".mov",".srt"):
            raise ValueError("输出路径已占用或格式不支持")
        return dict(output=str(dest),**preflight(project,rev))
    if code=="A03":
        first = Path(p["path"]).resolve(strict=True)
        m = re.search(r"(\d+)$",first.stem)
        if not m:
            raise ValueError("文件名需要末尾帧号")
        start = int(m.group())
        last = number(p["last"],start,integer=True)
        probe(first)
        pattern = str(first.parent/(first.stem[:m.start()]+f"%0{len(m.group())}d"+first.suffix))
        for i in range(start,last+1):
            if not Path(pattern%i).is_file():
                raise ValueError(f"缺少第{i}帧")
        with output_file(p["output"],{".mkv"}) as tmp:
            ffmpeg(["-framerate",number(p["fps"],1,120),"-start_number",start,"-protocol_whitelist","file",
                    "-i",pattern,"-frames:v",last-start+1,"-c:v","ffv1",tmp])
        return store.edit(project,[dict(op="import",path=p["output"],id=p.get("id"))],expected=rev)
    if code=="A16":
        return samples(s,p)
    if code in ("A17","A19"):
        cache = Path(project).resolve().with_suffix(".cutbrio-cache")
        if cache.is_symlink() or cache.is_junction():
            raise ValueError("拒绝重定向缓存目录")
    if code=="A19":
        used = {Path(v["proxy"]["path"]) for v in s["assets"].values() if v.get("proxy")}
        freed,skipped = 0,[]
        for record in cache.glob("*.json"):
            if not re.fullmatch("[a-f0-9]{32}",record.stem):
                continue
            info = json.loads(record.read_text(encoding="utf8"))
            proxy = record.with_suffix(".mp4")
            if info["asset"] not in p.get("assets",s["assets"]):
                continue
            if not proxy.is_file() or proxy in used or proxy.is_symlink() or checksum(proxy)!=info["digest"]:
                skipped.append(str(proxy))
                continue
            freed += proxy.stat().st_size
            proxy.unlink()
            record.unlink()
        return dict(reclaimed=freed,skipped=skipped)
    if code=="A17":
        a = s["assets"][p["asset"]]
        check_asset(a)
        side = number(p.get("size",960),16,4096,True)
        path = Path(p["output"]) if "output" in p else cache/(uuid.uuid4().hex+".mp4")
        result = make_proxy(a,side,path)
        if "output" not in p:
            path.with_suffix(".json").write_text(json.dumps(dict(asset=p["asset"],digest=checksum(path))),encoding="utf8")
        return dict(result, path=str(path.resolve()))
    if code=="A13" and "points" in p:
        a = s["assets"][p["asset"]]
        return [read_source(a["path"],Path(p["output"])/f"{i:05d}.png",n,
                            max_side=p.get("max_side"),video_index=a["video"],
                            input_transfer=(a.get("color") or {}).get("input_transfer"))
                for i,n in enumerate(p["points"])]
    if code in ("A13","A14","A15","W10"):
        path = p["path"] if code=="W10" else s["assets"][p["asset"]]["path"]
        a = {} if code=="W10" else s["assets"][p["asset"]]
        return read_source(path,p["output"],p.get("start",0),p.get("seconds",1),p.get("max_side"),
                           a.get("video"),(a.get("color") or {}).get("input_transfer"))
    if code in ("Y09","Y10"):
        tmp = Path(p["output"]) if "output" in p else None
        with TemporaryDirectory() as work:
            src = Path(work)/"frame.png"
            render(s,src,p["at"])
            with Image.open(src) as im:
                rgb = im.convert("RGB")
                if code=="Y10":
                    return {"rgb":rgb.getpixel((p["x"],p["y"]))}
                if p.get("mode","histogram")=="histogram":
                    return {"bins":rgb.histogram()}
            vf = {"waveform":"waveform","rgb":"waveform=display=parade:components=7","vector":"vectorscope"}[p["mode"]]
            with output_file(tmp,{".png"}) as dst:
                ffmpeg(["-i",src,"-vf",vf,"-frames:v",1,"-update",1,dst])
            return {"path":str(tmp.resolve())}
    n = p.get("start",0)
    stop = p.get("stop",n+p["length"] if "length" in p else t.duration(s))
    out = p.get("output")
    if code=="W09":
        from .numbered import history
        receipt = history("B03",project,p,None,None)
        _,s = store.read(project,receipt["revision"])
        a,b = receipt.get("range",[0,t.duration(s)])
        n,stop = max(0,a-p.get("pad",0)),min(t.duration(s),b+p.get("pad",0))
    if code=="W01" and "frames" in p:
        return [render(s,Path(out)/f"{n:08d}.png",n,preview=p.get("preview",False)) for n in p["frames"]]
    if code in ("W01","W03","W11"):
        at = p["frames"][p["index"]] if code=="W11" else p["at"]
        return render(isolate(s,p),out,at,preview=p.get("preview",False))
    if code in ("W02","O05"):
        points = p["frames"] if "frames" in p else range(n,stop)
        return [render(s,Path(out)/f"{i:08d}.png",i) for i in points]
    if code in ("W04","W07"):
        if code=="W07":
            points = list(range(max(0,p["at"]-p["before"]),min(t.duration(s),p["at"]+p["after"])))
        else:
            points = p["frames"] if "frames" in p else list(range(n,stop,number(p["step"],1,integer=True)))
        sheet = contact_sheet(s,out,points,p.get("columns",3),p.get("width",320))
        from .sequence import source_at
        sheet["cells"] = [{"index":i,"frame":frame,"sources":[dict(id=c["id"],asset=c["asset"],
                            seconds=source_at(s,c,frame)) for c in s["clips"].values()
                            if "asset" in c and c["start"]<=frame<t.end(c)]} for i,frame in enumerate(points)]
        return sheet
    if code=="W08":
        return [render(store.read(project,r)[1],Path(out)/f"v{r}.mp4",n,stop-n,True) for r in p["revisions"]]
    if code=="W12":
        step = number(p["step"],1,integer=True)
        overlap = number(p.get("overlap",0),0,step-1,True)
        return [render(s,Path(out)/f"{i}.mp4",i,min(step,stop-i),True)
                for i in range(n,stop,step-overlap) if i==n or i+overlap<stop]
    if code=="O04":
        return [render(isolate(s,{"tracks":[t.track_by_id(s,k,False)["id"]]}),Path(out)/(k+".wav"),n,stop-n)
                for k in p["tracks"]]
    if code=="T09":
        return render(isolate(s,p),out)
    required = {"O02":".mp4","O03":".wav","O06":".mov","W05":".wav","W06":".mp4","W09":".mp4"}[code]
    if Path(out).suffix.lower()!=required:
        raise ValueError(f"需要 {required}")
    return render(isolate(s,p),out,n,stop-n,p.get("preview",False),p.get("crf",18),p.get("bitrate"))
