"""same_behavior 一軌一檔：tourney（這一檔登記 tourney）。"""
from __future__ import annotations

import hashlib
import json
import random

from sb.harness import ADMIN, CLOCK, emit, register_track
from sb.tracks.levee import Clocked

# ── lunjian（門派論劍，Joy 2026-11-28 #330；開關 Config.lunjian.enabled，week7、season21 打開、config.json 與測試內容關著）：工具批第 279 批 ──────────────

PLAN = "先守三招看清來路再借力打力專攻他下盤不給他喘息的機會一舉拿下"  # 剛好 30 個字（plan_chars）
LONG = PLAN + "了"  # 31 個字
SIMPLIFIED = "以静制动，后发先至"  # 簡體：收下時轉成繁體
JUDGE_A = "甲方先守後攻，抓住對手換氣的空檔，一記直拳定了勝負。"  # 假的判讀回的兩版過程（原創的字、不含數字）
JUDGE_B = "乙方繞著台邊游走，等對手追得急了，回身一掌把他推下台去。"


class FakeJudge:
    """門派論劍判讀的假模型（同 test_lunjian_plans 的 _Client）：一律回優勢 6 與上面兩版過程，記問過的那一句（judge.ask 照預算
    copy.copy 一份再問，所以記在共用的清單裡）；不連任何網址。"""

    timeout = 60

    def __init__(self) -> None:
        self.asked: list[str] = []

    def chat_structured(self, messages, model, **kw):
        self.asked.append(messages[-1]["content"])
        return model(advantage=6, a_wins=JUDGE_A, b_wins=JUDGE_B)


class SwingJudge(FakeJudge):
    """第 284 批：照問的先後依序回 advs 裡的優勢（超界的 99、-99 由 judge.ask 夾成 ±ADV_MAX 才存）；copy.copy 的複本共用同一張清單。"""

    def __init__(self, advs) -> None:
        super().__init__()
        self.advs = list(advs)

    def chat_structured(self, messages, model, **kw):
        self.asked.append(messages[-1]["content"])
        return model(advantage=self.advs[(len(self.asked) - 1) % len(self.advs)], a_wins=JUDGE_A, b_wins=JUDGE_B)


PROMPT_A = "身後現出神龍盤旋而下一掌拍落"  # 畫坊下單的兩句（原創，各含一樣要畫的巨物）
PROMPT_B = "腳下湧出麒麟踏雲撞向對手"
ART_A, ART_B = "挽燈回風掌", "鳴劍歸雲手"  # 直接穿的兩門武功（原創名字）


