import os

import cv2
import numpy as np
import torch
from PIL import Image
from torchvision import transforms


_MODEL = None
_DEVICE = None

# Input sizes per quality level
_QUALITY_SIZES = {
    "fast": 1024,
    "high": 2048,
}


def _set_cpu_threads():
    n = os.cpu_count() or 4
    torch.set_num_threads(n)


def _get_device():
    global _DEVICE
    if _DEVICE is None:
        _set_cpu_threads()
        if torch.cuda.is_available():
            _DEVICE = "cuda"
        elif torch.backends.mps.is_available():
            _DEVICE = "mps"
        else:
            _DEVICE = "cpu"
    return _DEVICE


def _load_model():
    global _MODEL
    if _MODEL is None:
        from transformers import AutoModelForImageSegmentation
        repo = "ZhengPeng7/BiRefNet_HR-matting"
        _MODEL = AutoModelForImageSegmentation.from_pretrained(repo, trust_remote_code=True)
        _MODEL.to(_get_device())
        _MODEL.eval()
    return _MODEL


def matte(image_bgr, quality="high"):
    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    pil_image = Image.fromarray(rgb)
    orig_w, orig_h = pil_image.size

    input_size = _QUALITY_SIZES.get(quality, 2048)
    w, h = orig_w, orig_h
    if max(w, h) > input_size:
        s = input_size / max(w, h)
        w, h = int(w * s), int(h * s)
        pil_resized = pil_image.resize((w, h), Image.LANCZOS)
    else:
        pil_resized = pil_image

    transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])

    device = _get_device()
    input_tensor = transform(pil_resized).unsqueeze(0).to(device)

    model = _load_model()
    # Match input dtype to model weights (half on MPS, float on CPU)
    model_dtype = next(model.parameters()).dtype
    input_tensor = input_tensor.to(dtype=model_dtype)

    try:
        with torch.no_grad():
            pred = model(input_tensor)
    except Exception as e:
        if device != "cpu":
            device = "cpu"
            input_tensor = input_tensor.cpu().float()
            model = model.cpu().float()
            with torch.no_grad():
                pred = model(input_tensor)
        else:
            raise e

    if isinstance(pred, (list, tuple)):
        pred = pred[0]
    if hasattr(pred, "logits"):
        pred = pred.logits

    pred = pred.squeeze()
    if pred.dim() == 3 and pred.shape[0] == 2:
        pred = torch.sigmoid(pred[1] - pred[0])
    else:
        if pred.min() < 0 or pred.max() > 1:
            pred = torch.sigmoid(pred)

    alpha = pred.cpu().numpy().astype(np.float32)
    if alpha.shape != (orig_h, orig_w):
        alpha = cv2.resize(alpha, (orig_w, orig_h), interpolation=cv2.INTER_LINEAR)

    alpha_u8 = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    bgra = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2BGRA)
    bgra[:, :, 3] = alpha_u8

    return bgra
