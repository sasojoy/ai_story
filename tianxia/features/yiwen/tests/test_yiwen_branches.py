"""異聞三（第 284 批）：岔路（設計 2.2.2、2.2.4、2.2.5、2.2.8、2.3；總計畫「異聞三」）。
一條岔路怎麼數、頭兩條免費、第三條起問路香、自己說也是岔路、開滿、同時開、寫不成不扣、全圖不露沒走過的字。
測試內容的 game（yiwen_kit.use_test_lines）；問路香直接寫一筆購買（那一列就是一張票）。"""
import random

import pytest

from tianxia.engine import Game
from tianxia.features.yiwen import actions, rules
from tianxia.features.yiwen.store import store_of
from tianxia.state import YiwenWalk
from tianxia.wallet import Wallet

from yiwen_kit import claim, turn_on, use_test_lines, walk_all

OPENING = "fog_figure"
A = "你撥開霧，看清那是一隊官軍，領頭的瞪你一眼。"
B = "隊尾有個小兵偷偷朝你招手，手裡攥著一封信。"


def good():
    return rules.SceneDraft(text=[A, B], options=["接過那封信", "瞪回去", "學鵝叫"], ledger=["在場：你、官軍", "你手上：無", "未了：那封信"])


@pytest.fixture
def on(game, monkeypatch):
    use_test_lines(monkeypatch)
    turn_on(game)
    game.content.config.yiwen.discover_chance = 0.0
    game.content.config.mall.enabled = True
    game.now = game.now or 1_800_000_000.0
    claim(game, OPENING)
    walk_all(game)  # 發掘者走完三步（替身）
    actions.drop(game)
    return game


def give(game, kind=rules.PATH_TOKEN, n=1):
    """寫 n 筆購買（每一筆一張票）。"""
    game.now = game.now or 1_800_000_000.0
    for _ in range(n):
        Wallet(game.world.db).add_purchase(game._mall_owner(), f"t-{kind}-{random.random()}", "test", 0, time=game.now, day=0,
                                           season=int(game.state.player.season_number or 0), data={kind: 1})


def trail(finder, name):
    """另一個人站在那一則的開場上（後來的人）。"""
    other = Game.new(finder.content, name, rng=random.Random(len(name)), world=finder.world)
    other.state.player.location = finder.state.player.location
    other.state.player.journey = None
    other.now = finder.now
    tid = store_of(finder).tales(int(finder.state.player.season_number or 0))[0]["id"]
    w = other.state.player.yiwen = YiwenWalk()
    w.opening, w.tale, w.place, w.role = OPENING, tid, other.state.player.location, rules.TRAIL
    return other


def body(game, pick, **extra):
    c = actions.card(game)
    return {"tale": c["tale"], "opening": c["opening"], "node": c["node"], "pick": pick, **extra}


def step(game, pick, draft=None, **extra):
    return actions.step(game, body(game, pick, **extra), draft)


def nodes(game):
    return store_of(game).nodes(game.state.player.yiwen.tale)


def states(game):
    return [c["state"] for c in actions.card(game)["choices"]]


def test_branch_counted_only_when_parent_has_child(on):
    assert not any(n["branch"] for n in nodes(on))  # 發掘者三步：父節點都還沒有子節點
    b = trail(on, "乙")
    step(b, 1)  # 開場底下已經有發掘者那一幕：這是一條岔路
    step(b, 0)
    step(b, 0)  # 往下兩步走在自己開的那條路上：不算
    flags = [(int(n["depth"]), n["branch"], n["by_shown"]) for n in nodes(b) if n["by_shown"] == "乙"]
    assert flags == [(1, 1, "乙"), (2, 0, "乙"), (3, 0, "乙")]


def test_first_two_free_then_incense(on):
    b = trail(on, "乙")
    assert states(b) == ["walked", "free", "free"]
    assert actions.card(b)["left"] == {"branches": on.content.config.yiwen.branch_cap, "free": 2, "opened": 0}
    step(b, 1)
    c = trail(on, "丙")
    assert states(c) == ["walked", "walked", "free"]
    step(c, 2)
    d = trail(on, "丁")
    card = actions.card(d)
    assert [x["state"] for x in card["choices"]] == ["walked", "walked", "walked"]
    assert card["typed"]["pay"] is True and card["left"]["free"] == 0 and card["incense"] == 0
    got = step(d, "typed", good(), text="一隻會背兵法的鵝")  # 沒按「用一支」：不寫
    assert got == rules.lines()["need_path"] and d.state.player.yiwen.node == 0
    got = step(d, "typed", good(), text="一隻會背兵法的鵝", pay=True)  # 按了、手上沒有：不寫
    assert got == rules.lines()["need_path"]
    give(d)
    assert actions.card(d)["incense"] == 1
    got = step(d, "typed", good(), text="一隻會背兵法的鵝", pay=True)
    assert A in got and actions.PATH_USED in got
    mine = [n for n in nodes(d) if n["by_shown"] == "丁"]
    assert len(mine) == 1 and mine[0]["branch"] == 1 and mine[0]["paid"]
    assert d.wallet.tokens(rules.PATH_TOKEN) == []


def test_typed_on_others_tale_is_a_branch(on):
    b = trail(on, "乙")
    step(b, "typed", text="一隻會背兵法的鵝")
    mine = [n for n in nodes(b) if n["by_shown"] == "乙"]
    assert len(mine) == 1 and mine[0]["branch"] == 1 and mine[0]["typed"] == 1


