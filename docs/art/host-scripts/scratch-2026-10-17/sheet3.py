import sys
from PIL import Image, ImageDraw, ImageFont
S = sys.argv[1]; out = sys.argv[2]; keys = sys.argv[3:]
font = ImageFont.truetype("C:/Windows/Fonts/msjh.ttc", 20)
w, h, cols = 400, 497, 5
rows = (len(keys) + cols - 1) // cols
I = Image.new("RGB", (cols * (w + 10) + 10, rows * (h + 36) + 10), "white"); d = ImageDraw.Draw(I)
for i, k in enumerate(keys):
    im = Image.open(f"{S}/tianxia-art3/{k}.png").convert("RGB").resize((w, h), Image.LANCZOS)
    x, y = 10 + (i % cols) * (w + 10), 10 + (i // cols) * (h + 36)
    I.paste(im, (x, y)); d.text((x, y + h + 4), k, fill="black", font=font)
    g = im.convert("L").resize((200, 248)).crop((0, 0, 200, 83))
    dark = sum(p < 170 for p in g.get_flattened_data()) / (200 * 83)
    d.text((x + 300, y + h + 4), f"top {dark:.0%}", fill="red" if dark > 0.04 else "green", font=font)
I.save(f"{S}/review/{out}")
