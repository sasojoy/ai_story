"""Seamless crops for the town/temple/ford/hill/camp background layers (same sizes as the wild set)."""
import numpy as np, post

post.RAW = post.D + "/raw3"; post.OUT = post.D + "/final3"
TARGET_H = 971


def trim_blank(a):
    """Cut-out layers: trim at near-empty columns close to both ends so the strip tiles without ghosting."""
    ink = (a.mean(axis=2) < 225).sum(axis=0); W = a.shape[1]; e = int(W * 0.2)
    ok = ink <= 2
    left, right = np.nonzero(ok[:e])[0], np.nonzero(ok[W - e:])[0]
    if len(left) and len(right):
        x0, x1 = left[len(left) // 2], W - e + right[len(right) // 2]
        print("  trim", x0, x1); return a[:, x0:x1]
    print("  crossfade"); return post.seamless(a)


def strip(t, ratio):
    """Repeat a seamless tile n times so the strip is ratio:1 and about TARGET_H tall, cropped from the bottom."""
    w, H = t.shape[1], t.shape[0]
    n = max(1, round(ratio * TARGET_H / w))
    while n > 1 and n * w / ratio > H: n -= 1
    s = np.concatenate([t] * n, axis=1); h = round(s.shape[1] / ratio)
    if h > H: s = np.concatenate([np.full((h - H, s.shape[1], 3), 255, np.int16), s])
    return s[s.shape[0] - h:]


if __name__ == "__main__":
    for k in ("town", "temple", "ford", "hill", "camp"):
        post.save(strip(trim_blank(post.load(f"bg_{k}_mid")), 3), f"bg_{k}_mid")
        post.save(strip(post.seamless(post.load(f"bg_{k}_ground")), 6), f"bg_{k}_ground")
        post.save(strip(trim_blank(post.load(f"bg_{k}_front")), 6), f"bg_{k}_front")
