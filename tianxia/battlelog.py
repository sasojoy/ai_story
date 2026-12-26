"""遭遇/劇情戰紀錄（sanguo-companions 合併大幅簡化，取代舊的逐回合戰報）：把一次
encounter.EncounterResult 存成 BattleRecord，並產生場景卡片與戰報列表的文字。全服決戰補送給參戰者的那一筆
（kind 是 showdown，Game._deliver_battle_results 建的）也在這裡畫，沒有威力與難度、改寫站哪一邊與大勢。
勝負一次算好之後照結果演出的 3～5 回合（武學與成長設計 8.2）：數字在 rounds.py，句子在這裡（round_lines）。

內容驗證 check_combat_lines 也在這個檔（core_content 第二輪第 96 批，content.validate 在函式內叫）。
"""
from __future__ import annotations

import random
import re
from collections.abc import Callable
from typing import get_args

from . import calendar, front_lines, materials, team
from . import rounds as rounds_mod  # state 也有一個 Fighter（戰報的陣容），這裡用別名免得混淆
from .core.content_base import NUMBER_IN_TEXT
from .encounter import EncounterResult, describe_result
from .models import Attribute, Content, Squad
from .state import BattleRecord, Fighter, GameState, LevelUps
from .world_state import WorldStateStore
from .zh import to_traditional

MAX_RECORDS = 20  # 存檔保留最近幾場（一般的仗；BIG_KINDS 另外算）
# 大事件的仗（全服決戰、奪璽單挑）不佔一般那 MAX_RECORDS 場、不被遊歷野怪洗掉（Joy 2026-10-14「這種大事件的決戰不應該跟一般的放在一起被洗掉」）；
# 一季頂多十來場，BIG_KEEP 只是保險
BIG_KINDS = ("showdown", "seal")
BIG_KEEP = 40
# 攻城戰（領地爭奪第二批，裁決 14）：寫法同決戰（SHOWDOWN_KINDS），自己另留 SIEGE_KEEP 場（一天最多四場，不擠掉大決戰、也不被遊歷洗掉）
SIEGE_KEEP = 20
SHOWDOWN_KINDS = ("showdown", "siege")
FULL_LOG_HEAD = "**完整戰況**"  # 決戰戰報最後一段（BattleRecord.log）：網頁照「第 N 回合」把每一回合收成一行、點了展開（app.js 的 roundBlocks）
TIER_WORDS = {"大勝": "大勝", "險勝": "險勝", "僵持": "平手", "落敗": "落敗"}
KIND_WORDS = {"train": "遊歷", "event": "劇情", "wild": "探索遇敵", "showdown": "決戰", "siege": "攻城", "spar": "切磋", "raid": "截殺", "duel": "頭目戰", "seal": "奪璽", "arena": "擂台", "sortie": "出陣", "ambush": "設伏", "assassin": "殺手", "melee": "混戰"}
NO_RECORD = "（還沒有戰報。）"
OUTING_LABEL = "出門一趟・遭遇"  # 減法季探索一顆（批 2）遭遇拍那一場的戰報標題（BattleRecord.label，取代「探索遇敵」）；待 joy 潤
DODGE_NOTE = "身法一閃，躲過了這一敗。"  # 落敗被閃成僵持時，戰報與場景的戰鬥卡片多這一句（人物資質設計 14.4）
DAY = 86400
HOUR = 3600
_NUMERIC_CHANGE = re.compile(r"^\S+ [+-]\d+(\.\d+)?$")  # 例如「名望 +3」「銀兩 -10」
# 五項屬性的季的事件歷練（attrset.grant_event）：「武力 +2（歷練 14／60）」也算數值變化。只認這一種附註：別的「經驗 +60（每人）」照舊是敘事，舊的季一個字都不變
_LILIAN_CHANGE = re.compile(r"^\S+ \+\d+（歷練 \d+／\d+）$")


