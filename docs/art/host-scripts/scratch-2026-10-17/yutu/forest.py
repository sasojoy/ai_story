"""Repaint each forest patch of the chosen map on its own crop, then feather it back in place."""
import importlib.util, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
from concurrent.futures import ThreadPoolExecutor
spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)
D = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2"
base = Image.open(D + "/yutu/base_c.png").convert("RGB"); W, H = base.size
lab = np.load(D + "/yutu/labels.npy"); sx, sy = W / lab.shape[1], H / lab.shape[0]
cc, n = ndimage.label(lab == 4)
boxes = []
for sl in ndimage.find_objects(cc):
    cy, cx = (sl[0].start + sl[0].stop) / 2 * sy, (sl[1].start + sl[1].stop) / 2 * sx
    half = max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) * max(sx, sy) * 0.85
    x0, y0 = int(max(0, cx - half)), int(max(0, cy - half)); x1, y1 = int(min(W, cx + half)), int(min(H, cy + half))
    boxes.append((x0, y0, x1, y1))
P = """Repaint this crop of a Chinese ink-wash map. The dark green square patch in the middle is a forest: replace the flat green square fill with loose clusters of dark-green moss dots (dian tai) and a few small ink tree clumps, irregular soft edges, warm cream paper showing between the clumps, covering roughly the same area as the green patch. Everything else in the crop — the paper colour and texture, any colour wash, mountain, hill or river — stays exactly the same and in the same place, so the crop can be pasted back seamlessly. No text, no buildings, no roads, no frame."""
def run(i):
    x0, y0, x1, y1 = boxes[i]
    src = f"{D}/yutu/forest_{i}_src.png"; base.crop(boxes[i]).save(src)
    for _ in range(3):
        try: nb.generate(P, f"{D}/yutu/forest_{i}.png", [src], "1:1", "2K"); return i, "ok"
        except Exception as e: err = str(e)
    return i, "ERROR " + err[:200]
if __name__ == "__main__":
    print(boxes)
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(run, range(len(boxes))): print(r, flush=True)
    out = base.copy()
    for i, (x0, y0, x1, y1) in enumerate(boxes):
        w, h = x1 - x0, y1 - y0
        patch = Image.open(f"{D}/yutu/forest_{i}.png").convert("RGB").resize((w, h), Image.LANCZOS)
        m = Image.new("L", (w, h), 0); b = int(min(w, h) * 0.18)
        m.paste(255, (b, b, w - b, h - b)); m = m.filter(ImageFilter.GaussianBlur(b / 2))
        out.paste(patch, (x0, y0), m)
    out.save(D + "/yutu/base_c_forest.png")
