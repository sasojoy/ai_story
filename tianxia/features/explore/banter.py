"""雜兵的對白（Joy 2026-12-12「遇到的時候、被打倒的時候增加一些隨機或是跟玩家人物有關係的對話或是一些網路梗」；
樣句看方向後選「三成梗」）。

開關 `Config.jianfa.explore_banter`（config.json 那一層關、week7 與 season21 開；照 rules.jianfa 也要這一季有減法季的章）。
只加字，不加按鈕、不多一步、不動任何數值：探索的遭遇拍（野外的一般對手、城裡的地痞，不含自家營寨比劃與頭目擋路）
約 `banter_chance`（三成五）的趟多一句對白，兩種擺法擇一：

- 碰上時（meet）：旁白「半路撞上某某，你佔了上風」換成「某某攔在路當中：『……』」加一句只寫勝負的短句（after）。
- 打完時（win、draw、lose）：照舊那一句旁白後面接對手撂的話（打贏是逃跑撂狠話、平手是場面話、打輸是嘲你）。
- 嘍囉見你就退（errands.flee）那一句後面也可能接一句（flee）。

句子在包自己的 `content/banter.json`（Content 不加欄位，同 difang），一組一張表：
any（誰都說得出）、huang／guan／retainer／bandit／beast（照 outing_rules.foe_look 的那一種人；猛獸只有動作、不說話）、
meme（網路梗）、跟你有關的（higher 你高兩檔以上、lower 你比對手低、again 最近在這裡打過這一夥兩次以上、same_side／foe_side
陣營跟對手同邊或對邊、party 帶著同伴、sect 有門派、named 叫得出你的名號、weapon.<種類> 手上兵器）。
挑法：猛獸只抽 beast；其餘先擲 `banter_meme`（三成）抽梗，沒中再一半一半抽跟你有關的（有成立的才抽）或一般的（any＋那一種人）。
同一張表照探索次數輪著抽（rng 種子含「第幾輪」），一張表用完一輪之前同一個人不會連著碰到同一句。
亂數用探索包自己的 explore_rules.rng_for（不碰 Game.rng），存檔一個鍵都不多。
"""
from __future__ import annotations

import json
import random
from functools import lru_cache
from pathlib import Path

from tianxia import growth  # 共用規則層（對手的檔）
from tianxia.rules import jianfa

from . import explore_rules, outing_rules

FILE = Path(__file__).resolve().parent / "content" / "banter.json"  # 包自己讀，Content 不加欄位
GROUPS = ("meet", "win", "draw", "lose", "flee")
LOOKS = (outing_rules.LOOK_HUANG, outing_rules.LOOK_GUAN, outing_rules.LOOK_RETAINER, outing_rules.LOOK_BANDIT, outing_rules.LOOK_BEAST)
PERSONAL = ("higher", "lower", "again", "same_side", "foe_side", "party", "sect", "named")
WEAPON_PREFIX = "weapon."
KEYS = ("any", "meme", *LOOKS, *PERSONAL)
AFTER = ("win", "draw", "lose")  # 碰上時說了話，後面接只寫勝負的短句
SLOTS = {"foe": "河灘潑皮", "name": "某某", "sect": "嵩陽派"}
AGAIN_MIN = 2  # 最近的戰報裡在這一處打過這一夥幾次，就算「又是你」
MEET_WILD, MEET_TOWN = "半路撞上{foe}。", "街角幾個{foe}圍了上來。"  # 碰上時那一句沒叫出對手，前面補這一句
GROUP_OF = {"win": "win", "town_win": "win", "draw": "draw", "town_draw": "draw", "lose": "lose", "town_lose": "lose"}


def on(ctx) -> bool:
    return jianfa(ctx.content, ctx.state.world, "explore_banter")


