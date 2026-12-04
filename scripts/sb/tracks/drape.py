"""same_behavior 一軌一檔：drape（這一檔登記 drape）。"""
from __future__ import annotations

import hashlib
import json
import re

from sb.harness import emit, new_web, note_new, register_track
from sb.tracks.facade import LOOM_OLD_SHEETS, FacadeScenario, missing_once, undeclared, unloaded, web_top

# ── shell_web（全部拆包第 67 批：style.css 照包分）─────────────────────────────────────
LOOM_HEAD = re.compile(r"^/\* 天下大勢：.*全部拆包第 \d+ 批從 (?:style|mall)\.css 切出來.*\*/$")  # 新檔第一行的說明（base 沒有）


def _drape_rules(css: str, media: str, sink: dict) -> None:
    """照瀏覽器讀的順序把樣式攤平：(media 條件, 選擇器, 屬性) → [值, ...]。多一個 } 不吃掉（瀏覽器會把它算進下一條的選擇器、那一條作廢），所以指紋連這種作廢也比。"""
    i, n = 0, len(css)
    while i < n:
        brace = css.find("{", i)
        if brace < 0:
            return
        semi = css.find(";", i, brace)  # 頂層的 @import 這種
        if semi >= 0 and css[i:semi].lstrip().startswith("@"):
            i = semi + 1
            continue
        depth, j = 1, brace + 1
        while j < n and depth:
            if css[j] == "{":
                depth += 1
            elif css[j] == "}":
                depth -= 1
            j += 1
        head, body = " ".join(css[i:brace].split()), css[brace + 1:j - 1]
        if head.startswith(("@media", "@supports")):
            _drape_rules(body, f"{media} & {head}" if media else head, sink)
        elif head.startswith("@"):
            sink.setdefault((media, head, ""), []).append(" ".join(body.split()))  # @keyframes 同名後蓋前、@font-face：整段當一個值
        else:
            for sel in re.split(r",(?![^()]*\))", head):
                for decl in re.split(r";(?![^()\"']*[\"')])", body):
                    if ":" in decl:
                        prop, value = decl.split(":", 1)
                        sink.setdefault((media, sel.strip(), prop.strip().lower()), []).append(" ".join(value.split()))
        i = j


