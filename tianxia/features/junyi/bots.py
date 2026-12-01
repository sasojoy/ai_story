"""補位的人看到軍議的選項怎麼按（開發規範手冊 3.8）：照公開行動赴會、附議一位同僚（不寫字）。
附議誰照名號的雜湊挑（同一個人一直偏同一種性子）；按過就沒有選項了，不會卡住整季的推進。"""
from __future__ import annotations

import hashlib

from tianxia.core.option import Option

GO_SCORE = 35.0  # 收到議帖就去（高過閒事，低過急事）
BACK_SCORE = 36.0


def _pick(name: str, n: int) -> int:
    return int.from_bytes(hashlib.sha256(f"軍議｜{name}".encode("utf-8")).digest()[:4], "big") % max(1, n)


def score(ctx, option: Option) -> float | None:
    if not option.enabled:
        return None
    arg = option.id.partition(":")[2]
    if arg == "go":
        return GO_SCORE
    if not arg.startswith("back:"):
        return None  # 告假、無異議不按
    backs = [o.id for o in ctx.options() if o.id.startswith("junyi:back:")]
    return BACK_SCORE if backs and option.id == backs[_pick(ctx.state.player.name, len(backs))] else None
