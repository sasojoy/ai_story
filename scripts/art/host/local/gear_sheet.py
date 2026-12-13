"""拼審圖用的格子：python gear_sheet.py <outdir> <png> [name ...]；每個名字取最新一張（或 final）。底色淡灰好看出去背。"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(sys.argv[1]); dst = sys.argv[2]; names = sys.argv[3:]
if not names:
    names = sorted(p.name for p in OUT.iterdir() if p.is_dir())
cells = []
for n in names:
    d = OUT / n
    f = d / "final.webp" if (d / "final.webp").exists() else max(d.glob("out_*.webp"), key=lambda p: int(p.stem.split("_")[1]))
    cells.append((f"{n} {f.stem}", Image.open(f).convert("RGBA")))
C = 280; cols = 6; rows = (len(cells) + cols - 1) // cols
sheet = Image.new("RGB", (cols * C, rows * (C + 20)), (205, 205, 200))
dr = ImageDraw.Draw(sheet)
for i, (label, im) in enumerate(cells):
    im.thumbnail((C - 10, C - 10))
    x, y = (i % cols) * C, (i // cols) * (C + 20)
    bg = Image.new("RGBA", im.size, (205, 205, 200, 255)); bg.alpha_composite(im)
    sheet.paste(bg.convert("RGB"), (x + (C - im.width) // 2, y + 5 + (C - 10 - im.height) // 2))
    dr.text((x + 4, y + C + 4), label, fill=(0, 0, 0))
sheet.save(dst)
