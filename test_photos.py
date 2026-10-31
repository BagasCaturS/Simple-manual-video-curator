import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

import photos

try:
    import numpy as np
except ImportError:
    np = None

try:
    import rawpy
except ImportError:
    rawpy = None

app = QApplication.instance() or QApplication([])


def jpeg_bytes(width, height):
    image = QImage(width, height, QImage.Format_RGB32)
    image.fill(Qt.red)
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "JPEG")
    return bytes(buffer.data())


class FakeRaw:
    def __init__(self, thumb, rgb):
        self.sizes = SimpleNamespace(width=6000, height=4000)
        self._thumb = thumb
        self.postprocess = Mock(return_value=rgb)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def extract_thumb(self):
        if isinstance(self._thumb, Exception):
            raise self._thumb
        return self._thumb


class PhotosTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def test_regular_image_loads_with_size(self):
        path = self.root / "p.png"
        image = QImage(8, 6, QImage.Format_RGB32)
        image.fill(Qt.red)
        self.assertTrue(image.save(str(path)))

        loaded, size = photos.load(path)

        self.assertEqual((loaded.width(), loaded.height()), (8, 6))
        self.assertEqual((size.width(), size.height()), (8, 6))

    def test_broken_image_raises(self):
        path = self.root / "bad.jpg"
        path.write_bytes(b"x")
        with self.assertRaises(ValueError):
            photos.load(path)

    def test_broken_raw_raises(self):
        path = self.root / "bad.dng"
        path.write_bytes(b"x")
        with self.assertRaises(ValueError):
            photos.load(path)

    @unittest.skipUnless(rawpy and np, "rawpy and numpy are not installed")
    def test_raw_prefers_large_embedded_preview(self):
        rgb = np.zeros((400, 600, 3), dtype=np.uint8)
        fake = FakeRaw(SimpleNamespace(data=jpeg_bytes(1200, 800)), rgb)

        with patch("rawpy.imread", return_value=fake):
            image, size = photos.load(self.root / "p.cr3")

        self.assertEqual((image.width(), image.height()), (1200, 800))
        self.assertEqual((size.width(), size.height()), (6000, 4000))
        fake.postprocess.assert_not_called()

    @unittest.skipUnless(rawpy and np, "rawpy and numpy are not installed")
    def test_raw_preview_is_capped(self):
        rgb = np.zeros((400, 600, 3), dtype=np.uint8)
        fake = FakeRaw(SimpleNamespace(data=jpeg_bytes(5000, 100)), rgb)

        with patch("rawpy.imread", return_value=fake):
            image, _ = photos.load(self.root / "p.cr2")

        self.assertEqual(image.width(), photos.MAX_PREVIEW_EDGE)
        self.assertLess(image.height(), 100)
        fake.postprocess.assert_not_called()

    @unittest.skipUnless(rawpy and np, "rawpy and numpy are not installed")
    def test_raw_falls_back_when_preview_missing_or_small(self):
        rgb = np.zeros((400, 600, 3), dtype=np.uint8)
        cases = {
            "missing": Exception("no thumb"),
            "small": SimpleNamespace(data=jpeg_bytes(8, 6)),
        }
        for label, thumb in cases.items():
            with self.subTest(label):
                fake = FakeRaw(thumb, rgb)
                with patch("rawpy.imread", return_value=fake):
                    image, size = photos.load(self.root / "p.nef")

                self.assertEqual((image.width(), image.height()), (600, 400))
                self.assertEqual((size.width(), size.height()), (6000, 4000))
                fake.postprocess.assert_called_once_with(
                    half_size=True, use_camera_wb=True
                )

    @unittest.skipUnless(np, "numpy is not installed")
    def test_array_image_preserves_dimensions_and_channels(self):
        array = np.zeros((4, 6, 3), dtype=np.uint8)
        array[:, :, 0] = 255

        image = photos._array_image(array)

        self.assertEqual((image.width(), image.height()), (6, 4))
        self.assertEqual(image.pixelColor(0, 0).name(), "#ff0000")

    @unittest.skipUnless(np, "numpy is not installed")
    def test_array_image_handles_rgba(self):
        array = np.zeros((2, 3, 4), dtype=np.uint8)
        array[:, :, 0] = 255
        array[:, :, 3] = 255

        image = photos._array_image(array)

        self.assertEqual((image.width(), image.height()), (3, 2))
        self.assertEqual(image.pixelColor(0, 0).name(), "#ff0000")


if __name__ == "__main__":
    unittest.main()
