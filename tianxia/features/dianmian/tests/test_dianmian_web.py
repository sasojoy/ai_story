"""擂台、打點、懸賞榜的頁首（web/dianmian.js）：開關開著時這三間店最上面換成跟鐵匠鋪同一套的圖頭（圖、出店、錢或次數、大字店名與朱印、掌櫃那一句），
底下那一塊照舊是各店自己畫的。擂台打到一半照舊。假瀏覽器照 test_prologue_web 那一套跑整支 app.js；正式內容 week7。沒有 node 的略過。"""
from __future__ import annotations

import random

import pytest
from conftest import no_week_unlock, real_content
from test_prologue_web import DRIVER as PROLOGUE_DRIVER

import server
import webharness
from tianxia.engine import Game
from tianxia.sqlite_world import open_world

pytestmark = [pytest.mark.skipif(webharness.NODE is None, reason="沒有 node，前端畫面測試略過"), pytest.mark.whole_content]
NAMES_START = 'wholeApp(["S", '
assert PROLOGUE_DRIVER.count(NAMES_START) == 1
DRIVER = PROLOGUE_DRIVER.replace(NAMES_START, 'wholeApp(["S", "shopHtml", "renderShop", ')


def run(m, script):
    return webharness.run(DRIVER, {"m": m, "script": script, "S": {}, "menxia": None, "stored": {}, "responses": {}})


def _game(on=True):
    c = no_week_unlock(real_content("week7"))
    c.config.auto_open_first_season = True
    c.config.dianmian.enabled = on
    game = Game.new(c, "沈浪", rng=random.Random(0), world=open_world())
    game.client = None
    p = game.state.player
    p.location, p.faction = "yingchuan", "guan"
    p.tutorial_step = len(c.tutorial.steps)
    p.stats["silver"] = 80
    game.now = 16 * 3600 + 3600
    return game


def test_status_carries_the_switch_and_bots_get_nothing():
    g = _game()
    assert server.main_view(g)["dianmian"] == {"on": True}
    g.state.player.bot = True
    assert "dianmian" not in server.main_view(g)


@pytest.mark.parametrize("act,sign,art", [("act:arena", "擂台", "events/fight.webp"), ("act:dadian", "打點", "events/office.webp")])  # 懸賞榜要等告示貼出來（新開的世界還沒有），本機實機看過
def test_three_shops_get_the_hero(act, sign, art):
    g = _game()
    g.choose(act)
    m = server.main_view(g)
    html = run(m, "H.render(); return T.els.app.innerHTML;")
    shop = m["shop"]
    assert f'class="shop-layer shop-{shop["shop"]} dm"' in html and "shop-bar" not in html  # 舊的那一條招牌不畫
    assert f"<h1>{sign}</h1>" in html and art in html and f'data-act="choose" data-id="{shop["back"]}"' in html
    assert "‹ 出店" in html and "‹ 離開" not in html  # 擂台以前寫離開，三間一樣寫出店
    assert html.index("dm-hero") < html.index('class="shop-col"') + 40  # 圖頭在捲的那一層最上面


def test_switch_off_keeps_the_old_header():
    g = _game(on=False)
    g.choose("act:dadian")
    html = run(server.main_view(g), "H.render(); return T.els.app.innerHTML;")
    assert "shop-bar" in html and "dm-hero" not in html
