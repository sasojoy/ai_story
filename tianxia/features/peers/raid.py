"""截殺掛上玩家卡（企劃者 2026-10-08 在決策卡選「有限制地開」）：social.ACTIONS 登記一種互動 "raid"。
兩個人都投靠了陣營、而且是敵對陣營時（或你揭了通緝他的懸賞）才畫一顆「截殺」（按不下去時寫為什麼；按得下去寫體力與勝算），按下去先問一次。
每季都有、不看第一季開關（懸賞榜設計 2.2）；Config.raid.enabled 關著時不畫（Game.raid_shown）。
不必對方同意，規則都在 raid_actions（is_shown、refusal、odds_word、raid）；這裡只畫鈕。真人假人同一套話。
（原本是 tianxia/raid.py，全部拆包第 38 批搬進玩家互動包；載入這一包就登記進 social.ACTIONS。）"""
from __future__ import annotations

from typing import TYPE_CHECKING

from tianxia import gender, mounts
from tianxia.core import identity_base  # 綁手機才能截殺（帳號與客服第 205 批）：灰鈕寫同一句
from tianxia.core import jieyi_base  # 替兄出頭（結義第一批）：有仇可報時鈕名與確認句換掉
from tianxia.core import zongmen_base  # 門派四門獨門玩法（Joy 2026-11-30「四個都做！」）：白馬寺多一顆「點化」、門規的提醒接在確認句後面

from . import raid_actions, social

if TYPE_CHECKING:
    from tianxia.engine import Game

KIND = "raid"


def buttons(game: Game, other: Game) -> list[social.CardButton]:
    if not raid_actions.is_shown(game, other):
        return []
    name = other.state.player.name
    feud = jieyi_base.feud_against(game.content, game.world, game.state.player.name, name, game.now)
    label = jieyi_base.AVENGE_LABEL if feud is not None else "截殺"
    problem = identity_base.PHONE_NEEDED if not identity_base.phone_ok(game, "raid") else raid_actions.refusal(game, other)
    if problem is not None:
        return [social.CardButton(action=KIND, label=label, note=problem, enabled=False)]
    cost = game.content.config.raid.stamina
    confirm = jieyi_base.AVENGE_CONFIRM.format(raider=name, victim=feud.victim) if feud is not None else f"真的要對{name}下手？輸了要丟銀兩、掉氣血。"
    flee = game.raid_flee_odds(other)
    if flee > 0:  # 他的馬比你快（裝備四欄 5.10）：人就在眼前，看得到他騎什麼；幾成跟 raid() 擲的同一個數
        confirm += mounts.RAID_FLEE_ASK.format(odds=mounts.odds_text(flee), him=gender.pronoun(other.state))
    note = f"體力 {cost}・勝算 {raid_actions.odds_word(game, other)}"
    out = []
    if zongmen_base.sparing(game.state, game.content):  # 白馬寺：打贏了不拿他的東西，記度化值
        out.append(social.CardButton(action=KIND, label=zongmen_base.SPARE_LABEL, arg="spare", note=note,
                                     confirm=zongmen_base.SPARE_CONFIRM.format(name=name)))
    vow = zongmen_base.vow_warning(game.state, game.content, "raid")
    return out + [social.CardButton(action=KIND, label=label, note=note, confirm=confirm + vow)]


def run(game: Game, other: Game, params: dict) -> list[str]:
    return raid_actions.raid(game, other, spare=params.get("arg") == "spare")


social.register(social.CardAction(id=KIND, buttons=buttons, run=run, order=60))
