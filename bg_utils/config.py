from pathlib import Path


INPUT_DIR = Path("input")
OUTPUT_DIR = Path("output")

TRANSPARENT_DIR = OUTPUT_DIR / "transparent"
WHITE_BG_DIR = OUTPUT_DIR / "white_bg"
GLOW_DIR = OUTPUT_DIR / "glow"
CUSTOM_BG_DIR = OUTPUT_DIR / "custom_bg"

BACKGROUND_DIR = Path("backgrounds")

VALID_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff", ".heic"}

# ── Compositing settings ──────────────────────────────────────────────

LINEAR_COMPOSITING = True
