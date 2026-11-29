// Melting for real, walking for real. Wave B's round 6.
import { CH, CHP, ACT, place, ACCOUNTS, accounts, rich, hero, XK, SHEET, EYE, stepVia } from "./common.mjs";
import { x_week2 } from "./x.mjs";

export { ACCOUNTS };
export const flows = [
  accounts,
  rich,
  x_week2,
  ["v_melt", async (c) => {
    await place(c, "沈浪", "wan_city");
    const prac = async () => { await c.load("/"); await hero(c, "arts"); }; // batch 273: the arts plaque of the new 俠客頁
    await prac();
    await c.step('[data-act="mx"][data-op="practice"]:not([disabled])', "v_practice_go", { who: "p1", wait: 800 });
    await prac();
    await c.step(ACT("melt-mode"), "v_melt_mode", {});
    await c.step('[data-act="melt-pick"]:not([disabled])', "v_melt_pick", {});
    await c.step('[data-act="melt-pick-ins"]:not([disabled])', "v_melt_pick_ins", {});
    await c.step(ACT("melt-open"), "v_melt_open", {});
    await c.step(ACT("melt-go"), "v_melt_go", {});
    await c.step('[data-act="ask-yes"]', "v_melt_yes", { who: "p1", wait: 800 });
    await c.load("/");
    await c.tab("practice");
    await c.shoot("v_melt_after", { who: "p1" });
  }],
  ["v_move", async (c) => {
    await place(c, "沈浪", "wan_city");
    await c.load("/");
    // batch 272: 行路 pulls up the new 江湖頁's road list (jh-sheet road); it has no 步行/疾行 switch (web/jianghu.js jhRoadBody), so the
    // two move-mode steps find nothing there; they stay for a page that draws the switch again
    await c.step('[data-act="jh-sheet"][data-sheet="road"]', "v_wheel", { who: "p1" });
    await c.step('[data-act="move-mode"][data-mode="dash"]', "v_mode_dash", { who: "p1" });
    await c.step('[data-act="move-mode"][data-mode="walk"]', "v_mode_walk", { who: "p1" });
    await c.step(CH("move:yu_river"), "v_leave", { who: "p1", wait: 700 });
    await c.load("/");
    await c.shoot("v_on_road", { who: "p1" });
    await c.step('[data-act="choose"][data-id^="act:"]:not([disabled])', "v_on_road_act", { who: "p1" });
    await c.load("/");
    await c.tab("map");
    await c.shoot("v_on_road_map", { who: "p1" });
    await c.api("admin", "/api/do/fast_forward", { hours: 6 });
    await c.api("p1", "/api/main");
    await c.load("/");
    await c.shoot("v_arrived", { who: "p1" });
    // and the quick way from the map card
    await c.tab("map");
    await c.step('[data-act="map-place"][data-id="xinye"]', "v_map_card", {});
    await c.step('[data-act="map-travel"][data-mode="dash"]', "v_map_dash", { who: "p1", wait: 800 });
    await c.load("/");
    await c.shoot("v_map_dash_after", { who: "p1" });
  }],
  // Batch 275: 地方大事 (difang, on in week7 and season21): this week's one affair, opened by the first sync of the week in one region. 沈浪 is
  // put at its place (stage.difang_here), 白飛 outside its region: hers is a row in 在等的 (the 眼下 list) that only shows how far it got.
  ["v_difang", async (c) => {
    const here = await c.py("out = stage.difang_here(chars, content, world, '沈浪')");
    c.log("difang", JSON.stringify(here));
    c.report.facts.difang = here ? here.affair : null;
    if (!here) return;
    const away = await c.py("out = stage.difang_away(chars, content, world, '白飛')");
    c.log("difang away", away);
    await c.api("p1", "/api/main");
    await c.asPlayer("p1");
    await stepVia(c, SHEET("difang"), EYE, "v_df_open", { who: "p1" });
    await c.step(CH("difang:go"), "v_df_go", { who: "p1", wait: 600 });
    await c.step(CHP("difang:pick:"), "v_df_pick", { who: "p1", wait: 600 });
    await c.step(ACT("df-help"), "v_df_help", { light: true });
    // the third act one share short: the next strike ends it, then the reward is picked
    c.log("difang fill", JSON.stringify(await c.py("out = stage.difang_fill(world)")));
    const open = async () => { await c.load("/"); await stepVia(c, SHEET("difang"), EYE, null); };
    await open();
    await c.shoot("v_df_act3", { who: "p1" });
    await c.step(CHP("difang:strike:"), "v_df_strike", { who: "p1", wait: 600 });
    await open();
    await c.step(CHP("difang:claim:"), "v_df_claim", { who: "p1", wait: 600 });
    if (away) {
      await c.asPlayer("p2");
      await c.step(EYE, "v_jh_waits", { who: "p2" });
      await c.step(`.jh-sheet ${SHEET("difang")}`, "v_df_away", { who: "p2" });
      await c.asPlayer("p1");
    }
  }],
  // Batch 275: 門派論劍 (lunjian, on in week7 and season21): only someone in a sect has it. 沈浪 joins one (stage.sect; the 俠客頁's 師門
  // plaque comes with it), then the clock goes the way an admin's fast forward does: before the last day's draw (sign), past the draw
  // (drawn: the plan form, a ready plan, a swap), past the fight and the wait for the judge (fought: the bouts).
  ["v_lunjian", async (c) => {
    const sid = await c.py("out = stage.sect(chars, content, '沈浪')");
    c.log("sect", sid);
    c.report.facts.sect = sid;
    if (!sid) return;
    await c.api("p1", "/api/main");
    await c.load("/");
    await c.tab("practice");
    await c.step(XK("sect"), "xk_sect", { who: "p1" });
    const when = async () => c.py("out = stage.lunjian_when(content, world)");
    const ff = async (hours) => {
      if (hours > 0) c.log("ff", hours, (await c.api("admin", "/api/do/fast_forward", { hours })).status);
      for (const [w] of ACCOUNTS) await c.api(w, "/api/main");
    };
    let t = await when();
    c.log("lunjian", JSON.stringify(t));
    if (!t) return;
    await ff(Math.floor((t.draw - t.now - t.hour / 2) / 3600));
    const open = async () => { await c.load("/"); await stepVia(c, SHEET("lunjian"), EYE, null); };
    await open();
    await c.shoot("v_lj_open", { who: "p1" });
    await c.step(CH("lunjian:sign"), "v_lj_sign", { who: "p1", wait: 600 });
    await c.step(ACT("lj-help"), "v_lj_help", { light: true });
    t = await when();
    const past = Math.ceil((t.draw - t.now + t.hour / 4) / 3600);
    c.report.facts.lunjian_drawn_ok = t.now + past * 3600 < t.fight;
    await ff(past);
    await open();
    await c.shoot("v_lj_drawn", { who: "p1" });
    if (await c.ev(`!!document.querySelector("#lj-plan input[name=text]")`)) {
      c.log("plan", await c.fillAndSend("#lj-plan input[name=text]", "先守後攻"));
      await c.settle(800);
      await c.shoot("v_lj_plan", { who: "p1" });
    }
    await c.step(CHP("lunjian:preset:"), "v_lj_preset", { who: "p1", wait: 600 });
    await c.step(CHP("lunjian:swap:"), "v_lj_swap", { who: "p1", wait: 600 });
    t = await when();
    await ff(Math.ceil((t.fight + t.wait - t.now) / 3600) + 1);
    await open();
    await c.shoot("v_lj_fought", { who: "p1" });
    await c.step(ACT("lj-bout"), "v_lj_bout", { light: true });
  }],
];
