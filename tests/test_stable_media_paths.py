"""Regression coverage for display changes and legacy URL materialization."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import index_site_media as media
from sync_publications import sync


class StableMediaPathsTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "data").mkdir()
        root_patch = patch.object(media, "ROOT", self.root)
        root_patch.start()
        self.addCleanup(root_patch.stop)

    def write(self, name, contents):
        media.save(self.root / "data" / f"{name}.json", contents)

    def read(self, name):
        return media.load(self.root / "data" / f"{name}.json")

    def test_gallery_insert_and_date_reorder_preserve_old_album(self):
        first = dict(id="old-event", catalog_number="L1", media_folder="001 [L1] Old Event",
                     date="2026-01-01", title="Old Event", title_ko="이전 행사",
                     summary="A meeting.", summary_ko="회의.", category="Seminar", location="Seoul")
        old_media = media.GALLERY / first["media_folder"] / "cover.jpg"
        (self.root / old_media).parent.mkdir(parents=True)
        (self.root / old_media).write_bytes(b"original")
        second = {**first, "id": "new-event", "date": "2026-02-01", "title": "New Event"}
        for key in ("catalog_number", "media_folder"):
            second.pop(key)
        self.write("gallery", [first, second])
        historical = "assets/img/gallery/historical/cover.jpg"
        self.write("media-migration", {"legacy_paths": {historical: old_media.as_posix()}})

        media.index_gallery_media()
        new, old = self.read("gallery")
        self.assertEqual((new["catalog_number"], new["media_folder"]), ("L2", "new-event"))
        self.assertEqual((old["catalog_number"], old["media"]), ("L1", [old_media.as_posix()]))
        self.write("gallery", [new, {**old, "date": "2026-03-01"}])
        for _ in range(2):
            media.index_gallery_media(stage_previews=True)
            media.copy_legacy_media_paths()
            old, new = self.read("gallery")
            self.assertEqual(old["media"], [old_media.as_posix()])
            self.assertEqual(new["media_folder"], "new-event")
            self.assertEqual(self.read("media-migration")["legacy_paths"], {historical: old_media.as_posix()})
            self.assertEqual((self.root / historical).read_bytes(), b"original")

    def test_publication_insert_and_acceptance_preserve_media(self):
        first = dict(id=7, type="Preprint", catalog_number="U1", venue_short="Preprint",
                     media_folder="01 Preprints and Under Review/001 [U1] Old Paper",
                     title="Old Paper", authors="Jihyong Oh", listed_on="2026-01-01")
        video = media.PAPERS / first["media_folder"] / "preview.mp4"
        (self.root / video).parent.mkdir(parents=True)
        (self.root / video).write_bytes(b"demo")
        second = {**first, "id": 8, "title": "New Paper", "catalog_number": "U2", "listed_on": "2026-02-01"}
        del second["media_folder"]
        self.write("publications", [first, second])
        self.write("news", [])
        historical = "assets/media/publications/old-paper/preview.mp4"
        self.write("media-migration", {"legacy_paths": {historical: video.as_posix()}})

        sync(self.root)
        media.index_publication_media()
        new, old = self.read("publications")
        self.assertEqual((new["id"], new["media_folder"]), (8, "paper-8"))
        self.assertEqual(old["teaser_video"], video.as_posix())
        self.write("news", [{"date": "2026-03-01", "category": "Publication", "publication_updates": [
            {"id": 7, "acceptance": {"type": "Conference", "venue": "Test Conference",
                                    "venue_short": "Test'26", "year": 2026}}]}])
        for _ in range(2):
            sync(self.root)
            media.index_publication_media()
            media.copy_legacy_media_paths()
            old = next(paper for paper in self.read("publications") if paper["id"] == 7)
            self.assertEqual((old["type"], old["catalog_number"]), ("Conference", "C1"))
            self.assertEqual(old["teaser_video"], video.as_posix())
            self.assertEqual((self.root / historical).read_bytes(), b"demo")
            self.assertEqual(self.read("media-migration")["legacy_paths"], {historical: video.as_posix()})
