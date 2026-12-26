"""資料庫備份與還原的腳本（線上架構設計 8.5）：線上備份、驗證、保留規則、還原。"""
import datetime as dt
import sqlite3
import sys
import threading
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import backup_db  # noqa: E402
import restore_db  # noqa: E402

from tianxia.characters import CharacterStore  # noqa: E402
from tianxia.content import load_content  # noqa: E402
from tianxia.database import SCHEMA_VERSION, close_all, open_database  # noqa: E402
from tianxia.state import new_game_state  # noqa: E402

NOW = dt.datetime(2026, 10, 6, 5, 0, 0)
FIXTURE = ROOT / "tests" / "fixtures" / "content"


def _live_db(tmp_path: Path, names=("甲", "乙")) -> Path:
    """一份真的遊戲資料庫（照現在的結構建好，存了幾個角色），模擬試玩伺服器的那個檔。"""
    path = tmp_path / "live" / "tianxia.db"
    db = open_database(path)
    content = load_content(FIXTURE)
    store = CharacterStore(db)
    for name in names:
        store.save(new_game_state(content, name))
    return path


def test_backup_makes_a_verified_self_contained_copy(tmp_path):
    src = _live_db(tmp_path)
    out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)
    assert out == tmp_path / "backups" / "tianxia-manual-20261006-050000.db"
    assert not (tmp_path / "backups" / "tianxia-manual-20261006-050000.db-wal").exists()
    conn = sqlite3.connect(out)
    try:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"  # 自足的單一檔，之後放雲端同步資料夾也不會只同步到一半
    finally:
        conn.close()
    report = backup_db.verify(out)
    assert report["version"] == SCHEMA_VERSION and report["characters"] == 2
    assert not list((tmp_path / "backups").glob("*.partial"))


def test_backup_while_someone_keeps_writing(tmp_path):
    """伺服器開著、一直在寫：線上備份照樣拿到一份一致、驗得過的檔（Review Focus 1）。"""
    src = _live_db(tmp_path)
    stop = threading.Event()
    errors = []

    def writer():
        conn = sqlite3.connect(src, timeout=5)
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            i = 0
            while not stop.is_set():
                conn.execute("INSERT INTO chronicle (season, time, location, text) VALUES (1, ?, NULL, ?)", (i, f"第{i}筆"))
                conn.commit()
                i += 1
        except Exception as e:  # 收起來給主執行緒斷：寫入被鎖死跟備份做壞分得出來
            errors.append(e)
        finally:
            conn.close()

    thread = threading.Thread(target=writer)
    thread.start()
    try:
        out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)
    finally:
        stop.set()
        thread.join()
    assert not errors, f"寫入的那一邊被鎖死：{errors!r}"
    assert backup_db.verify(out)["characters"] == 2


class _Guarded(sqlite3.Connection):
    """結構護欄：備份改回分步複製（backup 給了 pages）就當場丟，不必等寫入的保險期限。"""
    calls = 0

    def backup(self, target, *, pages=-1, **kw):
        type(self).calls += 1
        if pages > 0:
            raise AssertionError(f"護欄：備份改回分步複製（pages={pages}），一直有人寫的時候會永遠做不完；要一步複製完")
        return super().backup(target, pages=pages, **kw)


def _guarded_sqlite3():
    """只給 backup_db 用的 sqlite3：別的名字都轉給真的 sqlite3，只有 connect 換成會用 _Guarded 的連線。"""
    shim = types.ModuleType("sqlite3")
    shim.__getattr__ = lambda name: getattr(sqlite3, name)
    shim.connect = lambda *a, **kw: sqlite3.connect(*a, factory=_Guarded, **kw)
    return shim


