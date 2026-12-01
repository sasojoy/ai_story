"""異聞四（第 285 批）：定論、兆頭、逾時收回（世界那一格 actions.world_step；設計 2.3、6.3、6.4；總計畫「異聞四」、評審焦點 5）。
規則用測試內容（沒有陣營、沒有戰線：只發傳聞）；推線用正式內容 season21（yiwen_kit.season21_game）。"""
import random

import pytest

from tianxia.engine import Game
from tianxia.features.yiwen import actions, rules
from tianxia.features.yiwen.store import store_of
from tianxia.state import YiwenWalk

from yiwen_kit import claim, season21_game, turn_on, use_test_lines, walk_all

OPENING = "fog_figure"


def good(a="你撥開霧，看清那是一隊官軍，領頭的瞪你一眼。"):
    return rules.SceneDraft(text=[a, "隊尾有個小兵偷偷朝你招手，手裡攥著一封信。"], options=["接過那封信", "瞪回去", "學鵝叫"],
                            ledger=["在場：你、官軍", "你手上：無", "未了：那封信"])


def hours(game, h):
    game.state.world.time += h * rules.HOUR * float(game.content.config.time_scale or 1.0)


def tick(game):
    actions.world_step(game.state, game.content, game.world, 1.0)


def trail(finder, name, faction=None):
    other = Game.new(finder.content, name, rng=random.Random(len(name)), world=finder.world)
    other.state.player.location = finder.state.player.location
    other.state.player.journey = None
    other.now = finder.now
    if faction is not None:
        other.state.player.faction = faction
    other.state.world = finder.state.world
    tid = store_of(finder).tales(int(finder.state.player.season_number or 0))[0]["id"]
    w = other.state.player.yiwen = YiwenWalk()
    w.opening, w.tale, w.place, w.role = OPENING, tid, other.state.player.location, rules.TRAIL
    return other


def walk(game, picks, drafts=None):
    drafts = drafts or [None] * len(picks)
    for pick, d in zip(picks, drafts):
        c = actions.card(game)
        actions.step(game, {"tale": c["tale"], "opening": c["opening"], "node": c["node"], "pick": pick}, d)


@pytest.fixture
def on(game, monkeypatch):
    use_test_lines(monkeypatch)
    turn_on(game)
    game.content.config.yiwen.discover_chance = 0.0
    game.content.config.yiwen.fallback_max_per_path = 3  # 測試內容不叫模型（幕都是替身）：這一檔先不看「替身太多不算數」
    game.now = game.now or 1_800_000_000.0
    claim(game, OPENING)
    walk_all(game)
    actions.drop(game)
    return game


def tid(game):
    return int(store_of(game).tales(int(game.state.player.season_number or 0))[0]["id"])


def settled(game):
    yw = game.state.world.yiwen
    return yw.settled.get(str(tid(game))) if yw is not None else None


def test_verdict_after_hours_most_footprints(on):
    b = trail(on, "乙")
    walk(b, [1, 0, 0])  # 乙開一條自己的路
    c = trail(on, "丙")
    walk(c, [1, 0, 0])  # 丙重走乙那一條：乙那條兩個足跡
    hours(on, on.content.config.yiwen.verdict_hours - 1)
    tick(on)
    assert settled(on) is None
    hours(on, 1)
    tick(on)
    assert settled(on) is not None and settled(on).side == ""
    row = store_of(on).tale(tid(on))
    leaf = row["verdict_node"]
    first = store_of(on).node(rules.path_of(store_of(on).nodes(tid(on)), leaf)[0])
    assert row["status"] == rules.SETTLED and first["by_shown"] == "乙"
    assert any("定論" in r.text for r in on.state.world.chronicle)


def test_tie_goes_to_earlier_path(on):
    b = trail(on, "乙")
    walk(b, [1, 0, 0])  # 發掘者那條一個、乙那條一個：同數照開路早的（發掘者）
    hours(on, on.content.config.yiwen.verdict_hours)
    tick(on)
    leaf = store_of(on).tale(tid(on))["verdict_node"]
    first = store_of(on).node(rules.path_of(store_of(on).nodes(tid(on)), leaf)[0])
    assert first["by"] == on._mall_owner()


