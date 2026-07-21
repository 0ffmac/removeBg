import cv2
import numpy as np


def decontaminate_edges(rgb, alpha):
    alpha_f = alpha.astype(np.float32) / 255.0
    rgb_f = rgb.astype(np.float32)
    mean_rgb = rgb_f.mean(axis=2)
    trusted = (alpha_f > 0.95) & (mean_rgb > 30)
    if trusted.sum() < 50:
        return rgb

    trusted_u8 = (trusted * 255).astype(np.uint8)
    h, w = rgb.shape[:2]
    _, labels = cv2.distanceTransformWithLabels(
        trusted_u8, cv2.DIST_L2, 5, cv2.DIST_LABEL_PIXEL
    )
    labels_flat = labels.ravel().astype(np.int64) - 1
    rgb_flat = rgb_f.reshape(-1, 3)
    decontam = rgb_flat[labels_flat].reshape(h, w, 3)
    darkness = 1.0 - mean_rgb / 255.0
    blend = np.clip(darkness * (1.0 - alpha_f) * 2.0, 0, 1)
    blend[alpha_f < 0.05] = 0
    result_rgb = rgb_f * (1.0 - blend[:, :, None]) + decontam * blend[:, :, None]
    result_rgb = np.clip(result_rgb, 0, 255).astype(np.uint8)
    return result_rgb
