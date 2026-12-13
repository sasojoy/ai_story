import numpy as np
from PIL import Image

D = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2/sprites"
RAW, OUT = D + "/raw", D + "/final"
WHITE = 238


def load(k):
    return np.array(Image.open(f"{RAW}/{k}.png").convert("RGB")).astype(np.int16)


def erase_lines(a):
    """Remove thin drawn ground lines: dark pixels whose rows 8px above and below are white."""
    L = a.mean(axis=2); H, W = L.shape
    for y in [y for y in range(H) if (L[y] < 200).sum() > W * 0.25]:
        up, dn = L[max(0, y - 8)], L[min(H - 1, y + 8)]
        for yy in range(max(0, y - 3), min(H, y + 4)):
            m = (L[yy] < WHITE) & (up > 225) & (dn > 225)
            a[yy][m] = 255
    return a


def clean_ghosts(a, step=4):
    """Whiten isolated pale smudges: connected blobs with no stroke darker than lum 170."""
    from collections import deque
    L = a.mean(axis=2); small = L[::step, ::step]; h, w = small.shape
    ink = small < WHITE; seen = np.zeros_like(ink); removed = 0
    for sy in range(h):
        for sx in range(w):
            if not ink[sy, sx] or seen[sy, sx]: continue
            q = deque([(sy, sx)]); seen[sy, sx] = True; pts = []
            while q:
                y, x = q.popleft(); pts.append((y, x))
                for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= ny < h and 0 <= nx < w and ink[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True; q.append((ny, nx))
            ys = [p[0] for p in pts]; xs = [p[1] for p in pts]
            y0, y1, x0, x1 = min(ys) * step, (max(ys) + 1) * step, min(xs) * step, (max(xs) + 1) * step
            if L[y0:y1, x0:x1].min() > 170 and len(pts) > 20:
                region = a[y0:y1, x0:x1]; region[L[y0:y1, x0:x1] > 150] = 255; removed += 1
    return a


def spans(mask, min_gap):
    """Contiguous True runs in a 1-D mask, merging runs separated by < min_gap."""
    runs, start = [], None
    for i, v in enumerate(list(mask) + [False]):
        if v and start is None: start = i
        if not v and start is not None: runs.append([start, i]); start = None
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] < min_gap: merged[-1][1] = r[1]
        else: merged.append(r)
    return merged


def merge_to(runs, n):
    while len(runs) > n:
        gaps = [runs[i + 1][0] - runs[i][1] for i in range(len(runs) - 1)]
        i = gaps.index(min(gaps)); runs[i][1] = runs[i + 1][1]; del runs[i + 1]
    return runs


def flip_cells(a, rows, cols):
    """Mirror each frame in place so the character faces the other way, keeping frame order."""
    L = a.mean(axis=2); ink = L < WHITE
    bands = merge_to(spans(ink.any(axis=1), 40), rows)
    assert len(bands) == rows, bands
    for y0, y1 in bands:
        colink = ink[y0:y1].sum(axis=0)
        cells = merge_to(spans(colink > 0, 25), cols)
        while len(cells) < cols:  # frames touching: split the widest span at its thinnest column
            i = max(range(len(cells)), key=lambda j: cells[j][1] - cells[j][0])
            x0, x1 = cells[i]; m0, m1 = x0 + (x1 - x0) // 5, x1 - (x1 - x0) // 5
            cut = m0 + int(np.argmin(colink[m0:m1]))
            cells[i:i + 1] = [[x0, cut], [cut, x1]]
        assert len(cells) == cols, (y0, cells)
        print("  cells", y0, y1, cells)
        for x0, x1 in cells:
            a[y0:y1, x0:x1] = a[y0:y1, x0:x1][:, ::-1]
    return a


def pad_to(a, ratio):
    H, W = a.shape[:2]
    if W / H < ratio:
        TW = round(H * ratio); c = np.full((H, TW, 3), 255, np.int16); x = (TW - W) // 2; c[:, x:x + W] = a
    else:
        TH = round(W / ratio); c = np.full((TH, W, 3), 255, np.int16); y = (TH - H) // 2; c[y:y + H] = a
    return c


def seamless(a, frac=0.08):
    """Cross-fade the right edge into the left edge so the strip tiles horizontally."""
    H, W = a.shape[:2]; o = int(W * frac)
    t = np.linspace(1, 0, o)[None, :, None]
    out = a[:, :W - o].astype(float).copy()
    out[:, :o] = a[:, W - o:] * t + a[:, :o] * (1 - t)
    return out.astype(np.int16)


def save(a, name):
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(f"{OUT}/{name}.png")
    print(name, a.shape[1], "x", a.shape[0], round(a.shape[1] / a.shape[0], 3))


if __name__ == "__main__":
    import os
    os.makedirs(OUT, exist_ok=True)
    save(np.array(Image.open(D + "/hero_run.png").convert("RGB")).astype(np.int16), "hero_run")
    for k, r in [("hero_idle", 4), ("hero_pickup", 1.5), ("hero_lift", 3), ("hero_slash", 1.5), ("hero_hit", 3),
                 ("hero_kneel", 4), ("hero_meditate", 4), ("hero_push", 4)]:
        save(pad_to(clean_ghosts(erase_lines(load(k))), r), k)
    save(pad_to(flip_cells(clean_ghosts(erase_lines(load("foe_idle_attack"))), 2, 4), 2), "foe_idle_attack")
    save(pad_to(flip_cells(clean_ghosts(erase_lines(load("foe_hit_fall"))), 2, 3), 1.5), "foe_hit_fall")
    # backgrounds: crop, then make seamless; 6:1 layers are two seamless tiles side by side
    far = seamless(load("bg_wild_far")); H, W = far.shape[:2]; h = W // 3; y = (H - h) // 2
    save(far[y:y + h], "bg_wild_far")
    mid = seamless(load("bg_wild_mid")); save(mid[H - h:], "bg_wild_mid")
    for k in ("bg_wild_ground", "bg_wild_front"):
        t = seamless(load(k)); tile = np.concatenate([t, t], axis=1); h = tile.shape[1] // 6
        save(tile[tile.shape[0] - h:], k)
