import sys
from concurrent.futures import ThreadPoolExecutor
from gen_arena import nb, S, OUT, BASE, WBASE

F = S + "/sprites/final/"
CHAR = S + "/sprites/final4/hero_atk_slash.png"
SWORD = S + "/sprites/final4/weapon_sword.png"
KEEP = (" Keep: pure white background, no ground line, no floor, no shadow, no text, no frame borders, hero faces right, feet on one level, wide white gaps between frames; nothing overlaps between frames."
        " Every frame must be a visibly different pose as described.")
REDRAW = ("Redraw the attached sprite sheet exactly: the same child, same frames, same layout, same size, same style, same colours. Remove any sword, blade, handle and scabbard completely, and paint the vest, sash and trousers that were behind them. Nothing is held in the hands: they are empty closed fists. Change the poses only where described: ")
NEW = ("The attached sheet shows this exact child: copy his face, hat, vest, scarf, colours, size and line style. No weapon anywhere. ")

J = {
 "hero_bare_idle": (REDRAW + "Idle fighting stance, gentle breathing loop: 4 frames with the chest rising and falling slightly, scarf moving a little, right fist held forward at waist height as if holding a weapon. Layout: 4 frames in one row." + KEEP, [F + "hero_idle.png"], "21:9"),
 "hero_bare_hit": (REDRAW + "1 flinch, head snapping back, eyes squeezed shut, 2 body knocked backward, arms flung out, hat tilted, 3 staggering to regain balance. Layout: 3 frames in one row." + KEEP, [F + "hero_hit.png"], "21:9"),
 "hero_bare_kneel": (REDRAW + "1 wobbling, 2 one knee bending, 3 kneeling on one knee, right fist planted on the ground for support, head down, 4 same kneeling pose, breathing hard, hat tilted forward. Layout: 4 frames in one row." + KEEP, [F + "hero_kneel.png"], "21:9"),
 "hero_bare_fall": (BASE + "\n\n" + NEW + "Knocked down and falling, facing right: 1 big hit, flinching back, 2 knocked back with arms up, 3 stumbling backward, 4 falling backward, 5 lying on the back on the ground, hat fallen beside the head, 6 lying still, eyes shut (knocked out, not dead, no blood). Layout: 6 frames in a 3×2 grid. Image aspect ratio 3:2." + KEEP, [CHAR], "3:2"),
 "hero_bare_dodge": (BASE + "\n\n" + NEW + "Dodging an attack, facing right: 1 stance, 2 quick lean back and sidestep, upper body twisting away, scarf whipping, 3 deepest point of the dodge, low and leaning back, 4 springing back into stance. Layout: 4 frames in one row. Image aspect ratio 4:1." + KEEP, [CHAR], "21:9"),
 "hero_atk_pole": (BASE + "\n\n" + NEW + "Two-handed long-weapon attack with an invisible spear/staff, facing right, both fists one behind the other at hip height as if holding a long pole: 1 low stance, 2 pulling the fists back to the right hip, 3 lunging forward with a straight thrust, arms fully extended, front knee bent, 4 recovering, 5 a wide horizontal sweep from back to front at waist height, 6 returning to stance. Layout: 6 frames in a 3×2 grid. Image aspect ratio 3:2." + KEEP, [CHAR], "3:2"),
 "hero_atk_fist": (BASE + "\n\n" + NEW + "Unarmed martial arts attack, facing right (for this sheet the fists are real fists, punching): 1 fighting stance, fists up, 2 stepping in, 3 straight right punch, arm fully extended, 4 pulling back, 5 high front kick, 6 landing back into stance. Layout: 6 frames in a 3×2 grid. Image aspect ratio 3:2." + KEEP, [CHAR], "3:2"),
 "hero_atk_shoot": (BASE + "\n\n" + NEW + "Shooting an invisible crossbow, facing right: 1 stance, 2 raising both fists to the right shoulder as if lifting a crossbow, 3 aiming, one eye closed, fists at shoulder level pointing forward, 4 the shot — small recoil, shoulders jolt back, 5 lowering, 6 back in stance. Do not draw any crossbow. Layout: 6 frames in a 3×2 grid. Image aspect ratio 3:2." + KEEP, [CHAR], "3:2"),
}
W = {
 "weapon_saber": ("A plain single-edged broadsword (dao) with a slightly curved blade, ring pommel and a short cloth-wrapped grip; about as long as the chibi hero is tall.", "21:9"),
 "weapon_spear": ("A plain long spear with a wooden shaft and a leaf-shaped iron head with a small red tassel; about one and a half times as long as the chibi hero is tall. Image aspect ratio 6:1.", "21:9"),
 "weapon_staff": ("A plain wooden fighting staff with iron-banded ends; about one and a half times as long as the chibi hero is tall. Image aspect ratio 6:1.", "21:9"),
 "weapon_crossbow": ("A plain Han dynasty crossbow seen from the side: wooden stock with the butt on the LEFT, bronze trigger mechanism, the bow arms at the RIGHT front end, string drawn, one bolt loaded. Image aspect ratio 3:1.", "21:9"),
 "weapon_gauntlet": ("A pair of worn leather hand wraps / fighting gauntlets with small iron studs, drawn side by side, each about the size of the chibi hero's fist. Image aspect ratio 2:1.", "16:9"),
}
for k, (t, ar) in W.items():
    J[k] = (WBASE + "\n\n" + t + " Match the painting style of the attached sword; draw only the weapon described.", [SWORD], ar)


def run(j):
    key, s = j
    p, refs, ar = J[key]
    err = ""
    for _ in range(3):
        try:
            nb.generate(p, f"{OUT}/{key}{s}.png", refs, ar, "2K")
            return key + s, "ok"
        except Exception as e:
            err = str(e)
    return key + s, "ERROR " + err[:200]


if __name__ == "__main__":
    args = sys.argv[1:]
    sfx = args.pop(0).split(",")
    jobs = [(k, s) for k in (args or list(J)) for s in sfx]
    with ThreadPoolExecutor(6) as ex:
        for k, r in ex.map(run, jobs):
            print(k, r, flush=True)
