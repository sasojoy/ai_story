"""探索一顆的動作（功能包 tianxia/features/explore/；原本是 Game 上探索一顆的 15 個方法，開發規範手冊 3.2、主動搬六包第 3＋4 批）。

**名字陷阱**：名字帶 outing 的（`outing_on`、`outing_foe`、`outing_weights`、`outing_plan_at`、`outing_plan`、`outing_option`、
`outing_fight`、`outing_event`、`outing_ledger`）是探索一顆（出門一趟只碰上一件事）的，不是走一趟；這一批兩樣都進這一包，不改名。

ctx 是 Game（第一階）；只叫 tianxia/core/services_list.md 那張清單上的方法。本體照搬、一個字不改（self 換成 ctx、explore_one 模組換成
explore_rules）；函式名＝原本的方法名去掉前導底線，一個例外：`_outing_plan(loc)` 是 `outing_plan_at`（跟 `outing_plan()` 分開）。
Game 上留 7 個一行委派（第 3＋4 批是 9 個；核心原位的選單那一格、`_act` 的 act:explore、行動列底下那一行、紀錄的標題在全部拆包
第 11 批換成 act 子動詞的掛鉤〔__init__.py 的 verbs〕，`_outing_option`、`_explore_one` 拿掉；還在叫的：輿圖、server 的 mostly 與輿圖、
出陣包〔_outing_on〕、bot_policy、腳本、測試）。包裡互相叫直接叫這裡的函式；經 ctx 叫的是 `_outing_plan`、`outing_plan`、`odds`
（這一包的 tianxia/features/explore/tests/test_explore_one.py 換掉 game._outing_plan、test_explore_one_2e 換掉 game.odds：換掉的才打得到）與 `outing_plan`、
`map_mostly` 照搬原本寫法的 `ctx._outing_on()`；第 11 批的 verbs() 與 outing_note 直接叫 outing_on（沒有測試換掉它，手冊第十五節）。
擲骰都用自己的亂數（explore_rules.rng_for），Game.rng 一次都不多、不少（頭目戰與仗本身照它們原本的）。
"""
from __future__ import annotations

import contextlib
import functools
import json
import random
from dataclasses import dataclass
from pathlib import Path

from tianxia import battlelog  # 共用規則層（戰報：出門一趟・遭遇的標籤、拆得失）
from tianxia.core import bounty_base
from tianxia import conquest  # 共用規則層（站在自家領地多給的那一個）
from tianxia import events as event_rules  # 共用規則層（事件：抽不抽得到、藏起來的、照輪替抽）
from tianxia import growth  # 共用規則層（三道閘：今天第幾場、疲勞、對手的檔）
from tianxia import insights  # 共用規則層（悟不悟得出）
from tianxia import journal, team
from tianxia import materials  # 共用規則層（素材的發放）
from tianxia import precise  # 共用規則層（這一則結識得到誰）
from tianxia import prologue as prologue_rules  # 共用規則層（序章裡探索照舊是寫好的那幾步）
from tianxia import renown  # 共用規則層（名聲：頭目的倍數）
from tianxia import story_base  # 共用規則層（一條線的底座：開頭擲不擲中）
from tianxia import territory  # 共用規則層（地盤：這一處此刻歸誰）
from tianxia.core.option import Option
from tianxia.core.services import PILL_FOUND, checkin_on  # 核心（回體丹那一句、簽到開著沒）
from tianxia.core.explore_base import LOSE_WORD  # 勝算的「必敗」（輿圖包也讀；全部拆包第 49 批搬到核心的服務檔、第 50 批移到核心的 core/explore_base.py）
from tianxia.events import event_candidates, pick_event  # 共用規則層（事件：候選、抽一則）
from tianxia.models import DuelBoss, Event, Location, Squad
from tianxia.rules import check_condition, day_turn, jianfa

from . import banter, errands, explore_rules, howto, outing_rules


@dataclass(frozen=True)
class OutingPlan:
    """減法季探索一顆（整合設計 4.1）：這一處此刻出門一趟會怎麼抽（Game._outing_plan；鈕上的小字、行動列底下那一行、真的出門、假人打分數
    都讀這一份，說的跟擲的不會走樣）。只讀，不擲骰。"""

    kind: str  # 這一處算哪一種地點（explore_rules.kind_of：town、temple、ford、wild、hill、camp）
    weights: dict[str, int]  # 這一趟四類事的比重（explore_rules.weights；這裡此刻抽不到事件、悟不出的那一類已經是 0；接了討伐懸賞只有遭遇）
    how: str | None  # 遭遇打誰：bounty 討伐懸賞那一路（對它必敗時不算，2e）、spar 自家營寨跟同袍比劃、foe 這裡最弱的對手、town 城裡的地痞；都沒有是 None
    foe: Squad | None  # 那一路
    boss: DuelBoss | None  # 遭遇有機會撞上的頭目（接了這裡的討伐懸賞不擲）
    hint: str  # 鈕上括號裡最後那一段小字，也是四格探索那一格的小字（/api/main 的 mostly；explore_rules.hint_of：地點種類的字加上面 weights 最重的一類；有賞、同袍比劃）；最後兩個字是輿圖名字旁（map_mostly）

    @property
    def foe_note(self) -> str | None:
        """行動列底下那一行補的那一句（howto.OUTING_FOE 的鍵）；一般的對手不補。"""
        return self.how if self.how in ("town", "spar", "bounty") else None


