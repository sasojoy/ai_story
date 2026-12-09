"""陣營軍令（計畫 T6；軍令文件第二節、3.1～3.4、4.5；濃縮版內容表第三節）。

每週一 00:00（季曆）由季的事發令（world.WEEK_HOOKS → issue）：每個陣營照優先序挑 orders_per_week 道（留一格給進攻的軍令，見 _picks）。個人照做一次記一次
（credit，由引擎在遊歷打贏、守勢行動、糧車送到、挑戰打贏時呼叫）；全陣營湊滿額度（quota）那一刻套一次效果，發陣營軍情
（列前三名）與一則不具名的地方傳聞。

全部掛在第一季開關後面（rules.season_one：開關開著、這一季開季時也蓋了章）；開關關著時每個函式都什麼都不做、回空的。
**陣營的事只寫成陣營軍情（Rumor.layer＝"faction"），issue 不回傳任何訊息**：季的事回傳的訊息會進觸發同步那個人的
江湖紀錄，那個人可能是別的陣營。

不 import world、atlas、engine（world 會 import 這裡，掛 WEEK_HOOKS）。

共用規則層（全部拆包第 40 批收進 registry.SHARED）：不 import 功能包（截糧的站問 territory.on，原本經出陣包 sortie.on）。
改這一份 scripts/test_for.py 只挑自己檔名的 tests/figures/test_orders.py＋煙霧＋邊界（收進來之前經 atlas、rumor_view 往上找挑到 55 個檔）。
另外跑（-n 4）直接 import 它的：tests/acts/ 的 test_conquest_flip、test_conquest_rules、test_conquest_siege、test_territory；tests/bots/test_step；
tests/figures/ 的 test_gentry_allied、test_seats、test_week7_season；tests/ranger/test_season21_daily；tests/server/test_push_resistance；
tianxia/features/ 的 military/tests/test_admin_triggers、map/tests/test_map_web、test_mapdata、test_mapdata_layers、sortie/tests/test_sortie_duel、test_sortie_duel_lean、
test_sortie_duel_map、test_sortie_duel_words；slow 的 sortie/tests/test_bot_policy_conquest、map/tests/test_jianfa_3d_map_foes、sortie/tests/test_sortie_report。
世界的週初與每天代叫它（world._WEEK_CORE、_DAY_CORE），world.py 說明「另外跑」那一串也跑。

內容驗證 check_orders 也在這個檔（core_content 第二輪第 96 批，content.validate 在函式內叫）。"""
from __future__ import annotations

import hashlib
import math
import random
import re

from . import calendar, figures, push, rules, timetable
from .models import BEATS, MOVES, Content, OrderTemplate
from .state import GameState, Order, WorldState

KIND_NAMES = {
    "siege": "攻城", "defend": "守城", "intercept": "截糧", "escort": "護糧", "strike": "打擊",
    "scout": "探營", "courier": "送信", "pursue": "追剿",  # 軍令改版第三批（Config.order_life.kinds）
}
NEW_KINDS = ("scout", "courier", "pursue")  # 第三批的令種：kinds 關著時一道都不發
SIGN = {"guan": -1, "huang": 1}  # 往己方推：戰況 0 是官軍穩控、100 是黃巾控制
ENEMY = {"guan": "huang", "huang": "guan"}
TOP = 3  # 達成時陣營軍情列出前幾名（軍令文件第二節）
ISSUED = "本週軍令："  # 發令那一則陣營軍情的開頭
ISSUED_DAY = "今日軍令："  # 21 天季每天發令那一則的開頭（正式季整合設計 7.1；待 joy 潤）
DONE = "【軍令達成】"  # 達成那一則陣營軍情的開頭（「你不在的時候」照這兩個開頭挑陣營軍情的要點）
OPENING_WEEK = 1  # 開局週（OrderWhen.opening_fronts 只在這一週放寬）


def active(state: GameState, content: Content) -> bool:
    """這一季有軍令：第一季的規則開著（開關＋這一季的章），而且內容有軍令模板。"""
    return rules.season_one(content, state.world) and bool(content.orders.templates)


def quota(content: Content, template: OrderTemplate) -> int:
    """陣營總額度：照伺服器人數上限等比例換算（模板寫的是 3000 人的量），最少 order_quota_min。"""
    cfg = content.config
    return max(cfg.order_quota_min, math.ceil(template.quota_base * cfg.server_max_players / 3000))


def lively(state: GameState, content: Content) -> bool:
    """每天的軍令活起來（Config.order_life；軍令改版第一批，Joy 2026-12-09）：軍令每天一道的季、開關開著。不蓋章：下一道起照新的算。"""
    return content.config.order_life.enabled and daily(state, content)


def kinds_on(state: GameState, content: Content) -> bool:
    """新令種（探營、送信、追剿）與主將的口吻（軍令改版第三批）：軍令活起來開著、kinds 也開著。"""
    return lively(state, content) and content.config.order_life.kinds


def active_members(state: GameState, content: Content, faction: str) -> int:
    """這個陣營此刻真的在出力的人數：push.active_count 那一份名單（WorldState.active_pushers，時窗 Config.active_window_days）。"""
    w = state.world
    window = content.config.active_window_days * calendar.DAY / calendar.cal_scale(content, w)
    return sum(1 for last in w.active_pushers.get(faction, {}).values() if w.time - last <= window)


def quota_now(state: GameState, content: Content, template: OrderTemplate) -> int:
    """發令那一刻的額度：活起來的季照這一陣營真的在出力的人數算（ceil(人數 × quota_per_head)，最少 quota_floor，最多照舊的 quota），
    人少的伺服器也湊得滿（12/9 量到 10 人的季 7 天 28 道只成 1 道）；其他季照舊。"""
    full = quota(content, template)
    if not lively(state, content):
        return full
    cfg = content.config.order_life
    return min(full, max(cfg.quota_floor, math.ceil(active_members(state, content, template.side) * cfg.quota_per_head - 1e-9)))


def week_of(state: GameState, content: Content) -> int:
    return calendar.point(state.world.time, content, state.world).week


def daily(state: GameState, content: Content) -> bool:
    """21 天季：軍令每天 00:00 發一批（正式季整合設計 7.1），照「期」記的是季曆第幾天；其他季照週。軍令的字照同一個判斷
    （calendar.orders_daily，FB-502）。"""
    return calendar.orders_daily(state.world, content)


def period_of(state: GameState, content: Content) -> int:
    """軍令這一期的號碼（Order.week 存的就是它）：21 天季是季曆第幾天，其他季是第幾週。貢獻照舊照週記（week_of）。"""
    at = calendar.point(state.world.time, content, state.world)
    return at.cal_day if daily(state, content) else at.week


def deadline(state: GameState, content: Content, order: Order) -> float:
    """這一道的截止（世界秒）：21 天季是隔天 00:00，其他季是下週一 00:00。"""
    w = state.world
    if daily(state, content):
        return calendar.day_start(order.week + 1, content, w)
    return calendar.week_start(order.week + 1, content, w)


def current(state: GameState, content: Content, faction: str | None) -> list[Order]:
    """這一週、這個陣營的軍令（含已達成的）；散人、開關關著是空的。"""
    if faction is None or not active(state, content):
        return []
    period = period_of(state, content)
    return [o for o in state.world.orders if o.faction == faction and o.week == period]


def template_of(content: Content, order: Order) -> OrderTemplate:
    return next(t for t in content.orders.templates if t.kind == order.template and t.side == order.faction)


def neighbors(content: Content, loc_id: str) -> set[str]:
    """這個地點與相鄰的站（截糧：{地點} 與相鄰站遊歷都可能遇上糧隊）。"""
    return {loc_id} | {str(conn) for conn in content.locations[loc_id].connections}


def intercept_spots(content: Content, loc_id: str) -> set[str]:
    """截糧軍令的運糧隊在哪幾站（遇得上、打贏記功、假人往哪走都照它）：出陣開著時只在 {地點} 本身（FB-248，PM 2026-10-15：截糧的地點
    一律是戰線地點；相鄰站不再有糧隊，自家大本營截糧那一週的出陣照舊是守），關著時照舊是 {地點} 與相鄰站（neighbors）。"""
    from . import territory  # noqa: PLC0415  出陣開著＝地盤開著（出陣包 rules.on 的本體就是 territory.on）：共用規則層，不 import 出陣包（全部拆包第 40 批）

    return {loc_id} if territory.on(content) else neighbors(content, loc_id)


