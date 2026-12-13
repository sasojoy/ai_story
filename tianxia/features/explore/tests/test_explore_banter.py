"""雜兵的對白（Joy 2026-12-12「遇到的時候、被打倒的時候增加一些隨機或是跟玩家人物有關係的對話或是一些網路梗」，選三成梗；
開關 Config.jianfa.explore_banter，探索包 banter.py）：只加字、不動數值；碰上時或打完多一句，見你就退也會接一句；猛獸不說話；
跟你有關的句子條件成立才抽得到；同一張表輪完一輪才重複。"""
from __future__ import annotations

import random
from types import SimpleNamespace

from jianfa_kit import jianfa_game, ready

from conftest import real_content
from tianxia.core.option import IDLE_MARK
from tianxia.features.explore import banter, explore_rules


def _go(game, loc):
    p = game.state.player
    p.stamina, p.location = 100, loc
    _settle(game)
    return game.choose(IDLE_MARK)


def _settle(game):
    for _ in range(8):
        opts = [o for o in game.options(odds=False) if o.enabled]
        if any(o.id == IDLE_MARK for o in opts) or not opts:
            return
        game.choose(opts[-1].id)


def _all_lines():
    data = banter.table()
    return {line for group in data.values() for pool in group.values() for line in pool}


def _spoke(story: str, lines: set[str]) -> bool:
    return "「" in story or any(x.split("{")[0][:6] in story for x in lines if not x.startswith("{"))


def test_profiles_turn_it_on_and_config_keeps_it_off():
    assert real_content("week7").config.jianfa.explore_banter
    assert real_content("season21").config.jianfa.explore_banter
    assert not real_content().config.jianfa.explore_banter


def test_the_lines_pass_the_content_check():
    problems = []
    banter.check(lambda ok, msg: ok or problems.append(msg))
    assert problems == []


def _fights(game, loc, n):
    """在這一處探索 n 次，回（遭遇拍的那一段, 那一下的 _beat）。"""
    out = []
    for _ in range(n):
        msgs = _go(game, loc)
        if game._beat and game._beat["kind"] == explore_rules.ENCOUNTER:
            out.append((msgs[0], dict(game._beat)))
        _settle(game)
    return out


def test_some_fights_talk_and_the_numbers_do_not_move():
    """同一個種子、開關開關各跑一次：得失一行（數字）一樣，只有段落裡多了對白。"""
    def run(on):
        game = ready(jianfa_game("week7"), side="guan", loc="yingchuan_wilds", level=12)
        game.content.config.jianfa.explore_banter = on
        rows = []
        for _ in range(40):
            msgs = _go(game, "yingchuan_wilds")
            rows.append(msgs)
            _settle(game)
        p = game.state.player
        return rows, p.model_dump_json(exclude={"journal"})

    off, off_end = run(False)
    on, on_end = run(True)
    assert off_end == on_end
    talked = 0
    for a, b in zip(off, on):
        assert a[1:] == b[1:]  # 得失、訊息一個字都不變
        if a[0] != b[0]:
            talked += 1
            assert "「" in b[0] or "{" not in b[0]
    assert talked > 0


def test_beasts_only_move_and_people_follow_their_kind():
    game = ready(jianfa_game("week7"), side="guan", loc="yingchuan_wilds", level=12)
    loc = game.content.locations["yingchuan_wilds"]
    tiger = game.content.squads["nz_tiger"] if isinstance(game.content.squads, dict) else next(s for s in game.content.squads if s.id == "nz_tiger")
    beast = set(banter.table()["win"]["beast"])
    for i in range(30):
        said = banter.line(game, loc, tiger, "win", random.Random(i))
        assert said in {x.format(foe=tiger.name) for x in beast}


def test_personal_lines_only_when_they_hold():
    game = ready(jianfa_game("week7"), side="guan", loc="yingchuan_wilds", level=12)
    loc = game.content.locations["yingchuan_wilds"]
    p = game.state.player
    p.weapon = None
    p.team = []
    weak = SimpleNamespace(name="河灘潑皮", difficulty=4, faction=None)
    got = banter.personal(game, loc, weak)
    assert "party" not in got and not any(k.startswith(banter.WEAPON_PREFIX) for k in got)
    assert "same_side" not in got and "foe_side" not in got
    guan = SimpleNamespace(name="官軍巡騎", difficulty=4, faction="guan")
    huang = SimpleNamespace(name="黃巾散兵", difficulty=4, faction="huang")
    assert "same_side" in banter.personal(game, loc, guan)
    assert "foe_side" in banter.personal(game, loc, huang)
    strong = SimpleNamespace(name="綠林豪客", difficulty=200, faction=None)
    assert "lower" in banter.personal(game, loc, strong) and "higher" not in banter.personal(game, loc, strong)


def test_a_pool_does_not_repeat_within_a_round():
    pool = [f"句{i}" for i in "甲乙丙丁戊己庚辛"]
    n = len(pool)
    for start in (0, n, 5 * n):
        got = [banter._turn(pool, seq, 3, "某某", "win|plain|bandit") for seq in range(start, start + n)]
        assert sorted(got) == sorted(pool)


def test_memes_are_about_three_in_ten():
    game = ready(jianfa_game("week7"), side="guan", loc="yingchuan_wilds", level=12)
    loc = game.content.locations["yingchuan_wilds"]
    foe = SimpleNamespace(name="流寇散兵", difficulty=8, faction=None)
    memes = {x.format(foe=foe.name, name=game.state.player.name, sect="") for x in banter.table()["win"]["meme"]}
    p = game.state.player
    hits = 0
    for i in range(600):
        p.explore_seq = i
        hits += banter.line(game, loc, foe, "win", random.Random(i)) in memes
    assert 0.22 < hits / 600 < 0.38
