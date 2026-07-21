import argparse

from bg_utils.config import BACKGROUND_DIR, INPUT_DIR, VALID_EXTENSIONS
from bg_utils.io_utils import collect_images
from bg_utils.post_process import (
    add_backlight_glow_all,
    add_custom_background_all,
    add_glow_all,
    add_white_background_all,
    collect_backgrounds,
    remove_background_all,
)
from bg_utils.state import get_step


def run_interactive():
    step = get_step()

    if step == "no_input":
        print("No images found in input/.")
        return

    if step == "remove_bg":
        print("Step 1: Remove background")
        remove_background_all()
        return

    images = collect_images(INPUT_DIR, VALID_EXTENSIONS)

    if step == "white_bg":
        print(f"Step: Add white background ({len(images)} images)")
        print("  1 — Add white background")
        print("  2 — Skip")
        choice = input("Enter 1 or 2: ").strip()
        if choice == "1":
            add_white_background_all()
        print("Done.")

    elif step == "glow":
        print(f"Step: Add ambient glow ({len(images)} images)")
        print("  1 — Add glow (default 60%)")
        print("  2 — Add glow (custom intensity)")
        print("  3 — Skip")
        choice = input("Enter 1, 2, or 3: ").strip()
        glow_percent = 60
        if choice == "2":
            inp = input("  Glow intensity (0-100): ").strip()
            if inp:
                glow_percent = max(0, min(100, int(inp)))
        if choice in ("1", "2"):
            add_glow_all(glow_percent)
        print("Done.")

    elif step == "custom_bg":
        backgrounds = collect_backgrounds()
        if not backgrounds:
            print("No background images found in backgrounds/ folder.")
            print("Place background images (jpg/png) in the backgrounds/ directory and try again.")
            return

        print(f"Step: Add custom background ({len(images)} images)")
        print("Available backgrounds:")
        for i, bg in enumerate(backgrounds, 1):
            print(f"  {i} — {bg.name}")
        choice = input("Enter number or press Enter to skip: ").strip()
        if choice:
            try:
                idx = int(choice) - 1
                if 0 <= idx < len(backgrounds):
                    bg_path = backgrounds[idx]
                    print(f"Using background: {bg_path.name}")
                    add_custom_background_all(bg_path)
                    print("Done.")
                else:
                    print("Invalid selection.")
            except ValueError:
                print("Invalid input.")

    elif step == "done":
        print("All steps complete!")
        print(f"  input/              — {len(images)} source images")
        print(f"  output/transparent/ — transparent PNGs")
        print(f"  output/white_bg/    — white-background JPEGs")
        print(f"  output/glow/        — white + glow JPEGs")
        print(f"  output/custom_bg/   — custom-background JPEGs")


def run_glow_mode(glow_radius, glow_intensity, quality="high"):
    print("Mode: Backlight glow")
    print("  Step 1 — Remove background")
    remove_background_all(quality=quality)
    print("  Step 2 — Add white background")
    add_white_background_all()
    print("  Step 3 — Apply backlight glow (radius=%d, intensity=%.1f)" % (glow_radius, glow_intensity))
    add_backlight_glow_all(glow_radius=glow_radius, glow_intensity=glow_intensity)
    print("Done. Results in output/glow/")


def run_composite_mode(bg_path, shadow_opacity, shadow_offset, quality="high"):
    print("Mode: Composite on custom background")
    print("  Step 1 — Remove background")
    remove_background_all(quality=quality)
    print("  Step 2 — Composite on background with shadow")
    add_custom_background_all(bg_path,
                              shadow_opacity=shadow_opacity,
                              shadow_offset=shadow_offset)
    print("Done. Results in output/custom_bg/")


def main():
    parser = argparse.ArgumentParser(description="removeBG — Product photo editor")
    parser.add_argument("--mode", choices=["glow", "composite"],
                        help="Run a full pipeline non-interactively")
    parser.add_argument("--glow-radius", type=int, default=300,
                        help="Glow spread radius in pixels (default: 300)")
    parser.add_argument("--glow-intensity", type=float, default=1.0,
                        help="Glow strength 0-1 (default: 1.0)")
    parser.add_argument("--bg",
                        help="Background image filename for composite mode")
    parser.add_argument("--shadow-opacity", type=float, default=0.5,
                        help="Shadow darkness 0-1 (default: 0.5)")
    parser.add_argument("--shadow-offset", type=float, default=2.0,
                        help="Shadow offset in pixels (default: 2.0)")
    parser.add_argument("--quality", choices=["fast", "high"], default="high",
                        help="Matting quality vs speed (default: high)")

    args = parser.parse_args()

    if args.mode == "glow":
        run_glow_mode(args.glow_radius, args.glow_intensity, quality=args.quality)
    elif args.mode == "composite":
        if not args.bg:
            print("Error: --bg <filename> is required for composite mode")
            print("Place background images in the backgrounds/ folder")
            return
        bg_path = BACKGROUND_DIR / args.bg
        if not bg_path.exists():
            print(f"Background not found: {bg_path}")
            return
        run_composite_mode(bg_path, args.shadow_opacity, args.shadow_offset, quality=args.quality)
    else:
        run_interactive()


if __name__ == "__main__":
    main()
