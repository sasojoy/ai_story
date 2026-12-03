"""same_behavior 一軌一檔：strongbox（這一檔登記 strongbox）。"""
from __future__ import annotations

import contextlib
import hashlib
import json
from pathlib import Path

from sb.base import Scenario
from sb.harness import ADMIN, CLOCK, STEP, db_text, emit, register_track

# ── topup（儲值，Joy 2026-12-01 #348、12-02 #368、#372：接 Xsolla；week7、season21 topup.enabled 開著、sandbox 預設 true）：工具批第 294 批、第 300 批、第 306 批 ──────

# 假金鑰（照包的測試那一組假值）：只寫進這一軌自己暫存夾裡的檔，KEY_FILE 只在 wired() 裡指到它
FAKE_KEYS = {"merchant_id": 100001, "project_id": 200002, "api_key": "api-key-for-sb", "webhook_secret": "webhook-secret-for-sb"}
NO_PACK = {"id": "pnone", "amt": 1, "coins": 1, "bonus": 0}  # 儲值關著（全是 404）時湊數用，不會真的開成單


class StrongboxScenario(Scenario):
    """儲值一軌（工具批第 294 批；第 300 批面額改成從設定讀；第 306 批補儲值第二批 #372：退款扣回、看單、補入帳；--track strongbox，
    自己一個資料庫）。班底的名字都是原創（PM 11/04）。經公開路由：GET /api/topup、POST /api/topup/order、GET /api/topup/order/<單號>、
    POST /topup/xsolla（webhook，不用登入；自己組原始位元組、自己簽章、帶 Authorization 標頭送）、/api/main 的 topup、/api/mall 的 coins、
    管理者 /api/admin/mall 的帳、管理者看單 POST /api/admin/topup、補入帳 POST /api/do/topup_credit、管理者 /api/do/mall_revoke（花掉一半）。
    只有一處不經路由：mend 段押匯生（帳號開了、沒建角色）的兩張單直接寫小檔擺（OrderStore.create）：公開路由開單先要角色、回 409，開不出這種單。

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
    refund 第二小那張付過的單退款扣回（讀回）、最小的一張還沒付先退款再付款（照入，同審查）、退過的單再付款；
    takeback 加贈兩張各扣各的（幣別從單上讀，讀回）、同一則退款重送不再扣、票號娘一張最小的正式單花掉一半再退（扣到剩的、單上「還差」那一句，讀回）、
    票號娘一張第二小的正式單先送 partial_refund 再送金額一半的 refund（照程式印：前一則不做事、後一則整張扣回）；
    live 正式模式（sandbox 記憶體關掉）：一般帳號開最小成了（讀回 created）、測試付款（dry_run、order.mode sandbox）不入正式單、正式付款入帳（讀回）；
    desk 看單：管理者 200（讀回單號、順序、credited、owner；看單只看得到最近 50 張，這一軌的單超過 50 張就 raise）、一般帳號 403、沒登入 401、
    沒有金鑰管理者照樣 200、儲值關著與商城關著 404；
    half 停在寫到一半：管理者一張第三小的測試單開了沒付、銀櫃翁一張第二小的正式單開了沒付、票號娘一張有加贈的正式單開了沒付。
    後半（新程式）：resume 無條件重新登入、付管理者前半那張（讀回）、匯通生前半入過帳的那一則重送（不重複）；
    quota 掛著的單（最小）到上限（open_orders_max 2）被擋、過了 open_hours 再開成了；rename 銀櫃翁買易名帖改成通寶郎、付改名前開的正式單（讀回入在新名號）；
    mend 補入帳：儲值關著 404；票號娘前半那張被沒登入、一般帳號、原因空白擋下（不動）、沒這張單；管理者補成（讀回）、付款通知晚到不再入、
    退款整張扣回、再補「已經退款」不動；管理者入過帳的那張「早就入過帳」不動；failed 的單也補得進去（照程式印）；
    押匯生沒建角色時補「沒有角色」、付款通知到了也不入、看單 owner None，建角色之後補成、另一張退款記 REFUND_NONE、再補「已經退款」不動；收尾再看一次單。
    開單成功、入帳成功、退款扣回、看單、補入帳（擋下的不動、補成的入帳）讀回來對，沒成就 raise（只在 rules.on 時查）。
    開關關著的設定（test：商城關著）同一串照打，全是 404。
    走不到的：take_back 回 already 的兩處（退過的單 settle 就不再叫它；重送靠單的狀態、has_ref、帳本編號 UNIQUE 三道）；
    admin_credit 自己那一句「只有管理者」（殼先擋，回 400 那一句）；「已入過帳而單還不是 paid」；order_paid 新式格式與 custom_parameters 帶單號
    （包的單元測試有）；面額表最大的那幾種（只挑到第一個有加贈的為止）。
    走得到、這一批沒排：REFUND_NONE 的 no_owner 那一支（付了、還沒建角色就退款；單上那一句跟 none 那一支同一句）；dry_run 的退款通知退正式單。
    這一包只有殼的路由、沒有選項，假人碰不到，沒有假人那一輪。"""

    A, B, C = "匯通生", "票號娘", "銀櫃翁"
    RENAMED = "通寶郎"
    PLAYERS = {A: None, B: None, C: None}
    NEWBIE = "錢莊客"
    D = "押匯生"  # 第 306 批：帳號開了、還沒建角色的那一位（mend 段才註冊）
    PHASES_FIRST = ["setup", "switch", "nokey", "shop", "tokenfail", "hook", "refund", "takeback", "live", "desk", "half"]
    PHASES_SECOND = ["resume", "quota", "rename", "mend"]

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

    # ── 第 306 批：退款扣回、看單、補入帳的讀回 ──

    def lines_of(self, name: str, no: str) -> list:
        """帳上這一張單的每一列（ref 是 topup:<單號> 或 topup:<單號>:…），照帳的先後。"""
        from tianxia.characters import name_key
        from tianxia.wallet import Wallet

        head = f"topup:{no}"
        return [r for r in reversed(Wallet(self.world.db).ledger(name_key(name))) if r.ref == head or r.ref.startswith(head + ":")]

    def rows_of(self, tag: str, no: str, name: str) -> None:
        """帳上一張單的每一列 [ref, coin, delta, reason, admin, note]（只印）。"""
        emit(f"{tag} 帳上 {no} 的列", [[r.ref, r.coin, r.delta, r.reason, r.admin, r.note] for r in self.lines_of(name, no)])

    def on_book(self, ref: str) -> bool:
        """帳上有沒有這個編號（自己下一句查詢，不叫包的 rules.credited）。"""
        with self.world.db.snapshot() as conn:
            return conn.execute("SELECT 1 FROM mall_ledger WHERE ref = ?", (ref,)).fetchone() is not None

    def pack_want(self, no: str) -> dict[str, int]:
        """這張單入帳時每一種要多幾個（從單上的 coins、bonus、bonus_coin 算）；沒有這張單回 {}。"""
        got = self.one(no)
        if got is None:
            return {}
        want = {"paid": int(got["coins"])}
        bonus = int(got.get("bonus") or 0)
        if bonus:
            want[got["bonus_coin"]] = want.get(got["bonus_coin"], 0) + bonus
        return want

    def taken_back(self, tag: str, no: str, name: str, before: dict, want: dict[str, int], short: int) -> None:
        """退款扣回讀回來對：單是 refunded；每一種餘額剛好少 want 寫的數、沒寫的那一種不動、都不是負的；帳上 topup:<單號>:refund 只有一列
        （paid、-want["paid"]）；want 寫了 gift 才有一列 :refund:gift（gift、-want["gift"]），沒寫就不准有；單上那一句是包的 REFUND_TAKEN
        （還差不是 0 時 REFUND_SHORT）照數字填出來的。不對就 raise。開關關著不查。不比帳上的 note（登記的那一句改的就是它）。"""
        from tianxia.features.topup import routes

        after, got = self.paid_of(name), self.one(no)
        rows = [[r.ref, r.coin, r.delta, r.reason] for r in self.lines_of(name, no) if r.ref.startswith(f"topup:{no}:refund")]
        emit(f"{tag} 扣回之後", [got["state"] if got else None, got["message"] if got else None, after, rows])
        if not self.on():
            return
        taken = sum(want.values())
        say = routes.REFUND_SHORT.format(taken=taken, short=short) if short else routes.REFUND_TAKEN.format(taken=taken)
        moved = {c: before.get(c, 0) - after.get(c, 0) for c in set(after) | set(before) | set(want)}
        main = [r for r in rows if r[0] == f"topup:{no}:refund"]
        gift = [r for r in rows if r[0] == f"topup:{no}:refund:gift"]
        bad = [k for k, ok in (
            ("單的狀態", got is not None and got["state"] == "refunded"),
            ("餘額少的數", all(moved[c] == want.get(c, 0) for c in moved)),
            ("餘額不是負的", all(v >= 0 for v in after.values())),
            ("元寶那一列", len(main) == 1 and main[0][1] == "paid" and main[0][2] == -want.get("paid", 0)),
            ("送的那一列", (len(gift) == 1 and gift[0][1] == "gift" and gift[0][2] == -want["gift"]) if "gift" in want else not gift),
            ("單上那一句", got is not None and got["message"] == say)) if not ok]
        if bad:
            raise RuntimeError(f"strongbox {tag}：{name} 的單 {no} 扣回不對（{bad}；小檔 {got}，帳上 {rows}，前 {before}，後 {after}，"
                               f"要少 {want}、還差 {short}）")

    def spend(self, name: str, n: int, ref: str) -> None:
        """管理者扣回 n 個元寶（mall_revoke 帶 coin paid，ref 合 [A-Za-z0-9_-]{8,64}：伺服器不另產隨機的）；讀回 paid 少 n、送的那一種不動，不對 raise。"""
        before = self.paid_of(name)
        self.do(ADMIN, "mall_revoke", {"name": name, "amount": n, "note": "錢櫃", "ref": ref, "coin": "paid"})
        after = self.paid_of(name)
        if self.on() and (before.get("paid", 0) - after.get("paid", 0) != n or before.get("gift", 0) != after.get("gift", 0)):
            raise RuntimeError(f"strongbox 花元寶：{name} 扣 {n} 個沒成（前 {before}，後 {after}）")

    def outsider(self, method: str, url: str, body: dict | None = None) -> None:
        """沒登入的人（照 abacus.stranger）。"""
        self.begin()
        client = self.TestClient(self.server.app)
        r = client.post(url, json=body if body is not None else {}) if method == "POST" else client.get(url)
        emit(f"沒登入 {method} {url} {r.status_code}", r.text[:200])

    SUMMARY = ("order_no", "pack", "state", "sandbox", "account_id", "owner", "credited", "trade_no", "pay_type", "message")

    def orders_seen(self, who: str, tag: str) -> None:
        """管理者看單（POST /api/admin/topup）：狀態碼；200 時第一列的鍵（排序過）與三個時間欄、每一列的摘要；開關開著讀回來對（desk_check）。"""
        self.begin()
        r = self.clients[who].post("/api/admin/topup", json={})
        try:
            data = r.json()
        except Exception:  # noqa: BLE001
            data = None
        rows = data.get("orders") if r.status_code == 200 and isinstance(data, dict) else None
        if self.on() and who == self.A and r.status_code != 403:
            raise RuntimeError(f"strongbox {tag}：一般帳號看單應該 403，回 {r.status_code}")
        if not isinstance(rows, list):
            emit(f"{who} {tag} 看單 {r.status_code}", data if data is not None else r.text[:200])
            return
        emit(f"{who} {tag} 看單 {r.status_code} 第一列的鍵", [sorted(rows[0]), [rows[0].get(k) for k in ("created_at", "updated_at", "paid_at")]]
             if rows else None)
        emit(f"{who} {tag} 看單 摘要", [[o.get(k) for k in self.SUMMARY] for o in rows])
        if self.on():
            self.desk_check(tag, rows)

    def desk_check(self, tag: str, rows: list[dict]) -> None:
        """看單讀回來對，每一項拿軌自己另一條路查到的比（不叫路由自己用的 recent、owner_of、credited）：①單號的集合＝每一個座位
        of_account 合起來（看單只看得到最近 50 張：合起來超過 50 就 raise，要改讀回）；②回應的 created_at 一列比一列不大；③credited＝帳上有沒有
        topup:<單號>；④owner＝那一列的帳號現在綁的角色（從 account_id 找回座位、AccountStore 取 character 過 name_key；沒有角色是 None）。"""
        from tianxia.accounts import AccountStore
        from tianxia.characters import name_key

        seats = {self.aid(w): w for w in self.clients}
        mine = {o["order_no"] for w in self.clients for o in self.orders_of(w)}
        if len(mine) > 50:
            raise RuntimeError(f"strongbox {tag}：這一軌的單有 {len(mine)} 張，看單只回最近 50 張，讀回要改")
        nos = [o.get("order_no") for o in rows]
        if set(nos) != mine or len(nos) != len(set(nos)):
            raise RuntimeError(f"strongbox {tag}：看單的單號不對（回 {nos}，各座位的單 {sorted(mine)}）")
        for a, b in zip(rows, rows[1:]):
            if a["created_at"] < b["created_at"]:
                raise RuntimeError(f"strongbox {tag}：看單的順序不對（{a['order_no']} {a['created_at']} 在 {b['order_no']} {b['created_at']} 前面）")
        accounts = AccountStore(self.world.db)
        for o in rows:
            who = seats.get(o["account_id"])
            if who is None:
                raise RuntimeError(f"strongbox {tag}：看單那一列 {o['order_no']} 的帳號 {o['account_id']} 不是這一軌的座位")
            if o["credited"] != self.on_book(f"topup:{o['order_no']}"):
                raise RuntimeError(f"strongbox {tag}：看單那一列 {o['order_no']} 的 credited 是 {o['credited']}，帳上不是這樣")
            acc = accounts.get(self.login_of(who))
            owner = name_key(acc.character) if acc is not None and acc.character else None
            if o["owner"] != owner:
                raise RuntimeError(f"strongbox {tag}：看單那一列 {o['order_no']} 的 owner 是 {o['owner']}，{who} 的帳號現在綁的是 {owner}")

    def order_line(self, tag: str, no: str, name: str | None) -> None:
        """單的 [state, message, updated_at, paid_at] 與兩種餘額（name 沒給：還沒有角色，餘額寫 None）。"""
        got = self.one(no)
        emit(f"{tag} 單與餘額", [[got[k] for k in ("state", "message", "updated_at", "paid_at")] if got else None,
                              self.paid_of(name) if name else None])

    def mend_try(self, who: str | None, no: str, note: str, tag: str) -> None:
        """補入帳（POST /api/do/topup_credit）自己打、不走 self.call：過了管理者那一道之後補成與被擋都回整份 main，只寫狀態碼與那一句
        （message、error 或 detail；不是 JSON 寫 r.text 前 200 字）。who 是 None：沒登入的人。"""
        self.begin()
        client = self.clients[who] if who else self.TestClient(self.server.app)
        r = client.post("/api/do/topup_credit", json={"order_no": no, "note": note})
        try:
            data = r.json()
        except Exception:  # noqa: BLE001
            data = None
        said = next((data[k] for k in ("message", "error", "detail") if k in data), data) if isinstance(data, dict) else r.text[:200]
        emit(f"{who or '沒登入'} {tag} 補入帳 {no} {json.dumps(note, ensure_ascii=False)} {r.status_code}", said)
        if tag == "儲值關著" and r.status_code != 404:
            raise RuntimeError(f"strongbox 補入帳 {tag}：應該 404，回 {r.status_code}")

    def unmoved(self, tag: str, no: str, name: str | None, before: tuple) -> None:
        """單的狀態與餘額都沒動，動了 raise。before 是 snap() 的 (單的 state, 餘額)。開關關著不查。"""
        got = self.one(no)
        now = (got["state"] if got else None, self.paid_of(name) if name else None)
        if self.on() and now != before:
            raise RuntimeError(f"strongbox {tag}：單 {no} 或餘額動了（前 {before}，後 {now}）")

    def snap(self, no: str, name: str | None) -> tuple:
        got = self.one(no)
        return got["state"] if got else None, self.paid_of(name) if name else None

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
        """退款通知：第二小那張付過的單退款、整張扣回（第 306 批讀回：元寶少那張的數、送的那一種不動、帳上一列、單上 REFUND_TAKEN 那一句）；
        退過的單再付款不入；最小的一張還沒付的單先退款（記 failed）、付款後到照入（同審查）。"""
        no, m_amt, s_amt = self.nos.get("mid", "TQnone"), self.amt("mid"), self.amt("small")
        with self.wired():
            before, want = self.paid_of(ADMIN), self.pack_want(no)
            self.send_hook("退款", self.note(no, ADMIN, m_amt, kind="refund"))
            self.state_of("退款之後", no, ADMIN)
            self.taken_back("退款", no, ADMIN, before, want, 0)
            self.send_hook("退過的單再付款", self.note(no, ADMIN, m_amt))
            self.state_of("退過的單再付款之後", no, ADMIN)
            fresh = self.opened(ADMIN, self.pid("small"), "refund")
            self.send_hook("還沒付先退款", self.note(fresh, ADMIN, s_amt, kind="refund", tx=7003))
            self.state_of("先退款之後", fresh, ADMIN)
            self.send_hook("退款之後才付款", self.note(fresh, ADMIN, s_amt, tx=7003))
            self.state_of("退款之後才付款", fresh, ADMIN)
            self.book(ADMIN)

    def takeback(self) -> None:
        """退款扣回（第 306 批）：(i) 管理者加贈兩張（hook 段付過）先退記跟預設相反的那一張、再退照預設那一張，各扣各的（幣別從單上讀；
        記 gift 的元寶少本金、送的少加贈、兩列；記 paid 的元寶少本金＋加贈、一列、沒有 :gift 那一列）；(ii) 第一張那一則退款原樣重送：204、
        餘額與 :refund 的列數不動；(iii) 票號娘一張最小的正式單付款、管理者扣掉一半（mall_revoke 帶 coin paid）、退款：只扣得回剩的、
        單上是「還差」那一句；(iv) 票號娘一張第二小的正式單付款、先送 partial_refund（程式不認得這個種類）、再送金額一半的 refund
        （程式不看退多少，整張扣回）：這一格照程式印、不 raise。"""
        b_amt = self.amt("bonus")
        with self.wired():
            first = None
            for tag, key, tx in ((f"退加贈記 {self.flip_coin()} 那一張", "bonus_flip", 7002), ("退加贈照預設那一張", "bonus_default", 7007)):
                no = self.nos.get(key, "TQnone")
                got = self.one(no)
                want = self.bonus_want(got["bonus_coin"]) if got else {}
                before = self.paid_of(ADMIN)
                note = self.note(no, ADMIN, b_amt, kind="refund", tx=tx)
                self.send_hook(tag, note)
                self.taken_back(tag, no, ADMIN, before, want, 0)
                first = first or (no, note)
            no, note = first
            before, rows = self.paid_of(ADMIN), len(self.lines_of(ADMIN, no))
            self.send_hook("同一則退款重送", note)
            after, again = self.paid_of(ADMIN), len(self.lines_of(ADMIN, no))
            emit("同一則退款重送之後", [after, again])
            if self.on() and (after != before or again != rows):
                raise RuntimeError(f"strongbox 退款重送：單 {no} 又扣了（前 {before} {rows} 列，後 {after} {again} 列）")
        small, mid = self.pid("small"), self.pid("mid")
        with self.wired(sandbox=False):
            no = self.opened(self.B, small, "takeback 花掉一半")
            before = self.paid_of(self.B)
            self.send_hook("花掉一半 付款", self.note(no, self.B, self.amt("small"), dry_run=0, tx=7008))
            self.credited("花掉一半 付款", no, self.B, before, self.pack_want(no) if self.on() else {})
            self.spend(self.B, self.coins("small") // 2, "strongbox-v-1")
            before, want = self.paid_of(self.B), self.pack_want(no)
            take = {c: min(n, max(0, before.get(c, 0))) for c, n in want.items()}
            short = sum(want.values()) - sum(take.values())
            if self.on() and short == 0:
                raise RuntimeError(f"strongbox 花掉一半：退款前 {before} 扣得回全部 {want}，走不到「還差」")
            self.send_hook("花掉一半 退款", self.note(no, self.B, self.amt("small"), kind="refund", dry_run=0, tx=7008))
            self.taken_back("花掉一半 退款", no, self.B, before, take, short)
            no = self.opened(self.B, mid, "takeback 部分退款")
            before = self.paid_of(self.B)
            self.send_hook("部分退款 付款", self.note(no, self.B, self.amt("mid"), dry_run=0, tx=7009))
            self.credited("部分退款 付款", no, self.B, before, self.pack_want(no) if self.on() else {})
            self.send_hook("partial_refund（照程式印）", self.note(no, self.B, self.amt("mid") // 2, kind="partial_refund", dry_run=0, tx=7009))
            self.state_of("partial_refund 之後（照程式印）", no, self.B)
            self.rows_of("partial_refund 之後（照程式印）", no, self.B)
            self.send_hook("退一半的 refund（照程式印）", self.note(no, self.B, self.amt("mid") // 2, kind="refund", dry_run=0, tx=7009))
            got = self.one(no)
            emit("退一半的 refund 之後（照程式印）", [got["state"] if got else None, got["message"] if got else None, self.paid_of(self.B)])
            self.rows_of("退一半的 refund 之後（照程式印）", no, self.B)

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

    def desk(self) -> None:
        """看單（POST /api/admin/topup，第 306 批）：管理者 200（讀回來對：單號、順序、credited、owner）、一般帳號 403、沒登入 401；
        沒有金鑰（wired 外面的保底）管理者照樣 200（看單不讀金鑰，照程式印）；儲值關著、商城關著管理者與沒登入都 404（開關先於登入）。"""
        with self.wired():
            self.orders_seen(ADMIN, "有金鑰")
            self.orders_seen(self.A, "一般帳號")
            self.outsider("POST", "/api/admin/topup")
        self.orders_seen(ADMIN, "沒有金鑰")
        for tag, kw in (("儲值關著", {"enabled": False}), ("商城關著", {"mall": False})):
            with self.wired(**kw):
                self.orders_seen(ADMIN, tag)
                self.outsider("POST", "/api/admin/topup")

    def half(self) -> None:
        """前半停在這裡：管理者一張第三小的測試單開了沒付；銀櫃翁一張第二小的正式單開了沒付（後半改名之後才付）；
        票號娘一張有加贈的正式單開了沒付（後半 mend 段補入帳）。"""
        with self.wired():
            self.opened(ADMIN, self.pid("large"), "half")
        with self.wired(sandbox=False):
            self.opened(self.C, self.pid("mid"), "half")
            self.opened(self.B, self.pid("bonus"), "half")
        emit("前半停在這裡", [[o["order_no"], o["pack"], o["state"]] for who in (ADMIN, self.C, self.B) for o in self.orders_of(who)])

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

    def mend(self) -> None:
        """補入帳（POST /api/do/topup_credit，第 306 批；單號一律從小檔讀回來）：(i) 儲值關著管理者與沒登入 404；(ii) 票號娘前半留的
        有加贈的正式單：沒登入 401、一般帳號 400、原因空字串、原因只有空白都擋（單還是 created、餘額沒動）；(iii) 沒這張單；
        (iv) 管理者帶原因補成（讀回：入帳、加贈那一列、單上 CREDIT_NOTE 那一句、paid_at 有值）；(v) 付款通知晚到不再入；
        (vi) 這一張退款整張扣回、再補「已經退款」不動；(vii) 管理者 resume 段付過的那張「早就入過帳了」不動（單上的 message、updated_at 照程式印）；
        (viii) failed 的單（tokenfail 段留的）也補得進去，照程式印；(ix) 押匯生帳號開了沒建角色：兩張單直接寫小檔擺（公開路由開單要角色，回 409），
        X 補「沒有角色」不動、付款通知到了也不入、看單那一列 owner None credited false；建角色之後 X 補成（讀回入帳）、Y 退款記
        REFUND_NONE 不扣、再補「已經退款」不動；(x) 收尾再看一次單（讀回）。"""
        from tianxia.features.topup import routes
        from tianxia.features.topup.store import OrderStore

        bonus, why = self.pid("bonus"), "後台查過付了"
        with self.wired(enabled=False):
            self.mend_try(ADMIN, "TQnone", why, "儲值關著")
            self.mend_try(None, "TQnone", why, "儲值關著")
        with self.wired():
            no = self.pick(self.B, bonus, "created")
            self.order_line("補入帳之前", no, self.B)
            for who, note, tag in ((None, why, "擋在登入"), (self.A, why, "擋在管理者"), (ADMIN, "", "原因空字串"), (ADMIN, "   ", "原因只有空白")):
                before = self.snap(no, self.B)
                self.mend_try(who, no, note, tag)
                self.unmoved(f"補入帳 {tag}", no, self.B, before)
            self.mend_try(ADMIN, "TQnone", why, "沒這張單")
            got = self.one(no)
            before = self.paid_of(self.B)
            self.mend_try(ADMIN, no, why, "補成")
            self.order_line("補成之後", no, self.B)
            self.credited("補入帳", no, self.B, before, self.bonus_want(got["bonus_coin"]) if got else {})
            self.bonus_row("補入帳", no, self.B, got["bonus_coin"] if got else "")
            self.rows_of("補入帳", no, self.B)
            after = self.one(no)
            emit("補入帳之後的交易序號與付款方式", [after.get("trade_no"), after.get("pay_type")] if after else None)
            if self.on() and (after is None or after["message"] != routes.CREDIT_NOTE.format(admin=ADMIN, note=why) or not after["paid_at"]):
                raise RuntimeError(f"strongbox 補入帳：單 {no} 上沒記補入帳那一句或沒有 paid_at（{after}）")
            before = self.snap(no, self.B)
            self.send_hook("補入帳之後付款通知才到", self.note(no, self.B, self.amt("bonus"), dry_run=0, tx=7010))
            self.unmoved("補入帳之後付款通知才到", no, self.B, before)
            before = self.paid_of(self.B)
            self.send_hook("補入帳的單退款", self.note(no, self.B, self.amt("bonus"), kind="refund", dry_run=0, tx=7011))
            self.taken_back("補入帳的單退款", no, self.B, before, self.pack_want(no), 0)
            before = self.snap(no, self.B)
            self.mend_try(ADMIN, no, why, "已經退款")
            self.unmoved("已經退款再補", no, self.B, before)
            done = self.pick(ADMIN, self.pid("large"), "paid")
            if self.on() and done == "TQnone":
                raise RuntimeError("strongbox 補入帳：前面段落沒留下管理者入過帳的大單，(vii) 會退化成沒這張單")
            self.order_line("入過帳的單 補之前", done, ADMIN)
            before = self.snap(done, ADMIN)
            self.mend_try(ADMIN, done, why, "早就入過帳")
            self.unmoved("早就入過帳", done, ADMIN, before)
            self.order_line("入過帳的單 補之後（照程式印）", done, ADMIN)
            failed = self.pick(ADMIN, self.pid("small"), "failed")
            if self.on() and failed == "TQnone":
                raise RuntimeError("strongbox 補入帳：前面段落沒留下 failed 的小單，(viii) 會退化成沒這張單")
            self.order_line("failed 的單 補之前（照程式印）", failed, ADMIN)
            self.mend_try(ADMIN, failed, why, "failed 的單（照程式印）")
            self.order_line("failed 的單 補之後（照程式印）", failed, ADMIN)
            self.rows_of("failed 的單 補之後（照程式印）", failed, ADMIN)
            self.homeless(routes, OrderStore, why)
            self.orders_seen(ADMIN, "收尾")

    def homeless(self, routes, store, why: str) -> None:
        """mend (ix)：押匯生只開帳號、不建角色。公開路由開不出他的單（POST /api/topup/order 先要角色，回 409），所以 X、Y 兩張直接寫
        小檔擺（OrderStore.create，單號照這一軌的 TQ<步號>）；開關關著不擺、單號用 TQnone 照打。"""
        who = self.D
        self.clients[who] = self.TestClient(self.server.app)
        self.passwords[who] = "pw-" + self.login_of(who)
        self.sign_up(who)
        self.page(who)
        self.order(who, self.pid("small"))
        self.orders_seen(who, "沒有角色")
        cfg, nos = self.c.config.topup, []
        for tag, role in (("X", "small"), ("Y", "large")):
            self.begin()
            if self.on():
                no = self.rules.new_order_no(CLOCK[0])
                store(self.side()).create(no, self.aid(who), self.tier(role), self.default_coin(), cfg.sandbox, CLOCK[0])
            else:
                no = "TQnone"
            emit(f"{who} 的單 {tag}（這一張不是經路由開的：直接寫小檔）", [no, self.pid(role)])
            nos.append(no)
        x, y = nos
        dry = 1 if cfg.sandbox else 0
        before = self.snap(x, who)
        self.mend_try(ADMIN, x, why, "沒有角色")
        self.unmoved("沒有角色補入帳", x, who, before)
        if self.on() and self.on_book(f"topup:{x}"):
            raise RuntimeError(f"strongbox 沒有角色補入帳：單 {x} 入帳了")
        self.send_hook("沒有角色 付款 X", self.note(x, who, self.amt("small"), dry_run=dry, tx=7012))
        self.order_line("沒有角色 付款之後 X", x, who)
        got = self.one(x)
        if self.on() and (got is None or got["state"] != "paid" or self.on_book(f"topup:{x}")):
            raise RuntimeError(f"strongbox 沒有角色付款：單 {x} 該是付了沒入（小檔 {got}，帳上有沒有 {self.on_book(f'topup:{x}')}）")
        self.orders_seen(ADMIN, "沒有角色付了沒入")
        before = self.snap(x, who)
        self.mend_try(ADMIN, x, why, "沒有角色 再補一次")
        self.unmoved("沒有角色再補一次", x, who, before)
        self.send_hook("沒有角色 付款 Y", self.note(y, who, self.amt("large"), dry_run=dry, tx=7013))
        self.order_line("沒有角色 付款之後 Y", y, who)
        self.call(who, "POST", "/api/character", {"name": who, "gender": "男"})
        before, want = self.paid_of(who), self.pack_want(x)
        self.mend_try(ADMIN, x, why, "建角色之後")
        self.credited("建角色之後補入帳", x, who, before, want)
        self.rows_of("建角色之後補入帳", x, who)
        self.order_line("建角色之後補入帳（message、updated_at 照程式印）", x, who)
        before = self.paid_of(who)
        self.send_hook("沒入過帳的單退款 Y", self.note(y, who, self.amt("large"), kind="refund", dry_run=dry, tx=7014))
        got = self.one(y)
        after = self.paid_of(who)
        emit("沒入過帳的單退款之後 Y", [[got["state"], got["message"]] if got else None, after, [r.ref for r in self.lines_of(who, y)]])
        if self.on() and (got is None or got["state"] != "refunded" or got["message"] != routes.REFUND_NONE or after != before
                          or self.lines_of(who, y)):
            raise RuntimeError(f"strongbox 沒入過帳的單退款：單 {y} 不對（小檔 {got}，前 {before}，後 {after}）")
        before = self.snap(y, who)
        self.mend_try(ADMIN, y, why, "沒入過帳的單已經退款")
        self.unmoved("沒入過帳的單已經退款再補", y, who, before)


register_track("strongbox", StrongboxScenario, (("tianxia/features/topup/rules.py",), ('NOTE = "儲值 {amt} 元"', 'NOTE = "儲值 {amt} 元！"')), "season21",
               covers=("battle", "bounties", "checkin", "codex", "difang", "figure_acts", "looks", "mail", "mall", "socialize",
                       "territory_acts", "titles", "topup", "unfold", "yiwen", "zhuan"))
