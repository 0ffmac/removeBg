import cv2
import numpy as np

from .config import LINEAR_COMPOSITING
from .refinement import refine_foreground, srgb_to_linear, linear_to_srgb


# ── Color space (delegated to refinement for single source of truth) ──

def srgb_to_linear(img):
    from .refinement.compose import srgb_to_linear as _impl
    return _impl(img)


def linear_to_srgb(img):
    from .refinement.compose import linear_to_srgb as _impl
    return _impl(img)


# ── Compositing ───────────────────────────────────────────────────────

def composite_premultiplied(rgba, background_bgr, linear=LINEAR_COMPOSITING):
    rgba_f = rgba.astype(np.float32) / 255.0
    bg_f = background_bgr.astype(np.float32) / 255.0
    alpha = rgba_f[:, :, 3]

    if linear:
        rgb = srgb_to_linear(rgba[:, :, :3])
        bg_lin = srgb_to_linear(background_bgr)
    else:
        rgb = rgba_f[:, :, :3]
        bg_lin = bg_f

    premul = rgb * alpha[:, :, None]
    result_lin = premul + bg_lin * (1.0 - alpha[:, :, None])

    if linear:
        result = linear_to_srgb(result_lin)
    else:
        result = (np.clip(result_lin, 0, 1) * 255).astype(np.uint8)
    return result


def composite_on_white(rgba, linear=LINEAR_COMPOSITING):
    h, w = rgba.shape[:2]
    white = np.full((h, w, 3), 255, dtype=np.uint8)
    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]
    rgb, alpha, _ = refine_foreground(rgb, alpha, white)
    rgba_refined = np.dstack([rgb, alpha])
    return composite_premultiplied(rgba_refined, white, linear=linear)


# ── Custom background compositing ─────────────────────────────────────

def composite_with_shadow(rgba, background_bgr,
                          shadow_opacity=0.5, shadow_offset=2.0,
                          linear=LINEAR_COMPOSITING):
    h, w = rgba.shape[:2]
    bg_h, bg_w = background_bgr.shape[:2]
    scale = max(w / bg_w, h / bg_h)
    new_w = int(bg_w * scale)
    new_h = int(bg_h * scale)
    interp = cv2.INTER_LANCZOS4 if scale > 1.0 else cv2.INTER_AREA
    resized = cv2.resize(background_bgr, (new_w, new_h), interpolation=interp)
    ox = (new_w - w) // 2
    oy = (new_h - h) // 2
    bg = resized[oy:oy + h, ox:ox + w]

    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]
    rgb, alpha, contact_shadow_mask = refine_foreground(rgb, alpha, bg)

    if contact_shadow_mask is not None:
        shadow = contact_shadow_mask * shadow_opacity
        if shadow_offset > 0:
            M = np.float32([[1, 0, shadow_offset], [0, 1, shadow_offset]])
            shadow = cv2.warpAffine(
                shadow, M, (w, h),
                borderMode=cv2.BORDER_CONSTANT, borderValue=0,
            )
        darkness = 1.0 - np.clip(shadow, 0, 1)
        bg = (bg.astype(np.float32) * darkness[:, :, None]).astype(np.uint8)

    rgba_refined = np.dstack([rgb, alpha])
    result = composite_premultiplied(rgba_refined, bg, linear=linear)
    return result


# ── Glow ──────────────────────────────────────────────────────────────

