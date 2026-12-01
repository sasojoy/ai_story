# 門派（`tianxia/features/zongmen/`）

- 做什麼：門派是一群人一起寫的。這一包管拜入、叛出、門派身分跨季帶著走，與師門武譜（同門獻式、試練、入譜、學式；第三批收武學、重學打折、外人截殺親傳撿殘頁）。開關 `Config.zongmen.enabled`（`tianxia/core/tuning/zongmen.py`，預設關）。
- 導覽：`docs/guide/散人與玩家互動.md` 的「門派」那一節
- 設計稿：門派重想 v6 卷二（Artifact 9oVGtgs9mFApXsqVqf9Kis；Joy 2026-11-08「不錯，按照設計稿動工」）
- 模組：`rules.py`（拜入、叛出、山門、第一式）、`book.py`（武譜的純規則：要幾人試練、入譜、學到的那份低一品）、`actions.py`（選項、動作、換季帶身分、畫面資料）、`bots.py`（假人照雜湊拜入與試練）、`routes.py`（`zongmen_offer`、`zongmen_learn`）。
- 畫面：`web/zongmen.js` 的 `zongmenHtml` 畫在俠客頁「門下」（`web/cultivation.js` 叫一次，沒有 `zongmen` 資料就不畫）。
- 拿掉的門派：南華觀、鄉里結社（Joy 2026-11-30）；還掛著的人同步時回散人（`on_sync` → `actions.drop_gone`）。綠林山寨改名青旗寨（id 照舊 `lulin`）。
- 掛鉤：事件 `raid_win` 的 `zongmen` 格（`actions.raid_win`：撿殘頁、清理門戶、度化）；事件 `spar_win` 的 `zongmen` 格（`actions.spar_win`：劍廬試劍撿殘頁）。
- **四門獨門玩法**（Joy 2026-11-30「四個都做！」；設計稿 https://claude.ai/artifact/C58E2PRC7yeMJn68uAE53d v8）：每一門一個小開關（`baima_on`、`lulin_on`、`songyang_on`、`academy_on`、`traitor_on`，都在 `core/tuning/zongmen.py`，預設關、正式設定也還沒開）。
  `life.py` 白馬寺度化、青旗寨聚義廳（上繳插旗、分贓、上供、攻寨、交錢下山）、叛門與清理門戶；`tomb.py` 嵩陽劍廬劍塚（葬劍、問劍、試劍帖）；`qingyi.py` 潁川書院清議（玩家卡「品評」、附議上榜、來辯）與聯名上書。
  別包要問的（門規的提醒與罰、點化、哨卡暗樁、叛徒、名號那一行的小印）在核心 `core/zongmen_base.py`；全服的帳 `SharedWorldState.sect_life`（劍塚與欠的賞跨季），身上的 `PlayerState.zongmen`。別人的存檔一律不寫：欠的賞在他自己同步時領（`life._claim_owed`）。
  所有玩家看得到的字都待 joy 潤。還沒做：月旦評先挑清議榜、見聞的清議榜；假人不發議（附議、上書、葬劍、問劍、來辯會）。
- 測試：`tests/test_zongmen.py`、`tests/test_zongmen_book.py`、`tests/test_zongmen_pages.py`、`tests/test_zongmen_life.py`（第一批）、`tests/test_zongmen_batch2.py`（第二批）。
