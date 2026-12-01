/* 天下大勢的網頁前端：儲值（功能包 tianxia/features/topup/；Joy 2026-11-29「金流的事情現在來處理吧」）。說明見 app.js 檔頭。
 *
 * 開關（main.topup）開著時，萬寶閣的錢袋旁邊多一顆「＋儲值」，點了拉起「儲值」那一塊（S.mallTab = "topup"）：幾種面額，
 * 挑一種、確認，網頁跟伺服器開一張單（POST /api/topup/order），整頁換到回來的網址（Xsolla 的付款頁；Joy 2026-12-01「改成用Xsolla好了」）。
 * 付完 Xsolla 把瀏覽器送回 /?topup=<單號>：載入時記下單號、拿掉網址上的查詢，江湖畫面到了就打開萬寶閣的儲值那一塊、
 * 輪那一張單（GET /api/topup/order/<單號>）直到入帳或失敗。元寶由伺服器入帳，這裡不算錢。
 */
"use strict";

  const topupOn = () => !!(S.main && S.main.topup && S.main.topup.on);

  const TOPUP_TITLE = "儲值"; // 待 joy 潤
  const TOPUP_SUB = "付新台幣，換元寶"; // 待 joy 潤
  const TOPUP_SAY = { // 待 joy 潤
    pick: "挑一種面額。按下去會換到付款頁，付好了會自動回來。",
    sandbox: "現在是測試環境：用測試卡號付，不會扣真錢。",
    going: "正在前往付款頁……",
    paid: "付好了，元寶已經入帳。",
    failed: "這一筆沒有付成，沒有扣到錢；可以再試一次。",
    created: "還在等付款結果……",
    refunded: "這一筆已經退款。",
    slow: "還沒等到結果。付款若已完成，元寶稍後會自動入帳；可以晚點回來看紀錄。",
  };
  const TOPUP_STATE = { created: "未付", paid: "已入帳", failed: "沒付成", refunded: "已退款" }; // 待 joy 潤
  const TOPUP_POLL_MS = 3000, TOPUP_POLL_TRIES = 20;

  // 付款頁送回來的 ?topup=<單號>：記下來、拿掉（別的查詢留著）。單號只收英數與底線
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
    return `<li class="tpu-o tpu-${esc(o.state)}"><span>NT$ ${o.amt | 0} → ${(o.coins | 0) + (o.bonus | 0)} 元寶</span><b>${esc(TOPUP_STATE[o.state] || o.state)}</b></li>`;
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

  // 整頁換到付款頁（只收 Xsolla 的網址）
  function topupSubmit(res) {
    if (!res || !/^https:\/\/(sandbox-)?secure\.xsolla\.com\//.test(String(res.url || ""))) throw new Error(TOPUP_SAY.failed);
    location.assign(res.url);
  }

  async function topupGo(id) {
    if (S.topupBusy) return;
    S.topupBusy = true;
    S.topupSay = { kind: "", text: TOPUP_SAY.going };
    renderMall();
    try {
      topupSubmit(await api("/api/topup/order", { pack: id }));
    } catch (e) {
      S.topupBusy = false;
      S.topupSay = { kind: "no", text: (e && e.message) || TOPUP_SAY.failed };
      renderMall();
    }
  }

  // 付款頁送回來之後：輪那一張單，入帳了把錢袋與江湖畫面一起換新
  async function topupWatch(no) {
    for (let i = 0; i < TOPUP_POLL_TRIES; i++) {
      let o = null;
      try { o = await api(`/api/topup/order/${encodeURIComponent(no)}`); } catch (e) { o = null; }
      if (o && o.state !== "created") {
        S.topupSay = { kind: o.state === "paid" ? "ok" : "no", text: TOPUP_SAY[o.state] || "" };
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

  // 管理頁「商城」那一組底下的儲值單（第二批）：最近的單、誰、多少、狀態、有沒有入帳；付了錢卻沒入的按「補入帳」（原因必填、先問一次）。
  // 畫在 mall.js 的 mallAdminHtml 底下（typeof 掛鉤）；按「看儲值單」才去拿（POST /api/admin/topup）。字待 joy 潤
  function topupAdminHtml() {
    if (!topupOn()) return "";
    const rows = S.adTopup;
    const line = (o) => `<li class="tpu-ad-o"><span><b>${esc(o.owner || "（沒有角色）")}</b>・${o.amt | 0} 元・${(o.coins | 0) + (o.bonus | 0)} 元寶${o.sandbox ? "・測試" : ""}</span>
      <span class="muted">${esc(o.order_no)}・${esc(TOPUP_STATE[o.state] || o.state)}${o.credited ? "・已入帳" : ""}${o.message ? `・${esc(o.message)}` : ""}</span>
      ${!o.credited && o.state !== "refunded" ? `<button class="btn small" data-act="topup-ad-credit" data-no="${esc(o.order_no)}">補入帳</button>` : ""}</li>`;
    return `<p class="muted">儲值單（付了錢卻沒入帳的，先到 Xsolla 後台確認真的付了，再按「補入帳」）</p>
      <div class="row wrap"><button class="btn small" data-act="topup-ad-load">看儲值單</button><input class="input" id="ad-topup-note" placeholder="補入帳的原因（必填）" aria-label="補入帳的原因" maxlength="100"></div>
      ${S.adTopupMsg ? `<p class="form-msg${S.adTopupOk ? " ok" : ""}" role="alert">${esc(S.adTopupMsg)}</p>` : ""}
      ${rows ? (rows.length ? `<ul class="tpu-ad-os">${rows.map(line).join("")}</ul>` : '<p class="muted">還沒有任何一張單。</p>') : ""}`;
  }

  async function topupAdminLoad() {
    const r = await api("/api/admin/topup", {});
    S.adTopup = (r && r.orders) || [];
  }

  function topupAdminCredit(no) {
    const note = String((document.getElementById("ad-topup-note") || {}).value || "").trim();
    if (!note) { S.adTopupMsg = "先填原因：會寫在單上。"; S.adTopupOk = false; renderKeepingSheet(); return; }
    ask(`替單 ${no} 補入帳（原因：${note}）。確定這張單在 Xsolla 那邊真的付了？`, "確定補入帳", async () => {
      await busy(async () => {
        const r = await api("/api/do/topup_credit", { order_no: no, note });
        if (r.main) setMain(r.main);
        const text = (r.message || "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
        S.adTopupMsg = text || "已完成。";
        S.adTopupOk = !text.startsWith("（");
        await topupAdminLoad();
        if (S.adminPage) S.adResult = { text: S.adTopupMsg, ok: S.adTopupOk };
        renderKeepingSheet();
      });
    });
  }

  async function topupAdminClick(act, el, ev) {
    switch (act) {
        case "topup-ad-load": await busy(async () => { S.adTopupMsg = ""; await topupAdminLoad(); renderKeepingSheet(); }); break;
        case "topup-ad-credit": topupAdminCredit(el.dataset.no); break;
    } // topupAdminClick
  } // topupAdminClick
  registerClicks(topupAdminClick, ["topup-ad-load", "topup-ad-credit"]);
