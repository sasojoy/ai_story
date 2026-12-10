"""每天的軍令活起來（Config.order_life；軍令改版第一批，Joy 2026-12-09 決定卡「四塊都做，分三批」）：
額度照真的在出力的人數、近幾天不重發、對面辦成了先回應、令文輪著用並接昨天的事、頭一回照做當場有賞。"""
from __future__ import annotations

import random

import pytest

from conftest import no_plans, no_week_unlock, real_content
from tianxia import orders, team, world
from tianxia.state import Order
from tianxia.world_state import fresh_season, stamp_season

DAY = 86400
MON = 1792339200  # 2026-10-19 週一 00:00（台灣）


def _vehicle(profile="week7"):
    c = real_content(profile)
    season = fresh_season(c)
    stamp_season(season, c, now=MON)
    world.settle_season_start(season, c, random.Random(0))
    return c, world._season_vehicle(c, season)


def _advance(v, c, to):
    world.advance_world_state(v.world, c, to - v.world.time, random.Random(0))


def _order(kind, faction, day, front="jizhou", *, done=False, figure=None, progress=None):
    return Order(id=f"{day}:{faction}:{kind}:{figure or front}", template=kind, faction=faction, week=day, front=front,
                 figure=figure, quota=2, text="", done=done, progress=progress or {}, shown={k: k for k in (progress or {})})


@pytest.mark.slow
def test_the_switch_is_on_in_both_seasons_and_off_underneath():
    assert real_content("week7").config.order_life.enabled and real_content("season21").config.order_life.enabled
    assert not real_content().config.order_life.enabled


@pytest.mark.slow
def test_the_quota_follows_the_people_really_at_work():
    c, v = _vehicle()
    t = next(t for t in c.orders.templates if t.kind == "siege" and t.side == "guan")
    full = orders.quota(c, t)
    v.world.active_pushers = {}
    assert orders.quota_now(v, c, t) == c.config.order_life.quota_floor  # 沒人在出力：最少那一檔
    v.world.active_pushers = {"guan": {f"人{i}": v.world.time for i in range(3)}, "huang": {"別人": v.world.time}}
    assert orders.quota_now(v, c, t) == 3  # ceil(3 × 0.7)
    v.world.active_pushers = {"guan": {f"人{i}": v.world.time for i in range(100)}}
    assert orders.quota_now(v, c, t) == full  # 最多照舊的算法
    v.world.active_pushers = {"guan": {f"人{i}": v.world.time - 30 * DAY for i in range(9)}}
    assert orders.quota_now(v, c, t) == c.config.order_life.quota_floor  # 時窗外的不算


@pytest.mark.slow
def test_the_same_order_is_not_issued_again_within_three_days():
    c, v = _vehicle()
    found = orders._picks(v, c, "guan", 1)
    t, front, fid = found[0]
    key = orders._key(t.kind, front, fid)
    v.world.orders.append(_order(t.kind, "guan", 1, front, figure=fid))
    _advance(v, c, DAY + 60)
    seen = []
    for day in range(2, 5):
        if day > 2:
            _advance(v, c, (day - 1) * DAY + 60)
        seen += [orders._key(o.template, o.front, o.figure) for o in v.world.orders if o.faction == "guan" and o.week == day]
    assert key not in seen[:2]  # 第 2、3 天（近三天內）不再發同一道
    assert len(set(seen)) == len(seen)  # 三天裡沒有一道重複


@pytest.mark.slow
def test_an_enemy_success_yesterday_is_answered_today():
    c, v = _vehicle()
    day = orders.period_of(v, c)
    mine = {t.kind: t for t in c.orders.templates if t.side == "guan"}
    found = [((mine[k].priority, 0, 0, i), mine[k], front, None)
             for i, (k, front) in enumerate([("defend", "jizhou"), ("siege", "yingru"), ("escort", "nanyang"), ("escort", "jizhou")])]
    v.world.orders.append(_order("intercept", "huang", day, "jizhou", done=True))  # 黃巾昨天在冀州截糧得手
    picks = orders._lively_choice(v, c, "guan", found, day + 1, 1)
    assert [(p[1].kind, p[2]) for p in picks] == [("escort", "jizhou")]  # 今天先護冀州的糧


