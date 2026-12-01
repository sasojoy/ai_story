"""四門獨門玩法第二批（設計稿 https://claude.ai/artifact/C58E2PRC7yeMJn68uAE53d；Joy 2026-11-30「四個都做！」）：
嵩陽劍廬的怯戰、試劍、劍塚（葬劍、問劍、試劍帖），潁川書院的清議（品評、附議上榜、來辯）與聯名上書。

兩個角色開在同一個資料庫（同 peers 的 test_spar，切磋要第一季規則）。"""
from __future__ import annotations

import random

import pytest
from conftest import FixedRandom, install_season_one

from tianxia import rules
from tianxia.characters import CharacterStore, name_key
from tianxia.core import zongmen_base as Z
from tianxia.engine import Game
from tianxia.features.zongmen import actions, life, qingyi, tomb
from tianxia.models import Sect
from tianxia.state import ArenaEntry, Equipment
from tianxia.world_state import season_length_days

NOW = 1000.0


@pytest.fixture
def pair(content, world):
    install_season_one(content)
    content.config.auto_open_first_season = True
    content.config.newbie_days = -1
    content.config.zongmen.enabled = True
    for key in ("baima_on", "lulin_on", "songyang_on", "academy_on", "traitor_on"):
        setattr(content.config.zongmen, key, True)
    content.sects["songyang"] = Sect(id="songyang", name="嵩陽劍廬", location="lake", alignment="正", switch="zongmen")
    content.sects["lulin"] = Sect(id="lulin", name="青旗寨", location="cave", alignment="邪", switch="zongmen")
    content.sects["yingchuan_academy"] = Sect(id="yingchuan_academy", name="潁川書院", location="town", alignment="正")
    for name in ("甲", "乙"):
        game = Game.new(content, name, rng=random.Random(0), world=world)
        game.client = None
        rules.learn_skill(game.state, content, "fist")
        game.state.player.stamina = 100.0
        game.state.player.location = "lake"
        game.state.player.stats["silver"] = 2000
        game.sync(NOW)
        CharacterStore(world.db).save(game.state)
    return content, world


def _do(content, world, name, act, rng=None):
    state = CharacterStore(world.db).load(name)
    game = Game(content, state, rng or random.Random(0), world)
    game.client = None
    game.sync(NOW)
    msgs = act(game)
    game._save_season()
    CharacterStore(world.db).save(game.state)
    return msgs, game


def _load(world, name):
    return CharacterStore(world.db).load(name)


def _set(world, name, **fields):
    state = _load(world, name)
    for k, v in fields.items():
        setattr(state.player, k, v)
    CharacterStore(world.db).save(state)


def _ids(content, world, name):
    _, g = _do(content, world, name, lambda g: None)
    return {o.id: o for o in g.options()}


def _life(world):
    shared = world.read()
    return Z.life_of(shared, shared.season_number)


# ── 嵩陽劍廬：怯戰、試劍 ──


def test_declining_a_spar_is_cowardice_for_the_sword_hall(pair):
    content, world = pair
    _set(world, "乙", sect="songyang")
    _do(content, world, "甲", lambda g: g.peer_act("乙", "spar", {"arg": "invite"}))
    iid = world.get_season().invites[0].id
    opt = _ids(content, world, "乙")[f"invite:no:{iid}"]
    assert "怯戰" in opt.confirm
    card = _do(content, world, "乙", lambda g: g.peer_card("甲"))[0]
    no = next(b for b in card["actions"] if b["action"] == "spar" and b["arg"] == "no")
    assert "怯戰" in no["confirm"]
    msgs, g = _do(content, world, "乙", lambda g: g.choose(f"invite:no:{iid}"))
    assert Z.vowed(g.state, content, "怯戰") and "怯戰" in Z.marks(g.state, content)


def test_declining_is_free_outside_the_sword_hall(pair):
    content, world = pair
    _do(content, world, "甲", lambda g: g.peer_act("乙", "spar", {"arg": "invite"}))
    iid = world.get_season().invites[0].id
    assert _ids(content, world, "乙")[f"invite:no:{iid}"].confirm == ""
    _, g = _do(content, world, "乙", lambda g: g.choose(f"invite:no:{iid}"))
    assert g.state.player.zongmen is None


