"""跑真正的 content/ 內容（黃巾之亂・三國重皮），不是 tests/fixtures/content 的測試夾具。

跟本機 Ollama 有關的路徑（companion_agent.py 的深度對話、定期記憶梳理）一律 monkeypatch
掉：這裡要驗證的是內容本身的結構完整性與遊戲規則，不是要連真正的模型（會慢、會不穩定，
也會讓 CI 環境在沒裝 Ollama 時整個掛掉）。
"""
from __future__ import annotations

import functools
import html
import math
import random
import re
from collections import deque
from pathlib import Path
from unittest import mock

import pytest

from conftest import real_content
from tianxia import calendar
from tianxia.features.companions import companion_agent
from tianxia import insight_fx, prologue, team
from tianxia.rules import audience_hint
from tianxia.atlas import region_of
from tianxia.bot import play_season
from tianxia.content import load_content
from tianxia.engine import Game
from tianxia.features.map.mapart import BANNER_BOX, FRAME_INSIDE
from tianxia.features.map.mapview import CURRENT_RING, NODE_SIZE, render_map, render_minimap, text_width
from tianxia.ollama_client import OllamaClient
from tianxia.team import fight
from test_bounties import _batch  # 第 224 批：懸賞每週一批那條併進整季 [1]，每週上限照它算

CONTENT_DIR = Path(__file__).parents[2] / "content"

FAKE_TURN = companion_agent.CompanionTurn(
    narrative="他微微頷首，若有所思。", options=["繼續交談", "就此告辭"], option_tags=["尋常寒暄", "尋常寒暄"],
)
FAKE_CONSOLIDATION = companion_agent.MemoryConsolidation(
    relationship_summary="彼此的關係穩定發展。",
)


def _fake_chat_structured(self, messages, response_model, **kwargs):
    """companion_agent 兩條會連 Ollama 的路徑（單輪對話生成、定期記憶梳理）共用的假回應，
    依 response_model 分流回傳合理的樣板值，讓 play_season 快速、確定地跑完。"""
    if response_model is companion_agent.CompanionTurn:
        return FAKE_TURN
    if response_model is companion_agent.MemoryConsolidation:
        return FAKE_CONSOLIDATION
    return response_model()


def _fake_chat_text(self, messages, **kwargs):
    """flavor.py 的裝飾句潤色（重遊地點/重複事件/江湖大事）也會連真正的 Ollama，同樣要假掉，
    不然整季模擬每次重遊/重複觸發都會多一次真的網路呼叫，把測試拖到以分鐘計。"""
    return "（測試用潤色句）"


@pytest.fixture(autouse=True)
def no_real_ollama():
    with mock.patch.object(OllamaClient, "chat_structured", _fake_chat_structured), \
         mock.patch.object(OllamaClient, "chat_text", _fake_chat_text):
        yield


@pytest.fixture(scope="module")
def content():
    c = real_content()
    c.config.auto_open_first_season = True  # 這個檔案測的是開打後的內容；正式設定另有一個測試檢查
    return c


# ── 內容結構完整性 ────────────────────────────────────────


@pytest.mark.smoke
def test_real_content_loads():
    c = real_content()
    assert 30 <= len([loc for loc in c.locations.values() if not loc.prologue_only]) <= 42  # 序章的草廬不算；四十處之外多一處官軍大營（FB-184）與綠林山寨（名聲 5.1）
    assert {t.id for t in c.scenario.trends} == {"huangjin", "yuxi", "yingru", "nanyang", "jizhou"}  # 割據 2026-10-31 拿掉


def test_the_season_one_switch_stays_off_until_the_condensed_build_ships():
    """濃縮版做到一半時 main 也會換上試玩伺服器：開關關著、季長照舊，正在跑的那一季才不會被提早收掉或套上半套規則。"""
    config = real_content().config
    assert config.season_one is False
    assert config.season_days == 14


@pytest.mark.smoke
def test_real_content_waits_for_the_admin_to_open_the_season():
    assert real_content().config.auto_open_first_season is False


def test_travel_settings_follow_the_map_design(content):
    cfg = content.config
    assert cfg.stamina_regen_seconds == 180 and cfg.rest_regen_multiplier == 2
    assert cfg.road_factor == {"官道": 0.8, "路": 1.0, "山路": 1.5}
    assert (cfg.hurry_stamina_per_minute, cfg.dash_stamina_per_minute) == (1, 2)
    assert cfg.travel_minutes_per_unit > 0  # 跟著地圖座標走（第二步重畫地圖時 PM 會改），這裡不寫死


def test_the_road_sights_are_the_thirty_written_for_season_one(content):
    """路上見聞的內容稿（2026-10-03-第一季陣營內容-路上見聞.md 第二節）：30 則，心得 23、銀兩 4、素材 3。"""
    sights = content.road_sights
    assert len(sights) == 30 and all(sight_id.startswith("sight_") for sight_id in sights)
    effects = [sight.effect for sight in sights.values()]
    assert sum("xinde" in e.stats for e in effects) == 23
    assert sum("silver" in e.stats for e in effects) == 4
    assert sum(bool(e.materials) for e in effects) == 3
    assert content.config.road_sight_chance == 0.3  # 三成：正式內容用預設值


def test_the_mentor_explains_travel_and_sitting_down(content):
    """步行、疾行與體力現在由師父講（趕路 2026-10-12 拿掉了，不再提）：出師那一步（第 11 步）講走法與體力，體力見底那一步（第 7 步）講體力怎麼回來
    （打坐 2026-10-12 拿掉了：講時辰與一天能服幾顆回體丹，這一步只教一下調息）。"""
    texts = {step.id: step.text for step in content.tutorial.steps}
    assert all(word in texts["p11_farewell"] for word in ("步行", "疾行", "體力")) and "趕路" not in texts["p11_farewell"]
    # 新手引導重做（2026-10-22）：體力見底那一步改成服一顆回體丹（調息出了草廬就沒有）
    assert all(word in texts["p7_pill"] for word in ("回體丹", "丹", "五顆")) and "打坐" not in texts["p7_pill"] and "調息" not in texts["p7_pill"]


INSIGHT_OF = {"快": "feng", "慢": "shan", "柔": "shui", "剛": "huo"}  # 草廬四景的四個做法（有所感）各悟到哪一個基本意境
# 武學重構：師門配方（穿林腿、坐山拳……）拿掉了，序章改成把悟到的意境裝進基礎拳腳的槽、再揣摩到二重


def _walk_the_hut(game, ambush="choice:0", attribute="快", luck=None):
    """照正式內容把草廬走到熔蠻牛拳（剛走完前十步、還站在草廬）：遇險、拜師、看修練頁、草廬四景挑一個做法（attribute）去悟、
    把意境裝進基礎拳腳、練到第三成、揣摩到二重、調息、雪恥、配點、熔蠻牛拳（武學重構之後的序章）。每一步都要真的往前走。
    luck：戰場運氣固定成最好（0.99）或最壞（0.0）——雪恥那一場照樣要是險勝（設計 3.2「必定險勝」）。回傳裝了意境的那一門。"""
    from tianxia import prologue
    from tianxia.features.sense import sensing

    content, p = game.content, game.state.player
    game.world.open_season(content, now=0.0)
    assert p.location == "mentor_hut" and game.state.pending_event == "prologue_ambush"
    for option in (ambush, "choice:0"):  # 遇險（三選一）、拜師
        game.choose(option)
    assert p.tutorial_step == 1
    game.view_tab("practice")
    game.choose("act:explore")
    got = sensing.current(game.state, content)
    assert got[1].id == "prologue_hut"
    order = [got[1].methods[j].attribute for j in got[0].order]
    game.choose(f"sense:{order.index(attribute)}")  # 四景挑一個做法
    game.choose(sensing.LET_GO)
    insight = INSIGHT_OF[attribute]
    assert insight in p.insights and p.tutorial_step == 3
    game.slot_insight("jichu_quanjiao", insight)  # 修練頁：裝進基礎拳腳的槽
    assert p.tutorial_step == 4
    art = prologue.slotted_arts(game.state, content, game.world)[0]
    game.practice("武學")
    game.practice("武學")
    assert p.tutorial_step == 5
    assert f"{insight}~2" in p.insights  # 練到第三成那一下師父多給一份（意境效果池：揣摩要同一種的兩份）
    game.forge(None, [insight, f"{insight}~2"], proposed=(None, ""))  # 揣摩：同一種意境的兩份揉成一份，到二重
    assert p.tutorial_step == 6
    game.take_stamina_pill()  # 體力見底：服一顆回體丹（新手引導重做，以前是調息）
    if luck is not None:
        from conftest import FixedRandom

        game.rng = FixedRandom(luck)
    game.choose("act:train")
    from tianxia import attrset

    if attrset.on(content, game.state.world):  # 五項屬性的季：升一級沒有點可配，這一步是挑成長配比
        step = content.tutorial.steps[p.tutorial_step]
        assert game.guide_box()["text"] == step.text_v2 and game.guide_box()["line"] == step.line_v2
        game.pick_growth("warrior")
    else:
        game.allocate_stat("str")
    game.melt_art("manniu_quan")
    assert p.tutorial_step == 10
    return art


def _walk_the_real_prologue(game, **kwargs):
    """照正式內容把序章走完：草廬走到熔蠻牛拳（_walk_the_hut），再出師抵達潁川。回傳合成出來的那一門。"""
    art = _walk_the_hut(game, **kwargs)
    game.choose("move:yingchuan")
    game.advance(game.state.player.journey.arrive_at[-1] - game.state.world.time)
    return art


def test_the_real_prologue_walks_to_yingchuan(content, world):
    """新手引導計畫一 Task 7：用正式內容把序章走一遍，出師抵達潁川：草廬從輿圖上消失，盤纏照第 11 步給。"""
    from tianxia import atlas

    game = Game.new(content, "新人", rng=random.Random(0), world=world, prologue=True)
    p = game.state.player
    silver = p.stats["silver"]
    art = _walk_the_real_prologue(game)
    assert art.id == "jichu_quanjiao" and p.art_slots["jichu_quanjiao"][0] == "feng"
    assert insight_fx.strength(game.state, "feng") == 2 and "feng~2" not in p.insights  # 兩份揣摩成一份
    assert p.location == "yingchuan" and p.tutorial_step == content.tutorial.prologue_steps == 11
    assert p.stats["silver"] == silver + 30  # 序章裡銀兩只有出師的盤纏會動
    # 心得的帳：20 → 裝意境不花 → 練到第三成 −6 → 揣摩 −5 → 熔蠻牛拳 +16 → 25（練成每成 2N，企劃者 2026-10-07 方案 A；熔煉退八成跟著翻倍）
    assert p.stamina == content.config.stamina_max and p.stats["xinde"] == content.config.start_stats["xinde"] + 5
    assert atlas.views(game.state, content)["mentor_hut"] == "hidden"
    assert any(content.tutorial.leave_text in line for e in game.state.journal for line in e.lines)


@pytest.mark.parametrize("ambush, first_words", [
    ("choice:0", "拿身子去擋柴刀"), ("choice:1", "抄根扁擔就敢往上衝"), ("choice:2", "喊一嗓子『官兵來了』"),
])
@pytest.mark.parametrize("attribute", ["快", "慢", "柔", "剛"])
def test_every_way_through_the_real_hut_reaches_yingchuan_with_the_insight_slotted(content, world, ambush, first_words, attribute):
    """遇險的三個選項各接到自己的拜師那一則（師父醒來的第一句照選項換）、草廬四景的四個做法各悟一個意境、各裝進基礎拳腳、揣摩到二重；
    十二條路都走得到潁川。（我們原本寫的四景是四個事件選項；現在是 joy 的有所感，四個做法對應同樣四個意境。武學重構之後沒有師門功夫。）"""
    peek = Game.new(content, "偷看", rng=random.Random(0), world=world, prologue=True)
    peek.world.open_season(content, now=0.0)
    peek.choose(ambush)
    assert first_words in peek.scene_text()  # 拜師那一則開頭的評語照剛才選的那一個
    game = Game.new(content, "新人", rng=random.Random(0), world=world, prologue=True)
    art = _walk_the_real_prologue(game, ambush=ambush, attribute=attribute)
    insight = INSIGHT_OF[attribute]
    p = game.state.player
    assert art.id == "jichu_quanjiao" and p.art_slots["jichu_quanjiao"] == [insight, None]
    assert insight_fx.strength(game.state, insight) == 2
    assert game.state.player.location == "yingchuan" and game.state.player.tutorial_step == content.tutorial.prologue_steps


def _looks(game) -> dict:
    """別人一眼看得到的樣子（同 test_prologue._look）：等級、兩個欄位與功法庫每一門的（品質, 第幾成）、銀兩、位置、體力、步數、內傷。"""
    from tianxia import library

    s, c, w = game.state, game.content, game.world
    p, m = s.player, s.player.member

    def art(art_id, level):
        return None if art_id is None else (team.player_art(s, c, w, art_id).quality, level)

    return {
        "level": m.level, "wugong": art(m.wugong_id, m.wugong_level), "neigong": art(m.neigong_id, m.neigong_level),
        "library": sorted((team.player_art(s, c, w, a).quality, library.level_of(s, a)) for a in p.arts),
        "silver": p.stats["silver"], "location": p.location, "stamina": p.stamina, "step": p.tutorial_step,
        "hurt": m.injury > 0,
    }


def test_bots_and_scripts_skip_the_real_prologue_and_look_like_graduates(content, world):
    """新手引導計畫一的 Global Constraints：伺服器假人、整季機器人（Game.new(graduated=True)）與腳本建的角色（Game.new 預設）
    不進草廬；假人出來的樣子跟走完正式序章的真人一樣（等級 2、基礎拳腳練到第三成、槽裡裝了一個二重的意境、蠻牛拳熔掉了、多了盤纏）。"""
    from tianxia import atlas, prologue

    script = Game.new(content, "腳本", rng=random.Random(0), world=world)
    assert script.state.player.location == "yingchuan" and script.state.pending_event is None
    assert script.state.player.tutorial_step == len(content.tutorial.steps)  # 序章與初入江湖都略過
    assert atlas.views(script.state, content)["mentor_hut"] == "hidden"

    human = Game.new(content, "真人", rng=random.Random(0), world=world, prologue=True)
    _walk_the_real_prologue(human)
    bot = Game.new(content, "假人", rng=random.Random(1), world=world, graduated=True)
    assert _looks(bot) == {**_looks(human), "step": len(content.tutorial.steps)}  # 真人出草廬接著走初入江湖，假人略過
    assert _looks(bot)["level"] == 2 and _looks(bot)["location"] == "yingchuan"
    slotted = prologue.slotted_arts(bot.state, content, world)  # 武學重構：沒有師門功夫了，看的是裝了意境的基礎拳腳
    assert [a.id for a in slotted] == ["jichu_quanjiao"] and prologue.deepened(bot.state)
    assert "manniu_quan" not in bot.state.player.arts and not prologue.active(bot.state, content)


def test_the_real_prologue_and_bots_get_through_in_five_attribute_seasons(content, world, monkeypatch):
    """五項屬性的季（PM 2026-11-04 查新手教學）：每 10 級才送點，序章配點那一步改成挑成長配比，真人走得過、假人也略得過。"""
    monkeypatch.setattr(content.config.attributes.v2, "enabled", True)  # 共用的內容：測完還原
    human = Game.new(content, "真人", rng=random.Random(0), world=world, prologue=True)
    _walk_the_real_prologue(human)
    assert human.state.player.growth_preset == "warrior" and human.state.player.location == "yingchuan"
    bot = Game.new(content, "假人", rng=random.Random(1), world=world, graduated=True)
    assert bot.state.player.tutorial_step == len(content.tutorial.steps) and bot.state.player.growth_preset is not None


@pytest.mark.parametrize("old_step, new_step", [(0, 18), (3, 18), (6, 18), (7, 18), (8, 18)])  # 序章十一步＋初入江湖七步（新手引導重做）
def test_old_saves_count_as_past_the_real_prologue(content, world, old_step, new_step):
    """舊存檔（舊引導八步：t1～t6、第一季的 t7、t8；onboarding 比序章那一版小）一律當作走過序章、不會被拉回草廬，步數換算成新的
    （不分季的舊六步當作走過序章）。舊的 t7、t8 已經由入伍段取代（新手引導計畫二），指到它們的步數夾在最後一步；初入江湖上線之前的存檔也一起略過（共十五步）：
    換版當下已經投靠的不走入伍段，還沒投靠的投靠時才開始（tianxia/features/guide/tests/test_enlist.py）。"""
    from tianxia.state import ONBOARDING_VERSION

    game = Game.new(content, "老手", rng=random.Random(0), world=world)
    p = game.state.player
    p.onboarding, p.tutorial_step = 0, old_step  # 換版之前存的樣子：沒有版本章、步數是舊的編號
    here = p.location
    again = Game(content, game.state, world=world)
    q = again.state.player
    assert (q.tutorial_step, q.onboarding, q.location) == (new_step, ONBOARDING_VERSION, here)
    assert q.location == "yingchuan" and again.state.pending_event is None and not q.guide_skipped


@pytest.mark.parametrize("luck", [0.0, 0.5, 0.99])
def test_the_revenge_fight_is_always_a_narrow_win_and_the_fight_is_the_levelling_one(content, world, luck):
    """T7 審查 M6（設計 3.2「必定險勝（四回合）；經驗剛好升到第 2 級」）：不管戰場運氣最好還是最壞，真內容的雪恥那一場都是險勝、
    四回合、升到第 2 級。拿掉 force_tier 的話，這個種子剛好贏，本來沒有測試看得出來。"""
    game = Game.new(content, "新人", rng=random.Random(0), world=world, prologue=True)
    _walk_the_hut(game, luck=luck)
    record = game.state.battles[0]
    assert (record.kind, record.tier) == ("train", "險勝") and record.opponent == "斷眉"
    assert len(record.rounds) == 4 and record.levelups is not None and record.levelups.you == 2
    assert game.state.player.member.level == 2


def test_every_real_hut_step_has_a_collapsed_line_without_the_speakers_name(content):
    """收起來那一行網頁自己在前面寫「師父：」（guideHtml）；content 的 line 再寫一次會變成「師父：師父：…」。"""
    speaker = content.tutorial.speaker
    lines = [(step.id, step.line) for step in content.tutorial.steps[: content.tutorial.prologue_steps] if step.line]
    assert len(lines) == 10 and all(not line.startswith(speaker) for _, line in lines), lines


def test_the_real_steps_say_the_craft_tab_by_its_name_and_the_farewell_is_paged(content):
    """S1 的用語（2026-10-06）：分頁叫「煉製」，師父的話跟著（joy 的版本寫「合成」，這裡改回分頁真正的名字）；功法庫是修練頁列表的標題；
    p11 分三頁（三邊收人、使命、盤纏與輿圖），最後一頁帶著要做的事，只有 p11 分頁。"""
    steps = {step.id: step for step in content.tutorial.steps}
    # 武學重構：p4 是在修練頁把意境裝進槽（不花心得體力），花 5 點心得的是 p6 在煉製頁的揣摩（爐裡只合意境，Joy 2026-10-21）
    assert "『煉製』" not in steps["p4_fuse"].text and "到「俠客」那裡" in steps["p4_fuse"].text and "合成」那裡" not in steps["p4_fuse"].text
    assert "不花心得也不花體力" in steps["p4_fuse"].text and "花你 5 點心得" in steps["p6_deepen"].text
    assert steps["p4_fuse"].line == "到「俠客」把意境裝進基礎拳腳的槽"
    assert "『煉製』" not in steps["p6_deepen"].text and "到「俠客」頁的「煉製」" in steps["p6_deepen"].line
    # 武學重構：p5 練的是身上的基礎拳腳、不在功法庫，那一句只指到「俠客」（分頁 2026-10-25 起叫俠客，煉製是俠客頁裡的鈕，減法季批 8）；熔煉那一步才講功法庫
    assert "「俠客」" in steps["p5_level"].text and "「修練」" not in steps["p5_level"].text and "功法庫" in steps["p10_melt"].line  # 修練頁的列表標題叫「功法庫」（arts-polish-1）
    p11 = steps["p11_farewell"]
    pages = p11.text.split("\n\n")
    assert p11.paged and len(pages) == 3 and "輿圖" in pages[-1] and "天命裂了一道縫" in pages[1]
    assert {sid for sid, step in steps.items() if step.paged} == {"p11_farewell"}


