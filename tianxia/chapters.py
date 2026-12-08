"""章回主線（企劃者 2026-10-29 選丙「每個陣營一條章回主線」，同日「四個都同意」；設計稿 /mnt/project-files/plan/章回主線/）。

這一季時刻表上的大事就是章回：每一件大事之前，你那一方派你做一回事。一回是一條線（storyline，kind「章回」、StoryDef.chapter），
內容寫在 content/storylines.json 與 content/events/chapter_*.json（產生器 scripts/story/gen_chapters.py）。

- 開：投靠了那一方、前面那幾回（ChapterSpec.after）做完或收了、要等的大事（after_beat）結算了、自己這一回的大事（beat）還沒結算，
  同步時就開（一條線包的 storyline.chapter_tick：開與收叫一條線的 start、finish，全部拆包第 40 批從這裡的 tick 整段搬過去；這一份收進
  共用規則層，不 import 一條線包）。中途投靠的人從那一方此刻的那一回開始：大事已經結算的那幾回不開。
- 做成：走進最後一段 wait（task「chapter_beat」）那一刻（after）。記一筆貢獻（chapter_contribution）、
  替推的那一方加份量（WorldState.chapter_weights，帶著 sway_marks 的記號另加）、做成的人數 +1（chapter_done，章回卡寫）。
- 收：beat 結算了，wait 那一段的 task 成立，照結果記一個記號（「果成」「果不成」「果guan」「果huang」）往結局走；
  還沒做成的收成 missed（不能補做：歷史已經發生了，企劃者 10-29 同意）。換了陣營，手上那一回作罷（不寫傳）。
- 改歷史：擲骰的大事（timetable.roll_chance）照兩方的份量加一個修正，最多 chapter_roll_cap（±0.15），跟伏筆、軍令合計仍夾 ±0.20；
  決戰（world._claim_showdown）照份量挪開打的起點，最多 chapter_edge_cap 點。份量照開根號：20 人跟 200 人的服都推得動。

規則掛在 Config.jianfa.chapters（rules.jianfa），也要 storylines 開著。只讀時鐘 state.world.time。

共用規則層（全部拆包第 40 批收進 registry.SHARED）：不 import 功能包（一條線的 active、current、here、doable 讀底座 story_base）。
改這一份 scripts/test_for.py 只挑自己檔名的 tests/core/test_chapters.py＋煙霧＋邊界（收進來之前也只挑到它）；本週卡讀它（weekcard），weekcard.py
說明「另外跑」那一串與一條線包的 tianxia/features/story/tests/ 也跑。
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from . import calendar, deeds, story_base, wins
from .characters import name_key
from .rules import jianfa
from .state import CouncilPlan

if TYPE_CHECKING:
    from .models import Content, StoryDef, TimetableEvent
    from .state import GameState, StoryProgress, WorldState
    from .world_state import WorldStateStore

KIND = "章回"
WAIT = "wait"  # 每一回最後一段的 id：走進來就是做成了，等大事結算
TASK = "chapter_beat"
MISSED = "missed"  # 大事結算了還沒做成的那個結局 id
LEFT = "作罷"  # 換了陣營：手上那一回收成這個（不寫傳、不跳卡）
DONE = "做成"  # 做成那一刻記的記號（只記一次）
DONE_LINE = "✦ 第{no}回「{title}」做成了：替{side}記了一功。{beat}結算時見分曉。"
DEED = "{name}在{where}做成了第{no}回「{title}」。"  # 世界記事的那一句
NUMERALS = "一二三四五六七八九十"


def on(content: Content, world: WorldState | None) -> bool:
    return jianfa(content, world, "chapters") and jianfa(content, world, "storylines")


def numeral(no: int) -> str:
    return NUMERALS[no - 1] if 1 <= no <= len(NUMERALS) else str(no)


def lines(content: Content, side: str | None = None) -> list[StoryDef]:
    """內容裡的章回（照 side 篩），照第幾回排。"""
    out = [d for d in content.storylines.values() if d.chapter is not None and (side is None or d.chapter.side == side)]
    return sorted(out, key=lambda d: (d.chapter.side, d.chapter.no))


def _resolved(world: WorldState, event_id: str | None) -> bool:
    return event_id is not None and event_id in world.timeline


def outcome_mark(key: str) -> str:
    """結算的結果鍵換成記號：擲骰的「成」「不成」→「果成」「果不成」；決戰「guan:大勝」→「果guan」；有版本的（「甲:成」）去掉版本。"""
    parts = key.split(":")
    if parts[0] in ("guan", "huang"):
        return f"果{parts[0]}"
    if len(parts) >= 2 and parts[1] in ("guan", "huang"):
        return f"果{parts[1]}"
    return f"果{parts[-1]}"


def _settled(progress: StoryProgress, ending: str | None) -> bool:
    return ending is not None or progress.marks.get(DONE, 0) > 0


def _ready(state: GameState, content: Content, line: StoryDef) -> bool:
    spec, p, w = line.chapter, state.player, state.world
    if line.id in p.storylines or _resolved(w, spec.beat):
        return False
    if spec.after_beat is not None and not _resolved(w, spec.after_beat):
        return False
    for before in spec.after:
        pr = p.storylines.get(before)
        if pr is None:
            # 前一回沒開過：只有它的大事已經結算了（中途投靠、錯過了開的時候）才不擋
            prev = content.storylines.get(before)
            if prev is None or prev.chapter is None or not _resolved(w, prev.chapter.beat):
                return False
        elif not _settled(pr, pr.ending):
            return False
    return True


def weight(line: StoryDef, progress: StoryProgress) -> float:
    """這一個人做成這一回的份量：1 加上帶著的記號各自另加的（ChapterSpec.sway_marks），最低 0。"""
    extra = sum(v for k, v in line.chapter.sway_marks.items() if progress.marks.get(k, 0) > 0)
    return max(0.0, 1.0 + extra)


def sway_side(state: GameState, content: Content, line: StoryDef) -> str | None:
    """做成這一回推哪一軍：帶著 side_marks 的記號照那一軍（豪強賣給誰）；再來照內容寫的 sway；豪強照此刻幫的那一軍；都沒有是 None（不推）。"""
    progress = state.player.storylines.get(line.id)
    if progress is not None:
        for mark, side in line.chapter.side_marks.items():
            if progress.marks.get(mark, 0) > 0:
                return side
    return line.chapter.sway or wins.lean_of(state.player, content)


def after(state: GameState, content: Content) -> list[str]:
    """storyline.tick 之後：剛走進 wait 的那一回記成做成（只一次）。回江湖紀錄要寫的話；世界的帳改了的話呼叫端要存共用的季。"""
    if not on(content, state.world):
        return []
    p, w = state.player, state.world
    msgs: list[str] = []
    for progress in story_base.active(state):
        line = story_base.definition(content, progress)
        if line is None or line.chapter is None or progress.stage != WAIT or progress.marks.get(DONE, 0) > 0:
            continue
        progress.marks[DONE] = 1
        spec = line.chapter
        side = sway_side(state, content, line)
        if side is not None:
            book = w.chapter_weights.setdefault(spec.beat, {})
            book[side] = book.get(side, 0.0) + weight(line, progress)
            credit(w, content, spec.beat, side, p.name, weight(line, progress))
        w.chapter_done[line.id] = w.chapter_done.get(line.id, 0) + 1
        _tally(w, spec, progress)
        _appoint(state, spec, progress, side or p.faction, name_key(p.name))
        points = content.config.jianfa.chapter_contribution
        wins.credit(p, content, w, calendar.point(w.time, content, w).week, points, side=side)
        beat = _beat_title(content, spec.beat)
        place = _last_place(line)  # 世界記事（「世界活起來」讀）：誰、在哪、替哪一方做成了哪一回
        where = content.locations[place].name if place in content.locations else ""
        deeds.record(state, content, "chapter", DEED.format(name=p.name, where=where, no=numeral(spec.no), title=line.title),
                     place=place, actors=[p.name], side=side or p.faction)
        msgs.append(DONE_LINE.format(no=numeral(spec.no), title=line.title, side=_side_name(content, side or p.faction or ""), beat=beat))
    return msgs


def _last_place(line: StoryDef) -> str | None:
    """這一回最後一幕做在哪（wait 前面那一段的第一個地點）；都沒寫地點是 None。"""
    for stage in reversed(line.stages):
        if stage.id != WAIT and stage.where.locations:
            return stage.where.locations[0]
    return None


def _beat_task(state: GameState, content: Content, world: WorldStateStore, progress: StoryProgress, stage) -> bool:
    """wait 那一段：這一回的大事結算了就成立，順手記下結果的記號（結局照它分）。"""
    line = story_base.definition(content, progress)
    if line is None or line.chapter is None:
        return False
    result = state.world.timeline.get(line.chapter.beat)
    if result is None:
        return False
    progress.marks[outcome_mark(result.key)] = 1
    return True


story_base.TASKS[TASK] = _beat_task


# ── 章回抉擇改版（Joy 2026-12-04 選「照這份,先做第二回兩邊」）────────────────

COUNCIL = "議"  # 在這一回接的那一場軍議上開過口
COUNCIL_ROAD = "議{road}"  # 主張的是哪一路（記號不帶冒號：段落的 {?線.記號:…} 用冒號分）
COUNCIL_ADOPTED = "議採"  # 議事錄點了你的名


WORLD = "世."  # 記號的鍵寫「世.<旗標>」讀全服的旗標；寫「<線 id>:<記號>」讀那一回的記號（第三批）
END = "結."  # 「結.<結局 id>」：這一回收在那一個結局（季末那一頁用）


def _mark(state: GameState | None, progress: StoryProgress | None, key: str) -> int:
    """一個記號的數：「結.<結局>」看這一回收在哪、「世.<旗標>」看全服旗標（有是 1）、「<線 id>:<記號>」看那一回、其餘看這一回。"""
    if key.startswith(END):
        return int(progress is not None and progress.ending == key[len(END):])
    if key.startswith(WORLD):
        return int(state is not None and key[len(WORLD):] in state.world.flags)
    if ":" in key:
        line_id, mark = key.split(":", 1)
        other = state.player.storylines.get(line_id) if state is not None else None
        return _mark(None, other, mark) if other is not None else 0
    return progress.marks.get(key, 0) if progress is not None else 0


def _has(progress: StoryProgress | None, marks: dict[str, int], state: GameState | None = None) -> bool:
    """記號都對得上：值是 0 的要「沒有」，其餘要至少到那個數。"""
    return all((_mark(state, progress, k) >= v) if v > 0 else _mark(state, progress, k) <= 0 for k, v in marks.items())


def _tally(w: WorldState, spec, progress: StoryProgress) -> None:
    """做成這一回：帶著的記號照 tally_marks 加進全服那一行（正的往「多」推）。"""
    amount = sum(v for k, v in spec.tally_marks.items() if progress.marks.get(k, 0) > 0)
    if amount:
        w.chapter_tally[spec.beat] = w.chapter_tally.get(spec.beat, 0.0) + amount


def role_of(spec, progress: StoryProgress, state: GameState | None = None) -> str:
    """帶著的記號換成那一件決戰的職位（BattleTuning.roles 的鍵）：照 role_marks 寫的順序第一個；沒有是空字串。
    鍵可以讀前幾回（「<線 id>:<記號>」）；職位寫空字串是「主將不點你」（第五回求情准了），排在前面就擋掉後面的。"""
    return next((role for mark, role in spec.role_marks.items() if _mark(state, progress, mark) > 0), "")


def _appoint(state: GameState, spec, progress: StoryProgress, side: str | None, key: str) -> None:
    """做成這一回：主將照你在這一回做的事點你當那一個職位（寫進 WorldState.council 那一邊的 roles；軍議已經點過你的照軍議，不蓋掉）。"""
    w = state.world
    role = role_of(spec, progress, state)
    if not role or side not in ("guan", "huang"):
        return
    plan = w.council.setdefault(spec.beat, {}).setdefault(side, CouncilPlan())
    plan.roles.setdefault(key, role)


def council_marks(state: GameState, content: Content) -> None:
    """手上還沒做成的章回接了軍議（ChapterSpec.council）：你在那一場會上開過口，就把「議」「議<路>」（點了名再加「議採」）
    記成這一回的記號，後面幾幕的選項照它變。每次同步叫（一條線包的 chapter_tick），記過的不再動。"""
    if not on(content, state.world) or state.world.junyi is None:
        return
    key = name_key(state.player.name)
    for progress in story_base.active(state):
        line = story_base.definition(content, progress)
        if line is None or line.chapter is None or line.chapter.council is None or progress.marks.get(COUNCIL, 0) > 0:
            continue
        side = state.player.faction or ""
        seat = state.world.junyi.seats.get(f"{line.chapter.council}|{side}")
        said = seat.said.get(key) if seat is not None else None
        if not said:
            continue
        progress.marks[COUNCIL] = 1
        if said[0]:
            progress.marks[COUNCIL_ROAD.format(road=said[0])] = 1
        if key in seat.adopted:
            progress.marks[COUNCIL_ADOPTED] = 1


def aftermath_of(content: Content, beat: str):
    """這件大事的全服那一行（第一個寫了 aftermath 的章回）；沒有是 None。"""
    return next((d.chapter.aftermath for d in lines(content) if d.chapter.beat == beat and d.chapter.aftermath is not None), None)


def aftermath_band(w: WorldState, content: Content, beat: str, key: str) -> int | None:
    """全服那一行落在第幾段（0 少、1 中、2 多）：起點照結果鍵的開頭，兩邊的記號合計每滿 chapter_tally_step 推一段。沒有這一行是 None。"""
    spec = aftermath_of(content, beat)
    if spec is None:
        return None
    parts = key.split(":")  # 有版本的大事（宛城「甲:guan:大勝」）：版本拿掉再比
    side_at = next((i for i, part in enumerate(parts) if part in ("guan", "huang")), 0)
    bare = ":".join(parts[side_at:])
    start = next((v for k, v in spec.start.items() if bare.startswith(k)), 1)
    step = content.config.jianfa.chapter_tally_step
    tally = w.chapter_tally.get(beat, 0.0)
    shift = int(tally / step) if tally >= 0 else -int(-tally / step)
    return max(0, min(2, start + shift))


def settle_aftermath(w: WorldState, content: Content, beat: str, key: str) -> str:
    """大事結算那一刻（timetable.resolve）：定全服那一行落在哪一段、立那一段的全服旗標，回公告要接的那一句。關著、沒有這一行是空的。"""
    if not on(content, w):
        return ""
    band = aftermath_band(w, content, beat, key)
    if band is None:
        return ""
    spec = aftermath_of(content, beat)
    w.flags.add(spec.flags[band])
    return spec.lines[band]


def battle_view(state: GameState, content: Content, progress: StoryProgress, line: StoryDef) -> dict | None:
    """此役卡（章回收在一個結局那一張「此事已了」上面多的一塊）：{beat, result, aftermath, because, role, teaser}。
    結果是那一件大事公告的頭一句；because 是記號對得上的最多 3 句；role 是主將點你的職位名字（沒有是空的）。沒做成（missed）、不是章回是 None。"""
    from . import timetable  # noqa: PLC0415

    spec = line.chapter
    if spec is None or progress.ending is None or progress.ending == MISSED or progress.marks.get(DONE, 0) <= 0:
        return None
    w = state.world
    result = w.timeline.get(spec.beat)
    event = timetable.find(content, spec.beat)
    after = aftermath_of(content, spec.beat)
    band = next((i for i, f in enumerate(after.flags) if f in w.flags), None) if after is not None else None
    plan = w.council.get(spec.beat, {}).get(state.player.faction or "")
    role = plan.roles.get(name_key(state.player.name), "") if plan is not None else ""
    return {
        "beat": event.title if event is not None else spec.beat,
        "result": _result_text(content, result.key) if result is not None else "",
        "aftermath": after.lines[band] if band is not None else "",
        "because": [b.text for b in spec.because if _has(progress, b.when, state)][:3],
        "role": content.config.battle.roles.get(role, ""),
        "teaser": next((t.text for t in spec.teaser if _has(progress, t.when, state)), ""),
    }


# ── 季末「這一季的章回」與「他們後來」（第三批，設計稿 v1 畫面草圖右邊那一張；江湖錄「奇遇」最上面）──

SAGA_HEAD = "{side}・{all}回做了{n}回"  # 待 joy 潤：季末那一頁
SAGA_ON = "還在做。"  # 待 joy 潤
SAGA_MISSED = "沒趕上。"  # 待 joy 潤


def saga(state: GameState, content: Content) -> dict | None:
    """這一季你那一方的章回，一回一句（ChapterSpec.recap，沒寫照結局標題）；寫了 later 的那一回收了，多一段「他們後來」。
    還沒開過任何一回是 None。只讀這一季的線（換季清掉了就沒有）。"""
    if not on(content, state.world):
        return None
    side = state.player.faction or ""
    mine = lines(content, side)
    rows, done, later = [], 0, []
    for line in mine:
        progress = state.player.storylines.get(line.id)
        if progress is None:
            continue
        spec = line.chapter
        if progress.ending is None:
            text = SAGA_ON
        elif progress.ending in (MISSED, LEFT):
            text = SAGA_MISSED
        else:
            done += 1
            end = line.ending(progress.ending)
            text = next((r.text for r in spec.recap if _has(progress, r.when, state)), end.title if end is not None else "")
        rows.append({"no": numeral(spec.no), "title": line.title, "text": text})
        if progress.ending is not None and spec.later:
            for ways in spec.later.values():
                pick = next((r.text for r in ways if _has(progress, r.when, state)), "")
                if pick:
                    later.append(pick)
    if not rows:
        return None
    return {"head": SAGA_HEAD.format(side=_side_name(content, side), all=numeral(len(mine)), n=numeral(done) if done else "零"),
            "rows": rows, "later": later}


def _result_text(content: Content, key: str) -> str:
    """結果鍵寫成一句：決戰「官軍大勝」、擲骰的「成」「不成」照原本的鍵（章回的結局段落自己寫是怎麼回事）。"""
    parts = key.split(":")
    for i, part in enumerate(parts):
        if part in ("guan", "huang") and i + 1 < len(parts):
            return _side_name(content, part) + parts[i + 1]
    return ""


# ── 點名 ──────────────────────────────────────────────────

CREDIT = "此役{side}奔走最力者：{names}。"  # 待 joy 潤：大事公告後面那一句
SEASON = "這一季為天下奔走最力者：{names}。"  # 待 joy 潤：季末公告後面那一句
_SEP = "|"


def credit(w: WorldState, content: Content, beat: str, side: str, name: str, amount: float) -> None:
    """替 beat 這一件出了力記一筆名字（做成一回、交談出力都叫）。開關 figure_life.beat_names 關著不記。"""
    if not content.config.figure_life.beat_names or amount <= 0:
        return
    book = w.beat_credit.setdefault(beat, {})
    key = f"{side}{_SEP}{name}"
    book[key] = book.get(key, 0.0) + amount


def _top(content: Content, book: dict[str, float]) -> str:
    """份量最多的幾位，頓號隔開；同分照記帳先後。"""
    rows = sorted(book.items(), key=lambda kv: -kv[1])[:content.config.figure_life.beat_names_top]
    return "、".join(name for name, _ in rows)


def credit_line(w: WorldState, content: Content, event_id: str, winner: str | None) -> str:
    """大事公告後面點名的那一句：贏的那一方出力最多的幾位。關著、沒有贏家、那一方沒人出力是空的。"""
    if not content.config.figure_life.beat_names or winner is None:
        return ""
    book = {k.split(_SEP, 1)[1]: v for k, v in w.beat_credit.get(event_id, {}).items() if k.split(_SEP, 1)[0] == winner}
    return CREDIT.format(side=_side_name(content, winner), names=_top(content, book)) if book else ""


def season_names(w: WorldState, content: Content) -> str:
    """季末史書點名的那一句：這一季各件大事合計出力最多的幾位（不分陣營）。關著、沒人是空的。"""
    if not content.config.figure_life.beat_names:
        return ""
    total: dict[str, float] = {}
    for book in w.beat_credit.values():
        for key, v in book.items():
            name = key.split(_SEP, 1)[1]
            total[name] = total.get(name, 0.0) + v
    return SEASON.format(names=_top(content, total)) if total else ""


# ── 改歷史 ────────────────────────────────────────────────

def share(content: Content, amount: float) -> float:
    """份量換成推到上限的幾成：√n ÷（√n＋√half_at），0 是 0、half_at 是一半，越多越慢。"""
    if amount <= 0:
        return 0.0
    root = math.sqrt(amount)
    return root / (root + math.sqrt(content.config.jianfa.chapter_half_at))


def roll_mod(world: WorldState, content: Content, event: TimetableEvent) -> float:
    """擲骰的大事：章回替 roll_side 那一方加的修正（另一方做成的扣回去），在 ±chapter_roll_cap 之內。沒有份量是 0。"""
    book = world.chapter_weights.get(event.id)
    if not book or event.roll_side is None:
        return 0.0
    other = "huang" if event.roll_side == "guan" else "guan"
    cap = content.config.jianfa.chapter_roll_cap
    return cap * (share(content, book.get(event.roll_side, 0.0)) - share(content, book.get(other, 0.0)))


def showdown_edge(world: WorldState, content: Content, event_id: str) -> int:
    """決戰：開打的起點往官軍挪幾點（負的是往黃巾），在 ±chapter_edge_cap 之內。起點以官軍為正向（battle_instance.start_from_front）。"""
    book = world.chapter_weights.get(event_id)
    if not book:
        return 0
    cap = content.config.jianfa.chapter_edge_cap
    return round(cap * (share(content, book.get("guan", 0.0)) - share(content, book.get("huang", 0.0))))


# ── 畫面 ──────────────────────────────────────────────────

SWAY_ROLL = "{side}已有 {n} 人做完這一回：{beat}往{lean}倒 {pct}%"
SWAY_EDGE = "{side}已有 {n} 人做完這一回：{beat}開打時{lean}佔先 {pts}"
SWAY_NONE = "{side}已有 {n} 人做完這一回"  # 還推不動、或兩邊打平
WAITING = "這一回你做完了，等{beat}結算"
ON_SCENE = "眼前這一幕：{title}"  # 那一段的事件端出來了（還沒按完）


def _side_name(content: Content, side: str) -> str:
    from .rules import STANCE_NAMES  # noqa: PLC0415

    if side in STANCE_NAMES:
        return STANCE_NAMES[side]
    f = next((f for f in content.scenario.factions if f.id == side), None)
    return f.name if f is not None else side


def _event(content: Content, event_id: str) -> TimetableEvent | None:
    from . import timetable  # noqa: PLC0415  timetable 在函式裡 import 章回（roll_chance）

    return timetable.find(content, event_id)


def _beat_title(content: Content, event_id: str) -> str:
    event = _event(content, event_id)
    return event.title if event is not None else event_id


def sway_line(state: GameState, content: Content, line: StoryDef) -> str:
    """章回卡那一行：這一方做完的人數與此刻替那一件大事推了多少（看的人這一方的角度）。"""
    w, spec = state.world, line.chapter
    side = sway_side(state, content, line) or spec.side
    n = w.chapter_done.get(line.id, 0)
    name = _side_name(content, spec.side)
    event = _event(content, spec.beat)
    if event is None or n == 0:
        return SWAY_NONE.format(side=name, n=n)
    if event.kind == "showdown":
        pts = showdown_edge(w, content, event.id)
        mine = pts if side == "guan" else -pts
        if mine <= 0:
            return SWAY_NONE.format(side=name, n=n)
        return SWAY_EDGE.format(side=name, n=n, beat=event.title, lean=_side_name(content, side), pts=mine)
    mod = roll_mod(w, content, event)
    mine = mod if side == event.roll_side else -mod
    pct = round(mine * 100)
    if pct <= 0:
        return SWAY_NONE.format(side=name, n=n)
    return SWAY_ROLL.format(side=name, n=n, beat=event.title, lean=_side_name(content, side), pct=pct)


def current(state: GameState, content: Content) -> tuple[StoryDef, StoryProgress] | None:
    """江湖頁最上面那一回：手上還沒收的章回裡，大事最早結算的那一回（還沒做成的先）。沒有是 None。"""
    if not on(content, state.world):
        return None
    from . import timetable  # noqa: PLC0415

    best = None
    for progress in story_base.active(state):
        line = story_base.definition(content, progress)
        if line is None or line.chapter is None:
            continue
        event = timetable.find(content, line.chapter.beat)
        at = timetable.when_in(state.world, content, event) if event is not None else math.inf
        key = (progress.stage == WAIT, at, line.chapter.no)
        if best is None or key < best[0]:
            best = (key, line, progress)
    return None if best is None else (best[1], best[2])


def card(state: GameState, content: Content, stamp, place, live=None) -> dict | None:
    """章回卡（main.week_card.chapter）：{line, no, title, side, hint, waiting, scene, here, beat, at, live, sway, target}。
    stamp 是 Game.stamp（世界秒 → 玩家看得到的時刻），place 是 step.place 那種（地點 id → {location, name, minutes}）。
    live 是（大事 id → 那一場決戰此刻 "muster"／"active"，沒在打是 None）：那一件大事的決戰已經在集結、開打了（管理者提早開），
    卡上不再寫排定的時刻，網頁照 live 寫「集結中」「開打了」（手機介面自檢 U-17）；不給一律 None。"""
    found = current(state, content)
    if found is None:
        return None
    from . import timetable  # noqa: PLC0415

    line, progress = found
    spec = line.chapter
    event = timetable.find(content, spec.beat)
    pair = story_base.current(content, progress)
    stage = None if pair is None else pair[1]
    waiting = progress.stage == WAIT
    scene = not waiting and stage is not None and progress.opened and stage.event in content.events
    if waiting:
        hint = WAITING.format(beat=event.title if event else spec.beat)
    elif scene:
        hint = ON_SCENE.format(title=content.events[stage.event].title)
    else:
        hint = stage.hint if stage is not None else ""
    target = None  # 人已經站在那一段的地方（或那一幕正端在眼前）不給：不用再去輿圖
    if stage is not None and not waiting and not scene and stage.where.locations and not story_base.here(state, content, stage.where):
        target = place(stage.where.locations[0])
    at = timetable.when_in(state.world, content, event) if event is not None else None
    return {
        "line": line.id, "no": numeral(spec.no), "title": line.title, "side": spec.side, "hint": hint, "waiting": waiting, "scene": scene,
        "here": story_base.doable(state, content, progress), "beat": event.title if event else "",
        "at": stamp(at) if at is not None and math.isfinite(at) else "", "live": live(spec.beat) if live is not None else None,
        "sway": sway_line(state, content, line), "target": target,
    }
