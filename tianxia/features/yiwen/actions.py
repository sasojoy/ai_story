"""異聞的鎖內本體（總計畫「異聞一」）：探索撞見那一格、選單接管、status、走一步（這一批不叫模型：每一幕一律寫替身）、走完、放下、
同步時收拾不見了的那一則、換季清空。包只 import 核心、共用層與自己（不 import 探索包：讀 PlayerState.explore_seq 照玉璽包 seal_find 的前例，README 寫明）。"""
from __future__ import annotations

import logging
import math

from tianxia import materials  # 共用規則層（順的那一幕多給一個此地素材）
from tianxia import prologue  # 共用規則層（序章裡不撞見）
from tianxia import renown  # 共用規則層（發掘者走完的名望）
from tianxia import speech  # 共用規則層（自己說的字先 clean）
from tianxia import rules as core_rules  # 核心（apply_effect、add_rumor）
from tianxia.core import annal_base as annals  # 核心（行狀「首見異聞」）
from tianxia.core import explore_base  # 核心（地點是六種裡的哪一種）
from tianxia.characters import CharacterStore, name_key
from tianxia.core.option import IDLE_MARK, Option
from tianxia.models import Effect
from tianxia.state import Rumor, YiwenClaim, YiwenSettled, YiwenWalk, YiwenWorld

from . import rules
from .store import Taken, store_of, store_of_world

_log = logging.getLogger(__name__)

PREFIX = "yiwen"
OPEN_LABEL = "回到異聞"  # 待 joy 潤（選單接管：標題讀不到時的備用字）
DROP_LABEL = "放下"  # 待 joy 潤
CLOSE_LABEL = "收起"  # 待 joy 潤（走完之後收尾卡那一顆）
SAID = "你說：「{words}」"  # 待 joy 潤（發掘者自己那一步的朱批）
FIRST_ANNAL = "首見異聞〈{title}〉"  # 待 joy 潤（行狀）
CHRONICLE = "{who}首見〈{title}〉"  # 待 joy 潤（江湖史那一行，具名：總計畫「對不上的」第 14 條）
JOURNAL_TITLE = "異聞・{title}"  # 待 joy 潤（江湖紀錄的標題）
GONE_TITLE = "異聞"  # 待 joy 潤（同步時那一則不見了：江湖紀錄的標題）
SEEK_USED = "尋異符化成了灰。"  # 待 joy 潤（第一幕寫成、扣掉一張尋異符）
# 異聞四（第 285 批）
VERDICT_WALKERS = "{n}人走過這條路。"  # 待 joy 潤（定論框最後一句；設計 2.3）
OMEN_NOTE = "這一帶的人都說，這是個好兆頭。"  # 待 joy 潤（定論框底下一行：給了邊才有；不寫數字）
VERDICT_ANNAL = "〈{title}〉定論，此地從此照你說的傳"  # 待 joy 潤（行狀；定論那條路第一步的主人）
VERDICT_CHRONICLE = "〈{title}〉定論：{answer}"  # 待 joy 潤（江湖史那一行，設計 6.1）
VERDICT_TITLE = "異聞定論"  # 待 joy 潤（主人下次同步時那一則江湖紀錄的標題）
VERDICT_FAME = "〈{title}〉定論，照的是你那一句「{answer}」。"  # 待 joy 潤（江湖紀錄那一句）
DAYS_LEFT = "再過{n}天"  # 待 joy 潤（pending 那一句的 {days}）
DAYS_SOON = "今天之內"  # 待 joy 潤（不到一天）
ADMIN_TITLE = "異聞檢舉"  # 待 joy 潤（管理者處理之後寫進自己的江湖紀錄）
ADMIN_ONLY = "（只有管理者能做。）"
ADMIN_DONE = {  # 待 joy 潤（管理者按了之後的回話）
    "scene": "這一幕遮起來了（結了 {n} 筆檢舉）。",
    "words": "這一句原話抹掉了（結了 {n} 筆檢舉）。",
    "tale": "〈{title}〉整則撤下了（結了 {n} 筆檢舉）；走在半路的人下次同步時放手。",
    "keep": "看過沒事，還原了（結了 {n} 筆檢舉）；這一處之後再被檢舉也不會自動遮。",
    "mute": "{name}這{days}天寫不了異聞（撞見照樣撞見，只能按現成的）。",
    "unmute": "{name}又能寫異聞了。",
    "none": "找不到這一處。",
    "who": "找不到「{name}」這個人。",
}


def _t(ctx):
    return ctx.content.config.yiwen


def _season(ctx) -> int:
    return int(ctx.state.player.season_number or 0)


def _key(ctx) -> str:
    return ctx._mall_owner()


def _on(ctx) -> bool:
    return rules.on(ctx.content, ctx.state.world)


def _clock(ctx) -> float:
    return rules.season_clock(ctx.state.world, ctx.content)


def _place_name(ctx, loc_id: str) -> str:
    loc = ctx.content.locations.get(loc_id)
    return loc.name if loc is not None else loc_id


def _kind(ctx, loc_id: str) -> str:
    loc = ctx.content.locations.get(loc_id)
    if loc is None:
        return ""
    return explore_base.kind_of(ctx.content.config.jianfa, loc).kind


def _clear(w: YiwenWalk) -> None:
    """回到「眼前沒有」：季內的帳（free_found、paid_scenes、done……）留著。"""
    w.opening, w.tale, w.place, w.role, w.node, w.own_from, w.tries = "", 0, "", "", 0, -1, 0


def _line(ctx, group: str, *, tale=0, node=0, **slots) -> str:
    return rules.fill(rules.pick_line(rules.lines(), group, season=_season(ctx), tale=tale, node=node), **slots)


# ── 撞見（BUS_ORDER 的 outing 那一格：探索一顆收尾）──


def _can_meet(ctx) -> bool:
    s, p = ctx.state, ctx.state.player
    if p.bot:  # 假人不撞見（設計 6.6）
        return False
    if prologue.active(s, ctx.content):
        return False
    if ctx.world.season_phase() != "running":
        return False
    if p.yiwen is not None and p.yiwen.opening:
        return False
    if store_of(ctx) is None:
        return False
    # 這一段別的事已經接管了（頭目、事件攤開、親衛隊長撞見）：探索不在選單上就不撞（總計畫「對不上的」第 10 條）
    return IDLE_MARK in {o.id for o in ctx.options(odds=False, tick=False)}


def on_explore(ctx, loc_id: str) -> list[str]:
    """outing 那一格：先擲重走，沒中再擲發掘；撞見回引子一句（lead_in），接著是選單接管那一刻（menu）。包的 bus 格核心不看 enabled：第一行自己問。"""
    if not _on(ctx) or not _can_meet(ctx):
        return []
    s, p, t, store = ctx.state, ctx.state.player, _t(ctx), store_of(ctx)
    key, season = _key(ctx), _season(ctx)
    rng = rules.roll("yiwen", season, key, p.explore_seq)
    pick = rules.roll("yiwen", season, key, p.explore_seq, "pick")
    w = p.yiwen
    r_walk, r_find = rng.random(), rng.random()
    known = rules.openings()
    note: list[str] = []
    if _seeking(ctx, w):  # 異聞三：帶著尋異符，這一段不擲發掘機率、必定撞見新的（還是受季的名額、天數、地點類型管）
        got = _discover(ctx, loc_id, pick, seek=True)
        if got:
            return got
        note = [_line(ctx, "full" if _season_closed(ctx) else "seek_none")]
    old = [x for x in store.tales(season) if x["place"] == loc_id and x["status"] in (rules.OPEN, rules.SETTLED)
           and x["opening"] in known and (w is None or x["id"] not in w.done) and not _finished(store, x["id"], key)]
    if old and r_walk < t.rewalk_chance:
        tale = old[pick.randrange(len(old))]
        w = p.yiwen = p.yiwen or YiwenWalk()
        _clear(w)
        w.opening, w.tale, w.place, w.role = tale["opening"], tale["id"], loc_id, rules.TRAIL
        store.restart_walk(tale=tale["id"], account=key)
        return note + [_line(ctx, "lead_in", tale=tale["id"])]
    if r_find >= t.discover_chance:
        return note
    yw = s.world.yiwen
    if w is not None and w.free_found >= t.free_per_player:
        return note
    today = ctx._pill_day()
    if yw is not None and yw.free_day == today and yw.free_today >= t.free_daily_cap:
        return note
    return note + _discover(ctx, loc_id, pick, seek=False)


