"""儲值的伺服器那一側（tianxia/features/topup/routes.py）：關著全部 404；開著開得了單、拿到送去藍新的表；
藍新打回來的通知驗過簽章才入帳、入的是元寶（paid）、同一張單通知兩次只入一次、金額不對不入、偽造的不入；
付完回來那一下也入帳（通知慢到時）、ATM 取號記下帳號；測試環境只有管理者開得了單；看不到別人的單。"""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

import server
from tianxia.characters import name_key
from tianxia.database import open_database
from tianxia.features.topup import keys as keyfile
from tianxia.features.topup import newebpay
from tianxia.wallet import Wallet

KEYS = {"merchant_id": "MS100000001", "hash_key": "k" * 32, "hash_iv": "v" * 16}


@pytest.fixture(autouse=True)
def fresh_server(monkeypatch, tmp_path):
    from tianxia import accounts

    monkeypatch.setattr(accounts, "SCRYPT_PARAMS", {"n": 2, "r": 1, "p": 1, "dklen": 32})
    monkeypatch.setattr(server.CONTENT.config, "auto_open_first_season", True)
    monkeypatch.setattr(server.CONTENT.config, "admins", list(server.CONTENT.config.admins))
    monkeypatch.setattr(server.CONTENT.config.mall, "enabled", True)
    monkeypatch.setattr(server.CONTENT.config.topup, "enabled", True)
    key_file = tmp_path / "payment.json"
    key_file.write_text(json.dumps({"newebpay": {"test": KEYS}}), encoding="utf-8")
    monkeypatch.setattr(keyfile, "KEY_FILE", key_file)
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


def _reply(order_no: str, amt: int, status="SUCCESS", **extra) -> dict:
    """照藍新的格式組一張打回來的表（RespondType＝JSON）。"""
    result = {"MerchantID": KEYS["merchant_id"], "Amt": amt, "MerchantOrderNo": order_no, "TradeNo": "26112900001",
              "PaymentType": "CREDIT", "PayTime": "2026-11-29 23:59:00", **extra}
    text = json.dumps({"Status": status, "Message": "授權成功" if status == "SUCCESS" else "授權失敗", "Result": result})
    enc = newebpay._cipher(KEYS["hash_key"], KEYS["hash_iv"]).encryptor()
    info = (enc.update(newebpay._pad(text.encode())) + enc.finalize()).hex()
    return {"Status": status, "MerchantID": KEYS["merchant_id"], "Version": newebpay.VERSION, "TradeInfo": info,
            "TradeSha": newebpay.trade_sha(info, KEYS["hash_key"], KEYS["hash_iv"])}


def _order(client, pack="p150") -> dict:
    res = client.post("/api/topup/order", json={"pack": pack})
    assert res.status_code == 200, res.text
    return res.json()


def test_everything_is_404_when_off(monkeypatch):
    client = _player()
    monkeypatch.setattr(server.CONTENT.config.topup, "enabled", False)
    for res in (client.get("/api/topup"), client.post("/api/topup/order", json={"pack": "p150"}), client.get("/api/topup/order/T1"),
                client.post("/topup/notify", content=b"a=1"), client.post("/topup/return", content=b"a=1"),
                client.post("/topup/customer", content=b"a=1")):
        assert res.status_code == 404
    monkeypatch.setattr(server.CONTENT.config.topup, "enabled", True)
    monkeypatch.setattr(server.CONTENT.config.mall, "enabled", False)  # 商城關著：儲值也關
    assert client.get("/api/topup").status_code == 404


def test_main_carries_the_switch():
    client = _player()
    assert client.get("/api/main").json()["topup"] == {"on": True}


def test_the_page_and_the_form():
    client = _player()
    page = client.get("/api/topup").json()
    assert page["ready"] and page["sandbox"] and [p["id"] for p in page["packs"]] == ["p30", "p150", "p300", "p750", "p1500"]
    form = _order(client)
    assert form["action"].startswith("https://ccore.newebpay.com/") and set(form["fields"]) == {"MerchantID", "TradeInfo", "TradeSha", "Version"}
    assert client.get("/api/topup").json()["orders"][0]["state"] == "created"
    assert client.post("/api/topup/order", json={"pack": "nope"}).status_code == 400


def test_no_keys_means_not_ready(monkeypatch, tmp_path):
    monkeypatch.setattr(keyfile, "KEY_FILE", tmp_path / "missing.json")
    client = _player()
    page = client.get("/api/topup").json()
    assert page["ready"] is False and page["packs"] == [] and page["note"]
    assert client.post("/api/topup/order", json={"pack": "p150"}).status_code == 400


