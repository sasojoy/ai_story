"""門派論劍第二批：論劍榜（勝 2 分、和 1 分、同分看單挑贏的場數）、季末第一（金印「天下第一門」一整季、凌煙閣一格）、
論劍壁（跨季、每週勝的門派一格；整頁 /lunjian/wall）、禮匣開出的免費絕招動畫還剩幾次。"""
from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient
from lunjian_kit import season21_game, seat

from tianxia.core import public_base  # 季名照 Config.public（內測轉公測）
from tianxia.core import lunjian_base
from tianxia.features.lingyan import hall
from tianxia.features.lunjian import actions, wall, wall_html
from tianxia.state import (
    LunjianBag,
    LunjianBout,
    LunjianMatch,
    LunjianWeek,
    LunjianWorld,
    WorldState,
)


def _match(a: str, b: str, tiers: list[str], winner: str) -> LunjianMatch:
    seats_a = [seat(f"{a}{i}", a, 10, key=f"{a}{i}") for i in range(2)] + [seat(f"{a}師兄", a, 10, key="")]
    seats_a[-1].key = ""
    seats_b = [seat(f"{b or '客'}{i}", b, 10, key=f"{b}{i}" if b else "") for i in range(3)]
    if not b:
        for x in seats_b:
            x.key = ""
    return LunjianMatch(a=a, b=b, seats_a=seats_a, seats_b=seats_b, winner=winner,
                        bouts=[LunjianBout(seat=i, tier=t) for i, t in enumerate(tiers)])


def _world() -> LunjianWorld:
    """三週：白馬寺 2 勝 1 和（5 分）、青旗寨 2 勝 1 負（4 分、單挑多）、嵩陽 1 勝 1 和 1 負（3 分）。"""
    return LunjianWorld(weeks=[
        LunjianWeek(week=1, drawn=True, fought=True, matches=[
            _match("baima", "lulin", ["險勝", "險勝", "落敗"], "a"),
            _match("songyang", "", ["大勝", "大勝", "險勝"], "a")]),
        LunjianWeek(week=2, drawn=True, fought=True, matches=[
            _match("baima", "songyang", ["僵持", "險勝", "落敗"], ""),
            _match("lulin", "", ["大勝", "大勝", "大勝"], "a")]),
        LunjianWeek(week=3, drawn=True, fought=True, matches=[
            _match("baima", "", ["險勝", "落敗", "大勝"], "a"),
            _match("lulin", "songyang", ["大勝", "險勝", "落敗"], "a")]),
        LunjianWeek(week=4),  # 還沒打的不算
    ])


def test_the_board_counts_points_then_bout_wins_and_skips_the_guests():
    rows = lunjian_base.standings(_world())
    assert [(r.sect, r.won, r.drawn, r.lost, r.points) for r in rows] == [
        ("baima", 2, 1, 0, 5), ("lulin", 2, 0, 1, 4), ("songyang", 1, 1, 1, 3)]
    assert rows[0].fighters == {"baima0": 3, "baima1": 3}  # 師兄不算
    a = LunjianWorld(weeks=[LunjianWeek(week=1, fought=True, matches=[
        _match("x", "", ["險勝", "險勝", "落敗"], "a"), _match("y", "", ["大勝", "大勝", "大勝"], "a")])])
    assert [r.sect for r in lunjian_base.standings(a)] == ["y", "x"]  # 同分：單挑贏得多的在前
    assert lunjian_base.standings(None) == []


def test_the_champion_waits_for_the_season_to_end():
    season = WorldState(lunjian=_world())
    assert lunjian_base.champion(season) == ""
    season.ended = True
    assert lunjian_base.champion(season) == "baima"
    assert lunjian_base.champion(WorldState(ended=True)) == "" and lunjian_base.champion(None) == ""


def test_the_last_champion_wears_the_gold_seal_all_season(monkeypatch):
    game = season21_game()
    old = WorldState(lunjian=_world(), ended=True)
    asked = []
    monkeypatch.setattr(game.state.player, "season_number", 2)
    monkeypatch.setattr(game.world, "past_season", lambda n: asked.append(n) or old, raising=False)
    actions.on_sync(game)
    actions.on_sync(game)
    assert asked == [1]  # 一季只讀一次舊季
    view = actions.status(game)["lunjian"]
    assert view["crown"] == {"seal": "天下第一門", "sect": "白馬寺", "mine": True, "note": f"{public_base.label(game.content, 1, cn=True)}門派論劍第一"}
    assert any("天下第一門" in r.text for r in game.state.world.rumors)
    game.state.player.sect = "lulin"
    assert actions.status(game)["lunjian"]["crown"]["mine"] is False


