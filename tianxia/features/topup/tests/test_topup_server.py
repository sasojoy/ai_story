"""儲值的伺服器那一側（tianxia/features/topup/routes.py，金流商 Xsolla）：關著全部 404；開著開得了單、拿到 Xsolla 付款頁的網址；
webhook 驗過簽章才算數：查玩家、付款入帳（元寶 paid、重送只入一次）、金額不對不入、偽造的不入、測試付款不入正式的單、退款記下來；
換不到 token 的單記成沒付成；測試環境只有管理者開得了單；看不到別人的單。"""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

import server
from tianxia.characters import name_key
from tianxia.database import open_database
from tianxia.features.topup import keys as keyfile
from tianxia.features.topup import routes as topup_routes
from tianxia.features.topup import xsolla
from tianxia.wallet import Wallet

KEYS = {"merchant_id": 100001, "project_id": 200002, "api_key": "api-key-for-tests", "webhook_secret": "webhook-secret-for-tests"}
SENT: list[dict] = []


@pytest.fixture(autouse=True)
def fresh_server(monkeypatch, tmp_path):
    from tianxia import accounts

    monkeypatch.setattr(accounts, "SCRYPT_PARAMS", {"n": 2, "r": 1, "p": 1, "dklen": 32})
    monkeypatch.setattr(server.CONTENT.config, "auto_open_first_season", True)
    monkeypatch.setattr(server.CONTENT.config, "admins", list(server.CONTENT.config.admins))
    monkeypatch.setattr(server.CONTENT.config.mall, "enabled", True)
    monkeypatch.setattr(server.CONTENT.config.topup, "enabled", True)
    key_file = tmp_path / "payment.json"
    key_file.write_text(json.dumps({"xsolla": KEYS}), encoding="utf-8")
    monkeypatch.setattr(keyfile, "KEY_FILE", key_file)
    SENT.clear()

    def fake_post(url, body, auth):
        SENT.append({"url": url, "body": body, "auth": auth})
        return {"token": f"tok{len(SENT)}"}

    monkeypatch.setattr(xsolla, "_post_json", fake_post)
    for store in (server.LOGIN_FAILURES, server.SESSIONS, server.GAMES):
        store.clear()
    server.WORLD_GAME = None
    server.QUEUE = None
    yield
    for store in (server.LOGIN_FAILURES, server.SESSIONS, server.GAMES):
        store.clear()
    server.WORLD_GAME = None


def _player(login="shen_01", name="沈青衫", admin=True) -> TestClient:
    """建一個角色；admin 的話建好之後才把名號放進管理者名單（玩家不能取管理者的名號）：測試環境只有管理者開得了單。"""
    client = TestClient(server.app)
    client.post("/api/register", json={"login": login, "password": "secret-pw-12", "again": "secret-pw-12"})
    assert "error" not in client.post("/api/character", json={"name": name}).json()
    client.post("/api/do/skip_tutorial", json={})
    if admin:
        server.CONTENT.config.admins.append(name)
    return client


def _coins(name="沈青衫") -> dict:
    return Wallet(open_database()).balances(name_key(name))


def _order(client, pack="p150") -> dict:
    res = client.post("/api/topup/order", json={"pack": pack})
    assert res.status_code == 200, res.text
    return res.json()


def _user(no: str) -> str:
    return next(s["body"]["user"]["id"]["value"] for s in SENT if s["body"]["settings"]["external_id"] == no)


def _hook(note: dict, secret=KEYS["webhook_secret"], sign=None):
    raw = json.dumps(note).encode()
    sig = sign if sign is not None else xsolla.signature(raw, secret)
    return TestClient(server.app).post("/topup/xsolla", content=raw, headers={"Authorization": f"Signature {sig}", "Content-Type": "application/json"})


def _paid(no: str, amt=150, user=None, kind="payment", dry_run=1, **extra) -> dict:
    """照 Xsolla 的格式組一則付款 webhook。"""
    return {"notification_type": kind, "settings": {"project_id": KEYS["project_id"], "merchant_id": KEYS["merchant_id"]},
            "purchase": {"checkout": {"currency": "TWD", "amount": amt}}, "user": {"id": user or _user(no)},
            "transaction": {"id": 777, "external_id": no, "payment_method_name": "Visa", "dry_run": dry_run}, **extra}


