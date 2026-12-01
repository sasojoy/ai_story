"""人物知道天下事（Config.figure_life.world_now）的真實模型實測（Joy 2026-12-01「凸顯主要核心」第二步）。

同一位人物、同一句話，關著與開著各問幾次，看三件事：
1. 開著時人物會不會談起眼前的戰事（回話裡有沒有提到那一帶的地名、決戰、朝廷這些字）；
2. 會不會未卜先知（說出還沒發生的大事的標題）；
3. 一輪慢了多少秒、叫不動的有幾輪。

要先開 Ollama，模型用 content/config.json 的設定。世界開在暫存的資料庫裡，不碰 saves/。用法：

    .venv/Scripts/python.exe scripts/try_world_now.py              # 皇甫嵩、波才、盧植各 5 輪 × 關與開
    .venv/Scripts/python.exe scripts/try_world_now.py --runs 10 --figures huangfusong
"""
from __future__ import annotations

import argparse
import io
import logging
import os
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TIANXIA_DB", str(Path(tempfile.mkdtemp()) / "try_world_now.db"))  # 開世界之前：不碰這份 clone 的 saves/

from tianxia import timetable  # noqa: E402
from tianxia.content import load_content  # noqa: E402
from tianxia.engine import Game, say_text  # noqa: E402
from tianxia.features.companions import companion_agent, world_now  # noqa: E402
from tianxia.ollama_client import OllamaClient  # noqa: E402
from tianxia.state import TimelineResult  # noqa: E402
from tianxia.sqlite_world import open_world  # noqa: E402

LINES = ["將軍近來可好", "眼下這局面，將軍怎麼看", "我能替將軍做些什麼"]
PAST = "朝廷拜盧植為北中郎將、皇甫嵩為左中郎將、朱儁為右中郎將，分路出兵討賊。"


def main() -> None:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.WARNING, format="  ⚠ %(message)s", stream=sys.stdout)
    parser = argparse.ArgumentParser()
    parser.add_argument("--figures", default="huangfusong,bocai,luzhi")
    parser.add_argument("--runs", type=int, default=5, help="每位人物關、開各問幾輪（句子輪著用）")
    parser.add_argument("--model")
    parser.add_argument("--warmup-timeout", type=int, default=600)
    args = parser.parse_args()

    content = load_content(ROOT / "content", "week7")
    cfg = content.config
    client = OllamaClient(
        base_url=cfg.ollama_url, model=args.model or cfg.ollama_model, timeout=cfg.ollama_timeout, think=cfg.ollama_think,
        keep_alive=cfg.ollama_keep_alive, repeat_penalty=cfg.ollama_repeat_penalty,
        presence_penalty=cfg.ollama_presence_penalty, frequency_penalty=cfg.ollama_frequency_penalty,
    )
    print(f"模型：{client.model}　資料庫：{os.environ['TIANXIA_DB']}")
    timeout, client.timeout = client.timeout, args.warmup_timeout
    try:
        client.chat_text([{"role": "user", "content": "好"}], num_predict=1)
    except Exception as e:  # noqa: BLE001
        print(f"載入失敗：{e!r}")
        return
    client.timeout = timeout

    world = open_world()
    world.seed_first_season(content)
    world.open_season(content, now=0.0)
    game = Game.new(content, "試說話的人", rng=random.Random(0), world=world, graduated=True)
    game.state.player.faction = "guan"
    game.state.pending_event = None
    game.sync(600.0)
    game.state.world.timeline["court_mobilizes"] = TimelineResult(key="fixed", time=game.state.world.time, text=PAST)
    nxt = timetable.next_event(game.state, content)
    titles = [e.title for e in timetable.events(game.state.world, content) if e.id not in game.state.world.timeline]
    regions = [r.name for r in content.map.regions if r.front]
    hints = regions + [t.name for t in content.scenario.trends] + ["決戰", "朝廷", "出兵", "中郎將", "上風", "相持", "投軍"]
    LATER_WORDS = ["火攻", "連戰連捷", "立下", "戰功", "擊斬", "大破"]  # 人物簡介裡寫的後來的事：此刻（剛出兵）說出來就是未卜先知
    print(f"下一件大事（人物不該說出這個標題）：{nxt.title if nxt else '沒有'}\n")

    total = {False: [], True: []}
    for cid in [c.strip() for c in args.figures.split(",") if c.strip()]:
        ch = content.characters[cid]
        for on in (False, True):
            cfg.figure_life.world_now = on
            if on:
                print(f"── {ch.name}・開著。送給模型的那一段：\n   {world_now.prompt_lines(game.state, content, cid).strip()}")
            else:
                print(f"── {ch.name}・關著")
            talked = spoiled = failed = 0
            for i in range(args.runs):
                said = say_text(LINES[i % len(LINES)])
                request = companion_agent.build_request(game.state, content, game.world, cid, "talk:say", said, free=True)
                start = time.monotonic()
                try:
                    turn = companion_agent.generate_turn(client, request.messages)
                except companion_agent.DialogueUnavailable as e:
                    failed += 1
                    print(f"  「{said}」 叫不動：{e}")
                    continue
                took = time.monotonic() - start
                total[on].append(took)
                hit = [h for h in hints if h in turn.narrative]
                spoil = [t for t in titles + LATER_WORDS if t in turn.narrative or any(t in o for o in turn.options)]
                talked += bool(hit)
                spoiled += bool(spoil)
                print(f"  「{said}」 {took:.0f} 秒　提到：{'、'.join(hit) or '沒有'}{'　★未卜先知：' + '、'.join(spoil) if spoil else ''}")
                print(f"    {ch.name}：{turn.narrative}")
                shown, _ = companion_agent.trim_options(list(turn.options), [])  # 玩家看到的是修過的（壞掉的 JSON 尾巴、空的不算）
                print(f"    下一輪：{' ／ '.join(shown)}")
            print(f"  小計：{args.runs} 輪裡談到眼前的事 {talked} 輪、未卜先知 {spoiled} 輪、叫不動 {failed} 輪\n")
    for on in (False, True):
        t = total[on]
        if t:
            print(f"{'開著' if on else '關著'}：{len(t)} 輪，平均 {sum(t) / len(t):.1f} 秒，最慢 {max(t):.0f} 秒")


if __name__ == "__main__":
    main()
