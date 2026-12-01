"""軍議（features/junyi；Joy 2026-12-01）：長社火攻前兩軍各一場會。正式內容 week7。
赴會、附議、獻策的份量、散會定策接到人物心意、議事錄、對面看不到、關著不出聲。"""
from __future__ import annotations

import random

import pytest

from conftest import real_content
from tianxia import stance_world, timetable
from tianxia.engine import Game
from tianxia.features.junyi import actions, rules


def _new(world, content, name, side):
    g = Game.new(content, name, rng=random.Random(0), world=world, graduated=True)
    g.state.player.faction = side
    g.state.pending_event = None
    g.sync(600.0)
    while any(o.id.startswith("growth:") for o in g.options()):  # 開季的配比先挑掉（不然選單只有那一頁）
        g.choose("growth:balanced")
    return g


@pytest.fixture
def content():
    c = real_content("week7")
    c.config.junyi.enabled = True
    return c


@pytest.fixture
def game(world, content):
    world.seed_first_season(content)
    world.open_season(content, now=0.0)
    return _new(world, content, "沈浪", "guan")


def _beat(g):
    return timetable.when(g.state, g.content, timetable.find(g.content, "changshe_fire"))


def _into_window(g):
    g.sync(_beat(g) - 10 * 3600.0)
    g.state.pending_event = None


def _ids(g):
    return [o.id for o in g.options() if o.id.startswith("junyi:")]


def test_no_call_before_the_window_and_nothing_while_closed(game):
    assert _ids(game) == [] and "junyi" not in actions.status(game)
    _into_window(game)
    assert _ids(game) == ["junyi:go", "junyi:skip"]
    game.content.config.junyi.enabled = False
    assert _ids(game) == [] and actions.status(game) == {}


def test_go_hear_the_tent_then_back_a_colleague(game):
    _into_window(game)
    card = actions.status(game)["junyi"]["card"]
    assert card["phase"] == "open" and card["host"] == "皇甫嵩" and not card["inside"] and "colleagues" not in card
    lines = game.choose("junyi:go")
    assert any("杜參軍在外頭拉住你" in x for x in lines) and any(x.startswith("皇甫嵩：「") for x in lines)
    assert _ids(game) == ["junyi:back:chuqi", "junyi:back:jianshou", "junyi:back:anmin", "junyi:none"]
    card = actions.status(game)["junyi"]["card"]
    assert card["inside"] and len(card["colleagues"]) == 4 and card["mine"] is None
    lines = game.choose("junyi:back:jianshou")
    assert "杜參軍說得是" in lines[0] and "持重" in lines[1]
    seat = game.state.world.junyi.seats["changshe|guan"]
    assert seat.tally == {"jianshou": 1.0} and seat.said["沈浪"][2] == rules.BACK
    assert _ids(game) == []  # 一場會一人開一次口
    assert actions.status(game)["junyi"]["card"]["mine"]["name"] == "堅守"


def test_meeting_decides_the_heaviest_road_and_the_host_acts_on_it(game):
    _into_window(game)
    game.choose("junyi:go")
    game.choose("junyi:back:jianshou")
    game.sync(_beat(game) - 3600.0)
    seat = game.state.world.junyi.seats["changshe|guan"]
    assert seat.decided == "jianshou" and seat.adopted == ["沈浪"]
    assert stance_world.active(game.state, game.content, "huangfusong").id == "jianshou"
    assert any("皇甫嵩中軍帳議事，定策「堅守」，採沈浪之議" in r.text for r in game.state.world.chronicle)
    card = actions.status(game)["junyi"]["card"]
    assert card["phase"] == "decided"
    text = "".join(card["record"]["lines"])
    assert "閉營堅守" in text and "你的話，皇甫嵩聽進去了" in text and "史書上，皇甫嵩走的是「出奇」" in text
    assert "沈浪" in seat.told
    # 對面那一場沒人開口：波才照史書上那一路
    assert game.state.world.junyi.seats["changshe|huang"].decided == "mengong"


def test_nobody_speaks_the_host_follows_history(game):
    game.sync(_beat(game) - 3600.0)
    seat = game.state.world.junyi.seats["changshe|guan"]
    assert seat.decided == "chuqi" and seat.adopted == []
    assert any("定策「出奇」。" in r.text for r in game.state.world.chronicle)


def test_own_words_weigh_more_and_the_bonus_is_clamped(game):
    _into_window(game)
    game.choose("junyi:go")
    lines = actions.speak(game, "anmin", 99.0)
    t = game.content.config.junyi
    seat = game.state.world.junyi.seats["changshe|guan"]
    assert seat.tally == {"anmin": t.weight_speak + t.speak_bonus_max} and "民心" in lines[1]
    assert seat.said["沈浪"][2] == rules.SPEAK
    assert actions.speak(game, "chuqi", 1.0) == [actions.GONE]  # 開過口了


def test_words_that_fit_no_road_count_as_no_objection(game):
    _into_window(game)
    game.choose("junyi:go")
    actions.speak(game, "none", 1.0)
    seat = game.state.world.junyi.seats["changshe|guan"]
    assert seat.tally == {} and seat.said["沈浪"][2] == rules.NONE


def test_other_side_holds_its_own_meeting_and_free_agents_get_none(world, content, game):
    foe = _new(world, content, "朱七七", "huang")
    _into_window(foe)
    card = actions.status(foe)["junyi"]["card"]
    assert card["host"] == "波才" and card["venue"] == "壇前"
    foe.choose("junyi:go")
    assert _ids(foe)[:1] == ["junyi:back:mengong"]
    loner = _new(world, content, "熊貓兒", "")
    loner.state.player.faction = None
    _into_window(loner)
    assert _ids(loner) == [] and actions.status(loner) == {}


def test_leave_is_five_seconds_and_still_gets_the_record(game):
    _into_window(game)
    assert game.choose("junyi:skip") == [actions.SKIPPED]
    assert _ids(game) == []
    game.sync(_beat(game) - 3600.0)
    assert "沈浪" in game.state.world.junyi.seats["changshe|guan"].told


def test_decide_and_adopted_rules():
    roads = ["a", "b", "c"]
    assert rules.decide({}, roads, "b") == "b"
    assert rules.decide({"a": 2.0, "b": 2.0}, roads, "b") == "b"  # 一樣重：主公照自己的主意
    assert rules.decide({"a": 2.0, "c": 2.0}, roads, "b") == "a"
    assert rules.decide({"c": 3.0, "b": 2.0}, roads, "b") == "c"
    said = {"甲": ["a", 1.0, rules.BACK], "乙": ["a", 3.0, rules.SPEAK], "丙": ["b", 9.0, rules.SPEAK], "丁": ["", 0.0, rules.NONE]}
    assert rules.adopted(said, "a", 3, "x") == ["乙", "甲"]
