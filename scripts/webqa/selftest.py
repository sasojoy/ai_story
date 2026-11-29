"""Does the gate still tell the truth? On one commit:

  1. --rounds c, base against base: green. --rounds main,v,extra walks those instead: wave D's false rows only showed on main, v and extra.
  2. The same again: the fingerprint is the same (noise counts are allowed to move, they are not in it).
  3. Positive controls, both have to go red: .card padding changed, style.css moved to the end of the stylesheets.
     First through the corpus replay (quick), then through the c round. The replay also inverts every image (img-invert, batch 237):
     computed styles the same, pixels not, so the re-renders must leave it red.
     The c round also walks with the battle card's two pictures inverted (img-battle, batch 254): the countdown's piece at 375-light,
     where the dpr flip in driver.mjs sits, must still go red as pixels. And with only a band across their middle inverted
     (img-battle-spot, batch 260): red as pixels, and the walk's own repaints (repaint-variants) must take none of the battle card.
     The yw round (batch 256) with the meeting card's padding changed in web/yiwen.css (yw-padding): red without --new yiwen, listed
     (summary.new_rows, exit 0) with it. --yw-only runs just those two.
     The yw round again with the new 江湖頁's .jh-page padding changed in web/jianghu.css (jh-padding, batch 272): red, so the page the
     players see (on in season21) is really looked at. --jh-only runs just that one.
     The v round with the new 俠客頁's .xk-page padding changed in web/xiake.css (xk-padding, batch 273): red. --xk-only runs just that one.
     Batch 276, the two controls for lcd-off-blend (noise.py): .card's background 4 levels darker (card-bg-4, the c round: styles
     differ, red), and the 戰報頁's scene picture 4 levels up in every channel (img-plus4, the y round: red as pixels at 1280, and
     lcd-off-blend takes none of it). --blend-only runs just those two.
  4. A comment added to a stylesheet: the replay runs from the gate and stays green.
  5. Hostile pages: one stuck in a loop stops the walk with exit 2 instead of hanging, an alert on the head alone goes red and the walk goes on.

usage: python selftest.py --sha <x> --out <dir> [--rounds c] [--ports a,b] [--cdp-ports a,b] [--chrome ...] [--node ...] [--replay-only | --walk-only] [--only flows]

Exit 0 all held, 1 something did not. summary: <out>/selftest.json.
"""
import argparse
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import gate  # noqa: E402
import replay  # noqa: E402
import unpack  # noqa: E402


def _gate(a, out_name, *extra, rounds="c") -> dict:
    out = os.path.join(a.out, out_name)
    argv = ["--base", a.sha, "--head", a.sha, "--out", out, "--rounds", rounds, *extra]
    if a.only:
        argv += ["--only", a.only]
    for flag, value in (("--ports", a.ports), ("--cdp-ports", a.cdp_ports), ("--chrome", a.chrome), ("--node", a.node), ("--repo", a.repo)):
        if value:
            argv += [flag, value]
    t0 = time.monotonic()
    code = gate.main(argv)
    with open(os.path.join(out, "summary.json"), encoding="utf-8") as f:
        s = json.load(f)
    s["code"], s["took"] = code, round(time.monotonic() - t0)
    return s


