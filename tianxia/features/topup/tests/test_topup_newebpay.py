"""藍新 MPG 的加解密（tianxia/features/topup/newebpay.py）：送出去的那張表解得回原本的參數、簽章對得上；
打回來的表簽章不對、商店代號不是我們的、補位壞了一律 BadSignature。"""
from __future__ import annotations

import hashlib
import json
from urllib.parse import parse_qsl

import pytest

from tianxia.features.topup import newebpay

KEYS = {"merchant_id": "MS100000001", "hash_key": "a" * 16 + "b" * 16, "hash_iv": "c" * 8 + "d" * 8}


def _form(**kw):
    base = dict(sandbox=True, order_no="T1abc", amt=150, desc="天下大勢 元寶 600", now=1_800_000_000.0,
                notify_url="https://x.test/topup/notify", return_url="https://x.test/topup/return",
                customer_url="https://x.test/topup/customer", back_url="https://x.test/?topup=T1abc",
                methods=["CREDIT", "VACC"], expire_date="20270118")
    base.update(kw)
    return newebpay.checkout_form(KEYS, **base)


def test_the_checkout_form_decrypts_back_to_the_order():
    form = _form()
    assert form["action"] == "https://ccore.newebpay.com/MPG/mpg_gateway"
    assert _form(sandbox=False)["action"] == "https://core.newebpay.com/MPG/mpg_gateway"
    f = form["fields"]
    assert set(f) == {"MerchantID", "TradeInfo", "TradeSha", "Version"} and f["MerchantID"] == KEYS["merchant_id"]
    expect = hashlib.sha256(f"HashKey={KEYS['hash_key']}&{f['TradeInfo']}&HashIV={KEYS['hash_iv']}".encode()).hexdigest().upper()
    assert f["TradeSha"] == expect
    params = dict(parse_qsl(newebpay.decrypt(f["TradeInfo"], KEYS["hash_key"], KEYS["hash_iv"])))
    assert params["MerchantOrderNo"] == "T1abc" and params["Amt"] == "150" and params["ItemDesc"] == "天下大勢 元寶 600"
    assert params["CREDIT"] == params["VACC"] == "1" and params["ExpireDate"] == "20270118"
    assert params["NotifyURL"].endswith("/topup/notify") and params["RespondType"] == "JSON"


def test_padding_is_a_32_byte_block():
    raw = bytes.fromhex(newebpay.encrypt({"a": "1"}, KEYS["hash_key"], KEYS["hash_iv"]))
    assert len(raw) == 32  # "a=1" 補到 32，不是 16
    assert newebpay.decrypt(raw.hex(), KEYS["hash_key"], KEYS["hash_iv"]) == "a=1"


def test_bad_order_numbers_are_refused():
    with pytest.raises(ValueError):
        _form(order_no="T-1")
    with pytest.raises(ValueError):
        _form(order_no="T" * 31)


def _reply(result: dict, status="SUCCESS", keys=KEYS):
    text = json.dumps({"Status": status, "Message": "ok", "Result": result})
    enc = newebpay._cipher(keys["hash_key"], keys["hash_iv"]).encryptor()
    info = (enc.update(newebpay._pad(text.encode())) + enc.finalize()).hex()
    return {"Status": status, "MerchantID": keys["merchant_id"], "TradeInfo": info,
            "TradeSha": newebpay.trade_sha(info, keys["hash_key"], keys["hash_iv"]), "Version": newebpay.VERSION}


def test_a_genuine_reply_parses():
    got = newebpay.parse_result(_reply({"MerchantID": KEYS["merchant_id"], "Amt": 150, "MerchantOrderNo": "T1abc", "TradeNo": "24"}), KEYS)
    assert got["status"] == "SUCCESS" and got["result"]["MerchantOrderNo"] == "T1abc"


def test_forged_replies_are_refused():
    good = _reply({"MerchantID": KEYS["merchant_id"], "Amt": 150, "MerchantOrderNo": "T1abc"})
    with pytest.raises(newebpay.BadSignature):
        newebpay.parse_result({**good, "TradeSha": "0" * 64}, KEYS)
    other = {"merchant_id": "MS999", "hash_key": KEYS["hash_key"], "hash_iv": KEYS["hash_iv"]}
    with pytest.raises(newebpay.BadSignature):  # 同一組金鑰（不可能，但守住）、別家的商店代號
        newebpay.parse_result(_reply({"MerchantID": "MS999", "Amt": 150, "MerchantOrderNo": "T1abc"}, keys=other), KEYS)
    with pytest.raises(newebpay.BadSignature):
        newebpay.parse_result({}, KEYS)
    with pytest.raises(newebpay.BadSignature):  # 簽章算對了、內容不是十六進位
        newebpay.parse_result({"TradeInfo": "zz", "TradeSha": newebpay.trade_sha("zz", KEYS["hash_key"], KEYS["hash_iv"])}, KEYS)


def test_read_form():
    assert newebpay.read_form(b"Status=SUCCESS&TradeInfo=ab&TradeSha=CD") == {"Status": "SUCCESS", "TradeInfo": "ab", "TradeSha": "CD"}
    assert newebpay.read_form(b"\xff\xfe") == {}
