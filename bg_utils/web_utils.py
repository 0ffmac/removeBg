from pathlib import Path

import cv2
import numpy as np

from .config import (
    CUSTOM_BG_DIR,
    GLOW_DIR,
    INPUT_DIR,
    TRANSPARENT_DIR,
    VALID_EXTENSIONS,
    WHITE_BG_DIR,
)
from .effects import (
    backlight_glow,
    composite_on_white,
    composite_with_glow,
    composite_with_shadow,
)
from .io_utils import read_image_bgr
from .matting import matte

TRANSPARENT_DIR.mkdir(parents=True, exist_ok=True)
WHITE_BG_DIR.mkdir(parents=True, exist_ok=True)
GLOW_DIR.mkdir(parents=True, exist_ok=True)
CUSTOM_BG_DIR.mkdir(parents=True, exist_ok=True)


def _find_original(stem):
    for ext in VALID_EXTENSIONS:
        path = INPUT_DIR / f"{stem}{ext}"
        if path.exists():
            return path
    for p in INPUT_DIR.iterdir():
        if p.stem == stem and p.suffix.lower() in VALID_EXTENSIONS:
            return p
    return None


def remove_bg_web(files, progress_bar, status_text, quality="high"):
    total = len(files)
    results = []

    for i, image_path in enumerate(files):
        status_text.text(f"Processing {image_path.name} ({i+1}/{total})")
        progress_bar.progress(i / total)

        try:
            stem = image_path.stem
            out_path = TRANSPARENT_DIR / f"{stem}.png"
            if out_path.exists():
                results.append((image_path.name, "OK"))
                continue

            bgr = read_image_bgr(image_path)
            bgra = matte(bgr, quality=quality)
            cv2.imwrite(str(out_path), bgra)
            results.append((image_path.name, "OK"))
        except Exception as e:
            results.append((image_path.name, str(e)))

    progress_bar.progress(1.0)
    status_text.text(f"Background removal complete — {sum(1 for r in results if r[1] == 'OK')}/{total} OK")
    return results


def white_bg_web(stems, progress_bar, status_text):
    total = len(stems)
    for i, stem in enumerate(stems):
        status_text.text(f"Processing {stem} ({i+1}/{total})")
        progress_bar.progress(i / total)

        png_path = TRANSPARENT_DIR / f"{stem}.png"
        if not png_path.exists():
            continue

        out_path = WHITE_BG_DIR / f"{stem}.jpg"
        if out_path.exists():
            continue

        rgba = cv2.imread(str(png_path), cv2.IMREAD_UNCHANGED)
        if rgba is None:
            continue

        result = composite_on_white(rgba)
        cv2.imwrite(str(out_path), result, [cv2.IMWRITE_JPEG_QUALITY, 95])

    progress_bar.progress(1.0)
    status_text.text(f"White background done — {total} files")


def custom_bg_web(stems, background_path, progress_bar, status_text,
                  shadow_opacity=0.5, shadow_offset=2.0):
    CUSTOM_BG_DIR.mkdir(parents=True, exist_ok=True)
    bg_bgr = cv2.imread(str(background_path), cv2.IMREAD_COLOR)
    if bg_bgr is None:
        status_text.text(f"Could not load background: {background_path}")
        return 0

    total = len(stems)
    ok = 0
    for i, stem in enumerate(stems):
        status_text.text(f"Processing {stem} ({i+1}/{total})")
        progress_bar.progress(i / total)

        out_path = CUSTOM_BG_DIR / f"{stem}.jpg"
        if out_path.exists():
            ok += 1
            continue

        png_path = TRANSPARENT_DIR / f"{stem}.png"
        if not png_path.exists():
            continue

        rgba = cv2.imread(str(png_path), cv2.IMREAD_UNCHANGED)
        if rgba is None:
            continue

        result = composite_with_shadow(rgba, bg_bgr,
                                       shadow_opacity=shadow_opacity,
                                       shadow_offset=shadow_offset)
        cv2.imwrite(str(out_path), result, [cv2.IMWRITE_JPEG_QUALITY, 95])
        ok += 1

    progress_bar.progress(1.0)
    status_text.text(f"Custom background done — {ok}/{total} files")
    return ok


def glow_web(stems, glow_percent, progress_bar, status_text):
    total = len(stems)
    ok = 0
    for i, stem in enumerate(stems):
        status_text.text(f"Processing {stem} ({i+1}/{total})")
        progress_bar.progress(i / total)

        out_path = GLOW_DIR / f"{stem}.jpg"
        if out_path.exists():
            ok += 1
            continue

        png_path = TRANSPARENT_DIR / f"{stem}.png"
        if not png_path.exists():
            continue

        bgra = cv2.imread(str(png_path), cv2.IMREAD_UNCHANGED)
        if bgra is None:
            continue

        mask = bgra[:, :, 3]

        original_path = _find_original(stem)
        if original_path is None:
            continue

        original = read_image_bgr(original_path)

        result = composite_with_glow(original, mask, glow_percent)
        cv2.imwrite(str(out_path), result, [cv2.IMWRITE_JPEG_QUALITY, 95])
        ok += 1

    progress_bar.progress(1.0)
    status_text.text(f"Glow done — {ok}/{total} files")


def backlight_glow_web(stems, glow_radius, glow_intensity, progress_bar, status_text):
    total = len(stems)
    ok = 0
    for i, stem in enumerate(stems):
        status_text.text(f"Processing {stem} ({i+1}/{total})")
        progress_bar.progress(i / total)

        png_path = TRANSPARENT_DIR / f"{stem}.png"
        if not png_path.exists():
            continue

        bgra = cv2.imread(str(png_path), cv2.IMREAD_UNCHANGED)
        if bgra is None:
            continue

        original_path = _find_original(stem)
        if original_path is None:
            continue

        original = read_image_bgr(original_path)

        out_path = GLOW_DIR / f"{stem}.jpg"
        result = backlight_glow(bgra, original,
                                glow_radius=glow_radius,
                                glow_intensity=glow_intensity)
        cv2.imwrite(str(out_path), result, [cv2.IMWRITE_JPEG_QUALITY, 95])
        ok += 1

    progress_bar.progress(1.0)
    status_text.text(f"Backlight glow done — {ok}/{total} files")


def save_uploaded_file(uploaded_file):
    data = uploaded_file.getvalue()
    ext = Path(uploaded_file.name).suffix.lower()
    if ext not in VALID_EXTENSIONS:
        ext = ".jpg"
    stem = Path(uploaded_file.name).stem
    out_path = INPUT_DIR / f"{stem}{ext}"
    n = 1
    while out_path.exists():
        out_path = INPUT_DIR / f"{stem}_{n}{ext}"
        n += 1
    out_path.write_bytes(data)
    return out_path
