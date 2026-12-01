"""異聞的網頁（web/yiwen.js，第 248 批乙版「頁邊朱批」）：假瀏覽器跑整支 app.js（test_prologue_web 那一套），直接叫畫法
（撞見卡、每一頁書、等說書人寫、收尾卡、進行中那一行、路牌）。資料照 main.yiwen.card 的形狀手寫；玩家的原話一律經 esc() 才進 HTML。"""
from __future__ import annotations

import json
import re

import pytest
from test_prologue_web import DRIVER as PROLOGUE_DRIVER

import webharness

pytestmark = pytest.mark.skipif(webharness.NODE is None, reason="沒有 node，前端畫面測試略過")
NAMES_START = 'wholeApp(["S", '
DRIVER = PROLOGUE_DRIVER.replace(NAMES_START, 'wholeApp(["S", "yiwenCard", "yiwenScene", "yiwenClose", "yiwenWait", "yiwenTrack", "ywSigns", "ywSayBox", "yiwenForm", "ywStep", "yiwenMap", "yiwenSeek", "yiwenAdminHtml", "ywVerdict", "yiwenBookEntryHtml", "yiwenHallHtml", "ywBookCard", "ywBookList", "ywBookTale", "ywBookDot", ')
BAD = '<img src=x onerror="alert(1)">&\'"{who}'


def run(script, S=None, m=None, responses=None):
    return webharness.run(DRIVER, {"m": m, "script": script, "S": S or {}, "menxia": None, "stored": {}, "responses": responses or {}})


