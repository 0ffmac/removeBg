import cv2
import numpy as np


def generate_contact_shadow(alpha, blur_radius=15):
    alpha_f = alpha.astype(np.float32) / 255.0
    blurred = cv2.GaussianBlur(alpha_f, (0, 0), blur_radius)
    shadow = np.clip(blurred - alpha_f, 0, 1)
    return shadow.astype(np.float32)
