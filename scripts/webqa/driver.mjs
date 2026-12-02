// One walk against one server. usage: node driver.mjs <label> <pageBase> <apiBase> <outDir> <chromePort>
// env: TIANXIA_WEBQA_CHROME (the browser), QA_ROUND (flows/<round>.mjs), QA_ONLY (flow names), QA_FAST (cap on crawl totals), QA_RESUME.
// Exit 0 walked; 2 could not walk (the report says why). A flow that throws is recorded in report.steps, gate.py turns it into exit 2.
//
// Writing a flow (handbook 4.2; batches 111, 112):
// - While a shop is open #page is visibility:hidden: look for the shop's buttons inside .shop-layer (or .horse-card, .board-sheet), never on the page.
// - CHP("<prefix>:") hits the shop's own "‹ 出店" first (it is data-act="choose" too): scope it (".board-sheet " + CHP(...)) or use the full id.
// - With two or more people here 交友 opens the list first ([data-act="wheel"][data-key="social"]); a figure's 往來紀錄, 交談, 護衛 and × are on
//   its own layer (.vn-layer.pick, opened by the 此地人物 chip fig-open), and c.load("/") closes any layer: open it again before each click.
// - Forms (web/<pkg>.js registerForms) have no button to click: c.fillAndSend(<input>, text), then c.settle and c.shoot.
// - A button that walks out of the shop (招募 tav-hire) goes last; the sheets that pop on entering the game (改版資訊 .patch-pop, 簽到 .ck-pop) sit
//   over the page, so a mouse stroke (c.drawOn) has to close them first (click .sheet-bg[data-act] until there is none). c.click and c.step use el.click() and do not care what is on top.
// - --quick (QA_QUICK) takes no pictures and no styles: scenes that wait on polling (傳的撰寫 zh_*) count as not reached, so it only says
//   whether the flows still walk, never that must_reach is met. Prove must_reach without --quick (gate.py --jobs 4, all eight rounds).
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, writeFileSync, rmSync } from "node:fs";
import { join } from "node:path";
import { gzipSync } from "node:zlib";
import { freeze, landed, sameWindow, FLIPPED, IMG_LOADS_WATCH, IMG_LOADS_READ, needsFlush, SHOT_VIEWS, STYLE_VIEWS, STABLE_SIG, WALK_STYLE_DUMP, LAYOUT, VOLATILE, CANVASES, DOM_TEXT, CSS_RULES, SCROLLER } from "./snippets.mjs";

const [label, PAGE, API, OUT, CHROME_PORT] = process.argv.slice(2);
const ROUND = process.env.QA_ROUND || "c";
const { flows, ACCOUNTS } = await import(new URL(`./flows/${ROUND}.mjs`, import.meta.url));
const ONLY = (process.env.QA_ONLY || "").split(",").filter(Boolean);
const SHOTS = join(OUT, "shots"), DOM = join(OUT, "dom"), MAIN = join(OUT, "main"), STY = join(OUT, "style");
for (const d of [SHOTS, DOM, MAIN, STY]) mkdirSync(d, { recursive: true });
const CHROME = process.env.TIANXIA_WEBQA_CHROME;
const QUICK = !!process.env.QA_QUICK; // clicks, the DOM and /api/main only: no pictures, no styles
const PROFILE = join(OUT, "chrome-profile");
const PW = "qa-" + "test-only-" + "pw1"; // test value, only valid on the throwaway server
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const log = (...a) => console.log(`[${label}]`, ...a);
const sha = (b) => createHash("sha256").update(b).digest("hex").slice(0, 16);
// Nothing the walk asks takes this long. A page stuck in a loop or a dead browser never answers at all, and from then on nothing can be believed: the walk stops, exit 2.
const ANSWER_SECONDS = 120;
let dead = null;
function die(why) {
  if (dead) return;
  dead = new Error(why);
  for (const { no } of [...pending.values()]) no(dead);
  pending.clear();
}

// ---- plain API (node), cookie by hand ----
const jars = {};
async function api(who, path, body, method) {
  const headers = { "Content-Type": "application/json" };
  if (jars[who]) headers.Cookie = `tx_session=${jars[who]}`;
  const res = await fetch(API + path, { method: method || (body === undefined ? "GET" : "POST"), headers, body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(ANSWER_SECONDS * 1000) }).catch((e) => {
    if (e.name === "TimeoutError") die(`no answer from ${path} in ${ANSWER_SECONDS}s, at ${sceneNow}`);
    throw e;
  });
  const sc = res.headers.get("set-cookie");
  if (sc) { const m = /tx_session=([^;]+)/.exec(sc); if (m) jars[who] = m[1]; }
  const text = await res.text();
  let json = null;
  try { json = JSON.parse(text); } catch (e) { /* not json */ }
  report.apiCalls.push(`${who} ${path} ${res.status}`);
  return { status: res.status, json, text };
}
async function account(who, login, name, sex) {
  // batch 233: with the terms package on (week7, season21 since #243) the register form carries two ticks and the current version
  // (web/terms.js termsInsertChecks); a player ticks both, so the walk sends both. Off: /api/terms/version is 404 and nothing is added.
  const v = await api(who, "/api/terms/version");
  const ticks = v.status === 200 && v.json && v.json.version ? { age_ok: true, terms_agree: true, terms_version: v.json.version } : {};
  await api(who, "/api/register", { login, password: PW, again: PW, ...ticks });
  return (await api(who, "/api/character", { name, gender: sex })).status;
}
async function py(code) {
  const r = await api("_", "/__qa/py", { code });
  if (r.json && r.json.error) { log("PY ERROR", r.json.error); report.pyErrors.push(`${sceneNow}: ${code.slice(0, 80)} :: ${r.json.error.slice(-300)}`); }
  return r.json && r.json.out;
}

