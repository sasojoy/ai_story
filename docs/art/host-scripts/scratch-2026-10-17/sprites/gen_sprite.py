import importlib.util, sys
from concurrent.futures import ThreadPoolExecutor
spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)
S = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2"
REFS = ["C:/Users/User/Documents/ai_story-tianxia/web/promo-poster.jpg", S + "/tianxia-art/events/fight.png"]
BASE = """Style: soft ink-wash watercolor with warm muted tints, hand-drawn ink outlines, same style as the attached reference image (Chinese wuxia, Three Kingdoms era).
Character: the same chibi child hero as in the reference image — big head (about one third of body height), wide conical straw bamboo hat (斗笠) with a dark rim line, round face with a small calm expression, brown leather lamellar vest over a dark brown robe, a beige scarf/short cape that flutters, dark trousers wrapped at the shins, straw sandals, a plain straight sword (jian).
Sprite sheet rules: pure white background, no ground shadow, no text, no numbers, no frame borders. Every frame is the same size and the character is the same size in every frame. Feet stand on the same horizontal ground line in every frame. The whole hat is visible in every frame. Side view."""
RUN = "Running cycle, facing right. A smooth looping run: frame 1 contact (front foot lands), 2 down, 3 passing, 4 up, 5 contact with the other foot, 6 down, 7 passing, 8 up. Body leans forward slightly, arms swing opposite to legs, scarf streams behind. Layout: 8 frames in a 4×2 grid, read left to right, top row first. Image aspect ratio 2:1."
EXTRA = (" The reference images are for the character design and painting style only; the first one has a seal stamp in the corner — do not copy it."
         " Every one of the 8 frames shows the same child, face and nose pointing to the RIGHT side of the image. Keep the sword sheathed at the hip so it does not hide the legs."
         " Leave even white space between frames so each frame can be cut out cleanly; nothing overlaps between frames. No ground line, no floor, only one sword."
 " The 8 frames must be clearly DIFFERENT poses that animate as a real run cycle (near leg = the leg closer to the viewer):"
 " 1) near leg stretched forward with heel touching the ground, far leg straight behind; far arm forward, near arm back."
 " 2) near foot flat under the body, knee bent, body lowest; far leg swinging behind."
 " 3) near leg straight under the body pushing, far leg's knee passing forward beside it; arms at the sides."
 " 4) both feet off the ground, near leg pushing off behind, far knee lifted high in front; body highest."
 " 5) mirror of 1: far leg stretched forward touching the ground, near leg straight behind; near arm forward, far arm back."
 " 6) mirror of 2. 7) mirror of 3. 8) mirror of 4."
 " Arms always swing opposite to the legs. Frames 1-4 and 5-8 must look visibly different in which leg is in front.")
def run(tag):
    try:
        return tag, nb.generate(BASE + "\n\n" + RUN + EXTRA, f"{S}/sprites/hero_run_{tag}.png", REFS, "16:9", "2K")[-30:]
    except Exception as e:
        return tag, "ERROR " + str(e)[:200]
with ThreadPoolExecutor(2) as ex:
    for t, r in ex.map(run, sys.argv[1:] or ["a", "b"]): print(t, r)
