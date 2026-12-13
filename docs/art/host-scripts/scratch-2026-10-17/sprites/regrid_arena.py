import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ni
for k, n in {"hero_bare_idle": 4, "hero_bare_hit": 3, "hero_bare_kneel": 4, "hero_bare_dodge": 4}.items():
    a = np.array(Image.open(f"final4/{k}.png").convert("RGB")); ink = a.min(axis=2) < 225
    lab, m = ni.label(ni.binary_dilation(ink, iterations=3)); sizes = ni.sum(ink, lab, range(1, m + 1))
    big = sorted([i + 1 for i in np.argsort(sizes)[-n:]], key=lambda l: np.where(lab == l)[1].mean())
    cx = [np.where(lab == l)[1].mean() for l in big]; masks = [lab == l for l in big]
    for i, sz in enumerate(sizes):
        l = i + 1
        if l in big or sz == 0: continue
        x = np.where(lab == l)[1].mean(); j = int(np.argmin([abs(x - c) for c in cx])); masks[j] |= lab == l
    frames = []
    for mk in masks:
        ys, xs = np.where(mk); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        f = np.full((y1 - y0, x1 - x0, 3), 255, np.uint8); sub = mk[y0:y1, x0:x1]; f[sub] = a[y0:y1, x0:x1][sub]
        low = np.where((a[y0:y1, x0:x1].min(axis=2) < 225)[int((y1 - y0) * .8):] & sub[int((y1 - y0) * .8):])[1]
        frames.append((f, int(low.mean())))
    lx = max(an for _, an in frames); rx = max(f.shape[1] - an for f, an in frames); hh = max(f.shape[0] for f, _ in frames)
    side = max(lx + rx, hh) + 60; out = np.full((side, side * n, 3), 255, np.uint8)
    for i, (f, an) in enumerate(frames):
        x = i * side + (side - lx - rx) // 2 + lx - an; y = side - 30 - f.shape[0]
        out[y:y + f.shape[0], x:x + f.shape[1]] = f
    i2 = out.min(axis=2) < 200
    print(k, out.shape[1], out.shape[0], "cell", side, "cross", [int(i2[:, c * side].sum()) for c in range(1, n)])
    Image.fromarray(out).save(f"final4/{k}.png")