def test_a_paid_notice_credits_paid_coins_once():
    client = _player()
    no = _order(client)["order_no"]
    before = _coins()
    notify = TestClient(server.app)  # 藍新的伺服器：沒有 cookie
    assert notify.post("/topup/notify", data=_reply(no, 150)).text == "OK"
    assert notify.post("/topup/notify", data=_reply(no, 150)).status_code == 200  # 重送
    after = _coins()
    assert after["paid"] - before["paid"] == 600 and after["gift"] == before["gift"]
    assert client.get(f"/api/topup/order/{no}").json()["state"] == "paid"


def test_the_bonus_goes_with_it():
    client = _player()
    no = _order(client, "p750")["order_no"]
    TestClient(server.app).post("/topup/notify", data=_reply(no, 750))
    assert _coins()["paid"] == 3150


def test_wrong_amount_or_forgery_credits_nothing():
    client = _player()
    no = _order(client)["order_no"]
    notify = TestClient(server.app)
    assert notify.post("/topup/notify", data=_reply(no, 30)).status_code == 400  # 付了 30 想拿 150 的貨
    forged = {**_reply(no, 150), "TradeSha": "0" * 64}
    assert notify.post("/topup/notify", data=forged).status_code == 400
    assert notify.post("/topup/notify", data=_reply("T_unknown", 150)).status_code == 400
    assert _coins()["paid"] == 0
    assert client.get(f"/api/topup/order/{no}").json()["state"] == "created"


def test_a_failed_payment_is_recorded_and_credits_nothing():
    client = _player()
    no = _order(client)["order_no"]
    TestClient(server.app).post("/topup/notify", data=_reply(no, 150, status="CARD_FAIL"))
    assert _coins()["paid"] == 0 and client.get(f"/api/topup/order/{no}").json()["state"] == "failed"
    TestClient(server.app).post("/topup/notify", data=_reply(no, 150))  # 後來又付成了（藍新允許重試）：照樣入
    assert _coins()["paid"] == 600


def test_coming_back_credits_too_and_redirects():
    client = _player()
    no = _order(client)["order_no"]
    browser = TestClient(server.app, follow_redirects=False)  # 從藍新的網域 POST 回來：不帶登入 cookie
    res = browser.post("/topup/return", data=_reply(no, 150))
    assert res.status_code == 303 and res.headers["location"] == f"/?topup={no}"
    TestClient(server.app).post("/topup/notify", data=_reply(no, 150))  # 通知後到：不再入一次
    assert _coins()["paid"] == 600
    bad = browser.post("/topup/return", data={"TradeInfo": "ab", "TradeSha": "cd"})
    assert bad.status_code == 303 and bad.headers["location"] == "/?topup=bad"


def test_atm_number_then_payment():
    client = _player()
    no = _order(client)["order_no"]
    browser = TestClient(server.app, follow_redirects=False)
    took = _reply(no, 150, PaymentType="VACC", BankCode="822", CodeNo="1234567890123", ExpireDate="2026-12-02", PayTime="")
    assert browser.post("/topup/customer", data=took).status_code == 303
    o = client.get(f"/api/topup/order/{no}").json()
    assert o["state"] == "waiting" and o["atm"] == {"bank": "822", "account": "1234567890123", "expire": "2026-12-02"}
    assert _coins()["paid"] == 0
    TestClient(server.app).post("/topup/notify", data=_reply(no, 150, PaymentType="VACC"))
    assert _coins()["paid"] == 600 and client.get(f"/api/topup/order/{no}").json()["state"] == "paid"


def test_sandbox_is_admins_only():
    client = _player("liu_01", "柳無聲", admin=False)
    res = client.post("/api/topup/order", json={"pack": "p150"})
    assert res.status_code == 400 and "管理者" in res.json()["error"]


def test_others_orders_stay_hidden_and_renames_still_credit():
    shen = _player()
    no = _order(shen)["order_no"]
    other = _player("liu_01", "柳無聲", admin=False)
    assert other.get(f"/api/topup/order/{no}").status_code == 404
    db = open_database()
    with db.transaction() as conn:  # 開了單之後改了名（易名帖）：錢包的主人換了，元寶照新名號入
        conn.execute("UPDATE accounts SET character = ?, character_key = ? WHERE character_key = ?", ("沈青", name_key("沈青"), name_key("沈青衫")))
    TestClient(server.app).post("/topup/notify", data=_reply(no, 150))
    assert Wallet(db).balances(name_key("沈青"))["paid"] == 600


def test_too_many_open_orders(monkeypatch):
    monkeypatch.setattr(server.CONTENT.config.topup, "open_orders_max", 2)
    client = _player()
    _order(client), _order(client)
    assert client.post("/api/topup/order", json={"pack": "p150"}).status_code == 400