def test_the_real_steps_glow_on_the_page_you_are_on_and_on_the_tab_that_leads_to_the_target(content, world):
    """T7 走查 W-B：目標在修練頁的步驟（5、6、10）在江湖頁、煉製頁時也有東西發光（修練分頁），裡面照舊指到那一列的鍵；
    步驟 4 在修練頁，要裝意境的那一門帶 slot；步驟 6 的煉製頁，要放進爐子的意境在挑選清單裡發光（伺服器標、網頁照亮，見 Game.art_rows）。
    真內容的修練頁與煉製頁：伺服器標的鍵跟步驟的 glow 對得上。"""
    from tianxia.features.sense import sensing

    steps = {step.id: step for step in content.tutorial.steps}
    for step_id in ("p5_level", "p10_melt"):
        assert steps[step_id].glow[0] == "tab:practice", step_id
    assert steps["p4_fuse"].glow[0] == "tab:practice" and "slot" in steps["p4_fuse"].glow  # 裝意境在修練頁
    assert steps["p6_deepen"].glow[0] == "tab:craft" and {"pick:insight", "forge"} <= set(steps["p6_deepen"].glow)  # 揣摩在煉製頁
    game = Game.new(content, "新人", rng=random.Random(0), world=world, prologue=True)
    game.world.open_season(content, now=0.0)
    for option in ("choice:0", "choice:0"):
        game.choose(option)
    game.view_tab("practice")
    game.choose("act:explore")
    got = sensing.current(game.state, content)
    order = [got[1].methods[j].attribute for j in got[0].order]
    game.choose(f"sense:{order.index('慢')}")  # 山
    game.choose(sensing.LET_GO)
    assert [r["id"] for r in game.art_rows() if "slot" in r["glow"]] == ["jichu_quanjiao"]
    assert not any("pick:insight" in i["glow"] for i in game.insight_rows())  # 裝意境不開爐：意境不亮
    game.slot_insight("jichu_quanjiao", "shan")  # 武學重構：在修練頁裝進槽，不用改練
    assert all("switch" not in r["glow"] and "slot" not in r["glow"] for r in game.art_rows())
    game.practice("武學")
    game.practice("武學")
    assert [i["id"] for i in game.insight_rows() if "pick:insight" in i["glow"]] == ["shan", "shan~2"]  # 揣摩那一步：同一種的兩份都發光


# 一步做完的時候玩家在哪一頁，下一步要按的東西在哪一頁（T7 走查 W-G：步驟 7 一開始在修練頁，打坐在江湖頁，江湖分頁卻沒發光）。
# 「做完在」：看修練頁那一步（p2）做完是玩家剛打開修練頁；探索（p3）、打坐（p7）、遊歷（p8）、配點（p9）在江湖頁（配點的面板在
# 狀態列，哪一頁都看得到）；裝意境（p4）、練成、熔煉（p5、p10）在修練頁；揣摩（p6）在煉製頁。「目標在」：分頁列與狀態列的東西哪一頁都在（any）。
COMPLETES_ON = {
    "p1_ambush": "jianghu", "p2_apprentice": "practice", "p3_insight": "jianghu", "p4_fuse": "practice", "p5_level": "practice",
    "p6_deepen": "craft", "p7_pill": "craft", "p8_revenge": "jianghu",  # 服丹在狀態列：多半還停在揣摩的煉製頁
    "p9_stat": "any", "p10_melt": "practice",  # 武學重構：p6 是煉製頁的揣摩
}
TARGET_ON = {
    "p2_apprentice": ("any",), "p3_insight": ("jianghu",), "p4_fuse": ("practice",), "p5_level": ("practice",), "p6_deepen": ("craft",),
    "p7_pill": ("any",), "p8_revenge": ("jianghu",), "p9_stat": ("any",), "p10_melt": ("practice",),
    "p11_farewell": ("jianghu", "map"),  # 移動在江湖頁，也可以直接去輿圖（師父的話說的是打開輿圖）
}


def test_every_step_that_starts_on_another_page_glows_the_tab_that_leads_to_its_target(content):
    """T7 走查 W-G：一步開始時玩家停在上一步做完的那一頁；要按的東西在別頁，分頁列上通往那一頁的分頁就要發光，不然那一頁什麼都不亮。
    照玩家遇到的順序一步一步查（p1 到 p11）：做完在 X、下一步的目標在 Y，X 不是 Y 就要有 tab:Y。"""
    steps = [s for s in content.tutorial.steps[: content.tutorial.prologue_steps]]
    assert [s.id for s in steps[:-1]] == list(COMPLETES_ON)  # 表跟內容的步驟一一對得上，改了步驟這裡要跟著改
    for previous, step in zip(steps, steps[1:]):
        start, targets = COMPLETES_ON[previous.id], TARGET_ON[step.id]
        if start in targets or "any" in targets:
            continue
        assert any(f"tab:{page}" in step.glow for page in targets), (step.id, start, targets, step.glow)
    assert "tab:jianghu" in {s.id: s for s in steps}["p8_revenge"].glow and "tab:jianghu" in {s.id: s for s in steps}["p3_insight"].glow


def test_the_hut_cards_keep_the_walks_own_results_and_the_reward_comes_with_the_walk(content, world):
    """T7 審查 M1、M3、M4：草廬的江湖紀錄裡引導不寫「✔ 完成」；出師的盤纏寫在抵達潁川那一則（銀兩 +30、體力回滿），
    離開草廬那一句排在體力回滿前面。（我們原本四景與「…之後」的句子是我們內容的字，換成 joy 的版本之後不在了。）"""
    game = Game.new(content, "新人", rng=random.Random(0), world=world, prologue=True)
    _walk_the_hut(game)
    assert all("✔" not in line for e in game.state.journal for line in e.guide)
    game.state.player.stamina = 20.0
    game.choose("move:yingchuan")
    game.advance(game.state.player.journey.arrive_at[-1] - game.state.world.time)
    arrival = game.state.journal[0]
    assert "銀兩 +30" in arrival.changes and "體力回滿" in arrival.lines
    assert arrival.lines.index(content.tutorial.leave_text) < arrival.lines.index("體力回滿")
    assert game.state.player.stamina == content.config.stamina_max and game.state.player.guide_done == []


def test_the_real_prologue_text_has_no_placeholder_left_over(content):
    """{武學} 只許出現在「收起」那一行（Game.guide_box 換成合成出來的那一門）與步驟的話裡；事件與草廬四景的做法沒有要換的字。"""
    for event_id in ("prologue_ambush", "prologue_apprentice_dang", "prologue_apprentice_bian", "prologue_apprentice_han"):
        event = content.events[event_id]
        texts = [event.title, event.text] + [x for ch in event.choices for x in (ch.text, ch.effect.text)]
        assert not any("{" in text for text in texts), event_id
    steps = {step.id: step for step in content.tutorial.steps}
    assert "{武學}" in steps["p5_level"].line and "{" not in steps["p6_deepen"].line  # 武學重構：p6 揣摩不點名武學
    assert not any("{" in step.text for step in content.tutorial.steps)
    assert content.tutorial.outro == ""  # 第一季兩步走完不再有說書人的結語


def test_no_hut_step_promises_odds_the_hut_never_shows(content):
    """FB-090：斷眉那一場是寫死的險勝（p8，force_tier），草廬的「雪恥」鈕（出陣探索與地盤以前叫「遊歷」）只寫體力、沒有勝算，
    所以師父不能說「括號裡寫著勝算」。草廬任何一步的字（話、旁白、收起來那一行）都不提勝算。"""
    hut = content.tutorial.steps[:content.tutorial.prologue_steps]
    assert [s.id for s in hut if "勝算" in f"{s.text}{s.scene}{s.line}"] == []
    p8 = next(s for s in hut if s.id == "p8_revenge")
    assert p8.force_tier is not None and "徒兒，選單上多了一個「雪恥」。這一仗，為師看好你。" in p8.text


# 師父出師那一步講到的三個投靠地點（長社、黃巾別部營寨、曹氏莊院）：剛走出草廬就疾行得到（全圖開放，已開放的地點都摸清）。
NAMED_BY_THE_FAREWELL = ["changshe", "huangjin_camp", "cao_manor"]


@pytest.mark.parametrize("place", NAMED_BY_THE_FAREWELL)
def test_a_new_player_leaving_the_hut_can_dash_to_each_place_the_farewell_names(content, world, place):
    """師父點名的三個投靠地點，剛走出草廬的新人疾行去得了：用遊戲自己的路線函式（Game.travel_refusal）。"""
    game = Game.new(content, "新人", rng=random.Random(0), world=world, prologue=True)
    _walk_the_real_prologue(game)
    assert game.state.player.location == "yingchuan"
    assert game.travel_refusal(place, "dash") is None, game.travel_refusal(place, "dash")


def test_the_real_enlistment_has_three_recruiters_and_the_drifter_line_names_every_join_place(content):
    """入伍段（新手引導計畫二，設計 10.4、10.6）：三位引薦人都在、每位的收起來那一行有兩行（不帶名字）、營地武學與陣營的投靠地點
    跟內容對得上、「主線與目標」散人那一行列了劇本每個陣營每一個投靠地點的名字；舊的軍令兩步（t7、t8）沒有了，hut 之後沒有引導步驟。"""
    e = content.tutorial.enlist
    assert e is not None and [s.id for s in e.steps] == ["r2_briefing", "r3_first_order"]
    assert [s.done_when.action for s in e.steps] == ["view_orders", "order"]
    assert set(e.recruiters) == {f.id for f in content.scenario.factions}
    assert {k: v.name for k, v in e.recruiters.items()} == {"guan": "老石", "huang": "青禾", "haoqiang": "季伯平"}
    for faction_id, who in e.recruiters.items():
        assert who.intro and who.briefing and who.order_hint and who.done and who.rejoin
        assert len(who.lines) == len(e.steps) == 2 and all(who.lines)
        assert not any(line.startswith(who.name) for line in who.lines)  # 框上的名字另外寫（F9）
        assert who.lines == ["看看「{本週}軍令」", "挑一道軍令，出一次力"]  # {本週} 照軍令多久一道換（enlist.fill，FB-502）
        # FB-093／FB-094：「出一次力」那一步點明軍令卡寫了怎麼做，一時做不到就按營裡的守勢行動（不在軍令裡也算）
        assert "卡上" in who.order_hint and f"「{content.orders.duties[faction_id].name}」" in who.order_hint
        said = "".join([who.intro, who.briefing, who.order_hint, who.done, who.rejoin, *who.lines])
        for slot in ("{本週}", "{每週}"):  # 照軍令多久一道換字的插槽（enlist.SLOTS，FB-502）
            said = said.replace(slot, "")
        assert "{" not in said  # 沒有留下的預留位
    for faction_id, names in {  # 營地武學 2026-11-12 起不教了（Joy：13 門全拿掉）：引薦人不再說營裡白學哪幾門
        "guan": ("行伍刀法", "行伍練氣"), "huang": ("黃天刀法", "符水掌", "太平導引"), "haoqiang": ("塢堡樁功",),
    }.items():
        for name in names:
            assert name not in e.recruiters[faction_id].intro
    for faction in content.scenario.factions:
        for place in faction.join_at:
            assert content.locations[place].name in e.drifter_line
    # 每位引薦人、每個欄位各釘一句設計 10.4／10.6 的原文（逐字）：有人潤字、改壞一句，這裡會看到
    spec = {
        "guan": {
            "intro": "我姓石，管這一屯。官軍沒什麼大道理：黃巾燒村子，我們就去把火滅了。",
            "briefing": "看這三條線：潁川汝南、南陽、冀州。越往黃巾那頭偏，就越糟。",
            "done": "「做得乾淨。」老石點點頭，「往後每一道怎麼做，軍令卡上都寫著，照著辦就是。",  # FB-093：每一種怎麼做搬到軍令卡上
            "rejoin": "「又是你。……行，回來就好，營裡的規矩你都懂。」",
        },
        "huang": {
            "intro": "我叫青禾，鄉親都喊我青禾姊。去年大旱，我們村餓死了十七口人，官府照樣來收稅。",
            "briefing": "史書上記著的下一件大事，倒數完了就揭曉，咱們多出一分力，它就多往黃天這邊倒一分。",
            "done": "「辛苦了！」青禾塞給你半塊餅，",
            "rejoin": "「你回來了！黃天沒忘記你，我也沒有。」",
        },
        "haoqiang": {
            "intro": "在下季伯平，替幾家塢堡奔走的管事。朝廷靠不住，黃巾更靠不住，能護住鄉親的，只有自己的牆、自己的人。",
            "briefing": "生意人看帳，打仗看這三條線。官軍跟黃巾打得越兇，咱們越要看準時機。",
            "done": "「好買賣。」季伯平在帳本上記了一筆，",
            "rejoin": "「老主顧了！帳我都記著，咱們接著做買賣。」",
        },
    }
    for faction_id, fields in spec.items():
        for field, sentence in fields.items():
            assert sentence in getattr(e.recruiters[faction_id], field), (faction_id, field)
    assert e.drifter_line == "想投靠的話——官軍：長社、宛城、盧植營；黃巾：黃巾別部營寨、南陽黃巾營、鉅鹿道壇；豪強：鄉里結社、曹氏莊院、豪族塢堡。"
    assert not any(step.season_one for step in content.tutorial.steps)
    assert content.tutorial.steps[content.tutorial.prologue_steps - 1].id == "p11_farewell"
    assert content.tutorial.steps[-1].id == "e7_world"  # 初入江湖的最後一步（老周）之後沒有別的引導步驟：投靠由「主線」那一行與引薦人帶


def test_every_battle_is_fought_in_the_region_where_it_starts(content):
    for th in content.scenario.thresholds:
        if th.starts_battle and th.location:
            assert content.battles[th.starts_battle].region == region_of(content, th.location).id, th.id


def test_all_locations_reachable_from_start(content):
    start = content.scenario.start_location
    seen, queue = {start}, deque([start])
    while queue:
        for nxt in content.locations[queue.popleft()].connections:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    assert seen == set(content.locations)


def test_real_content_has_enough_events(content):
    total_choices = sum(len(e.choices) for e in content.events.values())
    assert len(content.events) >= 30 and total_choices >= 30
    assert sum(e.qiyu for e in content.events.values()) >= 1


def test_start_location_has_no_enemies(content):
    """開局地點不該一站出門就撞見敵人，符合「先探索一下」的新手引導語氣。"""
    assert content.locations[content.scenario.start_location].enemies == []


# ── 人物誌：18 位黃巾之亂人物 ─────────────────────────────


FORMER_RECRUITABLE = ["caocao", "liubei", "guanyu", "zhangfei", "sunjian", "yuanshao", "taoqian"]


def test_all_eighteen_historical_figures_are_locked(content):
    """第一季設計第一節：大勢人物這一季都不開放招募（人物誌補遺加了波才、張曼成、趙弘，共 18 位；大勢人物擴充〔Joy 2026-10-17〕
    再加 13 位，共 31 位）。"""
    people = [ch for ch in _figures_only(content) if ch.id not in content.heroines]  # 一般 NPC 同伴（features/hire）、女子（features/heroines）另外算
    assert len(people) == 31
    assert all(ch.kind == "locked" for ch in people)


def _figures_only(content):
    return [ch for ch in content.characters.values() if ch.hire_type is None]


def test_hirelings_file_matches_the_generator():
    """content/hire.json 是 scripts/make_hirelings.py 照 Config.hire 生的：改了型或酒肆要重跑（--check 比對）。"""
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    out = subprocess.run([sys.executable, str(root / "scripts" / "make_hirelings.py"), "--check"], capture_output=True, text=True,
                         encoding="utf-8", cwd=root)
    assert out.returncode == 0, out.stdout + out.stderr


def test_every_figure_has_a_place_to_talk_and_nobody_has_a_recruit_location(content):
    for ch in _figures_only(content):
        assert ch.talk_at in content.locations, ch.id
        assert ch.recruit_at is None, ch.id


def test_the_former_recruitable_seven_keep_their_signature_skills(content):
    for cid in FORMER_RECRUITABLE:
        ch = content.characters[cid]
        assert ch.starting_wugong in content.skills and ch.starting_neigong in content.skills, cid


def test_every_figure_opts_into_deep_dialogue(content):
    """設計文件四.3：這一期黃巾之亂人物全部開放深度 LLM 對話（鎖定的龍頭人物也一樣，
    只是還沒有 recruit_at 讓玩家在地圖上找到他們，見 engine.py::_deep_interaction_target）。"""
    assert all(ch.deep_interaction for ch in _figures_only(content))


def test_every_figure_has_three_brush_off_lines(content):
    """設計 9.1、內容表《打發話與回合句型》第一節：每位名將三句他自己口吻的打發話，不寫數字（名望與階級的落差由程式接在後面）。"""
    for ch in _figures_only(content):
        cid = ch.id
        assert len(ch.brush_off) == 3 and len(set(ch.brush_off)) == 3, cid
        for line in ch.brush_off:
            assert line.strip() and len(line) <= 40 and not re.search(r"\d", line), (cid, line)


def test_a_newcomer_calling_on_a_figure_hears_one_of_his_own_lines_and_the_fame_gap(content, monkeypatch):
    # 一類一顆之前的交友、求見（新規則在 tests/core/test_precise_actions.py，設計 8.4）；共用的內容，測完還原（以前留著，season_of 那幾季會跟著先後變）
    monkeypatch.setattr(content.config, "precise_actions", False)
    game = Game.new(content, "試玩者", rng=random.Random(1))
    game.world.open_season(game.content, now=0.0)
    game.state.player.location = content.characters["luzhi"].talk_at
    stamina = game.state.player.stamina
    (line,) = game.choose("call:luzhi")
    spoken, _, hint = line.rpartition("（")
    assert spoken in content.characters["luzhi"].brush_off
    # 名聲（2026-10-15）：門檻照這一季的倍數（14 天 ×5.6），explain 開著時另寫門檻與折抵（rules.audience_hint）
    assert hint == f"{audience_hint(game.state, content, 'luzhi')}）" and hint.startswith("名望還差 ")
    assert game.state.player.stamina == stamina and game.state.player.pending_companion is None


def test_lu_bei_faction_all_gather_at_zhuo_county(content):
    zhuo_faction = {cid for cid, ch in content.characters.items() if ch.talk_at == "zhuo_county"}
    assert zhuo_faction == {"liubei", "guanyu", "zhangfei", "gongsunzan"}  # 公孫瓚：大勢人物擴充


# ── 招募（roster.py）跑在真正的內容上 ──────────────────────


def test_nobody_is_recruitable_anywhere(content):
    """正式內容沒有哪個地點可以招募人：沒有人物標成 kind=recruitable 又寫了招募地點。"""
    recruitable = {cid: ch.recruit_at for cid, ch in content.characters.items() if ch.kind == "recruitable"}
    assert [cid for cid, at in recruitable.items() if at in content.locations] == []


def test_the_recruit_hint_speaks_where_someone_will_follow_you(content):
    """碰到才說的 h_recruit（設計 5.2 第 8 條，「第一次碰到能招募的同伴」）：歷史武將同行（2026-10-19）把十五位改成可招之後開始說。
    它的話（「先交友，交情越深越肯跟你走」）對得上招募真正的做法（成功率照情誼長、招募鈕在選單上），只在此地有人招得了你的地方說
    （_recruitable_here：照陣營、名下沒滿；灰掉的鈕不算）。散人只招得到沒寫 side 的那幾位。舊的 recruit_at 那一條正式內容沒有人。"""
    from tianxia import roster

    game = Game.new(content, "甲", rng=random.Random(0))
    for loc_id in content.locations:  # 情誼沒到招募門檻（Joy 2026-10-21）：沒有鈕、也不說
        game.state.player.location = loc_id
        assert not game._recruit_targets() and "h_recruit" not in game._hint_triggers(), loc_id
    game.state.player.affinities.update(
        {cid: content.config.recruit_min_affinity for cid, ch in content.characters.items() if ch.recruitable})
    spoke = []
    for loc_id in content.locations:
        game.state.player.location = loc_id
        assert game._recruit_target() is None, loc_id
        usable = [cid for cid in game._recruit_targets() if roster.recruit_problem(game.state, content, game.world, cid) is None]
        assert ("h_recruit" in game._hint_triggers()) == bool(usable), loc_id
        assert all(content.characters[cid].side is None for cid in usable), loc_id
        spoke += [loc_id] if usable else []
    assert "yingchuan_academy" in spoke and "zhuo_county" not in spoke  # 荀彧誰都招得到；劉關張只追隨官軍


