"""大勢那一條（Joy 2026-12-01「凸顯大勢」；Config.jianghu.dashi）：江湖頁大圖底下固定一條——下一件大事、兩軍態勢、章回這一步；
開著時本週與章回不再排進眼下。關著一個字都不變。假瀏覽器跑整支 app.js。"""
from __future__ import annotations

import pytest
from test_prologue_web import DRIVER as PROLOGUE_DRIVER

import webharness

pytestmark = [pytest.mark.skipif(webharness.NODE is None, reason="沒有 node，前端畫面測試略過")]
DRIVER = PROLOGUE_DRIVER.replace('wholeApp(["S", ', 'wholeApp(["S", "jhDashiHtml", "jhEyeItems", "jhEyeHtml", "jhSheetHtml", ', 1)
CHAPTER = {"line": "ch_guan_2", "no": "二", "title": "長社火攻", "side": "guan", "hint": "出城看風", "waiting": False, "scene": False, "here": True,
           "beat": "長社火攻", "at": "第 1 週・週三 20:00", "live": None, "sway": "官軍已有 3 人做成", "target": None}
SIDES = {"joined": True, "cols": [{"id": "guan", "name": "官軍"}, {"id": "huang", "name": "黃巾"}]}
TRACK = [{"line": "ch_guan_2", "kind": "章回", "title": "長社火攻", "what": "出城看風", "left": "", "key": "ch_guan_2"}]
STORY = {"id": "story:ch_guan_2", "label": "未了之事", "enabled": True}


def _m(on=True, chapter=CHAPTER, **kw):
    week = {"label": "本週", "when": "第 1 週", "theme": "黃巾勢大", "sides": {"guan": 62, "huang": 38}, "steps": [], "next": "長社火攻・第 1 週・週三 20:00"}
    if chapter is not None:
        week["chapter"] = chapter
    m = {"jianghu": {"on": True, **({"dashi": True} if on else {})}, "week_card": week, "sides_card": SIDES, "options": [STORY], "status": {},
         "codex": {"track": TRACK}}
    m.update(kw)
    return m


def _run(m, script):
    return webharness.run(DRIVER, {"m": m, "script": script, "S": {}, "menxia": None, "stored": {}, "responses": {}})


def test_strip_shows_beat_tug_and_chapter_step():
    html = _run(_m(), "return H.jhDashiHtml(m);")
    assert 'class="jh-dashi side-guan"' in html and ">大勢<" in html
    assert "<b>長社火攻</b>" in html and "第 1 週・週三 20:00" in html
    assert "官軍佔上風" in html  # 態勢只寫一句話，不露數字
    assert "62" not in html and "38" not in html
    assert "<b>出城看風</b>" in html and "<small>第二回</small>" in html  # 這一步寫大的；回目跟上面那件大事同名，不寫第二次
    assert html.count("長社火攻") == 1
    other = _run(_m(chapter={**CHAPTER, "title": "投軍長社"}), "return H.jhDashiHtml(m);")
    assert "<small>第二回　投軍長社</small>" in other
    assert 'data-act="choose" data-id="story:ch_guan_2"' in html and "去做" in html
    assert 'data-act="cx-tk-why"' in html  # 點那一行拉起「這一季在打什麼」


def test_strip_off_is_empty_and_eye_keeps_the_chapter():
    assert _run(_m(on=False), "return H.jhDashiHtml(m);") == ""
    eye = _run(_m(on=False), 'H.S.jhSheet = "eye"; return H.jhEyeHtml(m, {}) + H.jhSheetHtml(m, {});')
    assert "長社火攻" in eye


def test_strip_on_takes_the_chapter_and_week_out_of_the_eye():
    letter = {"id": 7, "sender": "皇甫嵩", "kind": "來信", "text": "速來。"}
    eye = _run(_m(letter=letter), 'H.S.jhSheet = "eye"; return H.jhEyeHtml(m, {}) + H.jhSheetHtml(m, {});')
    assert "皇甫嵩來信" in eye and "長社火攻" not in eye and "黃巾勢大" not in eye and "另有" not in eye


