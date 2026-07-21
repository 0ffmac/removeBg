from pathlib import Path

import streamlit as st
import cv2
import numpy as np

from bg_utils.config import (
    BACKGROUND_DIR,
    CUSTOM_BG_DIR,
    GLOW_DIR,
    INPUT_DIR,
    TRANSPARENT_DIR,
    VALID_EXTENSIONS,
    WHITE_BG_DIR,
)
from bg_utils.io_utils import collect_images
from bg_utils.web_utils import (
    backlight_glow_web,
    custom_bg_web,
    glow_web,
    remove_bg_web,
    save_uploaded_file,
    white_bg_web,
)

st.set_page_config(page_title="removeBG Editor", layout="wide")

for d in [INPUT_DIR, TRANSPARENT_DIR, WHITE_BG_DIR, GLOW_DIR, CUSTOM_BG_DIR, BACKGROUND_DIR]:
    d.mkdir(parents=True, exist_ok=True)

if "files" not in st.session_state:
    st.session_state.files = []
if "selected_indices" not in st.session_state:
    st.session_state.selected_indices = []


def refresh_file_list():
    st.session_state.files = collect_images(INPUT_DIR, VALID_EXTENSIONS)


refresh_file_list()

st.title("removeBG — Product Photo Editor")
st.markdown("Select input files, then run each processing step below.")

with st.sidebar:
    st.header("Input files")

    uploaded = st.file_uploader(
        "Upload new files",
        type=[ext.lstrip(".") for ext in VALID_EXTENSIONS],
        accept_multiple_files=True,
    )
    if uploaded:
        for f in uploaded:
            save_uploaded_file(f)
        refresh_file_list()
        st.rerun()

    files = st.session_state.files
    if not files:
        st.info("No files in input/. Upload some above.")
    else:
        current_count = len(st.session_state.selected_indices)
        all_selected = current_count == len(files)
        toggle_label = "Deselect all" if all_selected else "Select all"
        if st.button(f"{toggle_label} ({len(files)} files)", width="stretch"):
            if all_selected:
                st.session_state.selected_indices = []
            else:
                st.session_state.selected_indices = list(range(len(files)))
            st.rerun()

        selected = []
        for i, f in enumerate(files):
            checked = i in st.session_state.selected_indices
            if st.checkbox(f.name, value=checked, key=f"f_{i}"):
                selected.append(i)
        st.session_state.selected_indices = selected
        st.divider()
        st.caption(f"{len(selected)} of {len(files)} selected")

        _, col_b, _ = st.columns(3)
        with col_b:
            if st.button("Refresh", width="stretch"):
                refresh_file_list()
                st.rerun()

selected_files = [files[i] for i in st.session_state.selected_indices] if files else []
selected_stems = {f.stem for f in selected_files}

tab_remove, tab_white, tab_glow, tab_custom, tab_results = st.tabs([
    "1. Remove background",
    "2. White background",
    "3. Glow",
    "4. Custom background",
    "Results",
])

with tab_remove:
    st.subheader("Remove background")
    if not selected_files:
        st.warning("Select files in the sidebar first.")
    else:
        quality = st.radio(
            "Quality vs speed",
            ["high", "fast"],
            horizontal=True,
            index=0,
            help="High: best alpha quality (2048px). Fast: ~3-5x faster (1024px), good for preview.",
        )
        if st.button("Remove background", type="primary", width="stretch"):
            progress = st.progress(0)
            status = st.empty()
            results = remove_bg_web(selected_files, progress, status, quality=quality)
            progress.empty()
            status.empty()

            ok = sum(1 for r in results if r[1] == "OK")
            fail = [(n, e) for n, e in results if e != "OK"]
            if fail:
                with st.expander(f"{len(fail)} file(s) had issues"):
                    for name, err in fail:
                        st.write(f"**{name}**: {err}")

            st.success(f"Background removal done — {ok}/{len(results)} files OK")
            refresh_file_list()
            st.rerun()

