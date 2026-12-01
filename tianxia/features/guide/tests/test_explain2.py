"""玩法說明二（explain-2，FB-100：QA 用完全不懂的新玩家角度玩 20 分鐘，說明告訴了「這一下會怎樣」，還沒告訴「為什麼要這樣做、目標是什麼」）。

一、點戰況圖卡、態勢、大事、主線看的說明（status.war_help，句子在各包的 howto.py）：這一季在打什麼、亂局與割據、大事怎麼定、
    你能怎麼出力。門檻讀設定、此刻在亂局的讀 rules.chaos_fronts、大事的件數讀時刻表、擲骰的上下限讀 timetable 的常數。
二、設定抽屜的玩法說明多五節（這一季在打什麼、名望、投靠與軍令、三方有什麼不同、修練與煉製）；新手期江湖頁有入口；
    狀態列的心得提示改成「付得起、做得了」就提示。
句子待 joy 潤；這裡驗的是「說的跟規則一樣」：設定改了、時刻表改了、內容改了，字跟著變。"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

import pytest
from conftest import classic_rules, real_content

from tianxia.features.guide import howto as guide_howto
from tianxia import renown, rules, timetable
from tianxia.engine import Game

ROOT = Path(__file__).parents[4]
pytestmark = pytest.mark.whole_content


def _war(content, name="甲"):
    return Game.new(content, name, rng=random.Random(0))


# ── 一、點戰況、態勢、大事、主線 ─────────────────────────────────────


def test_each_war_element_has_its_explanation_in_season_one(on):
    on.config.gentry = True  # 有地方豪強的季（第 9 季那種，Config.gentry；2026-11-07 起新開的季拿掉）
    help_ = _war(on).status_data()["war_help"]
    assert set(help_) == {"stance", "fronts", "board", "quest"}
    assert all(help_[k] and all(isinstance(line, str) and line for line in help_[k]) for k in help_)
    stance = "".join(help_["stance"])
    assert f"這一季是{on.scenario.name}" in stance and "潁川汝南、南陽、冀州" in stance and "依附其中一邊" in stance  # 在打什麼、豪強依附一邊
    assert "亂局" in "".join(help_["fronts"]) and "0 是官軍穩控、100 是黃巾控制" in help_["fronts"][0]  # 三條戰線與亂局帶
    board = "".join(help_["board"])
    assert "擲骰" in board and "看戰況" in board and "史書寫定" in board and "決戰" in board and "關鍵伏筆" in board  # 大事怎麼定：戰況、伏筆、寫定的
    quest = "".join(help_["quest"])
    assert "遊歷" in quest and "軍令" in quest and "伏筆" in quest  # 你能怎麼出力（`on` 沒有地盤、沒有出陣：照舊遊歷，conftest.no_territory）


def test_no_war_explanations_outside_season_one(real):
    """開關關著（beta 那一季）：沒有戰況、態勢，也沒有它們的說明，畫面照舊。"""
    data = _war(real).status_data()
    assert "war_help" not in data and "fronts" not in data


def test_the_chaos_band_in_the_explanations_follows_the_config(on):
    game = _war(on)
    assert "落在 35～65 是亂局" in game.status_data()["war_help"]["fronts"][0]
    on.config.chaos_low, on.config.chaos_high = 30, 70
    help_ = game.status_data()["war_help"]
    assert "落在 30～70 是亂局" in help_["fronts"][0]
    assert "35" not in "".join(help_["stance"] + help_["fronts"])


def test_the_fronts_explanation_names_the_fronts_in_chaos_from_the_rule(on):
    """此刻哪幾條在亂局讀 rules.chaos_fronts（圖卡上的「亂局」標、割據的漲落讀的也是它）；門檻一改，名單跟著變。"""
    game = _war(on)
    s = game.state
    names = [rules.trend_name(on, f) for f in rules.chaos_fronts(s, on)]
    line = game.status_data()["war_help"]["fronts"][0]
    assert names and f"現在{'、'.join(names)}在亂局。" in line  # 開季的起始值 40／35／55：三條都在 35～65
    on.config.chaos_low, on.config.chaos_high = 36, 54  # 起始值 40 在、35 與 55 都不在
    assert rules.chaos_fronts(s, on) == ["yingru"]
    assert "現在潁川汝南在亂局。" in game.status_data()["war_help"]["fronts"][0]
    on.config.chaos_low, on.config.chaos_high = 90, 95
    assert rules.chaos_fronts(s, on) == [] and "現在沒有戰線在亂局。" in game.status_data()["war_help"]["fronts"][0]


def _rolls(content):
    rolls = [e for e in content.timetable if e.kind == "roll"]
    return len(rolls), sum(e.front is not None for e in rolls)


def test_the_big_event_counts_follow_the_timetable(on):
    kinds = [e.kind for e in on.timetable]
    roll, fronted = _rolls(on)
    line = guide_howto.board_help(on)[0]
    assert f"這一季有 {len(kinds)} 件大事" in line
    assert f"{kinds.count('fixed')} 件史書寫定" in line
    assert f"{roll} 件擲骰（{fronted} 件看戰況" in line and f"{roll - fronted} 件不在戰線上" in line  # 審查 Minor 5：盧植下獄沒有戰線
    assert f"{kinds.count('showdown')} 場決戰" in line and "季末收場" in line
    first_roll = next(e for e in on.timetable if e.kind == "roll" and e.front is not None)
    first_roll.kind = "fixed"  # 時刻表改了：件數跟著變
    line = guide_howto.board_help(on)[0]
    assert f"{kinds.count('fixed') + 1} 件史書寫定" in line and f"{roll - 1} 件擲骰（{fronted - 1} 件看戰況" in line
    for e in on.timetable:
        e.front = e.front or "yingru"  # 每一件都在戰線上：不寫「不在戰線上」那一段
    assert "不在戰線上" not in guide_howto.board_help(on)[0]


def test_the_events_that_can_be_skipped_are_named_as_such(on):
    """審查 Minor 5：寫好的大事不一定發生——skip_if_out 的人物先退場了就跳過（timetable.resolve）。件數照時刻表。"""
    skips = sum(e.skip_if_out is not None for e in on.timetable)
    assert skips and f"有 {skips} 件要看那位人物還在不在：他先退場了，那件就不發生。" in guide_howto.board_help(on)
    for e in on.timetable:
        e.skip_if_out = None
    assert not any("退場" in line for line in guide_howto.board_help(on))


def test_orders_push_only_when_the_quota_is_met(on):
    """審查 Minor 5：一個人照做軍令不推戰線，全陣營湊滿額度那一刻才推一把（orders.credit）。"""
    line = guide_howto.fronts_help(_war(on).state, on)[1]
    assert "做軍令，會" not in line and "軍令湊滿額度" in line


def test_the_roll_limits_come_from_the_timetable_rule(on, monkeypatch):
    assert "最多給到九成、最少也有一成" in guide_howto.board_help(on)[0]  # timetable.CHANCE_CEIL／CHANCE_FLOOR
    monkeypatch.setattr(timetable, "CHANCE_CEIL", 0.8)
    monkeypatch.setattr(timetable, "CHANCE_FLOOR", 0.2)
    assert "最多給到八成、最少也有二成" in guide_howto.board_help(on)[0]


def test_the_chaos_and_stance_rule_is_written_once(on):
    """審查 Minor 7：亂局帶與態勢的規則只寫一次（guide_howto.front_rule、guide_howto.allied_rule），態勢、戰況圖卡、玩法說明都拿它
    （割據那一句 geju_rule 2026-10-31 跟豪強第三方一起拿掉）。"""
    on.config.gentry = True  # 有地方豪強的季（第 9 季那種，Config.gentry；2026-11-07 起新開的季拿掉）
    game = _war(on)
    stance, front = guide_howto.allied_rule(on), guide_howto.front_rule(on, card=False)
    help_ = game.status_data()["war_help"]
    section = re.search(r"#### 這一季在打什麼\n((?:- .*\n)+)", game.howto_text()).group(1)
    assert stance in help_["stance"] and f"- {stance}" in section and f"- {front}" in section
    assert help_["fronts"][0].startswith(guide_howto.front_rule(on, card=True))


def test_howto_reads_only_public_names_from_rules():
    """審查 Minor 7：howto 不拿 rules 的私有名字（_STANCE_NAMES、_COUNT_WORDS）。第 59 批：句子拆進各包的 howto.py 與核心的 howto_base。"""
    files = [ROOT / "tianxia" / "core" / "howto_base.py", *sorted((ROOT / "tianxia" / "features").glob("*/howto.py"))]
    assert len(files) == 18  # 17 包加核心
    source = "\n".join(path.read_text(encoding="utf-8") for path in files)
    assert not re.search(r"rules\._[A-Za-z]|from (?:\.|tianxia\.)rules import _", source)


def test_every_number_in_the_war_explanations_comes_from_the_config_or_the_rules(on):
    """審查 Minor 3（照 explain-1 的 numbers <= allowed）：戰況、態勢、大事、主線的說明與玩法說明「這一季在打什麼」那一節，
    每一個阿拉伯數字都要是設定、時刻表、伏筆鏈、結局算出來的數（設定換成不常見的值，句子裡不能寫死別的數）。"""
    on.config.chaos_low, on.config.chaos_high, on.config.decisive_from_week = 33, 67, 9
    game = _war(on)
    kinds = [e.kind for e in on.timetable]
    locks = {c.event for c in on.foreshadows.chains if c.side in ("guan", "huang")}
    bars = {v for e in on.scenario.endings if e.season_one for v in (*e.stance_min.values(), *(100 - x for x in e.stance_max.values()))}
    roll, fronted = _rolls(on)
    skips = sum(e.skip_if_out is not None for e in on.timetable)
    allowed = {"0", "100", "33", "67", "9", str(len(kinds)), str(len(locks)), *(str(kinds.count(k)) for k in ("fixed", "roll", "showdown")),
               str(fronted), str(roll - fronted), str(skips), *(str(b) for b in bars)}
    help_ = game.status_data()["war_help"]
    section = re.search(r"#### 這一季在打什麼\n((?:- .*\n)+)", game.howto_text()).group(1)
    for text in [*(line for lines in help_.values() for line in lines), section]:
        numbers = set(re.findall(r"\d+", text))
        assert numbers <= allowed, (numbers - allowed, text)


def test_the_rewritable_events_are_the_ones_guan_and_huang_chains_point_at(on):
    """關鍵伏筆改寫得了的大事：官軍、黃巾的鏈指著的那幾件（豪強的鏈是第三方，不改寫結果）；伏筆拿掉就不提。"""
    events = {c.event for c in on.foreshadows.chains if c.side in ("guan", "huang")}
    assert f"其中 {len(events)} 件可以被關鍵伏筆改寫" in guide_howto.board_help(on)[-1]
    lines = len(guide_howto.board_help(on))
    on.foreshadows.chains = [c for c in on.foreshadows.chains if c.side == "haoqiang"]
    assert len(guide_howto.board_help(on)) == lines - 1 and "伏筆改寫" not in "".join(guide_howto.board_help(on))


# ── 二、玩法說明多五節、新手期的入口、心得提示 ─────────────────────────────


def _titles(text):
    return re.findall(r"^#### (.+)$", text, re.M)


def _fame_title(content):
    """名聲開著時「名望」那一節換成「名聲」（名聲設計第九節；正式內容開著）。"""
    return "名聲" if renown.on(content) else "名望"


def test_the_howto_page_has_the_new_sections_in_season_one(on):
    titles = _titles(_war(on).howto_text())
    assert titles[0] == "這一季在打什麼"  # 為什麼要做這些：排在最前面
    for title in (_fame_title(on), "投靠與軍令", "各陣營有什麼不同", "修練與煉製"):
        assert title in titles
    assert titles.index(_fame_title(on)) < titles.index("投靠與軍令") < titles.index("各陣營有什麼不同") < titles.index("情誼")
    assert titles.index("心得") < titles.index("修練與煉製") < titles.index("意境")


def test_the_beta_page_leaves_out_what_only_season_one_has(real):
    """開關關著（beta）：沒有戰線、軍令、晉升、三方的不同；名望、投靠、修練與煉製照寫。"""
    text = _war(real).howto_text()
    titles = _titles(text)
    assert "這一季在打什麼" not in titles and "三方有什麼不同" not in titles
    assert {_fame_title(real), "投靠與軍令", "修練與煉製"} <= set(titles)
    assert "**投靠**" in text and "**軍令**" not in text and "**晉升**" not in text and "首創的武學或意境" not in text


def test_the_season_section_is_the_war_explanations_and_the_closing_rule(on):
    on.config.gentry = True  # 有地方豪強的季（第 9 季那種，Config.gentry；2026-11-07 起新開的季拿掉）
    game = _war(on)
    section = re.search(r"#### 這一季在打什麼\n((?:- .*\n)+)", game.howto_text()).group(1)
    assert guide_howto.season_line(on) in section and "35～65 是亂局" in section
    for line in guide_howto.board_help(on) + guide_howto.quest_help(on):
        assert line in section
    assert f"收季：{rules.stance_rule_note(game.state, on)}" in section  # 收季規則讀 stance_rule_note（第 N 週起、幾分）
    on.config.chaos_low, on.config.chaos_high = 30, 70
    assert "30～70 是亂局" in game.howto_text()


def _fame_spans(content, off=()):
    """名望的三堆，在測試裡另外照內容算一次（不靠 howto）：可重複事件裡不動手的、動手或一次性與奇遇的、扣的。"""
    piles = {"common": [], "big": [], "loss": []}
    for event in content.events.values():
        if event.id in off:
            continue
        rare = event.once or event.qiyu or event.fortune
        effects = [(c.effect, c.combat) for c in event.choices] + [(c.fail_effect, c.combat) for c in event.choices]
        if event.free_text is not None:
            effects += [(event.free_text.effect, None), (event.free_text.fail_effect, None)]
        for effect, combat in effects:
            fame = effect.stats.get("fame", 0)
            if fame < 0:
                piles["loss"].append(fame)
            elif fame > 0:
                piles["big" if rare or combat else "common"].append(fame)
    return {k: (min(v), max(v)) for k, v in piles.items() if v}


def _fame_section(game):
    return re.search(r"#### (?:名望|名聲)\n((?:- .*\n)+)", game.howto_text()).group(1)


def test_the_fame_amounts_are_the_ones_the_content_gives(on):
    game = _war(on)
    spans = _fame_spans(on, set(on.scenario.season_one_off.events))
    section = _fame_section(game)
    low, high = spans["common"]
    # 真實內容出陣開著，沒有遊歷（FB-257）；一類一顆也開著，事件都在找事件（FB-420 同一批）
    assert f"（探索找事件時碰上的事）：一次 +{low}～+{high}。" in section
    low, high = spans["big"]
    assert f"劇情裡打贏強敵、奇遇與一次性的大事：一次 +{low}～+{high}。" in section
    most, least = spans["loss"]
    assert f"做了丟臉的事會掉：{-least}～{-most}。" in section


def test_the_fame_amounts_follow_the_content_when_it_changes(on):
    game = _war(on)
    common = next(e for e in on.events.values() if not (e.once or e.qiyu or e.fortune) and "explore" in e.actions
                  and any(c.combat is None and c.effect.stats.get("fame", 0) > 0 for c in e.choices))
    choice = next(c for c in common.choices if c.combat is None and c.effect.stats.get("fame", 0) > 0)
    choice.effect.stats["fame"] = 9
    assert "碰上的事）：一次 +1～+9。" in _fame_section(game)
    # 這一季關掉的 beta 事件（season_one_off）不算：開關開著時改了它也不影響
    for c in on.events["kou_boss"].choices:
        if c.effect.stats.get("fame", 0) > 0:
            c.effect.stats["fame"] = 77
    assert "+77" not in _fame_section(game)


def test_only_events_and_the_first_echo_give_fame_in_the_code():
    """名望的來源只有六條：事件的效果（rules.apply_effect 照內容的 stats 加減）、第一季的首創回饋（Game._deliver_echoes）、
    決戰最有戲的那一搏（Game._file_showdown）、打贏頭目（Game._duel_finish）、奪璽單挑（Game._file_seal，玉璽碎片設計 5.9）、得天命的那一軍（Game._showdown_pay，玉璽二）、擂台賽（Game._arena_finish 的最險一搏、Game._deliver_arena 的每日俸與季末前三名）、決戰陣前擊退龍頭（Game._showdown_pay）、護衛擋下挑戰（Game._deliver_guard_credits）、領地爭奪的分紅與守城功（Game._deliver_conquest，玩法說明 guide_howto._fame_sources 那一句）。程式裡直接寫名望的只有後面這幾條的那幾行；內容裡給名望的效果只在 content/events。多了一條來源，玩法說明「名望」那一節要跟著寫。"""
    writes = []
    # 功能包（tianxia/features/<包>/，開發規範手冊 3.2）也是程式：一起掃，包裡的檔照相對 tianxia/ 的路徑記；核心本體 tianxia/core/
    # 也是（事件檢定搬進 core/event_check.py，dev/core-events-1 審查）
    code = (sorted((ROOT / "tianxia").glob("*.py")) + sorted((ROOT / "tianxia" / "core").glob("*.py"))
            + sorted((ROOT / "tianxia" / "features").glob("*/*.py")))
    label = lambda path: path.relative_to(ROOT / "tianxia").as_posix()  # noqa: E731
    for path in code:
        for line in path.read_text(encoding="utf-8").splitlines():
            if re.search(r"""stats\[\s*["']fame["']\s*\]\s*[+-]?=""", line):
                writes.append((label(path), line.strip()))
    assert writes == []  # 名聲（2026-10-15，設計 3.2）起程式裡加名望一律走 renown.gain，不直接寫
    gains = []
    for path in code:
        for line in path.read_text(encoding="utf-8").splitlines():
            if re.search(r"""renown\.gain\([^)]*["']fame["']""", line):
                gains.append((label(path), line.strip().split("#")[0].strip()))
    assert gains == [
        ("core/combat.py", 'return renown.gain(ctx.state, c, "fame", n)'),  # 立功（名聲 3.1：出陣、挑戰本人、決戰參戰，Game._deed_fame）
        # battle：決戰收場補送搬進決戰包（主動搬六包第 5 批；這三行原本在 engine.py 那一段的中間，字一個沒變）
        ("features/battle/view.py", 'highlight_changes += renown.gain(s, c, "fame", fame)'),  # 決戰最有戲的那一搏與首功
        ("features/battle/view.py", 'changes += renown.gain(s, c, "fame", c.config.seal.mandate.fame)'),  # 得天命的那一軍（玉璽二）
        ("features/battle/view.py", 'changes += renown.gain(s, c, "fame", c.config.battle.generals.slay_fame)'),  # 決戰陣前擊退對面的龍頭（generals）
        # bout：頭目戰與擂台搬進單挑包（全部拆包第 12 批；這四行原本在 engine.py 護衛那一行後面，字一個沒變，路徑換成單挑包、照路徑排在決戰包後面）
        ("features/bout/arena_actions.py", 'record.changes += renown.gain(s, c, "fame", cfg.highlight_fame)'),  # 擂台上成了的最險一搏（arena_finish）
        ("features/bout/arena_actions.py", 'renown.gain(s, c, "fame", fame)'),  # 擂台每天的俸（deliver_arena）
        ("features/bout/arena_actions.py", 'renown.gain(s, c, "fame", fame)'),  # 擂台賽季末前三名（deliver_arena）
        ("features/bout/duel_actions.py", 'record.changes += renown.gain(s, c, "fame", boss.fame)'),  # 打贏頭目（單人頭目戰，content/duels.json；duel_finish）
        # craft：首創回饋搬進煉製包（第二輪第 99 批；這一行原本在 engine.py 的 Game._deliver_echoes，self 換成 ctx，路徑換成煉製包、照路徑排在單挑包後面、宴客前面）
        ("features/craft/actions.py", 'ctx._write(journal.ECHO, lines + renown.gain(ctx.state, ctx.content, "fame", gained))'),  # 首創回饋
        # difang：地方大事收場那一份（湊滿與沒湊滿各一行；Joy 2026-11-26「做」；開關預設關；照路徑排在煉製包後面、宴客前面）
        ("features/difang/actions.py", 'lines += renown.gain(s, ctx.content, "fame", t.fame_done)'),  # 湊滿了（actions._claim，挑謝禮那一下）
        ("features/difang/actions.py", 'lines += renown.gain(ctx.state, ctx.content, "fame", _t(ctx).fame_failed)'),  # 沒湊滿（actions._pay）
        ("features/feast/rules.py", 'out += renown.gain(state, content, "fame", amount)'),  # 宴客散席時最好的那一句敬酒（feasts.deliver；宴客搬進功能包）
        # figure_acts：同步補護衛名望搬進大勢人物包（全部拆包第 31 批）：路徑從 engine.py 換成 features/figure_acts/aid_actions.py（照路徑排在宴客後面、酒肆前面）
        ("features/figure_acts/aid_actions.py", 'out += renown.gain(s, c, "fame", cfg.guard_fame * n)'),  # 護衛替人物擋下挑戰（figure_aid，aid_actions.deliver_guard_credits）
        # seal：奪璽單挑的名望搬進玉璽包（全部拆包第 27 批；這一行原本在 engine.py 的 Game._file_seal，字一個沒變，路徑換成玉璽包、照路徑排在大勢人物包後面、酒肆前面）
        ("features/seal/actions.py", 'changes += renown.gain(s, c, "fame", fame)'),  # 奪璽單挑（玉璽碎片設計 5.9，同一季才給；actions.file_seal）
        # 酒肆搬進功能包（主動搬六包第 10 批）：同兩行，路徑從 engine.py 換成 features/tavern/actions.py（照路徑排在宴客後面）
        ("features/tavern/actions.py", 'return [tavern_rules.TREAT_DONE] + renown.gain(s, c, "fame", cfg.treat_fame)'),  # 酒肆請全店喝酒（tavern_treat）
        ("features/tavern/actions.py", 'record.changes += renown.gain(s, c, "fame", cfg.hit_win_fame)'),  # 酒肆：打退殺手（tavern_hit_fight）
        # territory_acts：領地爭奪的分紅與守城功搬進地盤包（全部拆包第 46 批；這一行原本在 engine.py 的 Game._deliver_conquest，字一個沒變，路徑換成地盤包、照路徑排在酒肆後面；FB-9431）
        ("features/territory_acts/day_actions.py", 'lines += renown.gain(s, c, "fame", pay.fame)'),  # 領地爭奪的分紅與守城功（翻地與爭搶，day_actions.deliver_conquest）
        # yiwen：異聞發掘者走完三步（第 247 批，設計 6.1 discover_fame；開關預設關；照路徑排在地盤包後面）
        ("features/yiwen/actions.py", 'lines = [VERDICT_FAME.format(title=title, answer=answer)] + renown.gain(s, ctx.content, "fame", t.verdict_fame)'),  # 異聞四：定論那條路的開路人（#355）
        ("features/yiwen/actions.py", 'gains += renown.gain(s, ctx.content, "fame", t.discover_fame)'),  # 異聞：首見（actions._finish）
        # zongmen：書院清議（四門獨門玩法第二批，Joy 2026-11-30「四個都做！」；小開關預設關）：上榜與辯輸在本人同步時領、辯贏還回去
        ("features/zongmen/life.py", 'lines += renown.gain(ctx.state, ctx.content, "fame", owed.fame)'),  # 清議上榜 ±、辯輸的發議人反扣（life._claim_owed）
        ("features/zongmen/qingyi.py", 'gained = renown.gain(ctx.state, c, "fame", t.verdict_fame)'),  # 來辯辯贏還回去（qingyi.debate）
    ]
    givers = []

    def scan(node, where):
        if isinstance(node, dict):
            if isinstance(node.get("stats"), dict) and node["stats"].get("fame", 0) > 0:
                givers.append(where)
            for value in node.values():
                scan(value, where)
        elif isinstance(node, list):
            for value in node:
                scan(value, where)

    from tianxia.content import real_files

    for rel, path in real_files().items():
        scan(json.loads(path.read_text(encoding="utf-8")), rel)
    # 頭目的名望寫在 fame 欄位，不是 stats；奇事（一條線）結局的效果跟事件同一套，寫在 storylines.json
    assert givers and all(where.startswith("events/") or where == "storylines.json" for where in givers), sorted(set(givers))


def test_the_first_echo_line_follows_the_config_and_only_in_season_one(on):
    on.config.first_echo.fame_per, on.config.first_echo.cap = 2, 7
    assert "別人照著合出同一門：每多一個人 +2，一門最多算 7 個人。" in _fame_section(_war(on))
    on.config.first_echo.fame_per = 0
    assert "首創的武學或意境" not in _fame_section(_war(on, "乙"))
    beta = real_content()  # 另一份（on 與 real 是同一份，開關已經打開）：開關關著、回饋照預設
    beta.config.auto_open_first_season = True
    assert beta.config.first_echo.fame_per > 0
    assert "首創的武學或意境" not in _fame_section(_war(beta))  # beta 沒有首創回饋（fusion.echo 只在第一季記）


def test_what_fame_is_for_follows_the_content(on):
    game = _war(on)
    bars = sorted(ch.audience_fame for ch in on.characters.values() if ch.deep_interaction and ch.audience_fame > 0)
    lessons = sorted(s.learn.fame for s in on.skills.values() if s.learn is not None and s.learn.fame > 0)
    line = next(x for x in _fame_section(game).splitlines() if "名望拿來" in x)
    k = renown.scale(game.state.world)  # 名聲開著時門檻照這一季的倍數（rules.audience_parts）
    bars, lessons = [int(b * k + 0.5) for b in bars], [int(n * k + 0.5) for n in lessons]
    assert f"門檻最低 {bars[0]}、最高 {bars[-1]}" in line and "輿圖多看一站" not in line
    assert f"有些師父要名望 {lessons[0]} 以上才肯教" in line


def test_joining_and_orders_read_the_config(on):
    on.config.contrib_per_push, on.config.rank2_contrib, on.config.audience_rank_discount = 7, 210, 4
    text = _war(on).howto_text()
    assert "推 1 點戰況記 7）" in text and "到 210 會有人召見" in text and "求見他的門檻就低 4" in text
    assert "攻城、守城、截糧、護糧、打擊" in text


def test_the_three_sides_are_read_from_the_scenario_and_the_rank_content(on):
    on.config.gentry = True  # 有地方豪強的季（第 9 季那種，Config.gentry；2026-11-07 起新開的季拿掉）
    from tianxia import allied, ranks

    section = re.search(r"#### 各陣營有什麼不同\n((?:- .*\n)+)", _war(on).howto_text()).group(1)
    rows = section.splitlines()
    assert len(rows) == len(on.scenario.factions)
    for faction, row in zip(on.scenario.factions, rows):
        assert row.startswith(f"- **{faction.name}**（在{'、'.join(on.locations[i].name for i in faction.join_at)}投靠）")
        titles = [t for t in ranks.TITLES[faction.id] if t]
        cap = allied.CAP_RANK if faction.allies else len(titles)  # 豪強分屬兩軍：最多到第 3 階
        assert f"頭銜從{titles[0]}做到{titles[:cap][-1]}" in row
        assert f"「{on.orders.duties[faction.id].name}」" in row
        for action in on.orders.rank_actions:
            assert (f"第 {action.rank} 階起多「{action.name}」" in row) == (action.faction == faction.id and action.rank <= cap)
    guan, huang, hao = rows
    # FB-112；豪強分屬兩軍：照依附的那一邊推、接那一邊的軍令
    assert "往官軍那一邊推" in guan and "往黃巾那一邊推" in huang and "依附官軍或黃巾軍，照那一邊推戰線、接那一邊的軍令" in hao
    assert "軍令有攻城、守城、截糧、護糧、打擊" in guan
    on.orders.templates = [t for t in on.orders.templates if not (t.side == "guan" and t.kind != "strike")]
    assert "軍令只有打擊" in re.search(r"- \*\*官軍\*\*.*", _war(on, "乙").howto_text()).group(0)


def _fresh(content, name="甲"):
    """新角色、略過序章（站在起點、拿了盤纏）。"""
    from tianxia.sqlite_world import open_world

    game = Game.new(content, name, rng=random.Random(0), world=open_world(), prologue=True)
    game.client = None
    game.skip_tutorial()
    return game


def test_the_howto_entry_is_there_only_in_the_newbie_window(on):
    from tianxia import calendar

    on.config.newbie_real_hours = 0  # 量舊規則的季曆天；照現實時間的見 test_the_howto_entry_follows_the_real_newbie_hours
    on.config.newbie_days = 1  # 氣血加倍那一段（newbie_days）跟體力那一段分開：入口跟的是體力那一段（審查 Minor 3）
    on.config.newbie_stamina_days = 18
    game = _fresh(on)
    assert game.status_data()["howto_entry"] is True
    s = game.state
    window = on.config.newbie_stamina_days * calendar.DAY / calendar.cal_scale(on, s.world)  # 跟體力回復加快同一段（roster.newbie）
    s.player.joined_at = s.world.time - window + 1
    assert game.status_data()["howto_entry"] is True
    s.player.joined_at = s.world.time - window - 1
    assert game.status_data()["howto_entry"] is False


def test_the_howto_entry_follows_the_real_newbie_hours(on):
    on.config.newbie_real_hours = 48
    game = _fresh(on)
    s = game.state
    window = 48 * 3600 * on.config.time_scale
    s.player.joined_at = s.world.time - window + 1
    assert game.status_data()["howto_entry"] is True
    s.player.joined_at = s.world.time - window - 1
    assert game.status_data()["howto_entry"] is False


def test_no_howto_entry_in_the_prologue(prologue_content, world):
    hut = Game.new(prologue_content, "沈浪", rng=random.Random(0), world=world, prologue=True)
    assert hut.status_data()["howto_entry"] is False  # 序章裡師父會說


def test_the_xinde_hint_shows_once_the_next_level_is_affordable(on):
    """FB-100：剛出師、心得 34 的人看不到提示（以前要攢到 50）。現在只看「付得起、做得了」：心得夠練下一成就提示去「修練」。"""
    from tianxia import team

    game = _fresh(on)
    s = game.state
    member = s.player.member
    price = min(team.practice_price(on, member.wugong_level), team.practice_price(on, member.neigong_level))
    s.player.stats["xinde"] = price - 1
    assert game.status_data()["hint"] is None
    s.player.stats["xinde"] = price
    hint = game.status_data()["hint"]
    assert hint and "點上面身上的武學練成" in hint and f"你已攢下 {price} 點心得" in hint
    s.player.stats["xinde"] = 34  # QA 那一輪的心得
    assert "練成" in game.status_data()["hint"]


def test_no_xinde_hint_while_the_season_is_being_prepared(content, world):
    """審查 Minor 1：籌備中練成、合成都被擋（「賽季籌備中，等待管理者開季」），提示不能叫人去按。開了季就回來。"""
    from tianxia import team

    content.config.auto_open_first_season = False
    content.config.admins = ["管理者"]
    game = Game.new(content, "甲", rng=random.Random(1), world=world)
    game.state.player.member.wugong_id = "basic_fist"
    game.state.player.stats["xinde"] = team.practice_price(content, 1) + 10
    assert world.season_phase() == "preparing"
    assert game.practice("武學") == ["（賽季籌備中，等待管理者開季。）"]
    assert game.status_data()["hint"] is None
    Game.new(content, "管理者", rng=random.Random(2), world=world).admin_open_season(now=0.0)
    game.sync(10.0)
    assert game.status_data()["hint"]


def test_the_xinde_hint_points_to_the_forge_when_only_a_forge_is_doable(on):
    game = _fresh(on)
    s, cfg = game.state, on.config
    s.player.member.wugong_level = s.player.member.neigong_level = 10  # 兩門都練滿了：沒得練成
    s.player.stats["xinde"] = cfg.merge_xinde
    s.player.insights = ["feng"]
    assert game.status_data()["hint"] is None  # 武學重構（10/21）：煉丹爐只合意境＋意境，只有一個意境合不了
    s.player.insights = ["feng", "huo"]
    hint = game.status_data()["hint"]
    assert hint and "去「煉製」" in hint and "修練" not in hint
    s.player.stats["xinde"] = cfg.merge_xinde - 1
    assert game.status_data()["hint"] is None  # 付不起一爐：不提
    s.player.stats["xinde"] = cfg.merge_xinde
    s.player.stamina = 0
    assert game.status_data()["hint"] is None  # 付不起體力：做不了


# ── 三、有所感的卡：意境是什麼、做法跟此地的關係，不洩漏哪一個是對的 ─────────────────────


METHODS = (("柔", "看水"), ("剛", "打水"), ("快", "追風"), ("慢", "靜坐"))


def _feeling(game, methods=METHODS, prologue=False, seed=0):
    from tianxia.features.sense import sensing
    from tianxia.models import InsightScene, SenseMethod

    scene = InsightScene(
        id="lake_view", title="湖光", text="湖水拍岸。", locations=["lake"], prologue=prologue,
        methods=[SenseMethod(attribute=a, text=t) for a, t in methods],
    )
    game.content.insight_scenes = {scene.id: scene}
    game.state.player.location = "lake"
    game.state.player.sensing = None
    sensing.start(game.state, game.content, scene, random.Random(seed))
    return scene


def insights_pool(game):
    """這一處悟得到的意境的屬性（判斷做法對錯的那一份）。"""
    from tianxia import insights

    return insights.pool_attributes(game.content.locations[game.state.player.location], game.content)


def _card(game):
    ids = [o.id for o in game.options(odds=False)]
    return game.scene_text(), game.method_help(ids), [(o.id, o.label) for o in game.options(odds=False)]


def test_the_feeling_card_says_what_an_insight_is_and_frames_the_methods(game):
    from tianxia.features.sense import sensing

    scene = _feeling(game)
    text, help_, _ = _card(game)
    assert "**有所感・湖光**（湖畔）" in text  # 地形寫在標題同一行
    assert help_["lines"] == [sensing.FRAMING.format(kinds="剛、柔、快、慢"), sensing.INSIGHT_LINE]
    # 審查 Minor 5：一處悟得到兩種（湖邊：水、風）的時候，對的做法有兩個：不能說「那一種」
    assert len(insights_pool(game)) == 2 and "那一種" not in sensing.FRAMING and "合得上的" in sensing.FRAMING
    assert "意境" in help_["lines"][1] and "合成" in help_["lines"][1] and "修練" in help_["lines"][1]
    # 審查 I1：每個做法不標心意（輿圖「這裡能悟」加上鈕上的心意，卡就成了查表）；鈕上照舊 1～4，卡上的字也不寫哪一個做法是哪一種
    assert "tags" not in help_
    for method in scene.methods:
        assert f"{method.attribute}・{method.text}" not in text and f"（{method.attribute}）{method.text}" not in text


def test_the_kind_labels_come_back_with_one_switch(game, monkeypatch):
    """企劃者要恢復鈕上的心意：sensing.SHOW_KINDS 改 True（一行），伺服器就照做法給 tags，網頁照它畫。"""
    from tianxia.features.sense import sensing

    monkeypatch.setattr(sensing, "SHOW_KINDS", True)
    scene = _feeling(game)
    _, help_, _ = _card(game)
    order = game.state.player.sensing.order
    assert help_["tags"] == {f"sense:{i}": scene.methods[j].attribute for i, j in enumerate(order)}


def test_the_feeling_hint_is_the_same_whichever_method_is_right(game):
    """選對選錯只看這一處悟得到什麼（insights.pool_attributes）：換成別的做法才是對的，卡上的字、鈕上的心意、做法底下的小字一個都不變。
    做法照內容寫的順序常把對的那一個寫在最前面：心意照固定的順序列，內容換了順序也一樣。"""
    from tianxia import insights

    lake = game.content.locations["lake"]
    lake.insights = ["shui"]  # 只有柔是對的
    _feeling(game)
    soft = _card(game)
    assert insights.pool_attributes(lake, game.content) == {"柔"}
    lake.insights = ["huo"]  # 換成只有剛是對的
    _feeling(game)
    assert insights.pool_attributes(lake, game.content) == {"剛"} and _card(game) == soft
    _feeling(game, methods=METHODS[1:] + METHODS[:1])  # 內容把剛寫在最前面（同一副洗牌）
    text, help_, _ = _card(game)
    assert text == soft[0] and help_["lines"] == soft[1]["lines"]


def test_no_method_help_in_the_hut_or_while_drawing(game):
    from tianxia.features.sense import sensing

    _feeling(game)
    game.state.player.sensing.stage, game.state.player.sensing.method = "draw", "柔"
    text, help_, _ = _card(game)
    assert help_ is None and "（湖畔）" in text  # 畫的那一步：做法已經選了，不再畫提示（地形照寫）
    assert sensing.method_help(game.state, game.content) is None  # 不只是選單上沒有做法：規則本身就只在選做法那一步給
    _feeling(game, prologue=True)  # 序章草廬：四個做法都對，卡照舊
    text, help_, _ = _card(game)
    assert help_ is None and "（湖畔）" not in text


def test_no_method_help_when_the_methods_are_not_on_the_menu(game):
    """戰場蓋過了畫面（選單是戰鬥選項）：做法不在選單上，就不給提示。"""
    _feeling(game)
    assert game.method_help(["battle:act:0"]) is None


# ── 四、潁川附近打得贏的遊歷（內容）：潁水河畔的河灘潑皮、偷網賊 ─────────────────────────────

RIVER = "yingshui"
NEW_SQUADS = ("hetan_popi", "touwang_zei")
WINNABLE = ("穩勝", "有把握")  # 「有勝算」：team.ODDS 沒有這個詞，取有把握（勝率 65% 以上）或更好


def _graduate(content, seed):
    """走完序章的新角色（假人、整季機器人走的同一條路：Game.new(graduated=True)），站在起點。"""
    from tianxia.sqlite_world import open_world

    world = open_world()
    if not world.get_season().storyline:
        world.seed_first_season(content)
    world.open_season(content, now=0.0)
    game = Game.new(content, f"出師{seed}", rng=random.Random(seed), world=world, graduated=True)
    game.client = None
    return game


@pytest.mark.parametrize("profile", [None])
def test_a_fresh_character_can_win_by_the_yingshui(profile):
    """FB-100：剛出師的人在潁川一帶找不到打得贏的仗（長社、黃巾別部營寨都是必敗，潁川郊野難分勝負）。
    潁水河畔的兩路對手：略過序章與走完序章的新角色，勝算都是有把握以上，遊歷鈕上寫的也是。
    鈕是舊遊歷的（出陣開著時散人沒有出陣鈕，新角色的仗在探索裡碰上），所以關掉出陣；勝算那一半兩種規則都一樣。"""
    content = classic_rules(real_content(profile))
    content.config.auto_open_first_season = True
    for game in [_fresh(content), *(_graduate(content, seed) for seed in (1, 2, 3))]:
        game.state.player.location = RIVER
        for sid in NEW_SQUADS:
            assert game.odds(sid) in WINNABLE, (game.state.player.name, sid, game.odds(sid))
        train = next(o for o in game.options() if o.id == "act:train")
        assert train.enabled and train.label.split("・")[-1].rstrip("）") in WINNABLE, train.label


def test_the_river_squads_sit_within_two_stops_of_the_start(on):
    from collections import deque

    start = on.scenario.start_location
    assert start == "yingchuan"
    dist, todo = {start: 0}, deque([start])
    while todo:
        here = todo.popleft()
        for there in on.locations[here].connections:
            if str(there) not in dist:
                dist[str(there)] = dist[here] + 1
                todo.append(str(there))
    assert dist[RIVER] <= 2
    assert set(NEW_SQUADS) <= set(on.locations[RIVER].enemies)


def test_every_side_fights_the_river_squads(on):
    """不屬於任何陣營：誰遇上都是真的打（不會變成某一邊的零風險操練），散人與三邊的人一樣是勝算有把握的仗。"""
    game = _war(on)
    for faction in [None, *(f.id for f in on.scenario.factions)]:
        game.state.player.faction = faction
        assert not any(game._drills_with(on.squads[sid]) for sid in NEW_SQUADS)
    for sid in NEW_SQUADS:
        assert on.squads[sid].faction is None and on.squads[sid].desc


def test_the_river_squad_names_pass_the_name_rules(on):
    from tianxia import naming

    for sid in NEW_SQUADS:
        assert naming.name_problem(on.squads[sid].name, on) is None


def test_the_big_camp_opponents_stay_as_they_were(on):
    """給有經驗的人打的營寨對手不動（brief）：黃巾別部營寨、長社照舊。"""
    assert on.locations["huangjin_camp"].enemies == ["shuikou", "toumu"]
    assert on.locations["changshe"].enemies == ["louluo", "shuikou"]
    assert (on.squads["shuikou"].difficulty, on.squads["toumu"].difficulty, on.squads["louluo"].difficulty) == (35, 70, 15)


# ── 五、FB-101：行動列底下兩處小字 ─────────────────────────────


def _notes(game):
    return game.action_notes([o.id for o in game.options(odds=False)])


def test_the_drill_line_does_not_say_drill_again(on):
    """投靠黃巾之後在黃巾別部營寨：遊歷那一格本身寫「操練」，底下那一行不再開頭寫一次（以前是「操練　操練不冒險：…」）。
    操練是舊遊歷的（出陣開著時這裡是出陣・守）；`on` 沒有地盤（conftest.no_territory），再關掉出陣。"""
    game = _war(classic_rules(on))
    game.state.player.faction = "huang"
    game.state.player.location = "huangjin_camp"
    train = next(o for o in game.options(odds=False) if o.id == "act:train")
    assert train.label.startswith("操練（")
    line = _notes(game)["act:train"]
    assert line.startswith("不冒險：") and "操練" not in line


def test_one_branch_left_is_not_mostly(on):
    """只剩一支走得了（例：潁川選錯了做法，悟意境那一支到換日都沒了）：不寫「多半」，寫「會」。正式內容每一處都照這條。"""
    from tianxia.rules import game_day

    classic_rules(on)  # 測的是照比例自動抽的舊探索那一行（出陣探索與地盤之前）
    game = _war(on)
    s = game.state
    s.player.sense_misses[s.player.location] = game_day(on, s.world)
    line = _notes(game)["act:explore"]
    assert line.startswith("這裡會碰上事件") and "多半" not in line
    for loc in on.locations.values():
        s.player.location = loc.id
        weights = [w for w in game._explore_weights(loc) if w[1] > 0]
        note = _notes(game).get("act:explore")
        if note is not None and len(weights) == 1:
            assert "多半" not in note and note.startswith("這裡會"), (loc.id, note)
        if note is not None and len(weights) > 1:
            assert "這裡會" not in note, (loc.id, note)
