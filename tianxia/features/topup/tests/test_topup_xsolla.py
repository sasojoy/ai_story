"""Xsolla 的小函式（tianxia/features/topup/xsolla.py、keys.py）：簽章、付款頁網址、token body、金鑰檔。"""
from __future__ import annotations

import base64
import hashlib
import json

from tianxia.features.topup import keys as keyfile
from tianxia.features.topup import xsolla


def test_signature_is_sha1_of_body_and_secret():
    raw = b'{"notification_type":"payment"}'
    want = hashlib.sha1(raw + b"s3cret").hexdigest()
    assert xsolla.signature(raw, "s3cret") == want
    assert xsolla.signed(raw, f"Signature {want}", "s3cret") and xsolla.signed(raw, f"signature {want.upper()}", "s3cret")
    assert not xsolla.signed(raw + b" ", f"Signature {want}", "s3cret")
    assert not xsolla.signed(raw, f"Basic {want}", "s3cret") and not xsolla.signed(raw, None, "s3cret") and not xsolla.signed(raw, want, "")


def test_create_token_auth_and_reply(monkeypatch):
    seen = {}

    def fake(url, body, auth):
        seen.update(url=url, auth=auth)
        return {"token": "a/b"}

    monkeypatch.setattr(xsolla, "_post_json", fake)
    keys = {"merchant_id": 5, "project_id": 6, "api_key": "k"}
    assert xsolla.create_token(keys, {}) == "a/b"
    assert base64.b64decode(seen["auth"]).decode() == "5:k" and seen["url"].endswith("/merchants/5/token")
    assert xsolla.pay_url("a/b", True) == "https://sandbox-secure.xsolla.com/paystation4/?token=a%2Fb"
    monkeypatch.setattr(xsolla, "_post_json", lambda *a: {"nope": 1})
    try:
        xsolla.create_token(keys, {})
    except xsolla.XsollaError:
        pass
    else:
        raise AssertionError("no token should raise")


def test_token_body():
    body = xsolla.token_body({"project_id": 6}, sandbox=False, order_no="T1", user_id="a3", amt=300, return_url="https://x/?topup=T1")
    assert "mode" not in body["settings"] and body["purchase"]["checkout"] == {"amount": 300, "currency": "TWD"}
    assert body["settings"]["currency"] == "TWD" and body["settings"]["external_id"] == "T1"


def test_language_is_two_lowercase_letters():
    """Xsolla 的 schema 是 ^[a-z]{2}$；12/02 送 "zh-TW" 被回 422、付款頁開不了。繁體是 "tw"。"""
    import re
    lang = xsolla.token_body({"project_id": 6}, sandbox=True, order_no="T1", user_id="a3", amt=150, return_url="https://x/")["settings"]["language"]
    assert re.fullmatch(r"[a-z]{2}", lang) and lang == "tw"


def test_key_file(tmp_path):
    p = tmp_path / "payment.json"
    p.write_text(json.dumps({"xsolla": {"merchant_id": "12", "project_id": 34, "api_key": " k ", "webhook_secret": "w"}}), encoding="utf-8")
    assert keyfile.read(p) == {"merchant_id": 12, "project_id": 34, "api_key": "k", "webhook_secret": "w"}
    for bad in ({"xsolla": {"merchant_id": 12, "project_id": 34, "api_key": "k"}}, {"newebpay": {}}, {"xsolla": {"merchant_id": "x", "project_id": 1, "api_key": "k", "webhook_secret": "w"}}):
        p.write_text(json.dumps(bad), encoding="utf-8")
        assert keyfile.read(p) is None
    assert keyfile.read(tmp_path / "missing.json") is None
