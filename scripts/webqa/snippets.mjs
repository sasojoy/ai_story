// Page-side snippets shared by driver.mjs (the walk) and replay.mjs (the corpus replay).
// Everything here runs the same on both sides; a difference in the output is a difference in the page.

export const CLOCK_MS = 1793937600 * 1000;

// name, width, height, mobile, colour scheme
export const SHOT_VIEWS = [["375-light", 375, 812, true, "light"], ["375-dark", 375, 812, true, "dark"], ["1280", 1280, 800, false, "light"]];
// the breakpoints the stylesheets ask about: min-width 641px and 900px. Styles only in the walk, pixels come from the replay.
export const STYLE_VIEWS = [["640", 640, 812, false, "light"], ["641", 641, 812, false, "light"], ["900", 900, 812, false, "light"]];
export const ALL_VIEWS = [...SHOT_VIEWS, ...STYLE_VIEWS];

// Randomness from the source: Math.random and crypto.getRandomValues share one seeded stream, __qaReseed() restarts it.
// The canvas loops eat from the stream every frame, so clicks reseed right before the handler runs.
// mask: canvases go transparent (opacity, not visibility: a stroke on #sense-canvas still has to hit it). The map ground stays.
export const freeze = ({ mask = true, still = true } = {}) => `(() => { const SEED = 20261106; let sd = SEED; const rnd = () => { sd |= 0; sd = (sd + 0x6d2b79f5) | 0; let x = Math.imul(sd ^ (sd >>> 15), 1 | sd); x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x; return ((x ^ (x >>> 14)) >>> 0) / 4294967296; };
  Math.random = rnd; window.__qaReseed = () => { sd = SEED; };
  if (window.Crypto && Crypto.prototype.getRandomValues) { Crypto.prototype.getRandomValues = function (a) { for (let i = 0; i < a.length; i++) a[i] = Math.floor(rnd() * 4294967296); return a; }; }
  const T = ${CLOCK_MS}; const R = Date; class D extends R { constructor(...a) { a.length ? super(...a) : super(T); } static now() { return T; } } window.Date = D;
  let hold = true; try { hold = !sessionStorage.getItem("__qa_nohold"); } catch (e) { /* about:blank */ } window.__qaHold = hold; const ST0 = window.setTimeout; window.setTimeout = function (f, ms, ...r) { if (window.__qaHold && (ms === 4200 || ms === 6000)) return 0; return ST0.call(window, f, ms, ...r); };
  window.__inflight = 0; const F = window.fetch; window.fetch = function (...a) { window.__inflight++; return F.apply(this, a).finally(() => { window.__inflight--; }); };
  const add = () => { const s = document.createElement("style"); s.id = "__qa_freeze"; s.textContent = "${still ? "*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important}" : ""}${mask ? "canvas:not(.mv-ground){opacity:0!important}" : ""}"; (document.head || document.documentElement).appendChild(s); };
  if (document.documentElement) add(); else document.addEventListener("readystatechange", add, { once: true }); })();`;

// the layout's signature: size of the page, where the shell sits, a hash of every class on the page. innerWidth tells whether the new width has landed at all.
export const STABLE_SIG = `(() => { const d = document.documentElement; const s = document.querySelector(".shell"); const r = s ? s.getBoundingClientRect() : null; let x = 2166136261; for (const e of document.querySelectorAll("*")) { const c = e.getAttribute("class") || ""; for (let i = 0; i < c.length; i++) { x ^= c.charCodeAt(i); x = Math.imul(x, 16777619); } x ^= 124; x = Math.imul(x, 16777619); } return innerWidth + "|" + d.scrollHeight + "|" + d.scrollWidth + "|" + (r ? [r.left, r.top, r.width, r.height].join() : "") + "|" + (x >>> 0); })()`;

// Has the new width landed? A phone's layout viewport widens to fit what overflows (the open move card at 375 measures 383, on both sides, with nothing moving):
// that counts. Only near a phone width, and every window the walk comes from is 640 or wider, so an old width cannot pass for it.
export const landed = (sig, width) => { const [w, , sw] = sig.split("|").map(Number); return w === width || (width <= 480 && w > width && w === sw && w - width < 100); };

