"""出門一趟碰上的事件了結給經驗（Joy 2026-12-02「處理那些事件角色應該也要漲經驗」、決定卡選「共用額度」）：Config.jianfa.event_exp 每 10 級一檔，
檢定沒過給 event_exp_fail；跟遭遇共用一天的場數（fights_today）照疲勞打折；不是仗，45 級以後換心得。只認這一趟端出來的那一則。"""
from __future__ import annotations

from unittest import mock

import pytest
from jianfa_kit import jianfa_game, ready

from tianxia import growth, story_base, team
from tianxia.core import event_check
from tianxia.features.explore import explore_actions
from tianxia.features.explore import explore_rules as explore_one

pytestmark = pytest.mark.whole_content


def _town(level: int, table=(3, 5, 7, 8, 10)):
    game = ready(jianfa_game(), loc="yingchuan", level=level)
    game.content.config.guard.enabled = False  # 親衛隊長撞見那個孩子不擋在事件前面
    game.content.config.jianfa.event_exp = list(table)
    return game


def _meet_and_settle(game, success: bool = True) -> list[str]:
    """在城裡出門一趟碰上事件，按第一顆固定選項了結（檢定照 success）。回按下去那一下的訊息。"""
    p = game.state.player
    p.stamina = 250.0
    with mock.patch.object(explore_one, "draw", return_value="event"), mock.patch.object(story_base, "roll_start", return_value=None):
        game.choose("act:explore")
    assert game.state.pending_event and p.outing_event == game.state.pending_event
    event = game.content.events[game.state.pending_event]
    plain = [i for i, ch in enumerate(event.choices) if not ch.combat]
    index = next((i for i in plain if event.choices[i].check), None) if not success else plain[0]
    if index is None:  # 抽到的這一則沒有檢定：換一則有檢定的端出來（同一趟、照樣記成這一趟的）
        event = next(e for e in game.content.events.values() if any(ch.check and not ch.combat for ch in e.choices))
        game._present(event)
        p.outing_event = event.id
        index = next(i for i, ch in enumerate(event.choices) if ch.check and not ch.combat)
    with mock.patch.object(event_check, "roll_check", return_value=success):
        return game.choose(f"choice:{index}")


def test_settling_an_outing_event_pays_the_level_band():
    game = _town(15)
    p = game.state.player
    before = p.member.exp
    msgs = _meet_and_settle(game)
    assert "經驗 +5" in msgs and p.member.exp == before + 5
    assert p.outing_event == "" and p.fights_today == 1  # 給完清掉、記一場


def test_a_failed_check_pays_half():
    game = _town(25)
    msgs = _meet_and_settle(game, success=False)
    assert f"經驗 +{round(7 * 0.5)}" in msgs


def test_it_shares_the_daily_count_with_fights():
    game = _town(15)
    p = game.state.player
    p.fight_day, p.fights_today = game._pill_day(), 20  # 今天已經打了 20 場遭遇：這一則是第 21 場
    msgs = _meet_and_settle(game)
    assert f"經驗 +{round(5 * growth.fatigue_factor(game.content.config.jianfa, 21))}" in msgs and p.fights_today == 21


def test_past_45_it_turns_into_xinde():
    game = _town(46)
    p = game.state.player
    exp, xinde = p.member.exp, p.stats.get("xinde", 0)
    msgs = _meet_and_settle(game)
    assert p.member.exp == exp and not any(m.startswith("經驗 +") for m in msgs)
    assert team.CAPPED_XINDE.format(n=10 // 5) in msgs and p.stats["xinde"] >= xinde + 10 // 5


def test_an_empty_table_gives_nothing():
    game = _town(15, table=())
    p = game.state.player
    exp = p.member.exp
    msgs = _meet_and_settle(game)
    assert p.member.exp == exp and p.fights_today == 0 and not any(m.startswith("經驗 +") for m in msgs)


def test_only_the_event_this_outing_brought_pays():
    game = _town(15)
    p = game.state.player
    event = next(e for e in game.content.events.values() if e.choices and not any(ch.combat or ch.check for ch in e.choices))
    game._present(event)  # 不是出門一趟端出來的（例：串下一則、別的行動）
    exp = p.member.exp
    game.choose("choice:0")
    assert p.member.exp == exp and p.outing_event == ""


def test_the_band_table():
    cfg = _town(1).content.config.jianfa
    assert [explore_actions.event_level_exp(cfg, lv) for lv in (1, 9, 10, 25, 39, 40, 50)] == [3, 3, 5, 7, 8, 10, 10]
