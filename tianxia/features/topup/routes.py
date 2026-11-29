"""儲值的路由（殼掛的；只在殼掛的時候才 import，引擎與假人不載入 fastapi）。殼的東西照 shell.<名字> 當下讀，時鐘照 shell.time。

玩家（要登入、要有角色）：
- GET /api/topup：萬寶閣「儲值」那一頁：開了沒（金鑰讀得到）、面額、自己最近的單。
- POST /api/topup/order {pack}：開一張單，回瀏覽器要送去藍新的那張表 {order_no, action, fields}；網頁照它組表單送出（整頁換到藍新）。
- GET /api/topup/order/{order_no}：自己的一張單現在怎樣（付完回來、ATM 取號回來的那一頁輪它）。
藍新打回來的（不用登入：tests/core/shell_tables.NO_LOGIN_ROUTES 寫了理由；靠 TradeSha 認是藍新、靠單號認是哪一張）：
- POST /topup/notify：付款結果通知（藍新的伺服器打的）。成功就入帳；回 200 純文字。
- POST /topup/return：付完、刷卡失敗，瀏覽器被藍新送回來。成功也入帳（通知慢到或沒到時，回來那一下就先入；帳本編號不重複，不會入兩次）；
  轉到 /?topup=<單號>。這一下是從藍新的網域 POST 過來的，瀏覽器不帶 SameSite=Lax 的登入 cookie，所以不能要登入。
- POST /topup/customer：ATM 取了號（還沒轉帳），瀏覽器被送回來；記下轉帳帳號與期限，轉到 /?topup=<單號>。
都不拿行動鎖、不叫模型：入帳只寫帳本（核心 wallet 自己開交易）。開關關著（或商城關著）一律 404，先於登入。
測試環境（Config.topup.sandbox）只有管理者開得了單：刷測試卡不扣真錢，不准拿來印元寶。
"""
from __future__ import annotations

import datetime as dt
import logging

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import PlainTextResponse, RedirectResponse

from . import newebpay, rules
from .store import CREATED, FAILED, PAID, WAITING, OrderStore

TAIPEI = dt.timezone(dt.timedelta(hours=8))
DESC = "天下大勢 元寶 {coins}"  # 藍新付款頁與信用卡帳單上看得到的品名（50 字內）；待 joy 潤
NOT_READY = "儲值還沒開放，請稍候。"  # 待 joy 潤
TOO_MANY = "你還有好幾張沒付完的單，先付完或等一下再開新的。"  # 待 joy 潤
SANDBOX_ONLY_ADMIN = "儲值還在測試，暫時只有管理者能用。"  # 待 joy 潤
NO_PACK = "沒有這種面額。"  # 待 joy 潤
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
    """給玩家看的一張單（不給 account_id 與藍新的交易序號以外的內部欄位）。"""
    return {k: order.get(k) for k in ("order_no", "pack", "amt", "coins", "bonus", "state", "created_at", "paid_at", "pay_type", "atm", "sandbox")}


def _account_id(shell, request: Request) -> int:
    key = shell._account(request)
    aid = shell.account_store().account_id(key)
    if aid is None:
        raise HTTPException(401, "請先登入。")
    return aid