def test_a_sword_hall_winner_rolls_for_a_page(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="songyang")
    weak = _load(world, "乙")
    weak.player.member.wugong_id = None
    CharacterStore(world.db).save(weak)
    seen = []
    monkeypatch.setattr(actions, "_page_drop", lambda ctx, target, salt: seen.append((ctx.state.player.name, target, salt)) or ["撿到殘頁"])
    _do(content, world, "乙", lambda g: g.peer_act("甲", "spar", {"arg": "invite"}))
    msgs, _ = _do(content, world, "甲", lambda g: g.choose(f"invite:yes:{world.get_season().invites[0].id}"), rng=FixedRandom(0.5))
    assert seen == [("甲", "乙", "spar")]
    content.config.zongmen.songyang_on = False
    assert actions.spar_win(_do(content, world, "甲", lambda g: g)[1], "乙") == []


# ── 嵩陽劍廬：劍塚 ──


def _sword(**k):
    return Equipment(id="兵:9", name="青霜", kind="sword", tier=2, quality="上品", tempers=3, **k)


def test_burying_and_asking_for_a_sword(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="songyang", weapon=_sword())
    monkeypatch.setattr(tomb, "window_open", lambda ctx: True)
    opts = _ids(content, world, "甲")
    assert "zongmen:bury" in opts and "青霜" in opts["zongmen:bury"].label
    msgs, g = _do(content, world, "甲", lambda g: g.choose("zongmen:bury"))
    assert g.state.player.weapon is None and any("葬進了劍塚" in m for m in msgs)
    lf = _life(world)
    assert [t.sword.name for t in lf.tomb] == ["青霜"] and lf.buried == [name_key("甲")]
    assert "zongmen:bury" not in _ids(content, world, "甲")  # 一季一把
    # 外人要先買試劍帖
    opts = _ids(content, world, "乙")
    assert "zongmen:ticket" in opts and not any(k.startswith("zongmen:ask:") for k in opts)
    _do(content, world, "乙", lambda g: g.choose("zongmen:ticket"))
    sid = lf.tomb[0].id
    assert _ids(content, world, "乙")[f"zongmen:ask:{sid}"].enabled
    monkeypatch.setattr(life, "bout", lambda a, b, content, seed: "大勝")
    msgs, g = _do(content, world, "乙", lambda g: g.choose(f"zongmen:ask:{sid}"))
    got = g.state.player.weapon
    assert got.name == "青霜" and got.quality == "中品" and got.tempers == 0
    lf = _life(world)
    assert lf.tomb[0].taken_by == "乙" and name_key("乙") not in lf.tickets
    assert lf.owed[name_key("甲")].picks == 1
    _, g = _do(content, world, "甲", lambda g: None)  # 葬劍的人同步時領
    assert g.state.player.zongmen.picks == 1 and any("問劍取走" in line for e in g.state.journal for line in e.lines)


def test_a_lost_ask_keeps_the_sword_and_a_coward_cannot_ask(pair, monkeypatch):
    content, world = pair
    guard = ArenaEntry(name="丙", power=1.0, hp_cap=10.0)

    def _seed(shared):
        lf = Z.life_of(shared, shared.season_number)
        lf.tomb_seq = 1
        lf.tomb.append(tomb.TombSword(id=1, sword=_sword(), owner="丙", season=1, guard=guard))
    world.mutate(_seed)
    _set(world, "甲", sect="songyang")
    monkeypatch.setattr(life, "bout", lambda a, b, content, seed: "落敗")
    msgs, g = _do(content, world, "甲", lambda g: g.choose("zongmen:ask:1"))
    assert g.state.player.weapon is None and not _life(world).tomb[0].taken_by
    assert not _ids(content, world, "甲")["zongmen:ask:1"].enabled  # 一天一次
    state = _load(world, "甲")
    Z.bag(state.player).vows["怯戰"] = 10 ** 9
    CharacterStore(world.db).save(state)
    _life_reset = lambda shared: Z.life_of(shared, shared.season_number).asked.clear()  # noqa: E731
    world.mutate(_life_reset)
    assert _ids(content, world, "甲")["zongmen:ask:1"].note == tomb.COWARD


