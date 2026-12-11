"""探索空段第二輪（Joy 2026-12-09「試試看吧 開始做 第一個採用 不要每趟都有的」；開關 Config.jianfa.explore_errands，探索包 errands.py）：
連兩下空段第三下一定有正事（單次、連續五次接著算）、嘍囉見你就退（收穫照給、不掉血）、一處事件看完一輪歇到隔天並往外指。"""
from __future__ import annotations

from jianfa_kit import jianfa_game, ready

from conftest import real_content
from tianxia.core.option import IDLE_MARK
from tianxia.features.explore import errands, explore_actions, explore_rules


def _go(game, loc):
    p = game.state.player
    p.stamina, p.location = 100, loc
    _settle(game)
    return game.choose(IDLE_MARK)


def _settle(game):
    """把端出來的事（事件、路上撞見的孩子……）都了結，回到探索按得下去。"""
    for _ in range(8):
        opts = [o for o in game.options(odds=False) if o.enabled]
        if any(o.id == IDLE_MARK for o in opts) or not opts:
            return
        game.choose(opts[-1].id)


def test_profiles_turn_it_on_and_config_keeps_it_off():
    assert real_content("week7").config.jianfa.explore_errands
    assert real_content("season21").config.jianfa.explore_errands
    assert not real_content().config.jianfa.explore_errands


def test_never_three_empty_beats_in_a_row_and_the_count_runs_across_trips(monkeypatch):
    game = ready(jianfa_game("week7"), side="guan", loc="yingchuan_wilds", level=45)
    loc = game.content.locations["yingchuan_wilds"]
    run = longest = 0
    forced = 0
    for _ in range(60):
        before = errands.dry_count(game, loc)
        msgs = _go(game, "yingchuan_wilds")
        empty = errands.dry_count(game, loc) > 0
        if before >= game.content.config.jianfa.errand_empty_max:
            forced += 1
            assert not empty  # 連兩下空段之後這一下一定是正事
            assert game._beat["kind"] in (explore_rules.EVENT, explore_rules.INSIGHT), msgs[0]
        run = run + 1 if empty else 0
        longest = max(longest, run)
        _settle(game)
    assert longest <= 2 and forced > 0


def test_fodder_flees_gives_the_win_and_costs_no_blood():
    game = ready(jianfa_game("week7"), side="guan", loc="yingchuan_wilds", level=45)
    p = game.state.player
    seen = 0
    for _ in range(40):
        p.member.neili, p.member.injury = None, 0.0
        msgs = _go(game, "yingchuan_wilds")
        if game._beat and game._beat["kind"] == explore_rules.ENCOUNTER and game._beat["won"]:
            seen += 1
            assert "配不上你" not in msgs[0]
            assert p.member.neili is None and p.member.injury == 0.0  # 不掉血
            assert not any(m.startswith(errands.HURT) for m in msgs[1:])
            assert "經驗" in msgs[1] or "心得" in msgs[1]  # 收穫照給（打過折的）
        _settle(game)
    assert seen > 0
    assert "yingchuan_wilds" in p.explore_errand.get("known", "")


def test_a_place_rests_after_a_full_round_and_points_outward():
    game = ready(jianfa_game("week7"), side="guan", loc="yingchuan", level=35)
    s, c = game.state, game.content
    loc = c.locations["yingchuan"]
    from tianxia import events as event_rules
    from tianxia.events import event_candidates
    for e in event_candidates(s, c, "explore", "common"):  # 這一輪都看過了
        key = event_rules.rotation_pool(e, "yingchuan", "explore")
        if key:
            s.player.event_rounds.setdefault(key, []).append(e.id)
    assert errands.round_done(game)
    lines = []
    for _ in range(30):
        msgs = _go(game, "yingchuan")
        if game._beat["kind"] == explore_rules.EVENT and s.pending_event is None:
            lines.append(msgs[0])
        _settle(game)
        if lines:
            break
    assert lines and any(x in lines[0] for x in ("都碰過了", "沒什麼新鮮事"))
    assert errands.quiet_today(game, loc)
    point = errands.point_of(game)
    assert point is None or point["place"] in c.locations


def test_switch_off_writes_nothing():
    game = ready(jianfa_game("week7"), side="guan", loc="yingchuan_wilds", level=45)
    game.content.config.jianfa.explore_errands = False
    for _ in range(15):
        _go(game, "yingchuan_wilds")
        _settle(game)
    assert game.state.player.explore_errand == {}
    assert explore_actions.outing_rare  # 歇著的地方奇遇照擲那一支在
