"""Observable output checks beyond one successful dispatch per design number."""
from array import array
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import wave

sys.path.insert(0,str(Path(__file__).parent))
from test_catalog import fixture,api,call,store,ROOT,Image,ffmpeg


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = TemporaryDirectory(prefix="CutBrio 结果 ")
        cls.old = Path.cwd()
        os.chdir(cls.folder.name)
        fixture()

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls.old)
        cls.folder.cleanup()

    def setUp(self):
        self.p = self._testMethodName+".cutbrio"
        shutil.copyfile("base.cutbrio",self.p)

    def run_id(self,code,**params):
        return call(code,self.p,params)

    def pixel(self,n,x=48,y=30):
        return self.run_id("Y10",at=n,x=x,y=y)["rgb"]

    def test_draft(self):
        params = dict(operations=[dict(op="F01",id="a",params={"color":"00FF00"})])
        tmp = self.run_id("B04",**params)["token"]
        self.assertEqual(store.read(self.p)[0],3)
        args = dict(at=3,output="proposal.png")
        call("W01",self.p,args,draft=tmp)
        with Image.open("proposal.png") as im:
            self.assertEqual(im.getpixel((48,25))[:3],(0,255,0))
        self.run_id("B05",token=tmp)
        self.assertEqual(self.pixel(3,48,25),(0,255,0))
        tmp = self.run_id("B04",**params)["token"]
        self.run_id("Q18",id="another",at=0)
        with self.assertRaises(ValueError):
            self.run_id("B05",token=tmp)

    def test_routing(self):
        def level(file):
            self.run_id("O03",output=file,tracks=["A1"],length=8)
            with wave.open(file) as w:
                return max(array("h",w.readframes(w.getnframes())))
        peak = level("normal.wav")
        self.run_id("U07",id="bus",name="Mix")
        self.run_id("U08",id="A1",bus="bus")
        self.run_id("U02",id="bus",gain=-6)
        self.assertAlmostEqual(level("quiet.wav")/peak,10**(-6/20),places=3)
        with self.assertRaises(ValueError):
            self.run_id("U08",id="bus",bus="bus")
        self.run_id("U09",id="A1",bus="master",gain=-6)
        self.assertAlmostEqual(level("sent.wav")/peak,2*10**(-6/20),places=3)

    def test_proxy(self):
        one = self.run_id("A17",asset="m",size=64)
        two = self.run_id("A17",asset="m",size=64)
        self.run_id("A18",asset="m",path=one["path"])
        result = self.run_id("A19",assets=["m"])
        self.assertEqual(result["reclaimed"],two["size"])
        self.assertTrue(Path(one["path"]).exists())
        self.assertTrue(Path("source.mp4").exists())

    def test_link_and_streams(self):
        self.run_id("D08",ids=["a","voice"],id="linked")
        result = self.run_id("C07",id="a",at=5)
        self.assertEqual(len(result["results"][0]["clips"]),2)
        self.run_id("Q17",streams={"V1":0,"A1":1},asset="m",start=20,length=5)
        self.assertEqual(len(self.run_id("Q06",at=22)["data"]),2)

    def test_layers_mask_and_alpha(self):
        api.create("alpha.cutbrio",96,64,25)
        self.p = "alpha.cutbrio"
        self.run_id("L01",kind="shape",id="shape",track="V1",length=3)
        self.run_id("H02",shape="rect",id="box",layer="shape",size=[32,20],center=[48,32])
        self.run_id("H07",id="box",fill="FF0000")
        self.assertEqual(self.pixel(0,48,32),(255,0,0))
        self.assertEqual(self.pixel(0,10,10),(0,0,0))
        self.run_id("O06",output="real.mov")
        data = ffmpeg(["-i","real.mov","-frames:v",1,"-vf","alphaextract,format=gray",
                       "-f","rawvideo","pipe:1"],binary=True)
        self.assertLess(data[0],10)
        self.assertGreater(data[32*96+48],240)
        self.run_id("L01",kind="adjustment",id="adj",track="V2",length=3)
        self.run_id("L18",id="adj",targets=["shape"])
        self.run_id("F01",id="adj",params={"color":"00FF00"})
        self.assertEqual(self.pixel(0,48,32),(0,255,0))
        self.assertEqual(self.pixel(0,10,10),(0,0,0))

    def test_nested_and_curves(self):
        self.run_id("F01",id="a",params=dict(color="FF0000"))
        self.run_id("K09",id="a",field="x",at=0,mode="hold")
        self.assertEqual(self.run_id("K02",id="a",field="x",at=5)["data"],0)
        self.run_id("L15",ids=["a","b"],id="sub",sequence="inner")
        self.assertEqual(self.pixel(1,48,20),(255,0,0))
        self.run_id("O02",output="nested.mp4")
        self.assertTrue(api.verify("nested.mp4")["decoded"])
        self.run_id("L17",id="sub",tracks={"V1":"V1"})
        self.assertEqual(self.pixel(1,48,20),(255,0,0))

    def test_archive_and_cache(self):
        self.run_id("Y07",id="a",params={"path":str(Path("test.cube").resolve())})
        self.run_id("O10",output="pack")
        Path("pack").rename("portable")
        manifest = json.loads(Path("portable/manifest.json").read_text(encoding="utf8"))
        self.assertIn("m",manifest)
        self.assertNotIn("other",manifest)
        p = "portable/Project.cutbrio"
        call("Q18",p,dict(id="point",at=3))
        Path("portable").rename("relocated")
        self.assertTrue(api.export("relocated/Project.cutbrio","relocated.png",start=3))

    def test_mcp_numbered(self):
        command = [str(ROOT/"CutBrio.exe")] if (ROOT/"CutBrio.exe").exists() else [
            sys.executable,"-I","-B",str(ROOT/"app.py")]
        reqs = [dict(jsonrpc="2.0",id=i,method="tools/call",params={"name":name,"arguments":args})
                for i,(name,args) in enumerate([
                   ("cutbrio_catalog",dict(code="F01")),
                   ("cutbrio_call",dict(code="F01",project=str(Path(self.p).resolve()),
                                     params={"id":"a","params":{"color":"FF0000"}})),
                   ("cutbrio_call",dict(code="W01",project=str(Path(self.p).resolve()),
                                     params={"at":3,"output":str(Path("编号.png").resolve())}))])]
        proc = subprocess.run(command+["mcp"],input="".join(json.dumps(q)+"\n" for q in reqs).encode(),
                              capture_output=True,check=True,timeout=30)
        rows = [json.loads(line)["result"] for line in proc.stdout.splitlines()]
        self.assertTrue(all(not row["isError"] for row in rows))
        self.assertEqual(rows[-1]["content"][1]["type"],"image")


if __name__=="__main__":
    unittest.main(verbosity=2)
