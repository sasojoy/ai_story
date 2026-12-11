"""探索空段第二輪（Joy 2026-12-09「試試看吧 開始做 第一個採用 不要每趟都有的」；設計稿 https://claude.ai/artifact/K38vbNAB1dwggxrhitx5HW）。

開關 `Config.jianfa.explore_errands`（config.json 那一層關、week7 與 season21 開；照 rules.jianfa 也要這一季有減法季的章）。三件事：

1. 連兩下空段，第三下一定有正事：在野外撿料、碰上配不上你的嘍囉都算空段（`is_empty`）；同一處連著 `errand_empty_max`（2）下空段，
   下一下換成事件那一拍（事件、結識、一條線、看完一輪就往外指），原本抽到的料或嘍囉沿路照給（`side`），期望值不變。
   單次探索算一下、連續五次算五下，計數接著算，換地方才重來（Joy 12/9「單次跟連續五次這怎麼算」→ 照每一下算）。
2. 嘍囉見你就退（`flee`）：對手的檔比你低（growth.outlevel_factor < 1）的野外遭遇不真的動手——收穫照打贏打折後的給
   （照舊走同一場仗的結算），氣血、內傷照開打前還原；「對手配不上你」那一句換成對手望風而逃的一句。
3. 一處的事件看完一輪，這一處歇到下一個遊戲日（`quiet_today`）：事件那一拍改成往外指一句（`pointer`）——先指還沒結識、
   有結識場面的大勢人物在哪；沒有就指鄰近還有沒看過的事的地方；都沒有就說明天再來。結算卡上給「去那裡 ›」。

存檔只多一格 `PlayerState.explore_errand`（QUIET，空的不寫鍵）：dry＝「地點:連著幾下空段」、quiet＝「地點:遊戲日」、
point＝這一趟往外指的地點、known＝嘍囉認得你的那幾處（逗號分隔）。關著一個鍵都不寫。
"""
from __future__ import annotations

import random

from tianxia import conquest, figures, growth  # 共用規則層（鄰近的地點、人物此刻在哪、對手的檔）
from tianxia import events as event_rules  # 共用規則層（事件：輪替的池子、藏起來的）
from tianxia import precise  # 共用規則層（結識場面認得誰）
from tianxia.events import event_candidates
from tianxia.models import Location
from tianxia.rules import check_condition, game_day, jianfa


# 嘍囉見你就退（照低了幾檔）：一檔
FLEE_ONE = [
    "{foe}遠遠認出你的身形，互相使個眼色，掉頭就散，跑得急，丟下了身上的東西。",
    "{foe}才圍上來，領頭的看清是你，罵了一聲晦氣，扔下東西就往林子裡鑽。",
    "{foe}攔在路口，見你不慌不忙走近，腳先軟了，丟下包袱一鬨而散。",
]
# 兩檔以上
FLEE_TWO = [
    "{foe}一見是你，有人喊了一聲「是{name}！」，一夥人連滾帶爬跑光了，東西撒了一地。",
    "還沒走到跟前，{foe}已經跪了一排，把身上值錢的都捧出來，求你放他們一條生路。",
    "{foe}聽說{name}來了這一帶，早早把搶來的東西擱在路邊石頭上，人影都不見。",
]
FLEE_KNOWN = "這一帶的嘍囉從此認得你了。"  # 每一處每季第一次
SIDE_FOUND = "沿路順手收了{item}。"  # 換成正事的那一下，原本抽到的料照給
POINT_FIGURE = "這一帶的事今天都碰過了。聽路人說，{name}這陣子在{place}。{who}"
POINT_BUSY = "這一帶今天沒什麼新鮮事。往{place}去的人倒是多，聽說那邊熱鬧些。"
POINT_PLAIN = "這一帶今天沒什麼新鮮事，明天再來看看。"
# 同一天在同一處再碰上：短的一句（輪著說），指得出地方再補一句
POINT_AGAIN = [
    "這一帶今天你都走熟了，沒碰上什麼新鮮事。",
    "路上還是那幾張熟面孔，今天這裡沒什麼事。",
    "繞了一圈，這一帶今天安安靜靜。",
]
POINT_AGAIN_TO = "{place}那邊或許有事。"


def on(ctx) -> bool:
    return jianfa(ctx.content, ctx.state.world, "explore_errands")


def _get(ctx, key: str) -> str:
    return ctx.state.player.explore_errand.get(key, "")


def _set(ctx, key: str, value: str) -> None:
    book = ctx.state.player.explore_errand
    if value:
        book[key] = value
    else:
        book.pop(key, None)


def dry_count(ctx, loc: Location) -> int:
    where, _, n = _get(ctx, "dry").partition(":")
    return int(n) if where == loc.id and n.isdigit() else 0


def note_dry(ctx, loc: Location, empty: bool) -> None:
    """這一下是空段：這一處的計數加一；不是：歸零。"""
    _set(ctx, "dry", f"{loc.id}:{dry_count(ctx, loc) + 1}" if empty else "")