with tab_white:
    st.subheader("Add white background")
    pngs = sorted(TRANSPARENT_DIR.glob("*.png"))
    existing_jpgs = {p.stem for p in WHITE_BG_DIR.glob("*.jpg")}
    pending = [p for p in pngs if p.stem not in existing_jpgs]

    col_a, col_b, _ = st.columns([1, 1, 3])
    col_a.metric("Transparent PNGs", len(pngs))
    col_b.metric("White backgrounds done", len(existing_jpgs))

    if not pngs:
        st.warning("No transparent PNGs found. Run remove background first.")
    elif not pending:
        st.success("All transparent PNGs already have white backgrounds.")
    else:
        pending_selected = [p for p in pending if p.stem in selected_stems]
        if not selected_stems or not pending_selected:
            st.info("Select files in the sidebar to process.")
        else:
            st.caption(f"{len(pending_selected)} of {len(pending)} pending file(s) match your selection")
            if st.button("Add white background", type="primary", width="stretch"):
                progress = st.progress(0)
                status = st.empty()
                stems_to_do = [p.stem for p in pending_selected]
                white_bg_web(stems_to_do, progress, status)
                progress.empty()
                status.empty()
                st.success(f"White backgrounds added for {len(stems_to_do)} file(s)")
                st.rerun()

with tab_glow:
    st.subheader("Add glow effect on white background")

    glow_mode = st.radio(
        "Glow type",
        ["Backlight glow", "Ambient glow"],
        horizontal=True,
        help="Backlight: sampled color with controllable spread. Ambient: bleeds original colors.",
    )

    pngs = sorted(TRANSPARENT_DIR.glob("*.png"))
    existing_glow = {p.stem for p in GLOW_DIR.glob("*.jpg")}
    pending_glow = [p for p in pngs if p.stem not in existing_glow]

    col_a, col_b, _ = st.columns([1, 1, 3])
    col_a.metric("Transparent PNGs", len(pngs))
    col_b.metric("Glow done", len(existing_glow))

    if not pngs:
        st.warning("No transparent PNGs found. Run remove background first.")
    elif not pending_glow:
        st.success("All transparent PNGs already have glow versions.")
    else:
        pending_selected = [p for p in pending_glow if p.stem in selected_stems]
        if not selected_stems or not pending_selected:
            st.info("Select files in the sidebar to process.")
        else:
            if glow_mode == "Ambient glow":
                glow_pct = st.slider(
                    "Glow intensity (%)",
                    min_value=0, max_value=100, value=60, step=5,
                    help="Higher = more of the original background color bleeds through.",
                )
                st.caption(f"{len(pending_selected)} of {len(pending_glow)} pending file(s)")
                if st.button("Add ambient glow", type="primary", width="stretch"):
                    progress = st.progress(0)
                    status = st.empty()
                    stems_to_do = [p.stem for p in pending_selected]
                    glow_web(stems_to_do, glow_pct, progress, status)
                    progress.empty()
                    status.empty()
                    st.success(f"Ambient glow added for {len(stems_to_do)} file(s)")
                    st.rerun()
            else:
                col_r, col_i, _ = st.columns([1, 1, 2])
                with col_r:
                    glow_radius = st.slider(
                        "Glow radius (px)",
                        min_value=10, max_value=800, value=300, step=10,
                        help="Radial spread from the star center. Larger = wider glow pool.",
                    )
                with col_i:
                    glow_intensity = st.slider(
                        "Glow intensity",
                        min_value=0.0, max_value=1.0, value=1.0, step=0.05,
                        help="Strength of the glow effect.",
                    )
                st.caption(f"{len(pending_selected)} of {len(pending_glow)} pending file(s)")
                if st.button("Add backlight glow", type="primary", width="stretch"):
                    progress = st.progress(0)
                    status = st.empty()
                    stems_to_do = [p.stem for p in pending_selected]
                    backlight_glow_web(stems_to_do, glow_radius, glow_intensity,
                                       progress, status)
                    progress.empty()
                    status.empty()
                    st.success(f"Backlight glow added for {len(stems_to_do)} file(s)")
                    st.rerun()

