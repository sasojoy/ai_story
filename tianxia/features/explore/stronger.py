"""走一趟打輸了，結算卡上指一條變強的路（Joy 2026-12-20「如果野外戰敗，應該指引玩家修煉武學或是指導獲得/合成意境」）。

照這個人此刻身上的東西挑，最多兩條：一條意境（沒裝上的先裝、能合的去煉製、什麼都沒有就說哪裡悟得到）、一條武學
（功法庫裡有更強的就換、心得夠就自創、這裡有人教就學、都沒有就說這一仗也長了熟練）。每一條的鈕帶到最後那一層
（意境那一張卡、功法庫那一門、煉製爐裡已經放好兩個），網頁照 go 帶過去（web/outing.js 的 outingStrongerGo）。
只讀：戰力在複本上試（might.with_art、might.best_place），不動存檔、不擲骰。開關 Config.jianfa.outing_stronger（week7、season21 開）。
字照文風規範 E（介面提示）寫；待 joy 潤只當索引。
"""
from __future__ import annotations

from tianxia import arts as arts_mod  # 共用規則層（意境槽）
from tianxia import fusion  # 共用規則層（合得起來嗎）
from tianxia import insights  # 共用規則層（意境的名字、此地最濃的）
from tianxia import library  # 共用規則層（功法庫、這裡教的武學）
from tianxia import might  # 共用規則層（戰力：換上、裝上之後）
from tianxia import team

# 待 joy 潤（索引）：這一段每一句
HEAD = "怎麼變強"
SLOT_SAY = "「{ins}」還沒裝上。裝進【{art}】，戰力 {now} → {then}。"
SLOT_PLAIN_SAY = "「{ins}」還沒裝上。裝進【{art}】的空槽，下一仗就用得上。"
SLOT_SWAP_SAY = "「{ins}」比【{art}】裡的「{old}」強。換上去，戰力 {now} → {then}。"
SLOT_GO = "去裝上"
FORGE_SAY = "「{a}」「{b}」可以放進煉製的爐裡，合成更高一路的意境。"
FORGE_SAME_SAY = "兩份「{a}」可以在煉製揉成一份，揉過的更深。"
FORGE_GO = "去煉製"
SENSE_SAY = "【{art}】的意境槽還空著。探索時靜下心「有所感」，就悟得到意境。"
SENSE_HERE_SAY = "【{art}】的意境槽還空著。探索時靜下心「有所感」，就悟得到意境；{place}最容易悟到「{ins}」。"
SWITCH_SAY = "功法庫裡的【{new}】比身上的【{old}】強。換上去，戰力 {now} → {then}。"
SWITCH_GO = "去換上"
CREATE_SAY = "心得夠自創一門了。自己的功夫，從第一成練起。"
CREATE_GO = "去自創"
LEARN_SAY = "這裡有人傳【{art}】。多學一門，就多幾格意境槽。"
LEARN_GO = "去學"
PRACTICE_SAY = "這一仗沒白挨：身上的武學照樣長了熟練。先挑好打的對手，打到下一成，威力就上來了。"
CULTIVATE_SAY = "攢下的心得可以把身上的武學再練深一成。"
CULTIVATE_GO = "去練"


TRY = 4  # 戰力在複本上試幾個（意境、功法庫各自）
PAIR_TRY = 200  # 合不合得起來最多問幾對


def on(ctx) -> bool:
    return bool(ctx.content.config.jianfa.outing_stronger)


def advice(ctx) -> list[dict]:
    """[{say, go, label}]：意境一條、武學一條（有的才給）。go 空的那一條只說話、不畫鈕。"""
    out = [x for x in (_insight_line(ctx), _art_line(ctx)) if x is not None]
    return out


def _worn(ctx) -> list:
    s, c, w = ctx.state, ctx.content, ctx.world
    m = s.player.member
    return [a for a in (team.player_art(s, c, w, k) for k in (m.wugong_id, m.neigong_id) if k) if a is not None]