# ── 碰到才說的正式內容（新手引導計畫三 Task 3；設計 10.5、10.6）──────────────────────────────
# content/hints.json 的句子照設計文件原文，**只有這四句改了**（設計寫的跟現在的遊戲對不上，只改事實、其餘照原文；
# 每一句都是一句白話，待 joy 潤——JSON 沒地方寫記號，所以記在這裡與 task 報告）：
#   h_cap（師父）：原文「最多五十樣」，上限其實是 50 起跳、隨等級與博聞往上加 → 「有個上限」
#   h_showdown（老石、青禾）：原文「穩守、猛攻」，現在的招是強攻、固守、奇襲（決戰改版一）
#   h_showdown（季伯平）：原文「這一仗咱們不下場」，現在豪強臨時投效兩軍之一下場（Joy 2026-10-13；決戰改版五的第三方拿掉了）
#   h_showdown（三個陣營）：FB-105 多一句「先按戰場名字旁的『加入』報名」（以前沒說按哪裡，加入收在摺疊裡）
# 其餘（包括 h_merge 的「到『煉製』…」、h_mandate、開季那一句 season_return）都是設計文件現在的原文。
PLACEHOLDER_LINES = {("h_cap", "text"), ("h_showdown", "guan"), ("h_showdown", "huang"), ("h_showdown", "haoqiang")}
# explain-1 新寫的 h_bond（第一次交友或談話：情誼有什麼用）兩句，也是待 joy 潤；事實由 tianxia/features/guide/tests/test_explain.py 管（數字照設定、風聲只在第一季說）
PLACEHOLDER_LINES |= {("h_bond", "text"), ("h_bond", "season_one")}
# 新手引導重做（2026-10-22）新寫、改寫的六句，待 joy 潤：h_basic_art 改寫（拿掉「融進不同的底」的舊規則）、操練練完、練功連輸、夠自創、酒肆、點數沒配
PLACEHOLDER_LINES |= {("h_basic_art", "text"), ("h_drill_done", "text"), ("h_field_lose", "text"), ("h_create", "text"),
                      ("h_tavern", "text"), ("h_points", "text")}
# 減法季探索一顆開著時操練練完那一句換成出門探索的說法（HintDef.explore_one，2026-10-26 批 2 小修），待 joy 潤；事實由 tianxia/features/explore/tests/test_explore_one_polish.py 管
PLACEHOLDER_LINES |= {("h_drill_done", "explore_one")}
# 補新手教學（2026-11-05，PM 盤點）新寫的十一句，待 joy 潤；事實由 tianxia/features/guide/tests/test_hints.py 的 test_the_real_new_hints_name_the_right_places 管
PLACEHOLDER_LINES |= {(hint_id, "text") for hint_id in ("h_raid_guard", "h_checkin", "h_mall", "h_looks", "h_seal", "h_feast",
                                                       "h_chuangong", "h_mount", "h_treasure", "h_place", "h_tale")}
# 慢慢長出來（2026-11-25）新寫的一句，待 joy 潤：體力見底的回體丹（只對拿到那一本的新角色說；它們的短句在 guide 包的 short.py）
PLACEHOLDER_LINES |= {("h_pills", "text")}
RECRUITER_HINTS = ["h_foreshadow", "h_event_reveal", "h_promotion", "h_showdown", "h_figure"]  # 第 13～17 條
DRIFTER_HINTS = {"h_foreshadow", "h_event_reveal", "h_figure"}  # 散人也聽得到的三條（師父講，第 13、14、17 條）


def test_the_real_hint_book_has_all_eighteen(content):
    from tianxia.features.guide import hints

    ids = [h.id for h in content.hints.hints]
    assert len(ids) == 36 and set(ids) == set(hints.KNOWN)  # KNOWN 裡的每一條都有內容（十八條＋explain-1 的 h_bond，新手引導重做拿掉一條、多五條，補新手教學多十一條，慢慢長出來多一條）
    assert content.hints.head == "想起師父說過" and content.hints.season_return.strip()


def test_the_real_hint_book_has_the_right_voice_for_each_hint(content):
    factions = {f.id for f in content.scenario.factions}
    by_id = {h.id: h for h in content.hints.hints}
    for hint_id, hint in by_id.items():
        if hint_id in RECRUITER_HINTS:
            assert hint.by == "recruiter" and set(hint.texts) == factions and not hint.text, hint_id  # 三個陣營一個不少
            assert bool(hint.drifter) == (hint_id in DRIFTER_HINTS), hint_id  # 散人版只有 13、14、17；15、16 散人碰不到
        else:
            assert hint.by == "mentor" and hint.text and not hint.texts and not hint.drifter, hint_id
    assert [h for h in RECRUITER_HINTS if h not in by_id] == []


def test_hint_text_never_carries_the_mentor_prefix_itself(content):
    """框上的字由 head 寫（「想起師父說過」）：話本身不重複那個開頭（設計 10.5：前面都加「想起師父說過：」是畫面的事）。"""
    from tianxia.zh import to_traditional

    lines = [(h.id, "text", h.text) for h in content.hints.hints if h.text]
    lines += [(h.id, voice, text) for h in content.hints.hints for voice, text in h.texts.items()]
    lines += [(h.id, "drifter", h.drifter) for h in content.hints.hints if h.drifter]
    lines.append(("season_return", "text", content.hints.season_return))
    for hint_id, voice, text in lines:
        assert "想起師父說過" not in text, (hint_id, voice)
        assert to_traditional(text) == text, (hint_id, voice)  # 繁體


def test_the_merge_hint_points_at_the_craft_tab(content):
    text = next(h.text for h in content.hints.hints if h.id == "h_merge")
    assert "『煉製』" in text and "合成" not in text  # 分頁叫「煉製」（企劃者 2026-10-06）


def test_the_lines_that_followed_the_game_say_what_the_game_does(content):
    """設計文件的原文跟現在的遊戲對不上的那四句，改成現在的事實（見上面 PLACEHOLDER_LINES）。"""
    by_id = {h.id: h for h in content.hints.hints}
    assert "五十" not in by_id["h_cap"].text and "上限" in by_id["h_cap"].text
    showdown = by_id["h_showdown"].texts
    for faction in ("guan", "huang"):
        assert "穩守" not in showdown[faction] and "猛攻" not in showdown[faction]
        assert all(move in showdown[faction] for move in ("強攻", "固守", "奇襲")) and "放手一搏" in showdown[faction]
    assert "不下場" not in showdown["haoqiang"]
    # FB-105：集結時要先按加入（網頁畫在場景卡戰場名字旁，web/app.js 的 musterScene）；三個陣營的那一則都點名那一顆鈕（待 joy 潤）。
    # 鈕上的字照引擎集結時給的標籤（「加入【官軍】」的「【」之前那一段），不在這裡另寫一份：joy 潤字只要還點名那顆鈕就不必改測試
    join = _muster_join_word(content)
    for faction in ("guan", "huang"):
        assert f"『{join}』" in showdown[faction], faction
    assert f"『{_muster_join_word(content, 'haoqiang')}』" in showdown["haoqiang"]  # 豪強按的是臨時投效（Joy 2026-10-13）
    assert "趁亂搶地盤" not in showdown["haoqiang"] and "保存實力" not in showdown["haoqiang"]  # 第三方的兩招拿掉了
    assert all(_hint_cells(content).get(key) for key in PLACEHOLDER_LINES)  # 標成待潤的四句真的在書裡（上一版這裡拿它跟自己的字面比，永遠成立）


def _muster_join_word(content, faction="guan"):
    """集結時那一顆加入鈕上的字（「加入【官軍】」→「加入」；豪強是「臨時投效【官軍】」→「臨時投效」）：開一場真的決戰、讀引擎給的選單。"""
    battle = next(b for b in content.battles.values() if b.region is not None and "guan" in {f.id for f in b.factions})
    spot = next(loc for loc in content.locations if (r := region_of(content, loc)) is not None and r.id == battle.region)
    game = Game.new(content, "甲", rng=random.Random(0))
    game.client = None
    game.state.player.faction, game.state.player.location = faction, spot
    game.world.start_battle(battle, now=game.now)
    [label] = [o.label for o in game.options() if o.id in ("battle:join:guan", "battle:enlist:guan")]
    return label.split("【")[0]


def _hint_cells(content):
    """提示書裡每一句話，鍵是（提示 id, 誰說的）：師父的 "text"、陣營的 "guan"／"huang"／"haoqiang"、散人的 "drifter"。"""
    cells = {}
    for hint in content.hints.hints:
        if hint.text:
            cells[(hint.id, "text")] = hint.text
        cells.update({(hint.id, voice): text for voice, text in hint.texts.items()})
        if hint.drifter:
            cells[(hint.id, "drifter")] = hint.drifter
        if hint.season_one:  # 第一季才說的那一句（explain-1 的 h_bond）
            cells[(hint.id, "season_one")] = hint.season_one
        if hint.explore_one:  # 減法季探索一顆開著時說的那一句（h_drill_done）
            cells[(hint.id, "explore_one")] = hint.explore_one
    return cells


# 設計 10.5 的原文，每一句各釘一小段（逐字、挑最能代表那一句的地方）：有人潤字、改壞標點、換了陣營的口氣，這裡會看到。
# 沒有釘的只有 PLACEHOLDER_LINES 那四句（改成現在的事實，待 joy 潤；它們的事實由上一個測試管）。
HINT_PINS = {
    ("h_merge", "text"): "到『煉製』把兩個意境合在一起試試",
    ("h_clash", "text"): "同一路的，威力多兩成；剛配柔、快配慢這種冤家，打起來互相扯後腿，少兩成",
    ("h_lose", "text"): "打不過就回去練，江湖上沒人笑你，送了命才有人笑",
    ("h_injury", "text"): "內傷可不會，它一直壓著你的氣血",
    ("h_snubbed", "text"): "投了他那一邊、升了階，也算有了門路",
    ("h_recruit", "text"): "交情越深，人家越肯跟你走",
    ("h_free_text", "text"): "自己寫一句打算怎麼做，說得通，成算就高",
    ("h_road", "text"): "邊走邊打聽、邊走邊想，改了主意就折返",
    ("h_spectator", "text"): "就挑一邊臨時投效，只算這一仗",  # 2026-10-08 散人可以臨時投效：改成現在的事實
    ("h_mandate", "text"): "等哪天天下人都搶紅了眼，你就知道了",
    ("h_foreshadow", "guan"): "最後一步下去，那件大事就照咱們的意思落地，別人要到揭曉那天才知道",
    ("h_foreshadow", "huang"): "片段一塊一塊湊齊，該備的備好，最後一步做下去，大事的結果就暗中定了",
    ("h_foreshadow", "haoqiang"): "別聲張，揭曉那天再收帳",
    ("h_foreshadow", "drifter"): "湊齊了、準備好了，最後一步下去，那件大事怎麼收場，就由你在暗中定了",
    ("h_event_reveal", "guan"): "看三條線誰佔上風，也看有沒有人暗中把它鎖定了",
    ("h_event_reveal", "huang"): "戰況是大家一刀一槍打出來的，可也有人早就在暗地裡把它定死了",
    ("h_event_reveal", "haoqiang"): "要是有人早一步在暗中下了注，就照他的意思收場",
    ("h_event_reveal", "drifter"): "結果不是老天擲骰子。看戰況，也看有沒有人在暗地裡動過手腳",
    ("h_promotion", "guan"): "在營裡出夠了力，就會被召見、往上升一階",
    ("h_promotion", "huang"): "替黃天出夠了力，就會被召見、升一階",
    ("h_promotion", "haoqiang"): "出了力就有回報，被召見、升一階",
    ("h_figure", "guan"): "軍令要你打擊他，就是這個意思",
    ("h_figure", "huang"): "一條戰線的勝負都繫在他身上",
    ("h_figure", "haoqiang"): "要是當面輸了一場，也得先收攤避一避",
    ("h_figure", "drifter"): "那位就是能左右整條戰線的人物",
    # 歷練快滿了（2026-11-05，企劃者「師父會說『刷』嗎，不要那麼跳離世界觀」之後 PM 定的整句）
    ("h_lilian", "text"): "這一季你在江湖上的歷練已經夠深了，再磨下去，長進有限。",
}


def test_every_hint_line_taken_from_the_design_keeps_its_pinned_sentence(content):
    """提示書的三十三句：二十七句是設計 10.5 的原文（各釘一段），六句是待 joy 潤的（PLACEHOLDER_LINES：四句改成現在的事實、兩句是
    explain-1 新寫的 h_bond）；兩邊合起來正好是書裡的每一句，以後多寫一句沒釘也沒標待潤的，這裡會叫。開季那一句（10.6）整句釘。"""
    cells = _hint_cells(content)
    assert len(cells) == 51 and not set(HINT_PINS) & PLACEHOLDER_LINES  # 新手引導重做：拿掉 h_refine_fail、多五條；批 2 小修：h_drill_done 多一句；補新手教學多十一句；慢慢長出來多一句
    assert set(cells) == set(HINT_PINS) | PLACEHOLDER_LINES
    for key, sentence in HINT_PINS.items():
        assert sentence in cells[key], key
    assert content.hints.season_return == "「又是一年亂世。徒兒，去吧——記得替為師帶壺好酒回來。」"
    # 師父說的「兩成」要跟規則是同一個數（h_clash）
    assert content.config.pairing_bonus == content.config.pairing_penalty == 0.2


def test_the_rejoin_greetings_live_in_the_enlistment_block_only(content):
    """再投靠的招呼（10.6）是計畫二放在 tutorial.json 入伍段的 rejoin：提示表裡不再寫一份。"""
    enlist = content.tutorial.enlist
    assert {faction: bool(who.rejoin) for faction, who in enlist.recruiters.items()} == {"guan": True, "huang": True, "haoqiang": True}
    assert not any(h.id.startswith("s_") for h in content.hints.hints)


def test_every_real_hint_can_be_said_by_someone_who_can_meet_it(content):
    """每一條對某個真的角色說得出來：師父的條散人與有陣營的都說得出；陣營的條有陣營時說得出，散人只有 13、14、17 說得出。"""
    from tianxia.features.guide import hints
    from tianxia.state import new_game_state

    state = new_game_state(content, "甲")
    factions = [f.id for f in content.scenario.factions]
    for hint in content.hints.hints:
        state.player.faction = None  # 散人
        note = hints.note_for(state, content, hint.id)
        assert (note is not None) == (hint.by == "mentor" or hint.id in DRIFTER_HINTS), hint.id
        assert note is None or (note.speaker == content.hints.head and note.by == ""), hint.id  # 散人聽到的都是師父講的
        for faction in factions:
            state.player.faction = faction
            note = hints.note_for(state, content, hint.id)
            assert note is not None and note.by == (faction if hint.by == "recruiter" else ""), (hint.id, faction)
            who = content.tutorial.enlist.recruiters[faction].name
            assert note.speaker == (who if hint.by == "recruiter" else content.hints.head), (hint.id, faction)


def test_meeting_events_mark_the_acquaintance_instead_of_handing_out_companions(content):
    for ev in content.events.values():
        for choice in ev.choices:
            assert choice.effect.recruit is None and choice.fail_effect.recruit is None, ev.id
    meet = content.events["meet_caocao"]
    assert "結識:caocao" in meet.choices[0].effect.flags_add
    assert "結識:caocao" in meet.condition.flags_none


def test_the_fortune_turns_into_a_gift_when_nobody_can_be_recruited(content, tmp_path, monkeypatch):
    from tianxia.sqlite_world import open_world

    # 一類一顆之前的交友、求見（新規則在 tests/core/test_precise_actions.py，設計 8.4）；共用的內容，測完還原
    monkeypatch.setattr(content.config, "precise_actions", False)
    game = Game.new(content, "測試俠客", rng=random.Random(0), world=open_world(tmp_path / "world.db"))
    msgs = game._deliver_fortune()
    assert any("賀禮" in m for m in msgs)
    assert game.state.player.team == []


# ── 完整跑一季（機器人）──────────────────────────────────


@pytest.fixture(scope="module")
def season_of(content, tmp_path_factory):
    """機器人照種子玩完的一季，同一個種子在這個模組裡只跑一次（測試整併第 3 區）：種子 1 那一季以前跑兩次，
    「整季 [1]」與「學會悟、合、修」各一次，兩次一模一樣（play_season 對同一份內容、同一個種子是決定性的，也不改內容）；
    現在兩個測試看同一季，各自的檢查都照舊。每一季開自己的資料庫，模組結束時關掉。
    第 108 批：「學會悟、合、修」那四句併進整季 [1]（-n 4 下兩條分到不同 worker 就各跑一季）；閒著的選單那一條
    第一季規則關著的那一半併進種子 2 這一季（_idle_observer 只讀不改：帶不帶它，種子 2 這一季的結局、看過的事件、
    江湖紀錄、時間都一樣，一次性腳本比過），看到的 id 存在 season.idle_seen[seed]。
    第 224 批：懸賞每週一批那條（以前 bounties 包另跑一季種子 1）併進種子 1 這一季（_bounty_observer 只讀不改：帶不帶它、
    跟原本那條的夾具比，結局、時間、江湖紀錄、懸賞、等級與地點都一樣，一次性腳本比過），存在 season.bounty_seen、season.at_600。"""
    from tianxia.sqlite_world import open_world

    games, worlds = {}, []

    def season(seed):
        if seed not in games:
            worlds.append(open_world(tmp_path_factory.mktemp(f"season-{seed}") / "world.db"))
            observe = None
            if seed == 1:
                observe = _bounty_observer(season.bounty_seen, season.at_600)
            if seed == 2:
                season.idle_seen[seed] = set()
                observe = _idle_observer(season.idle_seen[seed])
            games[seed] = play_season(content, seed, world=worlds[-1], observe=observe)
        return games[seed]

    season.idle_seen = {}
    season.bounty_seen = {}  # 懸賞 id → (第一次看到它的那一步, 它是第幾週掛的)
    season.at_600 = []  # 第 600 步之後那一刻的江湖紀錄標題（開局那一次 observe 也算，所以是第 601 次）
    yield season
    for world in worlds:
        world.db.close()


@pytest.mark.slow
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_bot_plays_a_full_season(season_of, content, seed):
    game = season_of(seed)
    assert game.state.world.ended
    assert game.state.world.ending_title
    assert len(game.state.player.seen_events) >= 3
    if seed == 1:  # 機器人學會悟、合、修（以前另一條測試，看的是同一季）
        p = game.state.player
        assert p.insights, "整季都沒悟到意境：探索的悟意境那一支沒接上"
        assert game.world.merged_insights(), "整季都沒合成過（煉製只剩意境＋意境）"
        assert p.art_quality or p.art_mastery, "整季都沒修練過"
        assert p.member.wugong_level > 1 or p.member.neigong_level > 1, "整季都沒練成過"
        _assert_one_bounty_batch_a_week(game, content, season_of.bounty_seen, season_of.at_600)
    if seed == 2:  # 閒著的選單、第一季規則關著（以前 test_every_idle_menu_id…[False] 跑 700 步，現在看整季）
        _assert_idle_ids_known(season_of.idle_seen[seed])


def test_a_new_character_starts_with_the_two_starter_arts_at_level_one(content):
    game = Game.new(content, "測試俠客", rng=random.Random(0))
    member = game.state.player.member
    assert (member.neigong_id, member.neigong_level) == ("jichu_tuna", 1)
    assert (member.wugong_id, member.wugong_level) == ("jichu_quanjiao", 1)
    assert game.state.player.stats["xinde"] == content.config.start_stats["xinde"]


def test_the_level_step_waits_for_a_real_practice_not_for_having_the_art(content, world):
    """審查裁示 F1（現在是師父的第 5 步）：合成出來的那一門一到手就有了，這一步若只看「有沒有」一開始就成立、教不到練成；
    要它真的練到第三成：先換上、練一次還不算，練到第三成才算。"""
    from tianxia import prologue
    from tianxia.features.sense import sensing

    game = Game.new(content, "新人", rng=random.Random(0), world=world, prologue=True)
    game.world.open_season(content, now=0.0)
    for option in ("choice:0", "choice:0"):
        game.choose(option)
    game.view_tab("practice")
    game.choose("act:explore")
    got = sensing.current(game.state, content)
    order = [got[1].methods[j].attribute for j in got[0].order]
    game.choose(f"sense:{order.index('快')}")
    game.choose(sensing.LET_GO)
    game.slot_insight("jichu_quanjiao", "feng")  # 武學重構：在修練頁裝進基礎拳腳的槽
    index = [step.id for step in content.tutorial.steps].index("p5_level")
    assert game.state.player.tutorial_step == index and content.tutorial.steps[index].done_when.fused_level == 3
    assert [a.id for a in prologue.slotted_arts(game.state, content, world)] == ["jichu_quanjiao"]
    game.practice("武學")
    assert game.state.player.tutorial_step == index  # 裝了意境、練到第二成，還不算
    game.practice("武學")
    assert game.state.player.tutorial_step == index + 1  # 序章的步驟沒有「✔ 引導完成」；完成列只有師父多給的那一份
    assert game.state.player.guide_done == [prologue.GIVE_PIECE.format(name="風")]