def test_everything_is_404_when_off(monkeypatch):
    client = _player()
    monkeypatch.setattr(server.CONTENT.config.topup, "enabled", False)
    for res in (client.get("/api/topup"), client.post("/api/topup/order", json={"pack": "p150"}), client.get("/api/topup/order/T1"),
                client.post("/topup/xsolla", content=b"{}")):
        assert res.status_code == 404
    monkeypatch.setattr(server.CONTENT.config.topup, "enabled", True)
    monkeypatch.setattr(server.CONTENT.config.mall, "enabled", False)  # 商城關著：儲值也關
    assert client.get("/api/topup").status_code == 404


def test_main_carries_the_switch(monkeypatch, tmp_path):
    client = _player()
    assert client.get("/api/main").json()["topup"] == {"on": True}
    # 「＋儲值」只在按得下去時畫（介面檢查 2026-12-26）：測試環境只有管理者、沒金鑰誰都沒有
    player = _player(login="li_02", name="李青峰", admin=False)
    assert "topup" not in player.get("/api/main").json()
    monkeypatch.setattr(server.CONTENT.config.topup, "sandbox", False)
    assert player.get("/api/main").json()["topup"] == {"on": True}
    monkeypatch.setattr(keyfile, "KEY_FILE", tmp_path / "missing.json")
    assert "topup" not in client.get("/api/main").json()


def test_the_page_and_the_token():
    client = _player()
    page = client.get("/api/topup").json()
    assert page["ready"] and page["sandbox"] and [p["id"] for p in page["packs"]] == ["p90", "p150", "p300", "p750", "p1500", "p3000"]
    got = _order(client)
    assert got["url"] == "https://sandbox-secure.xsolla.com/paystation4/?token=tok1"
    sent = SENT[0]
    assert sent["url"] == f"https://api.xsolla.com/merchant/v2/merchants/{KEYS['merchant_id']}/token"
    body = sent["body"]
    assert body["settings"]["project_id"] == KEYS["project_id"] and body["settings"]["mode"] == "sandbox"
    assert body["settings"]["external_id"] == got["order_no"] and body["custom_parameters"] == {"order_no": got["order_no"]}
    assert body["purchase"]["checkout"] == {"amount": 150, "currency": "TWD"}
    assert body["settings"]["return_url"].endswith(f"/?topup={got['order_no']}")
    assert body["user"]["id"]["value"].startswith("a") and "沈" not in json.dumps(body, ensure_ascii=False)  # 名號不送出去
    assert client.get("/api/topup").json()["orders"][0]["state"] == "created"
    assert client.post("/api/topup/order", json={"pack": "nope"}).status_code == 400


def test_live_mode_uses_the_live_page(monkeypatch):
    monkeypatch.setattr(server.CONTENT.config.topup, "sandbox", False)
    got = _order(_player())
    assert got["url"].startswith("https://secure.xsolla.com/paystation4/?token=") and "mode" not in SENT[0]["body"]["settings"]


def test_no_keys_means_not_ready(monkeypatch, tmp_path):
    monkeypatch.setattr(keyfile, "KEY_FILE", tmp_path / "missing.json")
    client = _player()
    page = client.get("/api/topup").json()
    assert page["ready"] is False and page["packs"] == [] and page["note"]
    assert client.post("/api/topup/order", json={"pack": "p150"}).status_code == 400
    assert _hook({"notification_type": "user_validation", "user": {"id": "a1"}}).status_code == 400  # 沒金鑰驗不了簽章


def test_token_failure_marks_the_order(monkeypatch):
    client = _player()

    def down(url, body, auth):
        raise xsolla.XsollaError("HTTP 401")

    monkeypatch.setattr(xsolla, "_post_json", down)
    res = client.post("/api/topup/order", json={"pack": "p150"})
    assert res.status_code == 400 and res.json()["error"] == topup_routes.NO_LINK
    assert client.get("/api/topup").json()["orders"][0]["state"] == "failed"


def test_user_validation():
    client = _player()
    no = _order(client)["order_no"]
    assert _hook({"notification_type": "user_validation", "user": {"id": _user(no)}}).status_code == 204
    res = _hook({"notification_type": "user_validation", "user": {"id": "a99999"}})
    assert res.status_code == 400 and res.json()["error"]["code"] == "INVALID_USER"


