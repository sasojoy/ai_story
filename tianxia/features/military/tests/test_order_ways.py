"""領令挑做法（Config.order_life.ways；軍令改版第二批，Joy 2026-12-09 決定卡「四塊都做，分三批」）：
強攻每次記兩次、奇襲頭一回記三次、固守頭一回的賞加倍；剋住對面今天多半的打法多記一次、被剋少記一次（最少 1）；記過功就不能換。"""
from __future__ import annotations

import random

import pytest

from conftest import no_plans, no_week_unlock, real_content
from tianxia import orders, team
from tianxia.state import Order

MON = 1792339200  # 2026-10-19 週一 00:00（台灣）


def _game(profile="week7"):
    from tianxia.engine import Game
    from tianxia.sqlite_world import open_world

    c = no_plans(no_week_unlock(real_content(profile)))
    c.config.admins = ["甲"]
    c.config.train_event_chance = 0.0
    w = open_world()
    w.seed_first_season(c)
    game = Game.new(c, "甲", rng=random.Random(0), world=w)
    game.client = None
    game.admin_open_season(MON)
    game.state.player.faction = "guan"
    game.sync(MON)
    return game


def _strike(game, faction="guan", *, quota=99, ways=None):
    """打擊認人物：哪一種局面都記得到（同第一批的測試）。"""
    s, c = game.state, game.content
    o = Order(id=f"t:{faction}:{len(s.world.orders)}", template="strike", faction=faction, week=orders.period_of(s, c),
              front="jizhou", figure="zhangjiao", quota=quota, text="", ways=ways or {})
    s.world.orders.append(o)
    return o


def _credit(game):
    return game._order_credit(kind="challenge", figure="zhangjiao")


def _view(game, o):
    from tianxia.features.military import order_actions

    return next(x for x in order_actions.orders_view(game) if x["id"] == o.id)


@pytest.mark.slow
def test_the_ways_are_on_in_both_seasons_and_an_untouched_order_writes_no_new_key():
    assert real_content("week7").config.order_life.ways and real_content("season21").config.order_life.ways
    assert not real_content().config.order_life.ways
    o = Order(id="x", template="siege", faction="guan", week=1, quota=2, text="")
    assert "ways" not in o.model_dump()
    o.ways["甲"] = "強攻"
    assert o.model_dump()["ways"] == {"甲": "強攻"}


@pytest.mark.slow
def test_assault_counts_double_every_time():
    from tianxia.features.military import order_actions

    game = _game()
    o = _strike(game)
    said = order_actions.set_way(game, o.id, "強攻")
    assert said == [f"【軍令】你領了「{orders.title(game.content, o)}」：照強攻打。"] and o.ways == {"甲": "強攻"}
    msgs = _credit(game)
    assert o.progress["甲"] == 2 and any("照強攻打，這一下記 2 次" in m for m in msgs)
    _credit(game)
    assert o.progress["甲"] == 4


@pytest.mark.slow
def test_ambush_counts_three_the_first_time_then_one():
    from tianxia.features.military import order_actions

    game = _game()
    o = _strike(game)
    order_actions.set_way(game, o.id, "奇襲")
    _credit(game)
    assert o.progress["甲"] == 3
    _credit(game)
    assert o.progress["甲"] == 4


@pytest.mark.slow
def test_hold_counts_once_but_doubles_the_first_pay():
    from tianxia.features.military import order_actions

    game = _game()
    game.state.player.member.level = 10
    o = _strike(game)
    plain = order_actions.pay_amounts(game, o)
    order_actions.set_way(game, o.id, "固守")
    exp, silver = order_actions.pay_amounts(game, o)
    cfg = game.content.config
    assert silver == plain[1] * 2 and exp == round(team.level_cost(cfg, 10) * cfg.order_life.exp_ratio * 2)
    assert _view(game, o)["pay"] == f"頭一回照做就有賞：銀兩 {silver}・經驗 {exp}"
    before = game.state.player.stats.get("silver", 0)
    _credit(game)
    assert o.progress["甲"] == 1 and game.state.player.stats["silver"] - before == silver


@pytest.mark.slow
def test_beating_the_enemy_way_counts_one_more_and_being_beaten_one_less():
    from tianxia.features.military import order_actions

    game = _game()
    _strike(game, "huang", ways={"乙": "固守", "丙": "固守", "丁": "奇襲"})
    assert orders.foe_way(game.state, game.content, "guan") == "固守"
    o = _strike(game)
    order_actions.set_way(game, o.id, "強攻")  # 固守剋強攻：2 − 1
    msgs = _credit(game)
    assert o.progress["甲"] == 1 and any("被對面的固守剋住" in m for m in msgs)
    o2 = _strike(game)
    o2.ways["甲"] = "奇襲"  # 奇襲剋固守：3 ＋ 1（這一下兩道都記，o 那一道也再記一次）
    msgs = _credit(game)
    assert o2.progress["甲"] == 4 and any("剋住了對面的固守" in m for m in msgs)
    assert o.progress["甲"] == 2