def figure_name(content: Content, fid: str | None) -> str:
    return figures.name_of(content, fid) if fid is not None else ""


def _loc_name(content: Content, loc_id: str | None) -> str:
    return content.locations[loc_id].name if loc_id is not None and loc_id in content.locations else ""


def title(content: Content, order: Order) -> str:
    """軍令的短標題：「攻城・潁川汝南」「截糧・南陽郊野」「護糧・新野→宛城」「打擊・張曼成」。"""
    if order.template == "escort":
        place = f"{_loc_name(content, order.start)}→{_loc_name(content, order.end)}"
    elif order.template == "intercept":
        place = _loc_name(content, order.location)
    elif order.template == "strike":
        place = figure_name(content, order.figure)
    elif order.template in ("scout", "courier"):
        place = _loc_name(content, order.location if order.template == "scout" else order.end)
    else:
        place = rules.trend_name(content, order.front) if order.front else ""
    return f"{KIND_NAMES.get(order.template, order.template)}・{place}"


def _value(state: GameState, content: Content, front: str) -> int:
    return rules.trend_value(state, content, front)


def _pressure(side: str, value: int) -> int:
    """這條戰線對這一方有多吃緊：官軍看戰況（越高越吃緊）、黃巾看 100－戰況；沒有戰線方向的陣營一律 0。"""
    if side == "guan":
        return value
    if side == "huang":
        return 100 - value
    return 0


def _event_within(state: GameState, content: Content, front: str, weeks: float):
    """這條戰線的下一件時刻表大事在 weeks 週（季曆）以內就回傳它，否則 None。"""
    event = timetable.next_event_on(state, content, front)
    if event is None:
        return None
    horizon = weeks * calendar.week_seconds(content, state.world)  # 7 天濃縮季的「週」是一段的平均
    gap = timetable.when(state, content, event) - state.world.time
    return event if gap <= horizon + calendar.EPS_SECONDS else None


def _enemy_sieged_last_week(state: GameState, side: str, front: str, week: int) -> bool:
    enemy = ENEMY.get(side)
    return any(
        o.done and o.faction == enemy and o.template == "siege" and o.front == front and o.week == week - 1
        for o in state.world.orders
    )


def siege_places(content: Content, faction: str, front: str, world: WorldState | None = None) -> list[str]:
    """這條戰線上打得到敵方陣營隊伍的地點（攻城的個人部分只算打贏敵方陣營的隊伍）；照內容檔的地點順序。
    地盤開著（＝領地爭奪）：這一邊此刻進度最高、推得動的那一塊（見下）。關著照舊看地點的 enemies。
    T6 審查 I2：沒有這種地點的戰線，攻城永遠湊不滿，不發攻城。潁川汝南以前沒有官軍隊伍、黃巾在那裡不發攻城；
    FB-184 開了官軍大營（整支官軍）之後黃巾在潁川汝南也有攻城（攻打官軍大營）。"""
    enemy = ENEMY.get(faction)
    from . import conquest  # noqa: PLC0415  conquest → territory → rules：在函式裡 import

    if conquest.on(content, world):
        # 領地爭奪（裁決 11；翻地與爭搶 PM 2026-10-20 第 1 條）：這條線上這一邊此刻進度最高、推得動的那一塊（conquest_day.today），而且那裡出陣攻打的對手每一路打贏都記得到
        # （同 _counts 的 siege_win，FB-531）。打贏那裡的守軍就算，還沒人佔的中立地、被敵方佔下的中立地站的中立駐軍與流寇也算
        # （裁決 20，PM 2026-10-21）。敵方大本營與廣宗搶不下（conquest.targets 先排掉），推不動、不列（裁決 18）
        return [
            loc_id for loc_id in _today(content, world, faction, "attack")
            if conquest.line_of(world, content, loc_id) == front
            and _all_enemy(content, faction, conquest.sortie_foes(world, content, loc_id, faction), garrison=True)
        ]
    return [
        loc_id for loc_id, loc in content.locations.items()
        if rules.front_of(content, loc_id) == front
        and any(content.squads[sid].faction == enemy for sid in loc.enemies if sid in content.squads)
    ]


def siege_win(faction: str | None, squad_faction: str | None, garrison: bool = False) -> bool:
    """打贏這一路算不算 faction 的攻城（軍令文件 3.1：敵方陣營的隊伍；操練、流寇、中立駐軍不算）。記功（_counts）與領地爭奪開著時
    列地點（siege_places）都問它：軍令卡、假人、記功同一個判斷（FB-531）。
    garrison（領地爭奪在這一季生效，裁決 20，PM 2026-10-21）：攻城＝此刻進度最高的那一塊（翻地與爭搶），打贏那裡的守軍就算——敵方陣營的兵，
    或沒有陣營的中立駐軍、流寇；自家的、別的陣營（豪強）的隊伍照舊不算。地點是不是那一塊由呼叫端看。"""
    if garrison and squad_faction is None:
        return True
    return squad_faction is not None and squad_faction == ENEMY.get(faction or "")


def _all_enemy(content: Content, faction: str, squads: list[str], garrison: bool = False) -> bool:
    """這裡出陣攻打的對手（至少一路）每一路打贏都算 faction 的攻城（garrison 同 siege_win）。"""
    return bool(squads) and all(siege_win(faction, content.squads[sid].faction, garrison) for sid in squads)


def _issuable(state: GameState, content: Content, t: OrderTemplate, front: str, week: int, opening: bool) -> bool:
    """這種軍令這週在這條戰線發不發得出來（濃縮版內容表 3.1「什麼時候發」）；攻城另外要那條戰線打得到敵方隊伍。
    例外：第 1 週（OPENING_WEEK）、這條戰線在 when.opening_fronts 裡就直接發，front_min／front_max、event_within_weeks、
    losing_by 都不看（FB-054，新手第一週要有一道走得到的軍令）；攻城的「打得到敵方隊伍」照舊先看。"""
    if t.kind == "siege" and not siege_places(content, t.side, front, state.world):
        return False
    if t.kind == "defend" and not _defendable(content, state.world, t.side, front):
        return False  # 領地爭奪：那條戰線這一邊此刻沒人來推、沒得守，不發守城（Joy 2026-11-11 決定卡「兩個都做」）
    if t.kind in NEW_KINDS:  # 第三批：開關關著一道都不發；追剿只在自家昨天在這條戰線攻城得手之後、那條線還打得到對面
        if not kinds_on(state, content):
            return False
        if t.kind == "pursue" and not (_won_siege_yesterday(state, t.side, front, week)
                                       and pursue_places(content, state.world, t.side, front)):
            return False
    if opening and front in t.when.opening_fronts:  # 開局週：這條戰線不看局勢（FB-054；21 天季是季曆第 1 週的每一天）
        return True
    when, v = t.when, _value(state, content, front)
    if when.front_min is not None and v < when.front_min:
        return False
    if when.front_max is not None and v > when.front_max:
        return False
    if when.event_within_weeks is not None and _event_within(state, content, front, when.event_within_weeks) is None:
        return False
    if when.losing_by is not None and _pressure(t.side, v) < 50 + when.losing_by:
        return when.or_enemy_siege and _enemy_sieged_last_week(state, t.side, front, week)
    return True


def _won_siege_yesterday(state: GameState, side: str, front: str, day: int) -> bool:
    """自家前一天（這一期的前一期）在這條戰線的攻城辦成了。"""
    return any(o.faction == side and o.week == day - 1 and o.template == "siege" and o.front == front and o.done
               for o in state.world.orders)


