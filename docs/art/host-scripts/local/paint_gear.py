"""一次性：本機 klein 畫裝備、素材、寶物、碎片、名駒。不進版控。
用法：python paint_gear.py <worktree> <outdir> [name ...]   （沒給名字＝全部還沒定稿的）
每呼叫一次，每個名字各畫一張（attempt 編號遞增），原圖與成品都留在 outdir/<name>/。
"""
import io, json, sys, time, subprocess
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
WT = Path(sys.argv[1]); OUT = Path(sys.argv[2]); only = sys.argv[3:]
sys.path.insert(0, str(WT))
from PIL import Image
import numpy as np
from tianxia.features.looks.studio_local import LocalPainter
from tianxia.features.looks.cutting import cutout

STYLE = ("Traditional Chinese ink wash painting with light color washes: confident black ink brush lines, "
         "pale ochre, indigo-cyan and vermilion washes, dry-brush texture (feibai) and a few ink dots, "
         "on plain white paper. Same painting style as the reference image. Three Kingdoms era Chinese artifact. "
         "No glowing effects, no magic aura, no xianxia fantasy, no text, no calligraphy, no seal stamps, no signature, no border.")
OBJ = ("A single object only, centered, three-quarter top-down view, filling about 70% of the frame, "
       "generous empty white margin all around, pure white background, no table, no shadow box, no other objects. ")
SEAL = ("A jagged broken shard of white jade, like a large piece of a smashed porcelain cup: an irregular angular outline with sharp uneven fracture faces on most sides, "
        "and only one short straight smooth polished edge left from the original seal; visible thickness. Definitely not a cube, not a brick, not a block with cracks. "
        "Pale white jade with a faint celadon green-blue tint, fine black ink outlines, very light grey-green wash, no rainbow colors. ")
HORSE = ("A single horse only, full body, no rider, no ground scenery, plain white background, the horse filling about 80% of the frame. "
         "Painted exactly like the reference horse paintings: bold expressive black ink brush lines of varying thickness, rich ink wash shading "
         "on the body, light color washes, dynamic powerful pose, a few decorative swirling ink motifs around the horse. "
         "Han dynasty horse tack only: no leather saddle; just a flat embroidered felt saddle blanket with tassels hanging down the flank, held by a cloth girth, "
         "and a simple rope head harness with a red tassel. NO stirrups, NO western saddle, NO saddle horn, NO raised cantle, NO metal rings or buckles, "
         "not a cartoon, not a comic illustration. ")