def test_no_finished_path_no_verdict(game, monkeypatch):
    use_test_lines(monkeypatch)
    turn_on(game)
    claim(game, OPENING)
    walk_all(game, picks=(0, 0))  # 寫了兩幕就放下：沒有走完的路
    actions.drop(game)
    hours(game, game.content.config.yiwen.verdict_hours)
    tick(game)
    assert settled(game) is not None and store_of(game).tale(tid(game))["verdict_node"] is None
    view = actions.book(game)["tales"][0]
    assert view["verdict"] is None and view["none"]


def test_verdict_skips_paths_with_too_many_fallbacks(on):
    on.content.config.yiwen.fallback_max_per_path = 1  # 發掘者那條三幕都是替身：不算數
    b = trail(on, "乙")
    walk(b, [1, 0, 0], [good(), good("你看清那是一個迷路的老人，他朝你點頭。"), good("老人把信塞給你，轉身走進霧裡。")])
    c = trail(on, "丙")
    walk(c, [0, 0, 0])
    d = trail(on, "丁")
    walk(d, [0, 0, 0])  # 發掘者那條三個足跡、乙那條一個
    hours(on, on.content.config.yiwen.verdict_hours)
    tick(on)
    leaf = store_of(on).tale(tid(on))["verdict_node"]
    assert store_of(on).node(rules.path_of(store_of(on).nodes(tid(on)), leaf)[0])["by_shown"] == "乙"


def test_all_paths_fallback_no_verdict(on):
    on.content.config.yiwen.fallback_max_per_path = 1
    hours(on, on.content.config.yiwen.verdict_hours)
    tick(on)
    assert settled(on) is not None and store_of(on).tale(tid(on))["verdict_node"] is None


def test_settled_once_even_if_side_cache_lost(on):
    hours(on, on.content.config.yiwen.verdict_hours)
    tick(on)
    n = len(on.state.world.chronicle)
    store_of(on).set_status(tid(on), rules.OPEN)  # 旁檔的快取丟了
    tick(on)
    assert len(on.state.world.chronicle) == n  # 全服的記號在：不再定一次


def test_world_slot_noop_without_store(on):
    actions.world_step(on.state, on.content, None, 1.0)  # 沒有世界（store 是 None）：什麼都不做、不丟
    on.content.config.yiwen.enabled = False
    hours(on, on.content.config.yiwen.verdict_hours)
    tick(on)
    assert settled(on) is None  # 關著不定論


def test_side_file_error_never_rolls_back_world_step(on, monkeypatch):
    hours(on, on.content.config.yiwen.verdict_hours)

    def boom(*a, **k):
        raise OSError("database is locked")
    monkeypatch.setattr(type(store_of(on)), "nodes", boom)
    tick(on)  # 不丟出去
    assert settled(on) is None
    monkeypatch.undo()
    use_test_lines(monkeypatch)
    tick(on)
    assert settled(on) is not None  # 下一步再定


def test_pending_timeout_publishes_or_releases(game, monkeypatch):
    use_test_lines(monkeypatch)
    turn_on(game)
    claim(game, OPENING)  # 撞見了、一幕都沒寫
    hours(game, game.content.config.yiwen.pending_hours)
    tick(game)
    assert OPENING not in game.state.world.yiwen.taken  # 名額放回
    assert actions.on_sync(game, 0.0) and game.state.player.yiwen.opening == ""  # 下次同步清掉眼前那一則


def test_pending_timeout_publishes_written(game, monkeypatch):
    use_test_lines(monkeypatch)
    turn_on(game)
    claim(game, OPENING)
    walk_all(game, picks=(0,))  # 寫了一幕就停在那裡
    t = tid(game)
    assert store_of(game).tale(t)["status"] == rules.WALKING
    hours(game, game.content.config.yiwen.pending_hours)
    tick(game)
    assert store_of(game).tale(t)["status"] == rules.OPEN
    assert actions.on_sync(game, 0.0) and game.state.player.yiwen.opening == ""  # 發掘者放手（公開了）


