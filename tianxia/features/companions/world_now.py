"""人物知道天下事（Joy 2026-12-01「想優化，更凸顯主要核心：大勢、歷史人物的互動、兩者與 AI 的結合」第二步）。

對話提示多一段【天下此刻】：剛過去的那一件大事怎麼收場、眼前要來的那一件、他守的那條線偏向誰、玩家手上那一回章回。
全部照事實算、只讀狀態、不存檔、不擲骰；模型只拿它當談話的背景，數字一個都不給。
開關 Config.figure_life.world_now（預設關）：關著是空字串，送出去的提示一個字都不變。"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from tianxia import chapters, figures, rules, timetable, wins  # 共用規則層
from tianxia.models import Content
from tianxia.state import GameState

HEAD = "【天下此刻】"
SOON = ((0.5, "就在今明"), (2.0, "一兩日內"), (5.0, "數日之內"))
LATER = "再過些時日"
COURT = "朝廷那邊將有大動靜"  # 不在哪一條戰線上的事（朝廷出兵、盧植下獄）
LAST_CHARS = 70  # 上一件大事的公告只取開頭這麼多字（公告全文很長）
TAIL = (
    "（這些是眼前人人都在議論的事。{name}可以站在自己的立場自然談起，不必每句都提；不要預言結果，不要說「大事」「戰線」這種旁觀者的說法。"
    "{name}的生平簡介寫到他後來的戰功與結局，那些此刻都還沒發生：除了上面「剛過去的事」，還沒發生的勝仗、斬獲、官位都不可當成已經發生的事提起，"
    "給玩家的選項裡也不可以。）\n"
)


BIOS = Path(__file__).resolve().parent / "content" / "now_bios.json"  # 包自己讀：人物「此時的處境」照時刻表走到哪分幾段


@lru_cache(maxsize=1)
def _bios() -> dict:
    return json.loads(BIOS.read_text(encoding="utf-8")).get("bios", {})


def bio(state: GameState, content: Content, cid: str) -> str:
    """他此刻的處境（治未卜先知：人物表的 situation 寫的是他這一季的一生，剛出兵就會說出後來的戰功）。
    照時刻表走到哪挑一段：第一段「until 那一件還沒發生」的；都發生了用最後一段。這一位沒寫、開關關著是空字串（照舊用 situation）。
    每一段只寫到那時候為止人人知道的事，不寫那一件的結果（結果在這一季可能跟史書不一樣）。"""
    if not on(content):
        return ""
    for stage in _bios().get(cid, []):
        until = stage.get("until")
        if not until or until not in state.world.timeline:
            return stage["text"]
    return ""


LENT = "（{name}把這番話聽進去了：{where}那一場，算你出了一分力。）"  # 待 joy 潤


def lend(state: GameState, content: Content, cid: str) -> list[str]:
    """交談時為眼前的大事出力（Joy 2026-12-01 提案乙第二件）：這一輪勸他的話記成了心意（一人一天一筆，stances.hear 把關），
    他又是你這一軍的人、他守的那條線上還有一件章回推得動的大事（擲骰的或決戰）——替你這一軍在那一件上加 world_now_weight 的份量。
    走的是章回同一本帳（WorldState.chapter_weights），所以照舊在 chapter_roll_cap、chapter_edge_cap 之內、越多越慢。
    開關關著、章回關著、對不上是空的。回紀錄多的那一句。"""
    w, p = state.world, state.player
    amount = content.config.figure_life.world_now_weight
    fid = figures.of_character(content, cid)
    if not on(content) or not chapters.on(content, w) or fid is None or amount <= 0:
        return []
    side = content.figures[fid].faction
    mine = wins.lean_of(p, content) or p.faction
    front = figures.line_of(state, content, fid)
    nxt = timetable.next_event_on(state, content, front) if front else None
    if side != mine or nxt is None or not (nxt.kind == "showdown" or nxt.roll_side is not None):
        return []
    book = w.chapter_weights.setdefault(nxt.id, {})
    book[side] = book.get(side, 0.0) + amount
    chapters.credit(w, content, nxt.id, side, p.name, amount)  # 大事點名（beat_names 開著才記）
    return [LENT.format(name=content.figures[fid].name, where=_region(content, front) or "眼前")]


def on(content: Content) -> bool:
    return bool(content.config.figure_life.enabled and content.config.figure_life.world_now and content.timetable)


def _soon(days: float) -> str:
    return next((word for limit, word in SOON if days <= limit), LATER)


def _region(content: Content, front: str | None) -> str:
    """這條戰線叫什麼（大勢線的名字：潁川汝南、南陽、冀州）。同一條線上有好幾個大區（冀州線有幽州、冀州），不拿大區的名字。"""
    return next((t.name for t in content.scenario.trends if front and t.id == front), "")


def _lean(state: GameState, content: Content, fid: str) -> str:
    """他守的那條線此刻偏向誰，一句話；沒有戰線、陣營在那條線上沒有目標是空的。門檻同心事（figure_life.lean）。"""
    fig = content.figures[fid]
    front = figures.line_of(state, content, fid)
    faction = content.scenario.find_faction(fig.faction)
    goal = faction.goals.get(front, 0) if faction is not None and front is not None else 0
    where = _region(content, front)
    if not goal or not where:
        return ""
    line = front if rules.trend_shown(content, state.world, front) else "huangjin"
    lean = (rules.trend_value(state, content, line) - 50) * goal
    edge = content.config.figure_life.lean
    words = "己方佔著上風" if lean >= edge else "對頭佔著上風" if lean <= -edge else "兩邊相持不下"
    return f"{where}一帶{words}"


def prompt_lines(state: GameState, content: Content, cid: str) -> str:
    if not on(content) or cid not in content.characters:
        return ""
    name = content.characters[cid].name
    w = state.world
    facts: list[str] = []
    done = [(r.time, e) for e in timetable.events(w, content) if (r := w.timeline.get(e.id)) is not None and r.text]
    if done:
        _, last = max(done, key=lambda pair: pair[0])
        text = w.timeline[last.id].text.replace("\n", "")
        facts.append(f"剛過去的事：「{last.title}」——{text[:LAST_CHARS]}{'……' if len(text) > LAST_CHARS else ''}")
    fid = figures.of_character(content, cid)
    mine = figures.line_of(state, content, fid) if fid is not None else None
    # 先說他自己守的那一帶要來的事，再說天下最近的那一件（同一件只說一次）
    coming = [e for e in ((timetable.next_event_on(state, content, mine) if mine else None), timetable.next_event(state, content)) if e is not None]
    told: list[str] = []
    for nxt in coming:
        if nxt.kind == "finale" or nxt.id in told:
            continue
        told.append(nxt.id)
        days = (timetable.when(state, content, nxt) - w.time) / 86400
        near = mine is not None and nxt.front == mine
        # 還沒發生的事不寫標題：標題多半就是史書上的結果（「波才大敗朱儁」「張角病逝」），人物不該未卜先知
        where = _region(content, nxt.front)
        what = (f"{where}一帶兩軍就要決戰" if nxt.kind == "showdown" else f"{where}一帶局勢將有大變") if where else COURT
        facts.append(f"{'眼前要來的事' if len(told) == 1 else '另外'}：{_soon(days)}，{what}{f'（就在{name}守的這一帶）' if near else ''}")
    if fid is not None:
        lean = _lean(state, content, fid)
        if lean:
            facts.append(f"{name}眼裡的戰局：{lean}")
    found = chapters.current(state, content)
    if found is not None and found[0].chapter is not None:
        line, progress = found
        doing = "已經辦成了他那一份" if progress.stage == chapters.WAIT else "正在奔走"
        facts.append(f"玩家近來為「{line.title}」這件事{doing}")
    if not facts:
        return ""
    return f"{HEAD}{'；'.join(facts)}。{TAIL.format(name=name)}"
