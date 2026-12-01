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
    test 設定：測試內容沒有門派，拜不了門、報不了名，main 沒有 lunjian 鍵、戰策一律回 PLAN_SHUT（只比得到關著與報不了的樣子）。
    這一軌走不到的：背景執行緒 lunjian-judge 本身（Feature.threads 只在 server.main 開；這裡同步叫它那一輪 judge_round）、殼的佇列忙（QUEUE 是 None）、
    模型回的字有數字或太長（judge.clean，包的 test_lunjian_plans.py 守）；單數門派對江湖試劍客、上一週同一對換對手（兩門每週都是同一對）；
    禮匣開出元寶（商城開著的季照引擎，商城關著換成素材，開出什麼照種子）；江湖頁「論劍」那一層的畫面（web/lunjian.js，網頁走查 v 回合守）。"""

    A1, A2, LATE = "鳴劍子", "守拙生", "晚到郎"
    B1, B2 = "折梅客", "聽松翁"
    LONER = "無門客"
    BOT = "擂甲"
    PLAYERS = {A1: None, A2: None, B1: None, B2: None, LONER: None, LATE: None}
    NEWBIE = "台下客"
    PHASES_FIRST = ["setup", "seat", "closed", "open", "half"]
    PHASES_SECOND = ["resume", "draw", "plans", "judge", "pay", "week2", "season", "machines"]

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


# 改一個字（selftest）：戰策的字數上限多放一個字（> n 改 > n + 1），31 個字的戰策被收下，season21 plans 那一段鳴劍子第一句抓到
register_track("tourney", TourneyScenario, (("tianxia/features/lunjian/actions.py",), ("    if len(plan) > n:", "    if len(plan) > n + 1:")), "season21",
               covers=("admin", "battle", "bounties", "bout", "checkin", "codex", "companions", "craft", "cultivation", "explore",
                       "faction", "feast", "figure_acts", "gear", "guard", "guide", "heroines", "hire", "horses", "legacy",
                       "looks", "lunjian", "mall", "military", "outlets", "peers", "seal", "sense", "smithy", "socialize",
                       "sortie", "stamina_plays", "story", "tavern", "territory_acts", "titles", "travel", "unfold", "yiwen", "zhuan",
                       "zongmen"))