// ---- chrome / CDP ----
// Batch 276: --disable-lcd-text. At 1280 (dpr 1) the compositor chose LCD text on one side and grayscale on the other at random, fixed
// when the page first draws a scene picture (y 016/017 so_result/so_rounds, yw 002, cs 001, c 051/052; batches 272-274). With every
// text grayscale that choice is gone. Tried first, one at a time, the y round under load: --disable-checker-imaging 3 walks red 1,
// --disable-partial-raster 2 red 1, --force-color-profile=srgb 4 red 1 (the same scenes, the same pixels), --disable-threaded-compositing
// leaves Page.captureScreenshot unanswered. The flag's own rounding (the z round's admin tab pills, 127-131 px, 2 levels) is
// noise.py lcd-off-blend: at most 3 levels a channel, DOM and styles the same. Both sides of a walk run this one driver, so both have it.
// Batch 277 brings it back (reverts 7600d20f3) with 1280 styles dumped on every scene (shootWindow), so "styles the same" is shown there.
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${CHROME_PORT}`, `--user-data-dir=${PROFILE}`, "--no-first-run", "--no-default-browser-check", "--disable-gpu", "--hide-scrollbars", "--disable-lcd-text", "--host-resolver-rules=MAP *.xsolla.com ~NOTFOUND", "about:blank"], { stdio: "ignore" }); // batch 297: the pay page never resolves
let ws, seq = 0, sceneNow = "(start)";
const pending = new Map();
const report = { label, round: ROUND, facts: {}, console: [], exceptions: [], http: [], failed: [], statics: {}, scenes: {}, steps: [], apiCalls: [], pyErrors: [] };
const cov = {};
async function connect() {
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${CHROME_PORT}/json/new?about:blank`, { method: "PUT" });
      const t = await r.json();
      ws = new WebSocket(t.webSocketDebuggerUrl);
      await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = no; });
      break;
    } catch (e) { await sleep(500); }
  }
  if (!ws) throw new Error("no browser on port " + CHROME_PORT);
  ws.onclose = () => die(`the browser went away, at ${sceneNow}`);
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (d.id && pending.has(d.id)) { const { ok, no } = pending.get(d.id); pending.delete(d.id); d.error ? no(new Error(JSON.stringify(d.error))) : ok(d.result); return; }
    const p = d.params;
    if (d.method === "Page.javascriptDialogOpening") { // the page has none today; one on the head alone would hold every evaluate forever. Say so, and answer it.
      report.console.push(`${sceneNow}: dialog ${p.type}: ${p.message}`);
      cdp("Page.handleJavaScriptDialog", { accept: true }).catch(() => {});
    }
    if (d.method === "Runtime.exceptionThrown") report.exceptions.push(`${sceneNow}: ${(p.exceptionDetails.exception && p.exceptionDetails.exception.description) || p.exceptionDetails.text}`);
    if (d.method === "Runtime.consoleAPICalled" && (p.type === "error" || p.type === "warning")) report.console.push(`${sceneNow}: ${p.type}: ${p.args.map((a) => a.value || a.description || "").join(" ")}`);
    if (d.method === "Log.entryAdded" && (p.entry.level === "error" || p.entry.level === "warning")) report.console.push(`${sceneNow}: log ${p.entry.level}: ${p.entry.text} ${p.entry.url || ""}`);
    if (d.method === "Network.responseReceived") {
      const u = p.response.url;
      if (p.response.status >= 400) report.http.push(`${sceneNow}: ${p.response.status} ${u}`);
      if (u.includes("/static/") && /\.(js|css)(\?|$)/.test(u)) { const k = u.replace(PAGE, "").replace(/\?.*$/, ""); (report.statics[k] || (report.statics[k] = [])).push(p.response.status); }
    }
    if (d.method === "Network.loadingFailed" && !p.canceled) report.failed.push(`${sceneNow}: ${p.errorText} ${p.type}`);
    if (d.method === "Fetch.requestPaused") { // nothing leaves this machine: the web fonts come back empty
      // batch 297: the 儲值 page moves the whole page to Xsolla's pay page (web/topup.js topupSubmit). That move fails here, so the page
      // stays where it was and nothing is fetched; the host-resolver rule below is the second wall.
      if (/(^|\.)xsolla\.com$/.test((() => { try { return new URL(p.request.url).hostname; } catch (e) { return ""; } })())) {
        report.steps.push(`${sceneNow} xsolla blocked`);
        cdp("Fetch.failRequest", { requestId: p.requestId, errorReason: "Aborted" }).catch(() => {});
        return;
      }
      const css = /\.googleapis\.com|\.gstatic\.com/.test(p.request.url);
      cdp("Fetch.fulfillRequest", { requestId: p.requestId, responseCode: 200, responseHeaders: [{ name: "Content-Type", value: css ? "text/css" : "font/woff2" }, { name: "Access-Control-Allow-Origin", value: "*" }], body: "" }).catch(() => {});
    }
  };
}
const cdp = (method, params = {}) => new Promise((ok, no) => {
  if (dead) return no(dead);
  const id = ++seq;
  const timer = setTimeout(() => die(`no answer to ${method} in ${ANSWER_SECONDS}s, at ${sceneNow}`), ANSWER_SECONDS * 1000);
  pending.set(id, { ok: (r) => { clearTimeout(timer); ok(r); }, no: (e) => { clearTimeout(timer); no(e); } });
  ws.send(JSON.stringify({ id, method, params }));
});
async function ev(expr) {
  const r = await cdp("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error("eval failed: " + ((r.exceptionDetails.exception && r.exceptionDetails.exception.description) || "").slice(0, 300) + " :: " + expr.slice(0, 80));
  return r.result.value;
}

const VIEWS = SHOT_VIEWS;
let lastView = null; // [view, dpr] the browser was last set to: shoot() reads it through sameWindow
// batch 308: prefers-reduced-motion as every setView sets it. "reduce" for every scene but x_xp_gain, which sets "no-preference" around
// its one shot through setMotion (a scene calls setView a dozen times, each setting the whole media list again) and sets it back
let motion = "reduce";
async function setView(v, dpr) {
  const [, w, h, mobile, scheme] = v;
  lastView = [v, dpr];
  await cdp("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: dpr, mobile });
  await cdp("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: scheme }, { name: "prefers-reduced-motion", value: motion }] });
}
async function setMotion(value) {
  motion = value;
  if (lastView) await setView(...lastView);
}
// The page keeps working after a resize (fit.js measures, kiln folds): take nothing until four readings in a row agree and the new width has landed.
async function stable(width, max = 3000) {
  await sleep(120);
  const t0 = Date.now();
  let last = null, same = 0;
  while (Date.now() - t0 < max) {
    const s = await ev(STABLE_SIG).catch(() => null);
    if (s !== null && s === last) same++; else { same = 1; last = s; }
    if (same >= 4 && s !== null && landed(s, width)) return true;
    await sleep(100);
  }
  return false;
}
// A page taller than the window should have lost 15px to the scrollbar; when it did not, shrink and come back. A page that clips itself has no scrollbar to lose.
async function fixGutter(v, dpr, facts) {
  const Q = `(() => { const d = document.documentElement, b = document.body; const clip = (e) => /(hidden|clip)/.test(getComputedStyle(e).overflowY); return { sh: d.scrollHeight, ih: innerHeight, sw: d.scrollWidth, clip: clip(d) || clip(b) }; })()`;
  for (let i = 0; i < 3; i++) {
    const m = await ev(Q);
    if (m.clip || m.sh <= m.ih || m.sw !== v[1]) return;
    await setView(VIEWS[0], 1);
    await stable(VIEWS[0][1]);
    await setView(v, dpr);
    await stable(v[1]);
  }
  const m = await ev(Q);
  if (!m.clip && m.sh > m.ih && m.sw === v[1]) facts.gutterOdd = true;
}
const hashes = {};
async function grab(file) {
  const r = await cdp("Page.captureScreenshot", { format: "png", optimizeForSpeed: true });
  const buf = Buffer.from(r.data, "base64");
  hashes[file] = sha(buf);
  writeFileSync(join(SHOTS, file), buf);
}
// Batch 273: Chrome can answer getComputedStyle's margin-left/right: auto with a stale used value. main:zh_share/zh_send at 1280 (and
// any scene with a layer open: body.layer-open is position: fixed): the shell sat at 312.5 px by getBoundingClientRect on both sides while
// getComputedStyle said 0px, the margin of an earlier 375 layout, on about four scenes in ten at random, and a forced layout did not
// change it. Measured on --only accounts,rich,seasonend, three walks each: 0px on 16 of the 36 zh_ windows before, on none of 78 windows after. Lay html and body out
// once a hair narrower (padding-right 0.5px) and once again as they are, so every box under them is laid out anew, then read. Nothing is
// changed for what is read: both style attributes are put back as they were, before the dump.
const RELAYOUT = `(() => { const els = [document.documentElement, document.body].filter(Boolean); const had = els.map((e) => e.getAttribute("style")); for (const e of els) e.style.paddingRight = "0.5px"; void document.documentElement.offsetWidth; els.forEach((e, k) => { if (had[k] === null) e.removeAttribute("style"); else e.setAttribute("style", had[k]); }); void document.documentElement.offsetWidth; return 1; })()`;
async function dumpStyles(id, view, facts) {
  await ev(RELAYOUT);
  const d = await ev(WALK_STYLE_DUMP);
  facts.sty[view] = sha(d.els.map((r) => r.join(" ")).join("\n"));
  writeFileSync(join(STY, `${id}__${view}.json.gz`), gzipSync(JSON.stringify(d)));
}
// SCROLLER (snippets.mjs): what the scrolled pictures scroll
const volatileOn = async (file, facts, dpr) => { const r = await ev(VOLATILE); if (r.length) facts.vol[file] = r.map(([k, a, b, c, d]) => [k, a * dpr, b * dpr, c * dpr, d * dpr]); };
// The chronicle link greys out until the writer is done: give it a moment before the shot. A budget, so a page where it never finishes cannot eat the walk.
let taleBudget = 60000;
async function taleReady() {
  const t0 = Date.now();
  while (taleBudget > 0 && Date.now() - t0 < 5000) {
    const pendingNow = await ev(`!!document.querySelector(".huaben-link[disabled]")`).catch(() => false);
    if (!pendingNow) break;
    await sleep(200);
    taleBudget -= 200;
  }
}
// Batch 277: a picture the page loads late (loading="lazy": main wb_tie, the shop cards' pictures at 375-light __s1 come in only when
// scrolled to) was in on one side and not yet on the other. Before each picture of a window, wait until no <img> inside the window is
// still loading (complete false), checked every 50 ms, at most 3 s a picture and a budget for the walk, like taleReady. A condition, not a
// fixed wait; both sides run this one driver. Out of time: shoot anyway and say so.
// Batch 281: out of time is also kept on the scene, facts.picsLate [window, ms waited, pictures still out] (the scene shoot() is on, sceneFacts),
// so compare.py lists it in info "pictures not in" and gate.py in summary.json and report.txt. Only to be seen: it decides nothing.
let picBudget = 60000;
let sceneFacts = null;
const PICS_OUT = `(() => { const h = innerHeight, w = innerWidth; let n = 0; for (const im of document.images) { if (im.complete) continue; const r = im.getBoundingClientRect(); if (r.width && r.height && r.bottom > 0 && r.top < h && r.right > 0 && r.left < w) n++; } return n; })()`;
async function picturesIn(id, view) {
  const t0 = Date.now();
  for (;;) {
    const n = await ev(PICS_OUT).catch(() => 0);
    if (!n) return;
    if (picBudget <= 0 || Date.now() - t0 >= 3000) {
      log(id, view, "pictures not in", String(n));
      if (sceneFacts) sceneFacts.picsLate = (sceneFacts.picsLate || []).concat([[view, Date.now() - t0, n]]);
      return;
    }
    await sleep(50);
    picBudget -= 50;
  }
}
// Batch 282: the dpr flipped and back does not always draw the page anew. Main wb_tie at 375-light, 4 sides in 58 before: a lazy picture
// that came in after the page last drew everything left the card background and shadow around it 1 level off, and the dpr flip drew that
// same picture again. When a picture came in after the last scheme flip on this page (needsFlush, snippets.mjs), flip the colour scheme
// at this dpr and wait for two frames drawn (FLIPPED), then mark the page; the caller sets the window back and waits for it to settle as
// before. A condition, not a fixed wait; both sides run this one driver. facts.schemeFlip [window, ms, pictures loaded] is only to be
// seen; not drawn (-1) is said and listed in compare info "scheme flip not drawn", it decides nothing.
// Where it is asked (batch 285): shootWindow asks needsFlush on every window that is the same as the one before (sameWindow), on a
// light scene or a dark one, at any dpr, not only a light scene's first window; it flips only when needsFlush says so.
async function schemeFlush(id, v, d, facts) {
  const [loads, flushed] = await ev(IMG_LOADS_READ).catch(() => [null, 0]);
  if (!needsFlush(loads, flushed)) return;
  await setView([...v.slice(0, 4), v[4] === "dark" ? "light" : "dark"], d);
  const ms = await ev(FLIPPED(d));
  await ev(`window.__qaFlushed = performance.now(); 0`);
  facts.schemeFlip = (facts.schemeFlip || []).concat([[v[0], ms, loads.n]]);
  if (ms < 0) log(id, v[0], "scheme flip not drawn (no frames in 1.5s)");
}
// One window of a scene: its pictures (the first, then the scrolled ones) and, at 375-light and 1280, its styles. Returns the layout read before the first picture.
// Batch 277: 1280 dumps its styles on every scene, the light ones too. lcd-off-blend (noise.py) takes a 1280 picture's difference only
// when both sides' styles at that window are shown the same; a light scene with no dump at 1280 could never show it (batch 276: selftest
// card-bg-4 was taken, the card's background changed with nothing to say so). The dump comes after every picture of the window, so no
// picture changes; RELAYOUT runs before it as on every dump.
async function shootWindow(id, v, d, light, facts) {
  // A window the same as the one the scene before left behind (sameWindow; a light scene's first window is the usual case): setting it again
  // repaints nothing, and what is on screen is whatever the clicks redrew piece by piece. The battle card's countdown is rewritten every
  // second over a filtered, half-clear picture, and a piece redrawn alone comes out one level off a whole-page paint, either way at random
  // (batch 254, c round bt_watch_*, main dadian_left). Batch 254 flipped the dpr once first, taking it for a whole-page paint. Batch 282
  // found it is not always one: flipped back to the same dpr, the browser may keep the drawing it had, the bad one too (main wb_tie), so
  // schemeFlush after it flips the colour scheme as well when a picture came in late. Wait for two frames drawn at the flipped dpr, not a
  // fixed time: with the machine busy 50 ms could pass with no frame, and the flip back then repainted nothing (1 in 6).
  if (sameWindow(lastView, v, d)) { await setView(v, d === 1 ? 2 : 1); if ((await ev(FLIPPED(d === 1 ? 2 : 1))) < 0) log(id, v[0], "dpr flip not drawn (no new dpr in 1s or no frames in 1.5s)"); await schemeFlush(id, v, d, facts); }
  await setView(v, d);
  if (!(await stable(v[1]))) facts.unstable = true;
  if (v[1] === 1280) await fixGutter(v, d, facts);
  const first = facts.layout[v[0]] = await ev(LAYOUT);
  const sc = await ev(SCROLLER);
  const maxScreens = v[1] > 1000 ? (light ? 2 : 3) : (light ? 3 : 6);
  if (sc) await ev(`window.__sc.scrollTop = 0; 0`); else await ev(`window.scrollTo(0, 0); 0`);
  await picturesIn(id, v[0]);
  await sleep(60);
  let f = `${id}__${v[0]}.png`;
  await grab(f); facts.shots.push(f); await volatileOn(f, facts, d);
  if (sc) {
    const step = Math.max(200, sc.ch - 90);
    for (let y = step, n = 1; y < sc.sh - sc.ch + step && n < maxScreens; y += step, n++) {
      await ev(`window.__sc.scrollTop = ${Math.min(y, sc.sh - sc.ch)}; 0`);
      await picturesIn(id, v[0]);
      await sleep(70);
      f = `${id}__${v[0]}__s${n}.png`;
      await grab(f); facts.shots.push(f); await volatileOn(f, facts, d);
    }
    await ev(`window.__sc.scrollTop = 0; 0`);
    // scrolling back folds and unfolds things (the kiln): same wait again before reading what the browser worked out
    if (facts.shots.length && facts.shots[facts.shots.length - 1].includes("__s") && !(await stable(v[1]))) facts.unstable = true;
  }
  if (v[0] === "375-light" || v[0] === "1280") await dumpStyles(id, v[0], facts);
  return first;
}
// A light scene's 375-light window, shot again on the same side with no reload, twice: once after a whole-page paint (the dpr flipped and
// back), once 1.1 s later with nothing done (the battle card's countdown rewritten once). Only the hashes are kept, facts.variants[file]:
// compare.py reads them for repaint-variants (noise.py). Batch 260 measured three ways one side draws bt_watch_open/shut with no reload:
// a whole-page paint, the countdown's piece repainted alone (713 px, 1 level), the whole battle card's picture (4448 px, 3 levels);
// the first picture was one of them at random. The pictures themselves are not kept, and nothing else in facts moves.
async function grabHash() {
  const r = await cdp("Page.captureScreenshot", { format: "png", optimizeForSpeed: true });
  return sha(Buffer.from(r.data, "base64"));
}
async function shootVariants(id, v, d, facts) {
  const mine = facts.shots.filter((f) => f === `${id}__${v[0]}.png` || f.startsWith(`${id}__${v[0]}__s`));
  if (!mine.length) return;
  facts.variants = facts.variants || {};
  for (const f of mine) facts.variants[f] = [];
  for (const round of ["repaint", "wait"]) {
    if (round === "repaint") {
      await setView(v, d === 1 ? 2 : 1);
      await ev(FLIPPED(d === 1 ? 2 : 1));
      await setView(v, d);
      await stable(v[1]);
    } else {
      await sleep(1100);
    }
    const sc = await ev(SCROLLER);
    if (sc) await ev(`window.__sc.scrollTop = 0; 0`); else await ev(`window.scrollTo(0, 0); 0`);
    await sleep(60);
    let f = `${id}__${v[0]}.png`;
    if (facts.variants[f]) facts.variants[f].push(await grabHash());
    if (sc) {
      const step = Math.max(200, sc.ch - 90);
      const maxScreens = v[1] > 1000 ? 2 : 3;
      for (let y = step, n = 1; y < sc.sh - sc.ch + step && n < maxScreens; y += step, n++) {
        await ev(`window.__sc.scrollTop = ${Math.min(y, sc.sh - sc.ch)}; 0`);
        await sleep(70);
        f = `${id}__${v[0]}__s${n}.png`;
        if (facts.variants[f]) facts.variants[f].push(await grabHash());
      }
      await ev(`window.__sc.scrollTop = 0; 0`);
    }
  }
  await stable(v[1]);
}
const RESHOOTS = 2;
let sceneN = 0;
// main scenes: dpr 2, more screens, styles on five widths; crawl scenes: dpr 1, fewer
async function shoot(name, { light = false, toast = false, who = null } = {}) {
  sceneN++;
  const id = `${String(sceneN).padStart(3, "0")}_${name}`;
  sceneNow = id;
  await settle();
  await taleReady();
  const toastText = await ev(`(() => { const t = document.querySelector("#toast"); return t && t.classList.contains("show") ? t.innerText : ""; })()`);
  if (!toast) await ev(`(() => { let s = document.getElementById("__qa_notoast"); if (!s) { s = document.createElement("style"); s.id = "__qa_notoast"; s.textContent = "#toast{visibility:hidden!important}"; document.head.appendChild(s); } })()`);
  const facts = { toast: toastText, layout: {}, shots: [], sty: {}, vol: {}, unstable: false };
  sceneFacts = facts;
  const dpr = light ? 1 : 2;
  for (const v of QUICK ? [] : VIEWS) {
    const d = v[1] > 1000 ? 1 : dpr;
    // The scrollbar can come and go on its own while one window is being shot (batch 258: from 039_smith on Chrome kept the 1280 page
    // without its gutter, and it came back at a random scene around 092-094, once between the first picture and the scrolled ones, so
    // sw read before the first picture said both sides agreed). Read the layout again at the end of the window; when sw or cw moved,
    // throw that window's pictures away and shoot it again, at most RESHOOTS times. Still moving: keep the last take and say so.
    for (let take = 0; ; take++) {
      const from = facts.shots.length;
      const first = await shootWindow(id, v, d, light, facts);
      const end = await ev(LAYOUT);
      if (end.sw === first.sw && end.cw === first.cw) break;
      if (take === RESHOOTS) {
        facts.moved = (facts.moved || []).concat(v[0]);
        facts.layoutEnd = { ...(facts.layoutEnd || {}), [v[0]]: end };
        log(id, v[0], "gutter moved while shooting", JSON.stringify([first.sw, first.cw, end.sw, end.cw]));
        break;
      }
      for (const f of facts.shots.splice(from)) { delete facts.vol[f]; delete hashes[f]; rmSync(join(SHOTS, f), { force: true }); }
      log(id, v[0], "gutter moved while shooting, again", JSON.stringify([first.sw, first.cw, end.sw, end.cw]));
    }
    if (light && v[0] === "375-light") await shootVariants(id, v, d, facts); // batch 260: after the window is settled, so a reshoot never has to drop them
  }
  if (!light && !QUICK) {
    for (const v of STYLE_VIEWS) {
      await setView(v, 1);
      if (!(await stable(v[1]))) facts.unstable = true;
      facts.layout[v[0]] = await ev(LAYOUT);
      await dumpStyles(id, v[0], facts);
    }
    facts.canvas = await ev(CANVASES);
  }
  await setView(VIEWS[0], 1);
  if (!(await stable(VIEWS[0][1]))) facts.unstable = true;
  const snap = JSON.parse(await ev(DOM_TEXT));
  facts.domHash = sha(snap.body);
  writeFileSync(join(DOM, `${id}.html`), snap.body);
  writeFileSync(join(DOM, `${id}.attrs.json`), JSON.stringify(snap.html));
  facts.text = (await ev(`(document.getElementById("app") || document.body).innerText`) || "").slice(0, 600);
  facts.acts = await ev(`(() => { ${VISIBLE} const o = new Set(); for (const el of document.querySelectorAll("[data-act]")) { if (vis(el)) o.add(el.dataset.act + (el.dataset.id ? ":" + el.dataset.id : "") + (el.disabled ? "!" : "")); } return [...o]; })()`);
  if (who) {
    const m = await api(who, "/api/main");
    facts.mainHash = sha(m.text || "");
    writeFileSync(join(MAIN, `${id}.json`), m.text || "");
  }
  report.scenes[id] = facts;
  log(id, "shots", facts.shots.length, facts.unstable ? "UNSTABLE" : "", facts.gutterOdd ? "GUTTER" : "", JSON.stringify(Object.values(facts.layout).map((l) => l.cw)), "text", JSON.stringify(facts.text.slice(0, 30)));
  return facts;
}
async function settle(extra = 220) {
  for (let i = 0; i < 80; i++) {
    const n = await ev(`window.__inflight || 0`).catch(() => 0);
    if (!n) { await sleep(90); const m = await ev(`window.__inflight || 0`).catch(() => 0); if (!m) break; }
    await sleep(80);
  }
  await ev(`document.fonts ? document.fonts.ready.then(() => 1) : 1`).catch(() => 0);
  await sleep(extra);
}
async function takeCov() {
  try {
    const r = await cdp("Profiler.takePreciseCoverage");
    for (const s of r.result) {
      if (!s.url.includes("/static/")) continue;
      const k = s.url.replace(/^.*\/static\//, "").replace(/\?.*$/, "");
      const c = cov[k] || (cov[k] = {});
      for (const f of s.functions) { if (!f.functionName) continue; const hit = f.ranges.some((x) => x.count > 0); c[f.functionName] = c[f.functionName] || hit; }
    }
  } catch (e) { /* no profiler */ }
}
// Batch 301: the gear pictures (web/gear.js gearImg) are drawn only once the page has tried the file in the background (gearArt: new Image,
// onload marks GEAR_ART[src] true) and drawn again after that; the first drawing of a picture it has not tried is the plain dot. Whether a
// poll or a second render came between the try and the picture was chance: extra 032_br_done drew mat-gang_2 as a picture on one side and a
// dot on the other, A against A (the brewed material is drawn for the first time right then). Each load() now marks every gear picture this
// side's own copy has (web/img/gear, read once from its server) as tried, before anything is clicked; a file the copy lacks is left to the
// page's own try, which fails, the dot as before. When the first drawing had already asked for one of them, the page is drawn once more
// (render(), right after the load, before story cards and clicks: what the page's own next poll would draw). The page itself is unchanged.
let gearFiles = null;
const GEAR_SEED = (files) => `(() => { if (typeof GEAR_ART !== "object" || !GEAR_ART || typeof S === "undefined" || S.stage !== "game") return -1; let asked = 0;
  for (const f of ${JSON.stringify(files)}) { const src = "/static/img/gear/" + encodeURIComponent(f); if (src in GEAR_ART && GEAR_ART[src] !== true) asked++; GEAR_ART[src] = true; }
  if (asked && typeof render === "function") render(); return asked; })()`;
async function gearSeed() {
  if (gearFiles === null) {
    gearFiles = (await py("import pathlib, tianxia\nd = pathlib.Path(tianxia.__file__).resolve().parent.parent / 'web' / 'img' / 'gear'\nout = sorted(p.name for p in d.glob('*.webp'))")) || [];
    log("gear pictures", gearFiles.length);
  }
  if (!gearFiles.length) return;
  const asked = await ev(GEAR_SEED(gearFiles)).catch(() => -1);
  if (asked > 0) await settle(120);
}
// Batch 302: the experience bar (web/jianghu.js jhXpHtml, #388). When the page sees the experience go up between two drawings of the status
// line it keeps S.jhXpFx {at, gain, up, from} and, while Date.now() - at < JH_XP_MS, draws the bar with "grow", --w0, --xd and the "+N"
// span. Under the walk Date.now() is the frozen clock (snippets.mjs freeze), so once set it stays for the whole page (--xd:-0ms on every
// drawing until the next navigation), and whether it is set at all hangs on whether this page happened to draw the lower number first (a
// poll or an event landing before or after a click, an api() call from the flow while the page is open). The pictures do not care (reduced
// motion: no animation, the span display:none); the DOM and the styles do. Every document gets, before any of its own scripts, an accessor
// on Object.prototype: reading jhXpFx gives null, writing it keeps nothing (a setter, so the strict-mode write does not throw). S is a
// top-level const (web/state.js), not on window, and has no own jhXpFx, so the page always draws the bar at rest: --w only, the width
// still compared. Not enumerable: for-in, Object.keys, Object.assign and JSON never see it. The cost: the walk never sees the "+N" or
// the bar growing. After every load() XP_PROBE asks the live page whether it still holds: the accessor on Object.prototype, S without an
// own jhXpFx (that would win over it; web/state.js growing one), S.jhXpFx reading null. If not, a "FLOW xp-at-rest" line (once a walk):
// compare.py takes FLOW lines as the tool, so the walk is exit 2, not quietly green on both sides (batch 302 fix; tests/web/test_webqa.py
// runs this probe on the real web/state.js).
const XP_AT_REST = `(() => { try { Object.defineProperty(Object.prototype, "jhXpFx", { get() { return null; }, set(v) { /* batch 302: kept at rest */ }, configurable: true, enumerable: false }); } catch (e) { /* about:blank */ } })();`;
const XP_PROBE = `(() => { if (typeof S !== "object" || !S) return ""; const d = Object.getOwnPropertyDescriptor(Object.prototype, "jhXpFx"); if (!d || typeof d.get !== "function" || typeof d.set !== "function") return "no jhXpFx accessor on Object.prototype"; if (Object.prototype.hasOwnProperty.call(S, "jhXpFx")) return "S has its own jhXpFx"; if (S.jhXpFx !== null) return "S.jhXpFx does not read null"; return ""; })()`;
let xpBroke = false;
// Batch 308: x_xp_gain (flows/x.mjs) is the one scene that shows the "+N". XP_LIVE takes the accessor off on this document only (the next
// document gets it back from addScriptToEvaluateOnNewDocument) and answers whether S now reads jhXpFx through nothing ("jhXpFx" in S
// false). xpRest() puts it back on this document: S's own jhXpFx (grown by the page's write while the accessor was off) is deleted first,
// else XP_PROBE says "S has its own jhXpFx", then XP_AT_REST runs again and XP_PROBE is asked.
const XP_LIVE = `(() => { if (typeof S !== "object" || !S) return false; delete Object.prototype.jhXpFx; return !("jhXpFx" in S); })()`;
const XP_DROP_OWN = `(() => { if (typeof S === "object" && S) delete S.jhXpFx; return 1; })()`;
async function xpLive() { return (await ev(XP_LIVE).catch(() => false)) === true; }
async function xpRest() {
  await ev(XP_DROP_OWN).catch(() => 0);
  await ev(XP_AT_REST).catch(() => 0);
  const xpWhy = await ev(XP_PROBE).catch(() => "");
  if (xpWhy && !xpBroke) { xpBroke = true; log("xp-at-rest", xpWhy, "xpRest"); report.steps.push(`FLOW xp-at-rest ${sceneNow} xpRest: ${xpWhy}; the bar is not kept at rest`); }
  return !xpWhy;
}
// Batch 307: the council of war (junyi package) and the call letter come by the timetable, so serve.py turns both off in memory in
// every round but jy and leaves them as the profile has them in jy. Two probes, each a FLOW line once a walk (compare.py: the tool,
// exit 2), so a round that was not turned off (or a jy round with the council off in this copy's profile) is not quietly green on
// both sides: JY_SERVER_PROBE asks the live server once before the first flow (a copy without Config.junyi answers has false and
// nothing is written); JY_PAGE_PROBE asks the live page after every load() (right after XP_PROBE) whether S.main carries a council card.
const JY_SERVER_PROBE = `_jy = getattr(content.config, "junyi", None)
_jl = getattr(content.config, "figure_life", None)
out = {"has": _jy is not None and hasattr(_jy, "enabled"), "enabled": bool(getattr(_jy, "enabled", False)), "call_days": float(getattr(_jl, "world_now_call_days", 0) or 0)}`;
const JY_PAGE_PROBE = `(() => (typeof S === "object" && S && S.main && S.main.junyi && S.main.junyi.card) ? String(S.main.junyi.card.id || "card") : "")()`;
let jyBroke = false;
function jyFlow(kind, why) {
  if (jyBroke) return;
  jyBroke = true;
  log(kind, why);
  report.steps.push(`FLOW ${kind} ${sceneNow}: ${why}`);
}
async function load(path = "/", { keepCards = false } = {}) {
  await takeCov();
  await cdp("Page.navigate", { url: PAGE + path });
  for (let i = 0; i < 48; i++) {
    await sleep(250);
    const ok = await ev(`document.readyState === "complete" && typeof S !== "undefined" && (S.stage !== "game" || !!S.main)`).catch(() => false);
    if (ok) break;
    if (i === 47) { log("page did not settle", path); report.steps.push(`${sceneNow} page did not settle ${path}`); }
  }
  await settle(350);
  const xpWhy = await ev(XP_PROBE).catch(() => "");
  if (xpWhy && !xpBroke) { xpBroke = true; log("xp-at-rest", xpWhy, path); report.steps.push(`FLOW xp-at-rest ${sceneNow} ${path}: ${xpWhy}; the bar is not kept at rest`); }
  const jyCard = ROUND === "jy" ? "" : await ev(JY_PAGE_PROBE).catch(() => "");
  if (jyCard) jyFlow("junyi-off", `the page at ${path} carries a council card (${jyCard}) outside the jy round; serve.py did not turn junyi off`);
  await gearSeed();
  for (let i = 0; i < 6 && !keepCards; i++) {
    const r = await ev(`(() => { const el = document.querySelector('[data-act="story-ok"]'); if (!el || el.disabled) return ""; el.click(); return "ok"; })()`);
    if (r !== "ok") break;
    report.steps.push(`${sceneNow} story-ok dismissed`);
    await settle(260);
  }
  // The daily check-in sheet opens after the story cards. Left open it locks the page and covers the lower half of a 375 shot (42cf09f90, 299 of 522 snapshots in wave E).
  if (!keepCards && await ev(`(() => { const el = document.querySelector('.ck-pop-ok'); if (!el || el.disabled) return ""; el.click(); return "ok"; })()`) === "ok") {
    report.steps.push(`${sceneNow} check-in sheet dismissed`);
    await settle(260);
  }
}
async function asPlayer(who) {
  await cdp("Network.setCookie", { name: "tx_session", value: jars[who], url: PAGE + "/", httpOnly: true, sameSite: "Lax" });
  await load();
}
async function dropCookie() { await cdp("Network.deleteCookies", { name: "tx_session", url: PAGE + "/" }); }

// ---- clicking ----
const VISIBLE = `const vis = (el) => { const r = el.getBoundingClientRect(); if (!r.width || !r.height) return false; const cs = getComputedStyle(el); return cs.visibility !== "hidden" && cs.display !== "none"; };`;
const RESEED = `if (window.__qaReseed) window.__qaReseed();`;
async function click(sel, opts = {}) {
  const out = await ev(`(() => { ${VISIBLE} const all = [...document.querySelectorAll(${JSON.stringify(sel)})]; const el = all.find(vis); if (!el) return all.length ? "hidden" : "missing"; if (el.disabled) return "disabled"; ${RESEED} if (el.click) el.click(); else el.dispatchEvent(new MouseEvent("click", { bubbles: true })); return "ok"; })()`);
  report.steps.push(`${sceneNow} click ${sel} -> ${out}`);
  if (out === "ok") await settle(opts.wait || 260);
  return out;
}
async function step(sel, name, opts = {}) { // click and shoot when it was there
  const r = await click(sel, opts);
  if (r === "ok" && name) await shoot(name, opts);
  else if (r !== "ok") log("skip", sel, r);
  return r;
}
const KEYS = (acts) => `(() => { ${VISIBLE} const acts = new Set(${JSON.stringify(acts)}); const seen = new Set(); const out = [];
  const root = document.querySelector(".shop-layer") || document; for (const el of root.querySelectorAll("[data-act]")) { const a = el.dataset.act; if (!acts.has(a) || !vis(el) || el.disabled) continue; const ds = JSON.stringify(el.dataset); const key = ds + "|" + (el.innerText || "").trim().slice(0, 16); if (seen.has(key)) continue; seen.add(key); out.push({ key, act: a }); } return out; })()`;
const clickKey = (key) => ev(`(() => { ${VISIBLE} for (const el of document.querySelectorAll("[data-act]")) { if (!vis(el) || el.disabled) continue; const ds = JSON.stringify(el.dataset); if (ds + "|" + (el.innerText || "").trim().slice(0, 16) === ${JSON.stringify(key)}) { ${RESEED} if (el.click) el.click(); else el.dispatchEvent(new MouseEvent("click", { bubbles: true })); return "ok"; } } return "missing"; })()`);
function capPerAct(list, cap) { const n = {}; return list.filter((k) => { n[k.act] = (n[k.act] || 0) + 1; return n[k.act] <= cap; }); }
async function crawl(prefix, enter, acts, { depth = 1, cap = 4, total = 40, who = null } = {}) {
  if (process.env.QA_FAST) total = Math.min(total, Number(process.env.QA_FAST));
  if (total <= 0) return;
  await enter();
  const base = await ev(KEYS(acts));
  const seen = new Set(base.map((k) => k.key));
  const queue = capPerAct(base, cap).map((k) => [k]);
  report.steps.push(`${prefix} crawl: ${base.length} keys`);
  let n = 0;
  while (queue.length && n < total) {
    const path = queue.shift();
    await enter();
    let ok = true;
    for (const s of path) {
      const r = await clickKey(s.key);
      if (r !== "ok") { ok = false; report.steps.push(`${prefix} ${s.key.slice(0, 60)} -> ${r}`); break; }
      await settle(240);
    }
    if (!ok) continue;
    n++;
    const f = await shoot(`${prefix}_c${String(n).padStart(2, "0")}_${path.map((s) => s.act).join("+")}`, { light: true, who });
    f.path = path.map((s) => s.key.slice(0, 140));
    if (path.length < depth) {
      const more = (await ev(KEYS(acts))).filter((k) => !seen.has(k.key));
      more.forEach((k) => seen.add(k.key));
      capPerAct(more, cap).forEach((k) => queue.push([...path, k]));
    }
  }
  if (queue.length) report.steps.push(`${prefix} crawl stopped with ${queue.length} left`);
}

async function loadRaw(path) {
  await takeCov();
  await cdp("Page.navigate", { url: PAGE + path });
  await sleep(1500);
  await settle(300);
}
async function drawOn(sel) { // one stroke with the mouse
  await ev(`document.querySelector(${JSON.stringify(sel)}).scrollIntoView({ block: "center" }); 0`);
  await sleep(120);
  const r = await ev(`(() => { const r = document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; })()`);
  const at = (t) => ({ x: r.x + r.w * (0.2 + 0.6 * t), y: r.y + r.h * (0.3 + 0.4 * Math.sin(t * 6)) });
  await cdp("Input.dispatchMouseEvent", { type: "mousePressed", button: "left", clickCount: 1, buttons: 1, ...at(0) });
  for (let i = 1; i <= 24; i++) await cdp("Input.dispatchMouseEvent", { type: "mouseMoved", button: "left", buttons: 1, ...at(i / 24) });
  await cdp("Input.dispatchMouseEvent", { type: "mouseReleased", button: "left", clickCount: 1, buttons: 0, ...at(1) });
  await sleep(200);
}
async function shootRaw(name) { // a page that is not the game: no #app, no S
  sceneN++;
  const id = `${String(sceneN).padStart(3, "0")}_${name}`;
  sceneNow = id;
  const facts = { layout: {}, shots: [], sty: {}, vol: {}, unstable: false };
  for (const v of QUICK ? [] : VIEWS) {
    await setView(v, v[1] > 1000 ? 1 : 2);
    if (!(await stable(v[1]))) facts.unstable = true;
    facts.layout[v[0]] = await ev(`(() => { const d = document.documentElement; return { sw: d.scrollWidth, cw: d.clientWidth, sh: d.scrollHeight }; })()`);
    const f = `${id}__${v[0]}.png`;
    await grab(f); facts.shots.push(f);
  }
  await setView(VIEWS[0], 1);
  const html = await ev(`document.documentElement.outerHTML`);
  facts.domHash = sha(html);
  writeFileSync(join(DOM, `${id}.html`), html);
  facts.text = (await ev(`document.body.innerText`) || "").slice(0, 600);
  report.scenes[id] = facts;
  log(id, "raw shots", facts.shots.length, JSON.stringify(facts.text.slice(0, 40)));
}

// ---- what wave C learned the hard way, as tools ----
// An open page polls and plays the overlay away: leave before changing the world under it.
async function leave() { await cdp("Page.navigate", { url: "about:blank" }); await sleep(150); }
// The letter card covers the week strip: to look at the strip, decline the letters first.
async function declineLetters(who) {
  await click('[data-act="letter-open"]');
  await click('[data-act="letter-read"]');
  await click('[data-act="push-no"]');
  for (let i = 0; i < 5; i++) {
    const m = await api(who, "/api/main");
    const l = m.json && m.json.letter;
    if (!l) break;
    await api(who, "/api/do/letter_decline", { id: l.id });
    await api(who, "/api/do/letter_read", { id: l.id });
  }
  await load("/");
}
// Changing the window size redraws and clears inputs: fill right before sending.
async function fillAndSend(sel, text) {
  return ev(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (!e) return "missing"; e.value = ${JSON.stringify(text)}; e.dispatchEvent(new Event("input", { bubbles: true })); ${RESEED} const f = e.closest("form"); if (f) { f.requestSubmit(); return "sent"; } return "no form"; })()`);
}
// A letter of war sent while the world clock is still 0 falls through: move the clock first.
async function ffBeforeSiege() {
  await py("CLOCK['now'] += 3600; out = 1");
  await api("admin", "/api/do/fast_forward", { hours: 2 });
}
// batch 236: the support desk wants a password login made within staff_hours (identity_base.staff_session_ok); the flow moves the
// clock, so log that player in again right before the desk. The password stays in here.
async function relogin(who) {
  const row = ACCOUNTS.find((a) => a[0] === who);
  return row ? (await api(who, "/api/login", { login: row[1], password: PW })).status : 0;
}
const ctx = { PAGE, shootRaw, relogin, loadRaw, drawOn, api, account, py, ev, cdp, load, asPlayer, dropCookie, shoot, step, click, crawl, settle, sleep, log, report, jars, setView, VIEWS, stable, leave, declineLetters, fillAndSend, ffBeforeSiege, xpLive, xpRest, setMotion, tab: async (t) => { await click(`.tabs [data-act="tab"][data-tab="${t}"]`); await settle(t === "map" ? 1800 : 300); } };
let fatal = null;
try {
  await connect();
  for (const d of ["Page", "Runtime", "Log", "Network", "Profiler"]) await cdp(`${d}.enable`);
  await cdp("Profiler.startPreciseCoverage", { callCount: false, detailed: false });
  await cdp("Fetch.enable", { patterns: [{ urlPattern: "*fonts.googleapis.com*" }, { urlPattern: "*fonts.gstatic.com*" }, { urlPattern: "*xsolla.com*" }] }); // batch 297: the last one fails
  await cdp("Page.addScriptToEvaluateOnNewDocument", { source: freeze({ mask: !process.env.QA_NO_MASK }) });
  await cdp("Page.addScriptToEvaluateOnNewDocument", { source: IMG_LOADS_WATCH }); // batch 282: what schemeFlush asks
  await cdp("Page.addScriptToEvaluateOnNewDocument", { source: XP_AT_REST }); // batch 302: the experience bar at rest
  await setView(VIEWS[0], 1);
  if (process.env.QA_RESUME) {
    for (const [w, l] of ACCOUNTS) await api(w, "/api/login", { login: l, password: PW });
    await asPlayer("p1");
  }
  const jyServer = await py(JY_SERVER_PROBE).catch(() => null); // batch 307
  if (jyServer && ROUND !== "jy" && (jyServer.enabled || jyServer.call_days > 0)) jyFlow("junyi-off", `the server has junyi.enabled ${jyServer.enabled} and world_now_call_days ${jyServer.call_days} outside the jy round; serve.py did not turn them off`);
  if (jyServer && ROUND === "jy" && jyServer.has && !jyServer.enabled) jyFlow("junyi-on", "the jy round's server has junyi.enabled off in this copy's profile: no council to walk");
  for (const [name, fn] of flows) {
    if (ONLY.length && !ONLY.includes(name)) continue;
    log("== flow", name);
    sceneNow = `flow:${name}`;
    try { await fn(ctx); } catch (e) { if (dead) throw dead; report.steps.push(`FLOW ${name} threw: ${e && e.stack || e}`); log("FLOW THREW", name, String(e && e.stack || e).slice(0, 600)); }
  }
  // what the browser parsed, every stylesheet rule
  if (jars.p1) await asPlayer("p1"); else await load("/");
  writeFileSync(join(OUT, "cssrules.json"), JSON.stringify(await ev(CSS_RULES)));
  await takeCov();
} catch (e) {
  fatal = String(e && e.stack || e);
  report.fatal = fatal;
  log("FATAL", fatal);
} finally {
  report.hashes = hashes;
  writeFileSync(join(OUT, "report.json"), JSON.stringify(report, null, 1));
  writeFileSync(join(OUT, "coverage.json"), JSON.stringify(cov));
  log("scenes", Object.keys(report.scenes).length, "console", report.console.length, "exceptions", report.exceptions.length, "http4xx5xx", report.http.length, "failed", report.failed.length);
  try { ws.close(); } catch (e) { /* closing */ }
  chrome.kill();
  await sleep(1500);
  try { rmSync(PROFILE, { recursive: true, force: true, maxRetries: 5, retryDelay: 500 }); } catch (e) { log("profile left", String(e)); }
  process.exit(fatal ? 2 : 0);
}
