"""scripts/webqa 自己的測試：雜訊表放的是 B、C 波真的出現過的列（鏡名與數字照當時的比對紀錄），看漏的就是沒人驗的。"""
import ast
import gzip
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "scripts" / "webqa"
HOSTS = ("127.0.0.1:8292", "localhost:8293")


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"webqa_{name}_under_test", TOOL / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def noise():
    return _load("noise")


@pytest.fixture(scope="module")
def compare():
    pytest.importorskip("PIL")
    sys.path.insert(0, str(TOOL))
    return _load("compare")


# ── 雜訊表 ──

@pytest.mark.parametrize("row, pixels, levels, view", [
    ("016_newbie_c05_now-more", 19, 2, "375-light"),  # (23,671)-(352,673)，B r1 判成雜訊沒嚴格證明的那一條
    ("331_pe_c07_duty-open", 76, 2, "1280"),  # (336,247)-(339,614)，同上
    ("082_pr_c39_melt-mode+melt-mode", 11, 1, "1280"),  # (935,115)-(937,149)，同一份程式跑兩次也會出現（第 77 批第一段量到）
    ("015_newbie_c04_sides-first", 18, 3, "375-light"),
    ("579_ml_c10_mall-tab+look-seg", 33, 10, "375-light"),
])
def test_rounded_corner_rows_of_wave_b_are_anti_aliasing(noise, row, pixels, levels, view):
    assert noise.pixel_class(pixels, levels, view=view) == "aa", row


def test_a_real_looking_difference_is_not_noise(noise):
    assert noise.pixel_class(6647, 212, view="1280") is None  # 340_mt_shuffle：差一個字就是這個量
    assert noise.pixel_class(101, 2, view="375-light") is None  # 過了張數
    assert noise.pixel_class(12, 13, view="375-light") is None  # 過了色階


def test_nothing_is_noise_when_either_side_was_unstable_or_the_dom_differs(noise):
    assert noise.pixel_class(11, 1, view="1280", unstable=True) is None
    assert noise.pixel_class(11, 1, view="1280", clean=False) is None
    assert noise.pixel_class(210000, 200, view="1280", sw_a=1265, sw_b=1280, unstable=True) is None
    assert noise.style_class({"margin-left"}, True, unstable=True) is None


def test_only_a_picture_with_nothing_else_different_is_drawn_again(noise):
    # 第 237 批：AA 波鐵匠鋪 045 的 375 深色 102 px、淺色 40 色階，A 對 A 也紅；兩邊重畫出過同一張就是這一景自己的畫法
    assert noise.recheck_candidate(clean_strict=True, unstable=False, same_size=True)
    assert not noise.recheck_candidate(clean_strict=False, unstable=False, same_size=True)  # 有樣式差（連 used 值也算）：照舊直接紅
    assert not noise.recheck_candidate(clean_strict=True, unstable=True, same_size=True)
    assert not noise.recheck_candidate(clean_strict=True, unstable=False, same_size=False)
    assert noise.render_variants(["x1", "y1"], ["z1", "y1"])
    assert not noise.render_variants(["x1", "x2"], ["y1", "y2"])
    assert not noise.render_variants([], ["y1"])  # 有一邊沒重畫成：不算雜訊


def test_a_real_line_says_whether_the_two_walks_left_the_same_dom_and_styles():
    # 第 254 批：AI 波 c 回合 028 那一張 REAL，PM 要自己翻 summary.json 的 fingerprint 才知道兩邊 DOM、樣式一樣
    gate = _load("gate")
    same = {"scenes": "s", "dom": "d", "style": "y", "main": "m"}
    assert gate.fingerprint_note({"A": same, "B": dict(same)}) == " fingerprint same"
    assert gate.fingerprint_note({"A": same, "B": {**same, "dom": "d2"}}) == " fingerprint differs: dom"
    assert gate.fingerprint_note({"A": same, "B": {**same, "style": "y2", "dom": "d2"}}) == " fingerprint differs: dom,style"
    assert gate.fingerprint_note(None) == ""  # 重放的列沒有指紋
    assert gate.fingerprint_note({"A": same, "B": None}) == ""


def test_the_battle_card_mutation_inverts_its_two_pictures_only(tmp_path):
    # 第 254 批：selftest 的 img-battle，決戰卡底圖（web/battle.js BP_BG）反相、同尺寸同格式，c 回合要判像素 REAL
    Image = pytest.importorskip("PIL.Image")
    gate = _load("gate")
    ev = tmp_path / "web" / "img" / "events"
    ev.mkdir(parents=True)
    for name in ("camp.webp", "night.webp", "rain.webp"):
        Image.new("RGB", (4, 3), (10, 200, 30)).save(ev / name, format="WEBP", lossless=True)
    gate.mutate(str(tmp_path), gate.IMG_BATTLE)
    for name, px in (("camp.webp", (245, 55, 225)), ("night.webp", (245, 55, 225)), ("rain.webp", (10, 200, 30))):
        with Image.open(ev / name) as im:
            assert (im.format, im.size) == ("WEBP", (4, 3))
            assert max(abs(x - y) for x, y in zip(im.convert("RGB").getpixel((0, 0)), px)) <= 8  # 存回去是有損的 webp，差幾級
    assert set(gate.IMG_BATTLE_FILES) == {"web/img/events/camp.webp", "web/img/events/night.webp"}
    assert '"/static/img/events/camp.webp"' in (ROOT / "web" / "battle.js").read_text(encoding="utf-8")  # 底圖換了檔名，突變要跟著換


def test_the_battle_card_spot_mutation_inverts_a_middle_band_only(tmp_path):
    # 第 260 批：selftest 的 img-battle-spot，同兩張底圖只把中間一條橫帶（高度一成）反相，c 回合要判像素 REAL、repaint-variants 不准收
    Image = pytest.importorskip("PIL.Image")
    gate = _load("gate")
    ev = tmp_path / "web" / "img" / "events"
    ev.mkdir(parents=True)
    for name in ("camp.webp", "night.webp", "rain.webp"):
        Image.new("RGB", (40, 40), (10, 200, 30)).save(ev / name, format="WEBP", lossless=True)
    gate.mutate(str(tmp_path), gate.IMG_BATTLE_SPOT)
    near = lambda got, want: max(abs(x - y) for x, y in zip(got, want)) <= 8  # 存回去是有損的 webp，差幾級
    for name in ("camp.webp", "night.webp"):
        with Image.open(ev / name) as im:
            assert (im.format, im.size) == ("WEBP", (40, 40))
            px = im.convert("RGB")
            assert near(px.getpixel((20, 20)), (245, 55, 225)) and near(px.getpixel((5, 19)), (245, 55, 225))
            assert near(px.getpixel((20, 5)), (10, 200, 30)) and near(px.getpixel((20, 35)), (10, 200, 30))
    with Image.open(ev / "rain.webp") as im:
        assert near(im.convert("RGB").getpixel((20, 20)), (10, 200, 30))


def test_the_scrollbar_only_at_desktop_widths(noise):
    assert noise.pixel_class(210000, 200, view="1280", sw_a=1265, sw_b=1280) == "gutter"  # cl_c08
    assert noise.pixel_class(210000, 200, view="375-light", sw_a=1265, sw_b=1280) is None
    assert noise.pixel_class(210000, 200, view="1280", sw_a=1265, sw_b=1270) is None


def test_used_values_only_when_the_window_looks_the_same(noise):
    assert noise.style_class({"margin-left", "margin-inline-start", "width", "block-size", "perspective-origin"}, True) == "layout-used"  # .shell
    assert noise.style_class({"margin-left"}, False) is None
    assert noise.style_class({"font-size"}, True) is None  # 字級不是版面算出來的：不准跟 *-size 混
    assert noise.style_class({"margin-left", "color"}, True) is None


def test_grid_tracks_only_count_when_the_scrollbar_is_what_differs(noise):
    # 第 77 批第一次全量的 main:089_bd_drop 寬 641：BODY inline-size 641 對 626，連 grid-template-columns、rows 一起動
    props = {"block-size", "grid-template-columns", "grid-template-rows", "inline-size", "margin-left"}
    assert noise.used_only(props, flip=True) is True
    assert noise.used_only(props, flip=False) is False
    assert noise.used_only(props | {"color"}, flip=True) is False


def test_share_and_chronicle_only_inside_their_rects(noise):
    assert noise.pixel_class(9000, 200, view="375-light", only_share=True) == "share"
    assert noise.pixel_class(9000, 200, view="375-light", only_tale=True) == "tale"
    assert noise.pixel_class(9000, 200, view="375-light") is None


def test_dom_masks(noise):
    hosts = noise.hosts_pattern(HOSTS)
    a = '<a href="http://127.0.0.1:8292/zhuan/AbC?v=1">x</a><div id="toast" class="show">甲</div><button class="linkish huaben-link" disabled>史官還在落筆</button>'
    b = '<a href="http://localhost:8293/zhuan/ZzZ?v=2">x</a><div id="toast">乙</div><button class="linkish huaben-link" data-act="tale" data-id="3">戰記 ›</button>'
    assert noise.mask_dom(a, hosts) == noise.mask_dom(b, hosts)
    assert noise.dom_noise(a, b, hosts) == ["share", "tale"]
    assert noise.mask_dom("<p>甲</p>", hosts) != noise.mask_dom("<p>乙</p>", hosts)
    assert noise.mask_dom('<div class="options fit-tight">', hosts) != noise.mask_dom('<div class="options">', hosts)  # 006_prep_c02：這種靠等版面穩定壓，不遮


def test_only_the_heads_messages_count(noise):
    base = ["001_zh: 404 http://127.0.0.1:8292/favicon.ico"]
    head = ["009_zh: 404 http://localhost:8293/favicon.ico", "010_x: 404 http://localhost:8293/static/new.png"]
    assert noise.head_only(base, head, noise.hosts_pattern(HOSTS)) == [head[1]]
    assert noise.head_only(head, base, noise.hosts_pattern(HOSTS)) == []


def test_expected_rows_only_count_when_they_match(noise):
    expect = [{"scene": "^0\\d\\d_mall", "class": "pixel", "reason": "這一波改了商城"}]
    assert noise.matches_expect(expect, "012_mall", "pixel")["reason"]
    assert noise.matches_expect(expect, "012_mall", "dom") is None
    assert noise.matches_expect(expect, "112_news", "pixel") is None


# ── 兩邊的比對（不開瀏覽器，假的走法紀錄） ──

