"""Bit-exact comparison across frame rates, cuts, titles, HDR, alpha and audio."""
import argparse
import sys
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
from benchmark import client, media


def compare(old, new, folder):
    total = 0
    with client(old, folder) as ref, client(new, folder) as candidate:
        for k, (size, rate, transfer) in enumerate([
                ("320x192", "24000/1001", "bt709"), ("288x512", "60", "arib-std-b67"),
                ("638x354", "30000/1001", "smpte2084"), ("720x1280", "50", "arib-std-b67")]):
            src = folder/f"测试 {k}.mp4"
            hdr = k != 0
            pix = "yuv420p10le" if hdr else "yuv420p"
            p,m = ("bt2020","bt2020nc") if hdr else ("bt709","bt709")
            media.ffmpeg(["-f","lavfi","-i",f"testsrc2=s={size}:r={rate}:d=2,format={pix}",
                          "-f","lavfi","-i","sine=sample_rate=48000:duration=2",
                          "-vf",f"setparams=range=tv:color_primaries={p}:color_trc={transfer}:colorspace={m}",
                          "-color_primaries",p,"-color_trc",transfer,"-color_range","tv","-colorspace",m,
                          "-c:v","libx264","-preset","ultrafast","-c:a","aac",src])
            meta = [call("probe",file=str(src))[0] for call in (ref,candidate)]
            if meta[0] != meta[1]:
                raise ValueError((k,"metadata",[(a,meta[0][a],meta[1].get(a)) for a in meta[0]
                                                if meta[0][a]!=meta[1].get(a)]))
            project = str(folder/f"test{k}.cutbrio")
            w,h = map(int,size.split("x"))
            ref("create",project=project,width=w,height=h,fps=30)
            ref("edit",project=project,operations=[
                dict(op="import",id="m",path=str(src)),dict(op="place",asset="m",id="a",source=.09,length=54),
                dict(op="split",id="a",at=23,right="b"),
                dict(op="animate",id="b",field="scale",points=[[0,1],[30,1.12]]),
                dict(op="title",text="剪辑 05",start=5,length=30),
                dict(op="set",id="a",values=dict(mirror=True,gain=-3))])
            for stage in ("cuts", "alpha"):
                if stage == "alpha":
                    if k>1:
                        continue
                    ref("edit",project=project,operations=[
                        dict(op="L01",id="l",kind="shape",track="V2",start=0,length=25)])
                    items = [("png",12),("mov",0)]
                else:
                    items = [("png",n) for n in (0,12,22,23,35,53)] + [("mp4",0),("mp4",11),("wav",8)]
                for ext,frame in items:
                    hashes = []
                    for label,call in [("old",ref),("new",candidate)]:
                        path = folder/f"{k}-{label}-{stage}-{frame}.{ext}"
                        call("export",project=project,output=str(path),start=frame)
                        with path.open("rb") as f:
                            hashes.append(file_digest(f,"sha256").hexdigest())
                    if hashes[0] != hashes[1]:
                        raise ValueError((k,stage,ext,frame,"output mismatch",hashes))
                    total += 1
            print(size,rate,transfer,"OK",flush=True)
    print(total,"identical file pairs",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("old",type=Path)
    parser.add_argument("new",type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="CutBrio-对照 ") as root:
        compare(args.old.resolve(),args.new.resolve(),Path(root))
