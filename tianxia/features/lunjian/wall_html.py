"""論劍壁的頁（/lunjian/wall）：伺服器直接吐一整頁 HTML（同凌煙閣 hall_html，不經過 web/app.js）。

樣子照介面設計規範：色票讀 /static/style.css 的 :root（深色自動跟著換），名字楷書、說明 sans、點得到的 44px。
一季一段壁：壁底是論劍壁那張圖，一週一格畫在上面；新的在最右邊，舊的往左捲（direction: rtl 的捲軸，不用 js）。
那一季收了季、論劍榜第一的門派在段頭蓋金印「天下第一門」。文字一律跳脫。只 import 標準函式庫與這一包。
"""
from __future__ import annotations

from html import escape

from .wall import Band, Panel

NUM = "〇一二三四五六七八九"
SEATS = ("先鋒", "中堅", "大將")  # 待 joy 潤
HERO = "/static/img/lunjian/wall.webp"
LEAD = "每週論劍，勝者畫上此壁。季去季來，壁上的人越來越多。"  # 待 joy 潤
EMPTY = "壁上還是一片素牆。<br>第一場門派論劍分出勝負，便有第一格。"  # 待 joy 潤
LIVE = "此季論劍未完"  # 待 joy 潤（還在跑的那一季段頭的小字）
CROWN = "天下第一門"  # 待 joy 潤
ELDER = "補位"  # 待 joy 潤
WEEK = "第{n}週"  # 待 joy 潤
BEAT = "勝{foe}"  # 待 joy 潤
HELP = (  # 待 joy 潤
    "門派論劍一週一場，贏了的那一門畫上一格：上台的三位、對手、比數。和局不畫。",
    "一季打完，論劍榜第一的門派在那一段壁頭蓋金印「天下第一門」，下一整季全門戴著。",
    "壁上只畫名號與勝負，不寫身手。",
)


def cn_number(n: int) -> str:
    if n < 10:
        return NUM[n]
    tens, ones = divmod(n, 10)
    return ("" if tens == 1 else NUM[tens]) + "十" + (NUM[ones] if ones else "")


CSS = """
body{background:var(--paper);color:var(--ink);margin:0;min-height:100vh;padding:0 0 env(safe-area-inset-bottom,0)}
.lw{max-width:640px;margin:0 auto;padding:0 16px 40px}
.lw-top{display:flex;align-items:center;min-height:52px}
.lw-top a{display:inline-flex;align-items:center;min-height:44px;color:var(--ink-2);font:600 14px var(--sans);text-decoration:none}
.lw-hero{position:relative;height:200px;margin:0 -16px 4px;overflow:hidden}
.lw-hero img{display:block;width:100%;height:100%;object-fit:cover;-webkit-mask-image:linear-gradient(#000 55%,transparent);mask-image:linear-gradient(#000 55%,transparent)}
.lw-plaque{position:absolute;top:18px;right:22px;writing-mode:vertical-rl;padding:14px 8px;border:3px solid #c9a25a;border-radius:4px;
background:linear-gradient(#5b3b22,#3e2716);color:#f1d48a;font:700 26px/1 var(--kai);letter-spacing:.3em;box-shadow:0 3px 10px rgba(0,0,0,.35)}
.lw-lead{margin:0 0 16px;font:400 17px/1.7 var(--kai);color:var(--ink)}
.lw-band{margin:0 0 22px}
.lw-bh{display:flex;align-items:center;flex-wrap:wrap;gap:8px 10px;margin:0 0 10px;padding-left:10px;border-left:3px solid var(--ink)}
.lw-bh h2{margin:0;font:700 20px/1.3 var(--kai);letter-spacing:.12em}
.lw-bh small{font:13px/1.4 var(--sans);color:var(--ink-2)}
.lw-crown{display:inline-flex;align-items:center;gap:6px;padding:3px 10px 3px 4px;border-radius:4px;background:linear-gradient(#e7c873,#b8913e);
color:#3e2716;font:700 14px/1.4 var(--kai);box-shadow:0 1px 3px rgba(0,0,0,.25)}
.lw-crown i{display:grid;place-items:center;width:22px;height:22px;border-radius:3px;background:#3e2716;color:#f1d48a;font:700 12px/1 var(--kai);font-style:normal}
.lw-strip{direction:rtl;display:flex;gap:10px;overflow-x:auto;scroll-snap-type:x mandatory;padding:14px 12px;border-radius:6px;
background:#d8ccb4 url("/static/img/lunjian/wall.webp") center/cover;box-shadow:inset 0 0 0 1px rgba(0,0,0,.12),var(--shadow);-webkit-overflow-scrolling:touch}
.lw-cell{direction:ltr;flex:0 0 152px;scroll-snap-align:end;display:flex;flex-direction:column;gap:6px;padding:12px 12px 10px;border-radius:4px;
background:color-mix(in srgb,var(--card) 88%,transparent);box-shadow:0 2px 6px rgba(0,0,0,.18)}
.lw-when{font:12.5px/1.4 var(--sans);color:var(--ink-2)}
.lw-sect{margin:0;font:700 20px/1.25 var(--kai);letter-spacing:.06em;color:var(--ink);word-break:break-all}
.lw-who{display:grid;gap:3px;margin:0;padding:6px 0;border-top:1px dashed var(--line);border-bottom:1px dashed var(--line);list-style:none}
.lw-who li{display:flex;align-items:baseline;gap:6px;font:15px/1.45 var(--kai);color:var(--ink)}
.lw-who li small{flex:none;width:2.4em;font:12px/1.4 var(--sans);color:var(--ink-2)}
.lw-who li em{font:11.5px/1.4 var(--sans);font-style:normal;color:var(--ink-2)}
.lw-who li b{font-weight:400;word-break:break-all}
.lw-foot{display:flex;align-items:center;justify-content:space-between;gap:6px;font:13.5px/1.4 var(--kai);color:var(--ink-2)}
.lw-foot b{flex:none;padding:0 6px;border:1.5px solid var(--accent);border-radius:2px;color:var(--accent);font:700 13.5px/1.5 var(--kai);transform:rotate(-3deg)}
.lw-bare{direction:ltr;margin:0;padding:6px 4px;font:14px/1.6 var(--kai);color:var(--ink)}
.lw-empty{margin:8px 0 20px;padding:22px 16px;border:1.5px dashed var(--line);border-radius:12px;text-align:center;font:16px/1.8 var(--kai);color:var(--ink-2)}
.lw-help{margin:20px 0 0}
.lw-help summary{display:flex;align-items:center;min-height:44px;cursor:pointer;font:600 14px var(--sans);color:var(--ink-2)}
.lw-help ul{margin:0;padding:10px 14px 10px 30px;background:var(--card-2);border-radius:10px;font:13.5px/1.8 var(--sans);color:var(--ink-2)}
@media (prefers-color-scheme: dark){.lw-hero img,.lw-strip{filter:brightness(.8) saturate(.85)}.lw-cell{filter:none}}
"""