def composite_with_glow(original_bgr, mask, glow_percent=60, max_work_dim=1024):
    h, w = original_bgr.shape[:2]
    scale = min(max_work_dim / max(h, w), 1.0)

    if scale < 1.0:
        small_w = int(w * scale)
        small_h = int(h * scale)
        small_bgr = cv2.resize(original_bgr, (small_w, small_h), interpolation=cv2.INTER_AREA)
        small_mask = cv2.resize(mask, (small_w, small_h), interpolation=cv2.INTER_NEAREST)
    else:
        small_bgr = original_bgr
        small_mask = mask

    sw, sh = small_w if scale < 1.0 else w, small_h if scale < 1.0 else h
    white = np.full((sh, sw, 3), 255, dtype=np.uint8)

    coords = cv2.findNonZero(small_mask)
    if coords is None:
        glow_small = white
    else:
        _, _, bw, bh = cv2.boundingRect(coords)
        object_diameter = max(bw, bh)
        glow_radius = max(object_diameter, 1)

        small_mask_f32 = small_mask.astype(np.float32) / 255.0

        dist = cv2.distanceTransform((small_mask_f32 * 255).astype(np.uint8), cv2.DIST_L2, 5)
        dist = dist.astype(np.float32)

        falloff = np.clip(1.0 - dist / glow_radius, 0.0, 1.0)

        is_background = (small_mask == 0).astype(np.float32)
        weight = falloff * is_background * (glow_percent / 100.0)
        weight = cv2.GaussianBlur(weight, (0, 0), max(1, glow_radius // 8))

        blurred = cv2.GaussianBlur(small_bgr, (0, 0), max(1, glow_radius // 4))

        glow_small = np.zeros_like(small_bgr)
        for c in range(3):
            bg_color = white[:, :, c].astype(np.float32)
            glow_color = blurred[:, :, c].astype(np.float32)
            blended = bg_color * (1.0 - weight) + glow_color * weight
            glow_small[:, :, c] = blended.astype(np.uint8)

    if scale < 1.0:
        glow_full = cv2.resize(glow_small, (w, h), interpolation=cv2.INTER_LINEAR)
    else:
        glow_full = glow_small

    mask_f32 = mask.astype(np.float32) / 255.0
    result = np.zeros_like(original_bgr)
    for c in range(3):
        result[:, :, c] = (
            original_bgr[:, :, c].astype(np.float32) * mask_f32
            + glow_full[:, :, c].astype(np.float32) * (1.0 - mask_f32)
        ).astype(np.uint8)

    return result


# ── Backlight glow (paper star with light behind) ─────────────────────

def _sample_glow_color(original_bgr, alpha, sample_radius):
    alpha_mask = (alpha > 10).astype(np.uint8) * 255
    kernel_size = max(3, int(sample_radius)) | 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
    dilated = cv2.dilate(alpha_mask, kernel)
    ring = (dilated > 0) & (alpha <= 10)
    if ring.any():
        return original_bgr[ring].mean(axis=0).astype(np.float32)
    bg_mask = alpha <= 10
    if bg_mask.any():
        return original_bgr[bg_mask].mean(axis=0).astype(np.float32)
    return np.array([200.0, 200.0, 200.0], dtype=np.float32)


def backlight_glow(rgba, original_bgr, glow_radius=300, glow_intensity=1.0):
    h, w = rgba.shape[:2]
    alpha = rgba[:, :, 3]

    max_dim = max(w, h)
    sample_radius = min(glow_radius, max_dim // 4)
    glow_color = _sample_glow_color(original_bgr, alpha, sample_radius)

    # 1. Edge-based glow: blur-subtract around the object contour
    alpha_f = alpha.astype(np.float32) / 255.0
    blurred = cv2.GaussianBlur(alpha_f, (0, 0), glow_radius)
    edge_glow = np.clip(blurred - alpha_f, 0, 1)
    edge_glow = edge_glow ** 0.5

    # 2. Radial glow: circular spotlight from center
    moments = cv2.moments(alpha)
    cx = int(moments['m10'] / moments['m00']) if moments['m00'] > 0 else w // 2
    cy = int(moments['m01'] / moments['m00']) if moments['m00'] > 0 else h // 2
    Y, X = np.ogrid[:h, :w]
    dist = np.sqrt((X - cx)**2 + (Y - cy)**2)
    t = np.clip(dist / (max_dim * 0.7), 0, 1)
    radial_glow = 1.0 - t * t * (3.0 - 2.0 * t)
    radial_glow = radial_glow ** 0.8

    # Combine: visible wherever either glow is strong
    glow_mask = np.maximum(edge_glow, radial_glow) * glow_intensity
    glow_mask = np.clip(glow_mask, 0, 1)

    white = np.full((h, w, 3), 255, dtype=np.uint8)
    canvas = white.astype(np.float32)
    for c in range(3):
        canvas[:, :, c] = canvas[:, :, c] * (1.0 - glow_mask) + glow_color[c] * glow_mask
    canvas = np.clip(canvas, 0, 255).astype(np.uint8)

    result = composite_premultiplied(rgba, canvas, linear=True)
    return result
