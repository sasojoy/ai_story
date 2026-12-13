"""一次性：軍議會議桌那一頁的候選圖（本機 klein）。不進版控。
用法：python paint_junyi.py <job> <張數>   → 原圖存在 junyi-raw/<job>/NN.png
      python paint_junyi.py finish <job> <原圖編號> <候選字母>  → 寫進工作樹 web/img/junyi/_candidates/
"""
import io, sys, time
from pathlib import Path

WT = Path(r"C:\Users\User\Documents\junyi-art-tmp")
sys.path.insert(0, str(WT))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from PIL import Image  # noqa: E402
from tianxia.features.looks.studio_local import LocalPainter  # noqa: E402
from tianxia.features.looks.cutting import cutout  # noqa: E402

RAW = Path(__file__).parent
OUT = WT / "web/img/junyi/_candidates"
PS_FLAG = Path(r"C:\Users\User\Documents\ai_story-tianxia\.local\power_save")

STYLE = ("Chinese ink-wash painting with light color washes: confident black ink linework, pale ochre, indigo and "
         "vermilion washes, dry-brush streaks and ink spatters, hand-made feel, aged paper tone. Late Eastern Han "
         "dynasty China, plain and rustic. Match the brush style and palette of the reference image only, not its "
         "subject or composition. No text, no calligraphy, no inscriptions, no seals or stamps, no letters anywhere. "
         "No fantasy, no glowing effects, no magic.")
FIG = WT / "web/img/figures/huangfusong.webp"
OBJ = WT / "web/horse-baiti.webp"
SCN = WT / "web/img/events/market.webp"

def man(desc):
    return ("Half-length portrait of one man, head and shoulders and upper chest, face in the upper half and centered, "
            f"looking slightly toward the viewer. {desc} Simple pale paper background with a faint ink wash behind him. "
            + STYLE)

def tok(desc):
    return ("A single small object centered on a plain pure white background, generous empty white margin all around, "
            f"seen from above at a slight angle. {desc} The top face is flat, smooth and blank with no marks, "
            "large enough to hold one written character later. Soft small shadow. " + STYLE.replace("dry-brush streaks and ink spatters, ", "") + " The white background around the object is perfectly clean: no ink splashes, no color washes, no spatter dots.")

TENT_FRAME = ("Strict top-down overhead view looking straight down at the floor, like a floor plan. The central sixty "
              "percent of the picture is EMPTY bare floor with nothing on it. All objects are only around the edges: "
              "at the top edge one commander's seat; along the left edge two seats; along the right edge two seats; "
              "at the bottom edge one seat. ")
TABLE = ("Strict top-down overhead view looking straight down. One table top fills the whole picture edge to edge, "
         "on a plain pure white background. The whole top surface is one continuous material edge to edge with no inset panel, no paper, no cloth on it; its middle is plain and empty with no objects and no stains. The white background around it is perfectly clean, no ink splashes. ")

