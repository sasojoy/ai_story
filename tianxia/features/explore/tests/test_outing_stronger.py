"""走一趟打輸了，結算卡上指一條變強的路（Joy 2026-12-20「如果野外戰敗，應該指引玩家修煉武學或是指導獲得/合成意境」；
探索包 stronger.py）：照身上的東西挑，意境一條、武學一條，鈕帶到最後那一層。只讀，不動存檔。用正式內容（season21）。"""
from __future__ import annotations

import pytest
from test_outing import ENC, MAT, _draws, _game

from tianxia import arts as arts_mod, insights, might, team
from tianxia.features.explore import outing_rules, stronger


def _lose(game):
    with _draws(ENC, MAT, MAT, tier="落敗"):
        game.outing_go(3)
    assert game.state.player.outing.end == outing_rules.LOST
    return game.outing_view()["trip"]


def _learn(game, *ids: str) -> None:
    s = game.state
    for i in ids:
        insights.learn(s, game.content, game.world, i)


def _snap(game) -> str:
    return game.state.player.model_dump_json()


def test_a_fresh_loser_hears_where_insights_come_from_and_that_the_fight_still_counted():
    game = _game()
    trip = _lose(game)
    st = trip["stronger"]
    assert st["head"] == "怎麼變強"
    ins, art = st["lines"]
    assert "【基礎" in ins["say"] and "有所感" in ins["say"] and "潁水河畔最容易悟到「" in ins["say"] and ins["go"] == ""
    assert art["say"] == stronger.PRACTICE_SAY and art["go"] == ""  # 打了才升的季：這一仗也長了熟練
    assert team.fight_practice_on(game.state, game.content)


@pytest.mark.slow
def test_an_insight_in_hand_is_pointed_at_its_card_with_the_might_it_adds():
    game = _game()
    _learn(game, "feng")
    now = might.now(game.state, game.content, game.world)
    line = _lose(game)["stronger"]["lines"][0]
    assert line["go"] == "ins:feng" and line["label"] == stronger.SLOT_GO
    assert line["say"].startswith("「風」還沒裝上。裝進【")
    # 剛出道戰力低，四捨五入看不出差：不寫數字；看得出差就寫「戰力 a → b」
    then = might.best_place(game.state, game.content, game.world, "feng")["might"]
    assert then == now and "戰力" not in line["say"] and "空槽" in line["say"]
    game.state.player.member.wugong_level = 10
    game.state.player.member.neigong_level = 10
    now, then = might.now(game.state, game.content, game.world), might.best_place(game.state, game.content, game.world, "feng")["might"]
    assert then > now
    assert f"戰力 {now} → {then}" in stronger.advice(game)[0]["say"]
    assert arts_mod.where_slotted(game.state, "feng") is None  # 只指路，不替他裝
    again = _snap(game)
    stronger.advice(game)
    assert _snap(game) == again


@pytest.mark.slow
def test_two_slotted_insights_point_at_the_furnace_with_both_already_in():
    game = _game()
    _learn(game, "feng", "huo")
    s, c, w = game.state, game.content, game.world
    m = s.player.member
    arts_mod.slot(s, c, w, m.wugong_id, "feng")
    arts_mod.slot(s, c, w, m.wugong_id, "huo")
    line = _lose(game)["stronger"]["lines"][0]
    assert line["go"] in ("forge:feng+huo", "forge:huo+feng") and line["label"] == stronger.FORGE_GO
    assert "「風」" in line["say"] and "「火」" in line["say"] and "煉製" in line["say"]


@pytest.mark.slow
def test_a_stronger_art_in_the_library_is_pointed_at_with_the_might_it_adds():
    game = _game()
    s, c, w = game.state, game.content, game.world
    skill = c.skills["menke_jian"]  # 上品武學（門客劍）
    from tianxia import library
    library.store_art(s, library.content_art(skill.id, skill.name, skill.kind, skill.attribute, skill.quality, lean=skill.lean, affinity=skill.affinity))
    then = might.with_art(s, c, w, skill.id)
    assert then > might.now(s, c, w)
    line = _lose(game)["stronger"]["lines"][-1]
    assert line["go"] == f"lib:{skill.id}" and line["label"] == stronger.SWITCH_GO
    assert f"【{skill.name}】比身上的【基礎拳腳】強" in line["say"]


def test_no_advice_when_the_trip_was_not_lost_or_the_switch_is_off():
    game = _game()
    with _draws(ENC, MAT, MAT, tier="大勝"):
        game.outing_go(3)
    assert "stronger" not in game.outing_view()["trip"]
    off = _game()
    off.content.config.jianfa.outing_stronger = False
    assert "stronger" not in _lose(off)
