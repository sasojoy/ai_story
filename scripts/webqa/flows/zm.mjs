// Batch 299: the zm round walks the four sects of #349 (Joy 2026-11-30 "四個都做！"; zongmen package, week7 and season21 have the five small
// switches on): what each sect draws on the 俠客頁's 師門 part, the options it puts on the new 江湖頁 (they fall into 軍務 → 此地還能:
// web/jianghu.js has no prefix for zongmen:), the card buttons 點化 (白馬寺) and 品評 (書院), and the words a broken rule hangs after the
// name (core zongmen_base.marks, written into the card's affiliation line by core presence).
// Its own accounts, none of them new (stage.rich), so a raid is allowed; a season of its own, so the fast forwards of the 白馬寺 and 劍塚
// parts move nothing another round shoots. Every step a picture stands on (a give, a post, a second, a 點化, the ordaining, a traitor,
// a breach, a grave) is read back first; one that did not happen is a line in the steps and no picture (it falls into not reached).
// What is set in memory and why (all four are put back in the flow that sets them, in a finally):
// - server.REGISTER_LIMIT: eleven accounts from one address in an hour; the walk would stop at five (back after the accounts, batch 308).
// - tianxia.encounter.resolve_encounter: a 點化 and a breach count only when the raid is won (raid_win); the same shift as the cloister
//   track's upper_hand, set as the module attribute peers/raid_actions.py calls at run time. Power and dice are as they are.
// - Config.zongmen.duhua_full: lowered to duhua_spare + 1 for the second 點化 (AW record: the hours past the shield take the points down
//   a little, and two 點化 at the real value never reach it).
// - Config.zongmen.tomb_days: only if the 劍塚's window, as tomb.window_open counts it, falls after the season really ends (AW record:
//   season21's anchor), it is lengthened by the difference; the clock never goes past the real end.
import { CH, DUTY, EYE, SHEET, XK, hero, quietNews } from "./common.mjs";

export const ACCOUNTS = [["admin", "qaadmin", "QAadmin", "男"],
  ["p1", "qazm1", "枯禪子", "男"], ["p2", "qazm2", "暮鼓生", "男"], ["p3", "qazm3", "渡頭人", "男"], ["p4", "qazm4", "赤幟郎", "男"],
  ["p5", "qazm5", "折旗客", "女"], ["p6", "qazm6", "藏鋒叟", "男"], ["p7", "qazm7", "問道生", "男"], ["p8", "qazm8", "秋聲客", "女"],
  ["p9", "qazm9", "竹簡生", "男"], ["p10", "qazm10", "寒燈客", "女"]];
const NAME = Object.fromEntries(ACCOUNTS.map(([w, , n]) => [w, n]));
// where each one sits, the side, and how they join (the public option at the gate; 書院 through its event; 曹氏莊院 has no option)
const SEATS = { p1: ["baima_temple", "guan", "baima"], p2: ["baima_temple", "guan", "baima"], p3: ["cao_manor", "huang", "cao_manor"],
  p4: ["lulin_zhai", "guan", "lulin"], p5: ["lulin_zhai", "guan", "lulin"], p6: ["deep_mountain", "guan", "songyang"],
  p7: ["yingchuan_academy", "guan", "yingchuan_academy"], p8: ["yingchuan_academy", "guan", "yingchuan_academy"],
  p9: ["yingchuan_academy", "guan", "yingchuan_academy"], p10: ["nanyang_wilds", "huang", null] };
const WILDS = "nanyang_wilds"; // not a town: a raid is allowed there (白馬寺 and 書院 are towns)
const Z = "from tianxia.core import zongmen_base as Z; from tianxia.characters import name_key; ";
const q = (s) => JSON.stringify(s);
const seated = {}; // who sits in the sect the plan wants (read back in zm_open)

