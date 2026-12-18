"""No external media tools are available to any of these synthetic tests."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cutbrio import api, media, native


class Engine(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="CutBrio 内核 ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for guard in (patch.dict(os.environ, PATH="", CUTBRIO_FFMPEG_DIR=str(self.root)),
                      patch.object(subprocess, "Popen", side_effect=AssertionError("external process"))):
            guard.start()
            self.addCleanup(guard.stop)

    def test_in_process(self):
        self.assertEqual(api.doctor()["backend"], "in-process")
        self.assertFalse(list(native.LIB.glob("*.exe")))
        self.assertTrue(any("libx264" in item for item in native.capabilities("encoders")))
        self.assertTrue(any("lut3d" in item for item in native.capabilities("filters")))
        src = self.root / "彩色样片.mp4"
        media.ffmpeg(["-f","lavfi","-i","testsrc2=s=192x108:r=25:d=0.6",
                      "-f","lavfi","-i","sine=duration=0.6","-c:v","libx264","-c:a","aac",src])
        self.assertEqual(media.probe(src)["frames"],"15")
        project = self.root / "内核.cutbrio"
        api.create(project,192,108,25)
        api.edit(project, [dict(op="import",path=str(src),id="m"),
                           dict(op="place",asset="m",id="v",length=15),
                           dict(op="title",text="测试",start=0,length=10)])
        old = Path.cwd()
        with patch.dict(os.environ, TMP=str(self.root)):
            a = api.export(project,self.root / "样片.mp4")
        self.assertEqual(Path.cwd(),old)
        self.assertTrue(api.verify(a["path"])["tagged_sdr709"])
        api.edit(project,[dict(op="L01",id="layer",kind="shape",track="V2",start=0,length=10)])
        b = api.export(project,self.root/"合成.mov")
        self.assertEqual(int(b["frames"]),15)

    def test_repeat_after_failure(self):
        with self.assertRaises(ValueError):
            media.ffmpeg(["-i",self.root / "missing.mov","-f","null","-"])
        for n in range(12):
            color = "blue" if n % 2 else "red"
            raw = media.ffmpeg(["-f","lavfi","-i",f"color={color}:s=64x32:r=1:d=1",
                                "-pix_fmt","rgb24","-f","rawvideo","pipe:1"],binary=True)
            self.assertEqual(len(raw),64*32*3)
            self.assertGreater(raw[2 if n%2 else 0],240)

    def test_cancel_and_reopen(self):
        src = self.root/"cancel.mp4"
        with self.assertRaises(InterruptedError):
            with media.output_file(src, {".mp4"}) as tmp:
                native.render(["-hide_banner","-nostdin","-loglevel","error","-n","-f","lavfi","-i",
                               "testsrc2=s=320x180:r=30:d=60","-c:v","libx264",tmp],
                              cancelled=lambda: True)
        self.assertFalse(src.exists())
        self.assertFalse(list(self.root.glob("*.partial.mp4")))
        media.ffmpeg(["-f","lavfi","-i","color=blue:s=64x32:d=0.2","-c:v","libx264",src])
        self.assertEqual(media.probe(src)["frames"],"5")

    def test_parallel_layers(self):
        args = ["-hide_banner", "-nostdin", "-v", "error", "-f", "lavfi", "-i"]
        end = ["-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
        with native.Session(args+["color=blue:s=64x32:r=25:d=10"]+end) as a, \
             native.Session(args+["color=red:s=64x32:r=25:d=10"]+end) as b:
            a.start()
            b.start()
            self.assertGreater(a.reader.read(64*32*3)[2], 240)
            self.assertGreater(b.reader.read(64*32*3)[0], 240)
        self.assertFalse(Path(b.folder.name).exists())

    def test_rotated_input(self):
        src, rotated = self.root/"input.mp4", self.root/"rotated.mp4"
        media.ffmpeg(["-f","lavfi","-i","testsrc2=s=64x32:r=25:d=0.4","-c:v","libx264",src])
        media.ffmpeg(["-display_rotation","90","-i",src,"-c","copy",rotated])
        self.assertEqual(abs(media.probe(rotated)["color"]["rotation"]),90)


if __name__ == "__main__":
    unittest.main(verbosity=2)