def test_divine_originals_cannot_be_buried_and_the_tomb_weathers(pair, monkeypatch):
    content, world = pair
    assert not tomb.buryable(_sword(original=True)) and tomb.buryable(_sword())
    content.config.zongmen.tomb_cap = 2
    guard = ArenaEntry(name="丙", power=1.0, hp_cap=10.0)

    def _seed(shared):
        lf = Z.life_of(shared, shared.season_number)
        for i in (1, 2):
            lf.tomb.append(tomb.TombSword(id=i, sword=_sword().model_copy(update={"name": f"劍{i}"}), owner="丙", season=1, guard=guard))
        lf.tomb_seq = 2
    world.mutate(_seed)
    _set(world, "甲", sect="songyang", weapon=_sword())
    monkeypatch.setattr(tomb, "window_open", lambda ctx: True)
    msgs, _ = _do(content, world, "甲", lambda g: g.choose("zongmen:bury"))
    assert [t.sword.name for t in _life(world).tomb] == ["劍2", "青霜"] and any("風化" in m for m in msgs)


def test_the_tomb_survives_a_new_season(pair):
    content, world = pair
    guard = ArenaEntry(name="丙", power=1.0, hp_cap=10.0)

    def _seed(shared):
        lf = Z.life_of(shared, shared.season_number)
        lf.tomb.append(tomb.TombSword(id=1, sword=_sword(), owner="丙", season=1, guard=guard))
        lf.buried.append("丙")
    world.mutate(_seed)
    shared = world.read()
    nxt = Z.life_of(shared.model_copy(deep=True), shared.season_number + 1)
    assert [t.id for t in nxt.tomb] == [1] and nxt.buried == []


def test_the_window_is_the_last_days_of_the_season(pair):
    content, world = pair
    _, g = _do(content, world, "甲", lambda g: None)
    g.state.world.time = 0.0
    assert not tomb.window_open(g)
    end = season_length_days(g.state.world, content) * rules.day_seconds(content, g.state.world)
    g.state.world.time = end - 1.0
    assert tomb.window_open(g)


# ── 潁川書院：清議 ──


def _post(content, world, poster, target, word):
    return _do(content, world, poster, lambda g: g.peer_act(target, "qingyi", {"arg": word}))


def test_a_verdict_needs_two_seconds_then_lands_on_the_target(pair):
    content, world = pair
    content.config.zongmen.second_need = 1  # 只有兩個角色：一位附議就上榜
    _set(world, "甲", sect="yingchuan_academy")
    card = _do(content, world, "甲", lambda g: g.peer_card("乙"))[0]
    words = {b["arg"] for b in card["actions"] if b["action"] == "qingyi"}
    assert "仁義可風" in words and "見利忘義" in words
    msgs, _ = _post(content, world, "甲", "乙", "見利忘義")
    assert any("等同門附議" in m for m in msgs)
    v = _life(world).verdicts[0]
    assert v.kit is not None and v.listed_at is None
    [again] = [b for b in _do(content, world, "甲", lambda g: g.peer_card("乙"))[0]["actions"] if b["action"] == "qingyi"]
    assert not again["enabled"] and again["note"] == qingyi.ASKED_TODAY  # 一天一句
    # 第三個人附議：直接叫（只有兩個角色，乙不能附議評自己的）
    g3 = Game.new(content, "丙", rng=random.Random(0), world=world)
    g3.client = None
    g3.state.player.sect = "yingchuan_academy"
    g3.sync(NOW)
    CharacterStore(world.db).save(g3.state)
    assert f"zongmen:second:{v.id}" in _ids(content, world, "丙")
    msgs, _ = _do(content, world, "丙", lambda g: g.choose(f"zongmen:second:{v.id}"))
    assert any("上榜" in m for m in msgs)
    lf = _life(world)
    assert lf.verdicts[0].listed_at is not None and lf.owed[name_key("甲")].picks == 1 and lf.owed[name_key("丙")].picks == 1
    _set(world, "乙", stats={**_load(world, "乙").player.stats, "fame": 50})
    _, g = _do(content, world, "乙", lambda g: None)
    assert g.state.player.stats.get("fame", 0) == 50 - content.config.zongmen.verdict_fame
    assert "清議「見利忘義」" in Z.marks(g.state, content)


