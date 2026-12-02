// Batch 307: the jy round walks the council of war (junyi package, Joy #361 to #387; week7 and season21 have junyi.enabled on): the
// summons under 眼下, 赴會 and 告假, the table with its seats and colleagues, backing one, laying the three tokens and saying a line,
// speaking with no tokens (the dead port goes by the keywords: one line that hits none, one that hits a road), 無異議, the record after
// the council rises (the clash of the two sides' formations and the post the lord names), the one who stayed away and the one who never
// answered, and the record in 見聞 (日誌 and 江湖史). serve.py turns junyi and the call letter off in every other round and leaves both as
// the profile has them here (driver.mjs probes both ways).
// Its own accounts and its own season. Which council is walked, its hours, the colleagues, roads, tokens, spots and formations, and the
// keywords are all read from the live game (stage.junyi_when, S.main.junyi.card, stage.junyi_words): nothing of the content file is
// written here. Every step a picture stands on (go, away, the tokens laid, a line taken, backed, no word, decided, told) is read back
// first; one that did not happen is a line in the steps and no picture (it falls into not reached).
// The fast forward here never cancels a battle (zm's and main's do): a cancelled timetable battle never reaches the timeline, so the
// council would stay 散會了 and the next one would never come. When the hours would carry past the great event, the part is not walked.
// What is set in memory and why (put back in the same flow): server.REGISTER_LIMIT, eight accounts from one address in an hour.
import { EYE, SHEET, news, quietNews } from "./common.mjs";

export const ACCOUNTS = [["admin", "qaadmin", "QAadmin", "男"],
  ["p1", "qajy1", "執圭生", "男"], ["p2", "qajy2", "聽籌客", "男"], ["p3", "qajy3", "辭帳人", "女"], ["p4", "qajy4", "默坐翁", "男"],
  ["p5", "qajy5", "遲帖郎", "男"], ["p6", "qajy6", "擊柝卒", "女"], ["p7", "qajy7", "觀棋叟", "男"]];
const NAME = Object.fromEntries(ACCOUNTS.map(([w, , n]) => [w, n]));
// the side each one sits on (p7 stays unaligned: no council for them)
const SIDE = { p1: "guan", p2: "guan", p3: "guan", p4: "guan", p5: "guan", p6: "huang", p7: null };
const LOC = "yingchuan";
const q = (s) => JSON.stringify(s);
const CARD = "(S.main && S.main.junyi && S.main.junyi.card)";
const J = { pick: null, ok: {}, key: {} }; // the council walked, who sees it on their card, each one's seat key
const HOUR = 3600;

async function until(c, expr, ms = 15000) {
  for (let i = 0, n = Math.ceil(ms / 100); i < n; i++) {
    if (await c.ev(expr).catch(() => false)) return true;
    await c.sleep(100);
  }
  c.report.steps.push(`jy: still waiting after ${ms} ms for ${expr.slice(0, 90)}`);
  return false;
}
const miss = (c, name, why) => { c.report.steps.push(`jy: ${name} not shot: ${why}`); return false; };
const seen = (c, sel) => c.ev(`[...document.querySelectorAll(${q(sel)})].some((e) => e.getClientRects().length > 0)`);
async function sync(c, ...who) { for (const w of who) await c.api(w, "/api/main"); }
async function syncAll(c) { for (const [w] of ACCOUNTS) await sync(c, w); }
// the admin's fast forward: the page left first (its polling would race the syncs), in hops of at most 150 hours, then everyone syncs in
// the same order. No cancel_battle (see the head of the file)
async function ff(c, hours) {
  await c.leave();
  for (let left = hours; left > 0; left -= 150) c.log("ff", Math.min(150, left), (await c.api("admin", "/api/do/fast_forward", { hours: Math.min(150, left) })).status);
  await syncAll(c);
}
const when = (c) => c.py("out = stage.junyi_when(content, world)");
const seat = (c, side) => c.py(`out = stage.junyi_seat(world, ${q(J.pick.id)}, ${q(side)}, ${q(J.pick.beat)})`);
const words = (c, side, text) => c.py(`out = stage.junyi_words(content, ${q(J.pick.id)}, ${q(side)}, ${q(text)})`);
const card = (c) => c.ev(`${CARD} || null`);
// the hours from now to a world second, whole and one past it (the admin's fast forward takes whole hours)
const hoursTo = (now, t) => Math.ceil((t - now) / HOUR) + 1;
// the pictures the table stands on: the table and the tokens are the stylesheet's background pictures (web/img/junyi/), which the
// driver's picturesIn does not wait for. Every url(...) on .jy-tent itself and under it (the tent's background has several layers), and
// every img's currentSrc under .jy, each decoded; true once all are in
const PICS = `(async () => { const root = document.querySelector(".jh-sheet .jy-tent"); if (!root) return false; const urls = new Set();
  for (const el of [root, ...root.querySelectorAll("*")]) { for (const part of (getComputedStyle(el).backgroundImage || "").split("url(").slice(1)) { const u = part.slice(0, part.indexOf(")")).split('"').join("").split("'").join(""); if (u) urls.add(u); } }
  for (const im of document.querySelectorAll(".jy img")) { const u = im.currentSrc || im.src; if (u) urls.add(u); }
  const got = await Promise.all([...urls].map((u) => { const i = new Image(); i.src = u; return i.decode().then(() => true, () => false); }));
  return got.length > 0 && got.every(Boolean); })()`;