@pytest.mark.slow
def test_backup_of_a_big_database_finishes_while_writes_never_stop(tmp_path, monkeypatch):
    """資料庫長大（好幾步才複製得完）、寫入又一直不停：一步一步複製的線上備份每次被寫入打斷就從頭來，
    永遠做不完（量過：41MB、每秒三百多筆寫入，十二秒內沒做完）。要一口氣讀完同一個時間點的快照，不被寫入打斷。
    判準不看牆鐘：寫入只等測試叫它停；備份回來之後寫入還活著、而且之後還會再寫，才算沒被寫入擋住。
    改回分步複製時護欄當場紅，不必等。"""
    monkeypatch.setattr(_Guarded, "calls", 0)
    monkeypatch.setattr(backup_db, "sqlite3", _guarded_sqlite3())
    src = _live_db(tmp_path)
    conn = sqlite3.connect(src)
    before = conn.execute("SELECT COUNT(*) FROM chronicle").fetchone()[0]
    conn.executemany(
        "INSERT INTO chronicle (season, time, location, text) VALUES (1, ?, NULL, ?)",
        [(i, "字" * 1000) for i in range(20000)],  # 約 20MB，比一步複製的量大很多
    )
    conn.commit()
    conn.close()
    guard = time.monotonic() + 120  # 只防測試自己卡死（寫入永遠不停），不是判準
    stop = threading.Event()
    committed = threading.Event()
    commits = [0]
    errors = []

    def writer():
        w = sqlite3.connect(src, timeout=5)
        try:
            w.execute("PRAGMA journal_mode = WAL")
            i = 0
            while not stop.is_set() and time.monotonic() < guard:
                w.execute("INSERT INTO chronicle (season, time, location, text) VALUES (1, ?, NULL, ?)", (i, f"第{i}筆"))
                w.commit()
                commits[0] += 1
                committed.set()
                i += 1
        except Exception as e:  # 收起來給主執行緒斷：寫入被鎖死跟備份被擋分得出來
            errors.append(e)
        finally:
            w.close()

    thread = threading.Thread(target=writer)
    thread.start()
    backup_error = None
    out = None
    try:
        committed.wait(10)  # 讓寫入先跑起來
        try:
            out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)
        except AssertionError:
            raise  # 護欄：照原句紅，不吞成「備份被擋」
        except Exception as e:
            backup_error = e
        n = commits[0]
        alive = thread.is_alive()  # 不比備份期間寫了幾筆（快機器上備份幾十毫秒就做完），只看備份回來之後寫入還在不在走
        committed.clear()
        until = time.monotonic() + 10
        while commits[0] <= n and time.monotonic() < until:
            committed.wait(max(0.0, until - time.monotonic()))
            committed.clear()
        kept_writing = commits[0] > n
    finally:
        stop.set()
        thread.join()
    assert not errors, f"寫入的那一邊被鎖死：{errors!r}"
    assert backup_error is None, f"備份被擋：{backup_error!r}"
    assert alive and kept_writing, "備份被擋：備份是等寫入停了才做完的，寫入一直打斷它"
    assert _Guarded.calls >= 1, "護欄沒有攔到備份那一下"
    assert backup_db.verify(out)["characters"] == 2
    copy = sqlite3.connect(out)
    try:
        assert copy.execute("SELECT COUNT(*) FROM chronicle").fetchone()[0] >= before + 20000
    finally:
        copy.close()


def test_backup_into_a_folder_that_cannot_be_written(tmp_path):
    """目的地是一個檔、不是資料夾（備份資料夾設錯）：清楚的錯，不留 .partial（Review Focus 2）。"""
    src = _live_db(tmp_path)
    blocked = tmp_path / "not_a_folder"
    blocked.write_text("x", encoding="utf-8")
    with pytest.raises(backup_db.BackupError, match="備份資料夾"):
        backup_db.backup(src, blocked, tag="manual", now=NOW)
    assert list(tmp_path.glob("**/*.partial")) == []


def _bad_source(tmp_path: Path, kind: str) -> Path:
    """複製得動、但驗不過的來源資料庫：頁壞掉（完整性檢查不過）或結構版本比程式新。"""
    if kind == "newer":
        path = tmp_path / "live" / "tianxia.db"
        path.parent.mkdir()
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE accounts (x)")
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
        conn.close()
        return path
    path = _live_db(tmp_path)
    close_all()  # 沒有 -wal 了，內容都在主檔裡
    data = bytearray(path.read_bytes())
    data[4096:] = b"\xff" * (len(data) - 4096)  # 第一頁（檔頭與資料表清單）留著，後面的頁全壞
    path.write_bytes(bytes(data))
    return path


@pytest.mark.parametrize("kind", ["corrupt", "newer"])
def test_backup_of_a_bad_source_leaves_only_a_bad_file_and_prunes_nothing(tmp_path, kind, capsys):
    """來源壞掉、或版本比程式新：備份驗不過就改名成 .bad（錯誤訊息指的是 .bad，不是已經不存在的 .partial），
    不會有正式檔名的備份，也不會接著刪舊備份（審查次要 7）。"""
    src = _bad_source(tmp_path, kind)
    folder = tmp_path / "backups"
    with pytest.raises(backup_db.BackupError) as failure:
        backup_db.backup(src, folder, tag="daily", now=NOW)
    bad = folder / (backup_db.backup_name("daily", NOW) + ".bad")
    assert [p.name for p in folder.iterdir()] == [bad.name]  # 沒有正式檔名的備份，也沒有 .partial
    assert str(bad) in str(failure.value) and ".partial" not in str(failure.value)
    # 走指令列：每日備份加 --prune，失敗了就不能刪任何舊備份
    stale = _touch_daily(folder, NOW - dt.timedelta(days=400))
    fresh = _touch_daily(folder, NOW - dt.timedelta(days=1))
    assert backup_db.main(["--db", str(src), "--dest", str(folder), "--tag", "daily", "--prune"]) == 1
    assert stale.exists()  # 要是 prune 跑了，400 天前這份就被刪了
    assert sorted(p.name for p in folder.glob("tianxia-daily-*.db")) == sorted([stale.name, fresh.name])  # 沒有新的正式備份
    assert "備份失敗" in capsys.readouterr().err


