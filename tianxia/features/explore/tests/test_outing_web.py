"""走一趟的網頁（web/outing.js；企劃者 2026-10-29～30）：探索那一格點開的段數選單、結算卡的帳、一段的那一行。
動畫本身靠實機看（畫布在 node 裡畫不出來）；這裡只驗吐出來的字。"""
from __future__ import annotations

import pytest
import webharness

pytestmark = pytest.mark.skipif(webharness.NODE is None, reason="沒有 node")

DRIVER = r"""
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const code = ["OUTING_CLOSE", "OUTING_AGAIN", "OUTING_SAY_HEAD", "OUTING_SAY_OWN", "OUTING_SAY_INK", "OUTING_SAY_BUY", "OUTING_SAID", "OUTING_HERE", "OUTING_POINT_GO", "OUTING_POINT_HEAD"].map(konst).join("\n")
  + fn("outingPickerHtml") + fn("outingSum") + fn("outingResultHtml") + fn("outingLedgerHtml") + fn("outingSayHtml") + fn("outingPeopleHtml") + fn("outingPointHtml") + fn("outingStrongerHtml");
const H = new Function("esc", code + "\nreturn { outingPickerHtml, outingSum, outingResultHtml, outingLedgerHtml };")(esc);
finish({ picker: H.outingPickerHtml(input.m), result: H.outingResultHtml(input.trip), ledger: H.outingLedgerHtml(input.ledger),
  extra: (input.more || []).map((t) => H.outingResultHtml(t)) });
"""

PICKER = {"picker": [{"n": 1, "stamina": 6, "ok": True}, {"n": 3, "stamina": 18, "ok": True}, {"n": 5, "stamina": 30, "ok": False}],
          "note": "走得越遠，越容易碰上稀有的東西。", "trip": None}
TRIP = {"place": "潁川郊野", "total": 3, "done": 3, "end": "done", "title": "走完一趟", "end_line": "", "beats": [
    {"kind": "material", "text": "撿到驚羽。", "ledger": "得：驚羽 ×1", "rare": False},
    {"kind": "encounter", "text": "打散了。", "ledger": "得：驚羽 ×1、銀兩 +5　失：氣血 -6", "rare": False},
    {"kind": "material", "text": "撿到玄鋼骨。", "ledger": "得：玄鋼骨 ×1　失：氣血 -6", "rare": True},
]}


def _run(ledger: str = "得：驚羽 ×1　失：氣血 -6", more=()):
    return webharness.run(DRIVER, {"m": {"outing": PICKER}, "trip": TRIP, "ledger": ledger, "more": list(more)})


def test_the_picker_offers_one_three_five_without_the_multiplier():
    """Joy 10/30「不用顯示倍率，有顯示多段的時候越容易獲得更好獎勵的資訊就夠了」：一、三、五段，體力不夠的那一顆灰，不寫倍數。"""
    html = _run()["picker"]
    assert html.count('data-act="outing-go"') == 3
    assert 'data-n="5" disabled' in html and 'data-n="3" ' in html
    assert "走得越遠，越容易碰上稀有的東西。" in html
    assert "×1.2" not in html and "×1.5" not in html and "倍" not in html


def test_the_result_adds_up_the_segments():
    html = _run()["result"]
    assert "驚羽 ×2" in html and "銀兩 +5" in html and "氣血 -12" in html
    assert '<span class="oc rare">玄鋼骨 ×1</span>' in html  # 稀有的素材亮金
    assert "走完一趟</b>・3 段" in html


def test_the_result_counts_the_settled_events_and_the_stamina():
    """Joy 10/31：選完那件事的得失（after）與一路走掉的體力也加進結算卡。"""
    trip = dict(TRIP, beats=[dict(b, spent=6) for b in TRIP["beats"]])
    trip["beats"][1] = dict(trip["beats"][1], after="得：銀兩 +30　失：體力 -5")
    html = _run(more=[trip])["extra"][0]
    assert "銀兩 +35" in html and "體力 -23" in html


def test_a_segment_ledger_colours_gains_and_losses():
    html = _run()["ledger"]
    assert '<small class="up">得：驚羽 ×1</small>' in html and '<small class="down">失：氣血 -6</small>' in html


SAY = {**TRIP, "can_say": True, "said": "", "presets": ["溪水可飲。", "後來者保重。"], "say_max": 20, "ink": 0, "ink_item": "inscribe_ink",
       "people": ["遠方客"]}