def test_a_new_character_can_afford_the_first_practices_the_tutorial_asks_for(content):
    """練成花心得（武學與成長 4.2）：開局 20 點心得，第 1 成升第 2 成只花 2 點（每成 2N，企劃者 2026-10-07 方案 A），
    照引導去練一次練得起；心得見底時，訊息直接說差多少，新手才知道要去賺。"""
    game = Game.new(content, "測試俠客", rng=random.Random(0))
    member = game.state.player.member
    start = game.state.player.stats["xinde"]
    assert start >= team.practice_price(content, 1)
    msgs = game.practice("武學")
    assert member.wugong_level == 2 and "心得 -2" in msgs
    assert game.state.player.stats["xinde"] == start - 2
    game.state.player.stats["xinde"] = 0
    msgs = game.practice("武學")
    assert member.wugong_level == 2
    assert "要 4 點心得，你只有 0 點" in msgs[0] and "還差 4 點" in msgs[0]


def test_event_taught_arts_still_reach_a_character_whose_slots_are_full(content):
    """審查裁示 F2：開局兩個欄位都被基礎武學佔了，事件教的追風步、混元一氣不能因此學不到——進功法庫，附錄 B.1 說它們照舊拿得到。"""
    from tianxia import library
    from tianxia.models import Effect
    from tianxia.rules import apply_effect

    game = Game.new(content, "測試俠客", rng=random.Random(0))
    worn = (game.state.player.member.neigong_id, game.state.player.member.wugong_id)
    assert None not in worn
    for skill_id in ("zhuifeng", "hunyuan"):
        assert any(skill_id in (e.model_dump_json()) for e in content.events.values())  # 內容裡真的有事件教它
        msgs = apply_effect(Effect(learn_skills=[skill_id]), game.state, content, game.world)
        assert any("功法庫" in m for m in msgs), msgs
    assert {"zhuifeng", "hunyuan"} <= set(game.state.player.arts)
    assert (game.state.player.member.neigong_id, game.state.player.member.wugong_id) == worn
    assert {"zhuifeng", "hunyuan"} <= set(library.owned_arts(game.state))


def test_the_escort_lesson_stops_coming_back_once_the_art_is_in_the_library(content):
    """最終審查 Important 1：潁川「汝南鏢局」（交友、可重複）只在還不會追風步時出現，付 40 兩學。開局兩個欄位都是基礎武學，
    學到的追風步進功法庫；條件只看身上兩欄的話，這則會一直回來、第二次付錢什麼都學不到（100 → 60 → 20 兩）。"""
    from tianxia.rules import apply_effect, check_condition

    game = Game.new(content, "測試俠客", rng=random.Random(0))
    event = content.events["escort_teacher"]
    assert not event.once and "yingchuan" in event.locations and "socialize" in event.actions
    assert check_condition(event.condition, game.state, content)
    lesson = next(c for c in event.choices if "zhuifeng" in c.effect.learn_skills)
    apply_effect(lesson.effect, game.state, content, game.world)
    assert "zhuifeng" in game.state.player.arts  # 欄位滿了，收進功法庫
    assert not check_condition(event.condition, game.state, content)
    waterfall = next(c for c in content.events["waterfall"].choices if c.condition.skills_none == ["zhuifeng"])
    assert not check_condition(waterfall.condition, game.state, content)  # 瀑布怪客的偷學也不再出現


# ── 戰鬥難度曲線 ──────────────────────────────────────────


def _win_rate(content, squad_id: str, wugong_id: str | None = None, runs: int = 40, bare: bool = False) -> float:
    """新角色（開局就帶著 starter_skills 的兩門基礎武學）對 squad_id 的勝率；bare 先把兩門都清掉，wugong_id 換掉武學那一門。"""
    wins = 0
    for seed in range(runs):
        game = Game.new(content, "測試俠客", rng=random.Random(seed))
        if bare:
            game.state.player.member.neigong_id = game.state.player.member.wugong_id = None
        if wugong_id:
            game.state.player.member.wugong_id = wugong_id
        wins += fight(game.state, content, game.world, squad_id, random.Random(seed)).tier in ("大勝", "險勝")
    return wins / runs


def test_a_hero_with_no_martial_art_at_all_cannot_win_any_fight(content):
    """設計文件六.3：威力全靠武學，沒有武學的人誰都打不贏（開局送的兩門基礎武學清掉才是這個情況）。"""
    assert _win_rate(content, "dipi", bare=True) == 0.0


def test_a_freshly_started_hero_with_only_the_starter_arts_wins_sometimes_but_not_reliably(content):
    """審查裁示 F3：開局就有兩門基礎武學，對地痞流氓有得打但不穩（量過約四成）；練上去、換更強的功夫才是變強的路。"""
    rate = _win_rate(content, "dipi")
    assert 0 < rate < 0.9


def test_a_hero_with_a_signature_skill_beats_stray_bandits(content):
    wugong_id = next(s.id for s in content.skills.values() if s.kind == "武學")
    assert _win_rate(content, "dipi", wugong_id) >= 0.9


def test_a_hero_with_a_signature_skill_still_cannot_beat_bocai(content):
    wugong_id = next(s.id for s in content.skills.values() if s.kind == "武學")
    assert _win_rate(content, "fanjianglong", wugong_id) <= 0.05


# ── 戰後事件（正式季整合 2.5：改寫成不必剛打過一場的版本，「倒地的對手」改成「倒地的漢子」、拿掉 fight_tiers）──────────


def _after_a_fight(content, tier):
    """剛打完一場遊歷（結果是 tier）的新角色：站在有敵人的地方，戰鬥卡片指著那一場。"""
    from tianxia.state import BattleRecord, Fighter

    game = Game.new(content, "遊歷人")
    game.state.player.location = next(loc.id for loc in content.locations.values() if loc.enemies)
    game.state.battles.insert(0, BattleRecord(
        id=1, time=0.0, location="某地", kind="train", opponent="流寇散兵", ours=[Fighter(name="遊歷人", level=1)],
        tier=tier, our_power=40.0, difficulty=8.0,
    ))
    game.state.battle_card = 1
    return game


def _after_fight_events(content, tier):
    from tianxia.events import event_candidates

    game = _after_a_fight(content, tier)
    return {e.id for e in event_candidates(game.state, content, "train")}


@pytest.mark.parametrize("tier", ["大勝", "險勝", "僵持", "落敗"])
def test_the_fallen_man_follows_any_fight_now_that_the_text_no_longer_assumes_a_win(content, tier):
    """舊規則（沒蓋一類一顆的季）照舊在仗後面接戰後事件；文字改寫過、不再假設你剛打贏，所以不挑結果。"""
    after = _after_fight_events(content, tier)
    assert {"train_fallen_foe", "train_campfire"} <= after


# ── 事件檢定的難度帶（企劃者 2026-10-05「成功率毫無道理可言」）────────
# 開局五項屬性都是 5，`rules.check_chance` 是 50% ＋ 每點差 10%（不動，按鈕上顯示的成算就是它）。
# 所以難度帶跟著地點的危險度走：危險度 1 的地方（城鎮、官道、河畔）新角色有五到七成，
# 2 的地方要練過，3 的地方（營寨、祭壇、洞窟）明確是難的。事件出現在好幾個地方時取最危險的那個。
DIFFICULTY_BANDS = {1: (3, 6), 2: (4, 7), 3: (6, 8)}


def _event_danger(content, event):
    locs = list(event.locations) or [
        lid for lid, loc in content.locations.items() if set(event.tags) & set(loc.tags)
    ]
    return max((content.locations[lid].danger for lid in locs), default=1)


def _checks(content):
    """只看第一階：第二、三階的檢定有自己的難度帶（content.TIER_BANDS），開了門的人才抽得到。"""
    for event in content.events.values():
        if event.tier != 1:
            continue
        for choice in event.choices:
            if choice.check is not None:
                yield event, choice.check


def test_event_checks_stay_inside_the_band_for_their_danger(content):
    for event, check in _checks(content):
        low, high = DIFFICULTY_BANDS[_event_danger(content, event)]
        assert low <= check.difficulty <= high, (event.id, check.difficulty)


def test_a_new_character_has_even_odds_or_better_on_most_checks_in_safe_places(content):
    """危險度 1 的地方，九成以上的檢定新角色（屬性 5）有五成以上；難度 6（四成）留給刻意難的那幾個。"""
    safe = [check.difficulty for event, check in _checks(content) if _event_danger(content, event) <= 1]
    assert sum(d <= 5 for d in safe) / len(safe) >= 0.9


def test_most_checks_in_the_starting_region_give_a_new_character_five_to_seven_in_ten(content):
    start = region_of(content, content.scenario.start_location).id
    here = [
        check.difficulty for event, check in _checks(content)
        if any(
            region_of(content, lid).id == start
            for lid in (list(event.locations) or [
                lid for lid, loc in content.locations.items() if set(event.tags) & set(loc.tags)
            ])
        )
    ]
    # 屬性 5 對難度 3～5 ＝ 七成～五成；其餘是長社、嵩山深處、南華觀這類危險度 2、3 的地方
    assert sum(3 <= d <= 5 for d in here) / len(here) >= 0.75


def test_bocai_is_the_hardest_squad_by_difficulty(content):
    """代表大勢人物本人的隊伍（figure_<id>，T4）不算：難度跟著聲威走，見 tests/figures/test_figures.py。"""
    squads = [s for s in content.squads.values() if not s.id.startswith("figure_")]
    assert max(squads, key=lambda s: s.difficulty).id == "fanjianglong"


# ── 大地圖 ────────────────────────────────────────────────


TEXT_RE = re.compile(r'<text x="([-\d.]+)" y="([-\d.]+)" font-size="(\d+)"([^>]*)>([^<]*)</text>')
Box = tuple[float, float, float, float]


def _text_box(m: re.Match) -> Box:
    x, y, size, text = float(m[1]), float(m[2]), int(m[3]), html.unescape(m[5])
    anchor = re.search(r'text-anchor="(\w+)"', m[4])
    width = text_width(text, size)
    left = x - {"start": 0, "middle": width / 2, "end": width}[anchor[1] if anchor else "start"]
    return left, y - size * 0.85, left + width, y + size * 0.15


def _text_boxes(svg: str) -> list[tuple[str, Box]]:
    return [(html.unescape(m[5]), _text_box(m)) for m in TEXT_RE.finditer(svg)]


def _placed_texts(svg: str) -> list[tuple[str, Box, str | None]]:
    """地點的名字與小字（帶 data-loc，第三項是它屬於哪個地點）和山名（帶字距，第三項是 None）：
    大區名稱、大勢、河名的位置是內容寫死的，不是擺出來的，所以不在這裡。"""
    return [
        (html.unescape(m[5]), _text_box(m), owner[1] if owner else None)
        for m in TEXT_RE.finditer(svg)
        if (owner := re.search(r'data-loc="(\w+)"', m[4])) or "letter-spacing" in m[4]
    ]


def _touches_circle(box: Box, cx: float, cy: float, radius: float, allow: float = 1.0) -> bool:
    """文字範圍有沒有壓進圓裡（圓心到範圍最近的一點比半徑近超過 allow）。"""
    nearest_x, nearest_y = min(max(cx, box[0]), box[2]), min(max(cy, box[1]), box[3])
    return math.hypot(cx - nearest_x, cy - nearest_y) < radius - allow


def _overlaps(a: Box, b: Box, allow: float = 1.0) -> bool:
    return a[0] < b[2] - allow and b[0] < a[2] - allow and a[1] < b[3] - allow and b[1] < a[3] - allow


def _collisions(svg: str, canvas: Box) -> list[str]:
    texts = _text_boxes(svg)
    found = [f"{a}×{b}" for i, (a, box_a) in enumerate(texts) for b, box_b in texts[i + 1:] if _overlaps(box_a, box_b)]
    x0, y0, x1, y1 = canvas
    found += [f"{a} 出界" for a, (left, top, right, bottom) in texts if left < x0 - 1 or top < y0 - 1 or right > x1 + 1 or bottom > y1 + 1]
    return found


def _minimap_window(svg: str) -> Box:
    left, top, width, height = map(float, re.search(r'viewBox="([-\d.]+) ([-\d.]+) ([\d.]+) ([\d.]+)"', svg).groups())
    return left, top, left + width, top + height


@pytest.mark.parametrize("layer", ["situation", "enemies", "story", "routes"])
def test_world_map_labels_never_collide_or_leave_the_canvas_at_the_start(content, layer):
    game = Game.new(content, "測試俠客", rng=random.Random(0))
    canvas = (0, 0, content.map.width, content.map.height)
    odds = functools.cache(game.odds) if layer == "enemies" else None  # 迴圈裡 state 不變：每格勝算算一次
    for selected in [None, *(loc_id for _, loc_id in game.map_places())]:
        svg = render_map(game.state, content, layer, selected, odds)
        assert _collisions(svg, canvas) == [], selected


# 每個地點都當所在地、而且選定（玩家一打開地圖看到的就是這個）時，名字壓到「別的地點的圓盤」的次數上限。
# 圓盤半徑 14（13 加外圈的一半）。名字多了左右錯開、正上下、斜角幾種位置之後，只剩擠得沒有任何空位的地方
# 只好壓到邊緣（例如淯水河畔：貼著地圖左緣、新野就在右下，名字又長）。這個數字只准變少。
# 輿圖圖例浮層（圖例搬出 SVG、左下角不再留位置）之後重新量過：四層的數字跟搬走前一樣（0、1、0、1）；真實地圖上最低的地點在 y=1235，原本圖例佔的 y 1280～1326（局勢層有打擊記號那一行時從 1262 起）那一條從來沒有擠開過名字，連同打擊記號開著的局勢層一起逐張比對過、一張不差。剩下的一處是淯水河畔貼著左緣、新野在右下。
DISC_OVERLAPS = {"situation": 0, "enemies": 1, "story": 0, "routes": 1}


@pytest.mark.slow
@pytest.mark.parametrize("layer", list(DISC_OVERLAPS))
def test_current_place_marks_stay_clear_of_names_from_any_location(content, layer):
    """所在地的紅旗、紅圈與選定的圓圈上面不會有字（名字、小字、山名）；別的地點的圓盤也盡量不被名字壓到。"""
    game = Game.new(content, "測試俠客", rng=random.Random(0))
    game.state.player.visited.update(content.locations)  # 每個地點都去過：全都畫成圓盤
    game.state.world.flags.update(loc.unlock_flag for loc in content.locations.values() if loc.unlock_flag)
    left, top, right, bottom = BANNER_BOX
    red_ring, select_ring, disc = CURRENT_RING + 1, NODE_SIZE["current"] + 11.5, NODE_SIZE["visible"] + 1
    disc_overlaps = 0
    # 敵情層「最險」那行字的長短跟著誰最難對付走：這個測試量的是版面，所以勝算固定成全部必敗（開局送武學之前，
    # 新角色看到的就是這樣）；開局帶著基礎武學時最險的換成官軍巡騎、字更長，北邙山那行會壓到白馬寺的紅旗（版面的老毛病）
    odds = (lambda squad_id: "必敗") if layer == "enemies" else None
    for loc in content.locations.values():
        game.state.player.location = loc.id
        svg = render_map(game.state, content, layer, loc.id, odds)
        for text, box, owner in _placed_texts(svg):
            assert not _overlaps(box, (loc.x + left, loc.y + top, loc.x + right, loc.y + bottom)), (loc.id, text, "紅旗")
            assert not _touches_circle(box, loc.x, loc.y, red_ring), (loc.id, text, "紅圈")
            assert not _touches_circle(box, loc.x, loc.y, select_ring), (loc.id, text, "選定的圓圈")
            if owner is None:  # 山名的位置是內容定的：要整個在外框裡面（燕山貼著上緣，往下挪）
                assert _inside_frame(box, content), (loc.id, text, "壓到外框")
            if owner is not None:
                disc_overlaps += sum(
                    _touches_circle(box, other.x, other.y, disc)
                    for other in content.locations.values()
                    if other.id not in (loc.id, owner) and not other.prologue_only  # 草廬的圓盤只有站在那裡的人看得到，別處不畫
                )
    assert disc_overlaps <= DISC_OVERLAPS[layer]


def _inside_frame(box: Box, content) -> bool:
    """字整個在外框裡面那條線之內（左右上下各 FRAME_INSIDE），不壓到外框。地點名字不檢查這個：
    貼著地圖邊的地點（大將軍府、淯水河畔）名字要是不准碰外框，就只能壓到隔壁的圓盤，那個比較糟。"""
    inside = FRAME_INSIDE - 1
    return box[0] >= inside and box[1] >= inside and box[2] <= content.map.width - inside and box[3] <= content.map.height - inside


def _disc_overlaps(game, content, svg: str, texts: list[tuple[str, Box, str | None]]) -> list[tuple[str, str]]:
    """字壓到「別的地點」的圓盤（摸清的地點才有圓盤）：回傳（字, 被壓到的地點）。"""
    from tianxia.atlas import KNOWN, views

    seen = views(game.state, content)
    disc = NODE_SIZE["visible"] + 1
    here = game.state.player.location
    return [
        (text, other.id) for text, box, owner in texts for other in content.locations.values()
        if other.id not in (here, owner) and seen[other.id] in KNOWN and _touches_circle(box, other.x, other.y, disc)
    ]


def test_every_join_point_has_a_name_on_the_map_from_the_first_screen(content):
    """FB-091：師父的話與引薦人都叫人去某個投靠點，輿圖上卻沒有它的名字——黃巾別部營寨（離潁川最近的黃巾投靠點）沒標 important，
    出了視野就只是一個沒名字的點。投靠點＝每個陣營的 join_at，加上每個屬於陣營的門派的所在地（拜入門派也算投靠），從內容算出來、不寫死 id。
    新角色站在起點、視野之內的已經看得到名字（長社離潁川兩站），視野之外的一定要標 important（才有名字）。"""
    from tianxia import atlas

    joins = {loc for f in content.scenario.factions for loc in f.join_at}
    joins |= {content.sects[s].location for f in content.scenario.factions for s in f.sects}
    assert len(joins) >= 9
    game = Game.new(content, "測試俠客", rng=random.Random(0))
    views = atlas.views(game.state, content)
    nameless = sorted(loc for loc in joins if not content.locations[loc].important and views[loc] == "dot")
    assert nameless == []
    assert content.locations["huangjin_camp"].important  # 離潁川最近的黃巾投靠點，在起點的視野之外


def test_a_new_player_at_the_first_fight_sees_the_camp_next_door(content):
    """新手引導叫玩家去潁川郊野歷練：打開敵情時「最險」那行不能蓋住隔壁黃巾別部營寨的圓盤（蓋住的那一半點下去會選錯地點）。"""
    game = Game.new(content, "測試俠客", rng=random.Random(0))
    game.state.player.visited.update(["yingchuan", "yingchuan_wilds", "yingshui", "changshe", "songshan_foot", "yingchuan_academy", "huangjin_camp"])
    game.state.player.location = "yingchuan_wilds"
    for selected in ("yingchuan_wilds", "huangjin_camp"):  # 打開地圖時選的是所在地；點了營寨之後選的是營寨
        svg = render_map(game.state, content, "enemies", selected, game.odds)
        assert "最險" in svg
        assert _disc_overlaps(game, content, svg, _placed_texts(svg)) == [], selected


def _owner_by_name(content, text: str) -> str | None:
    """小地圖的字沒有 data-loc（點不到）：照字裡的地名認是哪個地點的（視窗邊緣的「↘ 荒丘」是指向荒丘的）。"""
    names = [loc for loc in content.locations.values() if loc.name in text]
    return max(names, key=lambda loc: len(loc.name)).id if names else None


# 全圖開放時小地圖上每個已開放的地點都有圓盤與名字，名字壓到「別的地點的圓盤」的地方（只准變少）：
# 洛陽官道——嵩山腳貼著視窗右緣，名字只能往左擺，壓到嵩山深處圓盤的一角（大地圖那邊同 DISC_OVERLAPS 的做法）。
# 全圖開放之前，什麼地方都去過的人從洛陽官道看出去就是這樣（另外還有南陽郊野的「↑ 白馬寺」壓到南華觀），不是新的毛病。
MINI_DISC_OVERLAPS_OPEN = 1


def test_minimap_with_the_whole_map_open_never_collides_from_any_location(content):
    game = Game.new(content, "測試俠客", rng=random.Random(0))
    overlaps = []
    for loc_id in content.locations:
        game.state.player.location = loc_id
        svg = render_minimap(game.state, content)
        assert _collisions(svg, _minimap_window(svg)) == [], loc_id
        texts = [(text, box, _owner_by_name(content, text)) for text, box in _text_boxes(svg)]
        overlaps += _disc_overlaps(game, content, svg, texts)
    assert len(overlaps) <= MINI_DISC_OVERLAPS_OPEN, overlaps


def test_regions_reference_real_trends(content):
    trend_ids = {t.id for t in content.scenario.trends}
    for region in content.map.regions:
        assert set(region.trends) <= trend_ids, region.id


