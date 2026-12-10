"""新令種與主將的口吻（Config.order_life.kinds；軍令改版第三批，Joy 2026-12-09 決定卡「四塊都做，分三批」）：
探營（在 {地點} 探索一趟）、送信（走到 {終點}）一人記一次；追剿只在自家昨天攻城得手之後發、在對面佔著的地方打贏對面的兵記一次；
那條戰線的主將有自己的句子時先用他的。"""
from __future__ import annotations

import random

import pytest

from conftest import no_plans, no_week_unlock, real_content
from tianxia import orders, world
from tianxia.state import Order
from tianxia.world_state import fresh_season, stamp_season

DAY = 86400
MON = 1792339200  # 2026-10-19 週一 00:00（台灣）


def _vehicle(profile="season21", *, kinds=True):
    c = real_content(profile)
    c.config.order_life.kinds = kinds
    season = fresh_season(c)
    stamp_season(season, c, now=MON)
    world.settle_season_start(season, c, random.Random(0))
    return c, world._season_vehicle(c, season)


def _run(c, v, days=21, side="guan"):
    got = []
    for day in range(1, days + 1):
        world.advance_world_state(v.world, c, (day - 1) * DAY + 60 - v.world.time, random.Random(0))
        got += [o for o in v.world.orders if o.faction == side and o.week == day]
    return got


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


def _order(game, kind, *, front="jizhou", **kw):
    s, c = game.state, game.content
    o = Order(id=f"t:{kind}:{len(s.world.orders)}", template=kind, faction="guan", week=orders.period_of(s, c), front=front,
              quota=99, text="", **kw)
    s.world.orders.append(o)
    return o


@pytest.mark.slow
def test_the_kinds_are_on_in_both_seasons_and_off_underneath():
    assert real_content("week7").config.order_life.kinds and real_content("season21").config.order_life.kinds
    assert not real_content().config.order_life.kinds


@pytest.mark.slow
def test_with_kinds_off_no_new_kind_is_issued_and_no_commander_speaks_for_himself():
    c, v = _vehicle(kinds=False)
    got = _run(c, v)
    assert got and not any(o.template in orders.NEW_KINDS for o in got)
    own = {line.split("{前情}")[0] for by in c.orders.lines["guan"].voices.values() for ls in by.values() for line in ls}
    assert not any(o.text.startswith(orders.fill(v, c, o, head)) for o in got for head in own if "傳令" not in head)


@pytest.mark.slow
def test_with_kinds_on_scouting_and_letters_come_up_and_commanders_speak_in_their_own_voice():
    c, v = _vehicle()
    got = _run(c, v)
    kinds = {o.template for o in got}
    assert {"scout", "courier"} <= kinds
    texts = [o.text for o in got]
    assert any(t.startswith("盧植擲下令箭：") or t.startswith("盧植執著竹簡說：") for t in texts)  # 盧植自己的句子
    assert max(texts.count(t) for t in texts) <= 2 and len(set(texts)) >= 16


@pytest.mark.slow
def test_a_commander_line_is_not_repeated_within_nine_days():
    c, v = _vehicle()
    got = _run(c, v)
    seen: dict[str, int] = {}
    for o in got:
        head = o.text.split("：", 1)[0]
        if "傳令" in head:
            continue
        key = f"{o.template}|{head}"
        assert key not in seen or o.week - seen[key] > c.config.order_life.recent_days * orders.TEXT_SPAN, (key, seen.get(key), o.week)
        seen[key] = o.week


def _huang_takes(c, w, loc="baima_ford"):
    """黃巾佔下冀州線上的一塊，冷卻過了（追剿認對面佔著、不在冷卻中的區塊）。"""
    from tianxia import conquest

    conquest.flip(w, c, loc, "huang", note=False)
    w.time += 30 * DAY
    assert conquest.is_home(w, c, "huang", loc)
    return loc


@pytest.mark.slow
def test_pursuit_comes_the_day_after_a_siege_is_won_on_that_front():
    c, v = _vehicle()
    t = next(x for x in c.orders.templates if x.kind == "pursue" and x.side == "guan")
    assert orders.pursue_places(c, v.world, "guan", "jizhou") == []  # 開季冀州線上沒有黃巾佔著、打得下的區塊
    _huang_takes(c, v.world)
    assert orders.pursue_places(c, v.world, "guan", "jizhou") == ["baima_ford"]
    assert not orders._issuable(v, c, t, "jizhou", 2, False)
    v.world.orders.append(Order(id="1:guan:siege:jizhou", template="siege", faction="guan", week=1, front="jizhou",
                                quota=2, text="", done=True))
    assert orders._issuable(v, c, t, "jizhou", 2, False)
    found = orders._picks(v, c, "guan", 2)
    assert [(x.kind, front) for x, front, _ in found] == [("pursue", "jizhou")]
    c.config.order_life.kinds = False
    assert not orders._issuable(v, c, t, "jizhou", 2, False)


