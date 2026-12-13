"""畫坊統計：哪幾張最常重畫、為什麼被退、審圖花了多少錢、本機初篩跟雲端的看法對不對得上（主機；唯讀）。

為什麼要有這一支（Joy 2026-12-13 盤點「畫坊跟模型」）：正式站一套自建形象十六張平均畫 88 次才過，以前畫坊只在訂單上記
「總共畫了幾次」與最後一張的理由，說不出是哪幾張在燒、是機械驗擋的還是審圖擋的。畫坊（studio.write_log）現在每畫一次
寫一行到圖的資料夾底下的 studio_log.jsonl，這一支讀它。

    .venv/Scripts/python.exe scripts/studio_stats.py                 # 讀資料庫旁邊 looks/studio_log.jsonl
    .venv/Scripts/python.exe scripts/studio_stats.py --log <檔> --since 2026-12-01

印四段：每一張（畫了幾次、卡在哪一關、平均幾次才過）、被退的理由分類（照 studio_bench 的分類）、審圖花的 token 與估的錢、
本機初篩（只記不擋那段期間）跟雲端的對照表：誤擋（本機說不過、雲端說過）越少，越能改成先擋。
"""
from __future__ import annotations

import argparse
import collections
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from studio_bench import MECH, REVIEW, classify  # noqa: E402

# 每百萬 token 的美元（2026-11 官方價；cache 寫入照 5 分鐘那一種 1.25 倍）。沒列的模型照 Opus 算
PRICE = {
    "claude-opus-5-5": (4.0, 20.0, 0.20, 5.0),
    "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.5),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}


def load(path: Path, since: str = "") -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if since and str(r.get("at", "")) < since:
            continue
        rows.append(r)
    return rows


def cost(usage: dict) -> float:
    p = PRICE.get(str(usage.get("model", "")), PRICE["claude-opus-5-5"])
    return (usage.get("input_tokens", 0) * p[0] + usage.get("output_tokens", 0) * p[1]
            + usage.get("cache_read_input_tokens", 0) * p[2] + usage.get("cache_creation_input_tokens", 0) * p[3]) / 1e6


def report(rows: list[dict]) -> str:
    out: list[str] = []
    if not rows:
        return "紀錄是空的（畫坊還沒畫過，或 --since 太晚）"
    by_slot: dict[str, list[dict]] = collections.defaultdict(list)
    for r in rows:
        by_slot[f"{r.get('kind', '')}:{r.get('slot', '')}"].append(r)
    orders = {r.get("pid") for r in rows}
    reviews = [r for r in rows if r.get("stage") == "review"]
    total_cost = sum(cost(r.get("usage") or {}) for r in reviews)
    out.append(f"共 {len(rows)} 次畫、{len(orders)} 張單；送雲端審 {len(reviews)} 次，估 ${total_cost:.2f}")
    out.append("")
    out.append("每一張（照畫的次數排）：畫幾次｜機械驗退｜本機初篩退｜雲端退｜過｜平均幾次才過｜雲端花費")
    for slot, rs in sorted(by_slot.items(), key=lambda kv: -len(kv[1])):
        st = collections.Counter(r.get("stage") for r in rs)
        passed = [r for r in rs if r.get("ok")]
        # 平均幾次才過：每一次「過」的那一行的 n（第幾次畫）
        avg = sum(int(r.get("n", 1)) for r in passed) / len(passed) if passed else 0
        money = sum(cost(r.get("usage") or {}) for r in rs if r.get("stage") == "review")
        out.append(f"  {slot}: {len(rs)}｜{st['mech'] + st['cut']}｜{sum(1 for r in rs if r.get('stage') == 'screen' and not r.get('ok'))}"
                   f"｜{sum(1 for r in rs if r.get('stage') == 'review' and not r.get('ok'))}｜{len(passed)}"
                   f"｜{avg:.1f}｜${money:.2f}")
    out.append("")
    mech = collections.Counter(c for r in rows if r.get("stage") in ("mech", "cut") for c in classify(r.get("problems") or [], MECH))
    rev = collections.Counter(c for r in rows if r.get("stage") in ("review", "screen") and not r.get("ok")
                              for c in classify(r.get("problems") or [], REVIEW))
    out.append("機械驗退的理由：" + ("、".join(f"{k} {v}" for k, v in mech.most_common()) or "沒有"))
    out.append("審圖退的理由：" + ("、".join(f"{k} {v}" for k, v in rev.most_common()) or "沒有"))
    words = collections.Counter(p for r in rows if r.get("stage") == "review" and not r.get("ok") for p in (r.get("problems") or []))
    if words:
        out.append("雲端最常寫的原句：")
        out += [f"  {n}× {p}" for p, n in words.most_common(8)]
    shadow = [r for r in reviews if isinstance(r.get("screen"), dict)]
    if shadow:
        both = collections.Counter((bool(r["screen"].get("ok")), bool(r.get("ok"))) for r in shadow)
        out.append("")
        out.append(f"本機初篩對照（只記不擋，{len(shadow)} 次）：")
        out.append(f"  本機退、雲端也退（省下的）：{both[(False, False)]}")
        out.append(f"  本機退、雲端說過（誤擋，改先擋會多畫）：{both[(False, True)]}")
        out.append(f"  本機過、雲端退（漏掉，照舊付錢）：{both[(True, False)]}")
        out.append(f"  本機過、雲端也過：{both[(True, True)]}")
        saved = sum(cost(r.get("usage") or {}) for r in shadow if not r["screen"].get("ok") and not r.get("ok"))
        out.append(f"  改成先擋的話，這段期間省 ${saved:.2f}（{both[(False, False)]} 次審圖），多畫約 {both[(False, True)]} 次")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", help="studio_log.jsonl；沒給就照資料庫（TIANXIA_DB）旁邊的 looks/ 找")
    ap.add_argument("--since", default="", help="只算這個時間以後的（例 2026-12-01）")
    args = ap.parse_args(argv)
    if args.log:
        path = Path(args.log)
    else:
        from tianxia import database  # noqa: PLC0415
        from tianxia.features.looks import actions, studio  # noqa: PLC0415

        path = actions.images_beside(database.default_path().resolve()) / studio.LOG_NAME
    if not path.is_file():
        print(f"找不到 {path}（畫坊這一版之後畫過才會有）")
        return 1
    print(report(load(path, args.since)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