def test_the_result_card_offers_free_lines_and_ink():
    """預設句一按就留（免費）；沒有題壁墨給去萬寶閣的鈕，有就給輸入框；此地還有誰點名字開玩家卡。"""
    no_ink, ink, said = _run(more=[SAY, {**SAY, "ink": 2}, {**SAY, "can_say": False, "said": "溪水可飲。"}])["extra"]
    assert no_ink.count('data-act="outing-say"') == 2 and 'data-act="outing-mall" data-id="inscribe_ink"' in no_ink
    assert 'id="outing-own"' not in no_ink
    assert 'id="outing-own" maxlength="20"' in ink and "手上 2 張" in ink
    assert 'data-act="outing-peer" data-name="遠方客"' in no_ink
    assert "你留下：「溪水可飲。」" in said and 'data-act="outing-say"' not in said


def test_the_result_card_shows_the_tale_without_a_keep_button():
    """Joy 10/30：每一趟都能收進行狀太多、沒價值。沒有「收進行狀」鈕；撿到稀世的東西、以弱勝強才寫一行「記進了行狀」。"""
    plain, feat = _run(more=[{**TRIP, "diary": "你在潁川郊野走了一程。"}, {**TRIP, "diary": "你在潁川郊野走了一程。", "feat_note": "這一趟記進了行狀。"}])["extra"]
    assert '<p class="outing-diary">你在潁川郊野走了一程。</p>' in plain
    assert "行狀" not in plain and "outing-keep" not in plain
    assert '<p class="outing-feat">這一趟記進了行狀。</p>' in feat


STELE_DRIVER = r"""
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const code = ["OUTING_STELE", "OUTING_STELE_N", "OUTING_STELE_ALL", "OUTING_INK_SEAL", "OUTING_INK_SEAL_LABEL"].map(konst).join("\n") + fn("outingSteleHtml") + fn("outingSteleAllHtml");
const H = new Function("esc", code + "\nreturn { outingSteleHtml, outingSteleAllHtml };")(esc);
finish({ signs: input.st.map((x) => H.outingSteleHtml(x)), all: H.outingSteleAllHtml(input.st[0]) });
"""


def test_the_stele_reads_the_ink_line_or_how_many_left_the_preset():
    """畫面上方那塊路碑（Joy 10/30）：題壁墨寫的掛名號、蓋一枚「墨」字印（要更顯眼）；預設句寫幾人留過；
    點開全部列出，題壁墨的排在最前面、蓋印。"""
    every = [{"text": "溪水可飲。", "author": "甲", "ink": False}, {"text": "橋下有魚", "author": "戊", "ink": True}]
    out = webharness.run(STELE_DRIVER, {"st": [{"text": "橋下有魚", "author": "戊", "n": 0, "ink": True, "all": every},
                                              {"text": "溪水可飲。", "author": "", "n": 3, "ink": False, "all": every}]})
    ink, preset = out["signs"]
    assert "「橋下有魚」" in ink and "——戊" in ink and 'class="ink-seal"' in ink
    assert "「溪水可飲。」" in preset and "3 人留過" in preset and "ink-seal" not in preset
    assert "此處留過的話" in out["all"]
    assert out["all"].index("橋下有魚") < out["all"].index("溪水可飲。") and '<p class="ink"><em class="ink-seal"' in out["all"]


CHOICE_DRIVER = r"""
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const code = konst("OUTING_WAIT") + fn("outingFaceHtml") + fn("outingChoiceHtml");
const H = new Function("esc", code + "\nreturn { outingChoiceHtml };")(esc);
finish({ html: H.outingChoiceHtml(input.m) });
"""


def test_a_stop_puts_the_choice_on_the_card():
    """Joy 10/30「選項應該就要在浮起來那邊吧，幹嘛多此一舉弄什麼去看看」：停下來要選的事與選項畫在走一趟的卡上，沒有「去看看」。"""
    m = {"scene": "<p><strong>狼群</strong></p><p>林中傳來一聲狼嚎。</p>", "options": [
        {"id": "choice:0", "label": "拔出兵器迎戰", "enabled": True},
        {"id": "choice:1", "label": "爬上大樹躲避", "enabled": False}]}
    html = webharness.run(CHOICE_DRIVER, {"m": m})["html"]
    assert "林中傳來一聲狼嚎。" in html
    assert 'data-act="outing-choose" data-id="choice:0" >' in html and 'data-id="choice:1" disabled' in html
    assert "去看看" not in html and 'data-act="choose"' not in html


LOOK_DRIVER = r"""
const code = ["OUTING_LOOK_SHEET"].map(konst).join("\n") + fn("outingLookUrl");
const H = new Function(code + "\nreturn { outingLookUrl };")();
const urls = input.ask.map(([look, name]) => H.outingLookUrl(look, name));
globalThis.LOOKS_VER = "7f3a";
finish({ urls, ver: H.outingLookUrl("u12", "hero_run") });
"""


