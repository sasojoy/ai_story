"""女子（features/heroines）：葉三娘走完〈渡口帳〉才出現在孟津渡；跟她們只是正常聊天（Joy 2026-11-30 拿掉隱線與成人內容）：
給模型的提示只寫交情、寫回來的過濾不看多熟；開過舊開關的存檔照讀。用正式內容（season21）。"""
from __future__ import annotations

from unittest import mock

import pytest
from jianfa_kit import jianfa_game, ready

from tianxia.features.explore import explore_rules as explore_one
from tianxia.features.heroines import rules
from tianxia.models import Condition
from tianxia.rules import day_seconds
from tianxia.state import GameState, StoryProgress

L, YE = "yesanniang", "yesanniang"
FORD, HILL = "mengjin_ford", "beimang_hill"


def _game(loc=FORD):
    game = ready(jianfa_game(), side="guan", loc=loc)
    game.sync(game.now)
    return game


def _ended(game, ending: str, affinity: int = 0):
    game.state.player.storylines[L] = StoryProgress(line=L, ending=ending, ended_at=game.state.world.time)
    game.state.player.affinities[YE] = affinity


def _go(game, loc: str, wait: float, event: str):
    s = game.state
    s.world.time += int(wait * day_seconds(game.content, s.world)) + 1
    s.player.location, s.player.journey = loc, None
    game.choose(f"story:{L}")
    assert s.pending_event == event


def _ids(game):
    return [o.id for o in game.options(odds=False)]


def test_she_is_not_at_the_ford_until_her_story_ends_in_one_that_keeps_her():
    game = _game()
    assert YE not in game._figures_here()
    _ended(game, "late")  # 帳沒送到：她不留
    assert YE not in game._figures_here()
    _ended(game, "chuan")
    assert YE in game._figures_here()
    game.state.player.location = HILL
    assert YE not in game._figures_here()


@pytest.mark.slow
def test_the_ledger_walked_to_the_end_where_the_boat_comes_back():
    game = _game()
    s, p = game.state, game.state.player
    start = game.content.storylines[L].start
    start.chance, start.condition = 1.0, Condition()
    with mock.patch.object(explore_one, "draw", return_value=explore_one.MATERIAL):
        game.choose("act:explore")
    assert s.pending_event == "yesanniang_1"
    game.choose("choice:0")  # 我替妳送
    _go(game, HILL, 0, "yesanniang_2")
    game.choose("choice:0")  # 打開來看
    _go(game, HILL, 0.25, "yesanniang_3")
    game.choose("choice:2")  # 不收
    _go(game, FORD, 0.25, "yesanniang_4")
    labels = [o.label for o in game.options(odds=False)]
    assert "把炭寫的那張遞給軍候" not in labels and "照你記得的真日子，說給軍候聽" in labels
    game.choose("choice:1")
    game.sync(game.now)
    assert p.storylines[L].ending == "chuan" and p.affinities[YE] > 0
    assert YE in game._figures_here()


def test_old_saves_with_the_removed_switch_still_load_and_offer_nothing():
    """Joy 2026-11-30 拿掉隱線：開過「成人內容」、走過隱線的舊存檔照讀，那兩格丟掉；此地不多任何一顆、設定頁也沒有那一格。"""
    game = _game()
    _ended(game, "chuan", 90)
    raw = game.state.model_dump(mode="json")
    raw["player"]["heroines_adult"] = True
    raw["player"]["heroines"] = {"steps": {YE: 4}, "scene": "yesanniang:4", "declined": {}}
    loaded = GameState.model_validate(raw)
    assert "heroines_adult" not in loaded.player.model_dump() and "heroines" not in loaded.player.model_dump()
    game.state = loaded
    assert YE in game._figures_here()
    assert not any(i.startswith("heroines:") for i in _ids(game))
    assert "heroines" not in game.feature_status()  # 設定頁那一格沒了


def test_the_prompt_says_who_she_is_and_keeps_it_to_friendship():
    game = _game()
    s, c = game.state, game.content
    assert rules.prompt_lines(s, c, "luzhi") == "" and rules.role(c, "luzhi") == rules.ROLE_REAL
    _ended(game, "chuan", 100)
    text = rules.prompt_lines(s, c, YE)
    assert "官倉把阿稻還給了她" in text and "不寫調情" in text and rules.role(c, YE) == rules.ROLE_OWN
    assert "成年" not in text and "相好" not in text and "熄燈" not in text


