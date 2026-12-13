import importlib.util, sys
from concurrent.futures import ThreadPoolExecutor
spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)
S = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2/sprites"
OUT = S + "/raw3"
FAR_REF = S + "/final/bg_wild_far.png"

SEAM = "Seamless: this is a horizontally scrolling game background layer; the left edge and the right edge must line up so the image can repeat side by side without a visible seam."
STYLE = "Style: soft ink-wash watercolor landscape, warm muted tints, hand-drawn ink outlines, same style as the attached reference image (Chinese wuxia, late Han dynasty, Three Kingdoms era). No people, no animals, no text, no signs with writing."
LAYER = {
 "far": ("3:1", "Far layer: fill the whole image (no white). Very soft and low contrast."),
 "mid": ("3:1", "Middle layer: objects stand on the bottom edge of the image. Everything above and between them is plain pure white (it will be made transparent)."),
 "ground": ("6:1", "Ground layer seen from the side: the walking surface fills the lower two thirds; the top third is plain pure white."),
 "front": ("6:1", "Foreground layer, close to the viewer, growing up from the bottom edge, with wide empty gaps between the clumps. Everything else is plain pure white."),
}
LX = {
 "far": " Everything is far away: small, pale and low contrast like the reference image, seen across open land; nothing in the foreground — no buildings, boats, trees or objects close to the viewer; the lower part is only a soft empty wash of ground or water. Use the reference image for painting style and distance only. Keep the main features in a horizontal band through the middle so the image can be cropped to a wide 3:1 strip.",
 "mid": " Keep everything shorter than two thirds of the image height so the strip can be cropped to 3:1 from the bottom.",
 "ground": " Draw it as a very long, low horizontal strip seen exactly from the side (like a cross-section, no perspective, no road receding into the distance): the walking-surface band occupies only the bottom 40% of the image; everything above is plain pure white. Draw ONLY the ground surface itself: no walls, buildings, gates, houses, tents, fences, posts, lanterns, banners, trees or any object standing on it.",
 "front": " Keep every object within the bottom 40% of the image height, except anything described as hanging from the top; everything else is plain pure white.",
}
CUT = " IMPORTANT: draw it as an isolated cut-out game asset on a pure white #FFFFFF background, like a sticker sheet: no sky, no clouds, no mist, no distant landscape, no horizon, no buildings in the distance, no smoke. Only the objects described, everything else pure white."
COMMON = (" Any banner, sign, plaque, lantern or cloth is completely blank (no characters, no marks, no symbols). No seal stamp."
          " Architecture is Han dynasty Chinese (rammed earth, timber, grey tiled roofs), never Japanese (no torii, no Japanese pagodas or shrines, no Japanese stone lanterns).")
KINDS = {
 "town": ("a walled county town of the late Han dynasty", {
  "far": "Pale sky, a long rammed-earth city wall with a gate tower and watchtowers in the distance, tiled roofs rising behind it, distant hills.",
  "mid": "A row of street buildings: wooden shopfronts with tiled roofs and cloth awnings, a small archway, a well with a pulley, stacked jars and a handcart.",
  "ground": "A packed-earth town street with worn flagstones near the edges, a shallow gutter, scattered straw.",
  "front": "Wooden barrels, a short wooden post with a small blank cloth banner, a stack of baskets, a low stone step."}),
 "temple": ("a quiet temple and scholar retreat of the late Han dynasty", {
  "far": "Pale misty sky, a pagoda roof and temple halls half hidden among old pines on a gentle hill, soft mountains far behind.",
  "mid": "A temple gate with curved eaves, a bronze incense burner, a bamboo grove, a small thatched study hut, a low Chinese stone incense burner shaped like a ding cauldron.",
  "ground": "A clean grey flagstone path with moss between the stones, fallen leaves.",
  "front": "Bamboo stalks, a weathered stone stele base without writing, ferns."}),
 "ford": ("a wide river ferry crossing of the late Han dynasty", {
  "far": "Wide calm river reaching the horizon, a far shore with low hills and a faint village, a single tiny sail boat far away, soft clouds. No jetty, no boat or shed near the viewer.",
  "mid": "A wooden jetty on stilts, a moored flat ferry boat, willow trees, reed beds, a small ferry shed.",
  "ground": "A muddy riverbank path with wet pebbles and puddles; along the very bottom a thin pale blue-grey strip of shallow water (light wash, never dark or black).",
  "front": "Tall reeds and cattails, a mooring post with rope, river grass."}),
 "hill": ("steep forested mountains", {
  "far": "Layered tall misty mountain peaks in blue-grey ink, waterfalls as thin white lines, clouds wrapping the cliffs. Only mountains, mist and pines: no buildings, no walls, no towers, no temples.",
  "mid": "Twisted pine trees on rocks, a cliff face with a dark cave mouth, a rope bridge in the distance, boulders.",
  "ground": "A narrow rocky mountain trail with roots, loose stones and patches of moss.",
  "front": "Large dark rocks, a bent pine trunk, mountain shrubs and ferns."}),
 "camp": ("a military camp during the Yellow Turban rebellion", {
  "far": "Pale dusty sky, rows of army tents and a wooden watchtower on a plain, smoke from cooking fires, distant hills. Plain banners without writing.",
  "mid": "Army tents, a wooden palisade of sharpened stakes, weapon racks with spears, a war drum on a stand, stacked supply crates.",
  "ground": "Trampled dirt ground of a camp with hoofprints, wheel ruts and scattered straw.",
  "front": "Sharpened wooden stakes (cheval de frise), a spear rack, a fallen shield, dry grass."}),
}
J = {f"bg_{k}_{l}": (k, l) for k in KINDS for l in LAYER}

def prompt(key):
    k, l = J[key]; setting, parts = KINDS[k]; ratio, rule = LAYER[l]
    p = STYLE + "\nSetting: " + setting + ".\n" + SEAM + "\n\n" + rule + " " + parts[l] + " Image aspect ratio " + ratio + "." + LX[l] + COMMON
    if l != "far": p = p.replace(" same style as the attached reference image", "") + CUT
    return p

def run(key, suffix=""):
    k, l = J[key]; err = ""
    refs = [FAR_REF] if l == "far" else []
    for _ in range(3):
        try: return key, nb.generate(prompt(key), f"{OUT}/{key}{suffix}.png", refs, "21:9", "2K")[-30:]
        except Exception as e: err = str(e)
    return key, "ERROR " + err[:200]

if __name__ == "__main__":
    args = sys.argv[1:]; suffix = ""
    if args and args[0].startswith("--suffix="): suffix = args.pop(0).split("=", 1)[1]
    keys = [k for k in J if k.endswith("_far")] if args == ["far"] else [k for k in J if not k.endswith("_far")] if args == ["rest"] else args
    with ThreadPoolExecutor(8) as ex:
        for k, r in ex.map(lambda k: run(k, suffix), keys): print(k, r, flush=True)