const pics = (c) => until(c, PICS, 20000);
// the council's layer, the way a player gets there: its button on the 眼下 card, else its row in the 眼下 list, else in 在等的
async function openJy(c) {
  if (await c.ev(`!!document.querySelector(".jh-sheet .jy")`)) return true;
  if (!(await seen(c, SHEET("junyi")))) await c.click(EYE);
  if (!(await seen(c, SHEET("junyi"))) && await seen(c, '[data-act="jh-wait"]')) await c.click('[data-act="jh-wait"]');
  if ((await c.click(SHEET("junyi"))) !== "ok") return false;
  return until(c, `!!document.querySelector(".jh-sheet .jy")`, 5000);
}
// in as who, the page fresh; false (and every scene of theirs left out) when their card is not the council this walk picked
async function enter(c, who) {
  await c.asPlayer(who);
  if (!J.pick) return false;
  const id = await c.ev(`(${CARD} || {}).id || ""`);
  if (id !== J.pick.id) { c.report.steps.push(`jy: ${who} not shot: card is ${id || "none"}, not ${J.pick.id}`); return false; }
  return true;
}
const mineOf = (c) => c.ev(`(${CARD} || {}).mine || null`);
const saidBy = async (c, side, who) => ((await seat(c, side)) || {}).said?.[J.key[who]] || null;

