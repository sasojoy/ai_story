"""軍議的畫面（web/junyi.js）：江湖頁眼下那一件與點開的那一層照階段換（議帖、帳內、開過口、議事錄）。假瀏覽器跑整支 app.js。"""
from __future__ import annotations

import pytest
from test_prologue_web import DRIVER as PROLOGUE_DRIVER

import webharness

pytestmark = [pytest.mark.skipif(webharness.NODE is None, reason="沒有 node，前端畫面測試略過")]
DRIVER = PROLOGUE_DRIVER.replace('wholeApp(["S", ', 'wholeApp(["S", "junyiEyeItem", "junyiSheetHtml", "jhSheetHtml", "junyiClick", "junyiChange", ', 1)
ROADS = [{"id": "chuqi", "name": "出奇", "hint": ""}, {"id": "jianshou", "name": "堅守", "hint": ""}, {"id": "anmin", "name": "安民", "hint": ""}]
MEN = [{"name": "馬校尉", "role": "校尉", "line": "一把火的事。", "road": "chuqi"}, {"name": "杜參軍", "role": "參軍", "line": "兵少不可輕出。", "road": "jianshou"},
       {"name": "陳主簿", "role": "主簿", "line": "先申軍紀。", "road": "anmin"}, {"name": "倉曹老錢", "role": "倉曹", "line": "糧還夠吃十二日。", "road": ""}]
BASE = {"id": "changshe", "title": "長社軍議", "venue": "中軍帳", "host": "皇甫嵩", "host_id": "huangfusong", "phase": "open",
        "none_label": "末將無異議", "leave_label": "告假", "chars": 60, "call": "今夜酉時，中軍帳議事。", "call_note": "小卒在帳外等回話。",
        "closes": "第 1 週・週六 18:00", "inside": False, "away": False, "roads": ROADS, "mine": None}
TENT = {**BASE, "inside": True, "outside": {"who": "杜參軍", "line": "將軍這兩夜沒合眼。"}, "ask": "這一仗，怎麼打？", "colleagues": MEN}
CALL_OPTS = [{"id": "junyi:go", "label": "長社軍議・赴會", "enabled": True}, {"id": "junyi:skip", "label": "長社軍議・告假", "enabled": True}]
TENT_OPTS = [{"id": f"junyi:back:{r['id']}", "label": "x", "enabled": True} for r in ROADS] + [{"id": "junyi:none", "label": "x", "enabled": True}]


def _run(card, script, options=()):
    m = {"jianghu": {"on": True}, "junyi": {"card": card}, "options": list(options), "status": {}}
    return webharness.run(DRIVER, {"m": m, "script": script, "S": {}, "menxia": None, "stored": {}, "responses": {}})


SHEET = "return H.junyiSheetHtml(m);"
EYE = "return H.junyiEyeItem(m);"


def test_no_card_draws_nothing():
    m = {"jianghu": {"on": True}, "options": [], "status": {}}
    out = webharness.run(DRIVER, {"m": m, "script": "return [H.junyiEyeItem(m), H.junyiSheetHtml(m)];", "S": {}, "menxia": None, "stored": {}, "responses": {}})
    assert out == [None, ""]


def test_the_call_offers_go_and_leave():
    html = _run(BASE, SHEET, CALL_OPTS)
    assert "議帖" in html and "今夜酉時，中軍帳議事。" in html and "週六 18:00 散會" in html
    assert 'data-id="junyi:go"' in html and 'data-id="junyi:skip"' in html and "jy-speak" not in html
    eye = _run(BASE, EYE, CALL_OPTS)
    assert eye["seal"] == "軍議" and eye["btn"] == "看帖" and not eye.get("wait") and 'data-sheet="junyi"' in eye["attrs"]


