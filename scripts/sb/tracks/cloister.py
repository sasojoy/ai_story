"""same_behavior 一軌一檔：cloister（這一檔登記 cloister）。"""
from __future__ import annotations

import contextlib
import hashlib
import json
import math

from sb.harness import ADMIN, emit, register_track
from sb.tracks.levee import Clocked

# ── zongmen 四門獨門玩法（Joy 2026-11-30 #349；week7、season21 #358 起五個小開關都開著、測試內容沒有門派）：工具批第 293 批 ──────────────

LULIN, BAIMA, SONGYANG, ACADEMY = "lulin", "baima", "songyang", "yingchuan_academy"
WILDS = "nanyang_wilds"  # 截殺要在城鎮以外（白馬寺、潁川書院是城鎮類），四門的截殺都擺到這裡


def _sha(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


def _thin(value):
    """分身（kit、kits 的每一份、劍靈 guard）只寫雜湊：整份太長，兩邊一樣就一樣。"""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if k in ("kit", "guard"):
                out[k] = _sha(v)
            elif k == "kits" and isinstance(v, dict):
                out[k] = {kk: _sha(vv) for kk, vv in v.items()}
            else:
                out[k] = _thin(v)
        return out
    if isinstance(value, list):
        return [_thin(v) for v in value]
    return value


class CloisterScenario(Clocked):
    """門派四門獨門玩法的一軌（工具批第 293 批；--track cloister，自己一個資料庫）。班底的名字都是原創（PM 11/04）。
    記憶體裡（兩個行程都設）：親衛隊長、地方大事、門派論劍關掉（撞見與報名會接管選單；各有自己的軌）。
    座位（seat）：寨裡三位（黑旗郎、綠蓑客、斷橋生）擺到青旗寨按 zongmen:join:lulin，寺裡兩位（拈花客、聽鐘客，陣營官軍）擺到白馬寺按 zongmen:join:baima，
    葬鋒客拜嵩陽劍廬，書院三位（青衿生、白衣生、素卷生）在潁川書院走 sect:yingchuan_join 的事件、照第一個選項拜入；叩關客、問鋒客不拜，迷津客、過路生是黃巾。
    陣營用 place 直接寫（截殺要兩邊不同陣營）。
    closed：記憶體裡把 lulin_on、academy_on 各關一次（段尾放回）：黑旗郎在寨裡看選單、打 zongmen_give；素卷生看選單。
    hall：寨裡三位的銀兩直接寫（6000、2500、400：一季玩出 5000 兩要幾百步），上繳 0、-5、1000、99999（超過身上＝全繳）、選單的 zongmen:give（一半）；
    三面旗插滿；分贓（上繳過的兩位按、沒繳過的斷橋生硬按）。度化起頭：拈花客在南陽荒野截殺迷津客按「點化」（勝負照 upper_hand 推到打贏，理由見那一支）。前半停在拈花客點化過一次（度化值 5、鐘聲那一句）的那一刻。
    後半第一件事無條件重新登入。temple：快轉過護身（快轉那幾個鐘頭度化值每天退，兩次點化湊不到 duhua_full：記憶體裡把 duhua_full 降成 duhua_spare＋1，段內放回），
    聽鐘客再點化一次，迷津客同步就入寺（受戒、選單上沒有叛出）；兩位寺裡的人同步領欠的賞（最後出手的一顆破境丹、另一位一份四階），聽鐘客打 zongmen_claim nope；
    拈花客不點化直接截殺過路生（破戒，卡上的小印）；迷津客受戒期間在白馬寺按還俗（選單上沒有，擋掉）、快轉過受戒之後還俗回散人。
    hall2：黑旗郎上供白馬寺（度化過人的兩位各欠一顆丹，同步領）、叩關客攻寨（三場照種子，season21 一勝、擋回）、斷橋生交錢下山、綠蓑客硬闖下山（叛徒），
    黑旗郎在荒野截殺綠蓑客兩次（清理門戶：不受冷卻與護身、兩次各一份四階；回話裡沒有清理門戶那一句，見 report），回寨裡挑素材（路由與選單各一次）。
    academy（第二段）：叩關客先擺成新手（joined_at 直接寫），白衣生看他的卡只有褒的那幾顆；青衿生看同門白衣生的卡只有貶的、硬按褒（擋）；
    青衿生在卡上評問鋒客「見利忘義」（之後卡上灰「今天發過議了」），白衣生走路由 zongmen_second、素卷生走選單 zongmen:second: 附議 → 上榜；
    問鋒客同步（名望 -20、名號那一行清議）、在書院按 zongmen:debate:（season21 落敗、week7 大勝）；青衿生同步領；三位 zongmen:petition 湊滿，
    叩關客到寨外看攻寨；青衿生（官軍）在荒野截殺過路生 → 有辱斯文（卡上品評灰、路由附議擋、名號小印）。
    official：黑旗郎（官軍）到潁川書院（城鎮類才有懸賞榜）揭一張官軍的打探單（直接寫進季上的榜）：確認句帶門規、通官、一半賞銀進公庫，回寨看選單。
    closed2：baima_on 關時拈花客看迷津客的卡沒有「點化」；traitor_on 開與關時硬闖下山的確認句（兩次一樣，見 report）。
    tomb：葬鋒客手上直接寫一把中品兵器；tomb.window_open 拿季長×一天當季末，比真的收季（calendar.nominal_end）晚（印差幾秒：season21 561723、
    week7 43323），season21 整個窗口落在收季之後：記憶體裡把 tomb_days 拉長那一段差距（段內放回），快轉到真的季末前 tomb_days 天；
    問鋒客發切磋、葬鋒客婉拒（怯戰：葬劍灰）；快轉過怯戰、葬劍；問鋒客沒帖按問劍（不在選單）、買帖、問劍（season21 僵持、week7 險勝帶走下品）、
    今天問過灰；songyang_on 關時兩人的選單。
    season：收季、開下一季，還沒挑的四階與門派身分照帶；gone：過路生先同步過換季，再在身上直接寫拿掉的門派 nanhua（玩家已經拜不到，只能寫存檔；
    換季那一下 on_season_start 照帶時不認得的門派直接不帶、不寫紀錄，所以要先過換季），同步之後回散人、紀錄寫「南華觀閉門謝客」。
    tomb2：換季之後先同步再擺到劍廬：劍塚照留（劍沒被取走的 season21 問鋒客看得到買帖、灰的；week7 葬鋒客的欠的那一份換季照帶）。
    machines：一位新建的角色直接建檔拜進青旗寨、帶 2000 兩，印眼前的 zongmen: 選項的分數、挑法、輪到自己一步。
    test 設定：測試內容沒有這四門，每一段印「沒有這四門」就回，兩邊一樣是空的。
    這一軌還走不到的：試劍撿殘頁（spar_win 要對方是別門的親傳，武譜是空的）、受戒期間換季回原門派（上供之後寨裡的人七天度化不到）、
    清議的 verdict_until 跨季；season21 攻寨三場擋回、拿不到公庫（week7 照種子連破、拿走一成）。"""

    L1, L2, L3 = "黑旗郎", "綠蓑客", "斷橋生"
    M1, M2 = "拈花客", "聽鐘客"
    T1, T2 = "迷津客", "過路生"
    S1, ASKER = "葬鋒客", "問鋒客"
    A1, A2, A3 = "青衿生", "白衣生", "素卷生"
    OUTSIDER = "叩關客"
    BOT = "嘯林客"
    PLAYERS = {L1: None, L2: None, L3: None, M1: None, M2: None, T1: None, T2: None, S1: None, ASKER: None,
               A1: None, A2: None, A3: None, OUTSIDER: None}
    NEWBIE = "山門客"
    PHASES_FIRST = ["setup", "seat", "closed", "hall", "half"]
    PHASES_SECOND = ["resume", "temple", "hall2", "academy", "official", "closed2", "tomb", "season", "tomb2", "gone", "machines"]
    SWORD = "鏽鐔劍"
    OFFICIAL_BILL = "cq_official"

    def tune(self) -> None:
        cfg = self.c.config
        cfg.guard.enabled = False
        cfg.difang.enabled = False
        cfg.lunjian.enabled = False

    def setup(self) -> None:
        self.tune()
        super().setup()

    def resume(self) -> None:
        self.tune()
        self.login_all()

    def phase_end(self, name: str) -> None:
        super().phase_end(name)
        self.book(f"段落 {name}")

    # ── 小工具 ──

    def ready(self) -> bool:
        ok = all(s in self.c.sects for s in (LULIN, BAIMA, SONGYANG, ACADEMY)) and self.c.config.zongmen.enabled
        if not ok:
            emit("沒有這四門", None)
        return ok

    def book(self, tag: str) -> None:
        try:
            lf = self.world.read().sect_life
        except (AttributeError, NotImplementedError):
            lf = None
        emit(f"{tag} sect_life", _thin(lf.model_dump(mode="json")) if lf is not None else None)

    def bag(self, who: str, tag: str) -> None:
        p = self.chars.load(who).player
        emit(f"{who} {tag}：門派與身上那一份", {"sect": p.sect, "zongmen": p.zongmen.model_dump(mode="json") if p.zongmen else None,
                                          "silver": p.stats.get("silver"), "legend_items": p.legend_items})

    def look(self, who: str, tag: str):
        main = self.main(who)
        main = main if isinstance(main, dict) else {}
        opts = {i: [o.get("label"), o.get("enabled"), o.get("note")] for i, o in self.ids(main).items() if i.startswith(("zongmen:", "sect:"))}
        emit(f"{who} {tag}：選單上的門派選項", opts)
        emit(f"{who} {tag}：main.zongmen", main.get("zongmen"))
        return main

    def give(self, who: str, amount) -> None:
        """上繳（/api/do/zongmen_give）：回話只在回應的 message（不寫江湖紀錄），寫那一句。"""
        data = self.do(who, "zongmen_give", {"amount": amount})
        emit(f"{who} 上繳 {amount} 的回話", data.get("message") if isinstance(data, dict) else data)

    @contextlib.contextmanager
    def upper_hand(self):
        """這一下截殺照寫好的打贏：encounter.resolve_encounter 的判定平移加大（同 base.winning 換 team.fight 的 tier）。
        理由：寺裡的人點化、破戒都要打贏才走得到（raid_win），照種子擲兩邊一樣但多半是平手；威力、亂數照算，只有勝負被推到打贏那一邊。"""
        from tianxia import encounter

        real = encounter.resolve_encounter

        def rigged(our_power, difficulty, rng, shift=0.0, mods=None):
            return real(our_power, difficulty, rng, shift=shift + 1.0e6, mods=mods)

        encounter.resolve_encounter = rigged
        try:
            yield
        finally:
            encounter.resolve_encounter = real

    def claim(self, who: str, mid: str) -> None:
        data = self.do(who, "zongmen_claim", {"id": mid})
        emit(f"{who} 挑素材 {mid} 的回話", data.get("message") if isinstance(data, dict) else data)

    def card(self, who: str, name: str) -> None:
        _, data = self.call(who, "GET", f"/api/peer?name={name}")
        emit(f"{who} 看 {name} 的卡", data)

    def peer(self, who: str, name: str, action: str, arg: str = "") -> None:
        _, data = self.call(who, "POST", "/api/peer/act", {"name": name, "action": action, "arg": arg})
        emit(f"{who} 對 {name} 按 {action}:{arg}", data.get("message") if isinstance(data, dict) else data)

    def forward(self, seconds: float, tag: str) -> None:
        hours = max(1, int(math.ceil(seconds / 3600.0)) + 1)
        self.do(ADMIN, "fast_forward", {"hours": hours})
        emit(f"快轉 {tag}", hours)

    def zdays(self, n: float) -> float:
        from tianxia.core import zongmen_base

        return float(zongmen_base.days(self.c, self.world.get_season(), n))

    # ── 段落 ──

    def seat(self) -> None:
        if not self.ready():
            return
        for sid, people, side in ((LULIN, (self.L1, self.L2, self.L3), "keep"), (BAIMA, (self.M1, self.M2), "guan"), (SONGYANG, (self.S1,), "keep")):
            for who in people:
                self.place(who, self.c.sects[sid].location, side)
                self.press(who, f"zongmen:join:{sid}")
        for who in (self.A1, self.A2, self.A3):
            self.place(who, self.c.sects[ACADEMY].location)
            self.press(who, "sect:yingchuan_join")
            self.settle_choices(who)
        for who in (self.T1, self.T2):
            self.place(who, WILDS, "huang")
        emit("各人的門派", {who: self.chars.load(who).player.sect for who in self.PLAYERS})

    def closed(self) -> None:
        if not self.ready():
            return
        z = self.c.config.zongmen
        z.lulin_on = False
        try:
            self.look(self.L1, "青旗寨關著")
            self.give(self.L1, 100)
        finally:
            z.lulin_on = True
        z.academy_on = False
        try:
            self.look(self.A3, "書院關著")
        finally:
            z.academy_on = True

    def hall(self) -> None:
        if not self.ready():
            return
        for who, silver in ((self.L1, 6000), (self.L2, 2500), (self.L3, 400)):
            self.place(who, self.c.sects[LULIN].location)
            self.edit(who, lambda p, s=silver: p.stats.update({"silver": s}))
        self.look(self.L1, "上繳之前")
        self.give(self.L1, 0)
        self.give(self.L1, -5)
        self.give(self.L1, 1000)
        self.give(self.L2, 99999)
        self.press(self.L1, "zongmen:give")
        for who in (self.L1, self.L2, self.L3):
            self.look(who, "三面旗之後")
        for who in (self.L1, self.L2, self.L3):
            self.press(who, "zongmen:share")
        self.bag(self.L1, "分贓之後")
        for who in (self.M1, self.M2, self.T1):
            self.place(who, WILDS)
        self.card(self.M1, self.T1)
        with self.upper_hand():
            self.peer(self.M1, self.T1, "raid", "spare")
        self.look(self.T1, "被點化一次")

    def half(self) -> None:
        """前半停在這裡：迷津客身上一筆度化值（拈花客點化過一次），還沒入寺。"""
        if not self.ready():
            return
        self.bag(self.T1, "前半最後")

    def temple(self) -> None:
        if not self.ready():
            return
        self.forward(float(self.c.config.raid.shield_seconds), "過護身")
        for who in (self.M2, self.T1):
            self.place(who, WILDS)
        z = self.c.config.zongmen
        full = z.duhua_full
        z.duhua_full = float(z.duhua_spare) + 1.0  # 理由見 temple 的說明：快轉過護身那幾個鐘頭度化值已經退了一點，兩次點化湊不到 10
        try:
            with self.upper_hand():
                self.peer(self.M2, self.T1, "raid", "spare")
            self.look(self.T1, "第二次點化之後")
        finally:
            z.duhua_full = full
        self.bag(self.T1, "入寺之後")
        for who in (self.M1, self.M2):
            self.look(who, "領賞")
            self.bag(who, "領賞之後")
        mats = [i for i in self.ids(self.main(self.M2)) if i.startswith("zongmen:claim:")]
        self.claim(self.M2, "nope")
        if mats:
            self.press(self.M2, mats[0])
        self.place(self.M1, WILDS)
        self.place(self.T2, WILDS)
        with self.upper_hand():
            self.peer(self.M1, self.T2, "raid", "")
        self.bag(self.M1, "不點化之後")
        self.card(self.T2, self.M1)
        self.place(self.T1, self.c.sects[BAIMA].location)
        self.look(self.T1, "受戒期間")
        self.press(self.T1, "zongmen:return")
        self.forward(self.zdays(float(self.c.config.zongmen.ordain_days)), "過受戒")
        self.look(self.T1, "受戒期滿")
        self.press(self.T1, "zongmen:return")
        self.bag(self.T1, "還俗之後")

    def hall2(self) -> None:
        if not self.ready():
            return
        hall = self.c.sects[LULIN].location
        for who in (self.L1, self.L2, self.L3, self.OUTSIDER):
            self.place(who, hall)
        self.press(self.L1, "zongmen:tribute")
        for who in (self.M1, self.M2):
            self.bag(who, "上供之前")
            self.main(who)
            self.bag(who, "上供之後同步")
        self.look(self.OUTSIDER, "寨外")
        self.press(self.OUTSIDER, "zongmen:siege")
        self.bag(self.OUTSIDER, "攻寨之後")
        self.look(self.L3, "下山之前")
        self.press(self.L3, f"zongmen:leavepay:{LULIN}")
        self.press(self.L2, f"zongmen:leave:{LULIN}")
        self.bag(self.L2, "硬闖之後")
        for who in (self.L1, self.L2):
            self.place(who, WILDS)
        self.card(self.L1, self.L2)
        self.peer(self.L1, self.L2, "raid", "")
        self.place(self.L1, WILDS)
        self.peer(self.L1, self.L2, "raid", "")
        self.bag(self.L1, "清理門戶之後")
        self.place(self.L1, hall)
        mats = [i for i in self.ids(self.main(self.L1)) if i.startswith("zongmen:claim:")]
        if mats:
            self.claim(self.L1, mats[-1].rpartition(":")[2])
            self.press(self.L1, mats[0])
        self.bag(self.L1, "挑過素材")
        self.card(self.OUTSIDER, self.L2)

    def first_id(self, who: str, prefix: str) -> str:
        """選單上第一顆 prefix 開頭的選項 id（沒有就是 prefix 本身：按下去引擎擋掉，兩邊一樣）。"""
        hits = [i for i in self.ids(self.main(who)) if i.startswith(prefix)]
        emit(f"{who} 選單上 {prefix} 開頭的", hits)
        return hits[0] if hits else prefix

    def academy(self) -> None:
        if not self.ready():
            return
        school = self.c.sects[ACADEMY].location
        for who, side in ((self.A1, "guan"), (self.A2, "keep"), (self.A3, "keep"), (self.ASKER, "keep"), (self.OUTSIDER, "keep")):
            self.place(who, school, side)
        self.edit(self.OUTSIDER, lambda p: setattr(p, "joined_at", self.world.get_season().time))  # 新手期：從加入那一刻算（理由見計畫）
        self.card(self.A2, self.OUTSIDER)  # 新手：只有褒的那幾顆
        self.card(self.A1, self.A2)  # 同門：只有貶的那幾顆
        self.peer(self.A1, self.A2, "qingyi", "仁義可風")  # 同門互褒：擋
        self.card(self.A1, self.ASKER)
        self.peer(self.A1, self.ASKER, "qingyi", "見利忘義")
        self.card(self.A1, self.ASKER)  # 今天發過議了
        self.book("發議之後")
        sid = self.first_id(self.A2, "zongmen:second:")
        data = self.do(self.A2, "zongmen_second", {"id": sid.rpartition(":")[2]})
        emit(f"{self.A2} 附議（路由）的回話", data.get("message") if isinstance(data, dict) else data)
        self.look(self.A3, "附議之前")
        self.press(self.A3, self.first_id(self.A3, "zongmen:second:"))
        self.book("上榜之後")
        self.main(self.ASKER)
        self.bag(self.ASKER, "上榜之後同步")
        self.card(self.A2, self.ASKER)  # 名號那一行的清議
        self.look(self.ASKER, "書院裡")
        self.press(self.ASKER, self.first_id(self.ASKER, "zongmen:debate:"))
        self.bag(self.ASKER, "來辯之後")
        self.look(self.ASKER, "辯過之後")
        self.main(self.A1)
        self.bag(self.A1, "來辯之後同步")
        for who in (self.A1, self.A2, self.A3):
            self.look(who, "上書之前")
            self.press(who, "zongmen:petition")
        self.book("上書之後")
        hall = self.c.sects[LULIN].location
        self.place(self.OUTSIDER, hall)
        self.look(self.OUTSIDER, "上書湊滿之後寨外")
        # 有辱斯文：素卷生（官軍）在荒野截殺過路生（黃巾）
        for who in (self.A1, self.T2):
            self.place(who, WILDS)
        self.peer(self.A1, self.T2, "raid", "")
        self.bag(self.A1, "截殺之後")
        self.place(self.A1, school)
        self.card(self.A1, self.ASKER)
        data = self.do(self.A1, "zongmen_second", {"id": "1"})
        emit(f"{self.A1} 有辱斯文時附議的回話", data.get("message") if isinstance(data, dict) else data)
        self.card(self.A3, self.A1)  # 名號那一行的小印

    def official(self) -> None:
        """通官：黑旗郎（官軍）到潁川書院（城鎮類才有懸賞榜；青旗寨沒有）揭一張官府那一邊的單（單直接寫進季上的榜，理由見計畫），
        公庫多一半賞銀；回寨裡看選單（三面旗的好處沒有他的份）。"""
        if not self.ready():
            return
        from tianxia.state import Bounty

        hall = self.c.sects[LULIN].location
        self.place(self.L1, self.c.sects[ACADEMY].location, "guan")
        far = self.world.get_season().time + 30 * 86400.0
        bill = Bounty(id=self.OFFICIAL_BILL, kind="scout", faction="guan", week=1, expires=far, silver=600, deeds=1, quota=2, location=WILDS)

        def fn(s) -> None:
            s.bounties[:] = [b for b in s.bounties if b.id != bill.id] + [bill]

        self.world.mutate_season(fn)
        self.book("揭單之前")
        main = self.choose(self.L1, "act:bounties")
        row = self.ids(main).get(f"bounty:take:{self.OFFICIAL_BILL}")
        emit(f"{self.L1} 榜上那一張", [row.get("label"), row.get("enabled"), row.get("confirm")] if row else None)
        self.press(self.L1, f"bounty:take:{self.OFFICIAL_BILL}")
        self.choose(self.L1, "bounty:back")
        self.bag(self.L1, "通官之後")
        self.book("通官之後")
        self.place(self.L1, hall)
        self.look(self.L1, "通官之後")
        self.card(self.OUTSIDER, self.L1)

    def closed2(self) -> None:
        """小開關各關一次（段尾放回）：baima_on 關時卡上沒有點化；traitor_on 關時硬闖下山的確認句；songyang_on 在 tomb 那一段關。"""
        if not self.ready():
            return
        z = self.c.config.zongmen
        for who in (self.M1, self.T1):
            self.place(who, WILDS)
        self.card(self.M1, self.T1)
        baima, traitor = z.baima_on, z.traitor_on
        z.baima_on = False
        try:
            self.card(self.M1, self.T1)
        finally:
            z.baima_on = baima
        hall = self.c.sects[LULIN].location
        self.place(self.L1, hall)
        for on in (True, False):
            z.traitor_on = on
            try:
                row = self.ids(self.main(self.L1)).get(f"zongmen:leave:{LULIN}")
                emit(f"traitor_on={on} {self.L1} 硬闖下山那一顆", [row.get("label"), row.get("confirm")] if row else None)
            finally:
                z.traitor_on = traitor

    def tomb_ends(self) -> tuple[float, float]:
        """（tomb.window_open 當季末的那一刻, 這一季真的收季的那一刻 calendar.nominal_end）。"""
        from tianxia import calendar
        from tianxia import rules as game_rules
        from tianxia.world_state import season_length_days

        w = self.world.get_season()
        return season_length_days(w, self.c) * game_rules.day_seconds(self.c, w), calendar.nominal_end(self.c, w)

    def tomb(self) -> None:
        """劍塚：葬鋒客手上一把中品兵器直接寫（理由見計畫）；窗口外看選單；tomb.window_open 拿季長×一天當季末、比真的收季（照開季錨點的
        calendar.nominal_end）晚，這一軌的時鐘下窗口整段落在收季之後（印兩者差幾秒，見 report）：記憶體裡把 tomb_days 拉長那一段差距
        （段內放回），快轉到真的季末前 tomb_days 天；問鋒客發切磋、葬鋒客婉拒（怯戰）；過了怯戰葬劍；問鋒客沒帖按問劍（擋）、買帖、
        問劍兩次（第二次今天問過）。songyang_on 關一次看選單。"""
        if not self.ready():
            return
        z = self.c.config.zongmen
        days = z.tomb_days
        formula, nominal = self.tomb_ends()
        emit("季末：window_open 算的減真的收季（世界秒）", formula - nominal)
        z.tomb_days = float(days) + max(0.0, formula - nominal) / self.zdays(1.0)
        try:
            self.tomb_steps(nominal - self.zdays(float(days)))
        finally:
            z.tomb_days = days

    def tomb_steps(self, start: float) -> None:
        from tianxia import weapons
        from tianxia.models import WEAPON_KINDS

        cell = self.c.sects[SONGYANG].location
        for who in (self.S1, self.ASKER):
            self.place(who, cell)
        with self.world.action_lock():
            state = self.chars.load(self.S1)
            state.player.weapon = weapons.new_weapon(state, name=self.SWORD, kind=WEAPON_KINDS[0], attribute="剛", tier=1, quality="中品")
            self.chars.save(state)
        self.edit(self.ASKER, lambda p: p.stats.update({"silver": 600}))
        self.look(self.S1, "窗口之前")
        self.forward(start - float(self.world.get_season().time), "到季末葬劍的那幾天")
        for who in (self.S1, self.ASKER):
            self.place(who, cell)
        self.look(self.S1, "窗口裡")
        self.peer(self.ASKER, self.S1, "spar", "invite")
        self.press(self.S1, self.first_id(self.S1, "invite:no:"))
        self.look(self.S1, "怯戰之後")
        self.card(self.ASKER, self.S1)
        self.forward(self.zdays(float(self.c.config.zongmen.coward_days)), "過怯戰")
        for who in (self.S1, self.ASKER):
            self.place(who, cell)
        self.look(self.S1, "怯戰過後")
        self.press(self.S1, "zongmen:bury")
        self.bag(self.S1, "葬劍之後")
        self.book("葬劍之後")
        self.look(self.ASKER, "沒帖")
        self.press(self.ASKER, "zongmen:ask:1")
        self.press(self.ASKER, "zongmen:ticket")
        self.look(self.ASKER, "買了帖")
        self.press(self.ASKER, self.first_id(self.ASKER, "zongmen:ask:"))
        self.bag(self.ASKER, "問劍之後")
        for who in (self.S1, self.ASKER):
            p = self.chars.load(who).player
            emit(f"{who} 手上與庫裡的兵器", [[w.name, w.quality, w.tempers] for w in [p.weapon, *p.rack] if w is not None and w.slot == "weapon"])
        self.look(self.ASKER, "問過劍")
        self.book("問劍之後")
        z = self.c.config.zongmen
        on = z.songyang_on
        z.songyang_on = False
        try:
            self.look(self.S1, "劍廬關著")
            self.look(self.ASKER, "劍廬關著")
        finally:
            z.songyang_on = on

    def tomb2(self) -> None:
        """換季之後：劍塚照留；葬鋒客同步領欠的賞（劍被取走的話）；問鋒客再到劍廬看。"""
        if not self.ready():
            return
        self.book("換季之後的劍塚")
        cell = self.c.sects[SONGYANG].location
        for who in (self.S1, self.ASKER):
            self.main(who)  # 先過換季那一下（開季把人送回起點），再擺到劍廬
            self.place(who, cell)
        self.bag(self.S1, "新的一季")
        self.look(self.S1, "新的一季")
        self.look(self.ASKER, "新的一季")

    def season(self) -> None:
        if not self.ready():
            return
        self.do(ADMIN, "end_season")
        self.do(ADMIN, "next_season")
        self.book("開下一季之後")
        for who in (self.L1, self.M2, self.T1):
            self.main(who)
            self.bag(who, "新的一季")

    def gone(self) -> None:
        if not self.ready():
            return
        self.main(self.T2)  # 先過換季那一下（on_season_start 照帶門派時不認得的門派直接不帶、不寫紀錄），再寫拿掉的門派
        self.edit(self.T2, lambda p: setattr(p, "sect", "nanhua"))
        self.main(self.T2)
        emit("過路生 江湖紀錄最上面三則", [[e.title, *e.lines] for e in self.chars.load(self.T2).journal[:3]])
        self.look(self.T2, "拿掉的門派")
        self.bag(self.T2, "同步之後")

    def machines(self) -> None:
        if not self.ready():
            return
        loc = self.c.sects[LULIN].location

        def setup(p) -> None:
            p.location, p.journey = loc, None
            p.visited.add(loc)
            p.sect = LULIN
            p.stats["silver"] = 2000
        self.make_bot(self.BOT, 93, setup)
        self.bot_turn(self.BOT, "zongmen:")
        self.book("輪到之後")


# 改一個字（selftest）：上繳多記一兩進公庫，season21 hall 那一段第一筆上繳的公庫數抓到
register_track("cloister", CloisterScenario, (("tianxia/features/zongmen/life.py",), ("        life.hall.silver += amount", "        life.hall.silver += amount + 1")),
               "season21",
               covers=("admin", "battle", "bounties", "bout", "checkin", "codex", "companions", "craft", "cultivation", "explore",
                       "faction", "feast", "figure_acts", "gear", "guard", "guide", "hire", "horses", "jianghu", "jieyi",
                       "legacy", "looks", "mall", "military", "outlets", "peers", "seal", "sense", "smithy", "socialize",
                       "sortie", "stamina_plays", "story", "tavern", "territory_acts", "titles", "travel", "unfold", "yiwen", "zhuan",
                       "zongmen"))