def pursue_places(content: Content, world: WorldState | None, side: str | None, front: str | None) -> list[str]:
    """追剿記得到的地點（軍令改版第三批）：領地爭奪的季是這條戰線上對面佔著（不在易手冷卻中）、出陣有對手可打的區塊——不只攻城那一塊，
    對面佔著的每一塊都算，打贏那裡的守軍記一次（同攻城：對面陣營的兵，或那裡的中立駐軍、流寇，siege_win(garrison=True)）；
    其他季是這條戰線上有對面陣營隊伍的地點（同舊規則的攻城，只算對面陣營的兵）。照內容檔的地點順序。"""
    from . import conquest  # noqa: PLC0415  conquest → territory → rules：在函式裡 import

    enemy = ENEMY.get(side or "")
    if enemy is None or front is None:
        return []
    if conquest.on(content, world):
        return [loc for loc in conquest.blocks(content)
                if conquest.line_of(world, content, loc) == front and conquest.is_home(world, content, enemy, loc)
                and conquest.sortie_foes(world, content, loc, side)]
    return [loc_id for loc_id, loc in content.locations.items()
            if rules.front_of(content, loc_id) == front
            and any(content.squads[sid].faction == enemy for sid in loc.enemies if sid in content.squads)]


def kind_spots(content: Content, world: WorldState | None, o: Order) -> list[str] | None:
    """第三批新令種記功的地點（卡、輿圖、「你這一步」、假人與記功同一個判斷）：探營是 {地點}、送信是 {終點}、追剿是 pursue_places。
    不是新令種回 None（照各自原本的寫法）。"""
    if o.template == "scout":
        return [o.location] if o.location else []
    if o.template == "courier":
        return [o.end] if o.end else []
    if o.template == "pursue":
        return pursue_places(content, world, o.faction, o.front)
    return None


def strike_target(state: GameState, content: Content, template: OrderTemplate) -> str | None:
    """打擊的 {人物}（濃縮版內容表 3.2）：官軍、黃巾挑敵方在交戰戰線（戰況在 front_min～front_max）上聲威最低的；
    豪強挑官軍或黃巾在亂局戰線上聲威最低的，沒有亂局戰線就在全部有戰線的人物裡挑。只算在場（active）、有戰線的人物；
    同聲威照人物表的順序。都沒有時是 None（這週不發打擊）。"""
    side, when = template.side, template.when
    picks: list[tuple[int, str, str]] = []
    for fid, figure in content.figures.items():
        fs = figures.state_of(state, content, fid)
        if fs.status != "active" or fs.front is None:
            continue
        if side in ENEMY:
            if figure.faction != ENEMY[side]:
                continue
            v = _value(state, content, fs.front)
            if (when.front_min is not None and v < when.front_min) or (when.front_max is not None and v > when.front_max):
                continue
        elif figure.faction not in ENEMY:
            continue
        picks.append((fs.prestige, fid, fs.front))
    if side not in ENEMY:
        picks = [p for p in picks if rules.in_chaos(state, content, p[2])] or picks
    return min(picks, key=lambda p: p[0])[1] if picks else None


def preferred_offense(week: int) -> str:
    """每週留給進攻的那一格偏好哪一種：奇數週攻城、偶數週打擊（FB-061）。"""
    return "siege" if week % 2 == 1 else "strike"


SUPPLY = ("intercept", "escort")  # 優先序相同的兩種補給軍令（截糧、護糧）


def preferred_supply(week: int) -> str:
    """截糧與護糧同優先序，平手時輪流排前面：奇數週截糧、偶數週護糧（FB-061 審查：不輪流的話，留一格給進攻之後
    守城之外只剩一格優先序 2，平手永遠是截糧贏，護糧一道都發不出）。"""
    return "intercept" if week % 2 == 1 else "escort"


def _picks(state: GameState, content: Content, faction: str, week: int) -> list[tuple[OrderTemplate, str | None, str | None]]:
    """這個陣營這週發哪幾道：照優先序（數字小的先），同一優先序裡先看輪到哪一種補給軍令（preferred_supply，只動截糧、護糧
    兩種），再看戰況越吃緊的戰線先，最後照模板在內容檔的順序。
    FB-061：優先序 1～2 的守城、截糧、護糧幾乎每週把三格佔滿，攻城、打擊輪不到，所以留一格給進攻的軍令（攻城、打擊）：
    偏好的那一種（preferred_offense）有對象就發它，沒有就改發另一種，兩種都沒有就照優先序給下一道；其餘兩格照舊。
    每週只有一格時沒有「其中一格」可留，照優先序。發出的次序仍照優先序（進攻的那一道排在它的優先序上）。"""
    found: list[tuple[tuple[int, int, int, int], OrderTemplate, str | None, str | None]] = []
    opening = calendar.point(state.world.time, content, state.world).week == 1 if daily(state, content) else week == OPENING_WEEK
    for rank, t in enumerate(content.orders.templates):
        if t.side != faction:
            continue
        if t.kind == "strike":
            fid = strike_target(state, content, t)
            if fid is not None:
                found.append(((t.priority, 0, 0, rank), t, None, fid))
            continue
        turn = 1 if t.kind in SUPPLY and t.kind != preferred_supply(week) else 0  # 這週不輪到的那一種補給排後面
        for front in rules.front_ids(content):
            if front in content.orders.slots and _issuable(state, content, t, front, week, opening):
                found.append(((t.priority, turn, -_pressure(faction, _value(state, content, front)), rank), t, front, None))
    found.sort(key=lambda item: item[0])
    if lively(state, content):
        chosen = _lively_choice(state, content, faction, found, week, content.config.season21_daily.orders_per_day)
        return [(t, front, fid) for _, t, front, fid in chosen]
    if daily(state, content):
        chosen = _daily_choice(found, week, content.config.season21_daily.orders_per_day)
        return [(t, front, fid) for _, t, front, fid in chosen]
    slots = content.config.orders_per_week
    reserved = None  # 留給進攻的那一道；沒有留（只有一格、或兩種進攻都沒有對象）就是 None
    if slots >= 2:
        first = preferred_offense(week)
        other = "strike" if first == "siege" else "siege"
        reserved = next((item for kind in (first, other) for item in found if item[1].kind == kind), None)
    rest = [item for item in found if item is not reserved]
    chosen = rest[:slots] if reserved is None else rest[: slots - 1] + [reserved]
    chosen.sort(key=lambda item: item[0])
    return [(t, front, fid) for _, t, front, fid in chosen]


DAILY_TURNS = ("defend", "offense", "supply")  # 21 天季一天一道時輪流的三組：守、進攻（攻城、打擊）、補給（截糧、護糧）
KIND_TURNS = ("defend", "offense", "supply", "errand")  # 第三批開著時多一組「差事」：探營、送信（追剿接在進攻那一組最後，多半由前一天攻城得手帶出來）


