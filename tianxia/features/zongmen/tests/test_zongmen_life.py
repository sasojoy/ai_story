"""四門獨門玩法第一批（設計稿 https://claude.ai/artifact/C58E2PRC7yeMJn68uAE53d；Joy 2026-11-30「四個都做！」，門規「做了會受處罰 不是不能做」）：
白馬寺度化（點化、破戒、強行度化、還俗、打贏寺裡的人清一半）、青旗寨聚義廳（上繳插旗、哨卡、暗樁、分贓、上供、攻寨、交錢下山、通官）、
叛門與清理門戶、書院截殺有辱斯文。小開關關著時一個字都不變。

兩個角色開在同一個資料庫（同 peers 的 test_raid）：甲（官軍）、乙（黃巾）都在湖畔。"""
from __future__ import annotations

import random

import pytest
from test_raid import NOW, _do, _load, _seat

from tianxia import encounter
from tianxia.characters import CharacterStore, name_key
from tianxia.core import presence
from tianxia.core import zongmen_base as Z
from tianxia.engine import Game
from tianxia.features.zongmen import life
from tianxia.models import Sect
from tianxia.state import ArenaEntry, Bounty


@pytest.fixture
def pair(content, world):
    content.config.zongmen.enabled = True
    for key in ("baima_on", "lulin_on", "academy_on", "traitor_on"):
        setattr(content.config.zongmen, key, True)
    content.sects["baima"] = Sect(id="baima", name="白馬寺", location="lake", alignment="正", switch="zongmen")
    content.sects["lulin"] = Sect(id="lulin", name="青旗寨", location="cave", alignment="邪", switch="zongmen")
    content.sects["yingchuan_academy"] = Sect(id="yingchuan_academy", name="潁川書院", location="town", alignment="正")
    _seat(content, world)
    return content, world


def _set(world, name, **fields):
    state = _load(world, name)
    for k, v in fields.items():
        setattr(state.player, k, v)
    CharacterStore(world.db).save(state)


def _win(monkeypatch, tier="大勝"):
    real = encounter.resolve_encounter
    monkeypatch.setattr(encounter, "resolve_encounter", lambda ours, theirs, rng, *a, **k: real(ours, theirs, rng).model_copy(update={"tier": tier}))


def _buttons(content, world, me, other):
    card = _do(content, world, me, lambda g: g.peer_card(other))[0]
    return [b for b in card["actions"] if b["action"] == "raid"]


def _mark(world, name):
    return world.read().sect_life.duhua.get(name_key(name))


def _next_day(world, name):
    """同一對一天只記一次：測試直接把那一天的帳拿掉。"""
    def _apply(shared):
        mark = shared.sect_life.duhua.get(name_key(name))
        if mark is not None:
            mark.days.clear()
    world.mutate(_apply)


# ── 白馬寺 ──


def test_a_monk_gets_a_spare_button_and_the_raid_button_warns_of_the_vow(pair):
    content, world = pair
    _set(world, "甲", sect="baima")
    spare, raid = _buttons(content, world, "甲", "乙")
    assert spare["label"] == "點化" and spare["arg"] == "spare"
    assert "破戒" in raid["confirm"]
    content.config.zongmen.baima_on = False  # 小開關關著：照舊一顆截殺，沒有門規那一句
    [raid] = _buttons(content, world, "甲", "乙")
    assert raid["label"] == "截殺" and "破戒" not in raid["confirm"]


def test_sparing_takes_nothing_and_marks_five(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="baima")
    _win(monkeypatch)
    before = _load(world, "乙").player.stats["silver"]
    msgs, _ = _do(content, world, "甲", lambda g: g.peer_act("乙", "raid", {"arg": "spare"}))
    assert _load(world, "乙").player.stats["silver"] == before
    assert _mark(world, "乙").pts == pytest.approx(5.0) and _mark(world, "乙").by == ["甲"]
    assert not Z.vowed(_load(world, "甲"), content, "破戒")


def test_robbing_breaks_the_vow_and_marks_nothing(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="baima")
    _win(monkeypatch)
    msgs, g = _do(content, world, "甲", lambda g: g.peer_act("乙", "raid"))
    assert any("破戒" in m for m in msgs)
    assert Z.vowed(_load(world, "甲"), content, "破戒")
    assert _mark(world, "乙") is None  # 破戒的那一場不記
    assert "破戒" in Z.marks(_load(world, "甲"), content)


