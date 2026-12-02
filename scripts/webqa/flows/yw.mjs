// Batch 256: the strange tales (yiwen package). Only this round's server turns them on (serve.py, QA_ROUND == "yw"; both rolls always hit),
// so a new character meets one on the first trip out in the 潁川 wilds (batch 256 measured: the town, the roads, the fords, the temple and
// the academy put an event or an insight first; the wilds do not). The model is the dead port: the storyteller fails twice and the stand-in
// lines are stored, so the pages are fixed. What the walk shoots, in order:
//   yw_out    the meeting card open; put away over the trip's card, on the 江湖 page and the hero page (the strip); back from the
//             strip (batch 272: no longer from the menu and the rules: see the end of yw_out);
//   yw_walk   自己說 with words typed and not sent, one the word list refuses, the 等說書人 page (held, see below), the first act,
//             自己說 held again and 停 on its waiting page, the second act it wrote, the line serve.py screens bad (once, then until
//             the box is spent), the third act with the closing card, its map of the paths (batch 288; one path) and back to the
//             card, back to the game;
//   yw_trail  the second account meets the same tale (a walked one: replayed; since #354 its 自己說 box is open, as everywhere
//             nobody has walked on and nothing is closed to it), its first act, put away;
//   branches  (batch 288, #354's paths) the second account opens a path of its own under the first act, puts it away, meets the
//             tale again and stands where its own path splits off: the signs it may not open fold into one row (「你開過了」);
//             walks its path to the end, the map with two paths; a third account opens one more path at the root, so the fourth
//             finds the root full (「開滿」). serve.py sets branch_cap 2 in this round only: five people for one full tale is too long;
//   seek      (batch 288) the first account buys a 尋異符 in the 萬寶閣 (on sale only while the tales are on, so only in this round),
//             the strip on the 江湖 page, takes it along and meets a new tale at the foot of 嵩山 (a hill: the wilds have one opening,
//             already found), puts it away and the strip still has the one (taken only when the first act is written).
// The waiting page is gone in an instant on the dead port: serve.py holds writer.write_scene while the walk has hold['armed'], and the walk
// releases it when the picture is taken (finally: a flow that throws must not leave a request hanging).
import { CH, ACT, place, ACCOUNTS, accounts, quietNews, news } from "./common.mjs";

