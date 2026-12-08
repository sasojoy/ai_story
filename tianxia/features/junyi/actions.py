"""軍議的動作（設計：凸顯大勢與人物細稿；Joy 2026-12-01「可以 這是其中一種」）。

時刻表上一件大事（樣板：長社火攻）之前，兩軍各開一場會：那一邊的主公（皇甫嵩、波才）要拿主意，三條路就是他的三個心意
（content/figures.json 的 stances）。
- 開帳（大事前 open_hours 小時）：這一邊的人收到議帖，赴會（junyi:go）或告假（junyi:skip）。
- 帳內：四位固定的同僚各說一句（三位各主張一路、一位只報糧）。玩家附議其中一位（junyi:back:<路>）、說無異議（junyi:none），
  或自己獻策（一句話，模型在鎖外歸到三路之一、評說服力，引擎夾過才加份量：speak）。一場會一人開一次口。
- 散會（大事前 close_hours 小時；誰先同步誰定）：份量最重的那一路就是決議，沒人開口照主公自己的主意（史書上那一路）。
  決議寫進江湖史（點名份量最重的幾位），主公這一週照那一路做事（共用層 stance_world：推線倍數、守勢、痕跡，全在原有的上限裡）。
- 定下的那一陣（Joy 2026-12-02「讓玩家可以提高自己在大決戰的職位…該場主將會比較多命令全軍的策略…沒人排或是講的不好就按照
  主將自己的決定，雙方擺出來的陣會可能會產生克制關係」）：主張定的那一路的人擺的陣合成一陣，這一陣是哪一種陣勢（強攻、固守、奇襲：
  桌上每個位置各是一種打法，兵力最重的那一種）。沒人擺陣的那一邊照主公自己那一路的陣。三件事：
  ① 主將照它用兵：寫進 WorldState.council，決戰開集結時快照，主將頭一道令、之後原本隨口喊的令都是這一招；
  ② 兩邊的陣勢相剋（固守剋強攻、強攻剋奇襲、奇襲剋固守；對面不開會的用內容檔 table.foe 這一季的陣勢）：剋住對面的那一邊在那件大事的
     章回帳上加份量（共用層 chapters 的 chapter_weights：擲骰的機率、決戰的起點，都在它原有的上限裡）。兩邊都沒人擺陣不算相剋；
  ③ 主將點將：議事錄點名的人在那一場決戰照主將親點的職位上陣（頭一位軍師，其餘照陣勢：先鋒、斥候、盾陣）。
- 會後：到過會、告過假的人下一次同步收到主簿的議事錄。
玩家自己寫的那一句不存、不公開；全服那一份在 WorldState.junyi。包只 import 核心、共用層與自己。"""
from __future__ import annotations

import functools

from tianxia import chapters  # 共用層（那件大事的章回帳：定下的那一陣加的份量、大事點名）
from tianxia import figures  # 共用層（主公此刻在不在場）
from tianxia import prologue  # 共用層（序章裡不算）
from tianxia import rules as core_rules  # 核心（add_rumor、add_chronicle）
from tianxia import speech  # 共用層（字表與字數）
from tianxia import stance_world  # 共用層（人物心意的世界那一半）
from tianxia import timetable  # 共用層（那件大事什麼時候發生）
from tianxia.core.option import Option
from tianxia.state import CouncilPlan, JunyiSeat, JunyiWorld

from . import judge, rules

