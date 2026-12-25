"""註冊的兩個勾選（web/terms.js；帳號與客服第 206 批）：註冊模式的 #gate-form 與 identity 建角色那一張插兩個勾選與 hidden 版號，
登入模式與殼自己的 #create-form 不插；/api/terms/version 非 200（關著 404）不插、這一頁不再問；沒全勾就送出擋下、寫那一句。
terms.js 整支載進來（node 沒有 MutationObserver，觀察那一段跳過），假 DOM 只認這支用到的選擇器。"""
from __future__ import annotations

from webharness import WEB, run

DRIVER = r"""
const tSrc = fs.readFileSync(input.terms, "utf8").replace(/\r\n/g, "\n");
function mkForm(id, html) {
  const f = { id, inserted: "", msgText: "", boxes: [] };
  const put = (where, v) => {
    f.inserted += v;
    f.boxes = [...f.inserted.matchAll(/type="checkbox" name="(\w+)"/g)].map((m) => ({ name: m[1], checked: false }));
  };
  const msg = { insertAdjacentHTML: put, set textContent(v) { f.msgText = v; }, get textContent() { return f.msgText; } };
  f.querySelector = (sel) => {
    if (sel === '[name="again"]') return html.includes('name="again"') ? {} : null;
    if (sel === ".terms-check") return f.inserted.includes("terms-check") ? {} : null;
    if (sel === ".form-msg") return msg;
    return null;
  };
  f.querySelectorAll = (sel) => (sel === '.terms-check input[type="checkbox"]' ? f.boxes : []);
  f.insertAdjacentHTML = put;
  return f;
}
function load(forms, reply) {
  const fetched = [];
  const document = { querySelectorAll: () => forms };
  const fetch = (url) => { fetched.push(url); return reply(url); };
  const kit = new Function("document", "fetch", tSrc + "\nreturn { termsInsertChecks, termsBlockSubmit };")(document, fetch);
  return { kit, fetched };
}
const ok = (url) => Promise.resolve({ ok: true, json: () => Promise.resolve({ version: "v9" }) });
const gone = () => Promise.resolve({ ok: false, json: () => Promise.resolve({}) });
const down = () => Promise.reject(new Error("offline"));
function submit(kit, form) {
  const ev = { target: form, prevented: 0, stopped: 0, preventDefault() { this.prevented++; }, stopImmediatePropagation() { this.stopped++; } };
  kit.termsBlockSubmit(ev);
  return [ev.prevented, ev.stopped, form.msgText];
}
async function resend(reply) {
  const form = mkForm("gate-form", '<input name="again">');
  const hidden = { value: "" };
  const base = form.querySelector;
  form.querySelector = (sel) => (sel === '[name="terms_version"]' ? hidden : base(sel));
  let n = 0;
  const t = load([form], (url) => reply(url, ++n));
  await t.kit.termsInsertChecks();
  hidden.value = /name="terms_version" value="(\w+)"/.exec(form.inserted)[1];
  form.boxes.forEach((b) => { b.checked = true; });
  const shell = []; // app.js 那一支：沒被擋下（stopImmediatePropagation）才輪得到，記下它看到的版號
  const events = [];
  const fire = () => {
    const ev = { target: form, prevented: 0, stopped: 0, preventDefault() { this.prevented++; }, stopImmediatePropagation() { this.stopped++; } };
    t.kit.termsBlockSubmit(ev);
    events.push([ev.prevented, ev.stopped]);
    if (!ev.stopped) shell.push(hidden.value);
  };
  form.requestSubmit = () => { if (events.length < 5) fire(); };
  fire();
  await new Promise((r) => setTimeout(r, 10));
  return { events, shell, fetched: t.fetched, msg: form.msgText };
}
async function main() {
  const out = {};
  const reg = mkForm("gate-form", '<input name="again">'), login = mkForm("gate-form", ""), idp = mkForm("idp-create-form", ""),
    create = mkForm("create-form", "");
  const a = load([reg, login, idp, create], ok);
  await a.kit.termsInsertChecks();
  await a.kit.termsInsertChecks();
  out.insert = { reg: reg.inserted, login: login.inserted, idp: idp.inserted, create: create.inserted, fetched: [...a.fetched] }; // 抄一份：第 210 批起送出前會再問一次
  out.blocked = [submit(a.kit, reg)];
  reg.msgText = "";
  reg.boxes[0].checked = true;
  out.blocked.push(submit(a.kit, reg));
  reg.msgText = "";
  reg.boxes[1].checked = true;
  out.passed = submit(a.kit, reg);
  out.loginPassed = submit(a.kit, login);
  const reg404 = mkForm("gate-form", '<input name="again">');
  const b = load([reg404], gone);
  await b.kit.termsInsertChecks();
  await b.kit.termsInsertChecks();
  out.gone = { inserted: reg404.inserted, fetched: b.fetched, passed: submit(b.kit, reg404) };
  const regDown = mkForm("gate-form", '<input name="again">');
  const c = load([regDown], down);
  await c.kit.termsInsertChecks();
  await c.kit.termsInsertChecks();
  out.down = { inserted: regDown.inserted, fetched: c.fetched };
  // 第 210 批：兩格都勾了，送出前重問一次版號（條款改版後沒重新整理的註冊頁）：攔下、重問、換 hidden、requestSubmit 再送一次放行
  out.fresh = await resend((url, n) => Promise.resolve({ ok: true, json: () => Promise.resolve({ version: n === 1 ? "v9" : "v10" }) }));
  out.freshDown = await resend((url, n) => (n === 1 ? ok(url) : down()));
  return out;
}
finish(main());
"""


