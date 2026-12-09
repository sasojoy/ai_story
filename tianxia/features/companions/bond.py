"""你們之間（交情紀事；Joy 2026-12-09「先做甲+丙」，提案 https://claude.ai/artifact/5vqAasJAGTcoBytVmvrVrh 第三節丙）。

人物記得你替他做過什麼、失約過什麼：託付辦成、作罷、婉拒、沒談成，相求他答應陪你出陣、親自帶路、指點、贈物，各記一筆
（PlayerState.bond_notes，新的在後，一人最多 Config.jianfa.bond_keep 筆）。
- 對話提示多一段【你們之間】：他最近幾筆（bond_prompt）與上一季收成的那一句（past），讓他講得出「上回你替我探的營」。
- 往來紀錄（/api/talk_log）的最上面列這一季的紀事；上一季那一頁列上一季收成的那一句（past）。
- 換季：紀事整本照帶（companions 的 carried；每一筆記著季數），上一季的那一句由 past 現算（辦成幾件、失約幾次、最後辦成的那一件）；
  再早的季在下一次記一筆時丟掉。
只記事實、不改情誼與任何數值。開關 Config.jianfa.bond（同大事託付），關著什麼都不記、提示一個字不變。字待 joy 潤。"""
from __future__ import annotations

from tianxia import calendar, rules
from tianxia.models import Content
from tianxia.state import BondNote, GameState

HEAD = "【你們之間】"
DONE = "替{who}{task}，辦成了。"  # 待 joy 潤
LAPSED = "{who}託你{task}，你沒有去。"  # 待 joy 潤
DECLINED = "{who}託你{task}，你回信推辭了。"  # 待 joy 潤
FAILED = "替{who}{task}，沒有談成。"  # 待 joy 潤
BACKED = "{who}答應陪你出陣。"  # 待 joy 潤
LED = "{who}親自帶你去{place}。"  # 待 joy 潤
TAUGHT = "{who}指點了你一招。"  # 待 joy 潤
GAVE = "{who}送了你{what}。"  # 待 joy 潤
PAST = "上一季你替{who}辦成過 {done} 件事{miss}{last}"  # 待 joy 潤：換季收成的一句
PAST_MISS = "，沒辦成 {n} 件"  # 待 joy 潤
PAST_LAST = "，最後一件是{text}"  # 待 joy 潤
PAST_NONE = "上一季{who}託過你 {n} 件事，一件也沒辦成"  # 待 joy 潤
MISSES = ("lapsed", "declined", "failed")
TAIL = ("（{name}記得這些事。可以在合適的時候自然提起一兩件，像是道謝、抱怨或試探，不要逐條念出來；"
        "沒辦成的事他會放在心上。）\n")


def on(content: Content, world) -> bool:
    return rules.jianfa(content, world, "bond")


def note(state: GameState, content: Content, cid: str, kind: str, text: str) -> None:
    """記一筆（開關關著什麼都不記）。上一季以前的丟掉；這一季的照 bond_keep 丟最舊的。"""
    if not on(content, state.world) or not cid or not text:
        return
    p = state.player
    season = p.season_number
    old = [n for n in p.bond_notes if n.season == season - 1]
    mine = [n for n in p.bond_notes if n.season == season]
    mine.append(BondNote(figure=cid, at=state.world.time, kind=kind, text=text, season=season))
    p.bond_notes = old + mine[-content.config.jianfa.bond_keep:]


def of(state: GameState, cid: str) -> list[BondNote]:
    """這一季他那幾筆（舊的在前）。"""
    season = state.player.season_number
    return [n for n in state.player.bond_notes if n.figure == cid and n.season == season]


def past(state: GameState, content: Content, cid: str) -> str:
    """上一季跟他的收成一句；沒有是空字串。"""
    season = state.player.season_number
    return summary(content, cid, [n for n in state.player.bond_notes if n.figure == cid and n.season == season - 1])


def prompt_lines(state: GameState, content: Content, cid: str, name: str) -> str:
    """對話提示的【你們之間】：他最近 bond_prompt 筆、上一季那一句。開關關著、兩樣都沒有是空字串。"""
    if not on(content, state.world):
        return ""
    keep = content.config.jianfa.bond_prompt
    recent = [n.text.rstrip("。") for n in of(state, cid)[-keep:]] if keep else []
    before = past(state, content, cid)
    if not recent and not before:
        return ""
    facts = []
    if recent:
        facts.append(f"這些日子：{'；'.join(recent)}")
    if before:
        facts.append(before.rstrip("。"))
    return f"{HEAD}{'。'.join(facts)}。{TAIL.format(name=name)}"


def view(state: GameState, content: Content, cid: str) -> dict | None:
    """往來紀錄最上面那一塊：{"notes": [{"stamp", "text", "miss"}]（新的在前）, "past": 上一季那一句}。開關關著是 None。"""
    if not on(content, state.world):
        return None
    w = state.world
    notes = [{"stamp": calendar.stamp_text(n.at, content, w), "text": n.text, "miss": n.kind in MISSES} for n in reversed(of(state, cid))]
    return {"notes": notes, "past": past(state, content, cid)}


def summary(content: Content, cid: str, notes: list[BondNote]) -> str:
    """一位人物一季的紀事收成一句：辦成幾件、失約幾次、最後辦成的那一件；一件也沒辦成只寫失約；都沒有（只有相求那幾種）是空字串。"""
    who = content.characters[cid].name if cid in content.characters else cid
    done = [n for n in notes if n.kind == "done"]
    miss = sum(1 for n in notes if n.kind in MISSES)
    if not done and miss:
        return PAST_NONE.format(who=who, n=miss) + "。"
    if not done:
        return ""
    last = PAST_LAST.format(text=done[-1].text.rstrip("。"))
    return PAST.format(who=who, done=len(done), miss=PAST_MISS.format(n=miss) if miss else "", last=last) + "。"
