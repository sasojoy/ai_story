// What waves B and C did not reach: the prologue (staged), the map's away state, the divine form, the brew, figure talk and the persuade form,
// the MVP overlay, the ring, buying and selling in the mall, the admin buttons behind a held press or a picked player, the week card, the folded battlefield.
import { CH, ACT, place, ACCOUNTS as COMMON, accounts, rich, SHEET, EYE, DUTY, stepVia, quietNews } from "./common.mjs";
import { x_week2 } from "./x.mjs";

export const ACCOUNTS = COMMON;
const OP = (op) => `[data-act="admin"][data-op="${op}"]:not([disabled])`;
const YES = '.ask [data-act="ask-yes"]';
const closeOv = async (c) => { const had = await c.ev(`(() => { const e = document.getElementById("bp-ov"); if (!e) return false; e.click(); return true; })()`); await c.sleep(420); return had; };
const moveOf = (m, i = 0) => { const acts = (m.json.options || []).filter((o) => o.enabled && o.id.startsWith("battle:act:")); return acts.length ? acts[Math.min(i, acts.length - 1)].id : null; };
// the shop buttons on the wheel are not plain choices: go in the way the server sees it
async function enterShop(c, who, act) { await c.leave(); await c.api(who, "/api/choose", { id: act }); await c.asPlayer(who); }
// the press on an ad-hold button: pointer down, a second of ink, pointer up
async function hold(c, sel) {
  const r = await c.ev(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (!e) return null; e.scrollIntoView({ block: "center" }); const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; })()`);
  c.report.steps.push(`hold ${sel} -> ${r ? "ok" : "missing"}`);
  if (!r) return false;
  await c.cdp("Input.dispatchMouseEvent", { type: "mousePressed", button: "left", clickCount: 1, buttons: 1, ...r });
  await c.sleep(1250);
  await c.cdp("Input.dispatchMouseEvent", { type: "mouseReleased", button: "left", clickCount: 1, buttons: 0, ...r });
  await c.settle(500);
  return true;
}
// the admin page, on one of its tabs (batch 308: from admin_six to here, as it was, so topup can use it)
const ad = async (c, tab) => { await c.load("/admin"); if (tab) await c.click(`[data-act="ad-tab"][data-tab="${tab}"]`); };
// batch 308: the three 儲值單 scenes (tu_ad_list, tu_ad_need_note, tu_ad_credited). Each is read back first, on the page and on the
// server; one that did not happen is a "topup: …: <scene> not shot" line and no picture. sent() lists what the fake _post_json was sent
async function adOrders(c, sent, A, B) {
  const miss = (why, ...names) => { for (const n of names) c.report.steps.push(`topup: ${why}: ${n} not shot`); };
  const ALL = ["tu_ad_list", "tu_ad_need_note", "tu_ad_credited"];
  const CREDIT = (no) => `[data-act="topup-ad-credit"][data-no="${no}"]`;
  const has = (sel) => c.ev(`!!document.querySelector(${JSON.stringify(sel)})`);
  const q = (s) => JSON.stringify(s);
  const n0 = (await sent()).length;
  await c.asPlayer("admin");
  await ad(c);
  let up = false;
  for (let t = 0; t <= 5000 && !up; t += 250) { up = await c.ev(`!!S.admin`); if (!up) await c.sleep(250); }
  if (!up) return miss("the admin page did not load", ...ALL);
  if ((await c.click(`[data-act="ad-tab"][data-tab="mall"]`)) !== "ok") return miss("no 商城 tab on the admin page", ...ALL);
  if ((await c.click(ACT("topup-ad-load"))) !== "ok") return miss("no 看儲值單 button", ...ALL);
  const listed = await c.ev(`(() => { const o = S.adTopup; return Array.isArray(o) ? [o.length, document.querySelectorAll(".tpu-ad-os .tpu-ad-o").length] : null; })()`);
  const aBare = !A || !(await has(CREDIT(A)));
  if (listed && listed[0] === n0 && listed[1] === n0 && aBare) await c.shoot("tu_ad_list", { who: "admin" });
  else miss(`the order list did not come as sent (${JSON.stringify(listed)} for ${n0}, the paid one bare ${aBare})`, "tu_ad_list");
  if (!B) return miss("no cancelled order", "tu_ad_need_note", "tu_ad_credited");
  if (!(await has(CREDIT(B)))) return miss("no 補入帳 on the cancelled order", "tu_ad_need_note", "tu_ad_credited");
  const server = () => c.py(`out = [topup['order'](${q(B)})['state'], topup['credited'](${q(B)})]`);
  // no reason: the page says so and asks nothing; the server is not asked
  await c.ev(`(() => { const e = document.getElementById("ad-topup-note"); if (e) e.value = ""; return 1; })()`);
  await c.click(CREDIT(B));
  const page = await c.ev(`[S.adTopupOk === false && !!String(S.adTopupMsg || "").trim(), !!document.querySelector(".ask")]`);
  const before = await server();
  if (page && page[0] && !page[1] && before && before[0] === "failed" && before[1] === false) await c.shoot("tu_ad_need_note", { who: "admin" });
  else {
    miss(`no reason and the page did not stop it (${JSON.stringify(page)}, ${JSON.stringify(before)})`, "tu_ad_need_note");
    if (page && page[1]) await c.click('.ask [data-act="ask-no"]'); // the ask came up: put it away before the next press
  }
  // a reason, set and pressed at once (every drawing of the admin page empties the box), then the ask, then yes
  await c.ev(`(() => { const e = document.getElementById("ad-topup-note"); if (!e) return 0; e.value = "後台查過，這一張付了"; return 1; })()`);
  if ((await c.click(CREDIT(B))) !== "ok") return miss("the 補入帳 button went", "tu_ad_credited");
  let asked = false;
  for (let t = 0; t <= 5000 && !asked; t += 250) { asked = await has(YES); if (!asked) await c.sleep(250); }
  if (!asked || (await c.click(YES)) !== "ok") return miss("no ask after 補入帳 with a reason", "tu_ad_credited");
  const after = await server();
  const shown = await c.ev(`(() => { const o = (S.adTopup || []).find((x) => x.order_no === ${q(B)}); return [S.adTopupOk === true, !!(o && o.credited), !document.querySelector(${q(CREDIT(B))})]; })()`);
  if (after && after[0] === "paid" && after[1] === true && shown && shown.every(Boolean)) await c.shoot("tu_ad_credited", { who: "admin" });
  else miss(`the cancelled order was not credited (${JSON.stringify(after)}, ${JSON.stringify(shown)})`, "tu_ad_credited");
  const n1 = (await sent()).length;
  if (n1 !== n0) c.report.steps.push(`topup: the 儲值單 asked for a token (${n0} -> ${n1})`);
}
const visible = (c, sel) => c.ev(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (!e) return false; const r = e.getBoundingClientRect(); return !!(r.width && r.height); })()`);

