"""儲值的路由（殼掛的；只在殼掛的時候才 import，引擎與假人不載入 fastapi）。殼的東西照 shell.<名字> 當下讀，時鐘照 shell.time。

金流商是 Xsolla（Pay Station；Joy 2026-12-01「改成用Xsolla好了」）。
玩家（要登入、要有角色）：
- GET /api/topup：萬寶閣「儲值」那一頁：開了沒（金鑰讀得到）、面額、自己最近的單。
- POST /api/topup/order {pack}：開一張單、跟 Xsolla 換一張付款 token，回 {order_no, url}；網頁整頁換到那個網址（Xsolla 的付款頁）。
  付完 Xsolla 把瀏覽器送回 /?topup=<單號>（return_url，GET，網頁輪下一條）。
- GET /api/topup/order/{order_no}：自己的一張單現在怎樣。
Xsolla 打回來的（不用登入：tests/core/shell_tables.NO_LOGIN_ROUTES 寫了理由；靠簽章認是 Xsolla、靠單號認是哪一張）：
- POST /topup/xsolla：webhook。user_validation（這個玩家在不在）、payment／order_paid（付好了：比金額、入帳）、refund／order_canceled（記成退款、
  把入的元寶扣回〔rules.take_back；已經花掉的扣不回，差額寫在單上〕）；其他種類回 204 不做事。
管理者（第二批）：
- POST /api/admin/topup：最近的單（誰、多少、狀態、有沒有入帳）。
- /api/do/topup_credit {order_no, note}：補入帳（付了錢卻沒入的：webhook 沒到、當時帳號沒有角色）；原因必填，寫在單上。
換 token 要連網路：不拿行動鎖、不叫模型；入帳只寫帳本（核心 wallet 自己開交易）。開關關著（或商城關著）一律 404，先於登入。
測試環境（Config.topup.sandbox）只有管理者開得了單：刷測試卡不扣真錢，不准拿來印元寶。測試付款（dry_run）不准入正式的單。
"""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Body, HTTPException, Request

from tianxia.core import identity_base
from tianxia.core.features import AdminTool
from fastapi.responses import JSONResponse, Response

from . import rules, xsolla
from .store import CREATED, FAILED, PAID, REFUNDED, OrderStore

NOT_READY = "儲值還沒開放，請稍候。"  # 待 joy 潤
TOO_MANY = "你還有好幾張沒付完的單，等一下再開新的。"  # 待 joy 潤
SANDBOX_ONLY_ADMIN = "儲值還在測試，暫時只有管理者能用。"  # 待 joy 潤
NO_PACK = "沒有這種面額。"  # 待 joy 潤
NO_LINK = "付款頁暫時連不上，請稍後再試。"  # 待 joy 潤
# 寫在單上（管理頁看得到）的幾句
REFUND_TAKEN = "Xsolla 退款，扣回 {taken} 元寶"
REFUND_SHORT = "Xsolla 退款，扣回 {taken} 元寶；還差 {short} 已經花掉了"
REFUND_NONE = "Xsolla 退款（這張單沒入過帳）"
CREDIT_NOTE = "管理者補入帳（{admin}）：{note}"
LATE_PAYMENT = "付款通知在退款／取消之後才到，沒有自動入帳；先到 Xsolla 後台確認這筆真的付了、沒退，再按補入帳"
_log = logging.getLogger(__name__)


def store_path(shell):
    db = shell.default_path()
    return db.with_name(f"{db.stem}-topup.sqlite")


def orders(shell) -> OrderStore:
    return OrderStore(store_path(shell))


def _gate(shell) -> None:
    if not rules.on(shell.CONTENT):
        raise HTTPException(404)


def _view(order: dict) -> dict:
    """給玩家看的一張單（不給 account_id、交易序號這些內部欄位）。"""
    return {k: order.get(k) for k in ("order_no", "pack", "amt", "coins", "bonus", "state", "created_at", "paid_at", "pay_type", "sandbox")}