async function until(c, expr, ms = 15000) {
  for (let i = 0, n = Math.ceil(ms / 100); i < n; i++) {
    if (await c.ev(expr).catch(() => false)) return true;
    await c.sleep(100);
  }
  c.report.steps.push(`zm: still waiting after ${ms} ms for ${expr.slice(0, 90)}`);
  return false;
}
const miss = (c, name, why) => { c.report.steps.push(`zm: ${name} not shot: ${why}`); return false; };
// shoot when expr is true on the page (else a line, no picture)
async function shootWhen(c, expr, name, who) {
  if (!(await until(c, expr))) return miss(c, name, `still waiting for ${expr.slice(0, 90)}`);
  await c.settle(300);
  await c.shoot(name, { who });
  return true;
}
const place = (c, who, loc, extra = "") => c.py(`out = stage.place(chars, ${q(NAME[who])}, ${q(loc)}${extra})`);
async function sync(c, ...who) { for (const w of who) await c.api(w, "/api/main"); }
// the hero page's 師門 part, fresh
async function sect(c) {
  await c.load("/");
  return (await hero(c, "sect")) === "ok";
}
// an option's row on the 江湖頁: on the page, else in the 軍務 layer (此地還能), else in the 眼下 list
async function seeOpt(c, id) {
  const has = () => c.ev(`!!document.querySelector(${q(CH(id))})`);
  await c.load("/");
  if (await has()) return true;
  for (const opener of [DUTY, EYE]) {
    await c.load("/");
    if (await c.ev(`!!document.querySelector(${q(opener)})`)) await c.click(opener);
    if (await has()) return true;
  }
  return false;
}
const ids = (c) => c.ev(`(S.main && S.main.options || []).map((o) => o.id)`);
// press an option that asks first; shoot the ask (name, if any) and answer it
async function ask(c, id, name, yes, who) {
  if ((await c.click(CH(id))) !== "ok") return miss(c, name || id, `${id} not clickable`);
  if (!(await until(c, `!!document.querySelector('.ask [data-act="ask-yes"]')`))) return miss(c, name || id, "no ask layer");
  if (name) await c.shoot(name, { who });
  await c.click(`.ask [data-act="${yes ? "ask-yes" : "ask-no"}"]`);
  return true;
}
// a player's card on the 江湖頁: its tile, else the 俠客 layer it is gathered in
async function openCard(c, name) {
  const sel = `[data-act="peer"][data-name="${name}"]`;
  if (!(await c.ev(`!!document.querySelector(${q(sel)})`)) && await c.ev(`!!document.querySelector(${q(SHEET("people"))})`)) await c.click(SHEET("people"));
  if ((await c.click(sel)) !== "ok") return false;
  return until(c, `!!S.peer && S.peer.name === ${q(name)} && !!S.peer.card`);
}
// on the card's pick layer, the button whose text starts with word, sent and its ask answered yes
async function pickGo(c, word) {
  const i = await c.ev(`(() => { const b = [...document.querySelectorAll('[data-act="jh-peer-go"]')].find((x) => x.innerText.trim().startsWith(${q(word)})); return b ? b.dataset.i : null; })()`);
  if (i == null) return false;
  if ((await c.click(`[data-act="jh-peer-go"][data-i="${i}"]`)) !== "ok") return false;
  if (!(await until(c, `!!document.querySelector('.ask [data-act="ask-yes"]')`))) return false;
  await c.click('.ask [data-act="ask-yes"]');
  return true;
}
// the admin's fast forward, the page left first (its own polling would race the syncs); a battle opened on the way is called off (it
// draws the old 江湖頁: v round's ff), and everyone syncs, in the same order, so they are all still "此地還有"
async function ff(c, hours) {
  await c.leave();
  for (let left = hours; left > 0; left -= 150) c.log("ff", Math.min(150, left), (await c.api("admin", "/api/do/fast_forward", { hours: Math.min(150, left) })).status);
  for (let i = 0; i < 8; i++) await c.api("admin", "/api/do/cancel_battle", {});
  for (const [w] of ACCOUNTS) await sync(c, w);
}
const RIG = "import tianxia.encounter as E; E._qa_real = getattr(E, '_qa_real', None) or E.resolve_encounter; "
  + "E.resolve_encounter = lambda our_power, difficulty, rng, shift=0.0, mods=None: E._qa_real(our_power, difficulty, rng, shift=shift + 1.0e6, mods=mods); out = 1";
