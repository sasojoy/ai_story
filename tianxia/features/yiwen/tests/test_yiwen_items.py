"""異聞三（第 284 批）：尋異符與問路香（設計 7.1、12.3 第 5 題；總計畫「異聞三」）。
尋異符：帶著出門必定撞見新的一則、第一幕寫成才扣、一人一季 seek_per_player、帶不帶存在 YiwenWalk.seek_on。
撞見經過探索的規則用正式內容 season21（yiwen_kit.season21_game），直接叫 actions.on_explore。"""
import random

import pytest

from tianxia.features.mall import rules as mall_rules
from tianxia.features.yiwen import actions, rules
from tianxia.state import YiwenClaim
from tianxia.wallet import Wallet

from yiwen_kit import season21_game

A = "你撥開霧，看清那是一隊官軍，領頭的瞪你一眼。"
B = "隊尾有個小兵偷偷朝你招手，手裡攥著一封信。"


def good():
    return rules.SceneDraft(text=[A, B], options=["接過那封信", "瞪回去", "學鵝叫"], ledger=["在場：你、官軍", "你手上：無", "未了：那封信"])


def give(game, kind=rules.SEEK_TOKEN, n=1):
    game.content.config.mall.enabled = True
    game.now = game.now or 1_800_000_000.0
    for _ in range(n):
        Wallet(game.world.db).add_purchase(game._mall_owner(), f"t-{kind}-{random.random()}", "test", 0, time=game.now, day=0,
                                           season=int(game.state.player.season_number or 0), data={kind: 1})


def meet(game):
    got = actions.on_explore(game, game.state.player.location)
    game.state.player.explore_seq += 1
    return got


def first_scene(game, draft=None):
    c = actions.card(game)
    return actions.step(game, {"tale": c["tale"], "opening": c["opening"], "node": c["node"], "pick": 0}, draft)


@pytest.fixture
def seeker():
    game = season21_game(discover_chance=0.0, rewalk_chance=0.0)
    give(game)
    assert actions.set_seek(game, True) == rules.lines()["seek_on"]
    return game


def test_seek_forces_new_discovery(seeker):
    assert meet(seeker)  # 機率 0 也撞見
    w = seeker.state.player.yiwen
    assert w.role == rules.FIND and w.opening and w.free_found == 0  # 不算不用道具的那一則
    claim = seeker.state.world.yiwen.taken[w.opening]
    assert claim.seek is True and seeker.state.world.yiwen.free_today == 0


def test_seek_skips_rewalk_and_free_caps(seeker):
    w = seeker.state.player.yiwen
    w.free_found = seeker.content.config.yiwen.free_per_player  # 不用道具的那一則用掉了
    assert meet(seeker) and seeker.state.player.yiwen.role == rules.FIND


def test_seek_charged_on_first_scene_only(seeker):
    meet(seeker)
    assert len(seeker.wallet.tokens(rules.SEEK_TOKEN)) == 1  # 撞見不扣
    assert first_scene(seeker) == rules.lines()["paid_retry"]  # 寫不成（叫不到）：不寫、不扣
    assert len(seeker.wallet.tokens(rules.SEEK_TOKEN)) == 1 and seeker.state.player.yiwen.tale == 0
    got = first_scene(seeker, good())
    assert actions.SEEK_USED in got and A in got
    assert seeker.wallet.tokens(rules.SEEK_TOKEN) == [] and seeker.state.player.yiwen.seeks_used == 1
    c = actions.card(seeker)
    second = actions.step(seeker, {"tale": c["tale"], "opening": c["opening"], "node": c["node"], "pick": 0})  # 第二步替身照寫，不再扣
    assert actions.SEEK_USED not in second


def test_seek_drop_before_writing_keeps_the_charm(seeker):
    meet(seeker)
    actions.drop(seeker)
    assert len(seeker.wallet.tokens(rules.SEEK_TOKEN)) == 1 and seeker.state.player.yiwen.seeks_used == 0


def test_seek_cap_per_player(seeker):
    seeker.content.config.yiwen.seek_per_player = 1
    give(seeker)
    meet(seeker)
    first_scene(seeker, good())
    actions.drop(seeker)
    assert len(seeker.wallet.tokens(rules.SEEK_TOKEN)) == 1
    seeker.state.player.yiwen.free_found = 9
    assert meet(seeker) == []  # 這一季用滿一張：帶著也不再撞見（不用道具的也用掉了）
    view = actions.seek_view(seeker)
    assert view["have"] == 1 and view["left"] == 0


