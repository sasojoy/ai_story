// Melting for real, walking for real. Wave B's round 6.
import { CH, CHP, ACT, place, ACCOUNTS, accounts, rich, hero, XK, SHEET, EYE } from "./common.mjs";
import { x_week2 } from "./x.mjs";

export { ACCOUNTS };
// Batch 275: a layer the 眼下 pulls up (jh-sheet K): the card's own button, else its row in the list; a row 此刻做不了 (在等的) is folded
// under jh-wait (web/jianghu.js jhSheetHtml), so unfold it first
async function openSheet(c, k, name, opts = {}) {
  const has = () => c.ev(`!!document.querySelector(${JSON.stringify(SHEET(k))})`);
  if (!(await has())) await c.click(EYE);
  if (!(await has())) await c.click(ACT("jh-wait"));
  return c.step(SHEET(k), name, opts);
}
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
    // v_move's last 此地 button can leave 沈浪 inside a shop (the arena: arena:join, arena:back): step out the way its button does
    const m0 = await c.api("p1", "/api/main");
    const back = ((m0.json && m0.json.options) || []).find((o) => /:back$/.test(o.id));
    if (back) c.log("left", back.id, (await c.api("p1", "/api/choose", { id: back.id })).status);
    await c.api("p1", "/api/main");
    await c.asPlayer("p1");
    // the 江湖新事 invite (web/news.js nxInviteHtml) is up by now in this round's browser: put it away like a player (知道了 is kept)
    if (await c.ev(`!!document.querySelector('.nx-invite [data-act="nx-later"]')`)) await c.click('.nx-invite [data-act="nx-later"]');
    await openSheet(c, "difang", "v_df_open", { who: "p1" });
    await c.step(CH("difang:go"), "v_df_go", { who: "p1", wait: 600 });
    await c.step(CHP("difang:pick:"), "v_df_pick", { who: "p1", wait: 600 });
    await c.step(ACT("df-help"), "v_df_help", { light: true });
    // the third act one share short: the next strike ends it, then the reward is picked
    c.log("difang fill", JSON.stringify(await c.py("out = stage.difang_fill(world)")));
    const open = async (name) => { await c.load("/"); return openSheet(c, "difang", name, { who: "p1" }); };
    await open("v_df_act3");
    await c.step(CHP("difang:strike:"), "v_df_strike", { who: "p1", wait: 600 });
    await open(null);
    await c.step(CHP("difang:claim:"), "v_df_claim", { who: "p1", wait: 600 });
    if (away) {
      await c.asPlayer("p2");
      await c.step(EYE, "v_jh_list", { who: "p2" });
      await c.step(ACT("jh-wait"), "v_jh_waits", { who: "p2" });
      await c.step(`.jh-row-go.ghost${SHEET("difang")}`, "v_df_away", { who: "p2" });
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
      for (let i = 0; i < 8; i++) await c.api("admin", "/api/do/cancel_battle", {}); // a battle opened on the way draws the old 江湖頁 (jhOn)
      for (const [w] of ACCOUNTS) await c.api(w, "/api/main");
    };
    let t = await when();
    c.log("lunjian", JSON.stringify(t));
    if (!t) return;
    await ff(Math.floor((t.draw - t.now - t.hour / 2) / 3600));
    const open = async (name) => {
      await c.load("/");
      c.log("lunjian phase", await c.ev(`(S.main && S.main.lunjian && S.main.lunjian.phase) || ""`));
      return openSheet(c, "lunjian", name, { who: "p1" });
    };
    // batch 285: the 論劍壁 is a whole page the server writes (/lunjian/wall, no #app, no S), opened from the layer's a.lj-wall and shot
    // like 凌煙閣 (main lingyan_page); shot only when sel is on it, else a line in steps
    const wall = async (name, sel) => {
      const href = await c.ev(`(() => { const a = document.querySelector("a.lj-wall"); return a ? a.getAttribute("href") : ""; })()`);
      if (!href) { c.report.steps.push(`${name} not shot: no a.lj-wall`); return; }
      await c.loadRaw(href);
      if (await c.ev(`!!document.querySelector(${JSON.stringify(sel)})`)) await c.shootRaw(name);
      else c.report.steps.push(`${name} not shot: no ${sel}`);
      await c.load("/");
    };
    await open("v_lj_open");
    await c.step(CH("lunjian:sign"), "v_lj_sign", { who: "p1", wait: 600 });
    await c.step(ACT("lj-help"), "v_lj_help", { light: true });
    await wall("v_lj_wall_empty", ".lw-blank"); // no week fought yet: the empty wall
    t = await when();
    const past = Math.ceil((t.draw - t.now + t.hour / 4) / 3600);
    c.report.facts.lunjian_drawn_ok = t.now + past * 3600 < t.fight;
    await ff(past);
    await open("v_lj_drawn");
    if (await c.ev(`!!document.querySelector("#lj-plan input[name=text]")`)) {
      c.log("plan", await c.fillAndSend("#lj-plan input[name=text]", "先守後攻"));
      await c.settle(800);
      await c.shoot("v_lj_plan", { who: "p1" });
    }
    await c.step(CHP("lunjian:preset:"), "v_lj_preset", { who: "p1", wait: 600 });
    await c.step(CHP("lunjian:swap:"), "v_lj_swap", { who: "p1", wait: 600 });
    t = await when();
    await ff(Math.ceil((t.fight + t.wait - t.now) / 3600) + 1);
    await open("v_lj_fought");
    await c.step(ACT("lj-bout"), "v_lj_bout", { light: true });
    // Batch 285: the rest of 論劍's second part (#343). The first week's foe is the 試劍客, who is not on the board, so it had one row of 0.
    // 白飛 joins a second open sect (stage.sect, as 沈浪 did) and both sign the next week through the public option: two sects meet and
    // score (v_lj_board: two rows with points); a winner would go on the wall (v_lj_wall, soft: measured a draw, below). Then the admin ends the season (凌煙閣's 天下第一門 cell)
    // and opens the next one: the first sync of a season crowns last season's first (金印 on the winner's 論劍 layer, the
    // 師門's plaque, the other one's line). Only public routes and the admin's tools; WorldState.lunjian is never written.
    const ids = (await c.py("out = stage.open_sects(content)")) || [];
    const other = ids.find((s) => s !== sid);
    const sid2 = other ? await c.py(`out = stage.sect(chars, content, '白飛', ${JSON.stringify(other)})`) : null;
    c.report.facts.sect2 = sid2 || null;
    if (!sid2) { c.report.steps.push("v_lj_board not shot: no second open sect"); return; }
    const nx = await c.py("out = stage.lunjian_next(content, world)");
    c.log("lunjian next", JSON.stringify(nx));
    c.report.facts.lunjian_week2 = nx ? nx.week : null;
    if (!nx) { c.report.steps.push("v_lj_board not shot: no week left this season"); return; }
    await ff(Math.max(0, Math.floor((nx.draw - nx.now - nx.hour / 2) / 3600)));
    for (const w of ["p1", "p2"]) c.log("sign", w, (await c.api(w, "/api/choose", { id: "lunjian:sign" })).status);
    // Measured (batch 285): this week is the season's last (week 3) and all three bouts come out 僵持, a draw, 1 point each; a draw goes
    // on no wall, so v_lj_wall finds no panel and is not shot (a line in steps). 白飛 countering the foes' lean with a plan through the
    // public route left it a draw too. The crown still goes to one sect (the tie broken on the board), so the crown scenes are there.
    t = await when();
    await ff(Math.ceil((nx.fight + nx.wait - t.now) / 3600) + 1);
    await open(null);
    const rows = await c.ev(`document.querySelectorAll(".lj-brows li").length`);
    c.report.facts.lunjian_rows = rows;
    if (rows >= 2) await c.shoot("v_lj_board", { who: "p1" });
    else c.report.steps.push(`v_lj_board not shot: ${rows} rows`);
    await wall("v_lj_wall", ".lw-wall:not(.lw-blank)");
    // the season ended: 凌煙閣 (lingyan, a whole page) has the 天下第一門 cell. The board's 第一 (board.first, only once the season has
    // ended) is not shot: between seasons the 江湖頁 has no 眼下 list, so the 論劍 layer cannot be pulled up (first walk of batch 285)
    c.log("end", (await c.api("admin", "/api/do/end_season", {})).status);
    for (const [w] of ACCOUNTS) await c.api(w, "/api/main");
    await c.loadRaw("/lingyan");
    if (await c.ev(`document.body.innerText.includes("天下第一門")`)) await c.shootRaw("v_lingyan_first");
    else c.report.steps.push("v_lingyan_first not shot: no 天下第一門");
    await c.load("/");
    // the next season: each passes the 開季準備卡 the way main's next_pick, next_growth do (no pictures here)
    c.log("next", (await c.api("admin", "/api/do/next_season", {})).status);
    for (const [w] of ACCOUNTS) await c.api(w, "/api/main");
    for (const w of ["p1", "p2"]) {
      await c.asPlayer(w);
      c.log("prep", w, await c.click('[data-act="prep-pick"][data-preset="warrior"]'), await c.click(ACT("prep-growth"), { wait: 600 }));
      await c.api(w, "/api/main");
    }
    const CROWNED = `!!(S.main && S.main.lunjian && S.main.lunjian.crown && S.main.lunjian.crown.mine)`;
    let crowned = null;
    for (const w of ["p1", "p2"]) {
      await c.asPlayer(w);
      if (await c.ev(CROWNED)) { crowned = w; break; }
    }
    c.report.facts.lunjian_crowned = crowned;
    if (!crowned) { c.report.steps.push("v_lj_crown not shot: no sect wears the 金印"); await c.asPlayer("p1"); return; }
    const rest = crowned === "p1" ? "p2" : "p1";
    await c.asPlayer(crowned);
    await openSheet(c, "lunjian", "v_lj_crown", { who: crowned });
    await c.load("/");
    await c.tab("practice");
    await c.step(XK("sect"), "v_xk_sect_crown", { who: crowned });
    await c.asPlayer(rest);
    await openSheet(c, "lunjian", "v_lj_crown_other", { who: rest });
    await c.asPlayer("p1");
  }],
];
