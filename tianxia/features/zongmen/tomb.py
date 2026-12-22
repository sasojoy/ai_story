"""四門獨門玩法第二批：嵩陽劍廬・劍塚（設計稿 https://claude.ai/artifact/C58E2PRC7yeMJn68uAE53d；Joy 2026-11-30「四個都做！」）。

- 葬劍：季末最後 tomb_days 天（7 天的季照 short_share 縮），劍廬的人把手上那把兵器葬進劍塚，葬的那一刻抄一份分身當劍靈。
  神器原品、名將本命、傳承的抄本、跨季帶著走的神器不能葬；一個人一季一把；劍塚最多 tomb_cap 座，滿了最老的那座風化掉。
- 問劍：在劍廬挑一座，一天一次，跟劍靈打一場（同攻寨、論劍的分身對打）。打贏帶走那把劍（品質低一階、淬煉歸零），
  葬劍的人收到一句「被誰問劍取走」與一份第四階素材（門派欠的賞，他自己同步時領）。外人要先買試劍帖（ticket_silver），同門不用。
- 門規怯戰（婉拒切磋）罰的期間：不能葬劍，也不能問劍。
劍塚跨季留著（SectLife.tomb；zongmen_base.life_of 換季不清）。新寫給玩家看的字全部待 joy 潤。"""
from __future__ import annotations

from tianxia.core import public_base  # 內測轉公測的季名（Joy 2026-12-22）
from typing import TYPE_CHECKING

from tianxia import equipment
from tianxia import rules as game_rules
from tianxia.characters import name_key
from tianxia.core import zongmen_base as Z
from tianxia.core.option import Option
from tianxia.world_state import SectOwed, TombSword, season_length_days

from . import life

if TYPE_CHECKING:
    from tianxia.engine import Game

# ── 待 joy 潤 ──
BURY_LABEL = "葬劍：{sword}"
BURY_CONFIRM = "把手上的{sword}葬進劍塚？劍上刻你的名號，你此刻的身手留下來當劍靈。葬了就拿不回來；以後的人打贏劍靈才帶得走它。"
BURY_DONE = "你把{sword}葬進了劍塚，碑上刻著「{owner}葬・{season}」。"
BURY_WEATHERED = "劍塚滿了，最老的一座「{sword}」風化掉了。"
ASK_LABEL = "問劍：{sword}（{owner}葬・{season}）"
ASK_CONFIRM = "跟{owner}留下的劍靈打一場？打贏帶走{sword}（品質低一階、淬煉歸零）。今天只能問一次。"
ASK_WIN = "你打贏了劍靈，從塚裡拔出{sword}。"
ASK_LOSE = "劍靈守住了{sword}，你今天拿不走它。"
ASK_OWED = "你葬在劍塚的「{sword}」被{who}問劍取走了。"
TICKET_LABEL = "買試劍帖"
TICKET_CONFIRM = "花 {silver} 兩買一張試劍帖，進劍塚問劍一次？"
TICKET_DONE = "你買了一張試劍帖。"
RACK_FULL = "裝備庫滿了"
ASKED_TODAY = "今天問過劍了"
COWARD = "怯戰還在罰"
NO_TICKET = "先買試劍帖"
TIRED = "體力不夠（要 {n} 點）"
FORBIDDEN = ("original", "signature", "heirloom", "collected")  # 這幾種兵器不能葬
QUALITY_DOWN = {"上品": "中品", "中品": "下品", "下品": "下品"}
ASK_STAMINA = 10  # 問劍花的體力（同攻寨）


def on(content) -> bool:
    return Z.sect_on(content, Z.SONGYANG)


def _at_tomb(ctx: Game) -> bool:
    c, p = ctx.content, ctx.state.player
    return on(c) and p.journey is None and p.location == c.sects[Z.SONGYANG].location


def window_open(ctx: Game) -> bool:
    """季末最後 tomb_days 天（7 天的季照 short_share 縮）。"""
    c, w = ctx.content, ctx.state.world
    end = season_length_days(w, c) * game_rules.day_seconds(c, w)
    return float(w.time) >= end - Z.days(c, w, float(c.config.zongmen.tomb_days))