def test_verdict_clock_starts_at_encounter(game, monkeypatch):
    use_test_lines(monkeypatch)
    turn_on(game)
    claim(game, OPENING)
    hours(game, 10)  # 撞見後隔十小時才寫第一幕
    walk_all(game)
    actions.drop(game)
    hours(game, game.content.config.yiwen.verdict_hours - 10)
    tick(game)
    assert settled(game) is not None


def test_owner_credited_on_next_sync_once(on):
    b = trail(on, "乙")
    walk(b, [1, 0, 0])
    c = trail(on, "丙")
    walk(c, [1, 0, 0])
    hours(on, on.content.config.yiwen.verdict_hours)
    tick(on)
    fame = b.state.player.stats.get("fame", 0)
    b.state.world = on.state.world
    actions.on_sync(b, 0.0)
    assert b.state.player.stats.get("fame", 0) > fame and tid(on) in b.state.player.yiwen.credited
    once = b.state.player.stats.get("fame", 0)
    actions.on_sync(b, 0.0)
    assert b.state.player.stats.get("fame", 0) == once
    before = on.state.player.stats.get("fame", 0)
    actions.on_sync(on, 0.0)  # 發掘者那條不是定論：不給
    assert on.state.player.stats.get("fame", 0) == before


def test_season_end_before_hours_stays_unsettled(on):
    on.state.world.ended = True
    view = actions.book(on)["tales"][0]
    assert view["unsettled"] and view["verdict"] is None and view["pending"] == rules.lines()["unsettled"][0]


def test_rumor_unnamed_no_digits(on):
    hours(on, on.content.config.yiwen.verdict_hours)
    n = len(on.state.world.rumors)
    tick(on)
    new = on.state.world.rumors[n:]
    assert new and all(not r.named for r in new) and not any(ch.isdigit() for r in new for ch in r.text)
    assert on.state.player.name not in new[-1].text


def test_bot_footprints_never_counted(on):
    b = trail(on, "乙")
    b.state.player.bot = True
    assert actions.on_explore(b, b.state.player.location) == []  # 假人撞不見，也就寫不進 walk


# ── 正式內容：兆頭推那一處的戰線 ──


def _world(armies):
    a = season21_game("陸三刀", kind="wild", discover_chance=0.0, omen_min_steps=2, omen_margin=1, fallback_max_per_path=3)
    claim(a, OPENING)
    walk_all(a)
    actions.drop(a)
    for i, fac in enumerate(armies):
        b = season21_game(f"路人{i}", world=a.world, content=a.content, kind="wild")
        b.state.player.faction = fac
        b.state.world = a.state.world
        w = b.state.player.yiwen = YiwenWalk()
        w.opening, w.tale, w.place, w.role = OPENING, tid(a), a.state.player.location, rules.TRAIL
        walk(b, [0, 0, 0])
    return a


def test_omen_pushes_by_goal_direction():
    a = _world(["guan", "guan"])
    from tianxia import rules as core_rules
    line = core_rules.resolve_trend(a.content, a.state.world, "front", a.state.player.location)
    if line is None:
        pytest.skip("這一處不在戰線上")
    before = core_rules.world_trend_value(a.state.world, a.content, line)
    hours(a, a.content.config.yiwen.verdict_hours)
    tick(a)
    assert settled(a).side == "guan"
    after = core_rules.world_trend_value(a.state.world, a.content, line)
    goal = dict(next(f.goals for f in a.content.scenario.factions if f.id == "guan"))
    assert (after - before) * core_rules.resolve_goals(a.content, a.state.world, goal)[line] > 0


def test_omen_none_below_margin_or_min():
    a = _world(["guan", "huang"])
    hours(a, a.content.config.yiwen.verdict_hours)
    tick(a)
    assert settled(a).side == ""
