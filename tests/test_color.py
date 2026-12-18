"""Offline colour, routing and random-access regression tests."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from PIL import Image, ImageChops, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cutbrio import api, color, media, render, store


def pixels(path):
    with Image.open(path) as im:
        return im.convert("RGB")


class Colour(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="CutBrio 色彩 ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root/"test.cutbrio"
        api.create(self.project, 128, 72, 25)

    def clip(self, transfer="bt709", fps=25, rng="tv", duration=0.4):
        hdr = transfer in color.HDR
        src = self.root/(transfer+".mp4")
        fmt = "yuv420p10le" if hdr else "yuv420p"
        space,prim = ("bt2020nc","bt2020") if hdr else ("bt709","bt709")
        media.ffmpeg(["-f","lavfi","-i",f"testsrc2=size=128x72:rate={fps}:d={duration}",
                      "-vf", f"format={fmt},setparams=range={rng}:colorspace={space}:color_primaries={prim}:color_trc={transfer}",
                      "-color_range",rng,"-color_trc",transfer,
                      "-colorspace","bt2020nc" if hdr else "bt709",
                      "-color_primaries","bt2020" if hdr else "bt709","-c:v","libx264","-crf",8,src])
        self.assertEqual(media.probe(src)["color"]["color_transfer"],transfer)
        return str(src)

    def test_ambiguous_transfer(self):
        stream = dict(color_space="bt2020nc",pix_fmt="yuv420p10le")
        self.assertEqual(color.describe(stream)["dynamic_range"],"unknown")
        c = color.describe(stream,"smpte2084")
        self.assertEqual(c["dynamic_range"],"PQ")
        self.assertIsNone(c["color_transfer"])
        self.assertEqual(c["effective"]["color_transfer"],"smpte2084")

    def place(self, src, offset=0):
        api.edit(self.project, [dict(op="import",id="m",path=src),
                                dict(op="place",asset="m",id="v",source=offset)])
        return store.read(self.project)[1]

    def test_import_and_legacy(self):
        src = self.clip("arib-std-b67")
        with patch.object(color,"gpu",side_effect=AssertionError("GPU during import")), \
             patch.object(media,"ffmpeg",side_effect=AssertionError("Transcode during import")):
            a = self.place(src)["assets"]["m"]
        self.assertEqual(a["color"]["bit_depth"],10)
        expected = a.pop("color")
        self.assertEqual(color.info(a),expected)
        self.assertNotIn("color",a)
        self.assertEqual(len(list(self.root.glob("*.mp4"))),1)

    def test_dolby_guard(self):
        dv = dict(dv_profile=8,bl_present_flag=1,dv_bl_signal_compatibility_id=4,rpu_present_flag=1)
        stream = dict(pix_fmt="yuv420p10le",color_transfer="arib-std-b67",color_space="bt2020nc",
                      color_primaries="bt2020",side_data_list=[dv,dict(rotation=-90)])
        a = dict(color=color.describe(stream),path="test.mov",width=3840,height=2160)
        self.assertEqual(color.dimensions(a),(2160,3840))
        with patch.object(color,"gpu",return_value=False):
            self.assertEqual(color.report(a)["dolby_vision"],"compatible base only")
        with patch.object(color,"gpu",return_value=True), patch.dict(os.environ,CUTBRIO_COLOR="auto"):
            self.assertEqual(color.report(a)["dolby_vision"],"compatible base only")
            self.assertEqual(color.report(a)["profile"],color.PROFILE)
            self.assertTrue(any("apply_dolbyvision=false" in f for f in color.filters(a)))
            os.environ["CUTBRIO_COLOR"] = "dynamic"
            self.assertTrue(any("apply_dolbyvision=true" in f for f in color.filters(a)))
            self.assertEqual(color.report(a)["profile"],"dynamic")
        dv["dv_profile"] = 5
        with self.assertRaises(ValueError):
            color.filters(dict(a,color=color.describe(stream)))

    def test_hdr_roundtrip(self):
        for trc in color.HDR:
            with self.subTest(trc=trc), patch.dict(os.environ,CUTBRIO_COLOR="cpu"):
                src = self.clip(trc)
                out = self.root/(trc+"-709.mp4")
                frame = self.root/(trc+".png")
                a = media.read_source(src,out,seconds=0.2)
                self.assertTrue(color.tagged_sdr(a))
                self.assertEqual(a["conversion"]["input"],color.HDR[trc])
                self.assertEqual(a["conversion"]["engine"],"zscale")
                self.assertEqual(a["conversion"]["profile"],color.PROFILE)
                self.assertEqual(color.report(a)["engine"],"SDR")
                media.read_source(src,frame,max_side=64)
                self.assertEqual(pixels(frame).size,(64,36))
                self.assertTrue(api.verify(out)["tagged_sdr709"])
                before = media.ffmpeg(["-i",src,"-frames:v",1,"-vf","format=rgb24",
                                       "-f","rawvideo","pipe:1"],binary=True)
                changed = ImageChops.difference(Image.frombytes("RGB",(128,72),before).resize((64,36)),pixels(frame))
                self.assertGreater(sum(ImageStat.Stat(changed).mean),10)

    def test_sdr_ranges(self):
        for rng in ("pc","tv"):
            with self.subTest(rng=rng):
                src = self.root/(rng+".mp4")
                media.ffmpeg(["-f","lavfi","-i","nullsrc=s=128x72:r=25:d=0.2",
                              "-vf",("geq=lum='if(lt(X,64),0,255)':cb=128:cr=128" if rng=="pc" else
                              "geq=lum='if(lt(X,64),16,235)':cb=128:cr=128") +
                              f",setparams=range={rng}:color_trc=bt709:colorspace=bt709:color_primaries=bt709",
                              *color.TAGS[:-2],"-color_range",rng,"-c:v","libx264","-crf",0,src])
                out = self.root/(rng+".png")
                self.assertEqual(media.probe(src)["color"]["color_range"],rng)
                media.read_source(src,out)
                im = pixels(out)
                self.assertLess(max(im.getpixel((25,32))),4)
                self.assertGreater(min(im.getpixel((95,32))),250)

    def test_timeline_proxy_and_advanced(self):
        src = self.clip("arib-std-b67")
        self.place(src)
        out = self.root/"sdr.mp4"
        api.export(self.project,out)
        self.assertTrue(api.verify(out)["tagged_sdr709"])
        proxy = api.call("A17",self.project,dict(asset="m",size=64))
        self.assertEqual(color.report(proxy)["engine"],"SDR")
        expected = self.root/"expected.png"
        actual = self.root/"actual.png"
        api.export(self.project,expected)
        api.call("A18",self.project,dict(asset="m",path=proxy["path"]))
        linked = store.read(self.project)[1]["assets"]["m"]
        self.assertIs(color.preview_asset(linked),linked["proxy"])
        linked["proxy"].pop("proxy_profile")
        self.assertIs(color.preview_asset(linked),linked)
        linked["proxy"]["proxy_profile"] = "CutBrio/dynamic/HLG"
        self.assertIs(color.preview_asset(linked),linked)
        api.export(self.project,actual,preview=True)
        diff = ImageStat.Stat(ImageChops.difference(pixels(expected),pixels(actual))).mean
        self.assertLess(max(diff),35)
        api.call("L01",self.project,dict(kind="shape",id="shape",track="V2",length=3))
        advanced = self.root/"adv.png"
        api.export(self.project,advanced)
        diff = ImageStat.Stat(ImageChops.difference(pixels(expected),pixels(advanced))).mean
        self.assertLess(max(diff),4)

    def test_gpu_failed_during_render(self):
        src = self.clip("smpte2084")
        self.place(src)
        run = media.run
        failures = []
        def fail_gpu(name,args,*others,**kwargs):
            if name=="ffmpeg" and "-filter_hw_device" in args:
                # A driver can die after the encoder has created a partial output.
                failures.append(Path(args[-1]))
                failures[-1].write_bytes(b"incomplete")
                raise color.GPUError("driver lost")
            return run(name,args,*others,**kwargs)
        with patch.dict(os.environ,CUTBRIO_COLOR="auto"), patch.object(color,"_vulkan",return_value=True), \
             patch.object(media,"run",side_effect=fail_gpu):
            out = media.read_source(src,self.root/"retry.png")
            self.assertEqual(out["conversion"]["backend"],"CPU")
            self.assertEqual(out["conversion"]["profile"],color.PROFILE)
            out = api.export(self.project,self.root/"retry.mp4")
            self.assertEqual(out["color_fallback"],"cpu")
            self.assertTrue(color.gpu())
            self.assertEqual(len(failures),2)
            self.assertFalse(any(p.exists() for p in failures))
            self.assertTrue(api.verify(out["path"])["tagged_sdr709"])

    def test_transfer_ramps(self):
        # First band is neutral. The rest span hue, luma and out-of-gamut values.
        source = ("nullsrc=s=512x128,format=yuv444p10le,geq=lum='64+876*X/W':"
                  "cb='if(lt(Y,16),512,512+300*cos(Y))':cr='if(lt(Y,16),512,512+300*sin(Y))'")
        def ramp(asset, backend):
            with patch.dict(os.environ,CUTBRIO_COLOR=backend):
                vf = color.filters(asset)
                raw = media.ffmpeg([*color.device_args(vf),"-f","lavfi","-i",source,"-vf",",".join(vf),
                                    "-frames:v",1,"-pix_fmt","rgb24","-f","rawvideo","pipe:1"],binary=True)
                return Image.frombytes("RGB",(512,128),raw)
        for trc,mid in (("smpte2084",75),("arib-std-b67",106)):
            with self.subTest(trc=trc):
                c = color.describe(dict(color_space="bt2020nc",color_primaries="bt2020",color_transfer=trc,
                                        color_range="tv",pix_fmt="yuv444p10le"))
                a = dict(color=c)
                cpu = ramp(a,"cpu")
                line = [cpu.getpixel((x,1)) for x in range(512)]
                self.assertLessEqual(max(line[0]),1)
                self.assertGreaterEqual(min(line[-1]),252)
                self.assertAlmostEqual(line[256][0],mid,delta=2)
                self.assertTrue(all(max(p)-min(p)<=2 for p in line))
                self.assertTrue(all(v[0]>=u[0]-1 for u,v in zip(line,line[1:])))
                auto = ramp(a,"auto")
                delta = ImageStat.Stat(ImageChops.difference(cpu,auto))
                self.assertLessEqual(max(hi for lo,hi in delta.extrema),2)
                self.assertLess(max(delta.mean),.2)

    def test_seek_matches_linear(self):
        src = self.clip(fps=50,duration=5)
        s = self.place(src,offset=.083)
        c = render.picture_window(s["clips"]["v"],99,100,25)
        self.assertGreater(c["offset"],3.5)
        self.assertEqual((c["_lead"], c["_limit"]),(2,1))
        api.edit(self.project,[dict(op="animate",id="v",field="x",points=[[0,0],[110,15]])])
        fast, slow = self.root/"seek.png", self.root/"linear.png"
        api.export(self.project,fast,start=99)
        with patch.object(render,"picture_window",side_effect=lambda c,*a:dict(c,_limit=c["length"])):
            api.export(self.project,slow,start=99)
        self.assertIsNone(ImageChops.difference(pixels(fast),pixels(slow)).getbbox())
        api.review(self.project,self.root/"sparse.png",[0,99],columns=2,width=128)
        self.assertIsNone(ImageChops.difference(pixels(self.root/"sparse.png").crop((128,0,256,72)),
                                                pixels(fast)).getbbox())


if __name__ == "__main__":
    unittest.main(verbosity=2)
