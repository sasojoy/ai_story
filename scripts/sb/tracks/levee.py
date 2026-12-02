"""same_behavior 一軌一檔：levee（這一檔登記 levee）。"""
from __future__ import annotations

import math
import random
import re

from sb.base import Scenario
from sb.harness import ADMIN, CLOCK, emit, register_track

# ── difang（地方大事，Joy 2026-11-26 #309；開關 Config.difang.enabled，week7、season21 打開、config.json 與測試內容關著）：工具批第 279 批 ──────────────

NEEDS = [3, 5, 3]  # 三幕各要幾份（記憶體裡把 need_min、need_max 都設成這個；理由見 LeveeScenario.tune）


class Clocked(Scenario):
    """兩軌共用（tourney 也用）：管理者快轉到某個世界秒，再一步一步同步到剛好過那一刻。"""

    def season_now(self) -> float:
        return float(self.world.get_season().time)

    def latest(self, who: str, data, tag: str) -> None:
        """那一下之後江湖紀錄最上面那一則的字（回應的 main.latest 去掉標籤）。"""
        main = data.get("main", data) if isinstance(data, dict) else {}
        latest = main.get("latest") if isinstance(main, dict) else None
        emit(f"{who} {tag} 之後最上面那一則", re.sub(r"(<[^>]+>)+", "｜", latest).strip("｜") if isinstance(latest, str) else latest)

    def press(self, who: str, oid: str) -> None:
        """按一下、寫那一則：選單上沒有或灰著的，引擎在進包之前就擋掉（不寫紀錄），所以那一則跟按之前一樣。"""
        self.latest(who, self.choose(who, oid), f"按 {oid}")

    def to_time(self, target: float, tag: str, poke: str, exact: bool = False) -> None:
        """撥到世界秒 target 之後：管理者的快轉（/api/do/fast_forward，只收整數小時＝3600 世界秒）。exact：先撥到 target 前 600～4200 秒，
        再由 poke 一下一下讀 /api/main（每一步 60 秒，世界跟著現實時鐘走；不寫進輸出）直到剛過 target——快轉一次的粒度比
        season21 一個曆時（2400 世界秒）還粗，要落在「抽籤之後、開打之前」這種窗口裡只能這樣撥。不 exact 就一次撥過去（多出的不到一小時）。
        印的是快轉幾小時、走了幾步、到了沒，不印世界秒。"""
        gap = target - self.season_now()
        hours = int(math.floor((gap - 600.0) / 3600.0)) if exact else int(math.ceil(gap / 3600.0))
        if hours >= 1:
            self.do(ADMIN, "fast_forward", {"hours": hours})
        steps = 0
        while self.season_now() < target and steps < 400:
            self.begin()
            self.clients[poke].get("/api/main")
            steps += 1
        emit(f"撥時間 {tag}", {"快轉": max(0, hours), "一步一步": steps, "到了": self.season_now() >= target})

    def make_bot(self, name: str, seed: int, setup=None):
        """一位伺服器假人（同 oath.machines 的建法：沒有帳號、直接建檔；開季準備卡按掉）。setup(p) 在存檔前擺局面。"""
        from tianxia.engine import Game
        from tianxia.state import BotProfile

        self.begin()
        g = Game.new(self.c, name, rng=random.Random(seed), world=self.world, graduated=True)
        p = g.state.player
        p.bot = BotProfile(personality="普通", seed=seed, faction=None, season_number=self.world.get_season_number())
        g.client = None
        g.sync(CLOCK[0])
        prep = (f"growth:{self.c.config.attributes.v2.default_preset}", "legacy:skip")
        for _ in range(6):
            ids = [o.id for o in g.options(odds=False) if o.enabled]
            first = next((i for i in ids if i.startswith("choice:")), next((i for i in prep if i in ids), None))
            if first is None:
                break
            g.choose(first)
        p.tutorial_step = len(self.c.tutorial.steps)
        p.joined_at = -1.0e9
        p.stamina = float(self.c.config.stamina_max)
        if setup is not None:
            setup(p)
        self.chars.save(g.state)

    def bot_turn(self, name: str, prefix: str) -> None:
        """假人眼前那一包的選項：打分數（bot_policy.score）、整季機器人的挑法（bot.pick）、伺服器假人輪到自己的那一步（bot_policy.take_turn）。"""
        from tianxia import bot, bot_policy
        from tianxia.engine import Game

        self.begin()
        g = Game(self.c, self.chars.load(name), random.Random(0), self.world)  # 不存
        g.client = None
        g.sync(CLOCK[0])
        opts = g.options(odds=False)
        emit(f"{name} 眼前的 {prefix}", {o.id: bot_policy.score(g, o, g.state.player.bot) for o in opts if o.id.startswith(prefix)})
        emit(f"{name} 整季機器人挑的", sorted({str(bot.pick(g, opts, random.Random(k))) for k in range(12)}))
        self.begin()
        with self.world.action_lock():
            g = Game(self.c, self.chars.load(name), random.Random(5), self.world)
            g.client = None
            g.sync(CLOCK[0])
            emit(f"{name} 輪到自己", bot_policy.take_turn(g, g.state.player.bot, random.Random(9)))
            self.chars.save(g.state)