# 給玩家看的字（待 joy 潤）
TITLE = "{title}"  # 待 joy 潤（江湖紀錄的標題）
GO_LABEL = "{title}・赴會"  # 待 joy 潤
BACK_LABEL = "{title}・附議{who}（{road}）"  # 待 joy 潤
NONE_LABEL = "{title}・{label}"  # 待 joy 潤
SKIP_LABEL = "{title}・{label}"  # 待 joy 潤
ENTER = "你掀簾進了{venue}。"  # 待 joy 潤
OUTSIDE = "{who}在外頭拉住你，壓低了聲音：「{line}」"  # 待 joy 潤
ASK = "{host}：「{ask}」"  # 待 joy 潤
SAYS = "{who}：「{line}」"  # 待 joy 潤
SKIPPED = "你託人回了話：今夜去不了。"  # 待 joy 潤
BACKED = "你起身說：「{who}說得是。」"  # 待 joy 潤
SPOKE = "你起身，把想好的話說了。"  # 待 joy 潤（自己獻策；那一句不存）
GONE = "會已經散了。"  # 待 joy 潤
FORMED = "你起身，在桌上擺了一陣：{tokens}。"  # 待 joy 潤（在桌上擺陣）
FORM_LINE = "{token}在{spot}"  # 待 joy 潤
FORM_BAD = "這一陣擺不成。"  # 待 joy 潤（送來的陣不合這張桌）
ONCE = "這一場你已經開過口了。"  # 待 joy 潤
EMPTY = "你張了張口，一時沒想好要說什麼。"  # 待 joy 潤（獻策是空的）
FOREIGN = "帳裡沒人聽得懂這種話。用平常的話說。"  # 待 joy 潤（獻策裡有英文字母或數字：擋掉叫模型改規則的那一類）
UNHEARD = "帳裡人聲嘈雜，{host}沒聽清你的話。換個說法，或附議一位同僚。"  # 待 joy 潤（模型叫不動、關鍵字也歸不了：不記）
HOST_SAYS = "{host}：「{reply}」"  # 待 joy 潤（模型替主公回的那一句）
RECORD_TITLE = "{title}・議事錄"  # 待 joy 潤
RECORD_HEAD = "{venue}議畢。{host}定了：{decide}"  # 待 joy 潤
RECORD_NAMES = "採{names}之議。"  # 待 joy 潤
MINE_IN = "你的話，{host}聽進去了。"  # 待 joy 潤
MINE_OUT = "你主張的是「{mine}」，這一回沒有用上。"  # 待 joy 潤
AFTER = "會後：{todo}"  # 待 joy 潤：議事錄多的一行（會後待辦）
HIST_SAME = "史書上，{host}走的也是這一步。"  # 待 joy 潤
HIST_DIFF = "史書上，{host}走的是「{hist}」。這一回不一樣了。"  # 待 joy 潤
SCOUT = "探馬回報：{sign}"  # 待 joy 潤（對面不開會的那一場，進帳聽到的；他的陣勢一季一換，內容檔 table.foe.signs）
FORM_OWN = "眾人擺的陣是「{move}」之勢，{host}照這一陣用兵。"  # 待 joy 潤（議事錄：定下的那一陣是哪一種陣勢）
FORM_HOST = "桌上沒有人擺陣，{host}照自己的布置，是「{move}」之勢。"  # 待 joy 潤
CLASH_NONE = "兩邊桌上都沒有人擺陣，不算相剋，「{beat}」照常打。"  # 待 joy 潤
CLASH_WIN = "{foe}擺的是「{theirs}」。{mine}剋{theirs}，{side}在「{beat}」佔了先手。"  # 待 joy 潤
CLASH_LOSE = "{foe}擺的是「{theirs}」。{theirs}剋{mine}，「{beat}」讓{foe}佔了先手。"  # 待 joy 潤
CLASH_SAME = "{foe}擺的也是「{theirs}」，誰也不剋誰，「{beat}」照常打。"  # 待 joy 潤
ORDER_NOTE = "決戰開打，{host}頭一道將令就是「{move}」。"  # 待 joy 潤（那件大事是全服決戰才有）
ROLE_MINE = "{host}點你為{role}，決戰時你照這個職位上陣。"  # 待 joy 潤（被議事錄點名、那件大事是全服決戰才有）
CHRONICLE = "{host}{venue}議事，定策「{road}」{names}。"  # 待 joy 潤（江湖史）
CHRONICLE_NAMES = "，採{names}之議"  # 待 joy 潤
NAMES_SEP = "、"


def _t(ctx):
    return ctx.content.config.junyi


def _key(ctx) -> str:
    return ctx._mall_owner()


def _running(ctx) -> bool:
    if not rules.on(ctx.content) or not ctx.content.figures:
        return False
    if prologue.active(ctx.state, ctx.content):
        return False
    return ctx.world.season_phase() == "running"


def side_of(ctx) -> str | None:
    p = ctx.state.player
    side = p.ally if p.ally is not None else p.faction
    return side if side in rules.SIDES else None


def _seat(ctx, meeting_id: str, side: str, *, create: bool = False) -> JunyiSeat | None:
    w = ctx.state.world
    key = rules.seat_key(meeting_id, side)
    if w.junyi is None:
        if not create:
            return None
        w.junyi = JunyiWorld()
    if key not in w.junyi.seats and create:
        w.junyi.seats[key] = JunyiSeat()
    return w.junyi.seats.get(key)


def _times(ctx, m: dict) -> tuple[float, float, float] | None:
    """（開帳、散會、大事）的世界秒；那件大事不在時刻表上、或已經發生了是 None。"""
    event = timetable.find(ctx.content, m["beat"])
    if event is None or event.id in ctx.state.world.timeline:
        return None
    at = timetable.when(ctx.state, ctx.content, event)
    open_at, close_at = rules.window(_t(ctx), at)
    return open_at, close_at, at


