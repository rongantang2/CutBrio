"""Cross-check two installed CutBrio builds using only generated colour patterns."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cutbrio import api, color, media


def invoke(exe, *args, gpu=False):
    env = dict(os.environ, CUTBRIO_COLOR="auto" if gpu else "cpu")
    env.pop("CUTBRIO_FFMPEG_DIR",None)
    proc = subprocess.run([exe,*map(str,args)], env=env, capture_output=True, encoding="utf-8")
    if proc.returncode:
        raise RuntimeError(proc.stdout + proc.stderr)
    result = json.loads(proc.stdout)
    if result.get("color_fallback"):
        raise RuntimeError("GPU failed during comparison")
    return result


def fixture(root, trc):
    hdr = trc in color.HDR
    matrix, primaries = ("bt2020nc","bt2020") if hdr else ("bt709","bt709")
    src, project = root/"bars.mkv", root/"test.cutbrio"
    # A grey ramp, skin-like warm tones, saturated colours and moving edges.
    test = ("nullsrc=s=512x128:r=25:d=0.32,format=yuv444p10le,"
            "geq=lum='64+876*X/W':cb='if(lt(Y,16),512,if(lt(Y,32),435,512+300*cos(Y/16+N)))':"
            "cr='if(lt(Y,16),512,if(lt(Y,32),626,512+300*sin(Y/16+N)))'")
    media.ffmpeg(["-f","lavfi","-i",test,"-vf",
                  f"setparams=range=tv:colorspace={matrix}:color_trc={trc}:color_primaries={primaries}",
                  "-c:v","ffv1",src])
    api.create(project,512,128,25)
    api.edit(project,[dict(op="import",id="m",path=str(src)),dict(op="place",id="v",asset="m")])
    return project


def measure(a,b):
    diff = ImageChops.difference(a,b)
    stats = ImageStat.Stat(diff)
    return {"mean":round(sum(stats.mean)/3,5),"max":max(h for l,h in stats.extrema)}


def render(exe, project, key, gpu=False):
    route = invoke(exe,"preflight",project,gpu=gpu)["color_routes"]["m"]
    preview = project.with_name(key+".png")
    movie = project.with_name(key+".mp4")
    invoke(exe,"export",project,preview,"--preview",gpu=gpu)
    exported = invoke(exe,"export",project,movie,gpu=gpu)
    if not color.tagged_sdr(exported) or int(exported["frames"])!=8:
        raise ValueError("Expected 8 SDR BT.709 frames")
    raw = media.ffmpeg(["-i",movie,"-pix_fmt","rgb24","-f","rawvideo","pipe:1"],binary=True)
    if len(raw)!=512*128*8*3:
        raise ValueError("Incomplete decode")
    with Image.open(preview) as im:
        return route, im.convert("RGB"), Image.frombytes("RGB",(512,128*8),raw)


def compare(standard, lite, require_gpu):
    for trc in ("bt709",*color.HDR):
        with TemporaryDirectory(prefix="CutBrio colour ") as work:
            project = fixture(Path(work),trc)
            a,x,v = render(standard,project,"standard",gpu=require_gpu)
            b,y,w = render(lite,project,"lite")
            expected = color.HDR.get(trc,"SDR")
            if (a["input"]!=expected or b["input"]!=expected or a["profile"]!=b["profile"]
                    or b["backend"]!="CPU" or require_gpu and trc in color.HDR and a["backend"]!="GPU"):
                raise ValueError((trc,a,b))
            preview = measure(x,y)
            export = measure(v,w)
            roundtrip = [measure(frame,clip.crop((0,0,512,128))) for frame,clip in ((x,v),(y,w))]
            print(json.dumps(dict(input=expected,backends=[a["backend"],b["backend"]],
                                  preview=preview,export=export,roundtrip=roundtrip)),flush=True)
            if (preview["max"]>2 or preview["mean"]>.2 or export["mean"]>2 or
                    max(item["mean"] for item in roundtrip)>5):
                raise ValueError("Colour deviation exceeded tolerance")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("standard",type=Path)
    parser.add_argument("lite",type=Path)
    parser.add_argument("--require-gpu",action="store_true")
    args = parser.parse_args()
    compare(args.standard.resolve(),args.lite.resolve(),args.require_gpu)