class LeveeScenario(Clocked):
    """地方大事的一軌（工具批第 279 批；--track levee，自己一個資料庫）。班底的名字都是原創（PM 11/04）。
    記憶體裡（兩個行程都設）：親衛隊長、門派論劍關掉（撞見會接管選單；論劍有自己的一軌 tourney），三幕要的份數 need_min＝need_max＝[3, 5, 3]
    （預設至少 20 份，五個人一天三次推不完；調的是數字、不是寫狀態）。
    每一下 difang: 的按鈕另寫那一下之後江湖紀錄最上面那一則（main.latest）；硬按（選單上沒有或灰著）引擎在進包之前就擋掉、那一則不變——
    所以包裡 GO_FULL、STRIKE_DONE、CLAIM_DONE、GONE 那幾句經 API 走不到（包的 test_difang_acts.py 直接叫 actions.act 守）。
    關著段（setup 先在記憶體裡把 Config.difang.enabled 關掉）：五位讀 /api/main 的 difang 鍵與 difang: 選項（都沒有）、硬按 difang:go、WorldState.difang（None）。
    開著段（記憶體裡打開）：堤上柳第一個同步開這一週的那一件（season21、week7 都是洛陽的孟津渡劫船），三位出力的（堤上柳、負土翁、築埂人）與不出力的袖手生
    擺到那一件的地點，隔岸客擺到別的大區（照地點排第一個不同區的）：隔岸客讀得到 main.difang 那一層（away，沒有鈕），袖手生有 difang:go。
    第一幕（3 份）築埂人、堤上柳、負土翁輪流赴大事（difang:go）再挑第一個做法（difang:pick:0），湊滿換幕；第二幕（5 份）築埂人赴到一天三次、
    鈕灰掉再按一次；前半停在堤上柳第二幕按了赴大事、還沒挑做法（drawn 掛著，選單上是 difang:pick:0、pick:1）。
    後半第一件事無條件重新登入：堤上柳挑做法（推滿第二幕），第三幕（3 份）築埂人上前（difang:strike:0）、再按一次（灰著），負土翁上前補上最後一下
    （湊滿），堤上柳硬按；謝禮（difang:claim:<素材>）：堤上柳挑第一份（出力前十多一份）、再挑一次，袖手生（沒出過力）硬按，負土翁走到別區再領
    （在哪裡都領得到），築埂人挑第二種，隔岸客讀那一層，三位的素材。
    換週：管理者快轉（/api/do/fast_forward）到下一週，新的一件輪到下一區（潁水決堤），堤上柳擺過去出一份力；再快轉一週：袖手生先同步收成沒湊滿
    （饑荒、江湖史），堤上柳再同步記一點名聲（3 → 4）。
    換季：收季、開下一季，WorldState.difang 整份重來（管理者開季之後那一下就開了新一季第一週的那一件）。
    假人：一位假人擺到新一季那一件的地點，打分數（bots.score：difang:go 12）、整季機器人的挑法、輪到自己一步（season21、week7 那一步裡都赴了那一件、還沒挑）。
    輸出裡分不出誰是假人（名字是原創的，跟真人同一種寫法）。每一段結束另寫 WorldState.difang 的整份（model_dump）。
    test 設定：difang.json 的地點都是正式內容的，測試內容開不出任何一件（WorldState.difang 只記週、affairs 空的）；那一種設定兩邊只比得到這個樣子。
    這一軌走不到的：一天過去之後次數重算（_pill_day 是現實的台灣日，整軌在同一天裡；包的 test_difang_acts.py 守）；體力不夠（place 每次補滿體力）；
    第一、二幕同一個人把事件碰過一輪再重來（一人最多三次）；照屬性擲的成算（只寫擲出來的結果）；江湖頁「大事」那一層的畫面（web/difang.js，
    網頁走查 v 回合守）；大區沒有能開的那一件往下一區找（正式內容每一區都有）。
    第 303 批：靠 base.py 的預設壓法（QUIET_SWITCHES 的 follow_front：地方大事不跟著戰線）這一週、下一週的那一件照原本輪的大區開；這一軌不自己打開
    「跟著戰線」（那一條路由第 305 批的新軌守）。讀回來對（沒成就停）：open、resume 兩個行程的 difang.follow_front 都是壓著的；open 那一件、week 新的
    那一件各照 roll_week 原本輪的式子（不經 _front_first，週用那一件自己記的週）算一次大區，對不上就停；week 另對最後一件是這一週開的。test 沒有那一件不擋。"""

    WORKERS = ("堤上柳", "負土翁", "築埂人")
    FIRST_ACT = ("築埂人", "堤上柳", "負土翁")  # 第一幕赴的先後
    AWAY, IDLE = "隔岸客", "袖手生"
    BOT = "埂甲"
    PLAYERS = {"堤上柳": None, "負土翁": None, "築埂人": None, "隔岸客": None, "袖手生": None}
    NEWBIE = "初到者"
    PHASES_FIRST = ["setup", "seat", "closed", "open", "acts", "half"]
    PHASES_SECOND = ["resume", "third", "claim", "week", "fail", "season", "machines"]

    def tune(self) -> None:
        cfg = self.c.config
        cfg.guard.enabled = False
        cfg.lunjian.enabled = False
        cfg.difang.need_min = list(NEEDS)
        cfg.difang.need_max = list(NEEDS)

    def switch_on(self) -> None:
        self.tune()
        self.c.config.difang.enabled = True

    def setup(self) -> None:
        """關著段從這裡起：week7、season21 的地方大事開著，這一軌要比關著，先在記憶體裡關掉（open 那一段 switch_on）。"""
        self.tune()
        self.c.config.difang.enabled = False
        super().setup()

    def phase_end(self, name: str) -> None:
        super().phase_end(name)
        dw = self.world.get_season().difang
        emit(f"段落 {name} WorldState.difang", dw.model_dump(mode="json") if dw is not None else None)

    # ── 小工具 ──

    def affair(self):
        """全服最新的那一件（WorldState.difang.affairs 最後一筆）；沒有是 None。"""
        dw = self.world.get_season().difang
        return dw.affairs[-1] if dw is not None and dw.affairs else None

    def place_of(self, a) -> str | None:
        from tianxia.features.difang import rules

        d = rules.affairs().get(a.affair) if a is not None else None
        return d["place"] if d is not None and d.get("place") in self.c.locations else None

    def away_of(self, a) -> str | None:
        from tianxia import atlas

        for loc in sorted(self.c.locations):
            r = atlas.region_of(self.c, loc)
            if a is not None and r is not None and r.id != a.region:
                return loc
        return None

    def look(self, who: str, tag: str):
        main = self.main(who)
        main = main if isinstance(main, dict) else {}
        emit(f"{who} {tag}：difang 的鍵", sorted(k for k in main if k.startswith("difang")))
        emit(f"{who} {tag}：main.difang", main.get("difang"))
        emit(f"{who} {tag}：選單上的 difang:", sorted(i for i in self.ids(main) if i.startswith("difang:")))
        return main

    def ways(self, who: str, prefix: str) -> list[str]:
        return [i for i, o in self.ids(self.main(who)).items() if i.startswith(prefix) and o.get("enabled")]

    def go_pick(self, who: str) -> bool:
        """赴大事一次、挑第一個做法；按不到赴大事（灰了、換幕了、沒有這一件）回 False。"""
        if "difang:go" not in self.ways(who, "difang:go"):
            return False
        self.press(who, "difang:go")
        picks = self.ways(who, "difang:pick:")
        if picks:
            self.press(who, picks[0])
        return True

    def act_no(self) -> int:
        a = self.affair()
        return a.act if a is not None else 0

    def turn_region(self, week: int) -> str | None:
        """第 303 批：照 difang/actions.roll_week 原本輪的那一區（不經 _front_first）：這一季的起點往下找第一個開得出那一件、地點在內容裡的大區。
        季數讀堤上柳存檔的 season_number（同一季每個人一樣）。"""
        from tianxia.features.difang import rules

        regions = [r.id for r in self.c.map.regions]
        if not regions:
            return None
        season = int(self.chars.load(self.WORKERS[0]).player.season_number or 0)
        start = rules.roll("地方大事輪", season).randrange(len(regions))
        for step in range(len(regions)):
            region = regions[(start + week + step) % len(regions)]
            d = rules.pick(region, season, week)
            if d is not None and d.get("place") in self.c.locations:
                return region
        return None

    def expect_turn(self, a, tag: str) -> None:
        """那一件是照原本輪到的那一區開的（follow_front 壓住了沒有）；沒有那一件的設定（test）不擋。"""
        if a is None:
            return
        want = self.turn_region(a.week)
        self.expect(a.region == want, f"{tag}：第 {a.week} 週那一件要開在原本輪到的 {want}（地方大事跟著戰線壓住了沒有），讀到 {a.region}（{a.affair}）")

    def expect_quiet(self, tag: str) -> None:
        self.expect(getattr(self.c.config.difang, "follow_front", False) is False, f"{tag}：這個行程的 difang.follow_front 要是壓著的（False）")

    # ── 段落 ──

    def seat(self) -> None:
        for who in self.PLAYERS:
            self.main(who)

    def closed(self) -> None:
        for who in self.PLAYERS:
            self.look(who, "關著")
        self.press(self.WORKERS[0], "difang:go")

    def open(self) -> None:
        self.switch_on()
        self.expect_quiet("open")
        self.look(self.WORKERS[0], "打開之後第一個同步")
        a = self.affair()
        place, away = self.place_of(a), self.away_of(a)
        emit("這一週的那一件", {"affair": a.affair, "region": a.region, "need": list(a.need), "place": place, "away": away} if a is not None else None)
        self.expect_turn(a, "open")
        if place is None:
            return
        for who in (*self.WORKERS, self.IDLE):
            self.place(who, place)
        if away is not None:
            self.place(self.AWAY, away)
        self.look(self.AWAY, "在別區")
        self.look(self.IDLE, "在那一區、不出力")

    def acts(self) -> None:
        """第一幕（要 3 份）：築埂人、堤上柳、負土翁輪流赴、挑第一個做法，直到換幕（前兩位最多 4 份；堤上柳一定赴過一次）；
        第二幕（要 5 份）：築埂人連赴到一天三次（他還剩兩次，最多 4 份，推不滿），再按一次赴大事（灰著）。"""
        if self.place_of(self.affair()) is None:
            emit("沒有這一件：略過第一、二幕", None)
            return
        for _ in range(3):
            for who in self.FIRST_ACT:
                if self.act_no() == 1:
                    self.go_pick(who)
            if self.act_no() != 1:
                break
        emit("第一幕之後第幾幕", self.act_no())
        worker = self.FIRST_ACT[0]
        for _ in range(4):
            if self.act_no() != 2 or not self.go_pick(worker):
                break
        self.look(worker, "第二幕赴滿了")
        self.press(worker, "difang:go")

    def half(self) -> None:
        """前半停在這裡：堤上柳第二幕按了赴大事、還沒挑做法（drawn 掛著）。"""
        lead = self.WORKERS[0]
        if self.act_no() == 2 and "difang:go" in self.ways(lead, "difang:go"):
            self.press(lead, "difang:go")
        self.look(lead, "前半停在這裡")

    def resume(self) -> None:
        self.switch_on()
        self.expect_quiet("resume")
        self.login_all()

    def third(self) -> None:
        """堤上柳挑做法接著走；負土翁、堤上柳輪流赴到換第三幕（兩位還剩的次數加起來至少 3 份，一定推滿）；
        第三幕（要 3 份）：築埂人上前、再上前一次（灰著），負土翁、堤上柳各上前一次（湊滿之後沒有鈕，硬按）。"""
        if self.place_of(self.affair()) is None:
            emit("沒有這一件：略過第三幕", None)
            return
        lead = self.WORKERS[0]
        picks = self.ways(lead, "difang:pick:")
        if picks:
            self.press(lead, picks[0])
        for _ in range(3):
            for who in (self.WORKERS[1], lead):
                if self.act_no() == 2:
                    self.go_pick(who)
        emit("第二幕之後第幾幕", self.act_no())
        for who in (self.WORKERS[2], self.WORKERS[2], self.WORKERS[1], lead):
            strikes = self.ways(who, "difang:strike:")
            self.press(who, strikes[0] if strikes else "difang:strike:0")
        self.look(lead, "第三幕之後")

    def claim(self) -> None:
        """謝禮：堤上柳挑第一份、再挑一次；袖手生（沒出過力）硬按；負土翁走到別區再領；築埂人挑第二份；隔岸客讀那一層。"""
        lead, second, third = self.WORKERS
        if self.place_of(self.affair()) is None:
            emit("沒有這一件：略過謝禮", None)
            return
        mats = sorted(self.ways(lead, "difang:claim:"))
        emit("謝禮挑得到的", mats)
        first = mats[0] if mats else "difang:claim:x"
        self.press(lead, first)
        self.press(lead, first)
        self.press(self.IDLE, first)
        away = self.away_of(self.affair())
        if away is not None:
            self.place(second, away)
        self.look(second, "走到別區")
        self.press(second, first)
        self.press(third, mats[1] if len(mats) > 1 else first)
        self.look(self.AWAY, "湊滿之後")
        self.look(lead, "領過之後")
        for who in self.WORKERS:
            emit(f"{who} 的素材", {k: v for k, v in sorted(self.chars.load(who).player.materials.items()) if v})

    def week(self) -> None:
        from tianxia import calendar

        s = self.world.get_season()
        week = int(calendar.point(s.time, self.c, s).week)
        self.to_time(calendar.week_start(week + 1, self.c, s), "下一週", self.IDLE)
        lead = self.WORKERS[0]
        self.look(lead, "換週")
        a = self.affair()
        dw = self.world.get_season().difang
        emit("換週之後各件", [(x.week, x.region, x.affair, x.status) for x in dw.affairs] if dw is not None else None)
        if a is not None:
            self.expect(a.week == dw.week, f"week：最後一件要是這一週開的（第 {dw.week} 週），讀到第 {a.week} 週的 {a.affair}")
            self.expect_turn(a, "week")
        place =self.place_of(a) if a is not None and a.status == "open" else None
        if place is not None:
            self.place(lead, place)
            self.go_pick(lead)
            self.look(lead, "新的一件出一份力")
        emit("堤上柳的名望（沒湊滿之前）", self.chars.load(lead).player.stats.get("fame"))

    def fail(self) -> None:
        from tianxia import calendar

        s = self.world.get_season()
        week = int(calendar.point(s.time, self.c, s).week)
        self.to_time(calendar.week_start(week + 1, self.c, s), "再下一週", self.IDLE)
        self.look(self.WORKERS[0], "沒湊滿之後")
        emit("江湖史最後幾行", [r.text for r in self.world.get_season().chronicle[-3:]])
        emit("堤上柳的名望", self.chars.load(self.WORKERS[0]).player.stats.get("fame"))

    def season(self) -> None:
        self.do(ADMIN, "end_season")
        self.do(ADMIN, "next_season")
        dw = self.world.get_season().difang
        emit("開下一季之後 WorldState.difang", dw.model_dump(mode="json") if dw is not None else None)
        self.look(self.WORKERS[0], "新的一季")

    def machines(self) -> None:
        place = self.place_of(self.affair())

        def setup(p) -> None:
            if place is not None:
                p.location, p.journey = place, None
                p.visited.add(place)
        self.make_bot(self.BOT, 81, setup)
        self.bot_turn(self.BOT, "difang:")
        a = self.affair()
        emit("假人之後這一件", {"act": a.act, "got": a.got, "heads": len(a.shares)} if a is not None else None)


# 改一個字（selftest）：湊到剛好那一下不換幕（< 改 <=），season21 acts 那一段第一幕湊滿那一下抓到
register_track("levee", LeveeScenario, (("tianxia/features/difang/actions.py",), ("    if a.got < a.need[a.act - 1]:", "    if a.got <= a.need[a.act - 1]:")), "season21",
               covers=("admin", "battle", "bounties", "bout", "checkin", "codex", "companions", "craft", "cultivation", "difang",
                       "explore", "faction", "feast", "figure_acts", "gear", "guard", "guide", "hire", "horses", "junyi",
                       "legacy", "looks", "mall", "military", "outlets", "peers", "seal", "sense", "smithy", "socialize",
                       "sortie", "stamina_plays", "story", "tavern", "territory_acts", "titles", "travel", "unfold", "yiwen", "zhuan",
                       "zongmen"))
