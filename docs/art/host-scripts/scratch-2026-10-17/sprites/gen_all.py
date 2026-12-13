import importlib.util, sys
from concurrent.futures import ThreadPoolExecutor

spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)

S = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2"
OUT = S + "/sprites/raw"
HERO_REF = S + "/sprites/hero_run.png"
POSTER = "C:/Users/User/Documents/ai_story-tianxia/web/promo-poster.jpg"
BG_REF = S + "/tianxia-art/places/yingru.png"

BASE = """Style: soft ink-wash watercolor with warm muted tints, hand-drawn ink outlines, same style as the attached reference image (Chinese wuxia, Three Kingdoms era).
Character: the same chibi child hero as in the reference image — big head (about one third of body height), wide conical straw bamboo hat (斗笠) with a dark rim line, round face with a small calm expression, brown leather lamellar vest over a dark brown robe, a beige scarf/short cape that flutters, dark trousers wrapped at the shins, straw sandals, a plain straight sword (jian).
Sprite sheet rules: pure white background, no ground shadow, no text, no numbers, no frame borders. Every frame is the same size and the character is the same size in every frame. Feet stand on the same horizontal ground line in every frame. The whole hat is visible in every frame. Side view."""
HERO_X = (" The first reference image is the approved run sheet of this exact child: copy his face, hat, vest, scarf, colours and size exactly."
          " Only one sword. No ground line, no floor, no shadow. Leave even white space between frames; nothing overlaps between frames."
          " Every frame must be a visibly different pose as described.")

FOE_BASE = """Style: same as the attached reference image (soft ink-wash watercolor, warm muted tints, ink outlines).
Character: a chibi Yellow Turban rebel foot soldier in the same chibi proportions as the hero in the reference image — big head, yellow cloth headband tied around the head with trailing ends, messy hair, rough grey-brown peasant clothes, straw sandals, holding a wooden club.
Sprite sheet rules: pure white background, no shadow, no text, no frame borders, same size in every frame, feet on the same ground line. Side view, FACING LEFT."""
FOE_X = (" The reference image only shows the chibi proportions and painting style; draw a different character (the rebel), not the hat child."
         " The rebel faces LEFT in every frame. No ground line, no floor. Leave even white space between frames; nothing overlaps."
         " Every frame must be a visibly different pose as described.")

BG_BASE = """Style: soft ink-wash watercolor landscape, warm muted tints, same style as the attached reference image. Setting: the countryside of central China in the late Han dynasty (Yingchuan wilds): fields, dirt roads, willows, low hills. No people, no animals, no text.
Seamless: this is a horizontally scrolling game background layer; the left edge and the right edge must line up so the image can repeat side by side without a visible seam."""
BG_X = " Use the reference image for painting style only. No banners, no buildings with writing, no seal stamp."