def split_changes(msgs: list[str], *, for_record: bool = False) -> tuple[list[str], list[str]]:
    """把一串訊息（apply_effect、遊歷加成……的回傳）分成（數值變化, 敘事文字）兩份，各自保留原順序。
    數值變化是「標籤 + 正負號 + 數字」這種格式，例如「名望 +3」；其餘一律算敘事文字。
    for_record：這兩份是要記進戰報（BattleRecord）的——戰況變化（front_lines.mark）不收：戰鬥卡片的「獲得與損失」
    是不上色的字、而戰況變化的顏色要看畫面的人站哪一邊，所以它留在江湖紀錄裡、由卡片底下的補充用標籤畫（FB-064）。"""
    if for_record:
        msgs = [m for m in msgs if not front_lines.is_mark(m)]
    changes = [m for m in msgs if _NUMERIC_CHANGE.match(m) or _LILIAN_CHANGE.match(m)]
    notes = [m for m in msgs if not (_NUMERIC_CHANGE.match(m) or _LILIAN_CHANGE.match(m))]
    return changes, notes


# ── 建立紀錄 ──────────────────────────────────────────


AID_KINDS = ("train", "wild", "event", "sortie")  # 部下上陣的仗（team.fight 的陣容含部下）：戰報寫部下助陣那一句


def new_record(
    state: GameState, content: Content, world: WorldStateStore, squad: Squad, result: EncounterResult,
    kind: str, event: str = "",
) -> BattleRecord:
    """剛打完、還沒發獎懲時呼叫。獲得與損失（exp、xinde、silver、notes）由 engine 發完獎懲後填入，
    再交給 add_record。部下上陣的仗（遊歷、野怪、劇情戰與挑戰本人：team.fight 把部下算進威力的那幾種）在結果那一段
    多一句部下助陣多了幾成（team.aid_line，PM 2026-10-12）；切磋、截殺、頭目戰只算本人，不寫。"""
    p = state.player
    aid = team.aid_line(state, content, world, squad) if kind in AID_KINDS else ""
    keys = team.team_keys(state)
    names = [team.member_name(state, content, key) for key in keys]
    levels = [p.member.level] + [world.get_companion(k).level for k in state.player.team]
    return BattleRecord(
        id=state.battle_seq + 1,
        time=state.world.time,
        location=content.locations[p.location].name,
        kind=kind,
        event=event,
        opponent=squad.name,
        ours=[Fighter(name=name, level=level) for name, level in zip(names, levels)],
        tier=result.tier,
        our_power=result.our_power,
        difficulty=result.difficulty,
        notes=([DODGE_NOTE] if result.dodged else []) + stat_notes(state, content, kind) + ([aid] if aid else []),
        guarded=result.guarded,  # 護命的那一句演出由 Game._play_rounds 補進 notes 最前面（跟閃避的那一句同一個位置）
    )


# 減法季屬性五段（設計 4.5「看得見」）：臂力、根骨的加成佔本人威力三成以上時，戰報結果那一段多一句（身法閃過那一句照舊）。待 joy 潤
STAT_NOTES = {"str": "臂力沉，這一擊多了{n}成。", "con": "根骨厚，內勁多了{n}成。"}
STAT_NOTE_SHARE = 0.3  # 加成佔本人威力的幾成以上才寫（b ÷（1＋b））【預設】


def stat_notes(state: GameState, content: Content, kind: str) -> list[str]:
    """戰報結果那一段屬性起了作用的那一句（減法季屬性五段開著才有；部下上陣的那幾種仗，AID_KINDS）：臂力（外功）、根骨（內功）的加成
    b 佔本人威力 b ÷（1＋b）到 STAT_NOTE_SHARE 以上，寫「臂力沉，這一擊多了六成」（成數是 b 的十分之幾）。關著是空的。"""
    from .rules import jianfa  # noqa: PLC0415  rules → team → battlelog 不會回頭 import 這裡；照用的時候才 import

    if kind not in AID_KINDS or not jianfa(content, state.world, "stat_milestones"):
        return []
    out = []
    for key, line in STAT_NOTES.items():
        bonus = team.stat_bonus(content, state.player.stats.get(key, team.BASE_STAT), state.world)
        if bonus > 0 and bonus / (1 + bonus) >= STAT_NOTE_SHARE:
            out.append(line.format(n=team.CN_DIGITS[min(10, round(bonus * 10))]))
    return out