// Is this window the one already set (prev: [view, dpr] from the last setView, or null)? Then setting it again repaints nothing (batch 254).
// ...and the flip has been drawn: the page reports the new dpr and two frames have gone by. -1 when the new dpr never showed within a second,
// or the two frames did not come within 1.5 s (batch 258: it used to wait for the frames anyway after the second and say it was drawn).
export const FLIPPED = (dpr) => `new Promise((r) => { const t0 = performance.now(); setTimeout(() => r(-1), 1500); const two = () => requestAnimationFrame(() => requestAnimationFrame(() => r(Math.round(performance.now() - t0))));
  const go = () => (devicePixelRatio === ${dpr} ? two() : performance.now() - t0 > 1000 ? r(-1) : requestAnimationFrame(go)); go(); })`;
export const sameWindow = (prev, v, dpr) => !!prev && prev[1] === dpr && prev[0].length === v.length && prev[0].every((x, i) => x === v[i]);

// Batch 282: a picture that came in after the page last drew everything anew. Main wb_tie at 375-light, about 1 side in 15: the shop cards'
// lazy pictures were all in (complete, naturalWidth, currentSrc, two seconds before the shot), and still the band of card background and
// shadow above and below each picture came out 1 level off, in fixed shapes, and the dpr flipped and back drew the same wrong picture
// again (5 of 5). Flipping the colour scheme and back drew the right one every time. The driver only: every <img> load (capture, so the
// load that does not bubble is seen) counts once in window.__qaImgLoads {n, t: performance.now()}. On the document, not the window: a
// load event's path stops at the document (the first walk with it on window counted none). The driver marks window.__qaFlushed
// (performance.now()) after a scheme flip; a navigation starts both again (a new page, a new clock). Nothing on the page reads them.
// What it cannot see (batch 285): an <img> inside a shadow root (its load stops at the shadow root), CSS background pictures, SVG <image>,
// a new Image() never put in the page, and anything inside an iframe. Those never count, so they never ask for a flip: the old behaviour.
export const IMG_LOADS_WATCH = `(() => { window.__qaImgLoads = { n: 0, t: 0 }; document.addEventListener("load",(e) => { const t = e && e.target; if (t && t.tagName === "IMG") { window.__qaImgLoads.n++; window.__qaImgLoads.t = performance.now(); } }, true); })();`;
export const IMG_LOADS_READ = `[window.__qaImgLoads || null, window.__qaFlushed || 0]`;
// Did a picture come in after the last scheme flip (or, never flipped on this page, at all)? loads: window.__qaImgLoads or null.
export const needsFlush = (loads, flushed) => !!loads && loads.n > 0 && loads.t > (flushed || 0);

// every element under body plus ::before and ::after that exist: property text deduplicated by hash inside one scene.
// The walk leaves #toast out: it drops its class 3.2 s after showing, on the wall clock, so it flips from side to side (wave D, 002_opening_event and 170_cr_pick2 at 640).
// The replay keeps it: there both sides get the same snapshot, and that is where a change to the toast's own styles shows.
const styleDump = (skipToast) => `(() => { const props = [...getComputedStyle(document.body)].filter((p) => !p.startsWith("--")); const host = location.host; const dict = {}; const els = [];
  const fnv = (s, x) => { for (let i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 16777619); } return (x >>> 0).toString(36); };
  const put = (cs) => { const vals = []; for (const p of props) vals.push(cs.getPropertyValue(p)); const t = vals.join("\\u0001").split(host).join("HOST").replace(/\\?v=[0-9a-zA-Z_-]+/g, "?v=X"); const k = fnv(t, 2166136261) + fnv(t, 33554467); dict[k] = t; return k; };
  for (const el of document.querySelectorAll("body, body *")) { if (/^(SCRIPT|STYLE|LINK)$/.test(el.tagName)${skipToast ? ` || el.id === "toast"` : ""}) continue; const cls = el.getAttribute("class") || ""; const row = [el.tagName + "." + cls.slice(0, 40), put(getComputedStyle(el))]; for (const ps of ["::before", "::after"]) { const c = getComputedStyle(el, ps); if (c.content !== "none" && c.content !== "normal") row.push(ps, put(c)); } els.push(row); }
  return { props, els, dict }; })()`;
export const STYLE_DUMP = styleDump(false);
export const WALK_STYLE_DUMP = styleDump(true);