def test_a_blamed_man_can_debate_at_the_academy(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="yingchuan_academy")
    kit = ArenaEntry(name="甲", power=1.0, hp_cap=10.0)

    def _seed(shared):
        lf = Z.life_of(shared, shared.season_number)
        lf.verdicts.append(qingyi.Verdict(id=1, target="乙", poster="甲", word="見利忘義", praise=False, at=0.0, seconds=["丙", "丁"],
                                          listed_at=1.0, kit=kit))
    world.mutate(_seed)
    _set(world, "乙", location="town")
    assert "zongmen:debate:1" in _ids(content, world, "乙")
    monkeypatch.setattr(life, "bout", lambda a, b, content, seed: "大勝")
    fame = _load(world, "乙").player.stats.get("fame", 0)
    msgs, g = _do(content, world, "乙", lambda g: g.choose("zongmen:debate:1"))
    assert any("撤了下來" in m for m in msgs) and g.state.player.stats["fame"] == fame + content.config.zongmen.verdict_fame
    lf = _life(world)
    assert lf.verdicts[0].end == "withdrawn" and lf.owed[name_key("甲")].fame == -content.config.zongmen.debate_fame
    assert "zongmen:debate:1" not in _ids(content, world, "乙")


def test_newbies_cannot_be_blamed_and_friends_cannot_praise(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="yingchuan_academy")
    _set(world, "乙", sect="yingchuan_academy")
    words = {b["arg"] for b in _do(content, world, "甲", lambda g: g.peer_card("乙"))[0]["actions"] if b["action"] == "qingyi"}
    assert words and not words & set(qingyi.PRAISE)
    monkeypatch.setattr(qingyi.roster, "raid_newbie", lambda state, content: True)
    _set(world, "乙", sect=None)
    words = {b["arg"] for b in _do(content, world, "甲", lambda g: g.peer_card("乙"))[0]["actions"] if b["action"] == "qingyi"}
    assert words and not words & set(qingyi.BLAME)


def test_a_disgraced_scholar_cannot_post(pair):
    content, world = pair
    _set(world, "甲", sect="yingchuan_academy")
    state = _load(world, "甲")
    Z.bag(state.player).vows["有辱斯文"] = 10 ** 9
    CharacterStore(world.db).save(state)
    [b] = [b for b in _do(content, world, "甲", lambda g: g.peer_card("乙"))[0]["actions"] if b["action"] == "qingyi"]
    assert not b["enabled"] and b["note"] == qingyi.SHAMED


def test_a_petition_opens_the_siege_at_one_flag(pair):
    content, world = pair
    content.config.zongmen.petition_need = 1
    world.mutate(lambda shared: setattr(Z.life_of(shared, shared.season_number).hall, "silver", 1500))
    _set(world, "甲", sect="yingchuan_academy", location="town")
    assert "zongmen:petition" in _ids(content, world, "甲")
    msgs, g = _do(content, world, "甲", lambda g: g.choose("zongmen:petition"))
    assert any("湊滿" in m for m in msgs)
    assert life.siege_flags(g, _life(world)) == 1


def test_switches_off_no_buttons(pair):
    content, world = pair
    content.config.zongmen.academy_on = content.config.zongmen.songyang_on = False
    _set(world, "甲", sect="yingchuan_academy")
    assert not [b for b in _do(content, world, "甲", lambda g: g.peer_card("乙"))[0]["actions"] if b["action"] == "qingyi"]
    _do(content, world, "甲", lambda g: g.peer_act("乙", "spar", {"arg": "invite"}))
    _set(world, "乙", sect="songyang")
    _, g = _do(content, world, "乙", lambda g: g.choose(f"invite:no:{world.get_season().invites[0].id}"))
    assert g.state.player.zongmen is None
