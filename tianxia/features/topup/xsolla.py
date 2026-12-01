"""Xsolla 的串接（Pay Station；Joy 2026-12-01「改成用Xsolla好了」）。只有兩樣：開單時跟 Xsolla 換一張付款 token、
驗 Xsolla 打回來的 webhook 簽章。純函式，只有 create_token 連網路（殼那一側在 routes 叫，不在行動鎖裡）。

照 Xsolla 開發者文件（2026-12-01 讀的）：
- 換 token：POST https://api.xsolla.com/merchant/v2/merchants/{merchant_id}/token，Basic 認證（帳號 merchant_id、密碼 API key），
  回 {"token": ...}；付款頁 https://secure.xsolla.com/paystation4/?token=<token>（測試環境 sandbox-secure.xsolla.com，body 帶 settings.mode "sandbox"）。
- webhook：標頭 Authorization: Signature <sha1(原始 body + 專案的 webhook 密鑰)>（小寫十六進位）；成功回 204；
  簽章不對、不認得的玩家、金額不對回 400 {"error": {"code": "INVALID_SIGNATURE" / "INVALID_USER" / "INCORRECT_AMOUNT" / "INCORRECT_INVOICE", "message": ...}}。
Joy 拿到帳號第一次實測時要再對的：Basic 認證那一對、付款 webhook 裡單號放在哪（transaction.external_id；另外帶 custom_parameters.order_no 當備用）、
purchase.checkout 的金額欄位。對不上改這一檔。
- settings.language 只收兩個小寫字母（12/02 第一次實測 422 才知道）：繁體中文是 "tw"、簡體 "cn"。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.request

API = "https://api.xsolla.com/merchant/v2/merchants/{merchant_id}/token"
PAYSTATION = {True: "https://sandbox-secure.xsolla.com/paystation4/?token={token}", False: "https://secure.xsolla.com/paystation4/?token={token}"}
TIMEOUT = 15  # 秒；換 token 是玩家按「去付款」那一下等的


class XsollaError(Exception):
    """換 token 失敗（網路、認證、參數）。訊息只進 log，不給玩家看。"""


def token_body(keys: dict, *, sandbox: bool, order_no: str, user_id: str, amt: int, return_url: str, language: str = "tw") -> dict:
    """換 token 的 body：固定金額（新台幣 amt 元）、我們的單號當 external_id，另外塞進 custom_parameters 當備用。"""
    body = {
        "user": {"id": {"value": str(user_id)}, "country": {"value": "TW", "allow_modify": True}},  # 伺服器換 token 要帶國家或 IP（文件）
        "settings": {"project_id": int(keys["project_id"]), "external_id": order_no, "currency": "TWD", "language": language,
                     "return_url": return_url, "redirect_policy": {"redirect_conditions": "any", "delay": 0}},
        "purchase": {"checkout": {"amount": int(amt), "currency": "TWD"}},
        "custom_parameters": {"order_no": order_no},
    }
    if sandbox:
        body["settings"]["mode"] = "sandbox"
    return body


def _post_json(url: str, body: dict, auth: str) -> dict:
    """真的連 Xsolla（測試把這一支換掉）。"""
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            return json.loads(res.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        raise XsollaError(f"HTTP {e.code}: {e.read()[:1500]!r}") from e
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise XsollaError(str(e)) from e


def create_token(keys: dict, body: dict) -> str:
    auth = base64.b64encode(f"{keys['merchant_id']}:{keys['api_key']}".encode()).decode()
    got = _post_json(API.format(merchant_id=int(keys["merchant_id"])), body, auth)
    token = got.get("token") if isinstance(got, dict) else None
    if not isinstance(token, str) or not token:
        raise XsollaError(f"no token in reply: {str(got)[:200]}")
    return token


def pay_url(token: str, sandbox: bool) -> str:
    return PAYSTATION[bool(sandbox)].format(token=urllib.request.quote(token, safe=""))


def signature(raw: bytes, secret: str) -> str:
    return hashlib.sha1(raw + secret.encode("utf-8")).hexdigest()


def signed(raw: bytes, header: str | None, secret: str) -> bool:
    """Authorization 標頭是不是 Xsolla 簽的（常數時間比對）。"""
    if not header or not secret:
        return False
    scheme, _, got = header.strip().partition(" ")
    return scheme.lower() == "signature" and hmac.compare_digest(got.strip().lower(), signature(raw, secret))


def error(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}