def test_the_trip_wears_the_look_on_the_arena():
    """走一趟穿身上那一套（Joy 11/1「除了擂台換形象，探索那邊應該要一起換吧」）：走一趟那六張每套自己有，
    站著、挨打、跪地借擂台的；自建的由伺服器送，認不得的不載（整趟照舊畫斗笠小子）。"""
    out = webharness.run(LOOK_DRIVER, {"ask": [["moying", "hero_run"], ["moying", "hero_idle"], ["u12", "hero_kneel"],
                                               ["u12", "hero_slash"], ["../x", "hero_run"]]})
    assert out["ver"] == "/api/looks/img/u12/hero_run?v=7f3a"  # 補畫好了網址就換（main.looks_ver）
    assert out["urls"] == ["/static/img/looks/moying/hero_run.webp", "/static/img/looks/moying/hero_bare_idle.webp",
                   "/api/looks/img/u12/hero_bare_kneel", "/api/looks/img/u12/hero_slash", ""]


HURRY_DRIVER = r"""
const code = fn("outingHurry");
const one = (OW) => { let synced = 0; const hurry = new Function("OW", "outingSync", code + "\nreturn outingHurry;")(OW, () => { synced += 1; }); hurry(); return { turbo: OW.turbo, hold: OW.hold, synced }; };
finish({
  walking: one({ cur: { t: 0 }, tasks: [], turbo: false, hold: 0 }),
  holding: one({ cur: null, tasks: [], turbo: false, hold: Date.now() + 2000, holdT: setTimeout(() => {}, 5000) }),
  idle: one({ cur: null, tasks: [], turbo: false, hold: 0 }),
});
"""


def test_a_tap_on_the_scene_hurries_to_the_next_stop():
    """Joy 2026-11-03「探索的選項選完都要等 3～5 秒」：伺服器只花 0.1 秒，等的是「果」停的 2.2 秒與走路動畫。點畫面一下：
    正在走就快轉（同略過），「果」停著就不等了、直接接著走；沒在演的時候點了什麼都不做。"""
    out = webharness.run(HURRY_DRIVER, {})
    assert out["walking"] == {"turbo": True, "hold": 0, "synced": 0}
    assert out["holding"] == {"turbo": False, "hold": 0, "synced": 1}
    assert out["idle"] == {"turbo": False, "hold": 0, "synced": 0}


NOW_DRIVER = r"""
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const code = ["OUTING_AFTER", "OUTING_GO_ON"].map(konst).join("\n") + fn("outingLedgerHtml") + fn("outingNowHtml");
const H = new Function("esc", code + "\nreturn { outingNowHtml };")(esc);
finish({ html: H.outingNowHtml({ text: "你咬牙把車身頂起一尺。", after: "得：銀兩 +15" }, 2200) });
"""


def test_the_choice_turns_into_the_result_right_away():
    """Joy 2026-11-03「果出現在屏幕下面滿不明顯」「選項閃的跟等待系統回應一模一樣，以為是卡住」：選完了選項那一塊換成果這一則
    （大字、得失），底下「接著走」照停的時間填滿、點了就走（同點畫面）。"""
    html = webharness.run(NOW_DRIVER, {})["html"]
    assert "你咬牙把車身頂起一尺。" in html and "銀兩 +15" in html
    assert 'data-act="outing-tap"' in html and "接著走" in html and "animation-duration:2200ms" in html
    assert 'data-act="outing-choose"' not in html


def test_the_gather_say_watches_the_queue_until_it_is_done():
    """找素材的「自己說」（第 32 項；第二輪第 104 批從 app.js 搬進 web/explore.js）：等模型評找法時問排隊，finally 收掉。
    從 tests/server/test_server.py 搬來：改 explore.js 不挑那個大檔，留在那裡就沒有一條守門挑得到。"""
    js = webharness.app_source()
    start = js.index("async function gatherSay(")
    gather = js[start:js.index("\n  }\n", start)]
    assert "watchQueue(submitBtn, GATHER_SAY_WAIT)" in gather and "stop();" in gather.split("finally")[1]


HOLD_DRIVER = r"""
const num = (name) => `const ${name} = ${src.match(new RegExp(`const ${name} = (\\d+);`))[1]};`;
const code = ["OUTING_AFTER_HOLD", "OUTING_AFTER_PER_CHAR"].map(num).join("\n") + fn("outingHoldMs");
const H = new Function(code + "\nreturn { outingHoldMs };")();
finish({ short: H.outingHoldMs({ text: "撿到驚羽。" }), long: H.outingHoldMs({ text: "字".repeat(160) }), none: H.outingHoldMs(null),
  after: fn("outingAfter") });
"""


