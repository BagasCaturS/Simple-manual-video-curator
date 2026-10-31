from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QSize, Qt
from PySide6.QtGui import QImage, QImageReader

import curator

MIN_PREVIEW_EDGE = 1024
MAX_PREVIEW_EDGE = 4096


def load(path):
    path = Path(path)
    if path.suffix.lower() in curator.RAW_EXTS:
        return _load_raw(path)
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        raise ValueError(reader.errorString() or "Unsupported image")
    return image, image.size()


def _load_raw(path):
    try:
        import rawpy
    except ImportError as e:
        raise ValueError(
            "RAW support is not installed; run: pip install -r requirements.txt"
        ) from e
    try:
        with rawpy.imread(str(path)) as raw:
            size = QSize(raw.sizes.width, raw.sizes.height)
            image = None
            try:
                image = _thumbnail(raw.extract_thumb())
            except Exception:
                pass
            if (
                image is None
                or image.isNull()
                or max(image.width(), image.height()) < MIN_PREVIEW_EDGE
            ):
                image = _array_image(raw.postprocess(half_size=True, use_camera_wb=True))
            if image.isNull():
                raise ValueError("Could not decode this RAW file")
            if size.isEmpty():
                size = image.size()
            if max(image.width(), image.height()) > MAX_PREVIEW_EDGE:
                image = image.scaled(
                    MAX_PREVIEW_EDGE,
                    MAX_PREVIEW_EDGE,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation,
                )
            return image, size
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(str(e) or "Could not decode this RAW file") from e


def _thumbnail(thumb):
    if isinstance(thumb.data, (bytes, bytearray)):
        buffer = QBuffer()
        buffer.setData(thumb.data)
        buffer.open(QIODevice.ReadOnly)
        reader = QImageReader(buffer)
        reader.setAutoTransform(True)
        return reader.read()
    return _array_image(thumb.data)


def _array_image(array):
    height, width, channels = array.shape
    if channels not in (3, 4):
        raise ValueError(f"Unsupported channel count: {channels}")
    fmt = QImage.Format_RGBA8888 if channels == 4 else QImage.Format_RGB888
    return QImage(array.data, width, height, array.strides[0], fmt).copy()
