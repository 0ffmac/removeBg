import cv2
import numpy as np


def apply_edge_spill(rgb, alpha, background, radius=2, strength=0.06):
    dist = cv2.distanceTransform((alpha > 0).astype(np.uint8) * 255, cv2.DIST_L2, 5)

    edge_mask = (dist > 0) & (dist <= radius)
    if not edge_mask.any():
        return rgb

    bg_edge = background[edge_mask].mean(axis=0).astype(np.float32)

    weight = np.zeros(alpha.shape[:2], dtype=np.float32)
    weight[edge_mask] = 1.0
    weight = cv2.GaussianBlur(weight, (0, 0), 0.8)

    alpha_f = alpha.astype(np.float32) / 255.0
    alpha_weight = np.clip(1.0 - alpha_f * 4.0, 0, 1)
    final_weight = weight * alpha_weight * strength

    rgb_f = rgb.astype(np.float32)
    for c in range(3):
        rgb_f[:, :, c] = rgb_f[:, :, c] * (1.0 - final_weight) + bg_edge[c] * final_weight

    return np.clip(rgb_f, 0, 255).astype(np.uint8)
