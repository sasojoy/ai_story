"""四門獨門玩法第二批：潁川書院・清議與上書（設計稿 https://claude.ai/artifact/C58E2PRC7yeMJn68uAE53d；Joy 2026-11-30「四個都做！」）。

- 發議：書院的人在玩家卡上挑一句寫好的四字評（褒或貶，不能自己寫，不用審字），一天一句。
  新手期的人不能被貶；同門與結義兄弟不能互褒；一個人一週最多上榜一次；同一個人身上同時只掛一句等附議的。
- 附議：同門的議掛在師門頁，second_hours 內再有 second_need 位同門附議就上榜。上榜：被評的人名望 ±verdict_fame、
  那一句印在他的名號那一行 verdict_days 天（他自己同步時才寫進他的存檔：門派欠的帳 owed）；發議與附議的人各一份第四階素材（一週最多 picks_week 份）。
- 來辯：被貶的人到書院，跟發議那一刻抄下的分身打一場（設計稿寫「論武」，論武要兩個人同時在場，改成分身對打，同攻寨、問劍）。
  辯贏：那一句撤下、名望還回去、發議的人反扣 debate_fame；辯輸：發議的人一顆破境丹。一句只辯一次。
- 門規有辱斯文（截殺）罰的期間：不能發議、附議。
- 上書：青旗寨插了一面旗以後，書院的人可以在書院聯名上書剿寨，petition_need 人聯名，外人一面旗就能攻寨（不用等兩面）。
月旦評先挑清議榜、見聞的清議榜這一批沒有做。新寫給玩家看的字全部待 joy 潤。"""
from __future__ import annotations

from typing import TYPE_CHECKING

from tianxia import roster
from tianxia import rules as game_rules
from tianxia.characters import name_key
from tianxia.core import cards, jieyi_base
from tianxia.core import zongmen_base as Z
from tianxia.core.option import Option
from tianxia.world_state import SectOwed, Verdict

from . import life

if TYPE_CHECKING:
    from tianxia.engine import Game

KIND = "qingyi"
# ── 待 joy 潤：四字評（貶的那一半只說行事、不罵人）──
PRAISE = ("仁義可風", "俠肝義膽", "一諾千金", "古道熱腸", "急公好義", "臨危不亂")
BLAME = ("見利忘義", "反覆無常", "恃強凌弱", "背信棄義", "臨陣退縮", "趁火打劫")
POST_LABEL = "品評"
POST_GROUP = "品評"
POST_CONFIRM = "替{him}下一句「{word}」？同門兩人附議就上清議榜，{him}的名望跟著{dir}。被貶的人可以來書院辯。"
POST_DONE = "你替{him}下了一句「{word}」，掛在書院等同門附議。"
SECOND_LABEL = "附議：{who}「{word}」"
SECOND_DONE = "你附議了{poster}評{who}的那一句「{word}」。"
LISTED = "清議上榜：{who}「{word}」。"
OWED_LISTED_PRAISE = "書院的清議評你「{word}」，上了清議榜。"
OWED_LISTED_BLAME = "書院的清議評你「{word}」，上了清議榜。不服可以去書院辯。"
OWED_PICK = "（你評的「{word}」上了清議榜，書院給一份第四階素材。）"
OWED_CAPPED = "（你評的「{word}」上了清議榜；這一週書院給的素材已經拿滿了。）"
DEBATE_LABEL = "來辯：{poster}評你「{word}」"
DEBATE_CONFIRM = "跟{poster}留在書院的身手辯一場？辯贏了那一句撤下、名望還你；辯輸了{poster}多一顆破境丹。一句只能辯一次。"
DEBATE_WIN = "你辯贏了，「{word}」從清議榜上撤了下來。"
DEBATE_LOSE = "你沒辯贏，「{word}」照樣掛著。"
OWED_DEBATE_WIN = "{who}來書院辯「{word}」，你辯贏了，書院賞一顆破境丹。"
OWED_DEBATE_LOSE = "{who}來書院辯「{word}」，你辯輸了，那一句撤下，你的名望也跟著扣了一點。"
PETITION_LABEL = "聯名上書剿青旗寨"
PETITION_NOTE = "已有 {n}／{need} 人"
PETITION_DONE = "你在上書上簽了名（{n}／{need}）。"
PETITION_FULL = "書院聯名上書湊滿了，剿青旗寨的榜提早掛了出來：青旗寨插了一面旗就攻得了。"
ASKED_TODAY = "今天發過議了"
SHAMED = "有辱斯文還在罰"
NEWBIE = "初入江湖的人不能貶"
FRIEND = "同門與結義兄弟不能互褒"
LISTED_WEEK = "這一週已經上過榜"
PENDING = "身上已經掛著一句等附議"