def _walk(root: Path, *, dom="<body><p>甲</p></body>", props=("color", "margin-left"), vals=("red", "1px"), steps=(), fatal=None, text="沈浪", dots=None, width=None, toast="",
          variants=None) -> Path:
    """dots: 這一鏡有一張 375-light 的截圖，塗黑這麼多個點（None 是沒有圖）。width: 視窗量到的 scrollWidth。
    variants: 同一邊不重新載入再拍的那幾張的雜湊（第 260 批 facts.variants；圖的雜湊寫成 dots<點數>）。"""
    for sub in ("dom", "style", "main", "shots"):
        (root / sub).mkdir(parents=True)
    sid = "001_scene"
    shots, hashes = [], {}
    if dots is not None:
        from PIL import Image

        img = Image.new("RGB", (40, 40), (255, 255, 255))
        for i in range(dots):
            img.putpixel((i % 40, i // 40), (250, 250, 250))
        name = f"{sid}__375-light.png"
        img.save(root / "shots" / name)
        shots, hashes = [name], {name: f"dots{dots}"}
    (root / "dom" / f"{sid}.html").write_text(dom, encoding="utf-8")
    key = "\x01".join(vals)
    doc = {"props": list(props), "els": [["BODY.", key]], "dict": {key: key}}
    with gzip.open(root / "style" / f"{sid}__375-light.json.gz", "wt", encoding="utf-8") as f:
        json.dump(doc, f)
    report = {"label": root.name, "facts": {}, "console": [], "exceptions": [], "http": [], "failed": [], "steps": list(steps), "apiCalls": [], "hashes": hashes, "pyErrors": [],
              "scenes": {sid: {"text": text, "toast": toast, "layout": {"375-light": {"sw": width or 375}}, "shots": shots, "sty": {"375-light": key}, "vol": {}, "unstable": False}}}
    if variants is not None:
        report["scenes"][sid]["variants"] = {name: list(variants) for name in shots}
    if fatal:
        report["fatal"] = fatal
    (root / "report.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    return root


def _classes(out):
    return sorted({row["class"] for row in out["real"]})


def test_two_same_walks_are_green_and_share_a_fingerprint(compare, tmp_path):
    out = compare.compare(_walk(tmp_path / "a"), _walk(tmp_path / "b"), HOSTS)
    assert out["real"] == [] and out["tool"] == [] and out["fingerprint"]["A"] == out["fingerprint"]["B"]


def test_a_changed_dom_a_changed_style_and_changed_clicks_are_real(compare, tmp_path):
    a = _walk(tmp_path / "a")
    assert _classes(compare.compare(a, _walk(tmp_path / "b", dom="<body><p>乙</p></body>"), HOSTS)) == ["dom"]
    assert _classes(compare.compare(a, _walk(tmp_path / "c", vals=("blue", "1px")), HOSTS)) == ["style"]
    assert _classes(compare.compare(a, _walk(tmp_path / "d", steps=["x click y -> missing"]), HOSTS)) == ["steps"]


def _css(walk: Path, rows) -> Path:
    (walk / "cssrules.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return walk


def test_a_new_packages_own_sheet_is_listed_not_red(compare, tmp_path):
    # 第 110 批：--new 的包自己那張表的規則兩邊各自扣掉，差異列成 new_css；別張表照舊 css-rules；沒帶 --new 同一份資料是 real
    base = [["style.css", ".card { padding: 1px; }"], ["identity.css", ".id-a { color: red; }"]]
    a = _css(_walk(tmp_path / "a"), base)
    b = _css(_walk(tmp_path / "b"), [*base, ["identity.css", ".id-b { color: blue; }"]])
    out = compare.compare(a, b, HOSTS, new_sheets={"identity.css"})
    assert out["real"] == [] and out["new_css"] == [{"sheet": "identity.css", "only A": [], "only B": [".id-b { color: blue; }"], "counts": [1, 2]}]
    assert _classes(compare.compare(a, b, HOSTS)) == ["css-rules"] and "new_css" not in compare.compare(a, b, HOSTS)
    c = _css(_walk(tmp_path / "c"), [["style.css", ".card { padding: 2px; }"], base[1]])
    assert _classes(compare.compare(a, c, HOSTS, new_sheets={"identity.css"})) == ["css-rules"], "別張表照舊算"
    old = _css(_walk(tmp_path / "old"), [t for _, t in base])
    assert compare.compare(old, _css(_walk(tmp_path / "old2"), [t for _, t in base]), HOSTS, new_sheets={"identity.css"})["real"] == [], "舊格式（純字串）也讀得懂"


def test_a_used_value_moving_is_noise_and_stays_out_of_the_fingerprint(compare, tmp_path):
    out = compare.compare(_walk(tmp_path / "a", dots=0), _walk(tmp_path / "b", vals=("red", "312.5px"), dots=0), HOSTS)
    assert out["real"] == [] and out["noise"] == {"layout-used": 1}
    assert out["fingerprint"]["A"]["style"] == out["fingerprint"]["B"]["style"]


def test_a_used_value_with_no_picture_behind_it_is_counted_apart(compare, noise, tmp_path):
    # 640、641、900 走的時候不拍照：只有頁面大小佐證，不准混進 layout-used（第 77 批審查）
    out = compare.compare(_walk(tmp_path / "a"), _walk(tmp_path / "b", vals=("red", "312.5px")), HOSTS)
    assert out["real"] == [] and out["noise"] == {"layout-no-pixels": 1}
    assert noise.style_class({"margin-left"}, True, has_pixels=False) == "layout-no-pixels"
    assert noise.style_class({"color"}, True, has_pixels=False) is None
    assert noise.style_class({"margin-left"}, False, has_pixels=False) is None


def test_anti_aliasing_beside_a_used_value_is_still_the_same_picture(compare, tmp_path):
    # 第 77 批第一次全量的 main:124_ex_1_choose：.shell margin 312.5 對 0，同窗一張圖 13 px、1 色階（波末閘門實測）
    out = compare.compare(_walk(tmp_path / "a", dots=0), _walk(tmp_path / "b", vals=("red", "312.5px"), dots=13), HOSTS)
    assert out["real"] == [] and out["noise"] == {"layout-used": 1, "aa": 1}
    # 超過抗鋸齒的量就不是同一張圖：樣式與像素都紅
    out = compare.compare(_walk(tmp_path / "c", dots=0), _walk(tmp_path / "d", vals=("red", "312.5px"), dots=500), HOSTS)
    assert _classes(out) == ["pixel", "style"]


def test_the_replay_puts_a_clean_pixel_row_aside_and_a_dirty_one_stays_real(compare, tmp_path):
    # 第 237 批：只有 recheck（重放）才延後；DOM 與計算樣式全同、只差像素的那一張先不算紅，記下它在 real 裡的位置
    a, b = _walk(tmp_path / "a", dots=0), _walk(tmp_path / "b", dots=500)
    walk = compare.compare(a, b, HOSTS, str(tmp_path / "red"))
    assert _classes(walk) == ["pixel"] and "recheck" not in walk, "走查照舊直接紅"
    assert walk["real"][0]["red"] == ["001_scene__375-light.png", "001_scene__375-light__A.png", "001_scene__375-light__B.png"]
    assert all((tmp_path / "red" / n).exists() for n in walk["real"][0]["red"]) and walk["red_images"] == 1
    out = compare.compare(a, b, HOSTS, str(tmp_path / "red2"), recheck=True)
    assert out["real"] == [] and out["red_images"] == 0 and not (tmp_path / "red2").exists()
    assert [(c["at"], c["scene"], c["file"], c["view"]) for c in out["recheck"]] == [(0, "001_scene", "001_scene__375-light.png", "375-light")]
    # 有樣式差就不重畫：color 變了、used 值動了（margin 312.5px）都照舊紅
    for name, vals in (("c", ("blue", "1px")), ("d", ("red", "312.5px"))):
        out = compare.compare(a, _walk(tmp_path / name, vals=vals, dots=500), HOSTS, recheck=True)
        assert "pixel" in _classes(out) and out["recheck"] == [], name


def test_a_picture_each_side_drew_of_the_other_is_repaint_variants(compare, tmp_path):
    # 第 260 批：c 回合 bt_watch_open/shut 375 淺色，同一邊不重新載入，倒數每秒重寫就換畫法（整頁剛畫完、倒數那一格局部補畫 713 px 1 級）；
    # 兩邊本來那張落在不同畫法就紅（8 趟紅 2）。走查在同一邊多拍兩張（facts.variants），兩邊各自真的畫出過同一張才是 repaint-variants
    a = _walk(tmp_path / "a", dots=0, variants=["dots0", "dots500"])
    b = _walk(tmp_path / "b", dots=500, variants=["dots0", "dots500"])
    out = compare.compare(a, b, HOSTS, str(tmp_path / "red"))
    assert out["real"] == [] and out["noise"] == {"repaint-variants": 1} and out["red_images"] == 0
    assert out["noise_rows"] == [{"file": "001_scene__375-light.png", "class": "repaint-variants", "pixels": 500, "levels": 5, "box": [0, 0, 40, 13], "variants": [2, 2]}]
    assert out["fingerprint"]["A"] == out["fingerprint"]["B"]
    # 量到的樣子：一邊本來那張是整頁剛畫完（dots0），後拍的兩張都是倒數那一格補畫（dots500）；另一邊本來那張就是 dots500
    out = compare.compare(_walk(tmp_path / "c", dots=0, variants=["dots500", "dots500"]), _walk(tmp_path / "d", dots=500, variants=["dots500"]), HOSTS)
    assert out["real"] == [] and out["noise"] == {"repaint-variants": 1}
    # 共同的是兩邊後拍的第三張也算：兩邊各自真的畫出過它
    out = compare.compare(_walk(tmp_path / "e", dots=0, variants=["dots7"]), _walk(tmp_path / "f", dots=500, variants=["dots7"]), HOSTS)
    assert out["real"] == [] and out["noise"] == {"repaint-variants": 1}


@pytest.mark.parametrize("name, a_seen, b_seen", [
    ("交集空：只有一邊畫得出來的變化", ["dots0"], ["dots500"]),
    ("交集空：兩邊後拍的都是自己那一種", ["dots0", "dots0"], ["dots500", "dots500"]),
    ("一邊沒有 variants", None, ["dots0"]),
    ("一邊的 variants 是空的", [], ["dots0"]),
    ("兩邊都沒有 variants（舊報告）", None, None),
])
def test_a_picture_only_one_side_draws_stays_real(compare, tmp_path, name, a_seen, b_seen):
    out = compare.compare(_walk(tmp_path / "a", dots=0, variants=a_seen), _walk(tmp_path / "b", dots=500, variants=b_seen), HOSTS)
    assert _classes(out) == ["pixel"] and "repaint-variants" not in out["noise"], name


@pytest.mark.parametrize("name, kw, want", [
    ("DOM 有差", {"dom": "<body><p>乙</p></body>"}, ["dom", "pixel"]),
    ("計算樣式有差", {"vals": ("blue", "1px")}, ["pixel", "style"]),
    ("used 值動了也算樣式有差", {"vals": ("red", "312.5px")}, ["pixel", "style"]),
])
def test_repaint_variants_never_take_a_row_with_the_dom_or_styles_different(compare, tmp_path, name, kw, want):
    # AJ 波認定第 2 條：DOM 或計算樣式有差的列不收進新的雜訊類，兩邊的畫法有交集也照樣紅
    a = _walk(tmp_path / "a", dots=0, variants=["dots0", "dots500"])
    out = compare.compare(a, _walk(tmp_path / "b", dots=500, variants=["dots0", "dots500"], **kw), HOSTS)
    assert _classes(out) == want and "repaint-variants" not in out["noise"], name


def test_repaint_variants_needs_a_picture_both_sides_drew(noise):
    assert noise.repaint_variants("a", ["b"], "b", ["a"])
    assert noise.repaint_variants("a", ["b", "b"], "b", ["b"])  # 第 260 批量到的：A 後拍的都是 B 那一種
    assert noise.repaint_variants("a", ["c"], "b", ["c"])
    assert not noise.repaint_variants("a", ["a"], "b", ["b"])
    assert not noise.repaint_variants("a", [], "b", [])


def test_a_scrollbar_flip_with_grid_tracks_is_the_gutter(compare, tmp_path):
    grid = ("grid-template-columns", "inline-size")
    a = _walk(tmp_path / "a", props=grid, vals=("600px", "641px"), width=641)
    out = compare.compare(a, _walk(tmp_path / "b", props=grid, vals=("585px", "626px"), width=626), HOSTS)
    assert _classes(out) == ["style"]  # 375 沒有捲軸這回事：照舊紅
    a2, b2 = _walk(tmp_path / "a2", props=grid, vals=("600px", "641px"), width=641), _walk(tmp_path / "b2", props=grid, vals=("585px", "626px"), width=626)
    for walk in (a2, b2):
        (walk / "style" / "001_scene__375-light.json.gz").rename(walk / "style" / "001_scene__641.json.gz")
        report = json.loads((walk / "report.json").read_text(encoding="utf-8"))
        scene = report["scenes"]["001_scene"]
        scene["sty"]["641"] = scene["sty"].pop("375-light")
        scene["layout"]["641"] = scene["layout"].pop("375-light")
        (walk / "report.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    out = compare.compare(a2, b2, HOSTS)
    assert out["real"] == [] and out["noise"] == {"gutter": 1}
    assert out["fingerprint"]["A"]["style"] == out["fingerprint"]["B"]["style"]  # 雜訊不進指紋：波末第二趟 main 的樣式指紋就是差在這裡


def _walk_1280(root: Path, *, sw=1280, sw_end=None, width="1280px", dots_first=0, dots_s1=0, dom="<body><p>甲</p></body>", prop="width") -> Path:
    """1280 一個視窗：第一張、捲動後一張、樣式（捲完才傾印）。sw 是第一張之前量的，sw_end 是視窗拍完量的（None 是沒動、不寫 layoutEnd）。"""
    from PIL import Image

    for sub in ("dom", "style", "main", "shots"):
        (root / sub).mkdir(parents=True)
    sid, shots, hashes = "001_scene", [], {}
    for name, dots in ((f"{sid}__1280.png", dots_first), (f"{sid}__1280__s1.png", dots_s1)):
        img = Image.new("RGB", (40, 40), (255, 255, 255))
        for i in range(dots):
            img.putpixel((i % 40, i // 40), (200, 200, 200))
        img.save(root / "shots" / name)
        shots.append(name)
        hashes[name] = f"dots{dots}"
    (root / "dom" / f"{sid}.html").write_text(dom, encoding="utf-8")
    key = width
    with gzip.open(root / "style" / f"{sid}__1280.json.gz", "wt", encoding="utf-8") as f:
        json.dump({"props": [prop], "els": [["BODY.", key]], "dict": {key: key}}, f)
    scene = {"text": "沈浪", "toast": "", "layout": {"1280": {"sw": sw, "cw": sw}}, "shots": shots, "sty": {"1280": key}, "vol": {}, "unstable": False}
    if sw_end is not None:
        scene["layoutEnd"], scene["moved"] = {"1280": {"sw": sw_end, "cw": sw_end}}, ["1280"]
    report = {"label": root.name, "facts": {}, "console": [], "exceptions": [], "http": [], "failed": [], "steps": [], "apiCalls": [], "hashes": hashes, "pyErrors": [],
              "scenes": {sid: scene}}
    (root / "report.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    return root


def test_the_gutter_coming_back_after_the_first_picture_is_judged_at_the_end_of_the_window(compare, tmp_path):
    # 第 258 批：AJ 波 main 092_bd_given 1280，第一張之前兩邊 sw 都 1280、第一張一樣；捲動時一邊的溝回來，__s1 整塊移半條捲軸、BODY 1280 對 1265
    a = _walk_1280(tmp_path / "a")
    old = _walk_1280(tmp_path / "old", width="1265px", dots_s1=500)
    assert _classes(compare.compare(a, old, HOSTS)) == ["pixel", "style"], "只量第一張之前：落成真差異（舊工具就是這樣紅的）"
    b = _walk_1280(tmp_path / "b", sw_end=1265, width="1265px", dots_s1=500)
    out = compare.compare(a, b, HOSTS)
    assert out["real"] == [] and out["noise"] == {"gutter": 2}, out
    assert out["info"]["gutter moved"] == ["B 001_scene 1280"]
    # 第一張照第一張之前的 sw：那一刻兩邊一樣，第一張有差照舊紅
    c = _walk_1280(tmp_path / "c", sw_end=1265, width="1265px", dots_first=500, dots_s1=500)
    assert _classes(compare.compare(a, c, HOSTS)) == ["pixel"]


def test_the_same_scrollbar_and_a_15px_move_stays_real(compare, tmp_path):
    # 第 258 批不准的：兩邊溝一樣（拍完都 1265）、畫面真的移了 15px（.shell 的 margin 改了）——樣式、像素照樣紅
    a = _walk_1280(tmp_path / "a", sw=1280, sw_end=1265, prop="margin-left", width="0px")
    b = _walk_1280(tmp_path / "b", sw=1280, sw_end=1265, prop="margin-left", width="15px", dots_s1=500)
    assert _classes(compare.compare(a, b, HOSTS)) == ["pixel", "style"]
    a2, b2 = _walk_1280(tmp_path / "a2", sw=1265, prop="margin-left", width="0px"), _walk_1280(tmp_path / "b2", sw=1265, prop="margin-left", width="15px", dots_s1=500)
    assert _classes(compare.compare(a2, b2, HOSTS)) == ["pixel", "style"], "沒有 layoutEnd 的也一樣"
    # 拍完的溝差 15，但 DOM 不一樣：不歸 gutter
    d = _walk_1280(tmp_path / "d", sw_end=1265, width="1265px", dots_s1=500, dom="<body><p>乙</p></body>")
    assert _classes(compare.compare(_walk_1280(tmp_path / "e"), d, HOSTS)) == ["dom", "pixel", "style"]
    # 拍完的溝差 15，但樣式有不是 used 值的差：不歸 gutter
    f = _walk_1280(tmp_path / "f", sw_end=1265, prop="color", width="blue", dots_s1=500)
    assert _classes(compare.compare(_walk_1280(tmp_path / "g", prop="color", width="red"), f, HOSTS)) == ["pixel", "style"]


def test_the_toasts_words_count_when_both_sides_still_show_them(compare, tmp_path):
    a = _walk(tmp_path / "a", toast="已經存好了。")
    assert compare.compare(a, _walk(tmp_path / "b", toast="已經存好了。"), HOSTS)["real"] == []
    assert _classes(compare.compare(a, _walk(tmp_path / "c", toast="沒有存到。"), HOSTS)) == ["toast"]
    out = compare.compare(a, _walk(tmp_path / "d"), HOSTS)  # 3.2 秒自己收掉：只有一邊還在，不比
    assert out["real"] == [] and out["info"]["toast on one side"] == ["001_scene"]
    share = compare.compare(_walk(tmp_path / "e", toast="已複製 http://127.0.0.1:8292/zhuan/AbC"), _walk(tmp_path / "f", toast="已複製 http://localhost:8293/zhuan/ZzZ"), HOSTS)
    assert share["real"] == []  # 分享碼與主機照舊遮掉


def test_a_dead_driver_is_the_tool_not_the_pages(compare, tmp_path):
    out = compare.compare(_walk(tmp_path / "a"), _walk(tmp_path / "b", fatal="no browser"), HOSTS)
    assert out["tool"] and "no browser" in out["tool"][0]


def test_the_words_never_show_on_the_heads_side(compare, tmp_path):
    out = compare.compare(_walk(tmp_path / "a"), _walk(tmp_path / "b", text="他是假人"), HOSTS)
    assert "words" in _classes(out)


# ── 語料重播 ──

def test_the_corpus_plays_each_different_snapshot_once(tmp_path):
    pytest.importorskip("PIL")
    sys.path.insert(0, str(TOOL))
    replay = _load("replay")
    (tmp_path / "001_a.html").write_text('<body><img src="http://127.0.0.1:8292/static/x.png?v=1"></body>', encoding="utf-8")
    (tmp_path / "002_b.html").write_text('<body><img src="http://localhost:8293/static/x.png?v=2"></body>', encoding="utf-8")  # 同一頁：host、?v= 遮掉之後一樣
    (tmp_path / "003_c.html").write_text("<body><p>別的</p></body>", encoding="utf-8")
    (tmp_path / "004_raw.html").write_text("<html><head></head><body>公開分享頁</body></html>", encoding="utf-8")  # 自己帶樣式的整頁，不是這一份 CSS 的事
    pages = replay.load_corpus(str(tmp_path))
    assert sorted(pages) == ["001_a", "003_c"]
    assert "127.0.0.1" not in pages["001_a"][1]


def test_the_candidates_head_comes_without_its_scripts(tmp_path):
    pytest.importorskip("PIL")
    sys.path.insert(0, str(TOOL))
    replay = _load("replay")
    (tmp_path / "index.html").write_text('<html><head><link rel="stylesheet" href="/static/a.css"><script src="/static/app.js"></script></head><body></body></html>', encoding="utf-8")
    head = replay.candidate_head(str(tmp_path))
    assert "a.css" in head and "script" not in head


def test_the_re_renders_settle_a_put_aside_picture(tmp_path):
    # 第 237 批：兩邊重畫出過同一張 → render-variants 雜訊；從頭到尾不相交 → 照原本的位置插回 real，紅圖連 A、B 原圖
    pytest.importorskip("PIL")
    sys.path.insert(0, str(TOOL))
    replay = _load("replay")
    a, b = _walk(tmp_path / "a", dots=0), _walk(tmp_path / "b", dots=500)
    f = "001_scene__375-light.png"
    detail = {"file": f, "pixels": 500, "levels": 5, "box": [0, 0, 40, 13], "clean": True, "unstable": False}

    def res():
        return {"real": [{"scene": "000_x", "class": "dom", "detail": {}}, {"scene": "009_z", "class": "style", "detail": {}}], "noise": {"aa": 1}, "noise_rows": [], "red_images": 0,
                "recheck": [{"at": 1, "scene": "001_scene", "file": f, "view": "375-light", "detail": detail}]}

    out = replay.settle(res(), [str(a), str(b)], str(tmp_path / "red"), 40, {f: (["p", "q"], ["r", "q"])})
    assert [r["class"] for r in out["real"]] == ["dom", "style"] and "recheck" not in out
    assert out["noise"] == {"aa": 1, "render-variants": 1} and out["noise_rows"][0]["class"] == "render-variants" and out["noise_rows"][0]["renders"] == [2, 2]
    assert out["red_images"] == 0 and not (tmp_path / "red").exists()
    out = replay.settle(res(), [str(a), str(b)], str(tmp_path / "red"), 40, {f: (["p", "p"], ["r", "s"])})
    assert [r["class"] for r in out["real"]] == ["dom", "pixel", "style"] and out["real"][1]["detail"]["renders"] == [1, 2]
    assert out["red_images"] == 1 and out["real"][1]["red"][1:] == ["001_scene__375-light__A.png", "001_scene__375-light__B.png"]
    from PIL import Image

    with Image.open(tmp_path / "red" / "001_scene__375-light__B.png") as im:
        assert im.size == (40, 40)  # 原尺寸
    out = replay.settle(res(), [str(a), str(b)], None, 40, {})  # 重畫沒畫成：保守，照舊紅
    assert [r["class"] for r in out["real"]] == ["dom", "pixel", "style"] and "red" not in out["real"][1]


# ── 工具本身 ──

def _gate(tmp_path, *extra):
    return subprocess.run([sys.executable, str(TOOL / "gate.py"), "--base", "HEAD", "--head", "HEAD", "--out", str(tmp_path / "out"), *extra], capture_output=True, text=True, encoding="utf-8", errors="replace")


def test_no_browser_is_exit_two(tmp_path):
    r = _gate(tmp_path, "--chrome", str(tmp_path / "no-such-chrome.exe"))
    assert r.returncode == 2
    summary = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))
    assert summary["exit"] == 2 and not summary["green"] and "no browser" in summary["tool"][0]


def test_the_replay_is_for_stylesheets_and_the_page_that_lists_them(tmp_path):
    gate = _load("gate")
    a, b = tmp_path / "a", tmp_path / "b"
    for web in (a, b):
        web.mkdir()
        (web / "index.html").write_text("<head></head>", encoding="utf-8")
        (web / "style.css").write_text(".a{}", encoding="utf-8")
        (web / "app.js").write_text("1", encoding="utf-8")
    assert gate.stylesheet_changes(str(a), str(b)) == []
    (b / "app.js").write_text("2", encoding="utf-8")
    assert gate.stylesheet_changes(str(a), str(b)) == []  # 程式改了 DOM 會走到比對，不靠重播
    (b / "style.css").write_text(".a{color:red}", encoding="utf-8")
    (b / "new.css").write_text(".b{}", encoding="utf-8")
    assert gate.stylesheet_changes(str(a), str(b)) == ["new.css", "style.css"]
    (b / "index.html").write_text("<head><link></head>", encoding="utf-8")
    assert "index.html" in gate.stylesheet_changes(str(a), str(b))


def test_a_walk_that_never_ends_is_the_tool_not_a_hang():
    gate = _load("gate")
    slow = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        with pytest.raises(gate.ToolBroke, match="round main still running"):
            gate.wait_all([slow], 0.1, "round main")
    finally:
        slow.kill()
        slow.wait()
    done = subprocess.Popen([sys.executable, "-c", "pass"])
    gate.wait_all([done], 20, "round main")


@pytest.mark.parametrize("script", ["driver.mjs", "replay.mjs"])
def test_the_browser_cannot_hold_the_walk_forever(script):
    text = (TOOL / script).read_text(encoding="utf-8")
    assert "ws.onclose" in text and "ANSWER_SECONDS" in text and "clearTimeout" in text


def test_a_phone_viewport_widened_by_an_overflow_has_landed():
    # 第 77 批第一次全量的 v:009～011：移動卡展開時 375 量到 383，版面一動不動卻被標 unstable，連帶 .shell margin 不准歸雜訊
    node = shutil.which("node")
    if not node:
        pytest.skip("no node")
    src = (TOOL / "snippets.mjs").as_uri()
    cases = [("383|2106|383|0,0,375,2106|1", 375, True), ("375|2106|375|x|1", 375, True), ("1265|800|1265|x|1", 375, False), ("640|800|640|x|1", 375, False),
             ("383|2106|390|x|1", 375, False), ("641|800|641|x|1", 640, False), ("1280|800|1280|x|1", 1280, True)]
    code = f"const {{ landed }} = await import({json.dumps(src)}); console.log(JSON.stringify({json.dumps([c[:2] for c in cases])}.map(([s, w]) => landed(s, w))));"
    out = subprocess.run([node, "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True)
    assert json.loads(out.stdout) == [c[2] for c in cases]


def test_a_window_set_twice_in_a_row_is_flipped_first():
    # 第 254 批：light 景的第一張（375 淺色 dpr 1）跟前一景收尾設的視窗一樣，不會整頁重畫；決戰卡倒數那一塊每秒重寫，A 對 A 隨機差 1 級 713 px
    node = shutil.which("node")
    if not node:
        pytest.skip("no node")
    src = (TOOL / "snippets.mjs").as_uri()
    code = (f"const {{ sameWindow, SHOT_VIEWS: V }} = await import({json.dumps(src)});"
            "console.log(JSON.stringify([sameWindow(null, V[0], 1), sameWindow([V[0], 1], V[0], 1), sameWindow([V[0], 2], V[0], 1),"
            "sameWindow([V[1], 1], V[0], 1), sameWindow([[...V[0]], 1], V[0], 1), sameWindow([V[2], 1], V[2], 1)]));")
    out = subprocess.run([node, "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True)
    assert json.loads(out.stdout) == [False, True, False, False, True, True]
    # driver.mjs 跑不起來單測（要瀏覽器）：守先後，不守那一行的字（第 258 批）。一個視窗裡先問 sameWindow、換成另一個 dpr 等它畫過，才設回這個視窗
    text = (TOOL / "driver.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    body = text[text.index("async function shootWindow("):]
    body = body[:body.index("\n}\n")]
    ask, back = body.index("sameWindow(lastView, v, d)"), body.index("await setView(v, d);")
    flip_line = body[ask:body.index("\n", ask)]
    assert ask < back and "setView(v, d === 1 ? 2 : 1)" in flip_line and "FLIPPED(d === 1 ? 2 : 1)" in flip_line and "< 0) log(" in flip_line
    setview = text[text.index("async function setView("):]
    assert "lastView = [v, dpr];" in setview[:setview.index("\n}\n")]
    # 視窗拍完再量一次：shoot 先叫 shootWindow、再量 LAYOUT、動了才重拍（最多 RESHOOTS 次）
    shoot = text[text.index("async function shoot(name"):]
    shoot = shoot[:shoot.index("\n}\n")]
    assert shoot.index("await shootWindow(") < shoot.index("await ev(LAYOUT)") < shoot.index("take === RESHOOTS") and "const RESHOOTS = 2;" in text
    # FLIPPED 照行為驗：假的時鐘與畫格，dpr 換成了回畫過的毫秒數，一秒內沒換成回 -1（以前逾時也等兩格、回正數，log 幾乎不印）
    code = (f"const {{ FLIPPED }} = await import({json.dumps(src)}); let t = 0;"
            "Object.defineProperty(globalThis, 'performance', { value: { now: () => (t += 50) }, configurable: true, writable: true });"
            "globalThis.setTimeout = () => 0; globalThis.requestAnimationFrame = (cb) => setImmediate(cb);"
            "const run = async (now, want) => { globalThis.devicePixelRatio = now; t = 0; return await (0, eval)(FLIPPED(want)); };"
            "console.log(JSON.stringify([await run(2, 2), await run(1, 2), await run(2, 1)]));")
    got = json.loads(subprocess.run([node, "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert got[0] > 0 and got[1] == -1 and got[2] == -1, got
    flipped = subprocess.run([node, "--input-type=module", "-e", f"const {{ FLIPPED }} = await import({json.dumps(src)}); console.log(FLIPPED(2));"],
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert "setTimeout(() => r(-1), 1500)" in flipped  # 換成了但畫格一直不來：最多 1.5 秒


def test_the_walk_shoots_a_light_scenes_phone_window_again_for_hashes_only():
    # 第 260 批：shootVariants 只在 light 景的 375-light、那個視窗拍完（含捲軸重拍那一圈）之後；只記雜湊，不寫檔、不動 shots、hashes、unstable
    text = (TOOL / "driver.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    shoot = text[text.index("async function shoot(name"):]
    shoot = shoot[:shoot.index("\n}\n")]
    call = shoot.index("await shootVariants(id, v, d, facts)")
    assert shoot.index("take === RESHOOTS") < call and 'if (light && v[0] === "375-light") await shootVariants' in shoot
    body = text[text.index("async function shootVariants("):]
    body = body[:body.index("\n}\n")]
    for banned in ("writeFileSync", "hashes[", "facts.shots.push", "facts.unstable", "facts.vol", "grab("):
        assert banned not in body, banned
    assert body.index("FLIPPED(") < body.index("sleep(1100)") and "facts.variants[f].push(await grabHash())" in body


def test_a_dialog_is_answered_and_shows_as_a_console_line():
    text = (TOOL / "driver.mjs").read_text(encoding="utf-8")
    assert "Page.javascriptDialogOpening" in text and "Page.handleJavaScriptDialog" in text and "report.console.push(`${sceneNow}: dialog" in text


def test_the_real_servers_port_is_refused(tmp_path):
    pytest.importorskip("PIL")
    fake = tmp_path / "fake.exe"
    fake.write_text("", encoding="utf-8")
    r = _gate(tmp_path, "--chrome", str(fake), "--node", str(fake), "--ports", "7861,8299", "--cdp-ports", "9499,9498")
    assert r.returncode == 2
    assert "7861" in json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))["tool"][0]


def test_the_dead_model_goes_into_the_copy(tmp_path):
    unpack = _load("unpack")
    assert json.loads(unpack.dead_model('{"a": 1}'))["ollama_url"] == unpack.DEAD_MODEL
    assert json.loads(unpack.dead_model('{"ollama_url": "http://x:11434", "a": 1}'))["ollama_url"] == unpack.DEAD_MODEL


def _names_in(path: Path) -> set[str]:
    names = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {(a.asname or a.name).split(".")[0] for a in node.names}
    return names


def test_what_the_wrapper_patches_is_still_in_server_py():
    """搬東西的批早一點知道：serve.py 起不來要等到閘門才看得到（缺了結束碼 3、閘門轉成 2）。"""
    tree = ast.parse((TOOL / "serve.py").read_text(encoding="utf-8"))
    wanted = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PATCH_NAMES")
    assert set(wanted) - _names_in(ROOT / "server.py") == set()


def test_both_copies_get_the_same_push_key_before_a_server_starts(tmp_path):
    # 第 110 批：--jobs 4 時同一份複本的四個伺服器同時產生金鑰、一個讀到半份 PEM（MalformedFraming）；兩份複本先放同一把
    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives import serialization

    gate = _load("gate")
    pems = []
    for name in ("a", "b"):
        gate.seed_local(str(tmp_path / name))
        pems.append((tmp_path / name / ".local" / "webpush_vapid.pem").read_bytes())
    assert pems[0] == pems[1]
    serialization.load_pem_private_key(pems[0], password=None)
    assert re.search(r'^VAPID_FILE = ROOT / "\.local" / "webpush_vapid\.pem"', (ROOT / "server.py").read_text(encoding="utf-8"), re.M), "server.py 讀金鑰的路徑換了，seed_local 要跟著換"


def test_what_the_outbox_wraps_is_still_in_the_identity_package(tmp_path):
    # 第 110 批：--outbox 包 FAKES 的 sms.send、mail.send；搬走或改名，閘門帶 --outbox 時才會 exit 3，這裡早一點紅
    tree = ast.parse((TOOL / "serve.py").read_text(encoding="utf-8"))
    names = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "OUTBOX_SENDERS")
    from tianxia.core import identity_base
    from tianxia.features.identity import senders

    assert names and all(callable(getattr(getattr(senders.FAKES, k), "send", None)) for k in names)
    gate = _load("gate")
    gate.seed_local(str(tmp_path), outbox=True)
    assert identity_base.read_key(tmp_path / ".local" / "identity.json"), "測試金鑰要讀得到（至少 16 字）"
    gate.seed_local(str(tmp_path / "plain"))
    assert not (tmp_path / "plain" / ".local" / "identity.json").exists()


def test_the_model_queue_is_off_in_the_wrapper():
    # 佇列一格、別的寫手佔著就跳過，那一篇放回單子等 30 秒，而時鐘是凍的：第 77 批第一次全量 extra:069～074 一邊多一筆天下形勢
    text = (TOOL / "serve.py").read_text(encoding="utf-8")
    assert "server.make_queue = lambda config: None" in text
    assert "server.make_queue" not in text.split("import server", 1)[0]


def test_every_named_thread_is_a_writer_or_a_loop():
    # 名單用完全相等比，zhuan-<季> 永遠對不上、tavern-chatter 沒列：列傳寫好的畫面走不到（第 77 批審查）。新開的背景執行緒也要在這裡表態
    loops = {"world-scheduler", "push-watch", "narration", "notice-watch", "tales", "support-purge",
             "lunjian-judge"}  # support-purge：只刪結案一年的客服單，不寫畫面；lunjian-judge：判讀寫進還沒開打的那一對，畫面要等下一個同步開打才變
    tree = ast.parse((TOOL / "serve.py").read_text(encoding="utf-8"))
    values = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("WRITERS", "WRITER_PREFIXES")}
    found = set()
    for path in [ROOT / "server.py", *(ROOT / "tianxia").rglob("*.py")]:
        if "tests" in path.parts:
            continue
        found |= set(re.findall(r"Thread\((?:[^()]|\([^()]*\))*?name=f?\"([^\"{]+)", path.read_text(encoding="utf-8"), re.S))
    assert "zhuan-" in found and "tavern-chatter" in found  # 這支掃描自己有效
    missing = {n for n in found - loops if n not in values["WRITERS"] and not n.startswith(values["WRITER_PREFIXES"])}
    assert not missing


def test_every_round_has_its_flows_file_and_must_reach_names_known_rounds():
    gate = _load("gate")
    for name in gate.ROUNDS:
        assert (TOOL / "flows" / f"{name}.mjs").exists(), name
    rows = (TOOL / "must_reach.txt").read_text(encoding="utf-8").splitlines()
    rounds = {line.split(":", 1)[0] for line in rows if line and not line.startswith("#")}
    assert rounds <= set(gate.ROUNDS) and rounds


def test_a_stroke_closes_the_patch_sheet_first():
    """第 112 批：進遊戲後跳的改版資訊（web/news.js .patch-pop）、簽到小窗（web/checkin.js .ck-pop）蓋在畫布上，滑鼠那一筆畫不到
    （sense_pad_clear、sense_sent 走不到）：每個畫一筆的 flow（c.drawOn），第一筆之前同一個 flow 裡要先點掉跳出來的那幾張（.sheet-bg）。"""
    for path in sorted((TOOL / "flows").glob("*.mjs")):
        text = path.read_text(encoding="utf-8")
        for flow in re.split(r'\n    \["', text):
            if "drawOn(" in flow:
                assert ".sheet-bg[data-act]" in flow[:flow.index("drawOn(")], f"{path.name} 有一個 flow 畫一筆之前沒關跳出來的小窗"


def test_main_closes_the_patch_sheet_after_one_picture_and_waits_for_the_ink_picture():
    """第 113 批：driver 的 load() 不關改版資訊（.patch-pop），它蓋在 main 回合前 128 景的下半頁、也讓人物層底下的 body.layer-open
    一直開著（call_close、call_act 量到捲軸 1280 對 1265）。main 第一次進遊戲（prep）先拍 patch_pop、再按「知道了」關掉；
    zh_write 的水墨是 loading="lazy" 的圖，拍之前等它載完、decode 完（base＝head 偶爾像素 REAL）。"""
    text = (TOOL / "flows" / "main.mjs").read_text(encoding="utf-8")
    prep = next(f for f in re.split(r'\n  \["', text) if f.startswith('prep"'))
    assert prep.index('shoot("patch_pop"') < prep.index('[data-act="patch-close"]') < prep.index('shoot("prep_growth"')
    assert '"call_close"' in text and '"call_act"' in text
    seasonend = next(f for f in re.split(r'\n    \["', text) if f.startswith('seasonend"'))
    assert seasonend.index(".decode()") < seasonend.index('shoot("zh_write"')
    rows = set((TOOL / "must_reach.txt").read_text(encoding="utf-8").splitlines())
    assert {"main:patch_pop", "main:call_close", "main:call_act", "main:zh_write"} <= rows


def test_main_loads_the_page_again_before_the_invite_picture():
    """第 260 批：江湖新事邀請卡（第 233 批）排在第 113 批那次重載前面，nx_invite 兩邊偶爾一邊 LCD、一邊灰階反鋸齒（載入時就定了，
    重畫不換）。asPlayer("p3") 之後、查 .sheet.nx-invite 之前多載入一次；守先後，不守那一行的字。"""
    text = (TOOL / "flows" / "main.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    prep = next(f for f in re.split(r'\n  \["', text) if f.startswith('prep"'))
    player, invite = prep.index('asPlayer("p3")'), prep.index('.sheet.nx-invite")')
    assert 'await c.load("/");' in prep[player:invite]
    assert invite < prep.index('shoot("nx_invite"')


def test_main_walks_support_between_notify_and_mall_and_puts_the_staff_list_back_in_finally():
    """第 236 批：客服在 week7、season21 打開了。main 回合在 notify 與 mall 之間走一趟客服：玩家寫一張文字單，不是管理者的走查帳號
    只在這個伺服器行程的記憶體裡放進客服名單（Config.support.staff，不寫檔、不設環境變數），重新用密碼登入（staff_session_ok）到 /admin
    回覆，同一個 flow 裡把名單還原；玩家讀過回覆，紅點滅掉，後面的景不多一個紅點。景名手加進 must_reach（不用 --write-must-reach）。
    第 238 批：放名單與還原之間包成 try/finally（click、ev 丟例外時名單照樣還原）。"""
    text = (TOOL / "flows" / "main.mjs").read_text(encoding="utf-8")
    assert text.index('\n    ["notify"') < text.index('\n    ["support"') < text.index('\n    ["mall"')
    sup = next(f for f in re.split(r'\n    \["', text) if f.startswith('support"'))
    put = sup.index("content.config.support.staff = [*content.config.support.staff, 'qaplayer4']")
    back = sup.index("content.config.support.staff = [s for s in content.config.support.staff if s != 'qaplayer4']")
    opened = sup.index("try {", put)
    closed = sup.index("} finally {", put)
    assert put < opened < sup.index('relogin("p4")') < sup.index('load("/admin")') < sup.index('"sup_desk_answered"') < closed < back
    assert "await" not in sup[put:opened]  # nothing else runs between putting the name on and the try
    assert back < sup.index('"sup_mine_answered"')
    # 第 238 批：寫單附截圖（頁面裡造固定的 PNG，挑圖那一下 createObjectURL 換成 data: 網址、finally 換回），再讓走查的管理者
    # 只在記憶體裡上名單、從 /admin 頂列「客服單 ›」進客服頁看到縮圖、點「‹ 管理者工具」回來，名單在 finally 還原
    pick = sup.index('"sup_pick"')
    swap = sup.index("URL.createObjectURL = () =>")
    assert sup.index('"sup_ticket_read"') < swap < sup.index("finally { URL.createObjectURL = was; }") < pick
    put_admin = sup.index("content.config.support.staff = [*content.config.support.staff, 'qaadmin']")
    back_admin = sup.index("content.config.support.staff = [s for s in content.config.support.staff if s != 'qaadmin']")
    opened_admin = sup.index("try {", put_admin)
    closed_admin = sup.index("} finally {", put_admin)
    assert pick < sup.index('"sup_sent_shot"') < put_admin
    assert "await" not in sup[put_admin:opened_admin]
    assert put_admin < opened_admin < sup.index('relogin("admin")') < sup.index('"sup_admin"') < sup.index('"sup_admin_desk"') \
        < sup.index('"sup_admin_desk_shot"') < sup.index('"sup_admin_back"') < closed_admin < back_admin
    assert "support-desk-enter" in sup and "support-desk-leave" in sup
    driver = (TOOL / "driver.mjs").read_text(encoding="utf-8")
    assert "async function relogin(who)" in driver and "relogin," in driver
    lines = (TOOL / "must_reach.txt").read_text(encoding="utf-8").splitlines()
    names = ["sup_mine", "sup_new", "sup_sent", "sup_desk", "sup_desk_pick", "sup_desk_answered", "sup_dot", "sup_dot_sheet", "sup_mine_answered", "sup_ticket_read",
             "sup_pick", "sup_sent_shot", "sup_admin", "sup_admin_desk", "sup_admin_desk_shot", "sup_admin_back"]
    assert {f"main:{n}" for n in names} <= set(lines)
    at = [lines.index(f"main:{n}") for n in names]
    assert at == sorted(at) and lines.index("main:sup_admin_back") < lines.index("main:mall")
    shots = [sup.index(f'"{n}"') for n in names]
    assert shots == sorted(shots)


# ── 第 107 批：回合對照表（coverage.json）與 --changed-files ──


def test_the_coverage_table_checks_out():
    coverage = _load("coverage")
    assert coverage.check() == [], "scripts/webqa/coverage.json 對不上：照 coverage.py 的說明重跑一次（不帶 --quick）再 build"


def test_a_missing_file_in_the_table_is_caught(tmp_path):
    coverage = _load("coverage")
    table = json.loads((TOOL / "coverage.json").read_text(encoding="utf-8"))
    table[next(iter(table))].append("web/no_such_file.js")
    bad = tmp_path / "coverage.json"
    bad.write_text(json.dumps(table), encoding="utf-8")
    assert any("no_such_file" in p for p in coverage.check(str(bad)))


def test_a_script_no_round_reaches_has_to_say_why(tmp_path):
    # 第 110 批：web/*.js 不在表上、不是殼、NOT_ON_TABLE 也沒寫理由，check 要紅；寫在 NOT_ON_TABLE 卻有回合走到也紅
    coverage, gate = _load("coverage"), _load("gate")
    table = json.loads((TOOL / "coverage.json").read_text(encoding="utf-8"))
    thin = {r: [f for f in files if f != "web/seal.js"] for r, files in table.items()}
    bad = tmp_path / "coverage.json"
    bad.write_text(json.dumps(thin), encoding="utf-8")
    assert any(p.startswith("web/seal.js is reached by no round") for p in coverage.check(str(bad)))
    stale = {r: [*files, "web/sw.js"] for r, files in table.items()}
    bad.write_text(json.dumps(stale), encoding="utf-8")
    assert any("web/sw.js is in gate.NOT_ON_TABLE" in p for p in coverage.check(str(bad)))
    assert "web/sw.js" in gate.NOT_ON_TABLE


def test_every_package_script_picks_some_round():
    """包的網頁檔改到，挑到的回合非空（對照表沒有它就全走，也算），或 NOT_ON_TABLE 寫了為什麼沒有回合走到（第 110 批）；殼的檔一律全走。"""
    gate = _load("gate")
    table = gate.load_coverage()
    packages = {p.name for p in (ROOT / "tianxia" / "features").iterdir() if p.is_dir()}
    for js in sorted((ROOT / "web").glob("*.js")):
        if js.stem in packages:
            rounds, why = gate.rounds_for([f"web/{js.name}"], table)
            assert rounds or f"web/{js.name}" in gate.NOT_ON_TABLE, (js.name, why)
    for shell in sorted(gate.SHELL_FILES):
        assert gate.rounds_for([shell], table)[0] == list(gate.ROUNDS), shell
    assert gate.rounds_for(["scripts/webqa/driver.mjs"], table)[0] == list(gate.ROUNDS)


def test_changed_files_follow_the_table():
    gate = _load("gate")
    table = {"main": ["web/app.js", "web/seal.js"], "x": ["web/yyy.js"]}
    rounds = ("main", "x")
    assert gate.rounds_for(["web/app.js"], table, rounds)[0] == ["main", "x"], "殼的檔不看對照表，全走"
    assert gate.rounds_for(["web/seal.js"], table, rounds)[0] == ["main"]
    assert gate.rounds_for(["web/seal.css"], table, rounds)[0] == ["main"], "包的 css 照同名 js 的回合"
    assert gate.rounds_for(["web/seal.js", "web/yyy.js"], table, rounds)[0] == ["main", "x"]
    assert gate.rounds_for(["web/zzz.js"], table, rounds)[0] == ["main", "x"], "對不到任何回合就全走"
    assert gate.rounds_for(["web/seal.js"], {}, rounds)[0] == ["main", "x"], "沒有對照表就全走"
    # 第 110 批：空清單不走；包的檔不在表上、NOT_ON_TABLE 有理由就不走並寫原因；沒理由照舊全走（保守）
    assert gate.rounds_for([], table, rounds)[0] == [] and gate.rounds_for([" "], table, rounds)[0] == []
    got, why, not_walked = gate.rounds_detail(["web/identity.js"], table, rounds, {"web/identity.js": "off"})
    assert got == [] and not_walked and "web/identity.js" in not_walked[0] and "off" in not_walked[0], why
    assert gate.rounds_for(["web/identity.css"], table, rounds, {"web/identity.js": "off"})[0] == [], "包的 css 照同名 js"
    assert gate.rounds_for(["web/identity.js"], table, rounds, {})[0] == ["main", "x"], "沒寫理由就全走"
    assert gate.rounds_for(["web/identity.js", "web/seal.js"], table, rounds, {"web/identity.js": "off"})[0] == ["main"]
    assert gate.rounds_for(["web/shop.css"], table, rounds)[0] == ["main", "x"], "沒有同名的包就是殼"


def test_dry_run_prints_the_pick_and_walks_nothing():
    def dry(files):
        r = subprocess.run([sys.executable, str(TOOL / "gate.py"), "--dry-run", f"--changed-files={files}"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert r.returncode == 0, r.stderr
        return r.stdout
    assert "rounds: (none)" in dry("")
    out = dry("web/explore.js")  # 包的檔、沒有回合走到、NOT_ON_TABLE 寫了為什麼（identity.js 關著也有函式在登入頁跑，在表上：第 110 批量到）
    assert "rounds: (none)" in out and "not walked: web/explore.js" in out
    gate = _load("gate")
    assert f"rounds: {','.join(gate.ROUNDS)}" in dry("web/app.js")


def test_nothing_to_walk_is_green_before_anything_is_looked_for(tmp_path):
    r = _gate(tmp_path, "--changed-files=", "--chrome", str(tmp_path / "no-such-chrome.exe"))
    assert r.returncode == 0, r.stdout
    summary = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))
    assert summary["green"] and summary["rounds"] == [] and not summary["tool"]
    assert "NOTHING TO WALK" in (tmp_path / "out" / "report.txt").read_text(encoding="utf-8").splitlines()[0]


# ── 第 256 批：yw 回合（異聞）──

def _yw_copy(root: Path, *, writer=True, route=True, tuning=True) -> str:
    pkg = root / "tianxia" / "features" / "yiwen"
    pkg.mkdir(parents=True)
    (pkg / "writer.py").write_text("def write_scene(client_for, request, tuning, left, content):\n    pass\n" if writer else "def write_one():\n    pass\n", encoding="utf-8")
    (pkg / "routes.py").write_text('OPS = {"yiwen_step": None}\n' if route else "OPS = {}\n", encoding="utf-8")
    if tuning:
        (root / "tianxia" / "core" / "tuning").mkdir(parents=True)
        (root / "tianxia" / "core" / "tuning" / "yiwen.py").write_text("discover_chance: float = 0.0002\n", encoding="utf-8")
    return str(root)


def test_a_side_without_the_storyteller_cannot_walk_the_yw_round(tmp_path):
    gate = _load("gate")
    full = _yw_copy(tmp_path / "full")
    assert gate.round_cannot_walk(full, "yw") is None
    assert gate.round_cannot_walk(str(tmp_path / "empty"), "main") is None, "別的回合沒有要求"
    assert "write_scene" in gate.round_cannot_walk(_yw_copy(tmp_path / "w", writer=False), "yw")
    assert "yiwen_step" in gate.round_cannot_walk(_yw_copy(tmp_path / "r", route=False), "yw")
    assert "no tianxia/core/tuning/yiwen.py" == gate.round_cannot_walk(_yw_copy(tmp_path / "t", tuning=False), "yw")
    assert gate.round_cannot_walk(str(tmp_path / "empty"), "yw") == "no tianxia/features/yiwen/writer.py"
    assert gate.round_cannot_walk(str(ROOT), "yw") is None, "這一份程式自己要走得了"


def test_new_yiwen_lists_the_yw_rounds_differences_and_keeps_the_heads_errors_red():
    gate = _load("gate")
    rows = [{"round": "yw", "scene": "010_yw_wait", "class": "pixel", "detail": {}},
            {"round": "yw", "scene": "(walk)", "class": "steps", "detail": []},
            {"round": "yw", "scene": "011_yw_act1", "class": "console-head-only", "detail": ""},
            {"round": "yw", "scene": "(css)", "class": "css-rules", "detail": {}},
            {"round": "yw", "scene": "012_yw_act2", "class": "words", "detail": ""},
            {"round": "main", "scene": "001_x", "class": "pixel", "detail": {}},
            {"round": "replay", "scene": "yw-010_yw_wait", "class": "pixel", "detail": {}},
            {"round": "replay-anim", "scene": "main-001_x", "class": "style", "detail": {}},
            {"round": "(static)", "scene": "img/a.png", "class": "static-file", "detail": []}]
    kept, listed = gate.split_round_new(rows, ["yiwen"])
    assert [(r["round"], r["scene"]) for r in listed] == [("yw", "010_yw_wait"), ("yw", "(walk)"), ("replay", "yw-010_yw_wait")]
    assert {r["class"] for r in kept if r["round"] == "yw"} == {"console-head-only", "css-rules", "words"}
    assert gate.split_round_new(rows, ["identity"]) == (rows, []), "不帶 --new yiwen：一列都不動"
    assert gate.split_round_new(rows, []) == (rows, [])
    assert gate.ROUND_PACKAGE == {"yw": "yiwen", "uf": "unfold"} and "yw" in gate.ROUNDS and (TOOL / "flows" / "yw.mjs").exists()
    assert "uf" in gate.ROUNDS and (TOOL / "flows" / "uf.mjs").exists()  # batch 272: the unfolding book's round


def test_a_skipped_round_and_the_listed_rows_are_in_the_report(tmp_path):
    gate = _load("gate")
    skip = "yw: 這一邊走不了：base no tianxia/features/yiwen/writer.py"
    gate.write_report(str(tmp_path), {"base": "a", "head": "b", "green": True, "exit": 0, "rounds": [], "rounds_why": "every round left was skipped", "skipped": [skip]}, {})
    lines = (tmp_path / "report.txt").read_text(encoding="utf-8").splitlines()
    assert "NOTHING TO WALK (exit 0)" in lines[0] and f"SKIPPED {skip}" in lines
    summary = {"base": "a", "head": "b", "green": True, "exit": 0, "rounds": ["main"], "scenes": 1, "shots": 1, "same_shots": 1, "seconds": 1, "noise": {}, "fingerprint": {},
               "replay": {}, "tool": [], "real": [], "expected": [], "must_reach_quick_missing": [], "not_reached": [], "skipped": [skip],
               "new_rows": [{"round": "yw", "scene": "010_yw_wait", "class": "pixel", "detail": {"file": "010_yw_wait__375-light.png"}}]}
    gate.write_report(str(tmp_path), summary, {})
    lines = (tmp_path / "report.txt").read_text(encoding="utf-8").splitlines()
    assert f"SKIPPED {skip}" in lines and any(x.startswith("NEW yw:010_yw_wait pixel ") for x in lines)


# ── 第 262 批：head 把異聞弄丟記紅，base 沒有才略過 ──

def test_the_head_losing_a_round_the_base_walks_is_real_not_skipped(tmp_path):
    gate = _load("gate")
    full, old = _yw_copy(tmp_path / "full"), _yw_copy(tmp_path / "old", writer=False)
    why = lambda copy: {r: gate.round_cannot_walk(copy, r) for r in ("main", "yw")}
    assert gate.split_unwalkable(["main", "yw"], why(full), why(full)) == (["main", "yw"], [], []), "兩邊都有：照走"
    keep, skipped, lost = gate.split_unwalkable(["main", "yw"], why(old), why(full))
    assert keep == ["main"] and lost == [] and skipped == ["yw: 這一邊走不了：base tianxia/features/yiwen/writer.py has no def write_scene"], "base 比 AI 波舊：照舊略過"
    keep, skipped, lost = gate.split_unwalkable(["main", "yw"], why(old), why(old))
    assert keep == ["main"] and lost == [] and len(skipped) == 1 and "; head " in skipped[0], "兩邊都沒有：略過，兩邊都寫"
    keep, skipped, lost = gate.split_unwalkable(["main", "yw"], why(full), why(old))
    assert keep == ["main"] and skipped == []
    assert lost == [{"round": "yw", "scene": "(round)", "class": "round-lost", "detail": "head tianxia/features/yiwen/writer.py has no def write_scene"}], "head 退化：REAL"
    kept, listed = gate.split_round_new(lost, ["yiwen"])
    assert kept == lost and listed == [], "--new yiwen 也不轉成 NEW"
    summary = {"base": "a", "head": "b", "green": False, "exit": 1, "rounds": [], "scenes": 0, "shots": 0, "same_shots": 0, "seconds": 1, "noise": {}, "fingerprint": {},
               "replay": {"ran": False, "why": "every round left was lost on the head"}, "tool": [], "real": lost, "expected": [], "must_reach_quick_missing": [], "not_reached": []}
    gate.write_report(str(tmp_path), summary, {})
    lines = (tmp_path / "report.txt").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "webqa a -> b: RED (exit 1)"
    assert 'REAL yw:(round) round-lost "head tianxia/features/yiwen/writer.py has no def write_scene"' in lines


def test_the_yw_padding_mutation_touches_the_meeting_card_only(tmp_path):
    gate = _load("gate")
    web = tmp_path / "web"
    web.mkdir()
    css = "/* a */\n.yw-wrap { position: fixed; }\n.yw-card { box-sizing: border-box; padding: 0 16px; }\n.yw-card p { margin: 0; }\n"
    (web / "yiwen.css").write_text(css, encoding="utf-8", newline="")
    gate.mutate(str(tmp_path), gate.YW_PADDING)
    got = (web / "yiwen.css").read_text(encoding="utf-8")
    assert got == css.replace("padding: 0 16px; }", "padding: 0 16px;  padding: 31px 23px; }")
    assert "\n.yw-card {" in (ROOT / "web" / "yiwen.css").read_text(encoding="utf-8"), "撞見卡的規則換了寫法，突變要跟著換"
    (web / "yiwen.css").write_text("/* nothing */\n", encoding="utf-8")
    with pytest.raises(gate.ToolBroke):
        gate.mutate(str(tmp_path), gate.YW_PADDING)


def test_the_jh_padding_mutation_touches_the_new_jianghu_page_only(tmp_path):
    """Batch 272: the control that proves the new 江湖頁 is looked at changes one rule of web/jianghu.css, .jh-page."""
    gate = _load("gate")
    web = tmp_path / "web"
    web.mkdir()
    css = "/* a */\n.jh-page { --jh-fade: 1; position: relative; }\n.jh-page .x { margin: 0; }\n"
    (web / "jianghu.css").write_text(css, encoding="utf-8", newline="")
    gate.mutate(str(tmp_path), gate.JH_PADDING)
    got = (web / "jianghu.css").read_text(encoding="utf-8")
    assert got == css.replace("position: relative; }", "position: relative;  padding: 31px 23px; }", 1)
    assert "\n.jh-page {" in (ROOT / "web" / "jianghu.css").read_text(encoding="utf-8"), "江湖頁的規則換了寫法，突變要跟著換"
    (web / "jianghu.css").write_text("/* nothing */\n", encoding="utf-8")
    with pytest.raises(gate.ToolBroke):
        gate.mutate(str(tmp_path), gate.JH_PADDING)


def test_the_xk_padding_mutation_touches_the_new_xiake_page_only(tmp_path):
    """Batch 273: the control that proves the new 俠客頁 is looked at changes one rule of web/xiake.css, .xk-page."""
    gate = _load("gate")
    web = tmp_path / "web"
    web.mkdir()
    css = "/* a */\n.xk-page { --xk-fade: 1; position: relative; }\n.xk-page .x { margin: 0; }\n"
    (web / "xiake.css").write_text(css, encoding="utf-8", newline="")
    gate.mutate(str(tmp_path), gate.XK_PADDING)
    got = (web / "xiake.css").read_text(encoding="utf-8")
    assert got == css.replace("position: relative; }", "position: relative;  padding: 31px 23px; }", 1)
    assert "\n.xk-page {" in (ROOT / "web" / "xiake.css").read_text(encoding="utf-8"), "俠客頁的規則換了寫法，突變要跟著換"
    (web / "xiake.css").write_text("/* nothing */\n", encoding="utf-8")
    with pytest.raises(gate.ToolBroke):
        gate.mutate(str(tmp_path), gate.XK_PADDING)


def test_the_flows_find_the_hero_page_by_its_plaques():
    """Batch 273: the old 俠客頁's sub tabs (hero-tab) are not on the page any more; the flows pull a plaque up (common.mjs hero, XK)."""
    flows = TOOL / "flows"
    for f in flows.glob("*.mjs"):
        text = f.read_text(encoding="utf-8")
        assert '[data-act="hero-tab"]' not in text, f.name
    common = (flows / "common.mjs").read_text(encoding="utf-8")
    assert 'export const XK = (sec) => `[data-act="xk-open"][data-sec="${sec}"]`;' in common
    assert 'data-act="xk-open" data-sec="${esc(k)}"' in (ROOT / "web" / "xiake.js").read_text(encoding="utf-8"), "牌子的寫法換了，XK 要跟著換"


def test_only_the_uf_round_leaves_the_unfolding_book_on():
    """Batch 272: serve.py turns unfold off for every round but uf (every walk account is new; old characters see the page laid out)."""
    text = (TOOL / "serve.py").read_text(encoding="utf-8")
    assert 'if os.environ.get("QA_ROUND") != "uf" and getattr(server.CONTENT.config, "unfold", None) is not None:' in text
    assert "server.CONTENT.config.unfold.enabled = False" in text


def test_only_the_yw_round_turns_the_strange_tales_on_and_its_patch_targets_are_there():
    text = (TOOL / "serve.py").read_text(encoding="utf-8")
    assert 'YW = os.environ.get("QA_ROUND") == "yw"' in text
    block = text.split("if YW:", 1)[1].split("\nfrom fastapi", 1)[0]
    assert "_yw.enabled, _yw.discover_chance, _yw.rewalk_chance = True, 1.0, 1.0" in block
    assert text.count("if YW:") == 2, "改設定與 /__qa/py 的 hold 都只在 yw 回合"
    from tianxia.features.yiwen import routes, writer

    assert callable(writer.write_scene) and "writer.write_scene(" in (ROOT / "tianxia" / "features" / "yiwen" / "routes.py").read_text(encoding="utf-8"), "routes 照模組屬性叫寫幕，閘才包得到"
    assert "shell.screen_text(" in (ROOT / "tianxia" / "features" / "yiwen" / "routes.py").read_text(encoding="utf-8") and "screen_text" in _names_in(ROOT / "server.py")
    from tianxia.core.tuning.yiwen import YiwenTuning

    assert {"enabled", "discover_chance", "rewalk_chance"} <= set(YiwenTuning.model_fields)
    flow = (TOOL / "flows" / "yw.mjs").read_text(encoding="utf-8")
    bad = re.search(r'YW_BAD_WORDS = "([^"]+)"', text).group(1)
    assert f'const BAD = "{bad}"' in flow, "走查送的那一句要等於假的審字認的那一句"
    from tianxia.content import load_content
    from tianxia.features.yiwen import rules as yw_rules

    content = load_content(ROOT / "content", "season21")
    assert yw_rules.typed_problem(bad, content, content.config.yiwen) is None, "那一句要過得了 A 段，才會走到審字"
    assert routes is not None


def test_the_yw_scenes_are_in_must_reach():
    rows = (TOOL / "must_reach.txt").read_text(encoding="utf-8").splitlines()
    flow = (TOOL / "flows" / "yw.mjs").read_text(encoding="utf-8")
    shot = set(re.findall(r'"(yw_[a-z0-9_]+)"', flow)) - {"yw_out", "yw_walk", "yw_trail"}
    assert shot and {line.split(":", 1)[1] for line in rows if line.startswith("yw:")} == shot


# ── 第 262 批：掛在 #app 外、固定定位、自己捲的層捲著拍 ──

SCROLLER_FAKE = r"""
const { SCROLLER } = await import(SRC);
const W = 375, H = 812;
const mk = (id, o) => ({ id, inApp: false, pos: "static", oy: "visible", vis: "visible", sh: H, ch: H, z: 0, rect: [0, 0, W, H], ...o,
  get scrollHeight() { return this.sh; }, get clientHeight() { return this.ch; }, get clientWidth() { return this.rect[2] - this.rect[0]; },
  closest(sel) { return sel === "#app" && this.inApp ? {} : null; }, contains(x) { return x === this; },
  getBoundingClientRect() { const [l, t, r, b] = this.rect; return { left: l, top: t, right: r, bottom: b, width: r - l, height: b - t }; } });
const run = (els, rootSh) => {
  const root = mk("root", { sh: rootSh, ch: H });
  const doc = { scrollingElement: root, querySelectorAll: (sel) => sel === "#app *" ? els.filter((e) => e.inApp) : sel === "body *" ? els : [],
    elementFromPoint: (x, y) => els.filter((e) => { const [l, t, r, b] = e.rect; return x >= l && x <= r && y >= t && y <= b; }).sort((a, b) => b.z - a.z)[0] || null };
  const win = {};
  const f = new Function("window", "document", "getComputedStyle", "innerWidth", "innerHeight", "return " + SCROLLER);
  const got = f(win, doc, (e) => ({ position: e.pos, overflowY: e.oy, visibility: e.vis }), W, H);
  return got && { ...got, id: win.__sc && win.__sc.id };
};
const app = () => mk("panel", { inApp: true, oy: "auto", sh: 2000, ch: 600, z: 1, rect: [0, 100, W, 700] });
const card = (id, o) => mk(id, { pos: "fixed", oy: "auto", sh: 1900, ch: H, z: 10, ...o });
console.log(JSON.stringify([
  run([app(), card("yw")], 3000),
  run([card("top", { z: 20 }), app(), card("under", { z: 5 })], 3000),
  run([app(), card("short", { sh: H, z: 0 })], 3000),
  run([app(), card("abs", { pos: "absolute", z: 0 })], 3000),
  run([app(), card("hidden", { vis: "hidden", z: 0 })], 3000),
  run([app(), card("inside", { inApp: true })], 3000),
  run([], 3000),
  run([], H),
]));
"""


def test_a_fixed_layer_outside_the_app_that_scrolls_is_what_the_pictures_scroll():
    node = shutil.which("node")
    if not node:
        pytest.skip("no node")
    code = f"const SRC = {json.dumps((TOOL / 'snippets.mjs').as_uri())};" + SCROLLER_FAKE
    got = json.loads(subprocess.run([node, "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert got[0] == {"sh": 1900, "ch": H_812, "root": False, "id": "yw"}, "頁面外、固定定位、自己捲：選它，不選 #app 裡的"
    assert got[1]["id"] == "top", "兩層都會捲：中心點落在上面那一層的才算（不是 DOM 最後那一層）"
    assert got[2]["id"] == "panel" and got[3]["id"] == "panel" and got[4]["id"] == "panel", "不會捲、不是固定定位、看不見：走原來那一段"
    assert got[5]["id"] == "inside", "#app 裡的固定層照原來那一段比面積（它最大）"
    assert got[6] == {"sh": 3000, "ch": H_812, "root": True, "id": "root"} and got[7] is None, "沒有那種層：跟以前一樣"
    text = (TOOL / "driver.mjs").read_text(encoding="utf-8")
    assert "const SCROLLER" not in text and text.count("await ev(SCROLLER)") == 2, "driver 用 snippets 的那一份（shootWindow、shootVariants）"


H_812 = 812


# ── 第 274 批：selftest 的 animation pass 紅了，replay_work 留著 ──

@pytest.mark.parametrize("anim_real", [False, True])
def test_selftest_keeps_the_replay_work_only_when_the_animation_pass_is_red(tmp_path, monkeypatch, anim_real):
    sys.path.insert(0, str(TOOL))
    selftest = _load("selftest")
    work = tmp_path / "replay_work"

    def fake_replay(dom, base_web, head_web, out, frozen=True, shoot=True, **kw):
        Path(out).mkdir(parents=True, exist_ok=True)
        real = [{"scene": "pg_007", "class": "style", "detail": {"file": "pg_007.json", "props": ["animation-name"]}}] if not frozen and anim_real else []
        return {"real": real, "tool": [], "snapshots": 1, "with_map_host": 0, "noise": {}, "seconds": 0, "settle": {}}

    def fake_unpack(repo, sha, dest):
        Path(dest, "web").mkdir(parents=True, exist_ok=True)
        return dest

    monkeypatch.setattr(selftest.replay, "replay", fake_replay)
    monkeypatch.setattr(selftest.unpack, "unpack", fake_unpack)
    monkeypatch.setattr(selftest.gate, "MUTATIONS", ())
    monkeypatch.setattr(selftest.gate, "mutate", lambda other, which: None)
    a = type("A", (), {"out": str(tmp_path), "repo": "", "sha": "x", "rounds": "c", "cdp_ports": None, "chrome": None, "node": None})()
    rows = []
    selftest._replay_controls(a, rows)
    anim = [r for r in rows if r[0] == "replay animation pass, same against same"][0]
    assert anim[1] is (not anim_real)
    assert work.exists() is anim_real, "紅了才留，綠的照舊清掉"
    if anim_real:
        assert "first pg_007 style pg_007.json" in anim[2] and str(work) in anim[2], "那一列寫第一筆與留下來的夾"


# ── 第 275 批：見聞頁、鐵匠鋪、萬寶閣重排與統一狀態列之後，走查照新頁找東西；地方大事、門派論劍在 v 回合走一段 ──

def test_the_flows_find_things_on_the_redone_pages():
    common = (TOOL / "flows" / "common.mjs").read_text(encoding="utf-8")
    for helper in ("export async function smith(", "export async function news(", "export const SHOP_OUT", "export const JW ="):
        assert helper in common, helper
    assert ".jh-eye-idle" in common, "眼下沒有能做的事時，清單由 .jh-eye-idle 拉起（#337）"
    flows = "".join((TOOL / "flows" / f"{r}.mjs").read_text(encoding="utf-8") for r in ("main", "x", "y", "extra"))
    assert '[data-act="news"][data-news="chronicle"]' not in flows and '[data-act="news"][data-news="reports"]' not in flows, "見聞頁沒有那一排籤了"
    assert '.shop-layer .shop-back"' not in flows and "'.shop-layer .shop-back'" not in flows, "出店照 SHOP_OUT（鐵匠鋪是 .tp-out）"
    assert '.shop-worn .shop-bigs' not in flows, "修、淬煉在裝備庫那一塊的 .tp-wcard .tp-wgo"
    # #344 收回 #338：每一頁又畫疊在圖上的那一條（jhStatusHtml，.jh-st），三景走頁上那一條
    assert 'header.top .bar.stam' not in flows and '.jh-st ${SHEET("stam")}' in flows, "體力攤開在頁上疊的那一條 .jh-st（#344）"


def test_the_v_round_walks_the_local_affairs_and_the_sect_contest():
    v = (TOOL / "flows" / "v.mjs").read_text(encoding="utf-8")
    for bit in ("stage.difang_here", "stage.difang_fill", "stage.sect(", "stage.lunjian_when", '"xk_sect"', 'CH("lunjian:sign")', 'CH("difang:go")'):
        assert bit in v, bit
    gate = _load("gate")
    for f in ("web/jianwen.js", "web/tiepu.js", "web/wanbao.js", "web/difang.js", "web/lunjian.js"):
        assert f not in gate.NOT_ON_TABLE, f"{f}：有回合走到了，覆蓋表列著它"


def test_stage_difang_fill_leaves_the_third_act_one_share_short():
    stage = _load("stage_lib")

    class Affair:
        def __init__(self):
            self.act, self.got, self.need, self.status, self.affair, self.region = 1, 0, [3, 4, 5], "open", "a", "r"

    class Season:
        def __init__(self):
            self.difang = type("DW", (), {"affairs": [Affair()]})()

    class World:
        def __init__(self):
            self.season = Season()

        def get_season(self):
            return self.season

        def mutate_season(self, fn):
            fn(self.season)
            return self.season

    w = World()
    assert stage.difang_fill(w) == {"act": 3, "got": 4, "need": [3, 4, 5], "status": "open"}
    w.season.difang.affairs = []
    assert stage.difang_fill(w) is None, "沒有開著的那一件：什麼都不動"


# 第 276 批：driver.mjs 開 --disable-lcd-text（1280 那一窗場景圖上的字一邊 LCD 一邊灰階，第 272～274 批），旗標自己帶來的進位差
# （z 回合管理頁分頁鈕底邊 127～131 px、2 級）歸 lcd-off-blend：只在 1280 那一窗、DOM 與計算樣式全同（used 值也算差）、尺寸一樣、每個色版不超過 3 級
def _walk_levels(root: Path, *, dots: int, level: int, view: str = "1280", **kw) -> Path:
    """_walk 那一張圖改成塗 dots 個點、每點差 level 級（_walk 塗的是 5 級）；view 1280 就把那一窗整個改名成 1280（sw 1280）。"""
    from PIL import Image

    _walk(root, dots=dots, width=1280 if view == "1280" else None, **kw)
    img = Image.new("RGB", (40, 40), (255, 255, 255))
    for i in range(dots):
        img.putpixel((i % 40, i // 40), (255 - level, 255, 255))
    img.save(root / "shots" / f"001_scene__{view}.png")
    if view != "375-light":
        (root / "shots" / "001_scene__375-light.png").unlink()
        (root / "style" / "001_scene__375-light.json.gz").rename(root / "style" / f"001_scene__{view}.json.gz")
        rp = root / "report.json"
        rp.write_text(rp.read_text(encoding="utf-8").replace("375-light", view), encoding="utf-8")
    return root


def test_lcd_off_blend_takes_three_levels_and_never_four(noise):
    assert noise.BLEND_MAX_LEVELS == 3, "企劃者與 PM 定的上限，不准調高"
    assert noise.pixel_class(131, 2, view="1280", clean_strict=True) == "lcd-off-blend"
    assert noise.pixel_class(100000, 3, view="1280", clean_strict=True) == "lcd-off-blend", "不設面積上限"
    assert noise.pixel_class(131, 4, view="1280", clean_strict=True) is None, "4 級就不是這一類"
    assert noise.pixel_class(131, 2, view="1280") is None, "沒說樣式全同（clean_strict）就不收"
    assert noise.pixel_class(131, 2, view="1280", clean=False, clean_strict=True) is None
    assert noise.pixel_class(131, 2, view="1280", clean_strict=True, same_size=False) is None
    assert noise.pixel_class(131, 2, view="1280", clean_strict=True, unstable=True) is None
    assert noise.pixel_class(100, 2, view="1280", clean_strict=True) == "aa", "小的照舊歸 aa（aa 在前）"
    for view in ("375-light", "375-dark", "640", "900"):
        assert noise.pixel_class(131, 2, view=view, clean_strict=True) is None, "只在 1280 那一窗（量到的、LCD 字也只在那一窗）"


def test_lcd_off_blend_in_a_walk_only_with_the_dom_and_every_style_the_same(compare, tmp_path):
    a = _walk_levels(tmp_path / "a", dots=0, level=0)
    out = compare.compare(a, _walk_levels(tmp_path / "b", dots=500, level=3), HOSTS)
    assert out["real"] == [] and out["noise"] == {"lcd-off-blend": 1}
    assert out["noise_rows"] == [{"file": "001_scene__1280.png", "class": "lcd-off-blend", "pixels": 500, "levels": 3, "box": [0, 0, 40, 13]}]
    assert _classes(compare.compare(a, _walk_levels(tmp_path / "c", dots=500, level=4), HOSTS)) == ["pixel"], "一個色版差 4 級就紅"
    out = compare.compare(a, _walk_levels(tmp_path / "d", dots=500, level=3, vals=("blue", "1px")), HOSTS)
    assert _classes(out) == ["pixel", "style"], "樣式指紋不同（卡的底色改了）照紅"
    out = compare.compare(a, _walk_levels(tmp_path / "e", dots=500, level=3, vals=("red", "312.5px")), HOSTS)
    assert "pixel" in _classes(out) and "lcd-off-blend" not in out["noise"], "used 值動了也算樣式有差，不收"
    out = compare.compare(a, _walk_levels(tmp_path / "f", dots=500, level=3, dom="<body><p>乙</p></body>"), HOSTS)
    assert _classes(out) == ["dom", "pixel"], "DOM 有差照紅"
    out = compare.compare(a, _walk_levels(tmp_path / "g", dots=60, level=3), HOSTS)
    assert out["noise"] == {"aa": 1}, "100 px 以內照舊是 aa"
    out = compare.compare(_walk(tmp_path / "h", dots=0), _walk_levels(tmp_path / "i", dots=500, level=3, view="375-light"), HOSTS)
    assert _classes(out) == ["pixel"], "375 那兩窗不收（selftest img-plus4：圖真的加 4 級、頁面壓暗後畫出來只差 2～3 級）"
    # 那一窗沒有樣式傾印：沒有樣式列不等於樣式一樣，不收（第 276 批 selftest card-bg-4：c 回合 bt_watch_open/shut 1280 卡的底色暗了、113979 px 3 級；
    # 第 277 批起 driver.mjs 1280 每一景都傾印，這一條照舊留著）
    j, k = _walk_levels(tmp_path / "j", dots=0, level=0), _walk_levels(tmp_path / "k", dots=500, level=3)
    for w in (j, k):
        rep = json.loads((w / "report.json").read_text(encoding="utf-8"))
        rep["scenes"]["001_scene"]["sty"] = {}
        (w / "report.json").write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
    assert _classes(compare.compare(j, k, HOSTS)) == ["pixel"], "那一窗兩邊都要有樣式傾印"


def test_lcd_off_blend_has_its_own_column(noise):
    rows = [{"round": "z", "file": "003_z_ad_battle_hold__1280.png", "class": "lcd-off-blend", "pixels": 131, "levels": 2},
            {"round": "z", "file": "003_z_ad_battle_hold__1280__s1.png", "class": "lcd-off-blend", "pixels": 127, "levels": 2},
            {"round": "z", "file": "005_z_ad_trend_hold__1280.png", "class": "lcd-off-blend", "pixels": 129, "levels": 3},
            {"round": "z", "file": "041_z_op_seal_stir_close__375-dark.png", "class": "aa", "pixels": 14, "levels": 1}]
    assert noise.blend_column(rows) == {"scenes": 2, "shots": 3, "max_px": 131, "max_levels": 3}
    assert noise.blend_column([]) == {"scenes": 0, "shots": 0, "max_px": 0, "max_levels": 0}


def test_the_blend_controls_change_what_they_say(tmp_path):
    # 第 276 批：selftest 的兩個對照。img-plus4：戰報頁的場景圖每個像素每個色版加 4 級（255 停在 255）、同尺寸、存無損，指紋一樣、像素差 4 → 要紅；
    # card-bg-4：.card 的底色暗 4 級，樣式指紋不同 → 要紅
    Image = pytest.importorskip("PIL.Image")
    gate = _load("gate")
    ev = tmp_path / "web" / "img" / "events"
    ev.mkdir(parents=True)
    for name in ("fight.webp", "camp.webp"):
        Image.new("RGB", (4, 3), (10, 200, 253)).save(ev / name, format="WEBP", lossless=True)
    gate.mutate(str(tmp_path), gate.IMG_PLUS4)
    for name, px in (("fight.webp", (14, 204, 255)), ("camp.webp", (10, 200, 253))):
        with Image.open(ev / name) as im:
            assert (im.format, im.size) == ("WEBP", (4, 3)) and im.convert("RGB").getpixel((3, 2)) == px, name
    assert gate.IMG_PLUS4_FILE == "web/img/events/fight.webp"
    assert '"/static/img/events/fight.webp"' in (ROOT / "web" / "jianghu.js").read_text(encoding="utf-8")  # 戰報頁的場景圖換了檔名，突變要跟著換
    (tmp_path / "web" / "style.css").write_text("a { color: red; }\n.card { background: var(--card); }\n", encoding="utf-8")
    gate.mutate(str(tmp_path), gate.CARD_BG_4)
    css = (tmp_path / "web" / "style.css").read_text(encoding="utf-8")
    assert css == "a { color: red; }\n.card { background: var(--card);   background: rgb(from var(--card) calc(r - 4) calc(g - 4) calc(b - 4));\n}\n"


# 第 277 批：1280 那一窗每一景都傾印樣式（淺色的景也是），lcd-off-blend 才驗得到「兩邊樣式一樣」；拍每一張之前等那一窗裡的圖都進來（main wb_tie：萬寶閣貨卡圖 loading=lazy）
def test_1280_dumps_styles_on_every_scene_and_waits_for_the_pictures():
    text = (TOOL / "driver.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert '--disable-lcd-text' in text, "旗標兩邊同一份 driver 都帶"
    body = text.split("async function shootWindow(", 1)[1].split("\n}\n", 1)[0]
    assert 'if (v[0] === "375-light" || v[0] === "1280") await dumpStyles(id, v[0], facts);' in body, "淺色的景 1280 也傾印"
    assert "!light && v[0] === \"1280\"" not in text
    tail = body.rsplit("await dumpStyles(", 1)[0]
    assert tail.count("await grab(") == 2 and body.index("await dumpStyles(") > body.rindex("await grab("), "傾印在這一窗每一張圖之後：不改任何一張圖"
    assert body.count("await picturesIn(id, v[0]);") == 2, "第一張與捲動的每一張之前都等圖"
    assert "sc.ch)}; 0`);\n      await picturesIn(id, v[0]);\n      await sleep(70);" in body, "等圖在捲好之後、拍之前"
    pics = text.split("async function picturesIn(", 1)[1].split("\n}\n", 1)[0]
    assert "im.complete" in text and "picBudget" in pics and "3000" in pics and "pictures not in" in pics, "等條件、有上限與總預算，不是睡固定秒數"


_FAKE_C = """
const shot = [], steps = [];
const c = { report: { steps, facts: {} }, ev: async () => false, sleep: async () => {}, settle: async () => {}, load: async () => {},
  tab: async () => "ok", click: async () => "ok", api: async () => ({ status: 200 }), py: async () => 1, step: async () => "ok",
  shoot: async (name) => { shot.push(name); } };
"""


def test_a_wait_that_never_comes_is_not_shot():
    # 第 278 批：等不到照樣拍的話，條件從沒成立的景也算到了（uf_attrs、uf_hero、uf_attrs_seen、jw_reports）。假的 c 什麼都等不到：一張都不拍、steps 寫明等什麼
    node = shutil.which("node")
    if not node:
        pytest.skip("no node")
    uf, common = (TOOL / "flows" / "uf.mjs").as_uri(), (TOOL / "flows" / "common.mjs").as_uri()
    code = (_FAKE_C + f"const {{ flows }} = await import({json.dumps(uf)}); const {{ news }} = await import({json.dumps(common)});"
            "await Object.fromEntries(flows)['uf_grow'](c); const r = await news(c, 'reports');"
            "console.log(JSON.stringify({ shot, steps, r }));")
    out = subprocess.run([node, "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True)
    got = json.loads(out.stdout)
    assert got["shot"] == [], "等不到的景不拍：落進 not reached"
    for name in ("uf_attrs", "uf_hero", "uf_attrs_seen"):
        assert any(f"uf: {name} not shot" in s for s in got["steps"]), name
    assert got["r"] != "ok" and got["r"].startswith("not ready")
    assert any(s.startswith("news: reports not ready") for s in got["steps"])
    text = (TOOL / "flows" / "main.mjs").read_text(encoding="utf-8")
    assert "if (!(await wbReady()))" in text and "return got;" in text, "萬寶閣那一類等不到圖也不拍"


def test_stage_mate_takes_a_figure_whose_side_fits():
    # 第 278 批：走查的帳號有親衛、沒有同伴，俠客頁同伴那一格一張臉都沒有（xk_person、xk_teach、pr_release 走不到）。直接寫狀態（公開的招募擲成功率）
    from types import SimpleNamespace as NS

    stage = _load("stage_lib")
    figures = {"guanyu": NS(recruitable=True, side="guan"), "zhangjiao": NS(recruitable=True, side="huang"), "hermit": NS(recruitable=True, side=None)}
    st = NS(player=NS(name="沈浪", faction="huang", team=[]))
    saved = []
    chars = NS(load=lambda name: st, save=saved.append)
    owners = {}

    def try_recruit(cid, who, cap=None):
        if cid in owners:
            return False
        owners[cid] = who
        return True

    world = NS(try_recruit=try_recruit)
    assert stage.mate(chars, NS(characters=figures), world, "沈浪") == "zhangjiao", "關羽是官軍的：換一位陣營合的"
    assert st.player.team == ["zhangjiao"] and saved == [st]
    assert stage.mate(chars, NS(characters=figures), world, "沈浪") == "hermit", "有主的跳過"
    owners["guanyu"] = owners["hermit"] = owners["zhangjiao"]
    assert stage.mate(chars, NS(characters={"guanyu": figures["guanyu"]}), world, "沈浪") is None


# 第 281 批：等圖逾時（driver picturesIn 用完 3 秒或總預算）以前只印主控台；現在記在那一景的 picsLate，compare 收進 info、gate 收進 summary.json。只是看得到，不判定
def test_pictures_not_in_goes_to_info_and_decides_nothing(compare, tmp_path):
    a = _walk_1280(tmp_path / "a")
    b = _walk_1280(tmp_path / "b")
    rb = json.loads((b / "report.json").read_text(encoding="utf-8"))
    rb["scenes"]["001_scene"]["picsLate"] = [["1280", 3004, 2]]
    (b / "report.json").write_text(json.dumps(rb, ensure_ascii=False), encoding="utf-8")
    out = compare.compare(a, b, HOSTS)
    assert out["real"] == [] and out["tool"] == [], "不因此紅"
    assert out["info"]["pictures not in"] == ["B 001_scene 1280 3004ms 2"]
    assert "pictures not in" not in compare.compare(a, _walk_1280(tmp_path / "c"), HOSTS)["info"]


def test_pictures_not_in_is_kept_on_the_scene_and_in_the_summary():
    text = (TOOL / "driver.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    pics = text.split("async function picturesIn(", 1)[1].split("\n}\n", 1)[0]
    assert "sceneFacts.picsLate = (sceneFacts.picsLate || []).concat([[view, Date.now() - t0, n]])" in pics, "哪一窗、等了幾 ms、還有幾張"
    body = text.split("async function shoot(", 1)[1].split("\n}\n", 1)[0]
    assert body.index("sceneFacts = facts;") < body.index("await shootWindow("), "記在拍著的那一景"
    gate = (TOOL / "gate.py").read_text(encoding="utf-8")
    assert '"info": {}' in gate and 'summary["info"][r] = out["info"]' in gate


def test_a_mall_part_whose_pictures_never_come_in_is_not_shot():
    # 第 281 批：第 278 批 wbReady 等不到那一支只有原文的字串測試。真的跑 main 的 mall：假的 c 只答萬寶閣的分類（a、b），圖永遠等不到
    node = shutil.which("node")
    if not node:
        pytest.skip("no node")
    main = (TOOL / "flows" / "main.mjs").as_uri()
    fake = """
const shot = [], steps = [];
const c = { report: { steps, facts: {} },
  ev: async (js) => (js.includes(`data-act="wb-cat"]')].map`) ? ["a", "b"] : false),
  sleep: async () => {}, settle: async () => {}, load: async () => {}, crawl: async () => {}, log: () => {},
  click: async () => "ok", step: async () => "ok", shoot: async (name) => { shot.push(name); } };
"""
    code = (fake + f"const {{ flows }} = await import({json.dumps(main)});"
            "await Object.fromEntries(flows)['mall'](c);"
            "console.log(JSON.stringify({ shot, steps, facts: c.report.facts }));")
    out = subprocess.run([node, "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True)
    got = json.loads(out.stdout)
    assert "wb_a" not in got["shot"] and "wb_b" not in got["shot"], "等不到圖的那一類不拍"
    for k in ("a", "b"):
        assert any(s.startswith(f"wb: wb_{k} not shot") for s in got["steps"]), k
    assert got["facts"]["wb_cats"] == "a,b"


def test_stage_mate_recruits_the_way_the_real_recruit_does(monkeypatch):
    # 第 281 批：真的招募三條路（roster.attempt_recruit、roster.recruit、hire）都帶上限、配起手武學與內功、經 team.add_to_team 收進隊伍；mate 照那三步。名下滿了回 None、不寫
    from types import SimpleNamespace as NS

    stage = _load("stage_lib")
    calls, owners = [], {}

    def try_recruit(cid, who, cap=None):
        calls.append(("try", cid, cap))
        if cid in owners or sum(1 for v in owners.values() if v == who) >= cap:
            return False
        owners[cid] = who
        return True

    roster = NS(_capped=lambda content: {"cap": content.config.cap}, owned_by=lambda world, cid: owners.get(cid),
                _seed_starting_skills=lambda world, cid, ch: calls.append(("seed", cid)))
    team = NS(add_to_team=lambda state, cid: (state.player.team.append(cid), calls.append(("team", cid)))[1] or [])
    monkeypatch.setattr(stage, "importlib", NS(import_module=lambda n: {"tianxia.roster": roster, "tianxia.team": team}[n]))
    figures = {"guanyu": NS(recruitable=True, side=None), "zhangfei": NS(recruitable=True, side=None), "hermit": NS(recruitable=True, side=None)}
    st = NS(player=NS(name="沈浪", faction=None, team=[]))
    saved = []
    chars = NS(load=lambda name: st, save=saved.append)
    content = NS(characters=figures, config=NS(cap=1))
    assert stage.mate(chars, content, NS(try_recruit=try_recruit), "沈浪") == "guanyu"
    assert calls == [("try", "guanyu", 1), ("seed", "guanyu"), ("team", "guanyu")] and st.player.team == ["guanyu"] and saved == [st]
    calls.clear()
    owners["zhangfei"] = "別人"
    assert stage.mate(chars, content, NS(try_recruit=try_recruit), "沈浪", cid="zhangfei") is None, "名下滿了"
    assert calls == [("try", "zhangfei", 1), ("try", "guanyu", 1), ("try", "hermit", 1)] and saved == [st] and st.player.team == ["guanyu"], "有主的跳過；沒人有而招不到＝滿了，就停、不寫"


def test_round_x_wears_a_title_through_the_public_route():
    # 第 281 批：web/titles.js 只有 main、extra 碰得到。x 的白飛在 x_smith 鑄的神器原品都進了裝備庫：x_peer 開頭經 /api/menxia/wield 換上一件，
    # 下一次同步 titles 的 on_sync 戴上「神器之主」；名帖上看得到印才拍 x_peer_seal（必到），看不到寫進 steps
    from types import SimpleNamespace as NS

    stage = _load("stage_lib")
    sword, axe, plain = (NS(id="兵:2", name="青霜", original=True, secret="s1"), NS(id="兵:1", name="裂岳", original=True, secret="s2"),
                         NS(id="兵:3", name="鐵刀", original=False, secret=None))  # 第 285 批：判斷改問 titles 的 divine_owner，它讀名字
    p = NS(weapon=axe, armor=None, rack=[sword, plain], held_gear=[])
    assert stage.divine_originals(NS(load=lambda n: NS(player=p)), None, "白飛") == ["兵:2"], "戴著的、不是原品的不算"
    text = (TOOL / "flows" / "x.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    body = text.split('["x_peer", async (c) => {', 1)[1].split("\n  }],", 1)[0]
    assert body.index('"/api/menxia/wield"') < body.index('c.api("p2", "/api/main")') < body.index('c.shoot("x_peer", ') < body.index('c.shoot("x_peer_seal"')
    assert 'c.report.steps.push("x_peer_seal not shot: no title seal")' in body
    assert "x:x_peer_seal" in (TOOL / "must_reach.txt").read_text(encoding="utf-8").split()


def test_a_picture_in_after_the_last_flush_flips_the_scheme_first():
    # 第 282 批：main wb_tie 375 淺色約 15 邊壞 1 邊（貨卡圖上下的底與陰影差 1 級）。圖早就到了，翻 dpr 回來照樣畫出壞的那一張（5／5），
    # 翻一次深淺色就好。條件：這一頁上一次翻深淺色（沒翻過＝開頁）之後有 <img> 載入完成，才翻
    node = shutil.which("node")
    if not node:
        pytest.skip("沒有 node")
    src = (TOOL / "snippets.mjs").as_uri()
    code = (f"const {{ needsFlush, IMG_LOADS_WATCH }} = await import({json.dumps(src)});"
            "const cond = [needsFlush(null, 0), needsFlush({ n: 0, t: 0 }, 0), needsFlush({ n: 2, t: 500 }, 900), needsFlush({ n: 2, t: 900 }, 900),"
            " needsFlush({ n: 1, t: 1200 }, 900), needsFlush({ n: 1, t: 40 }, 0), needsFlush({ n: 1, t: 40 }, undefined)];"
            "let h = null, now = 0; const win = { addEventListener: () => { throw new Error('a load never reaches the window'); } };"
            "const doc = { addEventListener: (type, f, cap) => { if (type === 'load' && cap === true) h = f; } };"
            "new Function('window', 'document', 'performance', IMG_LOADS_WATCH)(win, doc, { now: () => now });"
            "const seen = [win.__qaImgLoads.n]; now = 300; h({ target: { tagName: 'IMG' } }); seen.push(win.__qaImgLoads.n, win.__qaImgLoads.t);"
            "now = 700; h({ target: { tagName: 'SCRIPT' } }); h({ target: {} }); h({}); seen.push(win.__qaImgLoads.n, win.__qaImgLoads.t);"
            "now = 800; h({ target: { tagName: 'IMG' } }); seen.push(win.__qaImgLoads.n, win.__qaImgLoads.t);"
            "console.log(JSON.stringify([cond, seen, needsFlush(win.__qaImgLoads, 750), needsFlush(win.__qaImgLoads, 800)]));")
    out = subprocess.run([node, "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True)
    cond, seen, after, same = json.loads(out.stdout)
    assert cond == [False, False, False, False, True, True, True], "沒載入、載入在上一次翻之前或同一刻都不翻；之後才翻；沒翻過的頁從 0 算"
    assert seen == [0, 1, 300, 1, 300, 2, 800], "只數 IMG（capture 收得到不冒泡的 load），記最後一張的時刻"
    assert after is True and same is False
    # driver.mjs 跑不起來單測：守先後與接線。開頁就裝監聽；同一視窗那一支先翻 dpr、再問條件翻深淺色，最後才設回這個視窗
    text = (TOOL / "driver.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    main = text[text.index("await connect();"):]
    assert main.index("source: freeze(") < main.index("source: IMG_LOADS_WATCH") < main.index("await setView(VIEWS[0], 1);")
    body = text[text.index("async function shootWindow("):]
    body = body[:body.index("\n}\n")]
    ask = body.index("sameWindow(lastView, v, d)")
    flip_line = body[ask:body.index("\n", ask)]
    assert flip_line.index("FLIPPED(d === 1 ? 2 : 1)") < flip_line.index("await schemeFlush(id, v, d, facts)") and body.index("await schemeFlush(") < body.index("await setView(v, d);")
    fl = text[text.index("async function schemeFlush("):]
    fl = fl[:fl.index("\n}\n")]
    order = [fl.index(s) for s in ("await ev(IMG_LOADS_READ)", "if (!needsFlush(loads, flushed)) return;", 'v[4] === "dark" ? "light" : "dark"], d)',
                                   "await ev(FLIPPED(d))", "window.__qaFlushed = performance.now()", "facts.schemeFlip")]
    assert order == sorted(order) and "sleep(" not in fl, "條件、不睡固定秒數；同一個 dpr 換深淺色、等兩個影格，翻完才記"
    assert "setView(v, d)" not in fl, "設回這個視窗與 stable 照舊在 shootWindow"


def test_a_scheme_flip_not_drawn_is_only_listed_in_info(compare, tmp_path):
    # 第 282 批：driver 翻深淺色等不到兩個影格（FLIPPED 回 -1）記在那一景的 schemeFlip，compare 收進 info；畫過的不列。只是看得到，不判定
    a = _walk_1280(tmp_path / "a")
    b = _walk_1280(tmp_path / "b")
    rb = json.loads((b / "report.json").read_text(encoding="utf-8"))
    rb["scenes"]["001_scene"]["schemeFlip"] = [["375-light", -1, 4], ["375-dark", 33, 4]]
    (b / "report.json").write_text(json.dumps(rb), encoding="utf-8")
    out = compare.compare(a, b, HOSTS)
    assert out["real"] == [] and out["tool"] == [], "不因此紅"
    assert out["info"]["scheme flip not drawn"] == ["B 001_scene 375-light"]
    assert "scheme flip not drawn" not in compare.compare(a, _walk_1280(tmp_path / "c"), HOSTS)["info"]


def test_stage_mate_asks_the_real_recruits_checks(monkeypatch):
    # 第 285 批：mate 叫真的招募用的那兩個檢查，不自己抄條件。recruit_problem（陣營照 side_in、名下滿了；roster.on 開著才問，同 roster.recruit）
    # 擋了就換下一位，名下滿了每一位都擋＝None、不寫；historical_closed（五項屬性的季歷史武將不同行）只記一行、不擋（擋了 xk_person 那幾景全沒了）
    from types import SimpleNamespace as NS

    stage = _load("stage_lib")
    owners, asked = {}, []
    season = NS(tag="這一季")

    def problem(state, content, world, cid):
        asked.append((cid, state.world))
        if sum(1 for v in owners.values() if v == state.player.name) >= content.config.cap:
            return "名下滿了"
        return "陣營不合" if content.characters[cid].side_now not in (None, state.player.faction) else None

    def try_recruit(cid, who, cap=None):
        if cid in owners:
            return False
        owners[cid] = who
        return True

    roster = NS(_capped=lambda content: {"cap": content.config.cap}, owned_by=lambda world, cid: owners.get(cid),
                _seed_starting_skills=lambda world, cid, ch: None, on=lambda content: content.config.on, recruit_problem=problem,
                historical_closed=lambda state, content, cid: state.world is season and content.config.closed)
    team = NS(add_to_team=lambda state, cid: state.player.team.append(cid) or [])
    monkeypatch.setattr(stage, "importlib", NS(import_module=lambda n: {"tianxia.roster": roster, "tianxia.team": team}[n]))
    figures = {"guanyu": NS(recruitable=True, side=None, side_now="guan"), "zhangjiao": NS(recruitable=True, side="guan", side_now="huang"),
               "hermit": NS(recruitable=True, side=None, side_now=None)}
    st = NS(player=NS(name="沈浪", faction="huang", team=[]), world="存檔上的")
    saved = []
    chars = NS(load=lambda name: st, save=saved.append)
    world = NS(try_recruit=try_recruit, get_season=lambda: season)
    content = NS(characters=figures, config=NS(cap=1, on=True, closed=True))
    why = []
    assert stage.mate(chars, content, world, "沈浪", why=why) == "zhangjiao", "關羽此刻歸官軍（side_in）擋掉；張角存檔寫官軍、此刻歸黃巾，照真的檢查收"
    assert why == ["refused guanyu", "closed zhangjiao"] and st.player.team == ["zhangjiao"] and saved == [st]
    assert asked == [("guanyu", season), ("zhangjiao", season)] and st.world == "存檔上的", "檢查讀這一季，問完放回原狀"
    why.clear()
    assert stage.mate(chars, content, world, "沈浪", why=why) is None, "名下滿了：每一位都擋"
    assert why == ["refused guanyu", "refused zhangjiao", "refused hermit"] and saved == [st] and owners == {"zhangjiao": "沈浪"}, "不寫"
    # roster.on 關著（同 roster.recruit 不問 recruit_problem）：照舊比存檔的陣營
    owners.clear()
    asked.clear()
    assert stage.mate(chars, NS(characters=figures, config=NS(cap=3, on=False, closed=False)), world, "沈浪") == "guanyu"
    assert asked == []
    # 第 288 批：檢查丟例外也放回這一季以前的 st.world、不存檔（取代第 285 批對 main.mjs 原文比字串的那一行）
    owners.clear()
    saved.clear()

    def boom(state, content, world, cid):
        raise RuntimeError("檢查壞了")

    monkeypatch.setattr(roster, "recruit_problem", boom)
    with pytest.raises(RuntimeError):
        stage.mate(chars, content, world, "沈浪")
    assert st.world == "存檔上的" and saved == [] and owners == {}


def test_stage_divine_originals_leaves_out_what_divine_owner_does(monkeypatch):
    # 第 285 批：哪幾件算，問 titles 的 divine_owner（原品、有秘方、名字沒有「無名」），一件一件當成身上唯一的那一件問，不自己抄條件
    from types import SimpleNamespace as NS

    stage = _load("stage_lib")
    named, unnamed, plain, worn = (NS(id="兵:2", name="青霜", original=True, secret="s"), NS(id="兵:4", name="無名劍", original=True, secret="s"),
                                   NS(id="兵:3", name="鐵刀", original=False, secret=None), NS(id="兵:1", name="裂岳", original=True, secret="s"))
    p = NS(weapon=worn, armor=None, rack=[named, unnamed, plain], held_gear=[])
    asked = []

    def owner(state):
        asked.append((state.player.weapon.id, state.player.armor))
        w = state.player.weapon
        return w.original and bool(w.secret) and "無名" not in w.name

    fs = NS(owned_gear=lambda pl: [pl.weapon, *pl.rack])
    monkeypatch.setattr(stage, "importlib", NS(import_module=lambda n: {"tianxia.forge_secrets": fs, "tianxia.features.titles.rules": NS(divine_owner=owner)}[n]))
    assert stage.divine_originals(NS(load=lambda n: NS(player=p)), None, "白飛") == ["兵:2"], "無名的排掉；戴著的不問"
    assert asked == [("兵:2", None), ("兵:4", None), ("兵:3", None)]
    # 沒有 titles 包的舊程式：照第 281 批的判斷
    monkeypatch.setattr(stage, "importlib", NS(import_module=lambda n: fs if n == "tianxia.forge_secrets" else (_ for _ in ()).throw(ImportError(n))))
    assert stage.divine_originals(NS(load=lambda n: NS(player=p)), None, "白飛") == ["兵:2", "兵:4"]


# 第 291 批：元寶拆兩種（#358）之後 give_ingots 記的是五銖，月卡、自建形象、市集只收元寶。走查先走管理者補發（coin paid），
# stage.give_paid 記的那一列要跟補發那條路寫的一樣：發五銖買不起月卡、發元寶買得起
def test_stage_give_paid_writes_the_admin_reissue_line_and_buys_the_paid_card(content):
    from test_mall import T0, _admin, _game, _rows

    from tianxia.features.mall import actions as mall_actions
    from tianxia.models import MallItem

    stage = _load("stage_lib")
    m = content.config.mall
    m.enabled, m.two_coins = True, True
    content.mall = {"card_30": MallItem(id="card_30", name="月卡", price=600, kind="card", coin="paid", effects={"card_days": 30})}
    content.config.admins = ["管理者"]
    player, other = _game(content), _game(content, "白飛")
    admin = _admin(content)

    def card(game):
        return next(i for i in mall_actions.view(game)["items"] if i["id"] == "card_30")

    stage.give_ingots(player.world, T0, ["沈浪"], 50000)
    assert (card(player)["paid"], card(player)["can"]) == (True, False), "五銖買不了只收元寶的那一格"
    stage.give_paid(player.world, T0, ["沈浪"], 600, admin="管理者", note="補儲值")
    assert card(player)["can"] is True
    mall_actions.admin_reissue(admin, "白飛", 600, "補儲值", "qa291route", coin="paid")
    mine, route = _rows(player)[0], _rows(other)[0]
    assert (mine.reason, mine.coin, mine.delta, mine.admin, mine.note) == (route.reason, route.coin, route.delta, route.admin, route.note) == (
        "reissue", "paid", 600, "管理者", "補儲值")
    assert mine.ref.startswith("admin:") and route.ref == "admin:qa291route"
    assert card(other)["can"] is True


# 第 291 批：#362 起 season21、week7 開著異聞，yw 以外的回合每次探索有機會撞見；serve.py 把兩個機率在記憶體設 0（yw 那一塊不動）
def test_serve_turns_the_strange_tale_rolls_off_outside_the_yw_round():
    text = (TOOL / "serve.py").read_text(encoding="utf-8")
    head, rest = text.split('if not YW and getattr(server.CONTENT.config, "yiwen", None) is not None:', 1)
    block = rest.split("\nif YW:", 1)[0]
    assert '("discover_chance", "rewalk_chance")' in block and "0.0" in block and "hasattr(" in block
    assert 'YW = os.environ.get("QA_ROUND") == "yw"' in head, "先定 YW 再問"
    from tianxia.core.tuning.yiwen import YiwenTuning

    assert {"discover_chance", "rewalk_chance"} <= set(YiwenTuning.model_fields)


# 第 297 批：extra 回合拍儲值。serve.py 在第一個請求之前換掉金鑰檔（KEY_FILE）、換 token 的那一支（_post_json）與單號的亂數
# （rules.secrets），用 signature 簽付款通知；名字搬家時這一條先紅（打不到假的就可能連外、讀到真金鑰）。driver.mjs 擋 xsolla.com
def test_serve_fakes_xsolla_and_the_key_file_before_the_first_request(tmp_path):
    text = (TOOL / "serve.py").read_text(encoding="utf-8")
    block = text.split("# Batch 297:", 1)[1].split("from fastapi import", 1)[0]
    for line in ("_tu_xsolla._post_json = _tu_post_json", "_tu_rules.secrets = types.SimpleNamespace(", "_tu_keys.KEY_FILE = pathlib.Path(path)",
                 "_tu_xsolla.signature(raw, TOPUP['secret'])", 'os.environ.get("QA_ROUND") == "extra"', "sys.exit(3)"):
        assert line in block, line
    assert text.index("# Batch 297:") < text.index("server.main("), "換在伺服器起來之前"
    # 第 308 批：只有整包不在才放行。包在而 import 不到（ImportError 以外也算）一律 exit 3，不再「except ImportError → _tu_keys = None」
    assert not re.search(r"except ImportError:\s*\n\s*_tu_keys = None", block)
    assert "if not _topup_there(ROOT):" in block and "does not import:" in block
    there_src = next(ast.get_source_segment(text, n) for n in ast.parse(text).body
                     if isinstance(n, ast.FunctionDef) and n.name == "_topup_there")
    import os

    space = {"os": os}
    exec(there_src, space)
    assert space["_topup_there"](str(tmp_path)) is False  # 沒有夾
    pkg = tmp_path / "tianxia" / "features" / "topup"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    assert space["_topup_there"](str(tmp_path)) is True  # 有夾有 __init__.py
    from tianxia.features.topup import keys, routes, rules, xsolla

    assert hasattr(keys, "KEY_FILE") and hasattr(rules, "secrets") and callable(rules.credited) and callable(routes.orders)
    assert callable(xsolla._post_json) and issubclass(xsolla.XsollaError, Exception)
    assert re.fullmatch(r"[0-9a-f]{40}", xsolla.signature(b"x", "y"))
    fake = tmp_path / "qa-payment.json"
    fake.write_text(json.dumps({"xsolla": {"merchant_id": 100001, "project_id": 200002, "api_key": "qa-api-key", "webhook_secret": "qa-webhook-secret"}}), encoding="utf-8")
    assert keys.read(fake) == {"merchant_id": 100001, "project_id": 200002, "api_key": "qa-api-key", "webhook_secret": "qa-webhook-secret"}, "假金鑰檔的格式還對"
    assert keys.read(tmp_path / "no-payment.json") is None
    driver = (TOOL / "driver.mjs").read_text(encoding="utf-8")
    assert '{ urlPattern: "*xsolla.com*" }' in driver and 'cdp("Fetch.failRequest"' in driver and "MAP *.xsolla.com ~NOTFOUND" in driver


# 第 298 批：yw 回合的 verdict 在記憶體放寬 fallback_max_per_path（整條路都是替身）才擺得出定論。欄位改名 /__qa/py 會丟錯（響）；
# 「設得進去、但不再影響定論」是靜的：快轉之後先讀回沈浪那一則的 verdict，不是字就記一行、不拍靠定論的四張
def test_the_yw_verdict_flow_reads_the_verdict_back_before_the_pictures():
    from tianxia.core.tuning.yiwen import YiwenTuning
    from tianxia.features.yiwen import rules as R

    assert {"fallback_max_per_path", "verdict_hours", "pending_hours", "omen_min_steps"} <= set(YiwenTuning.model_fields)
    assert R.DEPTH == 3, "verdict 設的 cap 是整條路"
    flow = (TOOL / "flows" / "yw.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    verdict = next(f for f in re.split(r'\n  \["', flow) if f.startswith('verdict"'))
    assert "t.fallback_max_per_path = R.DEPTH" in verdict
    back = verdict.index('verdictKind(((await c.api("p1", "/api/yiwen/book")).json || {}).tales, a.tid)')
    assert verdict.index('hoursTo(c, "verdict_hours")') < back < verdict.index('shoot("yw_book_dot"') < verdict.index('shoot("yw_book_verdict"')
    assert 'if (kind === "out")' in verdict[back:verdict.index('shoot("yw_book_dot"')]
    assert verdict.index('shoot("yw_book_dot_off"') < verdict.index('/api/do/yiwen_remove_tale'), "撤整則照走、排在後面"
    helper = flow.split("function verdictKind(", 1)[1].split("\n}", 1)[0]
    assert 'typeof t.verdict === "string" && t.verdict.trim()' in helper


# 第 298 批：main 回合 practice2 把一個人物收進沈浪門下（stage.mate，第 285 批起照真的招募檢查、why 記遇到什麼）；關著（五項屬性的季
# 沒有歷史人物跟人走）收進去的是玩家到不了的畫面，PM 靠 facts.mate_closed 看那一行。第 285 批那條斷言拿掉之後這段接線沒人守
# （AW 紀錄 nit）。flow 要瀏覽器、沒有假的 c，照讀 main.mjs 原文的做法：壓空白後守 stage.mate 的 why=w 被接住、接著那一句 if
# 把 startsWith("closed ") 寫成 facts.mate_closed。三樣不在同一個 if 裡（stage.mate 在 c.py 那一行），照程式守先後
def _strip_js_comments(text):
    """第 308 批：拿掉 JS 的註解再比（AX 審查：708 行前面加 `// ` 舊的比法照樣綠）。一個字一個字掃，記著現在在不在字串裡
    （'、"、` 三種，反斜線跳過下一個字）：字串外的 `/*…*/` 換成同樣多的換行，字串外的 `//` 拿掉到行尾；字串裡的 `//`、`/*` 不算註。
    不認正規表示式字面值與樣板字串裡 `${…}` 的巢狀（main.mjs practice2 那一段兩句錨點都沒有 `//`，用不到）。"""
    out, i, n, quote = [], 0, len(text), None
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "'\"`":
            quote = ch
            out.append(ch)
            i += 1
            continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append("\n" * text.count("\n", i, end))
            i = end
            continue
        if text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end < 0 else end
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _mate_closed_after_mate(text):
    """main.mjs 的原文 → practice2 裡（註解拿掉之後）有沒有先問 stage.mate、再把 closed 記成 mate_closed。"""
    text = _strip_js_comments(text.replace("\r\n", "\n"))
    flow = next((f for f in re.split(r'\n    \["', text) if f.startswith('practice2"')), "")
    flat = re.sub(r"\s+", " ", flow)
    mate = flat.find("const [mateId, mateWhy] = (await c.py(\"w = []; out = [stage.mate(chars, content, world, '沈浪', why=w), w]\"))")
    closed = flat.find('if ((mateWhy || []).some((w) => w.startsWith("closed "))) c.report.facts.mate_closed = true;')
    return 0 <= mate < closed


def test_main_practice2_still_raises_mate_closed():
    text = (TOOL / "flows" / "main.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert _mate_closed_after_mate(text)
    lines = text.split("\n")
    at = next(i for i, l in enumerate(lines) if 'some((w) => w.startsWith("closed "))) c.report.facts.mate_closed = true;' in l)
    mate_at = next(i for i, l in enumerate(lines) if "const [mateId, mateWhy] = (await c.py(" in l)
    assert mate_at < at
    commented = lines[:at] + ["// " + lines[at]] + lines[at + 1:]
    boxed = lines[:at] + ["/* " + lines[at] + " */"] + lines[at + 1:]
    gone = lines[:at] + lines[at + 1:]
    moved = lines[:mate_at] + [lines[at]] + lines[mate_at:at] + lines[at + 1:]
    for name, bad in (("commented", commented), ("boxed", boxed), ("gone", gone), ("moved", moved)):
        assert not _mate_closed_after_mate("\n".join(bad)), name


# 第 299 批：zm 回合（門派四門，Joy #349）。回合在、flow 檔在、站的四樣在這一份程式裡找得到；不是 --new 的回合（ROUND_PACKAGE 不加，
# 897 行那條寫死它）。必到的師門頁八景都在 must_reach；每一景要緊的那一步先讀回來（共同規矩 3）：拍之前的 py 讀回寫在同一個 flow 裡、排在 shoot 前面
def test_the_zm_round_walks_the_four_sects():
    gate = _load("gate")
    assert "zm" in gate.ROUNDS and (TOOL / "flows" / "zm.mjs").exists()
    assert "zm" not in gate.ROUND_PACKAGE
    assert gate.round_cannot_walk(str(ROOT), "zm") is None
    rows = (TOOL / "must_reach.txt").read_text(encoding="utf-8").splitlines()
    must = {line.split(":", 1)[1] for line in rows if line.startswith("zm:")}
    assert {"zm_hall_lit", "zm_hall_flags", "zm_qingyi_wait", "zm_qingyi_listed", "zm_duhua", "zm_ordained", "zm_seal", "zm_traitor_page"} <= must
    flow = (TOOL / "flows" / "zm.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert must <= set(re.findall(r'"(zm_[a-z_]+)"', flow))
    for back, shot in (("hall}.flags === 3", '"zm_hall_flags"'), ("waiting.includes(\"見利忘義\")", '"zm_qingyi_wait"'),
                       ("any(v.listed_at is not None", '"zm_qingyi_listed"'), ('ord[0] === "baima" && ord[1] > 0', '"zm_ordained"'),
                       ('vow.includes("破戒")', '"zm_seal"'), ('traitor[1] === "lulin"', '"zm_traitor_page"')):
        assert flow.index(back) < flow.rindex(shot), shot  # 最後一次出現是拍的那一行（前面的是 miss 的那一行）
    # 換掉的判定與調過的數字都放回（try/finally）
    assert "await c.py(UNRIG)" in flow and "z.duhua_full = server._qa_full" in flow and "getattr(server, '_qa_tomb', z.tomb_days)" in flow
    # 第 308 批：註冊上限拉高之前記下原值，註冊那一圈之後在 finally 放回、讀回對不上記一行
    reg = flow.index("server._qa_reg = server.REGISTER_LIMIT")
    back = flow.index("server.REGISTER_LIMIT = server._qa_reg")
    assert reg < flow.index("for (const [w, l, n, s] of ACCOUNTS)") < flow.index("} finally {", reg) < back
    assert flow.index("zm: REGISTER_LIMIT not put back", back) > back


# 第 301 批：大勢開著（jianghu.dashi，Joy #375）眼下那張卡第一件是大勢，老石與想起師父說過排在後面。必到的兩景照新頁面走到：
# main newbie_guide_ack 按「另有 N 件」清單裡那一列的知道了（guideAck），x x_guide_shut 先按大勢的稍後、老石上了卡再收起（guideShut），
# 用完把大勢那一筆稍後從頁面的備忘拿掉。兩個都先讀回再拍。driver 的 load() 把這一份程式有的裝備圖記成試過（gearSeed，032_br_done）
def test_batch_301_guide_steps_and_gear_seed():
    common = (TOOL / "flows" / "common.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    for fn in ("guideAck", "guideShut"):
        body = common[common.index(f"export async function {fn}("):]
        body = body[:body.index("\n}\n")]
        assert body.index("until(c,") < body.index("c.shoot(name"), fn  # 讀回在拍之前
    assert 'delete m[${JSON.stringify(later)}]' in common  # 大勢的稍後放回
    main = (TOOL / "flows" / "main.mjs").read_text(encoding="utf-8")
    x = (TOOL / "flows" / "x.mjs").read_text(encoding="utf-8")
    assert 'await guideAck(c, "newbie_guide_ack")' in main and 'await guideShut(c, "x_guide_shut"' in x
    rows = set((TOOL / "must_reach.txt").read_text(encoding="utf-8").splitlines())
    assert {"main:newbie_guide_ack", "x:x_guide_shut"} <= rows
    driver = (TOOL / "driver.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    load = driver[driver.index("async function load("):]
    assert load.index("await gearSeed();") < load.index("story-ok")


# 第 302 批：經驗條（web/jianghu.js jhXpHtml，Joy #388）漲經驗那一下記在 S.jhXpFx；走查的時鐘定住（freeze），記上了就整頁都畫 grow、
# --xd、浮字，記不記得上看這一頁有沒有先畫到少的那個數。driver 每一份文件先在 Object.prototype 掛 jhXpFx（讀回 null、寫不留），
# 條永遠畫在終點。跟頁面一樣分三支程式跑：driver 的 XP_AT_REST、真的 web/state.js（真的 S）、jianghu.js 那一段，再跑 driver 每次 load()
# 問的 XP_PROBE：掛上之後漲了經驗也沒有 grow 與 --xd、寬度照漲、探針回空；沒掛照舊有、探針說沒掛；state.js 的 S 自己長出 jhXpFx，
# 探針說出來（driver 記成 FLOW 行，compare.py 當工具壞，走查 exit 2，不會兩邊一樣悄悄綠）
def test_batch_302_xp_bar_kept_at_rest():
    node = shutil.which("node")
    if not node:
        pytest.skip("no node")
    driver = (TOOL / "driver.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    rest = re.search(r"const XP_AT_REST = `(.*?)`;\n", driver).group(1)
    probe = re.search(r"const XP_PROBE = `(.*?)`;\n", driver).group(1)
    assert 'Page.addScriptToEvaluateOnNewDocument", { source: XP_AT_REST }' in driver  # 每一份文件都掛，不靠 load()
    load = driver[driver.index("async function load("):]
    assert load.index("ev(XP_PROBE)") < load.index("await gearSeed();")
    assert "report.steps.push(`FLOW xp-at-rest " in load  # FLOW 開頭：compare.py 收進 tool
    assert 's.startswith("FLOW")' in (TOOL / "compare.py").read_text(encoding="utf-8")
    state = (ROOT / "web" / "state.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert state.count("const S = {") == 1
    grown = state.replace("const S = {", "const S = { jhXpFx: null,")  # state.js 自己長出那一格
    js = (ROOT / "web" / "jianghu.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    part = js[js.index("  const JH_XP_MS"):]
    part = part[:part.index("\n  }\n", part.index("function jhXpHtml(")) + 4]
    body = ('"use strict"; const pct = (a, b) => Math.round((a * 100) / b); const esc = (s) => String(s);\n' + part +
            '\nglobalThis.out = [jhXpHtml({ name: "甲", level: 3, exp: { have: 10, need: 100 } }), jhXpHtml({ name: "甲", level: 3, exp: { have: 40, need: 100 } }),'
            ' Object.keys(S).includes("jhXpFx"), Object.prototype.hasOwnProperty.call(S, "jhXpFx")];')
    code = ('import vm from "node:vm"; const res = [];'
            f'for (const [on, st] of [[true, {json.dumps(state)}], [false, {json.dumps(state)}], [true, {json.dumps(grown)}]]) {{'
            ' const ctx = vm.createContext({ document: { title: "" }, onAdminPath: () => false });'  # state.js 頂層只碰這兩樣
            f' if (on) vm.runInContext({json.dumps(rest)}, ctx); vm.runInContext(st, ctx);'
            f' vm.runInContext({json.dumps(body)}, ctx); res.push([...ctx.out, vm.runInContext({json.dumps(probe)}, ctx)]); }}'
            ' console.log(JSON.stringify(res));')
    out = subprocess.run([node, "--input-type=module"], input=code, capture_output=True, text=True, encoding="utf-8")  # 從 stdin：state.js 放進命令列太長
    assert out.returncode == 0, out.stderr[-1500:]
    (on_first, on_second, on_keys, on_own, on_probe), (off_first, off_second, _, _, off_probe), (_, grown_second, _, _, grown_probe) = json.loads(out.stdout)
    assert "grow" not in on_second and "--xd" not in on_second and "jh-xp-up" not in on_second and "--w:40%" in on_second
    assert on_keys is False and on_own is False and on_first == off_first and on_probe == ""
    assert "jh-xp grow" in off_second and "--xd:-" in off_second  # 沒掛：漲經驗那一下照舊畫出來（守這一段 web 還是這個做法）
    assert off_probe == "no jhXpFx accessor on Object.prototype"
    assert grown_probe == "S has its own jhXpFx" and "jh-xp grow" in grown_second  # 自己那一格贏過原型：條又會長，探針攔得到


# 第 307 批：jy 回合（軍議，Joy #361～#387）。回合在、flow 檔在、站的五樣在這一份程式裡找得到；不是 --new 的回合（ROUND_PACKAGE 不加）。
# 必到的景都在 must_reach 也都在 flow 裡；每一景要緊的那一步先讀回來（手冊 AW 第 3 條），讀回寫在它最後一次 shoot 之前；調過的
# REGISTER_LIMIT 放回；快轉不按 cancel_battle（取消的時刻表決戰不進 timeline，那一場會一直停在散會了）。
# 訊號對原因：這一份程式缺 ROUND_NEEDS["jy"] 的哪一樣（比軍議包舊）→ base 缺是 SKIPPED、head 缺是 round-lost（REAL）；
# 都在而這一份設定的 junyi.enabled 關著（Joy 之後關掉，或拿 12/01～12/02 上午有包還沒開的那幾筆當 base）→ jy 回合 FLOW junyi-on、exit 2
def test_the_jy_round_walks_the_council_of_war():
    gate = _load("gate")
    assert "jy" in gate.ROUNDS and (TOOL / "flows" / "jy.mjs").exists()
    assert "jy" not in gate.ROUND_PACKAGE
    assert gate.round_cannot_walk(str(ROOT), "jy") is None
    rows = (TOOL / "must_reach.txt").read_text(encoding="utf-8").splitlines()
    must = {line.split(":", 1)[1] for line in rows if line.startswith("jy:")}
    assert {"jy_eye_call", "jy_call", "jy_away", "jy_room", "jy_formed", "jy_said_form", "jy_said_keys", "jy_record", "jy_record_away"} <= must
    flow = (TOOL / "flows" / "jy.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert must <= set(re.findall(r'"(jy_[a-z_]+)"', flow))
    for back, shot in (('${CARD}.phase === "open" && !${CARD}.inside', "jy_eye_call"), ("away.includes(J.key.p3)", "jy_away"),
                       ("inside.includes(J.key.p1)", "jy_room"), ("p[t] === f[t]", "jy_formed"), ('mine.how === "陣"', "jy_said_form"),
                       ('mine.how === "策"', "jy_said_keys"), ('mine.how !== "附"', "jy_backed"), ('mine.road !== ""', "jy_none"),
                       ("r.road === g.decided", "jy_record"), ("!k.inside && !k.away", "jy_record_late"), ("told || []).includes(J.key.p1)", "jy_journal")):
        assert flow.index(back) < flow.rindex(f'c.shoot("{shot}"'), shot
    assert "server.REGISTER_LIMIT = server._qa_jy_reg" in flow and "finally" in flow  # 調過的數字放回
    assert "/api/do/cancel_battle" not in flow


# 第 307 批：軍議與點將信照時刻表一定出現（不是機率），別的回合一快轉就撞上：serve.py 在 jy 以外的回合把 junyi.enabled 與
# figure_life.world_now_call_days 在記憶體壓掉（只這兩樣），jy 回合照設定檔原樣。欄位改名時這一條先紅
def test_serve_turns_the_council_off_outside_the_jy_round():
    text = (TOOL / "serve.py").read_text(encoding="utf-8")
    head, rest = text.split("\nif not JY:\n", 1)
    block = rest.split("\n# Batch 256", 1)[0]
    assert 'JY = os.environ.get("QA_ROUND") == "jy"' in head, "先定 JY 再問"
    assert "server.CONTENT.config.junyi.enabled = False" in block and "world_now_call_days = 0.0" in block and "hasattr(" in block
    assert "world_now =" not in block and "world_now = " not in text  # world_now 不壓
    assert text.count("junyi.enabled = False") == 1
    from tianxia.core.tuning.junyi import JunyiTuning
    from tianxia.models import FigureLifeTuning

    assert {"enabled", "open_hours", "close_hours"} <= set(JunyiTuning.model_fields)
    assert "world_now_call_days" in FigureLifeTuning.model_fields


# 第 307 批：driver 兩道探針。JY_SERVER_PROBE 在第一個 flow 之前問活的伺服器一次，JY_PAGE_PROBE 在每次 load() 的 XP_PROBE 之後問活的頁面；
# 都記成 FLOW 開頭（compare.py 當工具壞，exit 2）。訊號對原因：別的回合沒壓住 → FLOW junyi-off；jy 回合而這一份設定關著 → FLOW junyi-on；
# 這一份程式沒有軍議包（Config 沒有 junyi）什麼都不記（回合本身由 ROUND_NEEDS 擋成 SKIPPED 或 round-lost）
def test_driver_probes_the_council_both_ways():
    driver = (TOOL / "driver.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    server_probe = re.search(r"const JY_SERVER_PROBE = `(.*?)`;\n", driver, re.S).group(1)
    page_probe = re.search(r"const JY_PAGE_PROBE = `(.*?)`;\n", driver, re.S).group(1)
    assert "S.main.junyi.card" in page_probe and "world_now_call_days" in server_probe
    load = driver[driver.index("async function load("):]
    assert load.index("ev(XP_PROBE)") < load.index("ev(JY_PAGE_PROBE)") < load.index("await gearSeed();")
    assert 'jyFlow("junyi-off"' in load
    run = driver[driver.index("for (const [name, fn] of flows)") - 800:driver.index("for (const [name, fn] of flows)")]
    assert "py(JY_SERVER_PROBE)" in run and 'jyFlow("junyi-off"' in run and 'jyFlow("junyi-on"' in run
    assert "report.steps.push(`FLOW ${kind} " in driver
    # 伺服器那一道照 /__qa/py 的樣子跑得起來：有軍議包、沒有軍議包
    from types import SimpleNamespace

    for cfg, want in ((SimpleNamespace(junyi=SimpleNamespace(enabled=True), figure_life=SimpleNamespace(world_now_call_days=3.0)), {"has": True, "enabled": True, "call_days": 3.0}),
                      (SimpleNamespace(), {"has": False, "enabled": False, "call_days": 0.0})):
        g = {"content": SimpleNamespace(config=cfg), "out": None}
        exec(server_probe, g)
        assert g["out"] == want


# 第 308 批：flow 自己記的「不拍」行浮上 not_reached（只是資訊，結束碼不讀它）；FLOW 行照舊在 tool，好的走法那幾種寫法不收
def test_flow_lines_that_did_not_shoot_are_not_reached(compare, tmp_path):
    shot_none = ["yw: verdict not out (pending), the dot, the book and the verdict not shot",
                 "topup: no slow line in 100 seconds: tu_slow not shot", "zm: zm_seal not shot: no ask layer",
                 "x_peer_seal not shot: no title seal"]  # 最後一行沒有 flow 的標籤：只有「not shot」那一條規則收得到
    fine = ["yw: type 瞎說一通 -> ok", "xc crawl: 4 keys", "003_x story-ok dismissed", "x click y -> ok"]
    steps = [*shot_none, *fine, "FLOW x threw"]
    out = compare.compare(_walk(tmp_path / "a", steps=steps), _walk(tmp_path / "b", steps=steps), HOSTS)
    assert set(shot_none) <= set(out["not_reached"])
    assert not set(fine) & set(out["not_reached"])
    assert not [s for s in out["not_reached"] if s.startswith("FLOW")]
    assert any("FLOW x threw" in t for t in out["tool"]) and len(out["tool"]) == 2  # 兩邊各一行
    assert out["real"] == []
    # 只有一邊有：照舊是 steps 的 REAL
    one = compare.compare(_walk(tmp_path / "c", steps=shot_none[:1]), _walk(tmp_path / "d"), HOSTS)
    assert _classes(one) == ["steps"] and shot_none[0] in one["not_reached"]
    for s in ("jy: seat 2 not seated", "mall_buy: the other road"):
        assert compare.flow_missed(s)
    assert not compare.flow_missed("jy: seat 2 -> sent") and not compare.flow_missed("FLOW zm not shot")


# 第 308 批：x_xp_gain 是唯一拍得到「經驗 +N」的一景。driver 的 XP_LIVE 只在這一份文件拿掉存取子，XP_DROP_OWN＋XP_AT_REST 裝回
# （先刪 S 自己長出的那一格，不然探針說 S has its own jhXpFx）。跟第 302 批那一條一樣用 vm 跑真的 web/state.js 與 jianghu.js 那一段
def test_batch_308_xp_gain_scene_takes_the_accessor_off_and_puts_it_back():
    node = shutil.which("node")
    if not node:
        pytest.skip("no node")
    driver = (TOOL / "driver.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    grab = lambda name: re.search(rf"const {name} = `(.*?)`;\n", driver).group(1)  # noqa: E731
    rest, probe, live, drop = grab("XP_AT_REST"), grab("XP_PROBE"), grab("XP_LIVE"), grab("XP_DROP_OWN")
    state = (ROOT / "web" / "state.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    js = (ROOT / "web" / "jianghu.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    part = js[js.index("  const JH_XP_MS"):]
    part = part[:part.index("\n  }\n", part.index("function jhXpHtml(")) + 4]
    body = '"use strict"; const pct = (a, b) => Math.round((a * 100) / b); const esc = (s) => String(s);\n' + part
    draw = lambda n: f'jhXpHtml({{ name: "甲", level: 3, exp: {{ have: {n}, need: 100 }} }})'  # noqa: E731
    code = ('import vm from "node:vm"; const ctx = vm.createContext({ document: { title: "" }, onAdminPath: () => false }); const run = (s) => vm.runInContext(s, ctx);'
            f' run({json.dumps(rest)}); run({json.dumps(state)}); run({json.dumps(body)});'
            f' const out = [run({json.dumps(draw(10))}), run({json.dumps(live)}), run({json.dumps(draw(40))})];'
            f' run({json.dumps(drop)}); run({json.dumps(rest)}); out.push(run({json.dumps(probe)}), run({json.dumps(draw(70))}));'
            ' console.log(JSON.stringify(out));')
    out = subprocess.run([node, "--input-type=module"], input=code, capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-1500:]
    first, came_off, grown, probe_back, after = json.loads(out.stdout)
    assert "grow" not in first and came_off is True
    assert "jh-xp grow" in grown and "--xd:-" in grown and "經驗 +30" in grown
    assert probe_back == "" and "grow" not in after and "--w:70%" in after
    # driver：ctx 有三支、setView 讀 motion、motion 預設 reduce
    assert "xpLive, xpRest, setMotion" in driver and 'let motion = "reduce";' in driver
    assert '{ name: "prefers-reduced-motion", value: motion }' in driver and 'value: "reduce" }' not in driver[driver.index("async function setView("):driver.index("async function setMotion(")]
    # x.mjs 新 flow 的先後：拿掉 → 寫伺服器 → 頁面畫 → 讀回 → 拍 → finally 裡設回 reduce、寫回經驗、裝回
    x = (TOOL / "flows" / "x.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    flow = x[x.index('["x_xp", async (c) => {'):]
    order = ["await c.xpLive()", "await setExp(have + gain)", "applyMain(await api('/api/main'))", 'classList.contains("grow")',
             'await c.setMotion("no-preference")', 'c.shoot("x_xp_gain"', "} finally {", 'await c.setMotion("reduce")', "await setExp(have)",
             "await c.xpRest()", 'await c.load("/")']
    at = [0]
    for s in order:  # 一個接一個往後找（shoot 之後 try 裡也設回一次 reduce，finally 裡那一次排在 finally 之後）
        at.append(flow.index(s, at[-1]))
    assert "c.load(" not in flow[at[1]:at[6]]  # 拿掉存取子到拍完之間不換文件
    rows = (TOOL / "must_reach.txt").read_text(encoding="utf-8").split()
    assert "x:x_xp_gain" in rows


# 第 308 批：extra 的 topup 尾端拍管理頁儲值單三景；每一景要緊的那一步先讀回來，排在拍那一行之前；三景在必到
def test_batch_308_admin_order_scenes_are_read_back_first():
    text = (TOOL / "flows" / "extra.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    fn = text[text.index("async function adOrders("):]
    fn = fn[:fn.index("\n}\n")]
    for back, shot in (("listed[0] === n0 && listed[1] === n0 && aBare", 'c.shoot("tu_ad_list"'),
                       ('before[0] === "failed" && before[1] === false', 'c.shoot("tu_ad_need_note"'),
                       ('after[0] === "paid" && after[1] === true', 'c.shoot("tu_ad_credited"')):
        assert fn.index(back) < fn.index(shot), shot
    assert fn.index("!!S.admin") < fn.index('data-tab="mall"') < fn.index('ACT("topup-ad-load")')
    assert fn.index('c.shoot("tu_ad_credited"') < fn.index("const n1 = (await sent()).length")
    topup = text[text.index('["topup", async (c) => {'):text.index('["admin_six"')]
    assert topup.index("topup['use'](topup['real'])") < topup.index("await adOrders(c, sent, A, B") < topup.rindex('await c.asPlayer("p1")')
    rows = (TOOL / "must_reach.txt").read_text(encoding="utf-8").split()
    assert {"extra:tu_ad_list", "extra:tu_ad_need_note", "extra:tu_ad_credited"} <= set(rows)
