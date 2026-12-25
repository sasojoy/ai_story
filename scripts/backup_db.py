"""資料庫備份（線上架構設計 8.5）：伺服器開著也能做的線上備份。

用 SQLite 內建的線上備份（sqlite3.Connection.backup）：拿到的一定是同一個時間點的一致內容。
一定要一步複製完（不給 pages）：資料庫是 WAL 模式，一步讀完是一個讀取快照，不擋寫入的人，也不會被寫入打斷；
分很多步複製的話，步與步之間只要有人寫入，備份就從頭來，資料庫一大、寫入一頻繁就永遠做不完（實測 41MB、每秒三百多筆，十二秒沒完）。
做出來的檔改成 DELETE 日誌模式，是一個自足的 .db，不帶 -wal／-shm，複製或之後放進雲端硬碟的同步資料夾，都不會只同步到一半。
先寫成 .partial、驗過（integrity_check、結構版本、幾張表的列數）才換上正式檔名；驗不過改名成 .bad 留著查。

旁檔（帳號與客服第 201 批）：主檔旁邊的 <主檔名去掉副檔名>-identity.sqlite、-support.sqlite 有就一起備份成 <主備份檔名去掉副檔名>-<side>.sqlite
（同一個時間戳；只驗 integrity_check；壞了留成 .bad、印警告，主檔照留），保留規則刪主檔時一起刪。
資料夾（客服自動受理第 215 批）：主檔旁邊的 <主檔名去掉副檔名>-support-files/（客服單的截圖）有就整夾複製成 <主備份檔名去掉副檔名>-support-files/，
保留規則刪主檔時一起刪。同一層的 looks/（自建形象與招式的圖，2026-12-26）也一樣複製成 <主備份檔名去掉副檔名>-looks/。
刻意不用 tianxia.database.open_database 打開來源：它會照 MIGRATIONS 升級結構，不能替線上那個檔升級。

手動：.venv/Scripts/python.exe scripts/backup_db.py --dest <資料夾>          （資料庫照 TIANXIA_DB，沒設是 saves/tianxia.db）
每天：.venv/Scripts/python.exe scripts/backup_db.py --dest <本機資料夾> --tag daily --prune --drill --status .local/backup_status.json
（--drill 另開一份真的讀一次；--status 給每日報表 scripts/daily_report.py 讀；裝排程看 scripts/daily_ops/README.md）
（現在備份放本機資料夾；之後要上雲，--dest 改成雲端硬碟的同步資料夾就好，腳本不用動）
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tianxia.database import SCHEMA_VERSION, default_path  # noqa: E402

PREFIX = "tianxia"
TAGS = ("daily", "manual")  # 只有 daily 會被保留規則刪掉；manual（換版前、出事前手動做的）永遠留著
STAMP = "%Y%m%d-%H%M%S"
COUNTED = ("accounts", "characters", "seasons", "chronicle")  # 驗證時數這幾張表，印出來讓人一眼看出是不是空的


class BackupError(Exception):
    """要直接告訴企劃者的錯（找不到資料庫、資料夾寫不進去、備份壞了）。"""


def backup_name(tag: str, now: dt.datetime) -> str:
    return f"{PREFIX}-{tag}-{now.strftime(STAMP)}.db"


def backup(src: Path, dest_dir: Path, *, tag: str, now: dt.datetime) -> Path:
    """把 src 線上備份成 dest_dir/tianxia-<tag>-<時間>.db，驗過才換上正式檔名；回傳正式檔的路徑。"""
    if tag not in TAGS:
        raise ValueError(f"tag 只能是 {TAGS}：{tag!r}")
    src = Path(src)
    if not src.is_file():
        raise BackupError(f"找不到資料庫：{src}")
    dest_dir = Path(dest_dir)
    try:
        dest_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise BackupError(f"備份資料夾建不起來：{dest_dir}（{e}）") from e
    final = dest_dir / backup_name(tag, now)
    partial = final.with_name(final.name + ".partial")
    bad = final.with_name(final.name + ".bad")  # 驗不過的備份留成這個名字給人查，永遠不會被保留規則刪掉
    try:
        source = sqlite3.connect(src, timeout=30)
        try:
            target = sqlite3.connect(partial)
            try:
                source.backup(target)  # 一步複製完：遊戲的資料庫是 WAL，讀的人不擋寫的人（見檔案開頭）
                target.execute("PRAGMA journal_mode = DELETE")
            finally:
                target.close()
        finally:
            source.close()
    except (sqlite3.Error, OSError) as e:
        if _is_corruption(e) and partial.is_file() and partial.stat().st_size:
            os.replace(partial, bad)  # 資料庫本身壞了：複製到一半的檔也留著給人查，不是資料夾的問題
            raise BackupError(f"資料庫本身壞了，這次備份沒有做成（複製到一半的檔留成 {bad}）：{src}（{e}）") from e
        partial.unlink(missing_ok=True)
        if _is_corruption(e):
            raise BackupError(f"資料庫本身壞了，這次備份沒有做成：{src}（{e}）") from e
        raise BackupError(f"備份資料夾寫不進去，或資料庫讀不到：{dest_dir}（{e}）") from e
    try:
        verify(partial, name=bad)  # 驗不過時下面就會改名成 bad，訊息直接講 bad 的路徑
    except BackupError:
        os.replace(partial, bad)
        raise
    os.replace(partial, final)
    backup_sides(src, final)
    backup_side_dirs(src, final)
    return final


# identity（帳號與客服第 201 批；設計 4.1、第七節）：主檔旁邊的小檔 <主檔名去掉副檔名>-<side>.sqlite 跟主檔同一個時間戳備份與還原。
# 不存在就跳過；驗只看 integrity_check（沒有結構版本）；壞了改 .bad、印警告，主檔照留
# terms（第 206 批）：條款旁檔 <db>-terms.sqlite 從 Joy 的條款包就有，206 起註冊也寫它
# yiwen（異聞第 247 批）：異聞的旁檔 <db>-yiwen.sqlite（開關開著、這一季有章時，第一次有人撞見、發掘者說了第一步才建〔第 251 批〕；沒人撞見過就沒有這個檔；開關關著不建）
# 每日備份（2026-11-25）：其餘的小檔也帶上，丟了雖然遊戲照玩，但玩家看得到的東西會不見：
# mail、mail-archive（帖友書信）、talk、talk-archive（跟人物的往來紀錄）、archive（上上季的傳聞與決戰回合，log_archive）、
# push（手機通知的訂閱）、tale（寫好的戰記）。narration（改寫的旁白）不帶：丟了背景再寫一次。
# topup（儲值的單，2026-12-26 上線前檢查補的）：誰開了哪張單、付了沒、Xsolla 的交易序號；元寶本身記在主檔的帳本，
# 但丟了這一檔，退款打回來認不出是哪一張單、管理者也補不了入帳。
SIDE_FILES = (
    "identity", "support", "terms", "yiwen", "mail", "mail-archive", "talk", "talk-archive", "archive", "push", "tale", "topup",
)
NOT_BACKED_UP = ("narration", "model")  # 改寫的旁白、模型呼叫紀錄：丟了遊戲照跑（tests/server/test_backup_db.py 認這張）


def side_of(db: Path, side: str) -> Path:
    db = Path(db)
    return db.with_name(f"{db.stem}-{side}.sqlite")


def verify_side(path: Path) -> None:
    try:
        conn = sqlite3.connect(Path(path).absolute().as_uri() + "?mode=ro", uri=True)
    except sqlite3.Error as e:
        raise BackupError(f"打不開旁檔：{path}（{e}）") from e
    try:
        check = conn.execute("PRAGMA integrity_check").fetchone()[0]
    except sqlite3.Error as e:
        raise BackupError(f"旁檔壞了，不是可用的資料庫：{path}（{e}）") from e
    finally:
        conn.close()
    if check != "ok":
        raise BackupError(f"旁檔沒通過完整性檢查：{path}（{check}）")


def backup_sides(src: Path, final: Path) -> list[Path]:
    """主檔備份好之後，旁檔照同一套線上備份成 <主備份檔名去掉副檔名>-<side>.sqlite；回傳做成的。壞了的印警告、留成 .bad，不擋主檔。"""
    done = []
    for side in SIDE_FILES:
        source_path = side_of(src, side)
        if not source_path.is_file():
            continue
        out = side_of(final, side)
        partial = out.with_name(out.name + ".partial")
        bad = out.with_name(out.name + ".bad")
        try:
            source = sqlite3.connect(source_path, timeout=30)
            try:
                target = sqlite3.connect(partial)
                try:
                    source.backup(target)
                    target.execute("PRAGMA journal_mode = DELETE")
                finally:
                    target.close()
            finally:
                source.close()
            verify_side(partial)
        except (sqlite3.Error, OSError, BackupError) as e:
            if partial.is_file() and partial.stat().st_size:
                os.replace(partial, bad)
            else:
                partial.unlink(missing_ok=True)
            print(f"旁檔 {side} 沒有備份成（主檔照留）：{source_path}（{e}）", file=sys.stderr)
            continue
        os.replace(partial, out)
        done.append(out)
    return done


def _is_corruption(error: Exception) -> bool:
    """SQLite 說資料庫檔本身壞了（頁壞掉、根本不是資料庫），不是權限、磁碟滿、被鎖住這類環境的問題。"""
    code = getattr(error, "sqlite_errorcode", None)
    return isinstance(error, sqlite3.DatabaseError) and code is not None and code & 0xFF in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB)


def verify(path: Path, *, name: Path | None = None) -> dict[str, int]:
    """備份檔驗得過：integrity_check 是 ok、結構版本是這版程式認得的、數得出幾張表的列數。回傳版本與列數。
    name：錯誤訊息裡要寫的檔名（驗的是 .partial、但驗不過馬上會改名成 .bad 時，訊息要指 .bad）。"""
    path = Path(path)
    shown = name if name is not None else path
    if not path.is_file():
        raise BackupError(f"找不到備份檔：{shown}")
    try:
        conn = sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)  # as_uri 會跳脫 # 與 %：資料夾名字帶這些字不會驗到別的檔
    except sqlite3.Error as e:
        raise BackupError(f"打不開備份：{shown}（{e}）") from e
    try:
        check = conn.execute("PRAGMA integrity_check").fetchone()[0]
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in COUNTED if t in tables}
    except sqlite3.Error as e:
        raise BackupError(f"備份壞了，不是可用的資料庫：{shown}（{e}）") from e
    finally:
        conn.close()
    if check != "ok":
        raise BackupError(f"備份沒通過完整性檢查：{shown}（{check}）")
    if not 1 <= version <= SCHEMA_VERSION:
        raise BackupError(f"備份的結構版本是 {version}，這版程式只認得 1～{SCHEMA_VERSION}：{shown}")
    return {"version": version, **counts}


KEEP_DAILY = 14  # 最近幾個日曆日每天留最新的一份（設計 8.5【預設】）
KEEP_WEEKLY = 8  # 再加最近幾個 ISO 週每週留最新的一份


# support（客服自動受理第 215 批）：主檔旁邊的資料夾 <主檔名去掉副檔名>-<side>/（客服單的截圖）跟主檔同一個時間戳整夾複製、還原、輪替。
# 不存在就跳過；複製失敗印警告、不擋主檔（先複製成 .partial 夾，做完才換名）
SIDE_DIRS = ("support-files", "looks")
# looks（上線前檢查 2026-12-26）：自建形象與招式動畫的圖（玩家花元寶訂的，looks 包 actions.images_beside）放在資料庫同一層的 looks/，
# 不是 <主檔名>-looks/，以前沒有任何備份帶它。備份照樣做成 <主備份檔名去掉副檔名>-looks/；還原只補回少掉的檔、不搬走現有的（MERGE_DIRS）
LIVE_DIRS = {"looks": lambda db: Path(db).resolve().parent / "looks"}
MERGE_DIRS = ("looks",)


def side_dir_of(db: Path, side: str) -> Path:
    db = Path(db)
    return db.with_name(f"{db.stem}-{side}")


def live_dir_of(db: Path, side: str) -> Path:
    """遊戲此刻在用的那個資料夾（大多是 <主檔名>-<side>/；looks 是同一層的 looks/）。備份檔旁邊的一律是 side_dir_of。"""
    return LIVE_DIRS[side](db) if side in LIVE_DIRS else side_dir_of(db, side)


def backup_side_dirs(src: Path, final: Path) -> list[Path]:
    """主檔與旁檔備份好之後，旁邊的資料夾整夾複製成 <主備份檔名去掉副檔名>-<side>/；回傳做成的。失敗的印警告，主檔照留。"""
    done = []
    for side in SIDE_DIRS:
        source = live_dir_of(src, side)
        if not source.is_dir():
            continue
        out = side_dir_of(final, side)
        partial = out.with_name(out.name + ".partial")
        try:
            shutil.rmtree(partial, ignore_errors=True)
            shutil.copytree(source, partial)
            os.replace(partial, out)
        except OSError as e:
            shutil.rmtree(partial, ignore_errors=True)
            print(f"資料夾 {side} 沒有備份成（主檔照留）：{source}（{e}）", file=sys.stderr)
            continue
        done.append(out)
    return done


def _daily_backups(dest_dir: Path) -> list[tuple[dt.datetime, Path]]:
    """資料夾裡認得出來的每日備份（照檔名的時間）；認不出時間的、.partial、.bad、手動的都不算。"""
    found = []
    for path in Path(dest_dir).glob(f"{PREFIX}-daily-*.db"):
        stamp = path.name.removeprefix(f"{PREFIX}-daily-").removesuffix(".db")
        try:
            found.append((dt.datetime.strptime(stamp, STAMP), path))
        except ValueError:
            continue
    return sorted(found)


class PruneError(Exception):
    """刪舊的每日備份時有幾份刪不掉（被別的程式開著、雲端硬碟正在同步）：其他能刪的都已經刪了。"""

    def __init__(self, removed: list[Path], failed: list[tuple[Path, OSError]]):
        self.removed = removed
        self.failed = failed  # （刪不掉的檔, 原因）
        super().__init__(f"{len(failed)} 份刪不掉：{'、'.join(str(path) for path, _ in failed)}")


def prune(dest_dir: Path, now: dt.datetime, *, keep_daily: int = KEEP_DAILY, keep_weekly: int = KEEP_WEEKLY) -> list[Path]:
    """照保留規則刪掉舊的每日備份，回傳刪掉的檔。留下：最近 keep_daily 個日曆日每天最新的一份，
    加上最近 keep_weekly 個 ISO 週每週最新的一份；時間在 now 之後的（時鐘被調過）一律留著；
    再加最新的一份每日備份，就算它已經超過 8 週（備份停了很久又跑，不能把每日備份刪光）。
    有檔刪不掉時其他的照刪，最後丟 PruneError 一次講完。"""
    backups = _daily_backups(dest_dir)
    days = {(now - dt.timedelta(days=i)).date() for i in range(keep_daily)}
    monday = now.date() - dt.timedelta(days=now.weekday())
    weeks = {(monday - dt.timedelta(weeks=i)).isocalendar()[:2] for i in range(keep_weekly)}  # （年, 週）：跨年週數會重複
    newest_of_day: dict[dt.date, Path] = {}
    newest_of_week: dict[tuple[int, int], Path] = {}
    for when, path in backups:  # 已照時間排序：後面的蓋掉前面的，留下的就是最新的
        newest_of_day[when.date()] = path
        newest_of_week[when.isocalendar()[:2]] = path
    keep = {p for d, p in newest_of_day.items() if d in days} | {p for w, p in newest_of_week.items() if w in weeks}
    keep |= {p for when, p in backups if when > now}
    keep |= {p for _, p in backups[-1:]}  # 最新的一份永遠留著
    removed: list[Path] = []
    failed: list[tuple[Path, OSError]] = []
    for _, path in backups:
        if path in keep:
            continue
        try:
            path.unlink()
        except OSError as e:
            failed.append((path, e))
        else:
            removed.append(path)
            for side in SIDE_FILES:  # identity：同名的旁檔跟著刪
                try:
                    side_of(path, side).unlink(missing_ok=True)
                except OSError as e:
                    failed.append((side_of(path, side), e))
            for side in SIDE_DIRS:  # support（第 215 批）：同名的資料夾跟著刪
                folder = side_dir_of(path, side)
                if folder.is_dir():
                    try:
                        shutil.rmtree(folder)
                    except OSError as e:
                        failed.append((folder, e))
    if failed:
        raise PruneError(removed, failed)
    return removed


def drill(final: Path) -> int:
    """還原演練（每日備份 2026-11-25）：把這份備份與旁檔複製到暫存資料夾，用這版程式的 Database 真的打開一次（照 MIGRATIONS 升級的是複本），
    每個角色的存檔都要讀得成 JSON；回讀得回來的角色數。暫存的複本做完就刪，正式的備份不動。讀不回來丟 BackupError。"""
    from tianxia.database import Database  # 只在演練時才要：一般備份不載入遊戲的資料庫層

    final = Path(final)
    with tempfile.TemporaryDirectory(prefix="tianxia-drill-") as tmp:
        copy = Path(tmp) / final.name
        shutil.copyfile(final, copy)
        for side in SIDE_FILES:
            if side_of(final, side).is_file():
                shutil.copyfile(side_of(final, side), side_of(copy, side))
                verify_side(side_of(copy, side))
        db = Database(copy)
        try:
            with db.snapshot() as conn:
                rows = conn.execute("SELECT key, data FROM characters").fetchall()
            for row in rows:
                try:
                    json.loads(row["data"])
                except (TypeError, ValueError) as e:
                    raise BackupError(f"還原演練：有一個角色的存檔讀不回來（{e}）：{final}") from e
        except sqlite3.Error as e:
            raise BackupError(f"還原演練：這版程式打不開這份備份（{e}）：{final}") from e
        finally:
            db.close()
    return len(rows)


def write_status(path: Path, *, ok: bool, now: dt.datetime, file: Path | None = None, error: str = "",
                 characters: int | None = None) -> None:
    """每日報表讀的那一筆（scripts/daily_report.py）：這次備份成功沒有、哪一份、多大。寫不進去只印警告，不改備份的結果。"""
    sizes = 0
    if file is not None and file.is_file():
        sizes = file.stat().st_size + sum(side_of(file, s).stat().st_size for s in SIDE_FILES if side_of(file, s).is_file())
    data = {"time": now.isoformat(timespec="seconds"), "ok": ok, "file": str(file) if file else "", "bytes": sizes,
            "characters": characters, "error": error}
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as e:
        print(f"備份的狀態寫不進去（備份本身照樣算數）：{path}（{e}）", file=sys.stderr)


def describe(report: dict[str, int]) -> str:
    names = {"accounts": "帳號", "characters": "角色", "seasons": "季", "chronicle": "江湖史"}
    parts = [f"結構第 {report['version']} 版"] + [f"{names[t]} {report[t]}" for t in COUNTED if t in report]
    return "、".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="備份遊戲資料庫（伺服器開著也可以）")
    parser.add_argument("--db", default=None, help="要備份的資料庫（預設：環境變數 TIANXIA_DB，沒設是 saves/tianxia.db）")
    parser.add_argument("--dest", required=True, help="備份放哪個資料夾（本機的資料夾；之後要上雲就填雲端硬碟的同步資料夾）")
    parser.add_argument("--tag", choices=TAGS, default="manual", help="manual（預設，永遠留著）或 daily（照保留規則刪舊）")
    parser.add_argument("--prune", action="store_true", help="做完之後照保留規則刪掉舊的每日備份（只能搭 --tag daily）")
    parser.add_argument("--drill", action="store_true", help="做完之後把備份複製到暫存資料夾真的打開一次，確定讀得回來（每日備份用）")
    parser.add_argument("--status", default=None, help="把這次成功沒有寫成一個小 JSON（每日報表 scripts/daily_report.py 讀；例 .local/backup_status.json）")
    args = parser.parse_args(argv)
    if args.prune and args.tag != "daily":
        parser.error("--prune 只能搭 --tag daily：手動備份永遠留著")
    src = Path(args.db) if args.db else default_path()
    now = dt.datetime.now()
    try:
        out = backup(src, Path(args.dest), tag=args.tag, now=now)
    except BackupError as e:
        print(f"備份失敗：{e}", file=sys.stderr)
        if args.status:
            write_status(Path(args.status), ok=False, now=now, error=str(e))
        return 1
    print(f"已備份：{out}（{describe(verify(out))}）")
    characters = None
    if args.drill:
        try:
            characters = drill(out)
        except BackupError as e:
            print(f"備份失敗：{e}", file=sys.stderr)
            if args.status:
                write_status(Path(args.status), ok=False, now=now, file=out, error=str(e))
            return 1
        print(f"還原演練：另開一份讀得回來，角色 {characters} 個")
    if args.status:
        write_status(Path(args.status), ok=True, now=now, file=out, characters=characters)
    for side in SIDE_FILES:  # identity：做成了的旁檔一個一行
        if side_of(out, side).is_file():
            print(f"已備份旁檔：{side_of(out, side)}")
    for side in SIDE_DIRS:  # support（第 215 批）：做成了的資料夾一個一行
        if side_dir_of(out, side).is_dir():
            print(f"已備份資料夾：{side_dir_of(out, side)}")
    if args.prune:
        try:
            removed = prune(Path(args.dest), dt.datetime.now())
        except PruneError as e:  # 舊檔被別的程式開著（以後放雲端同步資料夾時，正在同步也一樣）刪不掉：新的備份已經做好，明天再刪，但要讓排程看得出這次不完全成功
            print(f"刪舊備份失敗（今天這份備份已經做好，另外刪掉了 {len(e.removed)} 份；下面幾份刪不掉，明天會再試）：", file=sys.stderr)
            for path, reason in e.failed:
                print(f"  {path}（{reason}）", file=sys.stderr)
            return 1
        except OSError as e:  # 連資料夾都列不出來之類
            print(f"刪舊備份失敗（今天這份備份已經做好）：{e}", file=sys.stderr)
            return 1
        print(f"刪掉 {len(removed)} 份舊的每日備份")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