def test_seek_toggle_saved(seeker):
    assert seeker.state.player.yiwen.seek_on is True
    assert seeker.choose("yiwen:seek:off") == rules.lines()["seek_off"]
    assert seeker.state.player.yiwen.seek_on is False
    assert actions.seek_view(seeker) == {"have": 1, "on": False, "left": 3, "closed": False}
    assert seeker.choose("yiwen:seek:on") == rules.lines()["seek_on"]
    assert seeker.state.player.yiwen.seek_on is True


def test_seek_toggle_needs_a_charm():
    game = season21_game()
    assert actions.set_seek(game, True) == [] and actions.seek_view(game) is None


def test_seek_full_says_full(seeker):
    yw = seeker.state.world.yiwen
    if yw is None:
        from tianxia.state import YiwenWorld
        yw = seeker.state.world.yiwen = YiwenWorld()
    yw.taken["filler"] = YiwenClaim(by="某", at=0.0)
    seeker.content.config.yiwen.season_cap = 1
    assert meet(seeker) == rules.lines()["full"]
    assert seeker.state.player.yiwen.opening == ""


def test_charm_used_at_season_start_not_reused(seeker):
    """季鐘 0 的那一刻扣一張：不傳季鐘（用 pill_now），tokens 少一張、不能再扣。"""
    assert rules.season_clock(seeker.state.world, seeker.content) >= 0
    meet(seeker)
    first_scene(seeker, good())
    ids = [b.id for b in seeker.wallet.purchases() if b.data.get(rules.SEEK_TOKEN)]
    assert seeker.wallet.tokens(rules.SEEK_TOKEN) == [] and seeker.wallet.consume(rules.SEEK_TOKEN) is None
    used = [b for b in seeker.wallet.purchases() if b.id in ids][0]
    assert used.data["used"] and used.data["tale"] == seeker.state.player.yiwen.tale


def test_effects_and_ticket_names_know_both():
    for key, name in ((rules.SEEK_TOKEN, "尋異符"), (rules.PATH_TOKEN, "問路香")):
        assert mall_rules.EFFECTS[key].kind == "consumable" and mall_rules.TICKET_NAMES[key] == name


def test_refund_takes_back_unused_charm(seeker):
    """退款：沒用的作廢、用掉的不追，字照 TICKET_NAMES（商城包 refund）。購買那一列就是票，退了就不算。"""
    give(seeker)
    meet(seeker)
    first_scene(seeker, good())  # 用掉最舊的那一張
    wallet = Wallet(seeker.world.db)
    used, unused = sorted(b.id for b in seeker.wallet.purchases() if b.data.get(rules.SEEK_TOKEN))
    for pid in (used, unused):
        said = mall_rules.refund(seeker.state, seeker.content, wallet, pid, now=seeker.now, admin="管理者", note="測試")
        assert mall_rules.TICKET_BACK.format(name="尋異符") in said
    assert seeker.wallet.tokens(rules.SEEK_TOKEN) == [] and actions.seek_view(seeker)["have"] == 0
    assert seeker.state.player.yiwen.seeks_used == 1  # 用掉的那一則照舊算這一季用過


def test_shop_lists_both_only_while_yiwen_runs():
    """兩件商品寫 rule "yiwen"：異聞開關開著、而且這一季蓋了章才上架（Joy 2026-11-30 定價 200／50）；關著的季貨架上沒有。"""
    from tianxia.features.mall import actions as mall_actions

    game = season21_game()
    items = {i: game.content.mall[i] for i in ("yiwen_seek_1", "yiwen_path_1")}
    assert (items["yiwen_seek_1"].price, items["yiwen_path_1"].price) == (200, 50)
    assert items["yiwen_seek_1"].effects == {rules.SEEK_TOKEN: 1} and items["yiwen_path_1"].effects == {rules.PATH_TOKEN: 1}
    day, season = game._pill_day(), int(game.state.player.season_number or 0)

    def shelf():
        m = mall_actions.moment(game)
        return {i for i, item in items.items() if mall_rules.on_sale(item, day, season, m)}

    assert shelf() == set(items)
    game.state.world.yiwen_on = False  # 這一季沒蓋章
    assert shelf() == set()
    game.state.world.yiwen_on = True
    game.content.config.yiwen.enabled = False  # 開關關著
    assert shelf() == set()
