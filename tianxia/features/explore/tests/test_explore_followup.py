"""探索碰上的事選完之後的「後續」（Joy 2026-12-12；探索包 followup.py，開關 Config.jianfa.explore_followup）：
立了旗標、別的事件等著這個旗標的，寫那一則在哪裡、做什麼時碰上；結識了人物寫到哪裡交友見得到；留了痕跡寫這一處記了幾回。
只認探索端出來的那一則；選了沒有後續的那一顆什麼都不寫。"""
from __future__ import annotations

from unittest import mock

import pytest
from jianfa_kit import jianfa_game, ready

from tianxia.core import event_check
from tianxia.features.explore import followup

pytestmark = pytest.mark.whole_content


def _game(loc: str, on: bool = True):
    game = ready(jianfa_game("week7"), side="guan", loc=loc, level=20)
    game.content.config.guard.enabled = False
    game.content.config.jianfa.explore_followup = on
    return game


def _settle(game, event_id: str, index: int, success: bool = True) -> list[str]:
    event = game.content.events[event_id]
    game._present(event)
    game.state.player.outing_event = event.id
    with mock.patch.object(event_check, "roll_check", return_value=success):
        return game.choose(f"choice:{index}")


def _follow(msgs: list[str]) -> list[str]:
    return [m for m in msgs if m.startswith(followup.MARK)]


def test_a_flag_another_event_waits_for_says_where_and_how():
    game = _game("changshe")
    msgs = _settle(game, "kou_recruit", 1)  # 假意入夥：立 huangjin_spy，守城校尉在宛城、涿郡交友時出現
    assert _follow(msgs) == ["後續：之後到宛城、涿郡交友時，會碰上【守城校尉】。"]
    entry = game.state.journal[0]
    assert any(line.startswith(followup.MARK) for line in entry.lines)  # 江湖紀錄裡就是一行字，畫面照開頭跳小卡


def test_the_failed_side_without_a_flag_says_nothing():
    game = _game("changshe")
    assert _follow(_settle(game, "kou_recruit", 1, success=False)) == []


def test_a_choice_without_any_follow_up_says_nothing():
    game = _game("changshe")
    assert _follow(_settle(game, "kou_recruit", 2)) == []


def test_meeting_a_figure_says_where_to_find_him():
    game = _game("changshe")
    msgs = _settle(game, "meet_bocai", 0)
    said = _follow(msgs)
    assert len(said) == 1 and said[0].startswith("後續：你認得波才了。") and "交友" in said[0]


def test_a_mark_says_how_far_the_place_has_come():
    game = _game("yingshui")
    need = min(e.condition.marks_min["yingshui:救棚"] for e in game.content.events.values() if "yingshui:救棚" in e.condition.marks_min)
    msgs = _settle(game, "yc_river_shacks", 2)
    assert _follow(msgs) == [f"後續：潁水河畔的人記下了這件事（1／{need}）。再有人這樣做下去，這裡會起變化。"]


def test_switch_off_writes_nothing():
    game = _game("changshe", on=False)
    assert _follow(_settle(game, "kou_recruit", 1)) == []


def test_an_event_not_served_by_exploring_says_nothing():
    game = _game("changshe")
    event = game.content.events["kou_recruit"]
    game._present(event)
    game.state.player.outing_event = ""
    with mock.patch.object(event_check, "roll_check", return_value=True):
        assert _follow(game.choose("choice:1")) == []


@pytest.mark.parametrize("event_id,index,flag,follow", [
    ("beggar", 0, "helped_beggar", "beggar_bridge"),
    ("fisherman", 2, "huangjin_intel", "fisherman_night_boat"),
    ("drunk_token", 2, "wolf_token", "wolf_token_owner"),
])
def test_old_hooks_now_have_an_aftermath(event_id, index, flag, follow):
    """第三批：舊事件立了旗標卻沒有人讀的三處，各補一小段餘波；選完就跳後續，餘波走完旗標收掉。"""
    game = _game("yingshui")
    msgs = _settle(game, event_id, index)
    title = game.content.events[follow].title
    assert any(f"【{title}】" in m for m in _follow(msgs))
    after = game.content.events[follow]
    assert after.once and flag in after.condition.flags_all
    for choice in after.choices:
        for eff in (choice.effect, choice.fail_effect if choice.check else None):
            assert eff is None or flag in eff.flags_remove
