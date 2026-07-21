# Glow Effects

## Overview

Two glow modes are available for the white-background output:

| Mode | Function | Use case |
|------|----------|----------|
| **Backlight glow** | `backlight_glow()` | Paper star / cutout object with light behind (circular spotlight + edge glow) |
| **Ambient glow** | `composite_with_glow()` | Original ambient glow — bleeds original background colors around edges |

---

## Backlight Glow

Simulates a light source behind the subject. Uses a **combined** approach:

### 1. Edge glow (`blur-subtract`)

```
blurred = GaussianBlur(alpha, glow_radius)
edge_glow = clip(blurred - alpha, 0, 1)
edge_glow = edge_glow ** 0.5
```

Creates a soft halo that follows the object's contour — visible around the perimeter and through cutouts/holes.

### 2. Radial glow (smoothstep from centroid)

```
t = distance_from_centroid / (max_dim * 0.7)
radial_glow = smoothstep(t) ** 0.8
```

Circular spotlight centered on the object's centroid. Gives a round backlight pool effect.

### Combined

```
glow_mask = max(edge_glow, radial_glow) * glow_intensity
```

The glow color is sampled from the original photo's background ring (pixels just outside the object). The glow is applied to a white canvas, then the foreground is composited on top with linear-light blending.

### Key Code Location

`bg_utils/effects.py:168` — `backlight_glow(rgba, original_bgr, glow_radius=300, glow_intensity=1.0)`

### Parameters

| Parameter | Default | Range | Description |
|-----------|---------|-------|-------------|
| `glow_radius` | 300 | 10–2000+ | Controls edge-glow spread (px). Larger = wider halo around object edges. |
| `glow_intensity` | 1.0 | 0–1 | Overall strength multiplier. |

### Radial glow behavior

The radial component is fixed to cover ~70% of the image diagonal from the object's centroid, regardless of `glow_radius`. The `glow_radius` parameter primarily controls the **edge glow** spread.

---

## Ambient Glow

The original glow mode. Bleeds the original photo's background color into the white area around the object, weighted by distance from the object edge.

Uses a distance transform and Gaussian blur to create a smooth falloff:

```
dist = distanceTransform(alpha)
falloff = clip(1 - dist / object_diameter, 0, 1)
weight = falloff * is_background * (glow_percent / 100)
weight = GaussianBlur(weight)
```

### Key Code Location

`bg_utils/effects.py:92` — `composite_with_glow(original_bgr, mask, glow_percent=60, max_work_dim=1024)`

### Parameters

| Parameter | Default | Range | Description |
|-----------|---------|-------|-------------|
| `glow_percent` | 60 | 0–100 | How much of the original background color bleeds into white |
| `max_work_dim` | 1024 | — | Downscales for performance; set to 0 to disable |

---

## How to Use

### CLI

```bash
# Run full glow pipeline (backlight glow)
python removebg.py --mode glow --quality fast

# Custom backlight parameters
python removebg.py --mode glow --glow-radius 200 --glow-intensity 0.8

# Run on existing transparent PNGs only (skips completed steps)
rm output/glow/*.jpg
python removebg.py --mode glow
```

### Web UI

1. Go to the **Glow** tab
2. Select **Backlight glow** or **Ambient glow** via radio toggle
3. Adjust sliders:
   - Backlight: Glow radius (px) + Glow intensity
   - Ambient: Glow intensity (%)
4. Click **Add backlight glow** or **Add ambient glow**

---

## Debugging

If the glow is not visible:

1. **Existing output files** — `ls output/glow/*.jpg` — delete them or re-run
2. **Glow intensity too low** — increase `--glow-intensity` to 1.0
3. **Glow radius too small** — increase `--glow-radius` to 300+
4. **Wrong mode** — ensure you're using backlight glow, not ambient
5. **Foreground fills the frame** — the glow is strongest at the object's edge and through cutouts; zoom out or use a wider radius
6. **Sampled color too close to white** — if the original photo's background is white, the sampled glow color is white, making the glow invisible on white canvas

### Visual difference from white background

| Setting | Min background pixel | Visibility |
|---------|---------------------|------------|
| white bg (no glow) | [255, 255, 255] | No glow |
| glow_radius=80, intensity=0.5 | [227, 233, 232] | Barely visible |
| glow_radius=300, intensity=1.0 | [130, 149, 149] | Clearly visible |