def _season_closed(ctx) -> bool:
    """這一季不再發掘：過了 discover_until_day，或名額滿了。"""
    t, yw = _t(ctx), ctx.state.world.yiwen
    taken = yw.taken if yw is not None else {}
    return _clock(ctx) > t.discover_until_day * rules.DAY or len(taken) >= t.season_cap


def _seeking(ctx, w: YiwenWalk | None) -> bool:
    """帶著尋異符：選了帶、手上有一張沒用的、這一季扣掉的還沒到 seek_per_player。"""
    return (w is not None and w.seek_on and w.seeks_used < _t(ctx).seek_per_player
            and bool(ctx.wallet.tokens(rules.SEEK_TOKEN)))


def _discover(ctx, loc_id: str, pick, *, seek: bool) -> list[str]:
    """發掘一則新的（名額、天數、地點類型對得上還沒被佔的開場）；seek 的不算不用道具的那兩個數（free_found、free_today）。"""
    s, p, store = ctx.state, ctx.state.player, store_of(ctx)
    key, season, known = _key(ctx), _season(ctx), rules.openings()
    if _season_closed(ctx):
        return []
    yw = s.world.yiwen
    taken = yw.taken if yw is not None else {}
    today = ctx._pill_day()
    kind = _kind(ctx, loc_id)
    used = {x["opening"] for x in store.tales(season)} | set(taken)
    free = [o for o in known.values() if kind in o.get("kinds", []) and o["id"] not in used]
    if not free:
        return []
    opening = free[pick.randrange(len(free))]
    yw = s.world.yiwen = s.world.yiwen or YiwenWorld()
    yw.taken[opening["id"]] = YiwenClaim(by=key, at=_clock(ctx), seek=seek)
    if not seek:
        if yw.free_day != today:
            yw.free_day, yw.free_today = today, 0
        yw.free_today += 1
    w = p.yiwen = p.yiwen or YiwenWalk()
    _clear(w)
    w.opening, w.place, w.role, w.own_from = opening["id"], loc_id, rules.FIND, 0
    if not seek:
        w.free_found += 1
    core_rules.add_rumor(s, _line(ctx, "discover_rumor", place=_place_name(ctx, loc_id)), loc_id, content=ctx.content, layer="local", named=False)
    ctx._save_season()
    return [_line(ctx, "lead_in")]


def _finished(store, tid: int, key: str) -> bool:
    walk = store.walk(tid, key)
    return walk is not None and walk["finished_at"] is not None


# ── 眼前那一則 ──


def valid(ctx) -> bool:
    """眼前那一則還畫得出來：旁檔在、開場還在內容檔、則還在旁檔（沒被拿掉）；發掘者還沒寫成第一幕的，名額還是他的。"""
    w = ctx.state.player.yiwen
    if w is None or not w.opening:
        return False
    store = store_of(ctx)
    if store is None or w.opening not in rules.openings():
        return False
    if w.tale > 0:
        tale = store.tale(w.tale)
        return tale is not None and tale["opening"] == w.opening and tale["status"] != rules.REMOVED
    yw = ctx.state.world.yiwen
    claim = yw.taken.get(w.opening) if yw is not None else None
    return w.role == rules.FIND and claim is not None and claim.by == _key(ctx)


def _done(w: YiwenWalk) -> bool:
    return w.tale > 0 and w.tale in w.done


def menu(ctx) -> list[Option] | None:
    """眼前有一則、開著、還畫得出來：接管選單（走一趟停在這一段；撞見卡由 web/yiwen.js 照 main.yiwen 畫）。其餘回 None、不改狀態。"""
    if not _on(ctx) or not valid(ctx):
        return None
    w = ctx.state.player.yiwen
    if _done(w):
        return [Option(id=f"{PREFIX}:drop", label=CLOSE_LABEL)]
    title = rules.openings()[w.opening].get("title") or OPEN_LABEL
    return [Option(id=f"{PREFIX}:open", label=title), Option(id=f"{PREFIX}:drop", label=DROP_LABEL)]


def title(ctx) -> str:
    w = ctx.state.player.yiwen
    o = rules.openings().get(w.opening) if w is not None else None
    return JOURNAL_TITLE.format(title=o["title"]) if o else GONE_TITLE


def act(ctx, arg: str) -> list[str]:
    if arg == "drop":
        return drop(ctx)
    if arg == "open" and valid(ctx):
        w = ctx.state.player.yiwen
        return [rules.openings()[w.opening]["hook"]]
    return []


def drop(ctx) -> list[str]:
    """放下（總計畫「放下」）：①發掘者一幕都還沒寫：開場放回（free_found、free_today 不退）；②發掘者已有幾幕：照逾時提早公開；
    ③後來的人：只清眼前那一則（沒走完的那一列留著、不算足跡）。走完的收尾卡按「收起」也走這裡（只清眼前、不回話）。"""
    p = ctx.state.player
    w = p.yiwen
    if w is None or not w.opening:
        return []
    if _done(w):
        _clear(w)
        return []
    tale, opening = w.tale, w.opening
    store = store_of(ctx)
    if w.role == rules.FIND and tale == 0:
        yw = ctx.state.world.yiwen
        if yw is not None and opening in yw.taken and yw.taken[opening].by == _key(ctx):
            del yw.taken[opening]
            ctx._save_season()
    elif w.role == rules.FIND and store is not None:
        row = store.tale(tale)
        if row is not None and row["status"] == rules.WALKING:
            store.set_status(tale, rules.OPEN)
    _clear(w)
    return [_line(ctx, "drop", tale=tale)]


def on_sync(ctx, elapsed: float) -> list[str]:
    """眼前那一則不見了（旁檔不在、旁檔還原到比主檔舊、開場改版後不在內容檔、名額被收回、管理者整則撤下）：清掉、回 gone 一句（撤下的不給獎勵：
    清掉之後什麼都按不到）。發掘者還沒走完、世界那一格已經照逾時公開（不再是 walking）：也清掉（評審焦點 4 的同一條路）。
    異聞四：定論那條路第一步是自己的，補名望、行狀、江湖紀錄（一則一次，credited 記著；江湖史那一行世界那一格寫過了）。"""
    if not _on(ctx):
        return []
    _credit(ctx)
    w = ctx.state.player.yiwen
    if w is None or not w.opening:
        return []
    if valid(ctx):
        if not (w.role == rules.FIND and w.tale and not _done(w)):
            return []
        row = store_of(ctx).tale(w.tale)
        if row is None or row["status"] == rules.WALKING:
            return []
    tale = w.tale
    _clear(w)
    return [_line(ctx, "gone", tale=tale)]


def _credit(ctx) -> None:
    """定論的名望在主人下次同步時補（設計 6.1：同分紅的寫法）。credited 記「看過的定論」：不是自己的也記，免得每次同步都讀旁檔。"""
    yw = ctx.state.world.yiwen
    if yw is None or not yw.settled:
        return
    w = ctx.state.player.yiwen
    seen = set(w.credited) if w is not None else set()
    due = [tid for tid in yw.settled if int(tid) not in seen]
    if not due:
        return
    store = store_of(ctx)
    if store is None:
        return
    s, t, key = ctx.state, _t(ctx), _key(ctx)
    w = s.player.yiwen = s.player.yiwen or YiwenWalk()
    for tid in due:
        row = store.tale(int(tid))
        if row is None or row["verdict_node"] is None:
            if row is None or row["status"] == rules.SETTLED:
                w.credited.append(int(tid))  # 無定論、或旁檔不在：記成看過
            continue  # 快取還沒補寫（世界那一格下一步會補）：下次再看
        w.credited.append(int(tid))
        nodes = store.nodes(int(tid))
        ids = rules.path_of(nodes, int(row["verdict_node"]))
        first = next((n for n in nodes if ids and n["id"] == ids[0]), None)
        if first is None or first["by"] != key:
            continue
        o = rules.openings().get(row["opening"], {})
        title = o.get("title", "")
        answer = _words(ctx, store, first)
        lines = [VERDICT_FAME.format(title=title, answer=answer)] + renown.gain(s, ctx.content, "fame", t.verdict_fame)
        annals.note(s, ctx.content, annals.DEED, VERDICT_ANNAL.format(title=title), 3, place=row["place"])
        ctx._write(VERDICT_TITLE, lines)