def test_inside_the_tent_each_road_has_a_colleague_to_back_and_a_box_to_speak():
    html = _run(TENT, SHEET, TENT_OPTS)
    assert "將軍這兩夜沒合眼。" in html and "這一仗，怎麼打？" in html and html.count('class="jy-man"') == 4
    assert [f'data-id="junyi:back:{r}"' in html for r in ("chuqi", "jianshou", "anmin")] == [True] * 3
    assert html.count('class="jy-back"') == 3  # 只報糧的那一位沒有附議鈕
    assert 'id="jy-speak"' in html and 'maxlength="60"' in html and 'data-id="junyi:none"' in html
    assert _run(TENT, EYE, TENT_OPTS)["btn"] == "進帳"


def test_after_speaking_the_buttons_go_and_the_reply_shows():
    said = {**TENT, "mine": {"road": "chuqi", "name": "出奇", "how": "策"}, "reply": "皇甫嵩：「此計可行。」"}
    html = _run(said, SHEET)
    assert "你主張" in html and "出奇" in html and "此計可行" in html
    assert "jy-back\"" not in html and "jy-speak" not in html
    eye = _run(said, EYE)
    assert eye["wait"] is True and "散會" in eye["sub"]


def test_leave_waits_for_the_record():
    html = _run({**BASE, "away": True}, SHEET)
    assert "你告了假" in html and "junyi:go" not in html
    assert _run({**BASE, "away": True}, EYE)["wait"] is True


def test_the_record_shows_the_decision():
    done = {**TENT, "phase": "decided", "mine": {"road": "chuqi", "name": "出奇", "how": "策"}, "reply": "皇甫嵩：「此計可行。」",
            "record": {"road": "chuqi", "name": "出奇", "lines": ["中軍帳議畢。皇甫嵩定了：擇風起之夜，縱火襲營。", "採沈浪之議。", "你的話，皇甫嵩聽進去了。"]}}
    html = _run(done, SHEET)
    assert "定策" in html and "議事錄" in html and "擇風起之夜" in html and "採沈浪之議。" in html
    assert "jy-speak" not in html and "jy-men" not in html
    assert _run(done, EYE)["sub"] == "散會了，議事錄在這裡"


def test_the_jianghu_sheet_wraps_it():
    html = _run(BASE, 'H.S.jhSheet = "junyi"; return H.jhSheetHtml(m, {});', CALL_OPTS)
    assert "長社軍議" in html and "議帖" in html


# ── 會議桌（card.table）：圍桌、桌上的輿圖、擺陣 ──

TABLE = {"title": "長社形勢", "hand": "你面前擺著三枚兵符。", "anchor": "zhong",
         "tokens": [{"id": "qi", "name": "死士", "glyph": "奇"}, {"id": "zhong", "name": "中軍", "glyph": "中"}, {"id": "liang", "name": "輜重", "glyph": "糧"}],
         "spots": [{"id": "wind", "name": "上風草邊", "short": "上風", "road": "chuqi", "x": 80, "y": 25}, {"id": "rear", "name": "賊營側後", "short": "賊後", "road": "chuqi", "x": 20, "y": 12},
                   {"id": "wall", "name": "長社城頭", "short": "城頭", "road": "jianshou", "x": 50, "y": 45}, {"id": "town", "name": "城南鄉里", "short": "鄉里", "road": "anmin", "x": 74, "y": 88}],
         "forms": {"chuqi": {"qi": "wind", "zhong": "rear"}, "jianshou": {"zhong": "wall"}, "anmin": {"liang": "town"}}}
SEATED = {**TENT, "colleagues": [{**x, "id": i} for x, i in zip(MEN, ("ma", "du", "chen", "qian"))], "table": TABLE}


def _table(card, jy=None, options=TENT_OPTS, script=SHEET):
    m = {"jianghu": {"on": True}, "junyi": {"card": card}, "options": list(options), "status": {}}
    state = {"jy": {"id": "changshe", "who": "host", "hand": None, "placed": {}, "text": "", **jy}} if jy else {}
    return webharness.run(DRIVER, {"m": m, "script": script, "S": state, "menxia": None, "stored": {}, "responses": {}})


