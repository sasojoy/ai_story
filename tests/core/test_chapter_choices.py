"""章回抉擇改版（Joy 2026-12-04「照這份，先做第二回兩邊」）：第二回長社火攻兩邊的抉擇有後果——
牽動那一行、主將照你做的事點職位、全服那一行（草澤裡的人逃出多少）、此役卡、軍議講過的話接進章回、黃巾那一邊接官軍留下的旗標。
用正式內容 week7。"""
from __future__ import annotations

import random

from jianfa_kit import jianfa_game, ready
from test_chapters import _do_g1, _game, _go, _pick, _scene

from tianxia import chapters, timetable
from tianxia.characters import name_key
from tianxia.core.event_check import event_option_view
from tianxia.features.story.actions import story_card_view
from tianxia.state import JunyiSeat, JunyiWorld, TimelineResult

G2, H2 = "ch_guan_2", "ch_huang_2"
BEAT = "changshe_fire"


def _labels(game) -> list[str]:
    return [o.label for o in game.options() if o.enabled]


def _guan_to_marsh(game, tower: str = "「我去。」") -> None:
    """官軍第二回走到草澤那一幕（城樓 → 雷七答應 → 潁川郊野）。"""
    _do_g1(game)
    _scene(game, "chg2_tower")
    _pick(game, tower)
    _scene(game, "chg2_lei")
    _pick(game, "我會跟他說")
    _go(game, "yingchuan_wilds")
    _scene(game, "chg2_marsh")


def _guan_guide(game) -> None:
    """帶路那一條走到 wait：草澤讓小穀帶路 → 傳話給雷小乙 → 替傅燮跑一趟。"""
    _guan_to_marsh(game)
    _pick(game, "讓他帶你去看風口")
    assert game.state.pending_event == "chg2_xiaoyi"
    _pick(game, "跟他說他爹還在北門")
    _go(game, "changshe")
    _scene(game, "chg2_straw")
    _pick(game, "替傅燮跑一趟")


def _huang_game():
    """黃巾第二回：第一回的大事已經過了才投靠，直接開第二回（同 test_joining_late）。"""
    game = ready(jianfa_game("week7"), side="huang", loc="yingchuan_wilds", level=20)
    s = game.state
    s.player.storylines.clear()
    s.player.faction = None
    s.world.timeline["bocai_routs_zhujun"] = TimelineResult(key="成", time=s.world.time)
    s.player.faction = "huang"
    s.player.stats["silver"] = 500
    game._story_tick()  # noqa: SLF001
    assert H2 in s.player.storylines
    return game


def _huang_to_catch(game) -> None:
    _scene(game, "chh2_siege")
    _pick(game, "去波才帳前")
    _pick(game, "什麼也不說")
    _scene(game, "chh2_tent")
    _pick(game, "不會出事")
    _scene(game, "chh2_catch")


def test_each_choice_says_what_it_touches_under_the_button():
    game = _game()
    _guan_to_marsh(game)
    view = event_option_view(game)
    stakes = {v["act"]: v.get("stakes") for v in view.values()}
    assert stakes["讓他帶你去看風口"] == "這一把火・小穀・你在那一仗的位置"
    assert stakes["放他走"] == "小穀・今夜的火"
    assert "叫他回去，先把老人孩子帶出草澤" not in stakes  # 城樓上沒提種地的人、軍議也沒說安民：這一顆不出來


def test_asking_about_the_farmers_on_the_tower_opens_the_mercy_choice_in_the_marsh():
    game = _game()
    _guan_to_marsh(game, tower="草澤裡還有種地的人")
    assert "叫他回去，先把老人孩子帶出草澤" in _labels(game)
    _pick(game, "叫他回去")
    w = game.state.world
    assert {"ch_xiaogu_warned", "ch_marsh_told"} <= w.flags


def test_the_guide_path_weighs_more_gets_the_vanguard_post_and_pushes_the_marsh_tally_down():
    game = _game()
    _guan_guide(game)
    s, w = game.state, game.state.world
    progress = s.player.storylines[G2]
    assert progress.stage == chapters.WAIT and progress.marks[chapters.DONE] == 1
    assert w.chapter_weights[BEAT] == {"guan": 2.0}  # 1 ＋ 帶路 1.5 − 傳話 0.5
    assert w.council[BEAT]["guan"].roles[name_key(s.player.name)] == "str"  # 主將點你當先鋒
    assert w.chapter_tally.get(BEAT, 0.0) == 0.0  # 帶路 −1、傳話 +1
    assert "ch_xiaogu_guide" in w.flags and "ch_xiaoyi_warned" in w.flags