def test_own_path_typed_not_a_branch(on, game):
    # 發掘者自己說：還沒有子節點，不算岔路
    other = Game.new(on.content, "戊", rng=random.Random(5), world=on.world)
    other.now = on.now
    claim(other, "bell_night", place=other.state.player.location)
    step(other, "typed", text="一口會自己響的鐘")
    assert [n["branch"] for n in nodes(other)] == [0]
    # 開路的人往下自己說：走在自己那條路上，不算
    b = trail(on, "乙")
    step(b, 1)
    step(b, "typed", text="跟著牠的腳印走")
    mine = [n for n in nodes(b) if n["by_shown"] == "乙"]
    assert [n["branch"] for n in mine] == [1, 0]


def test_cap_closes_choices_and_typed(on):
    on.content.config.yiwen.branch_cap = 1
    step(trail(on, "乙"), 1)
    c = trail(on, "丙")
    card = actions.card(c)
    assert [x["state"] for x in card["choices"]] == ["walked", "walked", "full"] and card["typed"]["state"] == "locked"
    assert step(c, 2) == rules.lines()["full_here"]
    assert step(c, "typed", text="一隻會背兵法的鵝") == rules.lines()["full_here"]
    assert c.state.player.yiwen.node == 0


def test_same_path_race_second_replays_pays_nothing(on):
    on.content.config.yiwen.free_branches = 0
    b, c = trail(on, "乙"), trail(on, "丙")
    give(b)
    give(c)
    rb = actions.step_request(b, body(b, 1, pay=True))
    rc = actions.step_request(c, body(c, 1, pay=True))
    assert rb.pay and rc.pay
    assert A in actions.apply_step(b, rb, good(), "")
    got = actions.apply_step(c, rc, good(), "")
    assert got[0] == rules.lines()["taken"][0] and actions.PATH_USED not in got  # 當成重放
    assert b.wallet.tokens(rules.PATH_TOKEN) == [] and len(c.wallet.tokens(rules.PATH_TOKEN)) == 1


def test_different_paths_race_recount_in_c(on):
    """設計 2.2.5：兩張單都在 A 看到免費名額；C 重數，後到的那一張沒有名額了：不寫、不扣（手上有香也不替他扣：沒問過他）。"""
    on.content.config.yiwen.free_branches = 1
    b, c = trail(on, "乙"), trail(on, "丙")
    give(c)
    rb = actions.step_request(b, body(b, 1))
    rc = actions.step_request(c, body(c, 2))
    assert not rb.pay and not rc.pay
    assert A in actions.apply_step(b, rb, good(), "")
    assert actions.apply_step(c, rc, good(), "") == rules.lines()["need_path"]
    assert len(c.wallet.tokens(rules.PATH_TOKEN)) == 1 and c.state.player.yiwen.node == 0
    # 再按一次（這一次 A 看到要香、他也按了用一支）：寫成、扣香
    got = step(c, 2, good(), pay=True)
    assert A in got and c.wallet.tokens(rules.PATH_TOKEN) == []


@pytest.mark.parametrize("draft", [None, "broken"])
def test_failed_write_charges_nothing(on, draft):
    """要香的那一步寫不成（叫不到、兩次都沒過檢查）：不寫替身、不扣香、不推進，再按一次。"""
    on.content.config.yiwen.free_branches = 0
    b = trail(on, "乙")
    give(b)
    bad = None if draft is None else rules.SceneDraft(text=[A], problems=["paras"])
    before = len(nodes(b))
    assert step(b, 1, bad, pay=True) == rules.lines()["paid_retry"]
    assert len(nodes(b)) == before and len(b.wallet.tokens(rules.PATH_TOKEN)) == 1 and b.state.player.yiwen.node == 0


def test_tree_hides_unwalked_text(on):
    b = trail(on, "乙")
    step(b, 1)
    step(b, 0)
    step(b, 0)
    tree = actions.card(b)["tree"]
    assert len(tree["paths"]) == 2
    for path in tree["paths"]:
        assert "text" not in path and all(set(s) == {"node", "depth", "label", "by", "typed", "steps"} for s in path["steps"])
    mine = [p for p in tree["paths"] if p["mine"]]
    assert len(mine) == 1 and mine[0]["by"] == "乙" and mine[0]["own"] is True and mine[0]["steps"][0]["label"] == actions.card(b)["scenes"][0]["pick"]
    firsts = [u for u in tree["unwalked"] if u["depth"] == 1]
    assert len(firsts) == 1 and len(firsts[0]["labels"]) == 1  # 三個猜法開了兩個，剩一個
    assert all(not ({"text", "options", "ledger"} & set(u)) for u in tree["unwalked"])
    flat = repr(tree)
    for n in nodes(b):
        for para in n["text"]:
            assert para not in flat  # 全圖一個正文字都不放


def test_reattached_finder_other_pick_is_a_branch(on):
    """第 253 批記下的現況（撤回後接回的發掘者改按別顆，以前多開一條不佔名額的路）：第 284 批起照父節點有沒有子節點數。"""
    other = Game.new(on.content, "戊", rng=random.Random(5), world=on.world)
    other.now = on.now
    claim(other, "bell_night", place=other.state.player.location)
    step(other, 0)
    w = other.state.player.yiwen
    tid, first = w.tale, w.node
    w.tale, w.node, w.own_from = 0, 0, 0  # 主交易撤回：存檔回到第一步之前，旁檔那一則還在
    step(other, 1)
    kids = store_of(other).children(tid, 0)
    assert len(kids) == 2 and [k["branch"] for k in kids] == [0, 1] and kids[0]["id"] == first