def add_record(state: GameState, record: BattleRecord) -> None:
    """最新的放最前面：一般的仗只留最近 MAX_RECORDS 場，決戰與奪璽單挑（BIG_KINDS）另外留最近 BIG_KEEP 場，攻城戰另外留 SIEGE_KEEP 場。"""
    state.battle_seq = record.id
    state.battles.insert(0, record)
    counts = {"big": 0, "siege": 0, "small": 0}
    keep = {"big": BIG_KEEP, "siege": SIEGE_KEEP, "small": MAX_RECORDS}
    kept = []
    for r in state.battles:
        group = "big" if r.kind in BIG_KINDS else "siege" if r.kind == "siege" else "small"
        counts[group] += 1
        if counts[group] <= keep[group]:
            kept.append(r)
    state.battles[:] = kept


def find(state: GameState, record_id: int | None) -> BattleRecord | None:
    return next((r for r in state.battles if r.id == record_id), None)


# ── 文字 ──────────────────────────────────────────────


def clock_text(time: float) -> str:
    """遊戲時間，例如「第2天 14:05」。第一季的季曆寫法由呼叫端用 calendar.stamp_text 換掉（見 list_label 的 when）。"""
    return calendar.day_clock_text(time)


def outcome_text(record: BattleRecord) -> str:
    """結果的短句，例如「擊退劫道山賊（大勝）」；江湖紀錄拿它當那一則的結果標記。決戰的結果本身就是一句話（「官軍大勝」）。"""
    if record.kind in SHOWDOWN_KINDS:
        return record.tier
    return f"{TIER_WORDS[record.tier]}{record.opponent}"


def summary_line(record: BattleRecord) -> str:
    """紀錄裡的一行摘要，例如「⚔ 揚州城郊：大勝劫道山賊」。"""
    return f"⚔ {record.location}：{outcome_text(record)}"


def list_label(record: BattleRecord, when: Callable[[float], str] = clock_text) -> str:
    """戰報列表的一列：「大勝　第12場　第1天 08:30　揚州城郊　vs 劫道山賊」。when 是時間的寫法（第一季給季曆）。"""
    return f"{record.tier}　第{record.id}場　{when(record.time)}　{record.location}　vs {record.opponent}"


def _title(record: BattleRecord) -> str:
    return f"### ⚔ {record.location}・對陣 {record.opponent}"


def _when(record: BattleRecord, when: Callable[[float], str]) -> str:
    kind = (record.label or KIND_WORDS[record.kind]) + (f"：{record.event}" if record.event else "")
    return f"{when(record.time)}　{kind}"


def _result_line(record: BattleRecord) -> str:
    if record.kind in SHOWDOWN_KINDS:  # 全服決戰（與攻城戰）沒有我方威力與對手難度：寫結果與自己站的那一邊
        return f"**{record.tier}**　你站在{record.side}"
    if record.kind == "seal":  # 奪璽單挑（玉璽碎片設計 5.9）：雙方都是快照，沒有我方威力與對手難度；待 joy 潤
        return f"**{record.tier}**　陣前單挑"
    rival = "對手威力" if record.kind in ("spar", "raid", "arena", "ambush", "assassin", "melee") else "對手難度"  # 切磋、截殺的對手是另一個玩家：寫他的威力
    return f"**{record.tier}**　我方威力 {record.our_power:.0f}　{rival} {record.difficulty:.0f}"


def gains_list(record: BattleRecord) -> list[str]:
    """獲得與損失的每一項，例如 ["經驗 +15（每人）", "心得 +12", "銀兩 +10", "精鐵砂 ×1", "氣血 -48"]。"""
    parts = []
    if record.exp:
        parts.append(f"經驗 +{record.exp}")  # 不寫「（每人）」：一個人時看不懂，帶著同伴時各拿一樣多也不會誤會（Joy 2026-12-26「都改」）
    if record.xinde:
        parts.append(f"心得 +{record.xinde}")
    if record.silver:
        parts.append(f"銀兩 {record.silver:+d}")
    parts += record.materials
    return parts + record.changes


def gains_text(record: BattleRecord) -> str:
    return "　".join(gains_list(record)) or "無"


