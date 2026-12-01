"""same_behavior 的 covers、--covers、--crossover 與前半快照（測試流程優化第 107 批）。整條比對在波末閘門跑，這裡只驗不開伺服器就看得到的。"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def sb(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from sb import harness  # 只走 sb.harness 這條路徑，不要 scripts.sb（同 same_behavior.py 開頭）

    if not harness.TRACK_NAMES:
        harness.load_tracks()
    return harness


def _packages() -> set[str]:
    return {p.name for p in (ROOT / "tianxia" / "features").iterdir() if p.is_dir() and (p / "__init__.py").exists()}


def test_every_track_declares_covers_of_real_packages(sb):
    packages = _packages()
    assert sb.TRACK_NAMES, "一軌都沒載到"
    for t in sb.TRACK_NAMES:
        assert sb.COVERS.get(t), f"軌 {t} 沒寫 covers（register_track 的 covers=，量法見 harness.COVERS 的說明）"
        unknown = set(sb.COVERS[t]) - packages
        assert not unknown, f"軌 {t} 的 covers 有不存在的包 {sorted(unknown)}"
    assert set(sb.ALWAYS_TRACKS) <= set(sb.TRACK_NAMES), f"ALWAYS_TRACKS 有不是軌的 {sorted(set(sb.ALWAYS_TRACKS) - set(sb.TRACK_NAMES))}"
    lonely = sorted(packages - {p for t in sb.TRACK_NAMES for p in sb.COVERS[t]})
    if lonely:  # 不紅、不自己補軌：寫進回報
        warnings.warn(f"沒有一軌走到的包：{lonely}", stacklevel=1)


def test_the_mutated_package_is_in_that_tracks_covers(sb):
    """selftest 改一個字的那一句（_mutant 的找法：列的檔裡剛好一處的那一個）落在哪一包，那一包要在那一軌的 covers：不然 --covers 挑不到自己證明抓得到的那一包。"""
    for t in sb.TRACK_NAMES:
        files, (old, _) = sb.MUTATIONS[t]
        hit = next((rel for rel in files if (ROOT / rel).exists() and (ROOT / rel).read_text(encoding="utf-8").count(old) == 1), None)
        assert hit, f"軌 {t} 改一個字的那一句在列的檔裡找不到剛好一處"
        parts = Path(hit).parts
        package = parts[2] if parts[:2] == ("tianxia", "features") else Path(hit).stem if parts[0] == "web" else None
        if package in _packages():
            assert package in sb.COVERS[t], f"軌 {t} 改的是 {hit}，covers 沒有 {package}"


def test_pick_takes_the_tracks_that_cover_the_package_plus_always(sb, monkeypatch):
    monkeypatch.setattr(sb, "TRACK_NAMES", ("a", "b", "c", "battle"))
    monkeypatch.setattr(sb, "COVERS", {"a": ("x",), "b": ("y",), "c": ("x", "y"), "battle": ("z",)})
    monkeypatch.setattr(sb, "ALWAYS_TRACKS", ("battle",))
    assert sb.pick_tracks(["x"]) == ["a", "c", "battle"]
    assert sb.pick_tracks(["nothing"]) == ["battle"]
    assert sb.pick_tracks(["x", "y"], ["b", "battle"]) == ["b", "battle"]  # --tracks 同時給取交集


@pytest.fixture
def measure_tool():
    spec = importlib.util.spec_from_file_location("_covers_measure_under_test", ROOT / "scripts" / "sb" / "covers_measure.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _row(*fns: str, web: tuple[str, ...] = ()) -> dict:
    return {"fns": list(fns), "web": list(web)}


def test_analyze_takes_off_the_common_group_per_profile(measure_tool):
    """第 109 批：共同組照設定各算（被 ≥ 門檻比例的軌碰到），扣掉之後碰到的包才算；web/<包>.js|css 併進來。"""
    hook, a1, b1 = "features/a/x.py:hook:1", "features/a/x.py:only:9", "features/b/y.py:f:3"
    season = {"t1": _row(hook, a1), "t2": _row(hook, b1), "t3": _row(hook, "core/x.py:g:1"), "t4": _row(hook, web=("c.js", "style.css", "c/inner.js"))}
    test = {"t1": _row(b1), "t2": _row(b1), "t3": _row(b1), "t4": _row(b1, hook)}  # 這一設定 b1 是共同組、hook 不是
    covers = measure_tool.track_covers({"season21": season, "test": test}, {"a", "b", "c"}, 0.9)
    assert covers == {"t1": ["a"], "t2": ["b"], "t3": [], "t4": ["a", "c"]}
    assert measure_tool.track_covers({"season21": season}, {"a", "b", "c"}, 1.01)["t1"] == ["a"], "門檻高於 100% 就沒有共同組"
    assert measure_tool.package_of("features/a/x.py:f:1") == "a" and measure_tool.package_of("engine.py:f:1") is None


def test_analyze_guards_that_always_tracks_catch_the_common_group(measure_tool):
    hook = "features/a/x.py:hook:1"
    rows = {"t1": _row(hook), "t2": _row(hook), "t3": _row(hook), "battle": _row("core/x.py:g:1")}
    assert measure_tool.always_gaps({"season21": rows}, 0.75, ("battle",)) == [f"season21 {hook}"], "共同組裡 ALWAYS 沒碰到的包函式要列出來（analyze 會結束碼 1）"
    rows["battle"] = _row(hook)
    assert measure_tool.always_gaps({"season21": rows}, 0.75, ("battle",)) == []


def test_write_replaces_covers_and_drops_the_hand_written_note(measure_tool):
    text = ('register_track("a", A, ((), ("x", "y")), "season21",\n'
            '               # 合 K 波時補：手寫的\n'
            '               covers=("old",))\n'
            'register_track("b", B, ((), ("x", "y")), "week7")\n')
    out, done = measure_tool.rewrite_covers(text, {"a": ["p", "q"], "b": ["r"]})
    assert done == ["b", "a"]
    assert out == ('register_track("a", A, ((), ("x", "y")), "season21",\n'
                   '               covers=("p", "q"))\n'
                   'register_track("b", B, ((), ("x", "y")), "week7",\n'
                   '               covers=("r",))\n')


def test_seat_covers_subtract_the_track_common_set(measure_tool):
    """第 112 批：座位扣掉同一設定**軌**的共同組（座位自己不算進共同組），各設定取聯集。"""
    hook, a1, b1 = "features/a/x.py:hook:1", "features/a/x.py:only:9", "features/b/y.py:f:3"
    tracks = {"week7": {"t1": _row(hook), "t2": _row(hook), "t3": _row(hook, a1)}, "season21": {"t1": _row(b1), "t2": _row(b1)}}
    seats = {"week7": {"duel": _row(hook, a1), "arts": _row(hook)}, "season21": {"duel": _row(b1, hook)}}
    covers = measure_tool.seat_covers(tracks, seats, {"a", "b"}, 0.9)
    assert covers == {"arts": [], "duel": ["a"]}, "week7 的 hook 是軌的共同組；season21 的 b1 是、hook 不是"


def test_pick_seats_union(sb, monkeypatch):
    monkeypatch.setattr(sb, "BOT_SEATS", {"always": ((), None), "named": ((), None), "covered": ((), None), "other": ((), None)})
    monkeypatch.setattr(sb, "SEAT_COVERS", {"always": ("z",), "named": ("z",), "covered": ("x",), "other": ("y",)})
    monkeypatch.setattr(sb, "ALWAYS_TRACKS", ("always",))
    assert sb.pick_seats(["x"], ["named"]) == ["always", "named", "covered"], "ALWAYS、軌名、covers 交集三者聯集"
    assert sb.pick_seats([], []) == ["always"]
    assert [s for s, _ in sb._bot_runs(["named"])] == [], "沒給包照舊：座位名在軌清單上才跑（這裡的座位沒有設定）"


def test_compare_bot_covers_adds_the_covered_seats(sb, monkeypatch, tmp_path):
    seen = []

    def grab(chains, workers):
        seen.extend(chains)
        raise KeyboardInterrupt

    monkeypatch.setattr(sb, "_run_set", grab)
    for packages in (None, ["nothing-here"], [sb.SEAT_COVERS["duel"][0]]):
        seen.clear()
        with pytest.raises(KeyboardInterrupt):
            sb.compare(ROOT, ROOT, tmp_path, ["season21"], 1, True, tracks=["facade"], bot_packages=packages)
        seats = {c[0][0][c[0][0].index("--seats") + 1] for c in seen if c[0][0][0] == "bots"}
        assert seats == ({"duel"} if packages and packages[0] != "nothing-here" else set()), (packages, seats)  # season21 只有 duel 這個座位


def test_every_seat_has_covers(sb):
    packages = _packages()
    assert sb.BOT_SEATS, "一個座位都沒登記"
    for s in sb.BOT_SEATS:
        assert sb.SEAT_COVERS.get(s), f"座位 {s} 沒寫 covers（register_bots 的 covers=，量法見 covers_measure.py）"
        unknown = set(sb.SEAT_COVERS[s]) - packages
        assert not unknown, f"座位 {s} 的 covers 有不存在的包 {sorted(unknown)}"


def test_rewrite_covers_handles_register_bots(measure_tool):
    text = ('register_track("a", A, ((), ("x", "y")), "season21")\n'
            'register_bots("duel", P, run)  # 約戰的假人\n'
            'register_bots("arts", P, run,\n'
            '              covers=("old",))\n')
    covers = {"a": ["p"], "bots:duel": ["q", "r"], "bots:arts": ["s"]}
    out, done = measure_tool.rewrite_covers(text, covers)
    assert sorted(done) == ["a", "bots:arts", "bots:duel"]
    assert out == ('register_track("a", A, ((), ("x", "y")), "season21",\n'
                   '               covers=("p",))\n'
                   'register_bots("duel", P, run,\n'
                   '              covers=("q", "r"))  # 約戰的假人\n'
                   'register_bots("arts", P, run,\n'
                   '              covers=("s",))\n')
    only, done = measure_tool.rewrite_covers(text, {"bots:duel": ["q"], "bots:arts": ["s"]}, ("register_bots",))
    assert sorted(done) == ["bots:arts", "bots:duel"] and only.startswith('register_track("a", A, ((), ("x", "y")), "season21")\n'), "--seats-only 不動軌"


def _chains(sb, monkeypatch, tmp_path, crossover: bool, tracks: list[str]) -> list[list]:
    seen = []

    def grab(chains, workers):
        seen.extend(chains)
        raise KeyboardInterrupt  # 只看組出來的串，不真的跑

    monkeypatch.setattr(sb, "_run_set", grab)
    with pytest.raises(KeyboardInterrupt):
        sb.compare(ROOT, ROOT, tmp_path, ["test"], 1, False, tracks=tracks, crossover=crossover)
    return [[step[0] for step in chain] for chain in seen]


def test_compare_without_crossover_has_no_half_runs(sb, monkeypatch, tmp_path):
    runs = [args for chain in _chains(sb, monkeypatch, tmp_path, False, ["sortie"]) for args in chain]
    assert len(runs) == 2 and not any("--part" in a or "--snapshot" in a for a in runs)


def test_compare_crossover_takes_the_half_from_the_base_full_run(sb, monkeypatch, tmp_path):
    chains = _chains(sb, monkeypatch, tmp_path, True, ["sortie"])
    full = next(c for c in chains if "--snapshot" in c[0])
    assert len(full) == 2 and full[1][full[1].index("--part") + 1] == "second", "head 後半要排在 base 整段（出快照）之後同一串"
    assert full[1][full[1].index("--db") + 1] == full[0][full[0].index("--snapshot") + 1], "後半接的就是快照"
    assert not any("first" in a for c in chains for a in c), "base 前半不再另開"


def test_compare_crossover_keeps_the_old_half_for_a_twin(sb, monkeypatch, tmp_path):
    twin = next(iter(sb.FULL_SAME_AS))
    chains = _chains(sb, monkeypatch, tmp_path, True, [twin, sb.FULL_SAME_AS[twin]])
    firsts = [c for c in chains if c[0][c[0].index("--track") + 1] == twin]
    assert len(firsts) == 1 and "first" in firsts[0][0] and "second" in firsts[0][1], "整段同一軌的照舊另開 base 前半（切點不同）"


def test_snapshot_copies_every_file_under_the_half_name(sb, tmp_path):
    db = tmp_path / "cmp_base_x_test.db"
    con = sqlite3.connect(db)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE t (v)")
    con.execute("INSERT INTO t VALUES (7)")
    con.commit()  # 留在 -wal 裡，連線不關：backup 要拿到這一列
    side = tmp_path / "cmp_base_x_test-tale.sqlite"
    sqlite3.connect(side).close()
    (tmp_path / "cmp_base_x_test.db.x.json").write_text("{}", encoding="utf-8")
    (tmp_path / "cmp_base_x_test-vapid.pem").write_text("k", encoding="utf-8")
    (tmp_path / "cmp_base_x_test-covers").mkdir()
    (tmp_path / "cmp_base_x_test-covers" / "a.txt").write_text("a", encoding="utf-8")
    half = tmp_path / "cmp_half_x_test.db"
    (tmp_path / "cmp_half_x_test-stale.txt").write_text("old", encoding="utf-8")
    sb.snapshot_db(db, half)
    con.close()
    names = {p.name for p in tmp_path.iterdir() if p.name.startswith("cmp_half_")}
    assert names == {"cmp_half_x_test.db", "cmp_half_x_test-tale.sqlite", "cmp_half_x_test.db.x.json", "cmp_half_x_test-vapid.pem", "cmp_half_x_test-covers"}
    copy = sqlite3.connect(half)
    assert copy.execute("SELECT v FROM t").fetchall() == [(7,)]
    copy.close()
    assert (tmp_path / "cmp_half_x_test-covers" / "a.txt").read_text(encoding="utf-8") == "a"


def test_verdict_splits_the_verify_exit_codes(measure_tool):
    """第 283 批：verify 的結束碼拆開（以前一律 1）：3 挑到的一軌都沒紅（最重）、4 沒挑到的也紅、5 有軌沒結果；同時成立取最重。"""
    v = measure_tool.verdict
    assert v(["battle"], [])[0] == 0
    assert v([], [])[0] == 3
    assert v([], ["afterglow"])[0] == 3, "挑到的一軌都沒紅，就算沒挑到的有紅也是 3"
    assert v(["battle"], ["afterglow"])[0] == 4
    assert v(["battle"], [], ["x"])[0] == 5
    assert v(["battle"], ["afterglow"], ["x"])[0] == 4
    assert v([], [], ["x"])[0] == 3
    assert {v(["s"], [])[0], v([], [])[0], v(["s"], ["t"])[0]} == {0, 3, 4}, "座位版不傳 missing，沒有 5"
    assert {1, 2}.isdisjoint({measure_tool.EXIT_NONE_RED, measure_tool.EXIT_STRAY, measure_tool.EXIT_MISSING}), "1、2 留給工具自己壞"
    assert all(v(*a)[1].startswith("判：") for a in (([], []), (["b"], ["c"]), (["b"], [], ["m"]), (["b"], [])))


def _lrow(lines: dict[str, list[int]]) -> dict:
    return {"fns": list(lines), "web": [], "lines": lines}


def test_blind_lines_sorts_the_lines_always_never_walks(measure_tool):
    """第 283 批：共同組裡的包函式，ALWAYS 沒走到、別軌走到的行分 a／b／c；不在共同組、不在包裡的不列；軌數少的排前。"""
    g, core, rare = "features/u/c.py:_gift:112", "core/x.py:g:1", "features/u/c.py:rare:200"
    season = {"battle": _lrow({g: [113, 117], core: [2]}),
              "sprout": _lrow({g: [113, 117, 120], core: [2]}),
              "picked": _lrow({g: [113, 121, 122], core: [2]}),
              "other": _lrow({g: [113, 122, 130], core: [2, 3], rare: [201]})}
    pick = {"u": ["battle", "picked"]}.__getitem__
    rows = measure_tool.blind_lines({"season21": season}, 0.75, ("battle",), pick)
    got = [(r["line"], r["tracks"], r["picked_in"], r["cls"]) for r in rows]
    assert got == [(120, ["sprout"], [], "c"), (121, ["picked"], ["picked"], "a"), (130, ["other"], [], "c"), (122, ["other", "picked"], ["picked"], "b")]
    assert {(r["pkg"], r["file"], r["fn"]) for r in rows} == {("u", "features/u/c.py", "_gift:112")}, "rare 不在共同組、core 不在包裡"
    assert measure_tool.blind_summary(rows) == {"season21": {"a": (0, 0, 1), "b": (0, 0, 1), "c": (1, 1, 2)}}, "函式與包取最壞"
    with pytest.raises(SystemExit):
        measure_tool.blind_lines({"season21": {"battle": _row(g)}}, 0.75, ("battle",), pick)


def test_blind_seats_are_listed_but_not_classified(measure_tool):
    g = "features/u/c.py:_gift:112"
    season = {"battle": _lrow({g: [113]}), "sprout": _lrow({g: [113, 120]})}
    rows = measure_tool.blind_lines({"season21": season}, 0.5, ("battle",), lambda p: ["battle"], {"season21": {"s1": _lrow({g: [120]}), "s2": _row(g)}})
    assert [(r["line"], r["cls"], r["seats"]) for r in rows] == [(120, "c", ["s1"])]


def test_child_lines_flag_is_only_the_third_cell(measure_tool):
    """第 283 批：`_child <out.json> [--lines] <argv…>`；不帶時交給 same_behavior 的 argv 原樣（json 照舊只有 fns、web、secs）。"""
    argv = ["run", "root", "season21", "o.txt", "--track", "sprout"]
    assert measure_tool._child_args(argv) == (False, argv)
    assert measure_tool._child_args(["--lines", *argv]) == (True, argv)


def test_analyze_blind_does_not_write_covers(measure_tool, sb, tmp_path, capsys):
    g = "features/u/c.py:_gift:112"
    (tmp_path / "season21").mkdir()
    for t, lines in {"battle": [113], "sprout": [113, 120]}.items():
        (tmp_path / "season21" / f"{t}.json").write_text(json.dumps(_lrow({g: lines})), encoding="utf-8")
    assert measure_tool.analyze_blind(tmp_path, 0.5) == 0
    assert not (tmp_path / "covers.json").exists()
    assert (tmp_path / "blind.json").exists() and (tmp_path / "blind.md").exists()
    assert "`_gift:112`：120（sprout）" in capsys.readouterr().out


def test_line_merges_only_adds_the_package_for_b_and_c_lines(measure_tool):
    """第 286 批：共同組的包函式，ALWAYS 沒走到的行、走到它而 covers 沒有那一包的軌才併；a 行不動、ALWAYS 走到的行不算、不在包裡的不算。"""
    g, core = "features/u/c.py:_gift:112", "core/x.py:g:1"
    season = {"battle": _lrow({g: [113, 117], core: [2]}),
              "sprout": _lrow({g: [113, 117, 120], core: [2, 3]}),
              "picked": _lrow({g: [113, 121, 122], core: [2]}),
              "other": _lrow({g: [113, 117, 122], core: [2]})}
    covers = {"battle": ["z"], "sprout": ["w"], "picked": ["u"], "other": ["w"]}
    merged, why = measure_tool.line_merges({"season21": season}, covers, 0.75, ("battle",))
    assert merged == {"battle": ["z"], "sprout": ["u", "w"], "picked": ["u"], "other": ["u", "w"]}, "120（c）併進 sprout、122（b）併進 other；121（a）不動；117 是 ALWAYS 走到的"
    assert why == {"other": {"u": ["season21 features/u/c.py:122（_gift:112）"]}, "sprout": {"u": ["season21 features/u/c.py:120（_gift:112）"]}}
    pick = lambda p: {"battle"} | {t for t, v in merged.items() if p in v}  # noqa: E731
    assert [r["cls"] for r in measure_tool.blind_lines({"season21": season}, 0.75, ("battle",), pick)] == ["a", "a", "a"], "補完是固定點"
    assert covers == {"battle": ["z"], "sprout": ["w"], "picked": ["u"], "other": ["w"]}, "傳進去的 covers 不改"


def test_line_merges_takes_each_profile_and_unions(measure_tool):
    """共同組照設定算：一行在 season21 是盲行、在 test 那個函式不在共同組，就只照 season21 併；三設定併進同一個 covers。"""
    g = "features/u/c.py:_gift:112"
    season = {"battle": _lrow({g: [113]}), "sprout": _lrow({g: [113, 120]})}
    test = {"battle": _lrow({g: [113]}), "sprout": _lrow({}), "vista": _lrow({}), "loom": _lrow({g: [113, 130]})}
    week = {"battle": _lrow({g: [113]}), "loom": _lrow({g: [113, 140]})}
    merged, why = measure_tool.line_merges({"season21": season, "test": test, "week7": week}, {"battle": [], "sprout": [], "vista": [], "loom": []}, 0.9, ("battle",))
    assert merged == {"battle": [], "loom": ["u"], "sprout": ["u"], "vista": []}
    assert why == {"loom": {"u": ["week7 features/u/c.py:140（_gift:112）"]}, "sprout": {"u": ["season21 features/u/c.py:120（_gift:112）"]}}, "test 那一設定 _gift 不在共同組，130 不算"


def _write_rows(folder, profile: str, rows: dict[str, dict]) -> None:
    (folder / profile).mkdir(parents=True, exist_ok=True)
    for t, r in rows.items():
        (folder / profile / f"{t}.json").write_text(json.dumps(r), encoding="utf-8")


def _analyze_root(tmp_path):
    root = tmp_path / "root"
    (root / "tianxia" / "features" / "u").mkdir(parents=True)
    (root / "tianxia" / "features" / "u" / "__init__.py").write_text("", encoding="utf-8")
    return root


def test_analyze_merges_lines_and_writes_them_apart(measure_tool, sb, monkeypatch, tmp_path, capsys):
    """第 286 批：併補的條目另寫 covers_lines.json，covers.json 的格式不變。"""
    g = "features/u/c.py:_gift:112"
    monkeypatch.setattr(sb, "ALWAYS_TRACKS", ("battle",))
    folder = tmp_path / "cov"
    _write_rows(folder, "season21", {"battle": _lrow({g: [113]}), "sprout": _lrow({g: [113, 120]})})
    assert measure_tool.analyze(folder, _analyze_root(tmp_path), 0.5) == 0
    assert json.loads((folder / "covers.json").read_text(encoding="utf-8")) == {"battle": [], "sprout": ["u"]}
    assert json.loads((folder / "covers_lines.json").read_text(encoding="utf-8")) == {"sprout": {"u": ["season21 features/u/c.py:120（_gift:112）"]}}
    assert "1 包併進 1 軌" in capsys.readouterr().out


def test_analyze_without_lines_fails_loudly_unless_asked(measure_tool, sb, monkeypatch, tmp_path, capsys):
    """第 286 批：有軌的 json 沒有 lines 回 6、不寫 covers.json；明確帶 --no-lines（lines=False）才照舊函式級。"""
    g = "features/u/c.py:_gift:112"
    monkeypatch.setattr(sb, "ALWAYS_TRACKS", ("battle",))
    folder = tmp_path / "cov"
    _write_rows(folder, "season21", {"battle": _lrow({g: [113]}), "sprout": _row(g, "features/u/c.py:only:9")})
    root = _analyze_root(tmp_path)
    assert measure_tool.analyze(folder, root, 0.6) == measure_tool.EXIT_NO_LINES == 6
    assert not (folder / "covers.json").exists() and not (folder / "covers_lines.json").exists()
    assert "season21 1 軌 sprout" in capsys.readouterr().out
    assert measure_tool.analyze(folder, root, 0.6, lines=False) == 0, "only:9 只有一軌碰到，不在共同組（門檻 60%）"
    assert json.loads((folder / "covers.json").read_text(encoding="utf-8")) == {"battle": [], "sprout": ["u"]}
    assert not (folder / "covers_lines.json").exists()


def test_analyze_stops_when_the_fixed_point_breaks(measure_tool, sb, monkeypatch, tmp_path, capsys):
    g = "features/u/c.py:_gift:112"
    monkeypatch.setattr(sb, "ALWAYS_TRACKS", ("battle",))
    monkeypatch.setattr(measure_tool, "line_merges", lambda by_profile, covers, threshold, always: (covers, {}))
    folder = tmp_path / "cov"
    _write_rows(folder, "season21", {"battle": _lrow({g: [113]}), "sprout": _lrow({g: [113, 120]})})
    assert measure_tool.analyze(folder, _analyze_root(tmp_path), 0.5) == measure_tool.EXIT_FIXED_POINT == 7
    assert not (folder / "covers.json").exists()
    assert "c features/u/c.py:120（_gift:112）走到 sprout" in capsys.readouterr().out


def test_measure_records_lines_by_default(measure_tool, monkeypatch):
    """第 286 批：measure 預設記行；--lines 是同義，--no-lines 才不記。"""
    got = []
    monkeypatch.setattr(measure_tool, "measure", lambda *a: got.append(a[-1]) or 0)
    monkeypatch.setattr(measure_tool.sys, "stdout", measure_tool.sys.stdout)  # main 會把 stdout 包成 UTF-8：測完放回
    monkeypatch.setattr(measure_tool.io, "TextIOWrapper", lambda *a, **k: measure_tool.sys.stdout)  # 不要包住 pytest 的擷取（被回收時會關掉它）
    for flags, want in (([], True), (["--lines"], True), (["--no-lines"], False)):
        assert measure_tool.main(["measure", "--out", "x", "--tracks", "sprout", *flags]) == 0
        assert got.pop() is want
