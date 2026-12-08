"""章回抉擇改版（Joy 2026-12-04「照這份，先做第二回兩邊」）：第二回長社火攻兩邊的抉擇有後果——
牽動那一行、主將照你做的事點職位、全服那一行（草澤裡的人逃出多少）、此役卡、軍議講過的話接進章回、黃巾那一邊接官軍留下的旗標。
用正式內容 week7。"""
from __future__ import annotations

import random

from jianfa_kit import jianfa_game, ready
from test_chapters import _do_g1, _game, _go, _pick, _scene

from tianxia import chapters, timetable
from tianxia.characters import name_key
from tianxia.rules import check_condition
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


# ── 第二批：第一回、第三回兩邊（Joy 2026-12-08 PM 轉「接著做後兩批」）──────────────────────

G1, H1, G3, H3 = "ch_guan_1", "ch_huang_1", "ch_guan_3", "ch_huang_3"
WAN = "wancheng"


def _late(side: str, loc: str, settled: tuple[tuple[str, str], ...]):
    """大事已經結算過才投靠：直接開那一方此刻的那一回（同 test_joining_late）。"""
    game = ready(jianfa_game("week7"), side=side, loc=loc, level=20)
    s = game.state
    s.player.storylines.clear()
    s.player.faction = None
    for event_id, key in settled:
        s.world.timeline[event_id] = TimelineResult(key=key, time=s.world.time)
    s.player.faction = side
    s.player.stats["silver"] = 500
    game._story_tick()  # noqa: SLF001
    return game


def _g1_to_zhujun(game, letter: str) -> None:
    _scene(game, "chg1_gate")
    _pick(game, "往城隍廟去")
    _pick(game, "沒有。我是來吃飯的")
    _go(game, "yingchuan_wilds")
    _scene(game, "chg1_road")
    _pick(game, letter)
    assert game.state.pending_event == "chg1_zhujun"


def test_chapter_one_letter_on_time_or_late_changes_how_hard_zhu_jun_is_to_move():
    game = _game()
    _g1_to_zhujun(game, "帶他們回城")
    choice = next(c for c in game.content.events["chg1_zhujun"].choices
                  if c.text.startswith("「怕。") and check_condition(c.condition, game.state, game.content))
    assert choice.check.shift == 1  # 晚到：難一級
    assert "ch_family_in" in game.state.world.flags
    game = _game()
    _g1_to_zhujun(game, "告訴他們繞去陽翟")
    choice = next(c for c in game.content.events["chg1_zhujun"].choices
                  if c.text.startswith("「怕。") and check_condition(c.condition, game.state, game.content))
    assert choice.check.shift == 0


def test_chapter_one_council_speech_moves_zhu_jun_without_a_roll_and_huang_hears_of_it():
    game = _game()
    w, key = game.state.world, name_key(game.state.player.name)
    w.junyi = JunyiWorld(seats={"yingchuan|guan": JunyiSeat(said={key: ["jianshou", 1.0, "策"]})})
    _g1_to_zhujun(game, "告訴他們繞去陽翟")
    _pick(game, "行軍帳裡議過了")
    progress = game.state.player.storylines[G1]
    assert progress.marks["勸朱"] == 1 and "ch_zhujun_moved" in w.flags
    _go(game, "changshe")
    _scene(game, "chg1_back")
    _pick(game, "跟他上門樓")
    assert game.state.world.chapter_weights["bocai_routs_zhujun"] == {"guan": 2.0}  # 1 ＋ 勸朱 1


def test_the_family_brought_into_town_gives_oil_in_chapter_two():
    game = _game()
    _do_g1(game, letter="帶他們回城")
    _scene(game, "chg2_tower")
    _pick(game, "「我去。」")
    _scene(game, "chg2_lei")
    _pick(game, "我不能答應你")
    _go(game, "yingchuan_wilds")
    _scene(game, "chg2_marsh")
    _pick(game, "放他走")
    _pick(game, "走過去")
    _go(game, "changshe")
    _scene(game, "chg2_straw")
    _pick(game, "把那罐油交上去")
    assert game.state.player.storylines[G2].marks["灶房油"] == 1


