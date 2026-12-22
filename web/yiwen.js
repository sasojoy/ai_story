// 異聞（tianxia/features/yiwen）：撞見卡、每一幕、等說書人寫、收尾卡（第 248 批照企劃者挑的乙版「頁邊朱批」）。
// 資料是 /api/main 的 main.yiwen.card（伺服器不先跳脫，玩家的原話一律經 esc() 才進 HTML；模板句先換空格、再放跳脫好的字，不會再換第二次）。
// 江湖頁沒有給包的格（殼不長）：卡畫成蓋在頁面上的一整頁紙（#yw-pop），頁面重畫時照 main.yiwen 補上或拿掉；
// 收起時只在頁上留一條「進行中」的細條（.yw-track，江湖錄那一行後面或頁面最上面）。
// 畫法：yiwenCard（撞見卡、每一幕、收尾卡）、yiwenScene（一頁書）、yiwenWait（等說書人寫）、yiwenClose、yiwenTrack、ywSigns（路牌）。
// 跟 app.js 一樣是一般的 <script>：頂層的名字同在一個全域裡；script 標籤由伺服器照 FEATURES 生成、排在 app.js 前面。
"use strict";

  const YW_MARK_FIRST = "異聞"; // 待 joy 潤
  const YW_MARK_TRAIL = "舊腳印"; // 待 joy 潤
  const YW_MARK_DONE = "完"; // 待 joy 潤
  const YW_WALKERS = "已有 {n} 人走過"; // 待 joy 潤
  const YW_PLACE_LINE = "{place}・異聞"; // 待 joy 潤
  const YW_HD_FIRST = "你看那是什麼"; // 待 joy 潤
  const YW_HD_NEXT = "接著怎麼做"; // 待 joy 潤
  const YW_HD_TIP = "點一塊路牌就走"; // 待 joy 潤
  const YW_ACTS = ["第一幕", "第二幕", "第三幕"]; // 待 joy 潤
  const YW_WALKED_BY = "{who}走過"; // 待 joy 潤
  const YW_FOOT = "足跡"; // 待 joy 潤
  const YW_TYPED_BY = "{who}說的"; // 待 joy 潤
  const YW_CHIP_FREE = "免費開"; // 待 joy 潤
  const YW_CHIP_MINE = "寫下這一步"; // 待 joy 潤
  const YW_CHIP_FULL = "開完了"; // 待 joy 潤
  const YW_NOBODY = "沒人走過"; // 待 joy 潤
  const YW_FULL_LINE = "這一則的路都開滿了，只能走有人走過的路。"; // 待 joy 潤
  const YW_CHIP_DONE = "你開過了"; // 待 joy 潤
  const YW_MINE_LINE = "這一則你已經開過一條自己的路了，這一步請從有人走過的路裡挑。"; // 待 joy 潤
  const YW_TYPED_PH = "自己說那是什麼⋯"; // 待 joy 潤
  const YW_TYPED_GO = "就是這個"; // 待 joy 潤
  const YW_TYPED_PICK = "這一步請從上面挑。"; // 待 joy 潤
  const YW_TYPED_LEFT = "還能說 {n} 次"; // 待 joy 潤
  const YW_STOP = "停"; // 待 joy 潤
  const YW_HELP = "異聞的規矩"; // 待 joy 潤
  const YW_RULES = [
    "一則三幕，每一幕挑一個做法往下走。", // 待 joy 潤
    "有人走過的路照當初的樣子重放，順逆也跟當初一樣。", // 待 joy 潤
    "沒人走過的路由你寫下，記在你名下，往後撞見的人都踩得到你的腳印。", // 待 joy 潤
  ];
  const YW_DROP = "放下"; // 待 joy 潤
  const YW_DROP_ASK = "放下這一則，就不再往下走了。"; // 待 joy 潤
  const YW_HIDE = "收起"; // 待 joy 潤
  const YW_TRACK = "異聞・〈{title}〉（{n}）"; // 待 joy 潤
  const YW_TRACK_END = "收尾"; // 待 joy 潤
  const YW_SEE = "看 ▸"; // 待 joy 潤
  const YW_FOLD = "收 ▴"; // 待 joy 潤
  const YW_ZP_THEIRS = "當初一口咬定，那是"; // 待 joy 潤
  const YW_ZP_MINE = "你說"; // 待 joy 潤
  const YW_WAIT = "說書人正接著往下寫⋯"; // 待 joy 潤
  const YW_WAIT_NOTE = "可能要等半分鐘，寫不成什麼都不扣。"; // 待 joy 潤
  const YW_WAIT_SEAL = "開路"; // 待 joy 潤
  const YW_TRAIL_NOTE = "朱字是你開的路，往後撞見的人都踩得到你的腳印。"; // 待 joy 潤（「記進異聞錄」那半句異聞四加回）
  const YW_BACK = "回江湖"; // 待 joy 潤
  // 異聞三（第 284 批）：問路香、全圖、尋異符
  const YW_MAP_OPEN = "看這一則的全圖 ›"; // 待 joy 潤
  const YW_MAP_BACK = "‹ 回去"; // 待 joy 潤
  const YW_MAP_CAP = "這一則的全圖"; // 待 joy 潤
  const YW_MAP_PATHS = "走到底的路・{n} 條"; // 待 joy 潤
  const YW_MAP_SORT = "照足跡排"; // 待 joy 潤
  const YW_MAP_MINE = "你走的"; // 待 joy 潤
  const YW_MAP_OPENED = "{who} 開的路"; // 待 joy 潤
  const YW_MAP_FIRST = "{who}走出來的路"; // 待 joy 潤
  const YW_MAP_SAME = "同上・"; // 待 joy 潤
  const YW_MAP_UNW = "還沒人走過的岔路"; // 待 joy 潤
  const YW_MAP_AFTER = "{step}・接在「{after}」之後"; // 待 joy 潤
  const YW_MAP_GUESS = "第一步・另外的猜法"; // 待 joy 潤
  const YW_MAP_LEFT = "還能開 {n} 條路"; // 待 joy 潤
  const YW_MAP_FULL = "這一則的路都開滿了"; // 待 joy 潤
  const YW_MAP_YOURS = "你還能在這一則開一條自己的路"; // 待 joy 潤
  const YW_MAP_YOURS_DONE = "你在這一則已經開過自己的路，剩下的留給後來的人"; // 待 joy 潤
  const YW_MAP_NONE = "還沒有人走到底。"; // 待 joy 潤
  const YW_MAP_ROW = "條"; // 待 joy 潤
  const YW_STEPS = ["第一步", "第二步", "第三步"]; // 待 joy 潤
  const YW_SEEK_TITLE = "尋異符"; // 待 joy 潤
  const YW_SEEK_ON = "帶著"; // 待 joy 潤
  const YW_SEEK_OFF = "不帶"; // 待 joy 潤
  const YW_SEEK_NOTE = "手上 {n} 張・這一季還用得上 {left} 張"; // 待 joy 潤
  const YW_SEEK_HINT = "帶著出門，下一段探索必定撞見一件怪事；第一幕寫成才扣一張。"; // 待 joy 潤
  const YW_SEEK_CLOSED = "這一季已經撞不見新的怪事了，符留著。"; // 待 joy 潤
  // 異聞四（第 285 批）：定論框、讀不通、檢舉
  const YW_VERDICT = "定論"; // 待 joy 潤（定論框左上的實心朱印）
  const YW_PENDING = "眾說"; // 待 joy 潤（還沒定論：空心朱印）
  const YW_REP_UNREAD = "這一段讀不通"; // 待 joy 潤
  const YW_REP_UNREAD_DONE = "已說讀不通"; // 待 joy 潤
  const YW_REP_MORE = "檢舉"; // 待 joy 潤（「⋯」那一顆的說明字，給讀屏）
  const YW_REP_SCENE = "檢舉這一段"; // 待 joy 潤
  const YW_REP_WORDS = "檢舉這一句話"; // 待 joy 潤（玩家親口的那一句：第一步的答案、自己說的）
  const YW_REP_DONE = "已檢舉"; // 待 joy 潤
  const YW_REP_ASK = "檢舉這一處（罵人、洩漏別人的私事、冒充官方、色情）：管理者會看，幾個人檢舉就先遮起來。確定？"; // 待 joy 潤
  const YW_REP_GO = "確定檢舉"; // 待 joy 潤
  // 異聞錄（第 286 批；設計 2.4）：江湖史最上面一塊入口，點開蓋一整頁
  const YW_BK_TITLE = "異聞錄"; // 待 joy 潤
  const YW_BK_SUB = "這一季 {n} 則・定論 {m} 則"; // 待 joy 潤
  const YW_BK_SUB_NONE = "這一季的怪事都記在這裡"; // 待 joy 潤
  const YW_BK_EMPTY = "這一季還沒有人撞見怪事。四處探索，也許你就是第一個。"; // 待 joy 潤
  const YW_BK_PAST_EMPTY = "那一季沒有留下異聞。"; // 待 joy 潤
  const YW_BK_NOW = "這一季"; // 待 joy 潤
  const YW_BK_CLOSE = "‹ 回去"; // 待 joy 潤
  const YW_BK_BACK = "‹ 異聞錄"; // 待 joy 潤
  const YW_BK_WALKERS = "{n} 人走過"; // 待 joy 潤
  const YW_BK_REREAD = "重讀這一幕"; // 待 joy 潤
  const YW_BK_FOLD = "收起來"; // 待 joy 潤
  const YW_BK_MINE_NOTE = "朱色的是你走過的路，點一步可以重讀那一幕；別人的路只看得到做法。"; // 待 joy 潤
  const YW_BK_PAST_NOTE = "只留定論與全圖"; // 待 joy 潤
  const YW_BK_PAST_TALE = "往季只留定論與路，不留正文。"; // 待 joy 潤
  const YW_BK_LOADING = "翻書中⋯"; // 待 joy 潤
  const YW_BK_NEW = "新定論"; // 待 joy 潤（自己走過的那一則定論了、還沒點開看過）
  const YW_BK_NOW_HEAD = "本季異聞"; // 待 joy 潤
  const YW_BK_COUNT = "{n} 則現世・一季三十則"; // 待 joy 潤
  const YW_BK_CAP = "一季三十則"; // 待 joy 潤
  const YW_BK_SAID = "—— {who} 說的"; // 待 joy 潤（卡頂朱批的落款）
  const YW_BK_WALKED = "你走過"; // 待 joy 潤
  const YW_BK_OPEN = "未竟"; // 待 joy 潤（還沒有人走完）
  const YW_BK_DAYS = "還有{n}天定論"; // 待 joy 潤
  const YW_BK_TODAY = "今天之內定論"; // 待 joy 潤
  const YW_BK_NOBODY_DONE = "還沒有人走完・{when}"; // 待 joy 潤
  const YW_BK_UNSETTLED = "季末還沒定論"; // 待 joy 潤
  const YW_BK_MAP = "看全圖"; // 待 joy 潤
  const YW_BK_PAST = "往季"; // 待 joy 潤
  const YW_BK_PAST_LINE = "{n} 則現世・{m} 則有定論"; // 待 joy 潤
  const YW_BK_BACK_NOW = "‹ 回本季"; // 待 joy 潤

  function ywFill(text, slots) { // 一次換完：放進去的字不會再被當成空格換一次（玩家寫的 {who} 原樣留著）
    return String(text).replace(/\{(\w+)\}/g, (m, k) => (k in slots ? String(slots[k]) : m));
  }
  const ywChars = (s) => [...String(s || "")]; // 照碼點切，不切壞字
  const ywAct = (depth) => YW_ACTS[Math.min(Math.max((Number(depth) || 1) - 1, 0), YW_ACTS.length - 1)];

  // 朱批的長度（引子＋「」裡的字）：≤12 一行直書；13～22 折兩行；23 以上兩行再縮字。頁邊在 flex 裡，書跟著長，不出框
  function ywFit(intro, words) {
    const n = ywChars(intro).length + ywChars(words).length;
    return n <= 12 ? "" : n <= 22 ? " yw-zp-2" : " yw-zp-3";
  }

  // 頁邊：朱批直書＋名號小印（只放前兩字）＋全名小字橫排；伺服器那一句放在 aria-label（直書裡不再寫一次名號）
  function ywMargin(sc) {
    const intro = sc.replay ? YW_ZP_THEIRS : YW_ZP_MINE;
    const two = ywChars(sc.who).slice(0, 2).join("");
    return `<div class="yw-margin${ywFit(intro, sc.pick)}" aria-label="${esc(sc.zhupi_text || "")}">
      <p class="yw-zp-tx"><small>${intro}</small>「${esc(sc.pick)}」</p>
      <span class="yw-stamp">${esc(two)}</span><small class="yw-zp-name">${esc(sc.who)}</small></div>`;
  }

  // 一頁書：左直條（第幾幕）、中正文（順逆章蓋在末尾）、右頁邊朱批（只在發掘者那一步）；上面一行回聲句（發掘者那一步省掉，只留朱批）
  function yiwenScene(sc) {
    const echo = !sc.zhupi && sc.echo ? `<p class="yw-echo">${esc(sc.echo)}</p>` : "";
    const luck = sc.luck ? `<span class="yw-luck" aria-label="${esc(sc.luck)}">${esc(sc.luck)}</span>` : "";
    const body = (sc.text || []).map((t) => `<p>${esc(t)}</p>`).join("") + (sc.summary ? `<p class="yw-sum">${esc(sc.summary)}</p>` : ""); // 讀不通到門檻：換梗概
    return `${echo}<div class="yw-book" data-node="${Number(sc.node) || 0}"><div class="yw-num">${ywAct(sc.depth)}</div>
      <div class="yw-leaf${luck ? " yw-sealed" : ""}"><div class="yw-txt">${body}</div>${luck}</div>${sc.zhupi ? ywMargin(sc) : ""}</div>${ywReport(sc)}`;
  }

  // 每一幕底下（異聞四，設計 5.2、5.3）：一行「這一段讀不通」；「⋯」裡收著檢舉（這一段、玩家親口的那一句），不跟讀不通並排。按過的灰掉
  function ywReport(sc) {
    if (!sc.report) return "";
    const n = Number(sc.node) || 0;
    const done = new Set(sc.report.done || []);
    const btn = (target, kind, label, doneLabel) => {
      const was = done.has(`${target}:${kind}`);
      return `<button class="yw-rep-btn" data-act="yw-report" data-node="${n}" data-target="${target}" data-kind="${kind}"${was ? " disabled" : ""}>${was ? doneLabel : label}</button>`;
    };
    const open = S.ywRep === n;
    const more = open ? `<div class="yw-rep-more">${btn("scene", "abuse", YW_REP_SCENE, YW_REP_DONE)}${sc.report.words ? btn("words", "abuse", YW_REP_WORDS, YW_REP_DONE) : ""}</div>` : "";
    return `<div class="yw-rep">${btn("scene", "unreadable", YW_REP_UNREAD, YW_REP_UNREAD_DONE)}<button class="yw-rep-dots" data-act="yw-rep-more" data-node="${n}" aria-expanded="${open}" aria-label="${YW_REP_MORE}">⋯</button></div>${more}`;
  }

  function ywFirstLine(sc) {
    const t = String((sc.text || [])[0] || "");
    const m = t.match(/^[^。！？]*[。！？]?/);
    return (m ? m[0] : t).replace(/[。！？]$/, "") + "⋯";
  }

  // 較早的幕：收成一行，點了在原地攤開（記在 S.ywOpen，不用 <details>）
  function ywPrev(sc) {
    const node = Number(sc.node) || 0;
    const open = !!(S.ywOpen && S.ywOpen[node]);
    const row = `<button class="yw-prev" data-act="yw-open" data-node="${node}" aria-expanded="${open}"><span>${ywAct(sc.depth)}・${esc(ywFirstLine(sc))}</span>${open ? YW_FOLD : YW_SEE}</button>`;
    return open ? row + yiwenScene(sc) : row;
  }

  // 一塊路牌：左邊做法（楷書），右邊一欄狀態
  function ywSign(card, c) {
    const typed = c.typed === true || c.i === "zhupi";
    const shown = c.shown || c.label; // 被遮的原話：畫 removed 那一句，送出照舊送原來的那一句（data-label）
    const label = typed ? `「${esc(shown)}」<small>${ywFill(YW_TYPED_BY, { who: esc(c.by) })}</small>` : esc(shown);
    let st, off = false;
    if (c.state === "walked") st = `<strong>${Number(c.steps) || 0}<small>${YW_FOOT}</small></strong>${ywFill(YW_WALKED_BY, { who: esc(c.by) })}`;
    else if (c.state === "free") st = `<span class="yw-chip free">${card.mark === "first" ? YW_CHIP_MINE : YW_CHIP_FREE}</span>${YW_NOBODY}`;
    else { off = true; st = `<span class="yw-chip off">${esc(c.note || "")}</span>`; }
    const said = typed ? ` data-label="${esc(c.label)}"` : ""; // 自己說寫成的那一幕：送 pick "zhupi"＋這一句
    return `<button class="yw-sign${typed ? " yw-zp" : ""}${off ? " locked" : ""}" data-act="yw-step" data-i="${esc(String(c.i ?? 0))}"${said}${off ? " disabled" : ""}>
      <b>${label}</b><span class="yw-st">${st}</span></button>`;
  }

  // 路牌：有人走過的排前面（足跡多到少），再沒人走過的、鎖著的；開滿的（full）、自己已經開過一條的（mine）幾顆併成一列＋頁下一行灰字
  function ywSigns(card) {
    const order = { walked: 0, free: 1, locked: 3 };
    const list = (card.choices || []).map((c, k) => ({ c, k }));
    const closed = (st) => st === "full" || st === "mine";
    const full = list.filter(({ c }) => closed(c.state));
    const mine = full.some(({ c }) => c.state === "mine");
    const rest = list.filter(({ c }) => !closed(c.state)).sort((a, b) => {
      const oa = order[a.c.state] ?? 3, ob = order[b.c.state] ?? 3;
      if (oa !== ob) return oa - ob;
      if (oa === 0 && (Number(b.c.steps) || 0) !== (Number(a.c.steps) || 0)) return (Number(b.c.steps) || 0) - (Number(a.c.steps) || 0);
      return a.k - b.k;
    });
    const signs = rest.map(({ c }) => ywSign(card, c)).join("");
    const merged = full.length ? `<div class="yw-sign locked yw-full"><b>${full.map(({ c }) => esc(c.shown || c.label)).join("・")}</b><span class="yw-st"><span class="yw-chip off">${mine ? YW_CHIP_DONE : YW_CHIP_FULL}</span></span></div>` : "";
    return `<div class="yw-signs">${signs}${merged}</div>${full.length ? `<p class="yw-legend">${mine ? YW_MINE_LINE : YW_FULL_LINE}</p>` : ""}`;
  }

  // 自己說的那一格（第 252 批）：open 一格＋「就是這個」；spent（被擋滿、被禁寫）、locked（別人的則）灰著；off（走完）不畫。
  // 被擋、說書人接不下去時輸入中的字留著（S.ywDraft，這一步推進了才清）；被擋的那一句寫在格下
  function ywSayBox(card) {
    const ty = (card && card.typed) || {};
    if (ty.state === "open") {
      const msg = S.ywSayMsg ? `<p class="yw-say-msg" role="status">${esc(S.ywSayMsg)}${Number.isFinite(Number(ty.tries_left)) ? `<small>${ywFill(YW_TYPED_LEFT, { n: Number(ty.tries_left) })}</small>` : ""}</p>` : "";
      return `<form class="yw-say yw-say-open" id="yw-say-form"><input class="input" name="text" maxlength="${Number(ty.max) || 30}" placeholder="${YW_TYPED_PH}" aria-label="${YW_TYPED_PH}" autocomplete="off" value="${esc(S.ywDraft || "")}">
        <button class="btn primary yw-say-go" type="submit">${YW_TYPED_GO}</button></form>${msg}`;
    }
    if (ty.state === "spent" || ty.state === "locked") return `<div class="yw-say off" aria-disabled="true"><span>${YW_TYPED_PICK}</span></div>`;
    return "";
  }

  function ywSay(card) { // 自己說＋「？」規矩＋放下
    const rules = S.ywHelp ? `<ul class="yw-rules">${YW_RULES.map((t) => `<li>${t}</li>`).join("")}</ul>` : "";
    return `<div class="yw-cd">${ywSayBox(card)}
      <button class="yw-help" data-act="yw-help" aria-expanded="${!!S.ywHelp}"><span class="yw-q">？</span>${YW_HELP} ${S.ywHelp ? "▴" : "▾"}</button>${rules}</div>
      <button class="btn ghost yw-btn" data-act="yw-drop">${YW_DROP}</button>`;
  }

  function ywHero(card) {
    const trail = card.mark === "trail";
    const art = S.main && S.main.art && S.main.art.kind === "place" && S.main.art.src ? `<img class="yw-art-img" src="${esc(S.main.art.src)}" alt="">` : "";
    return `<div class="yw-cd yw-flush yw-hero"><div class="yw-art">${art}</div>
      <span class="yw-seal${trail ? "" : " solid"}">${trail ? YW_MARK_TRAIL : YW_MARK_FIRST}</span>
      <div class="yw-hero-tx"><p class="yw-hook">${esc(card.hook)}</p>${card.frame ? `<p class="yw-frame">${esc(card.frame)}</p>` : ""}
        <div class="yw-meta"><b>${esc(card.place_name)}</b>${trail ? `<small>${ywFill(YW_WALKERS, { n: Number(card.walkers) || 0 })}</small>` : ""}</div></div></div>`;
  }

  function ywTop(card) {
    return `<div class="yw-top"><div class="yw-top-tx"><h3 class="yw-title">${esc(card.title)}</h3><small>${ywFill(YW_PLACE_LINE, { place: esc(card.place_name) })}</small></div>
      <button class="btn ghost yw-hide" data-act="yw-hide">${YW_HIDE}</button></div>`;
  }

  // 收尾卡：收場句、「完」、一路的做法（自己寫的朱字）、得失一行（剛按完那一下的回話扣掉收場句、回聲與正文）、回江湖
  function yiwenClose(card) {
    const scenes = card.scenes || [];
    const known = new Set([card.close]);
    for (const sc of scenes) { known.add(sc.echo); known.add(sc.zhupi_text); for (const t of sc.text || []) known.add(t); }
    const gains = (S.ywLast || []).filter((t) => t && !known.has(t));
    const trail = scenes.map((sc) => (sc.replay ? esc(sc.pick) : `<b>${esc(sc.pick)}</b>`)).join(" ／ ");
    const wrote = scenes.some((sc) => !sc.replay); // 自己寫了幕（朱字）才說腳印那一句；只重放別人的路的人沒有開路
    const note = wrote ? `<span class="yw-grey">${YW_TRAIL_NOTE}</span>` : "";
    return `<div class="yw-cd yw-done"><p class="yw-close">${esc(card.close || "")}</p>
      <div class="yw-fin"><span class="yw-seal solid">${YW_MARK_DONE}</span><b class="yw-fin-title">${esc(card.title)}</b></div>
      ${trail ? `<div class="yw-trail3"><span>${trail}</span>${note}</div>` : ""}
      ${gains.length ? `<div class="yw-gain">${gains.map((t) => `<span>${esc(t)}</span>`).join("")}</div>` : ""}
      ${card.tree ? `<button class="yw-map-go" data-act="yw-map">${YW_MAP_OPEN}</button>` : ""}
      <button class="btn primary yw-btn" data-act="choose" data-id="yiwen:drop">${YW_BACK}</button></div>`;
  }

  // 一整頁：撞見卡（還沒有幕）、每一幕（最新那一幕攤開、較早的收成一行）、收尾卡
  function yiwenCard(card) {
    if (!card) return "";
    const scenes = card.scenes || [];
    let body;
    if (card.done) {
      body = scenes.slice(0, -1).map(ywPrev).join("") + (scenes.length ? yiwenScene(scenes[scenes.length - 1]) : "") + yiwenClose(card);
    } else if (!scenes.length) {
      body = `${ywHero(card)}<div class="yw-hd"><h4>${YW_HD_FIRST}</h4><small>${YW_HD_TIP}</small></div>${ywSigns(card)}${ywSay(card)}`;
    } else {
      body = scenes.slice(0, -1).map(ywPrev).join("") + yiwenScene(scenes[scenes.length - 1])
        + `<div class="yw-hd"><h4>${YW_HD_NEXT}</h4></div>${ywSigns(card)}${ywSay(card)}`;
    }
    return `<div class="yw-card" role="dialog" aria-label="${esc(card.title)}">${ywTop(card)}<div class="yw-scr">${body}</div></div>`;
  }

  // 等說書人寫的那一刻（按了沒人走過的那一顆、或自己說送出，請求 250ms 還沒回）：上一幕收成一行、新的一頁是格線＋墨點；頁邊寫你說的那一句；
  // 「停」只收掉這一頁、回到卡上（伺服器那一件照樣寫完，回來照輪詢畫；沒有取消）
  function yiwenWait(card, label) {
    if (!card) return "";
    const scenes = card.scenes || [];
    const book = `<div class="yw-book yw-waiting"><div class="yw-num">${ywAct(scenes.length + 1)}</div>
      <div class="yw-leaf"><div class="yw-ruled"><p class="yw-wait"><span class="yw-dots" aria-hidden="true"><i></i><i></i><i></i></span>${YW_WAIT}</p></div>
        <p class="yw-note">${YW_WAIT_NOTE}</p></div>
      <div class="yw-margin${ywFit(YW_ZP_MINE, label)}"><p class="yw-zp-tx"><small>${YW_ZP_MINE}</small>「${esc(label)}」</p><span class="yw-stamp solid">${YW_WAIT_SEAL}</span></div></div>
      <button class="btn ghost yw-btn yw-stop" data-act="yw-stop">${YW_STOP}</button>`;
    return `<div class="yw-card" role="dialog" aria-label="${esc(card.title)}" aria-busy="true">${ywTop(card)}<div class="yw-scr">${scenes.map(ywPrev).join("")}${book}</div></div>`;
  }

  // 收起時頁上那一條「進行中」（設計 10.1）：第幾幕＝已寫的幕數＋1，最多三；走完寫「收尾」
  function yiwenTrack(card) {
    if (!card) return "";
    const n = card.done ? YW_TRACK_END : ywAct((card.scenes || []).length + 1);
    return `<button class="yw-track" data-act="yw-show">${ywFill(YW_TRACK, { title: esc(card.title), n })}<i>›</i></button>`;
  }

  function ywTrackSync(card) { // 細條：江湖錄的「進行中」後面，沒有就頁面最上面；一樣就不動（不會自己叫自己）
    const old = document.querySelector(".yw-track");
    const want = card && S.ywHide ? yiwenTrack(card) : "";
    const page = document.getElementById("page");
    if (!want || !page) { if (old) old.remove(); return; }
    const anchor = document.querySelector(".cx-track");
    const placed = old && (anchor ? old.previousElementSibling === anchor : old.parentNode === page && page.firstElementChild === old);
    if (placed && old.dataset.sig === want) return;
    if (old) old.remove();
    const tmp = document.createElement("div");
    tmp.innerHTML = want;
    const el = tmp.firstElementChild;
    el.dataset.sig = want;
    if (anchor) anchor.insertAdjacentElement("afterend", el); else page.insertAdjacentElement("afterbegin", el);
  }

  // 蓋在頁面上的那一頁：照 main.yiwen.card 補上或拿掉（同一個樣子不重畫）；自己按的那一下捲到最新那一頁的頂，其他原因重畫留著捲到哪
  function yiwenSync() {
    if (typeof document === "undefined" || !document.body) return;
    const card = S.stage === "game" && S.main && S.main.yiwen ? S.main.yiwen.card : null;
    if (!card) { S.ywHide = false; S.ywMap = false; }
    ywTrackSync(card);
    ywSeekSync(S.stage === "game" && S.main && S.main.yiwen ? S.main.yiwen.seek : null, card);
    let box = document.getElementById("yw-pop");
    if (!card || S.ywHide) { if (box) box.remove(); S.ywSig = ""; return; }
    const art = S.main.art && S.main.art.src ? S.main.art.src : "";
    const sig = [JSON.stringify(card), JSON.stringify(S.ywLast || []), S.ywWait || "", S.ywHelp ? 1 : 0, JSON.stringify(S.ywOpen || {}), art, S.ywMap ? 1 : 0, S.ywRep || 0].join("|");
    if (box && S.ywSig === sig) return;
    S.ywSig = sig;
    if (!box) { box = document.createElement("div"); box.id = "yw-pop"; box.className = "yw-wrap"; document.body.appendChild(box); }
    const top = box.scrollTop;
    const said = box.querySelector(".yw-say input");
    if (said) S.ywDraft = said.value; // 輸入中的字：重畫、等待頁、被擋、接不下去都留著（這一步推進了才清，見 ywSend）
    const keep = said ? said.value : S.ywDraft || "";
    box.innerHTML = S.ywWait ? yiwenWait(card, S.ywWait) : S.ywMap && card.tree ? yiwenMap(card) : yiwenCard(card);
    const again = box.querySelector(".yw-say input");
    if (again && keep) again.value = keep;
    const jump = S.ywJump || !!S.ywWait;
    S.ywJump = false;
    const books = box.querySelectorAll(".yw-book");
    const last = jump && books.length ? books[books.length - 1] : null;
    box.scrollTop = last ? Math.max(0, last.offsetTop - 56) : top;
  }

  // 送一步（路牌、別人自己說的那一塊、自己說）：打 /api/do/yiwen_step；要寫新的一幕的 250ms 還沒回就畫等說書人那一頁；
  // 回話留著給收尾卡寫得失。這一步推進了（節點換了）才清輸入中的字與被擋的那一句；被擋、接不下去（api() 已經跳出那一句）都留著
  async function ywSend(extra, label, slow) {
    const card = S.main && S.main.yiwen ? S.main.yiwen.card : null;
    if (!card) return;
    clearTimeout(S.ywTimer);
    S.ywStopped = false;
    S.ywTimer = slow ? setTimeout(() => { if (!S.ywStopped) { S.ywWait = label; yiwenSync(); } }, 250) : null;
    const body = { tale: card["tale"], opening: card.opening, node: card.node, ...extra }; // 寫成 ["tale"]：test_server 掃「點 tale」這種寫法（戰記的 class 名不准撞）
    let r = null;
    try {
      r = await api("/api/do/yiwen_step", body);
    } catch (e) { /* 連線斷了、說書人接不下去、排太久：卡與輸入中的字都還在，再按一次 */ }
    clearTimeout(S.ywTimer);
    S.ywTimer = null;
    S.ywWait = "";
    if (r) {
      S.ywLast = (r.message || "").replace(/<br\s*\/?>/g, "\n").replace(/<[^>]+>/g, "").split("\n").map((t) => t.trim()).filter(Boolean);
      const after = r.main && r.main.yiwen ? r.main.yiwen.card : null;
      const moved = !after || after.node !== card.node || after["tale"] !== card["tale"];
      if (moved) {
        S.ywDraft = ""; S.ywSayMsg = ""; S.ywJump = true;
        const box = document.getElementById("yw-pop");
        const said = box && box.querySelector ? box.querySelector(".yw-say input") : null;
        if (said) said.value = ""; // 不然 yiwenSync 又從格裡把上一步的字讀回來
      } else if (extra.pick === "typed") S.ywSayMsg = S.ywLast.join(" ");
      applyMain(r.main);
    }
    yiwenSync();
  }

  async function ywStep(el) { // 路牌按一顆；別人自己說的那一塊（data-i="zhupi"）帶著那一句送
    const card = S.main && S.main.yiwen ? S.main.yiwen.card : null;
    if (!card || el.disabled) return;
    const raw = el.dataset.i || "0";
    const pick = /^\d+$/.test(raw) ? Number(raw) : raw;
    const label = el.dataset.label || "";
    const c = (card.choices || []).find((x) => String(x.i) === raw && (raw !== "zhupi" || x.label === label));
    const slow = !!c && c.state === "free";
    await ywSend(raw === "zhupi" ? { pick, text: label } : { pick }, c ? c.label : "", slow);
  }


  // ── 全圖（設計 2.3，企劃者挑的丙版：一條走到底的路一張卡、照足跡排；沒人走過的岔路收在最後一張虛線卡，不放正文）──
  function ywMapPath(p, prev, top) {
    const steps = p.steps || [];
    const rows = steps.map((st, k) => {
      const same = prev && prev.steps && prev.steps[k] && prev.steps[k].node === st.node;
      const name = YW_STEPS[k] || "";
      if (same) return `<div class="yw-stp same"><span class="k">${name}</span><span class="t">${YW_MAP_SAME}${esc(st.label)}</span></div>`;
      return `<div class="yw-stp${st.typed || k === 0 ? " zp" : ""}"><span class="k">${name}</span><span class="t">${esc(st.label)}<small>${esc(st.by)}・${Number(st.steps) || 0}</small></span></div>`;
    }).join("");
    const width = top > 0 ? Math.max(4, Math.round(((Number(p.walkers) || 0) / top) * 100)) : 0;
    const who = ywFill(p.first ? YW_MAP_FIRST : YW_MAP_OPENED, { who: esc(p.by) });
    return `<div class="yw-path${p.mine ? " me" : ""}">${p.mine ? `<span class="yw-path-tag">${YW_MAP_MINE}</span>` : ""}
      <div class="yw-path-hd"><div class="x"><b>${esc(p.label)}</b><small>${who}</small></div><div class="fp">${Number(p.walkers) || 0}<small>${YW_FOOT}</small></div></div>
      <div class="yw-rail"><i style="width:${width}%"></i></div><div class="yw-chain">${rows}</div></div>`;
  }

  function yiwenMap(card) {
    const tree = card.tree || { paths: [], unwalked: [] };
    const paths = tree.paths || [];
    const top = paths.reduce((m, p) => Math.max(m, Number(p.walkers) || 0), 0);
    const cards = paths.length ? paths.map((p, k) => ywMapPath(p, k ? paths[k - 1] : null, top)).join("") : `<p class="yw-grey">${YW_MAP_NONE}</p>`;
    const unw = (tree.unwalked || []).map((u) => `<div class="r"><b>${(u.labels || []).map(esc).join("・")}</b><small>${
      u.after ? ywFill(YW_MAP_AFTER, { step: YW_STEPS[(Number(u.depth) || 1) - 1] || "", after: esc(u.after) }) : YW_MAP_GUESS}</small></div>`).join("");
    const left = card.left || {};
    const n = Number(left.branches) || 0, mine = Number(left.mine) || 0;
    const leftHtml = `<div class="yw-left"><div class="n">${n}<small>${YW_MAP_ROW}</small></div><div class="t"><b>${n ? ywFill(YW_MAP_LEFT, { n }) : YW_MAP_FULL}</b>${
      n ? `<small>${mine ? YW_MAP_YOURS : YW_MAP_YOURS_DONE}</small>` : ""}</div></div>`;
    return `<div class="yw-card yw-map" role="dialog" aria-label="${esc(card.title)}"><div class="yw-top"><button class="btn ghost yw-map-back" data-act="yw-map">${YW_MAP_BACK}</button><small>${YW_MAP_CAP}</small></div>
      <div class="yw-scr">${ywVerdict(card.verdict)}<div class="yw-cd yw-map-open"><div class="ti"><b>${esc(card.title)}</b><small>${ywFill(YW_WALKERS, { n: Number(card.walkers) || 0 })}</small></div><p class="yw-hook">${esc(card.hook)}</p></div>
      <div class="yw-sec">${ywFill(YW_MAP_PATHS, { n: paths.length })}<small>${YW_MAP_SORT}</small></div>${cards}
      ${unw ? `<div class="yw-unw"><p class="h">${YW_MAP_UNW}</p>${unw}</div>` : ""}${leftHtml}</div></div>`;
  }

  // 定論框（設計 2.3，借甲：雙線框、楷書、左上實心朱印「定論」；底下一行兆頭的話）；還沒定論是「眾說」空心印＋還有幾天；無定論、季末未定一行灰字
  function ywVerdict(v) {
    if (!v) return "";
    if (v.frame) return `<div class="yw-verdict"><span class="yw-seal solid">${YW_VERDICT}</span><p>${esc(v.frame)}</p>${v.omen ? `<small>${esc(v.omen)}</small>` : ""}</div>`;
    const line = v.none || v.pending;
    return line ? `<div class="yw-verdict pending"><span class="yw-seal">${YW_PENDING}</span><p>${esc(line)}</p></div>` : "";
  }

  // 按「讀不通」直接送；檢舉先問一次（用殼的 ask）。送 /api/yiwen/report，回來照 main 重畫（按過的鈕灰掉）
  async function ywReportSend(el) {
    const body = { node: Number(el.dataset.node) || 0, target: el.dataset.target || "scene", kind: el.dataset.kind || "unreadable" };
    const go = async () => {
      let r = null;
      try { r = await api("/api/yiwen/report", body); } catch (e) { /* 沒看過、不在：api() 已經跳出那一句 */ }
      if (r && r.main) applyMain(r.main);
      yiwenSync();
    };
    if (body.kind === "abuse") ask(YW_REP_ASK, YW_REP_GO, go); else await go();
  }

  // 管理頁「異聞檢舉」（admin.js 的 adSecBody 叫它；只畫 html）：一處一筆，原文（遮了也給看）、幾個人、四顆動作與禁寫幾天
  function yiwenAdminHtml(rows) {
    return `<p class="muted">異聞檢舉（只看得到被檢舉的那一處）</p>${(rows || []).map((x) => {
      const what = x.target === "words" ? `原話「${esc(x.words)}」` : (x.text || []).map((t) => esc(t)).join("<br>");
      const where = `〈${esc(x.title)}〉${esc(x.place)}・${(typeof seasonName === "function" ? seasonName(x.season) : `第 ${Number(x.season) | 0} 季`)}・${YW_STEPS[(x.depth | 0) - 1] || ""}`;
      const node = Number(x.node) || 0;
      return `<div class="yw-admin-row"><p><b>${esc(x.who)}</b> 寫的・${where}・${x.count | 0} 人檢舉${x.hidden ? "・已先遮" : ""}${x.muted ? "・禁寫中" : ""}</p>
        <blockquote>${what}</blockquote>
        <div class="row wrap"><button class="btn warn small" data-act="admin" data-op="${x.target === "words" ? "yiwen_remove_words" : "yiwen_remove_scene"}" data-node="${node}">下架</button>
          <button class="btn small" data-act="admin" data-op="yiwen_keep" data-node="${node}" data-target="${esc(x.target)}">沒事</button>
          <button class="btn warn small" data-act="admin" data-op="yiwen_remove_tale" data-tid="${Number(x["tale"]) || 0}">撤下整則</button>
          ${[3, 7, 30].map((d) => `<button class="btn ghost small" data-act="admin" data-op="yiwen_mute" data-name="${esc(x.who)}" data-days="${d}">禁寫 ${d} 天</button>`).join("")}
          ${x.muted ? `<button class="btn ghost small" data-act="admin" data-op="yiwen_mute" data-name="${esc(x.who)}" data-days="0">解開禁寫</button>` : ""}</div></div>`;
    }).join("")}`;
  }

  // ── 異聞錄（第 286 批；設計 2.4）：一季一本，每一則一張卡（地點、開場、朱批、走過幾人、定論或還有幾天）；點進去是全圖，
  // 自己走過的幾幕可以重讀（只有這一季）。資料走 GET /api/yiwen/book、/api/yiwen/tale/{tid}，不放進 /api/main。
  // 紅點：main.yiwen.book.mine（自己走過、已經定論的那幾則）裡還沒點開過的；點開過的記在瀏覽器 tianxia.ywSeen（沒得存就每次都亮到點開為止）。
  function ywSeen() {
    try { return JSON.parse(localStorage.getItem("tianxia.ywSeen") || "[]") || []; } catch (e) { return S.ywSeenMem || []; }
  }
  function ywSaw(tid) {
    const got = ywSeen();
    if (got.includes(tid)) return;
    const next = [...got, tid].slice(-200);
    S.ywSeenMem = next;
    try { localStorage.setItem("tianxia.ywSeen", JSON.stringify(next)); } catch (e) { /* 沒得存：記在這一頁 */ }
  }
  function ywFresh(tid) {
    const b = S.main && S.main.yiwen ? S.main.yiwen.book : null;
    return !!b && (b.mine || []).includes(tid) && !ywSeen().includes(tid);
  }
  function ywBookDot() {
    const b = S.main && S.main.yiwen ? S.main.yiwen.book : null;
    return !!b && (b.mine || []).some((t) => !ywSeen().includes(t));
  }
  if (typeof registerDot === "function") registerDot({ id: "yiwen-book", at: "news", sub: "chronicle", on: ywBookDot });

  function ywBookSub(m) {
    const b = m && m.yiwen ? m.yiwen.book : null;
    return b && b.tales ? ywFill(YW_BK_SUB, { n: Number(b.tales) || 0, m: Number(b.settled) || 0 }) : YW_BK_SUB_NONE;
  }
  // 舊排法（web/app.js 的 pageNews 江湖史最上面）與見聞頁重排（web/jianwen.js 的匾那一排）各問一個
  function yiwenBookEntryHtml(m) {
    if (!m || !m.yiwen) return "";
    return `<button class="card yw-entry" data-act="yw-book"><span class="yw-entry-seal" aria-hidden="true">${YW_MARK_FIRST}</span><span class="yw-entry-tx"><b>${YW_BK_TITLE}</b><small>${esc(ywBookSub(m))}</small></span>${dotHtml(ywBookDot())}<span class="yw-entry-go" aria-hidden="true">›</span></button>`;
  }
  function yiwenHallHtml(m) {
    if (!m || !m.yiwen) return "";
    return `<button class="jw-hall yw-hall" data-act="yw-book"><img src="/static/img/events/night.webp" alt=""><span class="plq">${YW_BK_TITLE}</span><span class="bd"><small>${esc(ywBookSub(m))}</small></span>${dotHtml(ywBookDot())}</button>`;
  }

  // 一則一張卡（照企劃者挑的甲版「朱批當頭」）：最上面發掘者那一句朱批、地點類型的小圓章、標題與地點、狀態小印（定論／眾說／未竟／你走過）、
  // 開場一句；定論了整段定論框攤在卡上；最底下「走過 N 人・還有幾天定論」與「看全圖」
  function ywBookCard(t) {
    const fresh = ywFresh(Number(t.tid));
    if (t.removed) return `<div class="yw-cd yw-bk-card off"><div class="yw-bk-hd"><span class="yw-bk-kind" aria-hidden="true">${esc(t.kind_word || "")}</span><div class="ti"><b>${esc(t.title)}</b><small>${esc(t.place_name)}</small></div></div><p class="yw-grey">${esc(t.removed_line || "")}</p></div>`;
    const seal = t.verdict ? `<span class="yw-bk-st done">${YW_VERDICT}</span>` : t.mine ? `<span class="yw-bk-st">${YW_BK_WALKED}</span>`
      : !t.complete ? `<span class="yw-bk-st">${YW_BK_OPEN}</span>` : `<span class="yw-bk-st">${YW_PENDING}</span>`;
    const zp = t.zhupi ? `<p class="yw-bk-zp"><b>${esc(t.zhupi.words)}</b><small>${ywFill(YW_BK_SAID, { who: esc(t.zhupi.who) })}</small></p>` : "";
    const days = t.verdict ? "" : t.unsettled ? YW_BK_UNSETTLED : !t.complete ? ywFill(YW_BK_NOBODY_DONE, { when: ywBookWhen(t) }) : ywBookWhen(t);
    const foot = [Number(t.walkers) ? ywFill(YW_BK_WALKERS, { n: Number(t.walkers) || 0 }) : "", days].filter(Boolean).join("・");
    return `<div class="yw-cd yw-bk-card${t.verdict ? " done" : ""}">${zp}
      <div class="yw-bk-hd"><span class="yw-bk-kind" aria-hidden="true">${esc(t.kind_word || "")}</span><div class="ti"><b>${esc(t.title)}${fresh ? `<em class="yw-bk-new">${YW_BK_NEW}</em>` : ""}</b><small>${esc(t.place_name)}</small></div>${seal}</div>
      <p class="yw-hook">${esc(t.hook)}</p>
      ${t.verdict ? ywVerdict({ frame: t.verdict, omen: t.omen }) : ""}
      <div class="yw-bk-foot"><small>${esc(foot)}</small><button class="btn ghost small" data-act="yw-book-tale" data-tid="${Number(t.tid) || 0}">${YW_BK_MAP}</button></div></div>`;
  }
  function ywBookWhen(t) { // 還有幾天定論（伺服器給 days_left；不到一天寫今天之內）
    const d = Number(t.days_left);
    return d >= 1 ? ywFill(YW_BK_DAYS, { n: d }) : YW_BK_TODAY;
  }

  function ywBookList(bk) {
    const d = bk.data;
    if (!d) return `<p class="yw-grey">${YW_BK_LOADING}</p>`;
    const tales = [...(d.tales || [])].sort((a, b) => (a.verdict ? 1 : 0) - (b.verdict ? 1 : 0) || (Number(b.tid) || 0) - (Number(a.tid) || 0)); // 新撞見的在前、定論了的在後
    const head = d.current ? `<div class="yw-sec">${YW_BK_NOW_HEAD}<small>${tales.length ? ywFill(YW_BK_COUNT, { n: tales.length }) : YW_BK_CAP}</small></div>`
      : `<div class="yw-sec">${(typeof seasonName === "function" ? seasonName(Number(d.season) || 0) : `第 ${Number(Number(d.season) || 0) | 0} 季`)}<small><button class="linkish" data-act="yw-book-season" data-season="">${YW_BK_BACK_NOW}</button></small></div>`;
    const empty = `<div class="yw-bk-empty">${d.current ? YW_BK_EMPTY : YW_BK_PAST_EMPTY}</div>`;
    const past = d.current && (d.past_brief || []).length ? `<div class="yw-sec">${YW_BK_PAST}<small>${YW_BK_PAST_NOTE}</small></div>${(d.past_brief || []).map((x) => `<button class="yw-cd yw-bk-past" data-act="yw-book-season" data-season="${Number(x.season) || 0}"><div class="ti"><b>${(typeof seasonName === "function" ? seasonName(Number(x.season) || 0) : `第 ${Number(Number(x.season) || 0) | 0} 季`)}</b><small>${ywFill(YW_BK_PAST_LINE, { n: Number(x.tales) || 0, m: Number(x.settled) || 0 })}</small></div>${x.frame ? `<p class="yw-bk-past-v"><span class="yw-bk-st done">${YW_VERDICT}</span>${esc(x.frame)}</p>` : ""}</button>`).join("")}` : "";
    return `${head}${tales.length ? tales.map(ywBookCard).join("") : empty}${past}`;
  }

  function ywBookTale(t) {
    if (!t) return `<p class="yw-grey">${YW_BK_LOADING}</p>`;
    if (t.removed) return `<div class="yw-cd"><div class="ti"><b>${esc(t.title)}</b><small>${esc(t.place_name)}</small></div><p class="yw-grey">${esc(t.removed_line || "")}</p></div>`;
    const v = { frame: t.verdict_frame, omen: t.omen_line, none: t.none, pending: t.pending };
    const paths = (t.tree && t.tree.paths) || [];
    const read = S.ywBook.read || {};
    const own = paths.some((p) => p.mine);
    const rows = paths.map((p) => {
      const steps = (p.steps || []).map((st, k) => {
        const open = st.text && read[st.node];
        const btn = st.text ? `<button class="yw-bk-stp${open ? " on" : ""}" data-act="yw-book-read" data-node="${Number(st.node) || 0}" aria-expanded="${!!open}">` : `<div class="yw-bk-stp">`;
        const end = st.text ? "</button>" : "</div>";
        const body = open ? `<div class="yw-bk-text">${(st.summary ? [st.summary] : st.text).map((x) => `<p>${esc(x)}</p>`).join("")}</div>` : "";
        return `${btn}<span class="k">${YW_STEPS[k] || ""}</span><span class="t">${esc(st.label)}<small>${esc(st.by)}</small></span>${st.text ? `<span class="go">${open ? YW_BK_FOLD : YW_BK_REREAD}</span>` : ""}${end}${body}`;
      }).join("");
      return `<div class="yw-path${p.mine ? " me" : ""}">${p.mine ? `<span class="yw-path-tag">${YW_MAP_MINE}</span>` : ""}
        <div class="yw-path-hd"><div class="x"><b>${esc(p.label)}</b><small>${ywFill(p.first ? YW_MAP_FIRST : YW_MAP_OPENED, { who: esc(p.by) })}</small></div><div class="fp">${Number(p.walkers) || 0}<small>${YW_FOOT}</small></div></div>
        <div class="yw-chain">${steps}</div></div>`;
    }).join("");
    const note = S.ywBook.data && !S.ywBook.data.current ? YW_BK_PAST_TALE : own ? YW_BK_MINE_NOTE : "";
    return `${ywVerdict(v)}<div class="yw-cd yw-map-open"><div class="ti"><b>${esc(t.title)}</b><small>${esc(t.place_name)}</small></div><p class="yw-hook">${esc(t.hook)}</p></div>
      ${note ? `<p class="yw-grey">${note}</p>` : ""}
      <div class="yw-sec">${ywFill(YW_MAP_PATHS, { n: paths.length })}<small>${YW_MAP_SORT}</small></div>${rows || `<p class="yw-grey">${YW_MAP_NONE}</p>`}`;
  }

  function ywBookSync() {
    if (typeof document === "undefined" || !document.body) return;
    let box = document.getElementById("yw-bk");
    const bk = S.ywBook;
    if (!bk || !bk.open) { if (box) box.remove(); return; }
    if (!box) { box = document.createElement("div"); box.id = "yw-bk"; box.className = "yw-wrap"; document.body.appendChild(box); }
    const inTale = bk.tid != null;
    const top = inTale ? `<button class="btn ghost yw-map-back" data-act="yw-book-back">${YW_BK_BACK}</button><small>${esc(bk.one ? bk.one.title || "" : "")}</small>`
      : `<button class="btn ghost yw-map-back" data-act="yw-book-close">${YW_BK_CLOSE}</button><small>${YW_BK_TITLE}</small>`;
    box.innerHTML = `<div class="yw-card yw-bk" role="dialog" aria-label="${YW_BK_TITLE}"><div class="yw-top">${top}</div><div class="yw-scr">${inTale ? ywBookTale(bk.one) : ywBookList(bk)}</div></div>`;
  }

  async function ywBookLoad(season) {
    S.ywBook = { open: true, season, data: null, tid: null, one: null, read: {} };
    ywBookSync();
    let d = null;
    try { d = await api("/api/yiwen/book" + (season ? `?season=${Number(season)}` : "")); } catch (e) { d = null; }
    if (!S.ywBook || !S.ywBook.open) return;
    if (!d) { S.ywBook = null; ywBookSync(); return; }
    S.ywBook.data = d;
    ywBookSync();
  }

  async function ywBookOpenTale(tid) {
    if (!S.ywBook) return;
    S.ywBook.tid = tid; S.ywBook.one = null; S.ywBook.read = {};
    ywBookSync();
    let t = null;
    try { t = await api(`/api/yiwen/tale/${Number(tid)}`); } catch (e) { t = null; }
    if (!S.ywBook || S.ywBook.tid !== tid) return;
    if (!t) { S.ywBook.tid = null; ywBookSync(); return; }
    S.ywBook.one = t;
    if (t.verdict_frame) ywSaw(tid);
    ywBookSync();
    if (typeof paintDots === "function") paintDots();
    const box = document.getElementById("yw-bk");
    if (box) box.scrollTop = 0;
  }

  // ── 尋異符那一條（設計 7.1：「帶著｜不帶」，亮著的是現在的選擇；手上有符、或選了帶著才畫，只在江湖頁、眼前沒有異聞時）──
  function yiwenSeek(seek) {
    if (!seek) return "";
    const on = !!seek.on;
    const seg = (want, label) => `<button class="yw-seg${on === want ? " on" : ""}" data-act="yw-seek" data-on="${want ? 1 : 0}" aria-pressed="${on === want}">${label}</button>`;
    const note = seek.closed ? YW_SEEK_CLOSED : YW_SEEK_HINT;
    return `<div class="yw-seek"><div class="yw-seek-tx"><b>${YW_SEEK_TITLE}</b><small>${ywFill(YW_SEEK_NOTE, { n: Number(seek.have) || 0, left: Number(seek.left) || 0 })}</small><small>${note}</small></div>
      <div class="yw-segs" role="group" aria-label="${YW_SEEK_TITLE}">${seg(true, YW_SEEK_ON)}${seg(false, YW_SEEK_OFF)}</div></div>`;
  }

  function ywSeekSync(seek, card) {
    const old = document.querySelector(".yw-seek");
    const page = document.getElementById("page");
    const want = !card && S.tab === "jianghu" ? yiwenSeek(seek) : "";
    if (!want || !page) { if (old) old.remove(); return; }
    if (old && old.dataset.sig === want && page.contains(old)) return;
    if (old) old.remove();
    const tmp = document.createElement("div");
    tmp.innerHTML = want;
    const el = tmp.firstElementChild;
    el.dataset.sig = want;
    const anchor = document.querySelector(".yw-track") || document.querySelector(".cx-track");
    const acts = document.querySelector("#page .jh-acts"); // 新江湖頁：放在「探索」那一排牌的上面，不壓在狀態列上面
    if (anchor) anchor.insertAdjacentElement("afterend", el); else if (acts) acts.insertAdjacentElement("beforebegin", el); else page.insertAdjacentElement("afterbegin", el);
  }


  function ywStop() { // 「停」：只收掉等待頁，請求不取消
    S.ywStopped = true;
    clearTimeout(S.ywTimer);
    S.ywTimer = null;
    S.ywWait = "";
    yiwenSync();
  }

  if (typeof MutationObserver === "function" && typeof document !== "undefined" && document.body) {
    new MutationObserver(() => yiwenSync()).observe(document.body, { childList: true, subtree: true }); // 頁面重畫時補上或拿掉那一頁與細條（一樣就不動，不會自己叫自己）
  }
  if (typeof document !== "undefined" && document.addEventListener) { // 選單上的「〈標題〉」（yiwen:open，殼的 choose）：收起的那一頁叫回來；只清旗子，送選擇照舊走殼
    // 晚一拍才登記（殼 app.js 的 click 先登記、排第一個）：capture 照樣比殼先跑，網頁測試照舊拿 click[0] 當殼的那一個
    Promise.resolve().then(() => document.addEventListener("click", (ev) => {
      const t = ev.target && ev.target.closest ? ev.target.closest('[data-id="yiwen:open"]') : null;
      if (t) { S.ywHide = false; S.ywSig = ""; }
    }, true));
  }

  async function yiwenClick(act, el, ev) {
    switch (act) {
        case "yw-step": await ywStep(el); break;
        case "yw-stop": ywStop(); break;
        case "yw-hide": S.ywHide = true; yiwenSync(); break;
        case "yw-show": S.ywHide = false; yiwenSync(); break;
        case "yw-help": S.ywHelp = !S.ywHelp; yiwenSync(); break;
        case "yw-open": { const n = Number(el.dataset.node) || 0; S.ywOpen = { ...(S.ywOpen || {}), [n]: !(S.ywOpen && S.ywOpen[n]) }; yiwenSync(); break; }
        case "yw-drop": ask(YW_DROP_ASK, YW_DROP, () => choose(document.querySelector('[data-act="yw-drop"]') || el, "yiwen:drop")); break;
        case "yw-map": S.ywMap = !S.ywMap; { const box = document.getElementById("yw-pop"); if (box) box.scrollTop = 0; } yiwenSync(); break;
        case "yw-report": await ywReportSend(el); break;
        case "yw-rep-more": { const n = Number(el.dataset.node) || 0; S.ywRep = S.ywRep === n ? 0 : n; S.ywSig = ""; yiwenSync(); break; }
        case "yw-book": await ywBookLoad(null); break;
        case "yw-book-season": await ywBookLoad(el.dataset.season ? Number(el.dataset.season) : null); break;
        case "yw-book-tale": await ywBookOpenTale(Number(el.dataset.tid) || 0); break;
        case "yw-book-back": if (S.ywBook) { S.ywBook.tid = null; S.ywBook.one = null; } ywBookSync(); break;
        case "yw-book-close": S.ywBook = null; ywBookSync(); if (typeof render === "function") render(); break; // 紅點：江湖史那一塊重畫
        case "yw-book-read": if (S.ywBook) { const n = Number(el.dataset.node) || 0; S.ywBook.read = { ...(S.ywBook.read || {}), [n]: !(S.ywBook.read || {})[n] }; } ywBookSync(); break;
        case "yw-seek": { const want = el.dataset.on === "1"; const seek = S.main && S.main.yiwen ? S.main.yiwen.seek : null;
          if (seek && !!seek.on !== want) await choose(el, want ? "yiwen:seek:on" : "yiwen:seek:off"); break; }
    } // yiwenClick
  } // yiwenClick
  registerClicks(yiwenClick, ["yw-step", "yw-stop", "yw-hide", "yw-show", "yw-help", "yw-open", "yw-drop", "yw-map", "yw-report", "yw-rep-more", "yw-book", "yw-book-season", "yw-book-tale", "yw-book-back", "yw-book-close", "yw-book-read", "yw-seek"]);
  // 自己說的那一格送出
  async function yiwenForm(form, data) {
      if (form.id === "yw-say-form") {
        const text = String(data.text || "").trim();
        if (!text) return;
        S.ywDraft = text;
        await ywSend({ pick: "typed", text }, text, true);
      } // yiwenForm
  } // yiwenForm
  registerForms(yiwenForm, ["yw-say-form"]);