def test_a_long_result_is_shown_whole_and_held_long_enough_to_read():
    """Joy 2026-12-02 特殊頓悟「都斷在很莫名奇妙的地方」：「果」以前超過 80 字就切成「……」、停 5 秒就自己走。
    現在整段照寫、不切字；字長的照字數多停（短的照舊 5 秒），點一下照舊馬上走。"""
    out = webharness.run(HOLD_DRIVER, {})
    assert out["short"] == 5000 and out["none"] == 5000
    assert out["long"] > 5000 * 2
    assert "slice(" not in out["after"] and "……" not in out["after"]


ROUTE_DRIVER = r"""
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const code = ["OUTING_ROUTE", "OUTING_ROUTE_GROW"].map(konst).join("\n") + fn("outingRoutine") + fn("outingRouteHtml") + fn("outingSum") + fn("outingLedgerHtml");
const H = new Function("esc", code + "\nreturn { outingRoutine, outingRouteHtml };")(esc);
finish({ routine: input.beats.map((b) => H.outingRoutine(b, false)), html: H.outingRouteHtml(input.beats.filter((b) => H.outingRoutine(b, false))) });
"""

ROUTE = [
    {"kind": "material", "text": "撿到柳絲綿。", "ledger": "得：柳絲綿 ×1", "rare": False, "won": None, "stop": False, "feat": ""},
    {"kind": "encounter", "text": "打退了。", "ledger": "得：銀兩 +2、經驗 +2（每人）、【基礎拳腳】熟練 +8（第1成 8/10）　失：氣血 -2、內傷 +2",
     "rare": False, "won": True, "stop": False, "feat": ""},
    {"kind": "material", "text": "撿到柳絲綿。", "ledger": "得：柳絲綿 ×2", "rare": False, "won": None, "stop": False, "feat": ""},
    {"kind": "encounter", "text": "又打退了。", "ledger": "得：經驗 +2（每人）、【基礎拳腳】熟練 +5（第2成 3/20）　失：氣血 -3",
     "rare": False, "won": True, "stop": False, "feat": ""},
    {"kind": "material", "text": "撿到玄鋼骨。", "ledger": "得：玄鋼骨 ×1", "rare": True, "won": None, "stop": False, "feat": ""},
    {"kind": "event", "text": "碰上一樁事。", "ledger": "", "rare": False, "won": None, "stop": True, "feat": ""},
    {"kind": "encounter", "text": "以弱勝強。", "ledger": "", "rare": False, "won": True, "stop": False, "feat": "潰營悍卒"},
]


def test_plain_segments_fold_into_one_line_that_shows_the_growth():
    """Joy 2026-12-04「探索的核心應該是人物的成長」：撿一般的料、輕鬆打贏收成一行「途」，寫出一共撿了什麼、長進多少（熟練寫到第幾成）；
    稀有的料、要選的事、以弱勝強照舊自己一行。"""
    got = webharness.run(ROUTE_DRIVER, {"beats": ROUTE})
    assert got["routine"] == [True, True, True, True, False, False, False]
    html = got["html"]
    assert "沿路撿料 2 回、打發攔路的 2 撥。" in html
    assert '<small class="up">得：柳絲綿 ×3、銀兩 +2</small>' in html
    assert '<small class="down">失：氣血 -5、內傷 +2</small>' in html
    assert "<b>長進</b>經驗 +4・基礎拳腳練到第 2 成" in html


FACE_DRIVER = r"""
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const code = konst("OUTING_WAIT") + fn("outingFaceHtml") + fn("outingChoiceHtml");
const H = new Function("esc", code + "\nreturn { outingChoiceHtml };")(esc);
finish({ html: H.outingChoiceHtml(input.m) });
"""


def test_a_meet_scene_shows_his_face_and_who_he_is():
    """Joy 2026-12-04「做」：結識場面的卡上畫那個人的像、身分與一句「他是誰」；不是結識場面一個字都不多。"""
    face = {"name": "波才", "role": "黃巾・潁川渠帥", "who": "潁川黃巾的頭領。", "src": "/static/img/figures/full/bocai.webp"}
    m = {"scene": "<p>村口的粥鍋</p>", "options": [], "outing": {"trip": {"face": face}}}
    html = webharness.run(FACE_DRIVER, {"m": m})["html"]
    assert """<div class="outing-face"><i class="pic" style="background-image:url('/static/img/figures/full/bocai.webp')"></i><span><b>波才</b><small>黃巾・潁川渠帥</small><i>潁川黃巾的頭領。</i></span></div>""" in html
    m["outing"]["trip"]["face"] = dict(face, src=None)
    assert "<em>波</em>" in webharness.run(FACE_DRIVER, {"m": m})["html"]
    m["outing"]["trip"] = {}
    assert "outing-face" not in webharness.run(FACE_DRIVER, {"m": m})["html"]