def _sha(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


class TourneyScenario(Clocked):
    """門派論劍的一軌（工具批第 279 批；--track tourney，自己一個資料庫）。班底的名字都是原創（PM 11/04）。
    記憶體裡（兩個行程都設）：親衛隊長、地方大事關掉（撞見會接管選單；地方大事有自己的一軌 levee）；judge_wait_hours 照預設（0.25 曆時）。
    拜門走公開的動作：照 id 排的前兩個門派包的門派（season21、week7 是白馬寺、綠林寨），擺到門派所在地按 zongmen:join:<門派>——
    鳴劍子、守拙生、晚到郎拜第一門，折梅客、聽松翁拜第二門，無門客不拜。
    每一下 lunjian: 的按鈕另寫那一下之後江湖紀錄最上面那一則（main.latest）；硬按（選單上沒有）引擎在進包之前就擋掉、那一則不變——
    所以 NO_SECT、CLOSED、NOT_LEADER、GONE 那幾句經 API 走不到（包的 test_lunjian_acts.py 直接叫 actions.act 守）；戰策的回話走路由，每一句都走得到。
    每一段結束另寫 WorldState.lunjian 的整份（分身 kit 只寫雜湊）。
    關著段（setup 先在記憶體裡把 Config.lunjian.enabled 關掉）：鳴劍子讀 /api/main 的 lunjian 鍵與 lunjian: 選項、POST /api/lunjian/plan（404）、硬按 lunjian:sign。
    開著段（記憶體裡打開）：四位報名（lunjian:sign），鳴劍子再按一次（更新分身），無門客硬按（沒拜門，main 沒有 lunjian 鍵），
    鳴劍子抽籤之前寫戰策（PLAN_SHUT），沒登入寫戰策（401）。
    前半停在報了名、還沒抽籤的那一刻。後半第一件事無條件重新登入：晚到郎報名；撥到抽籤之後（快轉再一步一步，見 levee.Clocked.to_time），
    聽松翁硬按報名（截止了）；戰策：鳴劍子 31 字（太長）、30 字（收下），守拙生空白，折梅客寫簡體（收下時轉繁體），聽松翁挑老法子（lunjian:preset:0），
    無門客寫（沒上台）；帶隊的那一位排陣（lunjian:swap:0）、同一邊不帶隊的硬按；對面讀 main.lunjian.match（hidden）。
    判（假的 client）：撥到開打之後、等模型的時限之內（同步了還沒開打：fought false、calls 空的）；直接叫 routes.judge_round(server, FakeJudge())
    （同步呼叫、鎖外、不開執行緒：第一輪寫了一對三場、問了三次，第二輪沒事），calls 三場 model true、優勢 6；再同步一下就開打。賞：五位各同步一下（_pay：戰報、素材份數、禮匣、朱印），有的照選單挑素材（lunjian:claim:<素材>）、開禮匣（open_top、open）。
    第二週：快轉到下一週，兩門各一位報名（各配兩位師兄），撥到開打加等模型的時限之後，不叫判讀，同步就照關鍵字判開打（calls 空的、bouts 三場）；兩位同步拿賞。
    換季：收季、開下一季，上一季那一份留在上一季（跟季走）；新的一季第一次同步就新開一份、只寫上一季論劍榜第一的金印（crowned、crown，週數空的；有金印另多一則傳聞，main.lunjian.crown 讀它），PlayerState.lunjian 還沒用的照帶、朱印清掉（跟帳號走）。
    假人：一位假人直接拜進第一門（zongmen.rules.join，假人沒有帳號、不走 API；同 oath 直接建檔），印 bots.idle、打分數、整季機器人的挑法、輪到自己一步。
    輸出裡分不出誰是假人（名字是原創的，跟真人同一種寫法）。
    第 284 批（#343 門派論劍第二批）接在後半最後三段：
    aftermath（換季之後）：論劍壁 wall.wall 現算的每一段與 GET /lunjian/wall（鳴劍子登入 200、新的沒登入 client 401、記憶體裡關掉開關 404）；
    凌煙閣（tourney 收了第一季、論劍榜第一是白馬寺）main.lingyan、登入與沒登入 GET /lingyan、hall.hall 的卷，「天下第一門」那一格（門派、上台的三位）由這一軌守。
    giftweek（第二季）：新開挽燈郎、攜舟客兩個帳號，各拜第一、第二門、報名；每一週讀壁（打之前、打完之後）、撥到抽籤與開打，
    假判讀 SwingJudge 三場依序回 99、-99、6（judge.ask 夾成 ±10 才存，calls 印出來）；和局沒有匣、再打下一週（最多兩週，season21、week7 第一週和局、第二週白馬寺勝）；
    勝的那一位照選單開匣。禮匣照種子（rules.roll：名號＋開過幾個，不是擲骰），兩個原創名字第一次開匣是絕招動畫（moves 1），所以 moves 是玩出來的、不寫狀態。
    studio（畫坊，looks）：開出免費一次的那一位 POST /api/looks/move 帶 free——還沒有自己的武功（先練一門……）→ 直接穿一門全服登記的武功（寫狀態，
    理由：自創、合成要心得與意境、三段式取名，craft、arts 兩軌守；畫坊只問現在練的是不是全服登記的）→ 下單（價錢 0、論劍的免費一次、免費次數 1→0、錢包不動）→
    再下一張（有單在做：OPEN_ORDER，輪不到數免費次數）→ 撤回（免費次數還回來、帳本多一筆）→ 記憶體裡關掉論劍開關再帶 free 下單（照收：畫坊與 vouchers_left 不看論劍開關）、撤回 →
    鳴劍子（沒開過絕招動畫）穿一門、硬帶 free（NO_FREE）；最後全部撤回。不連外：環境不設 TIANXIA_LOOK_GEN（不畫圖、等管理者上傳），沒帶 draft 時路由在鎖外問的
    client 是 harness 的 DeadClient（丟連線錯誤，落回關鍵字導演）。
    test 設定：測試內容沒有門派，拜不了門、報不了名，main 沒有 lunjian 鍵、戰策一律回 PLAN_SHUT（只比得到關著與報不了的樣子）；論劍壁是空的、
    凌煙閣關著（404），giftweek 印「沒有門派」、studio 沒有開出免費一次的人。
    這一軌走不到的：背景執行緒 lunjian-judge 本身（Feature.threads 只在 server.main 開；這裡同步叫它那一輪 judge_round）、殼的佇列忙（QUEUE 是 None）、
    模型回的字有數字或太長（judge.clean，包的 test_lunjian_plans.py 守）；單數門派對江湖試劍客、上一週同一對換對手（兩門每週都是同一對）；
    禮匣開出元寶（商城開著的季照引擎，商城關著換成素材，開出什麼照種子）；江湖頁「論劍」那一層的畫面（web/lunjian.js，網頁走查 v 回合守）；
    rules.swing_of 自己那一道夾（judge.ask 與 rule_call 都先夾過才存，經公開路由收到的永遠在 ±10 內；超界的由 judge.ask 那一道守）；
    畫坊的產圖、管理者上傳上架（/api/do/moves_upload 會寫圖檔）、上架之後免費次數用完的那一種 NO_FREE、試劍客贏了不上壁。"""

    A1, A2, LATE = "鳴劍子", "守拙生", "晚到郎"
    B1, B2 = "折梅客", "聽松翁"
    LONER = "無門客"
    BOT = "擂甲"
    PLAYERS = {A1: None, A2: None, B1: None, B2: None, LONER: None, LATE: None}
    NEWBIE = "台下客"
    GIFTED = ("挽燈郎", "攜舟客")  # 第 284 批 giftweek 才開的帳號（不加進 PLAYERS：會改 setup、舊段全變）
    PHASES_FIRST = ["setup", "seat", "closed", "open", "half"]
    PHASES_SECOND = ["resume", "draw", "plans", "judge", "pay", "week2", "season", "machines", "aftermath", "giftweek", "studio"]

    def tune(self) -> None:
        cfg = self.c.config
        cfg.guard.enabled = False
        cfg.difang.enabled = False

    def switch_on(self) -> None:
        self.tune()
        self.c.config.lunjian.enabled = True

    def setup(self) -> None:
        """關著段從這裡起：week7、season21 的門派論劍開著，這一軌要比關著，先在記憶體裡關掉（open 那一段 switch_on）。"""
        self.tune()
        self.c.config.lunjian.enabled = False
        super().setup()

    def phase_end(self, name: str) -> None:
        super().phase_end(name)
        self.book(f"段落 {name}")

    # ── 小工具 ──

    def book(self, tag: str) -> None:
        lw = self.world.get_season().lunjian
        if lw is None:
            emit(f"{tag} WorldState.lunjian", None)
            return
        d = lw.model_dump(mode="json")
        for w in d.get("weeks", []):
            for e in w.get("entries", {}).values():
                e["kit"] = _sha(e.get("kit"))
            for m in w.get("matches", []):
                for side in ("seats_a", "seats_b"):
                    for s in m.get(side, []):
                        s["kit"] = _sha(s.get("kit"))
        emit(f"{tag} WorldState.lunjian", d)

    def bag(self, who: str, tag: str) -> None:
        b = self.chars.load(who).player.lunjian
        emit(f"{who} {tag}：PlayerState.lunjian", b.model_dump(mode="json") if b is not None else None)

    def look(self, who: str, tag: str):
        main = self.main(who)
        main = main if isinstance(main, dict) else {}
        emit(f"{who} {tag}：lunjian 的鍵", sorted(k for k in main if k.startswith("lunjian")))
        emit(f"{who} {tag}：main.lunjian", main.get("lunjian"))
        emit(f"{who} {tag}：選單上的 lunjian:", sorted(i for i in self.ids(main) if i.startswith("lunjian:")))
        return main

    def plan(self, who: str, text: str) -> None:
        """寫一句戰策（POST /api/lunjian/plan）：另寫回話那一句。"""
        status, data = self.call(who, "POST", "/api/lunjian/plan", {"text": text})
        emit(f"{who} 寫戰策 {len(text)} 字 {status}", data.get("message") if isinstance(data, dict) else data)

    def anon_plan(self) -> None:
        """沒登入的人寫戰策（不放進 self.clients：login_all 會拿它去重新登入）。"""
        self.begin()
        r = self.TestClient(self.server.app).post("/api/lunjian/plan", json={"text": PLAN})
        emit(f"沒登入 POST /api/lunjian/plan {r.status_code}", r.text[:200])

    def sects(self) -> list[str]:
        """門派包自己的門派（Sect.switch 是 zongmen、開著的），照 id 排的前兩個；不到兩個是空的。"""
        own = sorted(sid for sid, s in self.open_sects().items() if getattr(s, "switch", None) == "zongmen")
        return own[:2] if len(own) >= 2 else []

    def week_no(self) -> int:
        from tianxia import calendar

        s = self.world.get_season()
        return int(calendar.point(s.time, self.c, s).week)

    def when(self, kind: str, week: int) -> float:
        from tianxia.features.lunjian import rules

        s = self.world.get_season()
        return float(getattr(rules, f"{kind}_at")(week, self.c, s))

    def wait_seconds(self) -> float:
        from tianxia import calendar

        return float(self.c.config.lunjian.judge_wait_hours) * float(calendar.cal_hour_seconds(self.c, self.world.get_season()))

    def match_now(self):
        lw = self.world.get_season().lunjian
        w = next((x for x in (lw.weeks if lw is not None else []) if x.week == self.week_no()), None)
        return w.matches[0] if w is not None and w.matches else None

    def by_key(self, m) -> dict[str, str]:
        return {s.key: s.name for s in m.seats_a + m.seats_b if s.key}

    # ── 段落 ──

    def seat(self) -> None:
        sects = self.sects()
        emit("拜的兩門", sects)
        if not sects:
            return
        for sid, people in zip(sects, ((self.A1, self.A2, self.LATE), (self.B1, self.B2))):
            loc = self.c.sects[sid].location
            for who in people:
                self.place(who, loc)
                self.press(who, f"zongmen:join:{sid}")
        emit("各人的門派", {who: self.chars.load(who).player.sect for who in self.PLAYERS})

    def closed(self) -> None:
        self.look(self.A1, "關著")
        self.plan(self.A1, PLAN)
        self.press(self.A1, "lunjian:sign")

    def open(self) -> None:
        self.switch_on()
        self.look(self.A1, "打開之後")
        for who in (self.A1, self.A2, self.B1, self.B2):
            self.press(who, "lunjian:sign")
        self.press(self.A1, "lunjian:sign")  # 更新分身
        self.press(self.LONER, "lunjian:sign")
        self.plan(self.A1, PLAN)  # 抽籤之前
        self.anon_plan()
        self.look(self.LONER, "沒拜門")

    def half(self) -> None:
        """前半停在這裡：四位報了名、還沒抽籤。"""
        self.look(self.B1, "前半停在這裡")

    def resume(self) -> None:
        self.switch_on()
        self.login_all()

    def draw(self) -> None:
        self.press(self.LATE, "lunjian:sign")
        self.to_time(self.when("draw", self.week_no()), "抽籤", self.LONER, exact=True)
        self.press(self.B2, "lunjian:sign")  # 截止了
        self.look(self.A1, "抽籤之後")

    def plans(self) -> None:
        self.plan(self.A1, LONG)
        self.plan(self.A1, PLAN)
        self.plan(self.A2, "   ")
        self.plan(self.B1, SIMPLIFIED)
        self.press(self.B2, "lunjian:preset:0")
        self.plan(self.LONER, PLAN)
        m = self.match_now()
        if m is None:
            emit("沒有抽到籤：略過排陣", None)
            return
        from tianxia.features.lunjian import rules

        names = self.by_key(m)
        for seats in (m.seats_a, m.seats_b):
            lead = names.get(rules.leader(seats))
            other = next((s.name for s in seats if s.key and s.name != lead), None)
            emit("帶隊與同邊的一位", {"帶隊": lead, "不帶隊": other})
            if lead is not None:
                self.press(lead, "lunjian:swap:0")
            if other is not None:
                self.press(other, "lunjian:swap:0")
        self.look(self.B1, "定好戰策")

    def judge(self) -> None:
        self.to_time(self.when("fight", self.week_no()), "開打的時刻", self.LONER, exact=True)
        self.book("到了開打、還沒判")
        from tianxia.features.lunjian import routes

        client, wrote = FakeJudge(), []
        for _ in range(4):
            got = routes.judge_round(self.server, client)
            wrote.append(got)
            if not got:
                break
        emit("判讀那一輪", {"寫了": wrote, "問了幾次": len(client.asked), "第一場問的": client.asked[0] if client.asked else None})
        self.book("判好了")
        self.look(self.LONER, "判好之後同步")

    def pay(self) -> None:
        for who in (self.A1, self.A2, self.LATE, self.B1, self.B2):
            main = self.look(who, "開打之後")
            self.latest(who, main, "同步")
            self.bag(who, "拿了賞")
        for who in (self.A1, self.A2, self.LATE, self.B1, self.B2):
            ids = self.ids(self.main(who))
            claims = sorted(i for i in ids if i.startswith("lunjian:claim:"))
            if claims:
                self.press(who, claims[0])
            for oid in ("lunjian:open_top", "lunjian:open"):
                if oid in ids:
                    self.press(who, oid)
            self.bag(who, "用過之後")
        emit("江湖史最後幾行", [r.text for r in self.world.get_season().chronicle[-3:]])

    def week2(self) -> None:
        week = self.week_no()
        from tianxia import calendar

        self.to_time(calendar.week_start(week + 1, self.c, self.world.get_season()), "下一週", self.LONER)
        week = self.week_no()
        for who in (self.A1, self.B1):
            self.press(who, "lunjian:sign")
        self.to_time(self.when("draw", week), "第二週抽籤", self.LONER, exact=True)
        self.to_time(self.when("fight", week) + self.wait_seconds(), "第二週開打加等模型的時限", self.LONER, exact=True)
        self.book("第二週照關鍵字判")
        for who in (self.A1, self.B1):
            main = self.look(who, "第二週開打之後")
            self.latest(who, main, "同步")
            self.bag(who, "第二週的賞")

    def season(self) -> None:
        self.do(ADMIN, "end_season")
        self.book("收季之後")
        self.do(ADMIN, "next_season")
        self.book("開下一季之後")
        for who in self.PLAYERS:
            self.main(who)
            self.bag(who, "新的一季")
        emit("新的一季各人的門派", {who: self.chars.load(who).player.sect for who in self.PLAYERS})

    def machines(self) -> None:
        sects = self.sects()

        def setup(p) -> None:
            if not sects:
                return
            from tianxia.features.zongmen import rules as zrules

            sect = self.c.sects[sects[0]]
            zrules.join(p, self.c, sect)
            p.location, p.journey = sect.location, None
            p.visited.add(sect.location)
        self.make_bot(self.BOT, 91, setup)
        from tianxia.engine import Game
        from tianxia.features.lunjian import bots

        self.begin()
        g = Game(self.c, self.chars.load(self.BOT), random.Random(0), self.world)  # 不存
        g.client = None
        g.sync(CLOCK[0])
        emit(f"{self.BOT} 眼前的 lunjian: 白按不按", {o.id: bots.idle(g, o) for o in g.options(odds=False) if o.id.startswith("lunjian:")})
        self.bot_turn(self.BOT, "lunjian:")
        self.book("假人之後")

    # ── 第 284 批：論劍壁、凌煙閣「天下第一門」、禮匣的免費絕招動畫與畫坊（#343）──

    def wall(self, tag: str) -> None:
        """讀論劍壁：wall.wall 現算的每一段（季、每一格、卷頭的金印）；鳴劍子 GET /lunjian/wall 與一個新的沒登入 client（狀態、長度、整頁 sha256）。"""
        import dataclasses

        from tianxia.features.lunjian import actions, wall

        emit(f"論劍壁 {tag}：wall.wall", [dataclasses.asdict(b) for b in wall.wall(self.world, self.c, actions.GUEST_SECT)])
        for who, client in (("登入", self.clients[self.A1]), ("沒登入", None)):
            self.begin()
            r = (client or self.TestClient(self.server.app)).get("/lunjian/wall")
            emit(f"論劍壁 {tag}：{who} GET /lunjian/wall", {"status": r.status_code, "len": len(r.text),
                                                           "sha": hashlib.sha256(r.text.encode("utf-8")).hexdigest()})

    def aftermath(self) -> None:
        """換季之後：論劍壁三種讀法（登入、沒登入、開關關著），凌煙閣第 1 卷「天下第一門」那一格（tourney 收了第一季、論劍榜第一是有的）。"""
        import dataclasses

        from tianxia.features.lingyan import hall

        self.wall("換季之後")
        self.c.config.lunjian.enabled = False
        try:
            self.begin()
            r = self.clients[self.A1].get("/lunjian/wall")
            emit("論劍壁 開關關著：登入 GET /lunjian/wall", [r.status_code, r.text[:200]])
        finally:
            self.c.config.lunjian.enabled = True
        emit("凌煙閣開關", self.c.config.lingyan.enabled)
        main = self.main(self.A1)
        emit("凌煙閣：main.lingyan", main.get("lingyan") if isinstance(main, dict) else None)
        for who, client in (("登入", self.clients[self.A1]), ("沒登入", None)):
            self.begin()
            r = (client or self.TestClient(self.server.app)).get("/lingyan")
            emit(f"凌煙閣：{who} GET /lingyan", {"status": r.status_code, "len": len(r.text), "sha": hashlib.sha256(r.text.encode("utf-8")).hexdigest(),
                                                "天下第一門": "天下第一門" in r.text})
        scrolls, live = hall.hall(self.world, self.c)
        emit("凌煙閣：卷", {"live": live, "scrolls": [dataclasses.asdict(s) for s in scrolls]})
        emit("凌煙閣：天下第一門那一格", [[s.number, c.name, [[h.label, h.deed] for h in c.honors if h.kind == hall.LUNJIAN]] for s in scrolls for c in s.cells
                                     if any(h.kind == hall.LUNJIAN for h in c.honors)])

    def newcomer(self, who: str) -> None:
        """第二季才來的人：開帳號、建角色、略過教學、選掉待選的事件（同 base.setup 那幾行）；後半的 login_all 只重登已有的，新段開的不受影響。"""
        self.clients[who] = self.TestClient(self.server.app)
        self.passwords[who] = "pw-" + self.login_of(who)
        self.sign_up(who)
        self.call(who, "POST", "/api/character", {"name": who, "gender": "男"})
        self.do(who, "skip_tutorial")
        self.settle_choices(who)

    def edit_state(self, name: str, fn) -> None:
        with self.world.action_lock():
            state = self.chars.load(name)
            fn(state)
            self.chars.save(state)

    def moves_of(self, who: str) -> int:
        main = self.main(who)
        lj = main.get("lunjian") if isinstance(main, dict) else None
        return int(lj.get("moves") or 0) if isinstance(lj, dict) else 0

    def gift_week(self, n: int) -> None:
        """第二季的一週：挽燈郎、攜舟客報名 → 讀壁（還沒打）→ 撥到抽籤、開打 → 假判讀（三場依序 99、-99、6）判 → 兩位同步拿賞、照選單開匣 → 讀壁。"""
        week = self.week_no()
        for who in self.GIFTED:
            self.press(who, "lunjian:sign")
        self.wall(f"第二季第 {n} 趟還沒打")
        self.to_time(self.when("draw", week), f"第二季第 {n} 趟抽籤", self.LONER, exact=True)
        self.to_time(self.when("fight", week), f"第二季第 {n} 趟開打的時刻", self.LONER, exact=True)
        from tianxia.features.lunjian import routes

        client, wrote = SwingJudge((99, -99, 6)), []
        for _ in range(4):
            got = routes.judge_round(self.server, client)
            wrote.append(got)
            if not got:
                break
        lw = self.world.get_season().lunjian
        w = next((x for x in (lw.weeks if lw is not None else []) if x.week == week), None)
        emit(f"第二季第 {n} 趟判讀", {"寫了": wrote, "問了幾次": len(client.asked),
                                     "calls": [[[c.seat, c.adv, c.model] for c in m.calls] for m in (w.matches if w is not None else [])]})
        for who in self.GIFTED:
            main = self.look(who, f"第二季第 {n} 趟開打之後")
            self.latest(who, main, "同步")
            self.bag(who, f"第二季第 {n} 趟拿了賞")
        for who in self.GIFTED:
            ids = self.ids(self.main(who))
            for oid in ("lunjian:open_top", "lunjian:open"):
                if oid in ids:
                    self.press(who, oid)
            self.bag(who, f"第二季第 {n} 趟開了匣")
            emit(f"{who} 第二季第 {n} 趟：main.lunjian.moves", self.moves_of(who))
        self.book(f"第二季第 {n} 趟打完")
        self.wall(f"第二季第 {n} 趟打完")

    def giftweek(self) -> None:
        """第二季：新來的兩位各拜一門、報名，打一週（和局、開不出絕招動畫就再打一週，最多兩週）。禮匣照種子（rules.roll：名號＋開過幾個），
        兩個原創名字第一次開匣普通、頂匣都是絕招動畫（計畫第二節照預設表算過），所以不寫 moves、照玩出來的印。"""
        sects = self.sects()
        for who in self.GIFTED:
            self.newcomer(who)
        if not sects:
            emit("第二季：沒有門派，拜不了門", None)
            return
        for sid, who in zip(sects, self.GIFTED):
            self.place(who, self.c.sects[sid].location)
            self.press(who, f"zongmen:join:{sid}")
        emit("第二季新來的兩位的門派", {who: self.chars.load(who).player.sect for who in self.GIFTED})
        for n in (1, 2):
            if n > 1:
                from tianxia import calendar

                self.to_time(calendar.week_start(self.week_no() + 1, self.c, self.world.get_season()), "第二季下一週", self.LONER)
            self.gift_week(n)
            if any(self.moves_of(who) > 0 for who in self.GIFTED):
                return
        emit("第二季兩週都沒開出絕招動畫", None)
        # 第 287 批：開不出就讓這一軌倒（兩邊都倒＝紅得明白），不再安靜地少掉 studio 那一段。重挑名號的算法（計畫第 287 批第四節）：
        # t = Config.lunjian、key = characters.name_key(名號)，要
        #   lunjian.rules.open_box(t.box, rules.roll("匣", key, 1, 0))[0] == "move" 而且
        #   lunjian.rules.open_box(t.top_box, rules.roll("匣", key, 1, 1))[0] == "move"
        # （同 lunjian.actions._open 的種子：名號＋開過幾個，b.count 先加一才擲，所以第一個匣是 1），兩個都要：拿到的不管是普通匣還是頂匣、
        # 第一個開的都是絕招動畫（這兩個名號 761693f40 的預設表量過：頂匣(1,1)、普通匣(1,0) 都是 move，普通匣(2,0) 不是）；
        # 挑到的再 git grep 整個 repo 不撞名，換掉 GIFTED。
        line = "挽燈郎、攜舟客開不出絕招動畫：匣表或種子變了，要重挑名號（怎麼挑見計畫第 287 批第四節、tourney.giftweek 的註）"
        emit(line, None)
        raise RuntimeError(line)

    def studio_view(self, who: str, tag: str) -> None:
        """畫坊那一側：GET /api/looks 的 moves.free、main.lunjian.moves、錢包餘額與帳本筆數、每一張絕招單（價錢、是不是論劍的免費一次、狀態、退了沒）。"""
        from tianxia.characters import name_key
        from tianxia.core import lunjian_base
        from tianxia.wallet import Wallet

        _, data = self.call(who, "GET", "/api/looks")
        looks = data.get("moves") if isinstance(data, dict) else None
        w, key = Wallet(self.world.db), name_key(who)
        emit(f"畫坊 {tag}：{who}", {
            "looks.moves.free": looks.get("free") if isinstance(looks, dict) else looks,
            "main.lunjian.moves": self.moves_of(who),
            "balance": w.balance(key), "ledger": len(w.ledger(key)),
            "orders": [[b.price, bool((b.data or {}).get(lunjian_base.VOUCHER)), (b.data or {}).get("status"), b.refunded is None]
                       for b in w.purchases(key) if "scene" in (b.data or {})],
        })

    def open_orders(self, who: str) -> list[int]:
        from tianxia.characters import name_key
        from tianxia.features.looks import moves, orders
        from tianxia.wallet import Wallet

        return [m.pid for m in moves.mine(Wallet(self.world.db), name_key(who)) if m.status in orders.CAN_WITHDRAW]

    def order(self, who: str, prompt: str, ref: str, tag: str) -> None:
        status, data = self.call(who, "POST", "/api/looks/move", {"prompt": prompt, "ref": ref, "free": True})
        emit(f"畫坊 {tag}：{who} 帶 free 下單 {status}", data.get("message") if isinstance(data, dict) else data)

    def withdraw_all(self, who: str, tag: str) -> None:
        for pid in self.open_orders(who):
            status, data = self.call(who, "POST", "/api/looks/withdraw", {"id": pid, "kind": "move"})
            emit(f"畫坊 {tag}：{who} 撤回 {status}", data.get("message") if isinstance(data, dict) else data)

    def wear(self, who: str, name: str) -> None:
        """直接穿一門全服登記的武功（同 aftermath.thick 與 tests/core/test_engine.py 的 _wear_trait_art；理由：自創、合成要心得、意境與三段式取名，
        這一軌走不到，craft、arts 兩軌守；畫坊只問「現在練的是不是全服登記的」）。"""
        from tianxia import arts as arts_mod
        from tianxia.martial_arts import Insight, generate_from_name

        iid = f"悟:{name}"
        art = generate_from_name(name, "武學", name, attribute="實").model_copy(
            update={"origin": "fused", "affinity": ["實"], "slot_adjust": max(0, 1 - arts_mod.slot_count(self.c, "下品"))})
        emit(f"{who} 登記 {name}", self.world.claim_skill_name(art))

        def fn(state) -> None:
            p = state.player
            p.own_insights[iid] = Insight(id=iid, name=name[:2], attribute="實")
            p.insight_strength[iid] = 1
            p.insights = [*p.insights, iid]
            p.art_slots[art.id] = [iid]
            p.member.wugong_id = art.id
            p.art_quality[art.id] = "下品"
        self.edit_state(who, fn)

    def studio(self) -> None:
        """畫坊（looks）用論劍禮匣開出的免費一次：沒有自己的武功（NO_ART）→ 穿一門 → 帶 free 下單（免費次數少一、錢包不扣）→ 再下一張（有單在做：OPEN_ORDER，
        輪不到數免費次數）→ 撤回（還回來）→ 論劍開關關著再帶 free 下一張（照實印）→ 撤回；鳴劍子（沒開過絕招動畫）穿一門、硬帶 free（NO_FREE）。
        不連外：環境沒設 TIANXIA_LOOK_GEN（不畫圖、等管理者上傳），沒帶 draft 時路由在鎖外問的 client 是 harness 的 DeadClient（丟連線錯誤，落回關鍵字導演）。"""
        who = next((x for x in self.GIFTED if x in self.clients and self.moves_of(x) > 0), None)
        emit("畫坊：開出免費一次的那一位", who)
        if who is None:
            return
        self.studio_view(who, "穿武功之前")
        self.order(who, PROMPT_A, "sb284-free-0001", "沒有自己的武功")
        self.wear(who, ART_A)
        self.studio_view(who, "穿了武功")
        self.order(who, PROMPT_A, "sb284-free-0002", "第一張")
        self.studio_view(who, "第一張之後")
        self.order(who, PROMPT_B, "sb284-free-0003", "有單在做")
        self.withdraw_all(who, "撤回第一張")
        self.studio_view(who, "撤回之後")
        self.c.config.lunjian.enabled = False
        try:
            self.order(who, PROMPT_B, "sb284-free-0004", "論劍關著")
            self.studio_view(who, "論劍關著")
            self.withdraw_all(who, "論劍關著")
        finally:
            self.c.config.lunjian.enabled = True
        self.wear(self.A1, ART_B)
        self.studio_view(self.A1, "沒有免費次數")
        self.order(self.A1, PROMPT_B, "sb284-free-0005", "沒有免費次數")
        for x in (who, self.A1):
            self.withdraw_all(x, "收尾")
            self.studio_view(x, "收尾")


# 改一個字（selftest）：戰策的字數上限多放一個字（> n 改 > n + 1），31 個字的戰策被收下，season21 plans 那一段鳴劍子第一句抓到
register_track("tourney", TourneyScenario, (("tianxia/features/lunjian/actions.py",), ("    if len(plan) > n:", "    if len(plan) > n + 1:")), "season21",
               covers=("admin", "battle", "bounties", "bout", "checkin", "codex", "companions", "craft", "cultivation", "explore",
                       "faction", "feast", "figure_acts", "gear", "guard", "guide", "hire", "horses", "junyi", "legacy",
                       "lingyan", "looks", "lunjian", "mall", "military", "outlets", "peers", "seal", "sense", "smithy",
                       "socialize", "sortie", "stamina_plays", "story", "tavern", "territory_acts", "titles", "travel", "unfold", "yiwen",
                       "zhuan", "zongmen"))
