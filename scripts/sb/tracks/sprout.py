"""same_behavior 一軌一檔：sprout（這一檔登記 sprout）。"""
from __future__ import annotations

from sb.harness import ADMIN, emit, register_track
from sb.tracks.peers import PeersScenario

# ── unfold（慢慢長出來，Joy 2026-11-25、#318；開關 Config.unfold.enabled，week7、season21 打開，測試內容關著）：工具批第 280 批 ──────────────

ROUTES = (("/api/unfold/seen", {"keys": ["tab:map"]}), ("/api/unfold/card", {}), ("/api/unfold/lead", {"stop": True}))


class SproutScenario(PeersScenario):
    """慢慢長出來的一軌（工具批第 280 批；--track sprout，自己一個資料庫）。借 peers 一軌的小工具（edit_state、hub）。班底的名字都是原創。
    setup 先在記憶體裡把 Config.unfold.enabled 關掉再開帳號：青蕪（新角色）建好不按略過教學、停在城門口；石硯舟、柏簷生按過略過教學、選過路（開關打開以前就在的舊角色）。
    關著段：三位的 main.unfold 與存檔那一格（沒有）、三條路由各打一次（404）、沒登入的人打 /api/unfold/seen（401：先問帳號再問開關）。
    開著段（記憶體裡打開，兩個行程都開）：三位各讀一次 /api/main（青蕪拿新的一本、hide 全在；兩位舊角色拿 old 那一本）；
    青蕪選路（choice:0）→ 探索 → 鐵匠鋪買一把劍，每一步印 hide 少了哪幾格、fresh 與小事卡。
    前半停在「青蕪身上有一件開著的託付、還沒交，見面禮還沒到」（season21、week7 選路之後身上沒有託付：照 companions 一軌直接開一件信）。後半第一件事無條件重新登入：交差（errand:deliver）→ 見面禮那一張 →
    錢包餘額與最後一筆帳 → /api/unfold/card {}（改天＝收下，入帳）→ 再打一次（不再入帳）；/api/unfold/seen 滅 fresh 前兩格；
    石硯舟站到一座還沒拜過的山門口：舊角色那一本出「門派」那一張 → {go: true} 帶著做第一步 → /api/unfold/lead {stop: true}；柏簷生什麼卡都沒有；收季、開下一季：三位的本子照帶。
    這一軌走不到的（測試內容 test 設定沒有城門口的三選一：青蕪拿到的是 old 那一本，照實印）：
    改天之後隔 later_hours 再出一次（cards.close 的 later，包的 test_unfold.py 守）；帶著做的每一步（lead 的 report：寄信、讀結局、翻圖鑑，web 那一側回報，包的測試守）；
    煉製、自創、輿圖以外要問世界的那幾格（tab:craft 要兩個合得起來的意境）；瀏覽器真的藏分頁（web/unfold.js，網頁測試與走查守）。
    假人：不開本（_look 第一行、status 都先問 bot），包的 test_unfold.py 守；這一軌沒有假人段。"""

    FRESH, OLD, OTHER = "青蕪", "石硯舟", "柏簷生"
    PLAYERS = {OLD: None, OTHER: None}
    NEWBIE = FRESH
    PHASES_FIRST = ["setup", "seat", "closed", "open", "grow", "half"]
    PHASES_SECOND = ["resume", "gift", "seen", "lead", "season"]

    def switch(self, on: bool) -> None:
        self.c.config.unfold.enabled = on

    def setup(self) -> None:
        self.switch(False)  # 舊角色：開關打開以前就存在
        super().setup()

    def book(self, who: str, tag: str) -> dict | None:
        """main.unfold 整份、存檔那一本；回 main.unfold。"""
        main = self.main(who)
        got = main.get("unfold") if isinstance(main, dict) else None
        emit(f"{who} {tag}：main.unfold", got)
        b = self.chars.load(who).player.unfold
        emit(f"{who} {tag}：存檔", b.model_dump(mode="json") if b is not None else None)
        return got

    def hide_of(self, who: str, tag: str, before: list | None) -> list:
        got = self.book(who, tag) or {}
        hide = list(got.get("hide") or [])
        emit(f"{who} {tag}：hide 少了", None if before is None else [k for k in before if k not in hide])
        return hide

    def wallet(self, who: str, tag: str) -> None:
        from tianxia.characters import name_key
        from tianxia.wallet import Wallet

        w = Wallet(self.world.db)
        rows = w.ledger(name_key(who))
        emit(f"{who} {tag}：錢包", {"balance": w.balance(name_key(who)), "n": len(rows),
                                    "last": [rows[0].delta, rows[0].reason, rows[0].ref, rows[0].coin] if rows else None})

    def errand(self, who: str):
        p = self.chars.load(who).player
        return next((e for e in reversed(p.errands) if e.status == "open"), None)

    # ── 段落 ──

    def seat(self) -> None:
        for who in self.PLAYERS:
            self.place(who, self.hub())
        for who in (self.FRESH, *self.PLAYERS):
            self.main(who)

    def closed(self) -> None:
        for who in (self.FRESH, *self.PLAYERS):
            self.book(who, "關著")
        for url, body in ROUTES:
            self.call(self.FRESH, "POST", url, body)
        self.anon_post("/api/unfold/seen", {"keys": []})

    def anon_post(self, url: str, body: dict) -> None:
        self.begin()
        r = self.TestClient(self.server.app).post(url, json=body)
        emit(f"沒登入 POST {url} {r.status_code}", r.text[:200])

    def open(self) -> None:
        self.switch(True)
        for who in (self.FRESH, *self.PLAYERS):
            self.book(who, "打開")

    def grow(self) -> None:
        hide = self.hide_of(self.FRESH, "長之前", None)
        ids = self.ids(self.main(self.FRESH))
        emit(f"{self.FRESH} 城門口的選項", sorted(i for i in ids if i.startswith("choice:")))
        if "choice:0" in ids:
            self.choose(self.FRESH, "choice:0")
        hide = self.hide_of(self.FRESH, "選了路", hide)
        self.place(self.FRESH, None)
        if "act:explore" in self.ids(self.main(self.FRESH)):
            self.choose(self.FRESH, "act:explore")
            self.settle_choices(self.FRESH)
        hide = self.hide_of(self.FRESH, "探索一次", hide)
        self.edit(self.FRESH, lambda p: p.stats.__setitem__("silver", 2000))
        self.choose(self.FRESH, "act:smith")
        self.choose(self.FRESH, "smith:buy:劍")
        self.choose(self.FRESH, "smith:back")
        self.hide_of(self.FRESH, "買了一把劍", hide)

    def half(self) -> None:
        """前半停在這裡：身上一件開著的託付還沒交（開局那封信附的；沒有就照 companions 一軌直接開一件信，理由：託付的來路擲骰）。"""
        e = self.errand(self.FRESH)
        if e is None:
            from tianxia.features.companions import errands

            pick = next(((fid, d.id) for fid, f in sorted(self.c.figures.items()) for d in f.errands if d.kind == "letter"), None)
            emit(f"{self.FRESH} 身上沒有託付，直接開一件", pick)
            if pick is not None:
                self.edit_state(self.FRESH, lambda s: errands.give(s, self.c, *pick))
            e = self.errand(self.FRESH)
        emit(f"{self.FRESH} 前半停在這裡：託付", None if e is None else [e.id, e.kind, e.target, e.status])
        self.wallet(self.FRESH, "前半停在這裡")
        self.book(self.FRESH, "前半停在這裡")

    def resume(self) -> None:
        self.switch(True)
        self.login_all()

    def gift(self) -> None:
        e = self.errand(self.FRESH)
        if e is not None:
            self.place(self.FRESH, e.target)
            verb = {"letter": "deliver", "scout": "scout"}.get(e.kind, "deliver")
            self.choose(self.FRESH, f"errand:{verb}:{e.id}")
            self.settle_choices(self.FRESH)
        p = self.chars.load(self.FRESH).player
        emit(f"{self.FRESH} 交差之後的託付", [[x.id, x.status] for x in p.errands])
        got = self.book(self.FRESH, "交差之後") or {}
        emit(f"{self.FRESH} 這一張卡", got.get("card"))
        self.wallet(self.FRESH, "收下之前")
        self.call(self.FRESH, "POST", "/api/unfold/card", {})
        self.wallet(self.FRESH, "收下之後")
        self.call(self.FRESH, "POST", "/api/unfold/card", {})
        self.wallet(self.FRESH, "再按一次")
        self.book(self.FRESH, "收下之後")

    def seen(self) -> None:
        got = self.book(self.FRESH, "滅紅點之前") or {}
        keys = list(got.get("fresh") or [])[:2]
        self.call(self.FRESH, "POST", "/api/unfold/seen", {"keys": keys})
        self.book(self.FRESH, "滅紅點之後")

    def lead(self) -> None:
        """石硯舟走到一座門派的山門口（還沒拜過）：舊角色那一本出「門派」那一張小事卡 → 按鈕開始帶著做 → 帶到一半不帶了。柏簷生原地，什麼卡都沒有。"""
        gate = next((s.location for s in sorted(self.c.sects.values(), key=lambda s: s.id)
                     if s.switch == "zongmen" and self.c.sect_open(s.id)), None) if self.c.config.zongmen.enabled else None
        emit("山門口", gate)
        if gate is not None:
            self.place(self.OLD, gate)
        for who in self.PLAYERS:
            got = self.book(who, "舊角色那一本") or {}
            if got.get("card"):
                self.call(who, "POST", "/api/unfold/card", {"go": True})
                self.book(who, "帶著做")
                self.call(who, "POST", "/api/unfold/lead", {"stop": True})
                self.book(who, "帶著做停下")

    def season(self) -> None:
        before = {who: self.chars.load(who).player.unfold for who in (self.FRESH, *self.PLAYERS)}
        self.do(ADMIN, "end_season")
        self.main(self.FRESH)
        self.do(ADMIN, "next_season")
        for who in (self.FRESH, *self.PLAYERS):
            self.book(who, "下一季")
            after = self.chars.load(who).player.unfold
            b = before[who]
            emit(f"{who} 換季前後 grown、old 一樣", None if b is None or after is None else [b.grown == after.grown, b.old == after.old])


# 改一個字（selftest）：見面禮在交差之前就出（第一件託付還開著就送），season21 half 那一段青蕪的小事卡抓到
register_track("sprout", SproutScenario, (("tianxia/features/unfold/cards.py",), ('if e.status == "done"), None)', 'if e.status != "done"), None)')),
               "season21", covers=("admin", "battle", "bounties", "bout", "codex", "companions", "cultivation", "difang", "explore", "faction",
                                   "figure_acts", "gear", "guard", "guide", "heroines", "horses", "legacy", "lunjian", "mall", "military",
                                   "outlets", "peers", "seal", "sense", "smithy", "socialize", "sortie", "stamina_plays", "story", "tavern",
                                   "travel", "unfold", "yiwen", "zhuan", "zongmen"))