def test_the_result_card_points_to_where_things_are_happening():
    """探索空段第二輪：這一處的事看完一輪、往外指的那個地方，結算卡給地名與「去那裡 ›」（照輿圖的出發走）；沒有就不畫。"""
    out = _run(more=[{**TRIP, "point": {"place": "changshe", "name": "長社"}}])
    assert "outing-point" not in out["result"]
    html = out["extra"][0]
    assert 'data-act="outing-point"' in html and 'data-dest="changshe"' in html and "長社" in html and "去那裡 ›" in html


def test_a_lost_trip_shows_how_to_get_stronger_with_buttons_only_where_there_is_somewhere_to_go():
    """Joy 2026-12-20「如果野外戰敗，應該指引玩家修煉武學或是指導獲得/合成意境」：負傷退回的結算卡多一塊「怎麼變強」，
    一條一句話，有地方可去的那一條多一顆鈕（data-go 照伺服器給的）；沒有 stronger 一個字都不多。"""
    st = {"head": "怎麼變強", "lines": [
        {"say": "「風」還沒裝上。裝進【基礎拳腳】的空槽，下一仗就用得上。", "go": "ins:feng", "label": "去裝上"},
        {"say": "這一仗沒白挨。", "go": "", "label": ""}]}
    out = _run(more=[{**TRIP, "end": "lost", "title": "負傷退回", "stronger": st}])
    assert "outing-stronger" not in out["result"]
    html = out["extra"][0]
    assert '<div class="outing-stronger"><b>怎麼變強</b>' in html
    assert '<button class="btn small" data-act="outing-stronger" data-go="ins:feng">去裝上 ›</button>' in html
    assert html.count('data-act="outing-stronger"') == 1 and "這一仗沒白挨。" in html


GO_DRIVER = r"""
const S = { tab: "jianghu" }, log = [];
const goTab = async (t) => { S.tab = t; S.insOpen = null; S.artOpen = null; log.push("tab:" + t); };
const renderPage = () => log.push("render");
const choose = async (el, id) => log.push("choose:" + id);
const document = { querySelector: () => null, createElement: () => ({}) };
const CSS = { escape: (s) => s };
const code = fn("outingStrongerGo");
const H = new Function("S", "goTab", "renderPage", "choose", "document", "CSS", code + "\nreturn { outingStrongerGo };")(S, goTab, renderPage, choose, document, CSS);
(async () => {
const out = [];
for (const go of input.gos) {
  log.length = 0;
  await H.outingStrongerGo(go);
  out.push({ tab: S.tab, heroTab: S.heroTab || null, insOpen: S.insOpen || null, artOpen: S.artOpen || null,
    pdrawer: S.pdrawer || null, forgeSel: S.forgeSel || null, createOpen: !!S.createOpen, log: [...log] });
  for (const k of ["heroTab", "insOpen", "artOpen", "pdrawer", "forgeSel", "createOpen"]) delete S[k];
}
finish(out);
})();
"""


def test_the_stronger_buttons_land_on_the_last_layer():
    """鈕帶到最後那一層（Joy 11/12「事情不要做一半」）：意境那一張卡（上面有「裝進…」）、功法庫那一門（上面有「改練」）、
    身上那一門、煉製爐裡已經放好兩個、自創、這裡教的那一門。"""
    gos = ["ins:feng", "lib:menke_jian", "worn:武學", "forge:feng+huo", "create", "opt:learn:menke_jian"]
    ins, lib, worn, forge, create, learn = webharness.run(GO_DRIVER, {"gos": gos})
    assert (ins["tab"], ins["heroTab"], ins["insOpen"]) == ("practice", "arts", "feng")
    assert (lib["tab"], lib["heroTab"], lib["artOpen"]) == ("practice", "arts", "menke_jian")
    assert worn["pdrawer"] == {"t": "worn", "key": "武學"}
    assert forge["tab"] == "craft" and forge["forgeSel"] == [{"type": "ins", "id": "feng"}, {"type": "ins", "id": "huo"}]
    assert create["createOpen"] and create["tab"] == "practice"
    assert learn["log"] == ["choose:learn:menke_jian"]
