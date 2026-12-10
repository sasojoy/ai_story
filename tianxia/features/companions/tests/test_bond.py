"""交情線（Joy 2026-12-09「先做甲+丙」；Config.jianfa.bond）：甲、人物在自己的下一件大事前託你一件事，辦成了記進那一件的章回帳；
丙、你們之間（交情紀事）：他記得你替他做過、失約過的事，寫進對話提示與往來紀錄，換季收成一句帶走。正式內容 week7（開關開著）；模型一律是假的。"""
from __future__ import annotations

import pytest

from stances_kit import DAY, HOUR, LUZHI, at, real_game
from tianxia.features.companions import bond, companion_agent, errands, letters
from tianxia.state import BondNote

pytestmark = pytest.mark.slow

QINJIE = "qinjie"
WAN = "zhangmancheng_wan"  # week7 第 0.42 天（36000 秒）：張曼成攻宛


def _reach(g):
    return lambda cid: letters._reachable(g.state, g.content, cid, floor=g.content.config.jianfa.errand_affinity)


def _off(c):
    c.config.jianfa.bond = False


def test_a_figure_asks_for_help_before_his_next_great_event_and_it_ends_there():
    g = real_game("week7")
    s, c = g.state, g.content
    s.player.affinities[QINJIE] = s.player.affinities[LUZHI] = 50
    at(g, g.now + 60)
    [e] = s.player.errands
    assert (e.figure, e.errand) == (QINJIE, "qinjie_wan_letter")  # 最早到的那一件大事，排在盧植每週那一件前面
    assert e.expires == errands.beat_when(s, c, WAN) == 36000  # 期限不超過那一件大事
    assert letters.find(s, e.letter).kind == "託付"


def test_too_soon_too_far_or_already_happened_is_not_offered():
    g = real_game("week7")
    s, c = g.state, g.content
    for f in c.figures.values():
        if f.character:
            s.player.affinities[f.character] = 50
    reach = _reach(g)
    assert [d.id for _, d in errands.beat_pool(s, c, reach)] == ["qinjie_wan_letter"]
    c.config.jianfa.bond_window_days = 0.3  # 36000 秒 > 0.3 天：太遠
    assert errands.beat_pool(s, c, reach) == []
    c.config.jianfa.bond_window_days = 2.0
    s.world.time = 36000 - 2 * HOUR  # 只剩兩個時辰（< bond_lead_hours 3）：太趕，換下一件
    assert {d.beat for _, d in errands.beat_pool(s, c, reach)} == {"bocai_routs_zhujun"}
    s.player.faction = None  # 散人：哪一邊的人都會託
    assert {fid for fid, _ in errands.beat_pool(s, c, reach)} == {"zhujun", "huangfusong", "bocai", "liupi"}
    s.player.faction = "guan"
    s.world.timeline["bocai_routs_zhujun"] = s.world.time  # 已經發生過了
    assert errands.beat_when(s, c, "bocai_routs_zhujun") is None
    assert {d.beat for _, d in errands.beat_pool(s, c, reach)} == {"changshe_fire"}


def test_finishing_it_lends_to_the_chapter_and_he_remembers():
    g = real_game("week7")
    s, c = g.state, g.content
    s.player.affinities[QINJIE] = 50
    errands.give(s, c, QINJIE, "qinjie_wan_letter")
    e = s.player.errands[-1]
    s.player.location = e.target
    msgs = g.choose(f"errand:deliver:{e.id}")
    assert e.status == "done"
    assert s.world.chapter_weights[WAN]["guan"] == pytest.approx(c.config.jianfa.bond_weight)
    assert errands.LENT.format(title="張曼成攻殺南陽太守", who="秦頡") in msgs, msgs
    [n] = bond.of(s, QINJIE)
    assert n.kind == "done" and n.text.startswith("替秦頡") and n.text.endswith("辦成了。")
    prompt = bond.prompt_lines(s, c, QINJIE, "秦頡")
    assert prompt.startswith(bond.HEAD) and "交給南陽太守褚貢" in prompt and "秦頡記得這些事" in prompt
    full = companion_agent.build_system_prompt(c.characters[QINJIE], s, c, g.world, QINJIE)
    assert bond.HEAD in full and "交給南陽太守褚貢" in full


def test_lapsed_and_declined_are_remembered_as_misses():
    g = real_game("week7")
    s, c = g.state, g.content
    s.player.affinities[QINJIE] = s.player.affinities[LUZHI] = 50
    errands.give(s, c, QINJIE, "qinjie_wan_letter")
    g._save_season()
    at(g, g.now + DAY)
    assert s.player.errands[0].status == "lapsed"
    other = errands.give(s, c, LUZHI, "luzhi_letter")
    assert g.decline_letter(other.id)
    kinds = [n.kind for n in s.player.bond_notes]
    assert kinds[:1] == ["lapsed"] and "declined" in kinds
    view = bond.view(s, c, QINJIE)
    assert view["notes"][0]["miss"] and view["notes"][0]["stamp"].startswith("第 ")


