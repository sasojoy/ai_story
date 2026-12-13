import importlib.util, sys
from concurrent.futures import ThreadPoolExecutor

spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)

BASE = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2"
OUT = BASE + "/tianxia-art2"
STYLE_REF = BASE + "/tianxia-art/events/clinic.png"

TAIL = ("Chinese ink wash painting with soft warm tints, cinematic promo-poster composition, Eastern Han dynasty China (184 AD), "
        "vertical 4:5, top third left empty with pale mist or sky for a title, no text, no letters, no watermark")
RULES = (" Match the painting style of the reference image (ink linework, splashed ink, light watercolor tints, cream rice paper), "
         "but not its characters or scene. Absolutely no readable writing anywhere: talisman papers, bamboo slips, cloth, banners, plaques and signs are completely blank "
         "(no swirls, no marks, no strokes); no paper talismans pasted on walls or doors; no seal stamp. The top third of the frame must stay nearly empty pale mist or sky.")
COOL = (" Colour: for this image use a cool palette of blue-grey and heavy black ink instead of warm tints, so it reads clearly "
        "different from the warm event illustrations.")
SAME = (" The figure must be the same person as in the reference image: same clothing, hair and silhouette, face never visible, "
        "gender and age ambiguous.")

FUZHI = {
 "fuzhi_act1": "Dusk at a village entrance, a table draped in yellow cloth holding a single bowl of talisman water, a long line of sick villagers stretching back along the road, in the distance a ruined ancestral shrine with an oil lamp glowing at its door and a straw rope hanging by the doorframe.",
 "fuzhi_act2a": "Moonlit mountainside, rough bandits bent over digging up herbs, a bamboo basket full of ephedra stalks, a lone swordsman figure standing on the ridge above watching them, seen from behind.",
 "fuzhi_act2b": "Night gathering on a threshing ground, crowds of kneeling peasants, a huge cauldron where paper talismans are burned, firelight on yellow headscarves, in the foreground a single hand scooping ash out of a stove opening.",
 "fuzhi_act3": "Angry villagers with torches surrounding an old ancestral shrine at night, a calm middle-aged physician in plain robes clutching a wooden medicine chest and blocking the doorway, behind him sick children lying on straw mats inside.",
 "fuzhi_late": "An empty straw mat on the floor of a dim shrine, an unopened paper packet of medicine lying beside it, rain falling outside the open door, quiet and mournful, no people.",
 "fuzhi_notes": "A physician writing on bamboo slips by the light of an oil lamp, a young village girl asleep beside him, the window behind turning pale blue before dawn.",
 "fuzhi_ashes": "The charred wooden frame of a burned-down shrine standing in morning fog, on a small path in the distance the back of a lone figure carrying a medicine chest walking away.",
 "fuzhi_jar": "Young village men tying on yellow headscarves and marching north out of the village, in the foreground an empty clay jar standing beside a stone well.",
}
DUNWU = {
 "dunwu_enter": "A lone martial artist sitting cross-legged in meditation on a rock by the water, seen from behind or in profile, face not visible, gender and age ambiguous, the surrounding landscape dissolving into soft ink blooms until only the figure and the rock remain, cool tones, vast empty space.",
 "dunwu_demon": "The same martial artist facing their own shadow, the shadow made of dark ink and slightly larger, both in the same stance, separated by a still water surface or a cracked bronze mirror, tense and eerie.",
 "dunwu_done": "The same martial artist rising and striking out in a single decisive motion, behind them the ink bursts outward into a ring of pale light (leave the ring uncoloured white), dynamic and triumphant.",
 "dunwu_fail": "The same martial artist collapsed on the ground or leaning against a rock, exhausted and breathing hard, the ink shadow still standing behind them, half dissolved into drifting ink.",
}


LOWER = " Keep every object, roof, flag, smoke and ink splash in the lower two thirds; the top third is plain pale sky or mist only."
EXTRA = {
 "fuzhi_act1": " The shrine is a Han dynasty Chinese ancestral shrine with a tiled roof and wooden doors, not a Japanese torii gate or Shinto shrine; the straw rope is plain, with no zigzag paper streamers; no banners.",
 "fuzhi_act3": LOWER,
 "fuzhi_late": LOWER + " Walls are bare plaster, no hanging scrolls or paintings.",
 "fuzhi_notes": " The physician is the same calm middle-aged man as in the reference image (same face, hair and plain robes), not an old man."
                " The bamboo slips show only faint grey strokes that cannot be read; no paper sheets with writing.",
 "fuzhi_jar": " No banners or flags at all.",
 "dunwu_done": LOWER + " The ring of light sits around the figure in the middle of the frame.",
 "dunwu_fail": " The figure's head is bowed and turned away so the face cannot be seen at all; no beard visible.",
}
REF_OVERRIDE = {"fuzhi_notes": [OUT + "/fuzhi_act3.png"]}


def job(key):
    if key in FUZHI:
        return FUZHI[key] + " " + TAIL + "." + RULES + EXTRA.get(key, ""), REF_OVERRIDE.get(key, [STYLE_REF])
    p = DUNWU[key] + " " + TAIL + "." + RULES + COOL
    if key == "dunwu_enter":
        return p, [STYLE_REF]
    return p + SAME + EXTRA.get(key, ""), [OUT + "/dunwu_enter.png"]


def run(key, suffix=""):
    prompt, refs = job(key)
    err = ""
    for _ in range(3):
        try:
            return key, nb.generate(prompt, f"{OUT}/{key}{suffix}.png", refs, "4:5", "2K")[-28:]
        except Exception as e:
            err = str(e)
    return key, "ERROR " + err[:200]


if __name__ == "__main__":
    args = sys.argv[1:]
    suffix = ""
    if args and args[0].startswith("--suffix="):
        suffix = args.pop(0).split("=", 1)[1]
    keys = args or (list(FUZHI) + ["dunwu_enter"])
    with ThreadPoolExecutor(6) as ex:
        for k, r in ex.map(lambda k: run(k, suffix), keys):
            print(k, r, flush=True)