JOBS = {
    "man-ma": (man("A Han dynasty imperial army captain in his thirties wearing lamellar armor, short beard, eager and "
                   "hot-blooded expression, ready to fight."), FIG, (1024, 1024)),
    "man-du": (man("An old army adviser in his fifties in a dark scholar-official robe, long grey beard, calm and "
                   "cautious steady expression."), FIG, (1024, 1024)),
    "man-chen": (man("A civil clerk about forty years old wearing a Han dynasty jinxian scholar's cap, holding a "
                     "bundle of bamboo slips, gentle mild face."), FIG, (1024, 1024)),
    "man-qian": (man("A very old gaunt granary clerk aged sixty, deeply wrinkled face, hollow cheeks, eyes squinted almost shut like slits, sparse grey hair and thin wispy grey beard, skinny bony frame, plain faded robe, a small cloth pouch "
                     "of counting rods hanging at his waist."), FIG, (1024, 1024)),
    "man-heisan": (man("A burly rebel vanguard leader with very dark sun-burnt brown skin, coarse broad face, rough stubble beard, a plain unmarked yellow cloth headband, bare-chested with an "
                       "animal pelt over his shoulders, wide grin."), FIG, (1024, 1024)),
    "man-laodao": (man("A tall thin old Taoist priest with a yellow cloth wrapped on his head, holding a stick of "
                       "incense, deep somber gaze."), FIG, (1024, 1024)),
    "man-zhou": (man("A down-on-his-luck scholar who keeps the accounts, yellow cloth headband, worn old long robe, "
                     "slightly furrowed brows."), FIG, (1024, 1024)),
    "man-laoqin": (man("A chubby camp cook with a yellow cloth headband, coarse cloth apron, holding a wooden ladle."),
                   FIG, (1024, 1024)),
    "tok-guan-qi": (tok("A small thick wooden token like a fat square game piece with rounded corners, glossy "
                        "vermilion red lacquer, thin gold painted rim."), OBJ, (1024, 1024)),
    "tok-guan-zhong": (tok("A small thick wooden token like a fat square game piece with rounded corners, glossy "
                           "black lacquer, thin gold painted rim."), OBJ, (1024, 1024)),
    "tok-guan-liang": (tok("A small thick wooden token like a fat square game piece with rounded corners, glossy "
                           "ochre yellow lacquer, thin gold painted rim."), OBJ, (1024, 1024)),
    "tok-huang-qi": (tok("A round smooth pebble with a strip of yellow cloth tied around its side."), OBJ, (1024, 1024)),
    "tok-huang-zhong": (tok("A round smooth dark grey river pebble."), OBJ, (1024, 1024)),
    "tok-huang-liang": (tok("A round smooth pale cream colored river pebble."), OBJ, (1024, 1024)),
    "map-changshe": ("An old unrolled painted silk landscape map, flat top-down plan view looking straight down from directly above (not isometric, not a side view), north at top. Painted terrain in "
                     "ink wash with light color. There is NO title, no heading, no labels, no characters, no writing anywhere, the top margin is plain empty silk. Layout: the top third is a wide field of dry "
                     "yellow grass with many tiny yellow tents and small yellow flags scattered in it; in the top "
                     "right corner a few dry-brush strokes showing wind blowing from right to left. Slightly below "
                     "the center and horizontally centered, a small square walled town with crenellated walls on four sides and four gate "
                     "towers. On the left middle, a square army camp enclosed by a wooden palisade with a few white "
                     "tents and one red flag, with a few small hills just above it. Below the town, a gently curving "
                     "river running from left to right, with a ferry crossing on its left part (a few planks and a "
                     "small boat). Bottom right corner: a few thatched huts on the south bank. Bottom left beside "
                     "the ferry: two or three small huts. Thin dotted paths connect the town gates, the grass field, "
                     "the ferry and the huts. A border of plain aged silk all around with old stains and fold "
                     "creases. " + STYLE, SCN, (928, 1120)),
    "table-guan": (TABLE + "A low dark lacquered wooden table with simple cloud scroll pattern along the edges, visible "
                   "wood grain, bronze corner caps on the four corners. " + STYLE, OBJ, (928, 1120)),
    "table-huang": (TABLE + "A crude low table top made of four or five rough weathered wooden planks laid tightly side by side, brown wood "
                    "grain and knots across the whole surface, uneven plank edges, two cross battens visible at the ends. " + STYLE, OBJ, (928, 1120)),
    "table-huang2": (TABLE + "An old worn animal hide spread flat over a straw mat on the ground, rough and "
                     "rustic. " + STYLE, OBJ, (928, 1120)),
    "tent-guan": (TENT_FRAME + "Inside a Han imperial army commander's tent at night. Woven reed mats cover the "
                  "floor. At the top edge a commander's low dais seat with the corner of a folding screen; two "
                  "sitting mats on each side; at the four corners bronze oil lamp stands, the corner of a weapon "
                  "rack, bamboo scrolls, a quiver of command arrows. Warm yellow lamplight, tent cloth along the "
                  "border. It is deep night: the whole scene is dim and dark, warm orange pools of light only around the lamps, the empty middle is a dim brownish reed mat in shadow, not white, not paper. " + STYLE, SCN, (864, 1152)),
    "tent-huang": (TENT_FRAME + "An open dirt clearing in front of a rebel altar in a Yellow Turban camp at night. "
                   "Packed earth and grass. At the top edge a crude earthen altar with an incense burner and the "
                   "corner of a yellow banner; around the sides straw mats and tree stumps as stools, clay bowls, "
                   "torches; firelight from a campfire on one side. No chairs, people sit on the ground. It is deep night: the whole scene is dark, orange firelight only near the fire and torches, the empty middle is dark brown packed mud in shadow, not white, not paper. " + STYLE,
                   SCN, (864, 1152)),
}


