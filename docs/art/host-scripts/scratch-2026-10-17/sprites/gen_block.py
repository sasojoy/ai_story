from concurrent.futures import ThreadPoolExecutor
from gen_arena import nb, OUT, S
from PIL import Image
REFS = [S + "/sprites/final4/hero_bare_idle.png", S + "/sprites/final4/hero_bare_dodge.png"]
P = """Style: soft ink-wash watercolor with warm muted tints, hand-drawn ink outlines, same style as the attached reference image (Chinese wuxia, Three Kingdoms era).
Same character as the attached reference (bamboo hat, same clothes).
IMPORTANT: the character holds NO weapon and NO object. Hands are closed into loose fists as if gripping an invisible handle. Sprite sheet rules: pure white background, no ground shadow, no text, no numbers, no frame borders. Every frame is the same size and the character is the same size in every frame. Feet stand on the same horizontal ground line in every frame. Side view, facing right.

Guarding / blocking: 1 settling into a low, wide defensive stance, 2 both fists raised crossed in front of the chest as if holding a blade sideways to block, 3 bracing against an impact, body pushed slightly back, back foot sliding, 4 holding the guard firmly, eyes on the opponent. Layout: 4 frames in one row. Aspect 4:1.
No ground line, no motion lines, no impact effects. Keep the beige scarf and cape in every frame. Leave wide white gaps between frames; nothing overlaps."""
def run(s):
    err = ""
    for _ in range(3):
        try:
            nb.generate(P, f"{OUT}/hero_bare_block_{s}.png", REFS, "21:9", "2K"); return s, "ok"
        except Exception as e: err = str(e)
    return s, err[:200]
with ThreadPoolExecutor(3) as ex:
    print(list(ex.map(run, "abc")))
ims = [Image.open(f"{OUT}/hero_bare_block_{s}.png").convert("RGB").resize((1200, 509)) for s in "abc"]
o = Image.new("RGB", (1200, 1567), (200, 60, 40))
for i, im in enumerate(ims): o.paste(im, (0, i * 529))
o.save("raw4/_cmp_block.jpg", quality=82)
