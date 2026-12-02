// What every round of the wave B walk starts from.
export const CH = (id) => `[data-act="choose"][data-id="${id}"]`;
export const CHP = (pre) => `[data-act="choose"][data-id^="${pre}"]:not([disabled])`;
export const ACT = (a) => `[data-act="${a}"]:not([disabled])`;
export const place = (c, name, loc) => c.py(`out = stage.place(chars, '${name}', '${loc}')`);
// Batch 272: the new 江湖頁 (web/jianghu.js, on in week7 and season21 since 2026-11-25) keeps things in layers it pulls up (jh-sheet):
// the 眼下 list (another N ›), a letter, the 行路 list, the 軍務 list. A button the old page drew on the page is in one of them now.
export const SHEET = (s) => `[data-act="jh-sheet"][data-sheet="${s}"]`;
// Batch 275 (#337): with nothing to do now the 眼下 card is .jh-eye.idle and its one button (.jh-eye-idle) pulls up the same list
export const EYE = `.jh-more${SHEET("eye")}, .jh-eye-idle${SHEET("eye")}`;
export const LETTER = SHEET("letter");
export const DUTY = SHEET("duty");
// click sel and shoot; when it is not on the page, first open the layer it is in (opener), like a player would
export async function stepVia(c, sel, opener, name, opts = {}) {
  if (!(await c.ev(`!!document.querySelector(${JSON.stringify(sel)})`))) await c.click(opener);
  return c.step(sel, name, opts);
}
// the letter: its 眼下 card's button when it is the first thing, else its row in the 眼下 list
export const openLetter = (c, name, opts = {}) => stepVia(c, LETTER, EYE, name, opts);
// Batch 301: with 大勢 on (jianghu.dashi, Joy #375) 大勢 is the 眼下 card's first thing (web/jianghu.js jhEyeRank) and the guide's words
// (老石, 想起師父說過) come after it. On the card the guide has its 知道了 (guide-ack when g.end, else guide-shut) as its own button or as the
// second one; a row of the 另有 N 件 list draws only the first button, so a guide whose first button goes somewhere (看今日軍令) has no
// 知道了 in the list. Each step reads back what the click did and shoots only then; otherwise a line in report.steps.
const has = (c, sel) => c.ev(`!!document.querySelector(${JSON.stringify(sel)})`);
const guideKey = (c, end) => c.ev(`(S.main && S.main.guide && !S.main.guide.pending && !!S.main.guide.end === ${!!end} && S.main.guide.key) || ""`);
async function until(c, js, ms = 3000) {
  for (let t = 0; t < ms; t += 150) { if (await c.ev(js)) return true; await c.sleep(150); }
  return false;
}
// 知道了 on a guide that ends (g.end): on the card when the guide is first, else in the list (its row's button). The server takes it
// (doMain guide_ack), so the read-back is S.main.guide no longer being that one
export async function guideAck(c, name, opts = {}) {
  const key = await guideKey(c, true);
  if (!key) { c.report.steps.push(`${name} not shot: no guide that ends`); return "none"; }
  const SEL = '.jh-eye [data-act="guide-ack"], .jh-sheet .jh-row [data-act="guide-ack"]';
  if (!(await has(c, SEL))) await c.click(EYE);
  const r = await c.click(SEL, opts);
  if (r !== "ok") { c.report.steps.push(`${name} not shot: 知道了 ${r}`); return r; }
  if (!(await until(c, `!(S.main.guide && S.main.guide.key === ${JSON.stringify(key)})`))) { c.report.steps.push(`${name} not shot: the guide is still ${key}`); return "kept"; }
  await c.shoot(name, opts);
  return "ok";
}
// 收起 (guide-shut) on a guide that does not end: it is the card's second button only while the guide is the card's first thing. 大勢 has
// 稍後 (jh-later, hidden three hours in this browser's tianxia.jhEye) and then the guide is first, the way a player gets to it. The read-back
// is the page's own memo (tx-guide-shut holds the guide's key) and the guide gone from the card. 大勢's 稍後 is then taken out of the memo
// again (only that key; S.jhMemo is re-read), so the flows after this one see the 眼下 card as before
export async function guideShut(c, name, opts = {}) {
  const key = await guideKey(c, false);
  if (!key) { c.report.steps.push(`${name} not shot: no guide to fold`); return "none"; }
  const SEL = '.jh-eye [data-act="guide-shut"]';
  let later = "";
  if (!(await has(c, SEL))) {
    later = await c.ev(`(() => { const b = document.querySelector('.jh-eye [data-act="jh-later"][data-key^="ds:"]'); return b ? b.dataset.key : ""; })()`);
    if (later) await c.click(`.jh-eye [data-act="jh-later"][data-key=${JSON.stringify(later)}]`);
  }
  const r = await c.click(SEL, opts);
  let out = r;
  if (r !== "ok") c.report.steps.push(`${name} not shot: 收起 ${r}${later ? " after 大勢 稍後" : ""}`);
  else if (!(await until(c, `localStorage.getItem("tx-guide-shut") === ${JSON.stringify(key)} && !document.querySelector(${JSON.stringify(SEL)})`))) {
    c.report.steps.push(`${name} not shot: the guide ${key} did not fold`);
    out = "kept";
  } else await c.shoot(name, opts);
  if (later) await c.ev(`(() => { try { const m = JSON.parse(localStorage.getItem("tianxia.jhEye") || "{}"); delete m[${JSON.stringify(later)}]; localStorage.setItem("tianxia.jhEye", JSON.stringify(m)); } catch (e) { /* no storage */ } S.jhMemo = null; return 1; })()`);
  return out;
}
// Batch 273: the new 俠客頁 (web/xiake.js, on in week7 and season21 since 2026-11-26) has no row of sub tabs. Shut, it is the portrait, the
// 眼下 card and six plaques (xk-open, same keys as the old hero-tab); a plaque pulls its part up (.xk-sheet.sec-K) with the old page in it
// (pageOf). What sat on the old page with no tab clicked (the 武學 page: craft's entry, create-open, self-sec, art, ins, lib, melt) is in arts.
export const XK = (sec) => `[data-act="xk-open"][data-sec="${sec}"]`;
export async function hero(c, sec = "arts") {
  await c.tab("practice");
  if (await c.ev(`!!document.querySelector(".xk-sheet.sec-${sec}")`)) return "ok";
  if (await c.ev(`!!document.querySelector(".xk-sheet")`)) await c.click('.xk-sheet [data-act="xk-close"]');
  return c.click(XK(sec));
}
// Batch 275: the 鐵匠鋪 redo (web/tiepu.js): no row of tabs; the door page has plaques (the same shop-tab, .tp-pls) and a part pulled up is
// .tp-sheet.tp-sh-K; 架上 is tab "tp-shelf" ("shelf" is shut). Out of the shop is .tp-out (the old .shop-back is still every other shop's).
export const TP = (k) => `[data-act="shop-tab"][data-tab="${k}"]`;
export const SHOP_OUT = ".shop-layer .shop-back, .shop-layer .tp-out";
export async function smith(c, k) {
  const part = k === "tp-shelf" ? "shelf" : k;
  if (await c.ev(`!!document.querySelector(".tp-sheet.tp-sh-${part}")`)) return "ok";
  if (await c.ev(`!!document.querySelector(".tp-sheet")`)) await c.click('.tp-sheet .xk-x[data-act="shop-tab"]');
  return c.click(`.tp-pls ${TP(k)}`);
}
// Batch 278: one cell of the 神器譜 is a button only once someone has forged that original this season (web/smithy.js divineCellHtml).
// This one forges the first divine recipe left (stage.divine_recipe gives the materials and puts them at 宛城) through the server's own
// route and keeps the pattern's name (沿用譜名, /api/menxia/name_divine), so no naming slip is left on them. null when none is left.
export async function forgeDivine(c, who, name) {
  const pot = await c.py(`out = stage.divine_recipe(chars, content, world, '${name}')`);
  if (!pot) return null;
  await c.api(who, "/api/main");
  await c.api(who, "/api/choose", { id: "act:smith" });
  const r = await c.api(who, "/api/do/smith_forge", pot);
  const ids = (await c.py(`out = stage.unnamed_divine(chars, world, '${name}')`)) || [];
  for (const id of ids) await c.api(who, "/api/menxia/name_divine", { weapon: id, keep: true });
  await c.api(who, "/api/choose", { id: "smith:back" });
  const got = { pattern: pot.pattern, status: r.status, named: ids.length };
  c.log("forge divine", who, JSON.stringify(got));
  return got;
}
// Batch 275: the 見聞頁 redo (web/jianwen.js, jianwen on in week7 and season21): no segment row; the door page has five plaques (jw-open) and a
// part pulled up is .jw-sheet.sec-ID. 戰況 and 榜單 are fetched only once opened (S.jwAsked): wait for them before the picture.
export const JW = (id) => `.jw-pl[data-act="jw-open"][data-news="${id}"]`;
const JW_READY = { reports: ".jw-sheet .jw-rep, .jw-sheet .jw-big, .jw-sheet .jw-empty", boards: ".jw-sheet .jw-boards, .jw-sheet .jw-muted" };
export async function news(c, id) {
  await c.tab("news");
  if (!(await c.ev(`!!document.querySelector(".jw-sheet.sec-${id}")`))) {
    if (await c.ev(`!!document.querySelector(".jw-sheet")`)) await c.click('.jw-sheet .jw-x[data-act="jw-close"]');
    const r = await c.click(JW(id));
    if (r !== "ok") return r;
  }
  const ready = JW_READY[id];
  // batch 278: a part that never filled in is not "ok": the caller does not shoot it (it falls into not reached), and the steps say why
  let got = !ready;
  for (let i = 0; ready && i < 20; i++) {
    if (await c.ev(`!!document.querySelector(${JSON.stringify(ready)})`)) { got = true; break; }
    await c.sleep(150);
  }
  if (!got) {
    c.report.steps.push(`news: ${id} not ready after 20 x 150 ms: still waiting for ${ready}`);
    return `not ready: ${ready}`;
  }
  await c.settle(200);
  return "ok";
}
// batch 278: the 江湖新事 invite and the 改版資訊 sheet sit over the first page a browser opens (web/news.js; seen is kept in localStorage,
// so a new account in the same browser does not bring them back). Closed the way a player does: 之後再看 on the invite, then 關閉 on the
// patch sheet that comes up next in line. Once a round is enough; a second call finds neither and does nothing.
export async function quietNews(c) {
  if (await c.ev(`!!document.querySelector(".sheet.nx-invite")`)) {
    await c.click('.sheet.nx-invite [data-act="nx-later"]');
    await c.settle(260);
    await c.load("/");
  }
  if (await c.ev(`!!document.querySelector(".sheet.patch-pop")`)) {
    await c.click('.sheet.patch-pop [data-act="patch-close"]');
    await c.settle(260);
  }
}
export const UI = ["hero-tab", "xk-open", "xk-close", "xk-eye-all", "xk-later", "xk-teach", "xk-guard-all", "xk-guard-back", "hero-jump", "hero-node", "news", "board", "board-card", "report-list", "report", "sheet", "fronts-help", "front-more", "stam-help", "howto",
  "renown-toggle", "renown-dot", "renown-sanren", "renown-peer", "toggle-more", "line-more", "own-more", "hear-more", "scene-more", "now-more", "rounds-more", "here-more", "here-all",
  "opt-why", "calls-more", "guide-more", "guide-open", "guide-shut", "guide-below", "fig-open", "fig-log", "fig-log-more", "fig-log-season", "peer", "art", "art-info", "attr-help", "xinde-more",
  "ins-open", "ins-filter", "lib-all", "lib-filter", "melt-open", "melt-mode", "melt-view", "melt-shown", "mx", "person", "rack-all", "self-sec", "slot-pick", "art-filter", "book-open", "craft-view",
  "create-open", "forge-hub", "peek", "pot-open", "secret-book", "shop-tab", "shop-more", "dv-cell", "tav-tab", "tav-mode", "tav-tier", "arena-tab", "mall-tab", "mall-cat",
  "jw-open", "jw-close", "jw-later", "jw-eye-all", "jw-more", "tp-later", "wb-cat", "wb-close", "wb-later",
  "map-filter", "map-fit", "map-graph", "map-home", "map-more", "map-now", "map-pick", "map-place", "map-region", "map-report", "map-search", "map-timeline", "map-wash", "map-week", "map-mark", "map-jianghu", "map-back",
  "tale", "wk", "wk-next", "sides-first", "duty-open", "alloc-toggle", "move-mode", "rv-scene", "push-how", "zhuan-open", "letter-open", "seal-pick", "seal-side", "seal-act", "sortie-far", "sortie-open",
  "hero-move-show", "recap", "battle-open", "board-zoom", "drill-full"];

