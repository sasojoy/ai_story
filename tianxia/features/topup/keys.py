"""藍新的金鑰：跑伺服器那一份程式的 .local/payment.json（.local/ 在 .gitignore 裡，不進版控、不貼在對話裡）。

格式（測試與正式各一組，照 Config.topup.sandbox 挑；只放用得到的那一組也可以）：
    {"newebpay": {"test": {"merchant_id": "...", "hash_key": "<32 字>", "hash_iv": "<16 字>"},
                  "live": {"merchant_id": "...", "hash_key": "...", "hash_iv": "..."}}}
檔案不在、讀不了、格式不對、長度不對都回 None：儲值當作沒開（頁面寫「儲值還沒開放」，路由照樣 404 前先過開關）。
每次現讀（檔案很小）：主機換金鑰不用重開伺服器。
"""
from __future__ import annotations

import json
from pathlib import Path

KEY_FILE = Path(__file__).resolve().parents[3] / ".local" / "payment.json"


def read(sandbox: bool, path: Path | None = None) -> dict | None:
    try:
        data = json.loads(Path(path or KEY_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    block = data.get("newebpay") if isinstance(data, dict) else None
    keys = block.get("test" if sandbox else "live") if isinstance(block, dict) else None
    if not isinstance(keys, dict):
        return None
    mid, key, iv = (keys.get(k) for k in ("merchant_id", "hash_key", "hash_iv"))
    if not all(isinstance(x, str) and x.isascii() for x in (mid, key, iv)) or not mid or len(key) != 32 or len(iv) != 16:
        return None
    return {"merchant_id": mid, "hash_key": key, "hash_iv": iv}
