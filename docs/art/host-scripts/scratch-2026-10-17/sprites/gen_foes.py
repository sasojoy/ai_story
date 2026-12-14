import importlib.util, sys
from concurrent.futures import ThreadPoolExecutor

spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)

S = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2/sprites"
OUT = S + "/raw2"
REF = {"idle_attack": S + "/final/foe_idle_attack.png", "hit_fall": S + "/final/foe_hit_fall.png"}

BASE = """Style: same as the attached reference image (soft ink-wash watercolor, warm muted tints, ink outlines), same chibi proportions and the same size as the soldier in the reference — big head, small body.
Sprite sheet rules: pure white background, no shadow, no text, no frame borders, same size in every frame, feet on the same ground line. Side view, FACING LEFT."""
IDLE = "Top row (4 frames): idle fighting stance, weapon raised, small bouncing loop. Bottom row (4 frames): attack — 1 wind up, 2 lunge forward, 3 strike in front, 4 recover. Layout: 8 frames in a 4×2 grid. Image aspect ratio 2:1."
FALL = "1 hit, flinching back, 2 knocked back with arms up, 3 stumbling, 4 falling backward, 5 lying on the back on the ground, 6 lying still with the weapon dropped beside. Layout: 6 frames in a 3×2 grid. Image aspect ratio 3:2."
X = (" The reference image shows the size, proportions, frame layout and painting style only; draw a different character as described, not the Yellow Turban rebel: no yellow headband, no yellow cloth."
     " Copy the frame grid and spacing of the reference exactly. Faces LEFT in every frame (looking toward the left edge of the image). No ground line, no floor."
     " Leave wide even white gaps between frames; the weapon stays inside its own frame and never reaches into a neighbouring frame. Every frame must be a visibly different pose as described.")
WHO = {
 "guan": "Character: a chibi Han dynasty government foot soldier — red-brown military robe, dark lamellar armor vest, small round iron helmet with a red tassel, holding a long spear (ji). Disciplined look.",
 "bandit": "Character: a chibi mountain bandit — messy topknot tied with a dark cloth, scruffy beard stubble, patched grey-blue clothes with one sleeve torn off, rope belt, holding a chipped broad saber (dao). Rough, sly look. No yellow headband.",
 "retainer": "Character: a chibi household guard of a wealthy clan — neat dark-green tunic with a clean white collar, black cloth cap, leather wrist guards, holding a wooden staff. Tidy and well-fed, a little arrogant.",
 "beast": "Character: a chibi tiger in the same cute chibi style as the reference — big head, orange fur with ink-brush black stripes, white belly, pale fur above the eyes. Use the tiger body instead of a person; for the attack, pounce forward with claws out; for falling, roll onto its side.",
}
WX = {
 "guan": " Keep the spear short enough to fit inside each frame: hold it upright or angled close to the body; in the strike frame it thrusts forward but the tip stays inside the frame.",
 "beast": " IMPORTANT for the tiger: strict side view, the tiger always stands on all four legs (never upright on its hind legs like a person), head on the RIGHT side of each frame and tail on the left, in every single frame, so all frames face the same way. No weapon. Idle frames: crouched on all fours, tail swishing, small bounce. Attack frames: 1 crouch low ready to spring, 2 leap forward, 3 claws swiping forward, 4 land back on all fours in the idle crouch. Hit frames: 1 recoil with eyes squeezed shut, 2 knocked back, 3 stumbling on its paws, 4 tipping over backward, 5 lying on its back or side, 6 exactly the same lying pose as frame 5 with eyes closed and limbs relaxed (frames 5 and 6 differ only slightly). Cute game-enemy look, not realistic or scary. Nothing stuck on the forehead: no white rectangle, no patch, no bandage, no mark.",
}
J = {f"foe_{k}_{p}": (k, p) for k in WHO for p in ("idle_attack", "hit_fall")}


def prompt(key):
    k, p = J[key]
    return WHO[k] + "\n" + BASE + "\n\n" + (IDLE if p == "idle_attack" else FALL) + X + WX.get(k, "")


def run(key, suffix=""):
    k, p = J[key]; err = ""
    for _ in range(3):
        try:
            return key, nb.generate(prompt(key), f"{OUT}/{key}{suffix}.png", [REF[p]], "16:9" if p == "idle_attack" else "3:2", "2K")[-30:]
        except Exception as e:
            err = str(e)
    return key, "ERROR " + err[:200]


if __name__ == "__main__":
    args = sys.argv[1:]; suffix = ""
    if args and args[0].startswith("--suffix="):
        suffix = args.pop(0).split("=", 1)[1]
    keys = args or list(J)
    with ThreadPoolExecutor(8) as ex:
        for k, r in ex.map(lambda k: run(k, suffix), keys):
            print(k, r, flush=True)
