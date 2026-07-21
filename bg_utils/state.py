from .config import (
    CUSTOM_BG_DIR,
    GLOW_DIR,
    INPUT_DIR,
    TRANSPARENT_DIR,
    VALID_EXTENSIONS,
    WHITE_BG_DIR,
)


def _stems_in(directory):
    if not directory.exists():
        return set()
    return {
        p.stem for p in directory.iterdir()
        if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg"}
    }


def _input_stems():
    return {
        p.stem for p in INPUT_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in VALID_EXTENSIONS
    }


def get_step():
    input_stems = _input_stems()
    if not input_stems:
        return "no_input"

    trans_stems = _stems_in(TRANSPARENT_DIR)
    has_transparent = bool(trans_stems & input_stems)

    if not has_transparent:
        return "remove_bg"

    white_stems = _stems_in(WHITE_BG_DIR)
    glow_stems = _stems_in(GLOW_DIR)
    custom_stems = _stems_in(CUSTOM_BG_DIR)

    if not trans_stems.issubset(white_stems):
        return "white_bg"
    if not trans_stems.issubset(glow_stems):
        return "glow"
    if not trans_stems.issubset(custom_stems):
        return "custom_bg"

    return "done"
