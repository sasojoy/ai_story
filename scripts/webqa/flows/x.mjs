// What the main walk did not reach: seals, gear, sorties, crafting from the panel, the push prompts. Wave B's round 3.
import { CH, CHP, ACT, place, UI, ACCOUNTS, accounts, rich, EYE, DUTY, SHEET, stepVia, guideShut, hero, SHOP_OUT, news as newsPart, quietNews, smith, forgeDivine } from "./common.mjs";

export { ACCOUNTS };
export const x_week2 = ["x_week2", async (c) => {
    await c.leave(); // batch 233: no polling page while the week turns (main.mjs week2 says why)
    c.log("ff", (await c.api("admin", "/api/do/fast_forward", { hours: 200 })).status);
    for (const [w] of ACCOUNTS) await c.api(w, "/api/main");
    for (let i = 0; i < 8; i++) await c.api("admin", "/api/do/cancel_battle", {});
    await place(c, "沈浪", "wan_city");
    await place(c, "白飛", "wan_city");
    await c.api("p2", "/api/main");
    await c.asPlayer("p1");
    await quietNews(c); // batch 278: the 江湖新事 invite and the 改版資訊 sheet sat over every round that walks this (v, x, extra, y, z)
    await c.shoot("x_j", { who: "p1" });
  }];
