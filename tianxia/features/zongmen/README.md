# 門派（`tianxia/features/zongmen/`）

- 做什麼：門派是一群人一起寫的。這一包管拜入、叛出、門派身分跨季帶著走，與師門武譜（同門獻式、試練、入譜、學式；第三批收武學、重學打折、外人截殺親傳撿殘頁）。開關 `Config.zongmen.enabled`（`tianxia/core/tuning/zongmen.py`，預設關）。
- 導覽：`docs/guide/散人與玩家互動.md` 的「門派」那一節
- 設計稿：門派重想 v6 卷二（Artifact 9oVGtgs9mFApXsqVqf9Kis；Joy 2026-11-08「不錯，按照設計稿動工」）
- 模組：`rules.py`（拜入、叛出、山門、第一式）、`book.py`（武譜的純規則：要幾人試練、入譜、學到的那份低一品）、`actions.py`（選項、動作、換季帶身分、畫面資料）、`bots.py`（假人照雜湊拜入與試練）、`routes.py`（`zongmen_offer`、`zongmen_learn`）。
- 畫面：`web/zongmen.js` 的 `zongmenHtml` 畫在俠客頁「門下」（`web/cultivation.js` 叫一次，沒有 `zongmen` 資料就不畫）。
- 拿掉的門派：南華觀、鄉里結社（Joy 2026-11-30）；還掛著的人同步時回散人（`on_sync` → `actions.drop_gone`）。綠林山寨改名青旗寨（id 照舊 `lulin`）。
- 掛鉤：事件 `raid_win` 的 `zongmen` 格（`actions.raid_win`：撿殘頁、清理門戶、度化）；事件 `spar_win` 的 `zongmen` 格（`actions.spar_win`：劍廬試劍撿殘頁）。
- **四門獨門玩法**（Joy 2026-11-30「四個都做！」；設計稿 https://claude.ai/artifact/C58E2PRC7yeMJn68uAE53d v8）：每一門一個小開關（`baima_on`、`lulin_on`、`songyang_on`、`academy_on`、`traitor_on`，都在 `core/tuning/zongmen.py`，`config.json` 那一層預設關；2026-12-01 #358 起 week7、season21 五個都開）。
  `life.py` 白馬寺度化、青旗寨聚義廳（上繳插旗、分贓、上供、攻寨、交錢下山）、叛門與清理門戶；`tomb.py` 嵩陽劍廬劍塚（葬劍、問劍、試劍帖）；`qingyi.py` 潁川書院清議（玩家卡「品評」、附議上榜、來辯）與聯名上書。
  別包要問的（門規的提醒與罰、點化、哨卡暗樁、叛徒、名號那一行的小印）在核心 `core/zongmen_base.py`；全服的帳 `SharedWorldState.sect_life`（劍塚與欠的賞跨季），身上的 `PlayerState.zongmen`。別人的存檔一律不寫：欠的賞在他自己同步時領（`life._claim_owed`）。
  所有玩家看得到的字都待 joy 潤。還沒做：月旦評先挑清議榜、見聞的清議榜；假人不發議（附議、上書、葬劍、問劍、來辯會）。
- 測試：`tests/test_zongmen.py`、`tests/test_zongmen_book.py`、`tests/test_zongmen_pages.py`、`tests/test_zongmen_life.py`（第一批）、`tests/test_zongmen_batch2.py`（第二批）。
- 比對軌（工具批第 293 批）：`scripts/sb/tracks/cloister.py`（`cloister`；四門的公開動作以前沒有任何一軌按過）。走到的：白馬寺——截殺卡上「點化」（勝負照 `upper_hand()` 推到打贏）、湊滿度化值同步就入寺（受戒、選單上沒有叛出）、欠的賞同步領（最後出手的一顆破境丹、另一位一份四階）、不點化直接截殺＝破戒（卡上的小印）、受戒期間按還俗擋、期滿還俗回散人、`baima_on` 關時卡上沒有「點化」；青旗寨——上繳（0、負數、1000、超過身上＝全繳、選單的一半）、三面旗插滿、分贓（上繳過的兩位按、沒繳過的硬按）、上供白馬寺、攻寨三場、交錢下山、硬闖下山（叛徒）、清理門戶（截殺叛徒兩次、各一份四階）、回寨挑素材、通官（揭官軍的打探單：確認句帶門規、一半賞銀進公庫）、`lulin_on` 關時的選單與 `zongmen_give`、`traitor_on` 開與關時硬闖的確認句；嵩陽劍廬——婉拒切磋＝怯戰（葬劍灰）、過了怯戰葬劍、沒帖按問劍（不在選單）、買帖、問劍、今天問過灰、換季之後劍塚照留、`songyang_on` 關時的選單；潁川書院——走 `sect:yingchuan_join` 的事件拜入、新手的卡只有褒、同門的卡只有貶（硬按擋）、品評之後灰「今天發過議了」、路由與選單附議上榜、被評的人名望與名號那一行、來辯、聯名上書湊滿之後外人看攻寨、截殺＝有辱斯文（品評灰、附議擋、小印）、`academy_on` 關時的選單；另外收季開下一季照帶、拿掉的門派同步回散人、一位直接建檔的角色眼前的 `zongmen:` 選項分數與挑法。test 設定沒有這四門，每一段印「沒有這四門」。還走不到的（照軌的類別說明）：試劍撿殘頁（`spar_win` 要對方是別門的親傳，武譜是空的）、受戒期間換季回原門派、清議的 `verdict_until` 跨季；season21 攻寨三場擋回、拿不到公庫（week7 照種子連破、拿走一成）。各軌同步時都順帶跑 `life.sync`，所以 `covers` 有 `zongmen` 的軌很多（含 `garnet`、`letter`），那是量到的，不是那幾軌在走四門。