def _account_id(shell, request: Request) -> int:
    key = shell._account(request)
    aid = shell.account_store().account_id(key)
    if aid is None:
        raise HTTPException(401, "請先登入。")
    return aid


def _user_id(account_id: int) -> str:
    """給 Xsolla 的玩家編號：帳號編號（不給名號：名號會改、也不想送出去）。"""
    return f"a{int(account_id)}"


def _account_of(user_id) -> int | None:
    text = str(user_id or "")
    return int(text[1:]) if text.startswith("a") and text[1:].isdigit() else None


def _bad(code: str, message: str) -> JSONResponse:
    return JSONResponse(xsolla.error(code, message), status_code=400)


def _d(x) -> dict:
    return x if isinstance(x, dict) else {}


def _parts(note: dict) -> tuple[dict, dict, dict, dict]:
    """(transaction, purchase, custom_parameters, order)：舊式的 payment 放在最上層；2025-01-22 以後開的專案只有 order_paid，
    付款資料包在 billing 底下、訂單在 order。兩種都認。"""
    bill = _d(note.get("billing"))
    tx = _d(note.get("transaction")) or _d(bill.get("transaction"))
    purchase = _d(note.get("purchase")) or _d(bill.get("purchase"))
    custom = _d(note.get("custom_parameters")) or _d(bill.get("custom_parameters"))
    return tx, purchase, custom, _d(note.get("order"))


def _order_no(note: dict) -> str:
    tx, _purchase, custom, _order = _parts(note)
    return str(tx.get("external_id") or custom.get("order_no") or "")[:40]


def _user_of(note: dict):
    """玩家編號：payment、user_validation 在 user.id；order_paid、order_canceled 在 user.external_id。"""
    user = _d(note.get("user")) or _d(_d(note.get("billing")).get("user"))
    return user.get("external_id") or user.get("id")


def _amount_ok(note: dict, order: dict) -> bool:
    """寫了新台幣金額就要等於這張單的金額（簽章已經驗過；這一道擋自己這邊的設定錯）：先看 purchase.checkout，再看 order 的 amount、currency。
    都沒寫、或幣別不是新台幣（Xsolla 換算過的）就不擋，log 一行。"""
    _tx, purchase, _custom, xorder = _parts(note)
    checkout = _d(purchase.get("checkout"))
    got = checkout if checkout.get("amount") is not None else xorder
    if got.get("amount") is None or str(got.get("currency") or "TWD").upper() != "TWD":
        _log.info("topup: no TWD amount to check on %s", order["order_no"])
        return True
    try:
        amount = float(got.get("amount"))
    except (TypeError, ValueError):
        return False
    return abs(amount - int(order["amt"])) < 0.005


def _test_payment(note: dict) -> bool:
    tx, _purchase, _custom, xorder = _parts(note)
    return bool(tx.get("dry_run")) or str(xorder.get("mode") or "") == "sandbox"


