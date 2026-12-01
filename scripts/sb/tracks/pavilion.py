"""same_behavior 一軌一檔：pavilion（這一檔登記 pavilion）。"""
from __future__ import annotations

import dataclasses
import hashlib

from sb.harness import ADMIN, emit, register_track
from sb.tracks.zhuan import ZhuanScenario

# ── lingyan（凌煙閣，Joy 2026-11-26 #311、#313；開關 Config.lingyan.enabled，week7、season21 打開，測試內容關著）：工具批第 280 批 ──────────────

BACK = ('<a href="/">‹ 回江湖</a>', '<a href="/">入江湖，爭此一席 ›</a>')  # 登入讀與沒登入讀本來就差的那一顆（hall_html.page 的 back）


class PavilionScenario(ZhuanScenario):
    """凌煙閣的一軌（工具批第 280 批；--track pavilion，自己一個資料庫）。借 zhuan 一軌的小工具（zwrite 寫傳時背景執行緒當場跑完、share 換成照步數的固定代碼、edit_state）。
    班底的名字都是原創：韓照影（官軍，論功）、蘇折枝（散人，擂台、善名）、祁望川（散人，名望）、閣外客（新人，只有惡名）。
    每一次「讀閣」：韓照影 /api/main 的 lingyan 鍵；登入的 client 與一個新的沒登入 client 各 GET /lingyan（狀態、長度、整頁 sha256；
    兩份把登入差的那一顆〔回江湖／入江湖，爭此一席〕換成同一個記號之後相同不相同）；hall.hall 讀同一個世界算出來的卷（每一格的名號、印、評曰、第幾次上閣）與季在不在跑。
    關著段（setup 先在記憶體裡把開關關掉）：main 沒有 lingyan、/lingyan 兩種都 404。開著段（記憶體裡打開，兩個行程都開）：季在跑、閣是空的。
    擺事蹟：韓照影投靠、貢獻直接擺到排得上論功（理由：同 zhuan 一軌 seed，一兩次出陣攢不到 min_contribution，出陣的勝負要擲骰）；蘇折枝在起點上擂台報名（排第一）、
    擂台那一格照 arena_rules.note_result 記成贏過一場（勝場、連勝、最長連勝一起；理由：一場要好幾回合的出招與擲骰，bout 一軌守；收季只排打過的人）；名望、善名、惡名經 renown.gain 直接記（探索給不給要擲骰）。
    收季：第 1 卷（擂台天下第一、論功第一、名人、善人、惡人、武學榜第一）。前半停在「收了季、韓照影的傳寫好（模型擋著，規則版）還沒公開」。
    後半第一件事無條件重新登入：韓照影公開分享（那一格多評曰與「讀列傳」的連結）→ 開下一季（第 1 卷不變）→ 祁望川再記名望、收第二季（第 2 卷在前、第 1 卷照舊、
    第二次上閣的那幾格；韓照影換季後是散人〔陣營跟季走〕，第二季沒有論功）→ 開關關掉再讀一次（404）、打開。
    這一軌走不到的：絕學首成（要練成絕學，arts 一軌守）、決戰首功（要開打一場決戰，battle 一軌守）、宗師榜第一（季末那一行有沒有照實印）；
    四勝利關著的季的論功（測試內容 test 設定：沒有陣營，照實印）；真的擂台對打（bout 一軌守）；
    「天下第一門」那一格（要收了季的論劍榜第一：tourney 一軌換季之後那一段讀 hall.hall 與 /lingyan 守，第 284 批）；
    hall._boards 同一張榜第二行的去重（`m["label"] in seen`：江湖史的榜單行只有 world.end_season 收季時一張榜寫一行，
    同一季收第二次在開頭 `if w.ended` 就回了，經公開路由擺不出同一季同一張榜兩行；包的 test_lingyan.py 也沒有一條測它，第 284 批量過）。
    假人：跟真人一樣排、一樣上閣（看不出來），這一軌沒有假人段；包的 test_lingyan.py 守。"""

    MERIT, ARENA, FAME = "韓照影", "蘇折枝", "祁望川"
    PLAYERS = {MERIT: "guan", ARENA: None, FAME: None}
    NEWBIE = "閣外客"
    PHASES_FIRST = ["setup", "seat", "closed", "open", "deeds", "close1", "half"]
    PHASES_SECOND = ["resume", "share_bio", "season2", "close2", "after"]

    def switch(self, on: bool) -> None:
        self.c.config.lingyan.enabled = on

    def setup(self) -> None:
        self.switch(False)
        super().setup()

    def hall(self, tag: str) -> None:
        from tianxia.features.lingyan import hall

        main = self.main(self.MERIT)
        emit(f"讀閣 {tag}：main.lingyan", main.get("lingyan") if isinstance(main, dict) else None)
        self.begin()
        inside = self.clients[self.MERIT].get("/lingyan")
        self.begin()
        outside = self.TestClient(self.server.app).get("/lingyan")
        pages = []
        for who, r in (("登入", inside), ("沒登入", outside)):
            text = r.text
            emit(f"讀閣 {tag}：{who} GET /lingyan", {"status": r.status_code, "len": len(text), "sha": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                                                   "back": [b in text for b in BACK]})
            for b in BACK:
                text = text.replace(b, "<back>")
            pages.append(text)
        emit(f"讀閣 {tag}：去掉那一顆之後相同", pages[0] == pages[1])
        scrolls, live = hall.hall(self.world, self.c)
        emit(f"讀閣 {tag}：卷", {"live": live, "scrolls": [dataclasses.asdict(s) for s in scrolls]})

    def chronicle(self, tag: str) -> None:
        """收季寫進江湖史的那幾行（凌煙閣讀的來源）：這一季的、照時間。"""
        n = self.world.get_season_number()
        rows = dict(self.world.chronicle_before(n + 1)).get(n, [])
        emit(f"{tag}：江湖史", [r.text for r in sorted(rows, key=lambda r: r.time)])

    def hub(self) -> str:
        return self.c.scenario.start_location

    # ── 前半 ──

    def seat(self) -> None:
        sides = {f.id: f for f in self.c.scenario.factions}
        f = sides.get("guan")
        self.place(self.MERIT, f.join_at[0] if f is not None and f.join_at else self.hub())
        if f is not None and f.join_at:
            self.choose(self.MERIT, "faction:guan")
            self.choose(self.MERIT, "faction:confirm")
            self.settle_choices(self.MERIT)
        for who in (self.ARENA, self.FAME):
            self.place(who, self.hub())
        for who in self.PLAYERS:
            self.main(who)

    def closed(self) -> None:
        self.hall("關著")

    def open(self) -> None:
        self.switch(True)
        self.hall("打開、季在跑")

    def deeds(self) -> None:
        self.edit_state(self.MERIT, lambda s: setattr(s.player, "contrib", 80))
        self.place(self.ARENA, self.hub())
        emit(f"{self.ARENA} 的擂台入口", self.ids(self.main(self.ARENA)).get("act:arena"))
        self.choose(self.ARENA, "act:arena")
        self.choose(self.ARENA, "arena:join")
        self.choose(self.ARENA, "arena:back")
        for _ in range(2):
            self.place(self.FAME, None)
            if "act:explore" in self.ids(self.main(self.FAME)):
                self.choose(self.FAME, "act:explore")
                self.settle_choices(self.FAME)
        self.renown()
        self.hall("擺了事蹟、季在跑")

    def renown(self) -> None:
        """名望、善名、惡名直接記（renown.gain，同事件給的那一條；理由：探索撞到哪一則事件給不給名望要擲骰）；擂台那一格照 arena_rules.note_result 記成贏了一場
        （勝場、連勝、最長連勝一起，第 284 批；理由：擂台一場要好幾回合的出招與擲骰，bout 一軌守；收季只排打過至少一場的人）。"""
        from tianxia import renown

        for who, key, n in ((self.FAME, "fame", 40), (self.ARENA, "good", 20), (self.NEWBIE, "evil", 20)):
            self.edit_state(who, lambda s, key=key, n=n: renown.gain(s, self.c, key, n))

        def fn(w) -> None:
            from tianxia.features.bout import arena_rules

            for e in w.arena.values():
                arena_rules.note_result(e, 1.0)  # 第 284 批：照真打贏一場記（wins、streak、best_streak 一起；bouts 是 wins＋losses＋draws）
        self.world.mutate_season(fn)
        p = {who: self.chars.load(who).player for who in (self.FAME, self.ARENA, self.NEWBIE)}
        emit("名望、善名、惡名", {who: [x.stats.get(k, 0) for k in ("fame", "good", "evil")] for who, x in p.items()})
        emit("擂台名冊", {k: [v.name, v.place, v.wins, v.bouts] for k, v in sorted(self.world.get_season().arena.items())})

    def close1(self) -> None:
        self.do(ADMIN, "end_season")
        for who in self.PLAYERS:
            self.main(who)
        emit("收季之後的名次", {k: [v.rank, v.tier] for k, v in sorted(self.world.get_season().final_tiers.items())})
        emit("收季之後的擂台", {k: [v.name, v.place, v.wins] for k, v in sorted(self.world.get_season().arena.items())})
        self.chronicle("第一季")
        self.hall("第一季收了")

    def half(self) -> None:
        """前半停在這裡：收了季、韓照影的傳寫好了（模型擋著，規則版），還沒公開。"""
        self.write(self.MERIT, "寫成")
        self.hall("傳寫好、還沒公開")

    # ── 後半 ──

    def resume(self) -> None:
        self.switch(True)
        self.login_all()

    def share_bio(self) -> None:
        self.share(self.MERIT, True, "公開")
        self.hall("公開之後")

    def season2(self) -> None:
        self.do(ADMIN, "next_season")
        for who in self.PLAYERS:
            self.main(who)
        self.hall("開了第二季")

    def close2(self) -> None:
        self.edit_state(self.MERIT, lambda s: setattr(s.player, "contrib", 80))
        for _ in range(2):
            self.place(self.FAME, None)
            if "act:explore" in self.ids(self.main(self.FAME)):
                self.choose(self.FAME, "act:explore")
                self.settle_choices(self.FAME)
        self.edit_state(self.FAME, lambda s: __import__("tianxia.renown", fromlist=["gain"]).gain(s, self.c, "fame", 40))
        self.do(ADMIN, "end_season")
        for who in self.PLAYERS:
            self.main(who)
        emit("第二季收季之後的名次", {k: [v.rank, v.tier] for k, v in sorted(self.world.get_season().final_tiers.items())})
        emit("第二季韓照影的陣營與貢獻", [self.chars.load(self.MERIT).player.faction, self.chars.load(self.MERIT).player.contrib])
        self.chronicle("第二季")
        self.hall("第二季收了")

    def after(self) -> None:
        self.switch(False)
        self.hall("關掉")
        self.switch(True)
        self.hall("再打開")


# 改一個字（selftest）：擂主不上閣（季末第一名的那一格換成第二名的），season21 close1 那一段蘇折枝的那一格抓到
register_track("pavilion", PavilionScenario, (("tianxia/features/lingyan/hall.py",), ("        if entry.place == 1:", "        if entry.place == 2:")), "season21",
               covers=("admin", "battle", "bounties", "bout", "codex", "companions", "cultivation", "explore", "faction", "figure_acts",
                       "gear", "guard", "guide", "heroines", "horses", "jianghu", "legacy", "lingyan", "looks", "lunjian",
                       "mall", "military", "outlets", "peers", "seal", "sense", "smithy", "socialize", "sortie", "stamina_plays",
                       "story", "tavern", "titles", "travel", "unfold", "yiwen", "zhuan", "zongmen"))