def outing_on(ctx) -> bool:
    """探索一顆在這一季開著（Config.jianfa 的 explore_one＋開季的章，rules.jianfa），而且不在序章裡（序章照舊按「探索」走寫好的那幾步）。
    開著時選單上只剩一顆「探索」（act:explore，出門一趟）。"""
    return jianfa(ctx.content, ctx.state.world, "explore_one") and not prologue_rules.active(ctx.state, ctx.content)


def outing_foe(ctx, loc: Location, kind: str) -> tuple[str | None, Squad | None]:
    """遭遇拍打誰（設計 4.1，PM 2026-10-25 第 3 件）：手上有這裡的討伐懸賞、那一路不是自己人，就是它（bounty；易手了也找得到）；
    **可是對那一路的勝算是必敗時不算**（2e，FB-880，企劃者 2026-10-26「勝算是必敗時不強制打懸賞，照原本的表抽」）：
    問的是鈕上寫勝算的同一個函式（odds，固定種子、不碰 Game.rng），必敗就當這一處沒有這張懸賞，往下照沒有懸賞時挑；變強到不再必敗
    就又是它。自家營寨（營類、此刻歸自己這一邊、有自家的隊伍）是跟同袍比劃（spar，_sortie_host 那一路）；否則這裡此刻站的、
    不是自家的隊伍裡最弱的一路（foe）；城類的地點自己沒有對手才換成地痞（town，Config.jianfa.town_foes 的第一路）。都沒有是 (None, None)。"""
    s, c = ctx.state, ctx.content
    for b in bounty_base.mine(s, c):
        if b.kind == "strike" and b.location == loc.id and b.squad in c.squads and not ctx._drills_with(c.squads[b.squad]):
            if ctx.odds(b.squad) == LOSE_WORD:
                continue  # 打不贏的懸賞不強制：這一處當作沒有它（沒有放棄，手上還揭著）
            return "bounty", c.squads[b.squad]
    side = ctx._side()
    if kind == explore_rules.CAMP and side is not None and territory.controller(s.world, c, loc.id) == side:
        host = ctx._sortie_host(loc)
        if host is not None:
            return "spar", host
    foes = ctx._wild_foes(loc)
    if foes:
        return "foe", min(foes, key=lambda foe: foe.difficulty)  # 同分取這裡列的第一路
    if kind == explore_rules.TOWN:
        sid = next((sid for sid in c.config.jianfa.town_foes if sid in c.squads), None)
        if sid is not None:
            return "town", c.squads[sid]
    return None, None


def outing_weights(ctx, loc: Location, *, has_foes: bool, bounty_here: bool, hidden: set[str] | None = None) -> dict[str, int]:
    """這一處這一趟四類事的比重（explore_rules.weights：表照標籤或 explore_mix、危險度、懸賞、有沒有對手），再把此刻做不到的歸 0：
    抽不到事件（一次性、可重複的都沒有）事件是 0，悟不出（insights.explore_gives 是空的，或這個遊戲日在這裡選錯過做法）感悟是 0——
    那一份照比重分給其餘的。只讀，不擲骰。hidden：藏起來的事件（events.hidden_events），替好幾處一起問時（map_mostly）先算好給。"""
    s, c = ctx.state, ctx.content
    weights = explore_rules.weights(c.config.jianfa, loc, has_foes=has_foes, bounty_here=bounty_here)
    # 一次性與奇遇（rare）加可重複的（common）就是全部（pool=None），一趟只問一次，找到一則就夠
    if not event_rules.has_event_candidates(s, c, "explore", hidden=hidden):
        weights[explore_rules.EVENT] = 0
    if not insights.explore_gives(loc, c) or ctx._sense_missed(loc):  # 選錯過做法問有所感包（查詢服務，全部拆包第 24 批：包不 import 包）
        weights[explore_rules.INSIGHT] = 0
    return weights


def outing_plan_at(ctx, loc: Location, *, hidden: set[str] | None = None) -> OutingPlan:
    """這一處此刻出門一趟怎麼抽（OutingPlan）：比重照 outing_weights。這裡沒有一般對手（也沒有討伐懸賞）遭遇就是 0，那一份分給其餘三類；
    頭目不算對手（FB-815：只有頭目的地點不是一定撞上他）——他是這一趟另外擲的（explore_one：5% × 名聲倍數），擲中那一趟才是
    遭遇。接了討伐懸賞：這一趟就是遭遇（weights 只有遭遇，explore_rules.encounter_only）；對懸賞那一路是必敗時不算（_outing_foe，2e），
    整份（對手、頭目、比重、小字）跟沒有這張懸賞時一樣。只讀，不擲骰（判勝算也不碰 Game.rng）。"""
    s, c = ctx.state, ctx.content
    cfg = c.config.jianfa
    table = explore_rules.kind_of(cfg, loc)
    kind = table.kind
    how, foe = outing_foe(ctx, loc, kind)
    # 接了懸賞：遭遇就是懸賞那一路，不擲頭目；此刻遇得上的頭目問單挑包（查詢服務 ctx._boss_ready，全部拆包第 12 批）
    boss = None if how == "bounty" else ctx._boss_ready()
    weights = outing_weights(ctx, loc, has_foes=foe is not None, bounty_here=how == "bounty", hidden=hidden)
    return OutingPlan(kind=kind, weights=weights, how=how, foe=foe, boss=boss, hint=explore_rules.hint_of(kind, how, weights, table.name or ""))


