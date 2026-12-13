"""探索碰上的事選完之後的「後續」（Joy 2026-12-12「劇情有後續的話 有時候玩家懶惰不會看完全文，我們應該劇情顯示完畢後，跳顯小視窗
（或其他更好的方法），簡短描述情況跟後續要幹嘛」）。

開關 `Config.jianfa.explore_followup`（config.json 那一層關、week7 與 season21 開；照 rules.jianfa 也要這一季有減法季的章）。
只認探索端出來的那一則（`PlayerState.outing_event`，同 `explore_actions.event_exp`），在事件機制 event_done 的 explore 那一格裡、
給經驗之前叫。選了哪一顆照這一下的江湖紀錄草稿（`ctx._draft` 藏起來的「▸ 選項」那一行）認；認不出來（隨口應對）就看整則事件。

後續只有三種，都是內容裡已經寫好的路，這裡只把它說出來：
1. 選項立了旗標、別的事件要這個旗標才會出現（`flags_all`）：寫那一則在哪裡、做什麼時會碰上。
2. 結識了人物（「結識:X」）：寫他此刻在哪，到那裡交友就見得到。
3. 在地方上留了痕跡、這一處有痕跡夠了才出現的事（`marks_min`）：寫這一處記了幾回、還差多少會起變化。
畫面認那一行開頭的 `MARK`（web/explore.js 的 FOLLOW_MARK 同一個字），在結果底下另外跳一張「後續」小卡；江湖紀錄裡就是一行字。
存檔一格都不多。
"""
from __future__ import annotations

from tianxia import figure_life  # 共用規則層（人物此刻在哪）
from tianxia import precise  # 共用規則層（結識的旗標字頭）
from tianxia.models import Event
from tianxia.rules import jianfa

MARK = "後續："  # 畫面認這個開頭（web/explore.js FOLLOW_MARK）
CHOSE = "▸ "  # event_check.resolve_choice 寫、藏起來的那一行的開頭

ACT_WORD = {"explore": "探索", "socialize": "交友", "train": "出陣"}

FLAG_NEXT = MARK + "之後{where}{act}時，會碰上【{title}】。"
MEET_NEXT = MARK + "你認得{name}了。之後到{place}交友，就見得到{name}。"
MEET_AWAY = MARK + "你認得{name}了。{name}此刻不在任何一處，等有了消息，到那裡交友就見得到。"
MARK_NEXT = MARK + "{place}的人記下了這件事（{n}／{need}）。再有人這樣做下去，這裡會起變化。"


def on(ctx) -> bool:
    return jianfa(ctx.content, ctx.state.world, "explore_followup")


def _chosen(ctx, event: Event):
    """這一下選的那一顆：草稿裡藏起來的「▸ 選項」那一行對回事件的選項；認不出來是 None。"""
    draft = ctx._draft
    said = [msg for msg, shown in (draft.rewrites if draft is not None else []) if shown is None and msg.startswith(CHOSE)]
    if not said:
        return None
    text = said[-1][len(CHOSE):]
    return next((ch for ch in event.choices if ch.text == text), None)


def _effects(event: Event, choice, success: bool):
    if choice is not None:
        picked = choice.effect if success or choice.fail_effect is None else choice.fail_effect
        return [picked] if picked is not None else []
    out = [e for ch in event.choices for e in (ch.effect, ch.fail_effect) if e is not None]
    if event.free_text is not None:
        out += [e for e in (event.free_text.effect, event.free_text.fail_effect) if e is not None]
    return out


def _place_names(content, locs: list[str]) -> str:
    return "、".join(content.locations[x].name for x in locs[:2] if x in content.locations)


def _where(content, event: Event) -> str:
    if event.locations:
        names = _place_names(content, event.locations)
        return f"到{names}" if names else ""
    if event.tags:
        return f"在{'、'.join(event.tags[:2])}一帶"
    return "在各地"


def _flag_lines(ctx, event: Event, flags: set[str]) -> list[str]:
    s, c = ctx.state, ctx.content
    have = set(s.player.flags)
    out = []
    for flag in sorted(flags):
        if flag not in have or flag.startswith(precise.MEET_FLAG):
            continue
        for other in c.events.values():
            cond = other.condition
            if other.id == event.id or flag not in cond.flags_all or not other.actions:
                continue
            if not set(cond.flags_all) <= have or have & set(cond.flags_none):
                continue
            act = next((ACT_WORD[a] for a in other.actions if a in ACT_WORD), "")
            if not act:
                continue
            out.append(FLAG_NEXT.format(where=_where(c, other), act=act, title=other.title))
            break
    return out


def _meet_lines(ctx, flags: set[str]) -> list[str]:
    s, c = ctx.state, ctx.content
    out = []
    for flag in sorted(flags):
        if not flag.startswith(precise.MEET_FLAG) or flag not in s.player.flags:
            continue
        cid = flag[len(precise.MEET_FLAG):]
        ch = c.characters.get(cid)
        if ch is None:
            continue
        loc = figure_life.where(s, c, cid)
        if loc and loc in c.locations:
            out.append(MEET_NEXT.format(name=ch.name, place=c.locations[loc].name))
        else:
            out.append(MEET_AWAY.format(name=ch.name))
    return out


def _mark_lines(ctx, keys: set[str]) -> list[str]:
    s, c = ctx.state, ctx.content
    out = []
    for key in sorted(keys):
        need = min((ev.condition.marks_min[key] for ev in c.events.values() if key in ev.condition.marks_min), default=0)
        if need <= 0:
            continue
        n = s.world.marks.get(key, 0)
        if n >= need:
            continue
        loc = key.split(":", 1)[0]
        place = c.locations[loc].name if loc in c.locations else ""
        if place:
            out.append(MARK_NEXT.format(place=place, n=n, need=need))
    return out


def hint(ctx, event_id: str, success: bool) -> list[str]:
    """event_done 的 explore 那一格（給經驗之前）：這一則探索碰上的事有後續就寫一行「後續：…」，最多兩行；沒有就是空的。"""
    s, c = ctx.state, ctx.content
    if not event_id or s.player.outing_event != event_id or not on(ctx):
        return []
    event = c.events.get(event_id)
    if event is None:
        return []
    effects = _effects(event, _chosen(ctx, event), success)
    if any(e.next_event or e.story for e in effects):  # 馬上接著演的（下一則、一條線）自己會端出來，不另說
        return []
    flags = {f for e in effects for f in e.flags_add}
    marks = {k for e in effects for k in e.marks}
    lines = _flag_lines(ctx, event, flags) + _meet_lines(ctx, flags) + _mark_lines(ctx, marks)
    return lines[:2]
