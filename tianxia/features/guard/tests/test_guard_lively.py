"""親衛隊長互動有人味（Config.guard.lively；Joy 2026-12-15「機械式的選項跟回應 超級沒感覺」，選「一到四都做」）。
測試內容、開關打開、沒有模型（假的 client 只回寫死的 JSON）。"""
from __future__ import annotations

import pytest

from tianxia.features.guard import actions, rules, texts
from tianxia.state import BattleRecord, GuardEntry


@pytest.fixture
def kid(game):
    t = game.content.config.guard
    t.enabled = t.lively = True
    game.state.player.member.level = t.meet_level
    game.client = None
    game.sync(game.now)
    actions.meet_on_explore(game, game.state.player.location)
    for oid in ("guard:save", "guard:adopt:女"):
        game.choose(oid)
    return game


@pytest.fixture
def sworn(kid):
    t = kid.content.config.guard
    kid.state.player.guard.phase = 3
    kid.state.player.stats["silver"] = 500
    kid.choose("guard:study")
    kid.choose("guard:school:gensui")
    b = kid.state.player.guard
    b.letters = t.letters
    kid.sync(b.study_until + 1)
    for _ in range(2):
        kid.choose("guard:open")
        kid.choose("guard:pick:0")
    assert b.stage == "sworn"
    return kid


def test_each_event_opens_a_different_way(kid):
    """一件換一種起頭：前後兩件不同一種，一輪下來每一種都輪得到。"""
    b = kid.state.player.guard
    keys = texts.FORMS["kid_home"]
    got = [rules.pick_form(b, "home", n) for n in range(1, 4 * len(keys))]
    assert all(x != y for x, y in zip(got, got[1:]))
    assert set(got) == set(keys)
    assert rules.pick_form(b, "letter", 3) == ""


def test_grown_up_he_gets_grown_up_things(sworn):
    b, t = sworn.state.player.guard, sworn.content.config.guard
    ev = rules.fixed_event(t, b, "home", 1, "x")
    assert ev.fixed in {e["id"] for e in texts.GROWN_HOME}
    assert "{title}" not in ev.text
    assert rules.form_group(b, "home") == "grown_home" and rules.form_group(b, "road") == "grown_road"


def test_the_three_ways_are_not_always_kind_cold_cruel(kid):
    """固定事件的三個做法照名號與流水號打亂：好的那一個不會永遠排第一。"""
    b, t = kid.state.player.guard, kid.content.config.guard
    firsts = set()
    for seq in range(12):
        b.seq = seq
        ev = rules.fixed_event(t, b, "home", 1, "x")
        firsts.add(max(range(3), key=lambda i: ev.choices[i].qing))
    assert len(firsts) > 1


def test_the_same_memory_is_not_written_twice(kid):
    b, t = kid.state.player.guard, kid.content.config.guard
    assert rules.same_memo("你懂我的辛苦。", "你總是懂我的辛苦")
    assert not rules.same_memo("你陪我放紙鳶。", "你教我寫名字。")
    n = len(b.log)
    for memo in ("你懂我的辛苦。", "你總是懂我的辛苦", "你懂我的辛苦"):
        rules.apply(t, b, rules.GuardChoice(label="x", reaction="y", memo=memo, qing=1), 1, "")
    assert len(b.log) == n + 1
    b.log += [GuardEntry(day=1, text=x) for x in ("你懂我肩上的重擔。", "你懂我肩膀上的重擔", "你陪我放紙鳶。")]
    memos = rules.fresh_memos(b.log, 10)
    assert sum(1 for m in memos if "重擔" in m) == 1 and memos[-1] == "你陪我放紙鳶。"


def test_tidy_speaks_to_you(kid):
    req = actions._request(kid, kid.state.player.guard, "home", 9)
    who = kid.state.player.name
    assert rules.tidy(f"{who}笑著拍了拍她，收養人也笑了。", req) == "你笑著拍了拍她，你也笑了。"
    assert rules.tidy(f"人家都叫你「{who}」", req) == f"人家都叫你「{who}」"


class _Client:
    """假的模型：記下提示，回一件寫死的事（好的那個做法排第一，看引擎打亂）。"""

    def __init__(self, master):
        self.messages = None
        self.master = master

    def chat_structured(self, messages, model, **kw):
        self.messages = messages
        return model.model_validate({
            "text": f"她把一根草編的螞蚱塞進{self.master}手裡：「給你的，不准笑。」",
            "choices": [
                {"label": "「編得真像，教我？」", "reaction": "她愣了一下，坐下來一根一根教你。", "memo": "你要我教你編螞蚱。", "qing": 2, "tags": ["巧"]},
                {"label": "收進懷裡，點點頭", "reaction": "她轉身跑了，跑到門口又回頭看了一眼。", "memo": "你把草螞蚱收進懷裡。", "qing": 1, "tags": ["仁"]},
                {"label": "「有空編這個，不如去劈柴。」", "reaction": "她把手縮回去：「知道了。」", "memo": "你叫我去劈柴。", "qing": -1, "tags": ["耕"]},
            ]})