def _host_ok(ctx, sd: dict) -> bool:
    fid = sd["host"]
    return fid in ctx.content.figures and figures.state_of(ctx.state, ctx.content, fid).status == "active"


def _roads(ctx, sd: dict) -> list:
    return stance_world.defs(ctx.content, sd["host"])


def _road_name(ctx, sd: dict, sid: str) -> str:
    return next((d.name for d in _roads(ctx, sd) if d.id == sid), sid)


def _host_name(ctx, sd: dict) -> str:
    return ctx.content.figures[sd["host"]].name


def _seed(ctx, m: dict, side: str) -> str:
    return f"{m['id']}|{side}|{ctx.state.world.tianji}"


def _beat_title(ctx, m: dict) -> str:
    event = timetable.find(ctx.content, m["beat"])
    return event.title if event is not None else m["title"]


def _other(side: str) -> str:
    return "huang" if side == "guan" else "guan"


def _showdown(ctx, m: dict) -> bool:
    event = timetable.find(ctx.content, m["beat"])
    return event is not None and event.kind == "showdown"


def _field(ctx, m: dict, side: str) -> tuple[dict[str, str] | None, bool]:
    """這一邊上場的陣：(陣, 是不是玩家擺的)。散了會、有人擺陣是合起來的那一陣；沒人擺是主公定的那一路自己的陣（內容檔 forms）。
    這一邊沒有會、還沒散會、沒有桌是 (None, False)。"""
    sd, seat = m["sides"].get(side), _seat(ctx, m["id"], side)
    if sd is None or seat is None or not seat.decided or not _table(sd):
        return None, False
    if seat.form:
        return rules.parse_form(_table(sd), seat.form), True
    return dict(_table(sd).get("forms", {}).get(seat.decided, {})) or None, False


def _move(ctx, m: dict, side: str) -> tuple[str, bool]:
    """這一邊的陣勢：(強攻、固守、奇襲之一, 是不是玩家擺的)。沒有陣是 ("", False)。"""
    placed, own = _field(ctx, m, side)
    return (rules.form_move(_table(m["sides"][side]), placed), own) if placed else ("", False)


def battle(ctx, m: dict, side: str) -> dict | None:
    """從 side 這一邊看的對陣：{mine: 我的陣勢, foe: 對面的陣勢, result: 1 我剋他、-1 他剋我、0 不相剋, own: 我這邊是不是玩家擺的,
    live: 有沒有哪一邊是玩家擺的（沒有就不算相剋）}。這一邊沒有陣、對面還沒定是 None。"""
    sd = m["sides"].get(side)
    mine_move, own = _move(ctx, m, side) if sd is not None else ("", False)
    if not mine_move:
        return None
    other = _other(side)
    if other in m["sides"]:
        foe, foe_own = _move(ctx, m, other)
    else:
        foe, foe_own = rules.foe_move(_table(sd), _seed(ctx, m, side)), False
    if not foe:
        return None
    return {"mine": mine_move, "foe": foe, "result": rules.beats(mine_move, foe), "own": own, "live": own or foe_own}


def _lay(ctx, m: dict, side: str, sd: dict, seat: JunyiSeat) -> None:
    """散會那一刻：把主張定的那一路的人擺的陣合成一陣記下來（沒有桌、沒有人擺陣是空的），再把這一邊的用兵寫進 WorldState.council
    （陣勢、定的那一路的名字、主將點的將）：決戰開集結時照它（features/battle 讀核心這一格，不 import 這一包）。"""
    table = _table(sd)
    rows = [(rules.parse_form(table, v[4]), float(v[1])) for v in seat.said.values()
            if v and v[0] == seat.decided and len(v) > 4 and v[4]]
    rows = [(placed, w) for placed, w in rows if placed]
    if table and rows:
        seat.form = rules.form_text(rules.merge_forms(table, rows, _seed(ctx, m, side)))
    move, _ = _move(ctx, m, side)
    if move:
        book = ctx.state.world.council.setdefault(m["beat"], {})
        # 章回先點過的職位（章回抉擇改版：做成那一回時照你做的事點的）留著，軍議點的蓋過去
        kept = dict(book[side].roles) if side in book else {}
        book[side] = CouncilPlan(
            move=move, road=_road_name(ctx, sd, seat.decided),
            roles={**kept, **(rules.appoint(seat.adopted, move) if _showdown(ctx, m) else {})})


