from pathlib import Path

import cv2
import numpy as np
from tqdm import tqdm

from .config import (
    BACKGROUND_DIR,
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


def _find_original(stem):
    for ext in VALID_EXTENSIONS:
        path = INPUT_DIR / f"{stem}{ext}"
        if path.exists():
            return path
    for ext in VALID_EXTENSIONS:
        for p in INPUT_DIR.iterdir():
            if p.stem == stem and p.suffix.lower() in VALID_EXTENSIONS:
                return p
    return None


def remove_background_all(quality="high"):
    TRANSPARENT_DIR.mkdir(parents=True, exist_ok=True)
    from .io_utils import collect_images
    images = collect_images(INPUT_DIR, VALID_EXTENSIONS)
    if not images:
        print("No images found in input/.")
        return

    for image_path in tqdm(images):
        stem = image_path.stem
        out_path = TRANSPARENT_DIR / f"{stem}.png"
        if out_path.exists():
            continue

        bgr = read_image_bgr(image_path)
        bgra = matte(bgr, quality=quality)
        cv2.imwrite(str(out_path), bgra)

    print("Background removal complete.")


def add_white_background_all():
    WHITE_BG_DIR.mkdir(parents=True, exist_ok=True)
    pngs = sorted(TRANSPARENT_DIR.glob("*.png"))
    if not pngs:
        print("No transparent PNGs found.")
        return

    for png_path in tqdm(pngs):
        stem = png_path.stem
        out_path = WHITE_BG_DIR / f"{stem}.jpg"
        if out_path.exists():
            continue

        rgba = cv2.imread(str(png_path), cv2.IMREAD_UNCHANGED)
        if rgba is None:
            continue

        result = composite_on_white(rgba)
        cv2.imwrite(str(out_path), result, [cv2.IMWRITE_JPEG_QUALITY, 95])


def collect_backgrounds():
    BACKGROUND_DIR.mkdir(parents=True, exist_ok=True)
    return sorted(
        p for p in BACKGROUND_DIR.iterdir()
        if p.suffix.lower() in VALID_EXTENSIONS
    )


def add_custom_background_all(background_path, stems=None, skip_existing=True,
                              shadow_opacity=0.5, shadow_offset=2.0):
    CUSTOM_BG_DIR.mkdir(parents=True, exist_ok=True)
    bg_bgr = cv2.imread(str(background_path), cv2.IMREAD_COLOR)
    if bg_bgr is None:
        print(f"Could not load background: {background_path}")
        return 0

    if stems is None:
        pngs = sorted(TRANSPARENT_DIR.glob("*.png"))
        stems = [p.stem for p in pngs]

    ok = 0
    for stem in tqdm(stems):
        out_path = CUSTOM_BG_DIR / f"{stem}.jpg"
        if skip_existing and out_path.exists():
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

    return ok


def add_glow_all(glow_percent=60):
    GLOW_DIR.mkdir(parents=True, exist_ok=True)
    pngs = sorted(TRANSPARENT_DIR.glob("*.png"))
    if not pngs:
        print("No transparent PNGs found.")
        return

    ok = 0
    for png_path in tqdm(pngs):
        stem = png_path.stem
        out_path = GLOW_DIR / f"{stem}.jpg"
        if out_path.exists():
            ok += 1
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

    print(f"Glow done — {ok}/{len(pngs)} files")


def add_backlight_glow_all(glow_radius=300, glow_intensity=1.0):
    GLOW_DIR.mkdir(parents=True, exist_ok=True)
    pngs = sorted(TRANSPARENT_DIR.glob("*.png"))
    if not pngs:
        print("No transparent PNGs found.")
        return

    ok = 0
    for png_path in tqdm(pngs):
        stem = png_path.stem
        out_path = GLOW_DIR / f"{stem}.jpg"

        bgra = cv2.imread(str(png_path), cv2.IMREAD_UNCHANGED)
        if bgra is None:
            continue

        original_path = _find_original(stem)
        if original_path is None:
            continue

        original = read_image_bgr(original_path)

        result = backlight_glow(bgra, original,
                                glow_radius=glow_radius,
                                glow_intensity=glow_intensity)
        cv2.imwrite(str(out_path), result, [cv2.IMWRITE_JPEG_QUALITY, 95])
        ok += 1

    print(f"Backlight glow done — {ok}/{len(pngs)} files")
