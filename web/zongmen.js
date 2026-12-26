/* 天下大勢的網頁前端：師門（俠客頁的「師門」分頁；tianxia/features/zongmen）。
 *
 * 跟 app.js 一樣是一般的 <script>：頂層的名字同在一個全域裡。/ 的 script 標籤由伺服器照 FEATURES 生成、排在 app.js 前面。
 * 伺服器在你是哪一門的人（或手上有別門的殘頁）時才給 main.zongmen；沒有就沒有這一頁。
 * Joy 2026-11-09「新設計的頁面也都太陽春…水墨風格 操作友善 有質感的UI」：照 docs/superpowers/specs/2026-11-09-介面設計規範.md 畫——
 * 頂上山門一張圖、匾額直書門名、朱印（門人／親傳）；武譜一式一頁，左邊朱紅直條寫第幾式、名字楷書、屬性一枚小色籤、底下落款；
 * 試練中的墨點數人頭；獻式一張一張卡、各自一顆鈕（不用下拉選單）；殘頁是撕過的紙。規矩收在「？」後面。
 */
"use strict";

  // 待 joy 潤：這一段的字
  const ZM_BOOK = "師門武譜";
  const ZM_BOOK_N = "{n} 式入譜";
  const ZM_EMPTY = "譜上還是空的。在外面悟出的意境、自創合出的武學，回山門獻上來，就是這本譜的第一式。";
  const ZM_WAIT = "同門試練中";
  const ZM_TRIED = "{n}／{need} 人試過";
  const ZM_MINE = "你獻的";
  const ZM_DONE = "你試過了";
  const ZM_LEARN = "學這一式";
  const ZM_LEARNED = "已學";
  const ZM_OFFER_HEAD = "獻式";
  const ZM_OFFER = "獻上";
  const ZM_HOME = "身在山門";
  const ZM_AWAY = "回{place}才能獻式、學式、試練";
  const ZM_HALF = "重學・心得 {n}";
  const ZM_OFFER_SUB = "獻上去自己那一份不少";
  const ZM_MEMBER = "門人";
  const ZM_INNER = "親傳";
  const ZM_PAGES = "殘頁";
  const ZM_PAGES_SUB = "截殺打贏別門親傳撿來的";
  const ZM_PAGE_LEARN = "照殘頁學";
  const ZM_HELP = "師門的規矩";
  const ZM_RULES = [
    "學譜上一式：心得 {learn}；換季重學打五折。學到的比原本低一品。",
    "試練同門獻的式：心得 {trial}。試過的人夠了就入譜，刻上獻的人的名字，換季也在。",
    "獻式：意境或自創合出的武學都能獻，獻上去自己那一份不少。",
    "學過兩式、或譜上有你獻的式，就是親傳；親傳被截殺打輸，會掉一張殘頁。",
    "照殘頁偷學：只學得到入門（下品），心得 {page}，學了殘頁就沒了。",
  ];
  // 山門的圖（web/img/events/）：門派 id → 圖名；沒有對到的用 town
  // 門派頁首（2026-12-26 改用主機畫的地點頁首 places/kind_<種類>，跟江湖頁地點同一套；沒列的照舊借事件的市鎮圖）
  const ZM_ART = { baima: "places/kind_temple", songyang: "places/kind_hut", lulin: "places/kind_stronghold", yingchuan_academy: "places/kind_academy", cao_manor: "places/kind_manor" };
  const ZM_ATTR = { 剛: "gang", 快: "kuai", 柔: "rou", 慢: "man" };

  const zmKind = (e) => {
    const attr = ZM_ATTR[e.attr];
    return `<span class="zm-kind${attr ? ` ${attr}` : ""}">${esc(e.kind || "意境")}${e.attr ? `・${esc(e.attr)}` : ""}</span>`;
  };
  const zmDots = (n, need) => `<span class="zm-dots" role="meter" aria-valuemin="0" aria-valuemax="${need}" aria-valuenow="${n}" aria-label="${ZM_TRIED.replace("{n}", n).replace("{need}", need)}">${
    Array.from({ length: need }, (_, i) => `<i class="${i < n ? "on" : ""}"></i>`).join("")}</span>`;

  function zmPage(e, gate) {
    const act = e.learned ? `<span class="zm-stamp" aria-label="${ZM_LEARNED}">${ZM_LEARNED}</span>`
      : !gate ? ""
      : e.problem ? `<small class="zm-why">${esc(e.problem)}</small>`
      : `<button class="btn primary zm-go" data-act="zm-learn" data-id="${esc(e.id)}">${e.price ? ZM_HALF.replace("{n}", e.price) : ZM_LEARN}</button>`;
    return `<li class="zm-pg${e.learned ? " learned" : ""}">
      <span class="zm-num" aria-hidden="true">第${esc(e.num)}式</span>
      <div class="zm-pg-body">
        <div class="zm-pg-hd"><b class="zm-pg-name">${esc(e.name)}</b>${zmKind(e)}</div>
        <p class="zm-fx">${esc(e.fx)}</p>
        ${(e.effects || []).length ? `<ul class="zm-effects">${e.effects.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>` : ""}
        ${e.note ? `<p class="zm-note">${esc(e.note)}</p>` : ""}
        <div class="zm-pg-foot"><span class="zm-by">${esc(e.by)}</span>${act}</div>
      </div></li>`;
  }

  function zmScrap(e) {
    const act = e.learned ? `<span class="zm-stamp">${ZM_LEARNED}</span>`
      : e.problem ? `<small class="zm-why">${esc(e.problem)}</small>`
      : `<button class="btn zm-go" data-act="zm-page" data-sect="${esc(e.sect_id)}" data-id="${esc(e.id)}">${ZM_PAGE_LEARN}</button>`;
    return `<li class="zm-scrap"><div class="zm-scrap-hd"><small>${esc(e.sect)}・第${esc(e.num)}式</small>${zmKind(e)}</div>
      <b class="zm-pg-name">${esc(e.name)}</b><p class="zm-fx">${esc(e.fx)}</p>
      <div class="zm-pg-foot"><span class="zm-by">${esc(e.by)}</span>${act}</div></li>`;
  }

  function zmRules(z) {
    const open = !!S.zmHelp;
    const body = open ? `<ul class="zm-rules">${ZM_RULES.map((t) => `<li>${t.replace("{learn}", z.learn_xinde).replace("{trial}", z.trial_xinde).replace("{page}", z.page_xinde)}</li>`).join("")}</ul>` : "";
    return `<button class="zm-help" data-act="zm-help" aria-expanded="${open}"><span class="zm-q" aria-hidden="true">？</span>${ZM_HELP}<span aria-hidden="true">${open ? "▴" : "▾"}</span></button>${body}`;
  }

  function zmPagesSec(z) {
    if (!(z.pages || []).length) return "";
    return `<section class="zm-sec" aria-label="${ZM_PAGES}"><div class="zm-sec-hd"><h4>${ZM_PAGES}</h4><small>${ZM_PAGES_SUB}・心得 ${z.page_xinde}</small></div>
      <ol class="zm-scraps">${z.pages.map(zmScrap).join("")}</ol></section>`;
  }

  // ── 四門獨門玩法（Joy 2026-11-30「四個都做！」）：度化、鐘聲、聚義廳、門派給的四階、門規小印。待 joy 潤：這一段的字 ──
  const ZM_DUHUA = "度化";
  const ZM_DUHUA_N = "這一季歸來 {n} 人";
  const ZM_DUHUA_LINE = "你不是被打倒，你是被接回來。";
  const ZM_NEAR = "還差 {n} 次點化";
  const ZM_NEAR_HOW = "遇上他時在他的玩家卡上按「點化」，打贏一次就記上一筆。";
  const ZM_NEAR_NONE = "眼下沒有快歸來的人。截殺時按「點化」，打贏了不拿東西，只在他心裡種下鐘聲。";
  const ZM_ORDAINED = "受戒中・{until}之後可以在山門還俗";
  const ZM_BELL = "夜裡又聽見鐘聲";
  const ZM_HALL = "聚義廳";
  const ZM_HALL_SILVER = "公庫 {n} 兩";
  const ZM_HALL_NEXT = "再 {n} 兩插下一面旗";
  const ZM_HALL_FULL = "三面旗都插上了";
  const ZM_GIVE = "上繳";
  const ZM_GIVE_PH = "要放幾兩";
  const ZM_PURSE = "你身上 {n} 兩";
  const ZM_TRIBUTE = "已上供白馬寺：{until} 前，寺裡的人度化不了寨裡的兄弟";
  const ZM_OFFICIAL = "你在通官的罰裡，三面旗的好處這幾天沒有你的份";
  const ZM_HALL_LOG = "寨中紀事";
  const ZM_PICKS = "門派給的四階";
  const ZM_PICKS_N = "還能挑 {n} 份";
  // 第二批：劍塚、清議（待 joy 潤）
  const ZM_TOMB = "劍塚";
  const ZM_TOMB_N = "{n} 座還在";
  const ZM_TOMB_ASKED = "今天問過了";
  const ZM_TOMB_FREE = "今天還能問一次";
  const ZM_TOMB_LAID = "{owner}葬・{season}";
  const ZM_TOMB_TAKEN = "{who}問劍得之・{season}";
  // 季名照殼的 seasonName（內測轉公測：內測的季「內測第 N 季」、公測從第一季數）；殼沒載入時照舊寫數字
  const zmSeason = (n) => (typeof seasonName === "function" ? seasonName(n) : `第 ${Number(n) | 0} 季`);
  const ZM_TOMB_EMPTY = "塚上還沒有劍。季末最後幾天，劍廬的人可以把手上那把兵器葬進來。";
  const ZM_TOMB_HOW = "到劍廬挑一座問劍，打贏劍靈就帶走那把劍（降一階、淬煉歸零）。";
  const ZM_BURY = "葬劍";
  const ZM_BURY_NOTE = "季末了。到劍廬把手上那把兵器葬進劍塚，你此刻的身手會留下來當劍靈。";
  const ZM_BURIED = "這一季你已經葬過一把劍。";
  const ZM_QY = "清議";
  const ZM_QY_WAIT = "等附議";
  const ZM_QY_LISTED = "上榜";
  const ZM_QY_LEFT = "還差 {n} 人・{until} 前";
  const ZM_QY_BY = "{poster}發議";
  const ZM_QY_SECOND = "附議";
  const ZM_QY_MINE = "你已具名";
  const ZM_QY_N = "{poster}發議・{n} 人具名";
  const ZM_QY_UPHELD = "辯過，照樣掛著";
  const ZM_QY_EMPTY = "在別人的玩家卡上按「品評」，挑一句四字評；兩位同門附議就上清議榜。";
  const ZM_QY_SHAMED = "你在有辱斯文的罰裡，這幾天不能發議、附議。";
  const ZM_PETITION = "聯名上書剿青旗寨：{n}／{need} 人";

  const ZM_MARKS = "名帖上掛著";
  const zmMarks = (z) => (z.marks || []).length ? `<div class="zm-marks">${z.marks.map((t) => `<span class="zm-seal">${esc(t)}</span>`).join("")}</div>` : "";
  const zmMarksRow = (z) => (z.marks || []).length ? `<div class="zm-marks-row"><small>${ZM_MARKS}</small>${zmMarks(z)}</div>` : ""; // 不在門下的人：小印前面一行說是什麼

  function zmDuhua(d) {
    if (!d) return "";
    const near = d.near.length ? `<ul class="zm-near">${d.near.map((x) => `<li><b>${esc(x.who)}</b><small>${ZM_NEAR.replace("{n}", x.left)}</small></li>`).join("")}</ul><p class="zm-note">${ZM_NEAR_HOW}</p>`
      : `<p class="zm-empty">${ZM_NEAR_NONE}</p>`;
    return `<section class="zm-sec zm-duhua" aria-label="${ZM_DUHUA}"><div class="zm-sec-hd"><h4>${ZM_DUHUA}</h4><small>${ZM_DUHUA_N.replace("{n}", d.taken)}</small></div>
      ${d.ordained ? `<p class="zm-ordained">${ZM_ORDAINED.replace("{until}", esc(d.until))}</p>` : `<p class="zm-motto">${ZM_DUHUA_LINE}</p>`}${near}</section>`;
  }

  const zmBell = (t) => t ? `<section class="zm-bell" aria-label="${ZM_BELL}"><b>${ZM_BELL}</b><p>${esc(t.startsWith(ZM_BELL + "。") ? t.slice(ZM_BELL.length + 1) : t)}</p></section>` : ""; // 日記那一句開頭就是標題，卡上不重複

  function zmHall(h, gate) {
    if (!h) return "";
    const flags = h.perks.map((f) => `<li class="zm-flag${f.on ? " on" : ""}"><span class="zm-banner" aria-hidden="true">${esc(f.name)}</span>
      <div><b>${esc(f.name)}</b><small>${esc(f.note)}</small></div></li>`).join("");
    const next = h.next ? ZM_HALL_NEXT.replace("{n}", h.short.toLocaleString()) : ZM_HALL_FULL;
    const give = gate ? `<form class="zm-give" id="zm-give-form"><input class="input" type="number" name="amount" min="1" max="${h.purse}" inputmode="numeric" placeholder="${ZM_GIVE_PH}" aria-label="${ZM_GIVE_PH}">
      <button class="btn primary zm-go" ${h.purse > 0 ? "" : "disabled"}>${ZM_GIVE}</button></form><small class="zm-purse">${ZM_PURSE.replace("{n}", h.purse.toLocaleString())}</small>` : "";
    const notes = [h.tribute ? ZM_TRIBUTE.replace("{until}", esc(h.tribute)) : "", h.official ? ZM_OFFICIAL : ""].filter(Boolean)
      .map((t) => `<p class="zm-hall-note">${t}</p>`).join("");
    const log = (h.log || []).length ? `<div class="zm-hall-log"><b>${ZM_HALL_LOG}</b><ol>${h.log.map((t) => `<li>${esc(t)}</li>`).join("")}</ol></div>` : "";
    return `<section class="zm-sec zm-hall" aria-label="${ZM_HALL}"><div class="zm-sec-hd"><h4>${ZM_HALL}</h4><small>${"一二三"[h.flags - 1] ? `${"一二三"[h.flags - 1]}旗` : "還沒插旗"}</small></div>
      <div class="zm-chest"><b>${ZM_HALL_SILVER.replace("{n}", h.silver.toLocaleString())}</b><small>${next}</small></div>
      <ol class="zm-flags">${flags}</ol>${notes}${give}${log}</section>`;
  }

  function zmPicks(k) {
    if (!k) return "";
    return `<section class="zm-sec" aria-label="${ZM_PICKS}"><div class="zm-sec-hd"><h4>${ZM_PICKS}</h4><small>${ZM_PICKS_N.replace("{n}", k.n)}</small></div>
      <div class="zm-mats">${k.mats.map((x) => `<button class="btn zm-go" data-act="zm-claim" data-id="${esc(x.id)}">${esc(x.name)}</button>`).join("")}</div></section>`;
  }

  function zmTomb(t) {
    if (!t) return "";
    const stones = t.stones.map((s) => `<li class="zm-stone${s.taken ? " taken" : ""}"><b>${esc(s.sword)}</b>
      <small>${esc(s.taken ? ZM_TOMB_TAKEN.replace("{who}", s.taken).replace("{season}", zmSeason(s.taken_season)) : ZM_TOMB_LAID.replace("{owner}", s.owner).replace("{season}", zmSeason(s.season)))}</small>
      <i>${esc(s.grade)}</i></li>`).join("");
    const bury = t.bury ? `<div class="zm-bury"><b>${ZM_BURY}</b><p>${ZM_BURY_NOTE}</p></div>` : t.buried ? `<p class="zm-motto">${ZM_BURIED}</p>` : "";
    return `<section class="zm-sec zm-tomb" aria-label="${ZM_TOMB}"><div class="zm-sec-hd"><h4>${ZM_TOMB}</h4><small>${ZM_TOMB_N.replace("{n}", t.standing)}・${t.asked ? ZM_TOMB_ASKED : ZM_TOMB_FREE}</small></div>
      ${bury}${stones ? `<ol class="zm-stones">${stones}</ol><p class="zm-note">${ZM_TOMB_HOW}</p>` : `<p class="zm-empty">${ZM_TOMB_EMPTY}</p>`}</section>`;
  }

  function zmQingyi(q) {
    if (!q) return "";
    const word = (x) => `<span class="zm-word${x.praise ? "" : " blame"}">${esc(x.word)}</span>`;
    const wait = q.waiting.map((x) => `<li>${word(x)}<div><b>${esc(x.who)}</b><small>${ZM_QY_BY.replace("{poster}", esc(x.poster))}・${ZM_QY_LEFT.replace("{n}", x.left).replace("{until}", esc(x.until))}</small></div>
      ${x.mine ? `<em>${ZM_QY_MINE}</em>` : `<button class="btn zm-go" data-act="zm-second" data-id="${x.id}" ${q.shamed ? "disabled" : ""}>${ZM_QY_SECOND}</button>`}</li>`).join("");
    const listed = q.listed.map((x) => `<li>${word(x)}<div><b>${esc(x.who)}</b><small>${x.debated === "upheld" ? ZM_QY_UPHELD : ZM_QY_N.replace("{poster}", esc(x.poster)).replace("{n}", x.n)}</small></div></li>`).join("");
    const petition = q.petition ? `<p class="zm-hall-note">${ZM_PETITION.replace("{n}", q.petition).replace("{need}", q.need)}</p>` : "";
    const shamed = q.shamed ? `<p class="zm-hall-note">${ZM_QY_SHAMED}</p>` : "";
    const sec = (title, sub, inner) => `<section class="zm-sec zm-qingyi" aria-label="${title}"><div class="zm-sec-hd"><h4>${title}</h4>${sub ? `<small>${sub}</small>` : ""}</div>${inner}</section>`;
    if (!wait && !listed) return sec(ZM_QY, "", `${shamed}<p class="zm-empty">${ZM_QY_EMPTY}</p>${petition}`);
    return `${wait ? sec(`${ZM_QY}・${ZM_QY_WAIT}`, `${q.waiting.length} 句`, `${shamed}<ul class="zm-qy">${wait}</ul>`) : ""}${listed ? sec(`${ZM_QY}・${ZM_QY_LISTED}`, "", `${wait ? "" : shamed}<ul class="zm-qy">${listed}</ul>`) : ""}${petition}`;
  }

  const zmLife = (z) => `${zmBell(z.bell)}${zmDuhua(z.duhua)}${zmHall(z.hall, z.gate)}${zmTomb(z.tomb)}${zmQingyi(z.qingyi)}${zmPicks(z.picks)}`;

  // 俠客頁「師門」分頁的整頁（cultivation.js 照 main.zongmen 有沒有決定要不要這一頁）
  function zongmenHtml(m) {
    const z = m && m.zongmen;
    if (!z) return "";
    if (!z.sect) return `<div class="zongmen">${zmMarksRow(z)}${zmLife(z)}${zmPagesSec(z)}${(z.pages || []).length ? zmRules(z) : ""}</div>`;
    const art = ZM_ART[z.sect_id] || "events/town";
    const hero = `<header class="zm-hero">
      <div class="zm-hero-art" style="background-image:url('/static/img/${art}.webp')" role="img" aria-label="${esc(z.sect)}"></div>
      <h3 class="zm-plaque">${esc(z.sect)}</h3>
      <div class="zm-hero-text">
        <div class="zm-seals"><span class="zm-seal${z.inner ? " inner" : ""}">${z.inner ? ZM_INNER : ZM_MEMBER}</span>${zmMarks(z)}</div>
        ${z.desc ? `<p class="zm-desc">${esc(z.desc)}</p>` : ""}
        <p class="zm-where${z.gate ? " home" : ""}"><i aria-hidden="true"></i>${z.gate ? ZM_HOME : ZM_AWAY.replace("{place}", esc(z.place))}</p>
      </div></header>`;
    const book = `<section class="zm-sec zm-book" aria-label="${ZM_BOOK}"><div class="zm-sec-hd"><h4>${ZM_BOOK}</h4>${z.entries.length ? `<small>${ZM_BOOK_N.replace("{n}", z.entries.length)}</small>` : ""}</div>
      ${z.entries.length ? `<ol class="zm-pages">${z.entries.map((e) => zmPage(e, z.gate)).join("")}</ol>` : `<p class="zm-empty">${ZM_EMPTY}</p>`}</section>`;
    const wait = (w) => `<li class="zm-wait"><div><b>${esc(w.name)}</b><small>${esc(w.kind || "意境")}・${esc(w.giver)}獻${w.mine ? `・${ZM_MINE}` : w.done ? `・${ZM_DONE}` : ""}</small></div>
      <div class="zm-wait-n">${zmDots(w.tried, w.need)}<small>${ZM_TRIED.replace("{n}", w.tried).replace("{need}", w.need)}</small></div></li>`;
    const waiting = z.waiting.length ? `<section class="zm-sec" aria-label="${ZM_WAIT}"><div class="zm-sec-hd"><h4>${ZM_WAIT}</h4></div>
      <ul class="zm-waits">${z.waiting.map(wait).join("")}</ul></section>` : "";
    const offer = (o) => {
      const [kind, ...rest] = o.name.split("・");
      return `<li class="zm-offer"><div><small>${esc(rest.length ? kind : "")}</small><b>${esc(rest.length ? rest.join("・") : o.name)}</b></div>
        <button class="btn zm-go" data-act="zm-offer" data-id="${esc(o.id)}">${ZM_OFFER}</button></li>`;
    };
    const offers = z.offers.length ? `<section class="zm-sec" aria-label="${ZM_OFFER_HEAD}"><div class="zm-sec-hd"><h4>${ZM_OFFER_HEAD}</h4><small>${ZM_OFFER_SUB}</small></div>
      <ul class="zm-offers">${z.offers.map(offer).join("")}</ul></section>` : "";
    // 能做的排前面：在山門時試練與獻式在武譜上面；不在山門時武譜先（看得到、做不了）
    const acts = `${waiting}${offers}`;
    const lj = typeof lunjianGateHtml === "function" ? lunjianGateHtml(m) : ""; // 門派論劍（web/lunjian.js）：天下第一門的匾、去論劍壁
    return `<div class="zongmen">${hero}${lj}${zmLife(z)}${z.gate ? `${acts}${book}` : `${book}${acts}`}${zmPagesSec(z)}${zmRules(z)}</div>`;
  }

  async function zongmenClick(act, el, ev) {
    switch (act) {
        case "zm-learn": doMain("zongmen_learn", { id: el.dataset.id }); break;
        case "zm-offer": doMain("zongmen_offer", { id: el.dataset.id }); break;
        case "zm-page": doMain("zongmen_page", { sect: el.dataset.sect, id: el.dataset.id }); break;
        case "zm-claim": doMain("zongmen_claim", { id: el.dataset.id }); break;
        case "zm-second": doMain("zongmen_second", { id: el.dataset.id }); break;
        case "zm-help": { const go = () => { S.zmHelp = !S.zmHelp; renderPage(); }; typeof heroStay === "function" ? heroStay(go) : go(); break; } // 不跳頂
    } // zongmenClick
  } // zongmenClick
  registerClicks(zongmenClick, ["zm-learn", "zm-offer", "zm-page", "zm-claim", "zm-second", "zm-help"]);

  // 聚義廳上繳：打一個數目送 zongmen_give（空的或 0 不送）
  async function zongmenForm(form, data) {
      if (form.id === "zm-give-form") {
        const n = parseInt(data.amount, 10);
        if (n > 0) await doMain("zongmen_give", { amount: n });
      } // zongmenForm
  } // zongmenForm
  registerForms(zongmenForm, ["zm-give-form"]);
