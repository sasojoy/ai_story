"""same_behavior 的 selftest 把「改一句當掉」跟「看出來了」分開記、facade／drape 照宣告檢查的純函式（工具批第 309 批）。
不開子行程、不抄樹：harness.subprocess.run 換成照引數寫輸出檔的假的，_mutant 換成只回路徑。"""
from __future__ import annotations

import threading
import traceback
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def sb(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from sb import harness  # 只走 sb.harness 這條路徑，不要 scripts.sb（同 same_behavior.py 開頭）

    if not harness.TRACK_NAMES:
        harness.load_tracks()
    return harness


def _sb_dir(harness) -> Path:
    return Path(harness.__file__).resolve().parent


def _tb(src: str, filename: str | Path, run=None) -> str:
    """真的跑出例外、取這一版 Python 印的 traceback（不手打格式）。"""
    try:
        code = compile(src, str(filename), "exec")
        exec(code, {"run": run} if run else {})
    except BaseException:  # noqa: BLE001 - 要的就是字
        return traceback.format_exc()
    raise AssertionError("沒丟例外")


def _own_tb(harness, kind: str = "RuntimeError('情境的前提不成立（第 3 步）：買不成')") -> str:
    return _tb(f"def check():\n    raise {kind}\ncheck()\n", _sb_dir(harness) / "tracks" / "fake_probe.py")


# ── 假的子行程 ──────────────────────────────────────────────────────────────────


class FakeRun:
    """照 same_behavior.py 的引數寫輸出檔：run 根 設定 輸出檔 …；--snapshot-out 另寫前半、--part first／second 寫前半／後半。
    behaviors[軌]：mutant 那一趟怎麼結束——caught（輸出不一樣）、same（一樣）、crash:<traceback>（往 stdout 寫字、結束碼 1）；
    fail[(軌, 哪一種)]：a、second、head 這些普通的一趟結束碼非 0。"""

    def __init__(self, behaviors: dict[str, str], fail: set | None = None):
        self.behaviors, self.fail, self.calls = behaviors, fail or set(), []

    def __call__(self, cmd, env=None, stdout=None, stderr=None):
        args = [str(x) for x in cmd[2:]]
        self.calls.append(args)
        root, out = Path(args[1]), Path(args[3])
        track = args[args.index("--track") + 1]
        part = args[args.index("--part") + 1] if "--part" in args else "all"
        mutant = root.name.startswith("mutant_")
        role = "mut" if mutant else ("head" if root.name == "head" else Path(args[3]).stem.split("_")[1])
        if (track, role) in self.fail or (track, part) in self.fail:
            stdout.write("Traceback (most recent call last):\n  File \"x.py\", line 1, in <module>\nRuntimeError: 假的\n")
            return SimpleNamespace(returncode=2)
        first, second = f"{track} 前半\n", f"{track} 後半\n"
        if mutant:
            how = self.behaviors.get(track, "caught")
            if how.startswith("crash:"):
                stdout.write("啟動中\n" + how[len("crash:"):])
                return SimpleNamespace(returncode=1)
            if how == "caught":
                second = f"{track} 後半改了\n"
        if part == "first":
            out.write_text(first, encoding="utf-8")
        elif part == "second":
            out.write_text(second, encoding="utf-8")
        else:
            out.write_text(first + second, encoding="utf-8")
            if "--snapshot-out" in args:
                Path(args[args.index("--snapshot-out") + 1]).write_text(first, encoding="utf-8")
        return SimpleNamespace(returncode=0)


@pytest.fixture
def fake(sb, monkeypatch, tmp_path):
    def setup(behaviors: dict[str, str], profiles: dict[str, str] | None = None, fail: set | None = None) -> FakeRun:
        run = FakeRun(behaviors, fail)
        monkeypatch.setattr(sb.subprocess, "run", run)
        monkeypatch.setattr(sb, "_mutant", lambda base, tmp, track: tmp / f"mutant_{track}")
        monkeypatch.setattr(sb, "MUTANT_PROFILE", profiles or {t: "test" for t in behaviors})
        monkeypatch.setattr(sb, "FULL_SAME_AS", {})
        monkeypatch.setattr(sb, "BOT_SEATS", {})
        return run

    (tmp_path / "base").mkdir()
    return setup


def _row(out: str, track: str) -> str:
    return next(ln for ln in out.splitlines() if ln.startswith(f"{track:6} "))


def _summary(out: str) -> str:
    return next(ln for ln in out.splitlines() if ln.startswith("改一個字："))


# ① 看出來＋軌自己擋下：過、兩列都印、總結數字對
def test_caught_and_own_crash_both_print_and_pass(sb, fake, tmp_path, capsys):
    fake({"t1": "caught", "t2": "crash:" + _own_tb(sb)})
    assert sb.selftest(tmp_path / "base", tmp_path / "w", ["test"], 1, tracks=["t1", "t2"]) is True
    out = capsys.readouterr().out
    assert "改一個字 抓得到" in _row(out, "t1")
    assert "改一個字 當掉・軌自己擋下・讀回來對（結束碼 1：RuntimeError: 情境的前提不成立" in _row(out, "t2")
    assert _summary(out) == "改一個字：看出來 1 軌｜軌自己擋下 1 軌（t2）｜別處當掉 0 軌｜看不出來 0 軌"
    assert (tmp_path / "w" / "self_mut_t2_test.log").exists()  # 當掉的 log 留著


# ② 別處當掉：不過、另一軌照印、列尾有小類
@pytest.mark.parametrize("src, kind", [
    ("import tianxia_no_such_module_309\n", "ModuleNotFoundError"),
    ("def web_files() -> list[str]\n    return []\n", "SyntaxError"),
])
def test_elsewhere_crash_fails_but_other_rows_print(sb, fake, tmp_path, capsys, src, kind):
    log = _tb(src, tmp_path / "w" / "mutant_t2" / "tianxia" / "core" / "features.py")
    fake({"t1": "caught", "t2": "crash:" + log})
    assert sb.selftest(tmp_path / "base", tmp_path / "w", ["test"], 1, tracks=["t1", "t2"]) is False
    out = capsys.readouterr().out
    assert "改一個字 抓得到" in _row(out, "t1")
    row = _row(out, "t2")
    assert "改一個字 當掉・別處・語法或 import（結束碼 1：" in row and kind in row
    assert "別處當掉 1 軌（t2）" in _summary(out)
    lines = out.splitlines()
    assert lines[lines.index(row) + 1].startswith("  ")  # log 尾巴縮兩格


# ③ 不是改一句的那一趟非 0：照舊丟
@pytest.mark.parametrize("which", ["a", "second"])
def test_ordinary_run_failure_still_raises(sb, fake, tmp_path, which):
    fake({"t1": "caught"}, fail={("t1", which)})
    with pytest.raises(RuntimeError, match="結束碼"):
        sb.selftest(tmp_path / "base", tmp_path / "w", ["test"], 1, tracks=["t1"])


# ④ 舊的 self_mut_*.txt 不准讀到；別軌別設定的那一份不動
def test_stale_mutant_output_is_never_read(sb, fake, tmp_path, capsys):
    w = tmp_path / "w"
    w.mkdir()
    (w / "self_mut_t2_test.txt").write_text("t2 前半\nt2 後半\n", encoding="utf-8")  # 跟 a 一樣的舊檔
    (w / "self_mut_zz_week7.txt").write_text("別次留下的\n", encoding="utf-8")
    fake({"t2": "crash:" + _own_tb(sb)})
    sb.selftest(tmp_path / "base", w, ["test"], 1, tracks=["t2"])
    row = _row(capsys.readouterr().out, "t2")
    assert "抓不到" not in row and "當掉・軌自己擋下" in row
    assert not (w / "self_mut_t2_test.txt").exists()
    assert (w / "self_mut_zz_week7.txt").read_text(encoding="utf-8") == "別次留下的\n"


def test_unchanged_mutant_is_not_caught(sb, fake, tmp_path, capsys):
    fake({"t1": "same"})
    assert sb.selftest(tmp_path / "base", tmp_path / "w", ["test"], 1, tracks=["t1"]) is False
    out = capsys.readouterr().out
    assert _row(out, "t1").endswith("改一個字 抓不到")
    assert _summary(out) == "改一個字：看出來 0 軌｜軌自己擋下 0 軌｜別處當掉 0 軌｜看不出來 1 軌（t1）"


# ⑤ 分類的純函式
def test_kind_of_crash(sb, tmp_path):
    sbd, root = _sb_dir(sb), tmp_path / "mutant_x"
    game = root / "tianxia" / "features" / "yiwen" / "actions.py"
    k = sb.kind_of_crash
    assert k(_own_tb(sb), sbd, root)[:2] == ("軌自己擋下", "讀回來對")
    assert k(_own_tb(sb, "KeyError('opening')"), sbd, root)[:2] == ("軌自己擋下", "讀不下去")
    assert k(_own_tb(sb, "StopIteration"), sbd, root)[:2] == ("軌自己擋下", "讀不下去")
    assert k(_own_tb(sb, "ImportError('x')"), sbd, root)[:2] == ("別處", "語法或 import")
    # 遊戲叫到 sb/ 裡的假東西：最後一個框在 sb/，中間有遊戲的框
    for exc in ("ConnectionError('不連模型')", "RuntimeError('假的')"):
        fake_obj = compile(f"def call():\n    raise {exc}\n", str(sbd / "relay_fake.py"), "exec")
        space: dict = {}
        exec(fake_obj, space)
        log = _tb("def play():\n    run()\nplay()\n", game, run=space["call"])
        assert k(log, sbd, root)[:2] == ("別處", "遊戲程式")
    assert k(_tb("x = {}['k']\n", game), sbd, root)[:2] == ("別處", "遊戲程式")
    assert k(_tb("def f(:\n", game), sbd, root)[:2] == ("別處", "語法或 import")
    assert k("啟動中\n被關掉了\n", sbd, root) == ("別處", "沒有 Traceback", "")
    assert k(_tb("x = {}['k']\n", tmp_path / "elsewhere" / "lib.py"), sbd, root)[:2] == ("別處", "其他")
    # 連鎖例外取最後一段
    chained = _tb("try:\n    {}['k']\nexcept KeyError:\n    raise ValueError('換了')\n", game)
    assert "During handling" in chained
    assert k(chained, sbd, root)[1:] == ("遊戲程式", "ValueError: 換了")
    seg = _tb("try:\n    raise KeyError('a')\nexcept KeyError as e:\n    raise RuntimeError('讀回來對不上') from e\n", sbd / "tracks" / "x.py")
    assert "direct cause" in seg
    assert k(seg, sbd, root) == ("軌自己擋下", "讀回來對", "RuntimeError: 讀回來對不上")
    # 背景執行緒的那一段不算：照主行程那一段判
    caught: list[str] = []
    old = threading.excepthook
    threading.excepthook = lambda a: caught.append(f"Exception in thread {a.thread.name}:\n" + "".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))
    try:
        th = threading.Thread(target=lambda: exec(compile("raise RuntimeError('背景')\n", str(sbd / "tracks" / "bg.py"), "exec")), name="bg-309")
        th.start()
        th.join()
    finally:
        threading.excepthook = old
    assert caught[0].startswith("Exception in thread bg-309:")
    main = _tb("x = {}['k']\n", game)
    assert k(main + "\n" + caught[0], sbd, root)[:2] == ("別處", "遊戲程式")
    assert k(caught[0] + main, sbd, root)[:2] == ("別處", "遊戲程式")
    assert k(caught[0], sbd, root)[:2] == ("別處", "沒有 Traceback")