def _clash(ctx, m: dict) -> None:
    """兩邊都散了會之後（同一趟 settle 裡）：兩邊的陣勢相剋，剋住對面的那一邊在那件大事的章回帳上加 form_beat_weight。
    兩邊都沒有玩家擺陣、不相剋、份量設成 0 都不加。剋住對面的那一邊、陣進了定下那一陣的人照份量分記大事點名。"""
    side = "guan" if "guan" in m["sides"] else next(iter(m["sides"]))
    b = battle(ctx, m, side)
    amount = float(_t(ctx).form_beat_weight)
    if b is None or not b["live"] or not b["result"] or amount <= 0:
        return
    winner = side if b["result"] > 0 else _other(side)
    w = ctx.state.world
    book = w.chapter_weights.setdefault(m["beat"], {})
    book[winner] = book.get(winner, 0.0) + amount
    seat = _seat(ctx, m["id"], winner)
    if seat is None or not seat.form:
        return
    rows = [(k, float(v[1])) for k, v in seat.said.items() if v and v[0] == seat.decided and len(v) > 4 and v[4]]
    total = sum(wt for _, wt in rows) or 1.0
    for k, wt in rows:
        chapters.credit(w, ctx.content, m["beat"], winner, seat.names.get(k, k), amount * wt / total)


def _foe_name(ctx, m: dict, side: str, sd: dict) -> str:
    other = m["sides"].get(_other(side))
    return _host_name(ctx, other) if other is not None else (_table(sd).get("foe") or {}).get("name", "")


def my_role(ctx, m: dict, side: str) -> str:
    """主將在這一場會點我當什麼（職位的名字，BattleTuning.roles）；沒點到、那件大事不是決戰是空字串。"""
    plan = ctx.state.world.council.get(m["beat"], {}).get(side)
    role = plan.roles.get(_key(ctx), "") if plan is not None else ""
    return ctx.content.config.battle.roles.get(role, "")


def form_lines(ctx, m: dict, side: str, sd: dict, seat: JunyiSeat) -> list[str]:
    """議事錄裡講陣的那幾行：定下的陣是哪一種陣勢、跟對面相剋的結果、決戰時主將的頭一道令、主將點我當什麼。沒有桌是空的。"""
    move, own = _move(ctx, m, side)
    if not move:
        return []
    host, beat = _host_name(ctx, sd), _beat_title(ctx, m)
    lines = [(FORM_OWN if own else FORM_HOST).format(move=move, host=host)]
    b = battle(ctx, m, side)
    if b is not None:
        foe = _foe_name(ctx, m, side, sd)
        if not b["live"] or _t(ctx).form_beat_weight <= 0:
            lines.append(CLASH_NONE.format(beat=beat))
        elif b["result"] > 0:
            lines.append(CLASH_WIN.format(foe=foe, mine=b["mine"], theirs=b["foe"], side=core_rules.STANCE_NAMES.get(side, side), beat=beat))
        elif b["result"] < 0:
            lines.append(CLASH_LOSE.format(foe=foe, mine=b["mine"], theirs=b["foe"], beat=beat))
        else:
            lines.append(CLASH_SAME.format(foe=foe, theirs=b["foe"], beat=beat))
    if _showdown(ctx, m):
        lines.append(ORDER_NOTE.format(host=host, move=move))
        role = my_role(ctx, m, side)
        if role:
            lines.append(ROLE_MINE.format(host=host, role=role))
    return lines


def scout_line(ctx, m: dict, side: str, sd: dict) -> str:
    """對面不開會的那一場：探馬報他這一季的動靜（內容檔 table.foe.signs 照他的陣勢寫的那一句）。兩邊都開會的不報（對面的陣要猜）。"""
    if _other(side) in m["sides"] or not _table(sd):
        return ""
    sign = ((_table(sd).get("foe") or {}).get("signs") or {}).get(rules.foe_move(_table(sd), _seed(ctx, m, side)), "")
    return SCOUT.format(sign=sign) if sign else ""


def mine(ctx) -> tuple[dict, dict, str, str] | None:
    """我這一邊此刻那一場會：(會, 這一邊, 陣營, 階段)。階段：open（開著帳）、decided（散了會、大事還沒發生）。沒有是 None。"""
    side = side_of(ctx) if _running(ctx) else None
    if side is None:
        return None
    now = ctx.state.world.time
    found = None  # 兩場的帳期疊在一起時（7 天的季大事排得密）：先開大事先到的那一場，那件大事過了才輪下一場
    for m in rules.meetings():
        sd, times = m["sides"].get(side), _times(ctx, m)
        if sd is None or times is None or now < times[0] or not _host_ok(ctx, sd):
            continue
        if found is None or times[2] < found[0]:
            found = (times[2], m, sd, "open" if now < times[1] else "decided")
    return (found[1], found[2], side, found[3]) if found else None


