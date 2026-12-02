"""same_behavior 一軌一檔：strongbox（這一檔登記 strongbox）。"""
from __future__ import annotations

import contextlib
import hashlib
import json
from pathlib import Path

from sb.base import Scenario
from sb.harness import ADMIN, STEP, db_text, emit, register_track

# ── topup（儲值，Joy 2026-12-01 #348、12-02 #368：接 Xsolla；week7、season21 topup.enabled 開著、sandbox 預設 true）：工具批第 294 批、第 300 批 ──────

# 假金鑰（照包的測試那一組假值）：只寫進這一軌自己暫存夾裡的檔，KEY_FILE 只在 wired() 裡指到它
FAKE_KEYS = {"merchant_id": 100001, "project_id": 200002, "api_key": "api-key-for-sb", "webhook_secret": "webhook-secret-for-sb"}
NO_PACK = {"id": "pnone", "amt": 1, "coins": 1, "bonus": 0}  # 儲值關著（全是 404）時湊數用，不會真的開成單


class StrongboxScenario(Scenario):
    """儲值一軌（工具批第 294 批；第 300 批面額改成從設定讀；--track strongbox，自己一個資料庫）。班底的名字都是原創（PM 11/04）。全部經公開路由：
    GET /api/topup、POST /api/topup/order、GET /api/topup/order/<單號>、POST /topup/xsolla（webhook，不用登入；自己組原始位元組、自己簽章、帶
    Authorization 標頭送）、/api/main 的 topup、/api/mall 的 coins、管理者 /api/admin/mall 的帳。

    面額不寫死（第 300 批）：每次用到從設定的面額表讀（rules.packs，不靠金鑰），照 amt 由小到大挑角色：「最小」「第二小」「第三小」
    「第一個有加贈的」；通知裡的金額、少一塊錢的金額、讀回來要多幾個元寶都從挑到的那一種算。輸出的標籤寫挑到的 id，面額表改了輸出跟著變。
    儲值開著而面額少於三種或沒有任何一種有加贈：raise（這一軌守不到該守的事，不靜靜跳過）。

    絕不連外、絕不讀真的金鑰：__init__ 第一件事把 topup 的 keys.KEY_FILE 指到暫存夾裡不存在的檔、xsolla._post_json 換成一律丟錯的保底、
    rules.new_order_no 換成用步號組的 TQ<步號>（前後半步號連續，不撞主鍵）；前半、後半、整段每個行程都經過，run 收尾放回。
    假金鑰檔與「換 token 成了／失敗」只在 wired() 裡（每一段用到才進、段尾放回）。每一段結束另寫小檔 <db>-topup.sqlite 的段落雜湊（檔不在寫「不在」）。

    前半：switch 記憶體關 topup.enabled、再關 mall.enabled：三條 /api/topup* 與 webhook 都 404、/api/main 的 topup 那一格；
    nokey 沒有金鑰：GET 的 ready 與 packs、開單那一句（第二小）、簽對的 webhook 也 400；shop 有金鑰、測試模式：面額、一般帳號開單被擋、
    沒這種面額、管理者開第二小成了（讀回 created）、有加贈的那一種開兩張：一張開單前調 bonus_coin 成跟預設相反的那一種（開完放回）、一張照預設（從設定讀，現在是 paid）；換 token 的 body 摘要；
    tokenfail 換 token 失敗（最小）：單記 failed、不算掛著的單（open_orders_max 調成掛著的＋1，連三張失敗都不擋）；
    hook 簽章錯、user_validation（在、沒這個編號、亂寫）、金額少一塊錢、沒這張單、別人的單、第二小那張付款入帳（讀回 paid 與元寶）、同一則重送、
    加贈兩張（幣別都從設定讀，一張 paid、一張 gift）：記 gift 的那張本金入 paid、加贈入 gift；記 paid 的那張本金與加贈都入 paid（餘額多本金＋加贈），兩張都讀回帳上 topup:<單號>:bonus 那一列的幣別；
    不認得的種類、壞 JSON、/api/mall 的兩種各剩、帳上 topup 那幾列（ref、coin、delta、note）、看別人的單；
    refund 第二小那張付過的單退款（只記單、元寶不扣）、最小的一張還沒付先退款再付款（照入，同審查）、退過的單再付款；
    live 正式模式（sandbox 記憶體關掉）：一般帳號開最小成了（讀回 created）、測試付款（dry_run、order.mode sandbox）不入正式單、正式付款入帳（讀回）；
    half 停在寫到一半：管理者一張第三小的測試單開了沒付、銀櫃翁一張第二小的正式單開了沒付。
    後半（新程式）：resume 無條件重新登入、付管理者前半那張（讀回）、匯通生前半入過帳的那一則重送（不重複）；
    quota 掛著的單（最小）到上限（open_orders_max 2）被擋、過了 open_hours 再開成了；rename 銀櫃翁買易名帖改成通寶郎、付改名前開的正式單（讀回入在新名號）。
    開單成功、入帳成功讀回來對，沒成就 raise（只在 rules.on 時查）。開關關著的設定（test：商城關著）同一串照打，全是 404。
    走不到的：退款扣回元寶（包還沒做，Joy 列在下一批）；面額表最大的那幾種（只挑到第一個有加贈的為止）。
    這一包只有殼的路由、沒有選項，假人碰不到，沒有假人那一輪。"""

    A, B, C = "匯通生", "票號娘", "銀櫃翁"
    RENAMED = "通寶郎"
    PLAYERS = {A: None, B: None, C: None}
    NEWBIE = "錢莊客"
    PHASES_FIRST = ["setup", "switch", "nokey", "shop", "tokenfail", "hook", "refund", "live", "half"]
    PHASES_SECOND = ["resume", "quota", "rename"]

    def __init__(self, root: Path, profile: str, db: Path):
        super().__init__(root, profile, db)
        from tianxia.features.topup import keys as keyfile
        from tianxia.features.topup import rules, xsolla

        self.keyfile, self.rules, self.xsolla = keyfile, rules, xsolla
        self.real = (keyfile.KEY_FILE, xsolla._post_json, rules.new_order_no)
        keyfile.KEY_FILE = db.with_name(f"{db.stem}-strongbox-nokey.json")  # 保底：不存在的檔＝沒有金鑰
        self.key_path = db.with_name(f"{db.stem}-strongbox-keys.json")
        self.key_path.write_text(json.dumps({"xsolla": FAKE_KEYS}), encoding="utf-8")  # 每個行程自己重寫，不靠快照
        xsolla._post_json = self._blocked
        rules.new_order_no = lambda now: f"TQ{STEP[0]}"
        self.sent: list[dict] = []
        self.nos: dict[str, str] = {}  # 前半同一個行程裡開的單號（shop 開、hook 與 refund 付）：同一種面額有好幾張時不靠 pick 猜

    def run(self, *args, **kwargs) -> None:
        try:
            super().run(*args, **kwargs)
        finally:
            self.keyfile.KEY_FILE, self.xsolla._post_json, self.rules.new_order_no = self.real

    def _blocked(self, url, body, auth):
        raise self.xsolla.XsollaError("strongbox: no network")

    def _ok(self, url, body, auth):
        self.sent.append(body)
        return {"token": f"tok{STEP[0]}"}

    def _down(self, url, body, auth):
        raise self.xsolla.XsollaError("strongbox: token refused")

    @contextlib.contextmanager
    def wired(self, *, keys: bool = True, token: str = "ok", mall: bool | None = None, **topup):
        """這一段的記憶體換法：keys 給了 KEY_FILE 指假金鑰檔；token ok／down 換 _post_json；mall、topup 的那幾格（enabled、sandbox、
        open_orders_max、bonus_coin）照給的換。段尾（或 with 結束）全部放回。"""
        cfg_t, cfg_m = self.c.config.topup, self.c.config.mall
        saved = (self.keyfile.KEY_FILE, self.xsolla._post_json, {k: getattr(cfg_t, k) for k in topup}, cfg_m.enabled)
        try:
            if keys:
                self.keyfile.KEY_FILE = self.key_path
            self.xsolla._post_json = self._ok if token == "ok" else self._down
            for k, v in topup.items():
                setattr(cfg_t, k, v)
            if mall is not None:
                cfg_m.enabled = mall
            yield
        finally:
            self.keyfile.KEY_FILE, self.xsolla._post_json = saved[0], saved[1]
            for k, v in saved[2].items():
                setattr(cfg_t, k, v)
            cfg_m.enabled = saved[3]

    # ── 面額（第 300 批：從設定讀，不寫死） ──

    def tier(self, role: str) -> dict:
        """照角色挑一種面額：small 最小、mid 第二小、large 第三小（照 amt，同價照 id）、bonus 第一個有加贈的（同一個順序）。
        面額表是設定的那一份（rules.packs 讀 config.topup.packs，不靠金鑰）。儲值開著而少於三種、或沒有任何一種有加贈：raise；
        關著（全是 404）拿得到的照挑，缺的用湊數的 pnone。"""
        got = sorted(self.rules.packs(self.c), key=lambda p: (int(p["amt"]), p["id"]))
        bonus = next((p for p in got if int(p.get("bonus") or 0) > 0), None)
        if (len(got) < 3 or bonus is None) and self.on():
            raise RuntimeError(f"strongbox 面額：這一軌要至少三種面額、而且至少一種有加贈，才挑得出最小、第二小、第三小與有加贈的那一種"
                               f"（現在的面額表 {[[p['id'], p['amt'], p.get('bonus', 0)] for p in got]}）")
        roles = {"small": got[0] if got else None, "mid": got[1] if len(got) > 1 else None,
                 "large": got[2] if len(got) > 2 else None, "bonus": bonus}
        return roles[role] or NO_PACK

    def pid(self, role: str) -> str:
        return self.tier(role)["id"]

    def amt(self, role: str) -> int:
        return int(self.tier(role)["amt"])

    def coins(self, role: str) -> int:
        return int(self.tier(role)["coins"])

    # ── 加贈的幣別（第 300 批修正：預設從設定讀，對照的那一張記另一種） ──

    def default_coin(self) -> str:
        """設定的加贈幣別（config.topup.bonus_coin；wired() 沒調它時）。"""
        return self.c.config.topup.bonus_coin

    def flip_coin(self) -> str:
        """跟預設相反的那一種：對照的那一張開單前調成它，預設改了兩張照樣一張 paid、一張 gift。"""
        return "gift" if self.default_coin() == "paid" else "paid"

    def bonus_want(self, coin: str) -> dict[str, int]:
        """有加贈的那一種付款入帳要多幾個元寶：加贈記 gift 時本金入 paid、加贈入 gift；記 paid 時本金與加贈都入 paid。"""
        b = self.tier("bonus")
        if coin == "gift":
            return {"paid": int(b["coins"]), "gift": int(b["bonus"])}
        return {"paid": int(b["coins"]) + int(b["bonus"])}

    # ── 小工具 ──

    def side(self) -> Path:
        return self.db.with_name(f"{self.db.stem}-topup.sqlite")

    def phase_end(self, name: str) -> None:
        super().phase_end(name)
        path = self.side()
        emit(f"段落 {name} 儲值小檔", hashlib.sha256(db_text(path).encode("utf-8")).hexdigest() if path.is_file() else "不在")

    def on(self) -> bool:
        return self.rules.on(self.c)

    def aid(self, who: str) -> int | None:
        from tianxia.accounts import AccountStore

        return AccountStore(self.world.db).account_id(self.login_of(who))

    def paid_of(self, name: str) -> dict:
        from tianxia.characters import name_key
        from tianxia.wallet import Wallet

        return Wallet(self.world.db).balances(name_key(name))

    def orders_of(self, who: str) -> list[dict]:
        from tianxia.features.topup.store import OrderStore

        aid = self.aid(who)
        if aid is None or not self.side().is_file():
            return []
        return OrderStore(self.side()).of_account(aid, 50)

    def one(self, no: str) -> dict | None:
        from tianxia.features.topup.store import OrderStore

        return OrderStore(self.side()).get(no) if self.side().is_file() else None

    def pick(self, who: str, pack: str, state: str) -> str:
        """這個人那一種面額、那個狀態最新的一張單號（後半接前半用：單號由步號組，從小檔讀回來）；沒有回一個不存在的單號。"""
        got = [o for o in self.orders_of(who) if o["pack"] == pack and o["state"] == state]
        return got[0]["order_no"] if got else "TQnone"

    def page(self, who: str):
        return self.call(who, "GET", "/api/topup")

    def order(self, who: str, pack: str):
        return self.call(who, "POST", "/api/topup/order", {"pack": pack})

    def status(self, who: str, no: str):
        return self.call(who, "GET", f"/api/topup/order/{no}")

    def opened(self, who: str, pack: str, tag: str) -> str:
        """開單、讀回來對（開關開著時一定要成：回單號與付款頁、小檔那張是 created），沒成就 raise。回單號（關著回 TQnone）。"""
        code, data = self.order(who, pack)
        if not self.on():
            return "TQnone"
        no = data.get("order_no") if isinstance(data, dict) else None
        got = self.one(no) if no else None
        if code != 200 or not (isinstance(data, dict) and data.get("url")) or got is None or got["state"] != "created":
            raise RuntimeError(f"strongbox {tag}：{who} 開 {pack} 的單沒成（{code}，{data}，小檔 {got}）")
        return no

    def main_topup(self, who: str, tag: str) -> None:
        """/api/main 只寫 topup 那一格（整份太長）。"""
        self.begin()
        r = self.clients[who].get("/api/main")
        try:
            data = r.json()
        except Exception:  # noqa: BLE001
            data = None
        main = data.get("main", data) if isinstance(data, dict) else None
        emit(f"{who} {tag} /api/main 的 topup {r.status_code}",
             ["topup" in main, main.get("topup")] if isinstance(main, dict) else None)

    def note(self, no: str, who: str | None, amt, *, kind: str = "payment", dry_run: int = 1, tx: int = 7001, **extra) -> dict:
        """照 Xsolla 的格式組一則付款通知（同包的測試 _paid）。who 給了 user.id 寫他的帳號編號 a<n>。"""
        aid = self.aid(who) if who else None
        return {"notification_type": kind, "settings": {"project_id": FAKE_KEYS["project_id"], "merchant_id": FAKE_KEYS["merchant_id"]},
                "purchase": {"checkout": {"currency": "TWD", "amount": amt}}, "user": {"id": f"a{aid}" if aid is not None else "a0"},
                "transaction": {"id": tx, "external_id": no, "payment_method_name": "Visa", "dry_run": dry_run}, **extra}

    def send_hook(self, tag: str, note, *, sign: str | None = None, raw: bytes | None = None):
        """webhook：自己組原始位元組、照假金鑰的 webhook_secret 簽、同行程的 TestClient 帶 Authorization 標頭送（self.call 只送 json=，帶不了標頭）。"""
        self.begin()
        body = raw if raw is not None else json.dumps(note, ensure_ascii=False).encode("utf-8")
        sig = sign if sign is not None else self.xsolla.signature(body, FAKE_KEYS["webhook_secret"])
        r = self.TestClient(self.server.app).post("/topup/xsolla", content=body,
                                                  headers={"Authorization": f"Signature {sig}", "Content-Type": "application/json"})
        emit(f"webhook {tag} {r.status_code}", r.text[:200])
        return r.status_code

    def credited(self, tag: str, no: str, name: str, before: dict, want: dict[str, int]) -> None:
        """入帳讀回來對：單是 paid、每一種元寶各多了 want 寫的數（沒寫的那一種不准動），沒成就 raise。開關關著不查。"""
        after = self.paid_of(name)
        got = self.one(no)
        emit(f"{tag} 入帳之後", [got["state"] if got else None, after])
        if not self.on():
            return
        moved = {c: after.get(c, 0) - before.get(c, 0) for c in set(after) | set(before) | set(want)}
        if got is None or got["state"] != "paid" or any(moved[c] != want.get(c, 0) for c in moved):
            raise RuntimeError(f"strongbox {tag}：{name} 的單 {no} 沒照算入帳（小檔 {got}，前 {before}，後 {after}，要多 {want}）")

    def bonus_row(self, tag: str, no: str, name: str, coin: str) -> None:
        """加贈那一列讀回來對：帳上 ref topup:<單號>:bonus 只有一列、幣別是 coin、數目是單上的 bonus，不對就 raise。開關關著不查。"""
        from tianxia.characters import name_key
        from tianxia.wallet import Wallet

        rows = [[r.ref, r.coin, r.delta] for r in Wallet(self.world.db).ledger(name_key(name)) if r.ref == f"topup:{no}:bonus"]
        emit(f"{tag} 加贈那一列", rows)
        if not self.on():
            return
        got = self.one(no)
        if got is None or len(rows) != 1 or rows[0][1] != coin or rows[0][2] != int(got["bonus"]) or got["bonus_coin"] != coin:
            raise RuntimeError(f"strongbox {tag}：{name} 的單 {no} 加贈那一列不對（帳上 {rows}，小檔 {got}，要記 {coin}）")

    def state_of(self, tag: str, no: str, name: str) -> None:
        got = self.one(no)
        emit(f"{tag} 單與帳", [got["state"] if got else None, self.paid_of(name)])

    def sent_tail(self, tag: str) -> None:
        """換 token 送出去的最後一份 body 的摘要（單號、玩家編號、金額、測試模式、回來的網址）。"""
        body = self.sent[-1] if self.sent else None
        emit(f"{tag} 換 token 的 body", None if body is None else [
            body["settings"].get("external_id"), body["user"]["id"]["value"], body["purchase"]["checkout"],
            body["settings"].get("mode"), body["settings"].get("return_url"), body["settings"].get("language")])

    def book(self, name: str) -> None:
        """帳上 topup 那幾列（ref、coin、delta、note）。"""
        from tianxia.characters import name_key
        from tianxia.wallet import Wallet

        rows = Wallet(self.world.db).ledger(name_key(name))
        emit(f"{name} 帳上的儲值", [[r.ref, r.coin, r.delta, r.note] for r in reversed(rows) if r.ref.startswith("topup:")])

    # ── 前半 ──

    def switch(self) -> None:
        """開關：記憶體關 topup.enabled、再關 mall.enabled（有金鑰也一樣）：三條 /api/topup* 與 webhook 都 404，/api/main 沒有 topup。"""
        self.main_topup(self.A, "開著")
        for tag, kw in (("儲值關著", {"enabled": False}), ("商城關著", {"mall": False})):
            with self.wired(**kw):
                self.page(self.A)
                self.order(ADMIN, self.pid("small"))
                self.status(ADMIN, "TQ0")
                self.send_hook(tag, self.note("TQ0", ADMIN, self.amt("small")))
                self.main_topup(self.A, tag)

    def nokey(self) -> None:
        """沒有金鑰（保底，KEY_FILE 指不存在的檔）：ready false、沒有面額；開單（第二小）那一句；簽對的 webhook 也 400。"""
        self.page(self.A)
        self.order(ADMIN, self.pid("mid"))
        self.send_hook("沒有金鑰", self.note("TQ0", ADMIN, self.amt("mid")))

    def shop(self) -> None:
        """有金鑰、測試模式：面額；一般帳號開單被擋；沒有這種面額；管理者開第二小成了（讀回）；有加贈的那一種開兩張：
        一張開單前調 bonus_coin 成跟預設相反的那一種（預設 paid 時是 gift；開完放回）、一張照預設（從設定讀）。"""
        mid, bonus, flip = self.pid("mid"), self.pid("bonus"), self.flip_coin()
        with self.wired():
            _, data = self.page(self.A)
            emit("面額", [[p.get("id"), p.get("amt"), p.get("coins"), p.get("bonus")] for p in data.get("packs", [])]
                 if isinstance(data, dict) else None)
            self.order(self.A, mid)
            self.order(ADMIN, "p0")
            self.nos["mid"] = self.opened(ADMIN, mid, "shop")
            self.sent_tail(mid)
        with self.wired(bonus_coin=flip):
            self.nos["bonus_flip"] = self.opened(ADMIN, bonus, f"shop 加贈記 {flip}")
            self.sent_tail(f"{bonus} 加贈記 {flip}")
        with self.wired():
            emit("預設的加贈幣別", self.default_coin())
            self.nos["bonus_default"] = self.opened(ADMIN, bonus, "shop 加贈照預設")
            self.sent_tail(f"{bonus} 加贈照預設")
            self.page(ADMIN)

    def tokenfail(self) -> None:
        """換 token 失敗（最小）：單記 failed、玩家看到那一句；failed 不算掛著的單：上限調成「現在掛著的＋1」，連三張失敗都不擋。"""
        small = self.pid("small")
        hanging = sum(1 for o in self.orders_of(ADMIN) if o["state"] == "created")
        emit("管理者掛著的單", hanging)
        with self.wired(token="down", open_orders_max=hanging + 1):
            for _ in range(3):
                self.order(ADMIN, small)
            no = self.pick(ADMIN, small, "failed")
            self.status(ADMIN, no)
        emit("連三張失敗之後掛著的單", sum(1 for o in self.orders_of(ADMIN) if o["state"] == "created"))

    def hook(self) -> None:
        """webhook：簽章錯、驗玩家（在、沒這個編號、亂寫）、金額少一塊錢、沒這張單、別人的單都不入；第二小那張付款入帳一次（讀回）、同一則重送不重複；
        加贈兩張（對照的那張記跟預設相反的一種、另一張照預設；記 gift 的本金 paid、加贈 gift，記 paid 的本金與加贈都 paid；兩張的幣別都從設定讀），
        讀回餘額與帳上加贈那一列；不認得的種類、壞 JSON；兩種各剩、帳上 topup 那幾列、管理者查帳；自己看單、別人看這張單。"""
        no, m_amt = self.nos.get("mid", "TQnone"), self.amt("mid")
        b_amt, flip, default = self.amt("bonus"), self.flip_coin(), self.default_coin()
        with self.wired():
            self.send_hook("簽章錯", self.note(no, ADMIN, m_amt), sign="0" * 40)
            self.state_of("簽章錯之後", no, ADMIN)
            for tag, user in (("在", f"a{self.aid(self.A)}"), ("沒這個編號", "a999999"), ("亂寫", "zz")):
                self.send_hook(f"驗玩家 {tag}", {"notification_type": "user_validation", "user": {"id": user}})
            self.send_hook("金額不對", self.note(no, ADMIN, m_amt - 1))
            self.send_hook("沒這張單", self.note("TQnone", ADMIN, m_amt))
            self.send_hook("別人的單", self.note(no, self.A, m_amt))
            self.state_of("擋下來之後", no, ADMIN)
            before = self.paid_of(ADMIN)
            self.send_hook("付款", self.note(no, ADMIN, m_amt))
            self.credited("付款", no, ADMIN, before, {"paid": self.coins("mid")})
            self.send_hook("同一則重送", self.note(no, ADMIN, m_amt))
            self.state_of("重送之後", no, ADMIN)
            for tag, key, tx, coin in (
                    (f"加贈記 {flip} 那一張", "bonus_flip", 7002, flip),
                    ("加贈照預設那一張", "bonus_default", 7007, default)):
                big = self.nos.get(key, "TQnone")
                before = self.paid_of(ADMIN)
                self.send_hook(tag, self.note(big, ADMIN, b_amt, tx=tx))
                self.credited(tag, big, ADMIN, before, self.bonus_want(coin))
                self.bonus_row(tag, big, ADMIN, coin)
            self.send_hook("不認得的種類", {"notification_type": "user_balance_operation", "user": {"id": f"a{self.aid(ADMIN)}"}})
            self.send_hook("壞 JSON", None, raw=b"{not json")
            self.mall_coins(ADMIN, "入帳之後")
            self.book(ADMIN)
            self.call(ADMIN, "POST", "/api/admin/mall", {"name": ADMIN})
            self.status(ADMIN, no)
            self.status(self.B, no)

    def refund(self) -> None:
        """退款通知：第二小那張付過的單只記成 refunded、元寶不扣（Joy 列在下一批）；退過的單再付款不入；
        最小的一張還沒付的單先退款（記 failed）、付款後到照入（同審查）。"""
        no, m_amt, s_amt = self.nos.get("mid", "TQnone"), self.amt("mid"), self.amt("small")
        with self.wired():
            self.send_hook("退款", self.note(no, ADMIN, m_amt, kind="refund"))
            self.state_of("退款之後", no, ADMIN)
            self.send_hook("退過的單再付款", self.note(no, ADMIN, m_amt))
            self.state_of("退過的單再付款之後", no, ADMIN)
            fresh = self.opened(ADMIN, self.pid("small"), "refund")
            self.send_hook("還沒付先退款", self.note(fresh, ADMIN, s_amt, kind="refund", tx=7003))
            self.state_of("先退款之後", fresh, ADMIN)
            self.send_hook("退款之後才付款", self.note(fresh, ADMIN, s_amt, tx=7003))
            self.state_of("退款之後才付款", fresh, ADMIN)
            self.book(ADMIN)

    def live(self) -> None:
        """正式模式（sandbox 記憶體關掉）：一般帳號開最小成了（讀回）；測試付款（dry_run、order.mode sandbox）不入正式單；正式付款入帳（讀回）。"""
        s_amt = self.amt("small")
        with self.wired(sandbox=False):
            self.page(self.A)
            no = self.opened(self.A, self.pid("small"), "live")
            self.sent_tail("正式單")
            before = self.paid_of(self.A)
            self.send_hook("正式單 測試付款", self.note(no, self.A, s_amt, dry_run=1, tx=7004))
            self.send_hook("正式單 order.mode sandbox", self.note(no, self.A, s_amt, dry_run=0, tx=7004, order={"mode": "sandbox"}))
            self.state_of("測試付款擋下來之後", no, self.A)
            self.send_hook("正式單 正式付款", self.note(no, self.A, s_amt, dry_run=0, tx=7004))
            self.credited("正式付款", no, self.A, before, {"paid": self.coins("small")})
            self.page(self.A)

    def half(self) -> None:
        """前半停在這裡：管理者一張第三小的測試單開了沒付；銀櫃翁一張第二小的正式單開了沒付（後半改名之後才付）。"""
        with self.wired():
            self.opened(ADMIN, self.pid("large"), "half")
        with self.wired(sandbox=False):
            self.opened(self.C, self.pid("mid"), "half")
        emit("前半停在這裡", [[o["order_no"], o["pack"], o["state"]] for who in (ADMIN, self.C) for o in self.orders_of(who)])

    def mall_coins(self, who: str, tag: str) -> None:
        """/api/mall 只寫兩種各剩（整份貨架太長）。"""
        self.begin()
        r = self.clients[who].get("/api/mall")
        try:
            data = r.json()
        except Exception:  # noqa: BLE001
            data = None
        emit(f"{who} {tag} /api/mall 的 coins {r.status_code}", data.get("coins") if isinstance(data, dict) else None)

    # ── 後半（新程式） ──

    def resume(self) -> None:
        """無條件重新登入；付管理者前半那張第三小（讀回）；匯通生前半入過帳的最小那一則重送（不重複）。"""
        self.login_all()
        no = self.pick(ADMIN, self.pid("large"), "created")
        done = self.pick(self.A, self.pid("small"), "paid")
        with self.wired():
            before = self.paid_of(ADMIN)
            self.send_hook("付前半那張", self.note(no, ADMIN, self.amt("large"), tx=7005))
            self.credited("付前半那張", no, ADMIN, before, {"paid": self.coins("large")})
            self.send_hook("前半入過的再送", self.note(done, self.A, self.amt("small"), dry_run=0, tx=7004))
            self.state_of("前半入過的再送之後", done, self.A)

    def quota(self) -> None:
        """掛著的單（最小）到上限（open_orders_max 2）：第三張被擋；過了 open_hours（假時鐘跳一天）再開成了。"""
        small = self.pid("small")
        with self.wired(open_orders_max=2):
            self.opened(ADMIN, small, "quota 1")
            self.opened(ADMIN, small, "quota 2")
            self.order(ADMIN, small)
            STEP[0] += 1440
            self.opened(ADMIN, small, "quota 過了一天")
            self.page(ADMIN)

    def rename(self) -> None:
        """銀櫃翁補五銖、買易名帖改成通寶郎；付他改名前開的第二小正式單：入在新名號（讀回）。"""
        no = self.pick(self.C, self.pid("mid"), "created")
        self.do(ADMIN, "mall_reissue", {"name": self.C, "amount": 1000, "note": "錢櫃", "ref": "strongbox-g-1"})
        self.call(self.C, "POST", "/api/mall/buy", {"item": "rename", "ref": "strongbox-r-1"})
        self.call(self.C, "POST", "/api/mall/rename", {"name": self.RENAMED})
        name = self.RENAMED if self.chars.load(self.RENAMED) is not None else self.C
        with self.wired():
            before = self.paid_of(name)
            self.send_hook("改名之後才付", self.note(no, self.C, self.amt("mid"), dry_run=0, tx=7006))
            self.credited("改名之後才付", no, name, before, {"paid": self.coins("mid")})
            self.mall_coins(self.C, "改名之後")
            self.book(name)
            self.status(self.C, no)


register_track("strongbox", StrongboxScenario, (("tianxia/features/topup/rules.py",), ('NOTE = "儲值 {amt} 元"', 'NOTE = "儲值 {amt} 元！"')), "season21",
               covers=("admin", "battle", "bounties", "bout", "checkin", "codex", "companions", "craft", "cultivation", "difang",
                       "explore", "faction", "figure_acts", "gear", "guard", "guide", "horses", "legacy", "looks", "lunjian",
                       "mail", "mall", "military", "outlets", "peers", "seal", "sense", "smithy", "socialize", "sortie",
                       "stamina_plays", "story", "tavern", "terms", "territory_acts", "titles", "topup", "travel", "unfold", "yiwen",
                       "zhuan", "zongmen"))