MAPHEAD = ("An old unrolled painted silk landscape map, flat top-down plan view looking straight down from directly above (not isometric, not a side view), north at top. Painted terrain in "
           "ink wash with light color. There is NO title, no heading, no labels, no characters, no writing anywhere, the top margin is plain empty silk. Layout: ")
MAPTAIL = (" A border of plain aged silk all around with old stains and fold creases. " + STYLE)
JOBS.update({
    "map-yingchuan": (MAPHEAD + "the top third is a range of low rolling hills and woods, with many tiny yellow tents and small "
        "yellow flags pitched densely on the slopes; in the top right corner a thin narrow mountain path winds away behind a hill. "
        "A straight yellow-earth main road runs from the top edge to the bottom edge straight down the middle of the picture. "
        "On the road, just below the center, a small hastily pitched army camp of a few white tents and one red flag, with no fence. "
        "On the left middle, a dense dark forest. On the right middle, a small village of thatched huts with a few farm fields. "
        "In the bottom third, a river runs from left to right across the picture, and where the road crosses the river there is a wooden bridge. "
        "On the south bank at the very bottom center, the upper half of a small walled town shows: a stretch of city wall with one gate tower. "
        "In the bottom left corner, a ferry landing on the riverbank with one small boat. "
        "Thin dotted paths connect the village, the ferry landing and the forest to the main road." + MAPTAIL, SCN, (928, 1120)),
    "map-guangzong": (MAPHEAD + "in the exact center, a large square walled city with crenellated battlements and four gate towers, "
        "many yellow flags planted all along its walls. All around the city, a ring of siege moat and earthen rampart encircles it, "
        "and the ring has one clear gap on the right side (east). On the left middle, a very large orderly army camp enclosed by a wooden palisade, "
        "with many white tents and a few red flags. In the top right corner, a river flows diagonally, with reeds along its bank. "
        "At the bottom center, south of the city and outside the moat, a row of siege ladders and wooden siege frames, with piles of timber and a few work sheds. "
        "In the bottom right corner, a village of a few thatched huts, and a thin dotted path runs from the gap on the east of the ring to the village. "
        "In the top left corner, a few low hills, with a wooden watchtower on one hill." + MAPTAIL, SCN, (928, 1120)),
    "man-deng": (man("A Han dynasty imperial army colonel about forty years old in iron lamellar armor, square face, thick heavy eyebrows, "
                     "fierce, impatient and hot-tempered expression."), FIG, (1024, 1024)),
    "man-han": (man("A Han dynasty chief clerk in his fifties wearing a dark civil official's deep robe and a jinxian scholar's cap, thin and lean, "
                    "one hand stroking his short beard, calm and steady composed expression."), FIG, (1024, 1024)),
    "man-wei": (man("A young Han dynasty aide in his twenties dressed as a Confucian scholar, hair tied up in a simple topknot, kind warm gentle eyes, "
                    "holding one rolled bundle of bamboo slips."), FIG, (1024, 1024)),
    "man-lu": (man("A fifty-year-old army master carpenter in a coarse plain short tunic with sleeves rolled up, thick calloused hands, "
                   "holding a woodworking axe, honest down-to-earth plain expression, weathered face."), FIG, (1024, 1024)),
})

JOBS["map-guangzong2"] = (JOBS["map-guangzong"][0].replace(
    "and the ring has one clear gap on the right side (east).",
    "The ring is unbroken and closed on the north, west and south sides; its ONLY opening is one gap on the right side (east), level with the city's east gate.").replace(
    "a thin dotted path runs from the gap on the east of the ring to the village.",
    "a thin dotted path leaves the city through the east gap of the ring and curves down to the village; no path crosses the ring anywhere else."),
    SCN, (928, 1120))

JOBS["man-wei2"] = (man("A young Han dynasty aide about twenty-two years old, clean-shaven beardless youthful smooth face, dressed as a Confucian scholar "
                        "in a plain pale crossed-collar robe, hair tied up in a simple topknot, kind warm gentle eyes, holding against his chest a half-unrolled "
                        "Han dynasty bamboo slip book made of many thin flat bamboo strips bound side by side with cords, the strips are blank."), FIG, (1024, 1024))