def mostly_here(ctx) -> str:
    """四格探索那一格的小字（/api/main 的 mostly；雲端批 5 的欄位，網頁 m.mostly）：探索一顆開著時是出門一趟的那一份
    （_outing_plan 的 hint：地點種類的字，招牌類此刻的比重是 0 才改寫比重最高的那一類；接了討伐懸賞「…有賞」、自家營寨「同袍比劃」，跟鈕上括號那一段同一個字）；
    關著照雲端的 mapdata.mostly_here（照地點的小圖）。在路上是空字串。"""
    plan = ctx.outing_plan()
    if plan is not None:
        return plan.hint
    return ctx._map_mostly_here()  # 輿圖包的查詢（全部拆包第 49 批；原本直接叫 mapdata.mostly_here）


def outing_plan(ctx) -> OutingPlan | None:
    """探索一顆開著時，這裡此刻出門一趟怎麼抽（假人打分數、量表讀；同 _outing_plan）；關著、序章裡、在路上是 None。"""
    p = ctx.state.player
    if not ctx._outing_on() or p.journey is not None:
        return None
    return ctx._outing_plan(ctx.content.locations[p.location])


def map_mostly(ctx) -> dict[str, str] | None:
    """輿圖第一層名字旁的兩個字（2f，FB-886；PM 2026-10-26「照這一處自己的比重寫，跟鈕上同一套」）：每一個畫得出來的地點，這個人**站過去之後**
    鈕上小字的最後兩個字（explore_rules.tail_of：多事、多敵、多料、多悟、參半，接了這裡的討伐懸賞「有賞」、自家營寨「比劃」）。
    替每一處「假裝站過去」叫 _outing_plan（鈕、四格、行動列那一行讀的同一個函式，不另寫一份判斷）：危險度、有沒有對手（看的人是哪一邊、
    這一處此刻歸誰）、懸賞、自家營寨、抽不到事件、悟不出感悟都算進去，也就不看他現在站在哪。探索一顆沒開著、序章裡（探索鈕是寫好的幾步，
    沒有比重可看）是 None，名字旁照舊（mapdata.place_mostly）。只讀，不擲骰、不動存檔（站回原處），在路上也算得出。"""
    if not ctx._outing_on():
        return None
    out: dict[str, str] = {}
    hidden = event_rules.hidden_events(ctx.state, ctx.content)  # 藏起來的事件不看站在哪，四十幾處共用一份，不必每處重算
    for loc_id in ctx._map_open_places():  # 輿圖包的查詢（全部拆包第 49 批；原本直接叫 mapview.open_places）
        with standing_at(ctx, loc_id):
            plan = ctx._outing_plan(ctx.content.locations[loc_id], hidden=hidden)
        out[loc_id] = explore_rules.tail_of(plan.how, plan.weights)
    return out


@contextlib.contextmanager
def standing_at(ctx, loc_id: str):
    """裡面的讀取都當作這個人已經站在 loc_id（沒有在路上）：state 換成一份淺拷貝（只有 player 的位置與路上換掉，其餘還是同一批物件，不動它們），
    出了範圍（含丟例外）換回原來那一份。給「站過去之後會怎樣」的只讀查詢用（map_mostly）：事件抽得到嗎、對手是誰、勝算的地利都看
    state.player.location，一處一處改函式簽名既費事又會漏，換一份 state 才跟真的站過去一樣。範圍裡不准寫。"""
    home = ctx.state
    ctx.state = home.model_copy(update={"player": home.player.model_copy(update={"location": loc_id, "journey": None})})
    try:
        yield
    finally:
        ctx.state = home


def outing_option(ctx, loc: Location) -> Option:
    """探索一顆的鈕：「探索（體力 15・城裡多事）」，括號裡最後那一段是這一處多半給什麼（同 /api/main 的 mostly，mostly_here）。"""
    return ctx._cost_option("act:explore", "探索", ctx.content.config.jianfa.explore_stamina, note=ctx._outing_plan(loc).hint)


def insight_blocked(ctx, loc: Location) -> bool:
    """探索那一行的悟意境那一支，是不是只因為這個遊戲日在這裡選錯過做法才拿掉（這裡本來悟得到、比重不是 0）：是的話那一行
    句尾補一句什麼時候才悟得出（howto.explore_line）。"""
    c = ctx.content
    return (
        ctx._sense_missed(loc)
        and c.config.explore_mix_of(loc.tags).weights.get("insight", 0) > 0 and bool(insights.explore_gives(loc, c))
    )


def outing_note(ctx, loc: Location) -> str | None:
    """行動列底下探索那一行（act 子動詞，第 11 批從 Game.action_notes 搬來）：探索一顆開著時寫這一處多半給什麼，比重照擲骰用的那一份
    （經 ctx._outing_plan：測試換掉它）；關著寫舊探索那一行（第 59 批併進來：比重照 ctx._explore_weights、悟意境被拿掉照 insight_blocked）。"""
    if not outing_on(ctx):
        c = ctx.content
        legend = c.config.legend_item_name if c.config.explore_legend_chance > 0 else None
        blocked = insight_blocked(ctx, loc)
        kind, until = day_turn(c, ctx.state.world) if blocked else ("at", None)
        return howto.explore_line(ctx._explore_weights(loc), legend, blocked, until, later=kind == "later")
    plan = ctx._outing_plan(loc)
    return howto.outing_line(plan.weights, plan.foe_note)


