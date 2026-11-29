/* 天下大勢的網頁前端：儲值（功能包 tianxia/features/topup/；Joy 2026-11-29「金流的事情現在來處理吧」）。說明見 app.js 檔頭。
 *
 * 開關（main.topup）開著時，萬寶閣的錢袋旁邊多一顆「＋儲值」，點了拉起「儲值」那一塊（S.mallTab = "topup"）：幾種面額，
 * 挑一種、確認，網頁跟伺服器開一張單（POST /api/topup/order），照回來的那張表整頁送到藍新的付款頁。
 * 付完（或 ATM 取了號）藍新把瀏覽器送回 /?topup=<單號>：載入時記下單號、拿掉網址上的查詢，江湖畫面到了就打開萬寶閣的儲值那一塊、
 * 輪那一張單（GET /api/topup/order/<單號>）直到入帳或失敗。元寶由伺服器入帳，這裡不算錢。
 */
"use strict";

  const topupOn = () => !!(S.main && S.main.topup && S.main.topup.on);

  const TOPUP_TITLE = "儲值"; // 待 joy 潤
  const TOPUP_SUB = "付新台幣，換元寶"; // 待 joy 潤
  const TOPUP_SAY = { // 待 joy 潤
    pick: "挑一種面額。按下去會換到藍新金流的付款頁，付好了會自動回來。",
    sandbox: "現在是測試環境：用藍新的測試卡號，不會扣真錢，入的元寶也只在測試。",
    going: "正在前往付款頁……",
    paid: "付好了，元寶已經入帳。",
    waiting: "ATM 轉帳帳號拿到了，轉好之後元寶會自動入帳（通常幾分鐘內）。",
    failed: "這一筆沒有付成，沒有扣到錢；可以再試一次。",
    created: "還在等付款結果……",
    bad: "付款頁回來的資料不對，這一筆先不算；若已經扣款，請到客服頁留單。",
    slow: "還沒等到結果。付款若已完成，元寶稍後會自動入帳；可以晚點回來看紀錄。",
  };
  const TOPUP_STATE = { created: "未付", waiting: "等轉帳", paid: "已入帳", failed: "沒付成" }; // 待 joy 潤
  const TOPUP_POLL_MS = 3000, TOPUP_POLL_TRIES = 20;

  // 藍新送回來的 ?topup=<單號>：記下來、拿掉（別的查詢留著）。單號只收英數與底線（bad 是驗不過）
  function topupReadBack() {
    try {
      const url = new URL(location.href);
      const no = url.searchParams.get("topup");
      if (!no || !/^[A-Za-z0-9_]{1,40}$/.test(no)) return null;
      url.searchParams.delete("topup");
      history.replaceState(null, "", url.pathname + url.search + url.hash);
      return no;
    } catch (e) {
      return null;
    }
  }
  const TOPUP_BACK = topupReadBack();

  // 錢袋旁邊那一顆（萬寶閣頂上；wanbao.js 的 wbTopHtml 與 mall.js 的 mallPurse 問它）
  function topupBtnHtml() {
    return topupOn() ? `<button class="tpu-add" data-act="topup-open" aria-label="${esc(TOPUP_TITLE)}">＋${esc(TOPUP_TITLE)}</button>` : "";
  }

  function topupPackHtml(p) {
    const got = (p.coins | 0) + (p.bonus | 0);
    const bonus = p.bonus ? `<small>含加贈 ${p.bonus | 0}</small>` : "";
    return `<button class="tpu-pack${S.topupPick === p.id ? " on" : ""}" data-act="topup-pick" data-id="${esc(p.id)}">
      <span class="tpu-got">${ingotSvg()}<b>${got}</b>${bonus}</span><span class="tpu-amt">NT$ ${p.amt | 0}</span></button>`;
  }

  function topupAskHtml(p) {
    const got = (p.coins | 0) + (p.bonus | 0);
    return `<div class="tpu-ask" role="group" aria-label="確認儲值"><p>付 <b>NT$ ${p.amt | 0}</b>，得 <b>${got} 元寶</b>。</p>
      <div class="mb-go"><button class="mb-btn gold" data-act="topup-go" data-id="${esc(p.id)}">去付款</button><button class="mb-btn" data-act="topup-cancel">再想想</button></div></div>`;
  }

  function topupOrderHtml(o) {
    const atm = o.state === "waiting" && o.atm ? `<span class="tpu-atm">銀行 ${esc(o.atm.bank)}・帳號 ${esc(o.atm.account)}${o.atm.expire ? `・${esc(o.atm.expire)} 前` : ""}</span>` : "";
    return `<li class="tpu-o tpu-${esc(o.state)}"><span>NT$ ${o.amt | 0} → ${(o.coins | 0) + (o.bonus | 0)} 元寶</span><b>${esc(TOPUP_STATE[o.state] || o.state)}</b>${atm}</li>`;
  }

  // 拉起的那一塊（wanbao.js、mall.js 問它）
  function topupSheetHtml() {
    const d = S.topupData;
    if (!d) return S.topupFail ? `<p class="mb-note">${esc(MALL_SAY.fail)}</p><button class="mb-btn" data-act="topup-open">再試一次</button>` : `<p class="mb-note">${esc(MALL_SAY.loading)}</p>`;
    if (!d.ready) return `<p class="mb-note">${esc(d.note || "")}</p>`;
    const say = S.topupSay ? `<p class="tpu-say ${esc(S.topupSay.kind)}" role="status">${esc(S.topupSay.text)}</p>` : "";
    const pick = d.packs.find((p) => p.id === S.topupPick);
    const sandbox = d.sandbox ? `<p class="tpu-sandbox">${esc(TOPUP_SAY.sandbox)}</p>` : "";
    const orders = d.orders && d.orders.length ? `<h3 class="tpu-h">最近的單</h3><ul class="tpu-os">${d.orders.map(topupOrderHtml).join("")}</ul>` : "";
    return `${say}${sandbox}<p class="mb-note">${esc(TOPUP_SAY.pick)}</p><div class="tpu-packs">${d.packs.map(topupPackHtml).join("")}</div>
      ${pick ? topupAskHtml(pick) : ""}${orders}`;
  }

  async function topupLoad() {
    try {
      S.topupData = await api("/api/topup");
      S.topupFail = false;
    } catch (e) { S.topupFail = true; }
    if (S.mallOpen && S.mallTab === "topup") renderMall();
  }

  async function topupOpen() {
    if (!S.mallOpen) await openMall();
    S.mallTab = "topup"; S.wbCat = null; S.mallPick = null; S.mallSay = null; S.topupPick = null;
    renderMall(false);
    await topupLoad();
  }

  // 照伺服器回的那張表整頁送到藍新（不經 fetch：付款頁要整頁換過去）
  function topupSubmit(form) {
    const f = document.createElement("form");
    f.method = "POST"; f.action = form.action; f.style.display = "none";
    for (const [k, v] of Object.entries(form.fields || {})) {
      const input = document.createElement("input");
      input.type = "hidden"; input.name = k; input.value = String(v);
      f.appendChild(input);
    }
    document.body.appendChild(f);
    f.submit();
  }

  async function topupGo(id) {
    if (S.topupBusy) return;
    S.topupBusy = true;
    S.topupSay = { kind: "", text: TOPUP_SAY.going };
    renderMall();
    try {
      const form = await api("/api/topup/order", { pack: id });
      topupSubmit(form);
    } catch (e) {
      S.topupBusy = false;
      S.topupSay = { kind: "no", text: (e && e.message) || TOPUP_SAY.failed };
      renderMall();
    }
  }

  // 藍新送回來之後：輪那一張單，入帳了把錢袋與江湖畫面一起換新
  async function topupWatch(no) {
    if (no === "bad") { S.topupSay = { kind: "no", text: TOPUP_SAY.bad }; renderMall(); return; }
    for (let i = 0; i < TOPUP_POLL_TRIES; i++) {
      let o = null;
      try { o = await api(`/api/topup/order/${encodeURIComponent(no)}`); } catch (e) { o = null; }
      if (o && o.state !== "created") {
        S.topupSay = { kind: o.state === "failed" ? "no" : "ok", text: TOPUP_SAY[o.state] || "" };
        await topupLoad();
        if (o.state === "paid") { await loadMall(); try { applyMain(await api("/api/main")); } catch (e) { /* 輪詢會補上 */ } }
        renderMall();
        return;
      }
      if (i === 0) { S.topupSay = { kind: "", text: TOPUP_SAY.created }; renderMall(); }
      await new Promise((ok) => setTimeout(ok, TOPUP_POLL_MS));
    }
    S.topupSay = { kind: "", text: TOPUP_SAY.slow };
    renderMall();
  }

  // 載入時帶著 ?topup= 回來的：等江湖畫面到了（開關開著）再打開儲值那一塊
  (function topupBack(tries) {
    if (!TOPUP_BACK) return;
    if (typeof S === "undefined" || !S.main) { if (tries < 60) setTimeout(() => topupBack(tries + 1), 500); return; }
    if (!topupOn()) return;
    topupOpen().then(() => topupWatch(TOPUP_BACK));
  })(0);

  async function topupClick(act, el, ev) {
    switch (act) {
        case "topup-open": await topupOpen(); break;
        case "topup-pick": // 挑了一種：確認那一塊畫在面額底下，捲到看得到
          S.topupPick = S.topupPick === el.dataset.id ? null : el.dataset.id; S.topupSay = null; renderMall();
          if (S.topupPick) { const ask = document.querySelector(".tpu-ask"); if (ask && ask.scrollIntoView) ask.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
          break;
        case "topup-cancel": S.topupPick = null; renderMall(); break;
        case "topup-go": await topupGo(el.dataset.id); break;
    } // topupClick
  } // topupClick
  registerClicks(topupClick, ["topup-open", "topup-pick", "topup-cancel", "topup-go"]);