def on_season_start(ctx, old) -> None:
    ctx.state.player.yiwen = None  # 不在 carried：新的一季本來就是空的（保險）


# ── 走一步（/api/do/yiwen_step；這一批是平鋪：進鎖就做，異聞二拆成三段式，請求與回應的鍵不變）──


def _grant(ctx, table: dict) -> list[str]:
    stats = rules.reward(table, ctx.content, ctx.state.world)
    if not stats:
        return []
    return core_rules.apply_effect(Effect(stats=stats), ctx.state, ctx.content, ctx.world)


def _luck_material(ctx, w: YiwenWalk, nid: int) -> list[str]:
    """寫成的那一幕是「順」：多一個 luck_material_tier 階的此地素材（屬性取地點素材的第一個；沒有就不給）。"""
    c = ctx.content
    loc = c.locations.get(w.place)
    mats = [m for m in (loc.materials if loc is not None else []) if m in c.materials]
    if not mats:
        return []
    mid = materials.tier_pick(c, c.materials[mats[0]].attribute, f"異聞｜{_season(ctx)}｜{w.tale}｜{nid}", _t(ctx).luck_material_tier)
    got = materials.grant(ctx.state, c, mid) if mid is not None else None
    return [got] if got else []


def _open_state(ctx, store, tale: int, node: int) -> str:
    """在這一則這一個節點底下開一條沒人走過的路，現在是 rules.FREE／MINE／FULL（rules.open_state；則還沒開＝發掘者第一步，FREE）。
    Joy 2026-11-30 拿掉問路香：每個人在每一則上免費開一條自己的路（per_player_branches），整則到 branch_cap 就滿。
    A 段、C 段、畫面都照它；C 段在鎖裡重數一次才算數，旁檔 add_node 再數一次。"""
    if not tale:
        return rules.FREE
    t = _t(ctx)
    nodes = store.nodes(tale)
    siblings = sum(1 for n in nodes if int(n["parent"]) == int(node))
    return rules.open_state(siblings, rules.branches_opened(nodes), rules.branches_opened(nodes, _key(ctx)), t.branch_cap,
                            t.per_player_branches)


_CLOSED_LINE = {rules.FULL: "full_here", rules.MINE: "mine_here"}


def step(ctx, body: dict, draft: rules.SceneDraft | None = None, screened: str = "") -> list[str]:
    """A＋C 在同一把鎖裡（不叫模型：B 段當成叫不到，draft 給 None 就寫替身）。異聞一的平鋪 op 與舊測試、scripts/try_yiwen.py --fake 用；
    伺服器的 /api/do/yiwen_step 走 routes.yiwen_step 的三段式（A step_request → B 鎖外 writer.write_scene → C apply_step）。"""
    req = step_request(ctx, body)
    if isinstance(req, list):
        return req
    return apply_step(ctx, req, None if isinstance(req, rules.Replay) else draft, screened)


def _choices_here(ctx, w: YiwenWalk, store):
    opening = rules.openings()[w.opening]
    here = store.node(w.node) if w.node else None
    return opening, here, rules.depth_of(here), rules.labels(opening, here)


def _tale_here(ctx, store, w: YiwenWalk, key: str, season: int) -> int:
    """A 段的「有效的則」：w.tale；還是 0 的時候，旁檔有這一季這一句、發掘者是自己的那一則（第 251 批 _reattach 的條件，只讀；真的接回在 C）。"""
    if w.tale or w.role != rules.FIND:
        return w.tale
    row = store.tale_by_opening(season, w.opening)
    if row is None or row["discoverer"] != key or row["status"] == rules.REMOVED:
        return 0
    return int(row["id"])


def step_request(ctx, body: dict) -> rules.YiwenRequest | rules.Replay | list[str]:
    """A 段（鎖內只讀，不寫任何東西）：驗眼前那一則、這一步、按的是哪一顆。已經有人寫過那一顆→Replay；擋下→回那一句（或空清單）；
    其餘開一張 YiwenRequest（順逆在這裡擲定，種子照異聞一）。自己說（pick "typed"）：speech.clean 之後過 typed_problem（擋下回 refuse_typed，
    不加 tries）、這一步被擋滿或寫不下去（別人的則）回 locked、被禁寫回 locked；字跟這一步某顆做法一樣就當成按那一顆。
    別人自己說的那一幕（pick "zhupi"）：text 要是這一步底下某個自己說的子節點的字，找不到回空清單。"""
    if not _on(ctx) or not valid(ctx):
        return []
    p, t, store = ctx.state.player, _t(ctx), store_of(ctx)
    w = p.yiwen
    if _done(w) or str(body.get("opening", "")) != w.opening or _int(body.get("node")) != w.node or _int(body.get("tale")) != w.tale:
        return []
    opening, here, depth, choices = _choices_here(ctx, w, store)
    if depth > rules.DEPTH:
        return []
    key, season, clock = _key(ctx), _season(ctx), _clock(ctx)
    tale = _tale_here(ctx, store, w, key, season)
    kids = store.children(tale, w.node) if tale else []
    pick, typed, text = body.get("pick"), False, ""
    state = _open_state(ctx, store, tale, w.node)
    if pick == "typed":
        text = speech.clean(body.get("text", ""))
        if rules.typed_problem(text, ctx.content, t) is not None:
            return [_line(ctx, "refuse_typed", tale=tale, node=w.node)]
        label, typed = text, text not in choices
        if typed and (w.tries >= t.typed_tries or state in _CLOSED_LINE or store.muted(key, clock)):
            if not any(n["pick"] == label for n in kids):
                return [_line(ctx, _CLOSED_LINE.get(state, "locked"), tale=tale, node=w.node)]
    elif pick == "zhupi":
        label = str(body.get("text", ""))
        if not any(n["pick"] == label and n["typed"] for n in kids):
            return []
    elif isinstance(pick, int) and not isinstance(pick, bool) and pick in (0, 1, 2) and pick < len(choices):
        label = choices[pick]
    else:
        return []
    child = next((n for n in kids if n["pick"] == label), None)
    if child is not None:
        return rules.Replay(season=season, key=key, opening=w.opening, tale=tale, node=w.node, pick=label)
    if state in _CLOSED_LINE:
        return [_line(ctx, _CLOSED_LINE[state], tale=tale, node=w.node)]
    luck = rules.GOOD if rules.roll("yiwen", season, key, tale or w.opening, w.node).random() < t.luck_good else rules.BAD
    nodes = store.nodes(tale) if tale else []
    by_id = {n["id"]: n for n in nodes}
    path = [by_id[nid] for nid in rules.path_of(nodes, w.node)] if w.node else []
    typed_words = tuple(n["pick"] for n in path if n["typed"]) + ((label,) if typed else ())
    known = (str(opening.get("hook", "")), str(opening.get("title", ""))) + typed_words
    prompt = rules.build_prompt(opening, path, rules.ledger_of(path), label, typed, luck, depth,  # 第 264 批②(b)：替身沒有帳，往上找
                                place=_place_name(ctx, w.place))
    return rules.YiwenRequest(season=season, key=key, opening=w.opening, tale=tale, parent=w.node, depth=depth, pick=label, typed=typed,
                              text=text if typed else "", luck=luck, branch=bool(kids), prompt=prompt, known=known, typed_words=typed_words)


