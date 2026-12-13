import sys, os, random, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, r"C:\Users\User\Documents\ai_story-tianxia")
from tianxia.features.looks.studio_local import LocalPainter

OUT = r"C:\Users\User\AppData\Local\Temp\claude\s\435216972761\scratchpad\out"
os.makedirs(OUT, exist_ok=True)
STYLE = ("ink wash with muted watercolor, Chinese historical illustration (Eastern Han, 184 AD), "
         "warm beige paper texture, fine linework, vertical composition. The painting has no border and no frame; "
         "it fades softly into blank cream paper at the edges like a vignette. Absolutely no writing anywhere: "
         "no calligraphy, no Chinese characters, no red seal stamps, no signature.")
P = {
 "chapter1_gate": "the half-open north gate of Changshe city, a Han dynasty rammed-earth city wall with a tiled gate tower, crowds of ragged refugees with carrying poles and children pressing in, an old lame soldier with a topknot holding a long halberd across his chest, studying a newcomer",
 "chapter1_letter": "a lone courier on a dusty road outside a Han dynasty city, a sealed letter in hand, a family resting by the roadside, a man carrying an old woman on his back, a woman holding two children",
 "chapter1_yellow": "a Yellow Turban rebel camp gate with a huge bronze cauldron over a roaring fire, ragged people queueing with bowls, a small boy on tiptoe tying a yellow cloth around a crouching stranger's head",
 "chapter1_fire": "night campfire in a Yellow Turban rebel camp, a black-faced burly rebel leader with a yellow headband speaking to a circle of men, at the edge a thin young squad leader with a nicked left ear playing a leaf whistle",
 "chapter1_after": "a scattered battlefield in open fields at dusk, broken spears and abandoned wooden carts, trampled yellow cloths, smoke drifting, a few small survivors walking away",
 "chapter3_camp": "a Han army siege camp outside the walls of Wancheng, an official in robes counting sacks of grain in an open tent, outside a fierce young general in lamellar armor sharpening his sword",
 "chapter3_shop": "a narrow street in a walled Han dynasty city, a small flatbread shop with a blazing clay oven, a woman slapping dough on a board, two little girls picking up firewood by the oven",
 "chapter3_watergate": "the back yard of a bread shop at dusk, a pile of firewood half hiding a low brick arch in the city wall with freshly mortared seams, a woman holding a rolling pin standing guard, two little girls peeking from a doorway",
 "chapter3_wall": "townspeople defenders on a city wall carrying whatever they have, stones, roof tiles, kitchen knives, while siege ladders are being built far below in the distance",
 "chapter3_after": "morning after the battle for the city, a siege ladder still leaning against the city wall, thin smoke over tiled rooftops, a woman handing out flatbread to people in the street",
 "chapter4_siege": "a quiet orderly Han army siege camp with three deep trenches and two rows of wooden palisades around a distant walled city, a tall white-bearded old general in armor standing alone looking at the walls",
 "chapter4_night": "night by a campfire at a camp gate, three sworn brothers in Han dynasty clothes: a calm man with long arms, a red-faced man with a long black beard, and a black-faced round-eyed burly man roasting a slightly burnt rabbit on a stick",
 "chapter4_laundry": "a damp laundry court in a corner of the Han dynasty Luoyang palace, steam and long hanging cloths, an old washerwoman scrubbing clothes in a wooden tub",
 "chapter4_price": "a damp palace laundry court with hanging cloths, two Han dynasty palace eunuchs in dark robes and caps standing and questioning, an old washerwoman kneeling with her hands still in the wooden tub, head down, not looking up",
 "chapter4_cart": "a prisoner cart with wooden bars pulled by an ox along a road toward the capital, an old white-bearded general sitting upright inside, soldiers walking alongside watching in silence",
 "chapter5_muster": "a Han army muster before the walls of Guangzong, rows of soldiers in armor with spears and red banners, a general standing reading names from an unrolled bamboo slip scroll",
 "chapter5_prisoners": "a rear army camp, Yellow Turban prisoners with yellow headbands crouching on the ground under guard of Han soldiers with spears, one young prisoner with a nicked left ear looking up",
 "chapter5_sickbed": "the innermost hall behind a Daoist altar, many small oil lamps and kneeling chanting followers with yellow headbands, an emaciated old man lying on a narrow bamboo bed, eyes open",
 "chapter5_eve": "the night before the final battle, layer after layer of army torches stretching from camp gates to the dark city walls, inside the city people sharpening blades and chanting",
 "chapter5_after": "dawn over a fallen walled city, broken gates, yellow banners trampled in mud, white smoke rising, a lone small figure on a hill in the foreground seen from behind looking at it",
}
EXTRA = {}  # per-name prompt additions for retries
if os.path.exists(os.path.join(OUT, "extra.txt")):
    for line in open(os.path.join(OUT, "extra.txt"), encoding="utf-8"):
        if "|" in line:
            k, v = line.split("|", 1)
            EXTRA[k.strip()] = v.strip()
names = sys.argv[1].split(",")
n = int(sys.argv[2])
p = LocalPainter()
for name in names:
    for _ in range(n):
        k = len([f for f in os.listdir(OUT) if f.startswith(name + "_") and f.endswith(".png")]) + 1
        body = P[name] + (", " + EXTRA[name] if name in EXTRA else "")
        prompt = f"{body}. {STYLE}"
        g = p.graph(prompt, [], 896, 1120, random.randrange(2**31))
        pid = p._post("/prompt", {"prompt": g})["prompt_id"]
        data = p._fetch(p._wait(pid))
        open(os.path.join(OUT, f"{name}_{k:02d}.png"), "wb").write(data)
        print(name, k, flush=True)