def home_gather(ctx, loc: Location, mids: list[str]) -> list[str]:
    """領地爭奪：人站在自家領地找素材，Config.conquest.gather_bonus_chance 的機會多一個同屬性的一階（設計 4.5；散人在開季中立的區塊也算）。
    屬性照這一下找到的第一個素材，沒找到照地點寫的第一種素材；擲骰用這一次探索自己的亂數（用途「領地」），不碰 Game.rng。
    開關關著、不在自家是空的，一個字都不變。"""
    s, c = ctx.state, ctx.content
    if not conquest.home(s, c):
        return []
    rng = explore_rules.find_rng(ctx.world.get_season_number(), s.player.name, s.player.explore_seq, "領地")
    if rng.random() >= c.config.conquest.gather_bonus_chance:
        return []
    pool = [m for m in [*mids, *loc.materials] if m in c.materials]
    attribute = c.materials[pool[0]].attribute if pool else None
    mid = explore_rules.one_of(c, {attribute} if attribute else set(), 1, rng)
    line = materials.grant(s, c, mid) if mid is not None else None
    return [conquest.HOME_GATHER_LINE, line] if line else []


def pill_find(ctx, rng: random.Random) -> list[str]:
    """素材那一拍掉一顆回體丹（21 天季，正式季整合 6.4；Config.checkin.pill_drop）：用探索自己的亂數（用途「回體丹」），
    不碰別的骰。兩行同破境丹：「獲得」開頭的敘事與「回體丹 +1」（寫進紀錄的數值變化）。"""
    c = ctx.content
    chance = c.config.checkin.pill_drop
    if chance <= 0 or not checkin_on(c, ctx.state.world) or rng.random() >= chance:
        return []
    ctx.state.player.stamina_pills += 1
    name = c.config.stamina_pill_name
    return [PILL_FOUND.format(name=name), f"{name} +1"]


