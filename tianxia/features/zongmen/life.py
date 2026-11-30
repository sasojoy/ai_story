"""四門獨門玩法的第一批：白馬寺・度化、青旗寨・聚義廳（含上供、攻寨、下山）、叛門與清理門戶
（設計稿 https://claude.ai/artifact/C58E2PRC7yeMJn68uAE53d；Joy 2026-11-30「四個都做！」，門規「做了會受處罰 不是不能做」）。

全服的帳在 SharedWorldState.sect_life（一律經 ctx.world.mutate、zongmen_base.life_of 改），身上的在 PlayerState.zongmen（zongmen_base.bag）。
別人的存檔一律不在這裡寫：被度化的人在他自己同步時才入寺；度化成了、上供收到的賞記在 owed，領的人自己同步時領。
時刻是這一季的世界秒（ctx.state.world.time）；天數經 zongmen_base.days 換（7 天的季縮）。亂數全用自己的（字串種子），不碰 Game.rng。
真人假人同一套。新寫給玩家看的字標「待 joy 潤」（這一檔的字全部都是）。"""
from __future__ import annotations

import hashlib
import math
import random
from typing import TYPE_CHECKING

from tianxia import materials, roster, tactics, team, treasures
from tianxia import rules as game_rules
from tianxia.characters import CharacterStore, name_key
from tianxia.core import arena_bout, jieyi_base
from tianxia.core import zongmen_base as Z
from tianxia.core.option import Option
from tianxia.models import MOVES
from tianxia.state import ArenaEntry, ArenaFight, ArenaSide
from tianxia.world_state import DuhuaMark, SectOwed

if TYPE_CHECKING:
    from tianxia.engine import Game

TITLE = "門派"
WIN_TIERS = ("大勝", "險勝")

# ── 待 joy 潤：白馬寺 ──
DUHUA_HIT = "{who}伏在地上，耳邊響起了鐘聲。"
DUHUA_SPARED = "你沒拿{who}的東西，只在{who}心裡種下了鐘聲。"
DUHUA_BROKE = "你打贏了寺裡的人，夜裡的鐘聲遠了一些。"
BELL = "夜裡又聽見鐘聲。再被白馬寺的人打倒一兩次，你就會醒在寺裡；打贏他們一場，鐘聲會遠一些。"
TAKEN = ("你醒來的時候，頭髮已經剃了。香煙繚繞，上師坐在你面前：「你回來了。」",
         "你被白馬寺強行度化，成了寺裡的人。受戒{days}之內不能離開；期滿可以在山門還俗。")