def test_huang_chapter_one_tying_up_the_headman_makes_chapter_two_easier():
    game = ready(jianfa_game("week7"), side="huang", loc="huangjin_camp", level=20)
    game._story_tick()  # noqa: SLF001
    _scene(game, "chh1_gate")
    _pick(game, "去見渠帥")
    _pick(game, "「恨的。」")
    assert game.state.player.storylines[H1].marks["前營"] == 1
    _go(game, "yingchuan_wilds")
    _scene(game, "chh1_village")
    view = {v["act"]: v.get("stakes") for v in event_option_view(game).values()}
    assert view["開他的倉，把糧分給喝過符水的人"] == "這一里的人・你的名字"
    _pick(game, "把他綁回營裡")
    assert "ch_lizheng_bound" in game.state.world.flags
    _go(game, "huangjin_camp")
    _scene(game, "chh1_fire")
    _pick(game, "睡吧")
    game.state.world.timeline["bocai_routs_zhujun"] = TimelineResult(key="成", time=game.state.world.time)
    game._story_tick()  # noqa: SLF001
    _go(game, "yingchuan_wilds")
    _scene(game, "chh2_siege")
    _pick(game, "去波才帳前")
    assert any(label.startswith("「綁回來的里正說，這幾天刮東北風。」") for label in _labels(game))


def test_wancheng_promise_kept_with_sway_saves_the_street_and_names_you_vanguard():
    game = _late("guan", "nanyang_wilds", (("bocai_routs_zhujun", "成"), (BEAT, "guan:險勝")))
    assert G3 in game.state.player.storylines
    _scene(game, "chg3_qinjie")
    _pick(game, "混進城去")
    _go(game, "wan_city")
    _scene(game, "chg3_shop")
    view = {v["act"]: v.get("stakes") for v in event_option_view(game).values()}
    assert view["「我答應你。」"] == "這道水門・這一條街・你在那一仗的位置"
    _pick(game, "「我答應你。」")
    _go(game, "nanyang_wilds")
    _scene(game, "chg3_ladder")
    _pick(game, "替秦頡跑一趟")
    s, w = game.state, game.state.world
    assert w.council[WAN]["guan"].roles[name_key(s.player.name)] == "str"  # 拿到水門：先登
    assert w.chapter_tally[WAN] == 1.0 and w.chapter_weights[WAN] == {"guan": 2.0}
    event = timetable.find(game.content, WAN)
    lines = timetable.resolve(s, game.content, event, random.Random(1), key="guan:險勝")
    assert any("宛城城南那幾條街，燒了一半。" in line for line in lines)  # 險勝起點 1，帳 1 不滿一段
    assert "wan_south_half" in w.flags
    game._story_tick()  # noqa: SLF001
    progress = s.player.storylines[G3]
    assert progress.ending == "win_kept" and "ch_wei_street_kept" in w.flags
    assert "韋三娘的荷葉" in str(s.player.keepsakes)


def test_huang_wancheng_reads_the_grain_and_people_brought_from_changshe():
    from tianxia.state import StoryProgress

    game = _late("huang", "wan_city", (("bocai_routs_zhujun", "成"), (BEAT, "huang:險勝")))
    s, w = game.state, game.state.world
    assert H3 in s.player.storylines
    s.player.storylines[H2] = StoryProgress(line=H2, marks={"搶糧": 1, chapters.DONE: 1}, ending="win")
    w.flags.add("changshe_out_most")
    _scene(game, "chh3_zhang")
    _pick(game, "把長社搶出來的糧交給他")
    _scene(game, "chh3_shop")
    _pick(game, "報給張曼成")
    _scene(game, "chh3_hold")
    _pick(game, "帶長社逃過來的人上城")
    marks = s.player.storylines[H3].marks
    assert marks["帶糧"] == marks["報"] == marks["帶人"] == 1
    assert w.chapter_weights[WAN] == {"huang": 3.0}  # 1 ＋ 報 1 ＋ 帶糧 0.5 ＋ 帶人 0.5
    assert w.chapter_tally[WAN] == -1.0