def test_backup_of_a_file_that_is_not_a_database(tmp_path):
    """來源根本不是資料庫：講是資料庫本身壞了（不是「資料夾寫不進去」），資料夾裡什麼都不留。"""
    junk = tmp_path / "tianxia.db"
    junk.write_bytes(b"this is not sqlite" * 1000)
    with pytest.raises(backup_db.BackupError, match="資料庫本身壞了"):
        backup_db.backup(junk, tmp_path / "backups", tag="daily", now=NOW)
    assert list((tmp_path / "backups").iterdir()) == []


@pytest.mark.smoke
def test_backup_of_a_missing_database(tmp_path):
    with pytest.raises(backup_db.BackupError, match="找不到資料庫"):
        backup_db.backup(tmp_path / "nope.db", tmp_path / "backups", tag="manual", now=NOW)


def test_verify_rejects_a_newer_schema_and_garbage(tmp_path):
    """版本比程式新、或根本不是資料庫：verify 丟錯（Review Focus 4）。"""
    newer = tmp_path / "newer.db"
    conn = sqlite3.connect(newer)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    conn.close()
    with pytest.raises(backup_db.BackupError, match="版本"):
        backup_db.verify(newer)
    junk = tmp_path / "junk.db"
    junk.write_bytes(b"this is not sqlite" * 100)
    with pytest.raises(backup_db.BackupError):
        backup_db.verify(junk)


def test_backup_into_a_folder_with_url_special_characters(tmp_path):
    """資料夾名字帶 # 或 %（資料夾名字不一定乾淨）：照樣備份、驗得過，不能驗到別的檔上。"""
    src = _live_db(tmp_path)
    for name in ("備份#1", "100%41備份", "my backup"):
        out = backup_db.backup(src, tmp_path / name, tag="manual", now=NOW)
        assert out.parent.name == name
        assert backup_db.verify(out)["characters"] == 2
    assert [p.name for p in tmp_path.iterdir() if p.is_file() and p.name != "tianxia.db"] == []  # 沒有因為路徑被切斷而多出別的檔（tianxia.db 是這個測試的預設資料庫，conftest 從模板抄來的）


def test_main_manual_backup_prints_where_and_returns_zero(tmp_path, capsys):
    src = _live_db(tmp_path)
    assert backup_db.main(["--db", str(src), "--dest", str(tmp_path / "backups")]) == 0
    out = capsys.readouterr().out
    assert "tianxia-manual-" in out and "角色 2" in out
    assert backup_db.main(["--db", str(tmp_path / "nope.db"), "--dest", str(tmp_path / "backups")]) == 1


def _touch_daily(folder: Path, when: dt.datetime) -> Path:
    path = folder / backup_db.backup_name("daily", when)
    path.write_bytes(b"")
    return path


def test_prune_keeps_fourteen_days_and_eight_weeks(tmp_path):
    """設計 8.5：最近 14 個日曆日每天留最新的一份，加上最近 8 個 ISO 週每週留最新的一份；其他每日備份刪掉。"""
    folder = tmp_path / "backups"
    folder.mkdir()
    stamps = [NOW - dt.timedelta(days=d, minutes=m) for d in range(80) for m in (0, 30)]  # 80 天、每天兩份，都不晚於 NOW
    paths = {when: _touch_daily(folder, when) for when in stamps}
    removed = backup_db.prune(folder, NOW)
    kept = {when for when, path in paths.items() if path.exists()}
    recent_days = {NOW - dt.timedelta(days=d) for d in range(14)}  # 每天只留較晚的那份（5:00，不是早 30 分鐘的）
    monday = NOW.date() - dt.timedelta(days=NOW.weekday())
    week_keys = {(monday - dt.timedelta(weeks=i)).isocalendar()[:2] for i in range(8)}  # （年, 週）：跨年週數會重複
    newest_of_week = {}
    for when in stamps:
        key = when.isocalendar()[:2]
        if key in week_keys and when > newest_of_week.get(key, dt.datetime.min):
            newest_of_week[key] = when
    assert kept == recent_days | set(newest_of_week.values())
    assert sorted(removed) == sorted(paths[when] for when in stamps if when not in kept)


def test_prune_keeps_files_dated_in_the_future(tmp_path):
    """時鐘被調過、檔名的時間比現在還晚：不當成舊的刪掉。單獨一條，不跟 14 天規則混在一起。"""
    folder = tmp_path / "backups"
    folder.mkdir()
    ahead = [_touch_daily(folder, NOW + dt.timedelta(days=d)) for d in (3, 5)]  # 兩份都在未來：較早那份不是最新、不在 14 天裡
    stale = _touch_daily(folder, NOW - dt.timedelta(days=400))
    assert backup_db.prune(folder, NOW) == [stale]
    assert all(path.exists() for path in ahead)


