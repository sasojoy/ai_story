"""開局第一分鐘（減法季整合設計 6.7【定：方向】，批 7 前半；content/opening.json）。

減法季的新角色不進草廬：站在起點（潁川）看一段旁白、三選一定起手的屬性（事件 Opening.event 的三顆選項，各加兩點、各帶一個旗標），
選了之後照旗標由一位人物開口——做成他派人送來的一封信（Letter，kind「託付」）附一件護送委託（把信送到 Opening.end，到了就算；
懸賞榜包 rules.on_arrive → _complete_commission：銀兩與他的情誼照 Config.figure_life 的委託數字），信先寫固定句、伺服器鎖外請模型照他的口氣
重寫（letters.write，寫不出來照固定句）。三方卡本來就在江湖頁最上面；信收起來本週卡才出現，「你這一步」第一件就是這一封信
（core/features.py 的 STEP_ORDER 的 commission 那一格：懸賞榜的委託，核心 step._STEP_CORE 代叫，_ref 是 errand）。新手八步（newbie.GOALS）照舊只在本週卡與「為什麼」裡。草廬序章（prologue.py）與老周的初入江湖
（tutorial.json 的 e 步）一律略過。丹的福利照舊寫在江湖紀錄開場那一則（Game._note_gift），不另起一張卡。

開關：Config.jianfa.opening 加上這一季開季時蓋的章（rules.jianfa(content, world, "opening")）；關著、或內容沒有 opening.json，
新角色照舊走草廬。假人（Game.new(graduated=True)）走同一條：一樣站在城門口挑一顆、收到信（看不出誰是假人）；腳本與測試不帶任何
旗標建的角色照舊直接站在起點、什麼都不端出。只有這一包的 actions（engine 的委派）、content 與測試 import 它。"""
from __future__ import annotations

from tianxia.core import public_base  # 內測轉公測的季名（Joy 2026-12-22）
from tianxia import calendar, gender, prologue, rules, timetable  # 核心、共用規則層
from tianxia.core import bounty_base
from tianxia.calendar import DAY
from tianxia.models import Content, OpeningSender
from tianxia.state import Bounty, GameState, Letter

KIND = "託付"  # 開局那一封信的種類（Letter.kind；信卡左上的小籤）
GATE = "先聽完城門口這一段、挑了路，再領今天的份。"  # 三選一還沒選就按簽到（同草廬的 checkin.HUT）


BEAT_LINE = "{where}一帶大戰在即，這一趟耽擱不得。"  # 待 joy 潤：開局那封信多的一句


def beat_where(state: GameState, content: Content) -> str:
    """開局把新人帶進第一件大事（Joy 2026-12-01 提案戊）：人物知道天下事開著（Config.figure_life.world_now）時，時刻表上下一件
    在某條戰線上的大事是哪一帶（大勢線的名字）。關著、沒有時刻表、沒有這種大事是空字串。只讀。"""
    tuning = content.config.figure_life
    if not (tuning.enabled and tuning.world_now and content.timetable):
        return ""
    w = state.world
    front = next((e.front for e in timetable.events(w, content) if e.id not in w.timeline and e.front), None)
    return next((t.name for t in content.scenario.trends if front and t.id == front), "")


def on(content: Content, world) -> bool:
    """這一季的新角色走不走開局第一分鐘：內容有 opening.json，而且減法季的 opening 子開關在這一季開著。"""
    return content.opening is not None and rules.jianfa(content, world, "opening")


def begin(state: GameState, content: Content) -> None:
    """把新角色放到起點、端出開局那一則事件；草廬與初入江湖的步驟全部略過（不是走完、是跳過：沒有出師的盤纏，體力滿的）。"""
    o, p, t = content.opening, state.player, content.tutorial
    if o is None:
        return
    p.location = content.scenario.start_location
    p.journey = None
    p.visited.add(p.location)
    if t.location is not None and p.tutorial_step < t.prologue_steps:
        p.tutorial_step = t.prologue_steps
    prologue.skip_onboarding(state, content)
    p.stamina = float(content.config.stamina_max)
    state.pending_event = o.event


def gates(content: Content) -> tuple[str, ...]:
    """城門口那幾則事件：新角色的 event、換季回來的人的 again（有寫才有）。"""
    o = content.opening
    if o is None:
        return ()
    return (o.event, o.again) if o.again else (o.event,)


def pending(state: GameState, content: Content) -> bool:
    """還停在城門口那一則事件上（三選一還沒選；新角色與換季回來的人都算）：本週卡、三方卡先不畫。"""
    return state.pending_event is not None and state.pending_event in gates(content)


def begin_again(state: GameState, content: Content) -> bool:
    """換季回來的人（Joy 2026-12-15「選完武將類型就把玩家很突兀的丟在一個地方直接開始」）：新的存檔接上之後，跟新角色一樣站到
    城門口，端出回鍋的那一則（Opening.again）；選完照樣是人物來信託付第一件事（deliver）。內容沒寫 again 什麼都不做，回 False。"""
    o = content.opening
    if o is None or not o.again or state.pending_event is not None:
        return False
    p = state.player
    p.location = content.scenario.start_location
    p.journey = None
    p.visited.add(p.location)
    state.pending_event = o.again
    return True