ITEMS = {
 "scene-smithy": ("scene", "A wide medium-long shot of a small Eastern Han dynasty village smithy interior, drawn exactly in the style of the reference scene illustrations: "
   "warm cream rice-paper tone, soft sepia, ochre, yellow-earth and light brown watercolor washes, delicate fine brown-black ink lines, small figures (about a third of the picture height) with slightly cute stylized proportions, lived-in detail, cozy storybook feel. "
   "The edges of the picture fade softly out into blank cream paper, unfinished vignette borders, a few ink splatters and dry-brush marks in the corners; the painting does not fill the frame. "
   "Center left: a forge built of rammed earth and grey-blue bricks (not red bricks, not a fireplace), its glowing orange fire is the only warm bright light, a few sparks; right beside the forge a second person, a young apprentice boy in a short brown tunic, squats and pumps a big leather bag bellows with both hands. "
   "Two workers in the shop: the smith and the apprentice. Lived-in clutter: water bucket, charcoal basket, tongs, iron bars, a workbench. "
   "Center: a bare-chested Han dynasty smith with a topknot, coarse cloth trousers with leg wrappings and straw sandals, swings a hammer onto glowing iron on a plain square block anvil set on a wooden stump. "
   "On the left wall and a rack: ring-pommel sabres, long ji halberds, spears and straight iron swords. "
   "The upper right quarter of the back wall is a plain, empty, brighter plastered wall with nothing hanging on it. "
   "In one lower corner foreground, a small child seen from behind wearing a wide conical straw hat, a scarf and a short tunic, watching. "
   "No text, no seal stamps, no western fireplace, no horned anvil, no modern clothes, no thick black comic outlines."),
 "mat-gang_1": ("obj", "a small heap of glossy black iron sand poured onto a plain beige piece of coarse hemp cloth"),
 "mat-gang_2": ("obj", "a gnarled solid bar of black forged steel, as long as a forearm, irregular and lumpy like a natural animal leg bone with a slightly thicker joint at each end, solid not hollow, rough hammered surface with dents and forge scale, cold steel-blue highlights; not a tool, not a pipe, not a dumbbell, no machined shapes"),
 "mat-gang_3": ("obj", "a pitted, cratered dark grey-black meteorite iron lump with a cold steel-blue metallic sheen"),
 "mat-gang_4": ("obj", "a thick-walled coarse clay crucible, its rim scorched black, filled with glowing bright orange-red molten metal with dark slag floating on the surface and a few sparks"),
 "mat-rou_1": ("obj", "a soft fluffy bundle of pure white silk floss tied with a thin brown cord"),
 "mat-rou_2": ("obj", "a soft cloud-shaped tuft of pale blue-green silk wadding, uniform color"),
 "mat-rou_3": ("obj", "a clear transparent crystal stone that looks like frozen water, with pale blue edges"),
 "mat-rou_4": ("obj", "a small white jade bottle with a single clear dew drop at its mouth"),
 "mat-kuai_1": ("obj", "a single upturned grey-and-white feather, plain grey tones"),
 "mat-kuai_2": ("obj", "a few long black-and-white barred falcon tail feathers"),
 "mat-kuai_3": ("obj", "one single large fish scale shaped like a teardrop or shield, rounded at one end and slightly pointed at the other, with fine concentric growth rings like tree rings, blue-black with a slight metallic sheen; no radiating ribs, not a fan, not a shell"),
 "mat-kuai_4": ("obj", "a curved black animal horn with thunder-like zigzag ridges"),
 "mat-man_1": ("obj", "a wet glossy smooth black river pebble, oval"),
 "mat-man_2": ("obj", "a rough block of plain yellow-brown rammed earth with straw bits, earthy brown tones only"),
 "mat-man_3": ("obj", "a square, thick, heavy dark grey-black cast iron ingot, iron colors only"),
 "mat-man_4": ("obj", "a coarse plain brown earthenware bowl filled with deep black soil"),
 "treasure-ningshen_xiangnang": ("obj", "a small embroidered dark red silk sachet with a hanging tassel"),
 "treasure-guanshan_shi": ("obj", "a small craggy grey scholar's rock shaped like a miniature mountain range with several jagged peaks and natural veins, standing on a carved rosewood stand"),
 "treasure-zhanji_canjian": ("obj", "a few broken bamboo slips bound with leather cords, blank"),
 "treasure-baizhan_hufu": ("obj", "an old worn green-brown bronze amulet disc with a simple plain cloud pattern and no characters, hanging on a faded red cord"),
 "treasure-ruding_putuan": ("obj", "a round woven golden straw meditation cushion, straw color only"),
 "treasure-wumu_mingci": ("obj", "a small blank ebony wooden name tablet with a rounded top and a short silk cord, polished black wood grain, nothing written on it"),
 "treasure-shiyi_nang": ("obj", "a bulging old grey-brown cloth pouch tied at the neck"),
 "treasure-kouguan_yu": ("obj", "a square green jade plaque with a simple carved border, threaded on a silk cord"),
 "treasure-jiu_caoxie": ("obj", "a pair of ancient woven rice-straw sandals: open-toed, with straw rope loops and tie cords, frayed worn soles, a little dried mud"),
 "treasure-yedu_zhujian": ("obj", "an unrolled bamboo book made of many narrow bamboo slips tied side by side with cords, lying flat, blank, beside a small clay oil lamp with a tiny flame"),
 "treasure-yandi_jiunang": ("obj", "a brown leather wine skin bag plugged with a wooden stopper"),
 "treasure-mendi_mingtie": ("obj", "a Han dynasty name card: a folded vermilion silk-covered card tied with a silk cord, with a small plain wooden writing tablet laid on top of it, the surfaces blank; no cast shadow"),
 "treasure-tanmu_nianzhu": ("obj", "a loose string of dark brown sandalwood prayer beads lying in a curve"),
 "seal-chishou": ("seal", "On this shard sits a broken-off half of a small carved coiled dragon figure (the seal handle), its dragon head visible."),
 "seal-xuanniu": ("seal", "This shard carries half of a thick carved loop handle with half of a round cord hole broken through, black ink-like stain seeping into the jade around the hole."),
 "seal-yunzhuan": ("seal", "This shard is flat; on its top face are a few incised curving groove lines like swirls of cloud, abstract decoration only, no letters, no characters."),
 "seal-jinjiao": ("seal", "The one original corner of this shard is wrapped in a thin hammered gold sheet."),
 "seal-chenglu": ("seal", "Its top surface has one small shallow round dish-like hollow."),
 "seal-chizhang": ("seal", "A long thin sliver-shaped shard with a vermilion red stain streaking diagonally through the jade."),
 "seal-guixin": ("seal", "Fine curved vein lines on this shard spiral inward toward one point, like a whirlpool."),
 "horse-liyun": ("horse", "Pose: galloping. A snow-white stallion galloping; its very long white mane and tail fly backward and break apart into wisps of cloud, swirling cloud-shaped ink motifs trailing behind."),
 "horse-benlei": ("horse", "Pose: flying gallop, all four legs stretched in the air, no hoof touching the ground. A jet-black horse charging, big clouds of brown ink-wash dust exploding beneath and behind its hooves."),
 "horse-yinxue": ("horse", "Pose: standing still, neck stretched down, muzzle touching the ground to drink. A blue-grey horse with white dapples drinking snowmelt from a small pool of thin ice, white snow drifts piled around its hooves, snowflakes falling."),
 "horse-xiaoyuan": ("horse", "Pose: rearing straight up on its hind legs, front legs raised high in the air, body almost vertical, head thrown back with mouth open neighing. A deep jujube-red chestnut horse, mane flying."),
}