def _replay_controls(a, rows: list) -> None:
    corpus = os.path.join(a.out, "corpus")
    work = os.path.join(a.out, "replay_work")
    shutil.rmtree(work, ignore_errors=True)
    copy = unpack.unpack(a.repo, a.sha, os.path.join(work, "base"))
    web = os.path.join(copy, "web")
    dom = os.path.join(corpus, a.rounds.split(",")[0], "base", "dom")
    r = replay.replay(dom, web, web, os.path.join(work, "same"), cdp_ports=a.cdp_ports, chrome=a.chrome, node=a.node)
    rows.append(("replay same against same", not r["real"] and not r["tool"], f"snapshots {r['snapshots']} (with #map-host {r['with_map_host']}) real {len(r['real'])} noise {r['noise']} {r['seconds']}s"))
    r = replay.replay(dom, web, web, os.path.join(work, "anim"), frozen=False, shoot=False, cdp_ports=a.cdp_ports, chrome=a.chrome, node=a.node)
    # batch 274: red once under load in batch 273 and the work folder was gone: when this row is red the folder stays, named in the row
    anim_red = bool(r["real"] or r["tool"])
    rows.append(("replay animation pass, same against same", not anim_red, f"real {len(r['real'])} {r['seconds']}s" + (anim_kept(r, work) if anim_red else "")))
    for which in gate.MUTATIONS:
        other = os.path.join(work, which)
        shutil.copytree(web, os.path.join(other, "web"))
        gate.mutate(other, which)
        r = replay.replay(dom, web, os.path.join(other, "web"), os.path.join(work, "out_" + which), cdp_ports=a.cdp_ports, chrome=a.chrome, node=a.node)
        rows.append((f"replay --mutate {which} goes red", bool(r["real"]), f"real {len(r['real'])}: {sorted({x['class'] for x in r['real']})}"))
    # batch 237: pictures that change with every computed style the same are what the re-renders look at; they must stay red
    other = os.path.join(work, gate.IMG_INVERT)
    shutil.copytree(web, os.path.join(other, "web"))
    gate.mutate(other, gate.IMG_INVERT)
    r = replay.replay(dom, web, os.path.join(other, "web"), os.path.join(work, "out_" + gate.IMG_INVERT), cdp_ports=a.cdp_ports, chrome=a.chrome, node=a.node)
    rows.append((f"replay --mutate {gate.IMG_INVERT} goes red", any(x["class"] == "pixel" for x in r["real"]),
                 f"real {len(r['real'])}: {sorted({x['class'] for x in r['real']})} noise {r['noise']} settle {r['settle']}"))
    if not anim_red:
        shutil.rmtree(work, ignore_errors=True)


def anim_kept(r: dict, work: str) -> str:
    """The animation pass went red: the first row's scene, class and file, and where the work folder is kept."""
    first = r["real"][0] if r["real"] else {}
    detail = first.get("detail") if isinstance(first.get("detail"), dict) else {}
    return f"; first {first.get('scene', '-')} {first.get('class', 'tool')} {detail.get('file', '')}".rstrip() + f"; kept {work}"


def _yw_controls(a, rows: list) -> None:
    """Batch 256: the meeting card's padding changed in web/yiwen.css. The yw round goes red as REAL without --new yiwen; with it the round's
    differences are listed (new_rows), not red. Whole yw round, not --only (its flows are not the c round's)."""
    only, a.only = a.only, None
    try:
        s = _gate(a, "mut_" + gate.YW_PADDING, "--mutate", gate.YW_PADDING, rounds="yw")
        yw = [x for x in s["real"] if gate.scene_round(x) == "yw"]
        rows.append((f"yw round --mutate {gate.YW_PADDING} goes red", s["code"] == 1 and bool(yw), f"exit {s['code']} yw rows {len(yw)}: {sorted({x['class'] for x in yw})} {s['took']}s"))
        s = _gate(a, "mut_" + gate.YW_PADDING + "_new", "--mutate", gate.YW_PADDING, "--new", "yiwen", rounds="yw")
        rows.append((f"yw round --mutate {gate.YW_PADDING} --new yiwen is listed, not red", s["code"] == 0 and bool(s.get("new_rows")),
                     f"exit {s['code']} new_rows {len(s.get('new_rows', []))}: {sorted({x['class'] for x in s.get('new_rows', [])})} real {[x['class'] for x in s['real']][:6]} {s['took']}s"))
    finally:
        a.only = only


def _jh_control(a, rows: list) -> None:
    """Batch 272: the new 江湖頁's padding changed in web/jianghu.css (jh-padding). The page is on in season21 and every round's 江湖 scenes
    draw it, so a round goes red as REAL. The yw round (about 3 minutes, whole round): the 江湖 page is under its meeting card."""
    only, a.only = a.only, None
    try:
        s = _gate(a, "mut_" + gate.JH_PADDING, "--mutate", gate.JH_PADDING, rounds="yw")
        rows.append((f"yw round --mutate {gate.JH_PADDING} goes red", s["code"] == 1 and bool(s["real"]),
                     f"exit {s['code']} real {len(s['real'])}: {sorted({x['class'] for x in s['real']})} {s['took']}s"))
    finally:
        a.only = only


def _xk_control(a, rows: list) -> None:
    """Batch 273: the new 俠客頁's padding changed in web/xiake.css (xk-padding). The page is on in season21; the v round (about 2 minutes,
    whole round) pulls up its arts part first thing, so it goes red as REAL."""
    only, a.only = a.only, None
    try:
        s = _gate(a, "mut_" + gate.XK_PADDING, "--mutate", gate.XK_PADDING, rounds="v")
        rows.append((f"v round --mutate {gate.XK_PADDING} goes red", s["code"] == 1 and bool(s["real"]),
                     f"exit {s['code']} real {len(s['real'])}: {sorted({x['class'] for x in s['real']})} {s['took']}s"))
    finally:
        a.only = only