def test_the_model_is_told_who_you_are_and_what_you_did(kid):
    s, b, t = kid.state, kid.state.player.guard, kid.content.config.guard
    s.battles.insert(0, BattleRecord(id=99, time=s.world.time, location="潁川", kind="wild", opponent="河灘潑皮", ours=[], tier="落敗",
                                     our_power=1, difficulty=1))
    req = actions._request(kid, b, "home", 7)
    assert req.lively and req.form in texts.FORMS["kid_home"]
    assert any(s.player.name in x for x in req.you)
    assert any("河灘潑皮" in x and "落敗" in x for x in req.today)
    client = _Client(s.player.name)
    ev = rules.write_event(client, req, t)
    prompt = client.messages[1]["content"]
    assert texts.FORMS["kid_home"][req.form] in prompt and "河灘潑皮" in prompt
    assert "第一個溫和善待" not in prompt
    assert s.player.name not in ev.text and "給你的" in ev.text
    assert sorted(c.qing for c in ev.choices) == [-1, 1, 2]


def test_he_chimes_in_after_a_fight(sworn):
    s, b, t = sworn.state, sworn.state.player.guard, sworn.content.config.guard
    t.fight_line_chance = 1.0
    t.fight_meme = 0.0
    b.qing = 15
    sworn.sync(sworn.now)
    s.battles.insert(0, BattleRecord(id=500, time=s.world.time, location="潁川", kind="wild", opponent="河灘潑皮", ours=[], tier="大勝",
                                     our_power=1, difficulty=1))
    lines = actions._fight_line(sworn, b)
    assert len(lines) == 1 and lines[0] in {rules.fill(x, b) for x in texts.FIGHT_LINES["warm"]["win"]}
    assert actions._fight_line(sworn, b) == []  # 同一場不說第二次
    sworn.sync(sworn.now)
    s.battles.insert(0, BattleRecord(id=501, time=s.world.time, location="潁川", kind="raid", opponent="某人", ours=[], tier="大勝",
                                     our_power=1, difficulty=1))
    assert actions._fight_line(sworn, b) == []  # 截殺有自己那一句
    b.along = False
    sworn.sync(sworn.now)
    s.battles.insert(0, BattleRecord(id=502, time=s.world.time, location="潁川", kind="wild", opponent="某人", ours=[], tier="落敗",
                                     our_power=1, difficulty=1))
    assert actions._fight_line(sworn, b) == []  # 留在住處的不說


def test_the_kid_talks_like_a_kid(kid):
    b, t = kid.state.player.guard, kid.content.config.guard
    t.fight_line_chance, t.fight_meme = 1.0, 0.0
    b.qing = 3
    line = rules.fight_line(t, b, "落敗", "a")
    assert line in {rules.fill(x, b) for x in texts.FIGHT_LINES["kid"]["lose"]}
    t.fight_line_chance = 0.0
    assert rules.fight_line(t, b, "落敗", "a") == ""


def test_tidy_fixes_what_the_host_model_wrote(kid):
    """主機 gemma4:12b 12/15 實測看到的：半形標點與引號、簡體、「妳」叫你、夾韓文、做法太長斷在半句。"""
    req = actions._request(kid, kid.state.player.guard, "home", 9)
    req = rules.EventRequest(**{**req.__dict__, "master_sex": "男"})
    assert rules.tidy('"別動彈," 她低聲喝了一句, "交給我."', req) == "「別動彈，」她低聲喝了一句，「交給我。」"
    assert rules.tidy("先把这里交给我요", req) == "先把這裡交給我"
    assert rules.tidy("就按妳說的去做吧.", req) == "就按你說的去做吧。"
    assert rules.short_label("「既然你知道這些消息，這麼敏感才敢告訴我，也好過無端惹事吧」") == "「既然你知道這些消息，這麼敏感才敢告訴我」"


def test_stray_english_is_put_back_into_chinese(kid):
    req = actions._request(kid, kid.state.player.guard, "home", 9)
    assert rules.tidy("she 回頭看你，ng 笑了。", req) == "她回頭看你，笑了。"


def test_other_scripts_and_tangled_quotes(kid):
    req = actions._request(kid, kid.state.player.guard, "home", 9)
    assert rules.tidy("遞ей一塊乾糧，掩ي傷口", req) == "遞一塊乾糧，掩傷口"
    assert rules.tidy('「既然是該報的恩情，「我也去陪你一道。」"', req) == "「既然是該報的恩情，我也去陪你一道。」"
