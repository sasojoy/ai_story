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
- 定下的那一陣影響那一仗（Joy 2026-12-02「擺的陣不影響的話 現在有其他意義嗎 沒有的話就應該做好啊」「我以為是兩邊的排兵布陣互比」「讓玩家可以提高自己在大決戰的職位（軍師、先鋒那些）機率…該場主將會比較多命令全軍的策略…沒人排或是講的不好就按照主將自己的決定，雙方擺出來的陣會可能會產生克制關係」）：散會那一刻 `actions._lay` 把主張定的那一路的人擺的陣合成一陣（`rules.merge_forms`：每一枚兵符落在份量最重的位置，主力先挑），記在 `JunyiSeat.form`；沒人擺陣的那一邊照主公自己那一路的陣（內容檔 `table.forms`）。這一陣是哪一種**陣勢**（`rules.form_move`：桌上每個位置各是一種打法 `spot.move`〔強攻、固守、奇襲，跟決戰的三招同一套〕，兵符的 `power` 加到它落的那一種上，最重的那一種；一樣重看主力）。三件事：①**主將照它用兵**：`WorldState.council[大事][陣營]`（核心 `state.CouncilPlan`：`move`、`road`、`roles`）由這一包寫，決戰開集結時 `features/battle/generals.on_muster` 快照進 `BattleInstance.plans`，核心 `battle_base.call_orders` 原本隨口喊的那一份改喊這一招（第一回合就是它；看穿對面的那一份照舊），令的那一行多一句「這是軍議定的…」。②**兩邊相剋**（`rules.beats`，`models.BEATS`：固守剋強攻、強攻剋奇襲、奇襲剋固守；對面不開會的那一場用內容檔 `table.foe.moves` 照「會｜陣營｜天機」種子挑的一種，進帳時探馬報 `table.foe.signs` 那一句）：剋住對面的那一邊在章回帳（`WorldState.chapter_weights[大事][陣營]`）加 `form_beat_weight`（4.0），擲骰的機率與決戰的起點都在章回原有的上限裡（`jianfa.chapter_roll_cap`、`chapter_edge_cap`）；兩邊都沒有玩家擺陣不算相剋，設 0 也不加。③**主將點將**（`rules.appoint`，那件大事是全服決戰才有）：議事錄點名的頭一位軍師（`wis`），其餘照陣勢給拿手那一招的職位（強攻先鋒、奇襲斥候、固守盾陣），核心 `combat.battle_role` 在那件決戰開了集結、還沒收場時照 `roles` 給（那段時間他的單挑、論劍也拿這個職位，認了的）。議事錄寫陣勢、相剋的結果、主將頭一道令、點你當什麼。
- 還沒做：其餘大事的會（主公要是有心意的人物，現在只有皇甫嵩、波才、盧植三位）、主公換人、散人旁聽。
- 相關的 slow：沒有。
