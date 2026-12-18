"""Compare release builds over MCP. All media and all projects live under a temporary directory."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from benchmark import client, media


def workload(folder,exe,side,name,ops,index,frames):
    prefix=f"{name}-{side}-{index}"
    project=str(folder/(prefix+".cutbrio"))
    times,hashes={},{}
    with client(exe,folder) as call:
        call("create",project=project,width=1080,height=1920,fps=30)
        call("edit",project=project,operations=[
            dict(op="import",path=str(folder/"bars.mp4"),id="m"),
            dict(op="place",asset="m",id="a",length=frames)])
        _,times["edit"]=call("edit",project=project,operations=ops)
        for step,ext,args in [
                ("frame","png",dict(preview=True,start=15)),("again","png",dict(preview=True,start=15)),
                ("preview","mp4",dict(preview=True,start=6,length=18)),
                ("repeat","mp4",dict(preview=True,start=6,length=18)),("export","mp4",{})]:
            output=folder/f"{prefix}-{step}.{ext}"
            info,times[step]=call("export",project=project,output=str(output),**args)
            with output.open("rb") as f:hashes[step]=hashlib.file_digest(f,"sha256").hexdigest()
            if ext=="mp4":
                checked=call("verify",path=str(output))[0]
                if not (checked["decoded"] and checked["tagged_sdr709"] and checked["audio"] is not None and
                        int(checked["frames"])==args.get("length",frames)):
                    raise ValueError(info)
        if hashes["frame"]!=hashes["again"] or hashes["preview"]!=hashes["repeat"]:raise ValueError("cache mismatch")
    return times,hashes


def run(folder,old,new,runs,frames=45,titles=False):
    media.ffmpeg(["-f","lavfi","-i","testsrc2=s=1080x1920:r=30:d=2","-f","lavfi","-i",
                  "sine=frequency=440:sample_rate=48000:duration=2","-c:v","libx264","-preset","ultrafast",
                  "-color_trc","bt709","-colorspace","bt709","-color_primaries","bt709","-color_range","tv",
                  "-c:a","aac",folder/"bars.mp4"])
    report=dict(frames=frames,fps=30,size=[1080,1920],baseline=old.parent.name,candidate=new.parent.name,cases={})
    cases=[
        ("F04",[dict(op="F04",id="a",sigma=4)]),
        ("F09+F12",[dict(op="F09",id="a",threshold=.68,radius=9),dict(op="F12",id="a",amount=.5)]),
        ("FX100+109+155",[dict(op="fx",id="a",preset=100,start=6,length=24),dict(op="fx",id="a",preset=109),
                          dict(op="title",id="cap",text="CutBrio 0.6.0",start=0,length=frames),
                          dict(op="fx",id="cap",preset=155,length=24)])]
    if titles:
        cases=[cases[0],("caption+FX155",[dict(op="title",id="cap",text="重点来了",start=0,length=frames),
                       dict(op="fx",id="cap",preset=155,length=24)]),
               ("HZ001+S017",[dict(op="headline",id="cap",template="HZ001",text="重点来了",start=0,
                                       length=frames,cues=[dict(sound="S017")])])]
    for name,ops in cases:
        rows=[]
        for i in range(runs):
            row={}
            for side in (["new","old"] if i%2 else ["old","new"]):
                if side=="old" and name.startswith(("FX","HZ")):continue
                times,hashes=workload(folder,old if side=="old" else new,side,name,ops,i,frames)
                if row.setdefault("sha256",hashes)!=hashes:
                    raise ValueError((name,side,"SHA256 mismatch",hashes,row))
                row[side]=times
            rows.append(row)
        medians={k:{side:median(r[side][k] for r in rows) for side in ("old","new") if side in rows[0]}
                 for k in rows[0]["new"]}
        report["cases"][name]=dict(median_ms=medians,samples=rows)
        print(name,medians,flush=True)
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("old",type=Path)
    parser.add_argument("new",type=Path)
    parser.add_argument("--report",type=Path)
    parser.add_argument("--runs",type=int,default=3)
    parser.add_argument("--titles",action="store_true")
    args=parser.parse_args()
    with TemporaryDirectory(prefix="CutBrio-fx-bench-") as tmp:
        results=run(Path(tmp),args.old.resolve(),args.new.resolve(),args.runs,titles=args.titles)
    if args.report:
        with args.report.open("x",encoding="utf-8") as f:json.dump(results,f,indent=2)