def explore_one(ctx) -> list[str]:
    """出門一趟（減法季探索一顆，整合設計 4.1）：扣 explore_stamina（15），照這一處的比重（_outing_plan）抽**一件事**
    （explore_rules.draw；2d，企劃者 2026-10-26「只抽一件事情」，同天體力改 15）：遭遇、事件、素材、感悟其中一件，感悟不連兩趟，
    接了討伐懸賞這一趟就是遭遇（打懸賞那一路，交了差回原表）。素材與遭遇當場結算；事件或感悟端出來等玩家選；遭遇上撞到頭目時，
    那一趟收在頭目戰。回來寫成一段（content/outing_lines.json：出門那一句加這一件事的一句），後面一行「得：…　失：…」；
    這一趟沒收穫補一個一階素材；收尾照舊擲回體丹、殘譜、破境丹、打探懸賞、玉璽碎片。
    擲骰都用自己的亂數（explore_rules.rng_for），不碰 Game.rng（頭目戰與仗本身照它們原本的）。"""
    s, c = ctx.state, ctx.content
    p, cfg = s.player, c.config.jianfa
    loc = c.locations[p.location]
    plan = ctx._outing_plan(loc)
    p.stamina -= cfg.explore_stamina
    p.explore_seq += 1
    p.outing_event = ""  # 上一趟碰上的事件（給經驗那一則）此刻一定了結了
    roll = functools.partial(explore_rules.rng_for, ctx.world.get_season_number(), p.name, p.explore_seq)
    last_loc, _, last_kind = p.outing_last.partition(":")
    weights = plan.weights
    if plan.boss is not None and plan.foe is None and plan.how != "bounty":
        # 這裡只有頭目、沒有一般對手（官軍在長社，FB-815）：這一趟照 5% × 名聲倍數擲一次他；擲中了這一趟就是遭遇（頭目擋路），
        # 沒擲中就當這裡沒有對手——遭遇那一格已經分給其餘三類（plan.weights 的遭遇是 0）
        if roll("頭目").random() < c.config.duel.explore_chance * renown.duel_chance(s, c):
            weights = explore_rules.encounter_only()
    beat = explore_rules.draw(roll("拍"), weights, last_choice=last_kind if last_loc == loc.id else None)
    # 一條線（特殊事件）：在開頭的地方擲中了，這一趟就是那條線的第一段（關著、沒有線不擲；用自己的亂數，不動拍子）
    boost = outing_rules.rare_boost(s, c)  # 走一趟：段數越多，稀有的越容易來（不在路上是 1）
    strand = story_base.roll_start(s, c, roll("奇事"), boost=boost)
    if strand is not None:
        beat = explore_rules.EVENT
    # 結識大勢人物（Joy 2026-12-04）：這裡站著還沒結識的人物、他有結識的場面，照 meet_chance 擲中了這一趟就是那個場面
    # （討伐懸賞、頭目擋路的趟不換；沒有可結識的人不擲，別的亂數一個都不動）
    meet = meet_here(ctx, loc) if strand is None and weights != explore_rules.encounter_only() else None
    if meet is not None and roll("結識").random() < cfg.meet_chance:
        beat = explore_rules.EVENT
    else:
        meet = None
    # 探索空段第二輪（errands.py，開關 jianfa.explore_errands）：這一下本來是空段（野外撿料、配不上你的嘍囉）、這一處已經連著
    # errand_empty_max 下空段，這一下換成事件那一拍，原本那一下沿路照給（side）。頭目擋路、一條線、結識不算空段
    errand = errands.on(ctx)
    if errand:
        errands.clear_point(ctx)
    side, empty = None, False
    if errand and strand is None and meet is None and weights != explore_rules.encounter_only():
        boss_hit = beat == explore_rules.ENCOUNTER and plan.boss is not None and (
            plan.foe is None or roll("結算").random() < c.config.duel.explore_chance * renown.duel_chance(s, c))
        empty = (plan.kind != explore_rules.TOWN and beat == explore_rules.MATERIAL) or (
            beat == explore_rules.ENCOUNTER and not boss_hit and errands.fodder(ctx, plan))
        if empty and errands.dry_count(ctx, loc) >= cfg.errand_empty_max:
            side, beat, empty = beat, explore_rules.EVENT, False
    say, lines = roll("段落"), c.outing_lines
    story = [explore_rules.line(lines, "open", plan.kind, say, place=loc.name)]
    if ctx._draft is not None and not ctx._draft.tag:
        ctx._draft.tag = explore_rules.BEAT_WORDS[beat]
    before = len(ctx._draft.changes) if ctx._draft is not None else 0
    out: list[str] = []
    got_any, boss, choice = False, None, ""
    ctx._outing_close = set()
    ctx._beat = {"kind": beat, "rare": strand is not None, "won": None}  # 走一趟讀這一段是什麼（_outing_walk）
    rng = roll("結算")
    if beat == explore_rules.MATERIAL:  # 素材：找素材一定給的那一套（不展開分支；屬性照這裡的素材）
        found, items = _gather(ctx, loc, rng, boost)
        if items:
            story.append(explore_rules.line(lines, "material", "found", say, place=loc.name, item=items))
            got_any = True
        out += found
    elif beat == explore_rules.ENCOUNTER:
        if plan.boss is not None and (plan.foe is None or rng.random() < c.config.duel.explore_chance * renown.duel_chance(s, c)):
            boss = plan.boss  # 頭目擋路（5% × 名聲倍數；這裡只有頭目時直接對上）：頭目戰收在這一趟最後
            story.append(explore_rules.line(lines, "encounter", "boss", say, place=loc.name, foe=ctx._boss_face(boss)))
            got_any = True
        elif plan.foe is not None:
            # 嘍囉見你就退（errands.flee，開關 explore_errands）：收穫照打贏打折後的、不掉血；那一場沒打贏（極少）照真的打過寫
            fled = errands.flee(ctx, loc, plan, outing_fight, say) if errand and errands.fodder(ctx, plan) else None
            text, msgs, key, won = fled if fled is not None else (None, *outing_fight(ctx, loc, plan))
            ctx._beat["won"], ctx._beat["lost"] = won, key in ("lose", "town_lose")
            ctx._beat["foe"] = outing_rules.foe_look(plan.foe)  # 畫面照它挑對手的圖（黃巾、官兵、家丁、盜匪、猛獸）
            if won and ctx._outing_upset:  # 開打前勝算凶險以下還打贏：以弱勝強，這一趟收的時候記一則行狀
                ctx._beat["feat"], ctx._beat["feat_kind"] = plan.foe.name, outing_rules.FEAT_UPSET
            told = text or explore_rules.line(lines, "encounter", key, say, place=loc.name, foe=plan.foe.name)
            # 雜兵的對白（banter.py，開關 explore_banter）：碰上時的一句換掉旁白，或打完接一句撂話；見你就退的接一句
            if banter.on(ctx) and plan.how != "spar":
                talk = roll("台詞")
                if fled is not None:
                    story += [told] + [x for x in [banter.flee(ctx, loc, plan.foe, talk)] if x]
                else:
                    story += banter.fight(ctx, loc, plan.foe, key, told, talk) or [told]
            else:
                story.append(told)
            out += msgs
            got_any = won
    elif beat == explore_rules.EVENT:  # 要選的：事件（野類偏旅人那一類）；擲中了一條線就是那條線的第一段
        if meet is not None:
            ctx._beat["rare"] = True  # 走一趟那一行亮金：碰上的是一位大勢人物
        quiet = errand and strand is None and meet is None and (errands.quiet_today(ctx, loc) or errands.round_done(ctx))
        msgs = outing_rare(ctx, rng, boost) if quiet else []  # 歇著的地方奇遇照擲（只有可重複的那幾則歇著）
        if quiet and not msgs:  # 這一處的事件看完一輪：歇到下一個遊戲日，這一拍往外指（errands.pointer）
            again = errands.quiet_today(ctx, loc)  # 今天指過了：換短的一句，不把同一段話再說一次
            errands.mark_quiet(ctx, loc)
            story.append(errands.pointer(ctx, loc, FIGURE_INTROS, MEET_TAG, again=again, rng=say))
            got_any = True  # 往外指就是這一下的事：不補一階素材（期望值照原本的事件那一拍，不多給料）
        elif not quiet:
            msgs = ctx._story_begin(strand) if strand is not None else ctx._present(meet) if meet is not None \
                else outing_event(ctx, loc, plan.kind, rng, boost)
        p.outing_event = s.pending_event or ""  # 這一趟端出來的那一則（一條線的第一段也算）：了結時給經驗（event_exp）
        if msgs:
            story.append(explore_rules.line(lines, "event", "lead", say, place=loc.name))
            out += msgs
            got_any, choice = True, beat
    elif beat == explore_rules.INSIGHT:  # 要選的：感悟（有所感）
        story.append(explore_rules.line(lines, "insight", "lead", say, place=loc.name))
        out += ctx._sense_here(loc, rng)
        got_any, choice = True, beat
    if side == explore_rules.MATERIAL:  # 換成正事的那一下：原本抽到的料沿路照給
        found, items = _gather(ctx, loc, roll("沿路"), boost)
        if items:
            story.append(errands.side_found(items))
            got_any = True
        out += found
    elif side == explore_rules.ENCOUNTER:  # 原本碰上的嘍囉沿路照退
        text, msgs, _key, won = errands.flee(ctx, loc, plan, outing_fight, say)
        if text:
            story.append(text)
            if banter.on(ctx) and (talk := banter.flee(ctx, loc, plan.foe, roll("台詞"))):
                story.append(talk)
        out += msgs
        got_any = got_any or won
    if errand:
        errands.note_dry(ctx, loc, empty)
    if boss is not None:
        out += ctx._duel_start(boss)
    if not got_any:  # 這一趟沒收穫（素材找不到料、遭遇打輸或沒對手）：補一個一階素材（設計 4.1【PM】）
        kinds = {c.materials[m].attribute for m in loc.materials if m in c.materials}
        mid = explore_rules.one_of(c, kinds, 1, roll("補"))
        granted = materials.grant(s, c, mid) if mid is not None else None
        if granted:
            story.append(explore_rules.line(lines, "close", "empty", say, place=loc.name,
                                          item=explore_rules.items_of([granted], materials.GRANT_PREFIX)))
            out.append(granted)
    # 收尾的幾樣先算（打探懸賞交差在 45 級換成心得時，那一句「境界已到」也在這裡面，段落結尾要看得到它，FB-818）
    extras = pill_find(ctx, roll("回體丹")) + ctx._scrap_find() + ctx._legend_find(roll("破境丹"))
    extras += ctx.publish("outing", loc.id)  # 事件 outing（第 26 批）：打探懸賞（出門一趟就算）→撿玉璽碎片
    if any(line.startswith(team.CAPPED_XINDE.partition("，")[0]) for line in out + extras):
        ctx._outing_close.add("capped")
    for key in explore_rules.LINE_KEYS["close"]:  # 段落結尾：疲勞打了折、對手配不上你、境界已到（三道閘，設計 4.2）
        if key in ctx._outing_close:
            story.append(explore_rules.line(lines, "close", key, say, place=loc.name))
    p.outing_last = f"{loc.id}:{choice}" if choice else ""
    ledger = outing_ledger(ctx, out + extras, before)
    return ["".join(story)] + ([ledger] if ledger else []) + out + extras