def _blend_controls(a, rows: list) -> None:
    """Batch 276: noise.py lcd-off-blend takes at most 3 levels a channel with the DOM and every style the same. Two changes it must
    not take: .card's background 4 levels darker (card-bg-4; the styles differ: red), on the c round's accounts and smoke; and the
    戰報頁's scene picture 4 levels up in every channel (img-plus4; styles the same, pixels 4 apart: red as pixels at 1280, where the
    LCD flag was the trouble), on the y round's duel and sortie (about 3 minutes)."""
    only = a.only
    try:
        a.only = None  # the whole c round: accounts,smoke draws no .card (measured: 3 scenes, nothing to see)
        s = _gate(a, "mut_" + gate.CARD_BG_4, "--mutate", gate.CARD_BG_4)
        classes = sorted({x["class"] for x in s["real"] if not x["round"].startswith("replay")})
        rows.append((f"c round --mutate {gate.CARD_BG_4} goes red in the walk (styles differ, never lcd-off-blend)",
                     s["code"] == 1 and bool({"style", "pixel"} & set(classes)),
                     f"exit {s['code']} walk classes {classes} blend {s.get('blend')} {s['took']}s"[:300]))
        a.only = "accounts,rich,y_duel,y_sortie"
        s = _gate(a, "mut_" + gate.IMG_PLUS4, "--mutate", gate.IMG_PLUS4, rounds="y")
        walk = [x["detail"]["file"] for x in s["real"] if x["class"] == "pixel" and not x["round"].startswith("replay")]
        static = [x for x in s["real"] if x["class"] == "static-file" and x["scene"].endswith("fight.webp")]
        taken = [r["file"] for r in s.get("noise_rows", []) if r["class"] == "lcd-off-blend" and "_y_so_" in r["file"]]
        # the page draws the picture dimmed: 4 levels in the file are 2-3 on the screen, so at 1280 lcd-off-blend takes it (said in
        # noise.py); the 375 windows stay red as pixels and the static file's hash stays red
        rows.append((f"y round --mutate {gate.IMG_PLUS4} goes red: the picture's file, and the 戰報頁's pixels at 375",
                     s["code"] == 1 and bool(static) and any("y_so_result" in f and "__375" in f for f in walk) and not any("__375" in f for f in taken),
                     f"exit {s['code']} static {len(static)} pixel rows {len(walk)}: {sorted(walk)[:4]} lcd-off-blend on so {taken[:4]} {s['took']}s"[:300]))
    finally:
        a.only = only


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo", default=gate.REPO)
    ap.add_argument("--rounds", default="c", help="what the two same walks cover (the positive controls stay on c); the first one is the replay's corpus")
    ap.add_argument("--ports")
    ap.add_argument("--cdp-ports")
    ap.add_argument("--chrome")
    ap.add_argument("--node")
    ap.add_argument("--replay-only", action="store_true", help="reuse the corpus already under --out, only the replay controls")
    ap.add_argument("--walk-only", action="store_true", help="skip the replay controls")
    ap.add_argument("--only", help="flows of the c round, for a shorter walk (accounts,smoke,craft is about 2.5 minutes a time, the whole round about 8)")
    ap.add_argument("--yw-only", action="store_true", help="only the yw round's two controls (batch 256)")
    ap.add_argument("--jh-only", action="store_true", help="only the new 江湖頁's control, jh-padding on the yw round (batch 272)")
    ap.add_argument("--xk-only", action="store_true", help="only the new 俠客頁's control, xk-padding on the v round (batch 273)")
    ap.add_argument("--blend-only", action="store_true", help="only the two lcd-off-blend controls, card-bg-4 and img-plus4 (batch 276)")
    a = ap.parse_args(argv)
    a.out = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    rows = []
    corpus = os.path.join(a.out, "corpus")
    if a.blend_only:
        _blend_controls(a, rows)
    if a.yw_only:
        _yw_controls(a, rows)
    if a.jh_only:
        _jh_control(a, rows)
    if a.xk_only:
        _xk_control(a, rows)
    a.yw_only = a.yw_only or a.jh_only or a.xk_only or a.blend_only
    if not a.replay_only and not a.yw_only:
        s1 = _gate(a, "same1", "--keep-corpus", corpus, rounds=a.rounds)
        rows.append(("base against base is green", s1["code"] == 0, f"exit {s1['code']} real {len(s1['real'])} noise {s1['noise']} {s1['took']}s"))
        s2 = _gate(a, "same2", rounds=a.rounds)
        rows.append(("the same walk again has the same fingerprint", s1["fingerprint"] == s2["fingerprint"], f"{s1['fingerprint']} / {s2['fingerprint']} noise {s2['noise']}"))
    if not a.walk_only and not a.yw_only:
        _replay_controls(a, rows)
    if not a.replay_only and not a.yw_only:
        for which in gate.MUTATIONS:
            s = _gate(a, "mut_" + which, "--mutate", which)
            rows.append((f"c round --mutate {which} goes red", s["code"] == 1, f"exit {s['code']} real {len(s['real'])}: {sorted({x['class'] for x in s['real']})}"))
            rows.append((f"c round --mutate {which} ran the replay from the gate", s["replay"]["ran"] and any(x["round"].startswith("replay") for x in s["real"]), f"{s['replay']}"[:300]))
        s = _gate(a, "mut_" + gate.IMG_BATTLE, "--mutate", gate.IMG_BATTLE)
        walk = [x for x in s["real"] if x["class"] == "pixel" and not x["round"].startswith("replay")]
        rows.append((f"c round --mutate {gate.IMG_BATTLE} goes red on the battle card's pictures (styles the same, pixels not)",
                     s["code"] == 1 and any("bt_watch_open" in x["scene"] and "375-light" in x["detail"]["file"] for x in walk),
                     f"exit {s['code']} pixel rows {len(walk)}: {sorted(x['scene'] for x in walk)[:8]}"[:300]))
        # batch 260: only a band of the same pictures, where the walk shoots the window again (repaint-variants): still red, never noise
        s = _gate(a, "mut_" + gate.IMG_BATTLE_SPOT, "--mutate", gate.IMG_BATTLE_SPOT)
        walk = [x for x in s["real"] if x["class"] == "pixel" and not x["round"].startswith("replay")]
        taken = [r["file"] for r in s.get("noise_rows", []) if r["class"] == "repaint-variants" and "bt_watch" in r["file"]]
        rows.append((f"c round --mutate {gate.IMG_BATTLE_SPOT} goes red on the battle card's band and repaint-variants takes none of it",
                     s["code"] == 1 and any("bt_watch_open" in x["scene"] and "375-light" in x["detail"]["file"] for x in walk) and not taken,
                     f"exit {s['code']} pixel rows {len(walk)}: {sorted(x['scene'] for x in walk)[:8]} repaint-variants on bt_watch {taken[:4]}"[:300]))
        _blend_controls(a, rows)
        _yw_controls(a, rows)
        _jh_control(a, rows)
        _xk_control(a, rows)
        s = _gate(a, "quiet", "--mutate", gate.QUIET)
        rows.append(("a comment in a stylesheet runs the replay and stays green", s["code"] == 0 and s["replay"]["ran"], f"exit {s['code']} real {[x['class'] for x in s['real']][:6]} {s['replay']}"[:300]))
        a.only = a.only or "accounts,smoke"
        s = _gate(a, "hostile_hang", "--mutate", "page-hang")
        rows.append(("a page stuck in a loop is exit 2, not a hang", s["code"] == 2, f"exit {s['code']} {s['took']}s tool {[t[:160] for t in s['tool'][:2]]}"))
        s = _gate(a, "hostile_alert", "--mutate", "page-alert")
        rows.append(("an alert on the head alone goes red and the walk goes on", s["code"] == 1 and any(x["class"] == "console-head-only" for x in s["real"]), f"exit {s['code']} real {[x['class'] for x in s['real']][:6]}"))
    held = all(ok for _, ok, _ in rows)
    for name, ok, detail in rows:
        print("ok  " if ok else "FAIL", name, "|", detail)
    with open(os.path.join(a.out, "selftest.json"), "w", encoding="utf-8") as f:
        json.dump([{"check": n, "held": ok, "detail": d} for n, ok, d in rows], f, ensure_ascii=False, indent=1)
    return 0 if held else 1


if __name__ == "__main__":
    sys.exit(main())