def test_strip_far_step_goes_to_the_map_and_waiting_has_no_button():
    far = {**CHAPTER, "here": False, "target": {"location": "changshe", "name": "長社", "minutes": 12}}
    html = _run(_m(chapter=far, options=[]), "return H.jhDashiHtml(m);")
    assert "去輿圖" in html and 'data-tab="map"' in html and "（長社・12 分）" in html
    wait = {**CHAPTER, "here": False, "waiting": True, "hint": "只等長社火攻", "live": "muster"}
    html = _run(_m(chapter=wait, options=[]), "return H.jhDashiHtml(m);")
    assert "jh-ds-go" not in html and "集結中" in html and "下一步" not in html


def test_strip_for_someone_who_has_not_joined():
    html = _run(_m(chapter=None, sides_card={**SIDES, "joined": False}), "return H.jhDashiHtml(m);")
    assert "<b>長社火攻</b>" in html and "第 1 週・週三 20:00" in html and 'data-sheet="sides"' in html


def test_strip_on_puts_figures_and_orders_before_side_systems():
    """大勢那一條開著：人物的信排在月卡、名聲前面；關著照原本的先後（月卡在手上的線前面）。"""
    letter = {"id": 7, "sender": "皇甫嵩", "kind": "來信", "text": "速來。"}
    track = [{"line": "odd_1", "kind": "奇事", "title": "井底的聲音", "what": "去井邊", "left": "", "key": "odd_1"}]
    kw = dict(letter=letter, codex={"track": track}, mall={"daily": {"silver": 100}}, chapter=None,
              options=[{"id": "story:odd_1", "label": "未了之事", "enabled": True}])
    script = "return H.jhEyeItems(m, { daily: true }).on.map((x) => x.key);"
    on = _run(_m(**kw), script)
    assert on.index("l:7") < on.index("q:odd_1") < on.index("daily")
    off = _run(_m(on=False, **kw), script)
    assert off.index("daily") < off.index("q:odd_1")


WEEK_PART = {"key": "week", "name": "本週", "seal": "週", "html": "<section></section>", "line": "", "now": 1}
NEWBIE = {"kind": "newbie", "text": "升到第 5 級", "i": 2, "reward": "回體丹 +1"}


def _week(m, *steps):
    m["week_card"]["steps"] = list(steps)
    return m


def test_the_week_slot_is_written_as_the_thing_itself():
    """Joy 2026-12-02「大勢跟本週兩條……甚至重複」：要事裡「本週」那一格照那件事本身寫，頁上不出現「本週」兩個字。"""
    script = 'H.S.jhSheet = "eye"; return H.jhEyeHtml(m, { parts: [WEEK] }) + H.jhSheetHtml(m, { parts: [WEEK] });'.replace("WEEK", __import__("json").dumps(WEEK_PART, ensure_ascii=False))
    eye = _run(_week(_m(), NEWBIE), script)
    assert "本週" not in eye and ">目標<" in eye and "升到第 5 級" in eye and "回體丹 +1" in eye
    assert 'data-act="newbie-go" data-i="2"' in eye and "去做" in eye
    join = _run(_week(_m(), {"kind": "join", "text": "先投一方：官軍在長社。"}), script)
    assert "先投一方" not in join and "本週" not in join  # 投靠那一步大勢那一條已經有


def test_strip_on_says_each_thing_once():
    free = _m(chapter=None, sides_card={**SIDES, "joined": False}, codex=None)
    keys = _run(free, "return H.jhEyeItems(m, {}).on.map((x) => x.key);")
    assert "sides" not in keys  # 「看三方」在大勢那一條上
    assert "sides" in _run({**free, "jianghu": {"on": True}}, "return H.jhEyeItems(m, {}).on.map((x) => x.key);")
    sheet = _run(_m(), 'H.S.jhSheet = "eye"; return H.jhSheetHtml(m, {});')
    assert "cx-tk-why" not in sheet and "cx-tug" not in sheet  # 兩軍態勢與「這一季在打什麼」只在那一條上
    assert "cx-tk-why" in _run(_m(on=False), 'H.S.jhSheet = "eye"; return H.jhSheetHtml(m, {});')
