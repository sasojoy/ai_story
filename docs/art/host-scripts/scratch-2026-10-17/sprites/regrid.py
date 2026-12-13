"""Mirror each frame of a sprite sheet and re-lay frames on an even grid.
Frames are found as groups of connected ink blobs, so a weapon that reaches past a neighbour's column stays with its owner."""
import numpy as np
from scipy import ndimage
import post


def frames_in_band(a, ink, y0, y1, cols):
    lab, n = ndimage.label(ndimage.binary_dilation(ink[y0:y1], iterations=3))
    colink = ink[y0:y1].sum(axis=0)
    cells = post.merge_to(post.spans(colink > 0, 25), cols)
    while len(cells) < cols:
        i = max(range(len(cells)), key=lambda j: cells[j][1] - cells[j][0])
        x0, x1 = cells[i]; m0, m1 = x0 + (x1 - x0) // 5, x1 - (x1 - x0) // 5
        cut = m0 + int(np.argmin(colink[m0:m1])); cells[i:i + 1] = [[x0, cut], [cut, x1]]
    owner = np.zeros(n + 1, int)
    for c in range(1, n + 1):
        xs = np.nonzero(lab == c)[1]
        share = [((xs >= x0) & (xs < x1)).sum() for x0, x1 in cells]
        owner[c] = int(np.argmax(share))
        if max(share) < 0.8 * len(xs) and len(xs) > 2000:
            print("   blob spans two frames:", c, share)
    out = []
    for f in range(cols):
        m = np.isin(lab, np.nonzero(owner == f)[0]) & (lab > 0)
        ys, xs = np.nonzero(m)
        bx0, bx1 = xs.min(), xs.max() + 1
        crop = np.where(m[:, bx0:bx1, None], a[y0:y1, bx0:bx1], 255)[:, ::-1]
        out.append(crop)
    return out


def regrid(a, rows, cols, ratio, gap=60):
    L = a.mean(axis=2); ink = L < post.WHITE
    bands = post.merge_to(post.spans(ink.any(axis=1), 40), rows)
    assert len(bands) == rows, bands
    grid = [frames_in_band(a, ink, y0, y1, cols) for y0, y1 in bands]
    # every cell the same size, sheet exactly at the target ratio; each row's frames sit on its bottom edge
    cw = max(f.shape[1] for r in grid for f in r) + gap
    ch = max(f.shape[0] for r in grid for f in r) + gap
    if cols * cw < ratio * rows * ch: cw = round(ratio * rows * ch / cols)
    else: ch = round(cols * cw / (ratio * rows))
    c = np.full((rows * ch, cols * cw, 3), 255, np.int16)
    for j, r in enumerate(grid):
        for i, f in enumerate(r):
            x = i * cw + (cw - f.shape[1]) // 2; y = (j + 1) * ch - gap // 2 - f.shape[0]
            c[y:y + f.shape[0], x:x + f.shape[1]] = f
    print("  cell", cw, "x", ch)
    return c


if __name__ == "__main__":
    post.RAW = post.D + "/raw2"; post.OUT = post.D + "/final2"
    for k in ("guan", "bandit", "retainer", "beast"):
        for part, rows, cols, ratio in (("idle_attack", 2, 4, 2), ("hit_fall", 2, 3, 1.5)):
            name = f"foe_{k}_{part}"; print(name)
            post.save(regrid(post.clean_ghosts(post.erase_lines(post.load(name))), rows, cols, ratio), name)
