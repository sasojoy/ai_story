# 軍議（`tianxia/features/junyi/`）

- 做什麼：時刻表上一件大事之前，兩軍各開一場會；那一邊的主公要拿主意，玩家赴會、附議同僚或自己獻策，散會照份量最重的那一路定策，主公這一週照那一路做事，主簿送議事錄。樣板只有長社火攻一場（皇甫嵩的中軍帳、波才的壇前）。
- 開關：`Config.junyi.enabled` 預設關，week7、season21 也還沒開；不蓋開季章。數字在 `tianxia/core/tuning/junyi.py`，全是草案。
- 導覽：`docs/guide/大勢人物與賽季.md` 的「軍議」那一節
- 設計稿：凸顯大勢與人物細稿 https://claude.ai/artifact/Qs1Vb5FJgPUJsAejosYTur（Joy 2026-12-01「可以 這是其中一種」）
- 欄位：`WorldState.junyi`（`JunyiWorld`，標 QUIET、跟季走）；沒有玩家欄位。玩家自己寫的那一句不存。
- 會議桌與擺陣（Joy 2026-12-01「能不能做個會議桌 然後排兵布陣」「這個畫面我要很精緻」「先只算主張」）：內容檔每一邊的 `table`（兵符 `tokens`、位置 `spots`〔各屬一路，`x`、`y` 是輿圖上的百分比〕、主力 `anchor`、每一路的陣 `forms`）。玩家點兵符再點桌上的位置，送 `/api/do/junyi_speak` 的 `form`（「兵符=位置,…」）；歸到哪一路由 `rules.form_road` 照位置算（兵符落在哪一路最多，一樣多看主力），份量 `weight_form`；另外多說一句的，路照陣、模型只評說服力與回話。陣先算主張；散會定下的那一陣再影響那一仗（下一條）。陣存在 `JunyiSeat.said` 那一列的第五格。畫面 `web/junyi.js` 的 `jyTableSheet`（圍桌、輿圖 `jyMapSvg`、兵符），此刻點了誰、手上哪一枚記在瀏覽器的 `S.jy`。沒有 `table` 的會照舊畫成一列一列。
- 三場會（12/2）：`yingchuan`（波才大敗朱儁之前：皇甫嵩的行軍帳、波才的坡上）、`changshe`（長社火攻）、`guangzong`（盧植圍廣宗之前，只有官軍，主公盧植）。兩場的帳期疊在一起時先開大事先到的那一場，那件大事過了才輪下一場（`actions.mine`；7 天的季潁川與長社只隔八個時辰）。
- 圖（主機 ComfyUI FLUX.2 klein 畫的，`web/img/junyi/`）：帳內場景 `tent-guan`、`tent-huang`（照主公：`data-side="bocai"` 是黃巾，其餘官軍）、桌面 `table-*`、輿圖 `map-<table.map>`（內容檔指定，驗證守檔在）、輿圖上的地名 `table.names`〔字、左、上〕、兵符 `tok-<邊>-<qi|zhong|liang>`（兵符 id 固定這三個才對得到圖）、同僚小像 `man-<同僚 id>`（有檔才畫，`actions._face`）。換一場會的輿圖之後 `spots` 的 `x`、`y` 要照新圖重對。
- 座次：這一季在自己這一邊被議事錄點過名的次數（`actions.rank`，卡上的 `rank` 0～2：末座、次席、上席），只是坐哪裡、不加份量。會後待辦：內容檔每一邊的 `after`（每一路一句指路），到過會的人的議事錄多一行，不另記帳。
- 定下的那一陣影響那一仗（Joy 2026-12-02「擺的陣不影響的話 現在有其他意義嗎 沒有的話就應該做好啊」）：散會那一刻 `actions._lay` 把主張定的那一路的人擺的陣合成一陣（`rules.merge_forms`：每一枚兵符落在份量最重的位置，主力先挑），記在 `JunyiSeat.form`。照 `rules.form_hits` 三條算：`main` 主力（`anchor`）落在定的那一路的位置上、`wing` 那一路上有兩枚、`key` 這一場的要害有兵。要害是桌上的一個位置，`rules.key_spot` 照「會｜陣營｜天機」的種子挑（一季一樣、換季會換），進帳時探馬報一句、桌上那一處有一枚「要」字小印。中幾條就替這一邊在那件大事的章回帳（`WorldState.chapter_weights[大事][陣營]`）加 `form_beat_weight`（4.0）的幾分之幾：擲骰的大事動機率（最多 `jianfa.chapter_roll_cap`）、決戰挪開打的起點（最多 `chapter_edge_cap`），跟章回做成的份量同一本帳、同一個上限、越多越慢；模型不出數字。沒有人擺陣不加（主公照自己的布置，畫面上是內容檔 `forms` 那一陣）；`form_beat_weight` 設 0 就回到只算主張。出了陣的人照份量分記大事點名（`chapters.credit`，`beat_names` 開著才記）。議事錄多三行（定下的陣、中了哪幾條、添了幾分先手），`main.junyi.card` 多 `key`、`scout`，`record` 多 `form`、`hits`。補位的人只附議、不擺陣。
- 還沒做：其餘大事的會（主公要是有心意的人物，現在只有皇甫嵩、波才、盧植三位）、主公換人、散人旁聽。
- 相關的 slow：沒有。