def test_prune_always_keeps_the_newest_daily_even_when_it_is_old(tmp_path):
    """備份停了好幾個月才又跑 prune：全部都超過 8 週，也要留下最新的一份，不能把每日備份刪光（審查次要 5）。"""
    folder = tmp_path / "backups"
    folder.mkdir()
    newest = _touch_daily(folder, NOW - dt.timedelta(days=100))
    older = [_touch_daily(folder, NOW - dt.timedelta(days=d)) for d in (120, 200, 300)]
    assert sorted(backup_db.prune(folder, NOW)) == sorted(older)
    assert newest.exists()


def test_prune_keeps_going_when_one_file_cannot_be_deleted(tmp_path, monkeypatch):
    """其中一份刪不掉：其他能刪的照刪，最後一次講完哪幾份沒刪掉（審查次要 5）。"""
    folder = tmp_path / "backups"
    folder.mkdir()
    stale = [_touch_daily(folder, NOW - dt.timedelta(days=d)) for d in (400, 401, 402)]
    _touch_daily(folder, NOW)
    real_unlink = Path.unlink

    def locked_middle(self, *args, **kwargs):
        if self == stale[1]:
            raise PermissionError("檔案正在使用中")
        return real_unlink(self, *args, **kwargs)

    with monkeypatch.context() as patched:
        patched.setattr(Path, "unlink", locked_middle)
        with pytest.raises(backup_db.PruneError) as failure:
            backup_db.prune(folder, NOW)
    assert sorted(failure.value.removed) == sorted([stale[0], stale[2]])
    assert [path for path, _ in failure.value.failed] == [stale[1]]
    assert [p.exists() for p in stale] == [False, True, False]


def test_prune_never_touches_manual_or_foreign_files(tmp_path):
    """手動備份、.partial、.bad、別人放的檔：一個都不碰（Review Focus 5）。"""
    folder = tmp_path / "backups"
    folder.mkdir()
    old = NOW - dt.timedelta(days=400)
    keep = [
        folder / backup_db.backup_name("manual", old),
        folder / (backup_db.backup_name("daily", old) + ".partial"),
        folder / (backup_db.backup_name("daily", old) + ".bad"),
        folder / "企劃者的筆記.txt",
        folder / "tianxia-daily-壞掉的名字.db",
    ]
    for p in keep:
        p.write_bytes(b"")
    gone = _touch_daily(folder, old)
    today = _touch_daily(folder, NOW)  # 最新的一份永遠留著，所以要有一份比 gone 新的，gone 才是該刪的
    assert backup_db.prune(folder, NOW) == [gone]
    assert all(p.exists() for p in keep) and today.exists()


def test_main_daily_prunes_only_with_the_flag(tmp_path, capsys):
    src = _live_db(tmp_path)
    folder = tmp_path / "backups"
    folder.mkdir()
    stale = _touch_daily(folder, NOW - dt.timedelta(days=400))
    assert backup_db.main(["--db", str(src), "--dest", str(folder), "--tag", "daily"]) == 0
    assert stale.exists()  # 沒給 --prune 不刪
    for first_run in set(folder.glob("tianxia-daily-*.db")) - {stale}:
        first_run.unlink()  # 兩次執行落在同一天時，保留規則本來就會刪掉前一份：先拿掉，才只數得到那份過期的
    assert backup_db.main(["--db", str(src), "--dest", str(folder), "--tag", "daily", "--prune"]) == 0
    assert not stale.exists()
    assert "刪掉 1 份舊的每日備份" in capsys.readouterr().out
    with pytest.raises(SystemExit) as stop:  # 手動備份不能帶 --prune：parser.error 結束碼 2
        backup_db.main(["--db", str(src), "--dest", str(folder), "--prune"])
    assert stop.value.code == 2


def test_main_prune_that_cannot_delete_says_so_and_fails(tmp_path, capsys, monkeypatch):
    """舊檔被別的程式開著（以後放雲端同步資料夾，正在同步也一樣）刪不掉：新的備份已經做好，但要用白話講出刪舊失敗、結束碼不是 0（工作排程器才看得出來）。"""
    src = _live_db(tmp_path)
    folder = tmp_path / "backups"
    folder.mkdir()
    stale = _touch_daily(folder, NOW - dt.timedelta(days=400))

    def locked(self, *args, **kwargs):
        raise PermissionError("檔案正在使用中")

    with monkeypatch.context() as patched:
        patched.setattr(Path, "unlink", locked)
        assert backup_db.main(["--db", str(src), "--dest", str(folder), "--tag", "daily", "--prune"]) == 1
    captured = capsys.readouterr()
    assert "tianxia-daily-" in captured.out  # 備份本身是做好了的
    assert "刪舊備份失敗" in captured.err
    assert str(stale) in captured.err  # 哪一份沒刪掉，講出來
    assert stale.exists()


