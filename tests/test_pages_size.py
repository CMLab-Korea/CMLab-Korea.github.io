"""Check that deployment reporting counts paths and flags growth without a limit."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from report_pages_size import report, snapshot


class PagesSizeTest(unittest.TestCase):
    def test_aliases_and_review_thresholds(self):
        with TemporaryDirectory() as directory:
            site = Path(directory)
            alias = "assets/img/gallery/old/cover.jpg"
            photo = "assets/img/gallery/event/cover.jpg"
            video = "assets/media/publications/paper-7/demo.mp4"
            files = {photo: 2_000_001, video: 25_000_001, alias: 2_000_001, ".nojekyll": 10}
            for path, size in files.items():
                target = site / path
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("wb") as stream:
                    stream.truncate(size)
            manifest = site / "data/media-migration.json"
            manifest.parent.mkdir()
            manifest.write_text(json.dumps({"legacy_paths": {alias: photo, "missing.jpg": photo}}))
            current = snapshot(site)
            current["compressed"] = None
            self.assertEqual(current["aliases"], {alias: files[alias]})
            self.assertEqual(current["categories"]["Gallery photos"], files[photo])
            self.assertEqual(current["total"], sum(files.values()) - 10 + manifest.stat().st_size)
            self.assertEqual(current["largest"][0], (video, files[video]))
            lines = report(current, {"total": 0, "aliases": {}, "large": {}}, 123)
            self.assertIn("more than 10 MB", lines)
            self.assertIn("New legacy aliases: 1", lines)
            self.assertEqual(lines.count("large new or enlarged asset"), 2)
            self.assertIn("Uploaded Pages artifact: unavailable", lines)
            self.assertNotIn("**Review:**", report(current, current, 124))