def apply_step(ctx, req, draft: rules.SceneDraft | None, screened: str) -> list[str]:
    """C 段（鎖內重驗再寫）：同一季、開關與章、眼前還是那一則那一個節點（發掘的第一幕：名額還是自己的，被放回→gone 並清眼前）。
    那一顆已經有子節點：當重放（A 開的是新單＝B 中間被別人寫掉，多回 taken 那一句）。自己說的：審字 bad 或模型回 improper→不寫、tries 加一、
    refuse_typed；被擋滿、被禁寫→locked。其餘寫一幕：draft 是 None 或 problems 非空存替身（模型的字不存），合格存模型的字。"""
    s, p, t = ctx.state, ctx.state.player, _t(ctx)
    w = p.yiwen
    if not _on(ctx) or w is None or not w.opening or _season(ctx) != req.season or w.opening != req.opening or w.node != req.node:
        return []
    if not valid(ctx):
        if w.role == rules.FIND and w.tale == 0:  # B 中間世界那一格把名額放回了
            _clear(w)
            return [_line(ctx, "gone")]
        return []
    if _done(w):
        return []
    store, key, season, clock = store_of(ctx), _key(ctx), _season(ctx), _clock(ctx)
    if key != req.key:
        return []
    if w.tale == 0:
        _reattach(ctx, store, w, key, season)
    if w.tale != req.tale:
        return []
    opening, here, depth, _ = _choices_here(ctx, w, store)
    label = req.pick
    child = next((n for n in store.children(w.tale, w.node) if n["pick"] == label), None) if w.tale else None
    out: list[str] = []
    if child is not None:
        if not isinstance(req, rules.Replay):
            out.append(_line(ctx, "taken"))  # B 中間別人先寫了這一步：照那一幕重放
        out += _replay(ctx, w, child)
        nid, ndepth = child["id"], int(child["depth"])
    elif isinstance(req, rules.Replay):
        return []
    else:
        state = _open_state(ctx, store, w.tale, w.node)  # C 段重數（設計 2.2.5：同時開不同的路，A 看到的不算數）
        if state in _CLOSED_LINE:
            return [_line(ctx, "full_paths" if state == rules.FULL else "mine_here", tale=w.tale, node=w.node)]
        if req.typed and (w.tries >= t.typed_tries or store.muted(key, clock)):
            return [_line(ctx, "locked", tale=w.tale, node=w.node)]
        if req.typed and (screened == "bad" or (draft is not None and draft.verdict == rules.IMPROPER)):
            w.tries += 1
            return [_line(ctx, "refuse_typed", tale=w.tale, node=w.node)]
        if _seek_claim(ctx, w) and _broken(draft):
            return [_line(ctx, "paid_retry", tale=w.tale, node=w.node)]  # 尋異符那一幕要真的寫成：替身不寫、符不扣
        got = _write_node(ctx, store, w, req, opening, depth, draft, here=here)
        if isinstance(got, list):
            return got
        nid, ndepth, written = got
        out += written
    store.step_walk(tale=w.tale, account=key, season=season, node=nid, at=clock)
    w.node, w.tries = nid, 0
    if ndepth >= rules.DEPTH:
        out += _finish(ctx, store, w, nid)
    return out


def busy_line(ctx, req: rules.YiwenRequest) -> str:
    """B 段說書人接不下去時那一句（busy 那一組，照這一則這一步挑；只讀季數）。"""
    return rules.fill(rules.pick_line(rules.lines(), "busy", season=req.season, tale=req.tale, node=req.parent))


def _replay(ctx, w: YiwenWalk, child: dict) -> list[str]:
    """重放：零等待，當場畫出存下來的那一幕（回聲一句；第一次重放這一幕給 per_replay）。"""
    out = [_line(ctx, "echo", tale=w.tale, node=child["id"], pick=child["pick"])]
    if child["id"] not in w.paid_scenes:
        w.paid_scenes.append(child["id"])
        out += _grant(ctx, _t(ctx).per_replay)
    return out


def _broken(draft: rules.SceneDraft | None) -> bool:
    """這一幕要寫替身（叫不到、寫壞、兩次都沒過檢查）。"""
    return draft is None or bool(draft.problems) or len(draft.text) != 2


def _seek_claim(ctx, w: YiwenWalk) -> bool:
    """眼前這一則是帶尋異符撞見、第一幕還沒寫（寫成那一刻才扣符，設計 12.3 第 5 題）。"""
    if w.role != rules.FIND or w.tale:
        return False
    yw = ctx.state.world.yiwen
    claim = yw.taken.get(w.opening) if yw is not None else None
    return claim is not None and claim.seek and claim.by == _key(ctx)


def _write_node(ctx, store, w: YiwenWalk, req: rules.YiwenRequest, opening: dict, depth: int, draft: rules.SceneDraft | None,
                here: dict | None = None):
    """寫一幕（替身與模型的字共用）：發掘的第一幕先開則；回 (節點 id, 深度, 回話) 或擋下的那一句（list）。
    here 是上一個節點（開場是 None；第 264 批：替身的做法從它來）。"""
    s, p, t = ctx.state, ctx.state.player, _t(ctx)
    key, season, clock = _key(ctx), _season(ctx), _clock(ctx)
    label, luck = req.pick, req.luck
    out: list[str] = []
    if w.tale == 0:
        yw = s.world.yiwen
        claim = yw.taken.get(w.opening) if yw is not None else None
        try:
            w.tale = store.open_tale(season=season, opening=w.opening, place=w.place, by=key, shown=p.name,
                                     at=claim.at if claim is not None else clock)
        except Taken:
            _clear(w)
            return [_line(ctx, "taken")]
        if claim is not None:
            claim.tale = w.tale
            if claim.seek and claim.by == key:  # 尋異符：第一幕寫成（開則）這一刻才扣（設計 7.1）
                if ctx.wallet.consume(rules.SEEK_TOKEN, tale=w.tale, opening=w.opening) is not None:
                    w.seeks_used += 1
                    out.append(SEEK_USED)
            ctx._save_season()
    thing = opening.get("thing_word", "")
    if draft is None or draft.problems or len(draft.text) != 2:  # 寫壞、叫不到、兩次都沒過：替身（模型的字不存）
        group = "broken_end" if depth >= rules.DEPTH else "broken"  # 第 264 批①：第三步的替身讀起來是這件事收了
        text = [_line(ctx, group, tale=w.tale, node=w.node, pick=label, thing=thing)]
        options = rules.fallback_options(rules.lines(), season=season, tale=w.tale, node=w.node, thing=thing) if depth < rules.DEPTH else []
        if options and depth >= 2:  # 第 264 批②(a)：上一幕的做法照理都還做得到（替身說的是「還在原處」）
            options = rules.stand_in_options(here, label, options, sets=rules.fallback_sets(rules.lines(), thing=thing))  # 第 268 批①
        ledger, fallback = [], True
    else:
        text = list(draft.text)
        options = list(draft.options) if depth < rules.DEPTH else []
        ledger, fallback = (list(draft.ledger) if depth < rules.DEPTH else []), False
    own = w.own_from >= 0
    got = store.add_node(tale=w.tale, parent=w.node, depth=depth, pick=label, typed=req.typed, by=key, shown=p.name, luck=luck, text=text,
                         options=options, ledger=ledger, fallback=fallback, at=clock, branch_cap=t.branch_cap,
                         per_player=t.per_player_branches)
    if got.kind in ("full", "mine"):
        return [_line(ctx, "full_paths" if got.kind == "full" else "mine_here", tale=w.tale, node=w.node)]
    if got.kind != "new":
        return [_line(ctx, "taken")]
    if not own:
        w.own_from = w.node  # 接著別人停下的地方寫：從這裡往下是自己的路
    nid = got.node["id"]
    out = list(text) + out
    if nid not in w.paid_scenes:
        w.paid_scenes.append(nid)
        out += _grant(ctx, t.per_scene)
        if luck == rules.GOOD:
            out += _luck_material(ctx, w, nid)
    return nid, depth, out


