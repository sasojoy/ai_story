"""角色存檔（線上架構設計第三節）：一個角色一列，存 GameState——不含賽季（賽季在全服狀態裡，見 sqlite_world；
Game 每次建構、每次 sync 都會把 state.world 指向共用賽季）。

名號同服不重複、比對不分大小寫（第六節）：主鍵是名號的 casefold，另存原本的寫法。
是不是假人（is_bot）只給假人程式挑人用，任何畫面都不能顯示（伺服器假人設計第五節）。
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from .database import Database, open_database
from .state import GameState, PlayerState


@dataclass
class BriefPlayer:
    """CharacterStore.present_brief 讀出來的那幾格：名字照 PlayerState，讀名單的函式（social.visible、social.side、
    prologue.active、allied.side_text）照舊拿得到。不在路上（SQL 已經篩掉），所以 journey 一律 None。"""
    name: str
    location: str
    faction: str | None
    ally: str | None
    sect: str | None
    tutorial_step: int
    journey: None = None


@dataclass
class Brief:
    """present_brief 的一列：只有 player 與 world（呼叫端接上自己那一份的季，同 present）。"""
    player: BriefPlayer
    world: object = None


def name_key(name: str) -> str:
    """名號比對用的鍵：前後空白去掉、不分大小寫。"""
    return (name or "").strip().casefold()


def open_characters(path: Path | None = None) -> CharacterStore:
    """開 path 那個資料庫檔的角色存檔；沒給就開預設的資料庫（環境變數 TIANXIA_DB 或 saves/tianxia.db）。"""
    return CharacterStore(open_database(path))


class CharacterStore:
    def __init__(self, db: Database):
        self.db = db

    def save(self, state: GameState) -> None:
        p = state.player
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO characters (key, name, is_bot, faction, data) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT (key) DO UPDATE SET name = excluded.name, is_bot = excluded.is_bot, "
                "faction = excluded.faction, data = excluded.data",
                (name_key(p.name), p.name, p.bot is not None, p.faction, state.model_dump_json()),
            )

    def load(self, name: str) -> GameState | None:
        """沒有這個角色回傳 None；讀不懂（舊格式）丟 pydantic 的 ValidationError，呼叫端決定要不要備份重開。"""
        with self.db.snapshot() as conn:
            row = conn.execute("SELECT data FROM characters WHERE key = ?", (name_key(name),)).fetchone()
        return None if row is None else GameState.model_validate_json(row["data"])

    def exists(self, name: str) -> bool:
        with self.db.snapshot() as conn:
            return conn.execute("SELECT 1 FROM characters WHERE key = ?", (name_key(name),)).fetchone() is not None

    def names(self) -> set[str]:
        """所有角色的名號（照原本的寫法），讀不懂的存檔也算在內。"""
        with self.db.snapshot() as conn:
            return {row["name"] for row in conn.execute("SELECT name FROM characters")}

    def present(self, location: str, since: float, exclude: str = "") -> list[GameState]:
        """此刻人在 location、上次同步不早於 since 的角色（玩家之間的互動第一層：「此地還有誰」），照名號排序；exclude 是名號，
        不列自己。真人與假人一起查、不分（伺服器假人設計第五節）。在 SQL 裡先挑地點與時間，免得每次畫面都把整張表讀進來；
        讀不懂的存檔跳過。路上、序章裡的人由呼叫端再篩（social.visible）。"""
        sql = (
            "SELECT data FROM characters WHERE json_valid(data) AND json_extract(data, '$.player.location') = ? "
            "AND json_extract(data, '$.last_real') >= ? AND key != ? ORDER BY name"
        )
        with self.db.snapshot() as conn:
            rows = conn.execute(sql, (location, since, name_key(exclude))).fetchall()
        states: list[GameState] = []
        for row in rows:
            try:
                states.append(GameState.model_validate_json(row["data"]))
            except ValidationError:
                continue
        return states

    def present_brief(self, location: str, since: float, exclude: str = "") -> list[Brief]:
        """同 present，但只讀名單要的那幾格（名號、陣營、依附、門派、引導走到哪），不整份解析存檔：「此地還有誰」每一次畫面都要，
        開服當天所有人擠在起點，整份解析一個人約 0.1～0.3 毫秒、幾百人就是每次畫面幾十到上百毫秒，都在行動鎖裡（上線前效能檢查 2026-12-26）。
        在路上的人在 SQL 裡就篩掉（social.visible 的前一半）；序章由呼叫端照舊用 visible 判斷（只看地點與 tutorial_step）。
        回的是 Brief（不是 GameState：建一份 PlayerState 跟解析整份一樣慢），只給唯讀的名單用（presence.here_brief）。
        跟 present 唯一不同：讀不懂的存檔 present 跳過、這裡照列（只讀那幾格，讀得出名號就列）。"""
        sql = (
            "SELECT name, faction, json_extract(data, '$.player.ally') AS ally, json_extract(data, '$.player.sect') AS sect, "
            "json_extract(data, '$.player.tutorial_step') AS step FROM characters "
            "WHERE json_valid(data) AND json_extract(data, '$.player.location') = ? AND json_extract(data, '$.last_real') >= ? AND key != ? "
            "AND json_extract(data, '$.player.journey') IS NULL ORDER BY name"
        )
        with self.db.snapshot() as conn:
            rows = conn.execute(sql, (location, since, name_key(exclude))).fetchall()
        return [
            Brief(BriefPlayer(row["name"], location, row["faction"], row["ally"], row["sect"], int(row["step"] or 0)))
            for row in rows
        ]

    def tagging(self, leader: str) -> list[GameState]:
        """答應跟著 leader（名號原樣）結伴同行的人（PlayerState.tagalong），照名號排序；還算不算數由呼叫端看（social.party）。"""
        sql = "SELECT data FROM characters WHERE json_valid(data) AND json_extract(data, '$.player.tagalong.leader') = ? ORDER BY name"
        with self.db.snapshot() as conn:
            rows = conn.execute(sql, (leader,)).fetchall()
        states: list[GameState] = []
        for row in rows:
            try:
                states.append(GameState.model_validate_json(row["data"]))
            except ValidationError:
                continue
        return states

    def books(self, season_number: int) -> list[PlayerState]:
        """這一季投靠了陣營的每個角色的帳（三陣營四勝利排名次用：名號、陣營、此刻幫誰、貢獻、豪強兩本帳），照名號排序。
        只在 SQL 裡挑這幾個欄位、不讀整份存檔（季末論功與每次畫面的 tier_hint 都讀它）；回的 PlayerState 只有這幾欄是真的。
        真人與假人一起、看不出來（伺服器假人設計第五節）。"""
        sql = (
            "SELECT name, faction, json_extract(data, '$.player.ally') AS ally, json_extract(data, '$.player.contrib') AS contrib, "
            "json_extract(data, '$.player.ledgers') AS ledgers FROM characters "
            "WHERE faction IS NOT NULL AND json_extract(data, '$.player.season_number') = ? ORDER BY name"
        )
        with self.db.snapshot() as conn:
            rows = conn.execute(sql, (season_number,)).fetchall()
        out = []
        for row in rows:
            ledgers = json.loads(row["ledgers"]) if row["ledgers"] else {}
            out.append(PlayerState(
                name=row["name"], location="", stats={}, stamina=0, faction=row["faction"], ally=row["ally"],
                contrib=int(row["contrib"] or 0), ledgers={str(k): int(v) for k, v in ledgers.items()},
            ))
        return out

    def all(self, bots_only: bool = False) -> list[GameState]:
        """照名號排序；讀不懂的存檔跳過（不讓一份壞檔拖垮榜單或假人程式）。"""
        sql = "SELECT data FROM characters" + (" WHERE is_bot = 1" if bots_only else "") + " ORDER BY name"
        with self.db.snapshot() as conn:
            rows = conn.execute(sql).fetchall()
        states: list[GameState] = []
        for row in rows:
            try:
                states.append(GameState.model_validate_json(row["data"]))
            except ValidationError:
                continue
        return states

    def backup(self, name: str) -> None:
        """讀不懂的存檔搬到 character_backups（不刪任何東西），這個名號就能重新開始。"""
        with self.db.transaction() as conn:
            row = conn.execute("SELECT key, data FROM characters WHERE key = ?", (name_key(name),)).fetchone()
            if row is None:
                return
            conn.execute("INSERT INTO character_backups (key, data) VALUES (?, ?)", (row["key"], row["data"]))
            conn.execute("DELETE FROM characters WHERE key = ?", (row["key"],))
