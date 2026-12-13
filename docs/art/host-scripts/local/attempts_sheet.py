"""每個名字一排、列出全部嘗試：python attempts_sheet.py <outdir> <png> name..."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

out, dst, names = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
C = 200
fs = {n: sorted(Path(out, n).glob("out_*.webp"), key=lambda p: (len(p.stem), p.stem)) for n in names}
cols = max(len(v) for v in fs.values())
sheet = Image.new("RGB", (C * cols, len(names) * (C + 14)), (205, 205, 200))
d = ImageDraw.Draw(sheet)
for r, n in enumerate(names):
    for c, f in enumerate(fs[n]):
        im = Image.open(f).convert("RGBA"); im.thumbnail((C - 8, C - 8))
        bg = Image.new("RGBA", im.size, (205, 205, 200, 255)); bg.alpha_composite(im)
        sheet.paste(bg.convert("RGB"), (c * C + 4, r * (C + 14) + 4))
        d.text((c * C + 4, r * (C + 14) + C), f"{n} {f.stem}", fill=0)
sheet.save(dst)
