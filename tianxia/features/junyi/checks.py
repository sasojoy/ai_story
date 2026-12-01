"""軍議內容檔的驗證（features/junyi/content/junyi.json）：那件大事在時刻表上、兩邊的主公在人物表而且有心意、三條路各有一位同僚主張、
回話與決議每一路都寫了、史書上那一路是他的心意之一、不寫阿拉伯數字。"""
from __future__ import annotations

from tianxia.core.content_base import NUMBER_IN_TEXT

from . import rules


def _texts(sd: dict) -> list[tuple[str, str]]:
    out = [(k, sd.get(k, "")) for k in ("venue", "call", "call_note", "ask", "none_label", "leave_label")]
    out += [("outside.who", sd.get("outside", {}).get("who", "")), ("outside.line", sd.get("outside", {}).get("line", ""))]
    for i, c in enumerate(sd.get("colleagues", [])):
        out += [(f"colleagues[{i}].{k}", c.get(k, "")) for k in ("name", "role", "line")]
    out += [(f"replies.{k}", v) for k, v in sd.get("replies", {}).items()]
    out += [(f"decide.{k}", v) for k, v in sd.get("decide", {}).items()]
    return out


def check_content(content, need) -> None:
    if not content.figures:  # 測試內容沒有人物表：這一包沒有東西可開
        return
    beats = {e.id for e in content.timetable}
    seen = set()
    for m in rules.meetings():
        mid = m.get("id", "")
        where = f"junyi.json 的 {mid}"
        need(bool(mid) and mid not in seen, f"{where}：id 空的或重複")
        seen.add(mid)
        need(bool(m.get("title")), f"{where}：沒有 title")
        need(m.get("beat") in beats, f"{where}：beat {m.get('beat')!r} 不在時刻表上")
        need(set(m.get("sides", {})) <= set(rules.SIDES) and bool(m.get("sides")), f"{where}：sides 只能是 guan、huang")
        for side, sd in m.get("sides", {}).items():
            w = f"{where}.{side}"
            fig = content.figures.get(sd.get("host", ""))
            need(fig is not None and bool(fig.stances) and fig.faction == side, f"{w}：host 要是這一邊有心意的人物")
            need((rules.HERE.parents[2] / "web" / "img" / "figures" / f"{sd.get('host', '')}.webp").exists(), f"{w}：host 沒有小像（web/img/figures/<id>.webp）")
            roads = [d.id for d in fig.stances] if fig is not None else []
            need(sd.get("history") in roads, f"{w}：history 要是他的心意之一")
            stances = [c.get("stance", "") for c in sd.get("colleagues", [])]
            need(all(stances.count(r) == 1 for r in roads), f"{w}：每一路要剛好一位同僚主張")
            need(all(s == "" or s in roads for s in stances), f"{w}：同僚的 stance 要是他的心意或空的")
            need(set(sd.get("replies", {})) == set(roads) | {""}, f"{w}：replies 要每一路各一句、加一句無異議（空鍵）")
            need(set(sd.get("decide", {})) == set(roads), f"{w}：decide 要每一路各一句")
            need(set(sd.get("keys", {})) <= set(roads), f"{w}：keys 的鍵要是他的心意")
            for name, text in _texts(sd):
                need(bool(text), f"{w}.{name}：空的")
                need(not NUMBER_IN_TEXT.search(text), f"{w}.{name}：寫了阿拉伯數字")