def on(content) -> bool:
    return Z.sect_on(content, Z.ACADEMY)


def _week(ctx: Game) -> int:
    return game_rules.game_day(ctx.content, ctx.state.world) // 7


def _secs(ctx: Game, hours: float) -> float:
    return hours * 3600.0


def _live(ctx: Game, v: Verdict) -> bool:
    """還在等附議（沒過期、沒上榜）。"""
    t = ctx.content.config.zongmen
    return v.listed_at is None and not v.end and life._now(ctx) - v.at < _secs(ctx, float(t.second_hours))


def _shown(ctx: Game, v: Verdict) -> bool:
    """上榜、還印著（沒撤下、沒過期）。"""
    t = ctx.content.config.zongmen
    return v.listed_at is not None and v.end != "withdrawn" and life._now(ctx) - v.listed_at < Z.days(ctx.content, ctx.state.world, float(t.verdict_days))


def friends(ctx: Game, a, b) -> bool:
    return (a.sect and a.sect == b.sect) or jieyi_base.sworn(ctx.content, ctx.world, a.name, b.name)


def word_problem(ctx: Game, other: Game, word: str, lf) -> str | None:
    me, him = ctx.state.player, other.state.player
    if word in BLAME and roster.raid_newbie(other.state, ctx.content):
        return NEWBIE
    if word in PRAISE and friends(ctx, me, him):
        return FRIEND
    return None


def post_problem(ctx: Game, other: Game, lf) -> str | None:
    """卡上的品評：""＝不畫；None＝按得下去；其餘是原因。"""
    me, him = ctx.state.player, other.state.player
    if not on(ctx.content) or me.sect != Z.ACADEMY or name_key(me.name) == name_key(him.name) or lf is None:
        return ""
    if Z.vowed(ctx.state, ctx.content, "有辱斯文"):
        return SHAMED
    if lf.posted.get(name_key(me.name)) == game_rules.game_day(ctx.content, ctx.state.world):
        return ASKED_TODAY
    hk = name_key(him.name)
    if any(name_key(v.target) == hk and _live(ctx, v) for v in lf.verdicts):
        return PENDING
    if any(name_key(v.target) == hk and v.listed_at is not None and game_rules.game_day(ctx.content, ctx.state.world, v.listed_at) // 7 == _week(ctx)
           for v in lf.verdicts):
        return LISTED_WEEK
    return None


def buttons(game: Game, other: Game) -> list[cards.CardButton]:
    lf = life._life(game)
    problem = post_problem(game, other, lf)
    if problem == "":
        return []
    if problem is not None:
        return [cards.CardButton(action=KIND, label=POST_LABEL, note=problem, enabled=False)]
    him = other.state.player.name
    out = []
    for word in (*PRAISE, *BLAME):
        if word_problem(game, other, word, lf) is not None:
            continue
        out.append(cards.CardButton(
            action=KIND, arg=word, label=POST_LABEL, group=POST_GROUP, pick=f"{word}（{'褒' if word in PRAISE else '貶'}）",
            confirm=POST_CONFIRM.format(him=him, word=word, dir="漲" if word in PRAISE else "跌"),
        ))
    return out


def run(game: Game, other: Game, params: dict) -> list[str]:
    word = str(params.get("arg") or "")
    lf = life._life(game)
    if word not in (*PRAISE, *BLAME) or post_problem(game, other, lf) is not None or word_problem(game, other, word, lf) is not None:
        return ["此刻無法這麼做。"]
    me, him = game.state.player, other.state.player
    kit = life.snapshot(game)
    day, now, mk = game_rules.game_day(game.content, game.state.world), life._now(game), name_key(me.name)

    def _apply(lf) -> None:
        lf.verdict_seq += 1
        lf.verdicts.append(Verdict(id=lf.verdict_seq, target=him.name, poster=me.name, word=word, praise=word in PRAISE, at=now, kit=kit))
        lf.verdicts = lf.verdicts[-60:]
        lf.posted[mk] = day

    life._mutate(game, _apply)
    return [POST_DONE.format(him=him.name, word=word)]


