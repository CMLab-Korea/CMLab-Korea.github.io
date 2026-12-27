"""Isolated publication-media replacements and staged output."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import quote

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import index_site_media as media
from stage_discoverability import localized_feature_card


class PublicationMediaTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = media.PAPERS / "paper-7"
        self.paper = dict(id=7, catalog_number="C1", title="Test", venue="Test Conference",
                          media_folder="paper-7", teaser="", teaser_video="")
        (self.root / self.folder).mkdir(parents=True)
        (self.root / "data").mkdir()
        root = patch.object(media, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)

    def add(self, name, content=b"media"):
        path = self.folder / name
        (self.root / path).write_bytes(content)
        return path.as_posix()

    def resolve(self, **changes):
        return media.resolve_publication_media({**self.paper, **changes}, self.root)

    def test_same_name_rename_first_add_and_optional_removal(self):
        first = self.add("image.PNG", b"old")
        self.assertEqual(self.resolve()["teaser"], first)
        self.assertEqual(self.add("image.PNG", b"new"), first)
        self.assertEqual(self.resolve(teaser=first)["teaser"], first)
        self.assertEqual((self.root / first).read_bytes(), b"new")
        renamed = (self.folder / "연구 [demo]'s cover.PNG").as_posix()
        (self.root / first).rename(self.root / renamed)
        self.assertEqual(self.resolve(teaser=first)["teaser"], renamed)
        (self.root / renamed).unlink()
        self.assertEqual(self.resolve(teaser=renamed), {"teaser": "", "teaser_video": ""})

    def test_image_video_transitions_and_poster(self):
        stale_image = (self.folder / "deleted.jpg").as_posix()
        first_video = self.add("video.MOV")
        self.assertEqual(self.resolve(teaser=stale_image), {"teaser": "", "teaser_video": first_video})
        (self.root / first_video).unlink()
        second_video = self.add("new video.MP4")
        poster = self.add("teaser.jpg")
        self.assertEqual(self.resolve(teaser_video=first_video), {"teaser": poster, "teaser_video": second_video})
        (self.root / second_video).unlink()
        self.assertEqual(self.resolve(teaser_video=second_video), {"teaser": poster, "teaser_video": ""})

    def test_explicit_preferred_external_and_ambiguous(self):
        explicit = self.add("figure2.png")
        self.add("figure1.png")
        self.assertEqual(self.resolve(teaser=explicit)["teaser"], explicit)
        with self.assertRaisesRegex(ValueError, "ambiguous teaser.*figure1.png"):
            self.resolve()
        preferred = self.add("TEASER.webp")
        self.assertEqual(self.resolve(teaser=explicit)["teaser"], preferred)
        self.add("teaser.png")
        self.assertEqual(self.resolve(teaser=preferred)["teaser"], preferred)
        with self.assertRaisesRegex(ValueError, "ambiguous teaser"):
            self.resolve(teaser=explicit)
        url = "https://example.org/poster.jpg"
        self.assertEqual(self.resolve(teaser=url)["teaser"], url)

    def test_invalid_paths_and_files(self):
        for path in ("assets/../secret.jpg", "file:///tmp/demo.jpg", "assets/media/publications/paper-8/a.jpg",
                     "assets/media/publication-previews/8.jpg", "assets/missing.jpg"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.resolve(teaser=path)
        empty = self.add("empty.jpg", b"")
        with self.assertRaisesRegex(ValueError, "empty"):
            self.resolve()
        bad = self.add("empty.jpg", b"not an image")
        with self.assertRaisesRegex(ValueError, "invalid publication media"):
            media.check_source_media({**self.paper, "teaser": bad})
        (self.root / empty).unlink()

    def test_alias_candidate_is_not_selected_and_historical_drop_is_reported(self):
        old = self.add("old.mp4")
        active = self.add("current.mp4")
        mapping = {old: active}
        self.assertEqual(media.resolve_publication_media(self.paper, self.root, mapping)["teaser_video"], active)
        media.save(self.root / "data/media-migration.json", {"legacy_paths": mapping})
        (self.root / old).unlink()
        (self.root / active).unlink()
        with patch.object(media.subprocess, "check_output", return_value=(active + "\0").encode()):
            with self.assertRaisesRegex(ValueError, "Historical media URL would disappear"):
                media.check_publication_alias_removals(self.root, "base")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools unavailable")
    def test_staging_renders_a_resolved_poster_and_stable_video(self):
        video = self.folder / "새 영상 [demo]'s.MP4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=32x32:rate=5",
                        "-t", "0.4", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(self.root / video)], check=True)
        catalog = self.root / "data/publications.json"
        media.save(catalog, [{**self.paper, "teaser": (self.folder / "deleted.png").as_posix()}])
        media.index_publication_media(stage_previews=True)
        first = media.load(catalog)[0]
        self.assertEqual(first["teaser_video"], video.as_posix())
        self.assertEqual(first["teaser"], "assets/media/publication-previews/7.jpg")
        self.assertTrue((self.root / first["teaser"]).is_file())
        self.assertIn(quote(first["teaser"]), localized_feature_card(first))
        media.index_publication_media(stage_previews=True)
        self.assertEqual(media.load(catalog)[0], first)
        poster = self.folder / "teaser.jpg"
        Image.new("RGB", (32, 32)).save(self.root / poster)
        media.index_publication_media(stage_previews=True)
        self.assertEqual(media.load(catalog)[0]["teaser"], poster.as_posix())
        (self.root / video).unlink()
        media.index_publication_media(stage_previews=True)
        self.assertEqual(media.load(catalog)[0]["teaser_video"], "")
