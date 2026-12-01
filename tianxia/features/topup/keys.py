"""Xsolla 的金鑰：跑伺服器那一份程式的 .local/payment.json（.local/ 在 .gitignore 裡，不進版控、不貼在對話裡）。

格式（四個值都從 Xsolla 的 Publisher Account 抄；測試與正式用同一組，測試環境靠開單時帶 mode "sandbox"，照 Config.topup.sandbox）：
    {"xsolla": {"merchant_id": 123456, "project_id": 234567, "api_key": "...", "webhook_secret": "..."}}
merchant_id、project_id 是數字（寫成字串也收）；api_key 是公司設定裡「API keys」新建的那一把；webhook_secret 是專案設定「Webhooks」那一頁的密鑰。
檔案不在、讀不了、少一個、格式不對都回 None：儲值當作沒開（頁面寫「儲值還沒開放」）。每次現讀（檔案很小）：主機換金鑰不用重開伺服器。
"""
from __future__ import annotations

import json
from pathlib import Path

KEY_FILE = Path(__file__).resolve().parents[3] / ".local" / "payment.json"


def _num(v) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int) and v > 0:
        return v
    if isinstance(v, str) and v.strip().isdigit() and int(v) > 0:
        return int(v)
    return None


def read(path: Path | None = None) -> dict | None:
    try:
        data = json.loads(Path(path or KEY_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    block = data.get("xsolla") if isinstance(data, dict) else None
    if not isinstance(block, dict):
        return None
    mid, pid = _num(block.get("merchant_id")), _num(block.get("project_id"))
    key, secret = block.get("api_key"), block.get("webhook_secret")
    if mid is None or pid is None or not all(isinstance(x, str) and x.strip() and x.isascii() for x in (key, secret)):
        return None
    return {"merchant_id": mid, "project_id": pid, "api_key": key.strip(), "webhook_secret": secret.strip()}
