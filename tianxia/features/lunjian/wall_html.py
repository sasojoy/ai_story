"""論劍壁的頁（/lunjian/wall）：伺服器直接吐一整頁 HTML（同凌煙閣 hall_html，不經過 web/app.js）。

樣子照介面設計規範：色票讀 /static/style.css 的 :root（深色自動跟著換），名字楷書、說明 sans、點得到的 44px。
Joy 11/29「每一個壁就是一期的冠軍，左右滑，字體像是書法一樣寫在壁上面」：一期（一週）勝的門派一面壁，
字用毛筆字（Yuji Boku，缺字退回霞鶩文楷）直書寫在壁上那塊空白石面裡；全部的壁排成一條，新的在最右邊，舊的往左滑
（direction: rtl 的捲軸，不用 js）。收了季的，那一季論劍榜第一另題一面「天下第一門」。文字一律跳脫。只 import 標準函式庫與這一包。
"""
from __future__ import annotations

from tianxia.core import public_base  # 內測轉公測的季名（Joy 2026-12-22）
from html import escape

from .wall import Band, Panel

NUM = "〇一二三四五六七八九"
SEATS = ("先鋒", "中堅", "大將")  # 待 joy 潤
LEAD = "每週論劍，勝者題名此壁。一面壁，一期的魁首。"  # 待 joy 潤
EMPTY = "壁上還是一片素牆<br>第一場論劍分出勝負<br>便題上第一面"  # 待 joy 潤
HINT = "‹ 往左滑，看更早的"  # 待 joy 潤
SEASON_TOP = "論劍榜第一"  # 待 joy 潤（收了季那一面的小字）
CROWN = "天下第一門"  # 待 joy 潤
ELDER = "補位"  # 待 joy 潤
WEEK = "第{n}週"  # 待 joy 潤
BEAT = "勝{foe}"  # 待 joy 潤
HELP = (  # 待 joy 潤
    "門派論劍一週一場，贏了的那一門題上一面壁：上台的三位、對手、比數。和局不題。",
    "一季打完，論劍榜第一的門派另題一面「天下第一門」，下一整季全門戴金印。",
    "壁上只題名號與勝負，不寫身手。",
)


def cn_number(n: int) -> str:
    if n < 10:
        return NUM[n]
    tens, ones = divmod(n, 10)
    return ("" if tens == 1 else NUM[tens]) + "十" + (NUM[ones] if ones else "")


CSS = """
body{background:var(--paper);color:var(--ink);margin:0;min-height:100vh;padding:0 0 env(safe-area-inset-bottom,0)}
.lw{max-width:640px;margin:0 auto;padding:0 0 40px}
.lw-top{display:flex;align-items:center;min-height:52px;padding:0 16px}
.lw-top a{display:inline-flex;align-items:center;min-height:44px;color:var(--ink-2);font:600 14px var(--sans);text-decoration:none}
.lw-head{display:flex;align-items:baseline;gap:12px;padding:0 16px;margin:0 0 4px}
.lw-head h1{margin:0;font:400 40px/1.15 var(--brush);letter-spacing:.12em;color:var(--ink)}
.lw-lead{margin:0 0 14px;padding:0 16px;font:400 15px/1.7 var(--kai);color:var(--ink-2)}
.lw-strip{direction:rtl;display:flex;gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;padding:4px 16px 14px;scroll-padding:0 16px;
-webkit-overflow-scrolling:touch;scrollbar-width:none}
.lw-strip::-webkit-scrollbar{display:none}
.lw-wall{direction:ltr;position:relative;flex:0 0 min(86%,420px);aspect-ratio:460/680;scroll-snap-align:end;border-radius:6px;overflow:hidden;
background:#cdbb98 url("/static/img/lunjian/wall.webp") 83.98% 22.7%/296.7% auto no-repeat;box-shadow:0 6px 18px rgba(40,28,16,.28)}
.lw-wall::after{content:"";position:absolute;inset:0;pointer-events:none;box-shadow:inset 0 0 40px rgba(60,40,20,.25)}
.lw-face{position:absolute;left:22.5%;right:24%;top:7%;bottom:10%;container-type:inline-size;display:flex;flex-direction:row-reverse;
justify-content:flex-start;align-items:flex-start;gap:3.5cqw;padding:7cqw 2cqw 7cqw 5cqw;color:#1c140e;mix-blend-mode:multiply}
.lw-face>*{writing-mode:vertical-rl;margin:0;text-shadow:0 0 1px rgba(28,20,14,.45),.4px .6px 0 rgba(28,20,14,.25)}
.lw-when{font:400 9cqw/1.1 var(--brush);letter-spacing:.15em;opacity:.78}
.lw-name{font:400 29cqw/1 var(--brush);letter-spacing:.1em}
.lw-name.long{font-size:22cqw}
.lw-who{display:flex;flex-direction:column;gap:3.5cqw;list-style:none;padding:24cqw 0 0;margin:0}
.lw-who li{font:400 12cqw/1.15 var(--brush);letter-spacing:.08em}
.lw-who small{font-size:.72em;opacity:.7;margin-bottom:.4em;display:inline-block}
.lw-who em{font-style:normal;font-size:.62em;opacity:.7;margin-top:.5em;display:inline-block}
.lw-face>.lw-foot{position:absolute;left:5cqw;bottom:6cqw;writing-mode:horizontal-tb;display:flex;align-items:flex-end;gap:3cqw}
.lw-foot span{writing-mode:vertical-rl;font:400 12cqw/1.1 var(--brush);letter-spacing:.1em;opacity:.85}
.lw-seal{writing-mode:vertical-rl;padding:2.5cqw 1.5cqw;border:2px solid #a8322a;border-radius:3px;color:#a8322a;font:700 10cqw/1.05 var(--kai);
transform:rotate(-4deg);text-shadow:none;opacity:.92}
.lw-crown .lw-face{gap:6cqw}
.lw-gold{font:400 18cqw/1.05 var(--brush);letter-spacing:.1em;color:#7a5512;text-shadow:0 0 1px rgba(122,85,18,.5),0 1px 0 rgba(255,230,160,.35)}
.lw-face>.lw-gseal{position:absolute;left:6cqw;bottom:7cqw;padding:2.5cqw 2cqw;border-radius:3px;background:#a8322a;color:#f6e3b0;
font:700 11cqw/1.05 var(--kai);transform:rotate(3deg);text-shadow:none;mix-blend-mode:normal}
.lw-blank .lw-face{justify-content:center;align-items:center}
.lw-blank .lw-face p{font:400 11cqw/1.5 var(--brush);letter-spacing:.12em;opacity:.7}
.lw-one{justify-content:center}
.lw-hint{margin:0;padding:0 16px;font:13px/1.6 var(--sans);color:var(--ink-2);text-align:right}
.lw-help{margin:20px 16px 0}
.lw-help summary{display:flex;align-items:center;min-height:44px;cursor:pointer;font:600 14px var(--sans);color:var(--ink-2)}
.lw-help ul{margin:0;padding:10px 14px 10px 30px;background:var(--card-2);border-radius:10px;font:13.5px/1.8 var(--sans);color:var(--ink-2)}
@media (prefers-color-scheme: dark){.lw-wall{filter:brightness(.86) saturate(.9)}}
:root{--brush:"Yuji Boku","LXGW WenKai TC","Kaiti TC","STKaiti","DFKai-SB",serif}
"""


