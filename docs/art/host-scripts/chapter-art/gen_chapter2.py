import sys, os, random, requests
sys.path.insert(0, r"C:\Users\User\Documents\ai_story-tianxia")
from tianxia.features.looks.studio_local import LocalPainter

OUT = r"C:\Users\User\AppData\Local\Temp\claude\s\140224748598\scratchpad\out"
os.makedirs(OUT, exist_ok=True)
STYLE = ("ink wash with muted watercolor, Chinese historical illustration (Eastern Han, 184 AD), "
         "warm beige paper texture, fine linework, vertical composition. The painting has no border and no frame; it fades softly into blank cream paper at the edges like a vignette. Absolutely no writing anywhere: no calligraphy, no Chinese characters, no red seal stamps, no signature.")
P = {
 "g2_tower": "Han dynasty Chinese general Huangfu Song in lamellar armor with a red cape standing on a rammed-earth city wall at dusk, looking out over a vast dry reed marsh with many distant tents and thin cooking smoke, a young soldier beside him, wind blowing red banners",
 "g2_marsh": "night, dark blue shadows, tall dry reeds taller than a man, a thin barefoot 10-year-old peasant boy in ragged clothes hugging a huge bundle of straw, startled wide eyes, face to face with a crouching Han dynasty soldier with a topknot hair bun and leather lamellar armor, no hat, faint orange campfire glow far away behind the reeds",
 "g2_xiaoyi": "night in a Yellow Turban rebel camp, a teenage boy with a yellow cloth headband sitting outside a tent, holding a green leaf to his lips like a whistle, a dark silhouette of a figure approaching in shadow from the background",
 "h2_catch": "night, Yellow Turban rebel camp lit by torches, a small boy lying face-down on scattered straw, a burly rebel officer wearing a yellow headband kneeling on top of him and pressing him down to the ground with one big hand on his back, a crowd of rebels with yellow headbands watching in a circle, the boy lifting his head and looking around searching for someone",
 "h2_flee": "pitch-black night sky, the only light comes from the orange fire, a reed marsh camp of tents on fire, wind-driven flames and sparks, rebels with yellow headbands and old people fleeing toward a dark hill, in the foreground a man carrying a small child on his back running",
 "g2_after": "dawn after a great fire, a blackened burnt reed marsh stretching for miles with thin white smoke still rising, blackened flattened reed stubble and ash on the ground, a lone small figure in a long Han dynasty robe and topknot standing on the walkway of a Chinese city gate tower with a tiled roof, seen from behind, looking at the ruined marsh, pale morning light",
}
names =sys.argv[1].split(",")
n = int(sys.argv[2])
p = LocalPainter()
for name in names:
    for _ in range(n):
        k = len([f for f in os.listdir(OUT) if f.startswith(name + "_")]) + 1
        prompt = f"{P[name]}. {STYLE}"
        g = p.graph(prompt, [], 896, 1120, random.randrange(2**31))
        pid = p._post("/prompt", {"prompt": g})["prompt_id"]
        data = p._fetch(p._wait(pid))
        open(os.path.join(OUT, f"{name}_{k:02d}.png"), "wb").write(data)
        print(name, k, flush=True)