def test_restore_puts_the_backup_back_and_keeps_the_old_file(tmp_path):
    src = _live_db(tmp_path, names=("甲", "乙"))
    out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)
    close_all()  # 模擬伺服器停掉
    db = open_database(src)  # 備份之後又玩了一段：多存一個角色
    CharacterStore(db).save(new_game_state(load_content(FIXTURE), "丙"))
    close_all()
    aside = restore_db.restore(out, src, now=NOW)
    assert aside is not None and aside.exists() and aside.name.startswith("tianxia.db.pre-restore-")
    assert backup_db.verify(src)["characters"] == 2  # 回到備份那一刻
    assert backup_db.verify(aside)["characters"] == 3  # 還原前的檔留著


def test_restore_moves_a_leftover_wal_with_the_old_file(tmp_path):
    """當機留下的 -wal 屬於舊檔：要跟著舊檔移走，不然 SQLite 會把它套進還原回來的檔（Review Focus 3）。"""
    src = _live_db(tmp_path)
    out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)
    close_all()
    wal = src.with_name(src.name + "-wal")
    wal.write_bytes(b"leftover")
    aside = restore_db.restore(out, src, now=NOW)
    assert not wal.exists()
    assert aside.with_name(aside.name + "-wal").read_bytes() == b"leftover"


def test_restore_moves_orphan_sidecars_when_the_database_file_is_gone(tmp_path):
    """資料庫檔不見了、-wal 等殘留檔還在：照樣搬走，舊的 -wal 不能被套進還原回來的檔（審查必修 1）。
    實際做出一份有 500 筆江湖史的 -wal，備份卻是空的江湖史：套進去的話還原後會多出 500 筆。"""
    src = _live_db(tmp_path)
    out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)
    close_all()
    writer = sqlite3.connect(src)
    writer.execute("PRAGMA journal_mode = WAL")
    writer.execute("PRAGMA wal_autocheckpoint = 0")
    writer.executemany(
        "INSERT INTO chronicle (season, time, location, text) VALUES (1, ?, NULL, ?)",
        [(i, f"第{i}筆") for i in range(500)],
    )
    writer.commit()
    wal = src.with_name(src.name + "-wal")
    stale_wal = wal.read_bytes()  # 還沒做檢查點：這 500 筆只在 -wal 裡
    writer.close()
    src.unlink()  # 資料庫檔不見了，只剩殘留的 -wal（還有隨手留下的 -shm、-journal）
    wal.write_bytes(stale_wal)
    src.with_name(src.name + "-shm").write_bytes(b"leftover shm")
    src.with_name(src.name + "-journal").write_bytes(b"leftover journal")
    aside = restore_db.restore(out, src, now=NOW)
    assert aside is not None and not aside.exists()  # 資料庫檔本來就不在，所以只有殘留檔搬走了
    assert {p.name[len(aside.name):] for p in restore_db.aside_sidecars(aside)} == {"-wal", "-shm", "-journal"}
    assert [s for s in ("-wal", "-shm", "-journal") if src.with_name(src.name + s).exists()] == []
    assert backup_db.verify(src)["chronicle"] == 0  # 備份那一刻的樣子，沒有被舊的 -wal 改掉
    assert aside.with_name(aside.name + "-wal").read_bytes() == stale_wal


def test_restore_main_says_where_the_sidecars_went(tmp_path, capsys):
    """搬走了 -wal／-shm 就把路徑印出來；還原錯了要退回時，它們要跟資料庫檔一起改名回去（審查次要 4）。"""
    src = _live_db(tmp_path)
    out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)
    close_all()
    wal = src.with_name(src.name + "-wal")
    wal.write_bytes(b"leftover")
    assert restore_db.main([str(out), "--db", str(src)]) == 0
    printed = capsys.readouterr().out
    (moved_wal,) = src.parent.glob("tianxia.db.pre-restore-*-wal")
    assert str(moved_wal) in printed  # 搬走的 -wal 的完整路徑
    assert "一起改名回去" in printed


@pytest.mark.skipif(sys.platform != "win32", reason="開著的檔改不了名是 Windows 的行為")
def test_restore_refuses_while_the_database_is_open(tmp_path):
    """伺服器開著（檔案被打開）時不還原（Review Focus 3）。"""
    src = _live_db(tmp_path)
    out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)
    holder = sqlite3.connect(src)
    try:
        holder.execute("SELECT COUNT(*) FROM characters").fetchone()
        with pytest.raises(backup_db.BackupError, match="停掉伺服器"):
            restore_db.restore(out, src, now=NOW)
    finally:
        holder.close()
    assert backup_db.verify(src)["characters"] == 2  # 原檔沒被動到
    assert list(src.parent.glob("tianxia.db.*")) == []  # 也沒留下半途的檔或搬走的舊檔（-wal／-shm 是 tianxia.db- 開頭，不算）