def _js(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def _card(**over):
    card = {
        "opening": "fog_figure", "tale": 3, "title": "霧裡的身影", "place": "p", "place_name": "汝南荒野", "kind": "wild", "kind_word": "野",
        "mark": "trail", "frame": "這片荒地有人走過，草間的舊腳印還在。你踩了上去。", "hook": "前面濃霧瀰漫，隱約看到一個身影⋯",
        "walkers": 4, "depth": 1, "node": 0, "scenes": [],
        "choices": [{"i": 0, "label": "官軍", "state": "walked", "by": "陸三刀", "steps": 4},
                    {"i": 1, "label": "黃巾", "state": "locked", "by": "", "steps": 0, "note": "這條路還沒開"},
                    {"i": 2, "label": "迷路的老人", "state": "free", "by": "", "steps": 0}],
        "typed": {"state": "off", "max": 30, "tries_left": 3}, "done": False, "close": "", "gains": "",
    }
    card.update(over)
    return card


def _scene(**over):
    sc = {"node": 7, "depth": 1, "pick": "官軍", "who": "陸三刀", "zhupi": True, "zhupi_text": "——當初陸三刀一口咬定，那是「官軍」。",
          "echo": "你以為是官軍。", "luck": "逆", "text": ["霧裡走出一隊官軍。領頭的瞪你一眼。", "這一段說書的記不真了。"],
          "summary": "", "hidden": "", "replay": True}
    sc.update(over)
    return sc


def test_card_draws_hook_frame_and_three_picks():
    html = run(f"return H.yiwenCard({_js(_card())});")
    assert "霧裡的身影" in html and "前面濃霧瀰漫" in html and "舊腳印還在" in html and "汝南荒野" in html
    assert html.count('data-act="yw-step"') == 3 and 'class="yw-hook"' in html
    assert "你看那是什麼" in html and "點一塊路牌就走" in html
    assert 'data-act="yw-drop"' in html and 'data-act="yw-hide"' in html
    assert "自己說" not in html and "yw-say" not in html  # typed 是 off（走完、關著）：不畫那一格
    assert "全圖" not in html and "讀不通" not in html


def test_card_first_and_trail_marks():
    first = run(f"return H.yiwenCard({_js(_card(mark='first', frame='你是全服第一個撞見這件事的人。'))});")
    assert 'class="yw-seal solid">異聞<' in first and "已有" not in first and "你是全服第一個撞見這件事的人。" in first
    assert "寫下這一步" in first  # 發掘者自己的路
    trail = run(f"return H.yiwenCard({_js(_card())});")
    assert 'class="yw-seal">舊腳印<' in trail and "已有 4 人走過" in trail and "免費開" in trail


def test_zhupi_and_luck_seal():
    html = run(f"return H.yiwenScene({_js(_scene())});")
    assert 'class="yw-margin' in html and "當初一口咬定，那是" in html and "「官軍」" in html
    assert '<p class="yw-zp-tx">' in html  # 直書那一段的 class 跟路牌的 yw-zp 分開（共用時路牌也被排成直書）
    assert 'class="yw-stamp">陸三<' in html and 'class="yw-zp-name">陸三刀<' in html
    assert 'class="yw-luck"' in html and ">逆<" in html and "第一幕" in html
    assert 'aria-label="——當初陸三刀一口咬定' in html  # 伺服器那一句放在頁邊的 aria-label
    plain = run(f"return H.yiwenScene({_js(_scene(zhupi=False, zhupi_text='', depth=2))});")
    assert "你以為是官軍。" in plain and "yw-margin" not in plain and "第二幕" in plain


def test_zhupi_step_drops_echo():
    html = run(f"return H.yiwenScene({_js(_scene())});")
    assert "yw-echo" not in html and "你以為是官軍。" not in html  # 發掘者那一步只留朱批（PM 定）
    card = run(f"return H.yiwenCard({_js(_card(depth=2, node=7, scenes=[_scene()]))});")
    assert "yw-echo" not in card and "接著怎麼做" in card


def test_long_zhupi_gets_fit_class():
    def margin(pick, who="陸三刀"):
        html = run(f"return H.yiwenScene({_js(_scene(replay=False, pick=pick, who=who))});")
        return re.search(r'class="yw-margin([^"]*)"', html).group(1), html
    assert margin("一" * 10)[0] == ""  # 你說（2）＋10＝12
    assert margin("一" * 11)[0] == " yw-zp-2"
    assert margin("一" * 20)[0] == " yw-zp-2"
    assert margin("一" * 30)[0] == " yw-zp-3"
    _, long_name = margin("鵝", who="上官飛燕上官飛燕上官飛燕上官飛燕")
    assert 'class="yw-stamp">上官<' in long_name and 'class="yw-zp-name">上官飛燕上官飛燕上官飛燕上官飛燕<' in long_name


def test_choice_small_lines():
    html = run(f"return H.yiwenCard({_js(_card())});")
    assert "陸三刀走過" in html and "<strong>4<small>足跡</small></strong>" in html
    assert "這條路還沒開" in html and "沒人走過" in html and 'yw-chip free">免費開<' in html
    locked = re.search(r'<button class="yw-sign locked"[^>]*>', html).group(0)
    assert "disabled" in locked and 'data-i="1"' in locked


def test_walked_signs_first():
    choices = [{"i": 0, "label": "甲", "state": "free", "by": "", "steps": 0},
               {"i": 1, "label": "乙", "state": "walked", "by": "王五", "steps": 2},
               {"i": "zhupi", "label": "會背兵法的鵝", "state": "walked", "by": "陸三刀", "steps": 9, "typed": True},
               {"i": 3, "label": "丙", "state": "free", "by": "", "steps": 0}]
    html = run(f"return H.ywSigns({_js(_card(choices=choices))});")
    order = re.findall(r'data-i="([^"]+)"', html)
    assert order == ["zhupi", "1", "0", "3"]
    assert 'yw-sign yw-zp"' in html and "「會背兵法的鵝」" in html and "陸三刀說的" in html and "問路香" not in html
    full = [{"i": 0, "label": "官軍", "state": "walked", "by": "陸三刀", "steps": 4},
            {"i": 1, "label": "黃巾", "state": "full"}, {"i": 2, "label": "迷路的老人", "state": "full"}]
    html = run(f"return H.ywSigns({_js(_card(choices=full))});")
    assert "黃巾・迷路的老人" in html and "開完了" in html and "這一則的路都開滿了，只能走有人走過的路。" in html
    assert html.count('data-act="yw-step"') == 1
    mine = [{"i": 0, "label": "官軍", "state": "walked", "by": "陸三刀", "steps": 4}, {"i": 1, "label": "黃巾", "state": "mine"}]
    html = run(f"return H.ywSigns({_js(_card(choices=mine))});")
    assert "你開過了" in html and "這一則你已經開過一條自己的路了" in html and html.count('data-act="yw-step"') == 1


def test_wait_page_draws_ruled_dots():
    html = run(f"return H.yiwenWait({_js(_card(depth=2, node=7, scenes=[_scene()]))}, '問牠霧裡是什麼');")
    assert "第二幕" in html and 'class="yw-ruled"' in html and html.count("<i></i>") == 3
    assert "說書人正接著往下寫⋯" in html and "可能要等半分鐘，寫不成什麼都不扣。" in html
    assert "「問牠霧裡是什麼」" in html and 'yw-stamp solid">開路<' in html
    assert 'data-act="yw-open"' in html  # 上一幕收成一行


def test_card_null_draws_nothing():
    assert run("return H.yiwenCard(null);") == ""
    scenes = [_scene(), _scene(node=8, depth=2, zhupi=False, zhupi_text="", pick="跟上去", replay=False, echo="")]
    done = run(f"return H.yiwenCard({_js(_card(done=True, close='醒木一響。', choices=[], scenes=scenes))});",
               S={"ywLast": ["醒木一響。", "這一段說書的記不真了。", "銀兩 +20"]})
    assert "醒木一響。" in done and 'yw-seal solid">完<' in done and "回江湖" in done and 'data-id="yiwen:drop"' in done
    assert re.search(r'class="yw-gain"><span>銀兩 \+20</span></div>', done)  # 扣掉收場句與正文
    assert "官軍 ／ <b>跟上去</b>" in done
    assert 'data-act="yw-step"' not in done and "全圖" not in done


def test_close_card_note_only_when_you_wrote():
    """第 251 批③：收尾卡的「朱字是你開的路」只在自己寫了幕的時候畫；異聞錄還沒有（異聞四），那半句不寫。"""
    replay_only = [_scene(), _scene(node=8, depth=2, zhupi=False, zhupi_text="", pick="跟上去")]
    html = run(f"return H.yiwenClose({_js(_card(done=True, close='醒木一響。', choices=[], scenes=replay_only))});")
    assert "官軍 ／ 跟上去" in html and "你開的路" not in html and "yw-grey" not in html
    mine = [_scene(replay=False), _scene(node=8, depth=2, zhupi=False, zhupi_text="", pick="跟上去", replay=False, echo="")]
    html = run(f"return H.yiwenClose({_js(_card(done=True, close='醒木一響。', choices=[], scenes=mine))});")
    assert "<b>官軍</b>" in html and "你開的路" in html and "異聞錄" not in html


def test_track_line_title_and_scene():
    assert "異聞・〈霧裡的身影〉（第二幕）" in run(f"return H.yiwenTrack({_js(_card(scenes=[_scene()]))});")
    assert "異聞・〈霧裡的身影〉（第一幕）" in run(f"return H.yiwenTrack({_js(_card())});")
    assert "異聞・〈霧裡的身影〉（收尾）" in run(f"return H.yiwenTrack({_js(_card(done=True, scenes=[_scene()]))});")
    assert run("return H.yiwenTrack(null);") == ""


def test_player_words_are_escaped():
    card = _card(title=BAD, place_name=BAD, depth=2, close=BAD,
                 scenes=[_scene(zhupi_text=BAD, pick=BAD, who=BAD, text=[BAD])],
                 choices=[{"i": 0, "label": BAD, "state": "walked", "by": BAD, "steps": 1},
                          {"i": "zhupi", "label": BAD, "state": "walked", "by": BAD, "steps": 1, "typed": True}])
    for script in (f"return H.yiwenCard({_js(card)});", f"return H.yiwenCard({_js({**card, 'done': True})});",
                   f"return H.yiwenWait({_js(card)}, {_js(BAD)});", f"return H.yiwenTrack({_js(card)});"):
        html = run(script, S={"ywLast": [BAD + "x"]})
        assert "<img" not in html and "&lt;img" in html and "&amp;" in html
        assert 'onerror="alert' not in html and "{who}" in html  # 玩家寫的 {who} 原樣顯示，不被模板再換一次


def test_typed_box_open_spent_locked():
    open_ = run(f"return H.yiwenCard({_js(_card(typed={'state': 'open', 'max': 30, 'tries_left': 3}))});", S={"ywDraft": BAD})
    assert 'id="yw-say-form"' in open_ and 'maxlength="30"' in open_ and "就是這個" in open_ and "自己說那是什麼⋯" in open_
    assert 'type="submit"' in open_ and "<img" not in open_ and 'value="&lt;img' in open_  # 留著的字照樣跳脫
    for state in ("spent", "locked"):
        html = run(f"return H.yiwenCard({_js(_card(typed={'state': state, 'max': 30, 'tries_left': 0}))});")
        assert "這一步請從上面挑。" in html and "yw-say off" in html and "yw-say-form" not in html
    refused = run(f"return H.ywSayBox({_js(_card(typed={'state': 'open', 'max': 30, 'tries_left': 2}))});", S={"ywSayMsg": "換一句吧。"})
    assert "換一句吧。" in refused and "還能說 2 次" in refused


def test_wait_page_has_stop():
    html = run(f"return H.yiwenWait({_js(_card(depth=2, node=7, scenes=[_scene()]))}, '一隻會背兵法的鵝');")
    assert 'data-act="yw-stop"' in html and ">停<" in html and "「一隻會背兵法的鵝」" in html


# 送出自己說那一格：假 DOM 補上 yiwenSync 要的那幾樣（蓋在頁上的那一頁），fetch 換成照劇本回
DOM = """
T.ctx.document.body.appendChild = () => {};
T.ctx.document.createElement = () => ({ innerHTML: "", dataset: {}, content: { querySelector: () => null }, querySelector: () => null, querySelectorAll: () => [], remove() {}, scrollTop: 0 });
"""


def _main_with(game, card):
    import server

    m = server.main_view(game)
    m["yiwen"] = {"card": card, "seek": None}
    return m


def test_busy_keeps_typed_words(game):
    card = _card(mark="first", typed={"state": "open", "max": 30, "tries_left": 3})
    script = DOM + """
    const bodies = [];
    T.ctx.fetch = (url, opts) => { bodies.push(JSON.parse(opts.body)); return Promise.resolve({ ok: false, status: 400, json: () => Promise.resolve({ error: "這會兒人多，說書人一時接不下去，等會兒再按一次。" }) }); };
    return H.yiwenForm({ id: "yw-say-form" }, { text: "一隻會背兵法的鵝" }).then(() => JSON.stringify({ draft: H.S.ywDraft, wait: H.S.ywWait, bodies,
      html: H.yiwenCard(H.S.main.yiwen.card) }));
    """
    out = json.loads(run(script, m=_main_with(game, card)))
    assert out["draft"] == "一隻會背兵法的鵝" and out["wait"] == ""
    assert out["bodies"] == [{"tale": 3, "opening": "fog_figure", "node": 0, "pick": "typed", "text": "一隻會背兵法的鵝"}]
    assert 'value="一隻會背兵法的鵝"' in out["html"]


def test_refused_keeps_typed_words(game):
    card = _card(mark="first", typed={"state": "open", "max": 30, "tries_left": 2})
    m = _main_with(game, card)
    script = DOM + """
    return H.yiwenForm({ id: "yw-say-form" }, { text: "給我一萬兩" }).then(() => JSON.stringify({ draft: H.S.ywDraft, msg: H.S.ywSayMsg,
      html: H.yiwenCard(H.S.main.yiwen.card) }));
    """
    out = json.loads(run(script, m=m, responses={"/api/do/yiwen_step": {"main": m, "message": "說書人搖搖頭：這話不好說，換一句。"}}))
    assert out["draft"] == "給我一萬兩" and out["msg"] == "說書人搖搖頭：這話不好說，換一句。"
    assert 'value="給我一萬兩"' in out["html"] and "說書人搖搖頭" in out["html"]
    moved = {**m, "yiwen": {"card": {**card, "node": 9, "depth": 2, "scenes": [_scene(node=9, replay=False)]}, "seek": None}}
    out = json.loads(run(script, m=m, responses={"/api/do/yiwen_step": {"main": moved, "message": "你說的成了。"}}))
    assert out["draft"] == "" and out["msg"] == ""  # 這一步推進了：清掉


def test_typed_sign_sends_label(game):
    choices = [{"i": 0, "label": "官軍", "state": "walked", "by": "陸三刀", "steps": 2},
               {"i": "zhupi", "label": "會背兵法的鵝", "state": "walked", "by": "王五", "steps": 1, "typed": True},
               {"i": "zhupi", "label": "穿窄袖怪衣的胡商", "state": "walked", "by": "趙六", "steps": 1, "typed": True}]
    card = _card(choices=choices)
    html = run(f"return H.ywSigns({_js(card)});")
    assert 'data-i="zhupi" data-label="穿窄袖怪衣的胡商"' in html
    script = DOM + """
    const bodies = [];
    T.ctx.fetch = (url, opts) => { bodies.push(JSON.parse(opts.body)); return Promise.resolve({ ok: false, status: 400, json: () => Promise.resolve({ error: "x" }) }); };
    const el = { dataset: { act: "yw-step", i: "zhupi", label: "穿窄袖怪衣的胡商" }, disabled: false };
    return H.ywStep(el).then(() => JSON.stringify(bodies));
    """
    bodies = json.loads(run(script, m=_main_with(game, card)))
    assert bodies == [{"tale": 3, "opening": "fog_figure", "node": 0, "pick": "zhupi", "text": "穿窄袖怪衣的胡商"}]


# ── 異聞三（第 284 批）：要香的路牌與自己說、全圖、尋異符那一條 ──

def _tree():
    a = [{"node": 1, "depth": 1, "label": "一隻會背兵法的鵝", "by": "陸三刀", "typed": True, "steps": 7},
         {"node": 2, "depth": 2, "label": "請牠背完整本兵書", "by": "陸三刀", "typed": False, "steps": 6},
         {"node": 3, "depth": 3, "label": "跟牠拜把子", "by": "陸三刀", "typed": False, "steps": 5}]
    b = [a[0], {"node": 4, "depth": 2, "label": "順著鵝眼望進霧裡", "by": "陸小滿", "typed": False, "steps": 1},
         {"node": 5, "depth": 3, "label": "等霧散了再上路", "by": "陸小滿", "typed": False, "steps": 1}]
    return {"paths": [{"leaf": 3, "label": "跟牠拜把子", "by": "陸三刀", "own": False, "first": True, "walkers": 5, "mine": True, "steps": a},
                      {"leaf": 5, "label": "等霧散了再上路", "by": "陸小滿", "own": False, "first": False, "walkers": 1, "mine": False, "steps": b}],
            "unwalked": [{"depth": 1, "labels": ["官軍", "黃巾"], "after": ""},
                         {"depth": 3, "labels": ["回他：鵝是我的兵"], "after": "請牠背完整本兵書"}]}


def test_map_cards_same_rows_and_unwalked():
    html = run(f"return H.yiwenMap({_js(_card(done=True, tree=_tree(), left={'branches': 3, 'mine': 0, 'opened': 2}))});")
    assert "走到底的路・2 條" in html and len(re.findall(r'class="yw-path( me)?"', html)) == 2
    assert 'class="yw-path me"' in html and "你走的" in html and "陸三刀走出來的路" in html and "陸小滿 開的路" in html
    assert "同上・一隻會背兵法的鵝" in html  # 第二張卡跟上一張同一步
    assert "還沒人走過的岔路" in html and "官軍・黃巾" in html and "第一步・另外的猜法" in html
    assert "第三步・接在「請牠背完整本兵書」之後" in html
    assert "還能開 3 條路" in html and "你在這一則已經開過自己的路" in html and "問路香" not in html
    yours = run(f"return H.yiwenMap({_js(_card(done=True, tree=_tree(), left={'branches': 3, 'mine': 1, 'opened': 2}))});")
    assert "你還能在這一則開一條自己的路" in yours
    full = run(f"return H.yiwenMap({_js(_card(done=True, tree=_tree(), left={'branches': 0, 'mine': 1, 'opened': 5}))});")
    assert "這一則的路都開滿了" in full


def test_map_entry_only_on_close_card_with_tree():
    done = _card(done=True, close="霧散了。", scenes=[_scene()])
    assert "看這一則的全圖" not in run(f"return H.yiwenCard({_js(done)});")
    assert 'data-act="yw-map"' in run(f"return H.yiwenCard({_js({**done, 'tree': _tree()})});")


def test_map_escapes_player_words():
    tree = _tree()
    tree["paths"][0]["steps"][0]["label"] = BAD
    tree["unwalked"][1]["after"] = BAD
    html = run(f"return H.yiwenMap({_js(_card(done=True, tree=tree, left={'branches': 1, 'mine': 1}))});")
    assert "<img" not in html and "&lt;img" in html


def test_free_sign_sends_without_asking(game):
    """拿掉問路香之後按沒人走過的那一顆直接送，不先問。"""
    choices = [{"i": 1, "label": "黃巾", "state": "free", "by": "", "steps": 0}]
    card = _card(choices=choices)
    script = DOM + """
    const bodies = [], asked = [];
    T.ctx.fetch = (url, opts) => { bodies.push(JSON.parse(opts.body)); return Promise.resolve({ ok: false, status: 400, json: () => Promise.resolve({ error: "x" }) }); };
    T.ctx.document.body.insertAdjacentHTML = (where, html) => asked.push(html);
    const el = { dataset: { act: "yw-step", i: "1" }, disabled: false };
    return H.ywStep(el).then(() => JSON.stringify({ bodies, asked }));
    """
    out = json.loads(run(script, m=_main_with(game, card)))
    assert [b.get("pick") for b in out["bodies"]] == [1] and "pay" not in out["bodies"][0] and out["asked"] == []


def test_seek_strip_only_with_charm():
    assert run("return H.yiwenSeek(null);") == ""
    on = run(f"return H.yiwenSeek({_js({'have': 2, 'on': True, 'left': 3, 'closed': False})});")
    assert "尋異符" in on and "手上 2 張" in on and "還用得上 3 張" in on
    assert re.search(r'class="yw-seg on" data-act="yw-seek" data-on="1"', on) and 'data-on="0" aria-pressed="false"' in on
    off = run(f"return H.yiwenSeek({_js({'have': 1, 'on': False, 'left': 0, 'closed': True})});")
    assert re.search(r'class="yw-seg on" data-act="yw-seek" data-on="0"', off) and "撞不見新的怪事" in off


# ── 異聞四（第 285 批）：定論框、讀不通與檢舉、管理頁清單 ──


def test_verdict_frame_double_line_and_seal():
    v = {"frame": "汝南荒野山道霧裡的身影，原是「官軍」。——陸三刀說的，此地從此這麼傳。五人走過這條路。", "omen": "這一帶的人都說，這是個好兆頭。",
         "pending": None, "none": None, "unsettled": False}
    html = run(f"return H.yiwenMap({_js(_card(done=True, tree=_tree(), left={'branches': 1, 'mine': 1}, verdict=v))});")
    assert 'class="yw-verdict"' in html and "yw-seal solid" in html and "定論" in html and "好兆頭" in html
    pending = run(f"return H.ywVerdict({_js({'frame': None, 'pending': '此地眾說紛紜。再過兩天，足跡最多的那條路成為定論。'})});")
    assert "yw-verdict pending" in pending and "眾說" in pending and "再過兩天" in pending
    bad = run(f"return H.ywVerdict({_js({'frame': BAD})});")
    assert "<img" not in bad and "&lt;img" in bad


def test_scene_report_row_and_more():
    sc = _scene(report={"done": [], "words": True})
    html = run(f"return H.yiwenScene({_js(sc)});")
    assert "這一段讀不通" in html and 'data-kind="unreadable"' in html and "檢舉這一段" not in html  # 檢舉收在「⋯」裡
    opened = run(f"return H.yiwenScene({_js(sc)});", S={"ywRep": 7})
    assert "檢舉這一段" in opened and "檢舉這一句話" in opened
    done = run(f"return H.yiwenScene({_js(_scene(report={'done': ['scene:unreadable'], 'words': False}))});", S={"ywRep": 7})
    assert "已說讀不通" in done and "disabled" in done and "檢舉這一句話" not in done
    assert "讀不通" not in run(f"return H.yiwenScene({_js(_scene())});")  # 等待頁那種沒有 report 的不畫


def test_summary_replaces_text():
    html = run(f"return H.yiwenScene({_js(_scene(text=[], summary='有人在這裡選了「官軍」，身影的事從此多了一種說法。'))});")
    assert 'class="yw-sum"' in html and "多了一種說法" in html


def test_hidden_words_on_sign_send_original():
    choices = [{"i": "zhupi", "label": "原來那句", "shown": "此處字跡漫漶，看不清了。", "state": "walked", "by": "乙", "steps": 1, "typed": True}]
    html = run(f"return H.ywSigns({_js(_card(choices=choices))});")
    assert "此處字跡漫漶" in html and 'data-label="原來那句"' in html and "「原來那句」" not in html


def test_admin_list_draws_and_escapes():
    rows = [{"node": 9, "tale": 3, "target": "words", "count": 3, "title": "霧裡的身影", "place": "汝南荒野", "season": 2, "depth": 1,
             "who": BAD, "words": BAD, "text": [BAD], "hidden": True, "removed": False, "muted": True}]
    html = run(f"return H.yiwenAdminHtml({_js(rows)});")
    assert "<img" not in html and "&lt;img" in html
    assert 'data-op="yiwen_remove_words"' in html and 'data-op="yiwen_keep"' in html and 'data-op="yiwen_remove_tale"' in html
    assert 'data-tid="3"' in html and "解開禁寫" in html and "已先遮" in html


# ── 異聞錄（第 286 批）──

def _tale_card(**over):
    t = {"tid": 3, "title": "霧裡的身影", "place_name": "潁川郊野", "kind_word": "野", "removed": False, "hook": "前面濃霧瀰漫⋯",
         "zhupi": {"who": "陸三刀", "words": "一隻會背兵法的鵝"}, "walkers": 4, "verdict": None, "none": None, "omen": None,
         "pending": "此地眾說紛紜。再過兩天，足跡最多的那條路成為定論。", "days_left": 2, "unsettled": False}
    t.update(over)
    return t


def test_book_entry_only_when_yiwen_runs_and_dot_for_fresh_verdict():
    assert run("return H.yiwenBookEntryHtml({});") == ""
    m = {"yiwen": {"card": None, "seek": None, "book": {"tales": 3, "settled": 1, "mine": [3]}}}
    html = run(f"return H.yiwenBookEntryHtml(H.S.main) + '|' + H.ywBookDot();", S={"main": m})
    assert "異聞錄" in html and "這一季 3 則・定論 1 則" in html and 'data-act="yw-book"' in html
    assert 'class="dot"' in html and html.endswith("|true")
    hall = run(f"return H.yiwenHallHtml(H.S.main);", S={"main": m})
    assert 'class="jw-hall yw-hall"' in hall and 'data-act="yw-book"' in hall
    none = {"yiwen": {"card": None, "seek": None, "book": {"tales": 0, "settled": 0, "mine": []}}}
    html = run(f"return H.yiwenBookEntryHtml(H.S.main) + '|' + H.ywBookDot();", S={"main": none})
    assert "這一季的怪事都記在這裡" in html and 'class="dot"' not in html and html.endswith("|false")


def test_book_card_pending_verdict_removed_and_escapes():
    pend = run(f"return H.ywBookCard({_js(_tale_card(complete=True, mine=False))});")
    assert "眾說" in pend and "還有2天定論" in pend and 'data-act="yw-book-tale" data-tid="3"' in pend and "4 人走過" in pend
    assert "一隻會背兵法的鵝" in pend and "—— 陸三刀 說的" in pend and "yw-verdict" not in pend
    assert "未竟" in run(f"return H.ywBookCard({_js(_tale_card(complete=False))});")
    assert "你走過" in run(f"return H.ywBookCard({_js(_tale_card(complete=True, mine=True))});")
    done = run(f"return H.ywBookCard({_js(_tale_card(verdict='潁川郊野的人都說⋯', pending=None, complete=True))});")
    assert "yw-verdict" in done and "潁川郊野的人都說" in done and "還有" not in done
    gone = run(f"return H.ywBookCard({_js(_tale_card(removed=True, removed_line='此則已撤。'))});")
    assert "此則已撤。" in gone and "yw-book-tale" not in gone and "前面濃霧" not in gone
    bad = run(f"return H.ywBookCard({_js(_tale_card(zhupi={'who': BAD, 'words': BAD}, title=BAD))});")
    assert "<img" not in bad and "&lt;img" in bad


def test_book_list_empty_order_and_past_seasons():
    now = run(f"return H.ywBookList({_js({'data': {'season': 2, 'current': True, 'tales': [], 'past': [], 'past_brief': []}})});")
    assert "這一季還沒有人撞見怪事。四處探索" in now and "往季" not in now
    tales = [_tale_card(tid=1, title="甲則", verdict="定了", pending=None), _tale_card(tid=2, title="乙則")]
    brief = [{"season": 1, "tales": 26, "settled": 19, "frame": "破祠壁上的泥臉⋯"}]
    many = run(f"return H.ywBookList({_js({'data': {'season': 2, 'current': True, 'tales': tales, 'past': [1], 'past_brief': brief}})});")
    assert many.index("乙則") < many.index("甲則")  # 定論了的排後面
    assert "2 則現世" in many and 'data-act="yw-book-season" data-season="1"' in many and "26 則現世・19 則有定論" in many and "破祠壁上的泥臉" in many
    past = run(f"return H.ywBookList({_js({'data': {'season': 1, 'current': False, 'tales': [], 'past': []}})});")
    assert "那一季沒有留下異聞。" in past and "回本季" in past


def test_book_tale_reread_only_my_steps():
    tale = {"tid": 3, "title": "霧裡的身影", "place_name": "潁川郊野", "season": 2, "removed": False, "hook": "前面濃霧瀰漫⋯",
            "verdict_frame": "潁川郊野的人都說⋯", "omen_line": None, "none": None, "pending": None, "unsettled": False,
            "tree": {"paths": [
                {"leaf": 3, "label": "跟牠拜把子", "by": "陸三刀", "own": True, "first": True, "walkers": 2, "mine": True,
                 "steps": [{"node": 1, "depth": 1, "label": "一隻鵝", "by": "陸三刀", "typed": True, "steps": 2, "text": ["那鵝昂起頭。"], "summary": ""}]},
                {"leaf": 6, "label": "悄悄走開", "by": "陸小滿", "own": False, "first": False, "walkers": 1, "mine": False,
                 "steps": [{"node": 4, "depth": 1, "label": "黃巾", "by": "陸小滿", "typed": False, "steps": 1}]}], "unwalked": []}}
    closed = run(f"return H.ywBookTale({_js(tale)});", S={"ywBook": {'open': True, 'data': {'current': True}, 'read': {}}})
    assert "定論" in closed and 'data-act="yw-book-read" data-node="1"' in closed and 'data-node="4"' not in closed
    assert "那鵝昂起頭" not in closed and "重讀這一幕" in closed and "朱色的是你走過的路" in closed
    opened = run(f"return H.ywBookTale({_js(tale)});", S={"ywBook": {'open': True, 'data': {'current': True}, 'read': {'1': True}}})
    assert "那鵝昂起頭" in opened and "收起來" in opened
