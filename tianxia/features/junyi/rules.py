"""軍議的純規則（不讀時鐘、不碰 Game）：開關、內容檔、一場會什麼時候開帳與散會、份量怎麼加、散會定哪一路、點名誰。
設計：凸顯大勢與人物細稿（https://claude.ai/artifact/Qs1Vb5FJgPUJsAejosYTur；Joy 2026-12-01「可以 這是其中一種」）。"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from tianxia.models import BEATS, MOVES  # 核心（決戰的三招與相剋：陣勢用同一套）

HERE = Path(__file__).resolve().parent
FILE = HERE / "content" / "junyi.json"  # 包自己讀（同 difang：Content 不加欄位）
SIDES = ("guan", "huang")
SPEAK, BACK, NONE, FORM = "策", "附", "無", "陣"  # JunyiSeat.said 的第三格：自己獻策、附議同僚、無異議、在桌上擺陣
HOUR = 3600.0
MOVE_ROLE = {"強攻": "str", "奇襲": "agi", "固守": "con"}  # 陣勢 → 拿手那一招的職位（同 core/battle_base.ROLE_MOVES 反過來）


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
    陣先歸到三路之一（跟說一句一樣算主張）；散會定下的那一陣是哪一種陣勢（form_move），主將照它用兵、跟對面的陣勢相剋（Joy 2026-12-02）。"""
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


# ── 定下的那一陣影響那一仗（Joy 2026-12-02「擺的陣不影響的話 現在有其他意義嗎 沒有的話就應該做好啊」「我以為是兩邊的排兵布陣互比」
#    「讓玩家可以提高自己在大決戰的職位…該場主將會比較多命令全軍的策略…沒人排或是講的不好就按照主將自己的決定，
#    雙方擺出來的陣會可能會產生克制關係」）──

def merge_forms(table: dict, rows: list[tuple[dict[str, str], float]], seed: str) -> dict[str, str]:
    """主張定的那一路的人各擺了一陣（陣, 份量）→ 定下的那一陣：每一枚兵符落在份量最重的位置（一樣重照種子雜湊），
    主力先挑、位置被佔了挑下一個；沒有人擺過的兵符不上桌。沒有人擺陣是空的。"""
    order = [t["id"] for t in table.get("tokens", [])]
    anchor = table.get("anchor", "")
    order.sort(key=lambda k: k != anchor)
    out: dict[str, str] = {}
    for tok in order:
        votes: dict[str, float] = {}
        for placed, weight in rows:
            if tok in placed:
                votes[placed[tok]] = votes.get(placed[tok], 0.0) + float(weight)
        ranked = sorted(votes, key=lambda sp: (-votes[sp], _order(seed, f"{tok}@{sp}")))
        spot = next((sp for sp in ranked if sp not in out.values()), None)
        if spot is not None:
            out[tok] = spot
    return out


def form_move(table: dict, placed: dict[str, str]) -> str:
    """這一陣是哪一種陣勢（models.MOVES 之一：強攻、固守、奇襲）：桌上每個位置各是一種打法（spot.move），兵符的 power 照它落的位置
    加到那一種上，兵力最重的那一種就是陣勢；一樣重看主力（anchor）落在哪一種，主力不在裡面照 MOVES 的先後。空的陣是空字串。"""
    power = {t["id"]: int(t.get("power", 1)) for t in table.get("tokens", [])}
    move = {sp["id"]: sp.get("move", "") for sp in table.get("spots", [])}
    total: dict[str, int] = {}
    for tok, spot in placed.items():
        if move.get(spot) in MOVES:
            total[move[spot]] = total.get(move[spot], 0) + power.get(tok, 0)
    best = max(total.values(), default=0)
    if best <= 0:
        return ""
    top = [m for m in MOVES if total.get(m, 0) == best]
    anchor = move.get(placed.get(table.get("anchor", ""), ""))
    return anchor if anchor in top else top[0]


def beats(mine: str, theirs: str) -> int:
    """兩邊的陣勢相剋（models.BEATS：固守剋強攻、強攻剋奇襲、奇襲剋固守）：1 我剋他、-1 他剋我、0 一樣或有一邊沒有陣勢。"""
    if BEATS.get(mine) == theirs:
        return 1
    if BEATS.get(theirs) == mine:
        return -1
    return 0


def foe_move(table: dict, seed: str) -> str:
    """對面不開會的那一場（內容檔 table.foe.moves：他可能擺的幾種陣勢）：這一季他擺哪一種，照種子挑。沒有是空字串。"""
    moves = [m for m in (table.get("foe") or {}).get("moves") or [] if m in MOVES]
    return moves[_order(seed, "對面") % len(moves)] if moves else ""


def appoint(adopted: list[str], move: str) -> dict[str, str]:
    """主將點將（決戰的職位，BattleTuning.roles 的鍵）：議事錄點名的頭一位是軍師（wis），其餘照定下的陣勢給拿手那一招的職位
    （強攻先鋒 str、奇襲斥候 agi、固守盾陣 con）；沒有陣勢的只點軍師。"""
    out = {}
    for i, key in enumerate(adopted):
        role = "wis" if i == 0 else MOVE_ROLE.get(move, "")
        if role:
            out[key] = role
    return out