def _run():
    return run(DRIVER, {"terms": str(WEB / "terms.js")})


def test_checks_inserted_in_register_mode_only():
    out = _run()["insert"]
    for html in (out["reg"], out["idp"]):
        assert html.count('class="terms-check"') == 2  # 問兩次也只插一次
        assert 'type="checkbox" name="age_ok"' in html and 'type="checkbox" name="terms_agree"' in html
        assert '<input type="hidden" name="terms_version" value="v9">' in html
        assert "我已成年，或已取得法定代理人同意" in html
        assert '《<a href="/terms" target="_blank" rel="noopener">使用條款</a>》' in html
        assert '《<a href="/privacy" target="_blank" rel="noopener">隱私權條款</a>》' in html
    assert out["login"] == "" and out["create"] == ""
    assert out["fetched"] == ["/api/terms/version"]  # 版號只問一次


def test_unticked_submit_is_blocked_with_the_line():
    out = _run()
    need = "請先勾選上面兩項（已成年或已取得法定代理人同意、同意使用條款與隱私權條款），再送出。"
    assert out["blocked"] == [[1, 1, need], [1, 1, need]]  # 沒勾、只勾一個
    # 第 210 批起兩格都勾了的第一次送出也先攔下、重問版號再放行（test_submit_reasks_version_then_goes）；不寫「請先勾選」那一句
    assert out["passed"] == [1, 1, ""] and out["loginPassed"] == [0, 0, ""]


def test_submit_reasks_version_then_goes():
    fresh = _run()["fresh"]
    assert fresh["fetched"] == ["/api/terms/version", "/api/terms/version"]  # 插的時候一次、送出前重問一次
    assert fresh["events"] == [[1, 1], [0, 0]] and fresh["shell"] == ["v10"]  # 攔一次、帶新版號再送一次，app.js 那一支只收到一次
    assert fresh["msg"] == ""


def test_submit_reask_failure_keeps_old_version():
    down = _run()["freshDown"]
    assert down["events"] == [[1, 1], [0, 0]] and down["shell"] == ["v9"]  # 問不到：照舊版號放行一次，讓伺服器那一句擋；不無窮攔


def test_version_404_inserts_nothing():
    out = _run()
    assert out["gone"] == {"inserted": "", "fetched": ["/api/terms/version"], "passed": [0, 0, ""]}  # 關著：不插、不再問、照常送
    assert out["down"] == {"inserted": "", "fetched": ["/api/terms/version", "/api/terms/version"]}  # 斷線：下一次再問


def test_terms_js_marks_new_words():
    text = (WEB / "terms.js").read_text(encoding="utf-8")
    for line in text.splitlines():
        if any(s in line for s in ("我已成年，或已取得法定代理人同意\"", "我已讀過並同意", "請先勾選上面兩項", "請看過這次改了什麼")):
            assert "待 joy 潤" in line, line


# 第 243 批：同意那一層（termsLayerHtml）與同意記哪一種（termsSource）
LAYER_DRIVER = r"""
const tSrc = fs.readFileSync(input.terms, "utf8").replace(/\r\n/g, "\n");
const kit = new Function("document", "fetch", tSrc + "\nreturn { termsLayerHtml, termsSource };")({ querySelectorAll: () => [] }, () => Promise.reject(new Error("x")));
const base = { version: "v2", email: "a@b.c", summary: ["一", "<二>"] };
const must = { ...base, need: "must", deadline: null }, ask = { ...base, need: "ask", deadline: "2026-12-06" }, upd = { ...must, update: true };
finish({
  must: kit.termsLayerHtml(must), ask: kit.termsLayerHtml(ask), update: kit.termsLayerHtml(upd),
  source: [kit.termsSource(must), kit.termsSource(upd), kit.termsSource(ask)],
});
"""