def test_full_marks_take_him_into_the_temple_and_the_monk_is_paid(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="baima")
    _set(world, "乙", sect="lulin")
    _win(monkeypatch)
    for _ in range(2):
        _do(content, world, "甲", lambda g: g.peer_act("乙", "raid", {"arg": "spare"}))
        _next_day(world, "乙")
        # 截殺有冷卻：測試直接清掉
        def _clear(shared):
            shared.season.raids.clear()
            shared.season.raided.clear()
        world.mutate(_clear)
    _, g = _do(content, world, "乙", lambda g: None)  # 他自己同步的那一下入寺
    p = g.state.player
    assert p.sect == "baima" and p.zongmen.origin == "lulin" and Z.ordained(g.state, content)
    assert name_key("乙") in world.read().sect_life.taken
    assert presence.affiliation(g.state, content).startswith("白馬寺・受戒")
    pills = _load(world, "甲").player.legend_items
    _do(content, world, "甲", lambda g: None)
    assert _load(world, "甲").player.legend_items == pills + 1
    # 受戒期間不能走；期滿在山門還俗，回青旗寨、不算叛徒
    ids = [o.id for o in g.options()]
    assert "zongmen:leave:baima" not in ids and "zongmen:return" not in ids
    state = _load(world, "乙")
    state.player.zongmen.ordained_until = 0.5
    CharacterStore(world.db).save(state)
    world.mutate(lambda shared: setattr(shared.season, "time", 10.0))  # 受戒期滿
    msgs, g = _do(content, world, "乙", lambda g: g.choose("zongmen:return"))
    assert g.state.player.sect == "lulin" and not Z.traitor_of(g.state, content), (msgs, g.state.player.location, g.state.world.time)


def test_beating_a_monk_halves_your_marks(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="baima")
    _win(monkeypatch)
    _do(content, world, "甲", lambda g: g.peer_act("乙", "raid", {"arg": "spare"}))
    assert _mark(world, "乙").pts == pytest.approx(5.0)
    _do(content, world, "乙", lambda g: life.raid_win(g, "甲"))
    assert _mark(world, "乙").pts == pytest.approx(2.5)


def test_bots_spare_instead_of_breaking_the_vow(pair, monkeypatch):
    from tianxia.features.peers import bots

    content, world = pair
    _set(world, "甲", sect="baima")
    _win(monkeypatch)
    seen = {}
    monkeypatch.setattr(bots.actions, "peer_act", lambda game, name, action, params=None: seen.setdefault("p", params) or [])
    monkeypatch.setattr(bots, "RAID_CHANCE", 1.0)
    _do(content, world, "甲", lambda g: bots._raid(g, random.Random(0)))
    assert seen["p"] == {"arg": "spare"}


# ── 青旗寨 ──


def _at_hall(world, name):
    _set(world, name, sect="lulin", location="cave")


def test_giving_raises_flags_and_the_flags_help(pair):
    content, world = pair
    _at_hall(world, "乙")
    _set(world, "乙", stats={**_load(world, "乙").player.stats, "silver": 7000})
    msgs, g = _do(content, world, "乙", lambda g: g.choose("zongmen:give"))
    assert any("哨卡" in m for m in msgs) and any("暗樁" in m for m in msgs)
    assert world.read().sect_life.hall.silver == 3500
    assert Z.ambush_cut(g.state, content, g.world) == round(content.config.ambush.stamina * 0.25)
    assert Z.loss_share(g.state, content, g.world) == 0.5
    content.config.zongmen.lulin_on = False
    assert Z.ambush_cut(g.state, content, g.world) == 0 and Z.loss_share(g.state, content, g.world) == 1.0


def test_share_needs_three_flags_and_a_gift(pair):
    content, world = pair
    _at_hall(world, "乙")
    _set(world, "乙", stats={**_load(world, "乙").player.stats, "silver": 12000})
    _do(content, world, "乙", lambda g: g.choose("zongmen:give"))
    _, g = _do(content, world, "乙", lambda g: None)
    assert "zongmen:share" in [o.id for o in g.options()]
    msgs, g = _do(content, world, "乙", lambda g: g.choose("zongmen:share"))
    assert g.state.player.zongmen.picks == 1
    assert "zongmen:share" not in [o.id for o in g.options()]  # 一季一次


def test_taking_an_official_bounty_costs_half_into_the_hall(pair):
    content, world = pair
    _at_hall(world, "乙")
    _set(world, "乙", faction="guan")
    state = _load(world, "乙")
    b = Bounty(id="o1", kind="scout", faction="guan", week=1, expires=1e9, silver=100, deeds=1)
    assert "通官" in Z.take_warning(state, content, b)
    g = Game(content, state, random.Random(0), world)
    g.client = None
    g.sync(NOW)
    msgs = Z.breach(g, "official", 100)
    assert Z.vowed(g.state, content, "通官") and world.read().sect_life.hall.silver == 50
    assert any("50" in m for m in msgs)