def told_lines(record: BattleRecord) -> list[str]:
    """這一場的戰鬥卡片已經講過的話，用江湖紀錄裡那一則寫的原文：結果裡的敘事，加上掉落的素材
    （卡片的獲得與損失寫「精鐵砂 ×1」，同一次行動的訊息寫「獲得 精鐵砂 ×1」，是同一件事）。卡片底下的補充不重複這些。"""
    return [*record.notes, *(line for item in record.materials for line in materials.cell_lines(item))]  # 合成一格的拆回每一句（FB-140）


def story_text(record: BattleRecord) -> str:
    """結果的敘事文字（選項效果文字、升級、拜師等），不含【江湖傳聞】那一行；沒有時是空字串。"""
    return "　".join(n for n in record.notes if not n.startswith("【江湖傳聞】"))


def round_lines(content: Content, played: list[rounds_mod.Round], rng: random.Random) -> list[str]:
    """把回合寫成一行一行的句子：照出手那門武學（對手照它自己）的屬性挑句型（content/combat_lines.json）。
    我方：「沈浪以【旋風腿】身形一晃，搶到側面出手，對手氣勢 -18」，沒打中寫「，被對方架開」；沒學武學的沒有「以【】」、
    句型從 bare 挑。對手：「山賊掄起兵刃猛砸過來，你氣血 -24」，沒打中寫「，被你閃開了」；這一場不扣氣血（amount 是
    None，劇情戰）就只寫怎麼出手。rng 是呼叫端給的那一份（引擎用名號＋戰報流水號當種子，不碰 Game.rng）。"""
    lines = content.combat_lines
    out = []
    for r in played:
        parts = []
        for beat in r.beats:
            if beat.side == "ours":
                how = rng.choice(lines.ours.get(beat.attribute, []) or lines.bare) if beat.art else rng.choice(lines.bare)
                art = f"以【{beat.art}】" if beat.art else ""
                tail = f"，對手氣勢 -{beat.amount}" if beat.amount else "，被對方架開"
                parts.append(f"{beat.actor}{art}{how}{tail}")
            else:
                how = rng.choice(lines.theirs.get(beat.attribute, []) or lines.theirs_any)
                tail = "" if beat.amount is None else f"，你氣血 -{beat.amount}" if beat.amount else "，被你閃開了"
                parts.append(f"{beat.actor}{how}{tail}")
        out += r.before  # 這一回合發動的本命戰法（〔名〕開頭）排在前面
        out.append(f"第{r.number}回合　" + (f"{r.tag}：" if r.tag else "") + "；".join(parts) + "。")
    return out


TRAIT_LEAD = "〔"  # 功效的演出句一律以它開頭（〔功效名〕）：網頁認功效句靠它（app.js 的 TRAIT_LEAD，收著的卡片先藏起來）；回合句型不會以它開頭
# 只在氣血真的低時才挑的句子（Task 4 審查 M3）：功效名 → 句子裡的暗號。S1 的三句厚裡有一句寫「氣血見底」，氣血不低的人不能被寫成見底
LOW_HP_MARKS = {"厚": "氣血見底"}


def trait_line(
    content: Content, name: str, who: str, art: str, foe: str, rng: random.Random, low_hp: bool = True,
) -> str:
    """一句功效的演出（S1 寫的，content/trait_lines.json）：前面標〔功效名〕，{who}{art}{foe} 換成本人、帶這個功效的那一門、對手。
    句子由呼叫端給的 rng 挑（引擎用名號＋戰報流水號當種子，不碰 Game.rng）；內容沒有這個功效的句子（舊內容）就用一句通用的。
    low_hp 是這一場開打前氣血是不是真的低：不低時，帶 LOW_HP_MARKS 暗號的句子（厚的「氣血見底」）不挑；挑完沒句子了
    （內容只寫了那一句）就用通用的。預設 True＝每一句都能挑。
    載入時 traits.check_traits 已經確定每一句的佔位都是乾淨的 {who}、{art}、{foe}，所以這裡 format 不會丟例外。"""
    pool = content.trait_lines.get(name) or []
    mark = LOW_HP_MARKS.get(name)
    if mark and not low_hp:
        pool = [text for text in pool if mark not in text]
    text = rng.choice(pool or ["{who}的【{art}】起了作用。"])
    return f"{TRAIT_LEAD}{name}〕" + text.format(who=who, art=art, foe=foe)


