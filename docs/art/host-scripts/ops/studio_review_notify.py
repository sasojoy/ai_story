"""畫坊有東西需要管理者處理時，到 Discord 頻道通知（Joy 2026-11-01；2026-11-02 補上「畫坊停手」那一類）。

兩類都通知：
  review  十張到齊、畫坊審過了，等你按上架
  stuck   畫坊三張都沒過、停手了（status 還是 pending、studio.failed 有話），等你按「再畫一次」或退回
          ——2026-11-02 補的：#3「魔教聖女」第一張連四次都被裁到頭，畫坊停手，但只盯 review 的版本沒通知到。

刻意放在 tianxia-ops（不進遊戲 repo），只用 Python 標準庫，不碰遊戲的 .venv。
Discord 走現成的中繼：.claude\\discord-relay\\relay.py send <頻道> -（token 在它自己的目錄，這支不碰）。
只唯讀開兩站的資料庫，不改遊戲資料。

通知過的記在 studio_review_seen.json（鍵帶類別與原因的指紋：重畫之後又失敗會再通知一次，同一個狀態不重複吵）；
訂單上架或退回之後就從紀錄裡消失。

用法：
    python studio_review_notify.py            # 看一輪，有新的就通知
    python studio_review_notify.py --dry      # 只印不發
    python studio_review_notify.py --ping     # 發一句測試，確認 Discord 這條路通
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
SEEN_FILE = HERE / "studio_review_seen.json"
RELAY = Path(r"C:\Users\User\.claude\discord-relay\relay.py")
CHANNEL = "1556674493567733830"
PYTHON = sys.executable

SITES = {  # 名字 → 資料庫
    "正式站": Path(r"C:\Users\User\Documents\ai_story-tianxia\saves\tianxia.db"),
    "測試站": Path(r"C:\Users\User\Documents\ai_story-tianxia\.claude\worktrees\jianfa\saves\test-develop.db"),
}
KINDS = {"look_order": "自建形象", "move_order": "招式光效"}
WHERE = "設定頁 → 管理者區 → 自建形象 → 看訂單"
REASON_MAX = 180  # 失敗原因貼多長（Discord 一則不要太長）


def jobs_of(db: Path) -> list[dict]:
    """這個資料庫裡要管理者處理的訂單（唯讀；沒有那張表、檔案不在都當沒有）。"""
    if not db.exists():
        return []
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    except sqlite3.Error:
        return []
    try:
        rows = conn.execute("SELECT id, owner, item, data FROM mall_purchases").fetchall()
    except sqlite3.Error:
        return []
    finally:
        conn.close()

    out: list[dict] = []
    for pid, owner, item, data in rows:
        if item not in KINDS:
            continue
        try:
            d = json.loads(data)
        except ValueError:
            continue
        status = d.get("status")
        failed = str(((d.get("studio") or {}) if isinstance(d.get("studio"), dict) else {}).get("failed") or "")
        if status == "review":
            kind = "review"
        elif status == "pending" and failed:
            kind = "stuck"
        else:
            continue
        out.append({
            "pid": pid, "owner": owner, "what": KINDS[item], "kind": kind,
            "name": d.get("name") or d.get("art_name") or "",
            "reason": failed[:REASON_MAX],
            "painted": ((d.get("studio") or {}) if isinstance(d.get("studio"), dict) else {}).get("painted"),
        })
    return out


def fingerprint(job: dict) -> str:
    """同一張單、同一個狀態只吵一次；重畫之後又失敗（原因變了）會再吵一次。"""
    seed = f"{job['kind']}|{job['reason']}|{job['painted']}"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]


def say(text: str) -> None:
    subprocess.run([PYTHON, str(RELAY), "send", CHANNEL, "-"], input=text.encode("utf-8"), check=True)


def line_of(site: str, job: dict) -> str:
    label = f"「{job['name']}」" if job["name"] else ""
    if job["kind"] == "review":
        return f"・{site}　#{job['pid']}　{job['what']}{label}　十張到齊、畫坊審過了 → **按上架**"
    return (f"・{site}　#{job['pid']}　{job['what']}{label}　**畫坊停手**（畫了 {job['painted']} 次都沒過）"
            f"\n　　原因：{job['reason']}\n　　→ 按「再畫一次」，或退回（元寶全退）")


def main() -> int:
    if "--ping" in sys.argv:
        say("畫坊的通知接好了（測試訊息）：等上架、或畫坊停手，我都會在這裡說一聲。")
        print("發了測試訊息")
        return 0

    seen: dict[str, str] = {}
    if SEEN_FILE.exists():
        try:
            seen = json.loads(SEEN_FILE.read_text(encoding="utf-8"))
        except ValueError:
            seen = {}

    now: dict[str, str] = {}
    fresh: list[tuple[str, dict]] = []
    for site, db in SITES.items():
        for job in jobs_of(db):
            key = f"{site}|{job['pid']}"
            mark = fingerprint(job)
            now[key] = mark
            if seen.get(key) != mark:
                fresh.append((site, job))

    if fresh:
        head = "**畫坊有事要你處理**"
        text = "\n".join([head] + [line_of(site, job) for site, job in fresh] + [f"去這裡按：{WHERE}"])
        if "--dry" in sys.argv:
            print("（--dry，不發）\n" + text)
        else:
            say(text)
            print(f"通知了 {len(fresh)} 張")
    else:
        print("沒有等上架的（或都通知過了）")  # 這一句看守會過濾掉，不寫進 watchdog.log

    if "--dry" not in sys.argv:
        SEEN_FILE.write_text(json.dumps(now, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
