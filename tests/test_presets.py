"""All 200 visual presets. Only synthetic images and generated layers."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import unittest
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"tests"))
from cutbrio import api,store,media
from cutbrio.presets import BANK,PAIRED,TRACKED,fx
from cutbrio.raster import Canvas


def fixtures(root,w=192,h=112,frames=21):
    project=str(root/"demo.cutbrio")
    api.create(project,w,h,25)
    ops=[]
    for k in ("back","front","mask","logo"):
        image=Image.new("RGBA",(w,h))
        d=ImageDraw.Draw(image)
        if k in ("back","front"):
            for y in range(h):
                d.line((0,y,w,y),(12,30+int(146*y/h),166) if k=="front" else (209,65+int(151*y/h),52))
            scale=max(1,round(w/192))
            for x in range(0,w,22*scale):
                d.line((x,0,x-w*.26,h),(245,201,200,255),scale)
            for x in range(0,h,15*scale):d.line((0,x,w,x),(30,50,68),scale)
        if k=="mask":
            d.rectangle((0,0,w,h),"black")
            d.ellipse((.31*w,.16*h,.69*w,.84*h),"white")
        else:
            d.ellipse((.31*w,.16*h,.69*w,.84*h),fill="#ff9d24" if k!="back" else "#082953",outline="white",width=3)
            d.polygon([(.39*w,.34*h),(.64*w,.48*h),(.39*w,.71*h)],fill="#101440" if k!="back" else "#00c49d")
            d.ellipse((.47*w,.45*h,.53*w,.55*h),"#fff6bd")
        filename=root/(k+".png")
        image.save(filename)
        ops.append(dict(op="import",id="m"+k,path=str(filename)))
        if k!="front":ops.append(dict(op="add_track",id=k+"track",kind="video"))
        ops.append(dict(op="place",id=k,asset="m"+k,start=0,length=frames,track="V1" if k=="front" else k+"track",audio=False))
        if k!="front":ops.append(dict(op="track",id=k+"track",muted=True))
        if k in ("front","logo"):
            ops.append(dict(op="animate",id=k,field="x",points=[[0,-round(w*.07)],[frames-1,round(w*.07)]]))
            if k=="front":ops.append(dict(op="set",id=k,values={"scale":1.16}))
    ops.append(dict(op="title",id="caption",text="CutBrio 特效",start=0,length=frames,style=dict(align=5,size=max(14,h//4),outline=1)))
    api.edit(project,ops)
    state=store.read(project)[1]
    state.setdefault("objects",{})["tracking"]={"track":[[i,i,1-i/3] for i in range(frames)]}
    return project,state


def recipe(k):
    key="caption" if 151<=k<=180 else "logo" if k in (
        20,23,62,74,105,118,181,182,183,184,185,186,187,188,189,190,195,196,198,199,200) else "front"
    kw=dict(id=key,preset=k)
    if k in PAIRED:
        kw["source"]="mask" if k in (49,53,63) else "back"
    if k in TRACKED:kw["data"]="tracking"
    return kw


def exercise(root,report=None):
    _,base=fixtures(root)
    canvas=Canvas()
    hashes={}
    misses=[]
    sheets=[Image.new("RGB",(192*5,134*8),"#15192a") for _ in range(5)]
    try:
        for k in range(1,201):
            s=deepcopy(base)
            args=recipe(k)
            name=args["id"]
            a=fx(s,lambda n:"FX1",**args)
            assert a["preset"]==k
            original=[]
            rendered=[]
            for f in (0,6,11,16,20):
                raw=canvas.draw(base,f,True,name)
                out=canvas.draw(s,f,True,name)
                if 121<=k<=150:
                    if f==0:assert out.tobytes()==raw.tobytes(),k
                    if f==20:assert out.tobytes()==canvas.draw(base,f,True,"back").tobytes(),k
                original.append(raw.tobytes())
                rendered.append(out.tobytes())
                if f==6:
                    sheet=sheets[(k-1)//40]
                    col,row=(k-1)%5,((k-1)%40)//5
                    sheet.paste(out,(col*192,row*134),out)
                    ImageDraw.Draw(sheet).text((col*192+4,row*134+113),str(k),fill="white")
            if original==rendered:misses.append(k)
            assert canvas.draw(s,11,True,name).tobytes()==rendered[2],k
            hashes[k]=hashlib.sha256(b"".join(rendered)).hexdigest()
    finally:canvas.close()
    if report:
        report.mkdir(parents=True,exist_ok=True)
        (report/"fx-sha256.json").write_text(json.dumps(hashes,indent=2))
        for i,sheet in enumerate(sheets):sheet.save(report/f"fx-{i+1}.png")
    assert not misses,misses
    assert len(set(hashes.values()))==200,[(k,j) for k in hashes for j in hashes if k>j and hashes[k]==hashes[j]]
    print("200 presets, 1000 samples, 200 repeat frames, 60 transition boundaries verified.")


class TestPresets(unittest.TestCase):
    def test_bank(self):
        self.assertEqual(len(api.presets()),200)
        self.assertEqual(len(set(api.presets().values())),200)
        with TemporaryDirectory() as tmp:
            report=os.getenv("CUTBRIO_FX_REPORT")
            exercise(Path(tmp),Path(report) if report else None)

    def test_instances(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            project,s=fixtures(root)
            operations=[dict(op="fx",preset="慢推近",id="front",instance="push",start=1,length=15),
                        dict(op="fx",preset=100,id="front",instance="water",params={"curves":{"strength":[[0,.4],[20,1]]}}),
                        dict(op="fx_change",id="front",instance="water",changes={"seed":123},index=0),
                        dict(op="fx_save",id="front",name="demo"),dict(op="fx_load",id="back",name="demo")]
            api.edit(project,operations)
            self.assertEqual(api.inspect_project(project,id="front")["data"]["vfx"][0]["seed"],123)
            for i in ("water","push"):
                api.edit(project,[dict(op="fx_remove",id="front",instance=i)])
            self.assertNotIn("vfx",api.inspect_project(project,id="front")["data"])
            api.edit(project,[dict(op="undo")])
            self.assertEqual(len(api.inspect_project(project,id="front")["data"]["vfx"]),1)
            for args in (dict(preset=201),dict(preset=151),dict(preset=135),dict(preset=20,source="front"),
                         dict(preset=11,center=[0,2]),dict(preset=165),dict(preset=111,params=dict(count=10000))):
                with self.assertRaises((KeyError,ValueError)):api.edit(project,[dict(op="fx",id="front",**args)])



    def test_curves(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            project,_=fixtures(root)
            api.edit(project,[dict(op="F04",id="front",sigma=2,effect="gauss"),
                dict(op="parameter",id="front",field="sigma",effect="gauss",points=[[0,0],[10,10],[20,0]]),
                dict(op="parameter",id="front",field="sx",points=[[0,1],[10,1.5],[20,1]])])
            _,state=store.read(project)
            from cutbrio.presets import evaluate
            c=state["clips"]["front"]
            before=deepcopy(c)
            _,sample=evaluate(state,c,5)
            self.assertEqual(sample["props"]["sx"],1.25)
            self.assertEqual(sample["effects"][0]["params"]["sigma"],5)
            self.assertEqual(c,before)
            img=api.export(project,root/"preview.png",start=10)
            self.assertFalse(img["cache_hit"])
            again=api.export(project,root/"preview2.png",start=10)
            self.assertEqual(again["cache_hit"],os.getenv("CUTBRIO_PREVIEW_CACHE")!="0")
            self.assertEqual((root/"preview.png").read_bytes(),(root/"preview2.png").read_bytes())
            api.edit(project,[dict(op="E05",effect="gauss",id="front")])
            self.assertEqual(len(api.inspect_project(project,id="front")["data"]["parameter_curves"]),1)

    def test_unaffected_colors(self):
        from test_color import Colour,pixels
        from PIL import ImageChops
        for tr in ("bt709","smpte2084","arib-std-b67"):
            with self.subTest(transfer=tr):
                case=Colour()
                case.setUp()
                try:
                    src=case.clip(tr)
                    api.edit(case.project,[dict(op="import",id="m",path=src),dict(op="place",id="a",asset="m",length=9)])
                    api.export(case.project,case.root/"a.png",start=4)
                    api.edit(case.project,[dict(op="fx",id="a",preset=100,start=5,length=4)])
                    api.export(case.project,case.root/"b.png",start=4)
                    self.assertIsNone(ImageChops.difference(pixels(case.root/"a.png"),pixels(case.root/"b.png")).getbbox())
                finally:case.doCleanups()

    def test_video(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            project=str(root/"movie.cutbrio")
            src=str(root/"source.mp4")
            media.ffmpeg(["-f","lavfi","-i","testsrc2=s=320x208:r=25:d=2","-f","lavfi","-i",
                          "sine=frequency=310:sample_rate=48000:duration=2","-c:v","libx264","-c:a","aac",src])
            api.create(project,320,208,25)
            api.edit(project,[dict(op="import",path=src,id="s"),dict(op="place",id="a",asset="s",length=20),
                              dict(op="place",asset="s",id="b",length=20,source=1)])
            api.export(project,root/"before.mp4")
            api.edit(project,[dict(op="fx",id="a",preset=149,start=10,length=10,source="b",instance="cross",bypass=True)])
            api.export(project,root/"off.mp4")
            self.assertEqual((root/"before.mp4").read_bytes(),(root/"off.mp4").read_bytes())
            api.edit(project,[dict(op="fx_change",id="a",instance="cross",changes=dict(bypass=False)),
                              dict(op="fx",id="b",preset=100,length=16),dict(op="fx",id="b",preset=109)])
            api.export(project,root/"after.mp4")
            info=api.verify(root/"after.mp4")
            self.assertTrue(info["decoded"] and info["tagged_sdr709"] and int(info["frames"])==40)
            self.assertIsNotNone(info["audio"])
            state=store.read(project)[1]
            one=Canvas()
            two=Canvas()
            try:
                for n in range(16):img=one.draw(state,n)
                self.assertEqual(img.tobytes(),two.draw(state,15).tobytes())
            finally:
                one.close()
                two.close()
            api.call("W03",project,dict(id="a",at=15,output=str(root/"solo.png")))
            with self.assertRaises(ValueError):
                api.edit(project,[dict(op="fx",id="b",preset=121,source="a")])


if __name__=="__main__":unittest.main()