def _reattach(ctx, store, w: YiwenWalk, key: str, season: int) -> None:
    """第 251 批②：發掘者第一步已寫進旁檔（開則＋第一幕）、主交易卻撤回了（存檔失敗、行程被砍）：存檔的 w.tale 回到 0，
    旁檔卻有這一季這一句、發掘者是自己的那一則。接回——w.tale 指回去，已經在旁檔的幕由 step 走重放（不重寫、不另開、不多佔名額）；
    世界那一格有就把 tale 補上（已經是就不寫），沒有就補記一格。那一則是別人的、被拿掉的：不接，step 照舊開則撞 Taken。"""
    if w.role != rules.FIND:
        return
    row = store.tale_by_opening(season, w.opening)
    if row is None or row["discoverer"] != key or row["status"] == rules.REMOVED:
        return
    w.tale = int(row["id"])
    yw = ctx.state.world.yiwen = ctx.state.world.yiwen or YiwenWorld()
    claim = yw.taken.get(w.opening)
    if claim is None:
        yw.taken[w.opening] = YiwenClaim(by=key, at=float(row["discovered_at"]), tale=w.tale)
    elif claim.tale == w.tale:
        return
    else:
        claim.tale = w.tale
    ctx._save_season()


def _finish(ctx, store, w: YiwenWalk, leaf: int) -> list[str]:
    """走完三步：收場句；第一次走完給獎勵、記足跡；發掘者的那一則改成公開，多名望、行狀、江湖史一行。"""
    s, p, t = ctx.state, ctx.state.player, _t(ctx)
    out = [_line(ctx, "close", tale=w.tale, node=leaf)]
    tale = store.tale(w.tale)
    o = rules.openings()[w.opening]
    first = store.finish_walk(tale=w.tale, account=_key(ctx), side=ctx._side() or "", at=_clock(ctx)) and w.tale not in w.done
    if tale is not None and tale["status"] == rules.WALKING and w.role == rules.FIND:
        store.set_status(w.tale, rules.OPEN)
    if w.tale not in w.done:
        w.done.append(w.tale)
    if not first:
        return out
    gains: list[str] = []
    if tale is not None and tale["discoverer"] == _key(ctx):
        gains += _grant(ctx, t.finish_first)
        gains += renown.gain(s, ctx.content, "fame", t.discover_fame)
        annals.note(s, ctx.content, annals.DEED, FIRST_ANNAL.format(title=o["title"]), 3, place=w.place)
        s.world.chronicle.append(Rumor(time=s.world.time, text=CHRONICLE.format(who=p.name, title=o["title"])))
        ctx._save_season()
    else:
        gains += _grant(ctx, t.finish)
    ctx._write(JOURNAL_TITLE.format(title=o["title"]), out + gains)
    return out + gains


