"""same_behavior 一軌一檔：clarion（這一檔登記 clarion）。"""
from __future__ import annotations

from pathlib import Path

from sb.base import Scenario
from sb.harness import ADMIN, MODEL, STEP, emit, register_track
from sb.tracks.companions import COMPANIONS_LETTER, CompanionsScenario, GameStateHolder
from sb.tracks.levee import Clocked

# ═══════════════ clarion：人物知道天下事（Joy 2026-12-01～12-02 #361 那一串；工具批第 305 批） ═══════════════
# 點將信（letters._call_letter）、開局那封信帶進眼前的大事（guide 包 opening.beat_where）、對話提示的【天下此刻】與分段處境（companions 包
# world_now）、交談出力（world_now.lend）與大事／季末點名（chapters.credit_line、season_names）、地方大事跟著戰線換線（difang 包 _front_first）。
# 名號都是原創的（第 22 批 PM 認定第 3 條）。

SENT: list[tuple[str, str, str]] = []  # 假模型那一層記到的（種類、system、最後一則）：鎖外真的送出去的字
_CLARION_CLIENTS: dict[type, type] = {}
CHEER_ABOUT = "在冀州解了一場圍"  # 擺進 cheers 等著寫道賀的那一件（工具擺的局面，不是遊戲的字）


def _clarion_client(base: type) -> type:
    """在人物情誼一軌的假模型外再疊一層，只記不改：對話（schema 帶 option_tags）與書信重寫（LetterText）兩種，記下 system 與最後一則。"""
    if base not in _CLARION_CLIENTS:
        class ClarionClient(base):
            def chat_structured(self, messages, schema, *a, **k):
                fields = getattr(schema, "model_fields", {})
                kind = "talk" if "option_tags" in fields else "letter" if schema.__name__ == "LetterText" else None
                if kind is not None:
                    SENT.append((kind, str(messages[0]["content"]), str(messages[-1]["content"])))
                return super().chat_structured(messages, schema, *a, **k)

        _CLARION_CLIENTS[base] = ClarionClient
    return _CLARION_CLIENTS[base]