def _turn_kinds(group: str, day: int) -> tuple[str, ...]:
    """DAILY_TURNS（KIND_TURNS）的一組這一天先後認哪幾種軍令（進攻與補給照 preferred_offense／preferred_supply 偏好那一種排前面）。
    新令種在候選裡才有（kinds 關著時根本不發），所以多認幾種不影響關著的季。"""
    if group == "defend":
        return ("defend",)
    if group == "errand":  # 差事這一組大約四天輪到一次：照第幾輪換先後，探營、送信輪著來
        return ("scout", "courier") if (day // len(KIND_TURNS)) % 2 == 0 else ("courier", "scout")
    if group == "offense":
        return (preferred_offense(day), "strike" if preferred_offense(day) == "siege" else "siege", "pursue")
    return (preferred_supply(day), "escort" if preferred_supply(day) == "intercept" else "intercept")


def _daily_choice(found: list, day: int, slots: int, turns: tuple[str, ...] = DAILY_TURNS) -> list:
    """21 天季一天的軍令（正式季整合設計 7.1，五種照舊）：第一格照第幾天輪流挑守、進攻、補給（進攻與補給照 preferred_offense／
    preferred_supply 偏好那一種），那一組這一天沒有候選就照優先序；其餘的格照優先序。found 已照優先序排好。"""
    if slots <= 0 or not found:
        return []
    group = turns[(day - 1) % len(turns)]
    kinds = _turn_kinds(group, day)
    first = next((item for kind in kinds for item in found if item[1].kind == kind), None)
    if first is None:  # 那一組這一天沒有候選（例：沒得守，不發守城）：退到下一組，再沒有才照優先序（Joy 2026-11-11）
        start = turns.index(group)
        later = [_turn_kinds(turns[(start + i) % len(turns)], day) for i in range(1, len(turns))]
        first = next((item for ks in later for kind in ks for item in found if item[1].kind == kind), found[0])
    rest = [item for item in found if item is not first][: slots - 1]
    return sorted([first, *rest], key=lambda item: item[0])


# ── 每天的軍令活起來（Config.order_life；軍令改版第一批）──
# 對面昨天辦成了哪一種，今天先回應哪一種（同一條戰線）：被攻了守（守不了就攻回去）、糧被截了護糧、對面的糧送到了截糧
ANSWERS = {"siege": ("defend", "siege"), "intercept": ("escort",), "escort": ("intercept",)}
# 前情裡講昨天那一道是什麼事（{昨事}、{敵事}；待 joy 潤）
DEED_WORDS = {
    "siege": "攻打{戰線}", "defend": "守{戰線}", "intercept": "截{地點}的糧", "escort": "把糧送到{終點}", "strike": "挫{人物}的銳氣",
    "scout": "探{地點}的虛實", "courier": "把軍書送到{終點}", "pursue": "追剿{戰線}的殘兵",
}


def _key(kind: str, front: str | None, fid: str | None) -> tuple[str, str | None]:
    """認「同一道令」的鍵：打擊認人物，其餘認戰線（同 Order.id 的寫法）。"""
    return (kind, fid if kind == "strike" else front)


def _days(state: GameState, faction: str, first: int, last: int) -> list[Order]:
    return [o for o in state.world.orders if o.faction == faction and first <= o.week <= last]


def _lively_choice(state: GameState, content: Content, faction: str, found: list, day: int, slots: int) -> list:
    """活起來的季一天的軍令：①對面昨天辦成了什麼，先回應它（ANSWERS，同一條戰線，有候選才算）；②其餘照輪替（_daily_choice，
    起點照這一季的天機挪，每一季不再一模一樣），但近 recent_days 天發過的同一種同一個目標先不發，都發過了才照舊。"""
    if slots <= 0 or not found:
        return []
    recent = {_key(o.template, o.front, o.figure) for o in _days(state, faction, day - content.config.order_life.recent_days, day - 1)}
    first = None
    for o in _days(state, ENEMY.get(faction, ""), day - 1, day - 1):
        if not o.done:
            continue
        for kind in ANSWERS.get(o.template, ()):
            first = next((item for item in found if item[1].kind == kind and item[2] == o.front), None)
            if first is not None:
                break
        if first is not None:
            break
    if first is None:  # 第三批：自家昨天攻城得手，今天先追剿同一條戰線（_issuable 只在那時才放追剿進候選）
        first = next((item for item in found if item[1].kind == "pursue"), None)
    fresh = [item for item in found if _key(item[1].kind, item[2], item[3]) not in recent] or found
    turns = KIND_TURNS if kinds_on(state, content) else DAILY_TURNS
    turn = day + state.world.tianji % len(turns)
    rest = _daily_choice([item for item in fresh if item is not first], turn, slots - (first is not None), turns)
    return sorted(([first] if first is not None else []) + rest, key=lambda item: item[0])


def _pick_line(pool: list[str], used: list[str], seed: str) -> str:
    """從 pool 挑一句：照種子排一個起點，近幾天用過的（used 裡有它填好的字）跳過，全用過了就照起點那一句。"""
    if not pool:
        return ""
    start = int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8], 16) % len(pool)
    order = pool[start:] + pool[:start]
    return next((line for line in order if line not in used), order[0])


def _foreword(state: GameState, content: Content, order: Order) -> str:
    """{前情}：對面昨天在這條戰線辦成了什麼（answer），不然是自家昨天在這條戰線（打擊認人物）的那一道辦成了沒（won／lost）；
    沒有昨天就是空的。昨天那一道的插槽照它自己的填（{昨事}），{首功} 是它出力最多的名號。"""
    lines = content.orders.lines.get(order.faction)
    if lines is None:
        return ""
    day, seed = order.week, f"軍令前情|{state.world.tianji}|{order.week}|{order.faction}"
    for o in _days(state, ENEMY.get(order.faction, ""), day - 1, day - 1):
        if o.done and o.front == order.front and lines.answer.get(o.template):
            line = _pick_line(lines.answer[o.template], [], seed)
            return line.replace("{敵事}", fill(state, content, o, DEED_WORDS.get(o.template, "")))
    mine = [o for o in _days(state, order.faction, day - 1, day - 1)
            if (o.figure == order.figure if order.template == "strike" else o.front == order.front)]
    if not mine:
        return ""
    o = mine[0]
    deed = fill(state, content, o, DEED_WORDS.get(o.template, ""))
    if o.done and lines.won:
        top = max(o.progress.items(), key=lambda item: item[1])[0] if o.progress else ""
        line = _pick_line(lines.won if top else [x for x in lines.won if "{首功}" not in x] or lines.won, [], seed)
        return line.replace("{昨事}", deed).replace("{首功}", o.shown.get(top, top))
    if not o.done and lines.lost:
        return _pick_line(lines.lost, [], seed).replace("{昨事}", deed)
    return ""


def _lively_text(state: GameState, content: Content, t: OrderTemplate, order: Order) -> str:
    """活起來的季這一道的令文：模板那一句加內容檔 lines 的幾句輪著用（近 recent_days 天這個陣營發過的字跳過），{前情} 照昨天的事接。
    模板那一句沒有 {前情}，挑到它時前情不接（照舊那一句一字不改）。"""
    lines = content.orders.lines.get(t.side)
    pool = [t.text] + (list(lines.texts.get(t.kind, [])) if lines is not None else [])
    back = content.config.order_life.recent_days * (TEXT_SPAN if kinds_on(state, content) else 1)  # 第三批：字看得更久（一種令大約四天輪到一次）
    recent = _days(state, t.side, order.week - back, order.week - 1)
    def said(line: str, o: Order) -> bool:  # 這一句（前情前後兩截都在）是不是那一道用過的；插槽照今天的、照那一道的各填一次
        return any(all(fill(state, content, x, part) in o.text for part in line.split("{前情}") if part) for x in (order, o))

    seed = f"軍令|{state.world.tianji}|{order.week}|{t.side}|{t.kind}"
    own = _voice(state, content, t, order)  # 第三批：那條戰線的主將有自己的句子，先用他的（近幾天都用過了才回到一般的）
    fresh_own = [line for line in own if not any(said(line, o) for o in recent)]
    if fresh_own:
        line = _pick_line(fresh_own, [], seed)
    else:
        used = [line for line in pool if any(said(line, o) for o in recent)]
        line = _pick_line(pool, used, seed)
    return fill(state, content, order, line.replace("{前情}", _foreword(state, content, order)))


TEXT_SPAN = 3  # 第三批開著時令文避開近 recent_days × 3 天用過的字（主將自己的句子也是：一種令一位主將大約九天說一次自己的話）


def _voice(state: GameState, content: Content, t: OrderTemplate, order: Order) -> list[str]:
    """主將的口吻（軍令改版第三批，kinds 開著）：這一道 {主將} 是誰（那條戰線己方此刻的主將），他在 lines.<陣營>.voices 寫了這一種的句子就回那幾句。"""
    lines = content.orders.lines.get(t.side)
    if lines is None or not lines.voices or not kinds_on(state, content) or order.front is None:
        return []
    fid = figures.commander(state, content, order.front, t.side)
    return list(lines.voices.get(fid, {}).get(t.kind, [])) if fid is not None else []


def _caller(state: GameState, content: Content) -> str:
    """黃巾的號令：照順序第一個沒退場的人（張角→張寶→張梁）。"""
    for caller in content.orders.callers:
        if caller.figure is None or not figures.is_out(state, caller.figure):
            return caller.text
    return ""


def _commander(state: GameState, content: Content, order: Order) -> str:
    fid = figures.commander(state, content, order.front, order.faction) if order.front is not None else None
    return figure_name(content, fid) if fid is not None else content.orders.commander_fallback.get(order.faction, "")


def giver(state: GameState, content: Content, order: Order) -> str:
    """這一道令是誰下的（頭一回照做的賞那一句）：那條戰線己方此刻的主將，沒有就寫泛稱（同 {主將}）。"""
    return _commander(state, content, order)


