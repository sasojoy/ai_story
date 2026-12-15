"""親衛隊互動有人味（Config.guard.lively；Joy 2026-12-15）：用這台的真模型各寫幾件，舊寫法對照新寫法（只叫模型，不開世界、不碰資料庫）。
用法：python scripts/measure_guard_talk.py <repo 那一份的資料夾> [輸出檔]；換模型設 GUARD_MODEL。"""
import io, json, os, sys, time
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from tianxia.content import load_content
from tianxia.ollama_client import OllamaClient
from tianxia.features.guard import rules, texts

c = load_content(root / "content", "week7")
cfg = c.config
t = cfg.guard
client = OllamaClient(base_url=cfg.ollama_url, model=os.environ.get("GUARD_MODEL", cfg.ollama_model), timeout=180, think=cfg.ollama_think)
TAGS = tuple(t.tags)
KID_MEMOS = ("你救下了她，收養了她。", "你教她認了幾個新字。", "你帶她紮馬練拳。", "被欺負了，你教了她兩招。", "你陪她放紙鳶。")
GROWN_MEMOS = ("你救下了她，收養了她。", "發燒那一夜，你守了她一整夜。", "你送她去了書院。", "出師了，成了將軍，人稱「霜衛」。",
               "你受了她一拜，收她做了親衛隊長。", "你懂我肩上的重擔。", "替你探出了埋伏，你誇她眼尖。")
YOU = ("江湖上叫你「青冥」", "你投靠了官軍", "你戴著「破陣校尉」的頭銜")
TODAY = ("在潁川探索時遇敵，對上河灘潑皮，落敗", "你身上帶著傷")

def req(kind, seq, grown, lively, form="", band="恩深", today=TODAY, harsh=False):
    group = ("grown_" if grown else "kid_") + ("road" if kind == "road" else "home")
    return rules.EventRequest(seq=seq, kind=kind, day=3, name="霜霜" if grown else "阿杏", sex="女", master="青冥", master_sex="男",
        place="潁川", band=band, opening=texts.OPENINGS[0]["text"][:80], memos=GROWN_MEMOS if grown else KID_MEMOS,
        tags=("勇", "謀") if grown else ("仁", "巧"), tag_list=TAGS, path="將軍" if grown else "", title="霜衛" if grown else "",
        phase=1, lively=lively, form=form if lively else "", form_group=group if lively else "", harsh=harsh,
        you=YOU if lively else (), today=today if lively else ())

cases = [
    ("舊寫法・成長期・家裡", req("home", 5, False, False)),
    ("舊寫法・投效後・家裡", req("home", 40, True, False)),
]
for i, f in enumerate(texts.FORMS["kid_home"]):
    cases.append((f"新寫法・成長期・家裡・{f}", req("home", 5 + i, False, True, f, "敬重", harsh=(i == 2))))
for i, f in enumerate(texts.FORMS["kid_road"]):
    cases.append((f"新寫法・成長期・路上・{f}", req("road", 20 + i, False, True, f, "敬重")))
for i, f in enumerate(texts.FORMS["grown_home"]):
    cases.append((f"新寫法・投效後・家裡・{f}", req("home", 40 + i, True, True, f, "恩深" if i % 3 else "怨懟", harsh=(i == 4))))
for i, f in enumerate(texts.FORMS["grown_road"]):
    cases.append((f"新寫法・投效後・路上・{f}", req("road", 60 + i, True, True, f, "敬重")))

out = []
for title, r in cases:
    t0 = time.time()
    rules.LAST_FAIL = ""
    ev = rules.write_event(client, r, t)
    ms = int((time.time() - t0) * 1000)
    if ev is None:
        out.append(f"## {title}（{ms} ms）\n寫不出來（會換固定事件）：{rules.LAST_FAIL}\n")
        print(title, "FAILED", ms, rules.LAST_FAIL); continue
    lines = [f"## {title}（{ms} ms）", ev.text]
    for ch in ev.choices:
        lines.append(f"- {ch.label}｜{ch.reaction}｜紀事：{ch.memo}｜情分 {ch.qing:+d} {''.join(ch.tags)}")
    out.append("\n".join(lines) + "\n")
    print(title, "ok", ms)
dest = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("guard_lively_samples.md")
dest.write_text("\n".join(out), encoding="utf-8")
print("written", dest)
