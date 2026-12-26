"""門派四門獨門玩法「別人讀」的那一半（照 jieyi_base、bounty_base）：設計稿 https://claude.ai/artifact/C58E2PRC7yeMJn68uAE53d
（Joy 2026-11-30「四個都做！」；門規「做了會受處罰 不是不能做」）。門派包 features/zongmen 做玩法本身；別包要問的幾件事寫在這裡：
- 門規：截殺（白馬寺取物＝破戒、書院截殺＝有辱斯文）、揭官府那一邊的懸賞（青旗寨＝通官）、婉拒切磋（劍廬＝怯戰）——按下去之前那一句提醒
  （vow_warning）、按了當場罰（breach）。罰的是資格或一筆銀兩，罰完就沒事，不記帳、不累積。
- 截殺按的是「點化」（白馬寺）：mark_spare 記在動手的人身上，事件 raid_win 的 zongmen 格讀。
- 青旗寨的旗：哨卡（設伏省體力，ambush_cut）、暗樁（被截殺少丟，loss_share）。
- 叛門與清理門戶：原門派的人截殺叛徒不受冷卻（purge）。
- 名帖、玩家卡、狀態列名號後面那一行的小字（sect_suffix、marks）。
只靠核心跑得起來，不 import 包。全服的帳在 SharedWorldState.sect_life（讀一律經 life(world)，改一律經 world.mutate），身上的在 PlayerState.zongmen。
開關 Config.zongmen.enabled 加每一門的小開關（baima_on、lulin_on、songyang_on、academy_on、traitor_on）關著時每一個函式都當沒有這回事。"""
from __future__ import annotations

from typing import Any

from .. import rules as game_rules
from ..characters import name_key
from ..models import Content
from ..state import GameState, PlayerState, ZongmenBag
from ..world_state import SectLife, season_length_days

BAIMA, LULIN, SONGYANG, ACADEMY = "baima", "lulin", "songyang", "yingchuan_academy"
SWITCH_OF = {BAIMA: "baima_on", LULIN: "lulin_on", SONGYANG: "songyang_on", ACADEMY: "academy_on"}

# 門規：做了什麼 → 哪一門、罰名、罰幾天（21 天季的天數，tuning 的欄位名）、提醒的話。待 joy 潤
VOWS: dict[str, tuple[str, str, str, str]] = {
    "raid": (BAIMA, "破戒", "breach_days",
             "寺裡的門規是不取物。這樣截殺打贏了拿他的東西算破戒：這一場不記度化值，之後一天打倒誰都不記，也分不到度化的賞。"),
    "raid_academy": (ACADEMY, "有辱斯文", "academy_days",
                     "書院的門規是不動手搶人。截殺一次就是有辱斯文：一陣子不能發議、附議，名帖上也會掛著。"),
    "official": (LULIN, "通官", "official_days",
                 "寨裡的門規是不通官府。揭了這一張，賞銀的一半當場進公庫，幾天之內寨裡三面旗的好處都沒有你的份。"),
    "decline": (SONGYANG, "怯戰", "coward_days",
                "劍廬的門規是不避戰。婉拒切磋算怯戰：名帖上掛「怯戰」一天，這一天進不了劍塚。"),
}
VOW_TITLE = "門規"  # 江湖紀錄那一則的標題
VOW_DONE = "犯了門規：{vow}，{until}之前{what}。"  # 待 joy 潤
VOW_WHAT = {
    "破戒": "打倒誰都不記度化值，也分不到度化的賞",
    "有辱斯文": "不能發議、附議",
    "通官": "寨裡三面旗的好處沒有你的份",
    "怯戰": "進不了劍塚",
}
OFFICIAL_PAID = "賞銀的一半 {silver} 兩當場送進了公庫。"  # 待 joy 潤
SPARE_LABEL = "點化"  # 白馬寺：卡上截殺旁邊那一顆
SPARE_CONFIRM = "攔下{name}點化他？打贏了不拿他的東西，只在他心裡種下鐘聲；輸了一樣要丟銀兩、掉氣血。"  # 待 joy 潤
TRAITOR = "叛徒"  # 名帖、玩家卡上的小印
ORDAINED = "受戒"
VERDICT_MARK = "清議「{word}」"  # 書院清議上榜那一句印在名號那一行（第二批）；待 joy 潤


def cfg(content: Content):
    return content.config.zongmen