# ── 領令挑做法（Config.order_life.ways；軍令改版第二批）──
# 相剋照決戰與軍議同一套（models.BEATS：固守剋強攻、強攻剋奇襲、奇襲剋固守）


def ways_on(state: GameState, content: Content) -> bool:
    """這一季領令時挑得了做法：軍令活起來開著、ways 也開著。"""
    return lively(state, content) and content.config.order_life.ways


def foe_way(state: GameState, content: Content, faction: str | None) -> str | None:
    """對面今天多半用哪一種打法：對面今天每一道令上挑了做法的人數加總，最多的那一種；平手或沒人挑是 None。"""
    counts = {m: 0 for m in MOVES}
    for o in current(state, content, ENEMY.get(faction or "")):
        for way in o.ways.values():
            if way in counts:
                counts[way] += 1
    best = max(counts.values())
    tops = [m for m in MOVES if counts[m] == best]
    return tops[0] if best > 0 and len(tops) == 1 else None


def way_weight(state: GameState, content: Content, o: Order, name: str) -> tuple[int, str]:
    """name 照自己挑的做法這一下記幾次功，與附在記功那一行後面的話（沒挑做法、關著：1 次、空字串）。
    強攻每次 way_assault；奇襲頭一次 way_ambush_first、之後 1；固守 1（頭一回的賞加倍，見 military 包 pay_amounts）。
    再照對面今天多半的打法：剋住多 way_beat、被剋少 way_beat，最少 1 次。"""
    way = o.ways.get(name) if ways_on(state, content) else None
    if way not in MOVES:
        return 1, ""
    cfg = content.config.order_life
    n = cfg.way_assault if way == "強攻" else cfg.way_ambush_first if way == "奇襲" and not o.progress.get(name) else 1
    foe = foe_way(state, content, o.faction)
    tail = ""
    if foe is not None and BEATS[way] == foe:
        n, tail = n + cfg.way_beat, f"，剋住了對面的{foe}"
    elif foe is not None and BEATS[foe] == way:
        n, tail = max(1, n - cfg.way_beat), f"，被對面的{foe}剋住"
    return n, f"・照{way}打，這一下記 {n} 次{tail}"  # 待 joy 潤


def main_way(o: Order) -> str | None:
    """這一道自家多半照哪一種打（達成時陣營軍情寫一句）：挑了做法的人數最多的那一種；平手、沒人挑是 None。"""
    counts = {m: sum(1 for w in o.ways.values() if w == m) for m in MOVES}
    best = max(counts.values())
    tops = [m for m in MOVES if counts[m] == best]
    return tops[0] if best > 0 and len(tops) == 1 else None


def fill(state: GameState, content: Content, order: Order, text: str) -> str:
    """填插槽：{戰線}{地點}{起點}{終點}{人物}；{主將} 是那條戰線己方當下的主將，沒有就寫泛稱（RF3）；{號令} 是黃巾發令的人；
    {本週}{這週} 照季寫（軍令每天一道的季〔21 天季、7 天濃縮季〕寫「今日」「今天」；其他季原本的字，calendar.week_word，
    FB-501、FB-502）。"""
    slots = {
        "{本週}": calendar.week_word("order_this", content, state.world),
        "{這週}": calendar.week_word("order_that", content, state.world),
        "{戰線}": rules.trend_name(content, order.front) if order.front else "",
        "{地點}": _loc_name(content, order.location),
        "{起點}": _loc_name(content, order.start),
        "{終點}": _loc_name(content, order.end),
        "{人物}": figure_name(content, order.figure),
        "{主將}": _commander(state, content, order),
        "{號令}": _caller(state, content),
    }
    for slot, value in slots.items():
        text = text.replace(slot, value)
    return text


def _build(
    state: GameState, content: Content, t: OrderTemplate, week: int, front: str | None, fid: str | None,
) -> Order:
    location = start = end = None
    if t.kind in ("intercept", "escort"):
        slot = content.orders.slots[front][t.side]
        if t.kind == "intercept":
            location = slot.intercept
        else:
            start, end = slot.escort
            location = start
    elif t.kind == "strike":
        fs = figures.state_of(state, content, fid)
        front, location = fs.front, fs.location
    elif t.kind == "scout":  # 探營：對面糧道經過的那一處（同截糧的 {地點}），去那裡探索一趟
        location = content.orders.slots[front][t.side].intercept
    elif t.kind == "courier":  # 送信：把軍書送到這條戰線自家的據點（同護糧的 {終點}）
        end = content.orders.slots[front][t.side].escort[1]
    key = fid if t.kind == "strike" else front
    order = Order(
        id=f"{week}:{t.side}:{t.kind}:{key}", template=t.kind, faction=t.side, week=week, front=front,
        location=location, start=start, end=end, figure=fid, quota=quota_now(state, content, t), text="",
    )
    order.text = _lively_text(state, content, t, order) if lively(state, content) else fill(state, content, order, t.text)
    return order


def _faction_news(state: GameState, faction: str, text: str) -> None:
    rules.add_rumor(state, text, layer="faction", faction=faction)


def issue_day(state: GameState, content: Content, day: int, rng: random.Random, *, redraw: bool = False) -> list[str]:
    """21 天季每天 00:00 發令（world.DAY_HOOKS；正式季整合設計 7.1）：同 issue，期是季曆第幾天、一個陣營 orders_per_day 道（輪流挑，
    _daily_choice）、陣營軍情寫「今日軍令：」。其他季什麼都不做（照週一那一串）。"""
    if not active(state, content) or not daily(state, content):
        return []
    return _issue(state, content, day, ISSUED_DAY, redraw)


def issue(state: GameState, content: Content, week: int, rng: random.Random, *, redraw: bool = False) -> list[str]:
    """週初發令（world.WEEK_HOOKS 每週一 00:00 跑一次，week 是剛跨進的那一週）。先清掉上週沒達成的（達成的留著）；
    只發「現在這一週」：追趕時一次跨過好幾週，跨過的週不補發（RF1）。每道寫一則陣營軍情「本週軍令：…」。
    一律回空串列（見檔頭：回傳的訊息會進觸發同步那個人的江湖紀錄）。rng 沒用到：挑法是決定性的。
    redraw：管理者的「立刻發本週軍令」（管理者觸發鈕，審查 I-1）——這一週還沒達成的拿掉、照同樣的挑法重挑；已經達成的原封不動
    （進度、套過的效果、給 _enemy_order 與下週 or_enemy_siege 讀的紀錄都留著），重挑出來跟它同一個 id 的那一道跳過、不發軍情，
    所以同一道不會達成兩次。週一的掛鉤不帶它，照舊。"""
    if not active(state, content) or daily(state, content):  # 21 天季改走每天那一串（issue_day）
        return []
    return _issue(state, content, week, ISSUED, redraw)


def _issue(state: GameState, content: Content, week: int, prefix: str, redraw: bool) -> list[str]:
    """發一期軍令（issue、issue_day 共用；week 是這一期的號碼，21 天季是季曆第幾天）。"""
    w = state.world
    keep = content.config.order_life.recent_days if lively(state, content) else 0  # 活起來的季：近幾天沒達成的也留著（不重發、接前情）
    if kinds_on(state, content):  # 第三批：令文避開更久（TEXT_SPAN），沒達成的也留那麼久
        keep *= TEXT_SPAN
    w.orders = [o for o in w.orders if o.done or o.week >= week - keep]
    if week != period_of(state, content):
        return []
    done = {o.id for o in w.orders if o.week == week and o.done}
    if redraw:
        w.orders = [o for o in w.orders if o.week != week or o.done]
    elif any(o.week == week for o in w.orders):
        return []
    for faction in content.scenario.factions:
        if faction.allies:  # 豪強分屬兩軍：豪強接依附那一軍的軍令，自己沒有軍令（豪強第三方的打擊 2026-10-31 拿掉）
            continue
        for t, front, fid in _picks(state, content, faction.id, week):
            order = _build(state, content, t, week, front, fid)
            if order.id in done:
                continue
            w.orders.append(order)
            _faction_news(state, faction.id, f"{prefix}{order.text}")
    return []


# ── 記功與達成 ────────────────────────────────────────────
ONCE_EACH = ("scout", "courier")  # 一人只記一次的令種（第三批）