class ClarionScenario(Clocked, CompanionsScenario):
    """人物知道天下事（工具批第 305 批；--track clarion，自己一個資料庫）。人物、線、大事、鍵、門檻、份數全部照角色從內容與設定讀（手冊 AX 第 1 條）；
    要緊的一步讀回來對，沒成就 raise（AW 第 3 條）。記憶體（兩個行程都設，tune）：軍議關掉（散會會往 beat_credit 記名字）、地方大事跟著戰線先關著、
    人物知道天下事與大事點名打開、點將信的天數照真值（base 壓掉過的照 self.quieted 的原值）。假模型外再疊一層只記不改的（對話、書信重寫兩種）。
    seat：投靠；開季就開的集結收掉（season21 的長社在 setup 裡就自己收場了，印它的結果鍵）；開季後 12 小時內還沒結算的一般大事先定掉（week7 的張曼成）；
    setup 每一位三選一選完拿到的開局那封信（about 是 timetable.json 上第一件有線、還沒結算的那一帶，信尾帶 BEAT_LINE；week7 是南陽、season21 是冀州）。
    summon（①，聽鼓翁，黃巾）：情誼給冀州線上沒有託付池的兩位（張角、張寶）；39 不來、天數調成一半不來、0 不來、真值第一封就是點將（about 是盧植圍廣宗、
    固定句照 CALL_TEXT、寄信的是人物表排前面的那位）、小卡；不放額度不來、道賀等著；放額度同一件不再來、來的是道賀；婉拒點將信回「沒有這封信」；
    鎖外重寫（直接叫 letters.request 的 persona 只取前 200 字、假模型記到的要求那一句）；一筆一筆道賀把點將信擠出 letters_keep，同一件再來一封（前半停在它沒看、沒重寫）。
    order（①續，候檄生，官軍）：甲照角色挑（盧植）；等著的道賀、甲擺的宴、甲焦慮都擺好再給情誼，逐格放額度：託付 → 點將 → 道賀 → 邀宴 → 求援；
    散人情誼給張角那一位不來；官軍情誼只給線上下一件是固定大事的那一位（孫堅）不來。opening（②）：關著人物知道天下事時才來的一位，開局那封信 about 空的。
    talk（③）：五道門；四位官軍依序跟甲談（直接叫的 bio 第幾段、prompt_lines，回話裡 HEARD、LENT，假模型記到的【天下此刻】與處境兩行，兩本帳各加
    world_now_weight）；同一位同一天再說（遊戲日不換、不再記）；黃巾、散人談（心意照記、帳不動）；關 beat_names（只加 chapter_weights）；關 world_now
    （沒有【天下此刻】、處境是人物表的 situation、帳不動）。前半切在這裡：點將信到了沒看、主角二信箱託付與點將都在、四位談過、A 還沒定、第 1 週那一件開著。
    後半：credit（④定 A，官軍贏：公告以「此役官軍奔走最力者：前三位」結尾）；quiet（①′ A 定了，下一件 B〔張角病逝〕還遠，不來）；wk1（⑤第 1 週照原本的輪；
    打開跟著戰線，照 timetable.json 的先後把有線的大事一路定掉〔week7：波才、長社；season21 不用定〕）；wk2（撥到第 2 週週初：開出來的是南陽，原本輪到潁川）；
    talk2（後兩位再談，記在 B、處境換到下一段；B 以前別條線上的秦頡、宛城先定掉）；window（撥進 B 的窗口：來一封 about 是 B 的點將信；B 定成官軍輸的那一檔，
    公告後面沒有點名）；wk3（第 3 週：開出來的是冀州，原本輪到南陽）；late（第 3 週換週之後才來的一位，about 是那時第一件有線的那一帶：week7 從南陽換到冀州，
    season21 setup 時就已經是冀州、照舊；再走一次鎖外重寫）；season（季末公告以「後兩位、第一位」結尾；開下一季兩本帳空、地方大事重來）。
    **這一軌的世界脫離史書的時序**：張曼成（week7）、波才、長社、盧植圍廣宗、秦頡、宛城、張角病逝都是管理者提早定的（不等時刻表），長社在 week7 還沒開集結就定了。
    test 設定：沒有陣營、時刻表、人物表，figure_life 關著，每一段印一行「這份內容沒有……」照樣走完。
    這一軌走不到的：章回做成一回那一筆點名（chapters.py 的 credit，story 軌）與軍議相剋那一筆（軍議軌）；模型真的照【天下此刻】說話（主機的
    scripts/try_world_now.py）；一條線兩個大區的另一個輪位（一季只換兩次週）；09:00 看守替人送點將信（companions 軌守看守）；決戰當「下一件」時的點將信與
    打出來的公告點名（只走擲骰的與管理者定結果的）；jianghu.dashi 的畫面（走查）；llm_queue_core_first（tests/server/test_llm_queue.py）。"""

    LOUD = ("call",)  # 第 303 批：base 壓掉的開關裡，這一軌要留著的（點將信）
    CALLEE, ORDERER, LONER = "聽鼓翁", "候檄生", "觀潮客"
    TALKERS = ("獻策生", "進言叟", "陳謀客", "議兵郎")
    MUTE, BLIND, STEADY = "默記生", "閉目翁", "守常客"
    LATE_OFF, LATE_LAST = "遲到生", "末班客"
    PLAYERS = {CALLEE: "huang", ORDERER: "guan", LONER: None, TALKERS[0]: "guan", TALKERS[1]: "guan", TALKERS[2]: "guan",
               TALKERS[3]: "guan", MUTE: "guan", BLIND: "guan", STEADY: "guan"}
    NEWBIE = "初聞角"
    PHASES_FIRST = ["setup", "seat", "summon", "order", "opening", "talk", "half"]
    PHASES_SECOND = ["resume", "credit", "quiet", "wk1", "wk2", "talk2", "window", "wk3", "late", "season"]

    def __init__(self, root: Path, profile: str, db: Path):
        super().__init__(root, profile, db)
        from tianxia import ollama_client

        inner = ollama_client.OllamaClient.from_config.__func__  # 上一層（人物情誼一軌的假模型）換好的那一層

        def from_config(cls, cfg):
            client = inner(cls, cfg)
            client.__class__ = _clarion_client(type(client))
            return client

        ollama_client.OllamaClient.from_config = classmethod(from_config)
        self.call_days = 0.0

    # ── 記憶體的擺法（兩個行程都叫） ──

    @property
    def formal(self) -> bool:
        return self.profile != "test"

    def tune(self) -> None:
        """跨切點、要一路保持的那幾格直接設值：軍議關掉（散會會往 beat_credit 記名字、改主公的心意，留給軍議那一軌）、地方大事跟著戰線先關著
        （⑤ 自己打開）、人物知道天下事與大事點名打開、點將信的天數照真值（base 壓掉過的照它存下來的原值）。"""
        cfg = self.c.config
        if hasattr(cfg, "junyi"):
            cfg.junyi.enabled = False
        if hasattr(cfg, "difang") and hasattr(cfg.difang, "follow_front"):
            cfg.difang.follow_front = False
        fl = cfg.figure_life
        days = getattr(self, "quieted", {}).get("figure_life.world_now_call_days", fl.world_now_call_days)
        if self.formal and days <= 0:
            raise RuntimeError(f"點將信的天數讀到 {days}：base 壓掉了卻沒存原值，不能拿它往下走")
        fl.world_now, fl.beat_names, fl.world_now_call_days = True, True, days
        self.call_days = days

    def setup(self) -> None:
        self.tune()
        Scenario.setup(self)

    def resume(self) -> None:
        self.tune()
        self.login_all()

    # ── 小工具 ──

    def skip(self, what: str) -> None:
        emit(f"這份內容沒有{what}（測試內容：沒有陣營、時刻表、人物表，figure_life 關著），略過", None)

    def fail(self, step: str, why: str) -> None:
        raise RuntimeError(f"clarion {self.profile} {step}：{why}")

    def st(self, who: str):
        state = self.chars.load(who)
        state.world = self.world.get_season()
        return state

    def holder(self):
        return GameStateHolder(self.world.get_season())

    def left(self, state, e) -> float:
        from tianxia import timetable
        from tianxia.calendar import DAY

        return (timetable.when(state, self.c, e) - state.world.time) / DAY

    def table(self, side: str, who: str, tag: str) -> list[dict]:
        """這一軍每位有對話人物的人物：線、線上下一件（照時刻）、離現在幾個遊戲日、有沒有託付池、心意、此刻在哪。"""
        from tianxia import figure_life, figures, timetable

        state = self.st(who)
        rows = []
        for fid, fig in self.c.figures.items():
            if fig.faction != side or not fig.character:
                continue
            line = figures.line_of(state, self.c, fid)
            nxt = timetable.next_event_on(state, self.c, line) if line else None
            rows.append({"fid": fid, "cid": fig.character, "line": line, "next": nxt.id if nxt else None,
                         "kind": nxt.kind if nxt else None, "roll_side": nxt.roll_side if nxt else None,
                         "days": round(self.left(state, nxt), 2) if nxt else None, "errands": bool(fig.errands),
                         "stances": bool(fig.stances), "where": figure_life.where(state, self.c, fig.character)})
        emit(f"人物表 {side} {tag}", rows)
        return rows

    def box(self, who: str, tag: str):
        p = self.chars.load(who).player
        emit(f"{who} 信箱 {tag}", {"letter_day": p.letter_day, "letters": [
            [x.id, x.kind, x.mood, x.about, x.sender, x.task is not None, x.read, x.written] for x in p.letters]})
        return p

    def quota(self, who: str) -> None:
        self.edit(who, lambda p: setattr(p, "letter_day", -1))

    def calls(self, who: str, about: str | None = None) -> list:
        from tianxia.features.companions import letters

        return [x for x in self.chars.load(who).player.letters if x.mood == letters.CALL and (about is None or x.about == about)]

    def no_call(self, who: str, step: str, before: list) -> None:
        """判準：信箱裡沒有 mood 是點將的新信（照 id 比）。"""
        old = {x.id for x in before}
        new = [x.id for x in self.calls(who) if x.id not in old]
        emit(f"{step}：新的點將信", new)
        if new:
            self.fail(step, f"不該來點將信卻來了 {new}")

    def stage(self, state, cid: str):
        """world_now.bio 此刻挑的是第幾段（沒分段、關著是 None）。"""
        from tianxia.features.companions import world_now

        text = world_now.bio(state, self.c, cid)
        stages = world_now._bios().get(cid, [])
        idx = next((i for i, s in enumerate(stages) if s["text"] == text), None) if text else None
        return idx, text

    @staticmethod
    def slice_of(text: str, mark: str) -> str | None:
        i = text.find(mark)
        if i < 0:
            return None
        j = text.find("\n", i)
        return text[i:] if j < 0 else text[i:j]

    def sent(self, kind: str) -> list[tuple[str, str, str]]:
        rows = [x for x in SENT if x[0] == kind]
        SENT.clear()
        return rows

    def books(self, eid: str) -> tuple[dict, dict]:
        s = self.world.get_season()
        return dict(s.chapter_weights.get(eid, {})), dict(s.beat_credit.get(eid, {}))

    def side_name(self, side: str) -> str:
        from tianxia import rules

        if side in rules.STANCE_NAMES:
            return rules.STANCE_NAMES[side]
        f = self.c.scenario.find_faction(side)
        return f.name if f is not None else side

    def key_for(self, e, side: str | None) -> str:
        """定結果的鍵（從 result_keys 拿）：side 那一方贏的那一個；固定的（沒有贏家）拿第一個。"""
        from tianxia import timetable

        keys = timetable.result_keys(self.holder(), self.c, e)
        if side is not None:
            won = [k for k in keys if timetable._winner(self.c, e, k) == side]
            if won:
                return won[0]
        loose = [k for k in keys if timetable._winner(self.c, e, k) is None]
        if loose:
            return loose[0]
        self.fail(f"定 {e.id}", f"鍵 {keys} 裡沒有 {side} 贏的、也沒有不分勝負的")
        return ""

    def fronts(self, tag: str) -> None:
        from tianxia import rules

        s = self.world.get_season()
        b = self.world.get_battle()
        emit(f"三條線與決戰 {tag}", {"trends": {t.id: rules.world_trend_value(s, self.c, t.id) for t in self.c.scenario.trends},
                                     "battle": [b.battle_id, b.phase] if b is not None else None})

    def close_battle(self, tag: str) -> None:
        b = self.world.get_battle()
        if b is not None and b.phase != "ended":
            self.do(ADMIN, "cancel_battle")
            b = self.world.get_battle()
            if b is not None and b.phase != "ended":
                self.fail(tag, f"收不掉 {b.battle_id}")
            self.fronts(f"{tag} 收掉集結之後")

    def settle(self, eid: str, side: str | None) -> str:
        """管理者定一件大事（公開工具）：讀回它進了時間軸，印三條線與決戰；推過門檻開出新的集結就收掉。回它的公告。"""
        from tianxia import timetable

        e = timetable.find(self.c, eid)
        key = self.key_for(e, side)
        self.do(ADMIN, "resolve_event", {"id": eid, "key": key})
        r = self.world.get_season().timeline.get(eid)
        if r is None:
            self.fail(f"定 {eid}", "定了結果卻沒有進時間軸")
        emit(f"定 {eid}", {"key": r.key, "text": r.text})
        self.fronts(f"定 {eid} 之後")
        self.close_battle(f"定 {eid}")
        return r.text

    def settle_due(self, target: float, tag: str) -> None:
        """撥到 target 之前：排定時刻在它以前、還沒結算的決戰先定掉（官軍贏的那一檔），不讓時間推過一場還沒定的決戰。"""
        from tianxia import timetable

        s = self.world.get_season()
        for e in timetable.events(s, self.c):
            if e.kind == "showdown" and e.id not in s.timeline and timetable.when_in(s, self.c, e) <= target + 3600:
                emit(f"{tag}：撥過去之前先定掉的決戰", e.id)
                self.settle(e.id, "guan")
                s = self.world.get_season()

    def week_now(self) -> int:
        from tianxia import calendar

        s = self.world.get_season()
        return int(calendar.point(s.time, self.c, s).week)

    def day_now(self) -> int:
        from tianxia import rules

        s = self.world.get_season()
        return rules.game_day(self.c, s)

    def to_week(self, tag: str) -> None:
        from tianxia import calendar

        s = self.world.get_season()
        week = self.week_now()
        target = calendar.week_start(week + 1, self.c, s)
        self.settle_due(target, tag)
        self.to_time(target, tag, self.CALLEE)
        emit(f"{tag}：第幾週、遊戲日、步數", {"week": self.week_now(), "game_day": self.day_now(), "step_ok": STEP[0] <= 1250})
        if self.week_now() != week + 1:
            self.fail(tag, f"撥完還在第 {self.week_now()} 週")

    # ── 角色（全部照內容與設定現算） ──

    def callee_pick(self):
        """主角一（黃巾）：同一軍、同一條線、沒有託付池、在場、聯絡得上的兩位，那條線上下一件擲骰或決戰、此刻在點將的窗口裡。回（線, [fid, fid]）。"""
        from tianxia import figure_life, figures, timetable

        state = self.st(self.CALLEE)
        found: dict[str, list[str]] = {}
        for fid, fig in self.c.figures.items():
            ch = self.c.characters.get(fig.character) if fig.character else None
            if fig.faction != "huang" or ch is None or not ch.deep_interaction or fig.errands:
                continue
            if figure_life.where(state, self.c, fig.character) is None:
                continue
            line = figures.line_of(state, self.c, fid)
            nxt = timetable.next_event_on(state, self.c, line) if line else None
            if nxt is None or not (nxt.kind == "showdown" or nxt.roll_side is not None):
                continue
            if not 0 < self.left(state, nxt) <= self.call_days:
                continue
            found.setdefault(line, []).append(fid)
        line = next((ln for ln, fids in found.items() if len(fids) >= 2), None)
        if line is None:
            self.fail("挑主角一的人物", f"沒有一條線湊得出兩位：{found}")
        return line, found[line][:2]

    def callee_figs(self) -> list[str]:
        """後半照情誼認回主角一那兩位（黃巾、沒有託付池、情誼到點將的門檻）。"""
        p = self.chars.load(self.CALLEE).player
        need = self.c.config.figure_life.letter_affinity
        return [fid for fid, fig in self.c.figures.items() if fig.faction == "huang" and fig.character and not fig.errands
                and p.affinities.get(fig.character, 0) >= need]

    def jia(self, pick: bool = False) -> str | None:
        """甲（給主角二）：官軍、有託付池、有心意、聯絡得上、線上下一件擲骰而且 roll_side 是官軍、此刻在窗口裡。pick 才照角色挑；
        之後照主角二的情誼認回來。"""
        from tianxia import figure_life, figures, timetable

        state = self.st(self.ORDERER)
        need = self.c.config.figure_life.letter_affinity
        for fid, fig in self.c.figures.items():
            ch = self.c.characters.get(fig.character) if fig.character else None
            if fig.faction != "guan" or ch is None or not fig.errands or not fig.stances:
                continue
            if not pick:
                if state.player.affinities.get(fig.character, 0) >= need:
                    return fid
                continue
            if not ch.deep_interaction or figure_life.where(state, self.c, fig.character) is None:
                continue
            line = figures.line_of(state, self.c, fid)
            nxt = timetable.next_event_on(state, self.c, line) if line else None
            if nxt is None or nxt.roll_side != "guan" or not 0 < self.left(state, nxt) <= self.call_days:
                continue
            return fid
        return None

    def line_next(self, fid: str):
        from tianxia import figures, timetable

        state = self.st(self.ORDERER)
        line = figures.line_of(state, self.c, fid)
        return line, (timetable.next_event_on(state, self.c, line) if line else None)

    # ── 前半 ──

    def seat(self) -> None:
        """投靠（主角一黃巾、主角二與四位談話的官軍、觀潮客散人）；收掉開季就開的集結（或印它自己收場的結果）；開季後 12 小時內還沒結算的
        一般大事先定掉（官軍贏的那一檔）；重印人物表。"""
        from tianxia import timetable

        factions = {f.id: f for f in self.c.scenario.factions}
        for who, side in self.PLAYERS.items():
            if side in factions and factions[side].join_at and self.place(who, factions[side].join_at[0]):
                self.choose(who, f"faction:{side}")
                self.choose(who, "faction:confirm")
                self.settle_choices(who)
        for who in self.PLAYERS:
            self.place(who, None)
        if not self.formal:
            self.skip("時刻表")
            return
        self.first_letters()
        s = self.world.get_season()
        b = self.world.get_battle()
        emit("開季就開的集結", [b.battle_id, b.phase] if b is not None else None)
        self.close_battle("seat")
        for e in timetable.events(s, self.c):
            r = s.timeline.get(e.id)
            if e.kind == "showdown" and r is not None:
                emit(f"{e.id} 已經自己收場", r.key)
        s = self.world.get_season()
        for e in timetable.events(s, self.c):
            if e.kind not in ("showdown", "finale") and e.id not in s.timeline and timetable.when_in(s, self.c, e) <= 12 * 3600:
                self.settle(e.id, "guan")
                s = self.world.get_season()
        self.table("guan", self.ORDERER, "seat 之後")
        self.table("huang", self.CALLEE, "seat 之後")
        emit("seat 之後的步數", STEP[0])

    def summon(self) -> None:
        """①點將信（主角一聽鼓翁，黃巾）：見 docstring。"""
        from tianxia import gender
        from tianxia.features.companions import letters, world_now

        who = self.CALLEE
        if not self.formal:
            self.skip("點將信")
            return
        line, (f1, f2) = self.callee_pick()
        c1, c2 = self.c.figures[f1].character, self.c.figures[f2].character
        state = self.st(who)
        from tianxia import timetable

        a = timetable.next_event_on(state, self.c, line)
        emit("主角一挑的", {"line": line, "figures": [f1, f2], "event": a.id, "days": round(self.left(state, a), 2)})
        # (1) 情誼 39
        self.edit(who, lambda p: p.affinities.update({c1: 39, c2: 39}))
        before = self.calls(who)
        self.quota(who)
        self.main(who)
        self.box(who, "(1) 情誼 39")
        self.no_call(who, "(1) 情誼 39", before)
        # (2) 情誼 40、天數調成離大事的一半；(3) 調成 0
        need = self.c.config.figure_life.letter_affinity
        self.edit(who, lambda p: p.affinities.update({c1: need, c2: need}))
        half = round(self.left(self.st(who), a) / 2, 3)
        for step, days in (("(2) 天數一半", half), ("(3) 天數 0", 0.0)):
            with self.tuned(self.c.config.figure_life, world_now_call_days=days):
                before = self.calls(who)
                self.quota(who)
                self.main(who)
                self.box(who, step)
                self.no_call(who, step, before)
        # (4) 真值：第一封就是點將
        self.quota(who)
        self.main(who)
        p = self.box(who, "(4) 真值")
        got = self.calls(who, a.id)
        want = letters.CALL_TEXT.format(hero=gender.hero(p), where=world_now._region(self.c, line) or "此間")
        if len(got) != 1 or got[0].kind != "求援" or got[0].task is not None or got[0].sender != c1 or got[0].text != want:
            self.fail("(4) 點將信", f"來的不對：{[x.model_dump(mode='json') for x in got]}")
        call_id = got[0].id
        view = self.main(who)
        emit("(4) 小卡", view.get("letter") if isinstance(view, dict) else None)
        # (5) 不放額度：等著的道賀還在 cheers
        self.edit(who, lambda p: setattr(p, "cheers", [f"{c2}|{CHEER_ABOUT}"]))
        n = len(self.chars.load(who).player.letters)
        self.main(who)
        p = self.box(who, "(5) 不放額度")
        emit("(5) cheers", list(p.cheers))
        if len(p.letters) != n or not p.cheers:
            self.fail("(5) 不放額度", "來了信或道賀被寫掉了")
        # (6) 放額度：同一件不再來，來的是道賀
        self.quota(who)
        self.main(who)
        p = self.box(who, "(6) 放額度")
        if len(self.calls(who, a.id)) != 1 or p.letters[-1].kind != "道賀":
            self.fail("(6) 道賀", "同一件又來了點將信，或來的不是道賀")
        self.do(who, "letter_read", {"id": p.letters[-1].id})  # 道賀收起來：最新一封沒看過的又是點將信（下面重寫的是它）
        # (7) 婉拒點將信：沒有委託，回「沒有這封信」
        out = self.do(who, "letter_decline", {"id": call_id})
        said = out.get("message") if isinstance(out, dict) else out
        emit("(7) 婉拒點將信", said)
        x = next(x for x in self.chars.load(who).player.letters if x.id == call_id)
        if x.lapsed or x.read or letters.NO_LETTER not in str(said):
            self.fail("(7) 婉拒", "點將信被當成有委託的信收掉了，或回的不是「沒有這封信」")
        # (8) 鎖外重寫
        self.rewrite(who, "(8) 點將信")
        x = next(x for x in self.chars.load(who).player.letters if x.id == call_id)
        if not x.written:
            self.fail("(8) 重寫", "點將信沒有標成寫過")
        self.do(who, "letter_read", {"id": call_id})
        self.box(who, "(7) 收起之後")
        # (9) 擠出去會重寄
        keep = self.c.config.figure_life.letters_keep
        p = self.chars.load(who).player
        emit("(9) 信箱上限、點將信的位置", {"letters_keep": keep, "at": [x.id for x in p.letters].index(call_id), "count": len(p.letters)})
        for i in range(keep + 2):
            if not self.calls(who, a.id):
                break
            self.edit(who, lambda p, i=i: setattr(p, "cheers", [f"{(c1, c2)[i % 2]}|{CHEER_ABOUT}"]))
            self.quota(who)
            self.main(who)
            self.box(who, f"(9) 第 {i + 1} 筆道賀")
        else:
            self.fail("(9) 擠出去", "點將信一直沒被擠出信箱")
        self.quota(who)
        self.main(who)
        self.box(who, "(9) 擠出去之後再放額度")
        again = self.calls(who, a.id)
        if len(again) != 1 or again[0].id == call_id or again[0].read or again[0].written:
            self.fail("(9) 重寄", f"同一件沒有再來一封：{[x.id for x in again]}")
        emit("call 之後的步數", STEP[0])

    def rewrite(self, who: str, tag: str) -> None:
        """鎖外重寫最新一封還沒看過的信：先直接叫 letters.request（A 段，只讀）印 LetterNote，再走 server.letter_once（假模型回固定一句），
        印假模型那一層記到的 system 與要求那一句。"""
        from tianxia.features.companions import letters

        note = letters.request(self.st(who), self.c)
        emit(f"{tag} 直接叫 letters.request", None if note is None else {
            "id": note.id, "persona": note.persona, "mood": note.mood, "about": note.about, "fixed": note.fixed})
        if note is None:
            self.fail(tag, "沒有等著重寫的信")
        self.main(who)
        game = self.server.game_for(who)
        SENT.clear()
        MODEL["letter"] = COMPANIONS_LETTER
        self.begin()
        emit(f"{tag} 鎖外重寫", self.server.letter_once(game))
        MODEL["letter"] = None
        self.server.GAMES.clear()
        rows = self.sent("letter")
        emit(f"{tag} 假模型記到的", [{"system": r[1], "ask": r[2]} for r in rows])
        if not rows:
            self.fail(tag, "鎖外重寫沒有叫到模型")

    def order(self) -> None:
        """①續：先後（主角二候檄生，官軍）與兩格不來（散人、線上下一件是固定大事的人物）。"""
        from tianxia import figure_life, figures
        from tianxia.features.companions import letters
        from tianxia.state import Feast

        who = self.ORDERER
        if not self.formal:
            self.skip("點將信的先後")
            return
        jia = self.jia(pick=True)
        if jia is None:
            self.fail("挑甲", "官軍裡沒有一位有託付池、有心意、線上下一件是官軍擲的而且在窗口裡")
        cid = self.c.figures[jia].character
        line, a = self.line_next(jia)
        emit("甲", {"fid": jia, "line": line, "event": a.id, "days": round(self.left(self.st(who), a), 2)})
        place = figure_life.where(self.st(who), self.c, cid)

        def feast(s) -> None:
            s.feast_seq += 1
            s.feasts.append(Feast(id=s.feast_seq, host=cid, place=place, start=s.time, end=s.time + 2 * 3600))

        self.world.mutate_season(feast)
        self.world.mutate_season(lambda s: setattr(figures._ensure(GameStateHolder(s), self.c, jia), "prestige", 1))
        need = self.c.config.figure_life.letter_affinity
        self.edit(who, lambda p: (p.affinities.update({cid: need}), setattr(p, "cheers", [f"{cid}|{CHEER_ABOUT}"])))
        kinds = []
        for i in range(5):
            n = {x.id for x in self.chars.load(who).player.letters}
            self.quota(who)
            self.main(who)
            p = self.box(who, f"先後第 {i + 1} 格")
            new = [x for x in p.letters if x.id not in n]
            kinds.append([(x.kind, x.mood, x.about) for x in new])
        emit("先後", kinds)
        if not kinds[0] or kinds[0][0][0] != "託付" or not kinds[1] or kinds[1][0][1] != letters.CALL or kinds[1][0][2] != a.id:
            self.fail("先後", f"不是先託付、再點將：{kinds[:2]}")
        # 散人：情誼給主角一那一位（沒有託付池）
        callee = self.callee_figs()
        if not callee:
            self.fail("散人那一格", "認不回主角一的人物")
        c1 = self.c.figures[callee[0]].character
        before = self.calls(self.LONER)
        self.edit(self.LONER, lambda p: p.affinities.update({c1: need}))
        self.quota(self.LONER)
        self.main(self.LONER)
        self.box(self.LONER, "散人")
        self.no_call(self.LONER, "散人", before)
        # 官軍：情誼只給一位線上下一件是固定大事的人物
        rows = self.table("guan", self.STEADY, "挑固定大事那一位之前")
        fixed = next((r for r in rows if r["kind"] == "fixed" and r["where"] is not None
                      and self.c.characters[r["cid"]].deep_interaction), None)
        if fixed is None:
            self.fail("固定大事那一格", "官軍裡沒有一位線上下一件是固定大事")
        emit("固定大事那一位", fixed["fid"])
        before = self.calls(self.STEADY)
        self.edit(self.STEADY, lambda p: p.affinities.update({fixed["cid"]: need}))
        self.quota(self.STEADY)
        self.main(self.STEADY)
        self.box(self.STEADY, "固定大事")
        self.no_call(self.STEADY, "固定大事", before)
        emit("order 之後的步數", STEP[0])

    def arrive(self, who: str) -> None:
        """後來才進江湖的一位（base.newcomer 的前半，不投靠）：註冊、建角色、略過引導、選掉三選一。"""
        self.clients[who] = self.TestClient(self.server.app)
        self.passwords[who] = "pw-" + self.login_of(who)
        self.sign_up(who)
        self.call(who, "POST", "/api/character", {"name": who, "gender": "男"})
        self.do(who, "skip_tutorial")
        self.settle_choices(who)

    def first_letter(self, who: str, tag: str):
        from tianxia.features.guide import opening

        state = self.st(who)
        x = opening.letter_of(state, self.c)
        tail = opening.BEAT_LINE.format(where=x.about) if x is not None and x.about else None
        emit(f"{who} 開局那封信 {tag}", None if x is None else {
            "sender": x.sender, "about": x.about, "ends_with_beat": bool(tail) and x.text.endswith(tail)})
        if x is None and self.formal:
            self.fail(f"開局那封信 {who}", "沒有拿到")
        return x

    def first_letters(self) -> None:
        """②前一半（seat 結尾、還沒有別的信擠它之前）：setup 建出來的每一位在三選一選完那一下拿到的那一封，about 是 timetable.json 上
        第一件有線、還沒結算的大事那條線，信尾帶 BEAT_LINE。"""
        from tianxia.features.guide import opening

        emit("opening.on", opening.on(self.c, self.world.get_season()))
        if not opening.on(self.c, self.world.get_season()):
            self.skip("開局第一分鐘")
            return
        for who in self.PLAYERS:
            x = self.first_letter(who, "setup")
            if not x.about or not x.text.endswith(opening.BEAT_LINE.format(where=x.about)):
                self.fail(f"開局那封信 {who}", "沒有帶進眼前的大事")

    def opening(self) -> None:
        """②開局那封信：setup 建出來的每一位（三選一選完那一下）；另建一位在記憶體關掉人物知道天下事時才來的。"""
        from tianxia.features.guide import opening

        if not opening.on(self.c, self.world.get_season()):
            self.skip("開局第一分鐘")
            return
        with self.tuned(self.c.config.figure_life, world_now=False):
            self.arrive(self.LATE_OFF)
        x = self.first_letter(self.LATE_OFF, "關著來的")
        if x.about:
            self.fail("開局那封信（關著）", f"about 不是空的：{x.about}")

    def talk_once(self, who: str, tag: str, jia: str):
        """跟甲說一輪（companions.talk 的擺法）：先印直接叫的 bio（第幾段）與 prompt_lines，再按 talk:0（假模型歸甲的第一個心意），
        印紀錄裡 HEARD、LENT 那兩句與假模型記到的兩行切片。回（兩本帳的變化, 有沒有 LENT, 這一下之前的遊戲日）。"""
        from tianxia import figures
        from tianxia.features.companions import stances, world_now

        fig = self.c.figures[jia]
        cid = fig.character
        name = self.c.characters[cid].name
        self.beside(who, cid)

        def talking(p) -> None:
            p.pending_companion = cid
            p.last_offered_dialogue[cid] = [["勸他持重", "告辭"], ["真誠請教", "尋常寒暄"]]

        self.edit(who, talking)
        state = self.st(who)
        line = figures.line_of(state, self.c, jia)
        from tianxia import timetable

        nxt = timetable.next_event_on(state, self.c, line) if line else None
        eid = nxt.id if nxt else ""
        idx, bio = self.stage(state, cid)
        lines = world_now.prompt_lines(state, self.c, cid)
        day = self.day_now()
        emit(f"{tag} {who} 直接叫", {"game_day": day, "event": eid, "stage": idx, "bio": bio, "prompt_lines": lines})
        w0, c0 = self.books(eid)
        SENT.clear()
        MODEL["talk"] = {"stance": fig.stances[0].id}
        self.choose(who, "talk:0")
        MODEL["talk"] = None
        w1, c1 = self.books(eid)
        journal = [ln for e in self.chars.load(who).journal[:1] for ln in e.lines]  # 這一輪那一則
        heard_head = stances.HEARD.split("{stance}")[0].format(name=fig.name)
        lent = world_now.LENT.format(name=fig.name, where=world_now._region(self.c, line) or "眼前")
        emit(f"{tag} {who} 紀錄", {"heard": [ln for ln in journal if ln.startswith(heard_head)], "lent": lent in journal})
        rows = self.sent("talk")
        if not rows:
            self.fail(tag, f"{who} 跟 {cid} 說話沒有叫到模型")
        system = rows[-1][1]
        head, situ = self.slice_of(system, world_now.HEAD), self.slice_of(system, f"【{name}此時的處境】")
        emit(f"{tag} {who} 假模型記到的", {"head": head if head is not None else "沒有這一行",
                                         "situation": situ if situ is not None else "沒有這一行"})
        if world_now.on(self.c) and head is None:
            self.fail(tag, "人物知道天下事開著，送出去的提示卻沒有【天下此刻】")
        dw = {k: d for k in sorted(set(w0) | set(w1)) if (d := round(w1.get(k, 0.0) - w0.get(k, 0.0), 4))}
        dc = {k: d for k in sorted(set(c0) | set(c1)) if (d := round(c1.get(k, 0.0) - c0.get(k, 0.0), 4))}
        emit(f"{tag} {who} 兩本帳的變化", {"event": eid, "chapter_weights": dw, "beat_credit": dc})
        return dw, dc, lent in journal, situ, day

    def gates(self) -> bool:
        from tianxia import chapters
        from tianxia.features.companions import errands, letters, stances, world_now

        s = self.world.get_season()
        gates = {"world_now": world_now.on(self.c), "chapters": chapters.on(self.c, s), "stances": stances.on(self.c, s),
                 "errands": errands.on(self.c, s), "letters": letters.on(self.c)}
        emit("五道門", gates)
        if not self.formal:
            self.skip("人物知道天下事的五道門")
            return False
        shut = [k for k, v in gates.items() if not v]
        if shut:
            self.fail("五道門", f"{shut} 關著")
        return True

    def talk(self) -> None:
        """③【天下此刻】、分段處境與交談出力：四位官軍依序跟甲談；同一位同一天再說一句；黃巾、散人談；關 beat_names、關 world_now 各一格。"""
        if not self.gates():
            return
        jia = self.jia()
        weight = self.c.config.figure_life.world_now_weight
        _, a = self.line_next(jia)
        day0 = None
        for who in self.TALKERS:
            dw, dc, lent, _, day = self.talk_once(who, "③", jia)
            day0 = day if day0 is None else day0
            if dw != {"guan": weight} or dc != {f"guan|{who}": weight} or not lent:
                self.fail(f"③ {who}", f"帳沒有照記：{dw} {dc} LENT={lent}")
        dw, dc, lent, _, day = self.talk_once(self.TALKERS[0], "③ 同一天再說", jia)
        emit("③ 同一天再說之後的遊戲日", {"first": day0, "now": self.day_now()})
        if day != day0 or self.day_now() != day0:
            self.fail("③ 同一天再說", f"遊戲日換了：{day0} → {self.day_now()}")
        if dw or dc or lent:
            self.fail("③ 同一天再說", "又記了一筆")
        for who in (self.CALLEE, self.LONER):
            dw, dc, lent, _, _ = self.talk_once(who, "③ 不是這一軍", jia)
            if dw or dc or lent:
                self.fail(f"③ {who}", "不是這一軍卻記到帳")
        with self.tuned(self.c.config.figure_life, beat_names=False):
            dw, dc, lent, _, _ = self.talk_once(self.MUTE, "③ 關 beat_names", jia)
        if dw != {"guan": weight} or dc:
            self.fail("③ 關 beat_names", f"{dw} {dc}")
        cid = self.c.figures[jia].character
        with self.tuned(self.c.config.figure_life, world_now=False):
            dw, dc, lent, situ, _ = self.talk_once(self.BLIND, "③ 關 world_now", jia)
        want = f"【{self.c.characters[cid].name}此時的處境】{self.c.characters[cid].situation}"
        if dw or dc or lent or situ != want:
            self.fail("③ 關 world_now", f"{dw} {dc} LENT={lent} 處境那一行不是 situation")
        emit("talk 之後的步數", STEP[0])
        if a is None:
            self.fail("③", "甲線上沒有下一件")

    def half(self) -> None:
        if not self.formal:
            self.skip("前半的帳")
            return
        s = self.world.get_season()
        emit("前半停在這裡", {"week": self.week_now(), "game_day": self.day_now(), "step": STEP[0],
                              "chapter_weights": s.chapter_weights, "beat_credit": s.beat_credit,
                              "difang": [[x.week, x.region, x.affair, x.status] for x in s.difang.affairs] if s.difang else None})
        for who in (self.CALLEE, self.ORDERER):
            self.box(who, "前半停在這裡")
        if STEP[0] > 700:
            self.fail("前半", f"走了 {STEP[0]} 步，超過 700")

    # ── 後半 ──

    def credit(self) -> None:
        """④定 A（官軍贏）：公告以點名那一句結尾（前 beat_names_top 位，照記帳先後）。"""
        from tianxia import chapters

        if not self.formal:
            self.skip("大事點名")
            return
        jia = self.jia()
        _, a = self.line_next(jia)
        self.A = a.id
        emit("A", a.id)
        _, book = self.books(a.id)
        top = self.c.config.figure_life.beat_names_top
        want = chapters.CREDIT.format(side=self.side_name("guan"), names="、".join(self.TALKERS[:top]))
        text = self.settle(a.id, "guan")
        emit("④ 點名", {"book": book, "want": want, "ok": text.endswith(want)})
        if not text.endswith(want):
            self.fail("④ 點名", "公告沒有以點名那一句結尾")
        view = self.main(self.ORDERER)
        self.latest(self.ORDERER, view, "定 A")

    def quiet(self) -> None:
        """①′不來：A 定掉之後主角一那條線上的下一件 B 還遠在窗口外。"""
        from tianxia import figure_life

        if not self.formal:
            self.skip("點將信的窗口")
            return
        who = self.CALLEE
        figs = self.callee_figs()
        line, b = self.line_next(figs[0])
        self.B = b.id
        state = self.st(who)
        emit("①′ B", {"line": line, "event": b.id, "days": round(self.left(state, b), 2), "call_days": self.call_days,
                       "errands": [e.model_dump(mode="json") for e in state.player.errands],
                       "affinities": {self.c.figures[f].character: state.player.affinities.get(self.c.figures[f].character) for f in figs},
                       "where": {f: figure_life.where(state, self.c, self.c.figures[f].character) for f in figs}})
        before = self.calls(who)
        self.quota(who)
        self.main(who)
        self.box(who, "①′ 窗口外")
        if self.calls(who, b.id):
            self.fail("①′ 窗口外", "B 還在窗口外就來了點將信")
        self.no_call(who, "①′ 窗口外", before)

    def region_view(self, tag: str, check: bool) -> bool:
        """⑤：這一週的那一件、下一件有線的大事（照 timetable.json 的先後）、那條線上的大區（照週輪）、原本輪到的那一區、算不算得出差別。"""
        from tianxia import timetable
        from tianxia.features.difang import rules as drules

        main = self.main(self.ORDERER)  # 換週之後第一個同步開這一週的那一件
        s = self.world.get_season()
        week = self.week_now()
        front = next((e for e in timetable.events(s, self.c) if e.id not in s.timeline and e.front), None)
        lead = [r.id for r in self.c.map.regions if front is not None and r.front == front.front]
        if lead:
            lead = lead[week % len(lead):] + lead[:week % len(lead)]
        regions = [r.id for r in self.c.map.regions]
        season_no = int(self.chars.load(self.CALLEE).player.season_number or 0)
        start = drules.roll("地方大事輪", season_no).randrange(len(regions))
        rolled = regions[(start + week) % len(regions)]
        diff = bool(lead) and lead[0] != rolled
        a = s.difang.affairs[-1] if s.difang is not None and s.difang.affairs else None
        emit(f"⑤ {tag}", {"week": week, "next_lined": front.id if front else None, "lead": lead, "rolled": rolled, "diff": diff,
                          "affair": [a.week, a.region, a.affair] if a else None,
                          "main.difang": main.get("difang") if isinstance(main, dict) else None})
        if check:
            if a is None or a.week != week:
                self.fail(f"⑤ {tag}", "這一週沒有開出地方大事")
            if diff and a.region not in lead:
                self.fail(f"⑤ {tag}", f"跟著戰線開著，開出來的 {a.region} 不在 {lead}")
        return diff

    def wk1(self) -> None:
        """⑤第 1 週（關著開的，照原本的輪）；打開跟著戰線，照 timetable.json 的先後一路定掉下一件有線的大事，直到下一週那條線的大區不含原本輪到的那一區。"""
        from tianxia import timetable
        from tianxia.features.difang import rules as drules

        if not self.formal:
            self.skip("地方大事跟著戰線")
            return
        jia = self.jia()
        self.region_view("第 1 週（關著開的）", check=False)
        self.c.config.difang.follow_front = True  # 段尾在 wk3 放回（後半一路開著）
        cid = self.c.figures[jia].character
        note = self.chars.load(self.TALKERS[0]).player.stance_notes.get(jia)
        emit("撥到第 2 週之前", {"week": self.week_now(), "game_day": self.day_now(), "talk_day": note.day if note else None, "step": STEP[0]})
        if self.week_now() != 1 or note is None or note.day != self.day_now() or STEP[0] > 700:
            self.fail("撥到第 2 週之前", "不在第 1 週、遊戲日換了、或步數超過 700")
        regions = [r.id for r in self.c.map.regions]
        season_no = int(self.chars.load(self.CALLEE).player.season_number or 0)
        week = self.week_now() + 1
        rolled = regions[(drules.roll("地方大事輪", season_no).randrange(len(regions)) + week) % len(regions)]
        for _ in range(12):
            s = self.world.get_season()
            front = next((e for e in timetable.events(s, self.c) if e.id not in s.timeline and e.front), None)
            lead = [r.id for r in self.c.map.regions if front is not None and r.front == front.front]
            if front is None or rolled not in lead:
                break
            self.settle(front.id, "guan")
        emit("⑤ 第 2 週要輪到的", {"rolled": rolled, "cid": cid})

    def wk2(self) -> None:
        if not self.formal:
            self.skip("第 2 週")
            return
        self.to_week("撥到第 2 週週初")
        self.diff2 = self.region_view("第 2 週", check=True)

    def talk2(self) -> None:
        """④續：後兩位再各談一次（新的遊戲日，記在甲那條線上新的下一件 B），處境換到下一段；再把 B 以前別條線上有線的大事定掉。"""
        from tianxia import timetable
        from tianxia.features.companions import world_now

        if not self.formal:
            self.skip("第二次交談")
            return
        jia = self.jia()
        cid = self.c.figures[jia].character
        line, b = self.line_next(jia)
        weight = self.c.config.figure_life.world_now_weight
        stages = world_now._bios().get(cid, [])
        old = next((x["text"] for x in stages if x.get("until") == self.A), None)
        for who in self.TALKERS[2:]:
            dw, dc, lent, _, _ = self.talk_once(who, "④ 第二次", jia)
            idx, bio = self.stage(self.st(who), cid)
            if dw != {"guan": weight} or dc != {f"guan|{who}": weight} or not lent:
                self.fail(f"④ 第二次 {who}", f"沒有記在 {b.id}：{dw} {dc}")
            if old is not None and bio == old:
                self.fail(f"④ 第二次 {who}", "A 定了，處境還是那一段")
        s = self.world.get_season()
        later = [e for e in timetable.events(s, self.c) if e.id not in s.timeline and e.front and e.front != line
                 and timetable.when_in(s, self.c, e) < timetable.when_in(s, self.c, b)]
        emit("B 以前別條線上的", [e.id for e in later])
        for e in later:
            self.settle(e.id, "guan")

    def window(self) -> None:
        """①′來：撥到剛進 B 的窗口，主角一放額度同步，來一封 about 是 B 的點將信；再把 B 定成主角那一軍（官軍）輸的那一檔，公告後面沒有點名。"""
        from tianxia import calendar, chapters, figure_life, timetable
        from tianxia.calendar import DAY

        if not self.formal:
            self.skip("窗口")
            return
        who = self.CALLEE
        b = timetable.find(self.c, self.B)
        s = self.world.get_season()
        target = timetable.when_in(s, self.c, b) - self.call_days * DAY + 600
        week3 = calendar.week_start(self.week_now() + 1, self.c, s)
        emit("窗口在第 3 週之前", target < week3)
        if target >= week3:
            self.fail("窗口", "B 的窗口落在第 3 週換週之後")
        self.settle_due(target, "撥進 B 的窗口")
        self.to_time(target, "撥進 B 的窗口", who, exact=True)
        need = self.c.config.figure_life.letter_affinity
        figs = self.callee_figs() or []
        state = self.st(who)
        emit("撥過去之後", {self.c.figures[f].character: [state.player.affinities.get(self.c.figures[f].character),
                                                        figure_life.where(state, self.c, self.c.figures[f].character)] for f in figs})
        for f in figs:
            cc = self.c.figures[f].character
            if state.player.affinities.get(cc, 0) < need:
                self.edit(who, lambda p, cc=cc: p.affinities.update({cc: need}))
        self.quota(who)
        self.main(who)
        self.box(who, "①′ 窗口裡")
        if len(self.calls(who, b.id)) != 1:
            self.fail("①′ 窗口裡", f"沒有來一封 about 是 {b.id} 的點將信")
        text = self.settle(b.id, "huang")
        top = self.c.config.figure_life.beat_names_top
        bad = chapters.CREDIT.format(side=self.side_name("guan"), names="、".join(self.TALKERS[2:][:top]))
        emit("B 輸了：公告後面沒有官軍的點名", bad not in text)
        if bad in text:
            self.fail("定 B", "輸的那一方也點了名")

    def wk3(self) -> None:
        if not self.formal:
            self.skip("第 3 週")
            return
        try:
            self.to_week("撥到第 3 週週初")
            diff3 = self.region_view("第 3 週", check=True)
            emit("⑤ 兩次換週算得出差別", {"week2": self.diff2, "week3": diff3})
            if not (self.diff2 or diff3):
                self.fail("⑤", "兩次換週都算不出差別：局面沒擺對")
        finally:
            self.c.config.difang.follow_front = False

    def late(self) -> None:
        """②最後晚到的那一位：第 3 週換週之後才來，about 跟著換；再走一次鎖外重寫，印要求那一句。"""
        from tianxia.features.guide import opening

        if not opening.on(self.c, self.world.get_season()):
            self.skip("開局第一分鐘")
            return
        from tianxia import timetable

        s = self.world.get_season()
        front = next((e.front for e in timetable.events(s, self.c) if e.id not in s.timeline and e.front), None)
        want = next((t.name for t in self.c.scenario.trends if t.id == front), "")
        self.arrive(self.LATE_LAST)
        x = self.first_letter(self.LATE_LAST, "最後晚到的")
        emit("② 最後晚到的那一位：照 timetable.json 的先後現算的那一帶", want)
        if not x.about or x.about != want:
            self.fail("開局那封信（最後晚到）", f"about 沒有跟著換到 {want}：{x.about}")
        self.rewrite(self.LATE_LAST, "② 開局那封信")

    def season(self) -> None:
        """收季：季末公告以點名那一句結尾（後兩位各兩筆在前、再來第一位）；開下一季，兩本帳與地方大事重來。"""
        from tianxia import chapters, timetable

        self.do(ADMIN, "end_season")
        s = self.world.get_season()
        finale = next((e for e in timetable.events(s, self.c) if e.kind == "finale"), None)
        text = s.timeline[finale.id].text if finale is not None and finale.id in s.timeline else None
        top = self.c.config.figure_life.beat_names_top
        want = chapters.SEASON.format(names="、".join([*self.TALKERS[2:], self.TALKERS[0]][:top]))
        emit("季末", {"text": text, "want": want, "ok": bool(text) and text.endswith(want)})
        if self.formal and not (text and text.endswith(want)):
            self.fail("季末點名", "季末公告沒有以點名那一句結尾")
        self.do(ADMIN, "next_season")
        s = self.world.get_season()
        emit("換季之後兩本帳", {"beat_credit": s.beat_credit, "chapter_weights": s.chapter_weights,
                                "difang": s.difang.model_dump(mode="json") if s.difang is not None else None})
        if s.beat_credit or s.chapter_weights:
            self.fail("換季", "兩本帳沒有清掉")


# 改一個字（selftest）：點將信的固定句（letters.CALL_TEXT；軌裡比的是 import 進來的常數，改了不會撞讀回的 raise），week7 call 那一段抓到
register_track("clarion", ClarionScenario, (("tianxia/features/companions/letters.py",),
                                           ('帳前自有你一席。"', '帳前自有你一席！"')), "week7",
               covers=("admin", "battle", "bounties", "bout", "checkin", "codex", "companions", "difang", "explore", "faction",
                       "feast", "figure_acts", "gear", "guard", "guide", "jianghu", "legacy", "lunjian", "mall", "military",
                       "outlets", "peers", "seal", "smithy", "socialize", "sortie", "stamina_plays", "story", "tavern", "territory_acts",
                       "titles", "travel", "unfold", "yiwen", "zhuan", "zongmen"))