def test_restore_refuses_a_bad_backup(tmp_path):
    src = _live_db(tmp_path)
    close_all()
    junk = tmp_path / "junk.db"
    junk.write_bytes(b"this is not sqlite" * 100)
    with pytest.raises(backup_db.BackupError):
        restore_db.restore(junk, src, now=NOW)
    assert backup_db.verify(src)["characters"] == 2


def test_restore_that_cannot_copy_leaves_the_database_alone(tmp_path, monkeypatch):
    """磁碟滿了、複製到一半失敗：現在的資料庫一個字都沒動，也不留下半份檔。"""
    src = _live_db(tmp_path)
    out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)
    close_all()

    def disk_full(*args, **kwargs):
        raise OSError("磁碟已滿")

    monkeypatch.setattr(restore_db.shutil, "copyfile", disk_full)
    with pytest.raises(backup_db.BackupError, match="複製"):
        restore_db.restore(out, src, now=NOW)
    assert backup_db.verify(src)["characters"] == 2
    assert [p.name for p in src.parent.iterdir() if not p.name.startswith("tianxia.db")] == []  # 沒有半份檔
    assert list(src.parent.glob("tianxia.db.*")) == []  # 也沒有搬走的舊檔：根本沒動到它


def test_restore_main(tmp_path, capsys):
    src = _live_db(tmp_path)
    out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)
    close_all()
    assert restore_db.main([str(out), "--db", str(src)]) == 0
    assert "已還原" in capsys.readouterr().out
    assert restore_db.main([str(tmp_path / "nope.db"), "--db", str(src)]) == 1
    assert "找不到備份檔" in capsys.readouterr().err


# ── 旁檔（帳號與客服第 201 批：<db>-identity.sqlite、<db>-support.sqlite，第 206 批加 <db>-terms.sqlite，跟主檔同一個時間戳）────────


def _side(db: Path, side: str, rows=("a",)) -> Path:
    path = db.with_name(f"{db.stem}-{side}.sqlite")
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("CREATE TABLE IF NOT EXISTS t (v TEXT)")
    conn.execute("DELETE FROM t")
    conn.executemany("INSERT INTO t VALUES (?)", [(r,) for r in rows])
    conn.commit()
    conn.close()
    return path


def _rows(path: Path) -> list[str]:
    conn = sqlite3.connect(path)
    try:
        return [r[0] for r in conn.execute("SELECT v FROM t ORDER BY v")]
    finally:
        conn.close()


def test_backup_and_restore_carry_side_files(tmp_path, capsys):
    src = _live_db(tmp_path)
    _side(src, "identity", ("甲",))
    _side(src, "support", ("單一",))
    _side(src, "terms", ("同意一",))  # 條款旁檔（第 206 批起註冊也寫）
    _side(src, "yiwen", ("則一",))  # 異聞的旁檔（第 247 批）
    assert backup_db.main(["--db", str(src), "--dest", str(tmp_path / "backups")]) == 0
    out = capsys.readouterr().out
    main = next((tmp_path / "backups").glob("tianxia-manual-*.db"))
    sides = {s: main.with_name(f"{main.stem}-{s}.sqlite") for s in ("identity", "support", "terms", "yiwen")}
    assert all(p.is_file() for p in sides.values()) and _rows(sides["identity"]) == ["甲"]
    assert _rows(sides["terms"]) == ["同意一"] and _rows(sides["yiwen"]) == ["則一"]
    assert f"已備份旁檔：{sides['identity']}" in out and f"已備份旁檔：{sides['support']}" in out
    assert f"已備份旁檔：{sides['terms']}" in out
    for p in sides.values():
        conn = sqlite3.connect(p)
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
        conn.close()
    close_all()
    _side(src, "identity", ("乙",))  # 備份之後又動了
    _side(src, "support", ("單二",))
    _side(src, "terms", ("同意二",))
    _side(src, "yiwen", ("則二",))
    assert restore_db.main([str(main), "--db", str(src)]) == 0
    said = capsys.readouterr().out
    assert _rows(src.with_name("tianxia-identity.sqlite")) == ["甲"] and _rows(src.with_name("tianxia-support.sqlite")) == ["單一"]
    assert _rows(src.with_name("tianxia-terms.sqlite")) == ["同意一"]
    assert _rows(src.with_name("tianxia-yiwen.sqlite")) == ["則一"]
    olds = sorted(p.name for p in src.parent.glob("tianxia-identity.sqlite.pre-restore-*"))
    assert len(olds) == 1 and _rows(src.parent / olds[0]) == ["乙"]  # 還原前的旁檔留著
    assert "還原了旁檔" in said