def test_every_location_belongs_to_a_region(content):
    from tianxia.atlas import region_of

    for loc_id in content.locations:
        assert region_of(content, loc_id) is not None, loc_id


def test_real_content_defines_the_three_factions_and_the_battle_uses_them(content):
    assert [f.id for f in content.scenario.factions] == ["guan", "huang", "haoqiang"]
    sides = {f.id for f in content.battles["huangjin_showdown"].factions}
    assert sides <= {f.id for f in content.scenario.factions}


def test_the_showdown_gives_scattered_players_time_to_gather(content):
    """集結 30 分鐘不變（人少、上線時間不一的伺服器也來得及到場）；每回合 3 分鐘（Joy 2026-10-19 從 5 分鐘改）。

    原本是 5 分鐘，理由是「讓散在各處的人來得及到場」。改 3 分鐘的那一次有量過代價：10-19 的廣宗決戰
    九回合實際花了 117、151、106、199、105、138、117、265、55 秒（平均 139），所以 3 分鐘會截斷其中兩個
    回合（199、265 秒）、那兩回合有人會被代選保守行動；省下的等待約 104 秒。這個取捨由企劃者拍板。
    """
    showdown = content.battles["huangjin_showdown"]
    assert showdown.muster_seconds == 30 * 60
    assert showdown.round_seconds == 3 * 60


def test_the_showdown_is_three_acts_of_three_rounds_and_ends_early_at_90_or_10(content):
    """戰鬥系統設計 3.2（FB-016）：三幕各 3 回合、共 9 回合（每回合最多 5 分鐘，約 45 分鐘）；
    戰局到 90 以上或 10 以下就提前收場。"""
    showdown = content.battles["huangjin_showdown"]
    assert (len(showdown.acts), showdown.rounds_per_act) == (3, 3)
    from tianxia.features.battle.instance import CENTER

    assert (CENTER + showdown.decisive_margin, CENTER - showdown.decisive_margin) == (90, 10)  # 提前收場看中線 50（戰鬥系統 5.3）


def test_nobody_can_join_a_faction_at_the_start_location(content):
    """伺服器假人設計第八節第 3 項：開局地點不設投靠點，不然所有人一開場就全投了官軍。"""
    start = content.scenario.start_location
    assert all(start not in f.join_at for f in content.scenario.factions)


def test_each_side_of_the_war_wants_the_yellow_turbans_to_go_its_way(content):
    """官軍把三條戰線往 0 壓、黃巾往 100 推（第一季設計 4.4、總計畫 T1）；豪強依附其中一軍、沒有自己的目標（割據 2026-10-31 拿掉）。"""
    goals = {f.id: f.goals for f in content.scenario.factions}
    fronts = ("yingru", "nanyang", "jizhou")
    assert goals == {"guan": dict.fromkeys(fronts, -1), "huang": dict.fromkeys(fronts, 1), "haoqiang": {}}


# 遊歷推大勢：數字跟遷移前一模一樣，鍵換成所在大區的戰線；洛陽沒有戰況，寫 front
EXPECTED_TRAINING = {
    "changshe": {"yingru": -1}, "luoyang_road": {"front": -1}, "mengjin_ford": {"front": 1},
    "nanyang_huangjin_camp": {"nanyang": -2}, "yu_river": {"nanyang": -1}, "nanyang_wilds": {"nanyang": -1},
    "runan_wilds": {"yingru": -1}, "huangjin_camp": {"yingru": -2}, "juma_river": {"jizhou": -1},
    "yanshan_foot": {"jizhou": -1}, "julu_altar": {"jizhou": -2}, "guangzong": {"jizhou": -2},
    "luzhi_camp": {"jizhou": 1}, "xiaquyang": {"jizhou": -1}, "baima_ford": {"jizhou": 1},
    "guan_camp": {"yingru": 2},  # 官軍大營（FB-184）：官軍在潁川一帶的操練點，量同黃巾別部營寨、方向相反
}


def test_real_content_fronts(content):
    """三條戰線的起始值與權重照第一季設計 4.1（割據 2026-10-31 拿掉）；大區對戰線；遊歷指向所在戰線；
    虛擬玩家與決戰結果改推潁川汝南（數字不變）。"""
    trends = {t.id: t for t in content.scenario.trends}
    starts = {key: trends[key].start for key in ("yingru", "nanyang", "jizhou")}
    assert starts == {"yingru": 40, "nanyang": 35, "jizhou": 55}
    assert trends["huangjin"].derived == {"yingru": 0.35, "nanyang": 0.25, "jizhou": 0.40}
    assert trends["huangjin"].start == 25 and not trends["huangjin"].season_one
    assert all(trends[key].season_one for key in ("yingru", "nanyang", "jizhou"))
    assert {r.id: r.front for r in content.map.regions} == {
        "youzhou": "jizhou", "jizhou": "jizhou", "luoyang": None, "yingru": "yingru", "nanyang": "nanyang",
    }
    assert {r.id: r.trends for r in content.map.regions} == {
        "youzhou": ["jizhou"], "jizhou": ["jizhou"], "luoyang": [], "yingru": ["yingru", "yuxi"], "nanyang": ["nanyang"],
    }
    assert {lid: loc.train_trend for lid, loc in content.locations.items() if loc.train_trend} == EXPECTED_TRAINING
    for lid, pushes in EXPECTED_TRAINING.items():
        assert set(pushes) == {region_of(content, lid).front or "front"}, lid
    assert [s.trend for s in content.scenario.sim_players] == [{"yingru": 1}, {"yingru": -1}, {"yuxi": 2}]
    outcomes = [o.trend_delta for o in content.battles["huangjin_showdown"].outcomes]
    assert outcomes == [{"yingru": -35}, {"yingru": 25}, {"yingru": -5}]


def test_the_playtest_admin_is_rayal(tmp_path, monkeypatch):
    """驗的是版控內容只帶 Rayal，所以要先隔開這台機器自己的 `.local/admins.txt` 與 `TIANXIA_ADMINS`
    （那兩個是附加在名單上的，不隔開的話凡是設過本機管理者的機器都會失敗）。"""
    from tianxia import content as content_mod

    monkeypatch.setattr(content_mod, "ADMINS_FILE", tmp_path / "nope.txt")
    monkeypatch.delenv("TIANXIA_ADMINS", raising=False)
    assert load_content(CONTENT_DIR).config.admins == ["Rayal"]

def test_enemy_squads_are_marked_with_the_designers_factions(content):
    factions = {  # 本人的隊伍見 test_figures；運糧隊（截糧、護糧，T6）見 test_orders
        sid: s.faction for sid, s in content.squads.items()
        if not sid.startswith("figure_") and not sid.endswith("_grain_convoy")
    }
    assert {sid for sid, f in factions.items() if f == "huang"} == {
        "louluo", "shuikou", "toumu", "shanzei", "fanjianglong", "taiping_lishi", "huangjin_sishi",
    }
    assert {sid for sid, f in factions.items() if f == "guan"} == {"guishou", "guan_patrol", "jun_bing", "beijun_wuzu", "liangzhou_cavalry"}
    assert {sid for sid, f in factions.items() if f == "haoqiang"} == {"xuantie_dizi", "wubao_buqu", "yiyong"}


def test_season_one_tells_the_dialogue_model_when_it_is(content):
    note = content.scenario.era_note
    assert "184" in note and "諸葛亮" in note and "赤壁" in note


def test_every_figure_has_an_audience_threshold(content):
    figures = {cid: ch.audience_fame for cid, ch in content.characters.items() if ch.deep_interaction and cid not in content.heroines}
    newcomers = {"fuxie", "qinjie", "buji", "liupi", "wangyun", "gongsunzan", "tangzhou", "xuchu", "zhangyan", "xushao", "xunyu",
                 "huatuo", "zhangrang"}  # 大勢人物擴充：門檻低（華佗、唐周誰都見），不排進下面那條
    assert len(figures) == 31 and all(fame > 0 for cid, fame in figures.items() if cid not in newcomers)
    assert figures["liubei"] < figures["caocao"] < figures["yuanshao"] < figures["luzhi"] < figures["huangfusong"] < figures["zhangjiao"]


def test_figure_dialogue_runs_on_gemma4_without_thinking_or_repetition_penalties(content):
    """2026-10-03 實測：gemma4 這一家內容最好；重複懲罰會讓它夾英文、關掉思考才不會每輪多等。

    2026-10-13 從 26b 換成 12b（企劃者決定，量法見 docs/superpowers/feedback/2026-10-13-模型評選-12b.md）：
    **挑模型的第一條是「裝得進顯卡」**。26b 是 17.4 GiB、這台的卡只有 12 GiB，固定 24% 的層跑在 CPU，
    一輪對話 13~15 秒而且顯卡一次只服務一件——20 個人裡只要 3 個同時對話，第 3 個之後就撞逾時被取消。
    12b 是 7.2 GiB、100% GPU，一輪 6~9 秒。代價是分辨機智與平庸退了一截，靠 event_llm 的分數檔位補大半。
    這一條鎖的是「決定」而不是「數字」：真要換模型，連 event_llm.SYSTEM_PROMPT 的錨點一起評估過再改。"""
    cfg = content.config
    assert cfg.ollama_model == "gemma4:12b"
    assert cfg.ollama_think is False
    assert cfg.ollama_repeat_penalty == 1.0 and cfg.ollama_presence_penalty == 0.0 and cfg.ollama_frequency_penalty == 0.0


# ── 時刻表（計畫 T2；時刻表結算文件第五節）────────────────────────────


def test_real_timetable_matches_settlement_doc():
    """12 件大事照結算文件第五節的週次；固定 3 件、決戰 3 件、最後是季末。照原本的 12 週週次載入（預設設定；7 天、21 天季
    另外照 real7／real 欄換算到季曆的天，見 tests/figures/test_week7_season.py、test_season21_frame.py）。"""
    c = real_content()
    events = {e.id: e for e in c.timetable}
    assert len(c.timetable) == 12
    assert [(e.week, e.kind) for e in c.timetable] == [
        (1, "fixed"), (2, "fixed"), (3, "roll"), (4, "roll"), (6, "showdown"), (7, "roll"), (7, "fixed"),
        (8, "roll"), (9, "showdown"), (10, "roll"), (11, "showdown"), (12, "finale"),
    ]
    assert [e.id for e in c.timetable if e.kind == "fixed"] == ["uprising", "court_mobilizes", "qinjie_slays_zhangmancheng"]
    assert [e.id for e in c.timetable if e.kind == "showdown"] == ["changshe_fire", "wancheng", "guangzong"]
    assert c.timetable[-1].id == "xiaquyang"

    zhang = events["zhangmancheng_wan"].outcomes  # 張曼成「成」南陽 +8，「不成」−5 且張曼成（不在時是接手的人）受挫
    assert zhang["成"].trends == {"nanyang": 8} and not zhang["成"].figures
    assert zhang["不成"].trends == {"nanyang": -5} and zhang["不成"].figures["@人物:zhangmancheng"].fate == "受挫"
    guangzong = events["guangzong"].outcomes["guan:大勝"]  # 廣宗官軍大勝：冀州 −20、張梁（不在時是接手的人）退場
    assert guangzong.trends == {"jizhou": -20} and guangzong.figures["@人物:zhangliang"].fate == "退場"
    changshe = events["changshe_fire"].outcomes  # 長社四格：15／8
    assert {k: o.trends["yingru"] for k, o in changshe.items()} == {
        "guan:大勝": -15, "guan:險勝": -8, "huang:大勝": 15, "huang:險勝": 8,
    }
    assert changshe["huang:大勝"].chance_mods == {"luzhi_siege": -0.10} and changshe["huang:大勝"].trends["jizhou"] == 5
    assert set(events["wancheng"].outcomes) == {  # 宛城甲、乙兩版共 8 格
        f"{v}:{side}:{tier}" for v in ("甲", "乙") for side in ("guan", "huang") for tier in ("大勝", "險勝")
    }
    qinjie = events["qinjie_slays_zhangmancheng"]  # 朱儁到任南陽，條件是皇甫嵩還在潁川（濃縮版內容表 1.3）
    assert qinjie.skip_if_out == "zhangmancheng" and set(qinjie.outcomes) == {"甲:fixed", "乙:fixed"}
    zhujun = qinjie.outcomes["甲:fixed"].figures["zhujun"]
    assert (zhujun.fate, zhujun.front, zhujun.location, zhujun.only_if) == ("到任", "nanyang", "wan_city", {"huangfusong": "yingru", "zhujun": "yingru"})  # 8.11：朱儁也要在潁川
    assert zhujun.note == "右中郎將朱儁也領兵南下，往宛城去了。"
    assert events["luzhi_jailed"].base_chance == 0.5 and events["luzhi_jailed"].front is None
    assert events["luzhi_jailed"].lock_result == {"huang": "成", "guan": "不成"}
    assert events["zhangjiao_dies"].lock_result == {"guan": "成", "huang": "不成"}


def test_real_endings_valid(content):
    """第一季的四種結局（第一季設計 13.1，不含玉璽；群雄並起、豪強坐大 2026-10-31 跟豪強第三方一起拿掉）照順序；beta 的保底照舊；
    季末大事的三種句子（時刻表結算第 12 週）。"""
    s1 = [e for e in content.scenario.endings if e.season_one and not e.mandate]  # 天命結局（玉璽二）另外驗
    assert [e.title for e in s1] == ["黃天當立（無璽）", "黃巾平定", "黃巾坐地", "黃巾敗退"]
    assert [e.stance_min or e.stance_max for e in s1[:2]] == [{"huang": 85}, {"huang": 15}]
    assert [e.stance_top for e in s1[2:]] == ["huang", "guan"]
    assert s1[3].text == "下曲陽破了，可冀州的山裡仍有黃旗。"
    for ending in s1[:2]:  # 決定性勝利第 10 週起才收（企劃者 2026-10-05）：提示不能說「當場收場」卻讓人空等五週（T9 審查 I1）
        assert f"第 {content.config.decisive_from_week} 週起" in ending.hint, ending.hint
    assert [e.hint for e in s1] == [  # 濃縮版內容表第七節（2026-10-05 審過）：一律照狀態列的「態勢」講
        "第 10 週起，黃巾的態勢一到 85，這一季當場收場。",
        "第 10 週起，官軍的態勢一到 85，這一季當場收場。",
        "到了季末，黃巾的態勢最高。",
        "到了季末，官軍的態勢最高。",
    ]
    beta = [e for e in content.scenario.endings if not e.season_one]
    assert beta[-1].id == "default"
    finale = next(e for e in content.timetable if e.kind == "finale")
    assert finale.preface == "史書上，皇甫嵩攻下曲陽，斬張寶，黃巾之亂至此平定。這一次……"
    assert finale.early_preface == "戰事提前收束。"
    assert finale.out_lines == {"dongzhuo": "董卓兵敗，涼州軍元氣大傷。"}
    assert finale.ending_chronicle == "甲子年冬，第一季黃巾之亂落幕：{結局}。"
    assert [e.title for e in content.scenario.endings if e.mandate] == ["漢室重光", "黃天當立"]  # 天命結局（玉璽二）


def test_wancheng_after_a_government_win_reads_that_the_turbans_withdrew(content):
    """濃縮版內容表 4.7：宛城之戰官軍打贏（甲版破城、乙版解圍，大勝險勝都算）寫 wancheng_guan_holds，
    宛城的描寫換成「黃巾退了」那一段，排在第 3 週的版本描寫前面；黃巾打贏的四格不寫。"""
    outcomes = next(e for e in content.timetable if e.id == "wancheng").outcomes
    for key, outcome in outcomes.items():
        holds = "wancheng_guan_holds" in outcome.world_flags_add
        assert holds == (":guan:" in key), key
    wan = content.locations["wan_city"]
    text = "南陽郡治，黃巾退了。城牆上到處是刀砍火燒的痕跡，郡兵正忙著修補；城中人人都在說，那位江東來的將領是怎麼帶頭打贏這一仗的。"
    assert wan.desc_when[0].world_flag == "wancheng_guan_holds" and wan.desc_when[0].text == text
    for version in ("wan_version_jia", "wan_version_yi"):
        assert wan.describe({version, "wancheng_guan_holds"}) == text
        assert wan.describe({version}) != text


def test_real_timetable_runs_a_whole_condensed_season():
    """7 天季把真實內容的一季從頭推到尾：除了季末（T9），每件大事都結算一次、照先後。這裡沒有 store，三場決戰開不了
    集結：長社、宛城在之後那件大事結算之前照起點結算（T8 fix round 1），廣宗之後沒有大事、等到收季前才結算（fix round 0）。"""
    import random as _random

    from tianxia.state import GameState, PlayerState
    from tianxia.world import advance_world_state
    from tianxia.world_state import fresh_season

    c = real_content("week7")
    c.scenario.sim_players, c.scenario.thresholds, c.scenario.world_events = [], [], []  # 只看時刻表：舊聲勢門檻收季另外測
    state = GameState(player=PlayerState(name="", location=c.scenario.start_location, stats={}, stamina=0),
                      world=fresh_season(c))
    msgs = advance_world_state(state.world, c, c.config.season_days * 86400, _random.Random(0))
    expected = [e.id for e in c.timetable]  # timetable.json 照週次排；季末那件（下曲陽）收季時由 T9 寫在最後
    assert list(state.world.timeline) == expected and state.world.showdowns_waiting == []
    assert state.world.timeline["xiaquyang"].key == state.world.ending_id
    assert state.world.timeline["guangzong"].time == state.world.time  # 廣宗之後沒有大事：收季前才結算
    announced = len(expected) - (state.world.timeline["qinjie_slays_zhangmancheng"].key == "skip")
    assert sum(m.startswith("【江湖大事】") for m in msgs) == announced
    assert state.world.ended  # 季末照舊收季（T9 換成下曲陽）


# ── 時刻表：有人鎖定時的公告（伏筆文件 3.4、5.4；2026-10-04 S1 的四欄表）──────────────────
#
# 組法：具名的一段＋這一檔（大勝或險勝）的結果句＋搶輸的一筆＋豪強的一筆；「波才北上」由 note 接、只出現一次。
# 下面三張表是照伏筆文件逐字抄的（具名的一段、大勝接、險勝接、搶輸的一筆），不是從 content 反推；「這一次」那半句
# 寫到的人照濃縮版內容表第八節（FB-042）改成人物欄位，長社黃巾勝的「潁川交給了朱儁」移到朱儁那筆人物效果的 note。

SHOWDOWN_NAMED = {
    ("changshe_fire", "", "guan"): "史書上，皇甫嵩趁夜縱火，大破波才於長社。這一次，{name} 讓史書沒有落空：葦束膏油早已備下，風起之時火光燭天。",
    ("changshe_fire", "", "huang"): "史書上，皇甫嵩趁夜縱火，大破波才於長社。這一次，{name} 看破了火攻，先一步勸{人物:bocai}移營，那一夜燒的是一座空營。",
    ("wancheng", "甲", "guan"): "史書上，孫堅身當一面，登城先入，大破宛城。這一次，{name} 帶著一隊人跟在{人物:sunjian}身後，從東北角新補的城牆攀了上去。",
    ("wancheng", "甲", "huang"): "史書上，孫堅先登，宛城被破。這一次，城裡的糧倉是滿的，{name} 一袋一袋囤下的糧讓宛城撐過了最難的一個月。",
    ("wancheng", "乙", "guan"): "這一次，宛城在官軍手裡。黃巾圍城數十日，{name} 跟著{人物:sunjian}在一個雨夜縋城而出，直撲黃巾連營。",
    ("wancheng", "乙", "huang"): "圍城的黃巾糧足，城裡的官軍先斷了糧。{name} 替{人物:zhaohong}囤下的糧，比攻城梯還管用，宛城開了門。",
}
SHOWDOWN_TIER = {  # 大勝接、險勝接。長社黃巾大勝的「波才分兵北上」不在這裡：那一句在 note 上，不論有沒有鎖定都接
    ("changshe_fire", "", "guan"): ("騎都尉曹操的援兵恰好趕到，{人物:bocai}的草營燒成一片火海。", "只是風向不定，火只燒了半座營，{人物:bocai}敗走陽翟。"),
    ("changshe_fire", "", "huang"): ("黃巾反從上風殺出，{人物:huangfusong}重挫退走。", "黃巾趁亂反撲，官軍折損甚重，{人物:huangfusong}重挫退走。"),
    ("wancheng", "甲", "guan"): ("城門從裡面打開，{人物:zhaohong}死在亂軍之中。", "宛城是破了，可{人物:zhaohong}帶著殘部從南門突圍。"),
    ("wancheng", "甲", "huang"): ("官軍的雲梯一架架被推倒，{官軍主將}的兵先散了。", "宛城守住了，只是城裡的糧也快見底了。"),
    ("wancheng", "乙", "guan"): ("{人物:zhaohong}死在亂軍之中，圍城不攻自解。", "黃巾的連營被衝亂，{人物:zhaohong}退兵三十里。"),
    ("wancheng", "乙", "huang"): ("{官軍主將}的援軍晚到了一步。", "但黃巾也死傷慘重。"),
}
SHOWDOWN_LOSER = {  # 搶輸的一筆；乙版沒有
    ("changshe_fire", "", "guan"): "黃巾的 {loser} 曾看破火攻、勸{人物:bocai}移營，可惜晚了一步。",
    ("changshe_fire", "", "huang"): "官軍的 {loser} 費盡心思備下的火具，燒掉的只是幾頂空帳。",
    ("wancheng", "甲", "guan"): "黃巾的 {loser} 送進城的糧，最後沒能派上用場。",
    ("wancheng", "甲", "huang"): "{人物:sunjian}帶著 {loser} 攀上東北角，城頭的守兵卻吃得飽、站得穩。",
}
SHOWDOWN_CELLS = [(eid, ver, side, tier) for (eid, ver, side) in SHOWDOWN_NAMED for tier in ("大勝", "險勝")]


