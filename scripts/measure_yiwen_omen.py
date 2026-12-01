"""異聞兆頭推線的量表（異聞設計 6.3 第 4 點；第四批收尾）：只量不改。

量兩件事（正式內容，--profile season21｜week7，開季那一刻的全服）：
1. 兆頭推 omen_push 點，在領地爭奪的季是戰線上的幾分之幾：每條戰線可奪的區塊數、一塊易手讓基準跳幾點（share × 那塊權重 ÷ 分母），
   omen_push 等於幾塊易手；全季最多 30 則全推同一條線是幾點、幾塊。
2. 會不會一推就被下一次重算蓋掉：推 omen_push 之後，跑 territory.update（每次重算）、換一塊易手（flip）、再跑一次 update，看那 omen_push
   點還在不在（推的是偏移，基準跳動時偏移照留）。
另印：同一條線的大勢門檻（starts_battle、ends_season 這幾條離現值多遠），看 omen_push 會不會單獨就把線推過門檻。
只有數字與線名，不列名號。

執行：.venv/Scripts/python.exe scripts/measure_yiwen_omen.py --profile season21 [--push 3]
"""
from __future__ import annotations

import argparse
import io
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TIANXIA_DB", str(Path(tempfile.mkdtemp(prefix="omen-")) / "tianxia.db"))

from tianxia import conquest, rules, territory  # noqa: E402
from tianxia.content import load_content  # noqa: E402
from tianxia.engine import Game  # noqa: E402
from tianxia.sqlite_world import open_world  # noqa: E402


def _content(profile: str):
    content = load_content(ROOT / "content", profile=profile)
    content.config.auto_open_first_season = True
    content.config.jianfa.sortie_duel = False
    return content


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="season21")
    ap.add_argument("--push", type=int, default=None, help="覆寫 omen_push")
    ap.add_argument("--tales", type=int, default=None, help="一季幾則（預設 Config.yiwen 的上限）")
    a = ap.parse_args()
    if hasattr(sys.stdout, "buffer"):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    content = _content(a.profile)
    cfg = content.config.yiwen
    push = cfg.omen_push if a.push is None else a.push
    tales = a.tales or getattr(cfg, "season_cap", None) or 30
    world = open_world(Path(tempfile.mkdtemp(prefix="omen-")) / "tianxia.db")
    game = Game.new(content, "量表", rng=random.Random(0), world=world)
    game.client = None
    w = game.state.world
    territory.update(w, content)
    assert conquest.on(content, w), "這個設定不是領地爭奪的季"
    share = content.config.conquest.share
    print(f"設定 {a.profile}：omen_push {push}、一季 {tales} 則、share {share}、分母 {content.config.conquest.weigh_by}、"
          f"每人每天每條線上限 push_daily_cap {content.config.season21_daily.push_daily_cap}")
    for line in conquest._fronts(content):
        locs = [loc for loc, b in conquest.blocks(content).items() if b.line == line]
        denom = conquest.line_weight(content, line, w)
        steps = sorted({round(share * conquest.weight_of(w, content, loc) / denom, 1) for loc in locs if denom} - {0.0}) if denom else []
        now = rules.world_trend_value(w, content, line)
        print(f"\n【{rules.trend_name(content, line)}】({line}) 現值 {now}，可奪區塊 {len(locs)}，分母 {denom:g}")
        print(f"  一塊易手基準跳：{steps} 點")
        if steps:
            print(f"  omen_push {push} ＝ 最小一塊的 {push / steps[0]:.2f} 倍、最大一塊的 {push / steps[-1]:.2f} 倍")
        print(f"  一季 {tales} 則全推這條線最多 {tales * push} 點（≈ 最小一塊 {tales * push / steps[0]:.1f} 塊）" if steps else "")
        print(f"  一個人一天最多推這條線 {content.config.season21_daily.push_daily_cap:g} 點 ＝ {content.config.season21_daily.push_daily_cap / push:.1f} 則兆頭")
        # 會不會被蓋掉
        before = rules.world_trend_value(w, content, line)
        off0 = w.conquest.offset.get(line, 0.0)
        rules.change_trend(game.state, content, line, push)
        after = rules.world_trend_value(w, content, line)
        territory.update(w, content)
        rules.recompute_trends(w, content)
        kept1 = rules.world_trend_value(w, content, line) - before
        sides = [f.id for f in content.scenario.factions if f.id in conquest.SIDES]
        flipped = ""
        for loc in locs:
            h = conquest.holder(w, content, loc)
            other = next((s for s in sides if s != h), None)
            if other and conquest.capturable(content, loc):
                b0 = conquest.base(w, content, line)
                conquest.flip(w, content, loc, other)
                territory.update(w, content)
                rules.recompute_trends(w, content)
                b1 = conquest.base(w, content, line)
                flipped = f"{content.locations[loc].name} 易手給 {other}：基準 {b0:.1f} → {b1:.1f}"
                break
        off1 = w.conquest.offset.get(line, 0.0)
        print(f"  推 +{push}：{before} → {after}；重算一次之後還多 {kept1}；{flipped}；偏移 {off0:+.1f} → {off1:+.1f}"
              f"（兆頭那 {push} 點 {'還在' if round(off1 - off0) == push else '被蓋掉了'}）")
    print("\n大勢門檻（推過才觸發）：")
    for th in content.scenario.thresholds:
        if th.trend in conquest._fronts(content) or True:
            v = rules.world_trend_value(w, content, th.trend)
            kind = "開決戰" if th.starts_battle else ("收季" if th.ends_season else "旗標")
            print(f"  {th.id}：{th.trend} {th.op} {th.value}（{kind}），現值 {v}，差 {th.value - v:+d}")


if __name__ == "__main__":
    main()
