"""異聞四（第 285 批）：這一段讀不通、檢舉、先遮、管理者處理與禁寫（設計 5.2、5.3；評審焦點 4），異聞錄與全圖的讀法（設計 2.4；評審 8），
三條路由關著 404、開著沒登入 401。測試內容的 game。"""
import random

import pytest
from fastapi.testclient import TestClient

from tianxia.characters import CharacterStore
from tianxia.engine import Game
from tianxia.features.yiwen import actions, rules
from tianxia.features.yiwen.store import store_of
from tianxia.state import YiwenWalk

from yiwen_kit import claim, turn_on, use_test_lines, walk_all

OPENING = "fog_figure"


@pytest.fixture
def on(game, monkeypatch):
    use_test_lines(monkeypatch)
    turn_on(game)
    game.content.config.yiwen.discover_chance = 0.0
    game.content.config.yiwen.fallback_max_per_path = 3  # 測試內容不叫模型（幕都是替身）
    game.now = game.now or 1_800_000_000.0
    claim(game, OPENING)
    walk_all(game)
    actions.drop(game)
    monkeypatch.setattr(Game, "is_admin", lambda self: self.state.player.name == "管")
    return game


def tid(game):
    return int(store_of(game).tales(int(game.state.player.season_number or 0))[0]["id"])


def first_node(game):
    return [n for n in store_of(game).nodes(tid(game)) if int(n["depth"]) == 1][0]


def walker(finder, name):
    other = Game.new(finder.content, name, rng=random.Random(len(name)), world=finder.world)
    other.state.player.location = finder.state.player.location
    other.state.player.journey = None
    other.now = finder.now
    other.state.world = finder.state.world
    w = other.state.player.yiwen = YiwenWalk()
    w.opening, w.tale, w.place, w.role = OPENING, tid(finder), other.state.player.location, rules.TRAIL
    CharacterStore(other.world.db).save(other.state)  # 管理者禁寫照名號讀存檔
    return other


def walk(game, picks):
    for pick in picks:
        c = actions.card(game)
        actions.step(game, {"tale": c["tale"], "opening": c["opening"], "node": c["node"], "pick": pick})


def readers(finder, n, walked=True):
    out = []
    for i in range(n):
        g = walker(finder, f"讀者{i}")
        if walked:
            walk(g, [0, 0, 0])
        out.append(g)
    return out


def test_unreadable_needs_count_and_share(on):
    nid = first_node(on)["id"]
    on.content.config.yiwen.unreadable_reports = 2
    on.content.config.yiwen.unreadable_share = 0.5
    rs = readers(on, 4)  # 看過的人：發掘者＋四個＝五個
    actions.report(rs[0], nid, "scene", "unreadable")
    actions.report(rs[1], nid, "scene", "unreadable")
    assert "unreadable" not in store_of(on).marks(nid)  # 兩個：到了人數、不到五成
    actions.report(rs[2], nid, "scene", "unreadable")
    assert "unreadable" in store_of(on).marks(nid)
    st = actions.tale_view(rs[3], tid(on))["tree"]["paths"][0]["steps"][0]
    assert st["text"] == [] and st["summary"]  # 換成梗概，原文留在旁檔
    assert store_of(on).node(nid)["text"]


def test_only_viewers_can_report(on):
    nid = first_node(on)["id"]
    stranger = walker(on, "路人")
    assert actions.report(stranger, nid, "scene", "unreadable") is None
    assert actions.report(on, nid, "scene", "unreadable") == rules.lines()["reported"]  # 發掘者也可以按自己的幕
    assert actions.report(on, nid, "scene", "nonsense") is None and actions.report(on, nid, "words", "unreadable") is None


def test_reports_give_nothing(on):
    nid = first_node(on)["id"]
    before = on.state.player.model_dump()
    actions.report(on, nid, "scene", "abuse")
    assert on.state.player.model_dump() == before


def test_abuse_hides_then_keep_restores_and_sticks(on):
    nid = first_node(on)["id"]
    on.content.config.yiwen.abuse_hide_reports = 2
    rs = readers(on, 3)
    actions.report(rs[0], nid, "words", "abuse")
    actions.report(rs[1], nid, "words", "abuse")
    assert "words" in store_of(on).marks(nid)
    removed = rules.lines()["removed"]
    assert actions.tale_view(rs[2], tid(on))["zhupi"]["words"] in removed
    admin = walker(on, "管")
    listed = actions.admin_reports(admin)
    assert [(r["node"], r["target"], r["count"], r["hidden"]) for r in listed] == [(nid, "words", 2, True)]
    actions.admin_keep(admin, nid, "words")
    assert "words" not in store_of(on).marks(nid) and actions.admin_reports(admin) == []
    actions.report(rs[2], nid, "words", "abuse")
    actions.report(on, nid, "words", "abuse")
    assert "words" not in store_of(on).marks(nid)  # 按過沒事：之後不再自動遮


def test_admin_tools_need_admin(on):
    nid = first_node(on)["id"]
    assert actions.admin_remove(on, nid, "scene") == [actions.ADMIN_ONLY]
    assert actions.admin_reports(on) == []
    assert actions.admin_mute(on, "陸三刀", 3) == [actions.ADMIN_ONLY]


