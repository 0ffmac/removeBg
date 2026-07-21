# Contact Shadow in Background Compositing

## Overview

The compositing pipeline generates a contact shadow that falls **outside** the product onto the background, simulating realistic ambient occlusion. The shadow is a smooth darkening of the background around the product's edges, not a modification of the product itself.

## Pipeline

```
transparent PNG (RGBA)
  │
  ▼
refine_foreground()         — refinement + shadow generation (bg_utils/refinement/)
  │  returns: refined RGB, refined alpha, shadow mask (0–1 falloff)
  ▼
composite_with_shadow()     — apply shadow to background, composite (bg_utils/effects.py)
  │  shadow mask × opacity → offset → darken background → composite product on top
  ▼
final composite (JPEG)
```

## Key Code Locations

### 1. `bg_utils/refinement/shadow.py:5-10` — `generate_contact_shadow(alpha, blur_radius)`

Produces the raw shadow mask as a float32 array (0 = no shadow, 1 = full falloff at that pixel).

**Algorithm:**
```python
alpha_f = alpha / 255.0                    # normalize to 0–1
blurred = GaussianBlur(alpha_f, blur_radius) # spread alpha outward
shadow = clip(blurred - alpha_f, 0, 1)      # keep only outward falloff
```

The result is a mask that is 0 **under** the product and fades from ~1.0 at the edge to 0 as distance increases outward.

### 2. `bg_utils/effects.py:56-87` — `composite_with_shadow(rgba, background_bgr, ...)`

Applies the shadow and composites:

```python
# 1. Get shadow mask from refinement
rgb, alpha, contact_shadow_mask = refine_foreground(rgb, alpha, bg)

# 2. Scale by user opacity and offset
shadow = contact_shadow_mask * shadow_opacity
if shadow_offset > 0:
    # shift shadow down-right
    M = [[1, 0, shadow_offset], [0, 1, shadow_offset]]
    shadow = warpAffine(shadow, M, (w, h))

# 3. Darken background where shadow falls
darkness = 1.0 - clip(shadow, 0, 1)
bg = bg * darkness

# 4. Composite product on top
result = composite_premultiplied(rgba_refined, bg)
```

### 3. Callers

- **CLI**: `bg_utils/post_process.py:83` — `add_custom_background_all()`
- **Web UI**: `bg_utils/web_utils.py:87` — `custom_bg_web()`
- **Direct**: `webui.py:187-230` — Custom background tab

## How to Modify Shadow Parameters

### Option A: Change defaults in `effects.py`

Edit `bg_utils/effects.py:56-58`:

```python
def composite_with_shadow(rgba, background_bgr,
                          shadow_opacity=0.5, shadow_offset=2.0,
                          linear=LINEAR_COMPOSITING):
```

| Parameter | Description |
|-----------|-------------|
| `shadow_opacity` | Overall darkness multiplier. 0 = invisible, 0.5 = moderate, 1.0 = maximum |
| `shadow_offset` | Number of pixels the shadow is shifted down-right. 0 = directly under edges, larger = more directional |
| `linear` | Blend in linear-light color space (better realism, slight perf cost) |

### Option B: Change blur width in `shadow.py`

Edit `bg_utils/refinement/shadow.py:5`:

```python
def generate_contact_shadow(alpha, blur_radius=15):
```

| blur_radius | Effect |
|---|---|
| 5 | Tight, sharp shadow — extends ~10px from edge |
| 15 | Soft, realistic — extends ~30px from edge (default) |
| 30 | Very wide, diffuse — extends ~60px from edge |
| 50 | Extreme spread — almost entire background gets slightly darker |

### Option C: Pass values from callers (CLI / Web UI)

**CLI** — edit `bg_utils/post_process.py:95-101` (inside the processing loop):
```python
result = composite_with_shadow(
    rgba, bg_bgr,
    shadow_opacity=0.7,
    shadow_offset=4.0,
)
```

**Web UI** — use the sliders in the "Custom background" tab:
1. Expand the **Shadow settings** accordion
2. Drag **Shadow darkness** slider (0.0–1.0)
3. Drag **Shadow offset** slider (0.0–12.0 px)
4. Click **Add custom background**

### Option D: Skip existing files (critical for re-runs)

If output files already exist, the pipeline skips them. To regenerate:

```bash
# Delete existing custom background outputs
rm output/custom_bg/*.jpg

# Or pass skip_existing=False from code
add_custom_background_all(bg_path, skip_existing=False)
```

## Shadow Behavior

### What the shadow affects

Only the **background** pixels **outside** the product. The shadow is clearly visible on:
- Light/white backgrounds (strongest contrast)
- Medium-toned backgrounds
- Uniform backgrounds

### What the shadow does NOT affect

- The product's interior pixels (fully opaque = alpha=255) are completely preserved
- The product's RGB values are never modified by the shadow
- Transparent areas outside the product show the darkened background

### Visibility depends on background

| Background | Shadow at edge | Effect |
|---|---|---|
| White (255) | 255 → 200, diff = -55 | Very visible |
| Light gray (200) | 200 → 157, diff = -43 | Visible |
| Medium gray (128) | 128 → 100, diff = -28 | Noticeable |
| Dark (50) | 50 → 39, diff = -11 | Subtle |
| Black (0) | 0 → 0, diff = 0 | Invisible (cannot darken black) |

If your background is very dark, increase `shadow_opacity` to 0.8–1.0 and `blur_radius` to 20–30 to make the shadow more noticeable.

## Examples

### Strong, wide shadow
```python
composite_with_shadow(
    rgba, bg,
    shadow_opacity=0.8,
    shadow_offset=5.0,
)
# Also set blur_radius=20 in shadow.py
```

### Subtle contact shadow (ambient occlusion)
```python
composite_with_shadow(
    rgba, bg,
    shadow_opacity=0.3,
    shadow_offset=0.0,
)
# Also set blur_radius=8 in shadow.py
```

### No shadow
```python
composite_with_shadow(
    rgba, bg,
    shadow_opacity=0.0,
)
```

### Shadow with directional light (from above-left)
```python
composite_with_shadow(
    rgba, bg,
    shadow_opacity=0.5,
    shadow_offset=4.0,
)
```

## Parameters Summary

| Parameter | Default | Location | Description |
|-----------|---------|----------|-------------|
| `shadow_opacity` | 0.5 | `composite_with_shadow` | Shadow darkness multiplier (0–1) |
| `shadow_offset` | 2.0 | `composite_with_shadow` | Offset in pixels down-right |
| `blur_radius` | 15 | `generate_contact_shadow` | Gaussian spread of shadow (px) |
| `skip_existing` | True | `add_custom_background_all` | Skip if output file exists |

## Debugging

If you don't see a shadow, check:

1. **Existing output files** — `ls output/custom_bg/*.jpg` — delete them or set `skip_existing=False`
2. **Background is too dark** — shadow cannot darken black/very dark backgrounds; increase opacity
3. **Shadow opacity is 0** — verify `shadow_opacity > 0`
4. **Blur radius is too small** — the shadow extends only ~`blur_radius` pixels from the edge; increase it
5. **Looking at wrong output** — shadow only applies to custom background (step 4), not white (step 2) or glow (step 3)
