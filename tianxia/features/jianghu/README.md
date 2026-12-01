# 江湖頁重排（`tianxia/features/jianghu/`）

- 做什麼：江湖頁閒著時的新排法（Joy 2026-11-25「方向對」、決定卡「開始做，先不上線」）：滿版場景圖、圖上的狀態一行、地名與小印、旁白、眼下一張卡、四顆行動牌、這裡的人、這裡的去處。開關 `Config.jianghu.enabled` 預設關，week7、season21 的設定覆寫檔 2026-11-25 打開（Joy「上線」）；開著時伺服器送 `main.jianghu`，`web/main.js` 的 `pageJianghu` 問 `jhOn`，是真就交給 `web/jianghu.js` 的 `jhPageHtml`（序章、初入江湖、路上、決戰、事件與對話照舊）。
- 分批：施工單 `/mnt/project-files/ui/jianghu-redraw/施工單-江湖頁重排-2026-11-25.md`（專案共用資料夾）。第一批骨架做完；第二批眼下卡、第三批人、第四批去處與軍務與行路、第五批事件與趕路、第六批其餘時刻與新角色。
- 導覽：`docs/guide/地圖與介面.md` 的「江湖頁重排」那一節
- 設計稿：畫面稿 v5（Artifact UuBPHmxo3KXiieCL5qaixh；原始檔在專案共用資料夾 `ui/jianghu-redraw/mock.html`，h～n 是定案方向）
- 測試：`tests/test_jianghu_web.py`（開著換排法、關著與路上照舊、假人不送）
- 網頁走查：`web/jianghu.js` 每一回合都走得到（`scripts/webqa/coverage.json`），改它或 `web/jianghu.css` 波收尾的網頁比對會帶動全部回合；只驗新江湖頁自己的樣式用 `scripts/webqa/selftest.py --jh-only`（突變 `jh-padding`，在 yw 回合）。
- 比對軌（工具批第 280 批）：`scripts/sb/tracks/easel.py`（`easel`，只換畫法的五包一軌：jianghu、xiake、jianwen、tiepu、wanbao）。每一個局面把那一位 `/api/main` 的五個鍵整份寫進輸出：關著（五鍵都沒有）、閒著（散人、已投靠）、手上有事件（新人在城門口）、在路上（前半停在這裡）、走到、出陣之後有戰報、鐵匠鋪（`act:smith`）、萬寶閣（`GET /api/mall`）、沒有同伴與有同伴（親衛隊長蓋了章的季選單上沒有招募，第 284 批起照真的招募那幾步把一位人物記到名下、放進隊伍：`roster._capped` 的上限、`world.try_recruit`、`roster._seed_starting_skills`、`team.add_to_team`，同 `scripts/webqa/stage_lib.py` 的 `mate`）；五個開關各自關一次（其餘開著），看那一個鍵沒了、別的四鍵與選單跟全開時一不一樣；讀十支 `web/<包>.js|css` 的雜湊與 `/` 載入了哪幾支；第 284 批尾巴多 `machines`：另一位沒有帳號、直接建檔的角色照伺服器叫 `server.main_view`，五個鍵整份只印雜湊（五包 `status` 第一句問的那一格在這裡才走得到）。selftest 改一個字是 `jianghu/view.py` 列 `ways` 那一行。test 設定沒有城門口的三選一、沒有隔兩站以上的地方（不出發）、沒有劉備那幾位，照實印。
  證明得了 `main.jianghu` 每次現算的資料（眼前事件的小印、接管選單那一格、趕路的墨條、走得到的地方步行要多久）與開關各自獨立；證明不了：瀏覽器畫出來的樣子（網頁測試與走查守）、`take` 的每一種接管選單（感悟、同伴談話、宴席……各包自己的軌）。
- 另外要跑的（改這一包時）：那一軌的 selftest `python scripts/same_behavior.py selftest --base <那一份程式的夾> --tmp <暫存夾> --tracks easel`、前後對照 `compare --base <舊的那一份的夾> --head <新的那一份的夾> --tmp <暫存夾> --tracks easel`（夾是 `git archive` 解開的那一份或工作樹，不是 SHA；`PYTHONHASHSEED=0`，環境裡不帶 `TIANXIA_DB`）。
