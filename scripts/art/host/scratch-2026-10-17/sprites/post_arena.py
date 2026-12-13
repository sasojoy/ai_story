import numpy as np, os, zipfile
from PIL import Image, ImageDraw
from scipy import ndimage as ni

def clean(a, t=236):
    """Whiten near-white paper that touches the image border; enclosed highlights stay."""
    lab, _ = ni.label(a.min(axis=2) >= t)
    edge = set(lab[0]) | set(lab[-1]) | set(lab[:, 0]) | set(lab[:, -1]); edge.discard(0)
    a[np.isin(lab, list(edge))] = 255
    return a

def pad(a, ratio):
    H, W = a.shape[:2]
    if W / H < ratio:
        TW = round(H * ratio); c = np.full((H, TW, 3), 255, np.uint8); x = (TW - W) // 2; c[:, x:x + W] = a
    else:
        TH = round(W / ratio); c = np.full((TH, W, 3), 255, np.uint8); y = (TH - H) // 2; c[y:y + H] = a
    return c