def test_backup_and_restore_carry_the_files_dir(tmp_path, capsys):
    """客服自動受理第 215 批：<db stem>-support-files/ 跟主檔同一個時間戳一起備份、還原（現有的改名留著），保留規則刪主檔時連資料夾一起刪。"""
    src = _live_db(tmp_path)
    shots = src.with_name(f"{src.stem}-support-files")
    (shots / "3").mkdir(parents=True)
    png = b"\x89PNG\r\n\x1a\n" + bytes(range(40))
    (shots / "3" / "1.png").write_bytes(png)
    assert backup_db.main(["--db", str(src), "--dest", str(tmp_path / "backups")]) == 0
    out = capsys.readouterr().out
    main = next((tmp_path / "backups").glob("tianxia-manual-*.db"))
    copied = main.with_name(f"{main.stem}-support-files")
    assert (copied / "3" / "1.png").read_bytes() == png and f"已備份資料夾：{copied}" in out
    close_all()
    (shots / "3" / "1.png").unlink()
    (shots / "4").mkdir()
    (shots / "4" / "1.png").write_bytes(b"later")
    assert restore_db.main([str(main), "--db", str(src)]) == 0
    said = capsys.readouterr().out
    assert (shots / "3" / "1.png").read_bytes() == png and not (shots / "4").exists() and "還原了資料夾" in said
    olds = list(src.parent.glob("tianxia-support-files.pre-restore-*"))
    assert len(olds) == 1 and (olds[0] / "4" / "1.png").read_bytes() == b"later"  # 還原前的留著
    folder = tmp_path / "daily"
    folder.mkdir()
    stale = _touch_daily(folder, NOW - dt.timedelta(days=400))
    _touch_daily(folder, NOW)
    stale_dir = stale.with_name(f"{stale.stem}-support-files")
    (stale_dir / "1").mkdir(parents=True)
    (stale_dir / "1" / "1.png").write_bytes(png)
    assert backup_db.prune(folder, NOW) == [stale] and not stale_dir.exists()


def test_backup_carries_the_looks_images_and_restore_only_adds_missing_ones(tmp_path, capsys):
    """上線前檢查 2026-12-26：自建形象與招式的圖（資料庫同一層的 looks/，玩家花元寶訂的）以前沒有任何備份帶它。
    備份做成 <主備份檔名>-looks/；還原只補回少掉的檔、現有的不動，備份旁邊沒有（舊備份）也不搬走現有的。"""
    from tianxia.features.looks import actions as looks_actions

    src = _live_db(tmp_path)
    looks = looks_actions.images_beside(src)
    assert backup_db.live_dir_of(src, "looks") == looks
    (looks / "u3").mkdir(parents=True)
    sheet = b"RIFF" + bytes(range(30))
    (looks / "u3" / "idle.webp").write_bytes(sheet)
    assert backup_db.main(["--db", str(src), "--dest", str(tmp_path / "backups")]) == 0
    main = next((tmp_path / "backups").glob("tianxia-manual-*.db"))
    copied = main.with_name(f"{main.stem}-looks")
    assert (copied / "u3" / "idle.webp").read_bytes() == sheet
    close_all()
    (looks / "u3" / "idle.webp").unlink()
    (looks / "u4").mkdir()
    (looks / "u4" / "idle.webp").write_bytes(b"later")
    assert restore_db.main([str(main), "--db", str(src)]) == 0
    assert "補回了資料夾 looks 少掉的 1 個檔" in capsys.readouterr().out
    assert (looks / "u3" / "idle.webp").read_bytes() == sheet and (looks / "u4" / "idle.webp").read_bytes() == b"later"
    import shutil
    shutil.rmtree(copied)  # 舊的備份：旁邊沒有 looks，還原不動現有的
    close_all()
    assert restore_db.main([str(main), "--db", str(src)]) == 0
    assert (looks / "u4" / "idle.webp").read_bytes() == b"later"


def test_backup_without_side_files_is_unchanged(tmp_path, capsys):
    src = _live_db(tmp_path)
    assert backup_db.main(["--db", str(src), "--dest", str(tmp_path / "backups")]) == 0
    assert "旁檔" not in capsys.readouterr().out
    assert [p.suffix for p in (tmp_path / "backups").iterdir()] == [".db"]
    main = next((tmp_path / "backups").glob("*.db"))
    close_all()
    assert restore_db.main([str(main), "--db", str(src)]) == 0
    assert "旁檔" not in capsys.readouterr().out + capsys.readouterr().err


def test_a_broken_side_file_keeps_the_main_backup(tmp_path, capsys):
    src = _live_db(tmp_path)
    src.with_name("tianxia-identity.sqlite").write_bytes(b"not a database at all" * 100)
    _side(src, "support")
    assert backup_db.main(["--db", str(src), "--dest", str(tmp_path / "backups")]) == 0
    io = capsys.readouterr()
    main = next((tmp_path / "backups").glob("tianxia-manual-*.db"))
    assert backup_db.verify(main)["characters"] == 2  # 主檔照留
    assert not main.with_name(f"{main.stem}-identity.sqlite").exists()
    assert main.with_name(f"{main.stem}-support.sqlite").is_file()
    assert "旁檔" in io.err and "identity" in io.err


