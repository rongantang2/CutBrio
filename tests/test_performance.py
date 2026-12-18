"""Regression coverage for accelerated operations, using generated media only."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cutbrio import api, color, media, performance, render, store


class Performance(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="CutBrio speed ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "p.cutbrio"
        self.src = self.root / "s.mp4"
        media.ffmpeg(["-f", "lavfi", "-i", "testsrc2=s=160x96:r=50:d=4",
                      "-f", "lavfi", "-i", "sine=duration=4", "-c:v", "libx264", "-c:a", "aac",
                      "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", self.src])
        api.create(self.project, 160, 96, 25)
        api.edit(self.project, [dict(op="import", path=str(self.src), id="m"),
                                dict(op="place", asset="m", id="v", length=100)])
        env = patch.dict(os.environ, CUTBRIO_PREVIEW_CACHE="1")
        env.start()
        self.addCleanup(env.stop)

    def test_cache_identity(self):
        api.edit(self.project, [dict(op="title", text="first", id="t", start=0, length=20)])
        def frame(name):
            return api.export(self.project, self.root / name, start=8, preview=True)
        a = frame("a.png")
        self.assertFalse(a["cache_hit"])
        a["color"]["rotation"] = 90
        b = frame("b.png")
        self.assertTrue(b["cache_hit"])
        self.assertNotEqual(b["color"]["rotation"], 90)
        with self.assertRaises(FileExistsError):
            frame("b.png")
        api.edit(self.project, [dict(op="text", id="t", value="second")])
        self.assertFalse(frame("c.png")["cache_hit"])
        self.assertNotEqual((self.root/"a.png").read_bytes(), (self.root/"c.png").read_bytes())
        api.edit(self.project, [dict(op="title", text="later", start=70, length=10)])
        self.assertTrue(frame("d.png")["cache_hit"])
        os.utime(self.src, ns=(self.src.stat().st_atime_ns, self.src.stat().st_mtime_ns+2000000000))
        with self.assertRaises(ValueError):
            frame("stale.png")
        self.assertNotEqual(media.source_info(self.src)["modified"], store.read(self.project)[1]["assets"]["m"]["modified"])

    def test_budget(self):
        cache = performance.PreviewCache(4)
        path = self.root/"data"
        path.write_bytes(b"ab")
        for key in ("a", "b", "a", "c"):
            cache.put(key, path, {})
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.used, 4)
        cache.put("huge", self.src, {})
        self.assertIsNone(cache.get("huge"))

    def test_contiguous_edits(self):
        api.edit(self.project, [dict(op="split", id="v", at=25, right="b"),
                                dict(op="split", id="b", at=62, right="c"),
                                dict(op="set", id="b", values={"mirror": True}),
                                dict(op="title", text="cuts", start=15, length=60)])
        s = store.read(self.project)[1]
        args = render.graph(s, 0, 100, self.root, True, True, False, encode=True)
        self.assertEqual(args.count("-i"), 3)
        self.assertIn("concat=n=3", (self.root/"timeline.txt").read_text(encoding="utf-8"))
        for label, start, length in [("all", 0, 100), ("part", 17, 60)]:
            a, b = (self.root / (label+x+".mp4") for x in ("a", "b"))
            self.assertFalse(api.export(self.project, a, start, length)["cache_hit"])
            with patch.object(performance, "base_length", return_value=0):
                api.export(self.project, b, start, length)
            self.assertEqual(a.read_bytes(), b.read_bytes())
        api.edit(self.project, [dict(op="set", id="b", values={"opacity": .5})])
        render.graph(store.read(self.project)[1], 0, 100, self.root, True, True, False)
        self.assertIn("overlay=", (self.root/"timeline.txt").read_text(encoding="utf-8"))

    def test_append_invalidation(self):
        result = api.edit(self.project, [
            dict(op="place", asset="m", length=7, id="a"),
            dict(op="place", asset="m", track="V2", length=8),
            dict(op="place", asset="m", length=9, id="b"),
            dict(op="trim", id="b", stop=110),
            dict(op="place", asset="m", length=8)])
        self.assertEqual([result["results"][i]["start"] for i in (0, 1, 2, 4)], [100, 0, 107, 110])

    def test_decoder_retry(self):
        run = media.run
        def fail(name, args, *others, **kwargs):
            if "-hwaccel" in args:
                Path(args[-1]).write_bytes(b"partial")
                raise color.GPUError("no device")
            return run(name, args, *others, **kwargs)
        with patch.object(performance, "use_nvdec", side_effect=lambda *a: not color._cpu_only.get()), \
                patch.object(media, "run", side_effect=fail):
            result = api.export(self.project, self.root/"retry.mp4")
        self.assertEqual((result["decoder"], result["color_fallback"]), ("cpu", "cpu"))
        self.assertFalse(list(self.root.glob("*.partial.*")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