@pytest.mark.slow
def test_scouting_counts_once_each_when_you_explore_there():
    from tianxia.features.military import order_actions

    game = _game()
    c = game.content
    spot = c.orders.slots["jizhou"]["guan"].intercept
    o = _order(game, "scout", location=spot)
    assert orders.title(c, o) == f"探營・{c.locations[spot].name}"
    assert order_actions.kind_credit(game, "scout", "luoyang_road") == [] and o.progress == {}
    msgs = order_actions.kind_credit(game, "scout", spot)
    assert o.progress == {"甲": 1} and any("軍令「探營" in m for m in msgs)
    assert order_actions.kind_credit(game, "scout", spot) == [] and o.progress == {"甲": 1}  # 一人一次
    assert order_actions.kind_credit(game, "arrive", spot) == []  # 走到那裡不算探營


@pytest.mark.slow
def test_a_letter_counts_once_each_when_you_arrive():
    from tianxia.features.military import order_actions

    game = _game()
    c = game.content
    end = c.orders.slots["jizhou"]["guan"].escort[1]
    o = _order(game, "courier", end=end)
    assert orders.title(c, o) == f"送信・{c.locations[end].name}"
    assert order_actions.kind_credit(game, "scout", end) == []
    order_actions.kind_credit(game, "arrive", end)
    order_actions.kind_credit(game, "arrive", end)
    assert o.progress == {"甲": 1}


@pytest.mark.slow
def test_the_bus_carries_exploring_and_arriving_to_the_orders():
    game = _game()
    c = game.content
    spot = c.orders.slots["jizhou"]["guan"].intercept
    end = c.orders.slots["jizhou"]["guan"].escort[1]
    scout, letter = _order(game, "scout", location=spot), _order(game, "courier", end=end)
    game.publish("outing", spot)
    game.publish("arrive", end)
    assert scout.progress == {"甲": 1} and letter.progress == {"甲": 1}


@pytest.mark.slow
def test_pursuit_counts_the_garrison_where_the_enemy_holds():
    game = _game()
    s, c = game.state, game.content
    _huang_takes(c, s.world)
    o = _order(game, "pursue")
    where = orders.pursue_places(c, s.world, "guan", "jizhou")
    assert where == ["baima_ford"]
    kw = {"kind": "win", "location": where[0], "front": "jizhou", "squad": "x"}
    orders.credit(s, c, "guan", "甲", squad_faction="guan", **kw)  # 自家的兵不算
    assert o.progress == {}
    orders.credit(s, c, "guan", "甲", squad_faction=None, **kw)  # 那裡的中立駐軍算（同攻城）
    orders.credit(s, c, "guan", "甲", squad_faction="huang", **kw)
    orders.credit(s, c, "guan", "甲", squad_faction="huang", **kw)
    assert o.progress == {"甲": 3}  # 追剿不限一人一次
    home = next(loc for loc in c.locations if loc not in where and orders.rules.front_of(c, loc) == "jizhou")
    orders.credit(s, c, "guan", "甲", squad_faction="huang", **{**kw, "location": home})
    assert o.progress == {"甲": 3}


@pytest.mark.slow
def test_the_card_says_how_and_the_step_and_map_point_at_the_same_places():
    from tianxia.features.map import mapdata
    from tianxia.features.military import order_actions, order_cards

    game = _game()
    s, c = game.state, game.content
    spot = c.orders.slots["jizhou"]["guan"].intercept
    o = _order(game, "scout", location=spot)
    assert order_cards.order_how(s, c, o) == f"到{c.locations[spot].name}探索一趟，摸清對面的虛實，一人記一次。"
    marks = dict((x.id, spots) for x, spots in mapdata._order_spots(s, c, "guan"))  # noqa: SLF001
    assert marks[o.id] == [spot]
    assert spot in orders.targets(s, c, "guan")
    order_actions.kind_credit(game, "scout", spot)
    assert spot not in orders.targets(s, c, "guan")  # 自己記過了，假人不再為它跑一趟
    p = _order(game, "pursue")
    assert order_cards.order_how(s, c, p).endswith("打贏那裡的守軍記一次。")


@pytest.mark.slow
def test_bad_voices_are_caught():
    c = real_content("week7")
    voices = c.orders.lines["guan"].voices
    voices["luzhi"]["siege"].append("盧植說：{前情}今日攻打{戰線}。")  # 不是 {主將} 開頭
    voices["zhangjiao"] = {"siege": ["{主將}說：{前情}今日攻打{戰線}。"]}  # 黃巾的人寫在官軍那一邊
    voices["luzhi"]["march"] = ["{主將}說：{前情}走。"]
    errors = []
    orders.check_orders(c, lambda ok, msg: ok or errors.append(msg), lambda *a: None, list(c.orders.slots))
    assert any("要以 {主將} 開頭" in e for e in errors)
    assert any("zhangjiao 不是這一陣營的人物" in e for e in errors)
    assert any("不認得的種類 march" in e for e in errors)


def test_the_errand_turn_takes_scouting_and_letters_in_turn():
    assert orders._turn_kinds("errand", 4) != orders._turn_kinds("errand", 8)
    assert set(orders._turn_kinds("errand", 4)) == {"scout", "courier"}
    assert orders._turn_kinds("offense", 1)[-1] == "pursue"
