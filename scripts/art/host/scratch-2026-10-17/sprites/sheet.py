import sys
from PIL import Image, ImageDraw, ImageFont
D, out, keys = sys.argv[1], sys.argv[2], sys.argv[3:]
font = ImageFont.truetype("C:/Windows/Fonts/msjh.ttc", 22)
w = 980; tiles = []
for k in keys:
    im = Image.open(f"{D}/{k}.png").convert("RGB"); h = int(w * im.height / im.width); tiles.append((k, im.resize((w, h), Image.LANCZOS)))
H = sum(t.height + 40 for _, t in tiles[0::2]) + 20
I = Image.new("RGB", (2 * w + 30, max(H, sum(t.height + 40 for _, t in tiles[1::2]) + 20)), (200, 200, 200)); d = ImageDraw.Draw(I)
ys = [10, 10]
for i, (k, t) in enumerate(tiles):
    c = i % 2; x = 10 + c * (w + 10)
    I.paste(t, (x, ys[c])); d.text((x, ys[c] + t.height + 6), k, fill="black", font=font); ys[c] += t.height + 40
I.save(out)