def _layer_html(lead: str, later: bool, no_line: str, logout: bool) -> str:
    """第 243 批以前 terms.js 畫出來的那一層（在 base 的 terms.js 上量的），逐字。"""
    return "\n".join([
        '<div class="terms-layer" role="dialog" aria-modal="true" aria-label="使用條款與隱私權條款">',
        '      <div class="terms-card card">',
        "        <h3>使用條款與隱私權條款</h3>",
        f"        <p>{lead}</p>",
        '        <p class="muted">重點：</p><ul><li>一</li><li>&lt;二&gt;</li></ul>',
        '        <p class="terms-links"><a href="/terms" target="_blank" rel="noopener">使用條款</a>・<a href="/privacy" target="_blank" rel="noopener">隱私權條款</a></p>',
        '        <p class="form-msg" role="alert"></p>',
        '        <button class="btn primary" data-terms="agree">我已成年，或已取得法定代理人同意，並同意以上條款</button>',
        '        <div class="terms-row">',
        "          " + ('<button class="btn ghost" data-terms="later">稍後再看</button>' if later else ""),
        '          <button class="btn ghost" data-terms="no">我不同意</button>',
        "        </div>",
        f'        <p class="terms-no muted" hidden>{no_line}</p>',
        "        " + ('<button class="btn ghost terms-out" data-act="logout" hidden>登出</button>' if logout else ""),
        "      </div></div>",
    ])


MUST_LEAD = "開始之前，請先看過並同意天下大勢的使用條款與隱私權條款。"
UPDATE_LEAD = "使用條款與隱私權條款有新版，請看過這次改了什麼，同意後繼續。"
NO_MUST = "不同意的話沒辦法進遊戲。要終止帳號、退還沒用掉的元寶，請寫信到 a@b.c。"
NO_ASK = "不同意新版的話，可以終止帳號並退還沒用掉的元寶，請寫信到 a@b.c。"


def test_layer_without_update_flag_is_unchanged_and_update_swaps_only_the_lead():
    out = run(LAYER_DRIVER, {"terms": str(WEB / "terms.js")})
    assert out["must"] == _layer_html(MUST_LEAD, False, NO_MUST, True)  # 新玩家第一次：一個字不變
    assert out["ask"] == _layer_html("使用條款與隱私權條款有新版。2026-12-06 以前沒有表示反對，就視為接受新版。", True, NO_ASK, False)
    assert out["update"] == _layer_html(UPDATE_LEAD, False, NO_MUST, True)  # 換版後的 must：只換開頭那一句、沒有稍後再看
    assert 'data-terms="later"' not in out["update"]
    assert out["source"] == ["gate", "update", "update"]  # 稽核分得出改版時同意的


DEFAULT_DRIVER = r"""
const tSrc = fs.readFileSync(input.terms, "utf8").replace(/\r\n/g, "\n");
const kit = new Function("document", "fetch", tSrc + "\nreturn { termsLayerHtml, termsSource };")({ querySelectorAll: () => [] }, () => Promise.reject(new Error("x")));
finish({ html: kit.termsLayerHtml(input.status), source: kit.termsSource(input.status) });
"""


def test_default_settings_show_an_old_consent_the_ask_layer_with_later(tmp_path):
    """第 246 批：預設設定（update_must 關）下，同意過舊版的人在考慮期內看到 ask 那一層：有「稍後再看」、開頭寫期限。"""
    from types import SimpleNamespace

    from tianxia.core.tuning.terms import TermsTuning
    from tianxia.features.terms import routes as terms_routes
    from tianxia.features.terms import rules

    data = rules.load()
    db = tmp_path / "t.db"
    shell = SimpleNamespace(CONTENT=SimpleNamespace(config=SimpleNamespace(terms=TermsTuning(enabled=True))),
                            default_path=lambda: db, time=SimpleNamespace(time=lambda: rules.published_at(data) + 86400))
    terms_routes.consent_store(shell).record("ab", "2026-11-v1", "register", 1.0)
    status = terms_routes.status(shell, "ab")
    assert status["need"] == "ask" and "update" not in status
    out = run(DEFAULT_DRIVER, {"terms": str(WEB / "terms.js"), "status": status})
    assert 'data-terms="later"' in out["html"] and status["deadline"] in out["html"]
    assert UPDATE_LEAD not in out["html"] and out["source"] == "update"