class DrapeScenario(FacadeScenario):
    """樣式的一軌（全部拆包第 67 批；--track drape，自己一個資料庫）。班底的名字都是原創（PM 11/04）。
    別的軌比的是 API 與 js，樣式一個字都走不到；這一批把 web/style.css 切到各包的 web/<包>.css，同權重後蓋前，先後就是行為，所以另開這一軌。
    sheets 照 / 真的載入的 link 一支一支抓：
    以前就有的（LOOM_OLD_SHEETS）寫狀態碼、型別、快取標頭與先後；每一支的 ?v= 是不是內容的前十碼；
    「所有 css 的行」：每一支去掉新檔第一行說明之後的每一行（不含空行）排序取 sha256，加上行數——切檔只換位置，這個數字兩邊要一樣，改到任何一行就紅（selftest 改一個字就是這一條抓的）；
    「同選擇器同屬性的值」：照載入順序把規則攤平，(media, 選擇器, 屬性) → 值的序列，整張取 sha256——同一個選擇器在兩處寫同一個屬性、搬完誰蓋誰反了就紅，多一個 } 作廢的那一條也算在裡面。
    第 309 批在段尾接：/ 載入的樣式（先後，全部、扣 --new 的）、舊四支以外每一支（扣 --new 的）的狀態碼、型別、快取標頭、/ 上有而沒有任何一包宣告的樣式、
    web/ 底下沒被 / 連的 css（後兩格只印、不擋、不扣 --new）。讀回來對（expect，不成立整軌失敗）：各包宣告的每一支 css（web_files()，含 --new 的）
    在 / 上剛好一次——link 是手寫的，這一條補的是「宣告了、沒連到」這個洞；--new 的每一支都在 / 上（不然清單靜靜少一項）；每一支 200 而且 ?v= 對、
    沒帶版本號的樣式是空的（這兩條是保險，?v= 由伺服器現算）。
    這一軌走不到的：兩個不同的選擇器打到同一個元素時誰蓋誰（要看畫面，切檔時由 scripts/css_order_check.py 與波末實機守）；瀏覽器真的算出來的樣子；
    /journal.css 的 ?v=（只認 /static/ 的 link）；web/ 底下沒人連、沒人宣告的檔在 develop 上長期擋（沒有認了的名單）。
    半舊半新：樣式沒有寫到一半的狀態（/ 開機時算一次、不碰存檔）。切在玩家登入著、/ 已經拿過的那一刻；後半是新程式重新開機，同樣再抓一遍。
    假人：碰不到（假人只透過 Game 的公開行動做事，不抓網頁），所以沒有假人段；web/ 掃字另有測試。"""

    PLAYERS = {"織機客": "guan"}
    NEWBIE = "穿梭人"
    PHASES_FIRST = ["setup", "sheets", "half"]
    PHASES_SECOND = ["resume", "sheets_again"]
    GUEST = "織機客"

    def sheets(self) -> None:
        self.begin()
        client = self.clients[self.GUEST]
        html = client.get("/").text
        found = re.findall(r'<link rel="stylesheet" href="/static/([^"?]+)\?v=([0-9a-f]{10})">', html)
        emit("/ 載入的舊樣式（先後）", [name for name, _ in found if name in LOOM_OLD_SHEETS])
        lines: list[str] = []
        rules: dict = {}
        versions_ok = True
        rows, heads = [], {}
        for name, version in found:
            r = client.get(f"/static/{name}")
            right = hashlib.sha256(r.content).hexdigest()[:10] == version
            versions_ok &= right
            rows.append((name, r.status_code, right))
            heads[name] = [r.status_code, r.headers.get("content-type"), r.headers.get("cache-control")]
            if name in LOOM_OLD_SHEETS:
                emit(f"GET /static/{name}", [r.status_code, r.headers.get("content-type"), r.headers.get("cache-control")])
            body = r.text.replace("\r\n", "\n")
            sheet = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
            if name in new_web():  # compare --new（第 106 批）：新包的 css 不進 lines、rules，版本號照驗；蓋到舊選擇器的同一個屬性是行為，照紅
                note_new("css", name)
                mine: dict = {}
                _drape_rules(sheet, "", mine)
                for key, values in mine.items():
                    if key in rules:
                        rules[key] = rules[key] + values
                continue
            lines += [ln for ln in body.split("\n") if ln.strip() and not LOOM_HEAD.match(ln)]
            _drape_rules(sheet, "", rules)
        emit("每一支的版本號都是內容的前十碼", versions_ok)
        emit("所有 css 的行（排序）", [len(lines), hashlib.sha256("\n".join(sorted(lines)).encode("utf-8")).hexdigest()])
        flat = json.dumps(sorted((list(k), v) for k, v in rules.items()), ensure_ascii=False)
        emit("同選擇器同屬性的值（照載入順序）", [len(rules), hashlib.sha256(flat.encode("utf-8")).hexdigest()])
        bare = re.findall(r'<link rel="stylesheet" href="(/static/[^"?]+)">', html)
        emit("/ 沒帶版本號的樣式", bare)
        names, new = [name for name, _ in found], new_web()
        declared = [name for name in self.server.features_core.web_files() if name.endswith(".css")]
        emit("/ 載入的樣式（先後）", [name for name in names if name not in new])
        for name in dict.fromkeys(names):
            if name not in LOOM_OLD_SHEETS and name not in new:
                emit(f"GET /static/{name}", heads[name])
        emit("/ 上有、沒有任何一包宣告的樣式", undeclared(names, declared))
        emit("web/ 底下沒被 / 連的 css", unloaded(web_top(self.server, ".css"), names))
        problems = missing_once(declared, names)
        self.expect(not problems, "各包宣告的樣式在 / 上不是剛好一次：" + "；".join(problems))
        scripts = re.findall(r'<script src="/static/([^"?]+)\?v=[0-9a-f]{10}"></script>', html)
        absent = sorted(name for name in new if name not in (scripts if name.endswith(".js") else names))
        self.expect(not absent, f"--new 的檔不在 / 上：{absent}")
        self.expect_files(rows, "css")
        self.expect(not bare, f"/ 有沒帶版本號的樣式：{bare}")

    def sheets_again(self) -> None:
        self.sheets()


# 改一個字（selftest）：簽到第四階小字的字級（第 67 批從 style.css 切到 checkin.css，兩處找）
register_track("drape", DrapeScenario, (("web/checkin.css", "web/style.css"), (".ck-p4 small { font: 10.5px", ".ck-p4 small { font: 10.6px")), "week7",
               covers=("battle", "bounties", "checkin", "codex", "companions", "craft", "cultivation", "difang", "explore", "figure_acts",
                       "guard", "guide", "identity", "intro", "jianghu", "jianwen", "jieyi", "junyi", "legacy", "lingyan",
                       "looks", "lunjian", "mail", "mall", "map", "military", "news", "notify", "peers", "seal",
                       "smithy", "sortie", "story", "support", "tavern", "terms", "territory_acts", "tiepu", "titles", "topup",
                       "unfold", "wanbao", "xiake", "yiwen", "zhuan", "zongmen"))
