"""探索時結識大勢人物（Joy 2026-12-04「參考三國無雙起源，跟三國武將一個小事件建立初始認識跟連結，後面才能互動」）：
這一處站著還沒結識的人物、他有結識的場面（content/events/meet.json），照 Config.jianfa.meet_chance 擲中了這一趟就是那個場面；
結識了求見不看名望（rules.can_meet），同一位不再端。"""
from __future__ import annotations

from jianfa_kit import jianfa_game, ready

from conftest import real_content
from tianxia import precise, rules
from tianxia.core.option import IDLE_MARK
from tianxia.features.explore import explore_actions


def _meets(c):
    return [e for e in c.events.values() if explore_actions.MEET_TAG in e.tags]


def test_every_meet_scene_meets_a_figure_once_and_stays_out_of_the_pools():
    c = real_content("week7")
    scenes = _meets(c)
    figures = {f.character for f in c.figures.values() if f.character}
    met = set()
    for e in scenes:
        who = precise.meets(e)
        assert len(who) == 1 and who <= figures, e.id
        cid = next(iter(who))
        assert e.actions == [] and e.locations == [], e.id  # 不進探索、交友的池子：人物在哪才由探索包端
        assert f"{precise.MEET_FLAG}{cid}" in e.condition.flags_none, e.id  # 結識過就不再端
        assert any(not ch.effect.flags_add for ch in e.choices), e.id  # 有一條路是不結識、走開
        met.add(cid)
    assert len(met) == len(scenes)  # 一位一則
    assert c.config.jianfa.meet_chance > 0  # week7 打開


def test_exploring_where_the_figure_stands_meets_him_and_opens_the_audience():
    game = ready(jianfa_game("week7"), side="guan", loc="huangjin_camp", level=10)
    game.content.config.jianfa.meet_chance = 1.0
    s, p = game.state, game.state.player
    assert "bocai" in game._figures_here()
    p.stats["fame"] = 0
    assert not rules.can_meet(s, game.content, "bocai")
    p.stamina = 100
    game.choose(IDLE_MARK)
    assert s.pending_event == "meet_bocai"
    face = explore_actions.meet_face(game)  # 卡上畫他的像與「他是誰」
    assert face["name"] == "波才" and face["src"] == "/static/img/figures/full/bocai.webp" and "潁川" in face["who"]
    game.choose("choice:0")
    assert f"{precise.MEET_FLAG}bocai" in p.flags and rules.can_meet(s, game.content, "bocai")
    assert explore_actions.meet_here(game, game.content.locations["huangjin_camp"]) is None  # 結識過了，不再端
    assert explore_actions.meet_face(game) is None  # 選完了，不是結識場面


def test_every_meet_scene_has_a_face_and_a_line_on_who_he_is():
    c = real_content("week7")
    for e in _meets(c):
        (cid,) = precise.meets(e)
        intro = explore_actions.FIGURE_INTROS.get(cid, {})
        assert intro.get("role") and intro.get("who"), cid
        assert (explore_actions.ROOT / "web" / "img" / "figures" / "full" / f"{cid}.webp").is_file(), cid