def _gather(ctx, loc: Location, rng: random.Random, boost: float) -> tuple[list[str], str]:
    """素材那一拍找到的（找素材一定給的那一套；稀有的亮金、四階記一則行狀）：回（訊息, 段落裡寫的那一串東西）。"""
    s, c = ctx.state, ctx.content
    mids = explore_rules.gather_finds(c, loc, rng, boost=boost)
    if any(c.materials[m].tier >= 2 for m in mids if m in c.materials):
        ctx._beat["rare"] = True
    top = next((c.materials[m].name for m in mids if m in c.materials and c.materials[m].tier >= outing_rules.FEAT_TIER), "")
    if top:  # 稀世的素材：這一趟收的時候記一則行狀（outing.FEAT_ANNAL）
        ctx._beat["feat"], ctx._beat["feat_kind"] = top, outing_rules.FEAT_TREASURE
    found = [granted for mid in mids if (granted := materials.grant(s, c, mid))]
    found += ctx._home_gather(loc, mids)  # 領地爭奪：站在自家領地多給的那一個
    return found, explore_rules.items_of(found, materials.GRANT_PREFIX)


def outing_fight(ctx, loc: Location, plan: OutingPlan) -> tuple[list[str], str, bool]:
    """遭遇拍打的那一場：回（訊息, outing_lines 的 encounter 鍵, 打贏了沒）。自家營寨跟同袍比劃：不打、不掉東西，照 _sortie_host 那一路
    的心得經驗 camp_spar_share（三成，_drill_gains；算仗）。其餘照探索的野怪打（_squad_encounter(wild=True)：扣氣血減半、不問模型、不推大勢），戰報標
    「出門一趟・遭遇」；城裡的地痞戰利（銀兩、心得、掉的素材）乘 town_loot_scale、不算討伐；其餘打贏算討伐懸賞的交差。"""
    s, c = ctx.state, ctx.content
    cfg, foe = c.config.jianfa, plan.foe
    ctx._outing_upset = False
    gate = fight_gate(ctx, foe)  # 三道閘的前兩道（疲勞、對手配不配得上你）：這一場的經驗、心得、銀兩、掉的素材一起乘
    if plan.how == "spar":  # 對手那一路心得、經驗的 camp_spar_share（三成）乘三道閘的倍數（PM 2026-10-26：以前全額）
        return ctx._drill_gains(foe, cfg.camp_spar_share * gate, "camp_spar", echo=False), "spar", True  # 心得只由草稿記（FB-830）
    town = plan.how == "town"
    ctx._loot_scale = cfg.town_loot_scale if town else 1.0
    ctx._gate_scale = gate
    ctx._drop_scale = gate * ctx._loot_scale
    card = s.battle_card
    try:
        msgs = ctx._squad_encounter(foe.id, wild=True)
    finally:
        ctx._loot_scale = ctx._drop_scale = ctx._gate_scale = 1.0
    record = next((r for r in s.battles if r.id == s.battle_card), None) if s.battle_card != card else None
    won = record is not None and record.tier in team.WIN_TIERS
    # 以弱勝強：打贏了才回頭看開打那一刻的威力對這一路的勝算（team.odds_word，固定種子、不碰 Game.rng；沒打贏、沒懸賞的趟都不算勝算，2e）
    ctx._outing_upset = won and team.odds_word(record.our_power, foe) in outing_rules.FEAT_ODDS
    if not won:
        ctx._outing_close.discard("outlevel")  # FB-881：「對手配不上你，所得有限」只在打贏、真的因為對手檔打了折才寫；輸了、平手不寫
    if record is not None:
        record.label = battlelog.OUTING_LABEL
    if won and not town:
        done = ctx.publish("win", loc.id, foe.id)  # 事件 win（第 26 批）：懸賞榜的討伐
        changes, notes = battlelog.split_changes(done, for_record=True)
        record.changes += changes
        record.notes += notes
        msgs += done
    if won and not town and (ctx._practice_tier(loc) or 0) >= 1:
        s.player.newbie_marks.add("field2")  # 新手目標：在二級以上的地方打贏一場（這一季沒有尋敵，遭遇拍打贏也算，FB-816）
    tier = record.tier if record is not None else "落敗"
    if town:
        return msgs, "town_win" if won else "town_draw" if tier == "僵持" else "town_lose", won  # 平手有自己的句子（FB-819）
    return msgs, "win" if won else "draw" if tier == "僵持" else "lose", won