def _cell_key(ver: str, side: str, tier: str) -> str:
    return f"{ver}:{side}:{tier}" if ver else f"{side}:{tier}"


def _announce(event_id, key, *, version="", lock=None, losers=(), commander=None):
    """用真實內容（週末設定）結算一件決戰，回傳公告那一段。lock 是 (陣營, 名號)；losers 是 [(陣營, 名號)]。
    commander 換掉的是 figures.commander（{官軍主將}，以及人物欄位寫到的人不在時找的接手者）。"""
    from tianxia import figures, timetable
    from tianxia.models import FigureChange
    from tianxia.state import GameState, Lock, PlayerState
    from tianxia.world_state import fresh_season

    c = real_content("week7")
    state = GameState(player=PlayerState(name="", location=c.scenario.start_location, stats={}, stamina=0),
                      world=fresh_season(c))
    if version:  # 宛城的版本看「張曼成攻殺南陽太守」那件的結果
        state.world.timeline["zhangmancheng_wan"] = timetable.TimelineResult(key={"甲": "成", "乙": "不成"}[version], time=0.0)
        figures.apply(state, c, "zhangmancheng", FigureChange(fate="退場"))  # 第 7 週秦頡斬張曼成，趙弘接下南陽
    if lock is not None:
        state.world.locks[event_id] = Lock(side=lock[0], name=lock[1], time=0.0)
        state.world.lock_losers[event_id] = [Lock(side=s, name=n, time=1.0) for s, n in losers]
    event = next(e for e in c.timetable if e.id == event_id)
    with mock.patch.object(figures, "commander", lambda *a: commander):
        msgs = timetable.resolve(state, c, event, random.Random(0), key=key)
    assert len(msgs) == 1 and msgs[0].startswith("【江湖大事】")
    return msgs[0].removeprefix("【江湖大事】"), c


def test_every_locked_showdown_cell_is_the_named_part_plus_that_tiers_result_sentence():
    """長社四格、宛城八格：locked_text ＝ 具名的一段＋這一檔的結果句，只有贏家那一方有；搶輸的一筆照表，乙版沒有。"""
    c = real_content("week7")
    events = {e.id: e for e in c.timetable}
    assert len(SHOWDOWN_CELLS) == 12
    for eid, ver, side, tier in SHOWDOWN_CELLS:
        outcome = events[eid].outcomes[_cell_key(ver, side, tier)]
        named, (big, narrow), loser = SHOWDOWN_NAMED[eid, ver, side], SHOWDOWN_TIER[eid, ver, side], SHOWDOWN_LOSER.get((eid, ver, side))
        assert outcome.locked_text == {side: named + (big if tier == "大勝" else narrow)}, (eid, ver, side, tier)
        assert outcome.loser_text == ({side: loser} if loser else {}), (eid, ver, side, tier)


def test_no_locked_announcement_is_left_with_an_ellipsis():
    """S1 節錄時的「……」不是定稿；真實內容所有具名公告與搶輸的一筆都寫完整。"""
    c = real_content("week7")
    for e in c.timetable:
        for key, o in e.outcomes.items():
            for text in [*o.locked_text.values(), *o.loser_text.values(), o.text, o.note]:
                assert "……" not in text, (e.id, key, text)


def test_changshe_guan_lock_narrow_win_reads_named_part_then_the_narrow_sentence_then_the_loser_line():
    text, _ = _announce("changshe_fire", "guan:險勝", lock=("guan", "甲"), losers=[("huang", "乙")])
    assert text == (
        "史書上，皇甫嵩趁夜縱火，大破波才於長社。這一次，甲 讓史書沒有落空：葦束膏油早已備下，風起之時火光燭天。"
        "只是風向不定，火只燒了半座營，波才敗走陽翟。"
        "黃巾的 乙 曾看破火攻、勸波才移營，可惜晚了一步。"
        "草澤裡的人，逃出來一半。"  # 章回抉擇改版（2026-12-04）：全服那一行，官軍險勝的起點
    )


def test_changshe_guan_lock_big_win_names_the_reinforcement_and_the_losers():
    text, _ = _announce("changshe_fire", "guan:大勝", lock=("guan", "甲"), losers=[("huang", "乙"), ("huang", "丙")])
    assert text == (
        "史書上，皇甫嵩趁夜縱火，大破波才於長社。這一次，甲 讓史書沒有落空：葦束膏油早已備下，風起之時火光燭天。"
        "騎都尉曹操的援兵恰好趕到，波才的草營燒成一片火海。"  # 8.11：人名寫進「這一次」那半句
        "黃巾的 乙、丙 曾看破火攻、勸波才移營，可惜晚了一步。"
        "草澤裡的人，沒幾個逃得出來。"  # 全服那一行：官軍大勝的起點
    )


def test_changshe_huang_lock_big_win_says_the_northward_march_exactly_once():
    text, _ = _announce("changshe_fire", "huang:大勝", lock=("huang", "甲"), losers=[("guan", "乙")])
    assert text.count("波才分兵北上") == 1
    assert text == (
        "史書上，皇甫嵩趁夜縱火，大破波才於長社。這一次，甲 看破了火攻，先一步勸波才移營，那一夜燒的是一座空營。"
        "黃巾反從上風殺出，皇甫嵩重挫退走。"
        "潁川得手之後，波才分兵北上，往廣宗去了。"  # 北上是這一檔結果句的一部分（S1 表），排在搶輸的一筆前面
        "留在潁川的官軍，由朱儁收拾殘局。"  # 朱儁那筆人物效果的 note（FB-042；8.11 改字），接在這一格的 note 之後
        "官軍的 乙 費盡心思備下的火具，燒掉的只是幾頂空帳。"
        "草澤裡的人，多半逃了出來。"  # 全服那一行：黃巾贏的起點
    )
    unlocked, _ = _announce("changshe_fire", "huang:大勝")  # 沒人鎖定的黃巾大勝：note 照樣接、也只有一次
    assert unlocked.count("波才分兵北上") == 1 and unlocked.endswith("潁川得手之後，波才分兵北上，往廣宗去了。留在潁川的官軍，由朱儁收拾殘局。草澤裡的人，多半逃了出來。")


def test_changshe_huang_lock_narrow_win_has_no_northward_march():
    text, _ = _announce("changshe_fire", "huang:險勝", lock=("huang", "甲"))
    assert text == (
        "史書上，皇甫嵩趁夜縱火，大破波才於長社。這一次，甲 看破了火攻，先一步勸波才移營，那一夜燒的是一座空營。"
        "黃巾趁亂反撲，官軍折損甚重，皇甫嵩重挫退走。"
        "留在潁川的官軍，由朱儁收拾殘局。"  # 黃巾險勝原本沒有這一句，FB-042 一起補上（8.11 改字）
        "草澤裡的人，多半逃了出來。"  # 全服那一行：黃巾贏的起點
    )


def test_wancheng_yi_huang_lock_big_win_fills_the_commander_and_has_no_loser_line():
    text, _ = _announce("wancheng", "huang:大勝", version="乙", lock=("huang", "甲"), losers=[("guan", "乙")], commander="zhujun")
    assert text == (
        "圍城的黃巾糧足，城裡的官軍先斷了糧。甲 替趙弘囤下的糧，比攻城梯還管用，宛城開了門。"
        "朱儁的援軍晚到了一步。"  # {官軍主將} 填朱儁；乙版沒有搶輸的一筆，所以官軍的乙不出現
        "宛城城南那幾條街，大半還在。"  # 章回抉擇改版（2026-12-08）：全服那一行，黃巾贏的起點
    )
    assert "{" not in text and "乙" not in text


def test_wancheng_jia_lock_cells_fill_the_commander_slot_and_keep_the_loser_line():
    text, _ = _announce("wancheng", "huang:險勝", version="甲", lock=("huang", "甲"), losers=[("guan", "乙")], commander="zhujun")
    assert text == (
        "史書上，孫堅先登，宛城被破。這一次，城裡的糧倉是滿的，甲 一袋一袋囤下的糧讓宛城撐過了最難的一個月。"
        "宛城守住了，只是城裡的糧也快見底了。"
        "孫堅帶著 乙 攀上東北角，城頭的守兵卻吃得飽、站得穩。"
        "宛城城南那幾條街，大半還在。"
    )
    text, _ = _announce("wancheng", "huang:大勝", version="甲", lock=("huang", "甲"))  # 沒有主將時 {官軍主將} 填「官軍」
    assert text.endswith("官軍的雲梯一架架被推倒，官軍的兵先散了。宛城城南那幾條街，大半還在。")


def test_wancheng_guan_lock_cells_read_named_part_then_tier_sentence():
    text, _ = _announce("wancheng", "guan:險勝", version="乙", lock=("guan", "甲"), losers=[("huang", "乙")])
    assert text == (
        "這一次，宛城在官軍手裡。黃巾圍城數十日，甲 跟著孫堅在一個雨夜縋城而出，直撲黃巾連營。"
        "黃巾的連營被衝亂，趙弘退兵三十里。"
        "宛城城南那幾條街，燒了一半。"  # 全服那一行：官軍險勝的起點
    )
    text, _ = _announce("wancheng", "guan:大勝", version="甲", lock=("guan", "甲"), losers=[("huang", "乙")])
    assert text == (
        "史書上，孫堅身當一面，登城先入，大破宛城。這一次，甲 帶著一隊人跟在孫堅身後，從東北角新補的城牆攀了上去。"
        "城門從裡面打開，趙弘死在亂軍之中。"
        "黃巾的 乙 送進城的糧，最後沒能派上用場。"
        "宛城城南那幾條街，沒剩下幾戶。"  # 全服那一行：官軍大勝的起點
    )


# ── 時刻表的人物欄位（FB-042，濃縮版內容表第八節，2026-10-05 企劃者定）──────────────────────────────
#
# 「史書上」那半句照寫真名；「這一次」那半句與江湖史寫到的人改成 {人物:<id>}，人物效果的鍵跟著改成 @人物:<id>。
# 下面這張表是照第八節逐格抄的（沒列的欄位照舊），不是從 content 反推。鍵是 (大事, 結果鍵, 欄位)；
# 欄位 "locked_text.guan" 是那一方的具名公告，"figures" 是人物效果的鍵（照順序）。

SECTION_EIGHT_ELEVEN = {  # 8.11（2026-10-05 企劃者同意）：「這一次也一樣」那半句寫出人名
    ("changshe_fire", "guan:大勝", "text"):
        "這一次也一樣：大風夜起，城上舉火，{人物:bocai}的草營燒成一片火海，騎都尉曹操的援兵恰好趕到。",
    ("changshe_fire", "guan:大勝", "locked_text.guan"):
        "史書上，皇甫嵩趁夜縱火，大破波才於長社。這一次，{name} 讓史書沒有落空：葦束膏油早已備下，風起之時火光燭天。"
        "騎都尉曹操的援兵恰好趕到，{人物:bocai}的草營燒成一片火海。",
    ("guangzong", "guan:大勝", "text"):
        "史書上，皇甫嵩夜勒兵，雞鳴馳赴廣宗，斬張梁，黃巾赴河死者五萬。這一次也一樣：{官軍主將}破了廣宗，斬了{人物:zhangliang}。",
}


def test_section_eight_eleven_cells():
    """濃縮版內容表 8.11：三格「這一次」寫出人名；秦頡兩版的朱儁南下要朱儁也在潁川；長社黃巾勝朱儁那一句改字（順序不變）。"""
    c, _ = _real_s1()
    events = {e.id: e for e in c.timetable}
    for (event_id, key, field), expected in SECTION_EIGHT_ELEVEN.items():
        outcome = events[event_id].outcomes[key]
        got = outcome.locked_text["guan"] if field == "locked_text.guan" else getattr(outcome, field)
        assert got == expected, (event_id, key, field)
    for key in ("甲:fixed", "乙:fixed"):
        assert events["qinjie_slays_zhangmancheng"].outcomes[key].figures["zhujun"].only_if == {
            "huangfusong": "yingru", "zhujun": "yingru"}
    for key in ("huang:大勝", "huang:險勝"):
        assert events["changshe_fire"].outcomes[key].figures["zhujun"].note == "留在潁川的官軍，由朱儁收拾殘局。"


def test_bocai_gone_changshe_guan_win_names_his_successor():
    """8.11 的例子：波才先退場、彭脫接手，長社官軍大勝讀到「……彭脫的草營燒成一片火海……」，江湖史也是彭脫。"""
    from tianxia import figures, timetable
    from tianxia.models import FigureChange

    c, here = _real_s1()
    figures.apply(here, c, "bocai", FigureChange(fate="退場"))
    changshe = next(e for e in c.timetable if e.id == "changshe_fire")
    [msg] = timetable.resolve(here, c, changshe, random.Random(0), key="guan:大勝")
    assert "城上舉火，彭脫的草營燒成一片火海" in msg and "這一次也一樣" in msg
    assert here.world.chronicle[-1].text == "皇甫嵩火攻長社，大破彭脫。"


def test_qinjie_skips_zhujuns_march_when_he_is_gone():
    """8.11 二：朱儁已經退場，秦頡那件不再接「右中郎將朱儁也領兵南下」。"""
    from tianxia import figures, timetable
    from tianxia.models import FigureChange
    from tianxia.state import TimelineResult

    c, here = _real_s1()
    figures.apply(here, c, "zhujun", FigureChange(fate="退場"))
    here.world.timeline["zhangmancheng_wan"] = TimelineResult(key="成", time=0.0)
    qinjie = next(e for e in c.timetable if e.id == "qinjie_slays_zhangmancheng")
    [msg] = timetable.resolve(here, c, qinjie, random.Random(0))
    assert "朱儁也領兵南下" not in msg


SECTION_EIGHT = {
    # 8.2 第 3 週・張曼成攻宛城
    ("zhangmancheng_wan", "成", "text"):
        "史書上，張曼成攻殺南陽太守褚貢，屯據宛城。這一次也一樣：{人物:zhangmancheng}的黃旗插上了宛城城頭，郡府的官吏逃散一空。",
    ("zhangmancheng_wan", "成", "chronicle"): "{人物:zhangmancheng}攻殺南陽太守褚貢，據宛城。",
    ("zhangmancheng_wan", "不成", "chronicle"): "{人物:zhangmancheng}攻宛城不下。",
    ("zhangmancheng_wan", "不成", "figures"): ["@人物:zhangmancheng"],
    # 8.3 第 4 週・波才敗朱儁
    ("bocai_routs_zhujun", "成", "text"): "史書上，波才大敗右中郎將朱儁。這一次也一樣：{人物:zhujun}的前軍在潁川郊外被黃巾衝散，退保長社。",
    ("bocai_routs_zhujun", "成", "chronicle"): "{人物:bocai}大敗{人物:zhujun}於潁川。",
    ("bocai_routs_zhujun", "成", "figures"): ["@人物:zhujun"],
    ("bocai_routs_zhujun", "不成", "text"):
        "史書上，波才大敗右中郎將朱儁。這一次，{人物:zhujun}穩住了陣腳，黃巾幾次衝陣都沒衝動，{人物:bocai}只得收兵。",
    ("bocai_routs_zhujun", "不成", "chronicle"): "{人物:zhujun}擋住了{人物:bocai}的攻勢。",
    ("bocai_routs_zhujun", "不成", "figures"): ["@人物:bocai"],
    # 8.4 第 6 週・長社火攻（preface 照舊）
    ("changshe_fire", "guan:大勝", "loser_text.guan"): "黃巾的 {loser} 曾看破火攻、勸{人物:bocai}移營，可惜晚了一步。",
    ("changshe_fire", "guan:險勝", "loser_text.guan"): "黃巾的 {loser} 曾看破火攻、勸{人物:bocai}移營，可惜晚了一步。",
    ("changshe_fire", "guan:大勝", "chronicle"): "{人物:huangfusong}火攻長社，大破{人物:bocai}。",
    ("changshe_fire", "guan:大勝", "figures"): ["@人物:bocai"],
    ("changshe_fire", "guan:險勝", "text"): "這一次，火是放起來了，可風向不定，只燒了半座營。黃巾且戰且退，{人物:bocai}敗走陽翟。",
    ("changshe_fire", "guan:險勝", "locked_text.guan"):
        "史書上，皇甫嵩趁夜縱火，大破波才於長社。這一次，{name} 讓史書沒有落空：葦束膏油早已備下，風起之時火光燭天。"
        "只是風向不定，火只燒了半座營，{人物:bocai}敗走陽翟。",
    ("changshe_fire", "guan:險勝", "chronicle"): "長社一戰，{人物:bocai}敗走陽翟。",
    ("changshe_fire", "guan:險勝", "figures"): ["@人物:bocai"],
    ("changshe_fire", "huang:大勝", "text"): "這一次，火攻沒有成。黃巾趁官軍出城時反撲，{人物:huangfusong}重挫退走。",
    ("changshe_fire", "huang:大勝", "locked_text.huang"):
        "史書上，皇甫嵩趁夜縱火，大破波才於長社。這一次，{name} 看破了火攻，先一步勸{人物:bocai}移營，那一夜燒的是一座空營。"
        "黃巾反從上風殺出，{人物:huangfusong}重挫退走。",
    ("changshe_fire", "huang:大勝", "note"): "潁川得手之後，{人物:bocai}分兵北上，往廣宗去了。",
    ("changshe_fire", "huang:險勝", "text"): "這一次，火攻沒有成。黃巾死戰不退，官軍折損甚重，{人物:huangfusong}重挫退走。",
    ("changshe_fire", "huang:險勝", "locked_text.huang"):
        "史書上，皇甫嵩趁夜縱火，大破波才於長社。這一次，{name} 看破了火攻，先一步勸{人物:bocai}移營，那一夜燒的是一座空營。"
        "黃巾趁亂反撲，官軍折損甚重，{人物:huangfusong}重挫退走。",
    ("changshe_fire", "huang:大勝", "chronicle"): "長社火攻失利，{人物:huangfusong}重挫。",
    ("changshe_fire", "huang:險勝", "chronicle"): "長社火攻失利，{人物:huangfusong}重挫。",
    ("changshe_fire", "huang:大勝", "figures"): ["zhujun", "@人物:huangfusong"],  # 朱儁那筆排在前面（見下面的測試）
    ("changshe_fire", "huang:險勝", "figures"): ["zhujun", "@人物:huangfusong"],
    # 8.5 第 7 週・盧植圍廣宗
    ("luzhi_siege", "成", "text"):
        "史書上，盧植連戰破賊，把張角圍在廣宗，築圍鑿塹、造雲梯，眼看就要破城。這一次也一樣：{人物:luzhi}把{人物:zhangjiao}圍在了廣宗。",
    ("luzhi_siege", "成", "chronicle"): "{人物:luzhi}圍{人物:zhangjiao}於廣宗。",
    ("luzhi_siege", "成", "figures"): ["@人物:zhangjiao"],
    ("luzhi_siege", "不成", "text"):
        "史書上，盧植把張角圍在廣宗。這一次，黃巾在廣宗城外連營數十里，{人物:luzhi}的圍塹還沒挖成就被衝開，只能退守大營。",
    ("luzhi_siege", "不成", "chronicle"): "{人物:luzhi}圍廣宗不成，退守大營。",
    ("luzhi_siege", "不成", "figures"): ["@人物:luzhi"],
    # 8.6 第 7 週・秦頡（只拿掉寫死的接手者）
    ("qinjie_slays_zhangmancheng", "甲:fixed", "text"):
        "新任南陽太守秦頡引兵來攻，張曼成在宛城下被斬。神上使一死，黃巾收攏餘眾，又把宛城守了起來。",
    ("qinjie_slays_zhangmancheng", "乙:fixed", "text"): "援兵統帥秦頡趕到南陽，張曼成在宛城外被斬。黃巾在城外重整連營，圍城不退。",
    ("qinjie_slays_zhangmancheng", "甲:fixed", "chronicle"): "秦頡斬張曼成。",
    ("qinjie_slays_zhangmancheng", "乙:fixed", "chronicle"): "秦頡斬張曼成。",
    # 8.7 第 8 週・盧植下獄（skip_if_out 見下面的測試）
    ("luzhi_jailed", "成", "loser_text.huang"): "官軍的 {loser} 蒐齊的證據送進了大將軍府，卻遲遲沒有下文。",
    # 8.8 第 9 週・宛城之戰
    ("wancheng", "甲:guan:大勝", "text"):
        "史書上，孫堅身當一面，登城先入，大破宛城。這一次也一樣：{人物:sunjian}的兵攀上東北角的城牆，城門從裡面打開了。",
    ("wancheng", "甲:guan:大勝", "locked_text.guan"):
        "史書上，孫堅身當一面，登城先入，大破宛城。這一次，{name} 帶著一隊人跟在{人物:sunjian}身後，從東北角新補的城牆攀了上去。"
        "城門從裡面打開，{人物:zhaohong}死在亂軍之中。",
    ("wancheng", "甲:guan:大勝", "figures"): ["@人物:zhaohong"],
    ("wancheng", "甲:guan:險勝", "text"): "史書上，孫堅先登，大破宛城。這一次，宛城是破了，可{人物:zhaohong}帶著殘部從南門突圍。",
    ("wancheng", "甲:guan:險勝", "locked_text.guan"):
        "史書上，孫堅身當一面，登城先入，大破宛城。這一次，{name} 帶著一隊人跟在{人物:sunjian}身後，從東北角新補的城牆攀了上去。"
        "宛城是破了，可{人物:zhaohong}帶著殘部從南門突圍。",
    ("wancheng", "甲:guan:險勝", "figures"): ["@人物:zhaohong"],
    ("wancheng", "甲:guan:大勝", "chronicle"): "{人物:sunjian}先登，宛城破。",
    ("wancheng", "甲:guan:險勝", "chronicle"): "{人物:sunjian}先登，宛城破。",
    ("wancheng", "甲:huang:大勝", "loser_text.huang"): "{人物:sunjian}帶著 {loser} 攀上東北角，城頭的守兵卻吃得飽、站得穩。",
    ("wancheng", "甲:huang:險勝", "loser_text.huang"): "{人物:sunjian}帶著 {loser} 攀上東北角，城頭的守兵卻吃得飽、站得穩。",
    ("wancheng", "乙:guan:大勝", "text"): "這一次，宛城在官軍手裡。{人物:sunjian}在雨夜縋城而出，直撲黃巾連營，{人物:zhaohong}死在亂軍之中。",
    ("wancheng", "乙:guan:大勝", "locked_text.guan"):
        "這一次，宛城在官軍手裡。黃巾圍城數十日，{name} 跟著{人物:sunjian}在一個雨夜縋城而出，直撲黃巾連營。"
        "{人物:zhaohong}死在亂軍之中，圍城不攻自解。",
    ("wancheng", "乙:guan:大勝", "figures"): ["@人物:zhaohong"],
    ("wancheng", "乙:guan:險勝", "text"): "這一次，宛城在官軍手裡。黃巾的連營被{人物:sunjian}衝亂，{人物:zhaohong}退兵三十里。",
    ("wancheng", "乙:guan:險勝", "locked_text.guan"):
        "這一次，宛城在官軍手裡。黃巾圍城數十日，{name} 跟著{人物:sunjian}在一個雨夜縋城而出，直撲黃巾連營。"
        "黃巾的連營被衝亂，{人物:zhaohong}退兵三十里。",
    ("wancheng", "乙:guan:險勝", "figures"): ["@人物:zhaohong"],
    ("wancheng", "乙:guan:大勝", "chronicle"): "{人物:sunjian}夜襲，解宛城之圍。",
    ("wancheng", "乙:guan:險勝", "chronicle"): "{人物:sunjian}夜襲，解宛城之圍。",
    ("wancheng", "乙:huang:大勝", "locked_text.huang"):
        "圍城的黃巾糧足，城裡的官軍先斷了糧。{name} 替{人物:zhaohong}囤下的糧，比攻城梯還管用，宛城開了門。{官軍主將}的援軍晚到了一步。",
    ("wancheng", "乙:huang:險勝", "locked_text.huang"):
        "圍城的黃巾糧足，城裡的官軍先斷了糧。{name} 替{人物:zhaohong}囤下的糧，比攻城梯還管用，宛城開了門。但黃巾也死傷慘重。",
    # 8.9 第 11 週・廣宗
    ("guangzong", "guan:大勝", "chronicle"): "{官軍主將}破廣宗，斬{人物:zhangliang}。",
    ("guangzong", "guan:大勝", "figures"): ["@人物:zhangliang", "zhangjiao"],
    ("guangzong", "guan:險勝", "text"): "史書上，皇甫嵩破廣宗，斬張梁。這一次，廣宗的外城破了，{人物:zhangliang}退守內城。",
    ("guangzong", "guan:險勝", "figures"): ["@人物:zhangliang"],
    ("guangzong", "huang:大勝", "text"):
        "史書上，皇甫嵩破廣宗，斬張梁。這一次，{人物:zhangliang}領著死士夜出，官軍大營起火，{官軍主將}退走。",
}