export const ACCOUNTS = [["admin", "qaadmin", "QAadmin", "男"], ["p1", "qaplayer1", "沈浪", "男"], ["p2", "qaplayer2", "白飛", "女"], ["p3", "qaplayer3", "新人甲", "女"], ["p4", "qaplayer4", "新人乙", "男"]];

export const accounts = ["accounts", async (c) => {
    for (const [w, l, n, s] of ACCOUNTS) c.log("account", w, await c.account(w, l, n, s));
    await c.py("content.config.admins = [*content.config.admins, 'QAadmin']; out = 1");
    for (const [w] of ACCOUNTS) await c.api(w, "/api/main");
    await c.log("open", (await c.api("admin", "/api/do/open_season", {})).status);
    for (const [w] of ACCOUNTS) await c.api(w, "/api/main");
  }];
export const rich = ["rich", async (c) => {
    for (const w of ["p1", "p2"]) {
      await c.api(w, "/api/choose", { id: "growth:balanced" });
      await c.api(w, "/api/choose", { id: "choice:2" });
    }
    await c.py("out = stage.rich(chars, content, '沈浪', 'wan_city', gear=True)");
    await c.py("out = stage.rich(chars, content, '白飛', 'nanyang_huangjin_camp', level=18, gear=True)");
    for (const [w, f] of [["p1", "guan"], ["p2", "huang"]]) {
      await c.api(w, "/api/choose", { id: `faction:${f}` });
      await c.api(w, "/api/choose", { id: "faction:confirm" });
    }
    await c.py("out = stage.place(chars, '白飛', 'wan_city')");
    await c.api("p2", "/api/main");
    await c.api("p1", "/api/main");
  }];