def test_the_beat_announcement_carries_the_marsh_line_and_sets_its_flag():
    game = _game()
    s, w = game.state, game.state.world
    w.chapter_tally[BEAT] = 3.0  # 兩邊合起來往「多」推了一段
    event = timetable.find(game.content, BEAT)
    lines = timetable.resolve(s, game.content, event, random.Random(1), key="guan:大勝")
    assert any("草澤裡的人，逃出來一半。" in line for line in lines)  # 大勝起點是「沒幾個」，推一段
    assert "changshe_out_half" in w.flags
    assert chapters.aftermath_band(w, game.content, BEAT, "huang:大勝") == 2  # 黃巾贏起點就是「多半」，夾在最高


def test_the_ending_card_shows_this_battle_because_of_you_and_whats_not_over():
    game = _game()
    _guan_guide(game)
    s = game.state
    s.world.flags.add("changshe_out_few")
    s.world.timeline[BEAT] = TimelineResult(key="guan:大勝", time=s.world.time)
    game._story_tick()  # noqa: SLF001
    progress = s.player.storylines[G2]
    assert progress.ending == "win_guide"
    assert "長社的火摺子" in str(s.player.keepsakes)
    cards = [c for c in story_card_view(game) if c["line"] == G2 and c["kind"] == "end"]
    battle = cards[-1]["battle"]
    assert battle["result"].endswith("大勝")
    assert battle["aftermath"] == "草澤裡的人，沒幾個逃得出來。"
    assert battle["role"] == game.content.config.battle.roles["str"]
    assert 1 <= len(battle["because"]) <= 3 and battle["teaser"]


def test_what_you_said_at_the_council_turns_on_the_chapter_choices():
    game = _game()
    _do_g1(game)
    w, key = game.state.world, name_key(game.state.player.name)
    w.junyi = JunyiWorld(seats={"changshe|guan": JunyiSeat(said={key: ["anmin", 1.0, "策"]}, adopted=[key])})
    game._story_tick()  # noqa: SLF001
    marks = game.state.player.storylines[G2].marks
    assert marks["議"] == 1 and marks["議anmin"] == 1 and marks["議採"] == 1
    _scene(game, "chg2_tower")
    _pick(game, "「我去。」")
    _scene(game, "chg2_lei")
    _pick(game, "我不能答應你")
    _go(game, "yingchuan_wilds")
    _scene(game, "chg2_marsh")
    assert "叫他回去，先把老人孩子帶出草澤" in _labels(game)  # 軍議講過安民，城樓上沒問也出得來


def test_huang_side_meets_the_boy_the_guan_side_used_and_trust_decides_his_fate():
    game = _huang_game()
    game.state.world.flags.add("ch_xiaogu_guide")  # 這一季有官軍讓小穀帶過路
    _huang_to_catch(game)
    _pick(game, "交給渠帥")  # 渠帥沒記你的名、軍議也沒點你：照規矩
    w = game.state.world
    assert "ch_xiaogu_taken" in w.flags and "ch_xiaogu_kept" not in w.flags
    assert game.state.player.storylines[H2].marks["問小穀"] == 1


def test_huang_side_trusted_by_the_council_keeps_the_boy():
    game = _huang_game()
    game.state.world.flags.add("ch_xiaogu_guide")
    game.state.player.storylines[H2].marks["議採"] = 1
    _huang_to_catch(game)
    _pick(game, "交給渠帥")
    w = game.state.world
    assert "ch_xiaogu_kept" in w.flags and "ch_xiaogu_taken" not in w.flags


def test_huang_rear_guard_takes_the_shield_post_and_pushes_the_tally_up():
    game = _huang_game()
    _huang_to_catch(game)
    _pick(game, "由他去")
    _scene(game, "chh2_guard")
    _pick(game, "交一份糧")
    _scene(game, "chh2_flee")
    _pick(game, "留下來斷後")
    s, w = game.state, game.state.world
    assert s.player.storylines[H2].marks[chapters.DONE] == 1
    assert w.council[BEAT]["huang"].roles[name_key(s.player.name)] == "con"
    assert w.chapter_tally[BEAT] == 1.0
    assert w.chapter_weights[BEAT] == {"huang": 1.5}  # 1 ＋ 軍需 0.5