@lru_cache(maxsize=2)
def _read(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def table() -> dict[str, dict[str, list[str]]]:
    return _read(str(FILE))


def cache_clear() -> None:
    _read.cache_clear()


def personal(ctx, loc, foe) -> dict[str, str]:
    """這一場跟你有關、成立的那幾種（鍵 → 填進句子的字；沒有要填的是空字串）。"""
    s, c = ctx.state, ctx.content
    p = s.player
    cfg = c.config.jianfa
    out: dict[str, str] = {}
    band = cfg.drill_outlevel_band
    gap = int(p.member.level // band - foe.difficulty // band)
    if gap >= 2:
        out["higher"] = ""
    elif gap < 0:
        out["lower"] = ""
    seen = sum(1 for r in s.battles[1:12] if r.opponent == foe.name and r.location == loc.name)
    if seen >= AGAIN_MIN:
        out["again"] = ""
    if p.faction and foe.faction:
        out["same_side" if p.faction == foe.faction else "foe_side"] = ""
    if p.team:
        out["party"] = ""
    sect = c.sects.get(p.sect) if p.sect else None
    if sect is not None:
        out["sect"] = sect.name
    out["named"] = ""
    if p.weapon is not None and p.weapon.kind:
        out[WEAPON_PREFIX + p.weapon.kind] = ""
    return out


def _turn(pool: list[str], seq: int, season: int, name: str, what: str) -> str:
    """照探索次數輪著抽：同一輪（len(pool) 次探索）裡每一次對到不同的一句。"""
    cycle, pos = divmod(seq, len(pool))
    order = list(range(len(pool)))
    explore_rules.rng_for(season, name, cycle, f"台詞輪|{what}").shuffle(order)
    return pool[order[pos]]


def line(ctx, loc, foe, group: str, rng: random.Random, data: dict | None = None) -> str:
    """這一組挑一句（沒有句子是空字串）：猛獸只抽 beast；其餘照梗、跟你有關、一般的順序擲。"""
    data = table() if data is None else data
    rows = data.get(group) or {}
    p = ctx.state.player
    look = outing_rules.foe_look(foe)
    fill = {"foe": foe.name, "name": p.name, "sect": ""}
    cfg = ctx.content.config.jianfa
    if look == outing_rules.LOOK_BEAST:
        key = "beast"
    else:
        mine = {k: v for k, v in personal(ctx, loc, foe).items() if rows.get(k)}
        if rows.get("meme") and rng.random() < cfg.banter_meme:
            key = "meme"
        elif mine and rng.random() < 0.5:
            key = rng.choice(sorted(mine))
            fill["sect"] = mine[key] if key == "sect" else ""
        else:
            key = "plain"
    pool = (rows.get("any") or []) + (rows.get(look) or []) if key == "plain" else rows.get(key) or []
    if not pool:
        return ""
    return _turn(pool, p.explore_seq, ctx.world.get_season_number(), p.name, f"{group}|{key}|{look}").format(**fill)


def fight(ctx, loc, foe, key: str, text: str, rng: random.Random) -> list[str] | None:
    """打完那一場要寫的句子（取代原本那一句旁白）；這一趟不說話（沒擲中、不是一般遭遇）回 None。"""
    group = GROUP_OF.get(key)
    if group is None or rng.random() >= ctx.content.config.jianfa.banter_chance:
        return None
    data = table()
    if rng.random() < 0.5:
        said = line(ctx, loc, foe, "meet", rng, data)
        after = (data.get("after") or {}).get(group) or []
        if said and after:
            if foe.name not in said:  # 那一句沒叫出對手是誰：前面先交代撞上了誰
                said = (MEET_TOWN if key.startswith("town") else MEET_WILD).format(foe=foe.name) + said
            return [said, rng.choice(after)]
    said = line(ctx, loc, foe, group, rng, data)
    return [text, said] if said else None


def flee(ctx, loc, foe, rng: random.Random) -> str:
    """嘍囉見你就退那一句後面接的一句（沒擲中是空字串）。"""
    if rng.random() >= ctx.content.config.jianfa.banter_chance:
        return ""
    return line(ctx, loc, foe, "flee", rng)


def check(need) -> None:
    """content/banter.json：只能是認得的組與鍵、每一句填得進去、繁體、沒有阿拉伯數字；每一組都要有 any 或 beast 以外的一般句。"""
    from tianxia.zh import to_traditional  # noqa: PLC0415

    data = table()
    for group, rows in data.items():
        known = AFTER if group == "after" else None
        need(group in GROUPS or group == "after", f"banter.json：不認得的組 {group}")
        for key, pool in (rows.items() if isinstance(rows, dict) else ()):
            ok = key in known if known else (key in KEYS or (key.startswith(WEAPON_PREFIX) and key[len(WEAPON_PREFIX):] in _weapon_kinds()))
            need(ok, f"banter.json {group}：不認得的鍵 {key}")
            need(isinstance(pool, list) and bool(pool), f"banter.json {group}.{key}：要寫成一串句子")
            for text in pool if isinstance(pool, list) else []:
                try:
                    filled = str(text).format(**SLOTS)
                except (KeyError, IndexError, ValueError) as e:
                    need(False, f"banter.json {group}.{key}：「{text}」填不進去（{e}）")
                    continue
                need(bool(filled.strip()) and not any(ch.isdigit() for ch in str(text)), f"banter.json {group}.{key}：「{text}」不能空、不能有數字")
                need(to_traditional(str(text)) == str(text), f"banter.json {group}.{key}：只能用繁體中文（「{str(text)[:12]}」）")
    for group in GROUPS:
        need(bool((data.get(group) or {}).get("any")), f"banter.json {group}：要有 any")
    for group in AFTER:
        need(bool((data.get("after") or {}).get(group)), f"banter.json after：缺少 {group}")


def _weapon_kinds() -> tuple[str, ...]:
    from tianxia.models import WEAPON_KINDS  # noqa: PLC0415

    return WEAPON_KINDS