with tab_custom:
    st.subheader("Add custom background")
    pngs = sorted(TRANSPARENT_DIR.glob("*.png"))
    existing_custom = {p.stem for p in CUSTOM_BG_DIR.glob("*.jpg")}
    pending_custom = [p for p in pngs if p.stem not in existing_custom]

    col_a, col_b, _ = st.columns([1, 1, 3])
    col_a.metric("Transparent PNGs", len(pngs))
    col_b.metric("Custom backgrounds done", len(existing_custom))

    if not pngs:
        st.warning("No transparent PNGs found. Run remove background first.")
    elif not pending_custom:
        st.success("All transparent PNGs already have custom backgrounds.")
    else:
        backgrounds = sorted(
            p for p in BACKGROUND_DIR.iterdir()
            if p.suffix.lower() in VALID_EXTENSIONS
        )
        if not backgrounds:
            st.warning("No background images found. Place images in the 'backgrounds/' folder.")
        else:
            bg_options = {bg.name: bg for bg in backgrounds}
            selected_bg = st.selectbox(
                "Choose a background image",
                options=list(bg_options.keys()),
                help="Images from the backgrounds/ folder",
            )
            bg_path = bg_options[selected_bg]

            pending_selected = [p for p in pending_custom if p.stem in selected_stems]
            if not selected_stems or not pending_selected:
                st.info("Select files in the sidebar to process.")
            else:
                with st.expander("Shadow settings", expanded=False):
                    col_a, col_b = st.columns(2)
                    with col_a:
                        shadow_opacity = st.slider(
                            "Shadow darkness",
                            min_value=0.0, max_value=1.0, value=0.5, step=0.05,
                            help="0 = no shadow, 1.0 = maximum",
                        )
                    with col_b:
                        shadow_offset = st.slider(
                            "Shadow offset (px)",
                            min_value=0.0, max_value=12.0, value=2.0, step=0.5,
                            help="Pixels the shadow is shifted down-right",
                        )
                st.caption(f"{len(pending_selected)} of {len(pending_custom)} pending file(s) match your selection")
                if st.button("Add custom background", type="primary", width="stretch"):
                    progress = st.progress(0)
                    status = st.empty()
                    stems_to_do = [p.stem for p in pending_selected]
                    custom_bg_web(stems_to_do, bg_path, progress, status,
                                  shadow_opacity=shadow_opacity,
                                  shadow_offset=shadow_offset)
                    progress.empty()
                    status.empty()
                    st.success(f"Custom backgrounds added for {len(stems_to_do)} file(s)")
                    st.rerun()

with tab_results:
    st.subheader("Preview results")

    if not selected_files:
        st.info("Select files in the sidebar to preview.")
    else:
        if len(selected_files) > 1:
            preview_names = [f"{f.stem} (original)" for f in selected_files]
            preview_choice = st.selectbox("File to preview", preview_names, key="preview_sel")
            idx = preview_names.index(preview_choice)
            sel = selected_files[idx]
        else:
            sel = selected_files[0]

        stem = sel.stem

        col_orig, col_trans, col_white, col_glow, col_custom = st.columns(5)
        with col_orig:
            st.caption("Original")
            img = cv2.imread(str(sel))
            if img is not None:
                st.image(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), width="stretch")

        with col_trans:
            st.caption("Transparent")
            p = TRANSPARENT_DIR / f"{stem}.png"
            if p.exists():
                rgba = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
                if rgba is not None:
                    bg = np.full((*rgba.shape[:2], 3), 200, dtype=np.uint8)
                    alpha = rgba[:, :, 3] / 255.0
                    for c in range(3):
                        bg[:, :, c] = (rgba[:, :, c] * alpha + bg[:, :, c] * (1 - alpha)).astype(np.uint8)
                    st.image(bg, width="stretch")
            else:
                st.caption("—")

        with col_white:
            st.caption("White bg")
            p = WHITE_BG_DIR / f"{stem}.jpg"
            if p.exists():
                st.image(str(p), width="stretch")
            else:
                st.caption("—")

        with col_glow:
            st.caption("Glow")
            p = GLOW_DIR / f"{stem}.jpg"
            if p.exists():
                st.image(str(p), width="stretch")
            else:
                st.caption("—")

        with col_custom:
            st.caption("Custom bg")
            p = CUSTOM_BG_DIR / f"{stem}.jpg"
            if p.exists():
                st.image(str(p), width="stretch")
            else:
                st.caption("—")

        st.divider()

        out_dirs = {
            "transparent": TRANSPARENT_DIR,
            "white_bg": WHITE_BG_DIR,
            "glow": GLOW_DIR,
            "custom_bg": CUSTOM_BG_DIR,
        }
        for label, directory in out_dirs.items():
            files_in_dir = sorted(directory.glob(f"{stem}*"))
            if files_in_dir:
                for fp in files_in_dir:
                    with open(fp, "rb") as fh:
                        st.download_button(
                            label=f"Download {fp.name}",
                            data=fh,
                            file_name=fp.name,
                            mime="image/png" if fp.suffix == ".png" else "image/jpeg",
                        )
