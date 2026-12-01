# 慢慢長出來（`tianxia/features/unfold/`）

- 做什麼：新角色還用不到的分頁先不畫，玩到才長出來；長出來的那一塊亮紅點，點開才滅，長出來就不收回。
- 導覽：`docs/guide/地圖與介面.md` 的「慢慢長出來」那一節
- 網頁走查：這一包只在 uf 回合（`scripts/webqa/flows/uf.mjs`）打開，其餘回合 `scripts/webqa/serve.py` 在記憶體裡關掉；`coverage.json` 每一回合都列 `web/unfold.js`（關著也載入），所以改它會走全部回合，波收尾的網頁比對看長出來與紅點要看 uf 那一回合。改這一包的 Python 是 `web/` 以外的檔，網頁比對照規矩走全部回合。
- 設計稿：提案表 https://claude.ai/artifact/YUs4edGz4zdhy4pckYeYCv（Joy 2026-11-25 三個決定：商城越快越好、舊角色不要收、說明框一起換）
- 開關：`Config.unfold.enabled`（預設關，`tianxia/core/tuning/unfold.py`；week7、season21 的設定覆寫檔 2026-11-25 打開，`config.json` 與測試內容關著）；路由 `/api/unfold/seen` 關著 404。
- 比對軌（工具批第 280 批）：`scripts/sb/tracks/sprout.py`（`sprout`）。走到的：關著段（三位的 `main.unfold` 與存檔那一格沒有、三條路由 404、沒登入打 `/api/unfold/seen` 401）；開著段新角色拿新的一本（`hide` 全在）、兩位舊角色拿 `old` 那一本；新角色選路、探索、鐵匠鋪買一把，每一步印 `hide` 少了哪幾格與 `fresh`；前半停在身上有一件開著的託付、還沒交；交差之後見面禮那一張、錢包入帳一次（`/api/unfold/card {}` 改天＝收下，再打一次不再入帳）；`/api/unfold/seen` 滅 `fresh` 前兩格；舊角色站到還沒拜過的山門口出「門派」那一張、`{go: true}` 帶著做第一步、`/api/unfold/lead {stop: true}`；換季本子照帶；第 284 批尾巴多 `climb`：開關開著時才來的新角色沐晴川（新的一本）跟柏簷生切磋兩場（一場 8 經驗、同一對一天最多兩場）剛好升到 2 級、沒有未配的點（五項屬性的季升級不給點），守的是 `rules.reached` 裡 `_level(state) >= 2` 那一支讓 `hero:attrs` 那一格長出來（每一場印等級、經驗、未配的點，最後印 `hide` 少了哪幾格；臨時把 `>= 2` 改 `>= 3` 會紅）；test 設定沐晴川拿到的是 `old` 那一本、柏簷生選單上沒有答應，停在 1 級，照實印。selftest 改一個字是 `cards.py` 見面禮那一句（`== "done"` 改 `!= "done"`）。
  走不到的：改天之後隔 `later_hours` 再出一次（`cards.close` 的 later）；帶著做的每一步裡網頁回報的那幾步（寄信、讀結局、翻圖鑑）；煉製、自創這種要問世界的那幾格；瀏覽器真的藏分頁（網頁測試與 uf 回合守）；假人不開本，沒有假人段（包的 `tests/test_unfold.py` 守）。test 設定沒有城門口的三選一，新角色拿到的也是 `old` 那一本，照實印。
- 另外要跑的（改這一包時）：那一軌的 selftest `python scripts/same_behavior.py selftest --base <那一份程式的夾> --tmp <暫存夾> --tracks sprout`、前後對照 `compare --base <舊的那一份的夾> --head <新的那一份的夾> --tmp <暫存夾> --tracks sprout`（夾是 `git archive` 解開的那一份或工作樹，不是 SHA；`PYTHONHASHSEED=0`，環境裡不帶 `TIANXIA_DB`）。

| 檔 | 是什麼 |
|---|---|
| `__init__.py` | 登記：on_sync、after_action（看一次身上的東西，長出來的寫進本子）、on_season_start（照帶）、status（`main.unfold` = `{hide, fresh}`）、routes |
| `rules.py` | 純規則：哪幾塊會藏（`KEYS`）、各自什麼時候長出來（`reached`）、長出來（`grow`）、看過（`seen`） |
| `routes.py` | `POST /api/unfold/seen {keys}`：剛長出來的紅點滅 |
| `web/unfold.js` | 紅點：底部分頁、俠客頁子分頁、人像卡上那一顆連結（`registerDot`）；藏的那一步在 `web/app.js` 的 `shown()` |
| `tests/` | `test_unfold.py`、`test_unfold_smoke.py` |

**誰有這一本**：開關開著時、站在城門口還沒選路（核心服務 `ctx._opening_pending()`）的真人角色同步那一下開本。舊角色、假人沒有這一本＝全部照舊攤開（Joy 11/25「不要收」）。
**認領的欄位**：`PlayerState.unfold`（`UnfoldBook`：grown、fresh），標 QUIET，None 不寫進存檔；跟著帳號走、換季照帶。
**商城**：一開始就在（Joy 11/25「能越快出來越好」），不在 `KEYS`。
**江湖頁上的區塊**歸「重排江湖頁」那一條：讀同一本，要加的鍵另外列給這一包。
**帶著做一次**（Joy 11/26）：`cards.py` 的 `STEPS`、`WEB_STEPS`、`start`／`report`／`stop`／`lead_view`；`routes.py` 多 `POST /api/unfold/lead`；舊角色那一本 `old: true`（`cards.old_book`，季在跑才開；`Config.unfold.old_chars` 關掉就不開）；`UnfoldBook.old/lead/later` 標 QUIET，空的不寫鍵（書自己的序列化）。測試 `test_unfold_lead.py`。
**緊急關**：`Config.unfold.enabled` 關掉：`main.unfold` 沒了、全部攤開；存檔那一格照留。