def settle(shell, note: dict, at: float) -> tuple[int, dict | None]:
    """一則簽章已經驗過的 webhook → (HTTP 狀態碼, 錯誤 body 或 None)。入帳只經 rules.credit。"""
    kind = str(note.get("notification_type") or "")
    aid = _account_of(_user_of(note))
    if kind == "user_validation":
        if aid is None or rules.owner_of(shell.open_database(), aid) is None:
            return 400, xsolla.error("INVALID_USER", "Invalid user")
        return 204, None
    if kind not in ("payment", "order_paid", "refund", "order_canceled"):
        return 204, None
    store = orders(shell)
    order = store.get(_order_no(note))
    if order is None:
        _log.warning("topup: webhook %s for an unknown order %r", kind, _order_no(note))
        return 400, xsolla.error("INCORRECT_INVOICE", "Unknown order")
    if aid is not None and aid != order["account_id"]:
        _log.warning("topup: webhook %s for %s names another user", kind, order["order_no"])
        return 400, xsolla.error("INVALID_USER", "Invalid user")
    tx = _parts(note)[0]
    trade_no = str(tx.get("id") or "") or None
    if kind in ("refund", "order_canceled"):
        if order["state"] == PAID:
            result, taken, short = rules.take_back(shell.open_database(), order, at)
            message = (REFUND_SHORT.format(taken=taken, short=short) if short else REFUND_TAKEN.format(taken=taken)) if result == "taken" \
                else REFUND_NONE if result in ("none", "no_owner") else None
            store.mark(order["order_no"], REFUNDED, at, trade_no=trade_no, message=message)
            if short:
                _log.warning("topup: order %s refunded; %s coins already spent, could not take them back", order["order_no"], short)
        elif order["state"] == CREATED:
            store.mark(order["order_no"], FAILED, at, trade_no=trade_no)
        return 204, None
    if not _amount_ok(note, order):
        _log.warning("topup: amount mismatch on %s: %r", order["order_no"], note.get("purchase"))
        return 400, xsolla.error("INCORRECT_AMOUNT", "Amount mismatch")
    if _test_payment(note) and not order["sandbox"]:
        _log.warning("topup: test payment for a live order %s", order["order_no"])
        return 400, xsolla.error("INVALID_PARAMETER", "Test payment for a live order")
    if order["state"] == REFUNDED:
        return 204, None
    if order["state"] == FAILED:  # 先收到退款／取消（或換 token 就失敗了）才收到付款：不自動入帳，留一句等管理者到 Xsolla 後台對過再補（上線前檢查 2026-12-26）
        _log.warning("topup: payment for failed order %s; not credited, check Xsolla and credit by hand", order["order_no"])
        store.mark(order["order_no"], FAILED, at, trade_no=trade_no, message=LATE_PAYMENT)
        return 204, None
    outcome = rules.credit(shell.open_database(), order, at)
    store.mark(order["order_no"], PAID, at, trade_no=trade_no, pay_type=str(tx.get("payment_method_name") or "")[:40] or None,
               message="帳號沒有角色，元寶還沒入" if outcome == "no_owner" else None)
    if outcome == "no_owner":
        _log.warning("topup: order %s paid but the account has no character; credit it by hand", order["order_no"])
    return 204, None


def _admin_view(order: dict, db) -> dict:
    """管理頁的一張單：多帳號、交易序號、有沒有入帳、單上的那一句。"""
    out = _view(order)
    out.update({k: order.get(k) for k in ("account_id", "trade_no", "message", "updated_at")})
    out["credited"] = rules.credited(db, order["order_no"])
    out["owner"] = rules.owner_of(db, order["account_id"])
    return out


def admin_orders(shell, limit: int = 50) -> list[dict]:
    db = shell.open_database()
    return [_admin_view(o, db) for o in orders(shell).recent(limit)]


def admin_credit(shell, game, order_no: str, note: str) -> list[str]:
    """管理者補入帳：付了錢卻沒入的單（webhook 沒到、當時帳號沒有角色）。退款了的不補；已經入過的回一句；原因必填、寫在單上。
    沒有收到付款通知的單先到 Xsolla 後台確認真的付了再按（這一支不問 Xsolla）。"""
    if not game.is_admin():
        return game._log(["（只有管理者能補入帳。）"])
    note = (note or "").strip()
    if not note:
        return game._log(["（先填原因：會寫在單上。）"])
    store = orders(shell)
    order = store.get((order_no or "").strip()[:40])
    if order is None:
        return game._log(["（沒有這張單。）"])
    if order["state"] == REFUNDED:
        return game._log(["（這張單已經退款，不補。）"])
    at = shell.time.time()
    outcome = rules.credit(shell.open_database(), order, at)
    if outcome == "no_owner":
        return game._log(["（這個帳號還沒有角色，元寶沒地方入。等他建好角色再補。）"])
    store.mark(order["order_no"], PAID, at, message=CREDIT_NOTE.format(admin=game.state.player.name, note=note[:100]))
    if outcome == "already":
        return game._log([f"這張單早就入過帳了（{order['coins']} 元寶），只把單記成已付。"])
    return game._log([f"已補入帳：{order['order_no']}，{order['coins'] + int(order.get('bonus') or 0)} 元寶。"])