def settle(shell, form: dict, at: float) -> tuple[dict | None, str]:
    """藍新打回來的表 → (這張單, 結果)。結果："credited"、"already"、"no_owner"、"waiting"（ATM 取號）、"failed"、
    "bad"（簽章對不上、單號不認得、金額不對）。三條回來的路都走這裡，入帳只經 rules.credit。"""
    keys = rules.ready(shell.CONTENT)
    if keys is None:
        return None, "bad"
    try:
        got = newebpay.parse_result(form, keys)
    except newebpay.BadSignature as e:
        _log.warning("topup: rejected a callback (%s)", e)
        return None, "bad"
    res = got["result"]
    store = orders(shell)
    order = store.get(str(res.get("MerchantOrderNo") or ""))
    if order is None:
        _log.warning("topup: callback for an unknown order %r", res.get("MerchantOrderNo"))
        return None, "bad"
    try:
        amt = int(res.get("Amt"))
    except (TypeError, ValueError):
        amt = -1
    if amt != int(order["amt"]):
        _log.warning("topup: amount mismatch on %s (%r != %s)", order["order_no"], res.get("Amt"), order["amt"])
        return order, "bad"
    trade_no, pay_type = str(res.get("TradeNo") or "") or None, str(res.get("PaymentType") or "") or None
    if got["status"] != "SUCCESS":
        if order["state"] != PAID:
            store.mark(order["order_no"], FAILED, at, trade_no=trade_no, pay_type=pay_type, message=got["message"][:200])
        return store.get(order["order_no"]), "failed"
    if res.get("CodeNo") and not res.get("PayTime"):  # ATM 取號：給了轉帳帳號、還沒付
        atm = {"bank": str(res.get("BankCode") or ""), "account": str(res.get("CodeNo") or ""), "expire": str(res.get("ExpireDate") or "")}
        if order["state"] in (CREATED, WAITING):
            store.mark(order["order_no"], WAITING, at, trade_no=trade_no, pay_type=pay_type, atm=atm)
        return store.get(order["order_no"]), "waiting"
    outcome = rules.credit(shell.open_database(), order, at)
    store.mark(order["order_no"], PAID, at, trade_no=trade_no, pay_type=pay_type,
               message="帳號沒有角色，元寶還沒入" if outcome == "no_owner" else None)
    if outcome == "no_owner":
        _log.warning("topup: order %s paid but the account has no character; credit it by hand", order["order_no"])
    return store.get(order["order_no"]), outcome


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
        if store.open_count(aid, now - cfg.expire_days * 86400) >= cfg.open_orders_max:
            raise shell.GameError(TOO_MANY)
        order_no = rules.new_order_no(now)
        store.create(order_no, aid, pack, cfg.bonus_coin, cfg.sandbox, now)
        base = shell.public_base(request)
        expire = (dt.datetime.fromtimestamp(now, TAIPEI) + dt.timedelta(days=cfg.expire_days)).strftime("%Y%m%d")
        form = newebpay.checkout_form(
            keys, sandbox=cfg.sandbox, order_no=order_no, amt=pack["amt"], desc=DESC.format(coins=pack["coins"] + pack["bonus"]), now=now,
            notify_url=f"{base}/topup/notify", return_url=f"{base}/topup/return", customer_url=f"{base}/topup/customer",
            back_url=f"{base}/?topup={order_no}", methods=list(cfg.methods), expire_date=expire)
        return {"order_no": order_no, **form}

    @r.get("/api/topup/order/{order_no}")
    def api_topup_order_status(order_no: str, request: Request):
        _gate(shell)
        aid = _account_id(shell, request)
        order = orders(shell).get(order_no[:40])
        if order is None or order["account_id"] != aid:
            raise HTTPException(404)
        return _view(order)

    async def _form(request: Request) -> dict:
        return newebpay.read_form(await request.body())

    @r.post("/topup/notify")
    async def topup_notify(request: Request):
        _gate(shell)
        _order, outcome = settle(shell, await _form(request), shell.time.time())
        if outcome == "bad":
            raise HTTPException(400)
        return PlainTextResponse("OK")

    @r.post("/topup/return")
    async def topup_return(request: Request):
        _gate(shell)
        order, _outcome = settle(shell, await _form(request), shell.time.time())
        return RedirectResponse(f"/?topup={order['order_no'] if order else 'bad'}", status_code=303)

    @r.post("/topup/customer")
    async def topup_customer(request: Request):
        _gate(shell)
        order, _outcome = settle(shell, await _form(request), shell.time.time())
        return RedirectResponse(f"/?topup={order['order_no'] if order else 'bad'}", status_code=303)

    return r