export const flows = [
  accounts,
  rich,
  x_week2,
  ["x_jianghu", async (c) => {
    await c.load("/");
    await c.step('[data-act="wk"][data-id="why"]', "x_wk_why", { who: "p1" });
    await c.step(ACT("sides-first"), "x_sides_first", {});
    await c.step(ACT("wk-next"), "x_wk_next", {});
    await c.load("/");
    await c.step('[data-act="wk"][data-id="step"]', "x_wk_step", {});
    await c.step(ACT("wk-next"), "x_wk_next2", {});
    await c.load("/");
    await c.step(ACT("wk-hide"), "x_wk_hide", { who: "p1" });
    await c.load("/");
    await c.step(ACT("calls-more"), "x_calls", { who: "p1" });
    await c.crawl("xc", async () => { await c.load("/"); await c.click(ACT("calls-more")); }, ["opt-why", "fronts-help", "front-more"], { total: 4, cap: 2 });
    await c.load("/");
    // batch 301: with 大勢 on (#375) 大勢 is the 眼下 card's first thing; 老石's 收起 is on the card only while he is first (common.mjs guideShut).
    // batch 308: the four old guide steps (guide-more, guide-next, guide-open, guide-ack) went: the old page's guide box is not drawn on the
    // new 江湖頁 and 老石's briefing does not end, so both sides found them missing every walk; guideShut is what this guide has
    await guideShut(c, "x_guide_shut", { who: "p1" });
  }],
  ["x_news", async (c) => {
    const news = async () => { await c.load("/"); await c.tab("news"); };
    await news();
    await c.shoot("x_news", { who: "p1" });
    await c.crawl("xn", news, ["news", "jw-open", "jw-close", "board", "board-card", "report-list", "report"], { depth: 3, total: 26, cap: 8 });
    // batch 110: 〈天下形勢〉 (web/territory_acts.js) only shows in a season that has it (main.xingshi); walk it when it is there, say so when not
    await news();
    // batch 275: 戰況 is a plaque on the redone 見聞頁 (jianwen); 形勢 rides in it when the season has it
    await newsPart(c, "reports");
    // batch 111: 形勢 has no segment of its own since the news page redo; it is a card on 戰況 (web/news.js newsXingshiHtml), opened by its summary
    // batch 275: on the redone page it is 天下形勢 at the foot of 戰況, opened by 讀全篇 (jw-more xs), fetched after the reports
    const XS = '.nw-xs .nw-xs-top > summary, .jw-sheet [data-act="jw-more"][data-key="xs"]';
    let xs = false;
    for (let i = 0; i < 20 && !xs; i++) {
      xs = await c.ev(`!!document.querySelector(${JSON.stringify(XS)})`);
      if (!xs) await c.sleep(150);
    }
    c.log("xingshi seg", xs);
    if (xs) await c.step(XS, "x_news_xingshi", { who: "p1", wait: 600 });
    await c.load("/");
    await c.tab("practice");
    await c.step('[data-act="news"]', "x_self_news", { who: "p1" });
  }],
  ["x_seal", async (c) => {
    await c.py(`
from tianxia.features.seal import seal
name = '沈浪'
def _give(shared):
    reg = seal.filled(shared.seal, content)
    shard = reg.shards[next(iter(content.seal))]
    shard.state, shard.holder, shard.since_season = 'held', name, shared.season_number
    seal.log(reg, shared.season_number, 'assign', shard=shard.id, holder=name)
world.mutate(_give)
out = 1`);
    await c.api("p1", "/api/main");
    await c.load("/");
    const m = await c.api("p1", "/api/main");
    c.log("seal status", JSON.stringify(m.json.status.seal || null).slice(0, 300));
    await c.ev(`(() => { const e = document.querySelector(".seal-card"); if (e) e.scrollIntoView({ block: "center" }); return !!e; })()`);
    await c.shoot("x_seal_card", { who: "p1" });
    await c.step(ACT("seal-act-go"), "x_seal_go", { who: "p1", wait: 800 });
    await c.step(ACT("seal-act"), "x_seal_act", {});
    await c.step(ACT("seal-side"), "x_seal_side", {});
    await c.step(ACT("seal-pick"), "x_seal_pick", {});
    await c.step('[data-act="ask-no"]', "x_seal_pick_no", { light: true });
    await c.step(ACT("seal-act-close"), "x_seal_act_close", { light: true });
    await c.py(`
from tianxia.world_state import SealDuel, SealSide
def side(name):
    return SealSide(name=name, power=80.0, scores={'強攻': 60.0, '固守': 60.0, '奇襲': 60.0}, role='', hp=300.0, hp_cap=300.0, last_seen=CLOCK['now'])
def fn(shared):
    shared.seal_duels = [SealDuel(id='7:chishou', shard=next(iter(content.seal)), record=7, where='長社火攻', phase='active', starts_real=CLOCK['now'], opened_real=CLOCK['now'], challenger=side('白飛'), holder=side('沈浪'), cap=0.25)]
world.mutate(fn)
out = 1`);
    const d = await c.api("p1", "/api/main");
    c.log("seal_duel", JSON.stringify(d.json.status.seal_duel || null).slice(0, 300), JSON.stringify(d.json.options.map((o) => o.id).filter((x) => x.startsWith("seal:"))));
    await c.load("/");
    await c.ev(`(() => { const e = document.querySelector(".seal-duel"); if (e) e.scrollIntoView({ block: "center" }); return !!e; })()`);
    await c.shoot("x_seal_duel", { who: "p1" });
    await c.step(CHP("seal:"), "x_seal_duel_move", { who: "p1" });
    await c.api("p2", "/api/main");
    await c.asPlayer("p2");
    await c.shoot("x_seal_duel_p2", { who: "p2" });
    await c.asPlayer("p1");
    await c.py("def fn(shared):\n    shared.seal_duels = []\nworld.mutate(fn)\nout = 1");
    await c.api("p1", "/api/main");
  }],
  ["x_gear", async (c) => {
    const gear = async (key) => { await c.load("/"); await hero(c, "gear"); await c.click(`[data-act="hero-node"][data-kind="gear"][data-key="${key}"]`); };
    for (const key of ["weapon", "armor", "mount", "treasure"]) {
      await gear(key);
      await c.shoot(`x_gear_${key}`, { who: "p1" });
      await c.step(ACT("rack-all"), `x_gear_${key}_all`, { light: true });
    }
    await gear("weapon");
    await c.step(ACT("wield"), "x_gear_wield", { who: "p1" });
    await gear("armor");
    await c.step(ACT("wield"), "x_gear_wield_armor", { who: "p1" });
    await gear("treasure");
    await c.step(ACT("seal-act"), "x_gear_seal_act", {});
    await c.step(ACT("seal-side"), "x_gear_seal_side", {});
    await c.step(ACT("seal-pick"), "x_gear_seal_pick", {});
    await c.step('[data-act="ask-no"]', "x_gear_seal_no", { light: true });
    await gear("weapon");
    await c.step(ACT("dismantle"), "x_gear_dismantle", {});
    await c.step('[data-act="ask-no"]', "x_gear_dismantle_no", { light: true });
    await c.load("/");
  }],
  ["x_sortie", async (c) => {
    await c.py(`
from tianxia import conquest
with world.db.transaction():
    world.mutate_season(lambda s: conquest.flip(s, content, 'yingshui', 'huang'))
st = chars.load('沈浪'); st.player.stamina = 240; st.player.sortie_cooldown_until = 0; st.player.sorties_today = 0; chars.save(st); out = 1`);
    await place(c, "沈浪", "yingshui");
    await place(c, "白飛", "yingshui");
    await c.api("p2", "/api/main");
    await c.load("/");
    await c.shoot("x_so_here", { who: "p1" });
    await c.step(ACT("sortie-open"), "x_so_open", { who: "p1" });
    for (const r of [0, 1, 2]) await c.step(`[data-act="sortie-move"][data-round="${r}"]:not([disabled])`, `x_so_move${r}`, { light: true });
    await c.step(ACT("sortie-send"), "x_so_send", { who: "p1", wait: 700 });
    await c.load("/");
    await c.shoot("x_so_sent", { who: "p1" });
    await c.asPlayer("p2");
    await c.shoot("x_so_p2", { who: "p2" });
    await c.step(ACT("sortie-answer"), "x_so_p2_answer", { who: "p2" });
    await c.step(ACT("sortie-join"), "x_so_p2_join", { who: "p2" });
    for (const r of [0, 1, 2]) await c.step(`[data-act="sortie-move"][data-round="${r}"]:not([disabled])`, `x_so_p2_move${r}`, { light: true });
    await c.step(ACT("sortie-send"), "x_so_p2_send", { who: "p2", wait: 700 });
    await c.asPlayer("p1");
    await c.py("CLOCK['now'] += 900; out = 1");
    await c.api("admin", "/api/do/fast_forward", { hours: 1 });
    await c.api("p1", "/api/main");
    await c.load("/");
    await c.shoot("x_so_result", { who: "p1" });
    await stepVia(c, ACT("rounds-more"), SHEET("fight"), "x_so_rounds", {}); // batch 272: in 全部戰報 on the new page's fight page
    await c.load("/");
    await c.step(ACT("sortie-far"), "x_so_far", { who: "p1" });
    await place(c, "沈浪", "yingchuan_wilds");
    await c.load("/");
    // batch 272: 巡哨 (act:duty) is a row of the new 江湖頁's 軍務 list (web/jianghu.js jhKinds, jh-sheet duty)
    await stepVia(c, CH("act:duty"), DUTY, "x_so_duty", { who: "p1" });
    await c.load("/");
    // batch 233: with 江湖錄's 進行中 on (#267) the 要事 card is not drawn; a player opens the 事 seal of the 進行中 line (web/codex.js codexTrackHtml)
    // batch 272: the new 江湖頁 draws no 進行中 line; the same list (tkItems) is the 眼下 card's 另有 N 件 (jh-sheet eye)
    await c.step(EYE, "x_so_tk_open", {});
    await place(c, "沈浪", "wan_city");
  }],
  ["x_craft", async (c) => {
    const craft = async () => { await c.load("/"); await hero(c, "arts"); await c.click('[data-act="tab"][data-tab="craft"]'); }; // batch 273: craft's entry is in the arts part
    await craft();
    await c.step(ACT("pot-open"), "x_cr_pot", {});
    await c.step('[data-act="pick"][data-id="feng"]', "x_cr_pick1", {});
    await c.step('[data-act="pick"][data-id="huo"]', "x_cr_pick2", {});
    await c.step(ACT("art-filter"), "x_cr_filter", { light: true });
    await c.step(ACT("craft-ok"), "x_cr_ok", { who: "p1" });
    await c.step(ACT("forge"), "x_cr_forge", { who: "p1", wait: 3000 });
    await c.step(ACT("switch"), "x_cr_switch", { who: "p1" });
    await c.step(ACT("craft-ok"), "x_cr_ok2", { who: "p1" });
    await craft();
    await c.step(ACT("secret-book"), "x_cr_secret", {});
    await c.step(ACT("secret-close"), "x_cr_secret_close", { light: true });
    await c.load("/");
    await hero(c, "arts");
    await c.step(ACT("create-open"), "x_ct_open", { who: "p1" });
    await c.step('[data-act="create-kind"]:not(.on)', "x_ct_kind", {});
    await c.step(ACT("create-pick"), "x_ct_pick", {});
    await c.step(ACT("create-begin"), "x_ct_begin", { who: "p1", wait: 1200 });
    await c.load("/");
    await c.shoot("x_ct_form", { who: "p1" });
    await c.step(ACT("create-preset"), "x_ct_preset", {});
    await c.step(ACT("create-pose"), "x_ct_pose", {});
    await c.ev(`(() => { for (const i of document.querySelectorAll("textarea, .cr-intent input, input[type=text]")) { const r = i.getBoundingClientRect(); if (r.width) { i.value = "一招破萬軍，不留後手"; i.dispatchEvent(new Event("input", { bubbles: true })); } } return 1; })()`);
    await c.step(ACT("create-intent"), "x_ct_intent", { who: "p1", wait: 3000 });
    await c.load("/");
    await c.shoot("x_ct_after_intent", { who: "p1" });
    await c.step(ACT("create-reread"), "x_ct_reread", { wait: 2500 });
    await c.step(ACT("create-name"), "x_ct_name", { who: "p1", wait: 2500 });
    await c.step(ACT("create-reroll"), "x_ct_reroll", { who: "p1", wait: 2500 });
    await c.step(ACT("create-back"), "x_ct_back", { who: "p1" });
    await c.step(ACT("create-cancel"), "x_ct_cancel", { who: "p1" });
    await c.step('[data-act="ask-yes"]', "x_ct_cancel_yes", { who: "p1" });
    await c.step(ACT("create-close"), "x_ct_close", { who: "p1" });
    await c.load("/");
  }],
  ["x_smith", async (c) => {
    // batch 278: stage.rich leaves every material at 9, and the 熬 cell is drawn only for a tier the bag has none of (web/smithy.js
    // brewRowHtml): 沈浪 lends the shop his 二階剛 for the brew (the way extra's brew does) and has them back after it
    const kept = await c.py("st = chars.load('沈浪'); out = st.player.materials.pop('gang_2', 0); chars.save(st)");
    // the 神器譜's cells are buttons only for what was forged this season: 白飛 forges two (both 沿用譜名), so two cells open
    const forged = [await forgeDivine(c, "p2", "白飛"), await forgeDivine(c, "p2", "白飛")].filter(Boolean).length;
    c.report.facts.x_divine_forged = forged;
    await c.py("out = stage.place(chars, '沈浪', 'wan_city')");
    await c.load("/");
    await c.click(CH("act:smith"));
    await c.step('[data-act="shop-tab"][data-tab="forge"]', "x_sm_forge", {});
    await c.step('[data-act="shop-brew"]', "x_sm_brew", {});
    // the 熬 cell's slip is the ask layer (brewAskHtml): its 熬 is ask-yes (there is no .shop-brew-go)
    await c.step('.ask [data-act="ask-yes"]', "x_sm_brew_go", { who: "p1", wait: 800 });
    if (Number(kept) > 0) await c.py(`st = chars.load('沈浪'); st.player.materials['gang_2'] = ${Number(kept)}; chars.save(st); out = 1`);
    await c.load("/");
    await c.step('[data-act="shop-tab"][data-tab="divine"]', "x_sm_divine", {});
    await c.step('[data-act="dv-cell"]', "x_sm_dv1", {});
    // the last cell that opens, not a fixed fourth one: with fewer than two there is no second picture (not reached), and the steps say so
    const n = await c.ev(`(() => { const s = [...document.querySelectorAll('[data-act="dv-cell"]')]; if (s.length > 1) s[s.length - 1].click(); return s.length; })()`);
    if (n > 1) {
      await c.settle(300);
      await c.shoot("x_sm_dv2", {});
    } else c.report.steps.push(`x_sm_dv2 not shot: ${n} 神器譜 cell(s) open`);
    // 鑄譜 (book-open) sits in the 打造 part, not the 神器 one
    await smith(c, "forge");
    await c.step('.tp-sheet [data-act="book-open"]', "x_sm_book", {});
    await c.load("/");
    await c.step(SHOP_OUT, "x_sm_left", { who: "p1" }); // batch 275: the 鐵匠鋪's way out is .tp-out
    await c.load("/");
  }],
  ["x_push", async (c) => {
    await c.cdp("Browser.grantPermissions", { permissions: ["notifications"], origin: c.PAGE });
    await c.load("/");
    await c.click(ACT("sheet"));
    await c.shoot("x_push_sheet", {});
    await c.step("#push-on", "x_push_on", { wait: 4000 });
    await c.step(ACT("push-test"), "x_push_test", { wait: 1200 });
    await c.step("#push-on", "x_push_off", { wait: 1500 });
    await c.load("/");
    await c.click(ACT("sheet"));
    await c.step(ACT("push-how"), "x_push_how", {});
    await c.step(ACT("push-yes"), "x_push_how_yes", { wait: 2500 });
    await c.step(ACT("push-how-back"), "x_push_how_back", { light: true });
    await c.step(ACT("sheet-close"), "x_push_close", { light: true });
    await c.load("/");
  }],
  ["x_peer", async (c) => {
    await place(c, "白飛", "wan_city");
    // batch 281: web/titles.js was reached only in main and extra. 白飛 forged two divine originals in x_smith, both into the rack (the
    // slot was not empty): he puts one on through the public route, and the /api/main below is the sync that wears 神器之主 (titles on_sync)
    const divine = (await c.py("out = stage.divine_originals(chars, world, '白飛')")) || [];
    if (divine.length) await c.api("p2", "/api/menxia/wield", { weapon: divine[0] });
    await c.api("p2", "/api/main");
    c.report.facts.x_title = await c.py("st = chars.load('白飛'); out = (getattr(st.player, 'titles_worn', None) or {}).get('name', '')");
    await c.load("/");
    const open = async () => { await c.load("/"); await c.click(ACT("peer")); };
    await open();
    await c.shoot("x_peer", { who: "p1" });
    // the seal drawn by web/titles.js (titleSeal) on the peer card: shot only when one is shown, like every wait since batch 278
    if (await c.ev(`[...document.querySelectorAll(".ttl-seal")].some((e) => e.getClientRects().length > 0)`)) await c.shoot("x_peer_seal", { light: true });
    else c.report.steps.push("x_peer_seal not shot: no title seal");
    await c.step(ACT("renown-peer"), "x_peer_renown", {});
    await c.crawl("xp", open, ["peer-pick", "peer-act", "peer-answer", "mt-zoom-peer", "renown-peer"], { total: 10, cap: 6, who: "p1" });
    await c.asPlayer("p2");
    await c.shoot("x_peer_p2", { who: "p2" });
    await c.step(ACT("peer-answer"), "x_peer_answer", { who: "p2" });
    await c.asPlayer("p1");
  }],
  // batch 308: the experience bar's "經驗 +N" (web/jianghu.js jhXpHtml, Joy 12/02), the one scene that shows it. Every other scene keeps
  // the bar at rest (driver.mjs XP_AT_REST). The order is fixed: the page draws the lower number, the accessor comes off this document
  // only, the server is given more experience (not a level), the page draws again, the DOM is read back, the shot with reduced motion
  // off, and in the finally the motion back, the experience back, the accessor back, a load. No load between taking the accessor off and
  // the shot: a new document has it again and has forgotten S.jhXp.
  ["x_xp", async (c) => {
    const miss = (why) => { c.report.steps.push(`x_xp_gain not shot: ${why}`); };
    await c.asPlayer("p1");
    const read = async () => { const s = ((await c.api("p1", "/api/main")).json || {}).status || {}; return [s.level, s.exp]; };
    const [lv, exp] = await read();
    const bars = await c.ev(`[...document.querySelectorAll(".jh-xp")].map((e) => e.closest("#top .top-ink") ? "top" : "picture")`);
    c.log("xp bars", JSON.stringify(bars), lv, JSON.stringify(exp));
    if (!exp || !bars || !bars.length) return miss(`no bar or the top level (${JSON.stringify(exp)}, ${JSON.stringify(bars)})`);
    const have = exp.have | 0, need = exp.need | 0;
    const gain = Math.floor((need - have) / 3);
    if (gain < 1) return miss(`no room below the next level (${have}/${need})`);
    const setExp = (n) => c.py(`st = chars.load('沈浪'); st.player.member.exp = ${n}; chars.save(st); out = st.player.member.exp`);
    let live = false;
    try {
      const seen = await c.ev(`(() => { const x = S.jhXp; return x ? [x.lv, x.have] : null; })()`);
      if (!seen || seen[0] !== lv || seen[1] !== have) return miss(`the page did not draw ${lv}/${have} first (${JSON.stringify(seen)})`);
      live = await c.xpLive();
      if (!live) return miss("the accessor did not come off");
      let wrote = false;
      for (let i = 0; i < 3 && !wrote; i++) {
        await setExp(have + gain);
        const [lv2, exp2] = await read();
        wrote = lv2 === lv && !!exp2 && (exp2.have | 0) === have + gain;
      }
      if (!wrote) return miss(`the server did not keep ${have + gain}`);
      await c.ev("(async () => { applyMain(await api('/api/main')); return 1; })()");
      await c.settle(200);
      const dom = await c.ev(`[...document.querySelectorAll(".jh-xp")].map((e) => { const up = e.querySelector(".jh-xp-up"); const st = e.getAttribute("style") || "";
        return e.classList.contains("grow") && st.includes("--w0:") && st.includes("--xd:-0ms") && !!up && !up.classList.contains("lv") && up.textContent.includes(${JSON.stringify(String(gain))}); })`);
      if (!dom || !dom.length || !dom.every(Boolean)) return miss(`the bar did not grow (${JSON.stringify(dom)})`);
      await c.setMotion("no-preference");
      if (await c.ev(`matchMedia("(prefers-reduced-motion: reduce)").matches`) !== false) return miss("reduced motion did not come off");
      await c.shoot("x_xp_gain", { who: "p1" });
      await c.setMotion("reduce");
      if (await c.ev(`matchMedia("(prefers-reduced-motion: reduce)").matches`) !== true) c.report.steps.push("FLOW x_xp reduced motion did not come back after x_xp_gain");
    } finally {
      await c.setMotion("reduce");
      const back = await setExp(have);
      const [, expBack] = await read();
      if (back !== have || !expBack || (expBack.have | 0) !== have) c.report.steps.push(`FLOW x_xp the experience did not go back to ${have} (${back}, ${JSON.stringify(expBack)})`);
      await c.xpRest(); // on this document again (a no-op when it never came off); load() asks XP_PROBE once more on the next one
      await c.load("/");
    }
  }],
];