# ── 散會：誰先同步誰定 ──


def _adopt(ctx, fid: str, sid: str) -> None:
    """主公這一週照定的那一路做事：把那一路的票補到門檻而且超過別路，交給 stance_world.check 生效（傳聞、江湖史照它原本的寫）。"""
    s, c = ctx.state, ctx.content
    d = stance_world.find(c, fid, sid)
    if d is None or not stance_world.on(c, s.world):
        return
    stance_world._roll_week(c, s.world)
    book = s.world.stance_counts.setdefault(fid, {})
    others = max((n for k, n in book.items() if k != sid), default=0)
    book[sid] = max(book.get(sid, 0), stance_world.threshold(c, d), others + 1)
    stance_world.check(s, c, fid, midnight=True)


def settle(ctx) -> bool:
    """散會時刻到了、還沒定的會都定下來。回 True＝全服那一份動了（呼叫的人負責 _save_season）。"""
    if not _running(ctx):
        return False
    s, t, changed = ctx.state, _t(ctx), False
    for m in rules.meetings():
        times = _times(ctx, m)
        if times is None or s.world.time < times[1]:
            continue
        fresh = False
        for side, sd in m["sides"].items():
            if not _host_ok(ctx, sd):
                continue
            seat = _seat(ctx, m["id"], side, create=True)
            if seat.decided:
                continue
            roads = [d.id for d in _roads(ctx, sd)]
            if not roads:
                continue
            seat.decided = rules.decide(seat.tally, roads, sd.get("history", ""))
            seat.adopted = rules.adopted(seat.said, seat.decided, t.names_max, f"{m['id']}|{side}|{s.world.tianji}")
            names = NAMES_SEP.join(seat.names.get(k, k) for k in seat.adopted)
            core_rules.add_chronicle(s, CHRONICLE.format(
                host=_host_name(ctx, sd), venue=sd["venue"], road=_road_name(ctx, sd, seat.decided),
                names=CHRONICLE_NAMES.format(names=names) if names else ""))
            _adopt(ctx, sd["host"], seat.decided)
            _lay(ctx, m, side, sd, seat)
            changed = fresh = True
        if fresh:
            _clash(ctx, m)
    return changed


def record_lines(ctx, m: dict, sd: dict, seat: JunyiSeat, side: str) -> list[str]:
    """主簿的議事錄（給這個人看的那一份）。"""
    host, key = _host_name(ctx, sd), _key(ctx)
    lines = [RECORD_HEAD.format(venue=sd["venue"], host=host, decide=sd["decide"][seat.decided])]
    names = NAMES_SEP.join(seat.names.get(k, k) for k in seat.adopted)
    if names:
        lines.append(RECORD_NAMES.format(names=names))
    said = seat.said.get(key)
    if said and said[2] != rules.NONE:
        if said[0] == seat.decided:
            lines.append(MINE_IN.format(host=host))
        else:
            lines.append(MINE_OUT.format(mine=_road_name(ctx, sd, said[0])))
    lines += form_lines(ctx, m, side, sd, seat)
    todo = sd.get("after", {}).get(seat.decided, "")
    if todo and key in seat.inside:  # 會後待辦：定了那一路之後，到過會的人去做什麼（只是一句指路，不另記帳）
        lines.append(AFTER.format(todo=todo))
    hist = sd.get("history", "")
    if hist:
        lines.append(HIST_SAME.format(host=host) if hist == seat.decided else HIST_DIFF.format(host=host, hist=_road_name(ctx, sd, hist)))
    return lines


def rank(ctx, side: str) -> int:
    """座次：這一季在自己這一邊開過的會裡，被議事錄點過幾次名（0 末座、1 次席、2 以上上席；只是坐哪裡，不加份量）。"""
    w, key = ctx.state.world, _key(ctx)
    if w.junyi is None:
        return 0
    return sum(1 for k, seat in w.junyi.seats.items() if k.endswith(f"|{side}") and seat.decided and key in seat.adopted)


@functools.lru_cache(maxsize=None)
def _face(cid: str) -> bool:
    """這位同僚有沒有畫好的小像（web/img/junyi/man-<id>.webp）；沒有的畫面照舊寫一個字。"""
    return (rules.HERE.parents[2] / "web" / "img" / "junyi" / f"man-{cid}.webp").exists()