JOBS["man-lu2"] = (man("A fifty-year-old Han dynasty army master carpenter, weathered face, short grey-streaked beard, hair in a topknot wrapped with a cloth, "
                       "wearing an ancient Chinese coarse hemp short jacket with a crossed collar wrapped left over right, tied with a rope belt, "
                       "no buttons, no pockets, no shirt collar, sleeves rolled up to the elbows showing thick forearms and calloused hands, "
                       "holding a woodworking axe, honest down-to-earth plain expression."), FIG, (1024, 1024))

# 最後的尺寸與要不要去白底
FINAL = {"man": ((512, 512), False), "tok": ((192, 192), True), "map": ((750, 900), False),
         "table": ((750, 900), True), "tent": ((780, 1040), False)}


def wait_power_save():
    while True:
        try:
            v = PS_FLAG.read_text(encoding="utf-8").strip().lower()
        except OSError:
            v = ""
        if v and v not in {"0", "off", "false", "no", "none"}:
            return
        print("省電模式關著，等顯卡…", flush=True)
        time.sleep(60)


def paint(job, n):
    prompt, ref, (w, h) = JOBS[job]
    d = RAW / job
    d.mkdir(exist_ok=True)
    p = LocalPainter()
    refb = io.BytesIO()
    Image.open(ref).convert("RGB").save(refb, "PNG")
    start = len(list(d.glob("*.png")))
    for i in range(start, start + n):
        wait_power_save()
        import tianxia.features.looks.studio_local as sl
        sl.SIZES["job"] = (w, h)
        for attempt in range(3):
            try:
                raw = p.paint(prompt, [refb.getvalue()], "job", "")
                break
            except Exception as exc:  # noqa: BLE001
                print("busy", exc, flush=True)
                time.sleep(20)
        else:
            continue
        (d / f"{i:02d}.png").write_bytes(raw)
        print(f"{job} {i:02d}", flush=True)


def finish(job, idx, letter):
    src = RAW / job / f"{int(idx):02d}.png"
    name = {"table-huang2": "table-huang", "map-guangzong2": "map-guangzong", "man-wei2": "man-wei", "man-lu2": "man-lu"}.get(job, job)
    size, cut = FINAL[name.split("-")[0]]
    im = Image.open(src).convert("RGB")
    if cut:
        m = Image.open(io.BytesIO(LocalPainter().matte(src.read_bytes()))).convert("RGBA")
        if name.startswith("tok") and m.getextrema()[3][0] < 255:
            import numpy as np
            from scipy import ndimage
            a = np.asarray(m).copy()
            lab, n = ndimage.label(a[..., 3] > 128)
            if n > 1:
                big = 1 + int(np.argmax(ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))))
                keep = ndimage.binary_dilation(lab == big, iterations=3)
                a[..., 3] = np.where(keep, a[..., 3], 0)
            rgba = Image.fromarray(a)
        elif m.getextrema()[3][0] < 255:
            rgba = m
        else:
            rgba, _ = cutout(im)
        bbox = rgba.getbbox()
        rgba = rgba.crop(bbox)
        if name.startswith("tok"):
            s = int(max(rgba.size) * 1.12)
            sq = Image.new("RGBA", (s, s), (0, 0, 0, 0))
            sq.alpha_composite(rgba, ((s - rgba.width) // 2, (s - rgba.height) // 2))
            rgba = sq
        else:
            canvas = Image.new("RGBA", size, (0, 0, 0, 0))
            rgba.thumbnail(size, Image.LANCZOS)
            canvas.alpha_composite(rgba, ((size[0] - rgba.width) // 2, (size[1] - rgba.height) // 2))
            rgba = canvas
        im = rgba.resize(size, Image.LANCZOS)
    else:
        # 照比例裁中間再縮
        tw, th = size
        r = tw / th
        if im.width / im.height > r:
            nw = int(im.height * r)
            im = im.crop(((im.width - nw) // 2, 0, (im.width - nw) // 2 + nw, im.height))
        else:
            nh = int(im.width / r)
            im = im.crop((0, (im.height - nh) // 2, im.width, (im.height - nh) // 2 + nh))
        im = im.resize(size, Image.LANCZOS)
    OUT.mkdir(parents=True, exist_ok=True)
    dst = OUT / f"{name}-{letter}.webp"
    im.save(dst, "WEBP", quality=88, method=6)
    print("wrote", dst, im.size, im.mode)


if __name__ == "__main__":
    if sys.argv[1] == "finish":
        finish(*sys.argv[2:5])
    else:
        for job in sys.argv[1].split(","):
            paint(job, int(sys.argv[2]))
