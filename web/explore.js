/* 天下大勢的網頁前端：找素材的分支（探索那一格展開的輪）（全部拆包第 67 批從 main.js 切出來）。
 *
 * 跟 app.js 一樣是一般的 <script>：頂層的名字同在一個全域裡。/ 的 script 標籤由伺服器照 FEATURES 生成、排在 app.js 前面。
 */
"use strict";

  // 找素材分支（第 32 項，計畫 2.1 甲）：「找素材」那一顆是展開鈕（再點一次收起；入口灰著〔分支都按不下去〕時不展開），
  // 點開了在它底下攤一排分支（兩欄：名字一行、「體力 6・剛、慢」一行），最後一顆「自己說…」佔一整列；點了「自己說…」換成 20 字的
  // 輸入框（S.gatherSaying），送 /api/do/gather_text（gatherSay）。展開記在 S.gatherOpen，做完一件事不收（下次點探索就直接看到分支，
  // 少按一下）；換到沒有分支的地方就不畫。字待 joy 潤
  // 輸入框的提示照別的 20 字輸入框寫字數（隨口應對「…（20字內）」、對話「想對他說的話（20字內）」）。這一格縮在分支那一排裡，比那兩格窄：
  // 320 寬扣掉內距只剩 152 像素（16px 的字九個多），原本的「怎麼找？例：沿著獸徑找落羽」208 像素切在「沿著獸徑」，例句拿掉（FB-460）
  const GATHER_SAY_HINT = "怎麼找？（20字內）"; // 待 joy 潤：輸入框的提示
  const GATHER_SAY_GO = "去找"; // 待 joy 潤：送出鈕
  function gatherWheel(o, branches) {
    const open = !!S.gatherOpen && o.enabled;
    const head = `
          <button class="btn gather-head${open ? " on" : ""}" data-act="gather-wheel" aria-expanded="${open}" ${o.enabled ? "" : "disabled"}><span>${esc(o.label)}</span><span class="gather-caret" aria-hidden="true">${open ? "▴" : "▾"}</span></button>`;
    if (!open) return head;
    const say = branches.find((b) => b.id === GATHER_SAY_ID);
    const saying = !!(say && S.gatherSaying && say.enabled);
    // 兩欄排，分支是單數條時最後一條佔整列（.wide），旁邊不留一格空的（FB-461：嵩山深處挖礦、狩獵、深入，深入旁邊空著）
    const real = branches.filter((b) => b.id !== GATHER_SAY_ID);
    const wide = real.length % 2 ? real[real.length - 1].id : null;
    const cells = branches.filter((b) => !(saying && b.id === GATHER_SAY_ID)).map((b) => {
      const [name, detail] = optParts(b);
      return `<button class="btn gather-branch${b.id === GATHER_SAY_ID ? " say" : b.id === wide ? " wide" : ""}" data-act="choose" data-id="${esc(b.id)}" ${b.enabled ? "" : "disabled"}><span class="gb-text"><b>${esc(name)}</b>${detail ? `<small>${nbHtml(detail)}</small>` : ""}</span></button>`;
    }).join("");
    const form = saying ? `<form class="free answer gather-say" id="gather-say-form"><input class="input" name="text" maxlength="20" placeholder="${esc(GATHER_SAY_HINT)}" aria-label="${esc(say.label)}"><button class="btn primary small" type="submit">${esc(GATHER_SAY_GO)}</button></form>` : "";
    return `${head}<div class="gather-branches" role="group" aria-label="找素材">${cells}${form}</div>`;
  }

  // 找素材的「自己說」（第 32 項）：送出後要等模型評這個找法（同隨口應對），按鈕先寫「盤算中……」；等候的話照 waitLineFor(GATHER_SAY_ID)
  const GATHER_SAY_WAIT = "盤算中……"; // 待 joy 潤
  async function gatherSay(form, text) {
    await busy(async () => {
      form.querySelectorAll("input, button").forEach((el) => { el.disabled = true; });
      const submitBtn = form.querySelector("[type=submit]");
      submitBtn.textContent = GATHER_SAY_WAIT;
      const stop = watchQueue(submitBtn, GATHER_SAY_WAIT);
      try {
        const r = await api("/api/do/gather_text", { text });
        S.gatherSaying = false;
        S.wheelSel = null; // 同按了別的探索：收起展開的探索（分支展開與否照記著，S.gatherOpen）
        applyMain(r.main);
        const said = (r.message || "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
        // 被擋下來的那一句（字數不對、換了做法）在江湖紀錄裡沒有，用提示泡泡講；做成了的結果在「剛剛」
        if (said && !said.startsWith("你：")) toast(said);
        window.scrollTo({ top: 0, behavior: "smooth" });
      } finally {
        stop();
        form.querySelectorAll("input, button").forEach((el) => { el.disabled = false; });
        submitBtn.textContent = GATHER_SAY_GO;
      }
    }, waitLineFor(GATHER_SAY_ID));
  }

  async function exploreClick(act, el, ev) {
    switch (act) {
        case "gather-wheel": // 找素材分支（第 32 項）：「找素材」點了在它底下攤開（再點一次收起）；輸入框跟著收
          S.gatherOpen = !S.gatherOpen;
          S.gatherSaying = false;
          renderPage();
          if (S.gatherOpen) revealMoveCard();
          break;
        case "follow-ok": followDone(); break; // 後續那張小卡：知道了
    } // exploreClick
  } // exploreClick
  registerClicks(exploreClick, ["gather-wheel", "follow-ok"]);
  async function exploreForm(form, data) {
      if (form.id === "gather-say-form") {
        if (!data.text.trim()) return;
        await gatherSay(form, data.text.trim());
      } // exploreForm
  } // exploreForm
  registerForms(exploreForm, ["gather-say-form"]);

  // ── 後續（Joy 2026-12-12「劇情有後續的話 有時候玩家懶惰不會看完全文…跳顯小視窗，簡短描述情況跟後續要幹嘛」；開關 jianfa.explore_followup）──
  // 伺服器在探索碰上的事選完時多寫一行「後續：…」（探索包 followup.py 的 MARK，同一個字）：這裡把它從「剛剛」那一則裡挑出來，
  // 結果底下跳一張小卡（哪一件事、接下來去哪做什麼），按「知道了」收。走一趟停著看「果」的時候不跳：那一行直接畫在果那一塊裡（outing.js）。
  // 同一則只跳一次（記在這個瀏覽器 tianxia.followSeen：那一則的時刻＋那幾行）；江湖紀錄裡它就是一行字，回頭還看得到
  const FOLLOW_MARK = "後續：";
  const FOLLOW_HEAD = "後續";
  const FOLLOW_OK = "知道了";
  const FOLLOW_SEEN = "tianxia.followSeen";
  function followParts(html) { // 「剛剛」那一則（伺服器畫好的 HTML）：標題、後續那幾行（去掉開頭的「後續：」）、那一則的時刻
    const none = { lines: [], title: "", when: "" };
    if (!html || typeof document === "undefined" || typeof document.createElement !== "function") return none;
    const tmp = document.createElement("div");
    tmp.innerHTML = html;
    if (typeof tmp.querySelectorAll !== "function" || typeof tmp.querySelector !== "function") return none; // 測試的假頁面沒有這兩支：當作沒有後續
    const lines = [...tmp.querySelectorAll(".tx-line")].map((x) => x.textContent.trim()).filter((t) => t.startsWith(FOLLOW_MARK)).map((t) => t.slice(FOLLOW_MARK.length));
    const title = tmp.querySelector(".tx-title");
    const when = tmp.querySelector(".tx-when");
    return { lines, title: title ? title.textContent.trim() : "", when: when ? when.textContent.trim() : "" };
  }
  function followSeenKey(f) { return `${f.when}|${f.title}|${f.lines.join("|")}`; }
  function followCard() {
    if (!S.main || S.adminPage) return;
    const outing = document.getElementById("outing-pop");
    if (outing && !outing.hidden) return; // 走一趟：畫在果那一塊裡
    const f = followParts(S.main.now);
    if (!f.lines.length) return;
    const key = followSeenKey(f);
    let seen = "";
    try { seen = localStorage.getItem(FOLLOW_SEEN) || ""; } catch (e) { /* 讀不到照樣跳 */ }
    if (seen === key || document.getElementById("follow-pop")) return;
    const box = document.createElement("div");
    box.id = "follow-pop";
    box.className = "follow-wrap";
    box.dataset.key = key;
    box.innerHTML = `<div class="follow-card" role="dialog" aria-label="${FOLLOW_HEAD}">
      <p class="follow-head"><b class="follow-k">${FOLLOW_HEAD}</b>${f.title ? `<span>${esc(f.title)}</span>` : ""}</p>
      ${f.lines.map((t) => `<p class="follow-text">${esc(t)}</p>`).join("")}
      <button class="btn primary" data-act="follow-ok">${FOLLOW_OK}</button></div>`;
    document.body.appendChild(box);
  }
  function followDone() {
    const box = document.getElementById("follow-pop");
    if (!box) return;
    try { localStorage.setItem(FOLLOW_SEEN, box.dataset.key || ""); } catch (e) { /* 記不住就下次再跳一次 */ }
    box.remove();
  }
