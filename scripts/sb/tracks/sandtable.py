"""same_behavior 一軌一檔：sandtable（這一檔登記 sandtable）。"""
from __future__ import annotations

import contextlib
import math
import re
import time
from pathlib import Path

from sb.harness import ADMIN, CLOCK0, STEP, STEP_SECONDS, emit, register_track
from sb.tracks.levee import Clocked

# ── junyi（軍議，Joy 2026-12-02 #361～#395；開關 Config.junyi.enabled，week7、season21 打開、config.json 與測試內容關著）：工具批第 304 批 ──────

_ANSWER: list = [None]  # 替身模型這一下要答的 {road, score, reply}；None＝不答（照下一層丟連線錯誤，同死的模型）
_ASKED: list = [0]  # 替身模型答過幾次（讀回來對：該問的那一下真的問到了）
_CLIENTS: dict[type, type] = {}


def _sand_client(base: type) -> type:
    """獻策判讀的替身模型（base 是 _setup_child 換好的 client 類別）：只認軍議的 Reply（schema 的模組結尾是 junyi.judge），
    _ANSWER 有值才答，答之前把送來的 messages 整份寫進輸出（玩家那一句原樣在提示裡：審查「玩家的字原樣進提示」靠這一行看）；
    其餘叫法照 base（丟連線錯誤）。不連任何網路。"""
    if base not in _CLIENTS:

        class SandClient(base):
            def chat_structured(self, messages, schema, *a, **k):
                if (schema.__name__ == "Reply" and schema.__module__.endswith("junyi.judge") and _ANSWER[0] is not None):
                    emit("模型單子 Reply", {"messages": messages, "rest": repr((a, sorted(k.items())))})
                    _ASKED[0] += 1
                    return schema(**_ANSWER[0])
                return super().chat_structured(messages, schema, *a, **k)

        _CLIENTS[base] = SandClient
    return _CLIENTS[base]


