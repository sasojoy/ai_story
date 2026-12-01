/* 軍議（功能包 junyi；Joy 2026-12-01「可以 這是其中一種」，凸顯大勢與人物細稿）。
 *
 * 伺服器送 main.junyi.card（我這一邊此刻那一場會）。畫兩樣：
 *   1. 江湖頁眼下的一件（junyiEyeItem，web/jianghu.js 的 jhEyeItems 問）：「軍議」小印、哪一場、此刻到哪一步
 *   2. 點開的那一層（junyiSheetHtml，jianghu.js 的 jhSheetHtml 問 sheet "junyi"），照階段換：
 *      議帖（赴會、告假）→ 帳內（帳外那一句、主公的問話、四位同僚各一句與附議鈕、自己獻策的一格、無異議）
 *      → 開過口（你主張的、主公回的那一句、幾時散會）→ 議事錄（定了哪一路、採誰之議、跟史書一樣不一樣）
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

  function jySaidHtml(c) { // 開過口：你主張的、主公回的那一句
    const mine = c.mine && c.mine.name ? `<p class="jy-mine"><small>${JY_MINE}</small><b>${esc(c.mine.name)}</b></p>` : `<p class="jy-mine none">${JY_MINE_NONE}</p>`;
    return `${mine}${c.reply ? `<p class="jy-reply">${esc(c.reply)}</p>` : ""}`;
  }

  function jyRecordHtml(c) { // 主簿的議事錄：朱印「定策」、哪一路、幾行
    const r = c.record;
    return `<div class="jy-record"><div class="jy-record-h"><span class="jy-stamp">${JY_STAMP}</span><div><small>${JY_RECORD}</small><b>${esc(r.name)}</b></div></div>${(r.lines || []).map((t) => `<p>${esc(t)}</p>`).join("")}</div>`;
  }

  function junyiSheetHtml(m) {
    const c = jyCard(m);
    if (!c) return "";
    let body;
    if (c.phase === "decided") {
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
        if (!text) return;
        await doMain("junyi_speak", { text });
      } // junyiForm
  } // junyiForm
  registerForms(junyiForm, ["jy-speak"]);
