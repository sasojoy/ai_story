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