def fight_gate(ctx, foe: Squad) -> float:
    """遭遇拍這一場的倍數（減法季三道閘的前兩道，整合設計 4.2；Config.jianfa 的 drill_gates）：今天第幾場（PlayerState.fights_today，
    台灣 00:00 換日、照 _pill_day）的疲勞（growth.fatigue_factor：前 drill_full_per_day 場 1，之後每場 ×drill_decay，最低 drill_floor）
    乘對手的檔（growth.outlevel_factor：對手難度的檔比自己等級的檔低一檔 0.5、兩檔 0.1）。關著是 1、也不記場數（存檔一個鍵都不多）。
    打了折的那一道記進 _outing_close（段落結尾那一句：tired、outlevel）；outlevel 在 _outing_fight 看到這一場沒打贏時收回（FB-881：
    輸了、平手沒拿到東西，不是因為對手檔）。"""
    s, c = ctx.state, ctx.content
    if not jianfa(c, s.world, "drill_gates"):
        return 1.0
    cfg, p = c.config.jianfa, s.player
    today = ctx._pill_day()
    n = growth.nth_fight(fight_day=p.fight_day, fights_today=p.fights_today, today=today)
    p.fight_day, p.fights_today = today, n
    tired = growth.fatigue_factor(cfg, n)
    matched = growth.outlevel_factor(cfg, p.member.level, foe.difficulty)
    if tired < 1:
        ctx._outing_close.add("tired")
    if matched < 1:
        ctx._outing_close.add("outlevel")
    return tired * matched


def fatigue_next(ctx) -> float:
    """下一場遭遇的疲勞倍數（同 _fight_gate 的第一道，只讀、不記場數）：假人打探索的分數、量表讀；三道閘關著是 1。"""
    s, c = ctx.state, ctx.content
    if not jianfa(c, s.world, "drill_gates"):
        return 1.0
    p = s.player
    n = growth.nth_fight(fight_day=p.fight_day, fights_today=p.fights_today, today=ctx._pill_day())
    return growth.fatigue_factor(c.config.jianfa, n)


MEET_TAG = "結識"  # 結識大勢人物的小場面（content/events/meet.json）：不進池子（actions 是空的），由 meet_here 端


ROOT = Path(__file__).resolve().parents[3]