PERSONAL = {
    "siege": "win", "defend": "duty", "intercept": "win", "escort": "convoy", "strike": "challenge",
    "scout": "scout", "courier": "arrive", "pursue": "win",
}
# 領地爭奪：自家被戰書凍結的那一塊，攻城戰站守方、守住了（Game._settle_siege 替每一個守方的人記一次；FB-605）。那一塊守不動進度，
# 在那裡出陣守、按守勢行動（duty）不算；別的守城地方反過來只認 duty
SIEGE_GUARD = "siege_guard"
# 領地爭奪：守城發了、此刻又沒得守（defend_places 空）時，在那條戰線自家的地方按守勢行動記一次（一人一天一次，跟約戰季的守勢貢獻同一個
# 每日次數；Joy 2026-11-11 決定卡「兩個都做」）。有得守時不認它（照舊只認應戰守住）
DUTY_IDLE = "duty_idle"


def _today(content: Content, world: WorldState | None, side: str | None, how: str) -> list[str]:
    """領地爭奪：這一邊此刻進度最高、推得動的那一塊（attack），或自家被推得最高、守得動的那一塊（defend）（conquest_day.today；
    翻地與爭搶 PM 2026-10-20 第 1 條；第二批是每天公告的目標，投票與公告拿掉了）。"""
    from . import conquest  # noqa: PLC0415  conquest → territory → rules：在函式裡 import

    return conquest.today(world, content, side, how) if world is not None and side is not None else []


def defend_places(content: Content, world: WorldState | None, o: Order) -> list[str]:
    """領地爭奪在這一季生效時，這道守城軍令記得了次數的地點（裁決 11、24；FB-565）：這條戰線上自家佔著、被推得最高、守得動的區塊
    （conquest_day.today 的 defend，翻地與爭搶 PM 2026-10-20 第 1 條；沒人在推就沒有），加上自家被戰書凍結的那幾塊（FB-605：那裡記的是攻城戰守住，
    _counts 的 SIEGE_GUARD）。記功（_counts）、假人往哪走（targets）、守城軍令卡的做法
    （軍情包 order_cards.order_how）、輿圖的守城標記（mapdata._order_marks）、duty_counts 都問它，列的與記的不會對不上。
    關著的季是空的（舊規則整條戰線都記，各處照舊）。"""
    from . import conquest  # noqa: PLC0415  conquest → territory → rules：在函式裡 import

    if o.front is None or not conquest.on(content, world):
        return []
    return [loc for loc in _today(content, world, o.faction, "defend") if conquest.line_of(world, content, loc) == o.front]


def _defendable(content: Content, world: WorldState | None, side: str | None, front: str) -> bool:
    """發守城之前問：領地爭奪在這一季生效時，side 在這條戰線此刻有沒有守得了的地方（同 defend_places）。關著的季一律算有（舊規則整條戰線都記）。"""
    from . import conquest  # noqa: PLC0415

    if not conquest.on(content, world):
        return True
    return any(conquest.line_of(world, content, loc) == front for loc in _today(content, world, side, "defend"))


def idle_defend_places(content: Content, world: WorldState | None, o: Order) -> list[str]:
    """守城發了、此刻沒得守（約戰的領地爭奪季、defend_places 空）時，那條戰線上自家佔著的區塊（conquest.is_home：剛易手冷卻中的不算）：
    在這裡按守勢行動記一次（DUTY_IDLE）。有得守、或不是領地爭奪的季是空的。記功、卡、輿圖、假人、duty_counts 都問它。"""
    from . import conquest  # noqa: PLC0415

    if o.template != "defend" or o.front is None or world is None or not conquest.duel_on(content, world) \
            or defend_places(content, world, o):
        return []
    return [loc for loc in conquest.blocks(content)
            if conquest.line_of(world, content, loc) == o.front and conquest.is_home(world, content, o.faction, loc)]


def _counts(
    content: Content, o: Order, kind: str, location: str | None, front: str | None, squad: str | None,
    squad_faction: str | None, figure: str | None, order: str | None, world: WorldState | None = None,
) -> bool:
    """這一次個人行動算不算這道軍令的一次（軍令文件 3.1～3.4、4.5）。world 給了而且領地爭奪在這一季生效時，攻城與守城照今天的時程表
    （裁決 11；翻地與爭搶 PM 2026-10-20 第 1 條：攻城＝這一邊此刻進度最高的那一塊打贏那裡的守軍〔siege_win(garrison=True)：敵方陣營的兵，
    中立駐軍、流寇也算，裁決 20；同 siege_places，FB-531〕；守城＝自家被推得最高的那一塊，被戰書凍結的那一塊認攻城戰守住〔SIEGE_GUARD，FB-605〕）。"""
    from . import conquest  # noqa: PLC0415

    guarding = kind == SIEGE_GUARD and o.template == "defend"
    if kind == DUTY_IDLE:  # 沒得守時的守勢行動（Joy 2026-11-11）
        return o.template == "defend" and location in idle_defend_places(content, world, o)
    if PERSONAL.get(o.template) != kind and not guarding:
        return False
    on = conquest.on(content, world)
    if o.template == "defend" and on:
        if location not in defend_places(content, world, o):  # 守城認自家被推得最高的那一塊（裁決 24；FB-565 卡與輿圖也讀它）
            return False
        return guarding == (conquest.frozen(world, location) is not None)  # 凍結的那一塊只認攻城戰守住，別處只認出陣守、守勢行動
    if guarding:  # 攻城戰只在領地爭奪的季
        return False
    if o.template == "siege" and on:
        spots = _today(content, world, o.faction, "attack")
        if location not in spots or conquest.line_of(world, content, location) != o.front:
            return False
        return siege_win(o.faction, squad_faction, garrison=True)
    if o.template == "siege":  # 在那條戰線遊歷打贏一場敵方陣營的隊伍（操練、流寇不算）
        return front == o.front and siege_win(o.faction, squad_faction)
    if o.template == "intercept":  # 在運糧隊在的那幾站（intercept_spots）打贏敵方的運糧隊
        enemy = content.orders.convoy_squads.get(ENEMY.get(o.faction, ""))
        return squad is not None and squad == enemy and location is not None and o.location is not None \
            and location in intercept_spots(content, o.location)
    if o.template == "defend":  # 在那條戰線做守勢行動
        return front == o.front
    if o.template == "escort":  # 這一道的糧車送到（糧車記著自己是哪一道，見 Convoy.order）
        return order == o.id
    if o.template == "strike":  # 挑戰那位人物本人打贏
        return figure is not None and figure == o.figure
    if o.template in ("scout", "courier"):  # 第三批：在 {地點} 探索一趟、走到 {終點}（一人一次，見 credit）
        return location is not None and location in (kind_spots(content, world, o) or [])
    if o.template == "pursue":  # 第三批：在這條戰線對面佔著的地方打贏守軍（領地爭奪的季同攻城；其他季只算對面陣營的兵）
        from . import conquest  # noqa: PLC0415

        garrison = conquest.on(content, world)
        return location in pursue_places(content, world, o.faction, o.front) and siege_win(o.faction, squad_faction, garrison=garrison)
    return False


def _enemy_order(state: GameState, o: Order, template: str) -> Order | None:
    """同一週、同一條戰線，敵方已經達成的那一種軍令。"""
    enemy = ENEMY.get(o.faction)
    return next(
        (x for x in state.world.orders
         if x.faction == enemy and x.week == o.week and x.front == o.front and x.template == template and x.done),
        None,
    )


def _leak(state: GameState, content: Content, o: Order, text: str) -> None:
    """達成時在那一帶外洩一則不寫名字的地方傳聞（傳聞分層 3.3）：有地點就照地點的大區，沒有（攻城、守城）就照戰線的大區
    （戰線 id 跟它主要的大區同名）。"""
    rules.add_rumor(state, text, o.location, content=content, layer="local", named=False)
    rumor = state.world.rumors[-1]
    if rumor.region is None:
        rumor.region = o.front


