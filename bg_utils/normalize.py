import cv2
import numpy as np


def normalize_product(rgba, target_size=2048, rotation_deg=25, scale_frac=0.70):
    mask = rgba[:, :, 3] > 0
    if not mask.any():
        return rgba

    moments = cv2.moments(mask.astype(np.uint8) * 255)
    if moments["m00"] == 0:
        return rgba

    cx = int(moments["m10"] / moments["m00"])
    cy = int(moments["m01"] / moments["m00"])

    coords = cv2.findNonZero(mask.astype(np.uint8) * 255)
    if coords is None:
        return rgba
    _, _, bw, bh = cv2.boundingRect(coords)
    product_height = max(bh, 1)
    scale = (target_size * scale_frac) / product_height

    M = cv2.getRotationMatrix2D((cx, cy), rotation_deg, scale)
    M[0, 2] += target_size / 2 - cx
    M[1, 2] += target_size / 2 - cy

    result = cv2.warpAffine(
        rgba, M, (target_size, target_size),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0, 0),
    )
    return result
