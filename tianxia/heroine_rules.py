"""女子的純規則（設計稿「三位女子出場」https://claude.ai/artifact/UBuM248hcNqTV9JWQsfUNb；Joy 2026-11-06「開工」）。

- 一位女子（content/heroines.json）走完她那一條奇事、而且收在 endings 裡的結局，才出現在她的 talk_at（figures.placed_characters 讀 placed）；
  沒走、走到別的結局、季末沒收，她不在任何地方（求見、交友、地圖都沒有她）。
- 給模型的：故事之後那一段（endings）與分寸（只寫情誼、恩怨與往來）。
- 模型寫回來的、玩家自己打的：clean 擋超過分寸的字，擋到就換成固定的一句。
- 跟她們只是正常聊天（Joy 2026-11-30「女子隱線的成人內容直接先拿掉 也不用特別提什麼親密情節 就沒有那種東西 正常聊天而已」）：
  以前的隱線兩段、設定頁的開關、跟著段落放寬的分寸都拿掉了。

只 import 核心（models、state）與同一層的 figures（heroine_ending）。玩家看得到的字都待 joy 潤。

本體在共用規則層（registry.SHARED，照人物性子 persona_rules 的做法）：人物情誼包的 companion_agent 每一輪對話都叫 role、prompt_lines、clean，
手上沒有 ctx，包又不准 import 包。女子包的 rules.py re-export 同一批物件。"""
from __future__ import annotations

from tianxia import figures
from tianxia.models import Content, HeroineDef
from tianxia.state import GameState

# 過濾的字：只寫情誼，不管跟她多熟，這幾類一個都不准
MINOR = ("幼女", "女童", "童女", "少女", "未成年", "孩童", "小女孩", "蘿莉", "稚女", "及笄")
FORCE = ("強迫", "強暴", "強姦", "迷姦", "下藥", "迷藥", "灌醉", "逼她", "硬要")
EXPLICIT = ("交合", "交歡", "雲雨", "床笫", "寬衣", "解帶", "脫衣", "赤裸", "裸身", "裸體", "酥胸", "乳房", "胸脯", "下體", "陽具",
            "陰部", "陰莖", "呻吟", "肉體", "春宮", "媾", "行房", "同房", "纏綿")
ROMANCE = ("親吻", "擁吻", "吻了", "吻你", "吻她", "相擁", "摟住", "摟著", "調情", "撫摸", "依偎", "投懷")
BANNED = MINOR + FORCE + EXPLICIT + ROMANCE

FALLBACK = "{name}沒有接這句話，低頭做自己手上的事。"  # 待 joy 潤：擋下來的那一輪
FALLBACK_OPTION = "換個話題"  # 待 joy 潤
ROLE_REAL = "漢末真實歷史人物"
ROLE_OWN = "漢末的一位尋常女子（不是史書上的人物，是這個遊戲裡寫的人）"
AFTER = "【{name}的故事之後】{note}\n"
LIMIT_PLAIN = "【分寸】{name}與玩家之間只寫情誼、恩怨與往來，不寫調情、不寫親密的舉動。\n"


def on(content: Content) -> bool:
    return bool(content.heroines)


def heroine(content: Content, cid: str) -> HeroineDef | None:
    return content.heroines.get(cid)


def ending_of(state: GameState, content: Content, cid: str) -> str | None:
    """她那一條奇事收在哪一個留得下她的結局；沒走、還在走、收在別的結局（失敗、季末沒收）是 None（共用規則層那一份）。"""
    return figures.heroine_ending(state, content, cid)


def present(state: GameState, content: Content, cid: str) -> bool:
    """這位人物此刻出不出現：不是女子照舊出現；女子要走完她的奇事。"""
    return heroine(content, cid) is None or ending_of(state, content, cid) is not None


def role(content: Content, cid: str) -> str:
    """提示詞開頭那一句扮演的是誰：女子是我們寫的人，不是史書上的。"""
    return ROLE_OWN if heroine(content, cid) is not None else ROLE_REAL


def prompt_lines(state: GameState, content: Content, cid: str) -> str:
    """給模型的那幾行：故事之後、分寸。不是女子是空字串（提示一個字不多）。"""
    hd = heroine(content, cid)
    if hd is None:
        return ""
    name = content.characters[cid].name
    ending = ending_of(state, content, cid)
    out = AFTER.format(name=name, note=hd.endings[ending]) if ending is not None else ""
    return out + LIMIT_PLAIN.format(name=name)


def hits(text: str, words: tuple[str, ...]) -> bool:
    return any(w in (text or "") for w in words)


def clean(state: GameState, content: Content, cid: str, narrative: str, options: list[str], said: str) -> tuple[str, list[str], str, bool]:
    """模型寫回來的這一輪、玩家這一句：不是女子原樣回；擋到的字整段換掉（敘事換成固定的一句、選項換成「換個話題」、玩家那句換成刪節號）。
    回 (敘事, 選項, 玩家那句, 擋了沒)。"""
    if heroine(content, cid) is None:
        return narrative, options, said, False
    name = content.characters[cid].name
    blocked = hits(narrative, BANNED) or hits(said, BANNED)
    narrative = FALLBACK.format(name=name) if blocked else narrative
    kept = [FALLBACK_OPTION if hits(o, BANNED) else o for o in options]  # 照位置換（選項跟歸類一對一，不能少一個）
    blocked = blocked or kept != list(options)
    said = "……" if hits(said, BANNED) else said
    return narrative, kept, said, blocked