def _when(season: int, week: int | None = None, content=None) -> str:
    out = f"第{cn_number(season)}季" if content is None else public_base.label(content, season, cn=True)  # 內測的季「內測第N季」、公測從第一季數
    return out + (f"・{WEEK.format(n=cn_number(week))}" if week else "")


def panel_html(p: Panel, content=None) -> str:
    who = "".join(
        f"<li><small>{SEATS[i] if i < len(SEATS) else ''}</small>{escape(name)}{f'<em>{ELDER}</em>' if elder else ''}</li>"
        for i, (name, elder) in enumerate(p.fighters)
    )
    long = " long" if len(p.name) > 4 else ""
    return (f'<article class="lw-wall" id="s{p.season}w{p.week}-{escape(p.sect)}"><div class="lw-face">'
            f'<p class="lw-when">{_when(p.season, p.week, content)}</p><h3 class="lw-name{long}">{escape(p.name)}</h3>'
            f'<ul class="lw-who">{who}</ul>'
            f'<div class="lw-foot"><span>{escape(BEAT.format(foe=p.foe))}</span><b class="lw-seal">{escape(p.score)}</b></div>'
            f'</div></article>')


def crown_html(b: Band, content=None) -> str:
    long = " long" if len(b.first) > 4 else ""
    return (f'<article class="lw-wall lw-crown" id="s{b.season}-crown"><div class="lw-face">'
            f'<p class="lw-when">{_when(b.season, None, content)}・{SEASON_TOP}</p><p class="lw-gold">{CROWN}</p>'
            f'<h3 class="lw-name{long}">{escape(b.first)}</h3><b class="lw-gseal" aria-hidden="true">金印</b></div></article>')


def band_html(b: Band, content=None) -> str:
    """一季的幾面壁：收了季的，論劍榜第一那一面在最新的那一頭。"""
    walls = crown_html(b, content) if b.first else ""
    return walls + "".join(panel_html(p, content) for p in reversed(b.panels))  # 新的在前：rtl 排出來就在最右邊


def page(bands: list[Band], content=None) -> str:
    walls = "".join(band_html(b, content) for b in bands)
    if walls:
        body = f'<div class="lw-strip">{walls}</div><p class="lw-hint">{HINT}</p>'
    else:
        body = f'<div class="lw-strip lw-one"><article class="lw-wall lw-blank"><div class="lw-face"><p>{EMPTY}</p></div></article></div>'
    helps = "".join(f"<li>{escape(x)}</li>" for x in HELP)
    return f"""<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>論劍壁・天下大勢</title><meta name="robots" content="noindex">
<meta name="theme-color" content="#f4ede0" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#16130f" media="(prefers-color-scheme: dark)">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=LXGW+WenKai+TC:wght@400;700&family=Yuji+Boku&display=swap">
<link rel="stylesheet" href="/static/style.css"><style>{CSS}</style></head>
<body><div class="lw"><nav class="lw-top"><a href="/">‹ 回江湖</a></nav>
<header class="lw-head"><h1>論劍壁</h1></header>
<p class="lw-lead">{LEAD}</p>
{body}
<details class="lw-help"><summary>？ 怎樣畫上此壁</summary><ul>{helps}</ul></details>
</div></body></html>"""