const UNRIG = "import tianxia.encounter as E; E.resolve_encounter = getattr(E, '_qa_real', None) or E.resolve_encounter; out = 1";

export const flows = [
  ["accounts", async (c) => {
    const reg = await c.py(`server._qa_reg = server.REGISTER_LIMIT; server.REGISTER_LIMIT = max(server.REGISTER_LIMIT, ${ACCOUNTS.length + 1}); out = server._qa_reg`);
    try {
      for (const [w, l, n, s] of ACCOUNTS) c.log("account", w, await c.account(w, l, n, s));
    } finally {
      // batch 308: no other flow of this round registers (c.account is only here), so the limit goes back as soon as the ten are in
      const back = await c.py("server.REGISTER_LIMIT = server._qa_reg; out = server.REGISTER_LIMIT");
      c.log("register limit back", back);
      if (back !== reg) c.report.steps.push(`zm: REGISTER_LIMIT not put back: ${back} (was ${reg})`);
    }
    await c.py("content.config.admins = [*content.config.admins, 'QAadmin']; out = 1");
    for (const [w] of ACCOUNTS) await c.api(w, "/api/main");
    await c.log("open", (await c.api("admin", "/api/do/open_season", {})).status);
    for (const [w] of ACCOUNTS) await c.api(w, "/api/main");
  }],
  // ten seats: grown past the 城門口, rich and past the newcomer's days, a side each, then each joins the way a player does
  ["zm_open", async (c) => {
    for (const [w] of ACCOUNTS.slice(1)) {
      await c.api(w, "/api/choose", { id: "growth:balanced" });
      await c.api(w, "/api/choose", { id: "choice:2" });
      const [loc, side] = SEATS[w];
      await c.py(`out = stage.rich(chars, content, ${q(NAME[w])}, ${q(loc)})`);
      await place(c, w, loc, `, faction=${q(side)}, joined_at=-1e9`);
      await sync(c, w);
    }
    for (const w of ["p1", "p2", "p4", "p5", "p6"]) await c.api(w, "/api/choose", { id: `zongmen:join:${SEATS[w][2]}` });
    for (const w of ["p7", "p8", "p9"]) {
      await c.api(w, "/api/choose", { id: "sect:yingchuan_join" });
      await c.api(w, "/api/choose", { id: "choice:0" });
    }
    await c.py(`out = stage.sect(chars, content, ${q(NAME.p3)}, 'cao_manor')`);
    const got = await c.py(`out = {n: chars.load(n).player.sect for n in ${q(ACCOUNTS.slice(1).map((a) => a[2]))}}`) || {};
    for (const [w, , n] of ACCOUNTS.slice(1)) {
      seated[w] = (got[n] || null) === SEATS[w][2];
      if (!seated[w]) c.report.steps.push(`zm: ${n} sits in ${got[n]}, not ${SEATS[w][2]}: its scenes are not shot`);
    }
    c.report.facts.zm_sects = got;
    await c.asPlayer("p1");
    await quietNews(c);
    await c.load("/");
    if (seated.p1) await c.shoot("zm_open", { who: "p1" });
  }],
  // 青旗寨: the 聚義廳 with nothing to give and with silver on hand, three flags, 分贓 before and after, the two ways down the mountain
  ["zm_lulin", async (c) => {
    if (!seated.p4) return;
    const silver = (n) => c.py(`st = chars.load(${q(NAME.p4)}); st.player.stats['silver'] = ${n}; chars.save(st); out = ${n}`);
    await c.leave();
    await silver(0);
    await c.asPlayer("p4");
    const hall = `(S.main.zongmen && S.main.zongmen.hall)`;
    if (await sect(c)) await shootWhen(c, `!!${hall} && ${hall}.purse === 0 && !!document.querySelector('.xk-sheet #zm-give-form button[disabled]')`, "zm_hall_empty", "p4");
    await c.leave();
    await silver(6000);
    await c.asPlayer("p4");
    if (await sect(c)) await shootWhen(c, `!!${hall} && ${hall}.purse === 6000 && !!document.querySelector('.xk-sheet #zm-give-form button:not([disabled])')`, "zm_hall_lit", "p4");
    if (await seeOpt(c, "zongmen:give")) {
      if ((await ids(c)).includes("zongmen:share")) miss(c, "zm_hall_noshare", "zongmen:share is there before any flag");
      else await c.shoot("zm_hall_noshare", { who: "p4" });
    } else miss(c, "zm_hall_noshare", "no zongmen:give row");
    if (await sect(c)) {
      c.log("give", await c.fillAndSend('.xk-sheet #zm-give-form input[name="amount"]', "5000"));
      await c.settle(400);
      await shootWhen(c, `!!${hall} && ${hall}.flags === 3 && document.querySelectorAll('.xk-sheet .zm-flag.on').length === 3`, "zm_hall_flags", "p4");
    }
    if (await seeOpt(c, "zongmen:share")) {
      await c.shoot("zm_share_menu", { who: "p4" });
      await c.click(CH("zongmen:share"));
      const done = await c.py(`p = chars.load(${q(NAME.p4)}).player; out = bool(p.zongmen and p.zongmen.shared_season)`);
      if (done && await sect(c)) await shootWhen(c, `!!document.querySelector('.xk-sheet .zm-mats [data-act="zm-claim"]')`, "zm_hall_picks", "p4");
      else if (!done) miss(c, "zm_hall_picks", "the share did not take");
    } else miss(c, "zm_share_menu", "no zongmen:share row after three flags");
    if (!seated.p5) return;
    await c.asPlayer("p5");
    if (await seeOpt(c, "zongmen:leavepay:lulin")) await ask(c, "zongmen:leavepay:lulin", "zm_leavepay_ask", false, "p5");
    else miss(c, "zm_leavepay_ask", "no zongmen:leavepay:lulin row");
    if (await seeOpt(c, "zongmen:leave:lulin")) await ask(c, "zongmen:leave:lulin", "zm_leave_ask", true, "p5");
    else miss(c, "zm_leave_ask", "no zongmen:leave:lulin row");
    const traitor = await c.py(`p = chars.load(${q(NAME.p5)}).player; out = [p.sect, p.zongmen.traitor if p.zongmen else None]`);
    c.report.facts.zm_traitor = traitor;
    if (!(traitor && traitor[0] === null && traitor[1] === "lulin")) miss(c, "zm_traitor_page", `not a traitor: ${JSON.stringify(traitor)}`);
    else {
      // the 俠客頁 shut: out of the sect with only the mark, the 師門 plaque is still drawn (web/xiake.js reads main.zongmen)
      await c.load("/");
      await c.tab("practice");
      if (await c.ev(`!!document.querySelector(".xk-sheet")`)) await c.click('.xk-sheet [data-act="xk-close"]');
      await shootWhen(c, `!!document.querySelector(${q(XK("sect"))}) && !document.querySelector(".xk-sheet")`, "zm_traitor_plaque", "p5");
      if (await sect(c)) await shootWhen(c, `!!document.querySelector('.xk-sheet .zm-marks-row')`, "zm_traitor_page", "p5");
    }
  }],
  // 潁川書院: 品評 on another sect's card, the line waiting for two seconds, 附議 on the 師門 page, listed, the word after his name
  ["zm_academy", async (c) => {
    if (!seated.p7 || !seated.p3) return;
    await c.leave();
    await place(c, "p3", "yingchuan_academy");
    await sync(c, "p3", "p8", "p9", "p7");
    await c.asPlayer("p7");
    let posted = false;
    if (await openCard(c, NAME.p3) && (await c.click('[data-act="jh-peer-pick"][data-key="品評"]')) === "ok"
        && await until(c, `!!document.querySelector('[data-act="jh-peer-go"]')`)) {
      await c.shoot("zm_card_pingping", { who: "p7" });
      posted = await pickGo(c, "見利忘義");
    } else miss(c, "zm_card_pingping", "no 品評 on the card");
    const waiting = await c.py(`${Z}lf = Z.life(world); out = [v.word for v in lf.verdicts if name_key(v.target) == name_key(${q(NAME.p3)})] if lf else []`) || [];
    if (!posted || !waiting.includes("見利忘義")) return miss(c, "zm_qingyi_wait", `the post did not take: ${JSON.stringify(waiting)}`);
    if (await sect(c)) await shootWhen(c, `!!S.main.zongmen.qingyi && S.main.zongmen.qingyi.waiting.length === 1`, "zm_qingyi_wait", "p7");
    let n = 0;
    for (const w of ["p8", "p9"]) {
      if (!seated[w]) continue;
      await c.asPlayer(w);
      if (!(await sect(c)) || !(await until(c, `!!document.querySelector('.xk-sheet [data-act="zm-second"]:not([disabled])')`))) { miss(c, `${w} second`, "no 附議 button"); continue; }
      if (w === "p8") await c.shoot("zm_qingyi_second", { who: w });
      await c.click('.xk-sheet [data-act="zm-second"]');
      n = (await c.py(`${Z}lf = Z.life(world); out = max([len(v.seconds) for v in lf.verdicts] or [0])`)) || 0;
    }
    const listed = await c.py(`${Z}lf = Z.life(world); out = any(v.listed_at is not None for v in lf.verdicts)`);
    if (!listed) return miss(c, "zm_qingyi_listed", `not listed: ${n} seconds`);
    await c.asPlayer("p7");
    if (await sect(c)) await shootWhen(c, `!!S.main.zongmen.qingyi && S.main.zongmen.qingyi.listed.length === 1`, "zm_qingyi_listed", "p7");
    await c.leave();
    await sync(c, "p3");
    const word = await c.py(`p = chars.load(${q(NAME.p3)}).player; out = p.zongmen.verdict if p.zongmen else None`);
    if (word !== "見利忘義") return miss(c, "zm_card_verdict", `the verdict is not on him: ${word}`);
    await c.asPlayer("p7");
    if (await openCard(c, NAME.p3)) await shootWhen(c, `String(S.peer.card.affiliation || "").includes("清議")`, "zm_card_verdict", "p7");
    else miss(c, "zm_card_verdict", "no card");
  }],
  // 白馬寺: 點化 on the card, the bell, the 度化 part, ordained (no 還俗 yet), past the days (還俗 and its ask), a breach and its words
  ["zm_baima", async (c) => {
    if (!seated.p1 || !seated.p3) return;
    const pts = async () => c.py(`${Z}lf = Z.life(world); m = lf.duhua.get(name_key(${q(NAME.p3)})) if lf else None; out = m.pts if m else 0`);
    await c.leave();
    for (const w of ["p1", "p2", "p3", "p10"]) await place(c, w, WILDS);
    await sync(c, "p3", "p10", "p2", "p1");
    await c.py(RIG);
    try {
      await c.asPlayer("p1");
      let hit = false;
      if (await openCard(c, NAME.p3) && (await c.click('[data-act="jh-peer-pick"][data-key="raid"]')) === "ok"
          && await until(c, `[...document.querySelectorAll('[data-act="jh-peer-go"]')].some((x) => x.innerText.trim().startsWith("點化"))`)) {
        await c.shoot("zm_card_dianhua", { who: "p1" });
        hit = await pickGo(c, "點化");
      } else miss(c, "zm_card_dianhua", "no 點化 on the card");
      const warn = await c.py("out = content.config.zongmen.duhua_warn");
      const got = await pts();
      c.report.facts.zm_duhua1 = got;
      if (!hit || !(got >= warn)) return miss(c, "zm_bell", `the 點化 did not take: ${got}`);
      await c.leave();
      await sync(c, "p3");
      await c.asPlayer("p3");
      if (await sect(c)) await shootWhen(c, `!!S.main.zongmen.bell && !!document.querySelector('.xk-sheet .zm-bell')`, "zm_bell", "p3");
      await c.asPlayer("p1");
      if (await sect(c)) await shootWhen(c, `!!S.main.zongmen.duhua && S.main.zongmen.duhua.near.length > 0`, "zm_duhua", "p1");
      // past the shield (3 hours), the second monk; duhua_full lowered for this one, put back right after the sync that ordains
      await ff(c, Math.ceil((await c.py("out = float(content.config.raid.shield_seconds)")) / 3600) + 1);
      for (const w of ["p2", "p3"]) await place(c, w, WILDS);
      await sync(c, "p3", "p2");
      await c.py("z = content.config.zongmen; server._qa_full = z.duhua_full; z.duhua_full = float(z.duhua_spare) + 1.0; out = 1");
      try {
        if (seated.p2) {
          await c.asPlayer("p2");
          if (!(await openCard(c, NAME.p3)) || (await c.click('[data-act="jh-peer-pick"][data-key="raid"]')) !== "ok"
              || !(await until(c, `!!document.querySelector('[data-act="jh-peer-go"]')`)) || !(await pickGo(c, "點化"))) miss(c, "zm_ordained", "the second 點化 was not sent");
        }
        await c.leave();
        await sync(c, "p3");
      } finally {
        await c.py("z = content.config.zongmen; z.duhua_full = server._qa_full; out = z.duhua_full");
      }
      const ord = await c.py(`p = chars.load(${q(NAME.p3)}).player; out = [p.sect, p.zongmen.ordained_until if p.zongmen else 0, p.zongmen.origin if p.zongmen else '']`);
      c.report.facts.zm_ordained = ord && [ord[0], ord[2]];
      if (!(ord && ord[0] === "baima" && ord[1] > 0)) return miss(c, "zm_ordained", `not ordained: ${JSON.stringify(ord && [ord[0], ord[2]])}`);
      await c.asPlayer("p3");
      if (await sect(c)) await shootWhen(c, `!!document.querySelector('.xk-sheet .zm-ordained')`, "zm_ordained", "p3");
      // at the temple's gate while ordained: no 還俗
      await c.leave();
      await place(c, "p3", "baima_temple");
      await sync(c, "p3");
      await c.asPlayer("p3");
      await seeOpt(c, "zongmen:return");
      if ((await ids(c)).includes("zongmen:return")) miss(c, "zm_ordain_menu", "還俗 is there while ordained");
      else await c.shoot("zm_ordain_menu", { who: "p3" });
      const days = await c.py(`${Z}out = Z.days(content, world.get_season(), float(content.config.zongmen.ordain_days))`);
      await ff(c, Math.ceil(days / 3600) + 1);
      await place(c, "p3", "baima_temple");
      await sync(c, "p3");
      await c.asPlayer("p3");
      if (await seeOpt(c, "zongmen:return")) {
        await c.shoot("zm_return_menu", { who: "p3" });
        await ask(c, "zongmen:return", "zm_return_ask", true, "p3");
        const back = await c.py(`out = chars.load(${q(NAME.p3)}).player.sect`);
        c.report.facts.zm_returned = back;
        if (back !== "cao_manor") c.report.steps.push(`zm: 還俗 did not take: ${back}`);
      } else miss(c, "zm_return_menu", "no 還俗 row past the days");
      // a raid that is not a 點化: the monk breaks his vow, and the words follow his name
      if (!seated.p10) return;
      await c.leave();
      for (const w of ["p1", "p10"]) await place(c, w, WILDS);
      await sync(c, "p10", "p1");
      await c.asPlayer("p1");
      let sent = false;
      if (await openCard(c, NAME.p10) && (await c.click('[data-act="jh-peer-pick"][data-key="raid"]')) === "ok"
          && await until(c, `!!document.querySelector('[data-act="jh-peer-go"]')`)) sent = await pickGo(c, "截殺");
      const vow = await c.py(`p = chars.load(${q(NAME.p1)}).player; out = sorted(p.zongmen.vows) if p.zongmen else []`) || [];
      c.report.facts.zm_vows = vow;
      if (!sent || !vow.includes("破戒")) return miss(c, "zm_seal", `no breach: sent ${sent}, ${JSON.stringify(vow)}`);
      if (await sect(c)) await shootWhen(c, `(S.main.zongmen.marks || []).includes("破戒") && !!document.querySelector('.xk-sheet .zm-marks .zm-seal')`, "zm_seal", "p1");
      await c.asPlayer("p10");
      if (await openCard(c, NAME.p1)) await shootWhen(c, `String(S.peer.card.affiliation || "").includes("破戒")`, "zm_card_breach", "p10");
      else miss(c, "zm_card_breach", "no card");
    } finally {
      await c.py(UNRIG);
    }
  }],
  // 嵩陽劍廬, last (the clock goes to the season's last days): the 葬劍 card, 葬劍 in 軍務, a stone; an outsider's 試劍帖 and 問劍
  ["zm_tomb", async (c) => {
    if (!seated.p6) return;
    const when = await c.py(`${Z}from tianxia import calendar, rules as R; from tianxia.world_state import season_length_days; w = world.get_season(); `
      + "end = season_length_days(w, content) * R.day_seconds(content, w); "
      + "out = {'now': float(w.time), 'end': end, 'nominal': float(calendar.nominal_end(content, w)), 'span': Z.days(content, w, float(content.config.zongmen.tomb_days)), 'day': Z.days(content, w, 1.0)}");
    if (!when) return miss(c, "zm_tomb_bury", "no season times");
    const late = when.end - when.nominal; // > 0: the window as tomb.window_open counts it starts later than it should
    c.report.facts.zm_tomb_late = late > 0;
    let start = when.end - when.span;
    if (start + 3600 > when.nominal - 2 * 3600) {
      await c.py(`z = content.config.zongmen; server._qa_tomb = z.tomb_days; z.tomb_days = float(z.tomb_days) + ${Math.max(0, late)} / ${when.day}; out = z.tomb_days`);
      start = when.nominal - when.span;
    }
    try {
      const hours = Math.ceil((start - when.now) / 3600) + 1;
      if (when.now + hours * 3600 >= when.nominal) return miss(c, "zm_tomb_bury", "the window is past the season's end");
      await ff(c, hours);
      await c.leave();
      await place(c, "p6", "deep_mountain");
      await sync(c, "p6");
      await c.asPlayer("p6");
      if (!(await sect(c)) || !(await shootWhen(c, `!!S.main.zongmen.tomb && S.main.zongmen.tomb.bury && !!document.querySelector('.xk-sheet .zm-bury')`, "zm_tomb_bury", "p6"))) return;
      if (!(await seeOpt(c, "zongmen:bury"))) return miss(c, "zm_bury_menu", "no 葬劍 row in the window");
      await c.shoot("zm_bury_menu", { who: "p6" });
      await ask(c, "zongmen:bury", "", true, "p6");
      const stones = await c.py(`${Z}lf = Z.life(world); out = len(lf.tomb) if lf else 0`);
      if (!stones) return miss(c, "zm_tomb_stone", "nothing was buried");
      if (await sect(c)) await shootWhen(c, `!!document.querySelector('.xk-sheet .zm-stones .zm-stone')`, "zm_tomb_stone", "p6");
      if (!seated.p10) return;
      await c.leave();
      await place(c, "p10", "deep_mountain");
      await sync(c, "p10");
      await c.asPlayer("p10");
      if (!(await seeOpt(c, "zongmen:ticket"))) return miss(c, "zm_ticket_menu", "no 試劍帖 row");
      await c.shoot("zm_ticket_menu", { who: "p10" });
      await ask(c, "zongmen:ticket", "", true, "p10");
      const ticket = await c.py(`${Z}lf = Z.life(world); out = name_key(${q(NAME.p10)}) in lf.tickets if lf else False`);
      if (!ticket) return miss(c, "zm_ask_menu", "the ticket did not take");
      await c.load("/");
      const askId = (await ids(c)).find((i) => i.startsWith("zongmen:ask:"));
      if (!askId || !(await seeOpt(c, askId))) return miss(c, "zm_ask_menu", "no 問劍 row");
      await c.shoot("zm_ask_menu", { who: "p10" });
      await ask(c, askId, "zm_ask_ask", false, "p10");
    } finally {
      await c.py("z = content.config.zongmen; z.tomb_days = getattr(server, '_qa_tomb', z.tomb_days); out = z.tomb_days");
    }
  }],
];
