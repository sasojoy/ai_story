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
    assert "第二回" in html and "下一步：出城看風" in html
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