def test_admin_remove_scene_words_tale(on):
    nid = first_node(on)["id"]
    admin = walker(on, "管")
    actions.admin_remove(admin, nid, "scene")
    actions.admin_remove(admin, nid, "words")
    assert {"scene", "words"} <= store_of(on).marks(nid)
    view = actions.tale_view(on, tid(on))
    st = view["tree"]["paths"][0]["steps"][0]
    assert st["text"][0] in rules.lines()["removed"] and st["label"] in rules.lines()["removed"]
    actions.admin_remove_tale(admin, tid(on))
    book = actions.book(on)
    assert book["tales"][0]["removed"] and "hook" not in book["tales"][0]


def test_removed_tale_releases_walkers(on):
    b = walker(on, "乙")
    walk(b, [0])  # 走在半路
    paid = list(b.state.player.yiwen.paid_scenes)
    actions.admin_remove_tale(walker(on, "管"), tid(on))
    assert actions.on_sync(b, 0.0) and b.state.player.yiwen.opening == ""
    assert actions.menu(b) is None and b.state.player.yiwen.paid_scenes == paid  # 放手、不再給獎勵


def test_mute_greys_typed_and_branches(on):
    b = walker(on, "乙")
    actions.admin_mute(walker(on, "管"), "乙", 2)
    c = actions.card(b)
    assert c["typed"]["state"] == "spent"
    got = actions.step(b, {"tale": c["tale"], "opening": c["opening"], "node": c["node"], "pick": "typed", "text": "一隻會說話的鵝"})
    assert got == rules.lines()["locked"]
    actions.admin_mute(walker(on, "管"), "乙", 0)
    assert actions.card(b)["typed"]["state"] == "open"


def test_tale_text_only_for_walked_nodes(on):
    b = walker(on, "乙")
    walk(b, [1, 0, 0])  # 乙開自己的路
    view = actions.tale_view(walker(on, "丙"), tid(on))
    assert all("text" not in st for p in view["tree"]["paths"] for st in p["steps"])  # 沒走過：只有做法與落款
    mine = actions.tale_view(b, tid(on))
    assert any("text" in st for p in mine["tree"]["paths"] for st in p["steps"])


def test_book_this_season_and_past(on):
    book = actions.book(on)
    assert book["current"] and [t["tid"] for t in book["tales"]] == [tid(on)] and book["past"] == []
    card = book["tales"][0]
    assert card["walkers"] == 1 and card["pending"] and card["verdict"] is None and "text" not in card


def test_book_hides_paths_that_do_not_count(on):
    on.content.config.yiwen.fallback_max_per_path = 1  # 測試內容的幕全是替身：沒有一條算數
    assert actions.book(on)["tales"][0]["zhupi"] is None


def test_player_words_with_braces_are_literal_in_verdict(on, monkeypatch):
    nid = first_node(on)["id"]
    import sqlite3
    con = sqlite3.connect(store_of(on).path)
    con.execute("UPDATE nodes SET pick = ? WHERE id = ?", ("{who}的{n}", nid))
    con.commit()
    con.close()
    on.content.config.yiwen.fallback_max_per_path = 3
    on.state.world.time += on.content.config.yiwen.verdict_hours * rules.HOUR * float(on.content.config.time_scale or 1.0)
    actions.world_step(on.state, on.content, on.world, 1.0)
    frame = actions.tale_view(on, tid(on))["verdict_frame"]
    assert "{who}的{n}" in frame


def test_book_brief_counts_and_marks_my_settled_tales(on):
    """第 286 批：main.yiwen.book 是異聞錄那一顆入口的字與紅點（自己走過、已經定論的那幾則）。"""
    brief = actions.status(on)["yiwen"]["book"]
    assert brief == {"tales": 1, "settled": 0, "mine": []}
    on.content.config.yiwen.fallback_max_per_path = 3
    on.state.world.time += on.content.config.yiwen.verdict_hours * rules.HOUR * float(on.content.config.time_scale or 1.0)
    actions.world_step(on.state, on.content, on.world, 1.0)
    assert actions.status(on)["yiwen"]["book"] == {"tales": 1, "settled": 1, "mine": [tid(on)]}
    other = walker(on, "丁")  # 沒走過的人：數得到，紅點不亮
    assert actions.status(other)["yiwen"]["book"] == {"tales": 1, "settled": 1, "mine": []}


# ── 路由 ──


def test_routes_404_off_and_401_on_without_login(monkeypatch):
    import server

    client = TestClient(server.app, raise_server_exceptions=False)
    monkeypatch.setattr(server.CONTENT.config.yiwen, "enabled", False)
    assert client.get("/api/yiwen/book").status_code == 404
    assert client.get("/api/yiwen/tale/1").status_code == 404
    assert client.post("/api/yiwen/report", json={}).status_code == 404
    monkeypatch.setattr(server.CONTENT.config.yiwen, "enabled", True)
    assert client.get("/api/yiwen/book").status_code == 401
    assert client.get("/api/yiwen/tale/1").status_code == 401
    assert client.post("/api/yiwen/report", json={}).status_code == 401
