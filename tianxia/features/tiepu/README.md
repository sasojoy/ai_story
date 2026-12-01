# 鐵匠鋪重排（`tianxia/features/tiepu/`）

- 做什麼：鐵匠鋪那一層照江湖頁、俠客頁的元件重排——圖頭（鋪子內景滿版、出店、銀兩、大字「鐵匠鋪」與朱印「鐵匠」）、鐵匠那一句、眼下一張卡（身上那件磨到一半以下→修；身上空著→架上配得上的那一件直接買；還能淬煉→淬煉；鈕都在卡上）、五面牌（打造是寬牌、畫爐口主料輔料兩格；架上、裝備庫、素材、神器譜），點一面從底下拉起那一塊。架上換成兩欄貨卡、身上那件的耐久與淬煉都畫長條（不畫小格子）、神器收藏冊是方格；打造、素材、裝備庫的列、神器的江湖已見沿用 smithy.js 畫的。只換畫法，規則不動。
- 開關：`Config.tiepu.enabled`（`tianxia/core/tuning/tiepu.py`），預設關，week7、season21 的設定覆寫檔 2026-11-28 打開（Joy 2026-11-28「開始寫」是看了示意稿要做；同一天「合 打開」）。
- 導覽：`docs/guide/地圖與介面.md` 的「鐵匠鋪重排」那一節
- 設計稿：示意稿 https://claude.ai/artifact/YZis3D5YXAbGCNWLD5KWZ6（原始檔 `/mnt/project-files/ui/smithy-redraw/`）
- 畫面：`web/tiepu.js`、`web/tiepu.css`；伺服器那一半只有 `status()` 回 `main.tiepu = {on: true}`（假人不帶）。沒有欄位、選項、路由。
- 殼的掛鉤：`web/app.js` 的 `shopHtml()` 一行 `typeof tpOn`。
- 測試：`tests/test_tiepu_smoke.py`、`tests/test_tiepu_web.py`。
- 比對軌（工具批第 280 批）：`scripts/sb/tracks/easel.py`（`easel`，只換畫法的五包一軌：jianghu、xiake、jianwen、tiepu、wanbao）。每一個局面把那一位 `/api/main` 的五個鍵整份寫進輸出：關著（五鍵都沒有）、閒著（散人、已投靠）、手上有事件（新人在城門口）、在路上（前半停在這裡）、走到、出陣之後有戰報、鐵匠鋪（`act:smith`）、萬寶閣（`GET /api/mall`）、沒有同伴與有同伴（親衛隊長蓋了章的季選單上沒有招募，第 284 批起照真的招募那幾步把一位人物記到名下、放進隊伍：`roster._capped` 的上限、`world.try_recruit`、`roster._seed_starting_skills`、`team.add_to_team`，同 `scripts/webqa/stage_lib.py` 的 `mate`）；五個開關各自關一次（其餘開著），看那一個鍵沒了、別的四鍵與選單跟全開時一不一樣；讀十支 `web/<包>.js|css` 的雜湊與 `/` 載入了哪幾支；第 284 批尾巴多 `machines`：另一位沒有帳號、直接建檔的角色照伺服器叫 `server.main_view`，五個鍵整份只印雜湊（五包 `status` 第一句問的那一格在這裡才走得到；臨時把 `tiepu/__init__.py` 那一格改掉會紅）。selftest 改一個字是 `jianghu/view.py` 列 `ways` 那一行。test 設定沒有城門口的三選一、沒有隔兩站以上的地方（不出發）、沒有劉備那幾位，照實印。
  證明不了畫法：伺服器那一半只回 `{on}`，這一軌只看得到那一格與 web 檔的雜湊，畫出來的樣子靠網頁走查。
- 另外要跑的（改這一包時）：那一軌的 selftest `python scripts/same_behavior.py selftest --base <那一份程式的夾> --tmp <暫存夾> --tracks easel`、前後對照 `compare --base <舊的那一份的夾> --head <新的那一份的夾> --tmp <暫存夾> --tracks easel`（夾是 `git archive` 解開的那一份或工作樹，不是 SHA；`PYTHONHASHSEED=0`，環境裡不帶 `TIANXIA_DB`）。
