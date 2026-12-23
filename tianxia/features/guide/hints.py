"""碰到才說（新手引導重做設計第五節）：第一次碰到某個玩法時，對話框說一兩句。每一條整個遊戲只說一次。

這裡只管「這一條此刻由誰說、說什麼」與佇列的規矩；什麼時候碰到（觸發）、對話框怎麼出、記進江湖紀錄，在 Game
（_hint、guide_box、guide_ack）與這一包的 actions（surface_hint）。純函式、不碰時鐘與模型。

「說過」是**提示上框的那一刻**（show），不是排進佇列的那一刻（控制者裁示 N1）：排著還沒上框就被清掉（不再提示、換季）的，
之後碰到還有機會聽到；佇列照 id 去重（同一條不會排兩次）。"""
from __future__ import annotations

import re
from collections.abc import Iterable

from tianxia import allied, calendar
from tianxia.models import Content
from tianxia.features.guide.short import SHORT
from tianxia.state import GameState, HintNote, PlayerState

# 設計 5.2 的十八條（第 7 條 h_snubbed 與第 18 條 h_mandate 不看狀態，由事件自己叫 Game._hint），加上 explain-1 的 h_bond（第一次交友、
# 第一次跟人物談話：情誼有什麼用）；content/hints.json 的 id 只能是這些。觸發條件在 Game._hint_triggers（計畫三 Task 2）
KNOWN = frozenset({
    "h_merge", "h_clash", "h_lose", "h_injury", "h_basic_art", "h_snubbed", "h_recruit", "h_free_text",
    "h_road", "h_cap", "h_spectator", "h_foreshadow", "h_event_reveal", "h_promotion", "h_showdown", "h_figure", "h_mandate",
    "h_bond",
    # 新手引導重做（2026-10-22）：今天的操練練完了（事件型）、練功連輸兩場、心得第一次夠自創、第一次到有酒肆的城、點數沒配又升一級
    "h_drill_done", "h_field_lose", "h_create", "h_tavern", "h_points",
    # 補新手教學（2026-11-05，PM 盤點）：過了新手期或第一次被截（截殺自保）、簽到、萬寶閣、形象、玉璽碎片、宴客、傳功、坐騎、寶物、
    # 地點變樣與上線邸報、戰記與列傳的分享頁。全是狀態提示（Game._hint_triggers）
    "h_raid_guard", "h_checkin", "h_mall", "h_looks", "h_seal", "h_feast", "h_chuangong", "h_mount", "h_treasure", "h_place",
    "h_tale",
    # 歷練快滿了（2026-11-05，五項屬性的季才有）：這一季從事件得來的屬性到 Config.attributes.v2.event_hint_at
    "h_lilian",
    # 慢慢長出來（Joy 2026-11-25，unfold 包）：體力見底、身上沒有回體丹，萬寶閣有（Joy「很多商城裡面的東西也要教學」）。只對拿到那一本的新角色說；
    # 網頁對有那一本的角色把每一條提示都畫成一張小事卡（web/unfold.js），話換成 SHORT 的一兩句
    "h_pills",
})


# 慢慢長出來那一本的新角色（新人流程 2026-12-23）：框上說話的人不寫「想起師父說過」（新角色沒有師父），改寫這一句；
# 「路上邊走邊看」到了才上框、路上那一頁本來就有折返鈕，不說；「那件大事見分曉了」說的是進來之前就揭曉的事（開季那幾件，
# PlayerState.events_seen 一建角色就有），一選完城門口就跳、看不懂，眼下那一張「大勢」已經寫著下一件大事，不說
NEW_HEAD = "聽人說過"  # 待 joy 潤
NEW_SKIP = frozenset({"h_road", "h_event_reveal"})


# 不看狀態、由事件發生時自己叫 Game._hint 的三條（被名將打發、玉璽碎片的秘密揭開、第一次交友或談話）；其餘都是狀態提示（Game._hint_triggers 看角色此刻的狀態）。
# 排隊的限速只管狀態提示：同一時間最多一條在框上或排著（actions.queue_triggered_hints）；事件型的當場排，不吃限速
EVENT_ONLY = frozenset({"h_snubbed", "h_mandate", "h_bond", "h_drill_done"})
STATE = KNOWN - EVENT_ONLY

# 提示裡可以寫的數字（explain-1）：句子裡寫 {名字}，上框時換成設定裡的值，句子不寫死數字（設定改了，話跟著改）
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def values(content: Content) -> dict[str, str]:
    """{名字} → 設定裡的值。"""
    return {"signature": str(content.config.signature_affinity), "create_first": str(content.config.arts.create_first_xinde or content.config.arts.create_xinde)}


def unknown(content: Content, text: str) -> list[str]:
    """這句話裡不認得的 {名字}（載入時擋，content.validate）。"""
    known = values(content)
    return [name for name in PLACEHOLDER.findall(text) if name not in known]


def fill(content: Content, text: str) -> str:
    """把 {名字} 換成設定裡的值；不認得的照原樣留著（載入時已經擋過）。"""
    known = values(content)
    return PLACEHOLDER.sub(lambda m: known.get(m.group(1), m.group(0)), text)


