import cv2
import numpy as np


def refine_alpha(alpha):
    alpha = cv2.medianBlur(alpha, 3)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, kernel)

    alpha = cv2.GaussianBlur(alpha.astype(np.float32), (0, 0), 0.5)

    return np.clip(alpha, 0, 255).astype(np.uint8)
