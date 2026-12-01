"""女子的純規則：本體在共用規則層 tianxia/heroine_rules.py（人物情誼包的 companion_agent 要叫，包不准 import 包；同人物性子的做法）。
這裡 re-export 同一批物件，包裡與測試照舊寫 `rules.X`。"""
from __future__ import annotations

from tianxia.heroine_rules import (  # noqa: F401  re-export
    MINOR,
    FORCE,
    EXPLICIT,
    ROMANCE,
    BANNED,
    FALLBACK,
    FALLBACK_OPTION,
    ROLE_REAL,
    ROLE_OWN,
    AFTER,
    LIMIT_PLAIN,
    on,
    heroine,
    ending_of,
    present,
    role,
    prompt_lines,
    hits,
    clean,
)
