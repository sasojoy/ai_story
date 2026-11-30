# 門派論劍（`tianxia/features/lunjian/`）

- 做什麼：每週一場門派對門派的三場單挑（分身對分身、開打前定戰策），贏的拿素材與禮匣；一季累計論劍榜，季末第一的門派下一季戴金印「天下第一門」、登凌煙閣；每週勝的門派題上論劍壁（`/lunjian/wall`，一期一面、毛筆字）。
- 導覽：`docs/guide/散人與玩家互動.md` 的「門派論劍」那一節
- 網頁走查：v 回合最後那一段的 `v_lj_*` 會走到這一包（`scripts/webqa/stage_lib.py` 的 `sect` 讓那個帳號先拜門、`lunjian_when` 算報名截止與開打的時刻，時間用管理者的快轉 `/api/do/fast_forward` 撥）。
- 設計稿：門派論劍設計稿第三版加打法第四版（https://claude.ai/artifact/DVU9c63P9mfszr7VJsmTmL）
- 別人讀的那一半：核心 `tianxia/core/lunjian_base.py`（論劍榜、季末第一、免費絕招動畫還剩幾次；凌煙閣與畫坊讀它）
- 相關的 slow：沒有