def test_a_paid_webhook_credits_paid_coins_once():
    client = _player()
    no = _order(client)["order_no"]
    before = _coins()
    assert _hook(_paid(no)).status_code == 204
    assert _hook(_paid(no)).status_code == 204  # 重送
    assert _hook(_paid(no, kind="order_paid")).status_code == 204  # 另一種通知也帶到同一張：照樣只入一次
    after = _coins()
    assert after["paid"] - before["paid"] == 600 and after["gift"] == before["gift"]
    o = client.get(f"/api/topup/order/{no}").json()
    assert o["state"] == "paid" and o["pay_type"] == "Visa"


def test_the_order_number_can_come_from_custom_parameters():
    client = _player()
    no = _order(client)["order_no"]
    note = _paid(no)
    note["transaction"].pop("external_id")
    note["custom_parameters"] = {"order_no": no}
    assert _hook(note).status_code == 204 and _coins()["paid"] == 600


def _order_paid(no: str, amt="150.00", mode="sandbox") -> dict:
    """2025-01-22 以後開的專案只收這一種：付款資料包在 billing 底下、玩家在 user.external_id。"""
    return {"notification_type": "order_paid", "order": {"id": 9, "mode": mode, "currency": "TWD", "amount": amt, "status": "paid"},
            "user": {"external_id": _user(no)}, "items": [],
            "billing": {"notification_type": "payment", "transaction": {"id": 555, "external_id": no},
                        "custom_parameters": {"order_no": no}, "purchase": {"total": {"currency": "TWD", "amount": 150}}}}


def test_the_new_style_order_paid_credits_too(monkeypatch):
    client = _player()
    no = _order(client)["order_no"]
    assert _hook(_order_paid(no, amt="30.00")).json()["error"]["code"] == "INCORRECT_AMOUNT"
    assert _hook(_order_paid(no)).status_code == 204 and _coins()["paid"] == 600
    assert client.get(f"/api/topup/order/{no}").json()["state"] == "paid"
    monkeypatch.setattr(server.CONTENT.config.topup, "sandbox", False)
    live = _order(client)["order_no"]
    assert _hook(_order_paid(live)).status_code == 400  # order.mode sandbox：測試付款不入正式的單
    assert _hook(_order_paid(live, mode="default")).status_code == 204 and _coins()["paid"] == 1200


def test_the_bonus_goes_with_it():
    client = _player()
    no = _order(client, "p750")["order_no"]
    _hook(_paid(no, 750))
    assert _coins()["paid"] == 3150


def test_wrong_amount_forgery_and_strangers_credit_nothing():
    client = _player()
    no = _order(client)["order_no"]
    res = _hook(_paid(no, 30))  # 付了 30 想拿 150 的貨
    assert res.status_code == 400 and res.json()["error"]["code"] == "INCORRECT_AMOUNT"
    res = _hook(_paid(no), sign="0" * 40)
    assert res.status_code == 400 and res.json()["error"]["code"] == "INVALID_SIGNATURE"
    assert _hook(_paid(no), secret="someone-else").status_code == 400
    assert _hook(_paid("T_unknown", user="a1")).json()["error"]["code"] == "INCORRECT_INVOICE"
    assert _hook(_paid(no, user="a99999")).json()["error"]["code"] == "INVALID_USER"
    assert _coins()["paid"] == 0
    assert client.get(f"/api/topup/order/{no}").json()["state"] == "created"


def test_a_test_payment_never_credits_a_live_order(monkeypatch):
    monkeypatch.setattr(server.CONTENT.config.topup, "sandbox", False)
    client = _player()
    no = _order(client)["order_no"]
    assert _hook(_paid(no, dry_run=1)).status_code == 400 and _coins()["paid"] == 0
    assert _hook(_paid(no, dry_run=0)).status_code == 204 and _coins()["paid"] == 600


def test_a_refund_takes_the_coins_back():
    client = _player()
    no = _order(client, "p750")["order_no"]
    _hook(_paid(no, amt=750))
    assert _coins()["paid"] == 3150
    assert _hook({**_paid(no, amt=750), "notification_type": "refund"}).status_code == 204
    assert client.get(f"/api/topup/order/{no}").json()["state"] == "refunded"
    assert _coins()["paid"] == 0  # 本體＋加贈一起扣回
    assert _hook({**_paid(no, amt=750), "notification_type": "refund"}).status_code == 204  # 重送：不扣第二次
    assert _hook(_paid(no, amt=750)).status_code == 204  # 退款之後重送的付款通知：不再入、不改回 paid
    assert _coins()["paid"] == 0 and client.get(f"/api/topup/order/{no}").json()["state"] == "refunded"


