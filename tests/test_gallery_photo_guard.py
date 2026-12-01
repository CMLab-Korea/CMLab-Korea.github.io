from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
import sys
import unittest

from PIL import Image
from PIL.PngImagePlugin import PngInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gallery_photo_guard import evaluate, inspect, system_file


class GalleryPhotoGuardTest(unittest.TestCase):
    def image(self, format, **kwargs):
        out = BytesIO()
        Image.new("RGB", (5, 4)).save(out, format, **kwargs)
        return out.getvalue()

    def test_safe_small_images(self):
        for suffix, format in ((".jpg", "JPEG"), (".webp", "WEBP"), (".png", "PNG")):
            self.assertEqual(inspect(self.image(format), suffix), (set(), False))

    def test_small_jpeg_with_exif(self):
        exif = Image.Exif()
        exif[315] = "Synthetic author"
        exif[274] = 6
        markers, oversize = inspect(self.image("JPEG", exif=exif), ".jpg")
        self.assertFalse(oversize)
        self.assertTrue({"EXIF", "Orientation"} <= markers)

    def test_small_webp_with_xmp(self):
        markers, _ = inspect(self.image("WEBP", xmp=b"<xmp>synthetic</xmp>"), ".webp")
        self.assertIn("WebP ancillary metadata", markers)

    def test_png_text_flagged(self):
        info = PngInfo()
        info.add_text("Author", "Synthetic author")
        markers, _ = inspect(self.image("PNG", pnginfo=info), ".png")
        self.assertIn("PNG ancillary metadata", markers)

    def test_os_x_sidecar(self):
        self.assertTrue(system_file("assets/img/gallery/event/._one.jpg"))
        self.assertFalse(system_file("assets/img/gallery/event/one.jpg"))

    def test_identical_bytes_and_directory_normalization(self):
        existing = "assets/img/gallery/café/one.jpg"
        incoming = "assets/img/gallery/cafe\u0301/two.jpg"
        image = self.image("JPEG")
        output = StringIO()
        with redirect_stdout(output):
            status = evaluate([incoming], lambda _: image, [existing, incoming])
        self.assertEqual(status, 1)
        self.assertIn("filename or directory collision: 1", output.getvalue())
        self.assertIn("identical content: 1", output.getvalue())