def gap(ctx, difficulty: float) -> int:
    cfg = ctx.content.config.jianfa
    return int(ctx.state.player.member.level // cfg.drill_outlevel_band - difficulty // cfg.drill_outlevel_band)


def fodder(ctx, plan) -> bool:
    """這一處的遭遇是配不上你的嘍囉（野外那一路、對手的檔比你低）。"""
    if plan.how != "foe" or plan.foe is None:
        return False
    return growth.outlevel_factor(ctx.content.config.jianfa, ctx.state.player.member.level, plan.foe.difficulty) < 1


def _hp(ctx) -> dict:
    """氣血與內傷（本人與帶在身邊的同伴）：嘍囉退了不動手，結算完照這一份還原。"""
    p = ctx.state.player
    mates = {cid: (cp.neili, cp.injury) for cid, cp in ctx.world.companions().items() if cp.owner == p.name}
    return {"me": (p.member.neili, p.member.injury), "mates": mates}


def _restore(ctx, saved: dict) -> None:
    p = ctx.state.player
    p.member.neili, p.member.injury = saved["me"]
    for cid, (neili, injury) in saved["mates"].items():
        def put(cp, neili=neili, injury=injury):
            cp.neili, cp.injury = neili, injury
        ctx.world.update_companion(cid, put)


HURT = ("氣血 ", "內傷 ")  # 打那一場扣的、事後回的都拿掉（照開打前還原了）


def flee(ctx, loc: Location, plan, fight, rng: random.Random) -> tuple[str | None, list[str], str, bool]:
    """嘍囉見你就退：照舊打那一場算收穫（fight＝explore_actions.outing_fight），氣血、內傷還原，扣血那幾行拿掉。
    回（段落那一句, 訊息, encounter 鍵, 打贏了沒）；那一場沒打贏（極少）段落那一句是 None、什麼都不還原，呼叫端照真的打過寫。"""
    saved = _hp(ctx)
    msgs, key, won = fight(ctx, loc, plan)
    if not won:
        return None, msgs, key, won
    _restore(ctx, saved)
    ctx._outing_close.discard("outlevel")
    msgs = [m for m in msgs if not m.startswith(HURT) and not m.startswith("⚔")]  # 沒動手：戰報那一行（大勝、險勝）也不寫
    pool = FLEE_TWO if gap(ctx, plan.foe.difficulty) >= 2 else FLEE_ONE
    say = rng.choice(pool).format(foe=plan.foe.name, name=ctx.state.player.name)
    known = [x for x in _get(ctx, "known").split(",") if x]
    if loc.id not in known:
        say += FLEE_KNOWN
        _set(ctx, "known", ",".join(known + [loc.id]))
    return say, msgs, key, won


def _today(ctx) -> int:
    return game_day(ctx.content, ctx.state.world)


def quiet_today(ctx, loc: Location) -> bool:
    return _get(ctx, "quiet") == f"{loc.id}:{_today(ctx)}"


def round_done(ctx) -> bool:
    """這一處可重複的探索事件這一輪都端過了（輪替的池子裡全在）；這裡沒有輪替的事件是 False。"""
    s, c = ctx.state, ctx.content
    rounds, here = s.player.event_rounds, s.player.location
    pools = [(e, event_rules.rotation_pool(e, here, "explore")) for e in event_candidates(s, c, "explore", "common")]
    if not any(key is not None for _, key in pools):  # 這裡沒有輪替的事件（只有奇遇或一則都沒有）：照舊
        return False
    return all(e.id in rounds.get(key, []) for e, key in pools if key is not None)


def mark_quiet(ctx, loc: Location) -> None:
    _set(ctx, "quiet", f"{loc.id}:{_today(ctx)}")


def _figure_point(ctx, loc: Location, intros: dict, meet_tag: str) -> tuple[str, str] | None:
    s, c = ctx.state, ctx.content
    if c.config.jianfa.meet_chance <= 0:
        return None
    placed = figures.placed_characters(s, c)
    hidden = event_rules.hidden_events(s, c)
    for event in c.events.values():
        if meet_tag not in event.tags or event.id in hidden or not check_condition(event.condition, s, c):
            continue
        for cid in sorted(precise.meets(event)):
            where = placed.get(cid) if cid in placed else (c.characters[cid].talk_at if cid in c.characters else None)
            if where and where != loc.id and where in c.locations and cid in c.characters:
                who = intros.get(cid, {}).get("who", "")
                return POINT_FIGURE.format(name=c.characters[cid].name, place=c.locations[where].name, who=who), where
    return None


def _busy_point(ctx, loc: Location) -> tuple[str, str] | None:
    s, c = ctx.state, ctx.content
    rounds = s.player.event_rounds
    best, most = None, 0
    for nb in sorted(conquest.adjacent(c, loc.id)):
        if nb not in c.locations:
            continue
        seen = set(rounds.get(f"{nb}:explore", []))
        fresh = sum(1 for e in c.events.values() if nb in e.locations and "explore" in e.actions and e.id not in seen)
        if fresh > most:
            best, most = nb, fresh
    if best is None:
        return None
    return POINT_BUSY.format(place=c.locations[best].name), best


def pointer(ctx, loc: Location, intros: dict, meet_tag: str, *, again: bool = False, rng: random.Random | None = None) -> str:
    """往外指的那一句；指得出地方就記進 point（結算卡的「去那裡 ›」）。again：今天在這裡指過了，換短的一句。"""
    found = _figure_point(ctx, loc, intros, meet_tag) or _busy_point(ctx, loc)
    _set(ctx, "point", found[1] if found is not None else "")
    if again:
        line = (rng or random).choice(POINT_AGAIN)
        return line + (POINT_AGAIN_TO.format(place=ctx.content.locations[found[1]].name) if found is not None else "")
    return found[0] if found is not None else POINT_PLAIN


def point_of(ctx) -> dict | None:
    where = _get(ctx, "point")
    loc = ctx.content.locations.get(where) if where else None
    return {"place": where, "name": loc.name} if loc is not None else None


def clear_point(ctx) -> None:
    _set(ctx, "point", "")


def side_found(items: str) -> str:
    return SIDE_FOUND.format(item=items)

