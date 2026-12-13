import importlib.util, sys
from concurrent.futures import ThreadPoolExecutor

spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)

OUT = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2/tianxia-art"
REF = "C:/Users/User/Documents/ai_story-tianxia/web/promo-poster.jpg"

STYLE = ("Chinese ink wash painting with warm light watercolor tints (ochre, pale indigo, muted red), expressive ink linework, "
         "splashed ink and dry-brush texture, generous blank paper space, cream rice-paper background. Same style as the reference image. "
         "Eastern Han dynasty (184 AD) setting. No text, no letters, no signature, no modern objects. "
         "Absolutely no written characters anywhere: banners, flags, signs and scrolls are plain cloth with no writing; no seal stamp.")
PLACE = (" Distant wide view, no main character; only tiny distant figures. Keep the lower third of the image pale and light "
         "(mostly blank paper and faint wash) so title text can be overlaid there.")
FIGURE = (" Use the reference image for painting style only, not its character. Normal adult proportions (not chibi), half-body to "
          "three-quarter-body, distinctive original face not resembling any existing game or film character, pale background with lots of blank space.")
EVENT = (" Depict the general mood of this kind of event, not a specific story moment.")
WEAPONS = (" Any weapons are Han dynasty style (straight ring-pommel sabers, ji halberds, spears), never Japanese katanas.")
CALM = (" This is a peaceful scene: no weapon racks, no swords, halberds or spears lying around; no weapons at all except what the description names.")
HERO = (" The small hatted traveler is the chibi child with the big conical straw hat and scarf from the reference image, "
        "always seen from behind or from the back three-quarters, face completely hidden under the hat brim, never showing eyes, nose or mouth, never facing the viewer (players can be boys or girls).")

