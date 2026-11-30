"""異聞三（第 284 批）：岔路（設計 2.2.2、2.2.4、2.2.5、2.2.8、2.3；Joy 2026-11-30 拿掉問路香：每個人在每一則上免費開一條自己的路，
整則最多 branch_cap 條，滿了只能走前面的人選過的）。一條岔路怎麼數、一人一條、自己說也是岔路、開滿、同時開、全圖不露沒走過的字。
測試內容的 game（yiwen_kit.use_test_lines）。"""
import random

import pytest

from tianxia.engine import Game
from tianxia.features.yiwen import actions, rules
from tianxia.features.yiwen.store import store_of
from tianxia.state import YiwenWalk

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
    game.now = game.now or 1_800_000_000.0
    claim(game, OPENING)
    walk_all(game)  # 發掘者走完三步（替身）
    actions.drop(game)
    return game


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


def test_one_path_each_then_walked_only(on):
    b = trail(on, "乙")
    assert states(b) == ["walked", "free", "free"]
    assert actions.card(b)["left"] == {"branches": on.content.config.yiwen.branch_cap, "mine": 1, "opened": 0}
    step(b, 1, good())
    step(b, 0)
    step(b, 0)
    actions.drop(b)
    b2 = trail(on, "乙")  # 同一個人再走一趟：自己那一條開過了
    card = actions.card(b2)
    assert [x["state"] for x in card["choices"]] == ["walked", "walked", "mine"] and card["typed"]["state"] == "locked"
    assert card["left"]["mine"] == 0
    assert step(b2, 2) == rules.lines()["mine_here"]
    assert step(b2, "typed", text="一隻會背兵法的鵝") == rules.lines()["mine_here"]
    c = trail(on, "丙")  # 別人照樣開得了
    assert states(c) == ["walked", "walked", "free"]
    assert A in step(c, "typed", good(), text="一隻會背兵法的鵝")
    mine = [n for n in nodes(c) if n["by_shown"] == "丙"]
    assert len(mine) == 1 and mine[0]["branch"] == 1 and mine[0]["paid"] is None


def test_own_path_continues_below_the_branch(on):
    """開了自己的路之後，往下兩步接著寫（父節點還沒有子節點）不算岔路，也不會被「一人一條」擋住。"""
    b = trail(on, "乙")
    step(b, 1, good())
    assert states(b) == ["free", "free", "free"]
    step(b, 2, good())
    assert all(st == "free" for st in states(b))
    assert [n["branch"] for n in nodes(b) if n["by_shown"] == "乙"] == [1, 0]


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


def test_same_path_race_second_replays(on):
    b, c = trail(on, "乙"), trail(on, "丙")
    rb = actions.step_request(b, body(b, 1))
    rc = actions.step_request(c, body(c, 1))
    assert A in actions.apply_step(b, rb, good(), "")
    got = actions.apply_step(c, rc, good(), "")
    assert got[0] == rules.lines()["taken"][0]  # 當成重放：丙沒有用掉自己那一條
    assert actions.card(c)["left"]["mine"] == 1


def test_different_paths_race_recount_in_c(on):
    """設計 2.2.5：兩張單都在 A 看到還能開；C 重數，後到的那一張整則開滿了：不寫。"""
    on.content.config.yiwen.branch_cap = 1
    b, c = trail(on, "乙"), trail(on, "丙")
    rb = actions.step_request(b, body(b, 1))
    rc = actions.step_request(c, body(c, 2))
    assert A in actions.apply_step(b, rb, good(), "")
    assert actions.apply_step(c, rc, good(), "") == rules.lines()["full_paths"]
    assert c.state.player.yiwen.node == 0


def test_store_counts_mine_inside_the_write(on):
    """旁檔 add_node 自己再數一次（一人一條）：繞過 A、C 直接寫第二條也寫不進去。"""
    b = trail(on, "乙")
    step(b, 1, good())
    tid = b.state.player.yiwen.tale
    t = on.content.config.yiwen
    got = store_of(b).add_node(tale=tid, parent=0, depth=1, pick="第四顆", typed=True, by=actions._key(b), shown="乙", luck=rules.GOOD,
                               text=[A, B], options=["a", "b", "c"], ledger=[], fallback=False, at=1.0, branch_cap=t.branch_cap,
                               per_player=t.per_player_branches)
    assert got.kind == "mine"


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
