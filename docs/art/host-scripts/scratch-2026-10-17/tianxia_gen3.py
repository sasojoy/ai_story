import importlib.util, sys
from concurrent.futures import ThreadPoolExecutor

spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)

BASE = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2"
OUT = BASE + "/tianxia-art3"
STYLE_REF = BASE + "/tianxia-art2/fuzhi_act1.png"

HEAD = ("Chinese ink-wash painting with light colour washes, late Eastern Han dynasty (184 AD), drought, vertical 4:5, no text, "
        "no letters, no calligraphy, upper third mostly empty sky or mist, quiet and restrained, no gore.")
RULES = (" Match the painting style of the first reference image (ink linework, light watercolour washes, cream rice paper), "
         "not its scene or people. Absolutely no readable writing anywhere: ledgers, bamboo slips, scrolls, papers, flags and signs are "
         "blank or show only faint grey lines; no seal stamp. Keep every object, roof, flag and figure in the lower two thirds; "
         "the top third is plain pale sky or mist only. Night skies are a soft grey-indigo ink wash that fades lighter toward the very top, never a solid black band. Any oil lamp is a Han dynasty open clay or bronze dish lamp with a small flame, never a glass-chimney kerosene lamp or modern lantern.")
SAME = " Characters marked as recurring must look like the matching people in the later reference images (same face, build, hair and clothes)."

P = {
 "maier_start": "a thin peasant father sitting under a stripped white elm tree, a small boy on his lap, weaving a grasshopper from dry grass, a folded paper on his knee, cracked fields.",
 "maier_ledger": "a grain shop piled with dusty sacks up to the beams, a thin clerk at a low desk writing in a ledger, a long queue outside holding pots and old clothes.",
 "maier_night_pot": "night alley behind the shop, the clerk ladling millet from a pot into outstretched hands, a single oil lamp on the ground.",
 "maier_cart": "three ox carts with a faded yellow flag on a dusty road at dusk, a small campfire on a dry riverbed, red glow of many campfires on the horizon.",
 "maier_stove": "a rebel camp kitchen under a thatched shed, a big tall woman with a wooden ladle beside a large pot, a small girl crouching at the stove feeding sticks.",
 "maier_ash_char": "close-up of a small girl's hand writing a character in the ashes with a burnt stick, firelight.",
 "maier_rope": "night, a tall woman walking ahead holding one end of a long rope, a line of small children each gripping the same rope with their hands so no one gets lost, walking after her into darkness, seen from behind, a line of fire on the horizon.",
 "maier_end_home": "a thatched hut without a door, a father sitting on the threshold, a girl stirring a pot inside, a little boy beside her.",
 "maier_end_ash": "a burnt camp at dawn, an overturned pot, a piece of burnt rope in the ashes.",
 "wolong_dates": "a dried-up riverbank, a row of women beating laundry, an older washerwoman with wrinkled wet hands pressing a dried red jujube into someone's palm, a young scholar walking away in the background.",
 "wolong_firelight": "night in a ruined temple, a young scholar seen from behind writing a letter by a small fire, an old bundle of bamboo slips on his knees, an ox cart in the shadows.",
 "wolong_cave": "a stone cave mouth on a low hill, a plain little girl holding an open bamboo scroll up to the light, frowning in concentration, the young scholar standing still at the edge of the cave.",
 "wangyue_oil": "a pawnshop counter in Luoyang, a young woman carefully oiling a plain iron sword with a cloth, the sword hanging on a nail behind the counter.",
 "wangyue_three": "a lean bare-handed swordsman on a misty hillside of grave mounds, mid-motion, a boy of eleven with two water buckets watching and counting on his fingers.",
 "wangyue_door": "night, an old official in plain robes holding a lamp in an open doorway, facing a swordsman with a drawn sword at the steps, calm.",
 "fuzhi_deathbook": "a young physician writing in a thick bound record by an oil lamp, bundles of herbs hanging, a row of covered bodies outside the door in the dark.",
 "fuzhi_daoist": "a Taoist healer in a yellow headband sitting by a sickbed holding a bowl of talisman water, a sick girl asleep, his hand resting on her forehead.",
 "fuzhi_choice": "two bowls on a low table beside a sick girl, one dark herbal medicine and one clear water with ash of a burnt talisman, a father kneeling in the background.",
}
EXTRA = {
 "maier_start": " The folded paper is folded shut and blank on the outside, no lines or writing visible.",
 "maier_stove": " No scrolls, papers, bamboo slips or hanging notes anywhere in the scene.",
 "maier_end_home": " No scrolls, papers or bamboo slips anywhere in the scene.",
 "maier_night_pot": "",
 "fuzhi_choice": " The kneeling father is a thin peasant in patched clothes with no headband, clearly a different man from the Taoist healer.",
 "maier_ash_char": " Seen from the side at a low angle: the stick tip has just touched the ash, the marks are a few rough half-buried scratches under the hand's shadow, nothing that looks like a character or letter.",
 "maier_ledger": " The ledger page faces away from the viewer.",
 "wolong_cave": " The scroll faces the girl, its slats blank from the viewer's side. The young scholar is an adult man of about twenty with a topknot and long robe, clearly taller and older than the girl.",
 "fuzhi_deathbook": " The record's pages face away from the viewer or show only faint grey lines. The painting fills the whole canvas edge to edge, no white side borders or frame.",
 "wolong_firelight": " The letter faces away from the viewer.",
}
# second pass: key -> (recurring character note, reference images from pass one)
REFS = {
 "maier_night_pot": ("The clerk is the same thin clerk as in the reference.", ["maier_ledger"]),
 "maier_ash_char": ("The girl's sleeve and hand match the small girl in the reference.", ["maier_stove"]),
 "maier_rope": ("The tall woman is the same big tall woman as in the reference; the children include the small girl.", ["maier_stove"]),
 "maier_end_home": ("The father and little boy are the same as in the first character reference; the girl is the small girl in the second.", ["maier_start", "maier_stove"]),
 "wolong_dates": ("The young scholar is the same as in the reference.", ["wolong_cave"]),
 "wolong_firelight": ("The young scholar is the same as in the reference (same robe and hair).", ["wolong_cave"]),
 "wangyue_door": ("The swordsman is the same lean swordsman as in the reference.", ["wangyue_three"]),
 "fuzhi_choice": ("The sick girl is the same as in the reference.", ["fuzhi_daoist"]),
}
PASS1 = [k for k in P if k not in REFS]


def job(key):
    prompt = HEAD + " " + P[key] + RULES + EXTRA.get(key, "")
    refs = [STYLE_REF]
    if key in REFS:
        note, keys = REFS[key]
        prompt += SAME + " " + note
        refs += [f"{OUT}/{k}.png" for k in keys]
    return prompt, refs


def run(key, suffix=""):
    prompt, refs = job(key)
    err = ""
    for _ in range(3):
        try:
            return key, nb.generate(prompt, f"{OUT}/{key}{suffix}.png", refs, "4:5", "2K")[-26:]
        except Exception as e:
            err = str(e)
    return key, "ERROR " + err[:200]


if __name__ == "__main__":
    args = sys.argv[1:]
    suffix = ""
    if args and args[0].startswith("--suffix="):
        suffix = args.pop(0).split("=", 1)[1]
    if args == ["pass1"]: keys = PASS1
    elif args == ["pass2"]: keys = list(REFS)
    else: keys = args
    with ThreadPoolExecutor(6) as ex:
        for k, r in ex.map(lambda k: run(k, suffix), keys):
            print(k, r, flush=True)
