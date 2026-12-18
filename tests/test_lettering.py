"""End-to-end title and cue checks. Never read user's media or settings."""
import hashlib
from io import BytesIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cutbrio import api,cues,lettering
from cutbrio.raster import Canvas
from cutbrio.typeart import render_tile
from PIL import Image


class Assets(unittest.TestCase):
    def test_tiles(self):
        state=dict(width=480,height=270,fps=30,assets={})
        canvas=Canvas()
        hashes=set()
        self.assertEqual(len(api.templates()),300)
        for k in api.templates():
            item=dict(length=45,text="今天的重点",lettering=dict(template=k,style={}))
            self.assertIn(api.templates(k)["sound"],cues.BANK)
            parts=[]
            for f in (2,12,42):
                im,pos=render_tile(canvas,state,item,f)
                frame=Image.new("RGBA",(480,270))
                frame.alpha_composite(im,pos)
                if f==12:self.assertIsNotNone(frame.getbbox(),k)
                parts.append(hashlib.sha256(frame.tobytes()).digest())
            self.assertNotIn(tuple(parts),hashes,k)
            hashes.add(tuple(parts))
        self.assertLessEqual(canvas.tile_bytes,32*1024**2)
        self.assertEqual(len(hashes),300)

    def test_synth(self):
        hashes=set()
        for k in cues.BANK:
            with wave.open(BytesIO(cues.synth(k)),"rb") as f:
                self.assertEqual((f.getframerate(),f.getnchannels(),f.getsampwidth()),(48000,2,2))
                pcm=f.readframes(f.getnframes())
                self.assertTrue(any(pcm))
                hashes.add(hashlib.sha256(pcm).digest())
        self.assertEqual(len(hashes),80)

    def test_pack(self):
        with TemporaryDirectory() as tmp,patch.dict(os.environ):
            root=Path(tmp)
            os.environ.pop("CUTBRIO_SOUNDS",None)
            with patch.object(cues,"CONFIG",root/"prefs.json"),patch.object(cues,"FACTORY",root/"factory"):
                cues.FACTORY.mkdir()
                one=cues.FACTORY/"第一声.wav"
                one.write_bytes(cues.synth("S001"))
                api.sound_settings(folder=str(root/"独立目录"))
                with self.assertRaises(ValueError):api.sound_settings(folder=str(cues.FACTORY))
                src=root/"输入"
                src.mkdir()
                a=src/"提示.wav"
                a.write_bytes(cues.synth("S002"))
                self.assertEqual(len(api.sound_add(str(a))["added"]),1)
                (src/"子目录").mkdir()
                (src/"子目录"/a.name).write_bytes(cues.synth("S003"))
                (src/"相同.wav").write_bytes(one.read_bytes())
                (src/"损坏.wav").write_bytes(b"bad")
                r=api.sound_add(str(src))
                self.assertEqual([len(r[k]) for k in ("added","skipped","failed")],[1,2,1],r)
                self.assertEqual(len(api.sounds()),83)
                self.assertEqual((cues.custom()/a.name).read_bytes(),cues.synth("S002"))
                api.sound_preview(str(root/"listen.wav"),sound="第一声")
                self.assertTrue((root/"listen.wav").stat().st_size>44)
                api.sound_settings(reset=True)
                self.assertEqual(len(api.sounds()),81)
                self.assertTrue((root/"独立目录"/a.name).exists())

    def test_split(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=str(root/"cut.cutbrio")
            api.create(p,360,640,30)
            api.edit(p,[dict(op="headline",text="看这里",id="h",template="HZ008",start=0,length=42,
                             cues=[dict(sound="S009")])])
            api.export(p,str(root/"before.png"),start=22)
            api.edit(p,[dict(op="split",id="h",at=22,right="second")])
            api.export(p,str(root/"after.png"),start=22)
            self.assertEqual((root/"before.png").read_bytes(),(root/"after.png").read_bytes())
            wav=root/"cut.wav"
            api.export(p,str(wav))
            with wave.open(str(wav)) as f:
                f.setpos(22*1600)
                self.assertFalse(any(f.readframes(15*1600)))

    def test_sync(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=str(root/"check.cutbrio")
            api.create(p,320,180,30)
            api.edit(p,[dict(op="headline",text="第一个重点",id="h",template="HZ001",start=0,length=40,
                             style=dict(intro=5),cues=[dict(sound="S017",at="accent",offset=1)]),
                        dict(op="headline_save",id="h",name="brand"),
                        dict(op="headline_change",ids=["h"],start=9,length=30,cues=[]),
                        dict(op="headline_load",ids=["h"],name="brand")])
            wav=root/"audio.wav"
            api.export(p,str(wav))
            with wave.open(str(wav)) as w:
                self.assertFalse(any(w.readframes(15*1600)))
                self.assertTrue(any(w.readframes(1600)))
            for code in ("S001","S002"):
                (root/(code+".wav")).write_bytes(cues.synth(code))
            api.edit(p,[dict(op="sfx",path=str(root/"S001.wav"),start=1),
                        dict(op="sfx",sound="S002",start=9),
                        dict(op="headline_change",ids=["h"],cues=[dict(path=str(root/"S002.wav"),at="out")])])
            api.export(p,str(root/"result.mp4"))
            self.assertIsNotNone(api.verify(str(root/"result.mp4"))["audio"])

if __name__=="__main__":
    unittest.main(verbosity=2)
