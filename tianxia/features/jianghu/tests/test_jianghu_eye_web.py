"""眼下只放能做的事（Joy 2026-11-29「眼下的事 如果其實還不能做，應該也要擺在這邊並且有紅點嗎」「就算玩家按稍後或是知道了 也是一直存在」）：
做不了的排進在等的、不上卡、不亮紅；「稍後」收三個鐘頭、「知道了」收到那件事有變化；沒有能做的不出大卡。假瀏覽器跑整支 app.js。"""
from __future__ import annotations

import json

import pytest
from test_prologue_web import DRIVER as PROLOGUE_DRIVER

import webharness

pytestmark = [pytest.mark.skipif(webharness.NODE is None, reason="沒有 node，前端畫面測試略過")]
DRIVER = PROLOGUE_DRIVER.replace('wholeApp(["S", ', 'wholeApp(["S", "jhEyeHtml", "jhSheetHtml", "jianghuClick", "difangEyeItem", ', 1)
ACTS = [{"name": "採藥", "line": "城裡缺藥。", "state": "now"}, {"name": "熬湯", "line": "", "state": "later"}, {"name": "驅疫鬼", "line": "", "state": "later"}]
GO = {"id": "difang:go", "label": "宛城時疫・赴大事（體力 15）", "enabled": True}


def _card(**kw):
    c = {"affair": "wancheng_plague", "title": "宛城時疫", "hook": "城裡起了時疫。", "region": "南陽", "place": "宛城", "art": "town",
         "status": "open", "act": 1, "acts": ACTS, "fill": 0.3, "foe": "疫鬼", "heads": 9, "mine": True, "options": [GO], "result": "", "last": "",
         "event": None, "fight": {}, "told": [], "left": 3, "daily": 3}
    c.update(kw)
    return c


def _m(card, **kw):
    m = {"difang": {"card": card}, "options": [], "status": {}}
    m.update(kw)
    return m


def _run(m, script, stored=None):
    return webharness.run(DRIVER, {"m": m, "script": script, "S": {}, "menxia": None, "stored": stored or {}, "responses": {}})


LETTER = {"id": 7, "sender": "皇甫嵩", "kind": "來信", "text": "速來。"}


def test_used_up_affair_is_waiting_not_on_the_card():
    used = _card(options=[{**GO, "enabled": False}], left=0)
    html = _run(_m(used), "return H.jhEyeHtml(m, {});")
    assert "jh-eye-go" not in html and "jh-more" not in html  # 沒有能做的：不出大卡、沒有紅的「另有」
    assert 'class="jh-eye idle"' in html and "一時風靜，且歇歇腳" in html and "在等的 1 件" in html
    sheet = _run(_m(used), 'H.S.jhSheet = "eye"; H.S.jhWait = true; return H.jhSheetHtml(m, {});')
    row = sheet.split('<div class="jh-row wait">')[1]
    assert "宛城時疫" in row and "今日已出力，明天還能再赴" in row and 'data-sheet="difang"' in row and "看進度" in row  # 照樣看得到大家的進度


def test_wait_reasons_for_the_affair():
    eye = lambda c: _run(_m(c), "return H.difangEyeItem(m);")  # noqa: E731
    assert not eye(_card()).get("wait")
    assert eye(_card(options=[{**GO, "enabled": False}], left=2))["sub"] == "體力不夠，歇一歇再赴"
    assert eye(_card(away=True))["sub"] == "人到了南陽，才出得上力"
    assert not eye(_card(options=[], event={"title": "藥鋪", "scene": "…"})).get("wait")  # 碰上了一件、還沒挑做法：能做
    strike = [{"id": f"difang:strike:{i}", "label": "x", "enabled": False} for i in range(3)]
    assert eye(_card(act=3, options=strike))["sub"] == "今天上去過了，明天再來"


def test_only_doable_others_make_the_red_more_pill():
    used = _card(options=[{**GO, "enabled": False}], left=0)
    html = _run(_m(used, letter=LETTER), "return H.jhEyeHtml(m, {});")
    assert "皇甫嵩來信" in html and 'class="jh-more quiet"' in html and "在等的 1 件" in html and "另有" not in html
    both = _run(_m(_card(), letter=LETTER), "return H.jhEyeHtml(m, {});")
    assert '<button class="jh-more" ' in both and "另有 1 件" in both


