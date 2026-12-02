"""軍議內容檔的驗證（features/junyi/content/junyi.json）：那件大事在時刻表上、兩邊的主公在人物表而且有心意、三條路各有一位同僚主張、
回話與決議每一路都寫了、史書上那一路是他的心意之一、不寫阿拉伯數字。"""
from __future__ import annotations

from tianxia.core.content_base import NUMBER_IN_TEXT

from . import rules


def _texts(sd: dict) -> list[tuple[str, str]]:
    out = [(k, sd.get(k, "")) for k in ("venue", "call", "call_note", "ask", "none_label", "leave_label", "host_desc")]
    out += [("outside.who", sd.get("outside", {}).get("who", "")), ("outside.line", sd.get("outside", {}).get("line", ""))]
    for i, c in enumerate(sd.get("colleagues", [])):
        out += [(f"colleagues[{i}].{k}", c.get(k, "")) for k in ("name", "role", "line")]
    out += [(f"replies.{k}", v) for k, v in sd.get("replies", {}).items()]
    out += [(f"decide.{k}", v) for k, v in sd.get("decide", {}).items()]
    out += [(f"after.{k}", v) for k, v in sd.get("after", {}).items()]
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
            need(set(sd.get("after", {})) <= set(roads), f"{w}：after 的鍵要是他的心意")
            table = sd.get("table")
            if table:
                art = rules.HERE.parents[2] / "web" / "img" / "junyi" / f"map-{table.get('map', '')}.webp"
                need(art.exists(), f"{w}.table.map：沒有這張輿圖（web/img/junyi/map-<名字>.webp）")
                need(all(len(n) == 3 and 0 <= float(n[1]) <= 100 and 0 <= float(n[2]) <= 100 for n in table.get("names", [])), f"{w}.table.names：每一筆是〔字、左、上〕，位置 0～100")  # 會議桌（有才驗）：兵符、位置、每一路的陣
                toks = [t.get("id") for t in table.get("tokens", [])]
                spots = [x.get("id") for x in table.get("spots", [])]
                need(len(toks) == len(set(toks)) and bool(toks), f"{w}.table.tokens：空的或 id 重複")
                need(len(spots) == len(set(spots)) and len(spots) >= len(toks), f"{w}.table.spots：id 重複，或位置比兵符少")
                need(table.get("anchor") in toks, f"{w}.table.anchor 要是一枚兵符")
                need(all(x.get("road") in roads for x in table.get("spots", [])), f"{w}.table.spots 的 road 要是他的心意")
                need(all(any(x.get("road") == r for x in table.get("spots", [])) for r in roads), f"{w}.table.spots：每一路至少一個位置")
                need(all(0 <= float(x.get("x", -1)) <= 100 and 0 <= float(x.get("y", -1)) <= 100 for x in table.get("spots", [])), f"{w}.table.spots 的 x、y 要在 0～100")
                need(set(table.get("forms", {})) == set(roads), f"{w}.table.forms 要每一路各一陣")
                moves = [x.get("move") for x in table.get("spots", [])]  # 每個位置各是一種打法（陣勢照它算）
                need(all(mv in rules.MOVES for mv in moves) and set(moves) == set(rules.MOVES), f"{w}.table.spots 的 move 要是強攻、固守、奇襲，而且三種都有位置")
                need(all(isinstance(t.get("power"), int) and t["power"] > 0 for t in table.get("tokens", [])), f"{w}.table.tokens 的 power 要是正整數")
                other = "huang" if side == "guan" else "guan"
                foe = table.get("foe")
                need(bool(foe) != (other in m.get("sides", {})), f"{w}.table.foe：對面不開會的那一場才寫、而且一定要寫")
                if foe:
                    need(bool(foe.get("name")) and bool(foe.get("moves")) and all(mv in rules.MOVES for mv in foe.get("moves", [])), f"{w}.table.foe 要有 name 與至少一種陣勢（強攻、固守、奇襲）")
                    need(set(foe.get("signs", {})) == set(foe.get("moves", [])), f"{w}.table.foe.signs：每一種陣勢各一句探馬的話")
                    for mv, text in foe.get("signs", {}).items():
                        need(bool(text) and not NUMBER_IN_TEXT.search(text), f"{w}.table.foe.signs.{mv}：空的或寫了阿拉伯數字")
                for r, f in table.get("forms", {}).items():
                    need(rules.parse_form(table, rules.form_text(f)) == f and rules.form_road(table, f, roads) == r and bool(rules.form_move(table, f)), f"{w}.table.forms.{r}：這一陣要擺得成、歸到這一路、算得出陣勢")
                for name, text in [("title", table.get("title", "")), ("hand", table.get("hand", ""))] + [(f"tokens.{t.get('id')}.{k}", t.get(k, "")) for t in table.get("tokens", []) for k in ("name", "glyph")] + [(f"spots.{x.get('id')}.{k}", x.get(k, "")) for x in table.get("spots", []) for k in ("name", "short")]:
                    need(bool(text), f"{w}.table.{name}：空的")
                    need(not NUMBER_IN_TEXT.search(text), f"{w}.table.{name}：寫了阿拉伯數字")
            for name, text in _texts(sd):
                need(bool(text), f"{w}.{name}：空的")
                need(not NUMBER_IN_TEXT.search(text), f"{w}.{name}：寫了阿拉伯數字")