export { ACCOUNTS };
const BAD = "瞎說一通"; // serve.py YW_BAD_WORDS: the one line its fake screen calls bad
const arm = (c) => c.py("hold['armed'] = True; hold['event'].clear(); out = 1");
const release = (c) => c.py("hold['armed'] = False; hold['event'].set(); out = 1");
// quiet (batch 308): a wait that may well come to nothing on a walk that went right (shutTrip with no card, meetAgain's round that met
// an insight first) writes no line; a "yw: still waiting" line goes into not_reached (compare.py flow_missed)
async function until(c, expr, ms = 20000, quiet = false) {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    if (await c.ev(expr).catch(() => false)) return true;
    await c.sleep(100);
  }
  if (!quiet) c.report.steps.push(`yw: still waiting after ${ms} ms for ${expr.slice(0, 80)}`);
  return false;
}
// a step that writes a scene takes two calls to the dead port (about 4 s each here): wait until the page has its answer
const answered = (c) => until(c, `!document.querySelector(".yw-waiting") && !(window.__inflight || 0)`, 40000);
// outside the click helper, so nothing settles on the held request
const press = (c, sel) => c.ev(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (!el || el.disabled) return "missing"; el.click(); return "ok"; })()`);
async function typeOnly(c, text) {
  const r = await c.ev(`(() => { const e = document.querySelector("#yw-say-form input"); if (!e) return "missing"; e.value = ${JSON.stringify(text)}; e.dispatchEvent(new Event("input", { bubbles: true })); return "ok"; })()`);
  c.report.steps.push(`yw: type ${text} -> ${r}`);
}
async function say(c, text) {
  const r = await c.fillAndSend("#yw-say-form input", text);
  c.report.steps.push(`yw: say ${text} -> ${r}`);
  await c.settle(300);
  await answered(c);
}
// one trip out from the explore wheel: one stretch, tapped through; the meeting card comes up over the trip's last card
async function tripOut(c) {
  await c.click('[data-act="wheel"][data-key="explore"]');
  await c.click('[data-act="outing-go"][data-n="1"]:not([disabled])', { wait: 1500 });
  if (await c.ev(`!!document.querySelector('[data-act="outing-tap"]:not([disabled])')`)) await c.click(ACT("outing-tap"), { wait: 800 });
}
const SIGN = '#yw-pop [data-act="yw-step"]:not([disabled])';
// batch 288: a sign nobody has walked that this one may still open (web/yiwen.js ywSign: state free), and the map's way back
const FREE = '#yw-pop button.yw-sign:not([disabled]):has(.yw-chip.free)';
const MAP_BACK = '#yw-pop .yw-map-back';
const YES = '.ask [data-act="ask-yes"]';
const freeLabel = (c) => c.ev(`(() => { const b = document.querySelector(${JSON.stringify(FREE + " b")}); return b ? b.textContent : ""; })()`);
// the sign with this label (a walked one, by its words: the order on the page goes by footprints)
async function pressLabel(c, label) {
  const r = await c.ev(`(() => { const el = [...document.querySelectorAll('#yw-pop button.yw-sign:not([disabled])')].find((e) => { const b = e.querySelector("b"); return b && b.textContent === ${JSON.stringify(label)}; }); if (!el) return "missing"; el.click(); return "ok"; })()`);
  c.report.steps.push(`yw: sign ${label} -> ${r}`);
  return r;
}
// open a path of one's own: the first free sign, and wait for the act the storyteller (the dead port: stand-in lines) wrote
async function openFree(c) {
  const label = await freeLabel(c);
  const r = await c.click(FREE);
  if (r === "ok") await answered(c);
  return r === "ok" ? label : "";
}
// 放下 asks first (web/yiwen.js yw-drop)
async function dropTale(c) {
  if (await c.click('#yw-pop [data-act="yw-drop"]') === "ok") await c.click(YES, { wait: 800 });
}
// the trip's card from an earlier trip, still up after a reload over the 江湖 page (web/outing.js outing-close): closed the way a player does
async function closeTrip(c) {
  if (await c.ev(`!!document.querySelector('[data-act="outing-close"]:not([disabled])')`)) await c.click(ACT("outing-close"));
}
// a new account past the prologue, standing in the 潁川 wilds on the 江湖 page
async function newcomer(c, who, name) {
  await c.api(who, "/api/choose", { id: "growth:balanced" });
  await c.api(who, "/api/choose", { id: "choice:2" });
  await place(c, name, "yingchuan_wilds");
  await c.asPlayer(who);
  await quietNews(c);
}

export const flows = [
  accounts,
  ["yw_out", async (c) => {
    for (const w of ["p1", "p2"]) {
      await c.api(w, "/api/choose", { id: "growth:balanced" });
      await c.api(w, "/api/choose", { id: "choice:2" });
    }
    await place(c, "沈浪", "yingchuan_wilds");
    await c.asPlayer("p1");
    await quietNews(c); // batch 278: the 江湖新事 invite sat over 36 of this round's 40 pages (AP walk's DOM)
    await tripOut(c);
    await c.shoot("yw_meet", { who: "p1" });
    // put away over the trip: the trip's card offers the tale (yiwen:open) and 放下 as its menu
    // batch 273: now and then (3 of 10 yw rounds A against A, batch 273) this scene goes red at 1280: 7724 px, 38 levels, box
    // [332,64,939,418], the same each time: the words over the place's picture behind the trip's card are drawn with LCD antialiasing
    // on one side, grey on the other. Same DOM, no animation running, every <img> loaded, body.layer-open at top 0 and scrollY 0 on
    // both sides; waiting for the pictures to decode first did not change it. Not fixed: left to a later batch
    await c.step(ACT("yw-hide"), "yw_hidden_trip", { who: "p1" });
    await c.load("/");
    // put away on the 江湖 page: the strip at the top. There is no explore wheel while a tale waits (the menu is yiwen:open and yiwen:drop
    // only), so the strip is shot on the 江湖 page and on the hero page
    await c.step(ACT("yw-hide"), "yw_hidden", { who: "p1" });
    await c.tab("practice");
    await c.shoot("yw_track_hero", { who: "p1" });
    await c.step(ACT("yw-show"), "yw_shown", { who: "p1" });
    await c.step(ACT("yw-hide"), "", {});
    await c.tab("jianghu");
    // batch 274: batches 272 and 273 measured this on the wrong page. Put away, main.jianghu.take is the tale's menu (slot menu, pack
    // yiwen), but the page first shows the trip's fight report not yet read (web/jianghu.js jhMomentHtml -> jhCardOn -> jhCardPage);
    // reading on (jh-card-on, not shot) brings the whole-page menu the tale took over (jhTakePage), where yiwen:open and yiwen:drop are
    // buttons. Not through the 軍務 list's 此地還能: that is only for options with no pack taking the menu
    await c.click(ACT("jh-card-on"));
    await c.step(CH("yiwen:open"), "yw_reopen", { who: "p1" });
    await c.step(ACT("yw-help"), "yw_help", { who: "p1" });
    // batch 273: the options this 散人 has here, as a log line (nothing shot)
    for (const w of ["p1", "p2"]) {
      const opts = await c.api(w, "/api/main");
      c.log("sanren options", w, JSON.stringify((opts.json && opts.json.status && opts.json.status.location) || ""), JSON.stringify(((opts.json && opts.json.options) || []).map((o) => o.id)));
    }
  }],
  ["yw_walk", async (c) => {
    await c.load("/");
    await typeOnly(c, "他在等人");
    await c.shoot("yw_typed_draft", { who: "p1" });
    await say(c, "公告一則");
    await c.shoot("yw_typed_refused", { who: "p1" });
    try {
      await arm(c);
      c.report.steps.push(`yw: first sign -> ${await press(c, SIGN)}`);
      await until(c, `!!document.querySelector("#yw-pop .yw-waiting")`);
      await c.shoot("yw_wait", { who: "p1" });
    } finally { await release(c); }
    await answered(c);
    await c.shoot("yw_act1", { who: "p1" });
    // 停 on the second step (自己說, held): not on the last one. Held on the last step, the closing card's scene line 「名望 +5」 came
    // without its gap note on one side in one walk of three (batch 256 measured): the fame only comes with the last step
    try {
      await arm(c);
      const r = await c.fillAndSend("#yw-say-form input", "他在等人");
      c.report.steps.push(`yw: say 他在等人 (held) -> ${r}`);
      await until(c, `!!document.querySelector("#yw-pop .yw-waiting")`);
      await c.click(ACT("yw-stop"));
      await c.shoot("yw_wait_stop", { who: "p1" });
    } finally { await release(c); }
    await answered(c);
    await c.shoot("yw_act2", { who: "p1" });
    await say(c, BAD);
    await c.shoot("yw_typed_bad1", { who: "p1" });
    await say(c, BAD);
    await say(c, BAD);
    await c.shoot("yw_typed_spent", { who: "p1" });
    c.report.steps.push(`yw: last sign -> ${await press(c, SIGN)}`);
    await c.settle(300);
    await answered(c);
    await c.shoot("yw_close", { who: "p1" });
    // batch 288: the map of the paths, only on the closing card (#354: not before the end, no spoilers); one path so far
    await c.step(ACT("yw-map"), "yw_map_one", { who: "p1" });
    await c.step(MAP_BACK, "yw_map_back", { who: "p1" });
    await c.step(`#yw-pop ${CH("yiwen:drop")}`, "yw_back", { who: "p1", wait: 800 });
  }],
  ["yw_trail", async (c) => {
    await place(c, "白飛", "yingchuan_wilds");
    await c.asPlayer("p2");
    await tripOut(c);
    await c.shoot("yw_trail_meet", { who: "p2" });
    await c.step(SIGN, "yw_trail_act1", { who: "p2", wait: 600 });
    await c.step(ACT("yw-hide"), "yw_trail_hidden", { who: "p2" });
  }],
  ["branches", async (c) => {
    // 白飛 stands at the first act: under it, 沈浪's second act and the signs nobody walked; one of them is a path of her own (#354)
    await c.click(ACT("yw-show"));
    const mine = await openFree(c);
    c.log("branch", mine ? "opened" : "none");
    if (!mine) return;
    await c.shoot("yw_branch_act", { who: "p2" });
    // put away (only what is in front of her: the walk is not done), and the next trip meets the same tale from the start
    await dropTale(c);
    await c.load("/");
    await tripOut(c);
    c.report.steps.push(`yw: first act -> ${await press(c, SIGN)}`);
    await c.settle(600);
    // under the first act: 沈浪's and her own, walked; the rest folded into one row, she has opened her one path here
    if (await until(c, `!!document.querySelector("#yw-pop .yw-full")`)) await c.shoot("yw_mine", { who: "p2" });
    if (await pressLabel(c, mine) !== "ok") return;
    await c.settle(600);
    await openFree(c); // under her own path nothing splits off: going on writes, no path opened
    if (await until(c, `!!document.querySelector('#yw-pop [data-act="yw-map"]')`)) {
      await c.step(ACT("yw-map"), "yw_map_two", { who: "p2" });
      await c.click(MAP_BACK);
    }
    await c.click(`#yw-pop ${CH("yiwen:drop")}`, { wait: 800 });
    // 新人甲 opens one more path at the start: two in the tale, branch_cap here (serve.py)
    await newcomer(c, "p3", "新人甲");
    await tripOut(c);
    c.log("branch p3", (await openFree(c)) ? "opened" : "none");
    // 新人乙 finds the start full: the two walked ones, the rest folded into one row
    // 新人乙's first trip brings an insight (頓悟, sense:*) that takes the menu, so no tale is met (yiwen actions._can_meet): she answers
    // it the way a player does (the first way; the naming that follows, 稍後), then goes out again; at most four rounds
    await newcomer(c, "p4", "新人乙");
    let pending = false;
    for (let i = 0; i < 4; i++) {
      if (!pending) await tripOut(c);
      if (await c.ev(`!!document.querySelector("#yw-pop")`)) break;
      const m = await c.api("p4", "/api/main");
      const ids = ((m.json && m.json.options) || []).map((o) => o.id);
      c.log("p4 no tale", JSON.stringify(ids));
      const answer = ids.includes("sense:0") ? "sense:0" : ids.find((id) => id.startsWith("story:") && id.endsWith(":later"));
      if (!answer) break;
      await c.api("p4", "/api/choose", { id: answer });
      await c.load("/");
      await closeTrip(c);
      const m2 = await c.api("p4", "/api/main");
      pending = ((m2.json && m2.json.options) || []).some((o) => o.id === "sense:0" || (o.id.startsWith("story:") && o.id.endsWith(":later")));
    }
    if (await until(c, `!!document.querySelector("#yw-pop .yw-full")`)) await c.shoot("yw_full", { who: "p4" });
    await c.click(ACT("yw-hide"));
  }],
  ["seek", async (c) => {
    // 沈浪 buys a 尋異符 the way a player does (ingots as the mall walk gives them), on sale only while the tales are on
    await c.leave();
    await c.py(`out = stage.give_ingots(world, CLOCK['now'], ['沈浪'], 1000)`);
    await place(c, "沈浪", "songshan_foot");
    await c.asPlayer("p1");
    // his trip from yw_out never ended (the tale took its menu), so its card stays up over the 江湖 page in every reload, the strip
    // under it (web/outing.js outingSync). One plain trip here first, the way a player goes on: he has found his one free tale
    // (free_per_player), so nothing is met; it ends and its card is closed
    await tripOut(c);
    if (await until(c, `!!document.querySelector('[data-act="outing-close"]:not([disabled])')`, 10000)) await c.click(ACT("outing-close"));
    const WARE = '[data-act="mall-pick"][data-id="yiwen_seek_1"]';
    const open = async () => { await c.load("/"); await c.click(ACT("mall-open")); };
    await open();
    const cats = (await c.ev(`[...document.querySelectorAll('[data-act="wb-cat"]')].map((e) => e.dataset.cat)`)) || [];
    let found = false;
    for (const k of cats) {
      await open();
      await c.click(`[data-act="wb-cat"][data-cat="${k}"]`);
      if (await c.ev(`!!document.querySelector(${JSON.stringify(WARE)})`)) { found = true; break; }
    }
    c.log("seek ware", found ? "on sale" : "none");
    if (!found) return;
    await c.shoot("yw_mall_seek", { who: "p1" });
    if (await c.click(WARE) === "ok") await c.click(YES, { wait: 800 });
    await c.load("/");
    await closeTrip(c);
    // the strip on the 江湖 page (web/yiwen.js ywSeekSync), one in hand, not taken along yet
    if (!(await until(c, `!!document.querySelector(".yw-seek")`))) return;
    await c.shoot("yw_seek_strip", { who: "p1" });
    c.log("seek strip after", await c.ev(`(() => { const e = document.querySelector(".yw-seek"); const p = e && e.previousElementSibling; return p ? (p.className || p.tagName) : "top"; })()`));
    await c.step('[data-act="yw-seek"][data-on="1"]', "yw_seek_on", { who: "p1", wait: 600 });
    await tripOut(c);
    if (!(await until(c, `!!document.querySelector("#yw-pop")`))) return;
    await c.shoot("yw_seek_meet", { who: "p1" });
    // put away before a word is written: the opening goes back and the 符 is not spent. This trip does not end either (the tale took
    // its menu), so its card is up again over the page: that is what he sees; the strip, 1 in hand and taken along, is under it
    await dropTale(c);
    await c.load("/");
    await closeTrip(c);
    if (await until(c, `!!document.querySelector(".yw-seek")`)) await c.shoot("yw_seek_kept", { who: "p1" });
  }],
  // batch 292 (#355): the book of tales, the reports under an act, the admin's list, and what the clock brings (a verdict, a claim given
  // back). All after seek: the 31 scenes above are as they were. The clock moves only in the last flow
  ["book", async (c) => {
    // 沈浪's trip from seek still waits on its card over every page (the tale took its menu, then was put down), and a page loaded now
    // would go on with it on its next new screen (case (b) at endTrip below): it goes on once here with the page left, ends, and is closed
    await c.leave();
    await endTrip(c, "p1");
    await c.asPlayer("p1");
    await c.load("/");
    await shutTrip(c);
    if (!(await doorOf(c))) return;
    await c.shoot("yw_book_door", { who: "p1" });
    if (!(await bookOpen(c))) return;
    await c.shoot("yw_book_hall", { who: "p1" });
    const a = await firstAct(c);
    if (!a) return;
    if (!(await taleOpen(c, a.tid))) return;
    await c.shoot("yw_book_tale", { who: "p1" });
    if (!(await reread(c, a.node))) return;
    await c.shoot("yw_book_read", { who: "p1" });
    await bookClose(c);
  }],
  ["reports", async (c) => {
    const a = await firstAct(c);
    if (!a) return;
    // 新人乙 stands at the start of 沈浪's tale (put away after yw_full): he walks 沈浪's first act, and under it is the row
    await c.asPlayer("p4");
    await c.load("/");
    await closeTrip(c);
    await c.click(ACT("yw-show"));
    if (await pressLabel(c, a.label) !== "ok") return;
    const MORE = `#yw-pop [data-act="yw-rep-more"][data-node="${a.node}"]`;
    const REP = (kind) => `#yw-pop [data-act="yw-report"][data-node="${a.node}"][data-target="scene"][data-kind="${kind}"]`;
    if (!(await until(c, `!!document.querySelector(${JSON.stringify(MORE)})`))) return;
    await c.shoot("yw_rep_row", { who: "p4" });
    await c.click(MORE);
    if (!(await until(c, `!!document.querySelector(${JSON.stringify(REP("abuse"))})`))) return;
    await c.shoot("yw_rep_dots", { who: "p4" });
    await c.click(REP("unreadable"));
    if (await until(c, `!!document.querySelector(${JSON.stringify(REP("unreadable") + "[disabled]")})`)) await c.shoot("yw_rep_unread", { who: "p4" });
    await c.click(REP("abuse"));
    if (!(await until(c, `!!document.querySelector(${JSON.stringify(YES)})`))) return;
    await c.shoot("yw_rep_ask", { who: "p4" });
    await c.click(YES, { wait: 600 });
    if (await until(c, `!!document.querySelector(${JSON.stringify(REP("abuse") + "[disabled]")})`)) await c.shoot("yw_rep_done", { who: "p4" });
    // he goes on along 沈浪's path to its end (walked: no new act is written), so that path has two footprints and the verdict in
    // the last flow has one path ahead (a tie is 無定論); then he puts it down from the closing card, as 沈浪 did in yw_walk
    for (const label of a.rest) {
      if (await pressWalked(c, label) !== "ok") break;
      await answered(c);
    }
    if (await until(c, `!!document.querySelector('#yw-pop [data-act="yw-map"]')`)) await c.click(`#yw-pop ${CH("yiwen:drop")}`, { wait: 800 });
    // 新人甲 puts her own path down, meets the tale again and walks 沈浪's first act too: three who saw it
    await c.asPlayer("p3");
    await c.load("/");
    await closeTrip(c);
    if (!(await c.ev(`!!document.querySelector("#yw-pop")`))) await c.click(ACT("yw-show"));
    await dropTale(c);
    await c.load("/");
    await closeTrip(c);
    if (await meetAgain(c, "p3") && await pressLabel(c, a.label) === "ok") await until(c, `!!document.querySelector(${JSON.stringify(MORE)})`);
    for (const w of ["p2", "p3"]) c.log("report", w, (await c.api(w, "/api/yiwen/report", { node: a.node, target: "scene", kind: "abuse" })).status);
    // three reports: the act is covered until the admin looks. 白飛 walked it: what she reads in the book now (her trip from branches
    // goes on to its end first, with the page left, as 沈浪's in book)
    await c.leave();
    await endTrip(c, "p2");
    await c.asPlayer("p2");
    await c.load("/");
    await shutTrip(c);
    if (await bookAt(c, a)) await c.shoot("yw_rep_hidden", { who: "p2" });
    await bookClose(c);
  }],
  ["desk", async (c) => {
    const a = await firstAct(c);
    if (!a) return;
    await c.asPlayer("admin");
    await c.load("/admin");
    await c.click('[data-act="ad-tab"][data-tab="yiwen"]');
    if (!(await until(c, `!!document.querySelector(".yw-admin-row")`))) return;
    await c.shoot("yw_admin_list", { who: "admin" });
    if (await c.click(`.yw-admin-row [data-op="yiwen_keep"][data-node="${a.node}"]`) !== "ok") return;
    await c.click(YES, { wait: 800 });
    await until(c, `!document.querySelector(".yw-admin-row")`);
    await c.shoot("yw_admin_kept", { who: "admin" });
    await c.asPlayer("p2");
    await c.load("/");
    await shutTrip(c);
    if (await bookAt(c, a)) await c.shoot("yw_rep_back", { who: "p2" });
    await bookClose(c);
  }],
  ["pending", async (c) => {
    // 新人甲 at the foot of 嵩山 (沈浪 gave its opening back in seek): finds a tale, writes its first act, puts it down: not done
    await c.asPlayer("p3");
    await c.load("/");
    await closeTrip(c);
    if (await c.ev(`!!document.querySelector("#yw-pop")`) || await c.ev(`!!document.querySelector('[data-act="yw-show"]')`)) {
      if (!(await c.ev(`!!document.querySelector("#yw-pop")`))) await c.click(ACT("yw-show"));
      await dropTale(c);
    }
    // one tale found a day with no 符 (free_daily_cap, the server's day): 沈浪 found his today, so the clock goes on to the next day first
    await c.leave();
    await nextDay(c);
    await place(c, "新人甲", "songshan_foot");
    await c.asPlayer("p3");
    await c.load("/");
    await closeTrip(c);
    if (await meetAgain(c, "p3")) {
      c.log("p3 found", await openFree(c) ? "an act" : "none");
      await dropTale(c);
    }
    // 新人乙 puts 沈浪's tale down, goes deep into the hills, meets one and puts it away unwritten: his claim waits on the clock
    await c.asPlayer("p4");
    await c.load("/");
    await closeTrip(c);
    if (!(await c.ev(`!!document.querySelector("#yw-pop")`))) await c.click(ACT("yw-show"));
    await dropTale(c);
    await c.leave();
    await endTrip(c, "p4");
    await nextDay(c);
    await place(c, "新人乙", "deep_mountain");
    // a muster is on by now (the clock moved two days): his 江湖 page is the muster's and has no explore wheel, so the one stretch goes
    // the way the wheel sends it (/api/do/outing {n: 1}); the tale he meets is put away on the page
    const went = await c.api("p4", "/api/do/outing", { n: 1 });
    const m4 = (await c.api("p4", "/api/main")).json;
    const p4tale = !!(m4 && m4.yiwen && m4.yiwen.card);
    // batch 308: the line every walk writes ends in -> ok when it went (else it stays the account of what came, and is in not_reached)
    c.report.steps.push(`yw: p4 out ${went.status}, tale ${JSON.stringify(p4tale)}${went.status === 200 && p4tale ? " -> ok" : ""}`);
    await c.asPlayer("p4");
    await c.load("/");
    await shutTrip(c);
    if (await until(c, `!!document.querySelector('[data-act="yw-hide"]:not([disabled])')`, 5000)) await c.click(ACT("yw-hide"));
    // 沈浪's book: his walked one and 新人甲's not done
    await c.asPlayer("p1");
    await c.load("/");
    await shutTrip(c);
    if (await doorOf(c) && await bookOpen(c)) await c.shoot("yw_book_open", { who: "p1" });
    await bookClose(c);
    // the admin walked none: past the prologue, the book says 眾說 on 沈浪's
    await c.api("admin", "/api/choose", { id: "growth:balanced" });
    await c.api("admin", "/api/choose", { id: "choice:2" });
    await c.asPlayer("admin");
    await c.load("/");
    await quietNews(c);
    await closeTrip(c);
    if (await doorOf(c) && await bookOpen(c)) await c.shoot("yw_book_many", { who: "admin" });
    await bookClose(c);
  }],
  ["verdict", async (c) => {
    const a = await firstAct(c);
    if (!a) return;
    await c.leave();
    // 沈浪's trip from seek still waits on its card (the tale took its menu, then was put down): a page loaded now would go on with it
    // whenever its next new screen came (case (b) at endTrip below), so after the clock moves the card under the book drew one way or the
    // other. He goes on once here with the page left, the trip ends, its card is closed
    await endTrip(c, "p1");
    // every act in this round is the storyteller's stand-in (the dead port), and a path with more than fallback_max_per_path of them
    // does not count (yiwen rules.counts): no tale here could ever have a verdict. In memory, for this last flow only, the cap is the
    // whole path, so 沈浪's path (two footprints: his and 新人乙's) is the verdict when the clock passes verdict_hours
    c.log("cap", JSON.stringify(await c.py("from tianxia.features.yiwen import rules as R\nt = content.config.yiwen\nt.fallback_max_per_path = R.DEPTH\nout = t.fallback_max_per_path")));
    const first = await hoursTo(c, "pending_hours");
    c.log("ff", first, (await c.api("admin", "/api/do/fast_forward", { hours: first })).status);
    // 新人乙's claim was given back: what he sees
    // the line comes with the first sync after the clock moved (yiwen actions.on_sync "gone", written into his 江湖紀錄 under 異聞):
    // the 見聞 page's 記 part. His trip (the stretch he met it on) is free to go on once the tale is gone: on, ended and closed first,
    // with the page left, so the page does not go on with it on a new screen of its own and leave a card over the sheet (endTrip below)
    await endTrip(c, "p4");
    await c.asPlayer("p4");
    await quietNews(c);
    await shutTrip(c);
    if (await news(c, "journal") === "ok" && await until(c, `!!document.querySelector(".jw-sheet") && document.querySelector(".jw-sheet").innerText.includes("散了")`, 8000)) await c.shoot("yw_gone", { who: "p4" });
    await c.leave();
    const rest = await hoursTo(c, "verdict_hours");
    c.log("ff", rest, (await c.api("admin", "/api/do/fast_forward", { hours: rest })).status);
    // batch 298: the cap set above in memory must still make the verdict. Read 沈浪's card back first: no verdict (a renamed or no longer
    // read field leaves the scenes the same on both sides) is one line, and the four pictures that stand on it are not taken
    const kind = verdictKind(((await c.api("p1", "/api/yiwen/book")).json || {}).tales, a.tid);
    if (kind !== "out") c.report.steps.push(`yw: verdict not out (${kind}), the dot, the book and the verdict not shot`);
    await c.asPlayer("p1");
    await c.load("/");
    await quietNews(c);
    await shutTrip(c);
    if (kind === "out") await (async () => {
      if (!(await doorOf(c))) return;
      await c.shoot("yw_book_dot", { who: "p1" });
      if (!(await bookOpen(c))) return;
      await c.shoot("yw_book_done", { who: "p1" });
      if (!(await taleOpen(c, a.tid))) return;
      await c.shoot("yw_book_verdict", { who: "p1" });
      await bookClose(c);
      await c.load("/");
      if (await doorOf(c)) await c.shoot("yw_book_dot_off", { who: "p1" });
    })();
    // the admin takes 新人甲's tale down: the book keeps its title only
    const b = (await c.api("p1", "/api/yiwen/book")).json;
    const other = ((b && b.tales) || []).find((x) => Number(x.tid) !== a.tid);
    if (!other) return;
    await c.leave();
    c.log("remove tale", (await c.api("admin", "/api/do/yiwen_remove_tale", { tid: other.tid })).status);
    await c.load("/");
    if (await doorOf(c) && await bookOpen(c)) await c.shoot("yw_book_removed", { who: "p1" });
    await bookClose(c);
  }],
  // batch 298: what the round did not shoot, after the last old scene (the scenes are numbered in order: new ones only at the end).
  // Every step is read back; one that did not happen is a line in the steps and its picture is not taken
  ["seekask", async (c) => {
    // the 萬寶閣's ask over the 尋異符 (web/mall.js mallAsk): which ware and what it costs, in the first picture; 再想想, nothing bought
    await c.leave();
    const before = await seekHave(c, "p1");
    await c.asPlayer("p1");
    await c.load("/");
    await quietNews(c);
    await shutTrip(c);
    const WARE = '[data-act="mall-pick"][data-id="yiwen_seek_1"]';
    const open = async () => { await c.load("/"); await c.click(ACT("mall-open")); };
    await open();
    const cats = (await c.ev(`[...document.querySelectorAll('[data-act="wb-cat"]')].map((e) => e.dataset.cat)`)) || [];
    let found = false;
    for (const k of cats) {
      await open();
      await c.click(`[data-act="wb-cat"][data-cat="${k}"]`);
      if (await c.ev(`!!document.querySelector(${JSON.stringify(WARE)})`)) { found = true; break; }
    }
    if (!found) { c.report.steps.push("yw: seekask: no 尋異符 on sale"); return; }
    if (await c.click(WARE) !== "ok") { c.report.steps.push("yw: seekask: the ware did not take the click"); return; }
    const NO = '.ask [data-act="ask-no"]';
    if (!(await until(c, `!!document.querySelector(${JSON.stringify(NO)})`))) return;
    await c.shoot("yw_mall_seek_ask", { who: "p1" });
    await c.click(NO, { wait: 600 });
    const after = await seekHave(c, "p1");
    if (after !== before) c.report.steps.push(`yw: seekask: 尋異符 in hand ${before} -> ${after}`);
  }],
  ["omen", async (c) => {
    // the 眾說 seal on a card (complete, no verdict yet, this season, the one looking walked none: web/yiwen.js YW_PENDING) and a verdict
    // with an omen. Every act here is a stand-in: the cap is the whole path again, set here (not left to the verdict flow's order).
    // omen_min_steps is 2 for this flow only (in memory, put back in finally): two who joined the 官軍 walk one path to its end (the
    // margin, omen_margin 2, is two footprints of one side), and this round has five accounts, not the five footprints it asks for
    await c.leave();
    const old = await c.py(`from tianxia.features.yiwen import rules as R
t = content.config.yiwen
t.fallback_max_per_path = R.DEPTH
out = t.omen_min_steps`);
    if (typeof old !== "number") { c.report.steps.push(`yw: omen: no omen_min_steps (${JSON.stringify(old)})`); return; }
    try {
      await c.py("content.config.yiwen.omen_min_steps = 2; out = 1");
      await omenWalk(c);
    } finally {
      await c.py(`content.config.yiwen.omen_min_steps = ${old}; out = 1`);
    }
  }],
  ["past", async (c) => {
    // last of the round: the season ends and the next opens; the book has the row of past seasons at its top
    await c.leave();
    c.log("end", (await c.api("admin", "/api/do/end_season", {})).status);
    for (const w of ["p1", "admin"]) await c.api(w, "/api/main");
    c.log("next", (await c.api("admin", "/api/do/next_season", {})).status);
    for (const w of ["p1", "admin"]) await c.api(w, "/api/main");
    const b = (await c.api("p1", "/api/yiwen/book")).json;
    const past = (b && b.past) || [], brief = (b && b.past_brief) || [];
    if (!past.length || !brief.length) { c.report.steps.push(`yw: past: no past season in the book (${past.length}, ${brief.length})`); return; }
    await c.asPlayer("p1");
    await c.load("/");
    await quietNews(c);
    await shutTrip(c);
    if (!(await doorOf(c))) { c.report.steps.push("yw: past: no door to the book"); return; }
    if (await bookOpen(c)) await c.shoot("yw_book_past", { who: "p1" });
    await bookClose(c);
  }],
];

