# 軍議（`tianxia/features/junyi/`）

- 做什麼：時刻表上一件大事之前，兩軍各開一場會；那一邊的主公要拿主意，玩家赴會、附議同僚或自己獻策，散會照份量最重的那一路定策，主公這一週照那一路做事，主簿送議事錄。樣板只有長社火攻一場（皇甫嵩的中軍帳、波才的壇前）。
- 開關：`Config.junyi.enabled` 預設關，week7、season21 也還沒開；不蓋開季章。數字在 `tianxia/core/tuning/junyi.py`，全是草案。
- 導覽：`docs/guide/大勢人物與賽季.md` 的「軍議」那一節
- 設計稿：凸顯大勢與人物細稿 https://claude.ai/artifact/Qs1Vb5FJgPUJsAejosYTur（Joy 2026-12-01「可以 這是其中一種」）
- 欄位：`WorldState.junyi`（`JunyiWorld`，標 QUIET、跟季走）；沒有玩家欄位。玩家自己寫的那一句不存。
- 還沒做：自己獻策的路由與模型歸路（`actions.speak` 已經備好）、畫面（`main.junyi` 已經給了）、會後待辦、座次、其他大事的會。
- 相關的 slow：沒有。