RECAP_HEAD = "{n}・又是甲子年春"
RECAP_ENDED = "上一季：{title}。"
RECAP_YOU = "上一季你{side}，練到 {level} 級。"
RECAP_SIDE_FREE = "沒有投靠哪一方"
RECAP_SIDE = "投在{name}"
RECAP_LEFT = "等級、武學、陣營和銀兩都留在上一季了。"
RECAP_PUBLIC = "內測到此為止。等級、武學、陣營、門派、傳承和人物的情誼都留在內測了。"  # 待 joy 潤（換進公測那一次）
RECAP_KEEP = "跟著你走的：{what}。"
RECAP_THANKS = "謝謝你陪江湖走過內測，補上的 {n} {coin}謝禮已經在萬寶閣了。"
RECAP_NOW = "天下又亂了一回。你背著包袱，再一次站在潁川城門口。"


def recap(old: GameState, fresh: GameState, content: Content, past) -> list[str]:
    """換季回來那一刻的過場（開季準備卡第一頁）：第一行是標題，其餘一行一句。past 是上一季收季的那一份 WorldState（找不到是 None）：
    上一季怎麼收場、你上一季在哪一方練到幾級、什麼留下什麼跟著走、此刻在哪。只讀。"""
    lines = [RECAP_HEAD.format(n=public_base.label(content, fresh.player.season_number))]
    title = (getattr(past, "ending_title", "") or "") if past is not None else ""
    if title:
        lines.append(RECAP_ENDED.format(title=title))
    op = old.player
    side = next((f.name for f in content.scenario.factions if f.id == op.faction), None)
    lines.append(RECAP_YOU.format(side=RECAP_SIDE.format(name=side) if side else RECAP_SIDE_FREE, level=op.member.level))
    fp = fresh.player
    if public_base.crossing(content, op.season_number, fp.season_number):  # 內測換進公測：門派、親衛、傳承都不帶（core/public_base 收回）
        lines.append(RECAP_PUBLIC)
        keep = (["江湖錄"] if fp.codex is not None else []) + ["元寶買的東西"]
    else:
        lines.append(RECAP_LEFT)
        keep = [name for name, have in (("門派", fp.sect is not None), (fp.guard.name if fp.guard is not None else "", fp.guard is not None and bool(fp.guard.name)), ("傳承", fp.legacy is not None),
                                        ("江湖錄", fp.codex is not None)) if have]
    if keep:
        lines.append(RECAP_KEEP.format(what="、".join(keep)))
    thanks = int(content.config.public.thanks)
    if thanks > 0 and public_base.crossing(content, op.season_number, fp.season_number):  # 老玩家第一眼就要知道謝禮在哪（介面檢查 2026-12-26：以前這張卡只寫丟了什麼）
        mall = content.config.mall
        lines.append(RECAP_THANKS.format(n=thanks, coin=mall.gift_name if mall.two_coins else "元寶"))
    lines.append(RECAP_NOW)
    return lines


def sender(state: GameState, content: Content) -> OpeningSender | None:
    """選了哪一顆：照身上的旗標找對到的那位人物；還沒選、或旗標對不上是 None。"""
    if content.opening is None:
        return None
    return next((x for x in content.opening.senders if x.flag in state.player.flags), None)


def letter_of(state: GameState, content: Content) -> Letter | None:
    return next((x for x in state.player.letters if x.kind == KIND), None)


def deliver(state: GameState, content: Content) -> list[str]:
    """三選一選完那一下（Game.choose）：那位人物的信到了、附一件把信送到 Opening.end 的護送委託。已經有這一封就不再送。
    回傳江湖紀錄的那一句（寫在這一下的紀錄裡）。"""
    o, p, w = content.opening, state.player, state.world
    who = sender(state, content)
    if o is None or who is None or letter_of(state, content) is not None:
        return []
    tuning = content.config.figure_life
    p.letter_seq += 1
    task = Bounty(
        id=f"c{p.letter_seq}", kind="escort", faction=None, week=calendar.point(w.time, content, w).week,
        expires=w.time + o.days * DAY, silver=tuning.commission_silver, deeds=0,
        figure=who.figure, motive="委託", location=p.location, end=o.end,
    )
    end = content.locations[o.end].name
    text = who.text.format(hero=gender.hero(p), end=end)
    where = beat_where(state, content)
    if where:  # 開局把新人帶進第一件大事（world_now 開著才有）：信裡多一句眼前那一仗，鎖外重寫時也帶著（Letter.about）
        text += BEAT_LINE.format(where=where)
    p.letters.append(Letter(id=p.letter_seq, kind=KIND, sender=who.figure, at=w.time, about=where, text=text, task=task))
    return [o.arrived.format(who=bounty_base.issuer(content, task), end=end)]


def errand_live(state: GameState, content: Content) -> bool:
    """開局那一封信的委託還在身上（還沒送到、沒過期、沒婉拒）。"""
    letter = letter_of(state, content)
    t = letter.task if letter is not None else None
    return t is not None and not letter.lapsed and not t.done_by and t.expires > state.world.time
