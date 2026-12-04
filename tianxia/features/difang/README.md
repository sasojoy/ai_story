# 地方大事（`tianxia/features/difang/`）

- 做什麼：全服一週一件大事、輪著換大區（潁水決堤、宛城時疫……），人到了那一區按「赴大事」碰上這一幕的一則事件、挑一個做法（一天三次），最後一幕輪流上前，三幕湊滿了江湖史刻名字、出過力的人挑一份四階謝禮，沒湊滿此地鬧饑荒。
- 導覽：`docs/guide/散人與玩家互動.md` 的「地方大事」那一節（規則、欄位、畫面、還沒做的都寫在那裡）
- 設計稿：玩家一起玩設計稿第一節（https://claude.ai/artifact/J2hWqymn9SXRgw1qashgKb；Joy 2026-11-26「做」；同一天改成特別活動，事件草稿 https://claude.ai/artifact/NJzsqjzT6XqGYwugrwtytw ）
- 開關：`Config.difang.enabled`（`config.json` 預設關；week7、season21 2026-11-26 打開）。欄位：`WorldState.difang`（QUIET）。內容：`content/difang.json`（包自己讀，`rules.FILE`）。
- 測試：`tests/`（煙霧、三幕與收場、畫面）；另外動到的：`tests/server/test_server.py`（推送指紋的分類）、
  `tianxia/features/guide/tests/test_explain2.py`（名望來源兩行）；`scripts/webqa/gate.py` 的 `NOT_ON_TABLE` 第 275 批拿掉了這一包那一行。
- 比對軌（工具批第 279 批）：`scripts/sb/tracks/levee.py`（`levee`）。走到的：關著段（`/api/main` 沒有 `difang` 鍵與 `difang:` 選項、硬按 `difang:go`、`WorldState.difang` 是 None）；開著段第一個同步的人開這一週的那一件，人在別區讀得到那一層、沒有鈕；三幕（記憶體裡把三幕要的份數設成 [3, 5, 3]）：第一幕赴大事、挑做法、湊滿換幕，第二幕赴到一天三次、鈕灰掉，第三幕上前湊滿；謝禮（出力前十多一份、同一人再領、沒出過力的硬按、走到別區照樣領）；換週輪到下一區；再過一週沒湊滿（饑荒、江湖史、出過力的人下一次同步記名聲）；換季整份重來；假人打分數、整季機器人的挑法、輪到自己一步。前半停在第二幕按了赴大事、還沒挑做法。selftest 改一個字是 `actions.py` 推幕那一行（`a.got < a.need[...]` 改 `<=`）。
  走不到的：引擎在選單那一層先擋掉的那幾句（`GO_FULL`、`STRIKE_DONE`、`CLAIM_DONE`、`GONE`：硬按時那一下之後最上面那一則不變，包的 `tests/test_difang_acts.py` 直接叫 `actions.act` 守）；跨日之後次數重算（`_pill_day` 是現實的台灣日，整軌在同一天）；江湖頁「大事」那一層的畫面（網頁走查 v 回合守）。test 設定開不出任何一件（`difang.json` 的地點都是正式內容的），那一種設定只比得到 `WorldState.difang` 只記週、`affairs` 空的樣子。
  跟著戰線（工具批第 303、305 批）：`levee` 靠 `scripts/sb/base.py` 的預設壓法（`QUIET_SWITCHES` 的 `follow_front`）走原本輪的大區、自己不打開；讀回 open、resume 兩個行程的 `difang.follow_front` 都是壓著的，open 那一件、week 新的那一件照 `roll_week` 原本輪的式子算大區。「跟著戰線」由 `clarion` 軌守（`scripts/sb/tracks/clarion.py`）：`wk1` 第 1 週照原本的輪、之後打開 `follow_front` 一路開到 `wk3` 段尾，`wk2` 開出來的是南陽（原本輪到潁川）、`wk3` 是冀州（原本輪到南陽），`season` 開下一季重來。
- 另外要跑的（改這一包時）：那一軌的 selftest `python scripts/same_behavior.py selftest --base <那一份程式的夾> --tmp <暫存夾> --tracks levee`、前後對照 `compare --base <舊的那一份的夾> --head <新的那一份的夾> --tmp <暫存夾> --tracks levee`（夾是 `git archive` 解開的那一份或工作樹，不是 SHA；`PYTHONHASHSEED=0`，環境裡不帶 `TIANXIA_DB`）。
- 網頁走查：v 回合最後那一段的 `v_df_*` 會走到這一包（`scripts/webqa/stage_lib.py` 的 `difang_here` 把人放到這一件的地點、`difang_away` 放到別區、`difang_fill` 把第三幕撥到差一步）。
