"""模型紀錄（Joy 2026-12-13「除了真人以外的問題先處理」：盤點第 1 項）：正式站每一次叫模型記一列，每日短報讀它。

為什麼要有：伺服器只在鎖內呼叫失敗時印兩種固定句，紀錄每次重開就清掉；哪個功能寫成、逾時、失敗幾次、等了幾秒，線上一直答不出來。
- 寫：server.py 啟動時把 `ollama_client.OBSERVER` 設成 `observer(ModelLog(...))`；佇列擋下來的（排太久、同一人一件）由 server.model_call
  另外記一列（who 寫 "queue"）。引擎不讀時鐘，`at` 由這裡補（這一支是殼那一側，跟 llm_queue.py 同一層）。
- 旁檔 `<db stem>-model.sqlite`（跟資料庫放一起）：只是紀錄，丟了遊戲照跑，不必備份；`KEEP_DAYS` 天以前的列在開檔時清掉。
- 讀：scripts/daily_report.py 用唯讀模式開（mode=ro），`summarize` 數一天的，`lines` 寫成短報與細項的字。
- 種類（kind）：ok 第一趟就寫成；retry_ok 重問那一趟才成；timeout 逾時；down 連不上；bad 回的東西不合格式（重問之後還是）；
  kana 夾了日文假名；error 其他例外；queue_timeout 排太久沒輪到；busy 同一個人已經有一件在等。
- 沒記到的：呼叫端拿到模型的字之後自己檢查不合格、改用替身（例：異聞的段落檢查）——那是各功能自己的事，這裡算「寫成」。
"""
from __future__ import annotations

import sqlite3
import statistics
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any, Callable

KEEP_DAYS = 30
OTHER = "其他"
FAIL_KINDS = ("timeout", "down", "bad", "kana", "error")
QUEUE_KINDS = ("queue_timeout", "busy")
SCHEMA = """CREATE TABLE IF NOT EXISTS calls (
    at REAL NOT NULL, who TEXT NOT NULL, kind TEXT NOT NULL, posts INTEGER NOT NULL DEFAULT 0,
    model_ms INTEGER NOT NULL DEFAULT 0, limit_s REAL NOT NULL DEFAULT 0, inlock INTEGER NOT NULL DEFAULT 0,
    model TEXT NOT NULL DEFAULT ''
)"""
# 功能代號 → 企劃者看得懂的名字（照 _caller 寫的「模組.函式」的模組那一段比對，前面的先；對不到歸「其他」：
# 短報不印英文代號，Joy「看得到的字不准像內部用語」）
NAMES = (
    ("companions.companion_agent", "跟人物說話"), ("companions.letters", "人物來信"), ("event_llm", "隨口應對"),
    ("fight_llm", "大場面判讀"), ("core.battle_base", "決戰"), ("naming", "取名"), ("narration", "旁白改寫"), ("yiwen", "異聞"), ("lunjian", "門派論劍"),
    ("junyi", "軍議"), ("tale", "戰記"), ("battle", "決戰戰記"), ("territory_acts.xingshi", "天下形勢"),
    ("figure_acts.yuedan", "月旦評"), ("sense", "感悟"), ("cultivation", "修練"), ("craft", "自創"), ("feast", "宴席"),
    ("guard", "親衛"), ("tavern", "酒肆"), ("bout", "擂台觀眾"), ("explore", "探索"), ("zhuan", "列傳"), ("looks", "畫坊"),
    ("flavor", "傳聞潤色"), ("speech", "說話"), ("queue", "排隊被擋"),
)


def path_beside(db: Path) -> Path:
    db = Path(db)
    return db.with_name(f"{db.stem}-model.sqlite")


def name_of(who: str) -> str:
    for key, name in NAMES:
        if who == key or who.startswith(key + "."):
            return name
    return OTHER