cards.register(cards.CardAction(id=KIND, buttons=buttons, run=run, order=58))  # 論武（55）底下、截殺（60）上面


# ── 附議、來辯、上書（選單）──


def _reward(lf, who: str, word: str, week: int, cap: int) -> None:
    k = name_key(who)
    got = lf.rewarded.get(k)
    if got is None or got[0] != week:
        got = [week, 0]
    owed = lf.owed.setdefault(k, SectOwed())
    if got[1] < cap:
        got[1] += 1
        owed.picks += 1
        owed.lines.append(OWED_PICK.format(word=word))
    else:
        owed.lines.append(OWED_CAPPED.format(word=word))
    lf.rewarded[k] = got


def options(ctx: Game, lf) -> list[Option]:
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    if not on(c) or p.journey is not None:
        return []
    out: list[Option] = []
    me = name_key(p.name)
    if p.sect == Z.ACADEMY:
        shamed = Z.vowed(ctx.state, c, "有辱斯文")
        for v in lf.verdicts:
            if _live(ctx, v) and name_key(v.poster) != me and me not in {name_key(s) for s in v.seconds} and name_key(v.target) != me:
                out.append(Option(id=f"zongmen:second:{v.id}", label=SECOND_LABEL.format(who=v.target, word=v.word),
                                  note=SHAMED if shamed else f"{v.poster}發議", enabled=not shamed))
    if p.location != c.sects[Z.ACADEMY].location:
        return out
    for v in lf.verdicts:
        if name_key(v.target) == me and not v.praise and _shown(ctx, v) and not v.end and v.kit is not None:
            out.append(Option(id=f"zongmen:debate:{v.id}", label=DEBATE_LABEL.format(poster=v.poster, word=v.word),
                              note=f"體力 {t.siege_stamina}",
                              enabled=p.stamina >= t.siege_stamina,
                              confirm=DEBATE_CONFIRM.format(poster=v.poster), confirm_yes="辯"))
    if p.sect == Z.ACADEMY and Z.sect_on(c, Z.LULIN) and p.name not in lf.petition and len(lf.petition) < t.petition_need \
            and Z.flags(c, lf.hall.silver) >= 1:
        out.append(Option(id="zongmen:petition", label=PETITION_LABEL, note=PETITION_NOTE.format(n=len(lf.petition), need=t.petition_need)))
    return out


def second(ctx: Game, arg: str) -> list[str]:
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    lf = life._life(ctx)
    if lf is None or not on(c) or p.sect != Z.ACADEMY or Z.vowed(ctx.state, c, "有辱斯文"):
        return ["此刻無法這麼做。"]
    v = next((x for x in lf.verdicts if str(x.id) == arg), None)
    me = name_key(p.name)
    if v is None or not _live(ctx, v) or name_key(v.poster) == me or name_key(v.target) == me or me in {name_key(s) for s in v.seconds}:
        return ["此刻無法這麼做。"]
    them = life._load(ctx, v.target) if v.praise else None
    if them is not None and friends(ctx, p, them.player):
        return [FRIEND + "。"]
    now, week = life._now(ctx), _week(ctx)
    until = now + Z.days(c, ctx.state.world, float(t.verdict_days))
    listed = {"ok": False}

    def _apply(lf) -> None:
        here = next((x for x in lf.verdicts if x.id == v.id), None)
        if here is None or here.listed_at is not None or here.end or p.name in here.seconds:
            return
        here.seconds.append(p.name)
        if len(here.seconds) < t.second_need:
            return
        here.listed_at = now
        owed = lf.owed.setdefault(name_key(here.target), SectOwed())
        delta = t.verdict_fame if here.praise else -t.verdict_fame
        owed.fame += delta
        owed.verdict, owed.verdict_praise, owed.verdict_until = here.word, here.praise, until
        owed.lines.append((OWED_LISTED_PRAISE if here.praise else OWED_LISTED_BLAME).format(word=here.word))
        for who in (here.poster, *here.seconds):
            _reward(lf, who, here.word, week, t.picks_week)
        listed["ok"] = True

    life._mutate(ctx, _apply)
    out = [SECOND_DONE.format(poster=v.poster, who=v.target, word=v.word)]
    if listed["ok"]:
        out.append(LISTED.format(who=v.target, word=v.word))
    return out