def test_outsiders_siege_the_hall_against_the_kits(pair, monkeypatch):
    content, world = pair
    _at_hall(world, "乙")
    kit = ArenaEntry(name="乙", power=1.0, scores={"刺": 1.0, "劈": 1.0, "守": 1.0}, hp_cap=10.0, joined=NOW)

    def _rich(shared):
        hall = Z.life_of(shared, shared.season_number).hall
        hall.silver = 4000
        hall.kits[name_key("乙")] = kit
    world.mutate(_rich)
    _set(world, "甲", location="cave", stamina=100.0)
    _, g = _do(content, world, "甲", lambda g: None)
    opt = next(o for o in g.options() if o.id == "zongmen:siege")
    assert opt.enabled and "公庫" in opt.confirm
    monkeypatch.setattr(life, "bout", lambda a, b, content, seed: "大勝")
    msgs, g = _do(content, world, "甲", lambda g: g.choose("zongmen:siege"))
    hall = world.read().sect_life.hall
    assert any("拿走公庫 400" in m for m in msgs) and hall.silver < content.config.zongmen.flags[1]
    assert g.state.player.zongmen.picks == 1
    _, g = _do(content, world, "甲", lambda g: None)
    assert "zongmen:siege" not in [o.id for o in g.options()] or not next(o for o in g.options() if o.id == "zongmen:siege").enabled


def test_tribute_shields_the_hall_from_the_monks(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="baima")
    _at_hall(world, "乙")

    def _rich(shared):
        Z.life_of(shared, shared.season_number).hall.silver = 1000
        Z.life_of(shared, shared.season_number).converters.append("甲")
    world.mutate(_rich)
    msgs, _ = _do(content, world, "乙", lambda g: g.choose("zongmen:tribute"))
    assert world.read().sect_life.hall.silver == 200 and world.read().sect_life.owed[name_key("甲")].pills == 1
    _set(world, "乙", location="lake")
    _win(monkeypatch)
    _do(content, world, "甲", lambda g: g.peer_act("乙", "raid", {"arg": "spare"}))
    assert _mark(world, "乙") is None


def test_paying_to_leave_is_not_treason_but_running_is(pair):
    content, world = pair
    _at_hall(world, "乙")
    _set(world, "乙", stats={**_load(world, "乙").player.stats, "silver": 1000})
    _, g = _do(content, world, "乙", lambda g: None)
    ids = [o.id for o in g.options()]
    assert "zongmen:leavepay:lulin" in ids and "zongmen:leave:lulin" in ids
    _, g = _do(content, world, "乙", lambda g: g.choose("zongmen:leavepay:lulin"))
    assert g.state.player.sect is None and not Z.traitor_of(g.state, content)
    assert world.read().sect_life.hall.silver == content.config.zongmen.leave_silver


# ── 叛門、書院 ──


def test_a_traitor_can_be_hunted_by_his_old_sect_without_cooldown(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="baima", faction="huang")  # 同陣營：平常截殺不了
    _set(world, "乙", sect="baima", location="lake")
    msgs, g = _do(content, world, "乙", lambda g: g.choose("zongmen:leave:baima"))
    assert any("叛徒" in m for m in msgs) and Z.traitor_of(g.state, content) == "baima"
    assert "叛徒" in Z.marks(g.state, content)
    [spare, raid] = _buttons(content, world, "甲", "乙")
    assert raid["enabled"]
    _win(monkeypatch)
    _do(content, world, "甲", lambda g: g.peer_act("乙", "raid", {"arg": "spare"}))
    assert _load(world, "甲").player.zongmen.picks == 1
    assert [b for b in _buttons(content, world, "甲", "乙") if b["label"] == "截殺"][0]["enabled"]  # 不受冷卻


def test_an_academy_raid_is_a_disgrace(pair, monkeypatch):
    content, world = pair
    _set(world, "甲", sect="yingchuan_academy")
    [raid] = _buttons(content, world, "甲", "乙")
    assert "有辱斯文" in raid["confirm"]
    _win(monkeypatch)
    _do(content, world, "甲", lambda g: g.peer_act("乙", "raid"))
    assert Z.vowed(_load(world, "甲"), content, "有辱斯文")


def test_switches_off_nothing_changes(pair, monkeypatch):
    content, world = pair
    for key in ("baima_on", "lulin_on", "academy_on", "traitor_on"):
        setattr(content.config.zongmen, key, False)
    _set(world, "甲", sect="baima")
    _win(monkeypatch)
    _do(content, world, "甲", lambda g: g.peer_act("乙", "raid"))
    assert _load(world, "甲").player.zongmen is None and world.read().sect_life.empty()
