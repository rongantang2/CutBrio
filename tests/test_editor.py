"""Offline integration tests. No pre-existing user media or network required."""
from array import array
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cutbrio import api
from cutbrio.media import ffmpeg


def rgb(path):
    return ffmpeg(["-i", path, "-vf", "scale=1:1,format=rgb24", "-f", "rawvideo", "pipe:1"],
                  binary=True)


class Editor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory(prefix="CutBrio 测试 ")
        cls.root = Path(cls.tmp.name)
        cls.media = str(cls.root/"实测 A.mp4")
        ffmpeg(["-f", "lavfi", "-i", "color=red:s=96x64:r=25:d=1",
                "-f", "lavfi", "-i", "color=blue:s=96x64:r=25:d=1",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
                "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a",
                "-c:v", "libx264", "-c:a", "aac", cls.media])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.p = str(self.root/(self._testMethodName+".cutbrio"))
        api.create(self.p, 96, 64, 25)
        self.ops = [dict(op="import", id="m", path=self.media),
                    dict(op="place", id="left", asset="m", length=10),
                    dict(op="place", id="right", asset="m", length=10, source=1)]
        api.edit(self.p, self.ops, expected=1)

    def change(self, *ops, **options):
        return api.edit(self.p, list(ops), **options)

    def clips(self):
        return api.inspect_project(self.p, section="clips")["data"]

    def test_cut_pixels(self):
        out = self.root/"cut.mp4"
        api.export(self.p, str(out))
        self.assertTrue(api.verify(out)["decoded"])
        pixels = rgb(out)
        self.assertEqual(len(pixels), 20*3)
        for i in range(20):
            self.assertGreater(pixels[i*3+(0 if i < 10 else 2)], 225, (i, pixels))
        for n in (9, 10, 19):
            frame = self.root/f"{n}.png"
            api.export(self.p, str(frame), start=n)
            self.assertGreater(rgb(frame)[0 if n < 10 else 2], 225)
        with self.assertRaises(FileExistsError):
            api.export(self.p, str(out))

    def test_motion_and_split(self):
        self.change(dict(op="place", asset="m", id="layer", track="V2", start=3, length=5, source=1),
                    dict(op="set", id="layer", values={"scale": 0.5}),
                    dict(op="animate", id="layer", field="x", points=[[0, -20], [4, 20]]),
                    dict(op="split", id="layer", at=5, right="rest"))
        for n in range(3, 8):
            out = self.root/f"motion-{n}.png"
            api.export(self.p, str(out), start=n)
            pixels = ffmpeg(["-i", out, "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"], binary=True)
            blue = pixels[2::3][32*96:33*96]
            left = next(i for i, value in enumerate(blue) if value > 200)
            self.assertEqual(left, 4+(n-3)*10, n)

    def test_review(self):
        out = self.root/"sheet.png"
        result = api.review(self.p, str(out), [1, 9, 10, 15, 19], columns=3, width=96)
        self.assertEqual((result["width"], result["height"]), (288, 128))
        colors = ffmpeg(["-i", out, "-vf", "scale=3:2:flags=neighbor,format=rgb24",
                         "-f", "rawvideo", "pipe:1"], binary=True)
        for i in range(5):
            self.assertGreater(colors[3*i+(0 if i<2 else 2)], 225)

    def test_audio_delay(self):
        self.change(dict(op="detach", id="left", new_id="s"),
                    dict(op="move", id="s", start=5),
                    dict(op="set", id="right", values={"audio": False}))
        wav = self.root/"sound.wav"
        api.export(self.p, str(wav))
        with wave.open(str(wav)) as audio:
            self.assertEqual((audio.getnframes(), audio.getframerate()), (38400, 48000))
            self.assertFalse(any(audio.readframes(9600)))
            self.assertGreater(max(array('h', audio.readframes(19200))), 1000)
            self.assertFalse(any(audio.readframes(9600)))

    def test_history(self):
        change = dict(op="split", id="left", at=5, right="tail")
        self.change(change, dry_run=True)
        self.assertNotIn("tail", self.clips())
        with self.assertRaises(ValueError):
            self.change(change, dict(op="move", id="right", start=4))
        self.assertNotIn("tail", self.clips())
        a = self.change(change, request="batch", expected=2)
        self.assertEqual(a, self.change(change, request="batch", expected=2))
        with self.assertRaises(ValueError):
            self.change(dict(op="undo"), expected=2)
        self.change(dict(op="undo"))
        self.assertNotIn("tail", self.clips())
        self.change(dict(op="redo"))
        self.assertAlmostEqual(self.clips()["tail"]["offset"], 0.2)
        self.change(dict(op="restore", revision=1))
        self.assertEqual(self.clips(), {})
        self.assertEqual(api.diff(self.p, 2, 3)["clips"]["added"], ["tail"])

    def test_timeline(self):
        self.change(dict(op="roll", left="left", right="right", delta=2),
                    dict(op="slip", id="right", seconds=-0.4),
                    dict(op="place", id="mid", asset="m", mode="insert", start=12, length=5),
                    dict(op="slide", id="mid", delta=-2))
        self.assertEqual([self.clips()[k]["start"] for k in ("left", "mid", "right")], [0,10,15])
        self.change(dict(op="cut", tracks=["V1"], start=3, length=4),
                    dict(op="retime", id="mid", speed=0.5, reverse=True, ripple=True))
        self.assertEqual(self.clips()["right"]["start"], 16)
        out = api.export(self.p, str(self.root/"speed.mp4"), start=2, length=16, preview=True)
        self.assertEqual(int(out["frames"]), 16)
        self.change(dict(op="track", id="V1", locked=True))
        with self.assertRaises(ValueError):
            self.change(dict(op="remove", id="right"))

    def test_jpeg_mp3_wav(self):
        jpg, mp3, wav = (str(self.root/("file."+ext)) for ext in ("jpg", "mp3", "wav"))
        ffmpeg(["-i", self.media, "-frames:v", 1, "-update", 1, jpg])
        ffmpeg(["-i", self.media, "-vn", "-c:a", "libmp3lame", mp3])
        api.read_source(mp3, wav, start=0.2, seconds=1)
        ops = []
        for asset, path, track in (("J", jpg, "V2"), ("M", mp3, "A1"), ("W", wav, "A2")):
            ops.extend([dict(op="import", id=asset, path=path),
                        dict(op="place", asset=asset, track=track, length=10)])
        self.change(*ops)
        self.assertEqual(api.preflight(self.p)["assets"], 4)
        self.assertEqual(api.export(self.p, str(self.root/"mix.mp4"))["audio"], "aac")

    def test_still_and_captions(self):
        pic = str(self.root/"image.png")
        api.read_source(self.media, pic, start=1.2)
        sub = self.root/"sub.srt"
        sub.write_text("1\n00:00:00,200 --> 00:00:00,400\n测试\n", encoding="utf-8")
        self.change(dict(op="import", id="still", path=pic),
                    dict(op="place", id="top", asset="still", track="V2", length=8),
                    dict(op="subtitles", path=str(sub)))
        self.assertGreater(rgb(api.export(self.p, str(self.root/"still.png"))["path"])[2], 225)
        output = self.root/"export.srt"
        api.export(self.p, str(output))
        self.assertEqual(output.read_text(encoding="utf-8-sig"), sub.read_text(encoding="utf-8"))
        for n in (4, 5, 9, 10):
            frame = self.root/f"sub-{n}.png"
            api.export(self.p, str(frame), start=n)
            pixels = ffmpeg(["-i", frame, "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"], binary=True)
            # Neither the red nor blue background contains bright green.
            self.assertEqual(max(pixels[1::3]) > 150, 5 <= n < 10)

    def test_effects(self):
        ops = [dict(op="effects", id="left", chain=[{"name": name} for name in api.EFFECTS]),
               dict(op="set", id="left", values={"mask": "ellipse", "pixelate": 4}),
               dict(op="dissolve", id="right", frames=3)]
        for k in api.ANIMATED:
            ops.append(dict(op="animate", id="left", field=k, points=[[0, 0.5], [9, 1]]))
        self.change(*ops)
        api.export(self.p, str(self.root/"effects.mp4"))

    def test_mcp(self):
        launch = [str(ROOT/"CutBrio.exe")] if (ROOT/"CutBrio.exe").exists() else [
            sys.executable, "-I", "-B", str(ROOT/"app.py")]
        steps = [("initialize", {"protocolVersion": "2025-06-18"}), ("tools/list", {}),
                 ("tools/call", {"name": "cutbrio_export", "arguments": {
                     "project": self.p, "start": 11, "output": str(self.root/"MCP 预览.png")}})]
        requests = [dict(jsonrpc="2.0", method=m, id=i, params=p) for i, (m,p) in enumerate(steps)]
        requests.insert(1, dict(jsonrpc="2.0", method="notifications/initialized"))
        proc = subprocess.run(launch+["mcp"], capture_output=True, cwd=self.root, timeout=30,
                              input="".join(json.dumps(r, ensure_ascii=False)+"\n" for r in requests).encode())
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line)["result"] for line in proc.stdout.splitlines()]
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(rows[1]["tools"]), len(api.COMMANDS))
        self.assertFalse(rows[2]["isError"], rows[2]["content"][0])
        self.assertEqual(rows[2]["content"][1]["type"], "image")


if __name__ == "__main__":
    unittest.main(verbosity=2)
