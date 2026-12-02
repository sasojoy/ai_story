"""軍議的純規則（不讀時鐘、不碰 Game）：開關、內容檔、一場會什麼時候開帳與散會、份量怎麼加、散會定哪一路、點名誰。
設計：凸顯大勢與人物細稿（https://claude.ai/artifact/Qs1Vb5FJgPUJsAejosYTur；Joy 2026-12-01「可以 這是其中一種」）。"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILE = HERE / "content" / "junyi.json"  # 包自己讀（同 difang：Content 不加欄位）
SIDES = ("guan", "huang")
SPEAK, BACK, NONE, FORM = "策", "附", "無", "陣"  # JunyiSeat.said 的第三格：自己獻策、附議同僚、無異議、在桌上擺陣
HOUR = 3600.0


def on(content) -> bool:
    return bool(content.config.junyi.enabled)


@lru_cache(maxsize=2)
def _read(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def meetings() -> list[dict]:
    return list(_read(str(FILE)).get("meetings", []))


def cache_clear() -> None:
    _read.cache_clear()


def seat_key(meeting_id: str, side: str) -> str:
    return f"{meeting_id}|{side}"


def window(tuning, beat_at: float) -> tuple[float, float]:
    """（開帳、散會）的世界秒：那件大事前 open_hours、close_hours 個小時。"""
    return beat_at - float(tuning.open_hours) * HOUR, beat_at - float(tuning.close_hours) * HOUR


def clamp_bonus(tuning, bonus: float) -> float:
    """模型評的說服力一律再夾一次（0～speak_bonus_max）。"""
    return max(0.0, min(float(tuning.speak_bonus_max), float(bonus)))


def _order(seed: str, key: str) -> int:
    return int.from_bytes(hashlib.sha256(f"{seed}｜{key}".encode("utf-8")).digest()[:4], "big")


def decide(tally: dict[str, float], roads: list[str], history: str) -> str:
    """散會定哪一路：份量最重的；沒人開口、或最重的幾路一樣重，主公照他自己的主意（history：史書上他走的那一路）定，
    history 不在最重的幾路裡就照內容的先後。"""
    best = max((float(tally.get(r, 0.0)) for r in roads), default=0.0)
    top = [r for r in roads if float(tally.get(r, 0.0)) == best]
    if best <= 0.0 or history in top:
        return history if history in roads else roads[0]
    return top[0]


def adopted(said: dict[str, list], road: str, n: int, seed: str) -> list[str]:
    """議事錄點名誰：主張定的那一路的人裡份量最重的 n 位（一樣重照種子雜湊排，不照名號的筆畫）。"""
    rows = [(k, float(v[1])) for k, v in said.items() if v and v[0] == road and v[2] != NONE]
    rows.sort(key=lambda r: (-r[1], _order(seed, r[0])))
    return [k for k, _ in rows[: max(0, int(n))]]


# ── 桌上擺陣（Joy 2026-12-01「能不能做個會議桌 然後排兵布陣」「先只算主張」）──


def parse_form(table: dict, text: str) -> dict[str, str] | None:
    """「兵符=位置,兵符=位置」→ {兵符: 位置}。兵符、位置都要是這張桌上的，各只能用一次，至少擺一枚；不合是 None。"""
    tokens = {t["id"] for t in table.get("tokens", [])}
    spots = {s["id"] for s in table.get("spots", [])}
    out: dict[str, str] = {}
    for part in str(text or "").split(","):
        tok, sep, spot = part.partition("=")
        if not sep or tok not in tokens or spot not in spots or tok in out or spot in out.values():
            return None
        out[tok] = spot
    return out or None


def form_text(placed: dict[str, str]) -> str:
    return ",".join(f"{k}={v}" for k, v in sorted(placed.items()))


def form_road(table: dict, placed: dict[str, str], roads: list[str]) -> str:
    """這一陣是哪一路的打法：兵符落在哪一路的位置上最多；一樣多看主力（anchor）落在哪，主力沒擺或不在裡面照內容的先後。
    擺的陣只算主張（跟說一句一樣歸到三路之一），不改那一仗怎麼打。"""
    spot_road = {s["id"]: s["road"] for s in table.get("spots", [])}
    count = {r: 0 for r in roads}
    for spot in placed.values():
        if spot_road.get(spot) in count:
            count[spot_road[spot]] += 1
    best = max(count.values(), default=0)
    if best <= 0:
        return ""
    top = [r for r in roads if count[r] == best]
    anchor = spot_road.get(placed.get(table.get("anchor", ""), ""))
    return anchor if anchor in top else top[0]