@pytest.mark.slow
def test_the_text_picks_up_yesterday_and_names_the_top_hand():
    c, v = _vehicle()
    _advance(v, c, DAY + 60)
    today = next(o for o in v.world.orders if o.faction == "guan" and o.week == orders.period_of(v, c))
    yesterday = _order("siege", "guan", today.week - 1, today.front, done=True, progress={"沈青衫": 3, "柳如煙": 1})
    if today.template == "strike":
        yesterday = _order("strike", "guan", today.week - 1, today.front, done=True, figure=today.figure, progress={"沈青衫": 3})
    v.world.orders.append(yesterday)
    words = orders._foreword(v, c, today)
    assert words.startswith("昨日") and any(x in words for x in ("沈青衫", "辦成", "得手"))
    yesterday.done = False
    assert "辦成了" not in orders._foreword(v, c, today)  # 沒辦成接的是另一套
    t = orders.template_of(c, today)
    texts = {orders._lively_text(v, c, t, today) for _ in range(2)}
    assert len(texts) == 1  # 同一天同一道照種子挑，前後一致
    line = texts.pop()
    assert "{" not in line and line.startswith((orders._commander(v, c, today), orders._caller(v, c), orders.figure_name(c, today.figure)))


@pytest.mark.slow
def test_the_daily_texts_rotate_instead_of_repeating():
    c, v = _vehicle("season21")
    texts = []
    for day in range(1, 22):
        _advance(v, c, (day - 1) * DAY + 60)
        texts += [o.text for o in v.world.orders if o.faction == "guan" and o.week == day]
    assert len(texts) == 21
    worst = max(texts.count(x) for x in texts)
    assert worst <= 2 and len(set(texts)) >= 14, (worst, len(set(texts)))  # 12/9 量的舊版：一季只有 5 句，「盧植傳令：今日全力攻打冀州的黃巾」7 次


@pytest.mark.slow
def test_a_line_used_lately_is_not_used_again():
    c, v = _vehicle()
    today = next(o for o in v.world.orders if o.faction == "guan" and o.week == orders.period_of(v, c))
    t = orders.template_of(c, today)
    seen = set()
    for back in range(1, 3):  # 前兩天各用了今天會挑的那一句（前情不同也認得）
        line = orders._lively_text(v, c, t, today)
        seen.add(line)
        v.world.orders.append(Order(**{**today.model_dump(), "id": f"x{back}", "week": today.week - back, "text": "昨日先講一句。" + line}))
    assert orders._lively_text(v, c, t, today) not in seen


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


@pytest.mark.slow
def test_the_first_time_you_follow_an_order_you_get_paid_once():
    from tianxia.features.military import order_actions

    game = _game()
    s, c = game.state, game.content
    s.player.member.level = 10
    o = _order("strike", "guan", orders.period_of(s, c), figure="zhangjiao")  # 打擊認人物：哪一種局面都記得到
    o.quota = 99
    s.world.orders.append(o)
    view = next(x for x in order_actions.orders_view(game) if x["id"] == o.id)
    exp, silver = order_actions.pay_amounts(game)
    assert exp == round(team.level_cost(c.config, 10) * c.config.order_life.exp_ratio) and silver == 30
    assert view["pay"] == f"頭一回照做就有賞：銀兩 {silver}・經驗 {exp}"
    kw = {"kind": "challenge", "figure": "zhangjiao"}
    before = s.player.stats.get("silver", 0)
    msgs = game._order_credit(**kw)
    assert any("軍令「打擊" in m for m in msgs)
    assert s.player.stats["silver"] - before == silver and f"銀兩 +{silver}" in msgs
    assert any(m.startswith("【軍令】") for m in msgs)
    again = game._order_credit(**kw)
    assert s.player.stats["silver"] - before == silver and not any(m.startswith("【軍令】") for m in again)  # 第二次只記次數
    assert "pay" not in next(x for x in order_actions.orders_view(game) if x["id"] == o.id)


@pytest.mark.slow
def test_bad_slots_in_the_lines_are_caught():
    c = real_content("week7")
    bad = c.orders.lines["guan"]
    bad.texts["siege"].append("{主將}傳令：今日攻打{城池}。")
    errors = []
    orders.check_orders(c, lambda ok, msg: ok or errors.append(msg), lambda *a: None, list(c.orders.slots))
    assert any("前情" in e for e in errors) and any("{城池}" in e for e in errors)
