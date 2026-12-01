# 門派論劍（`tianxia/features/lunjian/`）

- 做什麼：每週一場門派對門派的三場單挑（分身對分身、開打前定戰策），贏的拿素材與禮匣；一季累計論劍榜，季末第一的門派下一季戴金印「天下第一門」、登凌煙閣；每週勝的門派題上論劍壁（`/lunjian/wall`，一期一面、毛筆字）。
- 導覽：`docs/guide/散人與玩家互動.md` 的「門派論劍」那一節
- 網頁走查：v 回合最後那一段的 `v_lj_*` 會走到這一包（`scripts/webqa/stage_lib.py` 的 `sect` 讓那個帳號先拜門、`lunjian_when` 算報名截止與開打的時刻，時間用管理者的快轉 `/api/do/fast_forward` 撥）。
- 設計稿：門派論劍設計稿第三版加打法第四版（https://claude.ai/artifact/DVU9c63P9mfszr7VJsmTmL）
- 別人讀的那一半：核心 `tianxia/core/lunjian_base.py`（論劍榜、季末第一、免費絕招動畫還剩幾次；凌煙閣與畫坊讀它）
- 相關的 slow：沒有
- 比對軌（工具批第 279 批，#343 之前寫的）：`scripts/sb/tracks/tourney.py`（`tourney`）。走到的：關著段（`lunjian` 鍵、`lunjian:` 選項、`POST /api/lunjian/plan` 404、硬按報名）；開著段四位報名、再按一次（更新分身）、沒拜門的硬按、抽籤之前寫戰策（`PLAN_SHUT`）、沒登入寫戰策（401）；抽籤（管理者快轉再一步一步同步，撥進「抽籤之後、開打之前」）、截止之後硬按報名；戰策路由的每一句回話（31 字太長、30 字收下、空白、簡體轉繁體、沒上台）、老法子 `lunjian:preset:0`、帶隊的人排陣與不帶隊的硬按、對面讀 `match.hidden`；判讀用假的 client 在鎖外同步叫一輪 `routes.judge_round`（不開執行緒），再同步開打；賞（素材、禮匣）；第二週不叫判讀、等過 `judge_wait_hours` 同步就照關鍵字判（`calls` 空的）；換季（`PlayerState.lunjian` 還沒用的照帶、朱印清掉）；假人。每一下讀 `/api/main` 都把 `main.lunjian` 整份寫進輸出，所以論劍榜（`board`）跟著印出來；換季那一段新的一季五位各同步一次、段尾印 `WorldState.lunjian` 整份，`crowned`、`crown` 兩格在裡面（上一季有沒有第一照實）。selftest 改一個字是 `actions.py` 戰策字數那一行（`> n` 改 `> n + 1`）。
  走不到的：背景執行緒 `lunjian-judge` 本身與殼的佇列忙（`QUEUE` 是 None）；模型回的字有數字或太長（`judge.clean`，包的 `tests/test_lunjian_plans.py` 守）；單數門派對江湖試劍客、換對手（兩門每週都同一對）；引擎在選單那一層先擋掉的那幾句（`NO_SECT`、`CLOSED`、`NOT_LEADER`、`GONE`，包的 `tests/test_lunjian_acts.py` 直接叫 `actions.act` 守）；江湖頁「論劍」那一層的畫面（網頁走查 v 回合守）；#343 才有的：新的一季論劍頁首的金印（換季那一段不讀 `main.lunjian`）、論劍壁（不打 `GET /lunjian/wall`）、畫坊的免費那一次（不碰 `/api/looks/move`）、凌煙閣「天下第一門」那一格（`pavilion` 一軌沒人報名論劍）。test 設定沒有門派，只比得到關著與報不了的樣子。
- 另外要跑的（改這一包時）：那一軌的 selftest `python scripts/same_behavior.py selftest --base <那一份程式的夾> --tmp <暫存夾> --tracks tourney`、前後對照 `compare --base <舊的那一份的夾> --head <新的那一份的夾> --tmp <暫存夾> --tracks tourney`（夾是 `git archive` 解開的那一份或工作樹，不是 SHA；`PYTHONHASHSEED=0`，環境裡不帶 `TIANXIA_DB`）。
