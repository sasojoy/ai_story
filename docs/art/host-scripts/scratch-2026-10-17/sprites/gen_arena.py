import importlib.util, sys
from concurrent.futures import ThreadPoolExecutor

spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)

S = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2"
OUT = S + "/sprites/raw4"
REF = S + "/sprites/final/hero_idle.png"

BASE = """Style: soft ink-wash watercolor with warm muted tints, hand-drawn ink outlines, same style as the attached reference image (Chinese wuxia, Three Kingdoms era).
Character: the same chibi child hero as in the reference image — big head (about one third of body height), wide conical straw bamboo hat (斗笠) with a dark rim line, round face, brown leather lamellar vest over a dark brown robe, a beige scarf/short cape that flutters, dark trousers wrapped at the shins, straw sandals.
IMPORTANT: the hero holds NO weapon and NO object. His hands are closed into loose fists as if gripping an invisible handle (a weapon will be added later by the game). Do not draw any sword, stick, scabbard or prop anywhere.
Sprite sheet rules: pure white background, no ground shadow, no text, no numbers, no frame borders. Every frame is the same size and the character is the same size in every frame. Feet stand on the same horizontal ground line in every frame. The whole hat is visible in every frame. Side view, facing right."""
WBASE = """Style: soft ink-wash watercolor with warm muted tints, hand-drawn ink outlines, same style as the attached reference image (Chinese wuxia, Three Kingdoms era).
Draw ONE single weapon object only, lying perfectly horizontal, the grip/handle end on the LEFT and the tip on the RIGHT, centered, nothing else in the picture: no hand, no person, no stand, no text, no shadow, pure white background. Plain, worn, practical weapon of the late Han dynasty (not ornate, no gems). Image aspect ratio 4:1."""
X = (" The reference image shows the hero with a sword: copy his face, hat, vest, scarf, colours and size, but leave the sword and scabbard out."
     " No ground line, no floor. Leave even white space between frames; nothing overlaps between frames."
     " Every frame must be a visibly different pose as described.")

J = {
 "weapon_sword": (WBASE + "\n\nA plain straight double-edged sword (jian) with a simple round guard and a cord-wrapped grip; total length about as long as the chibi hero is tall.", "21:9"),
 "hero_atk_slash": (BASE + "\n\nTwo-handed overhead slash with an invisible blade, facing right: 1 battle stance, fists together in front at waist height, 2 fists raised up and back over the right shoulder, 3 fists at the top, body coiled, 4 fast downward diagonal swing forward, 5 follow-through with fists low in front, 6 returning to stance. Front foot steps forward during the swing. Layout: 6 frames in a 3×2 grid. Image aspect ratio 3:2." + X, "3:2"),
}


def run(key, suffix=""):
    prompt, ar = J[key]
    err = ""
    for _ in range(3):
        try:
            return key + suffix, nb.generate(prompt, f"{OUT}/{key}{suffix}.png", [REF], ar, "2K")[-28:]
        except Exception as e:
            err = str(e)
    return key + suffix, "ERROR " + err[:200]


if __name__ == "__main__":
    import os
    os.makedirs(OUT, exist_ok=True)
    jobs = [(k, s) for k in sys.argv[1:] for s in ("_a", "_b")]
    with ThreadPoolExecutor(4) as ex:
        for k, r in ex.map(lambda j: run(*j), jobs):
            print(k, r, flush=True)