export const flows = [
  // batch 233: the made look (mall_buy, stage.look_order made=True) is u3; its pictures go beside the databases before either walk reads
  // a page, because the base and head servers share that folder and main.looks_ver is made from it (stage_lib.look_sheets)
  ["look_sheets", async (c) => { c.log("look sheets", await c.py("out = stage.look_sheets('u3')")); }],
  accounts,
  rich,
  ["prologue", async (c) => {
    // season21 and week7 characters start in the first-minute opening and never see the hut: this one is put there, it is staged, not walked into.
    // a season where arts grow by fighting (Config.arts.fight_practice, stamped) prices 練成 at 10 a point, so 1→3 is 30, past what the hut leaves: top this one up to 40
    c.log("hut", JSON.stringify(await c.py("from tianxia import prologue as pr\nst = chars.load('新人乙'); pr.begin(st, content); st.player.stats['xinde'] = max(st.player.stats.get('xinde', 0), 40); chars.save(st); out = [st.player.location, st.player.stats['xinde']]")));
    await c.asPlayer("p4");
    const walked = [];
    for (let i = 0; i < 24; i++) {
      const m = await c.api("p4", "/api/main");
      const pro = m.json && m.json.prologue;
      if (!pro) break;
      await c.shoot(`pro_${String(i).padStart(2, "0")}`, { who: "p4" });
      // the glowing thing first (a tab already open does not count), then a question being asked, then the first thing the scene offers
      const pressed = await c.ev(`(() => { const vis = (el) => { const r = el.getBoundingClientRect(); return r.width && r.height; };
        const glow = [...document.querySelectorAll(".glow")].find((e) => vis(e) && !e.disabled && !(e.dataset.act === "tab" && e.dataset.tab === S.tab));
        const slotIn = [...document.querySelectorAll('[data-act="slot-in"]')].find(vis);
        const hub = [...document.querySelectorAll('[data-act="forge-hub"]:not([disabled]), [data-act="forge"]:not([disabled])')].find(vis);
        // batch 274: the pill step (glow "pill") since 9541f36e9 (PR #310): the pill button is drawn only in the fold the stamina bar
        // opens (web/app.js stam-help), and nothing glows while it is shut, so open it first; the next round the pill glows
        const pro = (S.main && S.main.prologue) || {};
        const pillShut = (pro.glow || []).includes("pill") && ![...document.querySelectorAll('[data-act="pill"]')].find(vis);
        const stam = pillShut ? [...document.querySelectorAll('.bar.stam[data-act="stam-help"]')].find(vis) : null;
        const pick = stam || slotIn || glow || hub || document.querySelector('[data-act="ask-yes"]') || [...document.querySelectorAll('[data-act="choose"]:not([disabled])')].find(vis);
        if (!pick) return ""; if (window.__qaReseed) window.__qaReseed(); if (pick.click) pick.click(); else pick.dispatchEvent(new MouseEvent("click", { bubbles: true })); return (pick.dataset.act || "") + ":" + (pick.dataset.id || pick.dataset.tab || pick.dataset.op || ""); })()`);
      walked.push(pressed);
      if (!pressed || (walked.length >= 3 && walked.slice(-3).every((x) => x === pressed))) break;  // stuck: how far it got is in the facts
      await c.settle(500);
    }
    c.report.facts.prologue_walk = walked;
    c.log("prologue walked", JSON.stringify(walked));
  }],
  ["map_away", async (c) => {
    await c.asPlayer("p1");
    await c.tab("map");
    await c.shoot("map_there", { who: "p1" });
    await c.tab("jianghu");
    // batch 278: the 江湖新事 invite (and the 改版資訊 sheet after it) sat over every picture from here on (026～ in the AP walk)
    await quietNews(c);
    await c.tab("jianghu");
    await c.shoot("map_away", { who: "p1" });
  }],
  ["divine_form", async (c) => {
    const forge = async () => {
      const pot = await c.py(`out = stage.divine_recipe(chars, content, world, '沈浪')`);
      if (!pot) return null;
      const r = await c.api("p1", "/api/do/smith_forge", pot);
      return { pattern: pot.pattern, status: r.status };
    };
    await c.leave();
    await place(c, "沈浪", "wan_city");
    await c.api("p1", "/api/main");
    await c.api("p1", "/api/choose", { id: "act:smith" });
    const got = await forge();
    c.log("divine", JSON.stringify(got));
    c.report.facts.divine_staged = !!got;
    const rack = async () => { await c.asPlayer("p1"); await c.click('[data-act="shop-tab"][data-tab="rack"]'); };
    await rack();
    const form = await c.ev(`!!document.querySelector("form.naming.divine")`);
    c.report.facts.divine_form = form;
    if (form) {
      await c.shoot("dv_form", { who: "p1" });
      c.log("sent name", await c.fillAndSend("form.naming.divine input[name=name]", "試鋒"));
      await c.settle(800);
      await c.shoot("dv_named", { who: "p1" });
    }
    await c.leave();
    c.log("divine again", JSON.stringify(await forge()));
    await rack();
    await c.step(ACT("shop-divine-keep"), "dv_keep", { who: "p1" });
    await c.leave();
    await c.api("p1", "/api/choose", { id: "smith:back" });
  }],
  ["brew", async (c) => {
    // the brew cell only sits where the rack has none of that tier
    await c.py(`st = chars.load('沈浪'); st.player.furnace_ready = True; st.player.materials.pop('gang_2', None); chars.save(st); out = 1`);
    await place(c, "沈浪", "wan_city");
    await enterShop(c, "p1", "act:smith");
    await c.click('[data-act="shop-tab"][data-tab="forge"]');
    await c.shoot("br_forge", { who: "p1" });
    const mainNow = await c.api("p1", "/api/main");
    c.log("trade", JSON.stringify(((mainNow.json && mainNow.json.shop && mainNow.json.shop.trade) || {}).upgrade || []).slice(0, 400));
    const r = await c.step('[data-act="shop-brew"]:not(.off)', "br_ask", {});
    c.report.facts.brew = r;
    if (r === "ok") await c.step(YES, "br_done", { who: "p1", wait: 800 });
    await c.leave();
    await c.api("p1", "/api/choose", { id: "smith:back" });
  }],
  ["figure_talk", async (c) => {
    await c.leave();
    const given = await c.py(`out = stage.persuade_errand(chars, content, '沈浪', 'luzhi', 'luzhi_persuade')`);
    c.log("errand", JSON.stringify(given));
    c.report.facts.persuade_staged = !!given;
    await c.load("/");
    await c.shoot("fg_at_target", { who: "p1" });
    if (given) {
      // batch 272: an errand: option is neither a place nor a duty: the new 江湖頁 lists it in the 軍務 list's 此地還能 (jhKinds)
      const r = await stepVia(c, CH(`errand:persuade:${given.id}`), DUTY, "fg_persuade_form", {});
      c.report.facts.persuade_button = r;
      if (await c.ev(`!!document.querySelector("#persuade-form")`)) {
        c.log("persuade", await c.fillAndSend("#persuade-form input[name=text]", "放下刀槍回家吧"));
        await c.settle(1500);
        await c.shoot("fg_persuaded", { who: "p1" });
      }
    }
    // talking with a figure, the model on a dead port: the fallback line
    await c.leave();
    await place(c, "沈浪", "luzhi_camp");
    await c.load("/");
    const fig = await c.click('[data-act="fig-open"]');
    c.report.facts.figure_open = fig;
    if (fig === "ok") {
      await c.shoot("fg_open", { who: "p1" });
      const talk = await c.step(ACT("fig-talk"), "fg_talk", { who: "p1", wait: 1500 });
      c.report.facts.figure_talk = talk;
      if (await c.ev(`!!document.querySelector("#free-form input")`)) {
        c.log("said", await c.fillAndSend("#free-form input", "近來可好"));
        await c.settle(2500);
        await c.shoot("fg_talk_fallback", { who: "p1" });
      }
    }
    await c.load("/");
    await c.leave();
    await place(c, "沈浪", "wan_city");
    await c.load("/");
  }],
  ["mall_buy", async (c) => {
    await c.leave();
    await c.py(`out = stage.give_ingots(world, CLOCK['now'], ['沈浪', '白飛'], 50000)`);
    await c.asPlayer("p1");
    const open = async () => { await c.load("/"); await c.click(ACT("mall-open")); };
    await open();
    await c.shoot("ml_shop", { who: "p1" });
    // batch 291: with mall.two_coins on (#358, week7 and season21) give_ingots is 五銖 (gift) and the month card, a custom look and the
    // look market take 元寶 (paid) only. First the grey month card with only 五銖 (tapped, the shopkeeper says why); on a commit where
    // it is not grey (no two coins) it is not shot, one line in the steps
    await open();
    await c.click('[data-act="wb-cat"][data-cat="card"]');
    const OFF = '.mb-sheet .mb-ware.off[data-act="mall-pick"][data-id="card_30"]';
    if (await c.ev(`!!document.querySelector(${JSON.stringify(OFF)})`)) await c.step(OFF, "ml_paid_off", { who: "p1" });
    else c.report.steps.push("mall_buy: the month card is not grey with only 五銖 here, ml_paid_off not shot");
    // then 元寶 the way the game gives them before payments: the admin's 補發 with 元寶 picked (mall_reissue coin paid), a fixed ref
    // (the server makes a random one when none is sent). Turned away (an admin session the identity package does not take): the same
    // ledger line written directly (stage.give_paid)
    await c.leave();
    const paid = [];
    for (const [i, n] of [["0", "沈浪"], ["1", "白飛"]]) {
      const r = await c.api("admin", "/api/do/mall_reissue", { name: n, amount: 50000, note: "qa 補儲值", ref: `qa291paid-${i}`, coin: "paid" });
      const msg = (r.json && r.json.message) || "";
      c.log("reissue", n, r.status, msg.slice(0, 12));
      if (r.status !== 200 || !msg || msg.startsWith("（")) paid.push(n);
    }
    if (paid.length) {
      c.report.steps.push(`mall_buy: the admin route did not give 元寶 to ${paid.length}, written directly`);
      await c.py(`out = stage.give_paid(world, CLOCK['now'], ${JSON.stringify(paid)}, 50000, ref='qa291direct')`);
    }
    await c.py(`out = stage.look_order(world, content, '沈浪', '待撤青衫', CLOCK['now'])`);
    await c.asPlayer("p1");
    await open();
    await c.shoot("ml_two_purse", { who: "p1" });
    // batch 275: the 萬寶閣 redo (web/wanbao.js): the wares are drawn only in a kind pulled up (wb-cat); the month card first (its 領今天的份
    // is then the 眼下 card's gold button), else the first kind with a ware that can be bought
    const WARE = '.mb-sheet .mb-ware[data-act="mall-pick"]:not(.off)';
    const cats = (await c.ev(`[...document.querySelectorAll('[data-act="wb-cat"]')].map((e) => e.dataset.cat)`)) || [];
    for (const k of [...cats.filter((x) => x === "card"), ...cats.filter((x) => x !== "card")]) {
      await open();
      await c.click(`[data-act="wb-cat"][data-cat="${k}"]`);
      if (await c.ev(`!!document.querySelector(${JSON.stringify(WARE)})`)) break;
    }
    const items = await c.ev(`[...document.querySelectorAll('[data-act="mall-pick"]:not([disabled])')].map((e) => e.dataset.id)`);
    c.report.facts.mall_items = (items || []).length;
    const r = await c.step(WARE, "ml_ask", {});
    if (r === "ok") await c.step(YES, "ml_bought", { who: "p1", wait: 800 });
    await open();
    await c.step(ACT("mall-claim"), "ml_claim", { who: "p1", wait: 600 });
    const look = async () => { await open(); await c.click('[data-act="mall-tab"][data-tab="look"]'); };
    await look();
    await c.shoot("ml_look", { who: "p1" });
    // the order still waiting for its pictures can be taken back
    const make = async () => { await look(); await c.click('[data-act="look-seg"][data-seg="mine"]'); await c.click('[data-act="look-sub"][data-sub="make"]'); };
    await make();
    await c.shoot("ml_make", { who: "p1" });
    const w = await c.step(ACT("look-withdraw"), "ml_withdraw_ask", {});
    c.report.facts.look_withdraw = w;
    if (w === "ok") await c.step(YES, "ml_withdrawn", { who: "p1", wait: 700 });
    // one that is made: on the market, sold to the other one
    await c.leave();
    const made = await c.py(`out = stage.look_order(world, content, '沈浪', '上架青衫', CLOCK['now'], made=True)`);
    c.log("made", JSON.stringify(made));
    await make();
    await c.click('[data-act="look-fold"][data-what="sell"]');  // what is not listed yet is folded away
    const sell = await c.step(ACT("look-sell"), "ml_sell_form", {});
    c.report.facts.look_sell = sell;
    if (sell === "ok") await c.step(ACT("market-list"), "ml_listed", { who: "p1", wait: 700 });
    await c.leave();
    await c.asPlayer("p2");
    await c.click(ACT("mall-open"));
    await c.click('[data-act="mall-tab"][data-tab="look"]');
    await c.step('[data-act="look-seg"][data-seg="market"]', "ml_p2_market", { who: "p2" });
    await c.click('[data-act="look-pick"]');
    const buy = await c.step(ACT("market-buy"), "ml_market_ask", {});
    c.report.facts.market_buy = buy;
    if (buy === "ok") await c.step(YES, "ml_market_bought", { who: "p2", wait: 700 });
    await c.load("/");
    await c.click(ACT("mall-open"));
    await c.click('[data-act="mall-tab"][data-tab="look"]');
    await c.click('[data-act="look-seg"][data-seg="mine"]');
    await c.click(`[data-act="look-pick"][data-id="${made && made.look}"]`);
    const wear = await c.step(ACT("look-wear"), "ml_look_wear", { who: "p2" });
    c.report.facts.look_wear = wear;
    await c.asPlayer("p1");
  }],
  // batch 297: the 儲值 page (topup package, Joy #348 and #368). serve.py keeps every call to Xsolla in memory (a made-up token, or a
  // failure while topup["fail"] is set) and points the key file at a made-up one; its hook signs a note and posts it to this server's
  // own /topup/xsolla; driver.mjs fails the page's move to the pay page, so the page stays. Every step that matters is read back: when
  // it did not happen one line is written and its scene is not shot. Three orders, all the admin's: one paid, two not paid.
  ["topup", async (c) => {
    const on = await c.py("out = bool(topup) and topup['on']()");
    if (on !== true) { c.report.steps.push(`topup: no 儲值 here (${on}), nothing shot`); return; }
    const say = (kind) => `(() => { const e = document.querySelector(".tpu-say"); return !!e && typeof TOPUP_SAY !== "undefined" && e.innerText.trim() === TOPUP_SAY[${JSON.stringify(kind)}]; })()`;
    const until = async (expr, ms) => { for (let t = 0; t < ms; t += 500) { if (await c.ev(expr)) return true; await c.sleep(500); } return !!(await c.ev(expr)); };
    const sheet = async () => { await c.load("/"); await c.click(ACT("mall-open")); await c.click(ACT("topup-open")); };
    const packs = () => c.ev(`[...document.querySelectorAll('[data-act="topup-pick"]')].map((e) => e.dataset.id)`);
    const PICK = (id) => `[data-act="topup-pick"][data-id="${id}"]`;
    const back = async (no, kind, name) => { // the pay page sends the browser back to /?topup=<no>
      await c.load(`/?topup=${no}`);
      if (await until(say(kind), 20000)) await c.shoot(name, { who: "admin" });
      else c.report.steps.push(`topup: back with ${no}, no ${kind} line: ${name} not shot`);
    };
    // a plain player: the packs and the 測試 note, then the one line that says only the admin can pay while it is a test
    await c.asPlayer("p1");
    await sheet();
    const ids = (await packs()) || [];
    c.report.facts.topup_packs = ids;
    c.report.facts.topup_sandbox = await c.ev(`!!document.querySelector(".tpu-sandbox")`);
    if (!ids.length) { c.report.steps.push("topup: no packs on 沈浪's sheet, nothing shot"); await c.asPlayer("p1"); return; }
    await c.shoot("tu_sheet", { who: "p1" });
    const [first, second, third] = [ids[0], ids[1] || ids[0], ids[2] || ids[0]];
    if ((await c.step(PICK(second), "tu_ask", { who: "p1" })) === "ok") {
      await c.click(ACT("topup-go"));
      if (await until(`!!document.querySelector(".tpu-say.no")`, 10000)) await c.shoot("tu_blocked", { who: "p1" });
      else c.report.steps.push("topup: 沈浪 pressed 去付款 and no line came back: tu_blocked not shot");
    }
    // the admin: the same sheet, then an order made and the page moved (the move fails in the browser, the 前往 line stays)
    await c.asPlayer("admin");
    await sheet();
    if ((await packs() || []).length) await c.shoot("tu_sheet_admin", { who: "admin" });
    else c.report.steps.push("topup: no packs on the admin's sheet: tu_sheet_admin not shot");
    const sent = async () => (await c.py("out = [s['body']['settings']['external_id'] for s in topup['sent']]")) || [];
    const before = (await sent()).length;
    let A = null;
    if ((await c.click(PICK(second))) === "ok" && (await c.click(ACT("topup-go"))) === "ok") {
      const now = await sent();
      A = now.length === before + 1 ? now[now.length - 1] : null;
      const order = A ? await c.py(`out = topup['order'](${JSON.stringify(A)})`) : null;
      if (order && order.state === "created" && await until(say("going"), 5000)) await c.shoot("tu_going", { who: "admin" });
      else { c.report.steps.push(`topup: the admin's order did not come out created (${JSON.stringify(order)}): tu_going not shot`); A = order && order.state === "created" ? A : null; }
    } else c.report.steps.push("topup: the admin could not pick and press 去付款");
    c.report.facts.topup_order_a = !!A;
    // back from the pay page, nothing paid yet: the waiting line, then the one after 20 tries 3 seconds apart
    if (A) {
      await c.load(`/?topup=${A}`);
      if (await until(say("created"), 20000)) {
        await c.shoot("tu_wait", { who: "admin" });
        if (await until(say("slow"), 100000)) await c.shoot("tu_slow", { who: "admin" });
        else c.report.steps.push("topup: no slow line in 100 seconds: tu_slow not shot");
      } else c.report.steps.push("topup: back with the admin's order, no waiting line: tu_wait not shot");
      // paid: a signed payment note on the public route, read back (204, the order paid, the 元寶 in the ledger)
      const paid = await c.py(`n = topup['note'](${JSON.stringify(A)}); out = [topup['hook'](n), topup['order'](${JSON.stringify(A)})['state'], topup['credited'](${JSON.stringify(A)})]`);
      c.report.facts.topup_paid = paid;
      if (paid && paid[0] === 204 && paid[1] === "paid" && paid[2] === true) await back(A, "paid", "tu_paid");
      else c.report.steps.push(`topup: the payment note did not land (${JSON.stringify(paid)}): tu_paid not shot`);
    }
    // an order made from node (no page to move), then cancelled by Xsolla before it was paid: 沒付成
    const r = await c.api("admin", "/api/topup/order", { pack: first });
    const B = r.status === 200 && r.json && r.json.order_no;
    const cancelled = B ? await c.py(`n = topup['note'](${JSON.stringify(B)}, 'order_canceled'); out = [topup['hook'](n), topup['order'](${JSON.stringify(B)})['state']]`) : null;
    c.report.facts.topup_cancelled = cancelled;
    if (cancelled && cancelled[0] === 204 && cancelled[1] === "failed") await back(B, "failed", "tu_failed");
    else c.report.steps.push(`topup: the second order was not cancelled (${r.status}, ${JSON.stringify(cancelled)}): tu_failed not shot`);
    // the token cannot be had: the order is written 沒付成 and the page says the pay page is out of reach
    await c.py("topup['fail'] = True; out = 1");
    try {
      await sheet();
      const n0 = (await sent()).length;
      if ((await c.click(PICK(third))) === "ok" && (await c.click(ACT("topup-go"))) === "ok" && await until(`!!document.querySelector(".tpu-say.no")`, 10000)) {
        const now = await sent();
        const order = now.length === n0 + 1 ? await c.py(`out = topup['order'](${JSON.stringify(now[now.length - 1])})`) : null;
        if (order && order.state === "failed") await c.shoot("tu_no_link", { who: "admin" });
        else c.report.steps.push(`topup: the failed token did not write the order failed (${JSON.stringify(order)}): tu_no_link not shot`);
      } else c.report.steps.push("topup: no line after a failed token: tu_no_link not shot");
    } finally {
      await c.py("topup['fail'] = False; out = 1");
    }
    // no key file: 還沒開放. The whole server reads the key file each time, so it is pointed back whatever happens
    await c.py("out = topup['use'](topup['missing'])");
    try {
      await sheet();
      if (!((await packs()) || []).length && await c.ev(`S.mallTab === "topup" && !!S.topupData && S.topupData.ready === false`)) await c.shoot("tu_not_ready", { who: "admin" });
      else c.report.steps.push("topup: the sheet with no key file still has packs: tu_not_ready not shot");
    } finally {
      await c.py("out = topup['use'](topup['real'])");
    }
    // batch 308 (Joy 12/02, 儲值 part two): the admin page's 儲值單 under 商城 (web/topup.js topupAdminHtml). 看儲值單 lists every order
    // (POST /api/admin/topup), 補入帳 without a reason is stopped on the page, with one it asks once and credits B (the order Xsolla
    // cancelled; the button stops only refunded orders). Neither route asks Xsolla: the count of what the fake was sent is the same after
    // (n0). The admin's purse keeps B's 元寶 from here on (admin scenes after this draw it).
    await adOrders(c, sent, A, B || null);
    await c.asPlayer("p1");
  }],
  ["admin_six", async (c) => {
    await c.asPlayer("admin");
    await ad(c);
    const tabs = [...new Set(await c.ev(`[...document.querySelectorAll('[data-act="ad-tab"]')].map((b) => b.dataset.tab)`))];
    // the two that need a press held for a second
    for (const op of ["pause_clock", "resume_clock"]) {
      let found = false;
      for (const t of tabs) {
        await ad(c, t);
        if (await visible(c, `[data-act="ad-hold"][data-op="${op}"]`)) {
          found = await hold(c, `[data-act="ad-hold"][data-op="${op}"]`);
          if (found) await c.shoot(`ad_hold_${op}`, { who: "admin" });
          break;
        }
      }
      c.report.facts[`admin_${op}`] = found;
    }
    // fire: needs the select with an event in it
    for (const t of tabs) {
      await ad(c, t);
      if (await visible(c, "#ad-fire")) {
        const r = await c.click(OP("fire"));
        c.report.facts.admin_fire = r;
        if (r === "ok") {
          await c.shoot("ad_fire", { who: "admin" });
          if ((await c.click(YES)) === "ok") { await c.settle(700); await c.shoot("ad_fire_yes", { who: "admin" }); }
        }
        break;
      }
    }
    // the three in the panel of a player looked up by name
    for (const op of ["summon", "give_opportunity", "give_fragment"]) {
      let got = "no panel";
      for (const t of tabs) {
        await ad(c, t);
        if (!(await visible(c, "#ad-player-form input[name=name]"))) continue;
        c.log("lookup", await c.fillAndSend("#ad-player-form input[name=name]", "沈浪"));
        await c.settle(700);
        got = await c.click(OP(op));
        if (got === "ok") {
          await c.shoot(`ad_${op}`, { who: "admin" });
          if ((await c.click(YES)) === "ok") { await c.settle(700); await c.shoot(`ad_${op}_yes`, { who: "admin" }); }
        }
        break;
      }
      c.report.facts[`admin_${op}`] = got;
    }
    await c.load("/");
  }],
  ["fold_mvp", async (c) => {
    await c.leave();
    await c.api("p3", "/api/choose", { id: "growth:balanced" });
    await c.api("p3", "/api/choose", { id: "choice:2" });
    await c.py("out = stage.rich(chars, content, '新人甲', 'yingchuan', level=10)");
    await place(c, "沈浪", "wan_city");
    await place(c, "白飛", "wan_city");
    c.log("start", (await c.api("admin", "/api/do/start_battle", { id: "wancheng_yi" })).status);
    await c.api("p1", "/api/choose", { id: "battle:join:guan" });
    await c.api("p2", "/api/main");
    await c.api("p2", "/api/choose", { id: "battle:join:huang" });
    for (let hop = 0; hop < 6; hop++) {
      await c.py("CLOCK['now'] += 600; out = 1");
      await c.api("admin", "/api/do/fast_forward", { hours: 1 });
      const m = await c.api("p1", "/api/main");
      await c.api("p2", "/api/main");
      if (m.json && m.json.battle_gauge && m.json.battle_gauge.phase === "active") break;
    }
    // far away and not in it: the battlefield folds into one line
    await place(c, "新人甲", "zhuo_county");
    await c.api("p3", "/api/main");
    await c.asPlayer("p3");
    const fold = await c.ev(`!!document.querySelector('[data-act="battle-open"]')`);
    c.report.facts.battle_fold = fold;
    await c.shoot("fold_shut", { who: "p3" });
    if (fold) await c.step('[data-act="battle-open"]', "fold_open", { who: "p3" });
    // the main general of the army badly hurt, shot before the overlay is closed; then a second general falls
    await c.leave();
    await c.py("out = stage.chief_pct(world, 'guan', 0, 25)");
    await c.asPlayer("p1");
    await c.shoot("chief_hurt_guan", { who: "p1" });
    await closeOv(c);
    await c.shoot("chief_hurt_guan_panel", { who: "p1" });
    await c.leave();
    await c.py("out = stage.chief_fall(world, 'guan', 1, '白飛')");
    await c.load("/");
    await c.shoot("chief_fall_guan", { who: "p1" });
    await closeOv(c);
    // the round that just settled has its best: only that round's /api/main says so
    await c.leave();
    const m1 = await c.api("p1", "/api/main");
    const id1 = moveOf(m1, 0);
    if (id1) await c.api("p1", "/api/choose", { id: id1 });
    const m2 = await c.api("p2", "/api/main");
    const id2 = moveOf(m2, 0);
    if (id2) await c.api("p2", "/api/choose", { id: id2 });
    await c.py("CLOCK['now'] += 200; out = 1");
    await c.api("p1", "/api/main");
    await c.py("out = stage.mvp_now(world, '沈浪')");
    const after = await c.api("p1", "/api/main");
    c.report.facts.mvp_round = after.json && after.json.battle_mvp ? after.json.battle_mvp.round : null;
    if (after.json && after.json.battle_mvp) {
      await c.load("/", { keepCards: true });
      await c.shoot("mvp_first", { who: "p1" });
      await c.step(ACT("mvp-close"), "mvp_closed", { who: "p1" });
      await c.step(ACT("mvp-replay"), "mvp_replay", {});
      await c.step(ACT("mvp-again"), "mvp_again", { light: true });
      await c.step(ACT("mvp-close"), null);
    }
    // the closing overlay: six seconds and it is gone, for real this once
    await c.ev(`sessionStorage.setItem("__qa_nohold", "1"); 0`);
    await c.leave();
    for (let hop = 0; hop < 16; hop++) {
      const m = await c.api("p1", "/api/main");
      if (!m.json || !m.json.battle_gauge) break;
      const id = moveOf(m, hop % 3);
      if (id) await c.api("p1", "/api/choose", { id });
      const q = await c.api("p2", "/api/main");
      const idq = moveOf(q, 0);
      if (idq) await c.api("p2", "/api/choose", { id: idq });
      await c.py("CLOCK['now'] += 200; out = 1");
    }
    await c.api("p1", "/api/main");
    await c.load("/", { keepCards: true });
    const auto = await c.ev(`(async () => { const had = !!document.getElementById("bp-ov"); await new Promise((r) => setTimeout(r, 6600)); return { had, after: !!document.getElementById("bp-ov"), hold: window.__qaHold }; })()`);
    c.report.facts.close_overlay = auto;
    await c.ev(`sessionStorage.removeItem("__qa_nohold"); 0`);
    await c.load("/");
  }],
  ["tale_done", async (c) => {
    // the chronicle is written on the wall clock: the scenes after this one should not depend on how far it got
    for (let t = 0; t < 30; t++) {
      const seen = [];
      for (let id = 1; id < 8; id++) { const r = await c.api("p1", `/api/tale/${id}`); seen.push(r.json && r.json.status); }
      if (!seen.includes("pending")) break;
      await c.sleep(1000);
    }
  }],
  x_week2,
  ["week_card", async (c) => {
    // the letter card covers the strip; the step card only shows for someone with a step to take
    let who = "p1";
    for (const w of ["p1", "p2", "p3", "p4"]) {
      const m = await c.api(w, "/api/main");
      const steps = m.json && m.json.week_card && m.json.week_card.steps;
      c.log("week steps", w, JSON.stringify((steps || []).map((s) => s.kind)));
      if (steps && steps.length) { who = w; break; }
    }
    await c.asPlayer(who);
    await c.declineLetters(who);
    await c.shoot("wk_clean", { who });
    // on a phone the first-screen fit folds the card away; on a wide window it stays
    const wide = async () => { await c.setView(c.VIEWS[2], 1); await c.stable(c.VIEWS[2][1]); };
    await wide();
    await c.step('[data-act="wk"][data-id="step"]', "wk_step_open", { who });
    await wide();
    const next = await c.step(ACT("wk-next"), "wk_next", { who });
    c.report.facts.wk_next = next;
    await wide();
    const hide = await c.step('[data-act="wk-hide"][data-id="card"]', "wk_hide_card", { who });
    c.report.facts.wk_hide_card = hide;
    await c.load("/");
    await c.step('[data-act="wk-hide"][data-id="strip"]', "wk_hide_strip", { who });
    await c.load("/");
  }],
  // Batch 272: the new 江湖頁's own buttons (web/jianghu.js registerClicks) that the rounds' clicks do not reach on their way.
  // Before ring (it leaves 沈浪 in the arena's fight); the far road (jh-go) sets out last, and 沈浪 is put back after it.
  ["jh_page", async (c) => {
    await c.leave();
    await c.asPlayer("p1"); // week_card may have left the browser on another account
    await place(c, "白飛", "yingchuan_wilds");
    await place(c, "沈浪", "yingchuan_wilds");
    await c.api("p2", "/api/main");
    await c.load("/");
    // no figure here and a 俠客: the crowd card pulls up the people list
    await c.step(SHEET("people"), "jh_people", { who: "p1" });
    await c.step('.jh-sheet .top-row [data-act="jh-sheet"]', "jh_sheet_close", { light: true });
    await place(c, "沈浪", "wan_city");
    await c.load("/");
    // #344 (2026-11-29) took #338 back: every page draws the strip laid over its picture again (jhStatusHtml, header.jh-st), so the three
    // scenes batch 275 moved to the shell's header.top are walked on the page's own strip (PM, at the merge)
    await c.step(`.jh-st ${SHEET("stam")}`, "jh_stam_sheet", {});
    await c.load("/");
    await c.step('.jh-st .jh-me[data-act="hero-attrs"]', "top_attrs", { light: true });
    await c.load("/");
    await c.step('.jh-st .jh-gear[data-act="sheet"]', "top_sheet", { light: true });
    await c.load("/");
    // batch 275 (#337): the 眼下 card's second button is jh-ack for what only tells you (本週, 名聲), jh-later for the rest
    const alt = await c.ev(`(() => { const b = document.querySelector('.jh-eye [data-act="jh-later"], .jh-eye [data-act="jh-ack"]'); return b ? b.dataset.act : ""; })()`);
    c.report.facts.jh_eye_alt = alt;
    if (alt === "jh-ack") { await c.step('.jh-eye [data-act="jh-ack"]', "jh_ack", { light: true }); await c.load("/"); }
    await c.step('.jh-eye [data-act="jh-later"]', "jh_later", { light: true });
    await c.step(EYE, "jh_eye", {});
    await c.step(ACT("jh-wait"), "jh_wait", { light: true });
    await c.load("/");
    await c.click(SHEET("road"));
    await c.step(ACT("jh-map"), "jh_map", {});
    await c.load("/");
    await c.py("import builtins; st = chars.load('沈浪'); builtins._qa_stamina = st.player.stamina; st.player.stamina = 0; chars.save(st); out = 1");
    await c.load("/");
    await c.step('[data-act="jh-stam"]', "jh_stam", {});
    await c.py("import builtins; st = chars.load('沈浪'); st.player.stamina = builtins._qa_stamina; chars.save(st); out = 1");
    await c.load("/");
    await c.click(SHEET("road"));
    await c.step(ACT("jh-go"), "jh_go", { who: "p1", wait: 800 });
    await place(c, "沈浪", "wan_city");
    await c.load("/");
  }],
  ["ring", async (c) => {
    await c.leave();
    await place(c, "白飛", "wan_city");
    await c.api("p2", "/api/main");
    await c.api("p2", "/api/choose", { id: "act:arena" });
    await c.api("p2", "/api/choose", { id: "arena:join" });
    await c.api("p2", "/api/choose", { id: "arena:back" });
    await place(c, "沈浪", "wan_city");
    await enterShop(c, "p1", "act:arena");
    await c.step(CH("arena:join"), "ring_joined", { who: "p1" });
    const opts = await c.api("p1", "/api/main");
    c.log("arena options", JSON.stringify((opts.json.options || []).map((o) => o.id + (o.enabled ? "" : "!"))).slice(0, 300));
    await c.step('[data-act="choose"][data-id^="arena:fight"]:not([disabled])', "ring_fight", { who: "p1" });
    // the canvas does not compare by pixels: the DOM, and whether it drew anything (facts.canvas on each scene)
    const drew = await c.ev(`(() => { const e = document.getElementById("ring-stage"); return e ? [e.width, e.height] : null; })()`);
    c.report.facts.ring_stage = drew;
    await c.step(CH("arena:強攻"), "ring_round", { who: "p1", wait: 900 });
    await c.load("/");
  }],
];