OBJSTYLE = ("Chinese ink painting with light washes: confident black ink outlines, dry-brush texture and a few ink dots, "
    "restrained natural colors true to the real material, clean flat washes, a touch of vermilion only where the object really has red; "
    "no random multicolored blotches, no rainbow stains, no pastel splotches. Plain white paper background. "
    "Three Kingdoms era Chinese item. Absolutely no text, no Chinese characters, no writing, no calligraphy, no seal stamps, no signature, "
    "no glowing effects, no magic aura, no fantasy.")
MATTE = {"mat-rou_1", "treasure-tanmu_nianzhu", "treasure-kouguan_yu", "treasure-baizhan_hufu", "treasure-ningshen_xiangnang"}

def prompt_of(kind, text):
    if kind == "scene":
        return text
    if kind == "obj":
        return OBJ + "The object: " + text + ". " + OBJSTYLE
    if kind == "seal":
        return OBJ + SEAL + text + " " + OBJSTYLE
    return text + " " + HORSE + text + " " + STYLE.replace("Three Kingdoms era Chinese artifact.", "Three Kingdoms era Chinese warhorse.")

def refs_of(kind):
    if kind == "scene":
        return [WT / "web/img/events/clinic.webp", WT / "web/img/events/tavern.webp", WT / "web/img/events/market.webp"]
    if kind == "horse":
        return [WT / "web/horse-tashuang.webp", WT / "web/horse-polang.webp"]
    return [WT / "web/horse-baiti.webp"]

def despeck(rgba):
    from scipy import ndimage
    a = np.asarray(rgba).copy()
    lab, n = ndimage.label(a[..., 3] > 8)
    if n > 1:
        sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
        keep = [i + 1 for i, s in enumerate(sizes) if s >= 0.03 * sizes.max()]
        a[..., 3] = np.where(np.isin(lab, keep), a[..., 3], 0)
    return Image.fromarray(a, "RGBA")

