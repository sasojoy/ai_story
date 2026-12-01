"""假人的拜入：走到一門的山門，照「名號｜門派」擲一次，合得來的就拜（同一個假人對同一門永遠一樣，每一輪重看不改主意）；不叛出。
山門前同門獻上來的一式，照「名號｜那一式」擲，一半的假人肯試練（不獻式、不學式：那兩樣在俠客頁上）。
畫面上看不出誰是假人。"""
from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

from tianxia.characters import name_key
from tianxia.core.option import Option

if TYPE_CHECKING:
    from tianxia.engine import Game

JOIN_SCORE = 25.0  # 不花體力，低過軍令與懸賞
JOIN_SHARE = 0.4  # 走到山門的假人有多少會拜
TRY_SCORE = 20.0  # 山門前同門獻的一式：有一半的假人肯花心得試練
TRY_SHARE = 0.5


def _roll(name: str, sect_id: str) -> float:
    digest = hashlib.sha256(f"zongmen|{name_key(name)}|{sect_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


# 四門獨門玩法（Joy 2026-11-30「四個都做！」）：假人照同一套規則做——寨裡的上繳、分贓、偶爾上供；外人照雜湊攻寨；門派給的四階挑第一樣；受戒期滿一半還俗
LIFE_SCORES = {"give": (22.0, 0.5), "share": (30.0, 1.0), "tribute": (15.0, 0.3), "siege": (18.0, 0.4), "return": (25.0, 0.5),
               "bury": (24.0, 0.6), "ask": (16.0, 0.3), "second": (20.0, 0.5), "petition": (18.0, 0.5), "debate": (20.0, 0.6)}  # 第二批：葬劍、問劍、附議、上書、來辯（試劍帖不買）
CLAIM_SCORE = 30.0


def score(ctx: Game, option: Option) -> float | None:
    verb, _, rest = option.id.partition(":")[2].partition(":")
    if verb in LIFE_SCORES and option.enabled:
        value, share = LIFE_SCORES[verb]
        day = int(ctx.state.world.time // 86400)
        return value if _roll(ctx.state.player.name, f"{verb}|{day}") < share else None
    if verb == "claim":
        from . import life  # noqa: PLC0415

        mats = life.claim_mats(ctx.content)
        return CLAIM_SCORE if mats and rest == mats[0] else None
    if verb == "join":
        return JOIN_SCORE if _roll(ctx.state.player.name, rest) < JOIN_SHARE else None
    if verb == "try" and option.enabled:
        return TRY_SCORE if _roll(ctx.state.player.name, f"try|{rest}") < TRY_SHARE else None
    return None