def _rounds_block(record: BattleRecord) -> list[str]:
    """戰報的「過程」：功效開打前的句子、一回合一行（Markdown 清單）、功效受傷與結果出來的句子（武學與成長設計 13.6）。
    大場面有模型寫的那一版（narration，8.3）就寫它、一段話（功效的句子各佔一行、在那段話的前與後），取代範本句子的回合。
    決戰與舊戰報沒有回合也沒有功效的句子。"""
    body = [record.narration] if record.narration else list(record.rounds)
    lines = [*record.trait_before, *body, *record.trait_after]
    if not lines:
        return []
    if record.narration:
        return ["**過程**\n" + "\n".join(lines)]
    return ["**過程**\n" + "\n".join(f"- {line}" for line in lines)]


def levelup_line(ups: LevelUps, points: int | None = None) -> str:
    """卡片上升級的那一行（FB-074）：把一次打完的升級收成一行。本人寫最後升到的等級加上還沒配的點數（沒有點就不寫括號），
    同伴照升到的等級分組、同一級的名字併在一起、組照第一次出現的順序；本人與同伴用「・」接起來。例如
    「升到第 11 級（可配 3 點）・關羽、張飛、劉備升到第 4 級」「關羽升到第 4 級、張飛升到第 3 級」。
    points 是畫的這一刻狀態列上的點數；不給就用升級那一刻存下的（ups.points）。"""
    parts = []
    if ups.you is not None:
        left = ups.points if points is None else points
        parts.append(f"升到第 {ups.you} 級" + (f"（可配 {left} 點）" if left > 0 else ""))
    by_level: dict[int, list[str]] = {}
    for name, level in ups.mates:
        by_level.setdefault(level, []).append(name)
    if by_level:
        parts.append("、".join(f"{'、'.join(names)}升到第 {level} 級" for level, names in by_level.items()))
    return "・".join(parts)


def _story_part(
    record: BattleRecord, points: int | None = None, *, compact: bool = False, event_waiting: bool = False,
) -> str:
    """「結果」那一句。compact（場景裡的戰鬥卡片）時，有人升級的那幾句（record.levelups.lines）換成一行簡短的
    （levelup_line）；其他的敘事照舊。戰報頁（不 compact）照 notes 原文，完整的句子都在。
    event_waiting（compact 才有用）：打完接著有事件待處理，升級那一行也不畫（FB-076，見 card_text）。"""
    ups = record.levelups if compact else None
    if ups is None:
        story = story_text(record)
    else:
        told = set(ups.lines)
        kept = [n for n in record.notes if n not in told and not n.startswith("【江湖傳聞】")]
        story = "　".join(kept if event_waiting else [*kept, levelup_line(ups, points)])
    return f"**結果**　{story}" if story else ""


def _gains_part(record: BattleRecord, label: str) -> str:
    """得失那一句（label 是它的標籤：戰報頁寫「獲得與損失」、卡片寫「得失」）。全服決戰沒有經驗、銀兩這些得失，只有大勢的
    增減，標籤固定寫「大勢」；上一季打的那一場，大勢的增減寫在結果的敘事裡（標了第幾季），沒有這一句（空字串）。"""
    if record.kind in SHOWDOWN_KINDS:
        return f"**大勢**　{'　'.join(record.changes)}" if record.changes else ""
    return f"**{label}**　{gains_text(record)}"


def _story_block(record: BattleRecord) -> list[str]:
    story = _story_part(record)
    return [story] if story else []


def _gains_block(record: BattleRecord) -> list[str]:
    gains = _gains_part(record, "獲得與損失")
    return [gains] if gains else []


def _outcome_block(record: BattleRecord, points: int | None = None, event_waiting: bool = False) -> list[str]:
    """卡片的最後一段：結果與得失併成同一段，「**結果**　敘事　**得失**　數值」（手機上少一段的間距）；沒有敘事就只有得失。
    升級收成一行（_story_part 的 compact，FB-074）；有事件待處理時連這一行也不畫（FB-076）。"""
    story = _story_part(record, points, compact=True, event_waiting=event_waiting)
    outcome = "　".join(part for part in (story, _gains_part(record, "得失")) if part)
    return [outcome] if outcome else []