def _real_s1():
    """真實內容（週末設定，第一季開關打開）的一季＋季的事用的那種空殼玩家（人物照人物表種好）。"""
    from tianxia.state import GameState, PlayerState
    from tianxia.world_state import fresh_season

    c = real_content("week7")
    state = GameState(player=PlayerState(name="", location=c.scenario.start_location, stats={}, stamina=0),
                      world=fresh_season(c))
    return c, state


def test_section_eight_cells_are_in_the_timetable_word_for_word():
    c = real_content()
    events = {e.id: e for e in c.timetable}
    for (event_id, key, field), expected in SECTION_EIGHT.items():
        outcome = events[event_id].outcomes[key]
        if field == "figures":
            actual = list(outcome.figures)
        elif "." in field:
            name, side = field.split(".")
            actual = getattr(outcome, name).get(side)
        else:
            actual = getattr(outcome, field)
        assert actual == expected, (event_id, key, field)


# 8.10 不改的大事，與第八節刻意照寫真名的幾件（秦頡要張曼成還在才發生、盧植下獄寫的是朝廷的任命）
NAMES_KEPT = {"uprising", "court_mobilizes", "qinjie_slays_zhangmancheng", "luzhi_jailed", "zhangjiao_dies", "xiaquyang"}
# 「這一次」那半句不能寫死的稱呼：人物表上的名字，加上只對那一位成立的稱號與官銜（第八節逐條拿掉的）
FIGURE_TITLES = ("神上使", "江東子弟", "孫文臺", "人公將軍", "右中郎將")
PLAIN_KEYS_KEPT = {("changshe_fire", "huang:大勝", "zhujun"), ("changshe_fire", "huang:險勝", "zhujun"),
                   ("guangzong", "guan:大勝", "zhangjiao")}


def test_the_this_time_half_names_nobody_directly():
    """FB-042：「這一次」那半句、江湖史、note、搶輸的一句都不寫死人名（人物被挑戰打到退場之後就會寫錯人）——一律是
    {人物:<id>} 或 {官軍主將}。人物效果的鍵也一樣是 @人物 或 @commander；照寫人物 id 的只剩第八節列明的三筆。"""
    c = real_content()
    banned = [fig.name for fig in c.figures.values()] + list(FIGURE_TITLES)
    for e in c.timetable:
        if e.id in NAMES_KEPT:
            continue
        for key, o in e.outcomes.items():
            halves = [t.split("這一次", 1)[-1] for t in (o.text, *o.locked_text.values())]
            notes = [ch.note for k, ch in o.figures.items() if (e.id, key, k) not in PLAIN_KEYS_KEPT]  # 「潁川交給了朱儁」只在朱儁在時才接
            for line in [*halves, o.note, o.chronicle, *o.loser_text.values(), *notes]:
                assert not [w for w in banned if w in line], (e.id, key, line)
            plain = [k for k in o.figures if not k.startswith("@") and (e.id, key, k) not in PLAIN_KEYS_KEPT]
            assert plain == [], (e.id, key)


def test_changshe_huang_win_hands_yingru_to_zhujun_only_when_huangfusong_held_it():
    """S1 第 1 項：長社黃巾勝，「潁川交給了朱儁」移到朱儁那筆人物效果的 note（不改數字、皇甫嵩與朱儁都在潁川才套），
    排在皇甫嵩那筆前面（檢查條件時皇甫嵩還沒轉走）。皇甫嵩先被打到退場、潁川由朱儁接手時，重挫的就是朱儁本人，
    不再寫「交給了朱儁」。"""
    from tianxia import figures, timetable
    from tianxia.models import FigureChange

    c, here = _real_s1()
    changshe = next(e for e in c.timetable if e.id == "changshe_fire")
    for key in ("huang:大勝", "huang:險勝"):
        assert changshe.outcomes[key].figures["zhujun"] == FigureChange(
            only_if={"huangfusong": "yingru", "zhujun": "yingru"}, note="留在潁川的官軍，由朱儁收拾殘局。",
        )
    msgs = timetable.resolve(here, c, changshe, random.Random(0), key="huang:險勝")
    assert msgs == [f"【江湖大事】{changshe.preface}這一次，火攻沒有成。黃巾死戰不退，官軍折損甚重，皇甫嵩重挫退走。留在潁川的官軍，由朱儁收拾殘局。草澤裡的人，多半逃了出來。"]
    assert (here.world.figures["huangfusong"].front, here.world.figures["zhujun"].front) == ("jizhou", "yingru")
    assert here.world.figures["zhujun"].prestige == 60  # 朱儁那筆不動數字
    assert here.world.chronicle[-1].text == "長社火攻失利，皇甫嵩重挫。"

    _, gone = _real_s1()
    figures.apply(gone, c, "huangfusong", FigureChange(fate="退場"))  # 朱儁本來就在潁川：接下潁川
    msgs = timetable.resolve(gone, c, changshe, random.Random(0), key="huang:險勝")
    assert msgs == [f"【江湖大事】{changshe.preface}這一次，火攻沒有成。黃巾死戰不退，官軍折損甚重，朱儁重挫退走。草澤裡的人，多半逃了出來。"]
    zhujun = gone.world.figures["zhujun"]
    assert (zhujun.front, zhujun.location, zhujun.prestige) == ("jizhou", "luzhi_camp", 30)  # 重挫照舊轉往冀州盧植營
    assert gone.world.chronicle[-1].text == "長社火攻失利，朱儁重挫。"


def test_luzhi_jailed_is_skipped_once_luzhi_is_out():
    """S1 第 2 項：盧植已經退場（冀州照接位鏈交給了董卓）就整件跳過，同張角病逝——不公告、不套效果、鎖定也不算；
    搶輸的一句不寫何進（天命人物，可能先被打到重創）。"""
    from tianxia import figures, timetable
    from tianxia.models import FigureChange
    from tianxia.state import Lock

    c, s = _real_s1()
    jailed = next(e for e in c.timetable if e.id == "luzhi_jailed")
    assert jailed.skip_if_out == "luzhi" and "何進" not in jailed.outcomes["成"].loser_text["huang"]
    figures.apply(s, c, "luzhi", FigureChange(fate="退場"))
    assert (s.world.figures["dongzhuo"].status, s.world.figures["dongzhuo"].front) == ("active", "jizhou")
    s.world.locks["luzhi_jailed"] = Lock(side="huang", name="甲", time=0.0)
    trends, chronicle = dict(s.world.trends), list(s.world.chronicle)
    assert timetable.resolve(s, c, jailed, random.Random(0)) == []
    assert s.world.timeline["luzhi_jailed"].key == timetable.SKIPPED
    assert (s.world.trends, s.world.chronicle) == (trends, chronicle)

    _, there = _real_s1()  # 盧植還在：照舊結算（鎖定的黃巾定成「成」，董卓到任）
    there.world.locks["luzhi_jailed"] = Lock(side="huang", name="甲", time=0.0)
    assert timetable.resolve(there, c, jailed, random.Random(0))
    assert (there.world.figures["luzhi"].status, there.world.timeline["luzhi_jailed"].key) == ("jailed", "成")


def test_qinjie_no_longer_names_the_heir():
    """S1 第 3 項：秦頡斬張曼成不寫「推趙弘為帥」——趙弘可能早就被挑戰打到退場，接手的是韓忠；誰接手由接手那則
    天下大事講。"""
    c = real_content()
    qinjie = next(e for e in c.timetable if e.id == "qinjie_slays_zhangmancheng")
    for o in qinjie.outcomes.values():
        assert "趙弘" not in o.text + o.chronicle and "推趙弘為帥" not in o.text


@pytest.mark.slow
def test_every_person_slot_resolves_whoever_is_left():
    """真實時刻表每一格（季末除外）都結算得了：人物都在時寫名字；人物全都不在時寫泛稱、@人物 的效果略過、不丟例外。
    兩種情形都沒有沒填的欄位留在公告、傳聞與江湖史裡。"""
    from tianxia import timetable
    from tianxia.state import GameState, PlayerState
    from tianxia.world_state import fresh_season

    c, _ = _real_s1()
    for e in c.timetable:
        for key in e.outcomes:
            for everyone_out in (False, True):
                s = GameState(player=PlayerState(name="", location=c.scenario.start_location, stats={}, stamina=0),
                              world=fresh_season(c))
                if everyone_out:
                    for figure in s.world.figures.values():
                        figure.status = "retired"
                msgs = timetable.resolve(s, c, e, random.Random(0), key=key)
                written = msgs + [r.text for r in s.world.rumors] + [r.text for r in s.world.chronicle]
                assert not [t for t in written if "{" in t], (e.id, key, everyone_out, written)
    _, s = _real_s1()
    for figure in s.world.figures.values():
        figure.status = "retired"
    wancheng = next(e for e in c.timetable if e.id == "wancheng")
    msgs = timetable.resolve(s, c, wancheng, random.Random(0), key="乙:guan:險勝")
    assert msgs == ["【江湖大事】這一次，宛城在官軍手裡。黃巾的連營被官軍主將衝亂，黃巾渠帥退兵三十里。宛城城南那幾條街，燒了一半。"]


def test_the_timetable_never_runs_with_the_switch_off():
    """開關關著（beta 那一季）時時刻表整個不跑：一整季推到收季，時刻表一件也不結算、句子一句也不填，沒有人物欄位寫進
    傳聞或江湖史。FB-042 改的是時刻表的句子與結算，所以 beta 的行為一個字都不變。"""
    from tianxia import timetable
    from tianxia.world import advance_world_state
    from tianxia.world_state import fresh_season, season_length_days

    c = real_content()
    assert not c.config.season_one
    c.config.figure_life.enabled = False  # 人物的每日行事會把走動寫進 w.figures；這裡只看時刻表
    w = fresh_season(c)
    untouched = AssertionError("開關關著時不該碰時刻表")
    with mock.patch.object(timetable, "resolve", side_effect=untouched), \
            mock.patch.object(timetable, "fill_slots", side_effect=untouched):
        msgs = advance_world_state(w, c, season_length_days(w, c) * 86400 + 3600, random.Random(0))
    assert w.ended and w.timeline == {} and w.figures == {}
    written = msgs + [r.text for r in w.rumors] + [r.text for r in w.chronicle]
    assert written and not [t for t in written if "{人物" in t]


# ── 第一季不觸發的 beta 內容（計畫 T8；控制者 2026-10-04）──────────────────────────────


def _beta_season(c, tmp_path, name: str):
    """一季剛開（照 c 的開關蓋章）、一位管理者 Rayal 的 Game 與它的資料庫；季的事與虛擬玩家先拿掉，只看門檻。"""
    from tianxia.sqlite_world import open_world

    c.scenario.sim_players = []
    c.config.auto_open_first_season = True
    game = Game.new(c, "Rayal", rng=random.Random(0), world=open_world(tmp_path / f"{name}.db"))
    game.now = 0.0
    return game


def _push_huangjin_to(game, value: int) -> None:
    """黃巾聲勢推到 value：開關開著時它由三條戰線合成，三條都設成 value；關著時直接設。"""
    from tianxia.rules import recompute_trends

    w = game.state.world
    for key in ("yingru", "nanyang", "jizhou") if w.season_one else ("huangjin",):
        w.trends[key] = value
    recompute_trends(w, game.content)


def test_season_one_off_blocks_thresholds_storyline_and_beta_battle(tmp_path):
    """開關打開、季蓋了章：黃巾聲勢推到 50／60／80／10 都不觸發（沒有 road_blocked、不開戰、不收季、沒有
    huangjin_crushed）；「主線與目標」沒有黃巾之亂；管理者的開戰選單沒有 beta 那場、也開不了。開關關著時四個門檻與主線照舊。"""
    from tianxia.features.guide.rules import quest_text
    from tianxia.world import check_thresholds

    c = real_content("week7")
    off = c.scenario.season_one_off
    # 玉璽一把舊玉璽鏈的門檻與支線也關掉（玉璽碎片設計 11.2 第 1 條；整份清單在 test_seal 鎖）
    assert (off.thresholds[:4], off.storylines[0], off.battles) == (
        ["huangjin_50", "huangjin_60", "huangjin_80", "huangjin_10"], "huangjin_line", ["huangjin_showdown"],
    )
    # 個人目標裡那四個也做不到了（波才的舊事件、平定門檻、beta 那場決戰都關了）：不列（PM：主線與目標不顯示做不到的目標）
    assert off.milestones[:4] == ["beat_bocai", "crush_huangjin", "showdown_win", "showdown_loss"]
    game = _beta_season(c, tmp_path, "on")
    w = game.state.world
    assert w.season_one
    for value in (50, 60, 80, 10):
        _push_huangjin_to(game, value)
        check_thresholds(game.state, c, game.world, now=0.0)
    assert not ({"huangjin_50", "huangjin_60", "huangjin_80", "huangjin_10"} & w.fired_thresholds)
    assert not ({"road_blocked", "huangjin_win", "huangjin_crushed"} & w.flags) and not w.ended
    assert game.world.get_battle() is None
    assert (w.storyline, w.act) == ("huangjin_line", 0)
    assert "黃巾之亂" not in quest_text(game.state, c) and "黃巾橫行" not in quest_text(game.state, c)
    goals = quest_text(game.state, c)
    assert "投身潁川書院或曹氏莊院" in goals and "名聲傳開：小有名氣" in goals  # 做得到的照列（名聲：看名望的段）
    assert not any(t in goals for t in ("擊敗波才", "平定黃巾", "打贏黃巾決戰", "黃巾決戰落敗"))
    assert "huangjin_showdown" not in [b.id for b in game.admin_battles()]
    assert "huangjin_60" not in [x.id for x in game.admin_fires()]
    assert game.admin_start_battle("huangjin_showdown", now=0.0) == ["（沒有這場戰鬥。）"]
    assert game.world.get_battle() is None

    beta = real_content()  # 開關關著：beta 那一季照舊
    game = _beta_season(beta, tmp_path, "off")
    w = game.state.world
    assert not w.season_one and "黃巾之亂" in quest_text(game.state, beta)
    assert all(t in quest_text(game.state, beta) for t in ("擊敗波才", "平定黃巾", "打贏黃巾決戰", "黃巾決戰落敗"))
    _push_huangjin_to(game, 60)
    check_thresholds(game.state, beta, game.world, now=0.0)
    assert "huangjin_50" in w.fired_thresholds and "road_blocked" in w.flags
    assert "huangjin_60" not in w.fired_thresholds and game.world.get_battle() is None  # 第 5 週前不開決戰（FB-168）
    w.time = calendar.week_start(beta.config.battle_from_week, beta, w)
    check_thresholds(game.state, beta, game.world, now=0.0)
    assert "huangjin_60" in w.fired_thresholds
    assert game.world.get_battle().battle_id == "huangjin_showdown"
    assert "huangjin_showdown" in [b.id for b in game.admin_battles()]
    _push_huangjin_to(game, 10)
    check_thresholds(game.state, beta, game.world, now=0.0)
    assert "huangjin_crushed" in w.flags
    _push_huangjin_to(game, 80)
    check_thresholds(game.state, beta, game.world, now=0.0)
    assert not w.ended and "huangjin_80" not in w.fired_thresholds  # 第 10 週以前先不收季（FB-165）
    w.time = calendar.week_start(beta.config.decisive_from_week, beta, w)
    check_thresholds(game.state, beta, game.world, now=0.0)
    assert w.ended and "huangjin_win" in w.flags


# ── 三場大戲（計畫 T8；戰鬥系統附錄 A）──────────────────────────────────