def on_sync(ctx) -> None:
    if not _running(ctx):
        return
    changed = settle(ctx)
    side, key = side_of(ctx), _key(ctx)
    if side is not None:
        for m in rules.meetings():
            sd, seat = m["sides"].get(side), _seat(ctx, m["id"], side)
            if sd is None or seat is None or not seat.decided or key in seat.told:
                continue
            if key not in seat.inside and key not in seat.away:
                continue
            seat.told.append(key)
            changed = True
            ctx._write(RECORD_TITLE.format(title=m["title"]), record_lines(ctx, m, sd, seat, side))
    if changed:
        ctx._save_season()


# ── 選項 ──


def _colleague(sd: dict, sid: str) -> dict | None:
    return next((c for c in sd["colleagues"] if c.get("stance") == sid), None)


def options(ctx) -> list[Option]:
    cur = mine(ctx)
    if cur is None or cur[3] != "open":
        return []
    m, sd, side, _ = cur
    seat, key, title = _seat(ctx, m["id"], side), _key(ctx), m["title"]
    if seat is not None and (key in seat.said or key in seat.away):
        return []
    if seat is None or key not in seat.inside:
        return [Option(id="junyi:go", label=GO_LABEL.format(title=title)),
                Option(id="junyi:skip", label=SKIP_LABEL.format(title=title, label=sd["leave_label"]))]
    out = []
    for d in _roads(ctx, sd):
        who = _colleague(sd, d.id)
        if who is not None:
            out.append(Option(id=f"junyi:back:{d.id}", label=BACK_LABEL.format(title=title, who=who["name"], road=d.name)))
    return out + [Option(id="junyi:none", label=NONE_LABEL.format(title=title, label=sd["none_label"]))]


def title(ctx) -> str:
    cur = mine(ctx)
    return TITLE.format(title=cur[0]["title"] if cur else "軍議")


def scene_lines(ctx, m: dict, side: str, sd: dict) -> list[str]:
    """進帳那一刻看到聽到的：帳外那一句、主公的問話、四位同僚各一句、探馬報的那一句（對面不開會的那一場才有）。"""
    host = _host_name(ctx, sd)
    lines = [OUTSIDE.format(who=sd["outside"]["who"], line=sd["outside"]["line"]), ENTER.format(venue=sd["venue"]),
             ASK.format(host=host, ask=sd["ask"])]
    lines += [SAYS.format(who=c["name"], line=c["line"]) for c in sd["colleagues"]]
    scout = scout_line(ctx, m, side, sd)
    return lines + ([scout] if scout else [])


def _say(ctx, seat: JunyiSeat, sid: str, weight: float, how: str, reply: str = "", form: str = "") -> None:
    key = _key(ctx)
    # 第四格：模型替主公回這個人的那一句（只給他自己看；沒有是空字串）。第五格：他在桌上擺的陣（「兵符=位置,…」；擺了才有）
    seat.said[key] = [sid, float(weight), how] + ([reply, form] if form else [reply] if reply else [])
    seat.names[key] = ctx.state.player.name
    if sid:
        seat.tally[sid] = float(seat.tally.get(sid, 0.0)) + float(weight)


def can_speak(ctx) -> tuple[dict, dict, JunyiSeat] | None:
    """此刻能不能開口（進了帳、還沒開過口、帳還開著）：(會, 這一邊, 那一場)；不能是 None。"""
    cur = mine(ctx)
    if cur is None or cur[3] != "open":
        return None
    m, sd, side, _ = cur
    seat, key = _seat(ctx, m["id"], side), _key(ctx)
    if seat is None or key not in seat.inside or key in seat.said:
        return None
    return m, sd, seat


def _table(sd: dict) -> dict:
    return sd.get("table") or {}


def _form_words(sd: dict, placed: dict[str, str]) -> str:
    table = _table(sd)
    tok = {t["id"]: t["name"] for t in table.get("tokens", [])}
    spot = {s["id"]: s["name"] for s in table.get("spots", [])}
    return NAMES_SEP.join(FORM_LINE.format(token=tok[t["id"]], spot=spot[placed[t["id"]]]) for t in table.get("tokens", []) if t["id"] in placed)