// ---- batch 298 tail ----
const mainOf = async (c, who) => (await c.api(who, "/api/main")).json || {};
const seekHave = async (c, who) => { const s = ((await mainOf(c, who)).yiwen || {}).seek; return s ? Number(s.have) : 0; };
const cardOf = async (c, who) => ((await mainOf(c, who)).yiwen || {}).card || null;
// a tale held on the menu (met, or walked to its close) put down the way the menu does
async function putDown(c, who) {
  if (await cardOf(c, who)) c.log(who, "drop", (await c.api(who, "/api/choose", { id: "yiwen:drop" })).status);
  return !(await cardOf(c, who));
}
// one stretch out from here (the wheel's /api/do/outing {n: 1}, as pending does for 新人乙); the card it brings, or null
async function outOnce(c, who, name, loc) {
  await endTrip(c, who);
  if (!(await putDown(c, who))) { c.report.steps.push(`yw: omen: ${who} still holds a tale`); return null; }
  await place(c, name, loc);
  const went = await c.api(who, "/api/do/outing", { n: 1 });
  c.log(who, "out", went.status);
  const m = await mainOf(c, who);
  const card = (m.yiwen || {}).card || null;
  if (!card) {
    // why not, for the plan: what the stretch said, the menu, and the season's state of the tales
    const ids = (m.options || []).map((o) => `${o.id}${o.enabled === false ? "!" : ""}`);
    const why = await c.py(`from tianxia.features.yiwen import rules as R
w = world.get_season()
p = chars.load('${name}').player
y = w.yiwen
out = [round(R.season_clock(w, content) / R.DAY, 2), content.config.yiwen.discover_until_day, len(y.taken) if y else 0, y.free_day if y else None, y.free_today if y else None, p.yiwen.free_found if p.yiwen else None, p.stamina, p.faction]`);
    c.report.steps.push(`yw: omen: ${who} out ${went.status} met none: ${JSON.stringify(went.json && went.json.message).slice(0, 200)} options ${JSON.stringify(ids).slice(0, 300)} state ${JSON.stringify(why)}`);
  }
  return card;
}
// the three steps by the first sign (pick 0), the card read before each (the same tale, as the sb track's steps); the card at the end
async function walkThrough(c, who) {
  let card = await cardOf(c, who);
  for (let i = 0; i < 3 && card && !card.done; i++) {
    const was = [card.tale, card.node];
    const r = await c.api(who, "/api/do/yiwen_step", { tale: card.tale, opening: card.opening, node: card.node, pick: 0 });
    card = await cardOf(c, who);
    if (!card || (card.tale === was[0] && card.node === was[1])) c.report.steps.push(`yw: ${who} step did not go on (${r.status}): ${JSON.stringify(r.json && r.json.message !== undefined ? r.json.message : r.json).slice(0, 300)} card ${JSON.stringify(card && [card.tale, card.node, card.done, card.mark, card.opening, (card.choices || []).map((x) => x.state)])}`);
  }
  return card;
}
const cancelBattles = async (c) => { for (let i = 0; i < 4; i++) c.log("cancel", (await c.api("admin", "/api/do/cancel_battle", {})).status); };
async function omenWalk(c) {
  // 白飛 and 新人甲 join the 官軍 at 宛城 (one of its join_at), the way rich does in common.mjs
  for (const [w, name] of [["p2", "白飛"], ["p3", "新人甲"]]) {
    await endTrip(c, w);
    await putDown(c, w);
    await place(c, name, "wan_city");
    await c.api(w, "/api/choose", { id: "faction:guan" });
    await c.api(w, "/api/choose", { id: "faction:confirm" });
  }
  const sides = await c.py("out = [chars.load('白飛').player.faction, chars.load('新人甲').player.faction]");
  if (!Array.isArray(sides) || sides.some((x) => x !== "guan")) { c.report.steps.push(`yw: omen: not both in the 官軍 ${JSON.stringify(sides)}`); return; }
  // the clock has moved days since the start: a battle under way takes the menu of every one of the 官軍 (battle:join_late only, so
  // no stretch out). The admin calls it off, as main and v do before pages a battle would cover
  await cancelBattles(c);
  const tids = new Set((((await c.api("p2", "/api/yiwen/book")).json || {}).tales || []).map((x) => Number(x.tid)));
  // not with a 尋異符: a tale found with one has its first act only when the storyteller writes it (yiwen actions.apply_step paid_retry),
  // and the model is the dead port here. 白飛 has found none of her own (free_per_player); one free find a server day (新人乙 had
  // today's in pending), so the day turns first. Deep in the hills nothing is left to walk again, so the roll finds (discover_chance 1.0)
  await nextDay(c);
  const met = await outOnce(c, "p2", "白飛", "deep_mountain");
  if (!met || met.mark !== "first") { c.report.steps.push(`yw: omen: 白飛 met no new tale (${met ? met.mark : "none"})`); return; }
  const end = await walkThrough(c, "p2");
  const tid = end ? Number(end.tale) : 0;
  if (!end || !end.done || !tid || tids.has(tid)) { c.report.steps.push(`yw: omen: 白飛 did not walk a new tale to its end (${tid}, ${!!(end && end.done)})`); return; }
  await putDown(c, "p2");
  // 新人甲 there: the walk-again roll first (rewalk_chance 1.0 in this round), and this is the one tale here she has not finished
  const trail = await outOnce(c, "p3", "新人甲", "deep_mountain");
  if (!trail || Number(trail.tale) !== tid) { c.report.steps.push(`yw: omen: 新人甲 did not meet the tale again (${trail ? trail.tale : "none"})`); return; }
  const end3 = await walkThrough(c, "p3");
  if (!end3 || !end3.done) { c.report.steps.push("yw: omen: 新人甲 did not walk to the end"); return; }
  await putDown(c, "p3");
  const cardIn = async (who) => ((((await c.api(who, "/api/yiwen/book")).json || {}).tales || []).find((x) => Number(x.tid) === tid)) || null;
  const seen = await cardIn("admin");
  if (seen && seen.complete && !seen.verdict && !seen.mine && Number(seen.walkers) >= 2) {
    await c.asPlayer("admin");
    await c.load("/");
    await quietNews(c);
    await shutTrip(c);
    if (await doorOf(c) && await bookOpen(c)) await c.shoot("yw_book_zhongshuo", { who: "admin" });
    await bookClose(c);
  } else c.report.steps.push(`yw: omen: the card is not 眾說 for the admin ${JSON.stringify(seen && [seen.complete, !!seen.verdict, seen.mine, seen.walkers])}`);
  await c.leave();
  const hours = await hoursTo(c, "verdict_hours");
  c.log("ff", hours, (await c.api("admin", "/api/do/fast_forward", { hours })).status);
  await cancelBattles(c);
  const done = await cardIn("p2");
  const kind = verdictKind(done ? [done] : [], tid);
  if (kind !== "out" || !done.omen) { c.report.steps.push(`yw: omen: no verdict with an omen (${kind}, ${!!(done && done.omen)})`); return; }
  await c.asPlayer("p2");
  await c.load("/");
  await quietNews(c);
  await shutTrip(c);
  if (await doorOf(c) && await bookOpen(c) && await taleOpen(c, tid)) await c.shoot("yw_book_omen", { who: "p2" });
  await bookClose(c);
}