def square(rgba, size=256, pad=0.04):
    rgba = despeck(rgba)
    box = rgba.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    rgba = rgba.crop(box)
    w, h = rgba.size
    side = int(max(w, h) * (1 + 2 * pad))
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(rgba, ((side - w) // 2, (side - h) // 2))
    return canvas.resize((size, size), Image.LANCZOS)

def union(p, raw, im):
    """白底法留得住塵土雪花，BiRefNet 留得住白馬身體：兩個 alpha 取大的。"""
    cut = cutout(im)[0]
    m = Image.open(io.BytesIO(p.matte(raw)))
    if m.mode != "RGBA":
        return cut
    rgb = np.asarray(im.convert("RGB")).astype(np.int16)
    mn, mx = rgb.min(2), rgb.max(2)
    inked = ~((mn > 215) & ((mx - mn) < 25))  # 白底法留下、但不是紙白的（塵土、雪的藍邊、墨）
    extra = np.where(inked, np.asarray(cut)[..., 3], 0)
    a = np.maximum(np.asarray(m.convert("RGBA"))[..., 3], extra).astype(np.uint8)
    rgba = np.asarray(cut).copy(); rgba[..., 3] = a
    return Image.fromarray(rgba, "RGBA")

def horse_fit(rgba):
    rgba = despeck(rgba)
    box = rgba.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    rgba = rgba.crop(box)
    w, h = rgba.size
    s = min(680 / w, 520 / h)
    rgba = rgba.resize((int(w * s), int(h * s)), Image.LANCZOS)
    canvas = Image.new("RGBA", (800, 600), (0, 0, 0, 0))
    canvas.paste(rgba, ((800 - rgba.width) // 2, (600 - rgba.height) // 2))
    return canvas

def scene_fit(im):
    im = im.convert("RGB")
    w, h = im.size
    tw = int(h * 750 / 419)
    x = (w - tw) // 2
    return im.crop((x, 0, x + tw, h)).resize((750, 419), Image.LANCZOS)

def ollama_busy():
    try:
        import requests
        return requests.get("http://127.0.0.1:11434/api/ps", timeout=3).json().get("models") or []
    except Exception:
        return []

def main():
    p = LocalPainter()
    names = only or [n for n in ITEMS if not (OUT / n / "final").exists()]
    log = OUT / "log.jsonl"
    for n in names:
        m = ollama_busy()
        if m:
            print("Ollama 佔著卡，停手：", [x.get("name") for x in m], flush=True)
            return 3
        kind, text = ITEMS[n]
        d = OUT / n; d.mkdir(parents=True, exist_ok=True)
        k = len(list(d.glob("raw_*.png"))) + 1
        imgs = [r.read_bytes() for r in refs_of(kind)]
        aspect = "16:9" if kind == "scene" else ("3:2" if kind == "horse" else "1:1")
        t = time.time()
        raw = p.paint(prompt_of(kind, text), imgs, aspect, "")
        (d / f"raw_{k}.png").write_bytes(raw)
        im = Image.open(io.BytesIO(raw))
        if kind == "scene":
            out = scene_fit(im); out.save(d / f"out_{k}.webp", "WEBP", quality=90)
        elif kind == "horse":
            out = horse_fit(union(p, raw, im)); out.save(d / f"out_{k}.webp", "WEBP", quality=90)
        elif n in MATTE:
            matted = Image.open(io.BytesIO(p.matte(raw)))
            rgba = matted if matted.mode == "RGBA" else cutout(im)[0]
            out = square(rgba); out.save(d / f"out_{k}.webp", "WEBP", quality=90)
        else:
            rgba, _ = cutout(im)
            out = square(rgba); out.save(d / f"out_{k}.webp", "WEBP", quality=90)
        dt = time.time() - t
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"name": n, "attempt": k, "sec": round(dt, 1), "t": time.time()}) + "\n")
        print(f"{n} #{k} {dt:.1f}s", flush=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
