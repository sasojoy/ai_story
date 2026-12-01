/* 軍議（功能包 junyi；Joy 2026-12-01「可以 這是其中一種」，凸顯大勢與人物細稿）。
 *
 * 伺服器送 main.junyi.card（我這一邊此刻那一場會）。畫兩樣：
 *   1. 江湖頁眼下的一件（junyiEyeItem，web/jianghu.js 的 jhEyeItems 問）：「軍議」小印、哪一場、此刻到哪一步
 *   2. 點開的那一層（junyiSheetHtml，jianghu.js 的 jhSheetHtml 問 sheet "junyi"），照階段換：
 *      議帖（赴會、告假）→ 帳內（帳外那一句、主公的問話、四位同僚各一句與附議鈕、自己獻策的一格、無異議）
 *      → 開過口（你主張的、主公回的那一句、幾時散會）→ 議事錄（定了哪一路、採誰之議、跟史書一樣不一樣）
 *      帳內有會議桌的（card.table；Joy 2026-12-01「能不能做個會議桌 然後排兵布陣」「這個畫面我要很精緻」）畫成圍桌：
 *      主公坐上首、四位同僚分坐兩側、你在末座，中間一張攤著輿圖的桌。點座位聽那個人說話、看他擺的陣；
 *      點自己的兵符再點桌上的位置就是擺陣（只算主張：歸到哪一路由伺服器照位置算，這裡只是先念給他聽）。
 *      此刻點了誰、手上拿哪一枚、擺了哪幾枚、寫到一半的那一句記在 S.jy（只在這台瀏覽器、不送伺服器，獻策那一下才送）。
 * 赴會、告假、附議、無異議走殼的 choose（junyi:go、junyi:skip、junyi:back:<路>、junyi:none）；
 * 自己獻策是表單 jy-speak（送 /api/do/junyi_speak，等主公回話）。
 */