export const flows = [
  ["accounts", async (c) => {
    await c.py(`server._qa_jy_reg = getattr(server, "_qa_jy_reg", None) or server.REGISTER_LIMIT; server.REGISTER_LIMIT = max(server.REGISTER_LIMIT, ${ACCOUNTS.length + 1}); out = server.REGISTER_LIMIT`);
    try {
      for (const [w, l, n, s] of ACCOUNTS) c.log("account", w, await c.account(w, l, n, s));
      await c.py("content.config.admins = [*content.config.admins, 'QAadmin']; out = 1");
      await syncAll(c);
      c.log("open", (await c.api("admin", "/api/do/open_season", {})).status);
      await syncAll(c);
    } finally {
      c.log("register limit back", await c.py("server.REGISTER_LIMIT = server._qa_jy_reg; del server._qa_jy_reg; out = server.REGISTER_LIMIT"));
    }
  }],
  // seven seats: grown past the 城門口, rich and past the newcomer's days, a side each; then the council still to come is picked
  ["jy_open", async (c) => {
    for (const [w] of ACCOUNTS.slice(1)) {
      await c.api(w, "/api/choose", { id: "growth:balanced" });
      await c.api(w, "/api/choose", { id: "choice:2" });
      await c.py(`out = stage.rich(chars, content, ${q(NAME[w])}, ${q(LOC)})`);
      const side = SIDE[w] ? `, faction=${q(SIDE[w])}, joined_at=-1e9` : "";
      await c.py(`out = stage.place(chars, ${q(NAME[w])}, ${q(LOC)}${side})`);
      await sync(c, w);
    }
    await syncAll(c);
    J.key = (await c.py(`from tianxia.characters import name_key; out = {w: name_key(n) for w, n in ${q(Object.entries(NAME))}}`)) || {};
    const t = await when(c);
    c.report.facts.jy_when = t;
    // what a council whose great event was before the season opened left behind (read only)
    c.report.facts.jy_past = await c.py("s = world.get_season(); jw = s.junyi; out = {'seats': sorted(jw.seats) if jw is not None else [], 'chronicle': [r.text for r in s.chronicle if '議事' in r.text]}");
    const rows = (t && t.rows) || [];
    J.pick = rows.find((r) => r.kind === "showdown" && r.open > t.now && ["guan", "huang"].every((s) => r.sides[s] && r.sides[s].host_ok)) || null;
    c.report.facts.jy_pick = J.pick ? { id: J.pick.id, beat: J.pick.beat, open_h: (J.pick.open - t.now) / HOUR, close_h: (J.pick.close - t.now) / HOUR, at_h: (J.pick.at - t.now) / HOUR } : null;
    if (!J.pick) { c.report.steps.push("jy: no council to come with both sides, both lords there and a battle after it: no jy scene is shot"); return; }
    // before the tent goes up: nobody has a council on their card
    const before = {};
    for (const w of ["p1", "p7"]) { const m = await c.api(w, "/api/main"); before[w] = !!(m.json && m.json.junyi); }
    c.report.facts.jy_before_open = before;
  }],
  // the tent is up: the summons, under 眼下 and opened; one sends word they cannot come
  ["jy_call", async (c) => {
    if (!J.pick) return;
    const t = await when(c);
    const row = t && t.rows.find((r) => r.id === J.pick.id);
    if (!row) return miss(c, "jy_eye_call", `${J.pick.id} is no longer to come`);
    const h = hoursTo(t.now, row.open);
    if (t.now + h * HOUR >= row.close) { J.pick = null; return miss(c, "jy_eye_call", `${h} hours would carry past the close`); }
    await ff(c, h);
    J.open = true;
    const opts = {};
    for (const w of ["p1", "p6", "p7"]) { const m = await c.api(w, "/api/main"); opts[w] = ((m.json && m.json.options) || []).map((o) => o.id).filter((id) => id.startsWith("junyi:")); }
    c.report.facts.jy_open_options = opts;
    if (await enter(c, "p1")) {
      await quietNews(c);
      await c.load("/");
      const fresh = `${CARD} && ${CARD}.id === ${q(J.pick.id)} && ${CARD}.phase === "open" && !${CARD}.inside && !${CARD}.away`;
      if (!(await c.ev(fresh))) miss(c, "jy_eye_call", "the card is not a fresh summons");
      else {
        if (!(await seen(c, SHEET("junyi")))) await c.click(EYE);
        if (await seen(c, SHEET("junyi"))) await c.shoot("jy_eye_call", { who: "p1" });
        else miss(c, "jy_eye_call", "no 軍議 row under 眼下");
        if (await openJy(c) && await seen(c, ".jh-sheet .jy-call") && await seen(c, ".jh-sheet .jy-go") && await seen(c, ".jh-sheet .jy-skip")) await c.shoot("jy_call", { who: "p1" });
        else miss(c, "jy_call", "no summons with 赴會 and 告假 in the layer");
      }
    }
    // p3 sends word
    if (await enter(c, "p3")) {
      if (!(await openJy(c))) miss(c, "jy_away", "no council layer");
      else {
        await c.click(".jh-sheet .jy-skip");
        const away = ((await seat(c, "guan")) || {}).away || [];
        if (!away.includes(J.key.p3)) miss(c, "jy_away", "the seat has no away for them");
        else {
          await c.load("/");
          if (!(await c.ev(`!!(${CARD} && ${CARD}.away)`))) miss(c, "jy_away", "the card is not away");
          else {
            if (await openJy(c) && await seen(c, ".jh-sheet .jy-note")) await c.shoot("jy_away", { who: "p3" });
            else miss(c, "jy_away", "no note in the layer");
            await c.load("/");
            await c.click(EYE);
            if (await seen(c, '[data-act="jh-wait"]')) await c.click('[data-act="jh-wait"]');
            if (await seen(c, `.jh-row.wait ${SHEET("junyi")}`)) await c.shoot("jy_eye_wait", { who: "p3" });
            else miss(c, "jy_eye_wait", "no 軍議 row in 在等的");
          }
        }
      }
    }
  }],
  // p1 goes in: the table, a colleague's seat, a token in hand, the formation of the first road laid and a line said with it
  ["jy_room", async (c) => {
    if (!J.pick || !J.open || !(await enter(c, "p1"))) return;
    if (!(await openJy(c))) return miss(c, "jy_room", "no council layer");
    await c.click(".jh-sheet .jy-go");
    const inside = ((await seat(c, "guan")) || {}).inside || [];
    if (!inside.includes(J.key.p1)) return miss(c, "jy_room", "the seat has no inside for them");
    await until(c, `!!(${CARD} && ${CARD}.inside && ${CARD}.table)`, 5000);
    // what the page draws right after 赴會 (kept in the facts): the layer still up as the table, or not
    c.report.facts.jy_after_go = await c.ev(`({ sheet: S.jhSheet || null, tent: !!document.querySelector(".jh-sheet .jy-tent"), story: !!document.querySelector('[data-act="story-ok"]') })`);
    if (!(await c.ev(`!!document.querySelector(".jh-sheet .jy-tent")`))) {
      if (await seen(c, '[data-act="story-ok"]')) { await c.shoot("jy_enter", { who: "p1" }); await c.click('[data-act="story-ok"]'); }
      if (!(await openJy(c))) return miss(c, "jy_room", "no council layer after 赴會");
    }
    const k = await card(c);
    if (!k || !k.inside || !k.table || !k.colleagues) return miss(c, "jy_room", "the card has no table or colleagues");
    if (!(await pics(c))) return miss(c, "jy_room", "the table's pictures are not in");
    const room = (await c.ev(`document.querySelectorAll(".jh-sheet [data-act='jy-seat']").length`)) === 6 && await seen(c, ".jh-sheet .jy-say.host") && await seen(c, ".jh-sheet .jy-box");
    if (room) await c.shoot("jy_room", { who: "p1" });
    else miss(c, "jy_room", "not six seats, the lord's words and the box");
    const man = k.colleagues.find((x) => x.road);
    if (!man) miss(c, "jy_seat", "no colleague with a road");
    else {
      await c.click(`.jh-sheet [data-act="jy-seat"][data-who=${q(man.id)}]`);
      if ((await c.ev(`S.jy && S.jy.who`)) === man.id && await seen(c, ".jh-sheet .jy-tok.ghost") && await seen(c, ".jh-sheet .jy-say .jy-back")) await c.shoot("jy_seat", { who: "p1" });
      else miss(c, "jy_seat", `${man.id}'s seat did not show his formation and 附議`);
    }
    const anchor = k.table.anchor;
    await c.click(`.jh-sheet [data-act="jy-seat"][data-who="me"]`);
    await c.click(`.jh-sheet [data-act="jy-tok"][data-tok=${q(anchor)}]`);
    if ((await c.ev(`S.jy && S.jy.hand`)) === anchor && await seen(c, ".jh-sheet .jy-spot.can")) await c.shoot("jy_hand", { who: "p1", light: true });
    else miss(c, "jy_hand", `${anchor} is not in hand`);
    const road = (k.roads[0] || {}).id;
    const form = (k.table.forms || {})[road] || {};
    for (const [tok, spot] of Object.entries(form)) {
      if ((await c.ev(`S.jy && S.jy.hand`)) !== tok) await c.click(`.jh-sheet [data-act="jy-tok"][data-tok=${q(tok)}]`);
      await c.click(`.jh-sheet [data-act="jy-spot"][data-spot=${q(spot)}]`);
    }
    const name = (k.roads[0] || {}).name || "";
    const laid = Object.keys(form).length > 0 && await c.ev(`(() => { const p = (S.jy && S.jy.placed) || {}, f = ${q(form)}; return Object.keys(f).length === Object.keys(p).length && Object.keys(f).every((t) => p[t] === f[t]); })()`)
      && (await c.ev(`(document.querySelector(".jh-sheet .jy-read-road strong") || {}).innerText || ""`)) === name && await seen(c, ".jh-sheet .jy-read-force");
    if (!laid) return miss(c, "jy_formed", `the formation of ${road} is not on the table as the card has it`);
    await c.shoot("jy_formed", { who: "p1" });
    // no reload between the tokens and the line
    const line = "末將願率本部依此陣行事";
    const w = await words(c, "guan", line);
    if (w && w.problem) return miss(c, "jy_said_form", `the line is turned away: ${w.problem}`);
    c.log("speak", await c.fillAndSend(".jh-sheet #jy-text", line));
    if (!(await until(c, `!!(${CARD} && ${CARD}.mine)`, 70000))) return miss(c, "jy_said_form", "no 你主張 after 70 s");
    const mine = await mineOf(c);
    const said = await saidBy(c, "guan", "p1");
    const ok = mine.how === "陣" && mine.road === road && mine.form && Object.keys(form).every((t) => mine.form[t] === form[t]) && said && said[0] === road;
    if (!ok) return miss(c, "jy_said_form", `the line was taken as ${JSON.stringify(mine)}`);
    if (await seen(c, ".jh-sheet .jy-mine") && !(await seen(c, ".jh-sheet #jy-speak")) && !(await seen(c, ".jh-sheet .jy-pick"))) await c.shoot("jy_said_form", { who: "p1" });
    else miss(c, "jy_said_form", "the box and the tokens are still there, or no 你主張");
  }],
  // p2 goes in and speaks with no tokens: a line that hits no road (not taken, a toast), then one built from another road's keywords
  ["jy_keys", async (c) => {
    if (!J.pick || !J.open) return;
    await c.leave();
    const go = await c.api("p2", "/api/choose", { id: "junyi:go" });
    c.log("p2 go", go.status);
    if (!(await enter(c, "p2"))) return;
    if (!(await c.ev(`!!(${CARD} && ${CARD}.inside)`))) return miss(c, "jy_unheard", "not inside");
    if (!(await openJy(c))) return miss(c, "jy_unheard", "no council layer");
    const k = await card(c);
    const keys = ((await words(c, "guan", "")) || {}).keys || {};
    const first = (k.roads[0] || {}).id;
    let zero = null;
    for (const t of ["今日天色甚好眾人且飲一杯", "且先喝口熱湯再說", "末將今夜只是來聽聽"]) {
      const w = await words(c, "guan", t);
      if (w && !w.problem && Object.values(w.hits).every((n) => n === 0)) { zero = t; break; }
    }
    if (!zero) miss(c, "jy_unheard", "no line that hits no road and passes the checks");
    else {
      c.log("speak zero", await c.fillAndSend(".jh-sheet #jy-text", zero));
      const toast = await until(c, `(() => { const t = document.querySelector("#toast"); return !!t && t.classList.contains("show") && !!t.innerText.trim(); })()`, 70000);
      if (!toast || (await mineOf(c)) || await saidBy(c, "guan", "p2")) miss(c, "jy_unheard", "the line was taken, or no toast");
      else await c.shoot("jy_unheard", { who: "p2", toast: true });
    }
    let hit = null;
    for (const r of k.roads.map((x) => x.id).filter((id) => id !== first)) {
      const ks = keys[r] || [];
      if (!ks.length) continue;
      const t = `${ks.slice(0, 2).join("")}方為上策`;
      const w = await words(c, "guan", t);
      const others = Object.entries((w && w.hits) || {}).filter(([id]) => id !== r).map(([, n]) => n);
      if (w && !w.problem && w.hits[r] > Math.max(0, ...others)) { hit = { road: r, text: t }; break; }
    }
    if (!hit) return miss(c, "jy_said_keys", "no line built from another road's keywords that hits it alone");
    await c.load("/");
    if (!(await openJy(c))) return miss(c, "jy_said_keys", "no council layer");
    c.log("speak keys", hit.road, await c.fillAndSend(".jh-sheet #jy-text", hit.text));
    if (!(await until(c, `!!(${CARD} && ${CARD}.mine)`, 70000))) return miss(c, "jy_said_keys", "no 你主張 after 70 s");
    const mine = await mineOf(c);
    const said = await saidBy(c, "guan", "p2");
    if (mine.how === "策" && mine.road === hit.road && said && said[0] === hit.road) await c.shoot("jy_said_keys", { who: "p2" });
    else miss(c, "jy_said_keys", `taken as ${JSON.stringify(mine)}, not ${hit.road}`);
  }],
  // the other side: p6 goes in, listens to a colleague with a road and backs him
  ["jy_back", async (c) => {
    if (!J.pick || !J.open || !(await enter(c, "p6"))) return;
    if (!(await openJy(c))) return miss(c, "jy_backed", "no council layer");
    await c.click(".jh-sheet .jy-go");
    if (!(((await seat(c, "huang")) || {}).inside || []).includes(J.key.p6)) return miss(c, "jy_backed", "the seat has no inside for them");
    await until(c, `!!(${CARD} && ${CARD}.inside && ${CARD}.table)`, 5000);
    if (!(await openJy(c))) return miss(c, "jy_backed", "no council layer after 赴會");
    const k = await card(c);
    const man = ((k && k.colleagues) || []).find((x) => x.road);
    if (!man) return miss(c, "jy_backed", "no colleague with a road");
    await c.click(`.jh-sheet [data-act="jy-seat"][data-who=${q(man.id)}]`);
    if ((await c.click(".jh-sheet .jy-say .jy-back")) !== "ok") return miss(c, "jy_backed", "no 附議");
    if (!(await until(c, `!!(${CARD} && ${CARD}.mine)`, 15000))) return miss(c, "jy_backed", "no 你主張");
    const mine = await mineOf(c);
    const said = await saidBy(c, "huang", "p6");
    if (mine.how !== "附" || mine.road !== man.road || !said) return miss(c, "jy_backed", `taken as ${JSON.stringify(mine)}`);
    if (!(await openJy(c)) || !(await pics(c))) return miss(c, "jy_backed", "the table's pictures are not in");
    await c.shoot("jy_backed", { who: "p6" });
  }],
  // p4 goes in and has no word; p5 never answers
  ["jy_none", async (c) => {
    if (!J.pick || !J.open) return;
    await c.leave();
    c.log("p4 go", (await c.api("p4", "/api/choose", { id: "junyi:go" })).status);
    if (!(await enter(c, "p4"))) return;
    if (!(await openJy(c))) return miss(c, "jy_none", "no council layer");
    if ((await c.click(".jh-sheet .jy-box .jy-skip")) !== "ok") return miss(c, "jy_none", "no 無異議");
    if (!(await until(c, `!!(${CARD} && ${CARD}.mine)`, 15000))) return miss(c, "jy_none", "no 你主張");
    const mine = await mineOf(c);
    const said = await saidBy(c, "guan", "p4");
    if (mine.road !== "" || !said) return miss(c, "jy_none", `taken as ${JSON.stringify(mine)}`);
    if (!(await openJy(c)) || !(await seen(c, ".jh-sheet .jy-mine.none"))) return miss(c, "jy_none", "no 這一場你沒有主張");
    await c.shoot("jy_none", { who: "p4" });
  }],
  // the council rises: the hours to its close, never past the great event; everyone syncs in the same order and the records go out
  ["jy_record", async (c) => {
    if (!J.pick || !J.open) return;
    const t = await when(c);
    const row = t && t.rows.find((r) => r.id === J.pick.id);
    if (!row) return miss(c, "jy_record", `${J.pick.id} is no longer to come`);
    const h = hoursTo(t.now, row.close);
    if (t.now + h * HOUR >= row.at) return miss(c, "jy_record", `${h} hours would carry past the great event`);
    await ff(c, h);
    const g = await seat(c, "guan"), y = await seat(c, "huang");
    c.report.facts.jy_decided = { guan: g && g.decided, huang: y && y.decided, adopted: g && (g.adopted || []).map((k) => Object.entries(J.key).find(([, v]) => v === k)?.[0] || "?"),
      council: g && g.council, foe: y && y.council };
    if (!g || !g.decided || !y || !y.decided) return miss(c, "jy_record", "a side has not decided");
    J.decided = true;
    if (await enter(c, "p1")) {
      const k = await card(c);
      const r = (k && k.record) || {};
      c.report.facts.jy_clash = r.clash || null;
      const roleId = ((g.council || {}).roles || {})[J.key.p1] || "";
      const roleName = roleId ? await c.py(`out = content.config.battle.roles.get(${q(roleId)}, "")`) : "";
      c.report.facts.jy_role = { id: roleId, name: roleName, record: r.role || "" };
      if (!(k && k.phase === "decided" && r.road === g.decided && r.clash && r.clash.live)) miss(c, "jy_record", "the card's record is not the decided road with a live clash");
      else if (!(await openJy(c)) || !(await pics(c))) miss(c, "jy_record", "no record layer, or its pictures are not in");
      else if (!(await seen(c, ".jh-sheet .jy-record")) || !(await seen(c, ".jh-sheet .jy-table-stamp")) || !(await seen(c, ".jh-sheet .jy-hits"))) miss(c, "jy_record", "no record, stamp or clash marks");
      else if (r.role && (r.role !== roleName || !(await seen(c, ".jh-sheet .jy-role-mine")))) miss(c, "jy_record", `the post ${r.role} is not the one the council left (${roleName}) or not drawn`);
      else await c.shoot("jy_record", { who: "p1" });
      if (!(((await seat(c, "guan")) || {}).told || []).includes(J.key.p1)) miss(c, "jy_journal", "the record was not told to them");
      else if ((await news(c, "journal")) === "ok" && await until(c, `(document.querySelector(".jw-sheet") || {}).innerText?.includes("議事錄") || false`, 5000)) await c.shoot("jy_journal", { who: "p1" });
      else miss(c, "jy_journal", "no 議事錄 in 日誌");
      if ((await news(c, "chronicle")) === "ok" && await until(c, `(document.querySelector(".jw-sheet") || {}).innerText?.includes("議事，定策") || false`, 5000)) await c.shoot("jy_chronicle", { who: "p1" });
      else miss(c, "jy_chronicle", "no 議事，定策 in 江湖史");
    }
    if (await enter(c, "p2")) {
      const k = await card(c);
      if (k && k.phase === "decided" && k.record && await openJy(c) && await seen(c, ".jh-sheet .jy-record")) await c.shoot("jy_record_other", { who: "p2" });
      else miss(c, "jy_record_other", "no record");
    }
    if (await enter(c, "p3")) {
      const k = await card(c);
      if (k && k.phase === "decided" && k.away && k.record && await openJy(c) && await seen(c, ".jh-sheet .jy-record") && await seen(c, ".jh-sheet .jy-note")) await c.shoot("jy_record_away", { who: "p3" });
      else miss(c, "jy_record_away", "no record with the away note");
    }
    if (await enter(c, "p5")) {
      const k = await card(c);
      if (!(k && k.phase === "decided" && !k.inside && !k.away && k.record)) miss(c, "jy_record_late", "the card is not a decided council they never came to");
      else {
        await c.click(EYE);
        if (await seen(c, '[data-act="jh-wait"]')) await c.click('[data-act="jh-wait"]');
        if (!(await seen(c, `.jh-row.wait ${SHEET("junyi")}`))) miss(c, "jy_record_late", "their council is not in 在等的");
        else if ((await c.click(`.jh-row.wait ${SHEET("junyi")}`)) === "ok" && await until(c, `!!document.querySelector(".jh-sheet .jy-record")`, 5000) && await seen(c, ".jh-sheet .jy-note")) await c.shoot("jy_record_late", { who: "p5" });
        else miss(c, "jy_record_late", "no record with the late note");
      }
    }
  }],
  // last: past the great event, the battle it feeds. The council's first order and the post it named, read back before any picture
  ["jy_battle", async (c) => {
    if (!J.decided) return;
    const t = await when(c);
    const row = t && t.rows.find((r) => r.id === J.pick.id);
    if (!row) return miss(c, "jy_battle", `${J.pick.id} is no longer to come`);
    await ff(c, hoursTo(t.now, row.at));
    const BRIEF = "b = world.get_battle(); out = None if b is None else {'phase': b.phase, 'id': b.battle_id, 'plans': {k: list(v) for k, v in b.plans.items()}, 'orders': dict(b.orders), 'roles': {k: v.role for k, v in b.participants.items()}, 'loc': getattr(b, 'location', None) or getattr(b, 'region', None)}";
    c.report.facts.jy_battle_muster = await c.py(BRIEF);
    const m = await c.api("p1", "/api/main");
    c.report.facts.jy_battle_opts = ((m.json && m.json.options) || []).map((o) => o.id).filter((id) => id.startsWith("battle:"));
    c.log("join", (await c.api("p1", "/api/choose", { id: "battle:join:guan" })).status);
    c.report.facts.jy_battle_joined = await c.py(BRIEF);
    for (let hop = 0; hop < 6; hop++) {
      await c.py("CLOCK['now'] += 600; out = 1");
      await c.api("admin", "/api/do/fast_forward", { hours: 1 });
      const g = await c.api("p1", "/api/main");
      if (g.json && g.json.battle_gauge && g.json.battle_gauge.phase === "active") break;
    }
    const b = await c.py(BRIEF);
    c.report.facts.jy_battle_active = b;
    const plan = (b && b.plans && b.plans.guan) || [];
    const role = ((await seat(c, "guan")) || {}).council?.roles?.[J.key.p1] || "";
    if (!b || b.phase !== "active") return miss(c, "jy_battle_order", "the battle is not on");
    if (!plan[1] || b.orders.guan !== plan[0]) return miss(c, "jy_battle_order", `the order ${b.orders.guan} is not the council's ${plan[0]}`);
    if (!role || b.roles[J.key.p1] !== role) return miss(c, "jy_battle_order", `the post ${b.roles[J.key.p1]} is not the council's ${role}`);
    const note = await c.py(`from tianxia.features.battle import instance as bi; out = bi.PLAN_NOTE.format(road=${q(plan[1])})`);
    await c.asPlayer("p1");
    // the battle's overlay comes up on the first look at an opened battle (c round's bt_open_overlay): closed the way a player does
    for (let i = 0; i < 30 && !(await c.ev(`!!document.getElementById("bp-ov")`)); i++) await c.sleep(100);
    await c.ev(`(() => { const e = document.getElementById("bp-ov"); if (e) e.click(); return 1; })()`);
    await c.sleep(420);
    // the panel draws the order as {name, move, pct} (web/battle.js bpPanelHtml): the move is the council's; whether the line that
    // says so (PLAN_NOTE) is anywhere on the page is kept in the facts
    c.report.facts.jy_battle_note_drawn = !!note && await c.ev(`(document.getElementById("app") || document.body).innerText.includes(${q(note.replace(/^。/, ""))})`);
    if (await until(c, `[...document.querySelectorAll(".bp-order")].some((e) => e.innerText.includes(${q(plan[0])}))`, 8000)) await c.shoot("jy_battle_order", { who: "p1" });
    else miss(c, "jy_battle_order", "the council's order is not on the battle card");
  }],
];
