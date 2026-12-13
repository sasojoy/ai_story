import numpy as np, os, zipfile
from PIL import Image, ImageDraw
from post_arena import clean, pad

SHEET = {"hero_bare_idle": ("b", 1, 4, 4), "hero_bare_hit": ("a", 1, 3, 3), "hero_bare_kneel": ("f", 1, 4, 4),
         "hero_bare_fall": ("c", 2, 3, 1.5), "hero_bare_dodge": ("c", 1, 4, 4), "hero_atk_pole": ("c", 2, 3, 1.5),
         "hero_atk_fist": ("b", 2, 3, 1.5), "hero_atk_shoot": ("b", 2, 3, 1.5)}
WPN = {"weapon_saber": ("b", 4), "weapon_spear": ("b", 6), "weapon_staff": ("b", 6), "weapon_crossbow": ("d", 3), "weapon_gauntlet": ("a", 2)}





names = list(SHEET) + ["hero_atk_slash"] + list(WPN) + ["weapon_sword"]
L = []
for n in names:
    im = Image.open(f"final4/{n}.png"); t = im.convert("RGB").resize((800, 800 * im.height // im.width))
    if n in SHEET:
        d = ImageDraw.Draw(t); _, rows, cols, _ = SHEET[n]
        for c in range(1, cols): d.line((c * 800 // cols, 0, c * 800 // cols, t.height), fill=(200, 60, 40), width=1)
        if rows == 2: d.line((0, t.height // 2, 800, t.height // 2), fill=(200, 60, 40), width=1)
    L.append(t)
c1, c2 = L[:len(SHEET) + 1], L[len(SHEET) + 1:]
hh = max(sum(i.height for i in c1[:5]), sum(i.height for i in c1[5:] + c2))
o = Image.new("RGB", (1620, hh), "white")
y = 0
for i in c1[:5]: o.paste(i, (0, y)); y += i.height
y = 0
for i in c1[5:] + c2: o.paste(i, (820, y)); y += i.height
o.save("final4/_all.jpg", quality=85); print(o.size)
with zipfile.ZipFile("../斗笠小子擂台-13張.zip", "w") as z:
    for n in names:
        if n not in ("hero_atk_slash", "weapon_sword"): z.write(f"final4/{n}.png", f"{n}.png")
print(os.path.getsize("../斗笠小子擂台-13張.zip") / 1e6, "MB")