class SandtableScenario(Clocked):
    """軍議一軌（工具批第 304 批；--track sandtable，自己一個資料庫）。班底的名字都是原創（PM 11/04）：官軍帳前燈（官甲）、執圭生（官乙）、
    量沙翁（官丙）、聽鼓人（官丁），黃巾負薪漢（黃甲）、磨刀叟（黃乙），散人觀棋客，補位的列席生，序章裡的方及冠。全部經公開的路：
    選項 junyi:go、junyi:skip、junyi:back:<路>、junyi:none（/api/choose）、POST /api/do/junyi_speak {text, form}（鎖外三段式）、/api/main 的 main.junyi.card、
    同步掛鉤（散會定策、議事錄）；管理者 fast_forward、cancel_battle、resolve_event、end_season、next_season。這一包沒有旁檔、沒有自己的 HTTP 路由，
    帳全在主資料庫（WorldState.junyi、council、chapter_weights、beat_credit、stance_counts／stance_active），每段的資料庫雜湊都比得到。

    記憶體調的（兩個行程都經 __init__／resume）：LOUD＝("junyi",)（第 303 批落地之後 Scenario 預設把軍議壓掉，靠這一行不被壓；不寫 junyi.enabled＝True，
    照設定走：week7、season21 開著，test 關著）；figure_life.world_now_call_days 壓成 0.0、difang.follow_front 壓成 False（第 303 批落地前後輸出一樣；
    這一軌沒有哪一格靠點將信或跟著戰線）；親衛隊長、門派論劍關掉（同 levee：撞見與論劍會接管選單）；替身模型（_sand_client，照 battle 軌的
    from_config 包一層）；topup 的 KEY_FILE 指到暫存夾裡不存在的檔（這一軌不打 /api/topup*，保險）。shut 那一段在記憶體關 junyi.enabled、段尾放回。
    setup 先把步數推到下一個台灣週一 00:00（從 CLOCK0、STEP_SECONDS、pill_day_utc_offset_hours 現算，照 calendar 的週幾算法；不是 720 步就 raise：
    CLOCK0 被人改過、整軌的時程要重估），再管理者登入、開季（兩個請求，季開在週一 00:02）——不推的話 season21 的潁川那件大事與長社火攻在開季之前就過了。
    每一段開頭印「時程」（三場會的開帳、散會、大事相對開季的世界小時，timetable.when_in＋rules.window 現算）。
    路 id、同僚、關鍵字、兵符與位置、history、陣勢、職位、份量、時刻都從內容檔（rules.meetings）、卡、設定現讀，照「角色」挑；三場會照角色認：
    兩軍都有、擲骰、大事最早的一場（潁川）；大事是全服決戰的一場（長社）；只有一軍的一場（廣宗）。湊不出要的角色就 raise。

    段落的先後寫死，世界時間只往前走：early（開關開著、潁川開帳之前）→ shut（進了窗口、記憶體關著：要在窗口裡關才看得出差別）→ invite（窗口裡、開著）。
    前半：seat 投靠（Scenario.join）；early 官甲、黃甲、散人都沒有選項與卡；shut 三位讀 main（沒有 junyi 鍵、沒有 junyi: 選項）、硬按 junyi:go、
    junyi_speak 帶 text 與只帶 form 各一次（關著照程式回 200、message 空——不是 404）、WorldState.junyi 還是 None；invite 官甲、黃甲各有 junyi:go、junyi:skip
    與卡（phase open、inside 假、沒有 colleagues，各看自己那一邊主公的帳），散人什麼都沒有；tent 官甲赴會（帳外那一句、進帳、問話、四位同僚）、
    附議「路序在 history 前面、有同僚主張的第一路」（平手時 rules.decide 照史書，排在 history 後面的話看不出平手），官丙赴會說無異議，官丁告假再硬按赴會，
    開過口的人選單上沒有 junyi:（硬按 back、none），還沒進帳的官乙打 junyi_speak（照程式回「會已經散了。」），黃甲、黃乙赴會；speak 官乙進帳，死的模型
    依序打空字、帶英文的一句、超過 speak_max 的一句、不含任何關鍵字的一句（四格都不記帳），最後用 history 那一路的關鍵字現組一句：歸那一路、份量 weight_back、
    第三格「策」。前半停在這裡（官軍說到一半、黃巾兩位進了帳還沒開口）。
    後半第一件事 switch_on＋無條件重新登入。table 替身模型設成會答、黃甲只擺陣（輸出沒有「模型單子」：只擺陣不問模型），陣勢挑成剋官軍 history
    那一路主公自己的陣、路不是黃巾的 history；黃乙先打三格不記帳的：位置不在桌上、同一個位置擺兩枚（都回「這一陣擺不成。」），form 與 text 都空
    （不是壞陣：進不了只擺陣那一支，走 speak_request 回獻策空字那一句，句子跟前兩格不同是故意的），再帶 text＋form（路照陣、份量 weight_form）。
    adjourn 管理者一次 fast_forward 跨過散會、不跨大事（直接打，不用 to_time：to_time 的 poke 讀 /api/main 就是同步、當場定策），快轉之後 season_now
    讀回落在散會與大事之間；兩邊 decided 還是空的（同審查：散會只在有人同步時才跑，advance 不跑包的 on_sync、look 不同步）；server.world_step
    一下還是空的；散人讀一次 main 兩邊都定了（誰先同步誰定，不分陣營）：官軍兩路各 weight_back 平手照史書，黃巾是擺陣的那一路；江湖史兩邊各一則軍議的、
    點名讀回；adopted；議事錄官甲（赴會）、官丁（告假）各收一次（told）；陣勢相剋（黃巾剋官軍）：chapter_weights 黃巾多 form_beat_weight、beat_credit、
    roll_mod；擲骰的大事 council 兩邊 roles 都空。beat 一步一步走過大事：結果、公告、兩邊的卡——week7 帳期疊著，潁川一進 timeline 官軍的卡同一下就換成
    長社那一場（phase open），season21 才是真的沒有卡。
    showdown（長社）：先驗前提與步數預算（season_now 落在開帳與散會之間、離散會的分鐘數夠這一段用），赴會之前印官甲、官乙、官丁的 battle_role；
    官甲 text＋form（替身答 score 9、回話帶數字：說服力夾成 3、回話被洗掉改用內容檔那一句），官乙只擺陣（同一路；陣勢剋黃巾 history 那一路主公的陣、
    而且不是強攻），官丙只帶 text（替身答 none：記成無異議，同審查：唯一一次開口就這樣用掉、沒有提示）再硬按附議、再打一次；擺局面：world.mutate_season
    把黃巾主公這一週的心意擺成被勸到不是 history 的那一路（stance_counts 到門檻、stance_active 是它、stance_week 對上這一週）；有人同步定策：黃巾沒人赴會
    照史書、那一路的票被抬到比別路多 1、stance_active 換手（同審查：蓋掉先前勸出來的）；官軍 seat.form、adopted、council（roles 軍師與陣勢的職位）；
    chapter_weights 官軍多 form_beat_weight；官丁（沒赴會沒告假）收不到議事錄；battle_role 還是天生的（還沒開集結）。
    posts 一步一步走過決戰時刻開集結：plans 對得上 council、commanders 有人（空的就 raise：generals.on_muster 沒人上陣連戰策都不快照）、起點與
    chapters.showdown_edge；battle_role 照點將；四位擺到決戰的大區加入，participants 的 role；卡的 record.role、record.clash；推過集結截止，orders
    兩邊各是 plans 那一招、官軍將令以「這是軍議定的…」收尾（不打完）。cancel 管理者取消決戰：showdowns_cancelled、council 還在、battle_role 還是點將的那個
    （同審查）、官軍的卡停在長社的「決議」（取消的決戰不進 timeline，同一邊下一場露不出來）；GET /api/admin 的 results 挑這件大事第一個鍵打 resolve_event，
    進了 timeline 職位才回來，卡在 week7 當場換成廣宗那一場（開帳早就過了）、season21 沒有卡（廣宗還沒開帳）。
    lone（廣宗，只有官軍）：長社進了 timeline 才露面；黃甲什麼都沒有，官甲進帳回話最後是探馬那一句（卡的 scout，showdown 假）；官甲擺「被探馬那一招剋住」
    的陣，官乙只帶 text（替身答官甲那一路、score 2：weight_speak 加夾過的加成），官丙只帶 text（替身答不在清單上的路：記成無異議）。seats 補位的人
    （make_bot，setup 裡 PlayerState.faction 與 BotProfile.faction 都設成官軍——真的補位的人兩格一致，bot_runner 也這樣；軍議只讀 PlayerState 那一格）
    bot_turn 到他開過口為止：said 是 [路, weight_bot, 「附」]、開過口之後選單沒有 junyi:；散會：decided、roles 空、相剋輸了份量加在沒有會的黃巾那一邊
    （照程式印）、議事錄相剋那一行。season 收季、開下一季（開之前同 setup 把步數推到下一個週一 00:00）：WorldState.junyi 回 None、council 等清空，
    投靠沒了的人重新投靠。idle（整場白做，同審查）：潁川開帳官甲、黃甲各附議一路，管理者一次 fast_forward 同時跨過散會與大事，之後每個人同步：
    decided 一直是空的、江湖史沒有那一則、council 與 chapter_weights 沒有這一件、議事錄收不到、主公的心意沒動。late（戰策遲到，同審查）：長社開帳官甲擺陣，
    一次 fast_forward 跨過散會與決戰時刻（advance 存回之後當場開集結），先讀 plans，官甲同步一次才定策，再讀 plans、議事錄、battle_role，推過集結截止讀 orders，
    最後取消決戰。每一段結束另寫 WorldState.junyi（model_dump）、council、三件大事的 chapter_weights 與 beat_credit、三位主公的 stance、江湖史最後幾則。
    test 設定：測試內容沒有人物表、時刻表、陣營，junyi 關著：shut 那一段照打關著那一串（/api/main、硬按 junyi:go、junyi_speak），其餘各段只印
    「這份內容沒有軍議」。輸出裡分不出誰是補位的人。

    這一軌走不到的：A 段開單之後 C 段之前散會（一個請求切不開）；act 裡的「這一場你已經開過口了」（選單先擋掉，硬按只到引擎那一層）；模型排隊與核心優先
    （軌的行程 server.QUEUE 是 None，tests/server/test_llm_queue.py 守；審查「核心優先開著時別的模型呼叫可能排不到」列在這裡）；同一個人第二條連線；
    主公不在場（_host_ok）；座次到上席（一季三場、名號不重複點到兩次以上）；真模型會不會被玩家的字說動（替身是寫死的）；畫面 web/junyi.js（網頁走查的事，
    這一波沒有一個回合拍議帖、帳內、會議桌）。"""

    LOUD = ("junyi",)
    GA, GB, GC, GD = "帳前燈", "執圭生", "量沙翁", "聽鼓人"  # 官甲～官丁
    HA, HB = "負薪漢", "磨刀叟"  # 黃甲、黃乙
    LOOSE = "觀棋客"  # 散人
    FILLER = "列席生"  # 補位的人
    PLAYERS = {"帳前燈": "guan", "執圭生": "guan", "量沙翁": "guan", "聽鼓人": "guan", "負薪漢": "huang", "磨刀叟": "huang", "觀棋客": None}
    NEWBIE = "方及冠"
    PHASES_FIRST = ["setup", "seat", "early", "shut", "invite", "tent", "speak"]
    PHASES_SECOND = ["resume", "table", "adjourn", "beat", "showdown", "posts", "cancel", "lone", "seats", "season", "idle", "late"]

    def __init__(self, root: Path, profile: str, db: Path):
        super().__init__(root, profile, db)
        self.quiet()
        from tianxia import ollama_client

        inner = ollama_client.OllamaClient.from_config.__func__  # _setup_child 換好的那一層（不連網路）

        def from_config(cls, cfg):
            client = inner(cls, cfg)
            client.__class__ = _sand_client(type(client))
            return client

        ollama_client.OllamaClient.from_config = classmethod(from_config)
        self.keyfile = None
        try:  # 保險：這一軌不打 /api/topup*，金鑰檔照樣指到暫存夾裡不存在的檔（run 收尾放回）
            from tianxia.features.topup import keys as topup_keys
        except ImportError:
            topup_keys = None
        if topup_keys is not None:
            self.keyfile = (topup_keys, topup_keys.KEY_FILE)
            topup_keys.KEY_FILE = Path(str(db) + ".no-payment.json")

    def run(self, *a, **k) -> None:
        try:
            super().run(*a, **k)
        finally:
            if self.keyfile is not None:
                self.keyfile[0].KEY_FILE = self.keyfile[1]

    def quiet(self) -> None:
        """第 303 批落地前後一樣：點將信的天數、地方大事跟著戰線，那一格在才壓（每個行程都經這裡）。"""
        cfg = self.c.config
        if hasattr(cfg, "figure_life") and hasattr(cfg.figure_life, "world_now_call_days"):
            cfg.figure_life.world_now_call_days = 0.0
        if hasattr(cfg, "difang") and hasattr(cfg.difang, "follow_front"):
            cfg.difang.follow_front = False

    def tune(self) -> None:
        cfg = self.c.config
        if hasattr(cfg, "guard"):
            cfg.guard.enabled = False
        if hasattr(cfg, "lunjian"):
            cfg.lunjian.enabled = False

    def switch_on(self) -> None:
        """後半的行程重新擺一次（junyi 本來就照設定開著，這裡不寫 True）。"""
        self.quiet()
        self.tune()

    # ── 抄來的小工具（tick 掛在 DuelScenario、skip／expect／skip_past 掛在 BattleScenario，這一軌繼承不到：照 reckon 的先例各抄那幾行）──

    def tick(self, tag: str) -> None:
        """伺服器排程的一下（server.world_step：那一份沒有玩家的 Game；每一下重建）。"""
        self.begin()
        self.server.WORLD_GAME = None
        msgs = self.server.world_step(time.time)
        self.server.WORLD_GAME = None
        emit(f"排程 {tag}", msgs)

    def skip(self, steps: int) -> None:
        STEP[0] += steps
        emit(f"時鐘推過 {steps} 步", None)

    def expect(self, ok: bool, what: str) -> None:
        """要緊的一步讀回來對（手冊 AW 第 3 條）：不成立就停、不往下比。"""
        if not ok:
            raise RuntimeError(f"sandtable 讀回來不對（第 {STEP[0]} 步）：{what}")

    def skip_past(self, deadline: float) -> None:
        """時鐘推到下一個請求剛過 deadline（begin 的時刻是 CLOCK0 + 步數 × STEP_SECONDS）。"""
        self.skip(max(0, int((deadline - CLOCK0) // STEP_SECONDS) - STEP[0]))

    # ── 讀規則那一側 ──

    def live(self) -> bool:
        """這份內容有沒有軍議：開關開著、兩軍都在劇本裡、三場會的大事在時刻表上、主公在人物表上。"""
        cfg = self.c.config
        if not hasattr(cfg, "junyi") or not cfg.junyi.enabled:
            return False
        from tianxia import timetable
        from tianxia.features.junyi import rules

        facs = {f.id for f in self.c.scenario.factions}
        ms = rules.meetings()
        return bool(ms) and set(rules.SIDES) <= facs and all(
            timetable.find(self.c, m["beat"]) is not None and all(sd["host"] in self.c.figures for sd in m["sides"].values()) for m in ms)

    def none_here(self) -> bool:
        if self.live():
            return False
        emit("這份內容沒有軍議", None)
        return True

    def times(self, m: dict) -> tuple[float, float, float]:
        from tianxia import timetable
        from tianxia.features.junyi import rules

        at = timetable.when_in(self.world.get_season(), self.c, timetable.find(self.c, m["beat"]))
        o, cl = rules.window(self.c.config.junyi, at)
        return o, cl, at

    def schedule(self, tag: str) -> None:
        """時程：三場會的開帳、散會、大事相對開季的世界小時（此刻也寫）。"""
        from tianxia.features.junyi import rules

        emit(f"時程 {tag}", {"此刻": round(self.season_now() / 3600.0, 2),
                             **{m["id"]: [round(x / 3600.0, 2) for x in self.times(m)] for m in rules.meetings()}})

    def meeting(self, role: str) -> dict:
        """照角色認那一場會：first＝兩軍都有、擲骰、大事最早；show＝大事是全服決戰；lone＝只有一軍。"""
        from tianxia import timetable
        from tianxia.features.junyi import rules

        ms = rules.meetings()
        kind = {m["id"]: timetable.find(self.c, m["beat"]).kind for m in ms}
        if role == "first":
            rows = [m for m in ms if len(m["sides"]) == 2 and kind[m["id"]] != "showdown"]
            rows.sort(key=lambda m: self.times(m)[2])
        elif role == "show":
            rows = [m for m in ms if kind[m["id"]] == "showdown" and len(m["sides"]) == 2]
        else:
            rows = [m for m in ms if len(m["sides"]) == 1 and kind[m["id"]] != "showdown"]
        self.expect(bool(rows), f"內容檔湊不出「{role}」那一場會（兩軍擲骰／兩軍決戰／只有一軍）")
        return rows[0]

    def seat_of(self, m: dict, side: str):
        from tianxia.features.junyi import rules

        jw = self.world.get_season().junyi
        return jw.seats.get(rules.seat_key(m["id"], side)) if jw is not None else None

    def seat_dump(self, m: dict, side: str, tag: str):
        seat = self.seat_of(m, side)
        emit(f"{m['id']}|{side} {tag}", seat.model_dump(mode="json") if seat is not None else None)
        return seat

    @staticmethod
    def key(name: str) -> str:
        from tianxia.characters import name_key

        return name_key(name)

    def said(self, m: dict, side: str, who: str):
        seat = self.seat_of(m, side)
        return seat.said.get(self.key(who)) if seat is not None else None

    def roads(self, sd: dict) -> list[str]:
        from tianxia import stance_world

        return [d.id for d in stance_world.defs(self.c, sd["host"])]

    def road_name(self, sd: dict, rid: str) -> str:
        from tianxia import stance_world

        return next((d.name for d in stance_world.defs(self.c, sd["host"]) if d.id == rid), rid)

    def host_move(self, sd: dict, road: str) -> str:
        """主公自己那一路的陣（內容檔 table.forms）是哪一種陣勢。"""
        from tianxia.features.junyi import rules

        table = sd.get("table") or {}
        return rules.form_move(table, dict(table.get("forms", {}).get(road, {})))

    def build(self, sd: dict, move: str, avoid: tuple[str, ...] = ()) -> tuple[str, str]:
        """擺一陣：主力與另一枚最重的兵符落在同一路的兩個位置上、合起來是 move 這一種陣勢（照路序找第一個湊得出的，避開 avoid 那幾路）。回 (路, 「兵符=位置,…」)。"""
        from tianxia.features.junyi import rules

        table = sd.get("table") or {}
        anchor = table.get("anchor", "")
        toks = sorted(table.get("tokens", []), key=lambda t: (t["id"] != anchor, -int(t.get("power", 1))))[:2]
        roads = self.roads(sd)
        for r in roads:
            if r in avoid:
                continue
            spots = [s["id"] for s in table.get("spots", []) if s["road"] == r]
            for a in spots:
                for b in spots:
                    if a == b or len(toks) < 2:
                        continue
                    placed = {toks[0]["id"]: a, toks[1]["id"]: b}
                    if rules.form_road(table, placed, roads) == r and rules.form_move(table, placed) == move:
                        return r, rules.form_text(placed)
        raise RuntimeError(f"sandtable：{sd['host']} 那張桌擺不出「{move}」之勢（避開 {list(avoid)}）")

    @staticmethod
    def beater(move: str) -> str:
        """剋 move 的那一招（models.BEATS：鍵剋值）。"""
        from tianxia.models import BEATS

        return next(k for k, v in BEATS.items() if v == move)

    def card(self, who: str, tag: str):
        """這個人此刻的 main.junyi（沒有是 None）與選單上的 junyi:。"""
        main = self.main(who)
        main = main if isinstance(main, dict) else {}
        card = (main.get("junyi") or {}).get("card")
        opts = sorted(i for i in self.ids(main) if i.startswith("junyi:"))
        emit(f"{who} {tag}：junyi 的鍵、選單上的 junyi:", {"keys": sorted(k for k in main if k.startswith("junyi")), "options": opts})
        return card, opts, main

    def talk(self, who: str, body: dict, tag: str) -> str:
        data = self.do(who, "junyi_speak", body)
        msg = data.get("message", "") if isinstance(data, dict) else ""
        emit(f"{who} 獻策 {tag} 回的", msg)
        return re.sub(r"<[^>]+>", "", msg or "").strip()  # 回話照 server.joined 包成段落；讀回只比字

    @contextlib.contextmanager
    def answering(self, answer: dict):
        """替身模型這幾下答 answer；出來設回不答。"""
        _ANSWER[0] = dict(answer)
        try:
            yield
        finally:
            _ANSWER[0] = None

    @contextlib.contextmanager
    def junyi_off(self):
        """記憶體裡關掉 junyi.enabled（段尾放回原值）。"""
        cfg = self.c.config.junyi if hasattr(self.c.config, "junyi") else None
        saved = cfg.enabled if cfg is not None else None
        if cfg is not None:
            cfg.enabled = False
        try:
            yield
        finally:
            if cfg is not None:
                cfg.enabled = saved

    def role_of(self, who: str, tag: str) -> str:
        """這個人此刻進決戰的職位（core.combat.battle_role；唯讀、不存）。"""
        from tianxia.core.combat import battle_role

        self.begin()
        role = battle_role(self.server.game_for(who))
        emit(f"{who} {tag}：battle_role", role)
        return role

    def chron(self) -> list[str]:
        return [r.text for r in self.world.get_season().chronicle]

    def records(self, who: str, m: dict) -> int:
        from tianxia.features.junyi import actions

        title = actions.RECORD_TITLE.format(title=m["title"])
        rows = [e for e in self.chars.load(who).journal if e.title == title]
        emit(f"{who} 收到的 {title}", [e.lines for e in rows])
        return len(rows)

    def ff(self, hours: int, tag: str) -> None:
        """管理者一次快轉（直接打 /api/do/fast_forward，不用 to_time：to_time 的 poke 讀 /api/main 就是一次同步）。"""
        self.do(ADMIN, "fast_forward", {"hours": hours})
        emit(f"快轉 {tag}", {"小時": hours})

    def to_monday(self, tag: str, exact: bool) -> None:
        """時鐘推到下一個台灣週一 00:00（不打 API；照 calendar 的週幾算法：當地秒 ÷ 86400 是第幾天、(天數 + 3) % 7 是週幾、0＝週一）。"""
        local = CLOCK0 + STEP[0] * STEP_SECONDS + float(self.c.config.pill_day_utc_offset_hours) * 3600.0
        days = int(local // 86400)
        nxt = (days + 7 - (days + 3) % 7) * 86400.0
        n = int(math.ceil((nxt - local) / STEP_SECONDS))
        if exact and n != 720:
            raise RuntimeError(f"sandtable：從開場到下一個週一 00:00 是 {n} 步、不是 720（CLOCK0 被改過？整軌的時程要重估）")
        STEP[0] += n
        emit(f"推到週一 00:00 {tag}", {"步": n})

    def phase_end(self, name: str) -> None:
        super().phase_end(name)
        s = self.world.get_season()
        emit(f"段落 {name} WorldState.junyi", s.junyi.model_dump(mode="json") if s.junyi is not None else None)
        emit(f"段落 {name} council", {k: {side: p.model_dump(mode="json") for side, p in v.items()} for k, v in sorted(s.council.items())})
        try:
            from tianxia.features.junyi import rules

            ms = rules.meetings()
        except ImportError:
            ms = []
        beats = [m["beat"] for m in ms]
        hosts = sorted({sd["host"] for m in ms for sd in m["sides"].values()})
        emit(f"段落 {name} 章回帳", {b: [s.chapter_weights.get(b), s.beat_credit.get(b)] for b in beats})
        emit(f"段落 {name} 主公的心意", {"week": s.stance_week, **{h: [s.stance_counts.get(h), (s.stance_active[h].model_dump(mode="json")
                                                                                         if h in s.stance_active else None)] for h in hosts}})
        emit(f"段落 {name} 江湖史最後幾則", [r.text for r in s.chronicle[-4:]])

    # ── 段落 ──

    def setup(self) -> None:
        """先把步數推到下一個台灣週一 00:00（720 步），再照 Scenario.setup 管理者登入、開季、建角色。"""
        self.tune()
        self.to_monday("開季之前", exact=True)
        super().setup()

    def seat(self) -> None:
        self.join()
        for who in self.PLAYERS:
            p = self.chars.load(who).player
            emit(f"{who} 投靠之後", {"faction": p.faction, "ally": p.ally})
        if self.live():
            self.schedule("開季之後")
            for who, side in self.PLAYERS.items():
                self.expect(self.chars.load(who).player.faction == side, f"{who} 沒有投靠到 {side}")

    def early(self) -> None:
        """開關開著、潁川開帳之前：官甲、黃甲、散人都沒有選項與卡。"""
        if self.none_here():
            return
        m = self.meeting("first")
        self.expect(self.season_now() < self.times(m)[0], "early 要在潁川開帳之前")
        for who in (self.GA, self.HA, self.LOOSE):
            card, opts, _ = self.card(who, "開帳之前")
            self.expect(card is None and not opts, f"{who} 開帳之前就有議帖")

    def shut(self) -> None:
        """進了潁川的窗口，在記憶體把開關關掉：三位讀 main、硬按 junyi:go、junyi_speak 帶 text 與只帶 form 各一次（照程式回 200、message 空）。"""
        live = self.live()
        if live:
            m = self.meeting("first")
            self.to_time(self.times(m)[0], "潁川開帳", self.LOOSE, exact=True)
            self.schedule("潁川開帳")
        with self.junyi_off():
            for who in (self.GA, self.HA, self.LOOSE):
                card, opts, main = self.card(who, "關著")
                self.expect("junyi" not in main and not opts, f"{who} 開關關著還有軍議")
                self.press(who, "junyi:go")
                self.expect(self.talk(who, {"text": "末將以為當穩守"}, "關著帶 text") == "", "關著的 junyi_speak 回了話")
                self.expect(self.talk(who, {"form": "zhong=gate"}, "關著只帶 form") == "", "關著的 junyi_speak 回了話")
            jw = self.world.get_season().junyi
            emit("關著 WorldState.junyi", jw.model_dump(mode="json") if jw is not None else None)
            self.expect(jw is None, "開關關著 WorldState.junyi 卻有東西")
        if not live:
            emit("這份內容沒有軍議", None)

    def invite(self) -> None:
        """窗口裡、開著：官甲、黃甲各有議帖（junyi:go、junyi:skip）與卡（phase open、inside 假、沒有 colleagues，各看自己那一邊的主公），散人什麼都沒有。"""
        if self.none_here():
            return
        m = self.meeting("first")
        o, cl, _ = self.times(m)
        self.expect(o <= self.season_now() < cl, "invite 要在潁川的窗口裡")
        for who, side in ((self.GA, "guan"), (self.HA, "huang")):
            card, opts, _ = self.card(who, "議帖")
            emit(f"{who} 議帖的卡", card)
            self.expect(card is not None and card["id"] == m["id"] and card["phase"] == "open" and not card["inside"]
                        and "colleagues" not in card and card["host_id"] == m["sides"][side]["host"],
                        f"{who} 的議帖卡不對")
            self.expect(set(opts) == {"junyi:go", "junyi:skip"}, f"{who} 的議帖選項不對：{opts}")
        card, opts, _ = self.card(self.LOOSE, "散人")
        self.expect(card is None and not opts, "散人收到議帖")

    def tent(self) -> None:
        """赴會、告假、附議、無異議；開過口的人選單上沒有 junyi:；還沒進帳的人打 junyi_speak；黃巾兩位進帳先不開口。"""
        if self.none_here():
            return
        from tianxia.features.junyi import rules

        m = self.meeting("first")
        sd = m["sides"]["guan"]
        hist, roads = sd.get("history", ""), self.roads(sd)
        backed = {c.get("stance") for c in sd["colleagues"] if c.get("stance")}
        self.expect(hist in roads, f"潁川官軍的 history {hist} 不在路序裡")
        before = roads[:roads.index(hist)]
        pick = next((r for r in before if r in backed), None)
        self.expect(pick is not None, f"潁川官軍的路序 {roads} 裡 history {hist} 前面沒有可附議的路（平手照史書看不出來）")
        t = self.c.config.junyi
        self.press(self.GA, "junyi:go")
        card, opts, _ = self.card(self.GA, "進帳之後")
        emit(f"{self.GA} 帳內的卡", card)
        want = {f"junyi:back:{r}" for r in roads if r in backed} | {"junyi:none"}
        self.expect(card is not None and card["inside"] and "colleagues" in card and "ask" in card and "table" in card, "進帳之後卡上沒有同僚、問話、桌")
        self.expect(set(opts) == want, f"進帳之後的選單 {opts} 不是 {sorted(want)}")
        self.press(self.GA, f"junyi:back:{pick}")
        self.press(self.GC, "junyi:go")
        self.press(self.GC, "junyi:none")
        self.press(self.GD, "junyi:skip")
        self.press(self.GD, "junyi:go")
        _, opts, _ = self.card(self.GA, "附議之後")
        self.expect(not opts, "開過口的人選單上還有 junyi:")
        self.press(self.GA, f"junyi:back:{roads[-1]}")
        self.press(self.GA, "junyi:none")
        self.talk(self.GB, {"text": "末將以為當穩守"}, "還沒進帳")
        self.press(self.HA, "junyi:go")
        self.press(self.HB, "junyi:go")
        guan = self.seat_dump(m, "guan", "帳內")
        huang = self.seat_dump(m, "huang", "帳內")
        k = self.key
        self.expect(guan is not None and guan.inside == [k(self.GA), k(self.GC)] and guan.away == [k(self.GD)], "官軍的 inside／away 不對")
        self.expect(guan.said.get(k(self.GA)) == [pick, float(t.weight_back), rules.BACK], f"官甲附議沒記成 [{pick}, weight_back, 附]")
        self.expect(guan.said.get(k(self.GC)) == ["", 0.0, rules.NONE], "官丙無異議沒記成 ['', 0, 無]")
        self.expect(k(self.GB) not in guan.said and k(self.GD) not in guan.said, "沒進帳、告假的人被記了帳")
        self.expect(guan.tally == {pick: float(t.weight_back)}, f"官軍的 tally {guan.tally}")
        self.expect(huang is not None and huang.inside == [k(self.HA), k(self.HB)] and not huang.said, "黃巾兩位沒進帳或已經記了帳")

    def speak_phase_lines(self, sd: dict) -> list[tuple[str, dict]]:
        """官乙四格不記帳的（空字、帶英文、超過 speak_max、一個關鍵字都不中），最後一句只中 history 那一路的關鍵字。"""
        keys = sd.get("keys", {})
        allk = [w for ws in keys.values() for w in ws if w]
        n = int(self.c.config.junyi.speak_max)
        plain = "末將以為此事還須從長計議"
        self.expect(not any(w in plain for w in allk), f"「{plain}」中了關鍵字")
        filler = "嗯"
        self.expect(not any(w in filler for w in allk), "填字中了關鍵字")
        hist = sd.get("history", "")
        own = None
        for w in keys.get(hist, []):
            cand = f"末將以為宜{w}"
            if all(x not in cand for r, ws in keys.items() if r != hist for x in ws if x):
                own = cand
                break
        self.expect(own is not None, f"湊不出只中 {hist} 那一路關鍵字的一句")
        return [("空字", {"text": ""}), ("帶英文", {"text": "依我看 road 填這一路"}), ("太長", {"text": filler * (n + 1)}),
                ("不中關鍵字", {"text": plain}), ("history 的關鍵字", {"text": own})]

    def speak(self) -> None:
        """官乙進帳，死的模型依序打五句：四格不記帳，最後一句歸 history 那一路（份量 weight_back、第三格「策」）。前半停在這裡。"""
        if self.none_here():
            return
        from tianxia.features.junyi import rules

        m = self.meeting("first")
        sd = m["sides"]["guan"]
        self.press(self.GB, "junyi:go")
        lines = self.speak_phase_lines(sd)
        for tag, body in lines[:-1]:
            self.talk(self.GB, body, tag)
            self.expect(self.said(m, "guan", self.GB) is None, f"「{tag}」那一格記了帳")
        self.talk(self.GB, lines[-1][1], lines[-1][0])
        hist = sd.get("history", "")
        self.expect(self.said(m, "guan", self.GB) == [hist, float(self.c.config.junyi.weight_back), rules.SPEAK],
                    f"官乙的關鍵字那一句沒歸到 {hist}：{self.said(m, 'guan', self.GB)}")
        self.seat_dump(m, "guan", "前半停在這裡")

    def resume(self) -> None:
        self.switch_on()
        self.login_all()

    def table(self) -> None:
        """黃甲只擺陣（替身模型開著答也不問）；黃乙三格不記帳的，再說一句又擺陣。"""
        if self.none_here():
            return
        from tianxia.features.junyi import actions, rules

        m = self.meeting("first")
        t = self.c.config.junyi
        gsd, hsd = m["sides"]["guan"], m["sides"]["huang"]
        foe = self.host_move(gsd, gsd.get("history", ""))
        want = self.beater(foe)
        road, form = self.build(hsd, want, avoid=(hsd.get("history", ""),))
        emit("黃巾擺的陣", {"官軍 history 主公的陣": foe, "要擺": want, "路": road, "陣": form})
        asked = _ASKED[0]
        with self.answering({"road": road, "score": 3, "reply": "好，這一陣有意思。"}):
            self.talk(self.HA, {"form": form}, "只擺陣")
        self.expect(_ASKED[0] == asked, "只擺陣不說話卻問了模型")
        self.expect(self.said(m, "huang", self.HA) == [road, float(t.weight_form), rules.FORM, "", form],
                    f"黃甲只擺陣沒記成 [{road}, weight_form, 陣, '', {form}]：{self.said(m, 'huang', self.HA)}")
        table = hsd["table"]
        spots = [s["id"] for s in table["spots"]]
        toks = [x["id"] for x in table["tokens"]]
        nowhere = "nowhere"
        self.expect(nowhere not in spots, "桌上剛好有 nowhere 這個位置")
        bad = [("位置不在桌上", {"form": f"{toks[0]}={nowhere}"}, actions.FORM_BAD),
               ("同一個位置兩枚", {"form": f"{toks[0]}={spots[0]},{toks[1]}={spots[0]}"}, actions.FORM_BAD),
               ("form 與 text 都空", {"form": "", "text": ""}, actions.EMPTY)]
        for tag, body, want_msg in bad:
            msg = self.talk(self.HB, body, tag)
            self.expect(msg == want_msg and self.said(m, "huang", self.HB) is None, f"黃乙「{tag}」回了「{msg}」或記了帳")
        self.talk(self.HB, {"text": "林子裡伏一支兵，等他們過了再動手", "form": form}, "說一句又擺陣")
        self.expect(self.said(m, "huang", self.HB) == [road, float(t.weight_form), rules.FORM, "", form],
                    f"黃乙說一句又擺陣沒記成 [{road}, weight_form, 陣, '', {form}]：{self.said(m, 'huang', self.HB)}")
        seat = self.seat_dump(m, "huang", "擺陣之後")
        self.expect(seat.tally == {road: 2 * float(t.weight_form)}, f"黃巾的 tally {seat.tally}")
        self.huang_road = road

    def adjourn(self) -> None:
        """一次快轉跨過散會、不跨大事：沒人同步不定策；排程一下也不定；散人同步才定。江湖史、點名、議事錄、相剋。"""
        if self.none_here():
            return
        from tianxia import chapters, timetable
        from tianxia.features.junyi import rules

        m = self.meeting("first")
        o, cl, at = self.times(m)
        t = self.c.config.junyi
        gsd, hsd = m["sides"]["guan"], m["sides"]["huang"]
        ghist = gsd.get("history", "")
        hroad = next(v[0] for v in self.seat_of(m, "huang").said.values())
        w0 = dict(self.world.get_season().chapter_weights.get(m["beat"], {}))
        now = self.season_now()
        hours = int((cl - now) // 3600) + 1
        self.expect(now + hours * 3600 < at, f"快轉 {hours} 小時會跨過潁川的大事")
        self.ff(hours, "跨過潁川散會")
        now = self.season_now()
        self.expect(cl <= now < at, "快轉之後不在散會與大事之間")
        for side in ("guan", "huang"):
            self.expect(self.seat_dump(m, side, "快轉之後").decided == "", "沒人同步卻定了策")
        self.tick("散會之後")
        for side in ("guan", "huang"):
            self.expect(self.seat_dump(m, side, "排程之後").decided == "", "排程那一下定了策")
        before = self.chron()
        self.main(self.LOOSE)
        new = self.chron()[len(before):]
        emit("散人同步之後江湖史多的", new)
        g, h = self.seat_dump(m, "guan", "定策之後"), self.seat_dump(m, "huang", "定策之後")
        self.expect(g.decided == ghist and len(set(g.tally.values())) == 1 and len(g.tally) == 2,
                    f"官軍沒有平手照史書：{g.decided} {g.tally}")
        self.expect(h.decided == hroad, f"黃巾沒定擺陣那一路：{h.decided}")
        k = self.key
        self.expect(g.adopted == [k(self.GB)], f"官軍點名 {g.adopted}")
        self.expect(sorted(h.adopted) == sorted([k(self.HA), k(self.HB)]), f"黃巾點名 {h.adopted}")
        mine = {}
        for side, sd, seat in (("guan", gsd, g), ("huang", hsd, h)):
            rows = [x for x in new if sd["venue"] in x and f"「{self.road_name(sd, seat.decided)}」" in x]
            names = [seat.names.get(a, a) for a in seat.adopted]
            emit(f"{side} 那一則", {"text": rows, "點到": {n: any(n in x for x in rows) for n in names}})
            self.expect(len(rows) == 1 and all(n in rows[0] for n in names), f"{side} 江湖史軍議那一則不是剛好一則、或沒點到 {names}")
            mine[side] = rows[0]
        for who in (self.GA, self.GD):
            self.latest(who, self.main(who), "散會之後第一次同步")
            self.main(who)
            self.expect(self.records(who, m) == 1, f"{who} 的議事錄不是剛好一則（{self.records(who, m)}）")
        g = self.seat_dump(m, "guan", "議事錄之後")
        self.expect(k(self.GA) in g.told and k(self.GD) in g.told, f"told {g.told}")
        self.expect(sum(1 for x in self.chron() if x in mine.values()) == 2, "之後同步又多了軍議那一則")
        s = self.world.get_season()
        w1 = s.chapter_weights.get(m["beat"], {})
        emit("潁川章回帳", {"之前": w0, "之後": w1, "beat_credit": s.beat_credit.get(m["beat"]),
                         "roll_mod": chapters.roll_mod(s, self.c, timetable.find(self.c, m["beat"]))})
        self.expect(w1.get("huang", 0.0) - w0.get("huang", 0.0) == float(t.form_beat_weight) and w1.get("guan", 0.0) == w0.get("guan", 0.0),
                    "陣勢相剋的份量沒加在黃巾、或加錯量")
        plans = s.council.get(m["beat"], {})
        self.expect(set(plans) == {"guan", "huang"} and all(p.roles == {} for p in plans.values()), "擲骰的大事 council 不對（該有兩邊、roles 空）")
        self.expect(plans["huang"].move == self.beater(plans["guan"].move), "council 兩邊的陣勢不是黃巾剋官軍")
        _ = rules

    def beat(self) -> None:
        """一步一步走過潁川的大事：結果、公告、兩邊的卡（week7 換成長社那一場，season21 沒有）。"""
        if self.none_here():
            return
        m = self.meeting("first")
        _, _, at = self.times(m)
        self.to_time(at, "潁川大事", self.LOOSE, exact=True)
        self.latest(self.LOOSE, self.main(self.LOOSE), "大事之後")
        s = self.world.get_season()
        self.expect(m["beat"] in s.timeline, "走過大事卻沒結算")
        emit("潁川大事的結果", s.timeline[m["beat"]].model_dump(mode="json"))
        emit("傳聞最後幾則", [r.text for r in s.rumors[-3:]])
        for who in (self.GA, self.HA):
            card, _, _ = self.card(who, "大事之後")
            emit(f"{who} 大事之後的卡", None if card is None else {"id": card["id"], "phase": card["phase"]})
            self.expect(card is None or card["id"] != m["id"], f"{who} 大事之後還是潁川的卡")

    def showdown(self) -> None:
        """長社：赴會、說一句又擺陣（替身答 9 分、回話帶數字）、只擺陣、說一句被判 none；擺局面；有人同步定策。"""
        if self.none_here():
            return
        from tianxia import stance_world
        from tianxia.features.junyi import actions, rules
        from tianxia.state import StanceOn

        m = self.meeting("show")
        o, cl, at = self.times(m)
        t = self.c.config.junyi
        if self.season_now() < o:
            self.to_time(o, "長社開帳", self.LOOSE, exact=True)
        self.schedule("長社")
        need = 80  # 這一段到散會之前的請求數（估：讀職位 3、赴會與獻策十來下、讀卡；to_time 的快轉不算）
        now = self.season_now()
        emit("長社散會之前的步數預算", {"估": need, "剩": int((cl - now) // STEP_SECONDS)})
        self.expect(o <= now < cl and (cl - now) / STEP_SECONDS >= need, "長社：此刻不在開帳與散會之間、或剩的步數不夠這一段")
        start = STEP[0]
        self.natural = {who: self.role_of(who, "赴會之前") for who in (self.GA, self.GB, self.GD)}
        gsd, hsd = m["sides"]["guan"], m["sides"]["huang"]
        hhist = hsd.get("history", "")
        foe = self.host_move(hsd, hhist)
        want = self.beater(foe)
        self.expect(want != "強攻", f"長社剋黃巾主公的陣（{foe}）的是強攻：點到的職位跟新角色天生的分不出來")
        road, form = self.build(gsd, want)
        emit("官軍擺的陣", {"黃巾 history 主公的陣": foe, "要擺": want, "路": road, "陣": form})
        self.show_plan = (want, road, form)
        self.press(self.GA, "junyi:go")
        asked = _ASKED[0]
        with self.answering({"road": road, "score": 9, "reply": "此計可行，有3成把握。"}):
            msg = self.talk(self.GA, {"text": "末將願擺此陣，請將軍定奪", "form": form}, "說一句又擺陣")
        self.expect(_ASKED[0] == asked + 1, "說一句又擺陣沒問到模型")
        self.expect(self.said(m, "guan", self.GA) == [road, float(t.weight_form) + float(t.speak_bonus_max), rules.FORM, "", form],
                    f"官甲沒記成 [路, weight_form＋speak_bonus_max, 陣, '', 陣]：{self.said(m, 'guan', self.GA)}")
        self.expect(gsd["replies"][road] in msg, "回話帶數字沒被洗掉、沒改用內容檔那一句")
        self.press(self.GB, "junyi:go")
        self.talk(self.GB, {"form": form}, "只擺陣")
        self.expect(self.said(m, "guan", self.GB) == [road, float(t.weight_form), rules.FORM, "", form], "官乙只擺陣沒記對")
        self.press(self.GC, "junyi:go")
        with self.answering({"road": "none", "score": 2, "reply": "容我再想想。"}):
            self.talk(self.GC, {"text": "末將以為此事還須從長計議"}, "被判都不是")
        said = self.said(m, "guan", self.GC)
        self.expect(said is not None and said[0] == "" and said[2] == rules.NONE, f"官丙被判都不是沒記成無異議：{said}")
        backed = [r for r in self.roads(gsd) if any(c.get("stance") == r for c in gsd["colleagues"])]
        self.press(self.GC, f"junyi:back:{backed[0]}")
        self.expect(self.talk(self.GC, {"text": "末將以為此事還須從長計議"}, "開過口再打") == actions.GONE, "開過口再打沒回「會已經散了。」")
        # 擺局面：黃巾主公這一週的心意被勸到不是 history 的那一路（玩家勸出來的，這一軌直接寫進 WorldState）
        fid = hsd["host"]
        alt = next(r for r in self.roads(hsd) if r != hhist)
        d = stance_world.find(self.c, fid, alt)

        def fn(s) -> None:
            week = stance_world.week_of(self.c, s)
            if s.stance_week != week:
                s.stance_counts, s.stance_active, s.stance_week = {}, {}, week
            s.stance_counts.setdefault(fid, {})[alt] = stance_world.threshold(self.c, d)
            s.stance_active[fid] = StanceOn(stance=alt, at=s.time, week=week)

        self.world.mutate_season(fn)
        s = self.world.get_season()
        emit("擺局面：黃巾主公的心意", {"stance_counts": s.stance_counts.get(fid), "stance_active": s.stance_active[fid].model_dump(mode="json")})
        self.to_time(cl, "長社散會", self.LOOSE, exact=True)
        emit("長社散會之前用的步數", STEP[0] - start)
        g, h = self.seat_dump(m, "guan", "定策之後"), self.seat_dump(m, "huang", "定策之後")
        s = self.world.get_season()
        k = self.key
        self.expect(h.decided == hhist, f"黃巾沒人赴會沒照史書：{h.decided}")
        if stance_world.on(self.c, s):
            book = s.stance_counts.get(fid, {})
            self.expect(book.get(hhist, 0) > max(n for r, n in book.items() if r != hhist) and s.stance_active[fid].stance == hhist,
                        f"散會沒把黃巾主公的心意抬回史書那一路：{book} {s.stance_active.get(fid)}")
        else:
            emit("人物心意的世界那一半關著", None)
        self.expect(bool(g.form) and g.decided == road and g.adopted == [k(self.GA), k(self.GB)], f"官軍 form／decided／adopted 不對：{g.form} {g.decided} {g.adopted}")
        plans = s.council.get(m["beat"], {})
        gp, hp = plans.get("guan"), plans.get("huang")
        self.expect(gp is not None and gp.move == want and gp.road == self.road_name(gsd, road)
                    and gp.roles == {k(self.GA): "wis", k(self.GB): rules.MOVE_ROLE[want]}, f"官軍的 council {gp}")
        self.expect(hp is not None and hp.move == foe and hp.roles == {}, f"黃巾的 council {hp}")
        emit("點到的職位跟天生的", {"官乙點到": rules.MOVE_ROLE[want], "官乙天生": self.natural[self.GB], "一樣": rules.MOVE_ROLE[want] == self.natural[self.GB]})
        w = s.chapter_weights.get(m["beat"], {})
        emit("長社章回帳", {"weights": w, "beat_credit": s.beat_credit.get(m["beat"])})
        self.expect(w.get("guan", 0.0) == float(t.form_beat_weight) and "huang" not in w, f"官軍剋黃巾的份量不對：{w}")
        self.main(self.GD)
        self.expect(self.records(self.GD, m) == 0, "沒赴會沒告假的人收到議事錄")
        self.latest(self.GA, self.main(self.GA), "長社定策之後")
        self.expect(self.records(self.GA, m) == 1, "官甲沒收到長社的議事錄")
        self.expect(self.role_of(self.GA, "定策之後、開集結之前") == self.natural[self.GA], "還沒開集結職位就變了")

    def posts(self) -> None:
        """一步一步走過決戰時刻開集結：plans、commanders、起點；點將的職位；加入；推過集結截止讀 orders（不打完）。"""
        if self.none_here():
            return
        from tianxia import atlas, chapters
        from tianxia.features.battle import instance as battle_instance
        from tianxia.features.junyi import rules

        m = self.meeting("show")
        _, _, at = self.times(m)
        want, road, _ = self.show_plan
        self.to_time(at, "長社決戰", self.LOOSE, exact=True)
        s = self.world.get_season()
        b = self.world.get_battle()
        self.expect(b is not None and b.phase == "muster", "走過決戰時刻沒開集結")
        plans = {side: [p.move, p.road] for side, p in s.council.get(m["beat"], {}).items() if p.move}
        emit("開集結", {"battle": b.battle_id, "plans": b.plans, "commanders": [[c.name, c.faction, c.rank] for c in b.commanders],
                       "trend": b.trend, "showdown_edge": chapters.showdown_edge(s, self.c, m["beat"])})
        self.expect(bool(b.commanders), "這一場沒有人物上陣：generals.on_muster 不快照戰策，這一格守不到")
        self.expect(b.plans == plans, f"開集結快照的 plans {b.plans} 對不上 council {plans}")
        self.expect(self.role_of(self.GA, "開集結之後") == "wis", "官甲沒照點將當軍師")
        self.expect(self.role_of(self.GB, "開集結之後") == rules.MOVE_ROLE[want], "官乙沒照點將")
        self.expect(self.role_of(self.GD, "開集結之後") == self.natural[self.GD], "官丁的職位變了")
        region = self.c.battles[b.battle_id].region
        spots = sorted(i for i in self.c.locations if (r := atlas.region_of(self.c, i)) is not None and r.id == region)
        self.expect(bool(spots), "決戰的大區沒有地點")
        for who, side in ((self.GA, "guan"), (self.GB, "guan"), (self.GD, "guan"), (self.HA, "huang")):
            self.place(who, spots[0])
            ids = self.ids(self.main(who))
            pick = f"battle:join:{side}"
            self.expect(pick in ids and ids[pick].get("enabled"), f"{who} 集結時沒有 {pick}")
            self.choose(who, pick)
            if "battle:escort:none" in self.ids(self.main(who)):
                self.choose(who, "battle:escort:none")
        b = self.world.get_battle()
        roles = {n: [q.faction, q.role] for n, q in sorted(b.participants.items())}
        emit("加入之後的職位", roles)
        self.expect(roles.get(self.GA) == ["guan", "wis"] and roles.get(self.GB) == ["guan", rules.MOVE_ROLE[want]],
                    f"加入之後官甲、官乙的職位不對：{roles}")
        card, _, _ = self.card(self.GA, "集結中")
        rec = (card or {}).get("record") or {}
        emit(f"{self.GA} 卡上的決議", {"role": rec.get("role"), "clash": rec.get("clash"), "lines": rec.get("lines")})
        self.expect(rec.get("role") == self.c.config.battle.roles.get("wis"), "卡上的 record.role 不是軍師")
        self.skip_past(b.muster_deadline_real)
        for _ in range(4):
            self.main(self.GA)
            b = self.world.get_battle()
            if b.orders:
                break
        emit("開打的將令", {"phase": b.phase, "round": b.round_number, "orders": b.orders,
                            "guan": battle_instance.order_text(b, "guan", self.c.config.battle),
                            "huang": battle_instance.order_text(b, "huang", self.c.config.battle)})
        self.expect(all(b.orders.get(side) == p[0] for side, p in b.plans.items()), f"將令 {b.orders} 不是 plans 那一招")
        self.expect(battle_instance.order_text(b, "guan", self.c.config.battle).endswith(
            battle_instance.PLAN_NOTE.format(road=self.road_name(m["sides"]["guan"], road))), "官軍的將令沒寫「這是軍議定的…」")

    def cancel(self) -> None:
        """管理者取消決戰：職位還留著（同審查）、卡停在「決議」；定結果之後進 timeline 才回來。"""
        if self.none_here():
            return
        m = self.meeting("show")
        self.do(ADMIN, "cancel_battle")
        s = self.world.get_season()
        emit("取消之後", {"showdowns_cancelled": s.showdowns_cancelled, "in_timeline": m["beat"] in s.timeline,
                          "council": sorted(s.council.get(m["beat"], {}))})
        self.expect(m["beat"] in s.showdowns_cancelled and m["beat"] not in s.timeline, "取消決戰沒記進 showdowns_cancelled、或進了 timeline")
        self.role_of(self.GA, "取消之後")
        card, _, _ = self.card(self.GA, "取消之後")
        emit(f"{self.GA} 取消之後的卡", None if card is None else {"id": card["id"], "phase": card["phase"]})
        _, data = self.call(ADMIN, "GET", "/api/admin")
        value = next((r["value"] for r in (data.get("results", []) if isinstance(data, dict) else [])
                      if str(r.get("value", "")).startswith(f"{m['beat']}|")), None)
        self.expect(value is not None, f"GET /api/admin 的 results 沒有 {m['beat']} 的鍵")
        eid, key = value.split("|", 1)
        self.do(ADMIN, "resolve_event", {"id": eid, "key": key})
        self.expect(m["beat"] in self.world.get_season().timeline, "定結果之後長社沒進 timeline")
        self.role_of(self.GA, "定結果之後")
        card, _, _ = self.card(self.GA, "定結果之後")
        emit(f"{self.GA} 定結果之後的卡", None if card is None else {"id": card["id"], "phase": card["phase"]})

    def lone(self) -> None:
        """廣宗（只有官軍）：長社進了 timeline 才露面；探馬；擺被剋住的陣、說一句被評 2 分、說一句被判不在清單上。"""
        if self.none_here():
            return
        from tianxia.features.junyi import rules

        m = self.meeting("lone")
        side = next(iter(m["sides"]))
        sd = m["sides"][side]
        t = self.c.config.junyi
        self.expect(self.meeting("show")["beat"] in self.world.get_season().timeline, "長社還沒進 timeline")
        o, cl, _ = self.times(m)
        self.to_time(o, "廣宗開帳", self.LOOSE, exact=True)
        self.schedule("廣宗")
        other = self.HA if side == "guan" else self.GA
        card, opts, _ = self.card(other, "廣宗（沒有會的那一邊）")
        self.expect(card is None and not opts, "沒有會的那一邊收到議帖")
        card, _, _ = self.card(self.GA, "廣宗議帖")
        self.expect(card is not None and card["id"] == m["id"], "官甲沒收到廣宗的議帖")
        self.press(self.GA, "junyi:go")
        card, _, _ = self.card(self.GA, "廣宗進帳")
        emit("探馬", {"scout": card.get("scout"), "showdown": card.get("showdown")})
        self.expect(bool(card.get("scout")) and card.get("showdown") is False, "廣宗進帳沒有探馬那一句、或寫成決戰")
        x = rules.foe_move(sd["table"], f"{m['id']}|{side}|{self.world.get_season().tianji}")
        from tianxia.models import BEATS

        y = BEATS[x]  # 被探馬那一招剋住的那一招
        road, form = self.build(sd, y)
        emit("官甲擺被剋住的陣", {"探馬那一招": x, "擺": y, "路": road, "陣": form})
        self.lone_plan = (x, y, road)
        self.talk(self.GA, {"form": form}, "只擺陣")
        self.expect(self.said(m, side, self.GA) == [road, float(t.weight_form), rules.FORM, "", form], "官甲只擺陣沒記對")
        self.press(self.GB, "junyi:go")
        asked = _ASKED[0]
        with self.answering({"road": road, "score": 2, "reply": "嗯，說下去。"}):
            self.talk(self.GB, {"text": "末將以為當擺此陣"}, "說一句（評 2）")
        said = self.said(m, side, self.GB)
        bonus = max(0.0, min(float(t.speak_bonus_max), float(t.speak_bonus_max) * 2 / 3))
        self.expect(_ASKED[0] == asked + 1 and said is not None and said[:3] == [road, float(t.weight_speak) + bonus, rules.SPEAK],
                    f"官乙說一句沒記成 [路, weight_speak＋加成, 策]：{said}")
        roads = self.roads(sd)
        stray = "elsewhere"
        self.expect(stray not in roads, "elsewhere 剛好是一條路")
        self.press(self.GC, "junyi:go")
        with self.answering({"road": stray, "score": 2, "reply": "這話我記下了。"}):
            self.talk(self.GC, {"text": "末將以為此事還須從長計議"}, "被判到清單外")
        said = self.said(m, side, self.GC)
        self.expect(said is not None and said[0] == "" and said[2] == rules.NONE, f"官丙被判到清單外沒記成無異議：{said}")

    def bot_menu(self, name: str) -> list[str]:
        """這個人此刻選單上的 junyi:（照 bot_turn 建一份不存的 Game）。"""
        import random

        from tianxia.engine import Game

        from sb.harness import CLOCK

        self.begin()
        g = Game(self.c, self.chars.load(name), random.Random(0), self.world)
        g.client = None
        g.sync(CLOCK[0])
        ids = [o.id for o in g.options(odds=False) if o.id.startswith("junyi:")]
        emit(f"{name} 選單上的 junyi:", ids)
        return ids

    def seats(self) -> None:
        """補位的人：赴會、附議（weight_bot）、開過口之後選單沒有 junyi:；廣宗散會：相剋輸了份量加在沒有會的那一邊。"""
        if self.none_here():
            return
        from tianxia.features.junyi import rules

        m = self.meeting("lone")
        side = next(iter(m["sides"]))
        t = self.c.config.junyi
        x, y, road = self.lone_plan
        loc = self.chars.load(self.GA).player.location

        def setup(p) -> None:
            p.faction = side
            p.bot.faction = side
            p.location, p.journey = loc, None
            p.visited.add(loc)

        self.make_bot(self.FILLER, 304, setup)
        for _ in range(4):
            self.bot_turn(self.FILLER, "junyi:")
            if self.said(m, side, self.FILLER) is not None:
                break
        said = self.said(m, side, self.FILLER)
        self.expect(said is not None and said[1:] == [float(t.weight_bot), rules.BACK], f"補位的人沒附議：{said}")
        self.bot_turn(self.FILLER, "junyi:")
        self.expect(not self.bot_menu(self.FILLER), "補位的人開過口之後選單上還有 junyi:")
        o, cl, at = self.times(m)
        self.to_time(cl, "廣宗散會", self.LOOSE, exact=True)
        s = self.world.get_season()
        seat = self.seat_dump(m, side, "定策之後")
        self.expect(seat.decided == road, f"廣宗沒定官甲那一路：{seat.decided}")
        plan = s.council.get(m["beat"], {}).get(side)
        self.expect(plan is not None and plan.roles == {} and plan.move == y, f"廣宗的 council {plan}")
        other = "huang" if side == "guan" else "guan"
        w = s.chapter_weights.get(m["beat"], {})
        emit("廣宗章回帳", {"weights": w, "beats": rules.beats(y, x)})
        winner = side if rules.beats(y, x) > 0 else other
        self.expect(rules.beats(y, x) != 0 and w.get(winner, 0.0) == float(t.form_beat_weight), f"廣宗相剋的份量 {w}")
        self.latest(self.GA, self.main(self.GA), "廣宗定策之後")
        self.expect(self.records(self.GA, m) == 1, "官甲沒收到廣宗的議事錄")

    def season(self) -> None:
        """收季、開下一季（開之前步數推到下一個週一 00:00）：軍議的帳清空；投靠沒了的重新投靠。"""
        if self.none_here():
            return
        self.do(ADMIN, "end_season")
        self.to_monday("開下一季之前", exact=False)
        self.do(ADMIN, "next_season")
        s = self.world.get_season()
        emit("開下一季之後", {"junyi": s.junyi.model_dump(mode="json") if s.junyi is not None else None, "council": len(s.council),
                             "chapter_weights": s.chapter_weights, "beat_credit": s.beat_credit})
        self.expect(s.junyi is None and not s.council and not s.chapter_weights and not s.beat_credit, "換季沒把軍議的帳清掉")
        factions = {f.id: f for f in self.c.scenario.factions}
        for who, side in self.PLAYERS.items():
            self.main(who)
            p = self.chars.load(who).player
            emit(f"{who} 新的一季", {"faction": p.faction})
            if side is not None and p.faction != side:
                self.place(who, factions[side].join_at[0])
                self.choose(who, f"faction:{side}")
                self.choose(who, "faction:confirm")
                self.settle_choices(who)
                self.place(who, None)
                self.expect(self.chars.load(who).player.faction == side, f"{who} 第二季沒投靠回 {side}")
        card, opts, _ = self.card(self.GA, "新的一季")
        self.expect(card is None and not opts, "新的一季開季就有議帖")
        self.schedule("第二季")
        from tianxia.features.junyi import rules

        for m in rules.meetings():
            self.expect(self.times(m)[0] > self.season_now(), f"第二季的 {m['id']} 開帳排在開季之前")

    def idle(self) -> None:
        """整場白做：潁川開帳赴會、附議，一次快轉跨過散會與大事，之後誰同步都不定策（同審查）。"""
        if self.none_here():
            return
        from tianxia.features.junyi import actions

        m = self.meeting("first")
        o, cl, at = self.times(m)
        self.to_time(o, "第二季潁川開帳", self.LOOSE, exact=True)
        for who, side in ((self.GA, "guan"), (self.HA, "huang")):
            sd = m["sides"][side]
            r = next(r for r in self.roads(sd) if any(c.get("stance") == r for c in sd["colleagues"]))
            self.press(who, "junyi:go")
            self.press(who, f"junyi:back:{r}")
            self.expect(self.said(m, side, who) is not None, f"{who} 附議沒記")
        s = self.world.get_season()
        hosts = sorted({sd["host"] for sd in m["sides"].values()})
        mood = {h: [s.stance_counts.get(h), s.stance_active[h].stance if h in s.stance_active else None] for h in hosts}
        before = len(self.chron())
        now = self.season_now()
        hours = int(math.ceil((at - now + STEP_SECONDS) / 3600.0))
        self.ff(hours, "跨過潁川散會與大事")
        now = self.season_now()
        self.expect(at < now, "快轉之後還沒過大事")
        for who in self.PLAYERS:
            self.main(who)
        s = self.world.get_season()
        for side in m["sides"]:
            self.expect(self.seat_dump(m, side, "白做之後").decided == "", "跨過去之後有人同步卻定了策")
        new = self.chron()[before:]
        emit("白做之後江湖史多的", new)
        self.expect(not any(sd["venue"] in x for sd in m["sides"].values() for x in new), "白做的會進了江湖史")
        self.expect(m["beat"] not in s.council and not s.chapter_weights.get(m["beat"]), "白做的會寫了 council 或章回帳")
        self.expect(self.records(self.GA, m) == 0 and self.records(self.HA, m) == 0, "白做的會送了議事錄")
        after = {h: [s.stance_counts.get(h), s.stance_active[h].stance if h in s.stance_active else None] for h in hosts}
        emit("主公的心意（白做前後）", {"before": mood, "after": after})
        self.expect(mood == after, "白做的會動了主公的心意")
        _ = actions

    def late(self) -> None:
        """戰策遲到：長社開帳官甲擺陣，一次快轉跨過散會與決戰時刻（當場開集結），先讀 plans，官甲同步才定策（同審查）。"""
        if self.none_here():
            return
        m = self.meeting("show")
        o, cl, at = self.times(m)
        if self.season_now() < o:
            self.to_time(o, "第二季長社開帳", self.LOOSE, exact=True)
        self.expect(o <= self.season_now() < cl, "第二季長社：此刻不在開帳與散會之間")
        gsd, hsd = m["sides"]["guan"], m["sides"]["huang"]
        want = self.beater(self.host_move(hsd, hsd.get("history", "")))
        road, form = self.build(gsd, want)
        self.press(self.GA, "junyi:go")
        self.talk(self.GA, {"form": form}, "只擺陣")
        self.expect(self.said(m, "guan", self.GA) is not None, "官甲擺陣沒記")
        now = self.season_now()
        hours = int(math.ceil((at - now + STEP_SECONDS) / 3600.0))
        self.ff(hours, "跨過長社散會與決戰時刻")
        self.expect(at < self.season_now(), "快轉之後還沒過決戰時刻")
        b = self.world.get_battle()
        emit("快轉之後的決戰", None if b is None else {"phase": b.phase, "plans": b.plans, "commanders": len(b.commanders)})
        self.expect(m["beat"] not in self.world.get_season().council, "沒人同步 council 卻寫了")
        self.latest(self.GA, self.main(self.GA), "遲到的同步")
        s = self.world.get_season()
        emit("官甲同步之後", {"council": {k: v.model_dump(mode="json") for k, v in s.council.get(m["beat"], {}).items()},
                              "plans": None if b is None else self.world.get_battle().plans})
        self.role_of(self.GA, "遲到的同步之後")
        b = self.world.get_battle()
        if b is not None and b.phase == "muster":
            self.skip_past(b.muster_deadline_real)
            for _ in range(4):
                self.main(self.GA)
                b = self.world.get_battle()
                if b.orders:
                    break
            emit("遲到那一場的將令", {"phase": b.phase, "orders": b.orders, "plans": b.plans})
        self.do(ADMIN, "cancel_battle")


# 改一個字（selftest）：附議那一句句尾的「。」改「！」——有會的兩種設定在 tent 那一段官甲附議就走到（回話寫進江湖紀錄），讀回只看 said，不撞自己的 raise
register_track("sandtable", SandtableScenario, (("tianxia/features/junyi/actions.py",), ('BACKED = "你起身說：「{who}說得是。」"', 'BACKED = "你起身說：「{who}說得是！」"')),
               "week7",
               covers=("admin", "battle", "bounties", "bout", "checkin", "codex", "companions", "craft", "cultivation", "difang",
                       "explore", "faction", "feast", "figure_acts", "gear", "guard", "guide", "hire", "identity", "jianghu",
                       "junyi", "legacy", "looks", "mail", "mall", "military", "outlets", "peers", "seal", "sense",
                       "smithy", "socialize", "sortie", "stamina_plays", "story", "tavern", "territory_acts", "titles", "travel", "unfold",
                       "yiwen", "zhuan", "zongmen"))
