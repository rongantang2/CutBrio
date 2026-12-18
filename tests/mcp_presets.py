"""Exercise discovery, non-destructive drafts and frame reads against a packaged editor."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import json
import hashlib
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_presets import fixtures,recipe
from benchmark import client


def run(exe,folder):
    project,_=fixtures(folder)
    results={}
    with client(exe,folder) as call:
        presets=call("presets")[0]
        assert len(presets)==200
        call("edit",project=project,operations=[
            dict(op="X01",id="front",rect=[81,47,20,18],start=0,stop=21,search=3,data="tracking"),
            dict(op="track",id="logotrack",muted=False)])
        version=call("inspect",project=project,section="summary")[0]["revision"]
        for k in range(1,201):
            detail=call("presets",preset=presets[str(k)])[0]
            assert detail["preset"]==k
            op=recipe(k)
            op["op"]="fx"
            op["preset"]=detail["name"]
            draft=call("call",project=project,code="B04",params=dict(operations=[op]))[0]
            path=folder/f"{k}.png"
            res=call("call",code="W03",project=project,draft=draft["token"],
                     params=dict(id=op["id"],at=8,output=str(path)))[0]
            with Image.open(path) as im:
                im.load()
                assert im.size==(192,112)
                results[str(k)]=dict(name=detail["name"],sha256=hashlib.sha256(im.tobytes()).hexdigest())
            call("call",project=project,code="B06",params=dict(token=draft["token"]))
        assert call("inspect",project=project,section="summary")[0]["revision"]==version
    print("200 MCP named drafts, frame exports and discards, base revision unchanged")
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("exe",type=Path)
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    with TemporaryDirectory(prefix="CutBrio-bank-") as tmp:
        results=run(args.exe.resolve(),Path(tmp))
    if args.report:
        with args.report.open("x",encoding="utf8") as f:json.dump(results,f,ensure_ascii=False,indent=2)
