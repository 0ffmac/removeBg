# Product (Star) Positioning in Background Compositing

## Overview

When a product photo (e.g., a star-shaped object) has its background removed and is composited onto a custom background, its final position is **not adjusted** anywhere in the pipeline. The product stays exactly where it was framed in the original input photo. If the product was off-center in the original, it will be off-center in every output variant (white bg, glow, custom bg).

## Pipeline

```
Original photo (input/)
  │
  ▼
matte()                          — background removal (bg_utils/matting.py)
  │  produces transparent RGBA PNG
  │  (product stays in original position)
  ▼
composite_on_white()             — white background (bg_utils/effects.py:38)
composite_with_glow()            — glow effect (bg_utils/effects.py:99)
composite_with_shadow()          — custom background (bg_utils/effects.py:78)
```

## Key Code Locations

### 1. `bg_utils/effects.py:78-96` — `composite_with_shadow(rgba, background_bgr)`

This is the main custom-background compositing function. It handles **background centering**, not product centering.

```python
# Line 81-88: Resize background to cover the product, then crop centered
scale = max(w / bg_w, h / bg_h)          # scale bg to cover product
new_w, new_h = int(bg_w * scale), int(bg_h * scale)
resized = cv2.resize(background_bgr, (new_w, new_h))

ox = (new_w - w) // 2   # center the crop horizontally
oy = (new_h - h) // 2   # center the crop vertically
bg = resized[oy:oy + h, ox:ox + w]
```

What this does:
- Scales the background so it fully covers the product area (may crop edges)
- Crops the background to match the product's exact dimensions
- The product itself is **never moved** — it remains at its original pixel coordinates

### 2. `bg_utils/normalize.py:5-34` — `normalize_product(rgba, ...)` (unused)

This function exists but is **never called** in the current codebase. It recenters the product on a square canvas using an affine transform:

```python
def normalize_product(rgba, target_size=2048, rotation_deg=25, scale_frac=0.70):
    mask = rgba[:, :, 3] > 0
    moments = cv2.moments(mask.astype(np.uint8) * 255)
    cx = int(moments["m10"] / moments["m00"])   # product center of mass (x)
    cy = int(moments["m01"] / moments["m00"])   # product center of mass (y)

    M = cv2.getRotationMatrix2D((cx, cy), rotation_deg, scale)
    M[0, 2] += target_size / 2 - cx   # center horizontally
    M[1, 2] += target_size / 2 - cy   # center vertically
```

To enable product repositioning, call `normalize_product()` after background removal before compositing (e.g., in `post_process.py` or `web_utils.py`).

## How to Adjust Product Position

### Option A: Use `normalize_product` (recommended)

Call it after `matte()` and save the result:

```python
from bg_utils.normalize import normalize_product

bgra = matte(bgr)
bgra = normalize_product(bgra, target_size=2048, rotation_deg=0, scale_frac=0.80)
cv2.imwrite(str(out_path), bgra)
```

To add manual offset controls, modify `normalize.py` to accept `offset_x` and `offset_y`:

```python
def normalize_product(rgba, target_size=2048, rotation_deg=25,
                      scale_frac=0.70, offset_x=0, offset_y=0):
    ...
    M[0, 2] += target_size / 2 - cx + offset_x
    M[1, 2] += target_size / 2 - cy + offset_y
```

### Option B: Add offsets to `composite_with_shadow`

Modify `effects.py:78` to accept position offsets:

```python
def composite_with_shadow(rgba, background_bgr, shadow_opacity=0.08,
                          shadow_offset=1.5, product_offset_x=0, product_offset_y=0):
```

Then use `cv2.warpAffine` or `cv2.warpPerspective` to shift the product before compositing.

## Refinement Pipeline

Before compositing, the foreground passes through `bg_utils/refinement/refinement.py:refine_foreground()` which orchestrates:

| Step | Module | Function | What it does |
|------|--------|----------|-------------|
| Edge decontamination | `refinement/decontamination.py` | `decontaminate_edges` | Removes black halo from semi-transparent edges |
| Alpha cleanup | `refinement/alpha.py` | `refine_alpha` | Median blur → morphology close → Gaussian feather |
| Edge spill | `refinement/spill.py` | `apply_edge_spill` | Blends ~6% of background color into outer 1-3px only |
| Contact shadow | `refinement/shadow.py` | `generate_contact_shadow` | Produces shadow mask via erode → blur → low opacity |

All stages preserve interior foreground RGB values exactly. No global color grading is applied.

### Refinement modules

- **`refinement/decontamination.py`** — Removes background color bleed introduced by the matting model. Only affects pixels with low alpha and high darkness.
- **`refinement/alpha.py`** — Cleans the alpha mask with median blur (removes speckles), morphological close (fills holes), and a tiny Gaussian feather (softens hard mask edges).
- **`refinement/spill.py`** — Samples the background color within a 2-3px ring around the object, then blends it into only the outermost semi-transparent edge pixels. Interior (fully opaque) pixels are never touched.
- **`refinement/shadow.py`** — Erodes the alpha mask, applies a Gaussian blur, and scales by opacity to produce a physically plausible contact shadow mask as a float32 array.

### Contact shadow

The single contact shadow is generated by `refinement/shadow.py:generate_contact_shadow()`.

It is applied inside `effects.py:composite_with_shadow()`:
1. `refine_foreground()` returns the shadow mask
2. If `shadow_offset > 0`, the mask is shifted down-right
3. The mask darkens the background before the product is composited on top

## Parameters Summary

| Parameter | Default | Location | Description |
|-----------|---------|----------|-------------|
| `shadow_opacity` | 0.08 | `composite_with_shadow` | Contact shadow darkness |
| `shadow_offset` | 1.5 | `composite_with_shadow` | Contact shadow offset in px |
| `linear` | `LINEAR_COMPOSITING` | `composite_premultiplied` | Blend in linear-light vs sRGB |
| `rotation_deg` | 25 | `normalize_product` | Product rotation during centering |
| `scale_frac` | 0.70 | `normalize_product` | Product size as fraction of canvas |
| `target_size` | 2048 | `normalize_product` | Output canvas size in px |