def _int(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return -1


# ── 畫面那一份（main.yiwen）──


def status(ctx) -> dict:
    if not _on(ctx):
        return {}
    return {"yiwen": {"card": card(ctx), "seek": seek_view(ctx), "book": book_brief(ctx)}}


def book_brief(ctx) -> dict:
    """異聞錄那一顆入口（第 286 批）：這一季幾則、定論了幾則；mine 是自己走過、已經定論的那幾則（畫面拿來亮紅點，看過記在瀏覽器）。
    只讀世界那一格與旁檔，旁檔不在就是空的。"""
    store = store_of(ctx)
    now = _season(ctx)
    yw = ctx.state.world.yiwen
    settled = set(yw.settled) if yw is not None else set()
    rows = store.tales(now) if store is not None else []
    walked = {int(w["tale"]) for w in store.walks_of(_key(ctx), now)} if store is not None else set()
    return {"tales": len(rows), "settled": sum(1 for r in rows if str(r["id"]) in settled),
            "mine": sorted(t for t in walked if str(t) in settled)}


def card(ctx) -> dict | None:
    if not valid(ctx):
        return None
    w = ctx.state.player.yiwen
    store, key, season = store_of(ctx), _key(ctx), _season(ctx)
    o = rules.openings()[w.opening]
    kind = _kind(ctx, w.place)
    place = _place_name(ctx, w.place)
    nodes = store.nodes(w.tale) if w.tale else []
    by_id = {n["id"]: n for n in nodes}
    path = rules.path_of(nodes, w.node) if w.node else []
    steps = store.steps(w.tale) if w.tale else {}
    scenes = []
    for nid in path:
        n = by_id[nid]
        mine = n["by"] == key
        zhupi = int(n["depth"]) == 1
        words = _words(ctx, store, n)
        text, summary = _scene_text(ctx, n, o)
        scenes.append({
            "node": nid, "depth": int(n["depth"]), "pick": words, "who": n["by_shown"], "zhupi": zhupi,
            "zhupi_text": (SAID.format(words=words) if mine else _line(ctx, "zhupi", tale=w.tale, node=nid, who=n["by_shown"], words=words)) if zhupi else "",
            "echo": "" if mine else _line(ctx, "echo", tale=w.tale, node=nid, pick=words),
            "luck": rules.LUCK_SEAL.get(n["luck"], ""), "text": text, "summary": summary, "hidden": n["hidden"], "replay": not mine,
            # 異聞四：這一段讀不通、檢舉（看過的人才按得到：走到這一幕就是看過）；words：這一步有沒有玩家的原話可檢舉
            "report": {"done": sorted(store.reported(nid, key)), "words": bool(n["typed"] or zhupi)},
        })
    here = by_id.get(w.node)
    depth = rules.depth_of(here)
    done = _done(w)
    choices = []
    t = _t(ctx)
    typed_state = "off"
    state = rules.FREE
    if not done and depth <= rules.DEPTH:
        kids = {n["pick"]: n for n in store.children(w.tale, w.node)} if w.tale else {}
        state = _open_state(ctx, store, w.tale, w.node)  # 異聞三：沒人走過的那幾顆一起是 free／incense／full
        labels = rules.labels(o, here)
        for i, label in enumerate(labels):
            kid = kids.get(label)
            if kid is not None:
                choices.append({"i": i, "label": label, "state": "walked", "by": kid["by_shown"], "steps": steps.get(kid["id"], 0),
                                "shown": _words(ctx, store, kid)})
            else:
                choices.append({"i": i, "label": label, "state": state, "by": "", "steps": 0})
        for label, kid in kids.items():  # 自己說寫成的那幾幕：各一塊路牌（送 pick "zhupi"＋那一句）
            if kid["typed"] and label not in labels:
                choices.append({"i": "zhupi", "label": label, "state": "walked", "by": kid["by_shown"], "steps": steps.get(kid["id"], 0), "typed": True,
                                "shown": _words(ctx, store, kid)})
        if state in _CLOSED_LINE:
            typed_state = "locked"
        elif w.tries >= t.typed_tries or store.muted(key, _clock(ctx)):
            typed_state = "spent"
        else:
            typed_state = "open"
    walkers = sum(store.footprints(w.tale).values()) if w.tale else 0
    frame = _line(ctx, "first_frame") if w.role == rules.FIND else _line(ctx, f"trail_frame.{kind}", tale=w.tale, place=place)
    return {
        "opening": w.opening, "tale": w.tale, "title": o["title"], "place": w.place, "place_name": place, "kind": kind,
        "kind_word": rules.KINDS.get(kind, ""), "mark": "first" if w.role == rules.FIND else "trail", "frame": frame, "hook": o["hook"],
        "walkers": walkers, "depth": min(depth, rules.DEPTH), "node": w.node, "scenes": scenes, "choices": choices,
        "typed": {"state": typed_state, "max": t.typed_max, "tries_left": max(0, t.typed_tries - w.tries)},
        "done": done, "close": _line(ctx, "close", tale=w.tale, node=w.node) if done else "", "gains": "",
        "left": _left(ctx, nodes), "tree": _tree(ctx, nodes, steps, path, o) if done else None,  # 全圖只在走完的收尾卡上（不先劇透）
        "verdict": _card_verdict(ctx, store, w) if done else None,  # 異聞四：全圖最上面的定論框（或「眾說・再過幾天」）
    }


def _card_verdict(ctx, store, w: YiwenWalk) -> dict | None:
    row = store.tale(w.tale) if w.tale else None
    if row is None:
        return None
    yw = ctx.state.world.yiwen
    return _verdict_view(ctx, store, row, _season(ctx), yw.settled.get(str(w.tale)) if yw is not None else None)


def _left(ctx, nodes: list[dict]) -> dict:
    """這一則還能開幾條岔路、自己還能不能開（全圖最底下那一塊）。"""
    t = _t(ctx)
    opened = rules.branches_opened(nodes)
    mine = rules.branches_opened(nodes, _key(ctx))
    return {"branches": max(0, t.branch_cap - opened), "mine": max(0, t.per_player_branches - mine), "opened": opened}


def _tree(ctx, nodes: list[dict], steps: dict, path: list[int], opening: dict) -> dict:
    """全圖（設計 2.3；丙版）：走到底的路、沒人走過的岔路（只有做法，不放正文）。"""
    store = store_of(ctx)
    return _hide_tree(ctx, store, nodes, rules.tree(nodes, steps, store.footprints(ctx.state.player.yiwen.tale), path, _key(ctx),
                                                     list(opening.get("guesses", []))))


def _hide_tree(ctx, store, nodes: list[dict], tree: dict) -> dict:
    """全圖上被遮的原話換 removed 那一句（異聞四）。"""
    by_id = {n["id"]: n for n in nodes}
    for p in tree["paths"]:
        for st in p["steps"]:
            st["label"] = _words(ctx, store, by_id[st["node"]])
        p["label"] = p["steps"][-1]["label"] if p["steps"] else p["label"]
    return tree


# ── 尋異符（設計 7.1：「帶著尋異符｜不帶」那一條；選擇存在 YiwenWalk.seek_on）──


def seek_view(ctx) -> dict | None:
    """手上有尋異符、或選了帶著，才有這一條（main.yiwen.seek）。"""
    w = ctx.state.player.yiwen
    have = len(ctx.wallet.tokens(rules.SEEK_TOKEN))
    on = bool(w is not None and w.seek_on)
    if not have and not on:
        return None
    used = w.seeks_used if w is not None else 0
    return {"have": have, "on": on, "left": max(0, _t(ctx).seek_per_player - used), "closed": _season_closed(ctx)}


def set_seek(ctx, on: bool) -> list[str]:
    """yiwen:seek:on／off（不在選單上，choose_unlisted 接走；不叫模型、不花體力）。"""
    p = ctx.state.player
    if on and not ctx.wallet.tokens(rules.SEEK_TOKEN):
        return []
    w = p.yiwen = p.yiwen or YiwenWalk()
    w.seek_on = on
    return [_line(ctx, "seek_on" if on else "seek_off")]


# ── 異聞四（第 285 批）：定論、兆頭、逾時收回（世界那一格）──


def _place_of(content, loc_id: str) -> str:
    loc = content.locations.get(loc_id)
    return loc.name if loc is not None else loc_id


def _armies(content) -> tuple[str, ...]:
    """給邊的兩軍：劇本裡有陣營目標（goals）的陣營（官軍、黃巾）；散人與沒有目標的陣營不算邊（設計 6.3 第 1 條）。"""
    return tuple(f.id for f in content.scenario.factions if f.goals)


def world_step(vehicle, content, world_store, step) -> None:
    """WORLD_ORDER["step"] 那一格（設計 6.4；總計畫「異聞四」）：①撞見滿 verdict_hours 還沒定論的則定論、給兆頭；②撞見滿 pending_hours
    還沒寫完的：一幕都沒有的放回開場的名額、有幕的公開。這一格跑在 catch_up_season 的全服交易裡：旁檔的錯一律吞掉記一行（不印誰）、
    下一步再試，不准撤回全服補算；每一則各自一個 try。先讀後寫：決定只看全服狀態（settled、taken），旁檔的 settled／status 是快取、寫在最後。"""
    try:
        world = vehicle.world
        if not rules.on(content, world) or world.yiwen is None:
            return
        store = store_of_world(world_store)
        if store is None:
            return
        season = int(world_store.get_season_number())
    except Exception:  # noqa: BLE001
        _log.warning("異聞：世界那一格讀不到季或旁檔，下一步再試", exc_info=True)
        return
    t, yw, clock = content.config.yiwen, world.yiwen, rules.season_clock(world, content)
    try:
        tales = {int(x["id"]): x for x in store.tales(season)}
    except Exception:  # noqa: BLE001
        _log.warning("異聞：旁檔讀不到，下一步再試", exc_info=True)
        tales = None
    for opening, claim in list(yw.taken.items()):
        try:
            if claim.tale == 0:
                if clock - claim.at >= t.pending_hours * rules.HOUR:
                    del yw.taken[opening]  # 一幕都沒寫：放回這一句開場的名額（全服）
                continue
            if tales is None:
                continue
            row = tales.get(int(claim.tale))
            if row is None or row["status"] == rules.REMOVED:
                continue
            if row["status"] == rules.WALKING and clock - claim.at >= t.pending_hours * rules.HOUR:
                with _quiet("公開"):
                    store.set_status(int(claim.tale), rules.OPEN)  # 有幕的照已寫的公開（旁檔；主交易撤回也無害，下一步條件照樣成立）
            if str(claim.tale) not in yw.settled and clock - claim.at >= t.verdict_hours * rules.HOUR:
                _settle(vehicle, content, store, row, claim, season, clock)
        except Exception:  # noqa: BLE001
            _log.warning("異聞：一則定論失敗，下一步再試", exc_info=True)


class _quiet:
    """旁檔的寫：失敗記一行就算了（決定時從不讀它）。"""

    def __init__(self, what: str):
        self.what = what

    def __enter__(self):
        return self

    def __exit__(self, kind, exc, tb):
        if exc is not None and isinstance(exc, Exception):
            _log.warning("異聞：旁檔寫「%s」失敗，略過", self.what, exc_info=(kind, exc, tb))
            return True
        return False


def _settle(vehicle, content, store, row: dict, claim: YiwenClaim, season: int, clock: float) -> None:
    """一則定論（設計 2.3、6.3）：讀旁檔（幕、足跡、陣營）→ 推線與記號（全服，中間不碰旁檔）→ 傳聞、江湖史 → 最後寫旁檔快取。"""
    t, world = content.config.yiwen, vehicle.world
    tid = int(row["id"])
    nodes = store.nodes(tid)
    feet = store.footprints(tid)
    leaf = rules.verdict_leaf(nodes, feet, t.fallback_max_per_path)
    sides = store.leaf_sides(tid, leaf) if leaf is not None else {}
    o = rules.openings().get(row["opening"], {})
    place = _place_of(content, row["place"])
    thing = o.get("thing_word", "")
    side = rules.omen_side(sides, _armies(content), t.omen_margin, t.omen_min_steps) if leaf is not None else ""
    answer = ""
    if leaf is not None:
        by_id = {n["id"]: n for n in nodes}
        first = by_id[rules.path_of(nodes, leaf)[0]]
        answer = _removed_or(first, "words", first["pick"], season, tid)
    if side:
        line = core_rules.resolve_trend(content, world, "front", row["place"])
        if line is not None:
            goals = next((f.goals for f in content.scenario.factions if f.id == side), {})
            direction = core_rules.resolve_goals(content, world, goals).get(line, 0)
            if direction:
                core_rules.change_trend(vehicle, content, line, direction * t.omen_push)
    world.yiwen.settled[str(tid)] = YiwenSettled(at=clock, side=side)  # 緊接著推線：推了就一定記了、記了就不會再推
    table = rules.lines()
    if leaf is None:
        rumor = rules.fill(rules.pick_line(table, "no_verdict", season=season, tale=tid, node=0), place=place, thing=thing)
    elif side:
        rumor = rules.fill(rules.pick_line(table, "omen", season=season, tale=tid, node=leaf), place=place, thing=thing, answer=answer)
    else:
        rumor = rules.fill(rules.pick_line(table, "omen_none", season=season, tale=tid, node=leaf), place=place, thing=thing)
    core_rules.add_rumor(vehicle, rumor, row["place"], content=content, layer="local", named=False)
    if leaf is not None:
        world.chronicle.append(Rumor(time=world.time, text=VERDICT_CHRONICLE.format(title=o.get("title", ""), answer=answer)))
    with _quiet("定論"):
        store.settle(tid, node=leaf, side=side, at=clock)


def _removed_or(node: dict, target: str, words: str, season: int, tid: int) -> str:
    """這一處被遮（檢舉到門檻、管理者下架）：換 removed 那一句（不替他猜一個最接近的，設計 3.4）。"""
    if target in str(node.get("hidden") or "").split():
        return rules.pick_line(rules.lines(), "removed", season=season, tale=tid, node=node["id"])
    return words


def _words(ctx, store, node: dict) -> str:
    return _removed_or(node, "words", node["pick"], _season(ctx), int(node["tale"]))


def _scene_text(ctx, node: dict, opening: dict) -> tuple[list[str], str]:
    """一幕畫出來的正文與梗概：遮起來的換 removed，讀不通到門檻的換 summary（不刪原文，旁檔留著）。"""
    marks = set(str(node.get("hidden") or "").split())
    tid, nid = int(node["tale"]), node["id"]
    if "scene" in marks:
        return [_line(ctx, "removed", tale=tid, node=nid)], ""
    if "unreadable" in marks:
        words = _words(ctx, store_of(ctx), node)
        return [], _line(ctx, "summary", tale=tid, node=nid, who=node["by_shown"], pick=words, thing=opening.get("thing_word", ""))
    return list(node["text"]), ""


def _verdict_view(ctx, store, row: dict, season: int, settled: YiwenSettled | None) -> dict:
    """定論框那一塊（全圖最上面、異聞錄的卡）：frame（定論了才有）、omen（給了邊才有）、pending（還沒到時間）、unsettled（季末未定）。"""
    tid = int(row["id"])
    o = rules.openings().get(row["opening"], {})
    place, thing = _place_of(ctx.content, row["place"]), o.get("thing_word", "")
    out = {"frame": None, "omen": None, "pending": None, "unsettled": False, "none": None}
    done = settled is not None or row["status"] == rules.SETTLED
    if done:
        leaf = row["verdict_node"]
        if leaf is None and settled is not None:  # 快取還沒補：照全服的記號在，現算一次葉子（只給畫面看）
            leaf = rules.verdict_leaf(store.nodes(tid), store.footprints(tid), _t(ctx).fallback_max_per_path)
        if leaf is None:
            out["none"] = _line(ctx, "no_verdict", tale=tid, node=0, place=place, thing=thing)
            return out
        nodes = store.nodes(tid)
        by_id = {n["id"]: n for n in nodes}
        ids = rules.path_of(nodes, int(leaf))
        first = by_id.get(ids[0]) if ids else None
        if first is None:
            return out
        n = store.footprints(tid).get(int(leaf), 0)
        frame = _line(ctx, "verdict", tale=tid, node=int(leaf), place=place, place_word=o.get("place_word", ""), thing=thing,
                      answer=_words(ctx, store, first), who=first["by_shown"], n=rules.zh_number(n))
        out["frame"] = frame + VERDICT_WALKERS.format(n=rules.zh_number(n))
        side = settled.side if settled is not None else (row["verdict_side"] or "")
        out["omen"] = OMEN_NOTE if side else None
        out["leaf"] = int(leaf)
        return out
    if season != _season(ctx) or bool(ctx.state.world.ended):
        out["unsettled"] = True
        out["pending"] = _line(ctx, "unsettled", tale=tid, node=0)
        return out
    yw = ctx.state.world.yiwen
    claim = yw.taken.get(row["opening"]) if yw is not None else None
    at = claim.at if claim is not None else float(row["discovered_at"])
    left = at + _t(ctx).verdict_hours * rules.HOUR - _clock(ctx)
    days = math.ceil(left / rules.DAY) if left > 0 else 0
    out["days_left"] = days
    out["pending"] = _line(ctx, "pending", tale=tid, node=0, days=DAYS_LEFT.format(n=rules.zh_number(days)) if days >= 1 and left >= rules.DAY else DAYS_SOON)
    return out


# ── 讀不通、檢舉（設計 5.2、5.3）──

REPORT_TARGETS = ("scene", "words")
REPORT_KINDS = ("unreadable", "abuse")


def report(ctx, nid: int, target: str, kind: str) -> list[str] | None:
    """按「這一段讀不通」（scene／unreadable）或「檢舉」（scene 或 words／abuse）。只有看過這一幕的人按得到，一人一處一種一次，按了什麼都不給。
    回 None＝找不到（沒看過、不是這一季、不在）：路由回 404 同一句。"""
    if not _on(ctx) or target not in REPORT_TARGETS or kind not in REPORT_KINDS or (kind == "unreadable" and target != "scene"):
        return None
    store = store_of(ctx)
    node = store.node(nid) if store is not None else None
    if node is None:
        return None
    row = store.tale(int(node["tale"]))
    key = _key(ctx)
    if row is None or int(row["season"]) != _season(ctx) or row["status"] == rules.REMOVED or key not in store.viewers(int(row["id"]), nid):
        return None
    if target == "words" and not (node["typed"] or int(node["depth"]) == 1):
        return None  # 原話只有第一步的答案與自己說的那幾句
    t = _t(ctx)
    store.report(tale=int(row["id"]), node=nid, target=target, kind=kind, by=key, at=_clock(ctx))
    marks = store.marks(nid)
    n = store.report_count(nid, target, kind)
    if kind == "unreadable":
        if n >= t.unreadable_reports and n >= len(store.viewers(int(row["id"]), nid)) * t.unreadable_share:
            store.set_marks(nid, add=("unreadable",))
    elif n >= t.abuse_hide_reports and f"keep:{target}" not in marks:
        store.set_marks(nid, add=(target,))  # 先遮起來，等管理者看
    return [_line(ctx, "reported", tale=int(row["id"]), node=nid)]


# ── 管理者（管理頁「異聞檢舉」）──


def admin_reports(ctx) -> list[dict]:
    """還沒處理的檢舉，一處一筆：哪一則、哪一幕、原文（遮了也給管理者看）、幾個人、遮了沒、寫的人現在禁不禁寫。"""
    if not ctx.is_admin() or not _on(ctx):
        return []
    store = store_of(ctx)
    if store is None:
        return []
    out = []
    clock = _clock(ctx)
    for r in store.open_reports():
        node = store.node(int(r["node"]))
        row = store.tale(int(r["tale"]))
        if node is None or row is None:
            continue
        o = rules.openings().get(row["opening"], {})
        out.append({"node": node["id"], "tale": row["id"], "target": r["target"], "count": int(r["n"]), "title": o.get("title", ""),
                    "place": _place_of(ctx.content, row["place"]), "season": int(row["season"]), "depth": int(node["depth"]),
                    "who": node["by_shown"], "words": node["pick"], "text": list(node["text"]),
                    "hidden": r["target"] in set(str(node["hidden"] or "").split()), "removed": row["status"] == rules.REMOVED,
                    "muted": store.muted(node["by"], clock)})
    return out


def _admin_note(ctx, lines: list[str]) -> list[str]:
    ctx._write(ADMIN_TITLE, lines)  # 都寫管理者的江湖紀錄（設計 5.3）
    return lines


def admin_remove(ctx, nid: int, target: str) -> list[str]:
    if not ctx.is_admin():
        return [ADMIN_ONLY]
    store = store_of(ctx)
    if store is None or target not in REPORT_TARGETS or store.node(nid) is None:
        return [ADMIN_DONE["none"]]
    store.set_marks(nid, add=(target,), drop=(f"keep:{target}",))
    n = store.resolve(nid, target, "remove")
    return _admin_note(ctx, [ADMIN_DONE[target].format(n=n)])


def admin_remove_tale(ctx, tid: int) -> list[str]:
    """下架整則：不再撞得見、異聞錄只留標題；走在半路的人下次同步時放手（valid 看 REMOVED）；兆頭已給的不收回。"""
    if not ctx.is_admin():
        return [ADMIN_ONLY]
    store = store_of(ctx)
    row = store.tale(tid) if store is not None else None
    if row is None:
        return [ADMIN_DONE["none"]]
    store.set_status(tid, rules.REMOVED)
    n = store.resolve_tale(tid, "remove")
    title = rules.openings().get(row["opening"], {}).get("title", "")
    return _admin_note(ctx, [ADMIN_DONE["tale"].format(title=title, n=n)])


def admin_keep(ctx, nid: int, target: str) -> list[str]:
    if not ctx.is_admin():
        return [ADMIN_ONLY]
    store = store_of(ctx)
    if store is None or target not in REPORT_TARGETS or store.node(nid) is None:
        return [ADMIN_DONE["none"]]
    store.set_marks(nid, add=(f"keep:{target}",), drop=(target,))
    n = store.resolve(nid, target, "keep")
    return _admin_note(ctx, [ADMIN_DONE["keep"].format(n=n)])


def admin_mute(ctx, name: str, days: float | None) -> list[str]:
    """禁某人寫異聞 days 天（季鐘；None 照 mute_days_default，0 是解開）：撞見照樣撞見，自己說與開岔路灰掉。"""
    if not ctx.is_admin():
        return [ADMIN_ONLY]
    store = store_of(ctx)
    if store is None:
        return [ADMIN_DONE["none"]]
    try:
        target = CharacterStore(ctx.world.db).load(name)
    except Exception:  # noqa: BLE001  讀不懂的舊存檔：當作找不到
        target = None
    if target is None:
        return [ADMIN_DONE["who"].format(name=name)]
    key, shown = name_key(target.player.name), target.player.name
    days = _t(ctx).mute_days_default if days is None else float(days)
    if days <= 0:
        store.unmute(key)
        return _admin_note(ctx, [ADMIN_DONE["unmute"].format(name=shown)])
    store.mute(key, _clock(ctx) + days * rules.DAY, by=_key(ctx), at=_clock(ctx))
    return _admin_note(ctx, [ADMIN_DONE["mute"].format(name=shown, days=rules.zh_number(int(days)) if days == int(days) else days)])


# ── 異聞錄（/api/yiwen/book、/api/yiwen/tale/{tid}；設計 2.4）──


def _card_path(ctx, store, row: dict, view: dict) -> int | None:
    """卡上那一條（朱批與定論只取算數的路，設計 4.5）：定論那條；沒定論取足跡最多而且算數的那條；都不算數是 None。"""
    if view.get("leaf") is not None:
        return int(view["leaf"])
    tid = int(row["id"])
    return rules.verdict_leaf(store.nodes(tid), store.footprints(tid), _t(ctx).fallback_max_per_path)


def book(ctx, season: int | None = None) -> dict | None:
    """這一季（或往季）的每一則一張卡：標題、地點、開場那一句、朱批（算數的那條路第一步）、走過幾人、定論或還有幾天、季末未定、撤下。
    卡上不放任何一幕的正文（正文只在全圖裡、只給自己走過的）。"""
    if not _on(ctx):
        return None
    store = store_of(ctx)
    now = _season(ctx)
    season = now if season is None else int(season)
    out = {"season": season, "current": season == now, "tales": [], "past": [x for x in (store.seasons() if store else []) if x < now]}
    if store is None:
        return out
    yw = ctx.state.world.yiwen
    walked = {int(w["tale"]) for w in store.walks_of(_key(ctx), season)}
    out["past_brief"] = [_past_brief(ctx, store, x) for x in sorted(out["past"], reverse=True)]
    for row in store.tales(season):
        tid = int(row["id"])
        o = rules.openings().get(row["opening"], {})
        card_out = {"tid": tid, "title": o.get("title", ""), "place_name": _place_of(ctx.content, row["place"]),
                    "kind_word": rules.KINDS.get(_kind(ctx, row["place"]), ""), "removed": row["status"] == rules.REMOVED}
        if card_out["removed"]:
            card_out["removed_line"] = _line(ctx, "tale_removed", tale=tid, node=0)
            out["tales"].append(card_out)
            continue
        settled = yw.settled.get(str(tid)) if (yw is not None and season == now) else None
        view = _verdict_view(ctx, store, row, season, settled)
        leaf = _card_path(ctx, store, row, view)
        zhupi = None
        if leaf is not None:
            nodes = store.nodes(tid)
            ids = rules.path_of(nodes, leaf)
            first = next((n for n in nodes if n["id"] == ids[0]), None)
            if first is not None:
                zhupi = {"who": first["by_shown"], "words": _words(ctx, store, first)}
        card_out.update({"hook": o.get("hook", ""), "zhupi": zhupi, "walkers": sum(store.footprints(tid).values()), "mine": tid in walked,
                         "complete": leaf is not None,
                         "verdict": view["frame"], "none": view["none"], "omen": view["omen"], "pending": view["pending"],
                         "days_left": view.get("days_left"), "unsettled": view["unsettled"]})
        out["tales"].append(card_out)
    return out


def _past_brief(ctx, store, season: int) -> dict:
    """往季那一列（第 286 批，照畫面甲版）：幾則現世、幾則有定論、第一則定論的框（沒有就空）。"""
    rows = [r for r in store.tales(season) if r["status"] != rules.REMOVED]
    done = [r for r in rows if r["status"] == rules.SETTLED and r["verdict_node"] is not None]
    frame = _verdict_view(ctx, store, done[0], season, None)["frame"] if done else None
    return {"season": season, "tales": len(rows), "settled": len(done), "frame": frame}


def tale_view(ctx, tid: int) -> dict | None:
    """點進一則：定論框與全圖；這一季、自己走過的那幾幕才給正文（設計 2.4；評審 8）。往季只有定論框與全圖。撤下的只有標題。None＝找不到。"""
    if not _on(ctx):
        return None
    store = store_of(ctx)
    row = store.tale(int(tid)) if store is not None else None
    if row is None or row["status"] == rules.WALKING and row["discoverer"] != _key(ctx):
        return None
    o = rules.openings().get(row["opening"], {})
    out = {"tid": int(row["id"]), "title": o.get("title", ""), "place_name": _place_of(ctx.content, row["place"]),
           "season": int(row["season"]), "removed": row["status"] == rules.REMOVED}
    if out["removed"]:
        out["removed_line"] = _line(ctx, "tale_removed", tale=int(row["id"]), node=0)
        return out
    season, now, key = int(row["season"]), _season(ctx), _key(ctx)
    yw = ctx.state.world.yiwen
    view = _verdict_view(ctx, store, row, season, yw.settled.get(str(row["id"])) if (yw is not None and season == now) else None)
    nodes = store.nodes(int(row["id"]))
    walk = store.walk(int(row["id"]), key) if season == now else None
    mine = list(walk["path"]) if walk is not None else []
    tree = _hide_tree(ctx, store, nodes, rules.tree(nodes, store.steps(int(row["id"])), store.footprints(int(row["id"])), mine, key,
                                                  list(o.get("guesses", []))))
    by_id = {n["id"]: n for n in nodes}
    for p in tree["paths"]:
        for st in p["steps"]:
            if st["node"] in mine:
                text, summary = _scene_text(ctx, by_id[st["node"]], o)
                st["text"], st["summary"] = text, summary
    leaf = _card_path(ctx, store, row, view)
    zhupi = None
    if leaf is not None:
        first = by_id.get(rules.path_of(nodes, leaf)[0])
        zhupi = {"who": first["by_shown"], "words": _words(ctx, store, first)} if first else None
    out.update({"hook": o.get("hook", ""), "zhupi": zhupi, "verdict_frame": view["frame"], "none": view["none"], "omen_line": view["omen"],
                "pending": view["pending"], "unsettled": view["unsettled"], "tree": tree})
    return out