def defined(content: Content, hint_id: str) -> bool:
    """內容的提示表裡有這一條。每季都要說的句子（開季那一句、再投靠的招呼）不在表裡，所以不記進 hints_seen。"""
    return any(x.id == hint_id for x in content.hints.hints)


def note_for(state: GameState, content: Content, hint_id: str) -> HintNote | None:
    """這一條此刻由誰說、說什麼；說不了（散人碰到沒有散人版的陣營提示、內容沒有這一條）是 None。
    拿到慢慢長出來那一本的新角色改說 short.SHORT 的一兩句（說話的人照舊；說不說得了照舊由原本那幾句決定）。"""
    book = state.player.unfold
    fresh = book is not None and not book.old
    if fresh and hint_id in NEW_SKIP:  # 新角色不說（新人流程 2026-12-23：頭五分鐘連跳五句，排在城門口那封信前面）
        return None
    if fresh and hint_id == "h_mall" and content.config.unfold.gift > 0:  # 辦完第一件託付那張見面禮已經帶去萬寶閣
        return None
    note = _note_for(state, content, hint_id)
    if note is not None and fresh and hint_id in SHORT:
        note.text = SHORT[hint_id]
    if note is not None and fresh and note.speaker == content.hints.head:  # 新角色沒有拜過師父（開場是城門口）：不寫「想起師父說過」
        note.speaker = NEW_HEAD
    return note


def _note_for(state: GameState, content: Content, hint_id: str) -> HintNote | None:
    h = content.hints
    hint = next((x for x in h.hints if x.id == hint_id), None)
    if hint is None:
        return None
    if hint.by == "mentor":
        from tianxia.rules import jianfa  # noqa: PLC0415  rules 很大（content 也 import 這個模組），只在說話時才用

        from tianxia import attrset  # noqa: PLC0415

        if hint.attrs_v2 and attrset.on(content, state.world):  # 五項屬性的季的說法（HintDef.attrs_v2）
            return HintNote(id=hint_id, speaker=h.head, text=fill(content, hint.attrs_v2))
        first = hint.season_one and calendar.season_one_on(state.world, content)  # 第一季才是真的那幾句（HintDef.season_one）
        outing = hint.explore_one and jianfa(content, state.world, "explore_one")  # 出門探索的說法（HintDef.explore_one）
        return HintNote(id=hint_id, speaker=h.head, text=fill(content, hint.explore_one if outing else hint.season_one if first else hint.text))
    faction = state.player.faction
    if faction is not None and faction in hint.texts:
        e = content.tutorial.enlist
        who = e.recruiters.get(faction) if e is not None else None
        name = who.name if who is not None else content.scenario.faction_name(faction, faction)  # 引薦人沒寫（測試內容）用陣營名
        swapped = hint.allied.get(faction) if allied.on(content, state.world) else None  # 豪強分屬兩軍的季另一版（HintDef.allied）
        return HintNote(id=hint_id, speaker=name, text=fill(content, swapped or hint.texts[faction]), by=faction)
    if faction is None and hint.drifter:
        return HintNote(id=hint_id, speaker=h.head, text=fill(content, hint.drifter))
    return None


def queue_note(state: GameState, note: HintNote) -> bool:
    """把一條已經寫好的話排進佇列（提示表以外的：再投靠的招呼）：關了提示、假人不排；同一條已經排著就不再排。排進去回 True。
    這裡不記說過：上框的那一刻才記（show），而且不在提示表裡的（每季都要說的）不記進 hints_seen。"""
    p = state.player
    if p.hints_off or p.bot or any(n.id == note.id for n in p.hint_queue):
        return False
    p.hint_queue.append(note)
    return True


def queue(state: GameState, content: Content, hint_ids: Iterable[str]) -> None:
    """把還沒說過、也還沒排著的排進去（照給的順序）。關了提示、假人都不排；說不了的不排（之後還有機會說）。
    這裡不記說過：提示上框的那一刻才記（show）。"""
    for hint_id in hint_ids:
        if hint_id in state.player.hints_seen:
            continue
        note = note_for(state, content, hint_id)
        if note is not None:
            queue_note(state, note)


def show(state: GameState, content: Content, note: HintNote) -> bool:
    """這一條上框了：記成說過（只記內容提示表裡有的；開季那一句與再投靠的招呼每季都要說，不記）。
    第一次上框回傳 True（呼叫端照這個把說的話記進江湖紀錄）；已經上過框的回傳 False。"""
    if note.shown:
        return False
    note.shown = True
    if defined(content, note.id):
        state.player.hints_seen.add(note.id)
    return True


def defect_clear(p: PlayerState) -> None:
    """叛投 clear 位置的 hints 那一格（core_effects：全部拆包第 32 批；GuideFeature.defection() 登記；原本 defection.clear_progress 那一行逐字搬）：
    舊陣營的引薦人排著還沒說的提示作廢（新手引導計畫三，N7）：換了邊之後由新的引薦人說；師父的（by 是空的）不動。
    p.faction 這時候還是舊陣營（clear_progress 裡還沒改投）。不問開關（原位本來就不看）。"""
    p.hint_queue = [n for n in p.hint_queue if p.faction is None or n.by != p.faction]