# 第 255 批：分頁開著的時候才變成「必須同意」的人，殼 api() 把伺服器 403 的那一句（terms_base.GATE_NEED）跳成吐司；
# terms.js 看 #toast，字裡有「條款」、人在遊戲裡、同意層沒開、離上一次重問滿 5 秒，就放掉 termsAsked、重問 /api/terms 照回來的畫
REASK_DRIVER = r"""
const tSrc = fs.readFileSync(input.terms, "utf8").replace(/\r\n/g, "\n");
function load(text, stage, reply, layerOpen) {
  const fetched = [];
  const st = { inserted: "", layer: layerOpen ? { addEventListener() {}, remove() { st.layer = null; } } : null };
  const document = {
    querySelectorAll: () => [],
    getElementById: (id) => (id === "toast" ? { textContent: text } : null),
    querySelector: (sel) => (sel === ".terms-layer" ? st.layer : null),
    body: { insertAdjacentHTML: (where, html) => { st.inserted += html; st.layer = { addEventListener() {}, remove() { st.layer = null; } }; } },
  };
  const fetch = (url) => { fetched.push(url); return reply(url); };
  const kit = new Function("document", "fetch", "S", tSrc + "\nreturn { termsOnToast, termsShouldReask };")(document, fetch, { stage });
  return { kit, fetched, st };
}
const reply = (body) => () => Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
const must = { need: "must", version: "v2", email: "a@b.c", summary: [] };
const tick = () => new Promise((r) => setTimeout(r, 5));
async function main() {
  const out = {};
  const gate = input.gate;
  const a = load(gate, "game", reply(must), false);
  a.kit.termsOnToast();
  await tick();
  out.must = { fetched: [...a.fetched], drawn: a.st.inserted.includes("terms-layer"), later: a.st.inserted.includes('data-terms="later"') };
  a.st.layer = null; // 按了同意、層收掉
  a.kit.termsOnToast(); // 吐司馬上又跳一次：5 秒內不再打
  await tick();
  out.must.again = [...a.fetched];
  const b = load("體力不夠了。", "game", reply(must), false);
  b.kit.termsOnToast();
  await tick();
  out.other = b.fetched;
  const c = load(gate, "game", reply({ need: "" }), false);
  c.kit.termsOnToast();
  await tick();
  out.none = { fetched: c.fetched, inserted: c.st.inserted };
  const d = load(gate, "login", reply(must), false);
  d.kit.termsOnToast();
  await tick();
  out.notGame = d.fetched;
  const e = load(gate, "game", reply(must), true);
  e.kit.termsOnToast();
  await tick();
  out.layerOpen = e.fetched;
  const f = load(gate, "game", () => Promise.reject(new Error("offline")), false);
  f.kit.termsOnToast();
  await tick();
  out.down = { fetched: f.fetched, inserted: f.st.inserted };
  const q = (o) => a.kit.termsShouldReask({ text: gate, inGame: true, layerOpen: false, now: 10000, last: 0, ...o });
  out.table = [
    q({}), q({ text: "體力不夠了。" }), q({ inGame: false }), q({ layerOpen: true }),
    q({ now: 14999, last: 10000 }), q({ now: 15000, last: 10000 }), q({ text: "" }), q({ text: null }),
  ];
  return out;
}
finish(main());
"""


def _reask():
    from tianxia.core import terms_base

    return run(REASK_DRIVER, {"terms": str(WEB / "terms.js"), "gate": terms_base.GATE_NEED})


def test_gate_line_keeps_the_word_terms_js_watches_for():
    from tianxia.core import terms_base

    assert "條款" in terms_base.GATE_NEED, "web/terms.js 靠這兩個字認出被擋的那一句，潤字時留著，或兩邊一起改"


def test_blocked_toast_reasks_and_draws_the_layer_once():
    out = _reask()
    assert out["must"] == {"fetched": ["/api/terms"], "drawn": True, "later": False, "again": ["/api/terms"]}  # 拿掉重問就是空的


def test_other_toasts_and_states_do_not_reask():
    out = _reask()
    assert out["other"] == [] and out["notGame"] == [] and out["layerOpen"] == []
    assert out["none"] == {"fetched": ["/api/terms"], "inserted": ""}  # 別的分頁按過同意：問了、什麼都不畫
    assert out["down"] == {"fetched": ["/api/terms"], "inserted": ""}  # 斷線：照舊下一次再問


def test_should_reask_table():
    assert _reask()["table"] == [True, False, False, False, False, True, False, False]


def test_toast_is_observed():
    """node 沒有 MutationObserver，觀察那一段跑不到：掃原始碼守住接線，免得接線被拿掉測試還綠。"""
    text = (WEB / "terms.js").read_text(encoding="utf-8")
    watch = text[text.index('if (typeof MutationObserver !== "undefined"'):]
    assert 'document.getElementById("toast")' in watch and "termsOnToast()" in watch
