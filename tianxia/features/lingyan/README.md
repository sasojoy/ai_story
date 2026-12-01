# 凌煙閣（`tianxia/features/lingyan/`）

- 做什麼：跨季的名人堂。每一季收季之後，把那一季最出眾的人掛上閣（一季一卷、一個人一格），往後每一季都看得到。開關 `Config.lingyan.enabled`（`tianxia/core/tuning/lingyan.py`）預設關，week7、season21 的設定覆寫檔 2026-11-26 打開。
- 導覽：`docs/guide/大勢人物與賽季.md` 的「凌煙閣」那一節
- 設計稿：玩家一起玩設計稿第三節甲「凌煙閣」（https://claude.ai/artifact/J2hWqymn9SXRgw1qashgKb，Joy 2026-11-26「做」）

## 不另存一份

閣裡的東西全部從**已經跨季存著**的紀錄算出來（`hall.py`），不開收季掛鉤、不加存檔欄位、不加資料表、資料庫不升版：

| 事蹟 | 讀哪裡 |
|---|---|
| 天下第一 | 那一季 `seasons` 列的 `WorldState.arena` 季末名次 `place == 1`（擂台包收季時寫） |
| 論功第一 | 那一季的 `WorldState.final_tiers` 每一本帳第一名、有階（四勝利開著的季才有） |
| 決戰首功 | 那一季收場的決戰（`battles` 表，`season_ended_battles`），兩軍各自的首功同決戰包 `instance.top_merit`（`hall.top_merit` 照核心 `battle_base.merit` 另寫一份），次數最多的那一位 |
| 名動天下、一代宗師、武冠群倫、仁義第一、惡名第一 | 收季時寫進江湖史的榜單那一行（`leaderboard.chronicle_lines`）的第一名 |
| 絕學首成 | 那一季江湖史第一則「某某把【甲】練成絕學，為之定名【乙】。」（修練包 `cultivation.py`） |
| 評曰 | 那一季的列傳（`biographies` 表）公開分享中的，取「評曰」那一段，連到 `/zhuan/<代碼>` |

所以以前收過的季也排得出來，程式上線前就收掉的季上線後照樣掛上去。江湖史的兩種句子（榜單那一行、絕學那一句）改寫法要連這一包的 regex 一起改（`hall.BOARD_LINE`、`MASTER_LINE`，`tests/test_lingyan.py` 寫死了樣子）。同一個人（名號 casefold）一季一格，第幾次上閣照季數往前數。假人跟真人一樣排、畫面看不出來；閣上只寫名號與事蹟，不寫等級與身家。

## 畫面

- `/lingyan`：整頁 HTML（`hall_html.py`，同列傳公開頁的做法，讀 `/static/style.css` 的色票，深色自動跟）。**沒登入也看得到**（Joy 2026-11-26 在決定卡上選「沒登入也看得到」，可以直接貼網址給朋友）：開關先問，關著 404；登入的人頂上是「‹ 回江湖」，沒登入的是「入江湖，爭此一席 ›」。登記在 `tests/core/shell_tables.py` 的 `NO_LOGIN_ROUTES`。頁上只有名號與事蹟，不寫任何看得出是誰在玩的東西。
- 入口：見聞「江湖史」最上面一張（`web/lingyan.js` 的 `lingyanEntryHtml`，`web/app.js` 江湖史那一支照 `typeof` 叫；`web/lingyan.css`）。江湖畫面開著時多一格 `lingyan: true`（`Feature.status`），關著一個鍵都不多。
- 頁首圖暫用 `web/img/events/academy.webp`，之後要一張凌煙閣本身的圖（`hall_html.HERO`）。

## 測試

`tests/test_lingyan.py`（排法、第二次上閣、換季之後舊季照讀、評曰與連結、首功、跳脫、路由）、`tests/test_lingyan_smoke.py`。第 286 批在 `test_lingyan.py` 檔尾加 `test_boards_take_the_first_line_of_the_same_board`：`hall._boards` 同一張榜出現兩行時只認第一行（`m["label"] in seen`），比對軌擺不出來，由這一條守。另外要跑：`tests/core/test_shell_stays_thin.py`、`tests/web/test_webqa.py -k coverage`（`web/lingyan.js` 列在 `scripts/webqa/gate.py` 的 `NOT_ON_TABLE`：開關關著沒有回合走得到，打開時重建 coverage.json）。

比對軌（工具批第 280 批）：`scripts/sb/tracks/pavilion.py`（`pavilion`）。每一次讀閣都讀 `main.lingyan`、登入與沒登入各 `GET /lingyan`（狀態、長度、整頁 sha256），兩份把「‹ 回江湖」「入江湖，爭此一席 ›」那一顆換成同一個記號之後相同不相同，加上 `hall.hall` 算的卷（每一格的名號、印、評曰、第幾次上閣）。走到的：關著段（`main` 沒有 `lingyan`、兩種 `/lingyan` 都 404）；開著段季在跑、閣是空的；收季第 1 卷（擂台天下第一、論功第一、名人、善人、惡人、武學榜第一）；前半停在收了季、傳寫好還沒公開；公開分享之後那一格多評曰與「讀列傳」的連結；開下一季第 1 卷不變；收第二季第 2 卷在前、第 1 卷照舊、第二次上閣的那幾格；開關關掉再讀一次 404。事蹟是直接擺的（論功的貢獻、擂台那一格照 `arena_rules.note_result(e, 1.0)` 記成贏過一場〔勝場、連勝、最長連勝同真打一場，第 284 批〕、名望善名惡名經 `renown.gain` 記），不是真的打出來。「天下第一門」那一格由 `tourney` 一軌守（第 284 批）：那一軌收了第一季、論劍榜第一是白馬寺，換季之後那一段讀 `main.lingyan`、登入與沒登入 `GET /lingyan`（整頁 sha256，另印頁裡有沒有「天下第一門」）與 `hall.hall` 的卷，另把那一格（門派、上台的人）單獨印一行；其餘各格由 `pavilion` 守。selftest 改一個字是 `hall.py` 擂台那一格（`place == 1` 改 `== 2`）。
走不到的：絕學首成（arts 一軌守）、決戰首功（battle 一軌守）、宗師榜第一（季末那一行有沒有照實印）；四勝利關著的季的論功（test 設定沒有陣營，照實印）；真的擂台對打（bout 一軌守）；`hall._boards` 同一張榜第二行的去重（`m["label"] in seen`：江湖史一季一張榜只在收季時寫一行，同一季收第二次開頭就回了，經公開路由擺不出來，沒有軌守，第 284 批量過；第 286 批起由 `tests/test_lingyan.py::test_boards_take_the_first_line_of_the_same_board` 守）；沒有假人段（假人跟真人一樣排，`tests/test_lingyan.py` 守）。
另外要跑的（改這一包時）：那一軌的 selftest `python scripts/same_behavior.py selftest --base <那一份程式的夾> --tmp <暫存夾> --tracks pavilion`、前後對照 `compare --base <舊的那一份的夾> --head <新的那一份的夾> --tmp <暫存夾> --tracks pavilion`（夾是 `git archive` 解開的那一份或工作樹，不是 SHA；`PYTHONHASHSEED=0`，環境裡不帶 `TIANXIA_DB`）。
