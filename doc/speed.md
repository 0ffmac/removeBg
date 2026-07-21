# Speed Optimizations

## Problem
BiRefNet-HR matting was taking ~130s per image (~21 hours for 21 images).

## Root causes
1. **MPS not utilized** — forcing `.float()` on model weights caused dtype mismatch, pushing inference to CPU
2. **Limited CPU threads** — PyTorch defaulted to 4 threads on a 10-core machine
3. **Fixed high input resolution** — always processed at 2048px regardless of need

## Fixes

### 1. MPS acceleration (`bg_utils/matting.py`)
- Removed `_MODEL = _MODEL.float()` which broke torch.dtype consistency on MPS
- Input tensor dtype now matches model weights dtype (`next(model.parameters()).dtype`)
- BiRefNet checkpoint ships with float16 weights → MPS runs natively in float16, enables Apple Silicon Neural Engine

### 2. CPU threads (`bg_utils/matting.py`)
- Added `torch.set_num_threads(os.cpu_count())` at device detection time
- Ensures all cores are used when falling back to CPU

### 3. Configurable input size (`bg_utils/matting.py`)
- `_QUALITY_SIZES = {"fast": 1024, "high": 2048}`
- `--quality fast` (1024px) or `--quality high` (2048px) via CLI
- Web UI has radio toggle in "Remove background" tab

## Results (on Apple Silicon M-series)

| Quality | Input size | Time per image | Speedup |
|---------|-----------|----------------|---------|
| fast | 1024px | ~3.6s | ~36x |
| high | 2048px | ~4.5s | ~29x |

## Usage
```bash
python removebg.py --mode glow --quality fast
python removebg.py --mode glow --quality high  # default
```

## Related: Glow defaults

| Parameter | Old default | New default | Effect |
|-----------|-------------|-------------|--------|
| `glow_radius` | 30 | 300 | Wider glow spread |
| `glow_intensity` | 0.5 | 1.0 | Full intensity |
| Algorithm | Edge blur-subtract only | Edge blur-subtract + radial spotlight | Circular backlight visible through cutouts |

See `doc/glow.md` for details.
