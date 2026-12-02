"""same_behavior 一軌一檔：easel（這一檔登記 easel）。"""
from __future__ import annotations

import hashlib
import json
import random
import re

from sb.harness import ADMIN, CLOCK, emit, register_track
from sb.tracks.levee import Clocked
from sb.tracks.peers import PeersScenario

# ── 只換畫法的五包（Joy 2026-11-25～11-28：jianghu 新江湖頁、xiake 俠客頁重排、jianwen 見聞頁重排、tiepu 鐵匠鋪重排、wanbao 萬寶閣重排；
#    開關 Config.<包>.enabled，week7、season21 打開，測試內容關著）：工具批第 280 批 ──────────────

PACKS = ("jianghu", "xiake", "jianwen", "tiepu", "wanbao")


class EaselScenario(PeersScenario):
    """只換畫法的五包一軌（工具批第 280 批；--track easel，自己一個資料庫）。借 peers 一軌的小工具（hub）。班底的名字都是原創：
    白漱石（散人，趕路的那一位）、陸聽松（官軍）、葉鳴泉（新人，停在城門口）。
    每一個局面「讀頁」＝那一位 /api/main 的 jianghu、xiake、jianwen、tiepu、wanbao 五個鍵整份寫進輸出（jianghu 每次現算：眼前事件的小印、接管選單的那一格、
    趕路的墨條、走得到的地方步行要多久）。
    關著段（setup 先在記憶體裡把五個開關關掉）：五個鍵都沒有。開著段（記憶體裡打開，兩個行程都開）：閒著（散人、已投靠）、手上有事件（新人在城門口）。
    前半停在「白漱石照輿圖安排前往一處遠地、走在路上」（road 有、ways 沒有）。後半第一件事無條件重新登入：再讀（走了幾成）、管理者快轉一小時、走到再讀；
    陸聽松出陣（約戰關掉，打一場、有戰報）再讀；鐵匠鋪（act:smith：main.shop 與 tiepu）、萬寶閣（GET /api/mall）各讀；
    沒有同伴讀 xiake、照真的招募那幾步把一位人物直接記到名下、放進隊伍（roster._capped 的上限、world.try_recruit、roster._seed_starting_skills、team.add_to_team，
    同 scripts/webqa/stage_lib.py 的 mate；理由：親衛隊長蓋了章的季選單上沒有招募）再讀（有立繪的那幾位 faces）；
    五個開關各自關一次（其餘開著）讀同一位：那一個鍵沒有、別的四鍵與選單跟全開時一樣不一樣；最後 GET /static/<包>.js、<包>.css 十支（狀態、型別、去掉換行差的 sha256）
    與 / 那一頁載入了這五包的哪幾支。
    這一軌證明得了：五個鍵的內容（jianghu、xiake 是真的算出來的資料，jianwen、tiepu、wanbao 只有 {on}）與開關各自獨立、web 檔一個位元組不差；
    證明不了：瀏覽器真的畫出來的樣子（web 測試與走查守）、jianghu 的 take 每一種接管（感悟、同伴談話、宴席……各包自己的軌）。
    測試內容（test 設定）：沒有城門口的三選一、地圖沒有隔兩站以上的地方（白漱石不出發，照實印）、沒有劉備那幾位（mates 段照實印）。
    假人：五包的 status 對假人都回空的；第 284 批加最後一段 machines：一位假人（同 tourney、levee 的 make_bot）照伺服器叫 server.main_view，
    五個鍵只寫雜湊、標籤只寫名號（輸出裡分不出誰是假人）。"""

    RANGER, SOLDIER = "白漱石", "陸聽松"
    PLAYERS = {RANGER: None, SOLDIER: "guan"}
    NEWBIE = "葉鳴泉"
    PHASES_FIRST = ["setup", "seat", "closed", "open", "idle", "event", "half"]
    MACHINE = "臨帖叟"  # 第 284 批 machines 才建的角色（不加進 PLAYERS）
    PHASES_SECOND = ["resume", "road", "report", "shops", "mates", "offs", "web", "machines"]

    def switch(self, on: bool, only: str | None = None) -> None:
        for pack in PACKS:
            if only is None or pack == only:
                getattr(self.c.config, pack).enabled = on

    def setup(self) -> None:
        self.switch(False)
        super().setup()

    def page(self, who: str, tag: str) -> dict:
        main = self.main(who)
        got = {k: main.get(k) for k in PACKS} if isinstance(main, dict) else {}
        for k in PACKS:
            emit(f"{who} {tag}：main.{k}", got.get(k))
        return main if isinstance(main, dict) else {}

    # ── 前半 ──

    def seat(self) -> None:
        f = next((x for x in self.c.scenario.factions if x.id == "guan"), None)
        if f is not None and f.join_at:
            self.place(self.SOLDIER, f.join_at[0])
            self.choose(self.SOLDIER, "faction:guan")
            self.choose(self.SOLDIER, "faction:confirm")
            self.settle_choices(self.SOLDIER)
        for who in self.PLAYERS:
            self.place(who, self.hub())
        for who in (*self.PLAYERS, self.NEWBIE):
            self.main(who)

    def closed(self) -> None:
        for who in self.PLAYERS:
            self.page(who, "關著")

    def open(self) -> None:
        self.switch(True)

    def idle(self) -> None:
        for who in self.PLAYERS:
            self.page(who, "閒著")

    def event(self) -> None:
        main = self.page(self.NEWBIE, "手上有事件")
        emit(f"{self.NEWBIE} 待選的事件", sorted(i for i in self.ids(main) if i.startswith("choice:")))

    def far(self) -> str:
        from tianxia import atlas

        state = self.chars.load(self.RANGER)
        state.world = self.world.get_season()
        routes = {loc: r for loc, r in atlas.routes(state, self.c).items() if r.path and len(r.path) >= 2}
        return max(sorted(routes), key=lambda loc: routes[loc].minutes) if routes else ""

    def half(self) -> None:
        """前半停在這裡：白漱石照輿圖安排前往最遠的一處，走在路上。"""
        place = self.far()
        emit(f"{self.RANGER} 要去", place)
        if place:
            self.call(self.RANGER, "POST", "/api/travel", {"place": place, "mode": "walk"})
        self.page(self.RANGER, "在路上")

    # ── 後半 ──

    def resume(self) -> None:
        self.switch(True)
        self.login_all()

    def road(self) -> None:
        self.page(self.RANGER, "接著走")
        for _ in range(6):
            if self.chars.load(self.RANGER).player.journey is None:
                break
            self.do(ADMIN, "fast_forward", {"hours": 1})
            self.main(self.RANGER)
        emit(f"{self.RANGER} 到了", self.chars.load(self.RANGER).player.location)
        self.page(self.RANGER, "走到")

    def report(self) -> None:
        loc = "runan_wilds" if "runan_wilds" in self.c.locations else None
        self.place(self.SOLDIER, loc)
        self.set_duel(False)
        try:
            emit(f"{self.SOLDIER} 的 act:train", self.ids(self.main(self.SOLDIER)).get("act:train"))
            self.choose(self.SOLDIER, "act:train")
            self.settle_choices(self.SOLDIER)
        finally:
            self.set_duel(self.duel_default is not None)
        self.page(self.SOLDIER, "有戰報")

    def shops(self) -> None:
        who = self.SOLDIER
        self.place(who, self.hub())
        self.edit(who, lambda p: p.stats.__setitem__("silver", 2000))
        self.choose(who, "act:smith")
        main = self.page(who, "鐵匠鋪")
        emit(f"{who} 鐵匠鋪：main.shop 的鍵", sorted(main.get("shop") or {}) if isinstance(main.get("shop"), dict) else main.get("shop"))
        self.choose(who, "smith:back")
        self.call(who, "GET", "/api/mall")
        self.page(who, "萬寶閣")

    def mates(self) -> None:
        who = self.SOLDIER
        self.page(who, "沒有同伴")
        cid = next((c for c in ("liubei", "guanyu", "zhangfei") if c in self.c.characters), None)
        if cid is None:
            emit("這份內容沒有招得到的人物", None)
            return
        emit(f"{who} 選單上的招募", sorted(i for i in self.ids(self.main(who)) if i.startswith("act:recruit")))
        # 親衛隊長蓋了章的季（guard_on）不招募（選單上沒有 act:recruit），照真的招募那幾步直接記到他名下（第 284 批：同 roster.attempt_recruit、
        # scripts/webqa/stage_lib.py 的 mate——開關給的上限 roster._capped、內容裡的起手武學 roster._seed_starting_skills、team.add_to_team；不 import webqa）
        from tianxia import roster, team

        took = self.world.try_recruit(cid, who, **roster._capped(self.c))
        emit(f"{who} 招 {cid}", took)
        if took:
            roster._seed_starting_skills(self.world, cid, self.c.characters[cid])
            self.edit_state(who, lambda s: team.add_to_team(s, cid))
        emit(f"{who} 招到", self.world.get_companion(cid).owner)
        self.page(who, "有同伴")

    def offs(self) -> None:
        who = self.SOLDIER
        full = self.page(who, "全開")
        for pack in PACKS:
            self.switch(False, pack)
            try:
                main = self.page(who, f"{pack} 關著")
            finally:
                self.switch(True, pack)
            others = [k for k in PACKS if k != pack and main.get(k) != full.get(k)]
            emit(f"{pack} 關著：自己那一鍵沒有、其餘相同", {"gone": pack not in main, "diff": others,
                                                         "options_same": self.ids(main).keys() == self.ids(full).keys()})

    def web(self) -> None:
        self.begin()
        client = self.clients[self.SOLDIER]
        for pack in PACKS:
            for ext in ("js", "css"):
                r = client.get(f"/static/{pack}.{ext}")
                body = r.content.replace(b"\r\n", b"\n")
                emit(f"GET /static/{pack}.{ext}", [r.status_code, r.headers.get("content-type"), len(body), hashlib.sha256(body).hexdigest()])
        for off in (None, *PACKS):
            if off is not None:
                self.switch(False, off)
            try:
                html = client.get("/").text
            finally:
                if off is not None:
                    self.switch(True, off)
            emit(f"/ 載入的這五包（{off or '全開'}）", sorted(set(re.findall(r'/static/((?:' + "|".join(PACKS) + r')\.(?:js|css))', html))))

    def machines(self) -> None:
        """第 284 批：另一位角色臨帖叟（沒有帳號、直接建檔，同 tourney、levee 的 make_bot），開一份 Game 照伺服器叫 server.main_view，
        五個鍵整份只寫雜湊（標籤只寫名號，分不出是哪一種角色）。五包 status 的第一句問的那一格在這裡才走得到。"""
        from tianxia.engine import Game

        Clocked.make_bot(self, self.MACHINE, 71)
        self.begin()
        with self.world.action_lock():
            g = Game(self.c, self.chars.load(self.MACHINE), random.Random(0), self.world)  # 不存
            g.client = None
            g.sync(CLOCK[0])
            main = self.server.main_view(g)
        got = {k: main.get(k) for k in PACKS}
        emit(f"{self.MACHINE} 讀頁的雜湊", hashlib.sha256(json.dumps(got, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16])


# 改一個字（selftest）：行路清單只列走不到的地方（ways 換成沒有路的那幾處），season21 idle 那一段 main.jianghu 的 ways 抓到
register_track("easel", EaselScenario, (("tianxia/features/jianghu/view.py",), ("if r.path}", "if not r.path}")), "season21",
               covers=("admin", "battle", "bounties", "bout", "codex", "companions", "difang", "explore", "faction", "figure_acts",
                       "gear", "guard", "guide", "horses", "jianghu", "jianwen", "junyi", "looks", "mall", "map",
                       "military", "outlets", "seal", "sense", "smithy", "socialize", "sortie", "stamina_plays", "story", "support",
                       "tavern", "territory_acts", "tiepu", "travel", "unfold", "wanbao", "xiake", "yiwen", "zhuan", "zongmen"))