def on(content: Content, switch: str) -> bool:
    """門派開著，而且這一個小開關開著（baima_on、lulin_on、songyang_on、academy_on、traitor_on）。"""
    t = content.config.zongmen
    return bool(t.enabled and getattr(t, switch, False))


def sect_on(content: Content, sect_id: str) -> bool:
    switch = SWITCH_OF.get(sect_id)
    return switch is not None and on(content, switch) and content.sect_open(sect_id)


def days(content: Content, world, n: float) -> float:
    """n 天（21 天季的天數）有幾個世界秒；7 天的季照 short_share 縮（設計稿「3 天（7 天的季是 1 天）」）。"""
    share = 1.0 if season_length_days(world, content) >= 14 else float(cfg(content).short_share)
    return n * share * game_rules.day_seconds(content, world)


def bag(p: PlayerState) -> ZongmenBag:
    if p.zongmen is None:
        p.zongmen = ZongmenBag()
    return p.zongmen


def vowed(state: GameState, content: Content, vow: str) -> bool:
    b = state.player.zongmen
    return b is not None and b.vows.get(vow, 0.0) > state.world.time


def _vow_of(state: GameState, content: Content, act: str) -> tuple[str, str, str, str] | None:
    row = VOWS.get(act)
    if row is None:
        return None
    sect = row[0]
    if state.player.sect != sect or not sect_on(content, sect):
        return None
    return row


def vow_warning(state: GameState, content: Content, act: str) -> str:
    """按下去之前要加在確認句後面的那一句（這樣做犯了門規、會怎麼罰）；不犯門規是空字串。
    截殺（act="raid"）書院的人照「raid_academy」那一條。"""
    if act == "raid" and state.player.sect == ACADEMY:
        act = "raid_academy"
    row = _vow_of(state, content, act)
    return row[3] if row is not None else ""