TAKEN_LEFT = "原本的{sect}，你被迫離開了。"
CONVERTED = "{who}被寺裡度化了。"
OWED_PILL = "（你是最後打倒{who}的人，寺裡賞一顆破境丹。）"
OWED_PICK = "（你出手度化過{who}，寺裡賞一份第四階素材，自己挑。）"
OWED_TRIBUTE = "青旗寨送來香火錢，寺裡分給度化過人的人：一顆破境丹。"
OWED_LOST = "你還在破戒，寺裡的賞這一回沒有你的份。"
OWED_GOT = "門派的賞到了。"
RETURN_LABEL = "還俗"
RETURN_CONFIRM = "還俗之後回{back}，不算叛出；這一季白馬寺不會再把你抓回來。還俗？"
RETURN_DONE = "你在山門前還了俗。"
STAY_LABEL = "留在寺裡"
STAY_DONE = "你留了下來，成了寺裡真正的人。"
BACK_NONE = "江湖"
# ── 待 joy 潤：青旗寨 ──
GIVE_LABEL = "上繳一半銀兩"
GIVE_DONE = "你往公庫裡放了 {silver} 兩。公庫現在 {total} 兩。"
GIVE_NONE = "你身上沒有銀兩可以上繳。"
FLAG_UP = "寨門上又插起一面旗：{flag}。"
FLAG_NAMES = ("哨卡", "暗樁", "分贓")
FLAG_NOTES = ("寨裡的人設伏少花兩成五的體力", "寨裡的人被截殺、被設伏打輸，少丟一半銀兩", "這一季上繳過的人，在寨裡各挑一份第四階素材")
SHARE_LABEL = "分贓"
SHARE_DONE = "你在聚義廳分到一份，自己挑一樣第四階素材。"
TRIBUTE_LABEL = "上供白馬寺"
TRIBUTE_CONFIRM = "從公庫拿 {silver} 兩送去白馬寺當香火錢？{days}之內寺裡的人度化不到寨裡的人。"
TRIBUTE_DONE = "公庫的 {silver} 兩送上了白馬寺，{until}之前寺裡的人度化不到寨裡的人。"
TRIBUTE_LOG = "{who}從公庫拿 {silver} 兩上供白馬寺。"
LEAVE_PAY_LABEL = "交錢下山"
LEAVE_PAY_CONFIRM = "往公庫交 {silver} 兩，好聚好散，不算叛徒；這一季不能再回來。下山？"
LEAVE_PAY_DONE = "你往公庫交了 {silver} 兩，寨主揮揮手放你下山。"
LEAVE_POOR = "身上不夠 {silver} 兩，交不了錢下山。"
LEAVE_RUN_LABEL = "硬闖下山"
LEAVE_RUN_CONFIRM = "不交錢硬闖下山，就算叛徒：名帖上掛「叛徒」，寨裡的人這幾天截殺你不受冷卻。確定？"
SIEGE_LABEL = "攻寨"
SIEGE_CONFIRM = "青旗寨公庫有 {silver} 兩。要攻寨，得連過寨裡身手最高的三人（他們的分身，三場兩勝）。打贏拿走公庫一成與一份第四階素材。攻寨？"
SIEGE_WIN = "你連破青旗寨的守寨好手，拿走公庫 {silver} 兩，寨門上的旗倒了一面。"
SIEGE_LOSE = "你攻上青旗寨，被守寨的人擋了回來。"
SIEGE_ROUND = "第{n}場對{who}：{tier}。"
SIEGE_LOG_WIN = "{who}攻破青旗寨，拿走公庫 {silver} 兩。"
SIEGE_LOG_LOSE = "{who}攻寨，{score}被守寨的人擋回。"
SIEGE_TIRED = "體力不夠（要 {n} 點）"
# ── 待 joy 潤：叛門 ──
TRAITOR_SET = "你成了{sect}的叛徒：{until}之前名帖上掛著「叛徒」，{sect}的人截殺你不受冷卻。"
PURGED = "清理門戶：你截殺了叛出{sect}的{who}，門裡多給一份第四階素材。"
CLAIM_LABEL = "挑一份{mat}（門派給的，還有 {n} 份）"
CLAIM_DONE = "門派給的第四階素材：{line}"


def _days_text(n: float, ctx: Game) -> str:
    secs = Z.days(ctx.content, ctx.state.world, n)
    day = game_rules.day_seconds(ctx.content, ctx.state.world)
    d = secs / day if day else n
    return f"{d:g} 天" if d >= 1 else f"{max(1, round(d * 24))} 個時辰"


def _season(ctx: Game) -> int:
    return ctx.world.get_season_number()


def _now(ctx: Game) -> float:
    return float(ctx.state.world.time)


def _key(ctx: Game) -> str:
    return name_key(ctx.state.player.name)


def _life(ctx: Game):
    return Z.life(ctx.world)


def _mutate(ctx: Game, fn) -> None:
    season = _season(ctx)
    ctx.world.mutate(lambda shared: fn(Z.life_of(shared, season)))


def _load(ctx: Game, name: str):
    state = CharacterStore(ctx.world.db).load(name)
    if state is not None:
        state.world = ctx.state.world
    return state