def test_notes_keep_only_the_newest_and_last_season_reads_as_one_line():
    g = real_game("week7")
    s, c = g.state, g.content
    c.config.jianfa.bond_keep = 3
    for i in range(5):
        bond.note(s, c, QINJIE, "done", f"替秦頡辦第{i}件事，辦成了。")
    bond.note(s, c, QINJIE, "lapsed", "秦頡託你一件事，你沒有去。")
    assert [n.text[:6] for n in s.player.bond_notes] == ["替秦頡辦第3", "替秦頡辦第4", "秦頡託你一件"]
    assert bond.view(s, c, QINJIE)["past"] == "" and len(bond.view(s, c, QINJIE)["notes"]) == 3
    s.player.season_number += 1  # 換季：紀事照帶（carried），這一季是空的，上一季收成一句
    line = "上一季你替秦頡辦成過 2 件事，沒辦成 1 件，最後一件是替秦頡辦第4件事，辦成了。"
    assert bond.of(s, QINJIE) == [] and bond.view(s, c, QINJIE) == {"notes": [], "past": line}
    assert line.rstrip("。") in bond.prompt_lines(s, c, QINJIE, "秦頡")
    bond.note(s, c, QINJIE, "done", "替秦頡送信，辦成了。")
    s.player.season_number += 1
    bond.note(s, c, LUZHI, "done", "替盧植送信，辦成了。")  # 再早一季的丟掉
    assert [n.season for n in s.player.bond_notes] == [s.player.season_number - 1, s.player.season_number]
    assert bond.summary(c, QINJIE, [BondNote(figure=QINJIE, at=0, kind="lapsed", text="x")]) == "上一季秦頡託過你 1 件事，一件也沒辦成。"


def test_switched_off_nothing_changes():
    g = real_game("week7", setup=_off)
    s, c = g.state, g.content
    s.player.affinities[QINJIE] = s.player.affinities[LUZHI] = 50
    at(g, g.now + 60)
    assert all(errands.find_def(c, e.figure, e.errand).beat is None for e in s.player.errands)
    assert errands.beat_pool(s, c, _reach(g)) == []
    bond.note(s, c, QINJIE, "done", "替秦頡送信，辦成了。")
    assert s.player.bond_notes == [] and bond.prompt_lines(s, c, QINJIE, "秦頡") == "" and bond.view(s, c, QINJIE) is None
    errands.give(s, c, QINJIE, "qinjie_wan_letter")
    assert errands.lend(s, c, s.player.errands[-1]) == []
    dumped = s.player.model_dump(mode="json", exclude_defaults=True)
    assert "bond_notes" not in dumped


def test_liu_bei_and_his_brothers_ask_before_his_plan_and_it_counts_as_a_hand():
    """盤算的託付（PlanContest.errands）：劉備拒馬河那一件公告了才託（寄信的是劉備或張飛），辦成了算你助他一臂。"""
    g = real_game("week7")
    s, c = g.state, g.content
    for cid in ("liubei", "zhangfei"):
        s.player.affinities[cid] = 50
    assert errands.beat_pool(s, c, _reach(g)) == []  # 還沒公告
    at(g, g.now + 2 * HOUR)  # week7 開季一小時就公告，到點在第 1 天晚上
    plan = next(p for p in s.world.plans if p.stop == "liubei_zoujing")
    assert not plan.settled
    [e] = s.player.errands  # 早上那封信：公告了的盤算前那一件排在最前面（劉備或張飛寄的）
    assert e.errand in ("liubei_zoujing_scout", "zhangfei_zoujing_letter") and e.figure in ("liubei", "zhangfei")
    assert e.expires == plan.due and errands.who(c, e) == c.characters[e.figure].name
    assert letters.find(s, e.letter).sender == e.figure
    assert errands.beat_pool(s, c, _reach(g)) == []  # 同一件盤算一人一件
    s.player.location = e.target
    msgs = g.choose(f"errand:{errands.VERBS[e.kind]}:{e.id}")
    assert e.status == "done" and s.player.name in plan.helpers
    assert any("拒馬河畔" in m and "助了一臂" in m for m in msgs), msgs
    assert [n.kind for n in bond.of(s, e.figure)] == ["done"]
    plan.settled, plan.won = True, True
    bond.catch_up(s, c)
    bond.catch_up(s, c)  # 只記一次
    assert [n.text for n in bond.of(s, "liubei") if n.kind == "plan_won"] == ["替劉備在拒馬河畔出了一份力，那件事成了。"]


def test_beating_a_figure_in_person_is_remembered_once_per_win():
    g = real_game("week7")
    s, c = g.state, g.content
    s.player.figure_wins["bocai"] = 2
    bond.catch_up(s, c)
    bond.catch_up(s, c)
    assert [n.kind for n in bond.of(s, "bocai")] == ["beaten", "beaten"]
    assert not bond.view(s, c, "bocai")["notes"][0]["miss"]
    s.player.figure_wins["bocai"] = 3
    bond.catch_up(s, c)
    assert len(bond.of(s, "bocai")) == 3