def breach(game: Any, act: str, silver: int = 0) -> list[str]:
    """犯了門規，當場罰（截殺打完、揭了懸賞、按了婉拒那一下由別包叫）：身上記罰到幾時；通官另外把 silver（那一張賞銀）的一半
    從身上送進公庫（身上不夠就送有的）。回寫給本人看的那幾句；不犯門規是 []。"""
    s, c = game.state, game.content
    if act == "raid" and s.player.sect == ACADEMY:
        act = "raid_academy"
    row = _vow_of(s, c, act)
    if row is None:
        return []
    _, vow, field, _ = row
    until = s.world.time + days(c, s.world, float(getattr(cfg(c), field, 1.0)))
    b = bag(s.player)
    b.vows[vow] = max(b.vows.get(vow, 0.0), until)
    out = [VOW_DONE.format(vow=vow, until=game.stamp(until), what=VOW_WHAT[vow])]
    if vow == "通官" and silver > 0:
        pay = min(int(s.player.stats.get("silver", 0)), silver // 2)
        if pay > 0:
            s.player.stats["silver"] = s.player.stats.get("silver", 0) - pay
            season = game.world.get_season_number()

            def _give(shared) -> None:
                life_of(shared, season).hall.silver += pay

            game.world.mutate(_give)
            out.append(OFFICIAL_PAID.format(silver=pay))
    return out


# ── 全服的帳 ──────────────────────────────


def life_of(shared, season: int) -> SectLife:
    """在 mutate 裡用：這一季的帳（季對不上就把「這一季」的那幾樣清掉，欠的賞照留）。"""
    life = shared.sect_life
    if life.season != season:
        shared.sect_life = life = SectLife(season=season, owed=life.owed, tomb=life.tomb, tomb_seq=life.tomb_seq)
    return life


def life(world: Any) -> SectLife | None:
    """讀：這一季的帳（不是這一季的當成空的）；記憶體裡沒有全服狀態的（某些測試）是 None。"""
    try:
        shared = world.read_bare()  # 只讀全服那一列（賽季不用讀，season_number 在這一列上）
    except (AttributeError, NotImplementedError):
        return None
    lf = shared.sect_life
    if lf.season != shared.season_number:
        return SectLife(season=shared.season_number, owed=lf.owed, tomb=lf.tomb, tomb_seq=lf.tomb_seq)
    return lf


# ── 白馬寺・度化 ──────────────────────────────


def duhua_now(content: Content, world, mark, now: float) -> float:
    """這一筆此刻剩幾點：照記帳那一刻每天退 duhua_decay 點。"""
    if mark is None:
        return 0.0
    gone = max(0.0, now - mark.at) / max(1.0, days(content, world, 1.0)) * float(cfg(content).duhua_decay)
    return max(0.0, mark.pts - gone)


def mark_spare(p: PlayerState, target: str) -> None:
    """這一下截殺按的是「點化」（白馬寺）：記在動手的人身上，raid_win 讀了就清。"""
    bag(p).spare = name_key(target)


def sparing(state: GameState, content: Content) -> bool:
    """卡上要不要多一顆「點化」：白馬寺的人、度化開著。"""
    return state.player.sect == BAIMA and sect_on(content, BAIMA)


# ── 青旗寨・聚義廳 ──────────────────────────────

OFFICIAL_SIDE = "guan"  # 官府那一邊：官軍掛的單與官府的海捕文書


def official(bounty) -> bool:
    """這一張是不是官府那一邊的懸賞（青旗寨的門規「不通官府」）。"""
    return getattr(bounty, "faction", None) == OFFICIAL_SIDE or getattr(bounty, "auto_by", "") == "官府"


def take_warning(state: GameState, content: Content, bounty) -> str:
    """揭這一張之前要多問的一句（青旗寨的人揭官府那一邊的單）；不犯門規是空字串。"""
    return vow_warning(state, content, "official") if official(bounty) else ""



def flags(content: Content, silver: int) -> int:
    return sum(1 for need in cfg(content).flags if silver >= need)


def hall_flags(content: Content, world: Any) -> int:
    lf = life(world) if sect_on(content, LULIN) else None
    return flags(content, lf.hall.silver) if lf is not None else 0


def perk(state: GameState, content: Content, world: Any, n: int) -> bool:
    """青旗寨的人、寨子插到第 n 面旗、自己沒在通官的罰裡：有第 n 面旗的好處。"""
    if state.player.sect != LULIN or not sect_on(content, LULIN) or vowed(state, content, "通官"):
        return False
    return hall_flags(content, world) >= n


def ambush_cut(state: GameState, content: Content, world: Any) -> int:
    """一旗・哨卡：寨裡的人設伏少花 ambush_save 成的體力（回省幾點）。"""
    if not perk(state, content, world, 1):
        return 0
    return int(round(content.config.ambush.stamina * float(cfg(content).ambush_save)))


def loss_share(state: GameState, content: Content, world: Any) -> float:
    """二旗・暗樁：寨裡的人被截殺、被設伏打輸時被拿走的少一半（回乘在丟的銀兩上的倍數）。"""
    return 0.5 if perk(state, content, world, 2) else 1.0


# ── 叛門與清理門戶 ──────────────────────────────


def traitor_of(state: GameState, content: Content) -> str | None:
    """他此刻是哪一門的叛徒（還掛著）；不是是 None。"""
    b = state.player.zongmen
    if b is None or not b.traitor or not on(content, "traitor_on") or b.traitor_until <= state.world.time:
        return None
    return b.traitor


def purge(content: Content, me: GameState, them: GameState) -> bool:
    """清理門戶：我是他叛出的那一門的人。截殺他不看陣營、不受冷卻與護身。"""
    sect = traitor_of(them, content)
    return sect is not None and me.player.sect == sect


# ── 名號後面的小字 ──────────────────────────────


def ordained(state: GameState, content: Content) -> bool:
    b = state.player.zongmen
    return b is not None and state.player.sect == BAIMA and sect_on(content, BAIMA) and b.ordained_until > 0


def sect_suffix(state: GameState, content: Content) -> str:
    """門派名後面接的那一截（被強行度化、還沒還俗：「受戒」）；沒有是空字串。"""
    return ORDAINED if ordained(state, content) else ""


def marks(state: GameState, content: Content) -> list[str]:
    """名號那一行最後接的小印：叛徒、犯了門規還在罰的（破戒、有辱斯文、通官、怯戰）。"""
    out = [TRAITOR] if traitor_of(state, content) else []
    b = state.player.zongmen
    if b is not None:
        out += [v for v, until in b.vows.items() if until > state.world.time and v in VOW_WHAT]
        if b.verdict and b.verdict_until > state.world.time and sect_on(content, ACADEMY):
            out.append(VERDICT_MARK.format(word=b.verdict))
    return out
