"""門派論劍「別人讀」的那一半（第二批；Joy 2026-11-28「直接開工」）：一季的論劍榜、季末第一的門派、論劍禮匣開出的免費絕招動畫還剩幾次。

- standings(lw)：一季累計的論劍榜（勝一場 2 分、和局 1 分，同分看單挑贏的場數，再一樣看輸得少的、最後照門派 id）；江湖試劍客不上榜。
- champion(season)：收了季的那一季（WorldState）論劍榜第一的門派 id；沒打過、全是 0 分是空字串。凌煙閣（lingyan）收季的那一卷、
  門派論劍下一季的金印「天下第一門」都讀它。
- vouchers_left(state, wallet, owner)：禮匣開出的「免費製作一次絕招動畫」還能用幾次＝開出過的（LunjianBag.moves）減掉用掉的
  （購買那一列 data 有 VOUCHER、沒退的）；畫坊（looks）下單時問、門派論劍的頁也寫。退回、撤回的那一張自然還回來。
只讀 WorldState.lunjian、PlayerState.lunjian 與錢包，不 import 包。
"""
from __future__ import annotations

from dataclasses import dataclass, field

WIN_TIERS = ("大勝", "險勝")  # a 那一邊贏了這一場單挑
LOSE_TIER = "落敗"
WIN_POINTS, DRAW_POINTS = 2, 1
VOUCHER = "lunjian_free"  # 畫坊那一張用的是論劍的免費一次：購買那一列 data 的鍵（價錢 0，不扣元寶）


@dataclass
class Row:
    """論劍榜的一列。"""

    sect: str
    points: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    bouts: int = 0  # 單挑贏的場數（同分看這個）
    fighters: dict[str, int] = field(default_factory=dict)  # 上台的本人（名號 → 上台幾週；師兄不算）

    @property
    def played(self) -> int:
        return self.won + self.drawn + self.lost

    def key(self) -> tuple:
        return (-self.points, -self.bouts, self.lost, self.sect)


def _side_bouts(match, side: str) -> int:
    if side == "a":
        return sum(1 for b in match.bouts if b.tier in WIN_TIERS)
    return sum(1 for b in match.bouts if b.tier == LOSE_TIER)


def standings(lw) -> list[Row]:
    """這一份 LunjianWorld（None 是空的）打過的每一週加起來，照名次排好。"""
    rows: dict[str, Row] = {}
    for w in (lw.weeks if lw is not None else []):
        if not w.fought:
            continue
        for m in w.matches:
            if not m.bouts:
                continue
            for side, sect, seats in (("a", m.a, m.seats_a), ("b", m.b, m.seats_b)):
                if not sect:  # 江湖試劍客
                    continue
                r = rows.setdefault(sect, Row(sect=sect))
                r.bouts += _side_bouts(m, side)
                if not m.winner:
                    r.drawn += 1
                    r.points += DRAW_POINTS
                elif m.winner == side:
                    r.won += 1
                    r.points += WIN_POINTS
                else:
                    r.lost += 1
                for s in seats:
                    if s.key:
                        r.fighters[s.name] = r.fighters.get(s.name, 0) + 1
    return sorted(rows.values(), key=Row.key)


def champion(season) -> str:
    """收了季的那一季論劍榜第一的門派 id（還沒收季、沒打過、第一名 0 分都是空字串）。"""
    if season is None or not getattr(season, "ended", False) or season.lunjian is None:
        return ""
    rows = standings(season.lunjian)
    return rows[0].sect if rows and rows[0].points > 0 else ""


def vouchers_left(state, wallet, owner: str) -> int:
    """論劍禮匣開出、還沒用掉的免費絕招動畫（沒有錢包是 0）。"""
    bag = state.player.lunjian
    earned = int(bag.moves) if bag is not None else 0
    if earned <= 0 or wallet is None:
        return 0
    used = sum(1 for b in wallet.purchases(owner) if (b.data or {}).get(VOUCHER) and b.refunded is None)
    return max(0, earned - used)
