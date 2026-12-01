# 見聞頁重排（`tianxia/features/jianwen/`）

- 做什麼：見聞頁照江湖頁、俠客頁的元件重排——圖頭滿版蓋「邸報」印、一句形勢、眼下一張卡、五面牌（戰況那面寬、畫三條戰線拔河，傳聞、江湖史、榜單、紀錄），點一面從底下拉起那一塊。戰況（大戰蓋印、一天一疊、勝敗印）、江湖史（凌煙閣與論劍壁並排、玉璽七片）、榜單（前三名站台、你那一行釘在底）換了新排法；點開一場戰報、一篇戰記照舊是原本那一頁。只換畫法，規則不動。
- 開關：`Config.jianwen.enabled`（`tianxia/core/tuning/jianwen.py`），預設關，week7、season21 的設定覆寫檔 2026-11-28 打開（Joy 2026-11-27「好」是看了示意稿要做；11-28「合 打開」）。
- 導覽：`docs/guide/地圖與介面.md` 的「見聞頁重排」那一節
- 設計稿：示意稿 https://claude.ai/artifact/GCMDJegGkmJWVHfpLFeeg7（原始檔 `/mnt/project-files/ui/news-redraw/`）
- 畫面：`web/jianwen.js`、`web/jianwen.css`；伺服器那一半只有 `status()` 回 `main.jianwen = {on: true}`（假人不帶）。沒有欄位、選項、路由。
- 殼的掛鉤：`web/app.js` 的 `pageNews()` 一行 `typeof jwOn`（自己的頁〔`selfNews`〕照舊）。
- 測試：`tests/test_jianwen_smoke.py`、`tests/test_jianwen_web.py`。
- 比對軌（工具批第 280 批）：`scripts/sb/tracks/easel.py`（`easel`，只換畫法的五包一軌：jianghu、xiake、jianwen、tiepu、wanbao）。每一個局面把那一位 `/api/main` 的五個鍵整份寫進輸出：關著（五鍵都沒有）、閒著（散人、已投靠）、手上有事件（新人在城門口）、在路上（前半停在這裡）、走到、出陣之後有戰報、鐵匠鋪（`act:smith`）、萬寶閣（`GET /api/mall`）、沒有同伴與有同伴（同伴是直接記到名下、放進隊伍的：親衛隊長蓋了章的季選單上沒有招募）；五個開關各自關一次（其餘開著），看那一個鍵沒了、別的四鍵與選單跟全開時一不一樣；最後讀十支 `web/<包>.js|css` 的雜湊與 `/` 載入了哪幾支。selftest 改一個字是 `jianghu/view.py` 列 `ways` 那一行。test 設定沒有城門口的三選一、沒有隔兩站以上的地方（不出發）、沒有劉備那幾位，照實印。
  證明不了畫法：伺服器那一半只回 `{on}`，這一軌只看得到那一格與 web 檔的雜湊，畫出來的樣子靠網頁走查。
- 另外要跑的（改這一包時）：那一軌的 selftest `python scripts/same_behavior.py selftest --base <那一份程式的夾> --tmp <暫存夾> --tracks easel`、前後對照 `compare --base <舊的那一份的夾> --head <新的那一份的夾> --tmp <暫存夾> --tracks easel`（夾是 `git archive` 解開的那一份或工作樹，不是 SHA；`PYTHONHASHSEED=0`，環境裡不帶 `TIANXIA_DB`）。
