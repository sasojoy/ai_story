# 地方大事（`tianxia/features/difang/`）

- 做什麼：全服一週一件大事、輪著換大區（潁水決堤、宛城時疫……），人到了那一區按「赴大事」碰上這一幕的一則事件、挑一個做法（一天三次），最後一幕輪流上前，三幕湊滿了江湖史刻名字、出過力的人挑一份四階謝禮，沒湊滿此地鬧饑荒。
- 導覽：`docs/guide/散人與玩家互動.md` 的「地方大事」那一節（規則、欄位、畫面、還沒做的都寫在那裡）
- 設計稿：玩家一起玩設計稿第一節（https://claude.ai/artifact/J2hWqymn9SXRgw1qashgKb；Joy 2026-11-26「做」；同一天改成特別活動，事件草稿 https://claude.ai/artifact/NJzsqjzT6XqGYwugrwtytw ）
- 開關：`Config.difang.enabled`（`config.json` 預設關；week7、season21 2026-11-26 打開）。欄位：`WorldState.difang`（QUIET）。內容：`content/difang.json`（包自己讀，`rules.FILE`）。
- 測試：`tests/`（煙霧、三幕與收場、畫面）；另外動到的：`tests/server/test_server.py`（推送指紋的分類）、
  `tianxia/features/guide/tests/test_explain2.py`（名望來源兩行）；`scripts/webqa/gate.py` 的 `NOT_ON_TABLE` 第 275 批拿掉了這一包那一行。
- 網頁走查：v 回合最後那一段的 `v_df_*` 會走到這一包（`scripts/webqa/stage_lib.py` 的 `difang_here` 把人放到這一件的地點、`difang_away` 放到別區、`difang_fill` 把第三幕撥到差一步）。