def card_text(
    record: BattleRecord, when: Callable[[float], str] = clock_text, points: int | None = None, event_waiting: bool = False,
) -> str:
    """場景裡的戰鬥卡片（Markdown）：標題、時間與類型、結果、（過程）、（劇情結果）與得失併成一段。when 是時間的寫法（見 list_label）。
    過程整段都在；「剛剛」那張卡片只露第一回合、點了才攤開，是網頁的事（web/app.js 的 roundsFold）。
    戰報頁（detail_text）的結果與獲得與損失照舊各一段，只有場景裡這張卡片併成一段。
    標題、時間與類型、結果三行同一塊（單換行：標題是 h3，底下兩行是同一個 <p>）——手機上只佔一塊的間距，不是三塊。
    升級的幾句在卡片上收成一行（levelup_line，FB-074）；points 是現在還沒配的屬性點，畫那一行用（不給就用升級那一刻的）。
    event_waiting：打完接著有事件待處理（選項在畫面上）時，卡片不畫那一行升級——事件的最後一個選項要留在第一屏（FB-076）；
    升級的句子還在戰報（record.notes、detail_text）與江湖紀錄裡，狀態列照舊寫「可配 N 點」。"""
    return "\n\n".join([
        "\n".join([_title(record), _when(record, when), _result_line(record)]),
        *_rounds_block(record),
        *_outcome_block(record, points, event_waiting),
    ])


def _ours_line(record: BattleRecord) -> str:
    return "、".join(f"{f.name} Lv{f.level}" for f in record.ours)


def detail_text(record: BattleRecord, when: Callable[[float], str] = clock_text) -> str:
    """戰報分頁下方的完整內容（Markdown）：陣容、結果、（過程）、（劇情結果）、得失。全服決戰不列陣容（站哪一邊寫在結果那一行）。
    when 是時間的寫法（第一季給季曆，見 list_label）。"""
    return "\n\n".join([
        _title(record),
        f"{_when(record, when)}　第 {record.id} 場",
        *([] if record.kind in ("showdown", "siege", "seal") else [f"**我方**　{_ours_line(record)}"]),  # 決戰、攻城、奪璽單挑不列陣容
        _result_line(record),
        *_rounds_block(record),
        *_story_block(record),
        *_gains_block(record),
        *([FULL_LOG_HEAD, *record.log] if record.log else []),
    ])


# ── 內容驗證（第二輪第 96 批）──
def check_combat_lines(c: Content, need) -> None:
    """回合演出的句型（content/combat_lines.json，武學與成長設計 8.2；S1／Joy 照內容表手改）：我方八種屬性都要有句子
    （武學一定有屬性）；對手的每種屬性可以不寫（退回 theirs_any）。每一句都不能是空的、只用繁體中文、不能寫阿拉伯數字
    或百分比（後面接的「對手氣勢 -N」「你氣血 -N」才是數字，句子裡再寫數字會攪在一起；國字的「一步一步」可以），也不能寫
    【】（武學名的「以【某某】」由引擎加上）。"""
    lines = c.combat_lines
    for attribute in get_args(Attribute):
        need(bool(lines.ours.get(attribute)), f"combat_lines.ours 缺少屬性 {attribute}")
    pools = [(f"combat_lines.ours.{a}", pool) for a, pool in lines.ours.items()]
    pools += [(f"combat_lines.theirs.{a}", pool) for a, pool in lines.theirs.items()]
    pools += [("combat_lines.bare", lines.bare), ("combat_lines.theirs_any", lines.theirs_any)]
    for where, pool in pools:
        for text in pool:
            need(bool(text.strip()), f"{where}：有空白的句子")
            need(to_traditional(text) == text, f"{where}：文字只能用繁體中文（「{text[:12]}」）")
            need(not NUMBER_IN_TEXT.search(text), f"{where}：不能寫數字或百分比，回合的數字由引擎接在後面（「{text[:12]}」）")
            need("【" not in text and "】" not in text, f"{where}：不能寫【】，武學名由引擎加上（「{text[:12]}」）")
