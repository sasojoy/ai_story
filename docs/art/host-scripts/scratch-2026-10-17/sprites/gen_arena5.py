from concurrent.futures import ThreadPoolExecutor
from gen_arena import nb, OUT
from PIL import Image
P = """Redraw the attached sprite sheet exactly: same child, same scarf and short cape, same vest, same four frames, same layout, size, style and colours. Change only frames 3 and 4: the right arm reaches straight down in front of the body and the right fist is pressed on the ground beside the front foot, taking his weight; the fist touches the ground level of the sandals. The other hand rests on the raised knee. Keep the beige scarf and cape on him in all four frames. Pure white background, no ground line, no shadow, no text. Image aspect ratio 4:1."""
def run(s):
    for _ in range(3):
        try:
            nb.generate(P, f"{OUT}/hero_bare_kneel_{s}.png", [f"{OUT}/hero_bare_kneel_b.png"], "21:9", "2K"); return s, "ok"
        except Exception as e: err = str(e)
    return s, err[:200]
with ThreadPoolExecutor(2) as ex:
    print(list(ex.map(run, "ef")))
a = [Image.open(f"raw4/hero_bare_kneel_{s}.png").convert("RGB") for s in "ef"]
o = Image.new("RGB", (1200, 1050), (200, 60, 40))
for i, im in enumerate(a):
    o.paste(im.resize((1200, 509)), (0, i * 530))
o.save("raw4/_cmp3_kneel.jpg", quality=82)