def _insight_line(ctx) -> dict | None:
    s, c, w = ctx.state, ctx.content, ctx.world
    held = list(s.player.insights)
    now = might.now(s, c, w)
    # 一、手上還沒裝的意境：裝上（或換下較弱的那一格）戰力最高的那一個
    # 戰力要在複本上試（一次幾毫秒），/api/main 每次都畫：只試最有希望的 TRY 個——先是此刻就有空格收得下的，再照最深的那一重排
    worn = [a.id for a in _worn(ctx)]
    loose = [i for i in held if arts_mod.where_slotted(s, i) is None]
    fits = {i for i in loose if any(arts_mod.slot_problem(s, c, w, a, i) is None for a in worn)}
    loose.sort(key=lambda i: (i not in fits, -arts_mod.strength_of(s, i)))
    best = None
    for ins_id in loose[:TRY]:
        place = might.best_place(s, c, w, ins_id)
        # 空格裝上一律算（戰力低的時候四捨五入看不出差，回合裡的效果照樣有）；換下別的那一格要真的更強才算
        if place is None or (place["swap"] and place["might"] <= now):
            continue
        if best is None or place["might"] > best[1]["might"]:
            best = (ins_id, place)
    if best is not None:
        ins_id, place = best
        ins = insights.resolve(ins_id, c, w, s)
        name = ins.name if ins is not None else ins_id
        if place["swap"]:
            say = SLOT_SWAP_SAY.format(ins=name, art=place["name"], old=place["swap"], now=now, then=place["might"])
        elif place["might"] > now:
            say = SLOT_SAY.format(ins=name, art=place["name"], now=now, then=place["might"])
        else:
            say = SLOT_PLAIN_SAY.format(ins=name, art=place["name"])
        return {"say": say, "go": f"ins:{ins_id}", "label": SLOT_GO}
    # 二、合得起來的兩個：先挑能揉深身上那一份的（同一種），再挑任何一對
    pair = _forge_pair(ctx, held)
    if pair is not None:
        a, b, same = pair
        ia, ib = insights.resolve(a, c, w, s), insights.resolve(b, c, w, s)
        na, nb = (ia.name if ia else a), (ib.name if ib else b)
        say = FORGE_SAME_SAY.format(a=na) if same and na == nb else FORGE_SAY.format(a=na, b=nb)
        return {"say": say, "go": f"forge:{a}+{b}", "label": FORGE_GO}
    # 三、槽空著、手上沒東西裝：說哪裡悟得到
    empty = next((a for a in _worn(ctx) if None in arts_mod.slots_of(s, c, a)), None)
    if empty is None:
        return None
    loc = c.locations.get(s.player.location)
    strong = insights.strong_of(loc, c)
    ins = insights.resolve(strong, c, w, s) if strong else None
    if loc is not None and ins is not None:
        return {"say": SENSE_HERE_SAY.format(art=empty.name, place=loc.name, ins=ins.name), "go": "", "label": ""}
    return {"say": SENSE_SAY.format(art=empty.name), "go": "", "label": ""}


def _forge_pair(ctx, held: list[str]) -> tuple[str, str, bool] | None:
    s, c, w = ctx.state, ctx.content, ctx.world
    if len(held) < 2 or not fusion.can_forge(s, c):
        return None
    slotted = [i for i in held if arts_mod.where_slotted(s, i) is not None]
    rest = [i for i in held if i not in slotted]
    first, tries = None, 0
    for a in slotted + rest:  # 裝在身上的先：揉深它，下一仗就用得上
        for b in held:
            if b == a:
                continue
            tries += 1
            if tries > PAIR_TRY:
                return first
            if fusion.merge_problem(s, c, w, a, b) is None:
                ia, ib = insights.resolve(a, c, w, s), insights.resolve(b, c, w, s)
                same = ia is not None and ib is not None and fusion.same_kind(s, ia, ib)
                if same:
                    return a, b, True
                if first is None:
                    first = (a, b, False)
    return first


def _art_line(ctx) -> dict | None:
    s, c, w = ctx.state, ctx.content, ctx.world
    now = might.now(s, c, w)
    # 一、功法庫裡換上去更強的那一門
    lib = [a for a in (team.player_art(s, c, w, k) for k in s.player.arts) if a is not None]
    lib.sort(key=lambda a: -arts_mod.rating(c, a, s.player.art_levels.get(a.id, 1)))
    best = None
    for art_id in [a.id for a in lib[:TRY]]:
        then = might.with_art(s, c, w, art_id)
        if then is not None and then > now and (best is None or then > best[1]):
            best = (art_id, then)
    if best is not None:
        art_id, then = best
        new = team.player_art(s, c, w, art_id)
        m = s.player.member
        old_id = m.neigong_id if new is not None and new.kind == "內功" else m.wugong_id
        old = team.player_art(s, c, w, old_id) if old_id else None
        if new is not None:
            return {"say": SWITCH_SAY.format(new=new.name, old=old.name if old else "", now=now, then=then),
                    "go": f"lib:{art_id}", "label": SWITCH_GO}
    # 二、心得夠自創
    if ctx._create_on() and ctx._create_allowed() is None and s.player.stats.get("xinde", 0) >= ctx._create_price():
        return {"say": CREATE_SAY, "go": "create", "label": CREATE_GO}
    # 三、這裡有人教、學得了
    lesson = next((skill for skill, problem in library.lessons_here(s, c) if problem is None), None)
    if lesson is not None:
        return {"say": LEARN_SAY.format(art=lesson.name), "go": f"opt:learn:{lesson.id}", "label": LEARN_GO}
    # 四、打了才升的季：說這一仗也長了熟練；不是的季，心得付得起就去練
    if team.fight_practice_on(s, c):
        return {"say": PRACTICE_SAY, "go": "", "label": ""}
    kind = next((k for k in ("武學", "內功") if team.can_practise(s, c, k)), None)
    if kind is not None:
        return {"say": CULTIVATE_SAY, "go": f"worn:{kind}", "label": CULTIVATE_GO}
    return None
