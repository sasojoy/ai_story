# 俠客頁重排（`tianxia/features/xiake/`）

- 做什麼：俠客頁照江湖頁重排的元件重排——人像滿版、眼下一張卡、六面牌（武學、裝備、同伴、師門、屬性、江湖錄），點一面從底下拉起那一塊；同伴排成立繪方格、點一位拉起他的卡。只換畫法，規則不動。
- 開關：`Config.xiake.enabled`（`tianxia/core/tuning/xiake.py`），預設關；week7、season21 2026-11-26 打開（Joy「好了就可以上正式」）。
- 導覽：`docs/guide/地圖與介面.md` 的「俠客頁重排」那一節
- 設計稿：示意稿 https://claude.ai/artifact/QYC9xRw99gfH3ULcRLxLJC（Joy 2026-11-26「好 很棒」；原始檔 `/mnt/project-files/ui/hero-redraw/mock/index.html`）
- 畫面：`web/xiake.js`、`web/xiake.css`；伺服器那一半 `view.py`（`main.xiake`）。
- 測試：`tests/test_xiake_smoke.py`、`tests/test_xiake_web.py`。
- 網頁走查：走到俠客頁的回合都走新俠客頁（`coverage.json` 裡 `web/xiake.js` 在 z、cs 以外的每一回合），flows 用 `scripts/webqa/flows/common.mjs` 的 `hero(c,K)`／`XK(K)` 拉起那一面牌；只驗這一包的樣式用 `scripts/webqa/selftest.py --xk-only`（突變 `xk-padding`，在 v 回合）。
- 比對軌（工具批第 280 批）：`scripts/sb/tracks/easel.py`（`easel`，只換畫法的五包一軌：jianghu、xiake、jianwen、tiepu、wanbao）。每一個局面把那一位 `/api/main` 的五個鍵整份寫進輸出：關著（五鍵都沒有）、閒著（散人、已投靠）、手上有事件（新人在城門口）、在路上（前半停在這裡）、走到、出陣之後有戰報、鐵匠鋪（`act:smith`）、萬寶閣（`GET /api/mall`）、沒有同伴與有同伴（親衛隊長蓋了章的季選單上沒有招募，第 284 批起照真的招募那幾步把一位人物記到名下、放進隊伍：`roster._capped` 的上限、`world.try_recruit`、`roster._seed_starting_skills`、`team.add_to_team`，同 `scripts/webqa/stage_lib.py` 的 `mate`）；五個開關各自關一次（其餘開著），看那一個鍵沒了、別的四鍵與選單跟全開時一不一樣；讀十支 `web/<包>.js|css` 的雜湊與 `/` 載入了哪幾支；第 284 批尾巴多 `machines`：另一位沒有帳號、直接建檔的角色照伺服器叫 `server.main_view`，五個鍵整份只印雜湊（五包 `status` 第一句問的那一格在這裡才走得到）。selftest 改一個字是 `jianghu/view.py` 列 `ways` 那一行。test 設定沒有城門口的三選一、沒有隔兩站以上的地方（不出發）、沒有劉備那幾位，照實印。
  證明得了 `main.xiake` 的資料（有立繪的同伴 `faces`）與開關各自獨立；證明不了：瀏覽器畫出來的樣子（網頁測試與走查守）。
- 另外要跑的（改這一包時）：那一軌的 selftest `python scripts/same_behavior.py selftest --base <那一份程式的夾> --tmp <暫存夾> --tracks easel`、前後對照 `compare --base <舊的那一份的夾> --head <新的那一份的夾> --tmp <暫存夾> --tracks easel`（夾是 `git archive` 解開的那一份或工作樹，不是 SHA；`PYTHONHASHSEED=0`，環境裡不帶 `TIANXIA_DB`）。