def debate(ctx: Game, arg: str) -> list[str]:
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    lf = life._life(ctx)
    v = next((x for x in lf.verdicts if str(x.id) == arg), None) if lf is not None else None
    if (v is None or name_key(v.target) != name_key(p.name) or v.praise or not _shown(ctx, v) or v.end or v.kit is None
            or p.location != c.sects[Z.ACADEMY].location or p.stamina < t.siege_stamina):
        return ["此刻無法這麼做。"]
    p.stamina -= t.siege_stamina
    day = game_rules.game_day(c, ctx.state.world)
    tier = life.bout(life.snapshot(ctx), v.kit, c, (life._season(ctx), p.name, day, "來辯", v.id))
    won = tier in life.WIN_TIERS
    done = {"ok": False}

    def _apply(lf) -> None:
        here = next((x for x in lf.verdicts if x.id == v.id), None)
        if here is None or here.end:
            return
        here.end = "withdrawn" if won else "upheld"
        owed = lf.owed.setdefault(name_key(here.poster), SectOwed())
        if won:
            owed.fame -= t.debate_fame
            owed.lines.append(OWED_DEBATE_LOSE.format(who=p.name, word=here.word))
        else:
            owed.pills += 1
            owed.lines.append(OWED_DEBATE_WIN.format(who=p.name, word=here.word))
        done["ok"] = True

    life._mutate(ctx, _apply)
    if not done["ok"]:
        return ["此刻無法這麼做。"]
    lines = [f"對{v.poster}留在書院的身手：{tier}。"]
    if not won:
        return [*lines, DEBATE_LOSE.format(word=v.word), f"體力 -{t.siege_stamina}"]
    b = Z.bag(p)
    p.stats["fame"] = p.stats.get("fame", 0) + t.verdict_fame
    if b.verdict == v.word:
        b.verdict, b.verdict_until = "", 0.0
    return [*lines, DEBATE_WIN.format(word=v.word), f"名望 +{t.verdict_fame}", f"體力 -{t.siege_stamina}"]


def petition(ctx: Game) -> list[str]:
    c, t, p = ctx.content, ctx.content.config.zongmen, ctx.state.player
    lf = life._life(ctx)
    if (lf is None or not on(c) or p.sect != Z.ACADEMY or p.location != c.sects[Z.ACADEMY].location or not Z.sect_on(c, Z.LULIN)
            or p.name in lf.petition or len(lf.petition) >= t.petition_need):
        return ["此刻無法這麼做。"]
    seen = {"n": 0}

    def _apply(lf) -> None:
        if p.name not in lf.petition and len(lf.petition) < t.petition_need:
            lf.petition.append(p.name)
        seen["n"] = len(lf.petition)

    life._mutate(ctx, _apply)
    out = [PETITION_DONE.format(n=seen["n"], need=t.petition_need)]
    if seen["n"] >= t.petition_need:
        out.append(PETITION_FULL)
    return out


def petitioned(ctx: Game, lf) -> bool:
    return on(ctx.content) and len(lf.petition) >= ctx.content.config.zongmen.petition_need


def view(ctx: Game, lf) -> dict | None:
    """師門頁的清議（書院的人）：等附議的、本週上榜的。"""
    c, p = ctx.content, ctx.state.player
    if not on(c) or p.sect != Z.ACADEMY:
        return None
    t = c.config.zongmen
    me = name_key(p.name)
    waiting = [{"id": v.id, "who": v.target, "word": v.word, "praise": v.praise, "poster": v.poster, "seconds": list(v.seconds),
                "left": t.second_need - len(v.seconds), "until": ctx.stamp(v.at + _secs(ctx, float(t.second_hours))),
                "mine": name_key(v.poster) == me or me in {name_key(s) for s in v.seconds}}
               for v in lf.verdicts if _live(ctx, v)]
    listed = [{"who": v.target, "word": v.word, "praise": v.praise, "poster": v.poster, "n": 1 + len(v.seconds),
               "debated": v.end} for v in reversed(lf.verdicts) if _shown(ctx, v)][:6]
    return {"waiting": waiting, "listed": listed, "petition": len(lf.petition), "need": t.petition_need,
            "shamed": Z.vowed(ctx.state, c, "有辱斯文")}