"use strict";

  const JY_SEAL = "軍議"; // 待 joy 潤：眼下那一件的小印
  const JY_CALL = "議帖"; // 待 joy 潤：帖子左邊的直書
  const JY_SUB_CALL = "議帖到了，等你回話"; // 待 joy 潤
  const JY_SUB_IN = "帳裡都在等你開口"; // 待 joy 潤
  const JY_SUB_WAIT = "{when} 散會，等主簿送議事錄"; // 待 joy 潤
  const JY_SUB_DONE = "散會了，議事錄在這裡"; // 待 joy 潤
  const JY_BTN_CALL = "看帖"; // 待 joy 潤
  const JY_BTN_IN = "進帳"; // 待 joy 潤
  const JY_BTN_LOOK = "看看"; // 待 joy 潤
  const JY_GO = "赴會"; // 待 joy 潤
  const JY_CLOSES = "{when} 散會"; // 待 joy 潤
  const JY_OUTSIDE = "進去之前"; // 待 joy 潤：進帳前那一句上面的小字
  const JY_BACK = "附議"; // 待 joy 潤
  const JY_OWN = "自己說"; // 待 joy 潤
  const JY_OWN_PH = "起身說一句你的主張"; // 待 joy 潤
  const JY_OWN_GO = "獻策"; // 待 joy 潤
  const JY_OWN_HINT = "{host}會聽，話說到他心裡，份量更重。一場會只能開一次口。"; // 待 joy 潤
  const JY_MINE = "你主張"; // 待 joy 潤
  const JY_MINE_NONE = "這一場你沒有主張"; // 待 joy 潤
  const JY_AWAY = "你告了假。散會之後，主簿會把議事錄送來。"; // 待 joy 潤
  const JY_LATE = "你沒趕上這一場。"; // 待 joy 潤：散會了、沒到過也沒告假
  const JY_RECORD = "議事錄"; // 待 joy 潤
  const JY_STAMP = "定策"; // 待 joy 潤
  const JY_T_ME = "你"; // 待 joy 潤：末座那一席
  const JY_T_SEAT = "末座"; // 待 joy 潤
  const JY_FORM_OF = "{who}的陣"; // 待 joy 潤：桌邊的小牌
  const JY_FORM_MINE = "你的陣"; // 待 joy 潤
  const JY_FORM_FINAL = "{host}定的陣"; // 待 joy 潤
  const JY_FORM_EMPTY = "桌上還空著"; // 待 joy 潤
  const JY_T_PICK = "先點一枚，再點桌上亮起來的位置。"; // 待 joy 潤
  const JY_T_PLACE = "把「{token}」放到桌上亮著的位置。"; // 待 joy 潤
  const JY_T_READ = "這一陣是「{road}」的打法。"; // 待 joy 潤
  const JY_T_AT = "{token}在{spot}"; // 待 joy 潤
  const JY_TEXT_PH = "想多說一句也行，可以不寫"; // 待 joy 潤
  const JY_T_CLEAR = "收回重擺"; // 待 joy 潤
  const JY_TABLE_HINT = "點座位聽他說話、看他擺的陣。{host}會看你的陣，多說一句說到他心裡，份量更重。一場會只能獻一次策。"; // 待 joy 潤
  const JY_T_WIND = "夜風"; // 待 joy 潤：輿圖上的字
  const JY_T_MAP = { camp: "黃巾草營", city: "長社", fort: "官軍營", river: "潁水", north: "北" }; // 待 joy 潤：輿圖上的字

  const jyCard = (m) => (m && m.junyi && m.junyi.card) || null;
  const jyOpt = (m, id) => ((m && m.options) || []).find((o) => o.id === id);
  const jyWhen = (c) => String(c.closes || "").replace(/^第\s*\d+\s*週・/, "");

  // 江湖頁眼下的一件：要回話、要開口的亮著；開過口、告了假、散了會的排進在等的
  function junyiEyeItem(m) {
    const c = jyCard(m);
    if (!c) return null;
    const base = { seal: JY_SEAL, title: c.title, attrs: 'data-act="jh-sheet" data-sheet="junyi"' };
    if (c.phase === "decided") return { ...base, key: `jy:${c.id}:done`, sub: JY_SUB_DONE, btn: JY_BTN_LOOK, wait: !(c.inside || c.away) };
    if (c.mine || c.away) return { ...base, key: `jy:${c.id}:wait`, sub: JY_SUB_WAIT.replace("{when}", jyWhen(c)), btn: JY_BTN_LOOK, wait: true };
    if (c.inside) return { ...base, key: `jy:${c.id}:in`, sub: JY_SUB_IN, btn: JY_BTN_IN };
    return { ...base, key: `jy:${c.id}:call`, sub: JY_SUB_CALL, btn: JY_BTN_CALL };
  }

  function jyHost(c) { // 主公的立繪小方印與名字（主公一定是人物表上有圖的那幾位：內容驗證守）
    return `<div class="jy-host"><img src="/static/img/figures/${esc(c.host_id)}.webp" alt="" decoding="async"><div><b>${esc(c.host)}</b><small>${esc(c.venue)}</small></div></div>`;
  }

  function jyCallHtml(m, c) { // 議帖：左邊朱紅直書「議帖」，右邊帖文；底下赴會、告假
    const skip = jyOpt(m, "junyi:skip");
    return `<div class="jy-call"><span class="jy-call-tag">${JY_CALL}</span><div class="jy-call-b"><p>${esc(c.call)}</p><small>${esc(JY_CLOSES.replace("{when}", jyWhen(c)))}</small></div></div>
        <p class="jy-note">${esc(c.call_note)}</p>
        <div class="jy-acts"><button class="btn jy-go" data-act="choose" data-id="junyi:go">${JY_GO}</button>${skip ? `<button class="btn jy-skip" data-act="choose" data-id="junyi:skip">${esc(c.leave_label)}</button>` : ""}</div>`;
  }

  function jyTentHtml(c, canSpeak) { // 帳內：帳外那一句、主公的問話、四位同僚
    const rows = (c.colleagues || []).map((x) => {
      const road = (c.roads || []).find((r) => r.id === x.road);
      const btn = canSpeak && road ? `<button class="jy-back" data-act="choose" data-id="junyi:back:${esc(road.id)}">${JY_BACK}</button>` : "";
      return `<li class="jy-man"><span class="jy-role">${esc(String(x.role).slice(0, 1))}</span><div class="jy-man-b"><b>${esc(x.name)}${road ? `<i>${esc(road.name)}</i>` : ""}</b><p>${esc(x.line)}</p></div>${btn}</li>`;
    }).join("");
    return `<div class="jy-out"><small>${JY_OUTSIDE}・${esc(c.outside.who)}</small><p>${esc(c.outside.line)}</p></div>
        ${jyHost(c)}
        <p class="jy-ask">${esc(c.ask)}</p>
        <ul class="jy-men">${rows}</ul>`;
  }

  function jySpeakHtml(m, c) { // 自己獻策的一格與無異議
    const none = jyOpt(m, "junyi:none");
    return `<section class="jy-own"><h4>${JY_OWN}</h4>
        <form id="jy-speak" class="jy-form"><input name="text" maxlength="${Number(c.chars) || 60}" placeholder="${esc(JY_OWN_PH)}" autocomplete="off"><button class="btn" type="submit">${JY_OWN_GO}</button></form>
        <small>${esc(JY_OWN_HINT.replace("{host}", c.host))}</small>
        ${none ? `<button class="btn jy-skip" data-act="choose" data-id="junyi:none">${esc(c.none_label)}</button>` : ""}
      </section>`;
  }

  function jySaidHtml(c, noReply) { // 開過口：你主張的、主公回的那一句（noReply：圍桌那一景裡主公的話已經在桌下那一格）
    const mine = c.mine && c.mine.name ? `<p class="jy-mine"><small>${JY_MINE}</small><b>${esc(c.mine.name)}</b></p>` : `<p class="jy-mine none">${JY_MINE_NONE}</p>`;
    return `${mine}${c.reply && !noReply ? `<p class="jy-reply">${esc(c.reply)}</p>` : ""}`;
  }

  function jyRecordHtml(c) { // 主簿的議事錄：朱印「定策」、哪一路、幾行
    const r = c.record;
    return `<div class="jy-record"><div class="jy-record-h"><span class="jy-stamp">${JY_STAMP}</span><div><small>${JY_RECORD}</small><b>${esc(r.name)}</b></div></div>${(r.lines || []).map((t) => `<p>${esc(t)}</p>`).join("")}</div>`;
  }

  // ── 會議桌 ──

  function jyState(c) { // 這一場會在這台瀏覽器上的暫時狀態（換了一場就重來）
    if (!S.jy || S.jy.id !== c.id) S.jy = { id: c.id, who: "host", hand: null, placed: {}, text: "" };
    return S.jy;
  }

  function jyRoadOf(c, placed) { // 這一陣是哪一路的打法（跟伺服器 rules.form_road 同一條規則；這裡只是先念出來，記帳照伺服器算的）
    const t = c.table, roads = (c.roads || []).map((r) => r.id), n = {};
    const roadAt = (spot) => (t.spots.find((x) => x.id === spot) || {}).road;
    for (const r of roads) n[r] = 0;
    for (const k of Object.keys(placed)) { const r = roadAt(placed[k]); if (r in n) n[r] += 1; }
    const best = Math.max(0, ...roads.map((r) => n[r]));
    if (!best) return "";
    const top = roads.filter((r) => n[r] === best), anchor = roadAt(placed[t.anchor]);
    return top.includes(anchor) ? anchor : top[0];
  }

  const jyFormText = (placed) => Object.keys(placed).sort().map((k) => `${k}=${placed[k]}`).join(",");
  const jyRoadName = (c, id) => ((c.roads || []).find((r) => r.id === id) || {}).name || "";

  function jyMapSvg() { // 桌上那張輿圖：長社一帶，上北下南。草營在北、城在中、官軍營在西、潁水橫在南、鄉里在水南。兩軍看的是同一張
    const grass = [];
    for (let i = 0; i < 46; i += 1) { // 草：固定的一把短撇（不用亂數，每次畫出來一樣）
      const x = 34 + ((i * 53) % 236), y = 26 + ((i * 37) % 78), h = 5 + (i % 4);
      grass.push(`M${x} ${y}q1 -${h} 3 -${h + 2}M${x + 3} ${y}q0 -${h - 1} -1 -${h + 1}`);
    }
    const tent = (x, y, s) => `<path d="M${x} ${y}l${6 * s} -${9 * s}l${6 * s} ${9 * s}z" fill="#c9a24a" stroke="#4a3a1c" stroke-width="1"/><path d="M${x + 6 * s} ${y - 9 * s}v-${5 * s}h${5 * s}l-${1.5 * s} ${1.6 * s}l${1.5 * s} ${1.6 * s}h-${5 * s}" fill="#b8862b" stroke="#4a3a1c" stroke-width=".7"/>`;
    const roof = (x, y, w) => `<path d="M${x} ${y}l${w / 2} -${w * 0.42}l${w / 2} ${w * 0.42}z" fill="#8a7350" stroke="#3a2e1f" stroke-width="1"/><path d="M${x + 2} ${y}v${w * 0.36}h${w - 4}v-${w * 0.36}" fill="#e3d3ad" stroke="#3a2e1f" stroke-width=".9"/>`;
    return `<svg class="jy-map" viewBox="0 0 300 360" role="img" aria-label="${esc(JY_T_MAP.city)}">
      <defs>
        <filter id="jy-f-brush" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency=".035" numOctaves="2" seed="7" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="3.2"/></filter>
        <filter id="jy-f-wash" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="5"/></filter>
        <filter id="jy-f-paper"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="3" seed="3"/><feColorMatrix values="0 0 0 0 .35  0 0 0 0 .26  0 0 0 0 .14  0 0 0 .22 0"/></filter>
        <radialGradient id="jy-g-age" cx="50%" cy="46%" r="72%"><stop offset="55%" stop-color="#8a6a36" stop-opacity="0"/><stop offset="100%" stop-color="#6e5126" stop-opacity=".42"/></radialGradient>
        <linearGradient id="jy-g-water" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#8fa9ad"/><stop offset=".5" stop-color="#a9bfbe"/><stop offset="1" stop-color="#86a2a8"/></linearGradient>
      </defs>
      <rect width="300" height="360" fill="#ead9b3"/>
      <g filter="url(#jy-f-wash)">
        <path d="M22 22C90 8 210 10 280 24C292 60 286 96 268 112C200 124 96 122 30 110C12 84 12 48 22 22z" fill="#a39a4e" opacity=".5"/>
        <ellipse cx="46" cy="150" rx="40" ry="20" fill="#7d7a5e" opacity=".35"/>
        <ellipse cx="150" cy="196" rx="54" ry="44" fill="#d9bf86" opacity=".5"/>
        <path d="M-10 262C50 240 96 286 150 270S240 248 310 286V310C240 276 200 300 150 298S50 268 -10 292z" fill="url(#jy-g-water)" opacity=".85"/>
      </g>
      <g filter="url(#jy-f-brush)" fill="none" stroke-linecap="round" stroke-linejoin="round">
        <path d="${grass.join("")}" stroke="#5d5a22" stroke-width="1.1" opacity=".75"/>
        <path d="M14 162q14 -26 26 -8q8 -22 22 -2q6 -10 16 6" stroke="#3a2e1f" stroke-width="2.2"/>
        <path d="M22 160q8 -10 14 -2M48 158q6 -8 12 0" stroke="#3a2e1f" stroke-width="1" opacity=".6"/>
        <path d="M-6 268C52 248 98 292 150 277S242 254 306 290" stroke="#4d666b" stroke-width="1.3" opacity=".8"/>
        <path d="M-6 286C50 264 98 306 150 293S240 272 306 304" stroke="#4d666b" stroke-width="1" opacity=".55"/>
        <path d="M40 276q8 -4 16 0M196 268q8 -4 16 0M250 284q7 -3 14 0M118 290q8 -4 16 0" stroke="#4d666b" stroke-width=".9" opacity=".7"/>
        <path d="M150 152V118M150 240v30M112 196H78M188 196h52q14 0 18 14" stroke="#6b5a3a" stroke-width="1.4" stroke-dasharray="1 5"/>
        <path d="M150 270v14M150 300q4 14 44 16" stroke="#6b5a3a" stroke-width="1.4" stroke-dasharray="1 5"/>
        <rect x="112" y="154" width="76" height="86" fill="#e6d3a4" stroke="#2f261b" stroke-width="2.6"/>
        <path d="M112 154v-6h9v6m6 0v-6h9v6m6 0v-6h9v6m6 0v-6h9v6m6 0v-6h9v6M112 240v6h9v-6m6 0v6h9v-6m6 0v6h9v-6m6 0v6h9v-6m6 0v6h9v-6" stroke="#2f261b" stroke-width="1.6"/>
        <path d="M143 154v-12h14v12M143 240v12h14v-12M112 190h-11v13h11M188 190h11v13h-11" fill="#d4bd86" stroke="#2f261b" stroke-width="1.8"/>
        <path d="M150 166v62M124 197h52" stroke="#8b775034" stroke-width="5"/>
        <path d="M150 166v62M124 197h52" stroke="#7a6844" stroke-width=".8" opacity=".6"/>
        <path d="M24 196h58v40H24z" stroke="#2f261b" stroke-width="1.8" stroke-dasharray="7 3"/>
        <path d="M24 190v6M36 190v6M48 190v6M60 190v6M72 190v6M82 190v6" stroke="#2f261b" stroke-width="1.4"/>
        <path d="M262 62q-26 -10 -52 0M270 78q-30 -10 -58 2M262 94q-24 -8 -46 2" stroke="#3a2e1f" stroke-width="1.5" opacity=".75"/>
        <path d="M216 56l-7 6l8 4M218 74l-7 6l8 4M222 90l-7 6l8 4" stroke="#3a2e1f" stroke-width="1.5" opacity=".75"/>
        <path d="M92 282h20M96 278v8M108 278v8" stroke="#3a2e1f" stroke-width="1.5"/>
      </g>
      ${tent(96, 66, 1)}${tent(128, 54, 1.15)}${tent(160, 70, 1)}${tent(70, 92, .9)}${tent(186, 96, .9)}${tent(134, 98, .95)}
      <path d="M36 228l7 -10l7 10zM54 228l7 -10l7 10z" fill="#d9d2c0" stroke="#2f261b" stroke-width="1"/>
      <path d="M52 210v-16h10l-3 3l3 3h-10" fill="#9c2b22" stroke="#2f261b" stroke-width=".7"/>
      ${roof(206, 320, 20)}${roof(232, 326, 16)}${roof(214, 342, 14)}${roof(86, 304, 15)}${roof(104, 310, 12)}
      <g font-family="'LXGW WenKai TC','Kaiti TC','BiauKai','DFKai-SB',serif" fill="#2f261b" text-anchor="middle">
        <text x="150" y="42" font-size="13" font-weight="700" letter-spacing="3" stroke="#ead9b3" stroke-width="3" paint-order="stroke">${esc(JY_T_MAP.camp)}</text>
        <rect x="134" y="204" width="32" height="20" rx="2" fill="#9c2b22"/><text x="150" y="219" font-size="14" font-weight="700" fill="#f6e9c8" letter-spacing="1">${esc(JY_T_MAP.city)}</text>
        <text x="53" y="250" font-size="11" stroke="#ead9b3" stroke-width="3" paint-order="stroke">${esc(JY_T_MAP.fort)}</text>
        <text x="268" y="278" font-size="11" fill="#3f585d" font-style="italic">${esc(JY_T_MAP.river)}</text>
        <text x="258" y="50" font-size="11" stroke="#ead9b3" stroke-width="3" paint-order="stroke">${esc(JY_T_WIND)}</text>
        <path d="M22 336l5 -14l5 14l-5 -4z" fill="#2f261b"/><text x="27" y="350" font-size="10">${esc(JY_T_MAP.north)}</text>
      </g>
      <rect width="300" height="360" filter="url(#jy-f-paper)" opacity=".55"/>
      <rect width="300" height="360" fill="url(#jy-g-age)"/>
      <rect x="5" y="5" width="290" height="350" fill="none" stroke="#3a2e1f" stroke-width="1.2" opacity=".55"/><rect x="8.5" y="8.5" width="283" height="343" fill="none" stroke="#3a2e1f" stroke-width=".5" opacity=".5"/>
    </svg>`;
  }

  function jyTokHtml(t, cls) { // 一枚兵符（官軍是漆木方符、黃巾是石子：樣式照 .jy-tent 的 data-side）
    return `<span class="jy-tok jy-tok-${esc(t.id)}${cls ? ` ${cls}` : ""}" aria-hidden="true"><b>${esc(t.glyph)}</b></span>`;
  }

  function jyTableHtml(c, shown, opts) { // 桌子：木框、卷軸、輿圖、位置與兵符。shown：{兵符: 位置}；opts.live 能擺、opts.ghost 別人的陣、opts.hand 手上那一枚、opts.stamp 蓋定策
    const t = c.table, at = {};
    for (const k of Object.keys(shown || {})) at[shown[k]] = t.tokens.find((x) => x.id === k);
    const spots = t.spots.map((sp) => {
      const tok = at[sp.id], pos = `style="left:${Number(sp.x)}%;top:${Number(sp.y)}%"`;
      const inner = tok ? jyTokHtml(tok, opts.ghost ? "ghost" : "") : "";
      const label = `<i>${esc(sp.short)}</i>`;
      if (!opts.live) return `<span class="jy-spot${tok ? " has" : ""}" ${pos}>${inner}${label}</span>`;
      return `<button type="button" class="jy-spot${tok ? " has" : ""}${opts.hand ? " can" : ""}" ${pos} data-act="jy-spot" data-spot="${esc(sp.id)}" aria-label="${esc(sp.name)}${tok ? `：${esc(tok.name)}` : ""}">${inner}${label}</button>`;
    }).join("");
    return `<div class="jy-table"><span class="jy-rod top"></span><div class="jy-scroll">${jyMapSvg()}${spots}${opts.stamp ? `<span class="jy-stamp jy-table-stamp">${JY_STAMP}</span>` : ""}</div><span class="jy-rod low"></span>${opts.plate ? `<span class="jy-plate">${esc(opts.plate)}</span>` : ""}</div>`;
  }

  function jySeatHtml(c, st, who, glyph, name, cls) {
    const on = st.who === who;
    const face = who === "host" ? `<img src="/static/img/figures/${esc(c.host_id)}.webp" alt="" decoding="async">` : `<b>${esc(glyph)}</b>`;
    return `<button type="button" class="jy-seat ${cls}${on ? " on" : ""}" data-act="jy-seat" data-who="${esc(who)}" aria-pressed="${on}"><span class="jy-face">${face}</span><small>${esc(name)}</small></button>`;
  }

  function jyRoomHtml(c, st, mode) { // 圍桌那一景。mode："live" 還能開口、"said" 開過口、"done" 散了會
    const men = c.colleagues || [], t = c.table;
    const man = (i) => (men[i] ? jySeatHtml(c, st, men[i].id, String(men[i].role).slice(0, 1), String(men[i].name).length > 4 ? men[i].role : men[i].name, "man") : "");
    const sel = men.find((x) => x.id === st.who);
    let shown, opts;
    if (mode === "done") {
      shown = t.forms[c.record.road]; opts = { stamp: true, plate: JY_FORM_FINAL.replace("{host}", c.host) };
    } else if (sel && sel.road) {
      shown = t.forms[sel.road]; opts = { ghost: true, plate: JY_FORM_OF.replace("{who}", sel.name) };
    } else if (mode === "live") {
      shown = st.placed; opts = { live: true, hand: st.hand, plate: Object.keys(st.placed).length ? JY_FORM_MINE : JY_FORM_EMPTY };
    } else {
      shown = (c.mine && c.mine.form) || {}; opts = { plate: c.mine && c.mine.form ? JY_FORM_MINE : JY_FORM_EMPTY };
    }
    return `<div class="jy-tent" data-side="${esc(c.host_id)}">
        <div class="jy-canopy" aria-hidden="true"></div>
        ${jySeatHtml(c, st, "host", "", c.host, "host")}
        <div class="jy-side">${man(0)}${man(2)}</div>
        ${jyTableHtml(c, shown, opts)}
        <div class="jy-side">${man(1)}${man(3)}</div>
        <div class="jy-near">${jySeatHtml(c, st, "me", JY_T_ME, JY_T_SEAT, "me")}${mode === "live" ? jyPicksHtml(c, st) : ""}</div>
      </div>`;
  }

  function jySayHtml(c, st, canSpeak) { // 桌下：此刻點的那個人說的話（主公是他問的話，或回你的那一句）
    const sel = (c.colleagues || []).find((x) => x.id === st.who);
    if (!sel) {
      const head = `${c.host}：「`; // 回話那一句帶著「主公：「…」」的殼，這一格上面已經有名字，剝掉
      const said = c.mine && c.reply ? String(c.reply) : "";
      const line = !said ? c.ask : said.startsWith(head) && said.endsWith("」") ? said.slice(head.length, -1) : said;
      return `<div class="jy-say host"><b>${esc(c.host)}</b><p>${esc(line)}</p></div>`;
    }
    const road = (c.roads || []).find((r) => r.id === sel.road);
    const btn = canSpeak && road ? `<button class="jy-back" data-act="choose" data-id="junyi:back:${esc(road.id)}">${JY_BACK}</button>` : "";
    return `<div class="jy-say"><div class="jy-say-b"><b>${esc(sel.name)}<em>${esc(sel.role)}</em>${road ? `<i>${esc(road.name)}</i>` : ""}</b><p>${esc(sel.line)}</p></div>${btn}</div>`;
  }

  function jyPicksHtml(c, st) { // 你面前的三枚兵符（就在桌邊，跟桌子同一屏：點一枚、再點桌上）
    return `<div class="jy-picks">${c.table.tokens.map((k) => `<button type="button" class="jy-pick${st.hand === k.id ? " on" : ""}${st.placed[k.id] ? " used" : ""}" data-act="jy-tok" data-tok="${esc(k.id)}" aria-pressed="${st.hand === k.id}">${jyTokHtml(k)}<span>${esc(k.name)}</span></button>`).join("")}</div>`;
  }

  function jyTrayHtml(m, c, st) { // 桌下你的那一格：這一陣念出來、想多說的一句、獻策、收回、無異議
    const t = c.table, none = jyOpt(m, "junyi:none"), n = Object.keys(st.placed).length;
    const spotName = (id) => (t.spots.find((x) => x.id === id) || {}).name || "";
    const road = jyRoadOf(c, st.placed);
    const hand = t.tokens.find((k) => k.id === st.hand);
    const read = hand ? JY_T_PLACE.replace("{token}", hand.name)
      : !n ? JY_T_PICK
      : `${t.tokens.filter((k) => st.placed[k.id]).map((k) => JY_T_AT.replace("{token}", k.name).replace("{spot}", spotName(st.placed[k.id]))).join("、")}。`;
    const verdict = !hand && road ? `<p class="jy-read-road">${esc(JY_T_READ.replace("{road}", jyRoadName(c, road))).replace(`「${esc(jyRoadName(c, road))}」`, `<strong>${esc(jyRoadName(c, road))}</strong>`)}</p>` : "";
    return `<section class="jy-box" data-side="${esc(c.host_id)}"><header><h4>${esc(t.hand)}</h4>${n ? `<button type="button" class="jy-clear" data-act="jy-clear">${JY_T_CLEAR}</button>` : ""}</header>
        <p class="jy-read">${esc(read)}</p>${verdict}
        <form id="jy-speak" class="jy-form"><input id="jy-text" name="text" maxlength="${Number(c.chars) || 60}" placeholder="${esc(JY_TEXT_PH)}" autocomplete="off" value="${esc(st.text || "")}"><button class="btn" type="submit">${JY_OWN_GO}</button></form>
        ${none ? `<button class="btn jy-skip" data-act="choose" data-id="junyi:none">${esc(c.none_label)}</button>` : ""}
        <small>${esc(JY_TABLE_HINT.replace("{host}", c.host))}</small>
      </section>`;
  }

  function jyTableSheet(m, c) { // 有會議桌的那一場：進了帳之後的三個時刻
    const st = jyState(c);
    if (c.phase === "decided") return `${jyRoomHtml(c, st, "done")}${jyRecordHtml(c)}${c.inside ? jySaidHtml(c) : `<p class="jy-note">${c.away ? JY_AWAY : JY_LATE}</p>`}`;
    if (c.mine) return `${jyRoomHtml(c, st, "said")}${jySayHtml(c, st, false)}${jySaidHtml(c, true)}<p class="jy-note">${esc(JY_SUB_WAIT.replace("{when}", jyWhen(c)))}</p>`;
    return `${jyRoomHtml(c, st, "live")}${jySayHtml(c, st, true)}${jyTrayHtml(m, c, st)}<div class="jy-out"><small>${JY_OUTSIDE}・${esc(c.outside.who)}</small><p>${esc(c.outside.line)}</p></div>`;
  }

  function junyiSheetHtml(m) {
    const c = jyCard(m);
    if (!c) return "";
    let body;
    if (c.table && c.table.tokens && (c.inside || (c.phase === "decided" && c.record)) && !(c.phase !== "decided" && c.away)) {
      body = jyTableSheet(m, c);
    } else if (c.phase === "decided") {
      body = `${jyHost(c)}${c.record ? jyRecordHtml(c) : ""}${c.inside ? jySaidHtml(c) : `<p class="jy-note">${c.away ? JY_AWAY : JY_LATE}</p>`}`;
    } else if (c.away) {
      body = `${jyHost(c)}<p class="jy-note">${JY_AWAY}</p>`;
    } else if (!c.inside) {
      body = jyCallHtml(m, c);
    } else if (c.mine) {
      body = `${jySaidHtml(c)}<p class="jy-note">${esc(JY_SUB_WAIT.replace("{when}", jyWhen(c)))}</p>${jyTentHtml(c, false)}`; // 開過口：你的主張與主公的回話排最上面
    } else {
      body = `${jyTentHtml(c, true)}${jySpeakHtml(m, c)}`;
    }
    return `<div class="jy">${body}</div>`;
  }

  async function junyiForm(form, data) {
      if (form.id === "jy-speak") {
        const text = String(data.text || "").trim();
        const st = S.jy || { placed: {} }, shape = jyFormText(st.placed || {});
        if (!text && !shape) return;
        await doMain("junyi_speak", shape ? { text, form: shape } : { text });
      } // junyiForm
  } // junyiForm
  registerForms(junyiForm, ["jy-speak"]);

  function jyTap(act, el) { // 桌上的四種點法：只改這台瀏覽器上的暫時狀態（S.jy），再重畫
    const c = jyCard(S.main);
    if (!c) return;
    const st = jyState(c), live = c.phase === "open" && c.inside && !c.mine;
    if (act === "jy-seat") { st.who = el.dataset.who; st.hand = null; }
    if (act === "jy-tok" && live) { st.who = "me"; st.hand = st.hand === el.dataset.tok ? null : el.dataset.tok; }
    if (act === "jy-spot" && live) {
      const spot = el.dataset.spot, here = Object.keys(st.placed).find((k) => st.placed[k] === spot);
      if (st.hand) { if (here) delete st.placed[here]; st.placed[st.hand] = spot; st.hand = null; }
      else if (here) { delete st.placed[here]; st.hand = here; } // 點桌上的一枚：拿回手上，再點別處就是挪
    }
    if (act === "jy-clear") { st.placed = {}; st.hand = null; }
    renderPage();
  }

  async function junyiClick(act, el, ev) {
    switch (act) {
        case "jy-seat": jyTap(act, el); break;
        case "jy-tok": jyTap(act, el); break;
        case "jy-spot": jyTap(act, el); break;
        case "jy-clear": jyTap(act, el); break;
    } // junyiClick
  } // junyiClick
  registerClicks(junyiClick, ["jy-seat", "jy-tok", "jy-spot", "jy-clear"]);

  async function junyiChange(ev) {
    if (ev.target.id === "jy-text" && S.jy) S.jy.text = ev.target.value; // 寫到一半的那一句：點兵符會重畫，先記下來
  } // junyiChange
  registerChanges(junyiChange);