# ⑥ compare 沒動：head 的子行程非 0 照舊丟
def test_compare_still_raises_on_child_failure(sb, fake, tmp_path):
    (tmp_path / "head").mkdir()
    fake({"t1": "caught"}, fail={("t1", "head")})
    with pytest.raises(RuntimeError, match="結束碼"):
        sb.compare(tmp_path / "base", tmp_path / "head", tmp_path / "w", ["test"], 1, False, tracks=["t1"])


# ⑦ --cache：當掉的軌第 3、4 步不跑、算沒過；設定不在 profiles 的軌整段略過
def test_cache_skips_crashed_track(sb, fake, tmp_path, monkeypatch, capsys):
    fake({"t1": "caught", "t2": "crash:" + _own_tb(sb)}, profiles={"t1": "week7", "t2": "test"})
    calls: list[str] = []

    def fake_compare(base, head, tmp, profiles, workers, bots, label="compare", tracks=None, *a, **k):
        calls.append(f"{label} {tracks}")
        return True

    monkeypatch.setattr(sb, "compare", fake_compare)
    assert sb.selftest(tmp_path / "base", tmp_path / "w", ["test"], 1, tracks=["t1", "t2"], cache_dir=tmp_path / "c") is False
    out = capsys.readouterr().out
    assert calls == ["selfcache1 ['t2']", "selfcache2 ['t2']"]
    assert any(ln.startswith("快取 t2 test ") and ln.endswith("｜改 head、改 base 沒跑（改一個字那一趟當掉）") for ln in out.splitlines())
    assert not any(ln.startswith("快取 t1 ") for ln in out.splitlines())
    assert "t1" not in _summary(out) and "軌自己擋下 1 軌（t2）" in _summary(out)