@pytest.mark.slow
def test_a_tie_or_nobody_picking_on_the_other_side_means_no_counter():
    game = _game()
    s, c = game.state, game.content
    assert orders.foe_way(s, c, "guan") is None
    _strike(game, "huang", ways={"乙": "固守", "丙": "強攻"})
    assert orders.foe_way(s, c, "guan") is None


@pytest.mark.slow
def test_the_card_shows_the_scout_report_the_three_picks_and_locks_after_your_first_credit():
    from tianxia.features.military import order_actions

    game = _game()
    _strike(game, "huang", ways={"乙": "強攻"})
    o = _strike(game)
    way = _view(game, o)["way"]
    assert way["foe"] == "探子回報：黃巾今天多半強攻，固守剋得住。"
    assert [p["way"] for p in way["picks"]] == ["強攻", "固守", "奇襲"] and not any(p["on"] for p in way["picks"])
    assert [p["note"] for p in way["picks"]] == ["每次記兩次功", "頭回的賞加倍", "頭回記三次功"]
    order_actions.set_way(game, o.id, "固守")
    assert [p["on"] for p in _view(game, o)["way"]["picks"]] == [False, True, False]
    order_actions.set_way(game, o.id, "奇襲")  # 還沒記功：換得了
    assert o.ways["甲"] == "奇襲"
    _credit(game)
    way = _view(game, o)["way"]
    assert way["locked"] and way["picks"] == [] and way["note"] == "你照奇襲打。"
    assert order_actions.set_way(game, o.id, "強攻") == [order_actions.WAY_NO] and o.ways["甲"] == "奇襲"


@pytest.mark.slow
def test_no_pick_counts_once_and_says_you_follow_the_commander():
    game = _game()
    o = _strike(game)
    _credit(game)
    assert o.progress["甲"] == 1 and _view(game, o)["way"]["note"] == "你照主將的意思打，記功照常。"


@pytest.mark.slow
def test_bad_picks_are_refused():
    from tianxia.features.military import order_actions

    game = _game()
    mine, theirs = _strike(game), _strike(game, "huang")
    assert order_actions.set_way(game, mine.id, "亂打") == [order_actions.WAY_NO]
    assert order_actions.set_way(game, theirs.id, "強攻") == [order_actions.WAY_NO] and theirs.ways == {}
    mine.done = True
    assert order_actions.set_way(game, mine.id, "強攻") == [order_actions.WAY_NO] and mine.ways == {}


@pytest.mark.slow
def test_the_faction_news_says_which_way_carried_the_day():
    from tianxia.features.military import order_actions

    game = _game()
    o = _strike(game, quota=2)
    order_actions.set_way(game, o.id, "強攻")
    msgs = _credit(game)
    assert o.done
    assert any(m.startswith(orders.DONE) and "此番多半照強攻打。出力最多：甲。" in m for m in msgs)


@pytest.mark.slow
def test_with_ways_off_nothing_changes():
    from tianxia.features.military import order_actions

    game = _game()
    game.content.config.order_life.ways = False
    o = _strike(game, quota=2)
    assert "way" not in _view(game, o)
    assert order_actions.set_way(game, o.id, "強攻") == [order_actions.WAY_NO] and o.ways == {}
    o.ways["甲"] = "強攻"  # 開關關著，挑過的也不算
    msgs = _credit(game)
    assert o.progress["甲"] == 1 and not any("照強攻打" in m for m in msgs)


@pytest.mark.slow
def test_the_route_picks_through_the_lock_and_refuses_when_off():
    from types import SimpleNamespace

    from tianxia.features.military import order_actions, routes

    game = _game()
    o = _strike(game)
    shell = SimpleNamespace(act=lambda g, step: step(g))
    op = routes.outlock(shell).ops["order_way"]
    assert op(game, {"id": o.id, "way": "固守"}) == [f"【軍令】你領了「{orders.title(game.content, o)}」：照固守打。"]
    assert o.ways == {"甲": "固守"}
    game.content.config.order_life.ways = False
    assert op(game, {"id": o.id, "way": "強攻"}) == [order_actions.WAY_NO] and o.ways == {"甲": "固守"}


@pytest.mark.slow
def test_being_beaten_never_counts_less_than_once():
    from tianxia.features.military import order_actions

    game = _game()
    _strike(game, "huang", ways={"乙": "奇襲"})
    o = _strike(game)
    order_actions.set_way(game, o.id, "固守")  # 奇襲剋固守：1 − 1，最少還是 1
    msgs = _credit(game)
    assert o.progress["甲"] == 1 and any("被對面的奇襲剋住" in m for m in msgs)
