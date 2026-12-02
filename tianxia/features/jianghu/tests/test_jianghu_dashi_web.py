"""大勢（Joy 2026-12-01「凸顯大勢」；Config.jianghu.dashi）：大勢是江湖頁眼下那張卡的第一件——這一步、下一件大事、兩軍態勢；
開著時本週、章回、投靠不另排（12/02 起不另畫一條）。關著一個字都不變。假瀏覽器跑整支 app.js。"""
from __future__ import annotations

import pytest
from test_prologue_web import DRIVER as PROLOGUE_DRIVER

import webharness

pytestmark = [pytest.mark.skipif(webharness.NODE is None, reason="沒有 node，前端畫面測試略過")]
DRIVER = PROLOGUE_DRIVER.replace('wholeApp(["S", ', 'wholeApp(["S", "jhEyeItems", "jhEyeHtml", "jhSheetHtml", ', 1)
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


EYE = "return H.jhEyeHtml(m, {});"
TOP = "return H.jhEyeItems(m, {}).on[0];"


def test_dashi_is_the_first_thing_in_the_eye_card():
    """Joy 2026-12-02「為什麼不原本同一條但是大勢放最前面」：不另畫一條，大勢是眼下那張卡的第一件。"""
    html = _run(_m(), EYE)
    assert "jh-dashi" not in html and ">大勢<" in html
    assert "<b>出城看風</b>" in html  # 標題是這一步要做什麼
    assert "長社火攻・第 1 週・週三 20:00　官軍佔上風" in html and html.count("長社火攻") == 1
    assert "62" not in html and "38" not in html  # 態勢只寫一句話，不露數字
    assert 'data-act="choose" data-id="story:ch_guan_2"' in html and "去做" in html and "稍後" in html


def test_dashi_off_keeps_the_chapter_as_before():
    keys = _run(_m(on=False), "return H.jhEyeItems(m, {}).on.map((x) => x.key);")
    assert "q:ch_guan_2" in keys and not any(k.startswith("ds:") for k in keys)


def test_dashi_takes_the_chapter_and_week_into_one_item():
    letter = {"id": 7, "sender": "皇甫嵩", "kind": "來信", "text": "速來。"}
    keys = _run(_m(letter=letter), "return H.jhEyeItems(m, {}).on.map((x) => x.key);")
    assert keys == ["ds:ch_guan_2::", "l:7"]
    call = {"text": "張三邀你切磋", "options": [{"id": "peer:yes", "label": "應戰"}, {"id": "peer:no", "label": "婉拒"}]}
    keys = _run(_m(calls=[call]), "return H.jhEyeItems(m, {}).on.map((x) => x.key);")
    assert keys[:2] == ["c:peer:yes", "ds:ch_guan_2::"]  # 半小時就作廢的邀約先
    guide = {"speaker": "老石", "text": "江湖路遠，慢慢走。", "line": "", "end": False, "done": [], "key": "k"}
    assert _run(_m(guide=guide), TOP)["key"] == "ds:ch_guan_2::"  # 有一步可做：大勢在老石的話前面
    wait = {**CHAPTER, "here": False, "waiting": True}
    assert _run(_m(guide=guide, chapter=wait), TOP)["guide"]  # 只等大事：老石的話先


def test_dashi_far_step_goes_to_the_map_and_waiting_is_a_look():
    far = {**CHAPTER, "here": False, "target": {"location": "changshe", "name": "長社", "minutes": 12}}
    top = _run(_m(chapter=far, options=[]), TOP)
    assert top["btn"] == "去輿圖" and 'data-tab="map"' in top["attrs"] and top["title"] == "出城看風（長社・12 分）"
    wait = {**CHAPTER, "here": False, "waiting": True, "hint": "只等長社火攻", "live": "muster"}
    top = _run(_m(chapter=wait, options=[]), TOP)
    assert top["title"] == "長社火攻" and "集結中" in top["sub"] and "只等長社火攻" in top["sub"]
    assert top["ack"] and 'data-then="why"' in top["attrs"] and top["key"] == "ds:ch_guan_2:muster:w"


def test_dashi_for_someone_who_has_not_joined():
    free = _m(chapter=None, sides_card={**SIDES, "joined": False}, codex=None)
    on = _run(free, "return H.jhEyeItems(m, {}).on;")
    assert [x["key"] for x in on] == ["ds:free"]  # 「投靠」不另排一件
    assert on[0]["title"] == "長社火攻" and "還沒投靠哪一方" in on[0]["sub"] and 'data-sheet="sides"' in on[0]["attrs"]
    assert "sides" in _run({**free, "jianghu": {"on": True}}, "return H.jhEyeItems(m, {}).on.map((x) => x.key);")


def test_strip_on_puts_figures_and_orders_before_side_systems():
    """大勢開著：人物的信排在月卡、名聲前面；關著照原本的先後（月卡在手上的線前面）。"""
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
    assert "先投一方" not in join and "本週" not in join  # 投靠那一步「大勢」那一件已經有