# key: (base, prompt, extra, generation aspect, refs)
J = {
 "hero_idle": (BASE, "Idle standing pose, facing right, gentle breathing loop: 4 frames with the chest rising and falling slightly, scarf moving a little in the wind, sword held at the side. Layout: 4 frames in one row. Image aspect ratio 4:1.", HERO_X + " Strict side profile exactly like the run sheet: the body and face are turned fully to the right, only one eye visible, never turned toward the viewer.", "21:9", "hero"),
 "hero_pickup": (BASE, "Crouching down to pick something up from the ground, facing right: 1 standing and looking down, 2 bending knees, 3 squatting low with one hand reaching to the ground, 4 hand touching the ground, 5 closing the hand around a small object, 6 starting to rise. Layout: 6 frames in a 3×2 grid, top row first. Image aspect ratio 3:2.", HERO_X, "3:2", "hero"),
 "hero_lift": (BASE, "Standing up and lifting a small found object above the head to look at it, facing right, curious happy expression: 1 hand at chest height, 2 hand rising, 3 arm fully raised holding the object up high. Draw the object as a small plain glowing stone. Layout: 3 frames in one row. Image aspect ratio 3:1.", HERO_X + " Strict side profile exactly like the run sheet: the body and face are turned fully to the right, only one eye visible, never turned toward the viewer.", "21:9", "hero"),
 "hero_slash": (BASE, "Sword slash attack, facing right: 1 battle stance with sword forward, 2 raising the sword up and back over the shoulder, 3 sword at the top, body coiled, 4 fast downward diagonal slash forward (motion blur on the blade only), 5 follow-through with the blade low in front, 6 returning to stance. Front foot steps forward during the slash. Layout: 6 frames in a 3×2 grid. Image aspect ratio 3:2.", HERO_X + " Here the sword is drawn and held in the hand; the empty scabbard stays at the hip.", "3:2", "hero"),
 "hero_hit": (BASE, "Getting hit, facing right: 1 flinch, head snapping back, eyes squeezed shut, 2 body knocked backward, arms flung out, hat tilted, 3 staggering to regain balance. Layout: 3 frames in one row. Image aspect ratio 3:1.", HERO_X, "21:9", "hero"),
 "hero_kneel": (BASE, "Defeated and dropping to one knee, facing right: 1 wobbling, 2 one knee bending, 3 kneeling on one knee with the sword stuck in the ground for support, head down, 4 same kneeling pose, breathing hard, hat tilted forward. Layout: 4 frames in one row. Image aspect ratio 4:1.", HERO_X, "21:9", "hero"),
 "hero_meditate": (BASE, "Sitting cross-legged in meditation, facing right (three-quarter side view is fine), hands resting on knees, eyes closed, sword laid across the lap, scarf drifting upward slightly. 4 frames: a slow breathing loop with tiny changes. Do not draw any glow or aura. Layout: 4 frames in one row. Image aspect ratio 4:1.", HERO_X.replace(" Every frame must be a visibly different pose as described.", ""), "21:9", "hero"),
 "hero_push": (BASE, "Pushing hard against something heavy in front (off-frame to the right), facing right: body leaning far forward, both hands pressed forward at shoulder height, back leg straight and digging in. 4 frames of straining and pushing, feet slipping slightly. Do not draw the object being pushed. Layout: 4 frames in one row. Image aspect ratio 4:1.", HERO_X, "21:9", "hero"),
 "foe_idle_attack": (FOE_BASE, "Top row (4 frames): idle fighting stance, club raised, small bouncing loop. Bottom row (4 frames): attack — 1 wind up the club over the head, 2 lunge forward, 3 club swings down in front, 4 recover. Layout: 8 frames in a 4×2 grid. Image aspect ratio 2:1.", FOE_X + " Make each frame compact: the club stays inside its own frame and never reaches into a neighbouring frame; leave wide white gaps between frames. In the lunge and swing frames keep the club short and close to the body.", "16:9", "foe"),
 "foe_hit_fall": (FOE_BASE, "1 hit, flinching back, 2 knocked back with arms up, 3 stumbling, 4 falling backward, 5 lying on the back on the ground, 6 lying still with the club dropped beside. Layout: 6 frames in a 3×2 grid. Image aspect ratio 3:2.", FOE_X, "3:2", "foe"),
 "bg_wild_far": (BG_BASE, "Far layer: pale sky with soft clouds, distant blue-grey mountain ridges, a faint walled town and a thin river in the far distance, very soft and low contrast. Fill the whole image (no white). Image aspect ratio 3:1.", BG_X + " Keep the mountains and town in a horizontal band through the middle so the image can be cropped to a wide 3:1 strip.", "21:9", "bg"),
 "bg_wild_mid": (BG_BASE, "Middle layer: a row of scattered willow trees, a broken wooden fence, one small thatched hut and a few haystacks, all standing on the bottom edge of the image. Everything above and between them is plain pure white (it will be made transparent). Image aspect ratio 3:1.", BG_X + " Keep all trees shorter than two thirds of the image height so the strip can be cropped to 3:1 from the bottom." + " IMPORTANT: draw it as an isolated cut-out game asset on a pure white #FFFFFF background, like a sticker sheet: no sky, no clouds, no mist, no distant landscape, no horizon, no buildings in the distance, no smoke, no fire. Only the objects described, everything else pure white.", "21:9", "cut"),
 "bg_wild_ground": (BG_BASE, "Ground layer: a yellow-brown dirt road seen from the side, with wheel ruts, small stones and patches of dry grass along the edges. The road fills the lower two thirds; the top third is plain pure white. Image aspect ratio 6:1.", BG_X + " Draw it as a very long, low horizontal strip: the road band occupies only the bottom 40% of the image; everything above is plain pure white." + " IMPORTANT: draw it as an isolated cut-out game asset on a pure white #FFFFFF background, like a sticker sheet: no sky, no clouds, no mist, no distant landscape, no horizon, no buildings in the distance, no smoke, no fire. Only the objects described, everything else pure white.", "21:9", "cut"),
 "bg_wild_front": (BG_BASE, "Foreground layer: clumps of tall dry grass and reeds, one or two weathered wooden fence posts, close to the viewer, growing up from the bottom edge, with wide empty gaps between them. Everything else is plain pure white. Image aspect ratio 6:1.", BG_X + " Keep every grass clump and post within the bottom 40% of the image height; everything above is plain pure white." + " IMPORTANT: draw it as an isolated cut-out game asset on a pure white #FFFFFF background, like a sticker sheet: no sky, no clouds, no mist, no distant landscape, no horizon, no buildings in the distance, no smoke, no fire. Only the objects described, everything else pure white.", "21:9", "cut"),
}
REFS = {"cut": [], "hero": [HERO_REF, POSTER], "foe": [HERO_REF, S + "/tianxia-art/events/fight.png"], "bg": [BG_REF]}


def run(key, suffix=""):
    base, prompt, extra, ar, rk = J[key]
    err = ""
    for _ in range(3):
        try:
            return key, nb.generate(base + "\n\n" + prompt + extra, f"{OUT}/{key}{suffix}.png", REFS[rk], ar, "2K")[-28:]
        except Exception as e:
            err = str(e)
    return key, "ERROR " + err[:200]


if __name__ == "__main__":
    args = sys.argv[1:]
    suffix = ""
    if args and args[0].startswith("--suffix="):
        suffix = args.pop(0).split("=", 1)[1]
    keys = args or list(J)
    with ThreadPoolExecutor(6) as ex:
        for k, r in ex.map(lambda k: run(k, suffix), keys):
            print(k, r, flush=True)