def buryable(item) -> bool:
    return item is not None and item.slot == "weapon" and not any(getattr(item, f) for f in FORBIDDEN)


def standing(lf) -> list[TombSword]:
    return [t for t in lf.tomb if not t.taken_by]


def bury_problem(ctx: Game, lf) -> str | None:
    """葬劍按不按得下去：""＝不畫；None＝按得下去；其餘是灰鈕上的原因。"""
    p = ctx.state.player
    if p.sect != Z.SONGYANG or not _at_tomb(ctx) or not window_open(ctx) or not buryable(p.weapon):
        return ""
    if name_key(p.name) in lf.buried:
        return ""
    if Z.vowed(ctx.state, ctx.content, "怯戰"):
        return COWARD
    return None


def ask_problem(ctx: Game, lf, sword: TombSword) -> str | None:
    p, c = ctx.state.player, ctx.content
    if name_key(sword.owner) == name_key(p.name):
        return ""
    k = name_key(p.name)
    if lf.asked.get(k) == game_rules.game_day(c, ctx.state.world):
        return ASKED_TODAY
    if p.sect == Z.SONGYANG and Z.vowed(ctx.state, c, "怯戰"):
        return COWARD
    if p.sect != Z.SONGYANG and k not in lf.tickets:
        return NO_TICKET
    if equipment.rack_full(ctx.state, c, "weapon"):
        return RACK_FULL
    if p.stamina < ASK_STAMINA:
        return TIRED.format(n=ASK_STAMINA)
    return None


def options(ctx: Game, lf) -> list[Option]:
    if not _at_tomb(ctx):
        return []
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    out: list[Option] = []
    problem = bury_problem(ctx, lf)
    if problem != "":
        sword = p.weapon.name
        out.append(Option(id="zongmen:bury", label=BURY_LABEL.format(sword=sword), note=problem or "", enabled=problem is None,
                          confirm=BURY_CONFIRM.format(sword=sword), confirm_yes="葬劍"))
    swords = standing(lf)
    if swords and p.sect != Z.SONGYANG and name_key(p.name) not in lf.tickets:
        out.append(Option(id="zongmen:ticket", label=TICKET_LABEL, note=f"{t.ticket_silver} 兩",
                          enabled=int(p.stats.get("silver", 0)) >= t.ticket_silver,
                          confirm=TICKET_CONFIRM.format(silver=t.ticket_silver), confirm_yes="買"))
    for sword in reversed(swords):
        problem = ask_problem(ctx, lf, sword)
        if problem == "" or problem == NO_TICKET:
            continue
        out.append(Option(id=f"zongmen:ask:{sword.id}", label=ASK_LABEL.format(sword=sword.sword.name, owner=sword.owner, season=public_base.label(ctx.content, sword.season)),
                          note=problem or f"體力 {ASK_STAMINA}", enabled=problem is None,
                          confirm=ASK_CONFIRM.format(owner=sword.owner, sword=sword.sword.name), confirm_yes="問劍"))
    return out


def bury(ctx: Game) -> list[str]:
    c, p = ctx.content, ctx.state.player
    lf = life._life(ctx)
    if lf is None or bury_problem(ctx, lf) is not None:
        return ["此刻無法這麼做。"]
    sword = p.weapon
    guard = life.snapshot(ctx)
    p.weapon = None
    season, k, cap = life._season(ctx), name_key(p.name), int(c.config.zongmen.tomb_cap)
    gone: list[str] = []

    def _apply(lf) -> None:
        lf.tomb_seq += 1
        lf.tomb.append(TombSword(id=lf.tomb_seq, sword=sword.model_copy(deep=True), owner=p.name, season=season, guard=guard))
        if k not in lf.buried:
            lf.buried.append(k)
        while len(lf.tomb) > cap:
            gone.append(lf.tomb.pop(0).sword.name)

    life._mutate(ctx, _apply)
    return [BURY_DONE.format(sword=sword.name, owner=p.name, season=public_base.label(ctx.content, season))] + [BURY_WEATHERED.format(sword=g) for g in gone]