def admin_tools(shell) -> dict[str, AdminTool]:
    """管理者的儲值工具：補入帳（看單是 POST /api/admin/topup）。開關關著 404，先於登入；跟季無關，暫停中也做得了。"""
    return {"topup_credit": AdminTool(lambda: _gate(shell), lambda g, b: admin_credit(
        shell, g, str(b.get("order_no", ""))[:40], str(b.get("note", ""))[:100]))}


def router(shell) -> APIRouter:
    r = APIRouter()

    @r.get("/api/topup")
    def api_topup(request: Request):
        _gate(shell)
        aid = _account_id(shell, request)
        cfg = shell.CONTENT.config.topup
        ready = rules.ready(shell.CONTENT) is not None
        return {"ready": ready, "sandbox": cfg.sandbox, "packs": rules.packs(shell.CONTENT) if ready else [],
                "orders": [_view(o) for o in orders(shell).of_account(aid, 10)], "note": None if ready else NOT_READY}

    @r.post("/api/topup/order")
    def api_topup_order(request: Request, body: dict = Body(...)):
        _gate(shell)
        game = shell._game(request)  # 要有角色（元寶入在角色的錢包）
        aid = _account_id(shell, request)
        cfg = shell.CONTENT.config.topup
        keys = rules.ready(shell.CONTENT)
        if keys is None:
            raise shell.GameError(NOT_READY)
        if cfg.sandbox and not game.is_admin():
            raise shell.GameError(SANDBOX_ONLY_ADMIN)
        pack = rules.pack(shell.CONTENT, str(body.get("pack") or "")[:20])
        if pack is None:
            raise shell.GameError(NO_PACK)
        now = shell.time.time()
        store = orders(shell)
        if store.open_count(aid, now - cfg.open_hours * 3600) >= cfg.open_orders_max:
            raise shell.GameError(TOO_MANY)
        order_no = rules.new_order_no(now)
        store.create(order_no, aid, pack, cfg.bonus_coin, cfg.sandbox, now)
        body = xsolla.token_body(keys, sandbox=cfg.sandbox, order_no=order_no, user_id=_user_id(aid), amt=pack["amt"],
                                 return_url=f"{shell.public_base(request)}/?topup={order_no}")
        try:
            token = xsolla.create_token(keys, body)
        except xsolla.XsollaError as e:
            _log.warning("topup: token for %s failed: %s", order_no, e)
            store.mark(order_no, FAILED, now, message="換不到付款 token")
            raise shell.GameError(NO_LINK) from e
        return {"order_no": order_no, "url": xsolla.pay_url(token, cfg.sandbox)}

    @r.get("/api/topup/order/{order_no}")
    def api_topup_order_status(order_no: str, request: Request):
        _gate(shell)
        aid = _account_id(shell, request)
        order = orders(shell).get(order_no[:40])
        if order is None or order["account_id"] != aid:
            raise HTTPException(404)
        return _view(order)

    @r.post("/topup/xsolla")
    async def topup_xsolla(request: Request):
        _gate(shell)
        keys = rules.ready(shell.CONTENT)
        raw = await request.body()
        if keys is None or not xsolla.signed(raw, request.headers.get("authorization"), keys["webhook_secret"]):
            return _bad("INVALID_SIGNATURE", "Invalid signature")
        try:
            note = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return _bad("INVALID_PARAMETER", "Bad JSON")
        if not isinstance(note, dict):
            return _bad("INVALID_PARAMETER", "Bad JSON")
        status, err = settle(shell, note, shell.time.time())
        return JSONResponse(err, status_code=status) if err else Response(status_code=status)

    @r.post("/api/admin/topup")
    def api_admin_topup(request: Request):
        """管理者看最近的單（admin_orders）。identity 開著時要密碼登入、近期驗過（同 /api/admin/mall）。"""
        _gate(shell)
        game = shell._game(request)
        if not game.is_admin() or not identity_base.admin_session_ok(shell.CONTENT, request.cookies.get(shell.COOKIE), shell.time.time):
            raise HTTPException(403)
        return {"orders": admin_orders(shell)}

    return r