def test_the_first_season_has_no_crown_and_the_board_marks_mine():
    game = season21_game()
    actions.on_sync(game)
    assert actions.status(game)["lunjian"]["crown"] is None
    game.state.world.lunjian.weeks = _world().weeks
    board = actions.status(game)["lunjian"]["board"]
    assert [r["sect"] for r in board["rows"]] == ["白馬寺", "青旗寨", "嵩陽劍廬"]
    assert board["rows"][0]["mine"] and not board["rows"][0]["first"]  # 還沒收季：不標第一
    game.state.world.ended = True
    assert actions.status(game)["lunjian"]["board"]["rows"][0]["first"]


def test_outsiders_get_only_the_wall_plaque():
    game = season21_game()
    game.state.player.sect = None
    view = actions.status(game)["lunjian"]
    assert view["outside"] and view["wall"] == actions.WALL and "week" not in view


def test_the_wall_paints_each_weekly_winner_and_crowns_the_season():
    content = season21_game().content
    season = WorldState(lunjian=_world(), ended=True)
    b = wall.band(3, season, content, actions.GUEST_SECT)
    assert [(p.week, p.sect, p.score) for p in b.panels] == [
        (1, "baima", "二比一"), (1, "songyang", "三比〇"), (2, "lulin", "三比〇"), (3, "baima", "二比一"), (3, "lulin", "二比一")]
    assert b.panels[1].foe == actions.GUEST_SECT and b.panels[0].fighters[-1] == ("baima師兄", True)
    assert b.first == "白馬寺" and not b.live
    html = wall_html.page([b])
    assert "天下第一門" in html and 'id="s3-crown"' in html and "第三季" in html and "補位" in html
    assert html.index("s3-crown") < html.index("第三週")  # 收了季的那一面在這一季最新的那一頭
    assert html.index("第三週") < html.index("第一週")  # 新的在前（rtl：畫在最右邊）
    assert "論劍壁" in wall_html.page([]) and "素牆" in wall_html.page([])


def test_the_wall_reads_every_season_of_the_store():
    store = SimpleNamespace(
        get_season_number=lambda: 3,
        past_season=lambda n: {1: WorldState(lunjian=_world(), ended=True), 2: WorldState(ended=True)}[n],
        get_season=lambda: WorldState(lunjian=LunjianWorld(weeks=_world().weeks[:1])),
    )
    bands = wall.wall(store, season21_game().content, actions.GUEST_SECT)
    assert [b.season for b in bands] == [3, 1] and bands[0].live and not bands[0].first  # 第二季沒有論劍：不畫


def test_the_hall_gives_the_champion_sect_one_cell():
    content = season21_game().content
    s = hall.scroll(1, WorldState(lunjian=_world(), ended=True), content, [], [], {})
    cell = next(c for c in s.cells if c.name == "白馬寺")
    assert [h.label for h in cell.honors] == ["天下第一門"] and "baima0、baima1" in cell.honors[0].deed


def test_the_wall_page_needs_login_and_the_switch(monkeypatch):
    import server

    client = TestClient(server.app, raise_server_exceptions=False)
    assert client.get("/lunjian/wall").status_code == 401
    monkeypatch.setattr(server, "_account", lambda request: "k")
    monkeypatch.setattr(server.CONTENT.config.lunjian, "enabled", False)
    assert client.get("/lunjian/wall").status_code == 404
    monkeypatch.setattr(server.CONTENT.config.lunjian, "enabled", True)
    got = client.get("/lunjian/wall")
    assert got.status_code == 200 and "論劍壁" in got.text


class _Wallet:
    def __init__(self, rows):
        self.rows = rows

    def purchases(self, owner):
        return self.rows


def test_vouchers_left_counts_what_the_studio_used():
    state = SimpleNamespace(player=SimpleNamespace(lunjian=LunjianBag(moves=2)))
    used = SimpleNamespace(data={lunjian_base.VOUCHER: 1}, refunded=None)
    back = SimpleNamespace(data={lunjian_base.VOUCHER: 1}, refunded=5.0)  # 退回、撤回的還回來
    paid = SimpleNamespace(data={"move_order": 1}, refunded=None)
    assert lunjian_base.vouchers_left(state, _Wallet([used, back, paid]), "k") == 1
    assert lunjian_base.vouchers_left(state, _Wallet([used, used, used]), "k") == 0
    assert lunjian_base.vouchers_left(state, None, "k") == 0
    assert lunjian_base.vouchers_left(SimpleNamespace(player=SimpleNamespace(lunjian=None)), _Wallet([]), "k") == 0