def _figure_intros() -> dict:
    """人物簡介（content/figure_intros.json，給不熟三國的玩家看；交友包讀同一個檔）：結識卡上那一行「他是誰」。沒有這個檔是空的。"""
    try:
        data = json.loads((ROOT / "content" / "figure_intros.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict)}


FIGURE_INTROS = _figure_intros()


def meet_face(ctx) -> dict | None:
    """停在結識場面上時，卡上那個人的像與一行簡介（Joy 2026-12-04「做」：讓玩家一眼記住這個人）：
    {name, role, who, src}；src 是 web/img/figures/full/<人物>.webp，檔案不在是 None（網頁照名字第一個字畫）。不是結識場面是 None。"""
    s, c = ctx.state, ctx.content
    event = c.events.get(s.pending_event) if s.pending_event else None
    if event is None or MEET_TAG not in event.tags:
        return None
    cid = next(iter(sorted(precise.meets(event))), None)
    if cid is None or cid not in c.characters:
        return None
    intro = FIGURE_INTROS.get(cid, {})
    face = ROOT / "web" / "img" / "figures" / "full" / f"{cid}.webp"
    return {"name": c.characters[cid].name, "role": intro.get("role", ""), "who": intro.get("who", ""),
            "src": f"/static/img/figures/full/{cid}.webp" if face.is_file() else None}


def meet_here(ctx, loc: Location) -> Event | None:
    """這一處此刻站著、還沒結識的大勢人物的結識場面（照內容順序第一則）；meet_chance 是 0（關著）、沒有人、都結識過是 None。
    人物站在哪照 ctx._figures_here()（求見名單同一份），條件照事件自己寫的（flags_none 結識:X：結識過就不再端）。"""
    s, c = ctx.state, ctx.content
    if c.config.jianfa.meet_chance <= 0:
        return None
    here = set(ctx._figures_here())
    if not here:
        return None
    hidden = event_rules.hidden_events(s, c)
    for event in c.events.values():
        if MEET_TAG in event.tags and event.id not in hidden and precise.meets(event) & here and check_condition(event.condition, s, c):
            return event
    return None


def outing_event(ctx, loc: Location, kind: str, rng: random.Random, boost: float = 1.0) -> list[str]:
    """事件拍（設計 4.1）：一次性奇遇先擲 rare_explore_chance（可重複的一則都沒有時直接是它）；沒中照防重複輪替抽這裡可重複的事件，
    野類的地點有標了「旅人」的就在那幾則裡抽（救助旅人那一類）。抽到就端出來（pending_event），一則都沒有是空的。"""
    s, c = ctx.state, ctx.content
    common = event_candidates(s, c, "explore", "common")
    if event_candidates(s, c, "explore", "rare") and (rng.random() < c.config.rare_explore_chance * boost or not common):
        if ctx._beat is not None:
            ctx._beat["rare"] = True
        return ctx._present(pick_event(s, c, "explore", rng, "rare"), "explore")
    travelers = [e for e in common if explore_rules.TRAVELER in e.tags] if kind == explore_rules.WILD else []
    event = event_rules.pick_from(s, c, travelers, "explore", rng) if travelers else None
    event = event or pick_event(s, c, "explore", rng, "common")
    return ctx._present(event, "explore") if event is not None else []


def outing_rare(ctx, rng: random.Random, boost: float = 1.0) -> list[str]:
    """這一處歇著時（errands.quiet_today）事件那一拍只擲奇遇（同 outing_event 前半）：擲中端出來，沒中是空的。"""
    s, c = ctx.state, ctx.content
    if event_candidates(s, c, "explore", "rare") and rng.random() < c.config.rare_explore_chance * boost:
        if ctx._beat is not None:
            ctx._beat["rare"] = True
        return ctx._present(pick_event(s, c, "explore", rng, "rare"), "explore")
    return []


def event_level_exp(cfg, level: int) -> int:
    """這個等級了結一則出門碰上的事件給幾點經驗（Config.jianfa.event_exp 每 10 級一檔，超過表的用最後一檔；空的是 0）。只算、不給。"""
    table = cfg.event_exp
    return table[min(level // 10, len(table) - 1)] if table else 0


def event_exp(ctx, event_id: str, success: bool) -> list[str]:
    """出門一趟碰上的事件了結（事件機制 event_done 的 explore 那一格；Joy 2026-12-02「處理那些事件角色應該也要漲經驗」）：
    是這一趟端出來的那一則（PlayerState.outing_event）才給，給完清掉（串下一則、別的行動端出的不給）。照等級那一檔（event_level_exp），
    檢定沒過乘 event_exp_fail；跟遭遇共用一天的場數（Joy 決定卡選「共用額度」：fights_today 記一場、照疲勞打折，三道閘關著不記不打折）。
    不是仗（growth 的 event）：45 級以後、跨過 45 的那一截換心得（team.player_exp／maxed_xinde，同懸賞交付）；同伴照拿全額（grant_team_exp）。
    開關是 event_exp 那一張表：空的什麼都不做、一個字都不寫。"""
    s, c = ctx.state, ctx.content
    p, cfg = s.player, c.config.jianfa
    if not event_id or p.outing_event != event_id:
        return []
    p.outing_event = ""
    base = event_level_exp(cfg, p.member.level)
    if base <= 0:
        return []
    tired = 1.0
    if jianfa(c, s.world, "drill_gates"):
        today = ctx._pill_day()
        n = growth.nth_fight(fight_day=p.fight_day, fights_today=p.fights_today, today=today)
        p.fight_day, p.fights_today = today, n
        tired = growth.fatigue_factor(cfg, n)
    exp = max(1, round(base * (1.0 if success else cfg.event_exp_fail) * tired))
    msgs: list[str] = []
    if team.maxed(c, p.member):
        gained = team.maxed_xinde(s, c, exp, "event")
        if gained:
            msgs += [team.MAXED_XINDE.format(n=gained), f"心得 +{gained}"]
    else:
        keep = team.player_exp(s, c, exp, "event")[0]
        gained = team.maxed_xinde(s, c, exp, "event")
        if gained:
            msgs += [team.CAPPED_XINDE.format(n=gained), f"心得 +{gained}"]
        if keep:
            msgs.append(f"經驗 +{keep}")
    return msgs + team.add_team_exp(s, c, ctx.world, exp, "event")


def outing_ledger(ctx, msgs: list[str], since: int) -> str:
    """出門一趟最後那一行「得：…　失：…」：這一趟的訊息裡撿到的東西（「獲得 精鐵砂 ×1」，只列這種「名 ×數量」的；破境丹、回體丹
    那一句說明不是一樣東西，帳上只列它後面的「破境丹 +1」，FB-831）與數值變化，加上草稿裡另外補的（仗的經驗，since 之後那幾筆）；
    同一個標籤加總，增加的寫在「得」、減少的（與內傷）寫在「失」。"""
    extra = ctx._draft.changes[since:] if ctx._draft is not None else []
    changes, notes = battlelog.split_changes(msgs)
    totals = journal.combine_changes(changes + extra)
    grants = (note.removeprefix(materials.GRANT_PREFIX) for note in notes if note.startswith(materials.GRANT_PREFIX))
    items = explore_rules.merge_items(item for item in grants if explore_rules.is_item(item))
    gains = items + [ch for ch in totals if journal.change_class(ch) == "tx-up"]
    losses = [ch for ch in totals if journal.change_class(ch) == "tx-down"]
    return explore_rules.ledger(gains, losses)