SHOWDOWN_TABLE = {  # 計畫 T8 的表：大區、守方、時刻表大事、版本、戰線
    "changshe_fire": ("yingru", "guan", "changshe_fire", None, "yingru"),
    "wancheng_jia": ("nanyang", "huang", "wancheng", "甲", "nanyang"),
    "wancheng_yi": ("nanyang", "guan", "wancheng", "乙", "nanyang"),
    "guangzong": ("jizhou", "huang", "guangzong", None, "jizhou"),
}
SHOWDOWN_ACTS = {  # 決戰改版一的三招表：每幕標題，與官軍、黃巾各自的強攻／固守／奇襲（設計 session 的草稿，待 joy 潤）
    "changshe_fire": [
        ("長社被圍", "開門突擊黃巾前營", "固守城頭", "縋城而下，夜探敵營虛實", "架起雲梯，強攻城牆", "圍住四門，斷絕城中糧道", "挖掘地道，潛向城根"),
        ("夜風將起", "點齊兵馬，出城衝營", "按兵不動，靜待時機", "縋城而下，襲擾敵營", "趁夜猛攻城門", "收攏營寨，嚴加戒備", "趁夜摸上城頭"),
        ("決勝長社", "全軍出城，衝擊敵陣", "守住城門，穩住陣腳", "分兵出側門，抄敵後路", "全軍壓上，奪下城門", "穩住營盤，步步進逼", "繞到城北，偷開小門"),
    ],
    "wancheng_jia": [
        ("兵臨宛城", "推上雲梯，強攻城牆", "深溝高壘，困住宛城", "趁夜挖掘地道", "開門出擊，衝散攻城兵", "閉門死守，輪番上城", "縋城夜出，燒毀土山"),
        ("四面攻城", "集中一面，蟻附登城", "輪番佯攻，耗盡守軍", "聲東擊西，暗襲另一面城牆", "開城反衝，殺退攻城兵", "添兵守垛，滾木擂石", "夜縋出城，焚燒雲梯"),
        ("城破與否", "全軍登城，畢其功於一役", "圍死四門，不放一人", "挑選精兵，夜攀城角", "傾城而出，殺散圍軍", "死守最後一道城門", "分兵出城，偷襲官軍後營"),
    ],
    "wancheng_yi": [
        ("連營圍城", "開門突擊，衝亂連營", "閉城固守，清點糧草", "派小隊出城，燒敵營柵", "趁城中未穩，架梯強攻", "圍住四門，斷絕糧道", "扮作逃難百姓，混近城門"),
        ("圍城日久", "整頓兵馬，出城衝營", "節省糧草，輪番守城", "派死士夜出，燒敵糧車", "四面同時攻城", "加固連營，圍而不攻", "夜派輕兵，繞到城後放火"),
        ("城門開不開", "傾城出戰，解圍在此一舉", "死守城門，寸步不讓", "分兵出側門，抄敵後營", "全軍蟻附，奪下城頭", "穩住連營，步步進逼", "趁夜攀城，打開城門"),
    ],
    "guangzong": [
        ("廣宗城下", "架起雲梯，強攻城牆", "築圍挖塹，步步緊逼", "夜遣輕兵，探城中虛實", "開門出擊，衝散圍塹", "閉門堅守，以逸待勞", "縋城夜出，燒毀官軍器械"),
        ("堅城難下", "晝夜不停，輪番攻城", "閉營休兵，佯示退意", "佯退設伏，誘敵出城", "開門追擊，掩殺官軍", "輪班上城，保存氣力", "趁官軍疲憊，夜襲大營"),
        ("雞鳴", "雞鳴而發，全軍撲城", "穩住陣線，堵死各門", "挑選死士，夜攀城角", "傾城而出，決一死戰", "死守內城，寸土不讓", "死士出城，直撲中軍"),
    ],
}


def test_real_battles_three_showdowns(content):
    """真實內容有四筆時刻表決戰（宛城分甲乙兩筆）：大區、守方、時刻表大事、版本、戰線照計畫 T8 的表；三幕照戰鬥系統附錄 A；
    推力、放手一搏、時間、提前收場跟 beta 那場一模一樣；結果只留一筆保底（實際效果走時刻表）。"""
    beta = content.battles["huangjin_showdown"]
    mandate = {e.id for e in content.mandate_timetable}  # 天命之爭（玉璽二）另外驗，見 test_seal_mandate
    showdowns = {bid: b for bid, b in content.battles.items() if b.timetable_event is not None and b.timetable_event not in mandate}
    assert set(showdowns) == set(SHOWDOWN_TABLE)
    for bid, (region, defender, event_id, version, front) in SHOWDOWN_TABLE.items():
        b = showdowns[bid]
        assert (b.region, b.defender, b.timetable_event, b.version, b.front) == (region, defender, event_id, version, front), bid
        assert [(f.id, f.name) for f in b.factions] == [("guan", "官軍"), ("huang", "黃巾軍")]
        assert (b.trend_start, b.rounds_per_act, b.decisive_margin) == (50, 3, 40)
        assert (b.muster_seconds, b.round_seconds) == (beta.muster_seconds, beta.round_seconds)
        assert not b.action_tags and b.free_text_gamble == beta.free_text_gamble  # 固定招走三招，沒有查表
        assert len(b.outcomes) == 1 and b.outcomes[0].trend_min is None and b.outcomes[0].trend_max is None
        assert not b.outcomes[0].trend_delta and not b.outcomes[0].world_flags_add  # 效果走時刻表，不重複套
        acts = []
        for act in b.acts:
            fixed = {(o.faction, o.tag): o.text for o in act.options if not o.free_text}
            acts.append((act.title, *(fixed[side, f"{side}_{code}"]
                                      for side in ("guan", "huang") for code in ("strong", "hold", "raid"))))
            assert sorted(o.tag for o in act.options if o.free_text) == ["guan_reckless", "huang_reckless"]
            assert set(act.text_by_lead) == {"guan", "huang"}  # 每幕兩個佔上風的版本（句子是草稿，待 joy 潤，不釘死）
        assert acts == SHOWDOWN_ACTS[bid]
    events = {e.id: e for e in content.timetable}
    for bid, b in showdowns.items():  # 每一件時刻表決戰、每一個版本都正好有一筆
        event = events[b.timetable_event]
        assert event.kind == "showdown" and (b.version in event.versions.values() if event.versions else b.version is None)
    assert sorted((b.timetable_event, b.version or "") for b in showdowns.values()) == sorted([
        ("changshe_fire", ""), ("guangzong", ""), ("wancheng", "甲"), ("wancheng", "乙"),
    ])
    tianming, guangzong = content.battles["tianming"], content.battles["guangzong"]
    same = ("region", "defender", "front", "trend_start", "rounds_per_act", "decisive_margin", "muster_seconds", "round_seconds",
            "action_tags", "free_text_gamble")
    assert all(getattr(tianming, k) == getattr(guangzong, k) for k in same)
    assert [sorted(o.tag for o in a.options) for a in tianming.acts] == [sorted(o.tag for o in a.options) for a in guangzong.acts]


ALL_BATTLES = ["huangjin_showdown", "changshe_fire", "wancheng_jia", "wancheng_yi", "guangzong"]
CODES = {"強攻": "strong", "固守": "hold", "奇襲": "raid"}


def test_every_real_battle_is_three_moves_per_side_in_every_act(content):
    """決戰改版一：五場（黃巾決戰保留，預設的季打的是它）每一幕每一邊都是強攻、固守、奇襲各一個，加一個放手一搏；
    沒有舊的查表、每幕有兩個佔上風的版本。選項名的字數也守住（網頁按鈕 375px 上一行放得下：十三字內）。"""
    assert set(ALL_BATTLES) <= set(content.battles)
    for bid in ALL_BATTLES:
        battle = content.battles[bid]
        assert not battle.action_tags and battle.free_text_gamble is not None, bid
        for act in battle.acts:
            where = f"{bid} {act.id}"
            for side in ("guan", "huang"):
                mine = [o for o in act.options if o.faction == side]
                fixed = [o for o in mine if not o.free_text]
                assert [(o.move, o.tag) for o in fixed] == [(m, f"{side}_{c}") for m, c in CODES.items()], where
                assert [o.tag for o in mine if o.free_text] == [f"{side}_reckless"] and mine[-1].free_text, where
                assert all(0 < len(o.text) <= 13 for o in fixed), (where, [o.text for o in fixed])
            assert set(act.text_by_lead) == {"guan", "huang"}, where
            assert len({act.text, *act.text_by_lead.values()}) == 3 and all(act.text_by_lead.values()), where


def test_server_bots_play_the_real_showdowns_by_move_not_at_random(tmp_path):
    """決戰改版一 Task 5 之前，真實內容的選項沒有 move，假人對每個選項都是 0 分、等於亂出；換成三招之後照自己每招的份量挑。"""
    from tianxia.features.battle import instance as bi
    from tianxia import bot_policy
    from tianxia.engine import Option
    from tianxia.models import MOVES
    from tianxia.state import BotProfile

    c = real_content()
    c.config.bot_strength = 1.0
    profile = BotProfile(personality="普通", seed=1, faction="guan", season_number=1)
    assert set(MOVES) == set(CODES)
    for bid in ALL_BATTLES:
        game = _beta_season(c, tmp_path, f"bots_{bid}")  # 每一場一個自己的世界：同時只能有一場決戰
        game.world.start_battle(c.battles[bid], now=0.0)
        name = game.state.player.name
        game.world.mutate_battle(lambda b: bi.join_faction(b, name, "guan", 400.0, scores={"強攻": 30.0, "固守": 30.0, "奇襲": 90.0}))
        scores = {m: bot_policy._battle_score(game, f"act:guan_{code}") for m, code in CODES.items()}
        assert max(scores, key=scores.get) == "奇襲" and len(set(scores.values())) == 3, (bid, scores)
        options = [Option(id=f"battle:act:guan_{code}", label=m) for m, code in CODES.items()]
        picks = {bot_policy.pick(game, options, profile, random.Random(seed)) for seed in range(20)}
        assert picks == {"battle:act:guan_raid"}, bid  # 強度全開：每次都出份量最高的那一招


@pytest.mark.parametrize(("battle_id", "winner"), [
    ("changshe_fire", "guan"), ("guangzong", "huang"), ("wancheng_jia", "huang"), ("wancheng_yi", "guan"),
])
def test_real_showdowns_tie_goes_to_defender(content, battle_id, winner):
    """計畫 T8：長社 50→官軍險勝；廣宗 50→黃巾險勝；宛城甲 50→黃巾、乙 50→官軍（戰鬥系統 4.2、附錄 A.5）。"""
    from tianxia.features.battle import instance as bi

    definition = content.battles[battle_id]
    instance = bi.start_muster(definition, now=0.0)
    assert bi.decide_result(instance, definition, None, definition.defender) == (winner, "險勝")


def test_wan_city_reads_like_its_version_from_week_three(content):
    """宛城的描寫第 3 週起依版本換（伏筆文件 5.0）：甲版黃巾據城、官軍大營在城外；乙版太守守住、黃巾在城外連營；
    乙版宛城陷落之後換成甲版的描寫（結算文件 5.2）。版本的旗標由第 3 週「張曼成攻殺南陽太守」的結果寫入。"""
    wan = content.locations["wan_city"]
    zhang = next(e for e in content.timetable if e.id == "zhangmancheng_wan").outcomes
    jia_flag, = zhang["成"].world_flags_add
    yi_flag, = zhang["不成"].world_flags_add
    assert wan.describe(set()) == wan.description
    jia, yi = wan.describe({jia_flag}), wan.describe({yi_flag})
    assert "黃" in jia and "城外" in jia and "連營" in yi and len({jia, yi, wan.description}) == 3
    assert wan.describe({yi_flag, "wancheng_fallen"}) == jia


def test_a_real_weekend_season_opens_and_settles_the_three_showdowns(tmp_path):
    """週末設定的真實內容：長社、宛城、廣宗照排定的時間在各自的大區開集結（起點照當時的戰況），沒人參戰也照起點判、
    交給時刻表結算（宛城帶版本前綴）；beta 那場一次也沒開。"""
    from tianxia.features.battle import instance as bi
    from tianxia.rules import trend_value
    from tianxia.sqlite_world import open_world

    c = real_content("week7")
    c.config.auto_open_first_season = True
    world = open_world(tmp_path / "weekend.db")
    game = Game.new(c, "Rayal", rng=random.Random(0), world=world)
    game.now = 0.0
    for event_id, region in (("changshe_fire", "yingru"), ("wancheng", "nanyang"), ("guangzong", "jizhou")):
        game.advance(game.state.world.schedule[event_id] + 1.0 - game.state.world.time)
        battle = world.get_battle()
        definition = c.battles[battle.battle_id]
        assert (definition.timetable_event, definition.region, battle.phase) == (event_id, region, "muster")
        assert battle.trend == bi.start_from_front(trend_value(game.state, c, definition.front))
        deadline = battle.muster_deadline_real
        for now in (deadline, deadline + definition.round_seconds):
            game.now = now
            game.options()
        key = world.get_season().timeline[event_id].key
        version = f"{definition.version}:" if definition.version else ""
        assert key == f"{version}{':'.join(bi.decide_result(battle, definition, None, definition.defender))}"
    assert [b.battle_id for _, b in world.ended_battles()] == [
        "changshe_fire", world.get_season().showdowns_opened["wancheng"], "guangzong",
    ]


def test_real_showdowns_start_from_the_opening_fronts():
    """計畫 T8：開季那一刻照前線算的起點是長社 55（潁川 40）、宛城 58（南陽 35）、廣宗 48（冀州 55）。"""
    from tianxia.state import GameState, PlayerState
    from tianxia.world import showdown_battle, showdown_start
    from tianxia.world_state import fresh_season

    c = real_content("week7")
    state = GameState(player=PlayerState(name="", location=c.scenario.start_location, stats={}, stamina=0), world=fresh_season(c))
    starts = {
        e.id: showdown_start(state, c, showdown_battle(state, c, e)) for e in c.timetable if e.kind == "showdown"
    }
    assert starts == {"changshe_fire": 55, "wancheng": 58, "guangzong": 48}


def _idle_observer(seen: set[str]):
    """閒著的選單（有「探索」；決戰集結時前面多的 battle: 不算）上的 id 收進 seen。只讀（tick=False），不改那一季。"""

    def observe(game):
        ids = [o.id for o in game.options(odds=False, tick=False)]
        if "act:explore" in ids:  # 閒著的選單（engine.IDLE_MARK；以前認打坐，2026-10-12 拿掉了）
            seen.update(oid for oid in ids if not oid.startswith("battle:"))

    return observe


def _bounty_observer(seen: dict[str, tuple[int, int]], at_600: list[list[str]]):
    """第 224 批從 bounties 包的「整季每週一批」搬來：每一步記第一次看到的懸賞（通緝不算）與第 601 次 observe 那一刻的
    江湖紀錄標題。只讀，不改那一季。"""
    step = [0]

    def observe(game):
        step[0] += 1
        for b in game.state.world.bounties:
            if b.kind != "wanted":
                seen.setdefault(b.id, (step[0], b.week))
        if step[0] == 601:
            at_600.append([e.title for e in game.state.journal])

    return observe


def _assert_one_bounty_batch_a_week(game, content, seen: dict[str, tuple[int, int]], at_600: list[list[str]]) -> None:
    """正式內容、預設設定（第一季規則關著）的整季（懸賞榜設計 10.2 的 slow；第 224 批從 bounties 包併進來）：一直到收季那一週，
    每週剛好一批（同一週的單在同一步一起出現），bounty_week 最後是收季那一週、hooked_week 一直是 0。大勢門檻可能讓季提早收
    （黃巾稱霸，最早第 decisive_from_week 週；FB-184 多了官軍大營之後，種子 1 這一季在第 11 週收），所以不寫死 12 週。
    門檻在第 decisive_from_week 週以前就到了的季，一到那一週的週一 00:00 就收：那一週一刻都沒跑、掛不出那一週的單，
    最後一批是前一週（意境提示改了內容之後種子 1 就是這樣：第 10 週週一 00:00 收、最後一批第 9 週）。"""
    assert not content.config.season_one and content.config.bounties.enabled
    # 整季機器人照出陣走（出陣探索與地盤設計第七節；以前 tests/season/test_core_loop_bots.py 另跑 600 步，第 108 批併進這一季：
    # play_season 的迴圈不看 max_steps，第 601 次 observe 那一刻的江湖紀錄就是跑 600 步的那一份，一次性腳本比過）：前 600 步有探索
    assert at_600 and any(t.startswith("探索") for t in at_600[0])
    season = game.state.world
    batches: dict[int, set[int]] = {}
    for at, week in seen.values():
        batches.setdefault(week, set()).add(at)
    last = max(batches)
    assert season.ended and sorted(batches) == list(range(1, last + 1))
    end = calendar.point(season.time, content, season).week  # 收季那一週
    ran = end - 1 if season.time == calendar.week_start(end, content, season) else end  # 正好在週一 00:00 收：那一週沒跑
    assert content.config.decisive_from_week <= end <= content.config.season_weeks and last == ran
    assert all(len(steps) == 1 for steps in batches.values())
    sizes = [sum(1 for _, w in seen.values() if w == week) for week in range(1, last + 1)]
    assert all(0 < n <= _batch(content, allied=False) for n in sizes)
    assert season.bounty_week == last and season.hooked_week == 0


def _assert_idle_ids_known(seen: set[str]) -> None:
    from tianxia.models import allow_known

    assert "act:explore" in seen and any(oid.startswith("move:") for oid in seen)
    stray = {oid for oid in seen if not allow_known(oid)}
    assert not stray, f"閒著的選單上有、models.ALLOW_FIXED／ALLOW_FAMILIES 沒列的 id：{sorted(stray)}（引擎新加的行動要補進去）"


@pytest.mark.slow
@pytest.mark.parametrize("season_one", [True])
def test_every_idle_menu_id_is_one_the_prologue_allow_list_knows(content, tmp_path, season_one):
    """序章每一步的 allow 只准寫閒著的選單真的做得出來的 id（models.allow_known）。整季隨機玩，每一個閒著的選單（有「探索」；
    決戰集結時前面多的 battle: 不算）裡的 id 都要被認得：引擎多了新的行動、沒有列進 ALLOW_FIXED／ALLOW_FAMILIES，這裡就會叫。
    第一季規則關著的那一半併進整季 [2]（第 108 批，看整季）；這裡只剩打開的那一半。"""
    from tianxia.sqlite_world import open_world

    real = content.model_copy(deep=True)
    real.config.season_one = season_one
    seen: set[str] = set()
    play_season(real, 2, max_steps=300, observe=_idle_observer(seen), world=open_world(tmp_path / f"idle-{season_one}.db"))  # 第 108 批 700 → 300
    _assert_idle_ids_known(seen)


# ── 意境提示：每個地點最濃的意境（意境提示設計第三節，企劃者 10/15 守「渡口是風」）──
STRONG_RULE = {"河畔": "shui", "渡口": "feng", "山林": "shan", "營寨": "huo", "城鎮": "huo"}
STRONG_EXCEPTIONS = {"guangzong"}  # 城池營寨：冀州悟得到水的只有這裡


def test_every_basic_insight_is_strongest_in_five_places_in_every_region(content):
    from tianxia import atlas

    regions: dict[str, set[str]] = {}
    count: dict[str, int] = {}
    for loc in content.locations.values():
        if loc.insight_strong:
            count[loc.insight_strong] = count.get(loc.insight_strong, 0) + 1
            regions.setdefault(loc.insight_strong, set()).add(atlas.region_of(content, loc.id).id)
    every = set().union(*regions.values())
    basics = [i for i, d in content.insights.items() if d.grant is None]
    assert sorted(count) == sorted(basics)
    for i in basics:
        assert count[i] >= 5 and regions[i] == every, (i, count[i], sorted(regions[i]))


def test_the_strongest_follows_the_terrain(content):
    for loc in content.locations.values():
        tag = next((t for t in loc.tags if t in STRONG_RULE), None)
        if tag is None or loc.id in STRONG_EXCEPTIONS:
            continue
        assert loc.insight_strong == STRONG_RULE[tag], (loc.id, tag, loc.insight_strong)


def test_luoyang_gets_its_water_at_the_white_horse_temple(content):
    assert content.locations["baima_temple"].insights == ["shan", "shui"]
    assert content.locations["baima_temple"].insight_strong == "shui"


def test_higher_tiers_have_events_behind_every_door(content):
    """事件分級設計稿：第二階每道門至少四則、第三階每道門至少兩則；都有門、難度在自己那一帶。"""
    from tianxia.tiers import DOORS
    for tier, least in ((2, 4), (3, 2)):
        for door in DOORS:
            n = sum(1 for e in content.events.values() if e.tier == tier and e.door == door)
            assert n >= least, (tier, door, n)
