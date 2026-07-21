import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    _HAS_PILLOW_HEIF = True
except ImportError:
    _HAS_PILLOW_HEIF = False

try:
    import pyheif
    _HAS_PYHEIF = True
except ImportError:
    _HAS_PYHEIF = False


def _read_heic_sips(path):
    result = subprocess.run(
        ["sips", "-s", "format", "png", str(path), "--out", "-"],
        capture_output=True,
    )
    if result.returncode != 0:
        return None
    arr = np.frombuffer(result.stdout, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    return img


def read_image_bgr(path):
    path = Path(path)
    ext = path.suffix.lower()

    if ext == ".heic":
        if _HAS_PILLOW_HEIF or _HAS_PYHEIF:
            try:
                pil = Image.open(str(path))
                return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
            except Exception:
                pass

        if _HAS_PYHEIF:
            try:
                heif_file = pyheif.read(str(path))
                pil = Image.frombytes(
                    heif_file.mode,
                    (heif_file.width, heif_file.height),
                    heif_file.data,
                )
                return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
            except Exception:
                pass

        bgr = _read_heic_sips(path)
        if bgr is not None:
            return bgr

    pil = Image.open(str(path))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def collect_images(input_dir, extensions):
    images = []
    for p in input_dir.iterdir():
        if p.suffix.lower() in extensions:
            images.append(p)
    return sorted(images)
