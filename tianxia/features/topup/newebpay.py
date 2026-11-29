"""藍新金流（NewebPay）幕前支付 MPG 的加解密與欄位（純函式：不讀時鐘、不連網路、不碰資料庫）。

照藍新「線上交易－幕前支付技術串接手冊」的做法（MPG 2.x）：
- 送出：瀏覽器用表單 POST 到 gateway_url，四格 MerchantID、TradeInfo、TradeSha、Version。
  TradeInfo＝交易參數照 URL query 串起來，用 AES-256-CBC（key＝HashKey 32 字、iv＝HashIV 16 字）加密、轉小寫十六進位；
  補位是藍新範例程式的 32 位元組一組（每一位元組的值＝補了幾個），不是 16。
  TradeSha＝SHA256("HashKey=<key>&<TradeInfo>&HashIV=<iv>") 轉大寫十六進位。
- 回來：付款完成通知（NotifyURL，藍新的伺服器打過來）、付完回到網站（ReturnURL）、ATM 取號（CustomerURL，瀏覽器打過來）
  三種都是表單 POST，帶 Status、MerchantID、TradeInfo、TradeSha（Version 看情形）。先比 TradeSha、再解 TradeInfo
  （RespondType＝JSON 時是一段 JSON：{Status, Message, Result: {...}}）。

**跟手冊再對一次的地方**（Joy 申請到測試帳號、拿到最新版手冊時，開發照著核對，對不上照手冊改這個檔）：VERSION 的值、
Email 這一格能不能空著（現在送 EmailModify=1 讓付款人自己填）、Result 裡 ATM 取號那幾格的名字（BankCode、CodeNo、ExpireDate）。
"""
from __future__ import annotations

import hashlib
import hmac
import json
from urllib.parse import parse_qsl, urlencode

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

GATEWAY = {True: "https://ccore.newebpay.com/MPG/mpg_gateway", False: "https://core.newebpay.com/MPG/mpg_gateway"}  # sandbox → 網址
VERSION = "2.2"  # 待對照手冊
BLOCK = 32  # 藍新範例的補位長度
ORDER_NO_MAX = 30
DESC_MAX = 50


class BadSignature(ValueError):
    """TradeSha 對不上、解不開、MerchantID 不是我們的：一律當作不是藍新送來的。"""


def _pad(raw: bytes) -> bytes:
    n = BLOCK - len(raw) % BLOCK
    return raw + bytes([n]) * n


def _unpad(raw: bytes) -> bytes:
    if not raw:
        raise BadSignature("空的")
    n = raw[-1]
    if not 1 <= n <= BLOCK or raw[-n:] != bytes([n]) * n:
        raise BadSignature("補位不對")
    return raw[:-n]


def _cipher(key: str, iv: str) -> Cipher:
    k, v = key.encode("ascii"), iv.encode("ascii")
    if len(k) != 32 or len(v) != 16:
        raise ValueError("HashKey 要 32 字、HashIV 要 16 字")
    return Cipher(algorithms.AES(k), modes.CBC(v))


def encrypt(params: dict, key: str, iv: str) -> str:
    enc = _cipher(key, iv).encryptor()
    data = _pad(urlencode(params).encode("utf-8"))
    return (enc.update(data) + enc.finalize()).hex()


def decrypt(trade_info: str, key: str, iv: str) -> str:
    try:
        raw = bytes.fromhex(trade_info.strip())
    except ValueError as e:
        raise BadSignature("不是十六進位") from e
    if not raw or len(raw) % 16:
        raise BadSignature("長度不對")
    dec = _cipher(key, iv).decryptor()
    text = _unpad(dec.update(raw) + dec.finalize())
    try:
        return text.decode("utf-8")
    except UnicodeDecodeError as e:
        raise BadSignature("解出來不是文字") from e


def trade_sha(trade_info: str, key: str, iv: str) -> str:
    return hashlib.sha256(f"HashKey={key}&{trade_info}&HashIV={iv}".encode("utf-8")).hexdigest().upper()


def checkout_form(keys: dict, *, sandbox: bool, order_no: str, amt: int, desc: str, now: float, notify_url: str,
                  return_url: str, customer_url: str, back_url: str, methods: list[str], expire_date: str) -> dict:
    """瀏覽器要 POST 的那一張表：{"action": 網址, "fields": {四格}}。keys 是 {merchant_id, hash_key, hash_iv}。"""
    if not order_no or len(order_no) > ORDER_NO_MAX or not order_no.replace("_", "").isalnum():
        raise ValueError("訂單編號只能英數與底線、最多 30 字")
    params = {
        "MerchantID": keys["merchant_id"], "RespondType": "JSON", "TimeStamp": str(int(now)), "Version": VERSION,
        "MerchantOrderNo": order_no, "Amt": str(int(amt)), "ItemDesc": desc[:DESC_MAX],
        "ReturnURL": return_url, "NotifyURL": notify_url, "CustomerURL": customer_url, "ClientBackURL": back_url,
        "Email": "", "EmailModify": "1", "LoginType": "0",
    }
    for m in methods:
        params[m] = "1"
    if "VACC" in methods:
        params["ExpireDate"] = expire_date  # Ymd；藍新的 ATM 繳費期限（Config.topup.expire_days 由呼叫端換成日期）
    info = encrypt(params, keys["hash_key"], keys["hash_iv"])
    return {"action": GATEWAY[bool(sandbox)], "fields": {
        "MerchantID": keys["merchant_id"], "TradeInfo": info, "TradeSha": trade_sha(info, keys["hash_key"], keys["hash_iv"]),
        "Version": VERSION}}


def read_form(body: bytes) -> dict:
    """application/x-www-form-urlencoded 的內容 → dict（同名只取最後一個）。不用 FastAPI 的 Form：那要另裝 python-multipart。"""
    try:
        return dict(parse_qsl(body.decode("utf-8"), keep_blank_values=True))
    except UnicodeDecodeError:
        return {}


def parse_result(form: dict, keys: dict) -> dict:
    """藍新打回來的表 → {"status", "message", "result": {...}}。TradeSha 對不上、解不開、MerchantID 不是我們的丟 BadSignature。"""
    info, sha = str(form.get("TradeInfo") or ""), str(form.get("TradeSha") or "")
    if not info or not hmac.compare_digest(sha.upper(), trade_sha(info, keys["hash_key"], keys["hash_iv"])):
        raise BadSignature("TradeSha 對不上")
    text = decrypt(info, keys["hash_key"], keys["hash_iv"])
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = {"Status": form.get("Status", ""), "Message": "", "Result": dict(parse_qsl(text, keep_blank_values=True))}
    result = data.get("Result") or {}
    if isinstance(result, str):  # 有的版本 Result 是再包一層的 JSON 字串
        try:
            result = json.loads(result)
        except json.JSONDecodeError:
            result = {}
    if str(result.get("MerchantID") or form.get("MerchantID") or "") != keys["merchant_id"]:
        raise BadSignature("MerchantID 不是我們的")
    return {"status": str(data.get("Status") or ""), "message": str(data.get("Message") or ""), "result": result}