def test_prune_removes_side_files_with_their_backup(tmp_path):
    folder = tmp_path / "backups"
    folder.mkdir()
    old = _touch_daily(folder, NOW - dt.timedelta(days=100))
    _touch_daily(folder, NOW - dt.timedelta(days=99))
    new = _touch_daily(folder, NOW)
    for path in (old, new):
        for side in ("identity", "support"):
            path.with_name(f"{path.stem}-{side}.sqlite").write_bytes(b"x")
    removed = backup_db.prune(folder, NOW)
    assert old in removed
    assert not old.with_name(f"{old.stem}-identity.sqlite").exists() and not old.with_name(f"{old.stem}-support.sqlite").exists()
    assert new.with_name(f"{new.stem}-identity.sqlite").exists()


def test_restore_without_matching_side_file_sets_the_current_one_aside(tmp_path, capsys):
    src = _live_db(tmp_path)
    out = backup_db.backup(src, tmp_path / "backups", tag="manual", now=NOW)  # 備份那時還沒有旁檔
    close_all()
    _side(src, "identity", ("後來的",))
    assert restore_db.main([str(out), "--db", str(src)]) == 0
    err = capsys.readouterr().err
    assert not src.with_name("tianxia-identity.sqlite").exists()
    olds = list(src.parent.glob("tianxia-identity.sqlite.pre-restore-*"))
    assert len(olds) == 1 and _rows(olds[0]) == ["後來的"]
    assert "identity" in err and "改名留著" in err


# ── 每日備份（2026-11-25）：其餘的小檔也帶、另開一份讀得回來、狀態寫給每日報表 ────────


def test_daily_backup_carries_the_rest_of_the_small_files(tmp_path, capsys):
    src = _live_db(tmp_path)
    news = ("mail", "mail-archive", "talk", "talk-archive", "archive", "push", "tale")
    for side in news:
        _side(src, side, (side,))
    assert backup_db.main(["--db", str(src), "--dest", str(tmp_path / "backups")]) == 0
    main = next((tmp_path / "backups").glob("tianxia-manual-*.db"))
    for side in news:
        assert _rows(main.with_name(f"{main.stem}-{side}.sqlite")) == [side]
    assert not main.with_name(f"{main.stem}-narration.sqlite").exists()  # 改寫的旁白不帶：丟了背景再寫


def test_drill_and_status(tmp_path, capsys):
    import json

    src = _live_db(tmp_path)
    _side(src, "talk", ("一句",))
    status = tmp_path / "local" / "backup_status.json"
    args = ["--db", str(src), "--dest", str(tmp_path / "backups"), "--tag", "daily", "--prune", "--drill", "--status", str(status)]
    assert backup_db.main(args) == 0
    assert "還原演練：另開一份讀得回來，角色 2 個" in capsys.readouterr().out
    got = json.loads(status.read_text(encoding="utf-8"))
    assert got["ok"] is True and got["characters"] == 2 and got["bytes"] > 0 and "tianxia-daily-" in got["file"]
    assert not list(Path(tmp_path / "backups").glob("*drill*"))  # 演練的複本不留在備份資料夾
    assert backup_db.main(["--db", str(tmp_path / "nope.db"), "--dest", str(tmp_path / "backups"), "--status", str(status)]) == 1
    got = json.loads(status.read_text(encoding="utf-8"))
    assert got["ok"] is False and "找不到資料庫" in got["error"]


def test_drill_fails_when_a_save_does_not_read_back(tmp_path, capsys):
    src = _live_db(tmp_path)
    close_all()
    conn = sqlite3.connect(src)
    conn.execute("UPDATE characters SET data = '{broken' WHERE name = '甲'")
    conn.commit()
    conn.close()
    status = tmp_path / "status.json"
    assert backup_db.main(["--db", str(src), "--dest", str(tmp_path / "backups"), "--drill", "--status", str(status)]) == 1
    assert "還原演練" in capsys.readouterr().err
    assert '"ok": false' in status.read_text(encoding="utf-8")


def test_every_side_file_the_game_writes_is_backed_up():
    """程式裡寫到的旁檔 <db>-<side>.sqlite 都要在 SIDE_FILES（備份、還原、輪替一起帶），不然就明寫在 NOT_BACKED_UP。
    上線前檢查（2026-12-26）找到儲值的 <db>-topup.sqlite 沒有備份：以後新包開了旁檔忘了加，這一條會紅。"""
    import re

    found: set[str] = set()
    for path in list((ROOT / "tianxia").rglob("*.py")) + list(ROOT.glob("*.py")):
        if "tests" in path.parts:
            continue
        found |= set(re.findall(r"-([a-z][a-z-]*)\.sqlite", path.read_text(encoding="utf-8")))
    assert "topup" in found
    assert found - set(backup_db.SIDE_FILES) - set(backup_db.NOT_BACKED_UP) == set()