// ---- batch 298 helpers ----
// what a card in /api/yiwen/book says about its verdict (tianxia/features/yiwen/actions.py book): out (the frame's words), none (settled
// with no verdict), pending (the time is not up), removed, missing (no such card), empty (anything else)
function verdictKind(tales, tid) {
  const t = (tales || []).find((x) => Number(x.tid) === Number(tid));
  if (!t) return "missing";
  if (typeof t.verdict === "string" && t.verdict.trim()) return "out";
  if (t.removed) return "removed";
  if (t.none) return "none";
  if (t.pending) return "pending";
  return "empty";
}

// ---- batch 292 helpers ----
// a trip stopped on its card that may go on (main.outing.trip.can_go): go on the way the page does (/api/do/outing with no n), until it
// ends or stops on something to choose. The page is left first. Why (batch 308, read off web/outing.js outingSync and web/app.js):
// outingSync runs from the setTimeout(outingSync, 0) every setMain queues (not on the admin page), so any new screen counts: an action's
// answer, a poll, the fetch a push brings. (a) A 果 the page holds itself (OW.hold = Date.now() + …) never runs out in the walk, whose
// clock is frozen (snippets.mjs freeze): OW.hold > Date.now() stays true and the timer only queues itself again, so that one does not go
// on. (b) A page loaded while the trip may go on opens its card with no hold and no waitKey; by the code, an outingSync after the card
// has done drawing (OW.cur and OW.tasks empty) goes on (outingGo). When that is hangs on when a new screen comes, and polls are not
// steady: poll skips while busy, on the admin page, in the background, and with the push live (it is, in this round: S.pushLive was true
// in batch 308's look) pollTick's Date.now() - lastPoll is 0 on the frozen clock, so it never polls again; only pushes and the flow's
// own clicks bring screens. In that look (book, before endTrip) a reload, 1.5 s, one applyMain and 1.5 s more left the trip where it
// was (n 3, can_go). Left first, the page cannot go on with it while node does, however that turns out