def form(ctx, text: str, bonus: float = 0.0, reply: str = "") -> list[str]:
    """在桌上擺一陣（/api/do/junyi_speak 的 form：「兵符=位置,…」）：陣歸到哪一路由引擎照位置算，份量是 weight_form；
    另外多說了一句、模型評了說服力的再加（bonus，引擎夾過）。散會時主張定的那一路的陣合成定下的那一陣（_lay）：主將照它用兵、跟對面相剋。"""
    settle(ctx)
    cur = can_speak(ctx)
    if cur is None:
        return [GONE]
    m, sd, seat = cur
    placed = rules.parse_form(_table(sd), text)
    sid = rules.form_road(_table(sd), placed, [d.id for d in _roads(ctx, sd)]) if placed else ""
    if not sid:
        return [FORM_BAD]
    t = _t(ctx)
    weight = t.weight_bot if ctx.state.player.bot is not None else float(t.weight_form) + rules.clamp_bonus(t, bonus)
    said = HOST_SAYS.format(host=_host_name(ctx, sd), reply=reply) if reply else ""
    _say(ctx, seat, sid, weight, rules.FORM, said, rules.form_text(placed))
    ctx._save_season()
    return [FORMED.format(tokens=_form_words(sd, placed)), said or sd["replies"][sid]]


def speak(ctx, sid: str, bonus: float, reply: str = "") -> list[str]:
    """自己獻策那一句歸好了（鎖外模型歸的路與說服力；歸不進三路的當無異議）：引擎夾過再加份量。句子本身不存。
    reply：模型替主公回的那一句（洗過的）；空的照內容檔那一句。"""
    cur = can_speak(ctx)
    if cur is None:
        return [GONE]
    m, sd, seat = cur
    t = _t(ctx)
    said = HOST_SAYS.format(host=_host_name(ctx, sd), reply=reply) if reply else ""
    if sid not in [d.id for d in _roads(ctx, sd)]:
        _say(ctx, seat, "", 0.0, rules.NONE, said)
        lines = [SPOKE, said or sd["replies"][""]]
    else:
        # 說服力零分的（只表態、沒有理由）跟附議一樣重：亂寫一句不會比附議划算
        weight = float(t.weight_back) if bonus <= 0 else float(t.weight_speak) + rules.clamp_bonus(t, bonus)
        _say(ctx, seat, sid, weight, rules.SPEAK, said)
        lines = [SPOKE, said or sd["replies"][sid]]
    ctx._save_season()
    return lines


def speak_request(ctx, text: str, form_arg: str = "") -> judge.SpeakRequest | list[str]:
    """獻策的 A 段（鎖內、只讀）：能開口、有寫字、過字表與字數才開單；不行回一句話。
    form_arg：一併擺上桌的陣（有的話路由陣定，模型只評說服力、回一句）。"""
    cur = can_speak(ctx)
    if cur is None:
        return [GONE]
    m, sd, _ = cur
    placed = rules.parse_form(_table(sd), form_arg) if form_arg else None
    fixed = rules.form_road(_table(sd), placed, [d.id for d in _roads(ctx, sd)]) if placed else ""
    if form_arg and not fixed:
        return [FORM_BAD]
    text = " ".join(str(text or "").split())
    if not text:
        return [EMPTY]
    if judge.FOREIGN.search(text):
        return [FOREIGN]
    problem = speech.word_problem(text, ctx.content, speech.MOTTO, int(_t(ctx).speak_max))
    if problem:
        return [problem]
    fig = ctx.content.figures[sd["host"]]
    ch = ctx.content.characters.get(fig.character) if fig.character else None
    return judge.SpeakRequest(
        meeting=m["id"], side=side_of(ctx) or "", host=fig.name, host_desc=(sd.get("host_desc") or getattr(ch, "desc", "") or "")[:80],  # 開會那一刻的處境寫在內容檔（人物表的 situation 寫到他後來的戰功，主公會未卜先知）
        venue=sd["venue"], ask=sd["ask"], roads=tuple((d.id, d.name, d.hint) for d in _roads(ctx, sd)),
        keys=dict(sd.get("keys", {})), speaker=ctx.state.player.name, text=text,
        form=rules.form_text(placed) if placed else "", fixed=fixed, form_words=_form_words(sd, placed) if placed else "")


def apply_speak(ctx, req: judge.SpeakRequest, judged: judge.Judged | None) -> list[str]:
    """獻策的 C 段（鎖內、重驗再記）：模型判好的照它（說服力引擎再夾）；叫不動照關鍵字歸；關鍵字也歸不了就不記，請他換個說法。"""
    settle(ctx)
    cur = can_speak(ctx)
    if cur is None or cur[0]["id"] != req.meeting or side_of(ctx) != req.side:
        return [GONE]
    t = _t(ctx)
    if req.form:  # 擺了陣：路照陣（引擎算的），模型只給說服力與回話；模型叫不動就只算陣
        score = judged.score if judged is not None and judged.road == req.fixed else 0
        return form(ctx, req.form, float(t.speak_bonus_max) * score / judge.SCORE_MAX, judged.reply if judged is not None else "")
    judged = judged or judge.by_keys(req)
    if judged is None:
        return [UNHEARD.format(host=req.host)]
    bonus = float(t.speak_bonus_max) * judged.score / judge.SCORE_MAX
    return speak(ctx, judged.road, bonus, judged.reply)


