"""內測轉公測（tianxia/core/public_base.py；Joy 2026-12-22「歸零後每人補一份謝禮」「公測重新叫第一季」）：
季名、跨進公測那一次換季收回什麼留下什麼、送的元寶歸零補謝禮、全服跨季存著的清掉、名號簿的內測俠客。"""
from __future__ import annotations

import random

import pytest
from conftest import next_season, real_content

from tianxia.characters import name_key
from tianxia.core import public_base
from tianxia.engine import Game
from tianxia.features.titles import rules as titles
from tianxia.state import BondNote
from tianxia.wallet import GIFT, PAID, Wallet
from tianxia.world_state import JieyiBond

T0 = 1_000_000.0


# ── 季名 ──────────────────────────────────


def test_season_names_follow_the_public_start(content):
    assert public_base.label(content, 3) == "第 3 季"  # 沒設公測：一個字不變
    content.config.public.from_season = 13
    assert public_base.label(content, 12) == "內測第 12 季"
    assert public_base.label(content, 13) == "第 1 季"
    assert public_base.label(content, 14, spaced=False) == "第2季"
    assert public_base.label(content, 13, cn=True) == "第一季"
    assert public_base.label(content, 11, cn=True) == "內測第十一季"
    assert public_base.label(content, 32, cn=True) == "第二十季"
    assert public_base.crossing(content, 12, 13) and public_base.crossing(content, 10, 14)
    assert not public_base.crossing(content, 13, 14) and not public_base.crossing(content, 11, 12)


def test_the_title_book_gets_beta_labels_once(content):
    content.config.public.from_season = 13
    book = ["第3季 天下第一", "第12季 破陣首功", "內測第2季 名滿天下", "曹操的知交"]
    assert public_base.relabel_book(content, book) == ["內測第3季 天下第一", "內測第12季 破陣首功", "內測第2季 名滿天下", "曹操的知交"]


def test_the_real_profiles_start_public_at_season_13():
    for profile in ("week7", "season21"):
        cfg = real_content(profile).config
        assert cfg.public.from_season == 13 and cfg.public.thanks > 0
        assert cfg.mall.beta_grant == 0  # 公測的新帳號不再送封測的 5000


# ── 跨進公測的那一次換季 ──────────────────────────


@pytest.fixture
def launch(content, world):
    content.config.public.from_season, content.config.public.thanks = 2, 3000
    content.config.mall.enabled, content.config.mall.two_coins = True, True
    return content, world


def _veteran(content, world, name="沈浪") -> Game:
    game = Game.new(content, name, rng=random.Random(7), world=world)
    p = game.state.player
    p.affinities, p.past_notes = {"liubei": 80}, {"liubei": "生死之交"}
    p.dialogue_history = {"liubei": [{"role": "user", "text": "兄長"}]}
    p.bond_notes = [BondNote(figure="liubei", at=0.0, kind="gave", text="一起喝過酒", season=1)]
    p.keepsakes, p.lasting = ["舊玉珮"], ["longzhong_books"]
    p.flags |= {"longzhong_books", "legacy_zheng_1", "met_someone"}
    p.title_book = ["第1季 天下第一"]
    p.legend_items, p.create_rerolls, p.stamina_pills = 2, 1, 4
    p.gender, p.gender_chosen = "female", True
    p.sect = "baima"  # 門派身分（換季本來照帶）
    w = Wallet(world.db)
    owner = name_key(name)
    w.post(owner, 5000, "grant", f"grant:beta:{owner}", time=T0)
    w.post(owner, 120, "topup", f"topup:{owner}", time=T0)  # 儲值的元寶不動
    return game


def test_crossing_into_public_wipes_progress_but_keeps_the_account_side(launch):
    content, world = launch
    game = _veteran(content, world)
    next_season(content, world, game)
    p = game.state.player
    assert p.affinities == {} and p.past_notes == {} and p.dialogue_history == {} and p.bond_notes == []
    assert p.keepsakes == [] and p.lasting == []
    assert "longzhong_books" not in p.flags and "legacy_zheng_1" not in p.flags
    assert p.legacy is None and p.guard is None and not p.sect and p.zongmen is None and p.lunjian is None
    # 留下的：買的東西、性別、名號簿（內測各季寫成內測第 N 季、多一格內測俠客）
    assert (p.legend_items, p.create_rerolls, p.stamina_pills) == (2, 1, 4)
    assert p.gender == "female" and p.gender_chosen
    assert p.title_book == ["內測第1季 天下第一", public_base.BETA_TITLE]
    # 送的那一種歸零、補謝禮；儲值的元寶不動
    w = Wallet(world.db)
    assert w.balances(name_key("沈浪")) == {PAID: 120, GIFT: 3000}
    note = next(e for e in game.state.journal if e.title == public_base.NOTE_TITLE)
    assert any("收回 5000" in line and "謝禮五銖 3000" in line for line in note.lines)


