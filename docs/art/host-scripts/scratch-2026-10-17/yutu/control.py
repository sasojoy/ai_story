"""Turn the alignment guide into a clean layout map: only paper, region washes, mountains, hills, forests and rivers.
Text, location dots, roads, grid and outlines are relabelled from the nearest clean pixel."""
import numpy as np
from PIL import Image
from scipy import ndimage

a = np.array(Image.open("guide.png").convert("RGB")).astype(int)
CLS = {  # label: (guide colours, output colour)
    0: ([(244, 238, 226), (243, 238, 226), (244, 238, 225)], (241, 232, 214)),           # paper
    1: ([(240, 225, 199), (240, 225, 198), (240, 225, 200)], (233, 214, 182)),           # region wash
    2: ([(167, 172, 160), (165, 164, 146), (173, 172, 153), (170, 172, 166)], (120, 132, 140)),  # mountain
    3: ([(199, 191, 164), (194, 192, 157)], (178, 176, 150)),                            # hill
    4: ([(197, 201, 183)], (110, 135, 100)),                                             # forest
    5: ([(119, 161, 188), (141, 172, 188)], (110, 160, 175)),                            # river
    6: ([(197, 167, 112)], (190, 150, 85)),                                              # yellow river
}
DIRTY = [(154, 79, 64), (167, 143, 119), (222, 221, 219), (227, 214, 193), (212, 209, 196), (60, 60, 60), (100, 90, 80), (189, 201, 201), (164, 179, 181), (235, 225, 206), (240, 232, 217), (120, 80, 70), (200, 120, 100)]
pal = [(c, k) for k, (cols, _) in CLS.items() for c in cols] + [(c, -1) for c in DIRTY]
P = np.array([c for c, _ in pal]); K = np.array([k for _, k in pal])
d = np.stack([np.abs(a - p).sum(axis=2) for p in P])
lab = K[d.argmin(axis=0)]
# shrink unknown-adjacent noise: text anti-aliasing produces stray matches, so open each class slightly
unknown = lab < 0
idx = ndimage.distance_transform_edt(unknown, return_distances=False, return_indices=True)
lab = lab[idx[0], idx[1]]
lab = ndimage.median_filter(lab, size=7)
# drop small blobs of any feature class (text strokes, dots, road scraps), then refill from neighbours
for k in (2, 3, 4, 5, 6):
    cc, n = ndimage.label(lab == k)
    sizes = ndimage.sum(np.ones_like(cc), cc, range(1, n + 1))
    for i, sz in enumerate(sizes, 1):
        if sz < {5: 600, 6: 600, 3: 4000}.get(k, 8000): lab[cc == i] = -1
# hills and forests share colours: compact blobs are forests, long thin ones are hills
cc, n = ndimage.label((lab == 3) | (lab == 4))
for i, sl in enumerate(ndimage.find_objects(cc), 1):
    h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
    fill = (cc[sl] == i).sum() / (h * w)
    lab[cc == i] = 4 if (fill > 0.45 and max(h, w) / min(h, w) < 2.2) else 3
unknown = lab < 0
idx = ndimage.distance_transform_edt(unknown, return_distances=False, return_indices=True)
lab = lab[idx[0], idx[1]]
lab = ndimage.median_filter(lab, size=9)
# the small unlabelled hill east of the Lüliang range is thinner than the blob filter allows; redraw it from the guide
from PIL import ImageDraw
im = Image.fromarray(lab.astype(np.uint8)); ImageDraw.Draw(im).line([(298, 1120), (398, 1199)], fill=3, width=34)
lab = np.array(im).astype(int); lab[lab == 255] = -1
out = np.zeros(a.shape, np.uint8)
for k, (_, c) in CLS.items(): out[lab == k] = c
Image.fromarray(out).save("control.png")
np.save("labels.npy", lab.astype(np.int8))
print(np.bincount(lab.ravel()))