def test_a_refund_after_spending_takes_what_is_left():
    """已經花掉的扣不回（餘額不准變負的）：扣剩下的、差額寫在單上給管理者看。"""
    client = _player()
    no = _order(client)["order_no"]
    _hook(_paid(no))
    Wallet(open_database()).post(name_key("沈青衫"), -400, "buy", "spent-0001", time=1.0, coin="paid")
    assert _hook({**_paid(no), "notification_type": "refund"}).status_code == 204
    assert _coins()["paid"] == 0
    order = next(o for o in client.post("/api/admin/topup").json()["orders"] if o["order_no"] == no)
    assert order["state"] == "refunded" and "扣回 200" in order["message"] and "還差 400" in order["message"]


def test_a_refund_before_payment_just_fails_the_order():
    client = _player()
    no = _order(client)["order_no"]
    assert _hook({**_paid(no), "notification_type": "order_canceled"}).status_code == 204
    assert client.get(f"/api/topup/order/{no}").json()["state"] == "failed" and _coins()["paid"] == 0
    # 付款通知晚到（Xsolla 重送）：不自動入帳，單上留一句給管理者（上線前檢查 2026-12-26）
    assert _hook(_paid(no)).status_code == 204
    assert client.get(f"/api/topup/order/{no}").json()["state"] == "failed" and _coins()["paid"] == 0
    assert "沒有自動入帳" in (topup_routes.orders(server).get(no)["message"] or "")


def test_admin_sees_orders_and_credits_a_missed_one():
    client = _player()
    no = _order(client)["order_no"]  # 付了錢、webhook 沒到
    rows = client.post("/api/admin/topup").json()["orders"]
    assert rows[0]["order_no"] == no and rows[0]["state"] == "created" and not rows[0]["credited"] and rows[0]["owner"]
    assert "原因" in client.post("/api/do/topup_credit", json={"order_no": no, "note": ""}).json()["message"]
    out = client.post("/api/do/topup_credit", json={"order_no": no, "note": "Xsolla 後台查到已付"}).json()
    assert "已補入帳" in out["message"] and _coins()["paid"] == 600
    again = client.post("/api/do/topup_credit", json={"order_no": no, "note": "再按一次"}).json()
    assert "早就入過" in again["message"] and _coins()["paid"] == 600  # 只入一次
    row = client.post("/api/admin/topup").json()["orders"][0]
    assert row["state"] == "paid" and row["credited"] and "管理者補入帳" in row["message"]
    assert _hook(_paid(no)).status_code == 204 and _coins()["paid"] == 600  # webhook 晚到：不重複入


def test_admin_tools_are_admins_only():
    client = _player()
    no = _order(client)["order_no"]
    other = _player("liu_01", "柳無聲", admin=False)
    assert other.post("/api/admin/topup").status_code == 403
    assert other.post("/api/do/topup_credit", json={"order_no": no, "note": "x"}).status_code in (400, 403)
    assert _coins()["paid"] == 0


def test_other_notifications_are_acknowledged():
    _player()
    assert _hook({"notification_type": "user_search", "user": {"public_id": "x"}}).status_code == 204


def test_sandbox_is_admins_only():
    client = _player("liu_01", "柳無聲", admin=False)
    res = client.post("/api/topup/order", json={"pack": "p150"})
    assert res.status_code == 400 and "管理者" in res.json()["error"] and SENT == []


def test_others_orders_stay_hidden_and_renames_still_credit():
    shen = _player()
    no = _order(shen)["order_no"]
    other = _player("liu_01", "柳無聲", admin=False)
    assert other.get(f"/api/topup/order/{no}").status_code == 404
    db = open_database()
    with db.transaction() as conn:  # 開了單之後改了名（易名帖）：錢包的主人換了，元寶照新名號入
        conn.execute("UPDATE accounts SET character = ?, character_key = ? WHERE character_key = ?", ("沈青", name_key("沈青"), name_key("沈青衫")))
    _hook(_paid(no))
    assert Wallet(db).balances(name_key("沈青"))["paid"] == 600


def test_too_many_open_orders(monkeypatch):
    monkeypatch.setattr(server.CONTENT.config.topup, "open_orders_max", 2)
    client = _player()
    _order(client), _order(client)
    assert client.post("/api/topup/order", json={"pack": "p150"}).status_code == 400