class ModelLog:
    """旁檔一個；add 可以從好幾條執行緒同時叫（一個鎖排隊，每次開一個連線，寫完就關）。"""

    def __init__(self, path: Path, clock: Callable[[], float] = time.time, keep_days: int = KEEP_DAYS) -> None:
        self.path = Path(path)
        self.clock = clock
        self._lock = threading.Lock()
        with self._open() as conn:
            conn.execute(SCHEMA)
            conn.execute("DELETE FROM calls WHERE at < ?", (clock() - keep_days * 86400,))

    def _open(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=5)
        return conn

    def add(self, record: dict[str, Any]) -> None:
        row = (
            float(record.get("at", self.clock())), str(record.get("who", "?")), str(record.get("kind", "error")),
            int(record.get("posts", 0) or 0), int(record.get("model_ms", 0) or 0), float(record.get("limit_s", 0) or 0),
            int(bool(record.get("inlock"))), str(record.get("model", "")),
        )
        with self._lock:
            conn = self._open()
            try:
                with conn:
                    conn.execute("INSERT INTO calls VALUES (?, ?, ?, ?, ?, ?, ?, ?)", row)
            finally:
                conn.close()


def observer(log: ModelLog) -> Callable[[dict[str, Any]], None]:
    """給 ollama_client.OBSERVER 的函式：補上時間、寫一列；寫不進去就算了（紀錄不能讓遊戲壞）。"""

    def see(record: dict[str, Any]) -> None:
        try:
            log.add(record)
        except Exception:  # noqa: BLE001
            pass

    return see


def summarize(path: Path, lo: float, hi: float) -> dict[str, Any] | None:
    """[lo, hi) 之間的紀錄數一數（唯讀開檔）。旁檔不在、表不在回 None。"""
    path = Path(path)
    if not path.is_file():
        return None
    conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='calls'").fetchone():
            return None
        rows = conn.execute("SELECT who, kind, model_ms FROM calls WHERE at >= ? AND at < ?", (lo, hi)).fetchall()
    finally:
        conn.close()
    kinds: Counter = Counter()
    by_feature: dict[str, Counter] = {}
    seconds: dict[str, list[float]] = {}
    for who, kind, ms in rows:
        kinds[kind] += 1
        name = name_of(who)
        by_feature.setdefault(name, Counter())[kind] += 1
        if kind in ("ok", "retry_ok") and ms:
            seconds.setdefault(name, []).append(ms / 1000)
    every = [s for v in seconds.values() for s in v]
    return {"kinds": kinds, "features": by_feature, "seconds": seconds,
            "median": statistics.median(every) if every else None, "slowest": max(every) if every else None}


def _count(c: Counter) -> int:
    return sum(c.values())


def lines(summary: dict[str, Any] | None) -> tuple[str, list[str]]:
    """回（短報那一行, 細項幾行）。"""
    if summary is None:
        return "模型：還沒有紀錄", []
    k: Counter = summary["kinds"]
    total = _count(k)
    if not total:
        return "模型：昨天沒有叫", []
    wrote = k["ok"] + k["retry_ok"]
    failed = sum(k[x] for x in FAIL_KINDS)
    queued = sum(k[x] for x in QUEUE_KINDS)
    pace = ""
    if summary["median"] is not None:
        pace = f"；一般 {summary['median']:.0f} 秒、最慢 {summary['slowest']:.0f} 秒"
    short = f"模型：叫了 {total} 次，寫成 {wrote}（重問才成 {k['retry_ok']}）、沒寫成 {failed}、排隊被擋 {queued}{pace}"
    detail = []
    for name, c in sorted(summary["features"].items(), key=lambda kv: -_count(kv[1])):
        bad = sum(c[x] for x in FAIL_KINDS)
        parts = [f"{_count(c)} 次", f"寫成 {c['ok'] + c['retry_ok']}"]
        if bad:
            parts.append("沒寫成 " + "、".join(f"{label} {c[x]}" for x, label in (
                ("timeout", "逾時"), ("down", "連不上"), ("bad", "格式壞"), ("kana", "夾日文"), ("error", "其他")) if c[x]))
        if c["queue_timeout"] or c["busy"]:
            parts.append(f"排太久 {c['queue_timeout']}、重複 {c['busy']}")
        secs = summary["seconds"].get(name)
        if secs:
            parts.append(f"一般 {statistics.median(secs):.0f} 秒")
        detail.append(f"  {name}：" + "，".join(parts))
    return short, detail