def test_the_wallet_is_settled_only_once(launch):
    content, world = launch
    game = _veteran(content, world)
    next_season(content, world, game)
    owner = name_key("沈浪")
    w = Wallet(world.db)
    assert public_base.settle_wallet(content, w, owner, T0 + 9) == (5000, 3000)  # 再跑一次：照帳上讀，不再記
    assert w.balance(owner, GIFT) == 3000


def test_seasons_after_the_public_start_carry_as_usual(launch):
    content, world = launch
    content.config.public.from_season = 1  # 第 1 季就是公測：第 1 換第 2 季不是跨進公測
    game = _veteran(content, world)
    next_season(content, world, game)
    p = game.state.player
    assert p.title_book[0] == "第1季 天下第一" and public_base.BETA_TITLE not in p.title_book
    assert p.keepsakes == ["舊玉珮"] and p.affinities == {"liubei": 8}
    assert Wallet(world.db).balance(name_key("沈浪"), GIFT) == 5000


def test_the_world_forgets_sworn_bonds_and_seal_owners(launch):
    content, world = launch
    game = _veteran(content, world)

    def _bond(shared):
        shared.jieyi.seq = 1
        shared.jieyi.bonds["1"] = JieyiBond(id="1", place="lake", season=1, members=["沈浪", "李尋歡"])

    world.mutate(_bond)
    next_season(content, world, game)
    shared = world.mutate(lambda s: None)
    assert shared.jieyi.bonds == {} and shared.sect_books == {} and shared.divine.finds == {}


def test_the_beta_title_is_worn_from_the_book(content):
    game = Game.new(content, "沈浪", rng=random.Random(7))
    assert "beta" not in {t["id"] for t in titles.available(game.state, content)}
    assert "beta" not in {r["id"] for r in titles.view(game.state, [])["rows"]}  # 拿不到了，不當目標畫
    game.state.player.title_book.append(public_base.BETA_TITLE)
    held = titles.available(game.state, content)
    assert any(t["id"] == "beta" and t["name"] == public_base.BETA_TITLE for t in held)


def test_the_season_recap_says_what_stays_behind(launch):
    from tianxia.features.guide import opening

    content, world = launch
    game = _veteran(content, world)
    old = game.state.model_copy(deep=True)
    fresh = game.state.model_copy(deep=True)
    fresh.player.season_number = 2
    fresh.player.sect = "baima"
    lines = opening.recap(old, fresh, content, None)
    assert lines[0].startswith("第 1 季・") and opening.RECAP_PUBLIC in lines
    assert not any("門派" in line and line.startswith("跟著你走的") for line in lines)
    # 介面檢查 2026-12-26：留下什麼、謝禮在哪也寫在這張卡上（先寫留下的，再寫謝禮）
    keep = next(i for i, line in enumerate(lines) if line.startswith("跟著你走的"))
    assert "元寶買的東西" in lines[keep]
    thanks = next(i for i, line in enumerate(lines) if "謝禮" in line)
    assert thanks == keep + 1 and str(content.config.public.thanks) in lines[thanks]


def test_web_season_numbers_go_through_season_name():
    """網頁上寫季數的地方都經殼的 seasonName（內測的季「內測第 N 季」、公測從第一季數）：直接拿資料庫的季數寫「第 13 季」的不准
    （戰記目錄、酒肆題壁、門派的葬劍處以前漏了）。殼沒載入時的備援寫在同一行，認得出來。"""
    import re
    from pathlib import Path

    raw = re.compile(r"第 ?\$\{[^}]*\} ?季|第 ?\{season\} ?季")
    bad = []
    for path in sorted((Path(__file__).resolve().parents[2] / "web").glob("*.js")):
        if path.name == "shell.js":  # seasonName 自己
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if raw.search(line) and "seasonName" not in line:
                bad.append(f"{path.name}:{n}")
    assert bad == [], bad