def test_the_table_seats_everyone_and_the_host_asks():
    html = _table(SEATED)
    assert html.count('data-act="jy-seat"') == 6 and 'data-who="host"' in html and 'data-who="me"' in html
    assert 'class="jy-map"' in html and html.count('data-act="jy-spot"') == 4 and html.count('data-act="jy-tok"') == 3
    assert 'class="jy-say host"' in html and "這一仗，怎麼打？" in html
    assert 'id="jy-speak"' in html and 'data-id="junyi:none"' in html and "jy-back" not in html  # 還沒點同僚：沒有附議鈕


def test_picking_a_colleague_shows_his_line_his_formation_and_a_back_button():
    html = _table(SEATED, {"who": "ma"})
    assert "一把火的事。" in html and 'data-id="junyi:back:chuqi"' in html and "馬校尉的陣" in html
    assert html.count("jy-tok ghost") + html.count(" ghost\"") >= 2 and 'data-act="jy-spot"' not in html  # 看別人的陣時桌上點不動
    assert 'data-id="junyi:back' not in _table(SEATED, {"who": "qian"})  # 只報糧的那一位


def test_a_token_in_hand_lights_the_spots_and_a_laid_formation_is_read_out():
    html = _table(SEATED, {"who": "me", "hand": "zhong", "placed": {"qi": "wind"}})
    assert html.count("jy-spot can") == 3 and "把「中軍」放到桌上亮著的位置。" in html  # 已經有兵符的那一格不亮
    html = _table(SEATED, {"who": "me", "placed": {"qi": "wind", "zhong": "rear"}, "text": "今夜風大"})
    assert "死士在上風草邊、中軍在賊營側後。" in html and "<strong>出奇</strong>" in html and 'value="今夜風大"' in html
    html = _table(SEATED, {"who": "me", "placed": {"qi": "wind", "zhong": "wall"}})
    assert "<strong>堅守</strong>" in html  # 一比一看主力：跟伺服器同一條規則


def test_after_laying_the_table_keeps_my_formation_and_after_the_meeting_the_hosts():
    said = {**SEATED, "mine": {"road": "chuqi", "name": "出奇", "how": "陣", "form": {"qi": "wind", "zhong": "rear"}}, "reply": "皇甫嵩：「此陣可行。」"}
    html = _table(said, options=())
    assert "你的陣" in html and "此陣可行" in html and 'data-act="jy-spot"' not in html and "jy-speak" not in html and 'data-act="jy-tok"' not in html
    done = {**said, "phase": "decided", "record": {"road": "jianshou", "name": "堅守", "lines": ["中軍帳議畢。"]}}
    html = _table(done, options=())
    assert "皇甫嵩定的陣" in html and "jy-table-stamp" in html and "中軍帳議畢。" in html


def test_tapping_a_token_then_a_spot_lays_it_and_tapping_it_again_picks_it_up():
    script = """
      H.S.main = m; H.S.tab = "none";
      const tap = (act, data) => { H.junyiClick(act, {dataset: data}).catch(() => {}); }; // 狀態在重畫之前就改好了；重畫整頁在這個殼裡畫不畫得出來不管
      tap("jy-seat", {who: "ma"});
      tap("jy-tok", {tok: "qi"});
      const picked = JSON.parse(JSON.stringify(H.S.jy));
      tap("jy-spot", {spot: "wind"});
      tap("jy-tok", {tok: "zhong"}); tap("jy-spot", {spot: "wind"});
      const swapped = JSON.parse(JSON.stringify(H.S.jy.placed));
      tap("jy-spot", {spot: "wind"});
      const lifted = JSON.parse(JSON.stringify(H.S.jy));
      tap("jy-spot", {spot: "rear"}); tap("jy-clear", {});
      H.junyiChange({target: {id: "jy-text", value: "今夜風大"}});
      return [picked, swapped, lifted, H.S.jy];
    """
    picked, swapped, lifted, end = _table(SEATED, script=script)
    assert picked["who"] == "me" and picked["hand"] == "qi"  # 拿起兵符：桌子回到自己的陣
    assert swapped == {"zhong": "wind"}  # 同一格再放一枚：原本那一枚收回
    assert lifted["placed"] == {} and lifted["hand"] == "zhong"  # 點桌上的一枚：拿回手上
    assert end["placed"] == {} and end["hand"] is None and end["text"] == "今夜風大"
