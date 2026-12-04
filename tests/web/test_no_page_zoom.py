"""手機上整頁不准自己縮放（Joy 2026-12-03）：

- 太極爐開爐成了，意境卡翻面時用了透視，卡往前倒的那一下比手機還寬，整頁被縮小、縮不回來（10/22 修過外框，這一段漏了）；
- 寫信的框（textarea）字級沒設，瀏覽器預設 13px 左右，iOS Safari 一點就放大整頁，打完不會自己縮回來。

這幾條只讀 web/*.css，不開瀏覽器：整頁擋住橫向撐寬、打字的框都不低於 16px、動畫不加透視。"""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "web"
# 會叫出鍵盤的框：input（勾選、單選、拉桿除外）、textarea、select，與共用的 .input
ENTRY = re.compile(r"(?:^|[\s>+~(])(?:input|textarea|select)\b|\.input\b")
NOT_TYPED = re.compile(r"""type\s*=\s*["']?(?:checkbox|radio|range|file|color)""")
SIZE = re.compile(r"font-size\s*:\s*([\d.]+)(px|rem|em)\b|(?<![-\w])font\s*:\s*[^;}]*?\b([\d.]+)(px|rem|em)\b")


def _css():
    for path in sorted(WEB.glob("*.css")):
        yield path.name, re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)


def _rules(css):
    # 最內層的「選擇器 { 宣告 }」；@media 裡的也算
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        yield m.group(1).strip(), m.group(2), css[: m.start()].count("\n") + 1


def test_page_never_grows_wider_than_the_phone():
    style = dict(_css())["style.css"]
    assert any(re.fullmatch(r"html\s*,\s*body", sel) and re.search(r"overflow-x\s*:\s*clip", body) for sel, body, _ in _rules(style)), \
        "style.css 要有 html, body { overflow-x: clip; }：凸出右邊的東西會讓手機把整頁縮小"


def test_typing_boxes_are_at_least_16px():
    style = dict(_css())["style.css"]
    base = [(sel, body) for sel, body, _ in _rules(style) if re.fullmatch(r"input\s*,\s*select\s*,\s*textarea", sel)]
    assert base and re.search(r"font-size\s*:\s*16px", base[0][1]), "style.css 要有 input, select, textarea { font-size: 16px; }"
    low = []
    for name, css in _css():
        for sel, body, line in _rules(css):
            if sel.startswith("@") or "@keyframes" in sel:
                continue
            hits = [s.strip() for s in sel.split(",") if s.strip() and ENTRY.search(s.strip().split()[-1]) and not NOT_TYPED.search(s)]
            if not hits:
                continue
            for m in SIZE.finditer(body):
                value, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
                px = float(value) * (16 if unit in ("rem", "em") else 1)
                if px < 16:
                    low.append(f"{name}:{line} {', '.join(hits)} {value}{unit}")
    assert not low, "打字的框低於 16px，iOS 一點就放大整頁：\n" + "\n".join(low)


def test_animations_use_no_perspective():
    found = [f"{name}: {m.group(0)[:60]}" for name, css in _css() for m in re.finditer(r"@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", css)
             if "perspective(" in m.group(0)]
    assert not found, "動畫加了透視，東西往前倒時會比手機還寬：\n" + "\n".join(found)
