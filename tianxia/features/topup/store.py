"""儲值訂單的小檔（sqlite，遊戲資料庫旁邊的 <db>-topup.sqlite，同條款的 <db>-terms.sqlite）。

一張單一列：誰（accounts.id，不認名號：易名帖改名、帳號鍵換成 id:<n> 都不影響）、哪一種面額、幾元、給幾元寶、狀態。
只加不刪（對帳、退款、爭議拿得出來）。元寶本身記在遊戲資料庫的帳本（mall_ledger，原因 topup、編號 topup:<單號>），
這個小檔只記「單」：帳本那一筆有沒有入，以帳本為準（編號不重複，重送的通知不會入兩次）。
不進遊戲資料庫：資料庫不升版，換回舊程式只是看不到這些單（帳本上入過的元寶照樣在）。
不讀時鐘：時間由呼叫端（routes）傳進來。
"""
from __future__ import annotations

import contextlib
import json
import sqlite3
from pathlib import Path

CREATED, WAITING, PAID, FAILED = "created", "waiting", "paid", "failed"  # 開了單／ATM 取了號等轉帳／付好入帳／付款失敗
STATES = (CREATED, WAITING, PAID, FAILED)


class OrderStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.closing(self._conn()) as conn, conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS orders (order_no TEXT PRIMARY KEY, account_id INTEGER NOT NULL, pack TEXT NOT NULL, "
                "amt INTEGER NOT NULL, coins INTEGER NOT NULL, bonus INTEGER NOT NULL, bonus_coin TEXT NOT NULL, "
                "sandbox INTEGER NOT NULL, state TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL, "
                "trade_no TEXT, pay_type TEXT, paid_at REAL, atm TEXT, message TEXT)")
            conn.execute("CREATE INDEX IF NOT EXISTS orders_by_account ON orders (account_id, created_at)")

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _out(row) -> dict | None:
        if row is None:
            return None
        d = dict(row)
        d["atm"] = json.loads(d["atm"]) if d.get("atm") else None
        d["sandbox"] = bool(d["sandbox"])
        return d

    def create(self, order_no: str, account_id: int, pack: dict, bonus_coin: str, sandbox: bool, at: float) -> dict:
        with contextlib.closing(self._conn()) as conn, conn:
            conn.execute(
                "INSERT INTO orders (order_no, account_id, pack, amt, coins, bonus, bonus_coin, sandbox, state, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (order_no, int(account_id), pack["id"], int(pack["amt"]), int(pack["coins"]), int(pack.get("bonus", 0)), bonus_coin,
                 int(bool(sandbox)), CREATED, at, at))
        return self.get(order_no)

    def get(self, order_no: str) -> dict | None:
        with contextlib.closing(self._conn()) as conn:
            return self._out(conn.execute("SELECT * FROM orders WHERE order_no = ?", (order_no,)).fetchone())

    def of_account(self, account_id: int, limit: int = 20) -> list[dict]:
        with contextlib.closing(self._conn()) as conn:
            rows = conn.execute("SELECT * FROM orders WHERE account_id = ? ORDER BY created_at DESC LIMIT ?", (int(account_id), int(limit)))
            return [self._out(r) for r in rows]

    def recent(self, limit: int = 100) -> list[dict]:
        with contextlib.closing(self._conn()) as conn:
            return [self._out(r) for r in conn.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT ?", (int(limit),))]

    def open_count(self, account_id: int, since: float) -> int:
        """還掛著的單：剛開的（since 之後開的）與 ATM 取了號還沒轉的。"""
        with contextlib.closing(self._conn()) as conn:
            return conn.execute(
                "SELECT COUNT(*) FROM orders WHERE account_id = ? AND state IN (?, ?) AND created_at >= ?",
                (int(account_id), CREATED, WAITING, since)).fetchone()[0]

    def mark(self, order_no: str, state: str, at: float, *, trade_no: str | None = None, pay_type: str | None = None,
             atm: dict | None = None, message: str | None = None) -> None:
        """改狀態；付好了（paid）的單不會再被改回別的（晚到的失敗通知、重送的取號都不動它）。"""
        if state not in STATES:
            raise ValueError(f"不認得的狀態：{state}")
        with contextlib.closing(self._conn()) as conn, conn:
            conn.execute(
                "UPDATE orders SET state = ?, updated_at = ?, trade_no = COALESCE(?, trade_no), pay_type = COALESCE(?, pay_type), "
                "paid_at = CASE WHEN ? = 'paid' THEN ? ELSE paid_at END, atm = COALESCE(?, atm), message = COALESCE(?, message) "
                "WHERE order_no = ? AND state != 'paid'",
                (state, at, trade_no, pay_type, state, at, json.dumps(atm, ensure_ascii=False) if atm else None, message, order_no))
