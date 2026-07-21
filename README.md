# removeBG — SAM-powered Etsy product photo processor

Remove backgrounds, center-crop, and apply white-background/glow effects for Etsy product photos using Meta's Segment Anything Model (SAM).

## Requirements

- Python 3.10+
- [SAM checkpoint](https://github.com/facebookresearch/segment-anything#model-checkpoints) (`sam_vit_h_4b8939.pth`) in the project root
- Input images in `input/` (supports `.jpg`, `.jpeg`, `.png`, `.bmp`, `.webp`, `.tif`, `.tiff`, `.heic`)

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Download the SAM ViT-H checkpoint and place it in the project root.

## Usage

### CLI (terminal)

```bash
python removebg.py
```

The script uses a state-based menu that detects which steps have already been completed. Each run advances to the next unfinished step.

### Web UI (Streamlit)

```bash
streamlit run webui.py
```

Opens a browser interface at `http://localhost:8501` with file upload, step-by-step processing, and live result previews.

### Pipeline steps

| Step | Detected by | Action |
|---|---|---|
| **Segmentation** | `output/masks/` is empty | Runs SAM on `input/` images. Choose mode 1, 2, or 3. Saves masks + transparent PNGs or cropped JPEGs. |
| **White background** | `output/white_bg/` is missing files | Reads `output/transparent/` PNGs and composites them on solid white. Saves to `output/white_bg/`. |
| **Glow** | `output/glow/` is missing files | Reads originals + masks + transparent PNGs, applies ambient glow on white background at configurable intensity. Saves to `output/glow/`. |

### Segmentation modes

| Mode | Output | Description |
|---|---|---|
| **1 — Remove background** | `output/masks/` + `output/transparent/` | Full-resolution mask + transparent PNG tightly cropped around the object (8px padding). |
| **2 — Center & crop** | `output/cropped/` | Square 2048×2048 JPEG with the original background, object centered with 5% padding. No mask saved. |
| **3 — Center & crop + remove bg** | `output/masks/` + `output/transparent/` | Square 2048×2048 transparent PNG, object centered with 5% padding. |

### Post-processing steps

**White background** — composites the transparent PNG on a pure white background. Saves to `output/white_bg/` as JPEG.

**Glow** — recomputes the original ambient lighting from the full-resolution image and blends it behind the object on white. The glow:
- Uses a distance-based falloff from the object edge (glow radius = object bounding-box diameter)
- Fades linearly to pure white at one object-diameter away
- Intensity defaults to 60%, adjustable per-run (0–100)

### Glow implementation (`bg_utils/effects.py`)

```python
composite_with_glow(original_bgr, mask, glow_percent=60)
```

1. Computes distance transform from the mask boundary
2. Applies linear falloff over one object-diameter distance
3. Masks the falloff to the background region only
4. Smooths with Gaussian blur to create a soft halo
5. Blends the blurred original background colors into white at the given intensity
6. Composites the object on top using the original mask

## Output structure

```
output/
├── masks/              # Full-resolution binary masks (PNG)
├── transparent/        # Transparent-background PNGs
│   └── {stem}.json     # Crop parameters for glow reconstruction
├── cropped/            # Center-cropped keep-background JPEGs (mode 2)
├── white_bg/           # White-background JPEGs
└── glow/               # White-background + ambient glow JPEGs
```

Each transparent PNG has a companion `{stem}.json` file that stores the crop mode and parameters, enabling the glow step to reconstruct the exact crop from the full-resolution original.

## Configuration

All tunable constants are in `bg_utils/config.py`:

- **SAM center point candidates** — click points near the image center that guide SAM toward the main object
- **Area filters** — `MIN_OBJECT_AREA_FRAC` / `MAX_OBJECT_AREA_FRAC` reject masks that are too small or too large
- **Cable removal** — drops thin tall components touching the top edge (the hanging cable)
- **Geometry filter** — removes stray background components by aspect ratio, center distance, and overlap
- **Contour refinement** — `CONTOUR_EPSILON_FRAC` controls edge simplification (small = sharp tips preserved)
- **Image overrides** — `IMAGE_OVERRIDES` supports per-filename custom candidates and area limits for edge cases

## Module reference

```
webui.py                  — Streamlit web interface (file upload, step-by-step, previews)
removebg.py               — CLI entry point with state-based menu
bg_utils/
├── __init__.py
├── config.py             — All constants, paths, and per-image overrides
├── effects.py            — White background and glow compositing
├── io_utils.py           — HEIC-supporting image reader + file collector
├── model.py              — SAM model loading and device detection
├── post_process.py       — Standalone white/glow pipeline (reads from output subdirs)
├── processing.py         — Mask filtering, contour refinement, centered crop
├── segmentation.py       — SAM prompting, mask bridging, flood-fill
├── state.py              — Folder-based step detection
└── web_utils.py          — Streamlit progress wrappers for segmentation, white bg, glow
```
