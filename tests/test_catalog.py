"""Run all numbered examples against genuine media in fresh isolated copies."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import os
import json
import shutil
import time
import re
from copy import deepcopy
from collections import Counter
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cutbrio import api,store
from cutbrio.numbered import call, CATALOG, WRITES, catalog
from cutbrio.media import ffmpeg,probe
from PIL import Image


def fixture():
    ffmpeg(["-f","lavfi","-i","testsrc2=size=96x64:rate=25:duration=4",
            "-f","lavfi","-i","sine=frequency=440:sample_rate=48000:duration=4",
            "-c:v","libx264","-c:a","aac","source.mp4"])
    for k in range(1,3):
        Image.new("RGB",(96,64),(k*100,0,0)).save(f"{k:04d}.png")
    Path("test.srt").write_text("1\n00:00:00,000 --> 00:00:00,200\n开场\n",encoding="utf8")
    Path("test.cube").write_text("LUT_3D_SIZE 2\n0 0 0\n1 0 0\n0 1 0\n1 1 0\n0 0 1\n1 0 1\n0 1 1\n1 1 1\n")
    p = "base.cutbrio"
    api.create(p,96,64,25)
    api.edit(p,[
        dict(op="import",path="source.mp4",id="m"),
        dict(op="import",path="source.mp4",id="other"),
        dict(op="place",asset="m",id="a",source=.4,length=10),
        dict(op="place",asset="m",id="b",source=.8,length=10),
        dict(op="place",asset="m",id="voice",track="A1",length=12,source=.5),
        dict(op="place",asset="m",id="music",track="A2",start=8,length=12,source=.8),
        dict(op="set",id="a",values={"scale":.8}),
        dict(op="animate",id="a",field="x",points=[[0,0],[9,8]]),
        dict(op="title",id="txt",text="开场",start=0,length=10),
        dict(op="title",id="txt2",text="结束",start=10,length=10),
        dict(op="L01",id="l",kind="shape",track="V2",start=0,length=20),
    ],request="seed")
    api.edit(p,[dict(op="marker",id="mark",at=3)])


SETUP = {
    "P12":"P11","A12":"A11","A18":"A17","A19":"A17 A18","A21":"A20",
    "Q04":"Q01","Q14":"Q13","D09":"D08","D12":"D11","D14":"D13","D17":"D16","D18":"D16",
    "S08":"S05","L16":"Q02","L17":"L15","H15":"H14","K14":"K13","E08":"E07","E09":"E07",
    "U08":"U07","U09":"U07","U10":"U07 U09","U11":"U07 U09","U21":"U07",
    "T02":"T01","T12":"T01","T20":"Q13","B08":"B07","B11":"B09",
    "X02":"X01","X03":"X01","X04":"X01 H01 H12","X08":"X07","X09":"X07",
    "H10":"H01 H02","H11":"H01 H02 H18","H12":"H01","H13":"H01 H12","H16":"H01 H12",
    "H17":"H01 H12","H18":"H01 H02","H23":"H02","H20":"H19","H14":"H01",
    "L10":"H01","L04":"H01","L22":"H01","L13":"H01","L06":"H01","L07":"H01",
    "F16":"H01","L03":"H01","L05":"H01","L02":"H01"
}
for i in (3,4,5,6,7,8,9,22,24):
    SETUP[f"H{i:02d}"]="H01"
for i in (2,3,4,5,6,10):
    SETUP[f"E{i:02d}"]="E01"


def wait(project,jid):
    for _ in range(300):
        result = call("B13",project,{"job":jid})
        if result["status"] not in ("queued","running"):
            return result
        time.sleep(.05)
    raise TimeoutError(jid)


def exercise(k):
    p = k+".cutbrio"
    if k!="P03":
        shutil.copy2("base.cutbrio",p)
    params = deepcopy(CATALOG[k]["params"])
    def setup(key):
        x = deepcopy(CATALOG[key]["params"])
        if key=="Q02":
            x["id"] = "inner"
        if key=="A17":
            x["output"]=k+"-proxy.mp4"
        if key=="A18":
            x["path"]=k+"-proxy.mp4"
        return call(key,p,x)
    for pre in SETUP.get(k,"").split():
        setup(pre)
    if k=="A18":
        params["path"] = k+"-proxy.mp4"
    if k=="D06":
        call("C02",p,dict(asset="m",source=1,length=10))
    if k=="L18":
        call("Q13",p,dict(id="V3",kind="video"))
        call("L01",p,dict(id="adj",kind="adjustment",track="V3",length=10))
        call("F01",p,dict(id="adj",params={"color":"00FF00"}))
    if k=="C10":
        call("C11",p,dict(id="b",start=15))
    if k in ("B05","B06"):
        params["token"] = setup("B04")["token"]
    if k in ("B13","B14","B15"):
        job = {"code":"O02","params":{"output":"source.mp4"}}
        params["job"] = call("O07",p,dict(jobs=[job]))["jobs"][0]
        if k!="B14":
            assert wait(p,params["job"])["status"]=="failed"
    before = store.read(p)[0] if k!="P03" else 0
    result = call(k,p,params)
    json.dumps(result,allow_nan=False)
    if k in WRITES:
        assert result["revision"]==before+1
        assert result["results"]
    if k in ("O07","B15"):
        for jid in result["jobs"]:
            status = wait(p,jid)
            assert status["status"]=="done",status
    if k=="B14":
        assert result["cancelled"]
        time.sleep(.2)
    if k=="O10":
        Path("archive").rename("archive moved")
        api.preflight("archive moved/Project.cutbrio")
    if k=="O06":
        assert probe(result["path"])["video_codec"]=="prores"
    if k=="X01":
        assert len(store.read(p)[1]["objects"][result["results"][0]]["track"])==7
    if k=="B05":
        assert not store.read(p)[1]["clips"]["a"]["enabled"]
    if k in WRITES and k[0] in "HNFLKXETYUS":
        output = k+(".wav" if k[0] in "NU" else ".png")
        info = api.export(p,output,start=3)
        assert Path(output).stat().st_size>40
    return True


if __name__=="__main__":
    original = Path.cwd()
    selected = sys.argv[1:] or list(CATALOG)
    expected = set()
    for doc in ROOT.glob("0[1-6]*.md"):
        expected.update(re.findall(r"^\| ([A-Z]\d\d) ",doc.read_text(encoding="utf8"),re.M))
    assert expected==set(CATALOG) and len(expected)==306
    failed = []
    with TemporaryDirectory(prefix="CutBrio 306 ") as root:
        try:
            os.chdir(root)
            fixture()
            for group in dict.fromkeys(k[0] for k in selected):
                for k in selected:
                    if k[0]!=group:
                        continue
                    try:
                        exercise(k)
                    except Exception as exc:
                        failed.append(k)
                        print("FAIL",k,repr(exc),flush=True)
                        if len(selected)<20:
                            traceback.print_exc()
                print(group,"done",flush=True)
        finally:
            os.chdir(original)
    print(f"{len(selected)-len(failed)}/{len(selected)} numbered calls passed. Failures: {failed}")
    sys.exit(bool(failed))