export const LAYOUT = `(() => { const d = document.documentElement; const over = [...document.querySelectorAll("#app *")].filter((e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > innerWidth + 1 && getComputedStyle(e).position !== "fixed"; }).length; return { sw: d.scrollWidth, cw: d.clientWidth, sh: d.scrollHeight, past: over }; })()`;
// What the scrolled pictures scroll (driver.mjs shootWindow, shootVariants; moved here from driver.mjs in batch 262 so it can be tested).
// Batch 262 first: a layer hung outside #app (a card put on body, like the strange tales' meeting card), fixed, scrolling itself, taller
// inside than its box, that is on top where its middle is (elementFromPoint lands in it); several: the last in DOM order. Not by name.
// None: the biggest thing on screen that scrolls (the page itself, or a layer over it), the same words as before batch 262.
export const SCROLLER = `(() => { window.__sc = null;
  const outside = []; for (const el of document.querySelectorAll("body *")) { if (el.closest("#app")) continue; if (el.scrollHeight <= el.clientHeight + 2) continue; const cs = getComputedStyle(el); if (cs.position !== "fixed" || !/(auto|scroll)/.test(cs.overflowY) || cs.visibility === "hidden") continue; const r = el.getBoundingClientRect(); if (!r.width || !r.height || r.bottom < 0 || r.top > innerHeight) continue; const hit = document.elementFromPoint(r.left + r.width / 2, Math.max(r.top, 0) + Math.min(r.height, innerHeight) / 2); if (!hit || !(el === hit || el.contains(hit))) continue; outside.push(el); }
  if (outside.length) { const s = window.__sc = outside[outside.length - 1]; return { sh: s.scrollHeight, ch: s.clientHeight, root: false }; }
  let best = 0; const root = document.scrollingElement;
  const cand = [root, ...document.querySelectorAll("#app *")];
  for (const el of cand) { if (el.scrollHeight <= el.clientHeight + 2) continue; if (el !== root) { const cs = getComputedStyle(el); if (!/(auto|scroll)/.test(cs.overflowY) || cs.visibility === "hidden") continue; const r = el.getBoundingClientRect(); if (!r.width || !r.height || r.bottom < 0 || r.top > innerHeight) continue; const hit = document.elementFromPoint(r.left + r.width / 2, Math.max(r.top, 0) + Math.min(r.height, innerHeight) / 2); if (!hit || !(el === hit || el.contains(hit))) continue; }
    const area = el === root ? innerWidth * innerHeight * 0.5 : el.clientWidth * el.clientHeight; if (area > best) { best = area; window.__sc = el; } }
  const s = window.__sc; return s ? { sh: s.scrollHeight, ch: s.clientHeight, root: s === root } : null; })()`;

// the things that are allowed to change by themselves: the share row (a fresh code), the chronicle link (written when the writer gets to it). Rects on screen.
export const VOLATILE = `(() => { const out = []; const add = (kind, sel) => { for (const e of document.querySelectorAll(sel)) { const r = e.getBoundingClientRect(); if (r.width && r.height) out.push([kind, Math.floor(r.left), Math.floor(r.top), Math.ceil(r.right), Math.ceil(r.bottom)]); } }; add("share", ".zh-url"); add("tale", ".huaben-link"); return out; })()`;

// information only: does each canvas have anything on it
export const CANVASES = `(() => { const out = []; for (const c of document.querySelectorAll("canvas")) { let on = null; try { const o = document.createElement("canvas"); o.width = o.height = 16; const x = o.getContext("2d"); x.drawImage(c, 0, 0, 16, 16); on = x.getImageData(0, 0, 16, 16).data.some((v, i) => i % 4 === 3 && v > 0); } catch (e) { on = null; } out.push([c.id || c.className || "canvas", on]); } return out; })()`;

export const DOM_TEXT = `(() => { const c = document.body.cloneNode(true); c.querySelectorAll("script").forEach((x) => x.remove()); const attrs = {}; for (const a of document.documentElement.attributes) attrs[a.name] = a.value; return JSON.stringify({ html: attrs, body: c.outerHTML }); })()`;

// batch 110: each rule with the sheet it came from ("identity.css" for /static/identity.css?v=…; "" for anything not under /static/), so gate.py --new can set a new package's own sheet apart
export const CSS_RULES = `(() => { const out = []; for (const s of document.styleSheets) { if (s.ownerNode && /__qa_/.test(s.ownerNode.id || "")) continue; let r; try { r = s.cssRules; } catch (e) { continue; } const h = s.href || ""; const i = h.indexOf("/static/"); const name = i < 0 ? "" : h.slice(i + 8).split(/[?#]/)[0]; for (const x of r) out.push([name, x.cssText]); } return out; })()`;