PLACES = {
 "yingru": "Wide landscape of the Yingchuan plain in central China: abandoned farm fields, a winding river with a small ferry, a walled county town with watchtowers on the horizon, a Han army camp with banners on a low hill to the north, distant yellow-turban rebel tents in a valley, smoke rising, overcast warm light. Tension before a battle.",
 "jizhou": "Wide landscape of the northern plain of Jizhou: a besieged walled city (Guangzong) ringed by deep trenches and siege camps, yellow banners on the walls, a Han army camp with palisades facing it, a fortified manor with corner towers far away, bare winter willows, dust and grey sky.",
 "youzhou": "Wide landscape of Youzhou near the northern frontier: a small county town with a horse market outside the gate, a village with one huge mulberry tree whose canopy looks like a carriage cover, young militia drilling under it, low hills and a long road leading south, cold clear light, hopeful mood far from the war.",
 "luoyang": "Wide view of the Han capital Luoyang: layered palace roofs and tall gate towers behind a wide moat, an official highway with courier riders and checkpoints leading to the city, a Buddhist temple with a white horse statue outside the walls, imperial grandeur with a hint of decay, golden haze.",
 "nanyang": "Wide landscape of Nanyang: the massive walled city of Wan with thick ramparts and a busy horse market by the gate, rice paddies and a river in the foreground, a large rebel camp with yellow banners in the hills beyond, warm southern light, humid air.",
 "world": "A bird's-eye panorama of the Central Plains of Han China seen from very high, in the style of an old painted map: the Yellow River as a broad ink line, mountain ranges in blue-grey washes, five regions suggested by small walled cities and camps with tiny banners, roads connecting them, clouds drifting over the edges, poetic and vast. No place names or labels.",
}
FIGURES = {
 "luzhi": "Portrait of a dignified Han dynasty scholar-general in his fifties: long neat beard, calm stern eyes, tall scholar's cap under a light helmet, dark robe with lacquered leather armor over the shoulders, holding a bamboo scroll in one hand and resting the other on a sword hilt, standing before faint tent flaps and a map. Upright, incorruptible, weary from a long siege.",
 "bocai": "Portrait of a rugged peasant rebel leader in his thirties: yellow headscarf tied tight, sun-darkened square face, short rough beard, fierce confident grin, coarse hemp jacket with a stolen piece of bronze armor on one shoulder, a heavy ring-pommel saber across his back, standing in front of yellow banners and campfire smoke. Practical, bold, slightly arrogant after victories.",
 "huangfusong": "Portrait of a composed Han dynasty general in his forties: clean-shaven jaw with a trimmed moustache, steady thoughtful gaze, full lamellar armor with a red cloak, a plumed helmet held under one arm, one hand raised slightly as if giving a quiet order, torchlight and night sky behind him hinting at a fire attack. Disciplined, humble, decisive.",
}
EVENTS = {
 "town": "A crowded Han dynasty town street: timber shopfronts, hanging cloth signs without writing, carts, officials in dark robes pushing through commoners, a small hatted traveler seen from behind in the foreground.",
 "road": "A dusty imperial highway with a courier rider galloping past a checkpoint, soldiers with spears at a wooden barrier, plain blank stone milestones with no carving, willows, the small hatted traveler stepping aside.",
 "forest": "Deep mountain forest in mist, twisted pines, a narrow stone path, a half-seen figure or beast between the trees, the small hatted traveler holding a bamboo staff, alert.",
 "field": "Abandoned farmland at dusk: an old farmer pulling a plough himself, broken fences, crows, ruined farmhouse, the small hatted traveler watching from the path.",
 "river": "A river ferry crossing: a flat boat with a boatman and a few refugees, reeds, a distant bridge, grey water with ink reflections, the small hatted traveler waiting on the bank.",
 "temple": "A quiet half-ruined mountain temple: moss on stone steps, incense smoke, a weathered stone wall with faint carved cloud and beast patterns (ornament only, absolutely no characters or inscriptions; pillars and plaques blank), a monk or Taoist sweeping, the small hatted traveler at the gate.",
 "village": "A small Han village lane: thatched houses, a big mulberry tree, women weaving mats, children, a militia man with a spear, the small hatted traveler greeted at the entrance.",
 "camp": "Inside an army camp: rows of tents, banners, soldiers drilling, a general's tent with a map (tent panels, door hangings and banners are plain cloth with no characters, couplets or emblems), torches, the small hatted traveler reporting to a sentry at the gate.",
 "fight": "A skirmish on a country road: three ragged bandits or rebel stragglers with sabers lunging, dust flying, the small hatted traveler mid-strike with a bamboo staff, dynamic splashed ink.",
 "clinic": "A herbalist's clinic: drawers of herbs, a steaming pot, a physician bandaging a wounded man, the small hatted traveler sitting with a bandaged arm, warm lamp light.",
 "tavern": "A roadside tavern at night: low tables, wine jars, travelers whispering, a storyteller gesturing, the small hatted traveler listening from a corner, lantern glow.",
 "academy": "A scholar's academy courtyard: students in long robes with bamboo scrolls, a master lecturing under a pavilion, plum trees, the small hatted traveler standing shyly at the back.",
 "office": "A county government office: red pillars, clerks with brushes and slips, a stern magistrate behind a desk, a petitioner kneeling, the small hatted traveler holding a sealed bamboo tube.",
 "market": "A horse and goods market outside a city gate: horses being inspected, merchants with scales, bolts of silk, a caravan of camels and carts, the small hatted traveler eyeing a horse.",
 "night": "Night scene: the small hatted traveler crouching on a rooftop or behind a wall, moonlight, patrol torches below, long shadows, mostly indigo and black ink with one warm torch tint.",
 "treasure": "Discovery in a hidden cave or old tomb: a shaft of light on a stone altar holding an ancient sword or bronze mirror, cobwebs, the small hatted traveler reaching toward it carefully.",
 "refugees": "A line of refugees on a muddy road: families carrying bundles, an ox cart, a child looking back, grey rain, the small hatted traveler offering a rice ball.",
 "altar": "A Taiping Taoist altar: yellow banners, bowls of charm water, kneeling believers, a priest burning paper talismans, smoke, the small hatted traveler at the edge of the crowd.",
 "fort": "A gentry fortress manor: high rammed-earth walls with corner towers and archers, a heavy gate opening a crack, private soldiers, refugees camped outside, the small hatted traveler at the gate.",
 "tale": "An old storyteller under a tree at a crossroads, villagers gathered, a drum and fan, swirling ink figures of heroes rising from his words above him, the small hatted traveler among the listeners.",
}

JOBS = {}
SEP = "\n\n"
for k, v in PLACES.items(): JOBS[f"places/{k}"] = (STYLE + SEP + v + PLACE + WEAPONS, "16:9")
for k, v in FIGURES.items(): JOBS[f"figures/{k}"] = (STYLE + SEP + v + FIGURE + WEAPONS, "3:4")
COMBAT = {"fight", "camp", "road", "night", "fort", "refugees", "treasure", "market"}
for k, v in EVENTS.items(): JOBS[f"events/{k}"] = (STYLE + SEP + v + EVENT + HERO + (WEAPONS if k in COMBAT else CALM), "16:9")


def run(key, suffix=""):
    prompt, ar = JOBS[key]
    for attempt in range(3):
        try:
            return key, nb.generate(prompt, f"{OUT}/{key}{suffix}.png", [REF], ar, "2K")[-30:]
        except Exception as e:
            err = str(e)
    return key, "ERROR " + err[:200]


if __name__ == "__main__":
    keys = sys.argv[1:] or [k for k in JOBS if k != "figures/luzhi"]
    suffix = ""
    if keys and keys[0].startswith("--suffix="):
        suffix = keys.pop(0).split("=", 1)[1]
    with ThreadPoolExecutor(6) as ex:
        for k, r in ex.map(lambda k: run(k, suffix), keys):
            print(k, r, flush=True)
