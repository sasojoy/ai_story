"""人物知道天下事（Joy 2026-12-01；features/companions/world_now.py，Config.figure_life.world_now）：
對話提示多一段【天下此刻】；關著一個字都不變；不給數字。正式內容 week7。"""
from __future__ import annotations

import random
import re

import pytest

from conftest import real_content
from tianxia.engine import Game
from tianxia.features.companions import companion_agent, world_now
from tianxia.state import TimelineResult


@pytest.fixture
def game(world):
    content = real_content("week7")
    content.config.figure_life.world_now = False  # 12/2 week7 打開了；這裡測關與開
    world.seed_first_season(content)
    world.open_season(content, now=0.0)
    g = Game.new(content, "沈浪", rng=random.Random(0), world=world, graduated=True)
    g.state.player.faction = "guan"
    g.state.pending_event = None
    g.sync(600.0)
    return g


def _prompt(g, cid):
    return companion_agent.build_system_prompt(g.content.characters[cid], g.state, g.content, g.world, cid)


def test_off_changes_nothing(game):
    assert game.content.config.figure_life.world_now is False
    assert world_now.prompt_lines(game.state, game.content, "huangfusong") == ""
    assert world_now.HEAD not in _prompt(game, "huangfusong")


def test_on_tells_next_beat_his_line_and_the_players_chapter(game):
    game.content.config.figure_life.world_now = True
    lines = world_now.prompt_lines(game.state, game.content, "huangfusong")
    assert lines.startswith(world_now.HEAD) and lines in _prompt(game, "huangfusong")
    # 先說他守的那一帶要來的事、再說天下最近的那一件；還沒發生的事不寫標題（不未卜先知）
    assert "眼前要來的事：一兩日內，潁川汝南一帶局勢將有大變（就在皇甫嵩守的這一帶）；另外：就在今明，朝廷那邊將有大動靜" in lines
    assert "朝廷出兵" not in lines and "此刻都還沒發生" in lines
    assert "皇甫嵩眼裡的戰局：" in lines and "一帶" in lines
    assert "玩家近來為「投軍長社」這件事正在奔走" in lines and "波才大敗朱儁" not in lines
    assert not re.search(r"\d", lines)  # 數字一個都不給


def test_last_settled_beat_is_quoted_and_clipped(game):
    game.content.config.figure_life.world_now = True
    game.state.world.timeline["uprising"] = TimelineResult(key="fixed", time=1.0, text="張角一聲令下，" + "天下響應" * 40)
    lines = world_now.prompt_lines(game.state, game.content, "huangfusong")
    assert "剛過去的事：「三十六方起義」——張角一聲令下，" in lines and "……" in lines
    assert len(lines) < 400


def test_someone_who_is_not_a_figure_still_hears_the_news(game):
    game.content.config.figure_life.world_now = True
    cid = next(c for c in game.content.characters if c not in {f.character for f in game.content.figures.values()})
    lines = world_now.prompt_lines(game.state, game.content, cid)
    assert "眼前要來的事" in lines and "眼裡的戰局" not in lines


def test_his_situation_follows_the_timetable_so_he_cannot_know_later_feats(game):
    whole = game.content.characters["huangfusong"].situation
    assert "連戰連捷" in whole and whole in _prompt(game, "huangfusong")  # 關著：照舊是他這一季的一生
    game.content.config.figure_life.world_now = True
    assert world_now.bio(game.state, game.content, "huangfusong").startswith("任北地太守")  # 朝廷還沒出兵
    game.state.world.timeline["court_mobilizes"] = TimelineResult(key="fixed", time=game.state.world.time, text="朝廷拜將。")
    now = world_now.bio(game.state, game.content, "huangfusong")
    prompt = _prompt(game, "huangfusong")
    assert now.startswith("拜左中郎將") and "駐軍長社" in now and f"此時的處境】{now}" in prompt
    assert "連戰連捷" not in prompt and "火攻" not in prompt and "擊斬" not in prompt
    game.state.world.timeline["changshe_fire"] = TimelineResult(key="guan", time=game.state.world.time, text="長社一戰。")
    assert "對過陣" in world_now.bio(game.state, game.content, "huangfusong")  # 打完了：不寫誰贏（這一季可能跟史書不一樣）
    assert world_now.bio(game.state, game.content, "hejin") == "" and game.content.characters["hejin"].situation in _prompt(game, "hejin")  # 沒分段的照舊


def test_the_staged_situations_pass_their_check():
    from tianxia.features.companions import checks

    content = real_content("week7")
    problems = []
    checks.check_now_bios(content, lambda ok, msg: problems.append(msg) if not ok else None)
    assert problems == []
    assert {"huangfusong", "luzhi", "zhujun", "sunjian", "dongzhuo"} <= set(world_now._bios())
    beats = {e.id for e in content.timetable}
    for cid, stages in world_now._bios().items():  # 驗證在對不上的時刻表會整份跳過：正式內容這裡守每一個都對得上
        assert cid in content.characters and all(s["until"] in beats for s in stages[:-1]), cid


def test_a_word_that_counts_lends_weight_to_the_next_beat_on_his_line(game):
    s, c = game.state, game.content
    assert world_now.lend(s, c, "huangfusong") == [] and not s.world.chapter_weights  # 關著：一個字、一筆帳都沒有
    c.config.figure_life.world_now = True
    out = world_now.lend(s, c, "huangfusong")
    assert len(out) == 1 and "皇甫嵩" in out[0]
    (beat, book), = s.world.chapter_weights.items()
    assert book == {"guan": c.config.figure_life.world_now_weight}
    event = next(e for e in c.timetable if e.id == beat)
    assert event.kind == "showdown" or event.roll_side is not None  # 只加在章回推得動的那一種
    assert world_now.lend(s, c, "bocai") == [] and book == {"guan": c.config.figure_life.world_now_weight}  # 對面的人：不替對面加
    s.player.faction = None
    assert world_now.lend(s, c, "huangfusong") == []  # 散人不算


def test_before_a_beat_a_figure_on_your_side_writes_to_call_you(game):
    from tianxia.features.companions import letters

    s, c = game.state, game.content
    cfg = c.config.figure_life
    s.player.affinities["huangfusong"] = 100
    cfg.world_now_call_days = 999.0
    assert letters._call_letter(s, c) is None  # 關著：沒有這封信
    cfg.world_now = True
    letter = letters._call_letter(s, c)
    assert letter is not None and letter.kind == "求援" and letter.mood == letters.CALL and letter.task is None
    assert c.figures[next(f for f, fig in c.figures.items() if fig.character == letter.sender)].faction == "guan"
    event = next(e for e in c.timetable if e.id == letter.about)
    assert event.title not in letter.text  # 標題多半就是史書上的結果
    s.player.letters.append(letter)
    again = letters._call_letter(s, c)
    assert again is None or again.about != letter.about  # 同一件大事只來一封
    note = letters.request(s, c)
    assert note is not None and note.mood == letters.CALL  # 鎖外照他的口氣重寫
    cfg.world_now_call_days = 0.0
    s.player.letters.clear()
    assert letters._call_letter(s, c) is None