def panel_html(p: Panel) -> str:
    who = "".join(
        f"<li><small>{SEATS[i] if i < len(SEATS) else ''}</small><b>{escape(name)}</b>{f'<em>{ELDER}</em>' if elder else ''}</li>"
        for i, (name, elder) in enumerate(p.fighters)
    )
    return (f'<article class="lw-cell" id="s{p.season}w{p.week}-{escape(p.sect)}"><span class="lw-when">{WEEK.format(n=cn_number(p.week))}</span>'
            f'<h3 class="lw-sect">{escape(p.name)}</h3><ul class="lw-who">{who}</ul>'
            f'<div class="lw-foot"><span>{escape(BEAT.format(foe=p.foe))}</span><b>{escape(p.score)}</b></div></article>')


def band_html(b: Band) -> str:
    crown = f'<span class="lw-crown"><i aria-hidden="true">金</i>{CROWN}・{escape(b.first)}</span>' if b.first else ""
    live = f"<small>{LIVE}</small>" if b.live else ""
    cells = "".join(panel_html(p) for p in reversed(b.panels))  # 新的在前：rtl 排出來就在最右邊
    strip = cells or '<p class="lw-bare">這一季還沒有門派勝出。</p>'  # 待 joy 潤
    return (f'<section class="lw-band"><div class="lw-bh"><h2>第{cn_number(b.season)}季</h2>{crown}{live}</div>'
            f'<div class="lw-strip">{strip}</div></section>')


def page(bands: list[Band]) -> str:
    body = "".join(band_html(b) for b in bands) if bands else f'<div class="lw-empty">{EMPTY}</div>'
    helps = "".join(f"<li>{escape(x)}</li>" for x in HELP)
    return f"""<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>論劍壁・天下大勢</title><meta name="robots" content="noindex">
<meta name="theme-color" content="#f4ede0" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#16130f" media="(prefers-color-scheme: dark)">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=LXGW+WenKai+TC:wght@400;700&display=swap">
<link rel="stylesheet" href="/static/style.css"><style>{CSS}</style></head>
<body><div class="lw"><nav class="lw-top"><a href="/">‹ 回江湖</a></nav>
<header class="lw-hero"><img src="{HERO}" alt=""><div class="lw-plaque">論劍壁</div></header>
<p class="lw-lead">{LEAD}</p>
{body}
<details class="lw-help"><summary>？ 怎樣畫上此壁</summary><ul>{helps}</ul></details>
</div></body></html>"""
