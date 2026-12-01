"""tianxia/features/heroines/content/heroines.json 的檢查（content.validate 照 FEATURES 叫，關著的包照驗）。"""
from __future__ import annotations


def check(content, need) -> None:
    lines = content.storylines  # 線 id → StoryDef
    for cid, hd in content.heroines.items():
        where = f"heroines.json 的 {cid}"
        ch = content.characters.get(cid)
        need(ch is not None, f"{where}：人物表沒有這一位")
        if ch is not None:
            need(ch.deep_interaction and ch.talk_at is not None, f"{where}：要能深度對話、寫 talk_at")
            need(cid not in {fig.character for fig in content.figures.values()}, f"{where}：不能是大勢人物（大勢人物的所在照人物表）")
        line = lines.get(hd.line)
        need(line is not None, f"{where}：沒有 {hd.line} 這一條奇事")
        ends = {e.id for e in line.endings} if line is not None else set()
        need(set(hd.endings) <= ends, f"{where}：endings 有奇事裡沒有的結局 {sorted(set(hd.endings) - ends)}")
        need(set(hd.stay) <= set(hd.endings), f"{where}：stay 要是 endings 裡的結局")
        need(all(loc in content.locations for loc in hd.stay.values()), f"{where}：stay 有地圖上沒有的地點")