// an ended trip's card comes up over the page a moment after the load: wait for it and close it. The browser keeps one 「closed」 trip
// (web/outing.js OUTING_CLOSED_KEY, the last one closed by anyone in it), so a card one account closed comes back once another account
// closes one; a plain closeTrip right after the load raced it (A against A, batch 292). Where no card comes, the wait is 3 s, both sides
async function shutTrip(c) {
  await until(c, `!!document.querySelector('[data-act="outing-close"]:not([disabled])')`, 3000, true);
  await closeTrip(c);
}
async function endTrip(c, who) {
  for (let i = 0; i < 4; i++) {
    const m = (await c.api(who, "/api/main")).json;
    const t = m && m.outing && m.outing.trip;
    // the ended trip's card asks for its 遊記 once it is up (web/outing.js outingDiary): asked here, so the card does not race it
    if (t && t.end && !t.diary_done) c.log(who, "diary", (await c.api(who, "/api/do/outing_tale", {})).status);
    if (!t || t.end || !t.can_go) { c.log(who, "trip", !t ? "none" : t.end ? "ended" : "stopped"); return; }
    c.log(who, "trip on", (await c.api(who, "/api/do/outing", {})).status);
  }
}
// the server's day turns (the clock a minute past one more day; the next sync catches the world up to it)
const nextDay = (c) => c.py("CLOCK['now'] += 86460; out = 1");
// the world hours fast_forward needs (it moves the world clock) until every claim the rule looks at is past `field` (pending_hours: only
// the claims with no act; verdict_hours: all), read off the season's state and the settings, plus one; at least 1
const hoursTo = async (c, field) => Number(await c.py(`import math
from tianxia.features.yiwen import rules as R
w = world.get_season()
t = content.config.yiwen
now = R.season_clock(w, content)
ends = [x.at + getattr(t, '${field}') * R.HOUR for x in (w.yiwen.taken.values() if w.yiwen else []) if '${field}' != 'pending_hours' or x.tale == 0]
out = math.ceil(max([0.0] + [e - now for e in ends]) * float(content.config.time_scale or 1) / 3600) + 1`)) || 1;
// 沈浪's tale in the wilds (his walk, from the book): its id, his first act's node and the sign that leads there
async function firstAct(c) {
  const b = (await c.api("p1", "/api/yiwen/book")).json;
  const t = ((b && b.tales) || []).find((x) => x.mine);
  if (!t) { c.report.steps.push("yw: no tale of 沈浪's in the book"); return null; }
  const v = (await c.api("p1", `/api/yiwen/tale/${Number(t.tid)}`)).json;
  const p = ((v && v.tree && v.tree.paths) || []).find((x) => x.mine);
  const st = p && (p.steps || [])[0];
  if (!st) { c.report.steps.push("yw: no first act on 沈浪's path"); return null; }
  return { tid: Number(t.tid), node: Number(st.node), label: String(st.label), rest: (p.steps || []).slice(1).map((x) => String(x.label)) };
}
// a walked sign by the words on it (a line someone typed is drawn in 「」 on the sign: web/yiwen.js ywSign)
async function pressWalked(c, label) {
  const r = await c.ev(`(() => { const want = ${JSON.stringify(label)}; const el = [...document.querySelectorAll('#yw-pop button.yw-sign:not([disabled])')].find((e) => { const b = e.querySelector("b"); return b && [...b.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join("").trim().replace(/^「|」$/g, "") === want; }); if (!el) return "missing"; el.click(); return "ok"; })()`);
  c.report.steps.push(`yw: walked sign ${label} -> ${r}`);
  return r;
}
// the 見聞 page's 江湖史 part, with the book's plaque on it (web/jianwen.js jwSheetChronicle -> yiwenHallHtml)
async function doorOf(c) {
  if (await news(c, "chronicle") !== "ok") return false;
  return until(c, `!!document.querySelector(".jw-sheet .yw-hall")`);
}
async function bookOpen(c) {
  if (await c.click(".jw-sheet .yw-hall") !== "ok") return false;
  return until(c, `!!document.querySelector("#yw-bk .yw-bk-card, #yw-bk .yw-bk-empty")`);
}
async function taleOpen(c, tid) {
  if (await c.click(`#yw-bk [data-act="yw-book-tale"][data-tid="${tid}"]`) !== "ok") return false;
  return until(c, `!!document.querySelector("#yw-bk .yw-chain, #yw-bk .yw-grey")`);
}
async function reread(c, node) {
  if (await c.click(`#yw-bk [data-act="yw-book-read"][data-node="${node}"]`) !== "ok") return false;
  return until(c, `!!document.querySelector("#yw-bk .yw-bk-text")`);
}
// the book, the tale, its first act read again
async function bookAt(c, a) {
  return (await doorOf(c)) && (await bookOpen(c)) && (await taleOpen(c, a.tid)) && reread(c, a.node);
}
async function bookClose(c) {
  if (await c.ev(`!!document.querySelector('#yw-bk [data-act="yw-book-back"]')`)) await c.click('#yw-bk [data-act="yw-book-back"]');
  if (await c.ev(`!!document.querySelector('#yw-bk [data-act="yw-book-close"]')`)) await c.click('#yw-bk [data-act="yw-book-close"]');
}
// out again until a tale comes up (an insight or a story first is answered the way a player does; at most four rounds), as branches does
async function meetAgain(c, who) {
  let pending = false;
  for (let i = 0; i < 4; i++) {
    if (!pending) await tripOut(c);
    if (await until(c, `!!document.querySelector("#yw-pop")`, 3000, true)) return true;
    const m = await c.api(who, "/api/main");
    const ids = ((m.json && m.json.options) || []).map((o) => o.id);
    const tr = m.json && m.json.outing && m.json.outing.trip;
    // batch 308: a round with no tale (an insight or a story came first) is the way this goes, not a miss: a log line, not a step
    c.log(`yw: ${who} no tale: ${JSON.stringify(ids).slice(0, 200)} trip ${tr ? JSON.stringify([tr.end, tr.can_go]) : "none"} wheel ${await c.ev(`!!document.querySelector('[data-act="wheel"]')`)}`);
    const answer = ids.includes("sense:0") ? "sense:0" : ids.find((id) => id.startsWith("story:") && id.endsWith(":later"));
    if (!answer) { await c.load("/"); await closeTrip(c); pending = false; continue; }
    await c.api(who, "/api/choose", { id: answer });
    await c.load("/");
    await closeTrip(c);
    const m2 = await c.api(who, "/api/main");
    pending = ((m2.json && m2.json.options) || []).some((o) => o.id === "sense:0" || (o.id.startsWith("story:") && o.id.endsWith(":later")));
  }
  return !!(await c.ev(`!!document.querySelector("#yw-pop")`));
}