def test_later_hides_for_hours_and_survives_a_reload():
    m = _m(_card(), letter=LETTER)
    out = _run(m, """const k = H.jhEyeHtml(m, {}).match(/data-act="jh-later" data-key="([^"]+)"/)[1];
      H.jianghuClick("jh-later", { dataset: { key: k } }).catch(() => {}); // 重畫整頁在這個假頁面上會失敗：只看記號
      return { k, after: H.jhEyeHtml(m, {}), saved: T.ctx.localStorage.getItem("tianxia.jhEye") };""")
    assert out["k"] == "l:7" and "皇甫嵩來信" not in out["after"].split("jh-eye-sub")[0] and "宛城時疫" in out["after"]
    saved = json.loads(out["saved"])
    later = _run(m, "return H.jhEyeHtml(m, {});", stored={"tianxia.jhEye": out["saved"]})  # 重開頁面也還收著
    assert "皇甫嵩來信" not in later.split("jh-eye-sub")[0]
    expired = json.dumps({**saved, "l:7": 1})  # 過了時候就回來
    assert "皇甫嵩來信" in _run(m, "return H.jhEyeHtml(m, {});", stored={"tianxia.jhEye": expired}).split("jh-eye-sub")[0]
    sheet = _run(m, 'H.S.jhSheet = "eye"; return H.jhSheetHtml(m, {});', stored={"tianxia.jhEye": out["saved"]})
    assert "收起來的 1 件" in sheet and "皇甫嵩來信" in sheet  # 清單裡照樣找得到


def test_single_item_has_later_and_hiding_it_leaves_no_big_card():
    html = _run(_m(_card()), "return H.jhEyeHtml(m, {});")
    assert 'data-act="jh-later"' in html  # 只有一件也有稍後
    gone = _run(_m(_card()), "return H.jhEyeHtml(m, {});", stored={"tianxia.jhEye": json.dumps({"df:wancheng_plague:1": 0})})
    assert "jh-eye-go" not in gone and "收起來的 1 件" in gone


def test_a_waiting_thing_comes_back_lit_when_it_can_be_done_again():
    """今天按了稍後，赴完三次（變成在等的）就把收起的記號清掉；明天又能赴時回到眼下。"""
    used = _card(options=[{**GO, "enabled": False}], left=0)
    stored = {"tianxia.jhEye": json.dumps({"df:wancheng_plague:1": 0})}
    saved = _run(_m(used), 'H.jhEyeHtml(m, {}); return T.ctx.localStorage.getItem("tianxia.jhEye");', stored=stored)
    assert "df:wancheng_plague:1" not in json.loads(saved)
    assert "jh-eye-go" in _run(_m(_card()), "return H.jhEyeHtml(m, {});", stored={"tianxia.jhEye": saved})


def test_week_card_is_seen_once_then_folds():
    w = {"when": "第 3 週", "label": "第 3 週", "theme": "廣宗決戰在即", "chapter": {"live": "muster"}, "sides": {"guan": 40, "huang": 55}}
    m = _m(_card(status="done", options=[]), week_card=w, codex={"track": []})
    html = _run(m, "return H.jhEyeHtml(m, {});")
    assert "廣宗決戰在即" in html and ">知道了<" in html and 'data-act="jh-ack"' in html
    out = _run(m, """const k = H.jhEyeHtml(m, {}).match(/data-act="jh-ack" data-key="([^"]+)"/)[1];
      H.jianghuClick("jh-ack", { dataset: { key: k } }).catch(() => {}); /* 假頁面重畫會失敗：只看記號 */ return H.jhEyeHtml(m, {});""")
    assert "廣宗決戰在即" not in out
    m["week_card"] = {**w, "chapter": {"live": "fight"}}  # 開打了：換了一步才再出來
    stored = _run(m, """H.jianghuClick("jh-ack", { dataset: { key: "w:第 3 週:muster" } }).catch(() => {}); /* 假頁面重畫會失敗：只看記號 */ return T.ctx.localStorage.getItem("tianxia.jhEye");""")
    assert "廣宗決戰在即" in _run(m, "return H.jhEyeHtml(m, {});", stored={"tianxia.jhEye": stored})
