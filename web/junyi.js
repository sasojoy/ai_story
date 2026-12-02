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
  const JY_TABLE_HINT = "點座位聽他說話、看他擺的陣。散會時，主張定下那一路的人擺的陣合成一陣，{host}照這一陣用兵；兩軍的陣勢相剋（固守剋強攻、強攻剋奇襲、奇襲剋固守），剋住對面就佔先手。{post}一場會只能獻一次策。"; // 待 joy 潤
  const JY_TABLE_POST = "話說得好、被議事錄點名的人，決戰時由{host}親點職位。"; // 待 joy 潤：那件大事是全服決戰才寫
  const JY_T_MOVE = "陣勢：{move}"; // 待 joy 潤：你擺的這一陣是哪一種陣勢
  const JY_MOVE_GLYPH = { "強攻": "攻", "固守": "守", "奇襲": "奇" }; // 待 joy 潤：桌上每個位置旁的小字（這個位置是哪一種打法）
  const JY_CLASH_US = "我軍"; // 待 joy 潤：議事錄上兩軍陣勢的小印
  const JY_CLASH = { "1": "剋", "-1": "受剋", "0": "不相剋" }; // 待 joy 潤
  const JY_CLASH_OFF = "無人擺陣，不算"; // 待 joy 潤
  const JY_ROLE = "{host}親點：{role}"; // 待 joy 潤
  const JY_T_RANKS = ["末座", "次席", "上席"]; // 待 joy 潤：座次（被議事錄點過名的人下一場往前坐）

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
    const x = r.clash;
    const hits = x ? `<div class="jy-hits"><span class="jy-hit${x.live && x.result > 0 ? " on" : ""}">${JY_CLASH_US}<em>${esc(x.mine)}</em></span><span class="jy-hit-vs">${x.live ? JY_CLASH[String(x.result)] : JY_CLASH_OFF}</span><span class="jy-hit${x.live && x.result < 0 ? " off" : ""}">${esc(x.foe_name)}<em>${esc(x.foe)}</em></span></div>` : "";
    const role = r.role ? `<p class="jy-role-mine">${esc(JY_ROLE.replace("{host}", c.host).replace("{role}", r.role))}</p>` : "";
    return `<div class="jy-record"><div class="jy-record-h"><span class="jy-stamp">${JY_STAMP}</span><div><small>${JY_RECORD}</small><b>${esc(r.name)}</b></div></div>${(r.lines || []).map((t) => `<p>${esc(t)}</p>`).join("")}${hits}${role}</div>`;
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

  function jyMapHtml(t) { // 桌上那張輿圖：長社一帶，上北下南（主機畫的水墨圖）。草營在北、城在中、官軍營在西、潁水橫在南、鄉里在水南。兩軍看的是同一張
    const names = (t.names || []).map(([text, x, y]) => `<em style="left:${Number(x)}%;top:${Number(y)}%">${esc(text)}</em>`).join("");
    return `<img class="jy-map" src="/static/img/junyi/map-${esc(t.map)}.webp" alt="" decoding="async"><div class="jy-names" aria-hidden="true">${names}</div>`;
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
      const label = `<i>${esc(sp.short)}${sp.move ? `<u>${esc(JY_MOVE_GLYPH[sp.move] || "")}</u>` : ""}</i>`;
      if (!opts.live) return `<span class="jy-spot${tok ? " has" : ""}" ${pos}>${inner}${label}</span>`;
      return `<button type="button" class="jy-spot${tok ? " has" : ""}${opts.hand ? " can" : ""}" ${pos} data-act="jy-spot" data-spot="${esc(sp.id)}" aria-label="${esc(sp.name)}${tok ? `：${esc(tok.name)}` : ""}">${inner}${label}</button>`;
    }).join("");
    return `<div class="jy-table"><span class="jy-rod top"></span><div class="jy-scroll">${jyMapHtml(t)}${spots}${opts.stamp ? `<span class="jy-stamp jy-table-stamp">${JY_STAMP}</span>` : ""}</div><span class="jy-rod low"></span>${opts.plate ? `<span class="jy-plate">${esc(opts.plate)}</span>` : ""}</div>`;
  }

  function jySeatHtml(c, st, who, glyph, name, cls, pic) {
    const on = st.who === who;
    const face = who === "host" ? `<img src="/static/img/figures/${esc(c.host_id)}.webp" alt="" decoding="async">`
      : pic ? `<img src="/static/img/junyi/man-${esc(who)}.webp" alt="" decoding="async">` : `<b>${esc(glyph)}</b>`;
    return `<button type="button" class="jy-seat ${cls}${on ? " on" : ""}" data-act="jy-seat" data-who="${esc(who)}" aria-pressed="${on}"><span class="jy-face">${face}</span><small>${esc(name)}</small></button>`;
  }

  function jyRoomHtml(c, st, mode) { // 圍桌那一景。mode："live" 還能開口、"said" 開過口、"done" 散了會
    const men = c.colleagues || [], t = c.table;
    const man = (i) => (men[i] ? jySeatHtml(c, st, men[i].id, String(men[i].role).slice(0, 1), String(men[i].name).length > 4 ? men[i].role : men[i].name, "man", men[i].face) : "");
    const sel = men.find((x) => x.id === st.who);
    let shown, opts;
    if (mode === "done") {
      shown = c.record.form || t.forms[c.record.road]; opts = { stamp: true, plate: JY_FORM_FINAL.replace("{host}", c.host) }; // 有人擺陣：定下的是合起來的那一陣；沒人擺：主公自己的布置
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
        <div class="jy-near">${jySeatHtml(c, st, "me", JY_T_ME, JY_T_RANKS[Number(c.rank) || 0], c.rank ? "me up" : "me")}${mode === "live" ? jyPicksHtml(c, st) : ""}</div>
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
    const sum = {}; // 這一陣是哪一種陣勢（跟伺服器 rules.form_move 同一條規則：兵力最重的那一種打法，一樣重看主力；這裡只是先念出來）
    for (const k of t.tokens) { const sp = t.spots.find((x) => x.id === st.placed[k.id]); if (sp && sp.move) sum[sp.move] = (sum[sp.move] || 0) + (Number(k.power) || 0); }
    const best = Math.max(0, ...Object.values(sum)), tops = ["強攻", "固守", "奇襲"].filter((mv) => best && sum[mv] === best);
    const anchorAt = t.spots.find((x) => x.id === st.placed[t.anchor]);
    const move = anchorAt && tops.includes(anchorAt.move) ? anchorAt.move : tops[0] || "";
    const forceLine = hand || !move ? "" : `<span class="jy-read-force"><b class="on">${esc(JY_T_MOVE.replace("{move}", move))}</b></span>`;
    const verdict = !hand && road ? `<p class="jy-read-road">${esc(JY_T_READ.replace("{road}", jyRoadName(c, road))).replace(`「${esc(jyRoadName(c, road))}」`, `<strong>${esc(jyRoadName(c, road))}</strong>`)}${forceLine}</p>` : "";
    return `<section class="jy-box" data-side="${esc(c.host_id)}"><header><h4>${esc(t.hand)}</h4>${n ? `<button type="button" class="jy-clear" data-act="jy-clear">${JY_T_CLEAR}</button>` : ""}</header>
        ${c.scout ? `<p class="jy-scout">${esc(c.scout)}</p>` : ""}
        <p class="jy-read">${esc(read)}</p>${verdict}
        <form id="jy-speak" class="jy-form"><input id="jy-text" name="text" maxlength="${Number(c.chars) || 60}" placeholder="${esc(JY_TEXT_PH)}" autocomplete="off" value="${esc(st.text || "")}"><button class="btn" type="submit">${JY_OWN_GO}</button></form>
        ${none ? `<button class="btn jy-skip" data-act="choose" data-id="junyi:none">${esc(c.none_label)}</button>` : ""}
        <small>${esc(JY_TABLE_HINT.replace("{post}", c.showdown ? JY_TABLE_POST : "").replaceAll("{host}", c.host))}</small>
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