def _roll(*parts) -> random.Random:
    digest = hashlib.sha256("｜".join(map(str, ("門派", *parts))).encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


# ── 截殺、設伏打贏（事件 raid_win 的 zongmen 格先叫這裡）──


def raid_win(ctx: Game, target: str) -> list[str]:
    """ctx 打贏 target：清理門戶的賞、白馬寺度化（寺裡的人贏：他記度化值；寺裡的人輸：贏的人身上的清掉一半）。回寫給 ctx 看的那幾句。"""
    c, me = ctx.content, ctx.state.player
    b = me.zongmen
    spare = b is not None and b.spare == name_key(target)
    if b is not None:
        b.spare = ""
    them = _load(ctx, target)
    if them is None:
        return []
    out: list[str] = []
    if Z.purge(c, ctx.state, them):
        Z.bag(me).picks += 1
        out.append(PURGED.format(sect=c.sects[me.sect].name, who=them.player.name))
    if Z.sect_on(c, Z.BAIMA):
        if me.sect == Z.BAIMA:
            out += _duhua_hit(ctx, them, spare)
        elif them.player.sect == Z.BAIMA:
            out += _duhua_break(ctx)
    return out


def _duhua_hit(ctx: Game, them, spare: bool) -> list[str]:
    c, t, me = ctx.content, ctx.content.config.zongmen, ctx.state.player
    tp = them.player
    if tp.sect == Z.BAIMA or roster.raid_newbie(them, c) or jieyi_base.sworn(c, ctx.world, me.name, tp.name):
        return []
    if Z.vowed(ctx.state, c, "破戒") and not spare:
        return []
    lf = _life(ctx)
    tk = name_key(tp.name)
    if lf is not None and (tk in lf.taken or (tp.sect == Z.LULIN and lf.hall.tribute_until > _now(ctx))):
        return []
    pts = float(t.duhua_spare if spare else t.duhua_loss)
    day = game_rules.game_day(c, ctx.state.world)
    mk, now = _key(ctx), _now(ctx)
    got = {"ok": False}

    def _apply(life) -> None:
        mark = life.duhua.get(tk) or DuhuaMark()
        if mark.days.get(mk) == day:
            return
        mark.pts = Z.duhua_now(c, ctx.state.world, mark, now) + pts
        mark.at = now
        mark.days[mk] = day
        if me.name in mark.by:
            mark.by.remove(me.name)
        mark.by.append(me.name)
        life.duhua[tk] = mark
        got["ok"] = True

    _mutate(ctx, _apply)
    if not got["ok"]:
        return []
    return [(DUHUA_SPARED if spare else DUHUA_HIT).format(who=tp.name)]


def _duhua_break(ctx: Game) -> list[str]:
    """打贏寺裡的人：自己身上的度化值清掉一半。"""
    lf = _life(ctx)
    k = _key(ctx)
    if lf is None or Z.duhua_now(ctx.content, ctx.state.world, lf.duhua.get(k), _now(ctx)) <= 0:
        return []
    now = _now(ctx)

    def _apply(life) -> None:
        mark = life.duhua.get(k)
        if mark is not None:
            mark.pts = Z.duhua_now(ctx.content, ctx.state.world, mark, now) / 2
            mark.at = now

    _mutate(ctx, _apply)
    return [DUHUA_BROKE]


# ── 同步時 ──


def sync(ctx: Game) -> None:
    """自己同步的時候：度化值滿了就入寺、聽得見鐘聲寫一句、領門派欠的賞、寨裡的人抄一份分身給聚義廳。"""
    c = ctx.content
    if not c.config.zongmen.enabled:
        return
    lf = _life(ctx)
    if lf is None:
        return
    if Z.sect_on(c, Z.BAIMA):
        _bell(ctx, lf)
    if _key(ctx) in lf.owed:
        _claim_owed(ctx)
    if Z.sect_on(c, Z.LULIN):
        _kit(ctx, lf)


def _bell(ctx: Game, lf) -> None:
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    k = _key(ctx)
    mark = lf.duhua.get(k)
    if mark is None or p.sect == Z.BAIMA:
        return
    pts = Z.duhua_now(c, ctx.state.world, mark, _now(ctx))
    if pts >= float(t.duhua_full) and k not in lf.taken and not roster.raid_newbie(ctx.state, c):
        _convert(ctx, mark)
    elif pts >= float(t.duhua_warn) and not mark.warned:
        _mutate(ctx, lambda life: setattr(life.duhua[k], "warned", True) if k in life.duhua else None)
        ctx._write(TITLE, [BELL])


def _convert(ctx: Game, mark) -> None:
    """強行度化：當場成了白馬寺的人（原本的門派被迫離開，不算叛出），受戒幾天才能還俗；最後打倒他的那位一顆破境丹、出過手的各一份四階。"""
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    k, me = _key(ctx), p.name
    old = c.sects.get(p.sect) if p.sect else None
    b = Z.bag(p)
    b.origin = p.sect or ""
    b.ordained_until = _now(ctx) + Z.days(c, ctx.state.world, float(t.ordain_days))
    p.sect = Z.BAIMA
    by = list(mark.by)

    def _apply(life) -> None:
        life.duhua.pop(k, None)
        if k not in life.taken:
            life.taken.append(k)
        life.hall.kits.pop(k, None)
        for i, monk in enumerate(reversed(by)):
            owed = life.owed.setdefault(name_key(monk), SectOwed())
            if i == 0:
                owed.pills += 1
                owed.lines.append(OWED_PILL.format(who=me))
            else:
                owed.picks += 1
                owed.lines.append(OWED_PICK.format(who=me))
            if monk not in life.converters:
                life.converters.append(monk)

    _mutate(ctx, _apply)
    lines = [*TAKEN[:1], TAKEN[1].format(days=_days_text(float(t.ordain_days), ctx))]
    if old is not None and old.id != Z.BAIMA:
        lines.append(TAKEN_LEFT.format(sect=old.name))
    ctx._write(TITLE, lines)


def _claim_owed(ctx: Game) -> None:
    k = _key(ctx)
    got: dict = {}

    def _apply(life) -> None:
        owed = life.owed.pop(k, None)
        if owed is not None:
            got["o"] = owed

    _mutate(ctx, _apply)
    owed = got.get("o")
    if owed is None:
        return
    p = ctx.state.player
    lines = [OWED_GOT, *owed.lines]
    if owed.fame:  # 清議上榜、辯輸（第二批）：名望照動，破戒也一樣
        p.stats["fame"] = p.stats.get("fame", 0) + owed.fame
        lines.append(f"名望 {owed.fame:+d}")
    if owed.verdict:
        b = Z.bag(p)
        b.verdict, b.verdict_praise, b.verdict_until = owed.verdict, owed.verdict_praise, owed.verdict_until
    if Z.vowed(ctx.state, ctx.content, "破戒") and (owed.pills or owed.picks):
        ctx._write(TITLE, [*lines, OWED_LOST] if owed.fame or owed.verdict else [OWED_LOST])
        return
    p.legend_items += owed.pills
    Z.bag(p).picks += owed.picks
    if owed.pills:
        lines.append(f"破境丹 +{owed.pills}")
    ctx._write(TITLE, lines)


def snapshot(ctx: Game) -> ArenaEntry:
    """此刻的分身（同門派論劍、擂台報名那一份）。"""
    s, c, p = ctx.state, ctx.content, ctx.state.player
    _, cap = ctx._player_hp_and_cap()
    m = p.member
    arts = [a.name for a in (team.player_art(s, c, ctx.world, m.wugong_id), team.player_art(s, c, ctx.world, m.neigong_id)) if a is not None]
    bare = None if treasures.power_scale(s, c) == 1.0 else ctx._battle_power(seal=False)
    return ArenaEntry(
        name=p.name, power=ctx._battle_power(), bare=bare, scores=ctx._battle_scores(mounted=False), role=ctx._battle_role(),
        hp_cap=cap, arts=arts, kit=team.self_side(s, c, ctx.world), cut=team.duel_armor_cut(s, c, ctx.world),
        card=team.pvp_card(s, c, ctx.world), weapon=p.weapon.kind if p.weapon else "", joined=_now(ctx),
    )


KIT_EVERY = 6 * 3600.0  # 寨裡的人多久（世界秒）重抄一次分身


def _kit(ctx: Game, lf) -> None:
    p, k = ctx.state.player, _key(ctx)
    if p.sect != Z.LULIN:
        if k in lf.hall.kits:
            _mutate(ctx, lambda life: life.hall.kits.pop(k, None))
        return
    have = lf.hall.kits.get(k)
    if have is not None and _now(ctx) - have.joined < KIT_EVERY:
        return
    kit = snapshot(ctx)
    _mutate(ctx, lambda life: life.hall.kits.__setitem__(k, kit))


# ── 選項 ──


def options(ctx: Game) -> list[Option]:
    """此地還能做的：白馬寺山門的還俗、留下；青旗寨的上繳、分贓、上供、攻寨；門派給的四階挑一樣。下山、叛出的那幾顆在 actions.options。"""
    c, p = ctx.content, ctx.state.player
    if not c.config.zongmen.enabled or p.journey is not None:
        return []
    out: list[Option] = []
    lf = _life(ctx)
    gate = c.sects.get(p.sect).location if p.sect in c.sects else None
    if Z.ordained(ctx.state, c) and p.location == gate and Z.bag(p).ordained_until <= _now(ctx):
        back = c.sects[Z.bag(p).origin].name if Z.bag(p).origin in c.sects and c.sect_open(Z.bag(p).origin) else BACK_NONE
        out.append(Option(id="zongmen:return", label=RETURN_LABEL, confirm=RETURN_CONFIRM.format(back=back), confirm_yes="還俗"))
        out.append(Option(id="zongmen:stay", label=STAY_LABEL))
    if Z.sect_on(c, Z.LULIN) and lf is not None and p.location == c.sects[Z.LULIN].location:
        out += _hall_options(ctx, lf)
    if lf is not None:
        from . import qingyi, tomb  # noqa: PLC0415  第二批：劍塚、清議與上書

        out += tomb.options(ctx, lf) + qingyi.options(ctx, lf)
    picks = p.zongmen.picks if p.zongmen is not None else 0
    if picks > 0:
        out += [Option(id=f"zongmen:claim:{mid}", label=CLAIM_LABEL.format(mat=c.materials[mid].name, n=picks)) for mid in claim_mats(c)]
    return out


def _hall_options(ctx: Game, lf) -> list[Option]:
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    hall, out = lf.hall, []
    if p.sect == Z.LULIN:
        silver = int(p.stats.get("silver", 0))
        out.append(Option(id="zongmen:give", label=GIVE_LABEL, note=f"身上 {silver} 兩・公庫 {hall.silver} 兩", enabled=silver > 0))
        if Z.flags(c, hall.silver) >= 3 and _key(ctx) in hall.givers and Z.bag(p).shared_season != _season(ctx):
            out.append(Option(id="zongmen:share", label=SHARE_LABEL))
        if Z.sect_on(c, Z.BAIMA) and hall.silver >= t.tribute_silver and hall.tribute_until <= _now(ctx):
            out.append(Option(id="zongmen:tribute", label=TRIBUTE_LABEL, note=f"公庫 {t.tribute_silver} 兩",
                              confirm=TRIBUTE_CONFIRM.format(silver=t.tribute_silver, days=_days_text(float(t.tribute_days), ctx)),
                              confirm_yes="上供"))
        return out
    problem = siege_problem(ctx, lf)
    if problem != "":
        out.append(Option(id="zongmen:siege", label=SIEGE_LABEL, note=problem or f"體力 {t.siege_stamina}", enabled=problem is None,
                          confirm=SIEGE_CONFIRM.format(silver=hall.silver), confirm_yes="攻寨"))
    return out


def leave_options(ctx: Game, sect) -> list[Option]:
    """青旗寨的下山（取代叛出）：交錢下山不算叛徒；硬闖下山算。"""
    t = ctx.content.config.zongmen
    return [
        Option(id=f"zongmen:leavepay:{sect.id}", label=LEAVE_PAY_LABEL, note=f"{t.leave_silver} 兩",
               enabled=int(ctx.state.player.stats.get("silver", 0)) >= t.leave_silver,
               confirm=LEAVE_PAY_CONFIRM.format(silver=t.leave_silver), confirm_yes="下山"),
        Option(id=f"zongmen:leave:{sect.id}", label=LEAVE_RUN_LABEL, confirm=LEAVE_RUN_CONFIRM, confirm_yes="硬闖"),
    ]


def claim_mats(content) -> list[str]:
    """挑得到的第四階素材：每一類一種（同門派論劍、地方大事的謝禮）。"""
    out: dict[str, str] = {}
    for mid, mat in sorted(content.materials.items()):
        if mat.tier == 4 and mat.attribute and mat.attribute not in out:
            out[mat.attribute] = mid
    return [out[k] for k in sorted(out, key=lambda x: "剛柔快慢陰陽虛實".find(x))]


# ── 動作 ──


def choose(ctx: Game, verb: str, arg: str) -> list[str] | None:
    """life 管的那幾個動詞；不是回 None。"""
    from . import qingyi, tomb  # noqa: PLC0415

    run = {
        "bury": lambda: tomb.bury(ctx), "ticket": lambda: tomb.ticket(ctx), "ask": lambda: tomb.ask(ctx, arg),
        "second": lambda: qingyi.second(ctx, arg), "debate": lambda: qingyi.debate(ctx, arg), "petition": lambda: qingyi.petition(ctx),
        "return": lambda: back_to_world(ctx), "stay": lambda: stay(ctx), "give": lambda: give(ctx), "share": lambda: share(ctx),
        "tribute": lambda: tribute(ctx), "siege": lambda: siege(ctx), "claim": lambda: claim(ctx, arg),
        "leavepay": lambda: leave_paid(ctx, arg),
    }.get(verb)
    return run() if run is not None else None


def back_to_world(ctx: Game) -> list[str]:
    c, p = ctx.content, ctx.state.player
    b = Z.bag(p)
    if not Z.ordained(ctx.state, c) or b.ordained_until > _now(ctx) or p.location != c.sects[Z.BAIMA].location:
        return ["此刻無法這麼做。"]
    p.sect = b.origin if b.origin in c.sects and c.sect_open(b.origin) else None
    b.origin, b.ordained_until = "", 0.0
    return [RETURN_DONE]


def stay(ctx: Game) -> list[str]:
    c, p = ctx.content, ctx.state.player
    b = Z.bag(p)
    if not Z.ordained(ctx.state, c) or b.ordained_until > _now(ctx):
        return ["此刻無法這麼做。"]
    b.origin, b.ordained_until = "", 0.0
    return [STAY_DONE]


def _at_hall(ctx: Game) -> bool:
    c, p = ctx.content, ctx.state.player
    return Z.sect_on(c, Z.LULIN) and p.journey is None and p.location == c.sects[Z.LULIN].location


def give(ctx: Game, amount: int | None = None) -> list[str]:
    """往公庫放銀兩（不給數目是身上的一半）。插起新的一面旗寫一句。"""
    c, p = ctx.content, ctx.state.player
    if not _at_hall(ctx) or p.sect != Z.LULIN:
        return ["此刻無法這麼做。"]
    purse = int(p.stats.get("silver", 0))
    amount = (purse + 1) // 2 if amount is None else max(0, min(int(amount), purse))
    if amount <= 0:
        return [GIVE_NONE]
    p.stats["silver"] = purse - amount
    k = _key(ctx)
    seen: dict = {}

    def _apply(life) -> None:
        seen["before"] = Z.flags(c, life.hall.silver)
        life.hall.silver += amount
        seen["total"] = life.hall.silver
        if k not in life.hall.givers:
            life.hall.givers.append(k)

    _mutate(ctx, _apply)
    out = [GIVE_DONE.format(silver=amount, total=seen["total"])]
    for n in range(seen["before"], Z.flags(c, seen["total"])):
        out.append(FLAG_UP.format(flag=FLAG_NAMES[n]))
    return out


def share(ctx: Game) -> list[str]:
    c, p = ctx.content, ctx.state.player
    lf = _life(ctx)
    b = Z.bag(p)
    if (not _at_hall(ctx) or p.sect != Z.LULIN or lf is None or Z.flags(c, lf.hall.silver) < 3
            or _key(ctx) not in lf.hall.givers or b.shared_season == _season(ctx) or Z.vowed(ctx.state, c, "通官")):
        return ["此刻無法這麼做。"]
    b.shared_season = _season(ctx)
    b.picks += 1
    return [SHARE_DONE]


def tribute(ctx: Game) -> list[str]:
    """從公庫拿一筆上供白馬寺：幾天之內寺裡的人度化不到寨裡的人；這一季度化過人的寺裡的人各分一顆破境丹。"""
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    if not _at_hall(ctx) or p.sect != Z.LULIN or not Z.sect_on(c, Z.BAIMA):
        return ["此刻無法這麼做。"]
    now = _now(ctx)
    until = now + Z.days(c, ctx.state.world, float(t.tribute_days))
    ok = {"ok": False}

    def _apply(life) -> None:
        hall = life.hall
        if hall.silver < t.tribute_silver or hall.tribute_until > now:
            return
        hall.silver -= t.tribute_silver
        hall.tribute_until = until
        hall.log = (hall.log + [TRIBUTE_LOG.format(who=p.name, silver=t.tribute_silver)])[-8:]
        for monk in life.converters:
            owed = life.owed.setdefault(name_key(monk), SectOwed())
            owed.pills += 1
            owed.lines.append(OWED_TRIBUTE)
        ok["ok"] = True

    _mutate(ctx, _apply)
    if not ok["ok"]:
        return ["此刻無法這麼做。"]
    return [TRIBUTE_DONE.format(silver=t.tribute_silver, until=ctx.stamp(until))]


def leave_paid(ctx: Game, sect_id: str) -> list[str]:
    """青旗寨交錢下山：錢進公庫、離開門派（這一季回不來），不算叛徒。"""
    from . import rules  # noqa: PLC0415

    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    if sect_id != Z.LULIN or p.sect != Z.LULIN or not _at_hall(ctx):
        return ["此刻無法這麼做。"]
    if int(p.stats.get("silver", 0)) < t.leave_silver:
        return [LEAVE_POOR.format(silver=t.leave_silver)]
    p.stats["silver"] = int(p.stats.get("silver", 0)) - t.leave_silver
    k = _key(ctx)

    def _apply(life) -> None:
        life.hall.silver += t.leave_silver
        life.hall.kits.pop(k, None)

    _mutate(ctx, _apply)
    rules.leave(p, c)
    return [LEAVE_PAY_DONE.format(silver=t.leave_silver)]


def mark_traitor(ctx: Game, sect) -> list[str]:
    """叛出（白馬寺、劍廬、書院的叛出，青旗寨的硬闖下山）：名帖上掛叛徒幾天。被強行度化、交錢下山的不算（不走這裡）。"""
    c, t = ctx.content, ctx.content.config.zongmen
    if not Z.on(c, "traitor_on"):
        return []
    b = Z.bag(ctx.state.player)
    b.traitor = sect.id
    b.traitor_until = _now(ctx) + Z.days(c, ctx.state.world, float(t.traitor_days))
    if sect.id == Z.LULIN:
        k = _key(ctx)
        _mutate(ctx, lambda life: life.hall.kits.pop(k, None))
    return [TRAITOR_SET.format(sect=sect.name, until=ctx.stamp(b.traitor_until))]


def claim(ctx: Game, mid: str) -> list[str]:
    p, c = ctx.state.player, ctx.content
    b = p.zongmen
    if b is None or b.picks <= 0 or mid not in claim_mats(c):
        return ["此刻無法這麼做。"]
    b.picks -= 1
    line = materials.grant(ctx.state, c, mid, 1)
    return [CLAIM_DONE.format(line=line)] if line else []


# ── 攻寨 ──


def defenders(ctx: Game, lf) -> list[ArenaEntry]:
    """守寨的三人：寨裡此刻身手最高的三位的分身（攻的人自己不算）。"""
    me = _key(ctx)
    kits = [kit for k, kit in lf.hall.kits.items() if k != me]
    return sorted(kits, key=lambda e: (-e.power, e.name))[:3]


def siege_problem(ctx: Game, lf) -> str | None:
    """攻寨按不按得下去：""＝不畫（寨子還不夠肥、不是外人）；None＝按得下去；其餘是灰鈕上的原因。"""
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    hall = lf.hall
    if p.sect == Z.LULIN or Z.flags(c, hall.silver) < siege_flags(ctx, lf) or not defenders(ctx, lf):
        return ""
    if roster.raid_newbie(ctx.state, c):
        return "你初入江湖，還在新手期"
    now = _now(ctx)
    if hall.raided_at is not None and now - hall.raided_at < float(t.siege_rest_hours) * 3600:
        return "寨子剛被攻破，還在收拾"
    if hall.tries.get(_key(ctx)) == game_rules.game_day(c, ctx.state.world):
        return "今天攻過了"
    if p.stamina < t.siege_stamina:
        return SIEGE_TIRED.format(n=t.siege_stamina)
    return None


def siege_flags(ctx: Game, lf) -> int:
    """幾面旗起外人攻得了寨（第二批：書院聯名上書過了，提早一面）。"""
    from . import qingyi  # noqa: PLC0415

    return 1 if qingyi.petitioned(ctx, lf) else 2


def bout(a: ArenaEntry, b: ArenaEntry, content, seed: tuple) -> str:
    """a 的分身對 b 的分身打一場（擂台的回合數、起手氣勢、勝負門檻；同門派論劍，沒有戰策）：回 a 那一邊的勝負。"""
    cfg, duel = content.config.arena, content.config.duel
    rng, trng = _roll(*seed, "招"), _roll(*seed, "戰法")

    def side(e: ArenaEntry) -> ArenaSide:
        return ArenaSide(name=e.name, power=e.power, scores=dict(e.scores), role=e.role, hp=e.hp_cap, hp_cap=e.hp_cap, bare=e.bare,
                         cut=e.cut, card=e.card)

    def pick(s: ArenaSide) -> str:
        values = [max(0.0, s.scores.get(m, 0.0)) for m in MOVES]
        top = max(values)
        weights = [(v / top) ** cfg.proxy_power for v in values] if top > 0 else [1.0] * len(MOVES)
        return rng.choices(MOVES, weights=weights)[0]

    fight = ArenaFight(id=0, foe_key="", me=side(a), foe=side(b), rounds=cfg.rounds, edge=arena_bout._clamp(duel.start))
    arena_bout.faced(content, fight.me, fight.foe)
    fight.bout = tactics.open_bout(a.kit, b.kit, a.name, b.name, pvp=True)
    tier = None
    while fight.round < fight.rounds:
        fight.move = pick(fight.foe)
        arena_bout.exchange_full(fight, pick(fight.me), content, rng, trng)
        fight.round += 1
        tier = arena_bout.verdict(fight, duel)
        if tier is not None:
            break
    return tier or "僵持"


def siege(ctx: Game) -> list[str]:
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    lf = _life(ctx)
    if lf is None or not _at_hall(ctx) or siege_problem(ctx, lf) is not None:
        return ["此刻無法這麼做。"]
    p.stamina -= t.siege_stamina
    me = snapshot(ctx)
    foes = defenders(ctx, lf)
    day = game_rules.game_day(c, ctx.state.world)
    lines, wins = [], 0
    for i, foe in enumerate(foes):
        tier = bout(me, foe, c, (_season(ctx), p.name, day, i))
        wins += tier in WIN_TIERS
        lines.append(SIEGE_ROUND.format(n="一二三"[i], who=foe.name, tier=tier))
    won = wins * 2 > len(foes)
    k, now = _key(ctx), _now(ctx)
    took = {"silver": 0}
    flags = list(t.flags)

    def _apply(life) -> None:
        hall = life.hall
        hall.tries[k] = day
        if won:
            take = int(hall.silver * float(t.siege_take))
            hall.silver -= take
            n = Z.flags(c, hall.silver)
            if n >= 1 and Z.flags(c, hall.silver + take) == n:  # 拿了一成旗還在：倒一面
                hall.silver = min(hall.silver, flags[n - 1] - 1)
            hall.raided_at = now
            took["silver"] = take
            hall.log = (hall.log + [SIEGE_LOG_WIN.format(who=p.name, silver=take)])[-8:]
        else:
            hall.log = (hall.log + [SIEGE_LOG_LOSE.format(who=p.name, score=f"{wins}比{len(foes) - wins}，")])[-8:]

    _mutate(ctx, _apply)
    if won:
        p.stats["silver"] = int(p.stats.get("silver", 0)) + took["silver"]
        Z.bag(p).picks += 1
        return [*lines, SIEGE_WIN.format(silver=took["silver"]), f"銀兩 +{took['silver']}", f"體力 -{t.siege_stamina}"]
    return [*lines, SIEGE_LOSE, f"體力 -{t.siege_stamina}"]


# ── 畫面 ──


def view(ctx: Game) -> dict:
    """俠客頁門下那一段多出來的幾塊：度化（寺裡的人）、鐘聲（被盯上的人）、聚義廳（寨裡的人）、門派給的四階、身上的門規小印。"""
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    out: dict = {}
    lf = _life(ctx)
    if lf is None:
        return out
    now = _now(ctx)
    if Z.sect_on(c, Z.BAIMA):
        if p.sect == Z.BAIMA:
            near = sorted(((Z.duhua_now(c, ctx.state.world, m, now), k) for k, m in lf.duhua.items()), key=lambda x: (-x[0], x[1]))
            out["duhua"] = {
                "taken": len(lf.taken),
                "near": [{"left": max(1, math.ceil((float(t.duhua_full) - pts) / float(t.duhua_spare))), "who": _name_of(ctx, k)}
                         for pts, k in near if pts >= float(t.duhua_warn)][:5],
                "ordained": Z.ordained(ctx.state, c), "until": ctx.stamp(Z.bag(p).ordained_until) if Z.ordained(ctx.state, c) else "",
            }
        else:
            pts = Z.duhua_now(c, ctx.state.world, lf.duhua.get(_key(ctx)), now)
            if pts >= float(t.duhua_warn):
                out["bell"] = BELL
    if Z.sect_on(c, Z.LULIN) and p.sect == Z.LULIN:
        hall = lf.hall
        n = Z.flags(c, hall.silver)
        nxt = t.flags[n] if n < len(t.flags) else None
        out["hall"] = {
            "silver": hall.silver, "flags": n, "next": nxt, "short": (nxt - hall.silver) if nxt else 0,
            "perks": [{"name": FLAG_NAMES[i], "note": FLAG_NOTES[i], "on": i < n} for i in range(3)],
            "purse": int(p.stats.get("silver", 0)), "log": list(reversed(hall.log))[:4],
            "tribute": ctx.stamp(hall.tribute_until) if hall.tribute_until > now else "",
            "official": Z.vowed(ctx.state, c, "通官"),
        }
    from . import qingyi, tomb  # noqa: PLC0415

    if (stones := tomb.view(ctx, lf)) is not None:
        out["tomb"] = stones
    if (talk := qingyi.view(ctx, lf)) is not None:
        out["qingyi"] = talk
    b = p.zongmen
    if b is not None and b.picks > 0:
        out["picks"] = {"n": b.picks, "mats": [{"id": mid, "name": c.materials[mid].name} for mid in claim_mats(c)]}
    marks = Z.marks(ctx.state, c)
    if marks:
        out["marks"] = marks
    return out


def _name_of(ctx: Game, key: str) -> str:
    """名號鍵 → 名號（讀存檔；讀不到照鍵寫）。"""
    state = CharacterStore(ctx.world.db).load(key)
    return state.player.name if state is not None else key
