"""No network, no changes to the user's Codex profile."""
from pathlib import Path
import hashlib
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cutbrio import api, native, store
from cutbrio.media import check_asset
from scripts import setup_media as setup


class Onboarding(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_missing_engine(self):
        with patch.object(native, "LIB", self.root):
            with self.assertRaisesRegex(RuntimeError, "Setup.cmd"):
                api.doctor()

    def test_resume_and_integrity(self):
        data = b"hello world"
        name = "test.zip"
        cert = {hashlib.sha256(data).hexdigest()}
        completed = self.root/(name+".parts")
        completed.mkdir()
        (completed/"0").write_bytes(data[:4])
        seen = []
        def request(url, out, interval=None, resume=False):
            if interval != "0-0":
                seen.append(interval)
                a, b = map(int, interval.split("-"))
                out.write_bytes(data[a:b+1])
            return "206", url
        with patch.dict(setup.SIZES, {name:len(data)}), patch.object(setup, "BLOCK", 4), \
                patch.dict(setup.ARCHIVES, {name:(cert, "repo", "id", "url", [])}), \
                patch.object(setup, "request", request):
            result = setup.fetch(self.root, name, False)
            self.assertEqual(result.read_bytes(), data)
            self.assertCountEqual(seen, ["4-7", "8-10"])
            result.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                setup.fetch(self.root, name, True)
            self.assertEqual(setup.fetch(self.root, name, False).read_bytes(), data)
            self.assertTrue(list(self.root.glob("*.invalid-*")))

    def test_move_and_edit(self):
        p = api.demo(self.root/"trial")["project"]
        out = self.root/"archive"
        api.call("O10", project=p, params={"output":str(out)})
        package = self.root/"test.zip"
        with zipfile.ZipFile(package, "w") as z:
            for f in out.rglob("*"):
                if f.is_file():
                    z.write(f, f.relative_to(out))
        moved = self.root/"解压 test"
        with zipfile.ZipFile(package) as z:
            z.extractall(moved)
        project = moved/"Project.cutbrio"
        f = next((moved/"media").glob("*.mp4"))
        os.utime(f, (1600000000, 1600000000))
        api.preflight(project)
        result = moved/"result.mp4"
        api.export(project, result)
        self.assertTrue(api.verify(result)["decoded"])
        # Simulate the v0.7.0 format with an external digest only.
        with store.connection(project, True) as db:
            state = json.loads(store.revision_data(db, 1))
            for asset in state["assets"].values():
                self.assertTrue(asset.pop("package_sha256"))
            db.execute("UPDATE revisions SET content=? WHERE id=1", (store.encode(state),))
        api.preflight(project)
        original = f.read_bytes()
        f.write_bytes(b"x"+original[1:])
        with self.assertRaisesRegex(ValueError, "源文件"):
            api.preflight(project)
        f.write_bytes(original)
        os.utime(f, (1600000001, 1600000001))
        (moved/"manifest.json").unlink()
        with self.assertRaisesRegex(ValueError, "源文件"):
            api.preflight(project)
        with self.assertRaisesRegex(ValueError, "源文件"):
            check_asset(dict(path=str(f), size=len(original), modified=0))


if __name__ == "__main__":
    unittest.main()
