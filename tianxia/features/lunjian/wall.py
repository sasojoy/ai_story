"""論劍壁（第二批；Joy 2026-11-28「直接開工」，設計稿「論劍壁」那一段）：每週論劍勝的那一門畫上一格，季季累積。

一格：門派、上台三人的名號（師兄另標）、對手與比數、第幾季第幾週。和局不上壁；贏了江湖試劍客也上（對手寫試劍客）。
不另存一份：每一次都從各季的 WorldState.lunjian 現算（同凌煙閣；收了季的讀 seasons 表，這一季讀正在跑的那一份）。
那一季論劍榜第一的門派（收了季才定）在卷頭蓋金印。只 import 核心與這一包。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from tianxia.core import lunjian_base  # 核心（論劍榜、季末第一）

from . import rules

DIGITS = "〇一二三四五六七八九"


@dataclass
class Panel:
    season: int
    week: int
    sect: str  # 門派 id
    name: str  # 門派的名字
    fighters: list[tuple[str, bool]]  # 先鋒、中堅、大將：(名號, 是不是補位的師兄)
    foe: str  # 對手門派的名字（試劍客也是一個名字）
    score: str  # 「二比一」


@dataclass
class Band:
    """一季的那一段壁。"""

    season: int
    panels: list[Panel] = field(default_factory=list)  # 舊的在前
    first: str = ""  # 收了季的論劍榜第一（門派的名字）；還在跑是空的
    live: bool = False


def _name(content, sect: str, guest: str) -> str:
    if not sect:
        return guest
    d = content.sects.get(sect)
    return d.name if d is not None else sect


def band(number: int, season, content, guest: str) -> Band:
    """一季（WorldState）的那一段：每一週每一對有勝負的，一格。"""
    out = Band(season=number, live=not season.ended)
    lw = season.lunjian
    for w in sorted(lw.weeks if lw is not None else [], key=lambda x: x.week):
        if not w.fought:
            continue
        for m in w.matches:
            if not m.winner or not m.bouts:
                continue
            side = m.winner
            sect, foe = (m.a, m.b) if side == "a" else (m.b, m.a)
            if not sect:  # 試劍客贏了：不上壁
                continue
            seats = m.seats_a if side == "a" else m.seats_b
            won = sum(1 for i in range(len(m.bouts)) if rules.tier_for(m, side, i) in lunjian_base.WIN_TIERS)
            lost = sum(1 for i in range(len(m.bouts)) if rules.tier_for(m, side, i) == lunjian_base.LOSE_TIER)
            out.panels.append(Panel(
                season=number, week=w.week, sect=sect, name=_name(content, sect, guest),
                fighters=[(x.name, not x.key) for x in seats], foe=_name(content, foe, guest),
                score=f"{DIGITS[won]}比{DIGITS[lost]}",
            ))
    first = lunjian_base.champion(season)
    out.first = _name(content, first, guest) if first else ""
    return out


def wall(store, content, guest: str) -> list[Band]:
    """全部有畫的季（新的在前）。"""
    current = store.get_season_number()
    seasons = {n: store.past_season(n) for n in range(1, current)}
    seasons[current] = store.get_season()
    bands = []
    for number, season in seasons.items():
        if season is None:
            continue
        b = band(number, season, content, guest)
        if b.panels or b.first:
            bands.append(b)
    return sorted(bands, key=lambda b: -b.season)