def act(ctx, arg: str) -> list[str]:
    settle(ctx)
    cur = mine(ctx)
    if cur is None or cur[3] != "open":
        return [GONE]
    m, sd, side, _ = cur
    seat, key, t = _seat(ctx, m["id"], side, create=True), _key(ctx), _t(ctx)
    verb, _, rest = arg.partition(":")
    if key in seat.said or key in seat.away:
        return [ONCE]
    if verb == "go":
        if key not in seat.inside:
            seat.inside.append(key)
            ctx._save_season()
        return scene_lines(ctx, m, side, sd)
    if verb == "skip":
        if key in seat.inside:
            return [ONCE]
        seat.away.append(key)
        ctx._save_season()
        return [SKIPPED]
    if key not in seat.inside:
        return [GONE]
    if verb == "none":
        _say(ctx, seat, "", 0.0, rules.NONE)
        ctx._save_season()
        return [sd["replies"][""]]
    who = _colleague(sd, rest) if verb == "back" else None
    if who is None or rest not in [d.id for d in _roads(ctx, sd)]:
        return [GONE]
    weight = t.weight_bot if ctx.state.player.bot is not None else t.weight_back
    _say(ctx, seat, rest, weight, rules.BACK)
    ctx._save_season()
    return [BACKED.format(who=who["name"]), sd["replies"][rest]]


# ── 畫面那一份（main.junyi）──


def status(ctx) -> dict:
    cur = mine(ctx)
    if cur is None:
        return {}
    m, sd, side, phase = cur
    seat, key = _seat(ctx, m["id"], side), _key(ctx)
    times = _times(ctx, m)
    said = seat.said.get(key) if seat is not None else None
    inside = seat is not None and key in seat.inside
    card = {
        "id": m["id"], "title": m["title"], "venue": sd["venue"], "host": _host_name(ctx, sd), "host_id": sd["host"], "phase": phase,
        "none_label": sd["none_label"], "leave_label": sd["leave_label"], "chars": int(_t(ctx).speak_max),
        "call": sd["call"], "call_note": sd["call_note"],
        "closes": ctx.stamp(times[1]) if times else "",
        "inside": inside, "away": seat is not None and key in seat.away,
        "rank": min(rank(ctx, side), 2),
        "roads": [{"id": d.id, "name": d.name, "hint": d.hint} for d in _roads(ctx, sd)],
        "mine": {"road": said[0], "name": _road_name(ctx, sd, said[0]) if said[0] else "", "how": said[2],
                 "form": rules.parse_form(_table(sd), said[4]) if len(said) > 4 else None} if said else None,
    }
    if (inside or phase == "decided") and _table(sd):
        card["table"] = _table(sd)
        card["scout"] = scout_line(ctx, m, side, sd)
        card["showdown"] = _showdown(ctx, m)  # 那件大事是全服決戰：主將照陣下令、點將（畫面的說明多一句）
    if inside:
        card["outside"] = sd["outside"]
        card["ask"] = sd["ask"]
        card["colleagues"] = [{"id": c["id"], "name": c["name"], "role": c["role"], "line": c["line"], "road": c.get("stance", ""), "face": _face(c["id"])}
                              for c in sd["colleagues"]]
        if said:
            card["reply"] = (said[3] if len(said) > 3 else "") or sd["replies"][said[0]]
    if phase == "decided" and seat is not None and seat.decided:
        card["record"] = {"road": seat.decided, "name": _road_name(ctx, sd, seat.decided), "lines": record_lines(ctx, m, sd, seat, side), "form": _field(ctx, m, side)[0]}
        b = battle(ctx, m, side)
        if b is not None:  # 兩邊的陣勢與相剋（畫面上蓋小印）；live 是 False＝兩邊都沒人擺陣、不算
            card["record"]["clash"] = {"mine": b["mine"], "foe": b["foe"], "result": b["result"], "live": b["live"], "foe_name": _foe_name(ctx, m, side, sd)}
        card["record"]["role"] = my_role(ctx, m, side)
    return {"junyi": {"card": card}}