# ── facade／drape 的純函式 ─────────────────────────────────────────────────────


def test_facade_pure_checks(sb):
    from sb.tracks import facade

    declared = ["a.js", "b.js", "c.js"]
    assert facade.order_problems(declared, list(declared)) == []
    assert facade.missing_once(declared, list(declared)) == []
    assert facade.order_problems(declared, ["a.js", "c.js"]) == ["宣告了、/ 上沒有：b.js"]
    assert facade.order_problems(declared, ["a.js", "b.js", "b.js", "c.js"]) == ["/ 上重複：b.js"]
    assert facade.order_problems(declared, ["b.js", "a.js", "c.js"])[0].startswith("先後不同")
    assert facade.order_problems(declared, ["a.js", "b.js", "c.js", "z.js"]) == ["/ 上有、沒有宣告：z.js"]
    assert facade.missing_once(["x.css", "y.css"], ["x.css", "x.css"]) == ["x.css 在 / 上 2 次", "y.css 在 / 上 0 次"]
    assert facade.missing_once(["new.css"], ["old.css"]) == ["new.css 在 / 上 0 次"]  # --new 的檔不在
    assert facade.unloaded(["sw.js", "a.js", "app.js"], ["a.js", "app.js"]) == ["sw.js"]
    assert facade.undeclared(["style.css", "a.css", "shop.css"], ["a.css"]) == ["style.css", "shop.css"]
