"""內測轉公測（Joy 2026-12-22「現在又結束一季了 我現在要準備變成『公測』」；盤點清單她點頭、「歸零後每人補一份謝禮」「公測重新叫第一季」）。

一個數字管全部：Config.public.from_season（0＝沒有公測這回事，下面每一個函式都照舊）。設成資料庫裡的第 N 季之後：
- 季名：比 N 早的季寫「內測第 k 季」，N 自己叫第一季、往後照數（label、shown）。資料庫裡的季數不動，只換寫給人看的字。
- 角色跨過第 N 季的那一次換季（engine._reset_player_for_new_season 叫 reset_player）：照舊換季之後，再把換季本來會帶過去、
  公測不帶的（傳承、親衛隊長、門派、神器、玉璽抄本、人物交情與對話、奇事紀念物、論劍沒用的、上一季論功的稱號）收回成新角色的樣子；
  留下的是帳號那一側：圖鑑、長出來的分頁、看過的引導與提示、性別、元寶買的東西、名帖與名號簿（內測各季寫成「內測第 k 季」，再多一個「內測俠客」）。
  送的那一種元寶歸零、補一份謝禮（Config.public.thanks；元寶〔儲值的那一種〕不動）。
- 全服跨季存著的（結義、師門武譜、四門獨門的全服帳、玉璽碎片、神器登記）在換進第 N 季那一刻清掉（wipe_world，sqlite_world.next_season 叫）。
這一份是核心：只 import 核心，不 import 包。
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..models import Content

BETA_TITLE = "內測俠客"  # 名號簿裡的那一格（稱號包認它，給內測來過的人戴）
BETA_WORD = "內測"

# 換季本來會帶過去、公測不帶的 PlayerState 欄位：收回成新角色的預設值
WIPE_FIELDS = (
    "legacy", "guard", "sect", "zongmen", "lunjian",  # 傳承、親衛隊長、門派身分與四門的四階、論劍沒用的素材禮匣
    "rack", "weapon_serial", "divine_solved",  # 收藏的神器、鑄譜打中過的
    "heirloom", "seal_seen",  # 玉璽碎片的抄本
    "affinities", "past_notes", "relationship_notes", "dialogue_history", "history_start", "used_dialogue_options",
    "turns_since_consolidation", "bond_notes",  # 跟大勢人物的好感、交情、對話記憶
    "keepsakes", "lasting",  # 長篇奇事的紀念物與跨季旗標
    "season_title",  # 上一季論功的稱號（名號簿裡照樣記著）
)

_DIGITS = "零一二三四五六七八九"
_BOOK = re.compile(r"^第\s*(\d+)\s*季(?=\s)")


def from_season(content: Content) -> int:
    return int(content.config.public.from_season)


def is_beta(content: Content, number: int) -> bool:
    """這一季是內測的季（公測設了、而且比它早）。"""
    start = from_season(content)
    return start > 0 and int(number) < start


def shown(content: Content, number: int) -> int:
    """寫給人看的季數：公測的季從 1 數；內測的季與沒設公測照資料庫的數字。"""
    start = from_season(content)
    return int(number) - start + 1 if start > 0 and int(number) >= start else int(number)


def cn_number(n: int) -> str:
    """1～99 寫成國字（十一、二十）；其他照阿拉伯數字。"""
    if not 0 < n < 100:
        return str(n)
    tens, ones = divmod(n, 10)
    if tens == 0:
        return _DIGITS[ones]
    return ("" if tens == 1 else _DIGITS[tens]) + "十" + ("" if ones == 0 else _DIGITS[ones])


def label(content: Content, number: int, *, spaced: bool = True, cn: bool = False) -> str:
    """「第 N 季」（spaced）、「第N季」、「第十二季」（cn）；內測的季前面加「內測」。"""
    n = shown(content, number)
    num = cn_number(n) if cn else (f" {n} " if spaced else str(n))
    return (BETA_WORD if is_beta(content, number) else "") + f"第{num}季"


def crossing(content: Content, old_number: int, new_number: int) -> bool:
    """從內測的季換進公測（中間跳過幾季也算）：跨過去的那一次換季才收。"""
    start = from_season(content)
    return start > 0 and int(old_number) < start <= int(new_number)


def relabel_book(content: Content, book: list[str]) -> list[str]:
    """名號簿裡「第 k 季 名號」那幾筆，k 是內測的季的改寫成「內測第 k 季 名號」（已經寫過的不動）。"""
    out: list[str] = []
    for entry in book:
        m = _BOOK.match(entry)
        if m and is_beta(content, int(m.group(1))):
            entry = BETA_WORD + f"第{int(m.group(1))}季" + entry[m.end():]
        out.append(entry)
    return out


def reset_player(content: Content, state: Any, defaults: Any, lasting: list[str]) -> bool:
    """換季之後收回公測不帶的（state 是換好的新一季、defaults 是同名號的全新存檔）。lasting 是上一季跨季的旗標
    （帶過來時併進了 flags，這裡一起拿掉）；傳承立的 legacy_ 旗標也拿掉。回要不要寫那一則紀錄給本人看（真人）。"""
    p, fresh = state.player, defaults.player
    for name in WIPE_FIELDS:
        value = getattr(fresh, name)
        setattr(p, name, value.model_copy(deep=True) if hasattr(value, "model_copy") else _copy(value))
    p.flags = {f for f in p.flags if f not in set(lasting) and not f.startswith("legacy_")}
    p.title_book = relabel_book(content, p.title_book)
    if BETA_TITLE not in p.title_book:  # 內測待過的人人都有（看不出誰是假人：名帖、頭銜一樣）
        p.title_book.append(BETA_TITLE)
    if p.titles_pin == "season_title":
        p.titles_pin = ""
    return not p.bot


def _copy(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _copy(v) for k, v in value.items()}
    if isinstance(value, (list, set)):
        return type(value)(_copy(v) for v in value)
    return value.model_copy(deep=True) if hasattr(value, "model_copy") else value


def clear_ref(start: int, owner: str) -> str:
    return f"public:{start}:clear:{owner}"


def thanks_ref(start: int, owner: str) -> str:
    return f"public:{start}:thanks:{owner}"


def settle_wallet(content: Content, wallet: Any, owner: str, now: float) -> tuple[int, int]:
    """送的那一種元寶歸零、補謝禮（元寶〔儲值〕不動）。編號照公測那一季與主人，同一個人只做一次（讀檔先跑過一次也一樣）。
    回帳上記的（收回幾個, 補了幾個）：已經記過的照帳上讀，紀錄寫的數字跟帳本對得上。"""
    from ..wallet import GIFT  # noqa: PLC0415  延後 import：wallet → database

    start = from_season(content)
    clear, thanks_key = clear_ref(start, owner), thanks_ref(start, owner)
    with wallet.db.transaction():
        if not wallet.has_ref(clear):
            have = max(0, wallet.balance(owner, GIFT))
            wallet.post(owner, -have, "revoke", clear, time=now, note="內測結束，送的元寶歸零", coin=GIFT)
        thanks = int(content.config.public.thanks)
        if thanks > 0:
            wallet.post(owner, thanks, "grant", thanks_key, time=now, note="內測謝禮", coin=GIFT)
    rows = {r.ref: r.delta for r in wallet.ledger(owner, 50) if r.ref in (clear, thanks_key)}
    return -rows.get(clear, 0), rows.get(thanks_key, 0)


def wipe_world(content: Content, state: Any, now: float) -> None:
    """換進公測那一季（sqlite_world.next_season，新的一季的號碼已經 +1）：全服跨季存著的清掉。"""
    from ..world_state import DivineRegistry, JieyiBook, SealRegistry, SectLife  # noqa: PLC0415  延後 import：world_state 很大

    salt = state.seal.salt
    state.seal = SealRegistry(opened_real=now, salt=salt)
    state.seal_duels = []
    state.divine = DivineRegistry()
    state.jieyi = JieyiBook()
    state.sect_books = {}
    state.sect_life = SectLife()


NOTE_TITLE = "公測"  # 待 joy 潤
NOTE_START = "內測到此為止，江湖從公測第一季重新開始。等級、武學、裝備、門派、傳承與人物的交情都從頭來過；帳號、江湖錄、元寶買的東西都還在。"  # 待 joy 潤
NOTE_TITLE_GOT = "名號簿多了一格「{title}」，到俠客頁的頭銜可以戴上。"  # 待 joy 潤
NOTE_COINS = "手上的{coin}收回 {cleared}，另送內測謝禮{coin} {given}。"  # 待 joy 潤
NOTE_COINS_ONLY = "另送內測謝禮{coin} {given}。"  # 待 joy 潤


def note_lines(content: Content, cleared: int, given: int) -> list[str]:
    """跨進公測那一刻寫給本人的那一則江湖紀錄。"""
    mall = content.config.mall
    coin = mall.gift_name if mall.two_coins else "元寶"
    lines = [NOTE_START, NOTE_TITLE_GOT.format(title=BETA_TITLE)]
    if cleared:
        lines.append(NOTE_COINS.format(coin=coin, cleared=cleared, given=given))
    elif given:
        lines.append(NOTE_COINS_ONLY.format(coin=coin, given=given))
    return lines
