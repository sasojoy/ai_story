"""軍議的畫面（web/junyi.js）：江湖頁眼下那一件與點開的那一層照階段換（議帖、帳內、開過口、議事錄）。假瀏覽器跑整支 app.js。"""
from __future__ import annotations

import pytest
from test_prologue_web import DRIVER as PROLOGUE_DRIVER

import webharness

pytestmark = [pytest.mark.skipif(webharness.NODE is None, reason="沒有 node，前端畫面測試略過")]
DRIVER = PROLOGUE_DRIVER.replace('wholeApp(["S", ', 'wholeApp(["S", "junyiEyeItem", "junyiSheetHtml", "jhSheetHtml", ', 1)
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