def ticket(ctx: Game) -> list[str]:
    t, p = ctx.content.config.zongmen, ctx.state.player
    lf = life._life(ctx)
    k = name_key(p.name)
    if lf is None or not _at_tomb(ctx) or p.sect == Z.SONGYANG or k in lf.tickets or int(p.stats.get("silver", 0)) < t.ticket_silver:
        return ["此刻無法這麼做。"]
    p.stats["silver"] = int(p.stats.get("silver", 0)) - t.ticket_silver
    life._mutate(ctx, lambda lf: lf.tickets.append(k) if k not in lf.tickets else None)
    return [TICKET_DONE, f"銀兩 -{t.ticket_silver}"]


def won_copy(ctx: Game, sword: TombSword):
    """帶走的那一把：品質低一階、淬煉歸零、鋒利度滿的，在這個角色身上重編 id。"""
    item = sword.sword.model_copy(deep=True)
    item.id = equipment.next_id(ctx.state, "weapon")
    item.quality = QUALITY_DOWN.get(item.quality, item.quality)
    item.tempers = 0
    item.edge = 100
    item.bound_art = None
    return item


def ask(ctx: Game, arg: str) -> list[str]:
    c, p = ctx.content, ctx.state.player
    lf = life._life(ctx)
    sword = next((t for t in lf.tomb if str(t.id) == arg and not t.taken_by), None) if lf is not None else None
    if sword is None or not _at_tomb(ctx) or ask_problem(ctx, lf, sword) is not None:
        return ["此刻無法這麼做。"]
    p.stamina -= ASK_STAMINA
    day = game_rules.game_day(c, ctx.state.world)
    tier = life.bout(life.snapshot(ctx), sword.guard, c, (life._season(ctx), p.name, day, "問劍", sword.id))
    won = tier in life.WIN_TIERS
    k, season = name_key(p.name), life._season(ctx)
    took = {"ok": False}

    def _apply(lf) -> None:
        lf.asked[k] = day
        if k in lf.tickets:
            lf.tickets.remove(k)
        if not won:
            return
        here = next((t for t in lf.tomb if t.id == sword.id and not t.taken_by), None)
        if here is None:
            return
        here.taken_by, here.taken_season = p.name, season
        owed = lf.owed.setdefault(name_key(here.owner), SectOwed())
        owed.picks += 1
        owed.lines.append(ASK_OWED.format(sword=here.sword.name, who=p.name))
        took["ok"] = True

    life._mutate(ctx, _apply)
    lines = [f"對{sword.owner}的劍靈：{tier}。"]
    if not took["ok"]:
        return [*lines, ASK_LOSE.format(sword=sword.sword.name), f"體力 -{ASK_STAMINA}"]
    item = won_copy(ctx, sword)
    return [*lines, ASK_WIN.format(sword=item.name), equipment.store(ctx.state, item, c), f"體力 -{ASK_STAMINA}"]


def view(ctx: Game, lf) -> dict | None:
    """師門頁的劍塚：一座一塊碑（新的在前，最多 12 座）；季末那幾天劍廬的人頂上一張葬劍卡。"""
    c, p = ctx.content, ctx.state.player
    if not on(c) or (p.sect != Z.SONGYANG and not lf.tomb):
        return None
    if p.sect != Z.SONGYANG and not _at_tomb(ctx):
        return None
    day = game_rules.game_day(c, ctx.state.world)
    return {
        "stones": [{"id": t.id, "sword": t.sword.name, "grade": equipment.grade(t.sword), "owner": t.owner, "season": t.season,
                    "taken": t.taken_by, "taken_season": t.taken_season} for t in reversed(lf.tomb)][:12],
        "standing": len(standing(lf)),
        "asked": lf.asked.get(name_key(p.name)) == day,
        "bury": p.sect == Z.SONGYANG and window_open(ctx) and name_key(p.name) not in lf.buried and buryable(p.weapon),
        "buried": name_key(p.name) in lf.buried,
    }