def test_what_comes_back_is_filtered_however_close_you_are():
    game = _game()
    s, c = game.state, game.content
    _ended(game, "chuan", 100)
    nar, opts, said, blocked = rules.clean(s, c, YE, "她靠過來吻了你。", ["說酒", "問船", "看河"], "")
    assert blocked and nar == rules.FALLBACK.format(name="葉三娘")
    nar, opts, said, blocked = rules.clean(s, c, YE, "燈下。", ["替她寬衣", "問船", "看河"], "妳還是少女")
    assert blocked and opts == [rules.FALLBACK_OPTION, "問船", "看河"] and said == "……"
    assert rules.clean(s, c, YE, "她把算盤推過來。", ["說酒"], "多少錢") == ("她把算盤推過來。", ["說酒"], "多少錢", False)
    assert rules.clean(s, c, "luzhi", "強迫", [], "") == ("強迫", [], "", False)  # 不是女子：原樣


def test_her_fixed_text_has_no_romance_left():
    """固定寫好的字（人物表那一位、三條奇事、結局之後）一個親密的字都沒有。"""
    import json
    from pathlib import Path

    root = Path(rules.__file__).parent / "content"
    for path in root.rglob("*.json"):
        text = path.read_text(encoding="utf-8")
        bad = [w for w in rules.BANNED if w in text and w not in rules.MINOR]
        assert not bad, f"{path.name} 有 {bad}"
        assert "成人" not in text and "隱線" not in text
    for hd in json.loads((root / "heroines.json").read_text(encoding="utf-8")).values():
        if isinstance(hd, dict):
            assert set(hd) <= {"line", "endings", "stay"}


def _walk(game, line: str, steps: list[tuple[str | None, float, str, int]]):
    """從探索擲中開到最後一步：steps 每一步是（地點〔None 是第一幕，探索開的〕、等幾天、端出的事件、按第幾顆）。"""
    s = game.state
    start = game.content.storylines[line].start
    start.chance, start.condition = 1.0, Condition()
    for loc, wait, event, pick in steps:
        if loc is None:
            with mock.patch.object(explore_one, "draw", return_value=explore_one.MATERIAL):
                game.choose("act:explore")
        else:
            s.world.time += int(wait * day_seconds(game.content, s.world)) + 1
            s.player.location, s.player.journey = loc, None
            game.choose(f"story:{line}")
        assert s.pending_event == event
        with mock.patch("random.Random.random", return_value=0.0):  # 檢定一律過
            game.choose(f"choice:{pick}")
    game.sync(game.now)
    return s.player.storylines[line]


def test_su_gu_stays_where_her_ending_sends_her():
    game = _game(loc="julu_altar")
    p = game.state.player
    p.storylines["sugu"] = StoryProgress(line="sugu", ending="zuihou", ended_at=game.state.world.time)
    assert "sugu" in game._figures_here()  # 最後一扇：留在道壇（talk_at）
    p.storylines["sugu"].ending = "sui"
    assert "sugu" not in game._figures_here()  # 隨地公將軍去：在下曲陽
    p.location = "xiaquyang"
    assert "sugu" in game._figures_here()
    p.storylines["sugu"].ending = "huijia"
    p.location = "guangzong"
    assert "sugu" in game._figures_here()


@pytest.mark.slow
def test_white_earth_walked_to_going_home():
    game = _game(loc="julu_altar")
    progress = _walk(game, "sugu", [(None, 0, "sugu_1", 1), ("xiaquyang", 0, "sugu_2", 1), ("guangzong", 0.25, "sugu_3", 0),
                                    ("julu_altar", 0.25, "sugu_4", 0)])
    assert progress.ending == "huijia" and progress.marks.get("問") == 1 and progress.marks.get("說") == 1
    assert game.state.player.affinities["sugu"] > 0 and "sugu" not in game._figures_here()
    game.state.player.location = "guangzong"
    assert "sugu" in game._figures_here()


@pytest.mark.slow
def test_the_ghostwriter_gives_her_brother_the_draft_only_after_swapping_it():
    game = _game(loc="yingchuan")
    progress = _walk(game, "duruo", [(None, 0, "duruo_1", 0), ("yingchuan_academy", 0.25, "duruo_2", 0),
                                     ("dajiangjun_fu", 0.5, "duruo_3", 0), ("yingchuan", 0.25, "duruo_4", 1)])
    assert progress.marks.get("換") == 1 and progress.ending == "gege"
    assert "duruo" in game._figures_here()
    other = _game(loc="yingchuan")
    s = other.state
    _walk(other, "duruo", [(None, 0, "duruo_1", 0), ("yingchuan_academy", 0.25, "duruo_2", 2), ("dajiangjun_fu", 0.5, "duruo_3", 2)])
    s.world.time += int(0.25 * day_seconds(other.content, s.world)) + 1
    s.player.location = "yingchuan"
    other.choose("story:duruo")
    labels = [o.label for o in other.options(odds=False)]
    assert "把她的原稿交給杜衡" not in labels  # 沒換回原稿：給不了哥哥