def front_push(state: GameState, content: Content, front: str, amount: int) -> tuple[int, list[str]]:
    """軍令達成推戰線 amount 點（帶正負號）：盡頭阻力開著時照推之前的戰線打折（push.resistance，出陣探索與地盤設計 5.1），
    四捨五入成整點（push.round_half_away）。回傳（真的推的整點, change_trend 的訊息）。時刻表、決戰、管理者不走這裡。"""
    tuning = push.tuning_for(state.world, content)  # 21 天季照自己那一組（7.4）
    moved = push.round_half_away(amount)
    if tuning.enabled and amount:
        moved = push.round_half_away(push.resistance(rules.trend_value(state, content, front), amount, tuning))
    return moved, rules.change_trend(state, content, front, moved)


def _complete(state: GameState, content: Content, o: Order) -> list[str]:
    """湊滿額度：效果只套一次（濃縮版內容表 3.1），發陣營軍情（列前三名）與地方外洩。
    推戰線走 front_push（盡頭阻力）；o.applied 記真的推了幾點（阻力關著、或沒有方向〔SIGN 沒有這個陣營〕時照寫好的量記，同以前）。"""
    o.done, o.done_time = True, state.world.time
    t = template_of(content, o)
    effect, sign = t.effect, SIGN.get(o.faction, 0)
    share = content.config.season21_daily.order_effect_share if daily(state, content) else 1.0  # 21 天季一天一道：效果量打折（7.1）
    msgs: list[str] = []

    def apply(nominal: int) -> int:
        moved, lines = front_push(state, content, o.front, sign * nominal * share)
        msgs.extend(lines)
        return abs(moved) if sign else nominal

    if o.template == "siege":
        defend = _enemy_order(state, o, "defend")
        halved = defend is not None and template_of(content, defend).effect.halve_enemy_siege
        o.applied = apply(effect.trend // 2 if halved else effect.trend)
    elif o.template == "defend":
        siege = _enemy_order(state, o, "siege") if effect.halve_enemy_siege else None
        # 敵方已經攻下：收回一半；敵方這週還沒攻下：往己方 3（之後敵方才攻下，只得一半，見上面）
        o.applied = apply(siege.applied - siege.applied // 2 if siege is not None else effect.trend)
        if siege is not None:  # 真的收回多少，就從對方那一筆扣多少
            siege.applied -= o.applied
    elif o.template in ("intercept", "escort", "scout", "courier"):  # 探營、送信同補給：推一點，那條戰線下一件大事己方加一點
        o.applied = apply(effect.trend)
        event = timetable.next_event_on(state, content, o.front)
        if event is not None and o.faction in SIGN:
            timetable.add_mod(state, content, event.id, o.faction, effect.event_mod)  # 沒有 roll_side 的大事 add_mod 自己略過
    elif o.template == "pursue":
        o.applied = apply(effect.trend)
    elif o.template == "strike" and o.figure is not None:
        if figures.state_of(state, content, o.figure).status == "active":  # 已經退場、下獄的不再扣（RF3）
            msgs += figures.defeat(state, content, o.figure, -effect.figure_prestige * share)
    top = sorted(o.progress.items(), key=lambda item: -item[1])[:TOP]  # 同次數照先出力的順序（sorted 是穩定的）
    names = "、".join(o.shown.get(name, name) for name, _ in top)
    way = main_way(o)  # 挑了做法的季：寫一句這一道多半照哪一種打（沒人挑一個字都不多）
    how = f"此番多半照{way}打。" if way is not None else ""  # 待 joy 潤
    news = f"{DONE}{fill(state, content, o, t.faction_rumor)}{how}出力最多：{names}。"
    _faction_news(state, o.faction, news)
    _leak(state, content, o, fill(state, content, o, t.leak_rumor))
    return [news] + msgs


def credit(
    state: GameState, content: Content, faction: str | None, name: str, *, kind: str, location: str | None = None,
    front: str | None = None, squad: str | None = None, squad_faction: str | None = None, figure: str | None = None,
    order: str | None = None, weight: int = 1, shown: str | None = None,
) -> list[str]:
    """一次個人行動替這週的軍令記功（軍令文件第二節）：每道符合、還沒達成的加 weight 次（這一版只有第 1 階的行動，都是 1）。
    貢獻不在這裡記——那次行動本身的推動已經經過 Game.push_trend 記過；護糧沒有推動，由引擎另記。
    shown 是軍情列名用的名字，不給就用名號——引擎一律不給（陣營軍情一律具名，傳聞分層第七節）；這一版之前記下的
    「某位少俠」照舊。散人、開關關著回空。"""
    msgs: list[str] = []
    for o in current(state, content, faction):
        if o.done or not _counts(content, o, kind, location, front, squad, squad_faction, figure, order, state.world):
            continue
        if o.template in ONCE_EACH and o.progress.get(name):  # 探營、送信一人記一次（不然站在那裡一直按就湊滿了）
            continue
        n, tail = way_weight(state, content, o, name)  # 挑了做法的照做法記（第二批）；沒挑、關著是 1 次
        o.progress[name] = o.progress.get(name, 0) + weight * n
        o.shown[name] = shown or name
        total = sum(o.progress.values())
        msgs.append(f"（軍令「{title(content, o)}」：你 {o.progress[name]} 次，陣營 {min(total, o.quota)}／{o.quota}{tail}）")
        if total >= o.quota:
            msgs += _complete(state, content, o)
    return msgs


def extra_enemies(state: GameState, content: Content, loc_id: str, faction: str | None) -> list[str]:
    """出陣（關著時遊歷）多出來的對手：這週有截糧軍令、人在運糧隊在的那幾站（intercept_spots：出陣開著時只有 {地點}，關著時
    {地點} 或相鄰的站），就可能遇上敵方的運糧隊（達成之後這週也照樣遇得到）。"""
    enemy = content.orders.convoy_squads.get(ENEMY.get(faction or "", ""))
    if enemy is None:
        return []
    for o in current(state, content, faction):
        if o.template == "intercept" and o.location is not None and loc_id in intercept_spots(content, o.location):
            return [enemy]
    return []


def escort_at(state: GameState, content: Content, faction: str | None, loc_id: str) -> Order | None:
    """這週在這裡可以接的糧車：還沒達成、起點是這裡的護糧軍令。"""
    return next(
        (o for o in current(state, content, faction) if o.template == "escort" and not o.done and o.start == loc_id), None,
    )


def ambusher(content: Content, faction: str | None) -> str | None:
    """護糧路上撞上的敵方截糧隊：對方的運糧隊。沒有對手陣營（豪強、散人）是 None。"""
    return content.orders.convoy_squads.get(ENEMY.get(faction or "", ""))


# ── 給假人的查詢（計畫 T6「假人」）──────────────────────────────


def win_counts(state: GameState, content: Content, faction: str | None, loc_id: str) -> bool:
    """在這裡遊歷打贏，可能替這週還沒達成的攻城或截糧記一次。"""
    front = rules.front_of(content, loc_id)
    for o in current(state, content, faction):
        if o.done:
            continue
        if o.template == "siege" and o.front == front and loc_id in siege_places(content, o.faction, o.front, state.world):
            return True
        if o.template == "intercept" and o.location is not None and loc_id in intercept_spots(content, o.location):
            return True
    return False


def duty_counts(state: GameState, content: Content, faction: str | None, loc_id: str) -> bool:
    """在這裡做守勢行動，會替這週還沒達成的守城記一次（領地爭奪：自家被推得最高的那一塊，裁決 11、翻地與爭搶）。"""
    from . import conquest  # noqa: PLC0415

    if conquest.on(content, state.world):
        return any(o.template == "defend" and not o.done and _counts(content, o, "duty", loc_id, None, None, None, None, None, state.world)
                   for o in current(state, content, faction))
    front = rules.front_of(content, loc_id)
    return any(o.template == "defend" and not o.done and o.front == front for o in current(state, content, faction))


def idle_duty_counts(state: GameState, content: Content, faction: str | None, loc_id: str) -> bool:
    """在這裡按守勢行動，會替這週還沒達成、此刻沒得守的守城記一次（DUTY_IDLE；一天一次的次數由守勢行動那一邊數）。"""
    return any(not o.done and _counts(content, o, DUTY_IDLE, loc_id, None, None, None, None, None, state.world)
               for o in current(state, content, faction))


def strike_on(state: GameState, content: Content, faction: str | None, fid: str) -> bool:
    """這週有還沒達成、打這位人物的打擊軍令。"""
    return any(o.template == "strike" and not o.done and o.figure == fid for o in current(state, content, faction))


def targets(state: GameState, content: Content, faction: str | None, skip: frozenset[str] = frozenset()) -> list[str]:
    """假人往哪裡走：這週還沒達成的軍令要去的地點（攻城、守城：那條戰線的地點；截糧：運糧隊在的那幾站〔intercept_spots〕；護糧：身上有
    這一道的糧車就是終點，沒有而且糧草夠就是起點；打擊：人物當下的所在），照內容檔的地點順序。skip 裡的那幾種軍令不算（假人分辨「只為了截糧才去」，
    bot_policy._order_hop）。"""
    from . import conquest  # noqa: PLC0415  conquest → territory → rules：在函式裡 import
    from .materials import grain_of  # noqa: PLC0415  只有這裡用得到

    p = state.player
    wanted: set[str] = {p.convoy.to_loc} if p.convoy is not None else set()  # 押著的車一定送到（那一道沒了也照送，T6 審查 I3）
    for o in current(state, content, faction):
        if o.done or o.template in skip:
            continue
        if o.template == "siege":
            wanted |= set(siege_places(content, o.faction, o.front, state.world))
        elif o.template == "defend":
            if conquest.on(content, state.world):  # 領地爭奪：自家被推得最高的那一塊（裁決 11、翻地與爭搶；同記功，FB-565）
                wanted |= set(defend_places(content, state.world, o) or idle_defend_places(content, state.world, o))
            else:
                wanted |= {loc for loc in content.locations if rules.front_of(content, loc) == o.front}
        elif o.template == "intercept" and o.location is not None:
            wanted |= intercept_spots(content, o.location)
        elif o.template == "escort":
            if p.convoy is None and o.start is not None and grain_of(state, content) >= content.config.convoy_grain:
                wanted.add(o.start)
        elif o.template == "strike" and o.figure is not None:
            fs = figures.state_of(state, content, o.figure)
            if fs.status == "active" and fs.location:
                wanted.add(fs.location)
        elif o.template in NEW_KINDS and not (o.template in ONCE_EACH and o.progress.get(p.name)):
            wanted |= set(kind_spots(content, state.world, o) or [])
    return [loc for loc in content.locations if loc in wanted]


# ── 內容驗證（第二輪第 96 批）──
ORDER_SLOTS = ("{戰線}", "{地點}", "{起點}", "{終點}", "{主將}", "{人物}", "{號令}", "{本週}", "{這週}")  # 後兩個照季換字（FB-501）
ORDER_PERSONAL = PERSONAL


def check_orders(c: Content, need, known, front_ids: list[str]) -> None:
    """軍令（content/orders.json，計畫 T6）：模板的陣營在劇本裡、同一個陣營每種一筆、個人部分照種類；文字只用認得的插槽；
    插槽的戰線與陣營存在，截糧的地點在那條戰線上、護糧的終點是那個陣營的投靠點；守勢行動的陣營存在；
    運糧隊存在、屬於那個陣營；號令的人物在人物表裡。"""
    from .atlas import region_of  # noqa: PLC0415  同 validate：atlas → world → rules，延後載入

    o = c.orders
    factions = {f.id: f for f in c.scenario.factions}
    seen: set[tuple[str, str]] = set()
    for t in o.templates:
        where = f"orders.json 的 {t.kind}／{t.side}"
        need(t.side in factions, f"{where}：陣營 {t.side} 不在劇本裡")
        need((t.kind, t.side) not in seen, f"{where}：同一個陣營的同一種軍令寫了兩筆")
        seen.add((t.kind, t.side))
        need(t.personal == ORDER_PERSONAL[t.kind], f"{where}：個人部分應該是 {ORDER_PERSONAL[t.kind]}，寫的是 {t.personal}")
        for text in (t.text, t.faction_rumor, t.leak_rumor):
            for slot in re.findall(r"\{[^{}]*\}", text):
                need(slot in ORDER_SLOTS, f"{where}：不認得的插槽 {slot}")
        for front in t.when.opening_fronts:
            need(front in front_ids and front in o.slots, f"{where}：開局週的戰線 {front} 不是有插槽的戰線")
    for front, by_side in o.slots.items():
        need(front in front_ids, f"orders.json 的 slots：{front} 不是戰線")
        for side, slot in by_side.items():
            where = f"orders.json 的 slots.{front}.{side}"
            need(side in factions, f"{where}：陣營 {side} 不在劇本裡")
            known(where, [slot.intercept, *slot.escort], c.locations, "地點")
            if slot.intercept in c.locations:
                region = region_of(c, slot.intercept)
                need(region is not None and region.front == front, f"{where}：截糧的地點 {slot.intercept} 不在這條戰線上")
                from . import territory  # noqa: PLC0415  延後 import（同 check_territory）

                # FB-248：出陣開著時糧隊只在這一處，要是出得了陣的戰線地點。出陣的開關就是地盤的（sortie.on＝territory.on）：
                # 讀 territory，核心的 content.py 不 import 出陣包（開發規範手冊 3.4；主動搬六包第 1 批）
                if territory.on(c):
                    need(territory.line_of(c, slot.intercept) == front,
                         f"{where}：截糧的地點 {slot.intercept} 不是這條戰線的戰線地點（出陣開著時那裡沒有出陣）")
            if side in factions:
                need(slot.escort[1] in factions[side].join_at, f"{where}：護糧的終點 {slot.escort[1]} 不是這個陣營的據點")
    known("orders.json 的 duties", o.duties, factions, "陣營")
    for side, squad_id in o.convoy_squads.items():
        squad = c.squads.get(squad_id)
        need(squad is not None and squad.faction == side, f"orders.json 的 convoy_squads：{side} 的糧隊 {squad_id} 不存在或不屬於這個陣營")
    known("orders.json 的 callers", [x.figure for x in o.callers if x.figure is not None], c.figures, "人物")
    for side, lines in o.lines.items():  # 每天的軍令活起來（Config.order_life；軍令改版第一批）
        where = f"orders.json 的 lines.{side}"
        need(side in factions, f"{where}：陣營 {side} 不在劇本裡")
        for kind, texts in lines.texts.items():
            need(kind in KIND_NAMES, f"{where}.texts：不認得的種類 {kind}")
            for text in texts:
                need(text.count("{前情}") == 1, f"{where}.texts.{kind}：每一句要剛好一個 {{前情}}：{text}")
                for slot in re.findall(r"\{[^{}]*\}", text):
                    need(slot in ORDER_SLOTS or slot == "{前情}", f"{where}.texts.{kind}：不認得的插槽 {slot}")
        for fid, by_kind in lines.voices.items():  # 主將的口吻（第三批）：人物在人物表、是這一陣營的；句子同 texts，而且開頭是 {主將}
            fig = c.figures.get(fid)
            need(fig is not None and fig.faction == side, f"{where}.voices：{fid} 不是這一陣營的人物")
            for kind, texts in by_kind.items():
                need(kind in KIND_NAMES, f"{where}.voices.{fid}：不認得的種類 {kind}")
                for text in texts:
                    need(text.startswith("{主將}") and text.count("{前情}") == 1,
                         f"{where}.voices.{fid}.{kind}：要以 {{主將}} 開頭、剛好一個 {{前情}}：{text}")
                    for slot in re.findall(r"\{[^{}]*\}", text):
                        need(slot in ORDER_SLOTS or slot == "{前情}", f"{where}.voices.{fid}.{kind}：不認得的插槽 {slot}")
        fore = [("won", x, ("{昨事}", "{首功}")) for x in lines.won] + [("lost", x, ("{昨事}",)) for x in lines.lost]
        for kind, texts in lines.answer.items():
            need(kind in ANSWERS, f"{where}.answer：{kind} 不是要回應的種類（{'、'.join(ANSWERS)}）")
            fore += [(f"answer.{kind}", x, ("{敵事}",)) for x in texts]
        for part, text, own in fore:
            for slot in re.findall(r"\{[^{}]*\}", text):
                need(slot in ORDER_SLOTS or slot in own, f"{where}.{part}：不認得的插槽 {slot}")
