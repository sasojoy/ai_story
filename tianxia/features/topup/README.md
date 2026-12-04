# 儲值（`tianxia/features/topup/`）

- 做什麼：玩家用新台幣買元寶。金流商是 Xsolla（Pay Station）；Joy 2026-11-29「金流的事情現在來處理吧」（先選藍新），2026-12-01「改成用Xsolla好了」。
- 導覽：`docs/guide/商城.md` 的「儲值」那一節
- 計畫書：https://claude.ai/artifact/5c5oFA2zpDb2Eji4fivGC4（金流上線計畫 v1：誰要申請什麼、我們做什麼、面額建議）

| 檔 | 管什麼 |
|---|---|
| `__init__.py` | 登記：開關（`Config.topup.enabled` 而且商城開著）、`main.topup`、路由、畫面 |
| `rules.py` | 開不開、面額、單號、入帳（只有 `credit()` 一條路：帳本原因 `topup`、編號 `topup:<單號>`，加贈 `topup:<單號>:bonus`）、退款扣回 `take_back()`（原因 `revoke`、編號 `topup:<單號>:refund`，不扣成負的） |
| `xsolla.py` | 跟 Xsolla 換付款 token（唯一連網路的一支）、驗 webhook 簽章（sha1(body＋密鑰)）；照開發者文件，第一次實測要再對的寫在檔頭 |
| `keys.py` | 金鑰檔 `.local/payment.json`（`xsolla` 底下 merchant_id、project_id、api_key、webhook_secret；測試、正式同一組） |
| `store.py` | 訂單小檔 `<db>-topup.sqlite`（只加不刪；資料庫不升版） |
| `routes.py` | `/api/topup`、`/api/topup/order`、`/api/topup/order/{單號}`，Xsolla 打回來的 webhook `/topup/xsolla`；管理者看單 `/api/admin/topup`、補入帳 `/api/do/topup_credit`（`admin_tools`） |
| `web/topup.js`、`web/topup.css` | 萬寶閣錢袋旁的「＋儲值」、拉起的「儲值」那一塊、付完回來輪那一張單；管理頁的儲值單（`topupAdminHtml`，掛在 `web/mall.js` 的 `mallAdminHtml` 底下） |

相關的測試：這一包的 `tests/`（沒有 slow）；畫面掛在 `web/wanbao.js`（`wbTopHtml`、`wbBodyHtml` 兩處 `typeof`）與 `web/mall.js`（`mallShop`、`mallHtml`、`mallAdminHtml`）。

## 比對軌與走查（工具批第 294、297、300、306、308 批）

- 比對軌（第 294、300 批）：`scripts/sb/tracks/strongbox.py`（`strongbox`，自己一個資料庫，全部經公開路由）。走到的：記憶體關 `topup.enabled` 或 `mall.enabled` 時三條 `/api/topup*` 與 webhook 都 404；沒有金鑰時 `ready`、`packs`、開單那一句，簽對的 webhook 也 400；測試模式一般帳號開單被擋、只有管理者開得成；沒這種面額；換 token 失敗的單記 failed、不算掛著的單；簽章錯、`user_validation`、金額少一塊錢、沒這張單、別人的單都不入，對的付款入帳（讀回）、重送不重複；入的是元寶（`paid`）；加贈記 gift 與記 paid 各一張（預設的幣別從設定讀），讀回帳上 `topup:<單號>:bonus` 那一列；還沒付先退款再付款照入、退過的單再付款不入；正式模式測試付款不入正式單、正式付款入帳；寫到一半換新程式之後照付、重送不重複；掛著的單到上限被擋、過了 `open_hours` 再開得成；改名之後付改名前開的單入在新名號。面額不寫死：每次從 `rules.packs` 照金額挑最小、第二小、第三小、第一個有加贈的。走不到的（照軌的類別說明）：面額表最大的那幾種。test 設定商城關著，同一串照打、全是 404。
- 走查（第 297 批）：extra 回合在商城段之後拍儲值十一景（`tu_sheet`、`tu_ask`、`tu_blocked`、`tu_sheet_admin`、`tu_going`、`tu_wait`、`tu_slow`、`tu_paid`、`tu_failed`、`tu_no_link`、`tu_not_ready`，都進必到）：一般帳號的儲值那一塊與被擋、管理者開單後停在「正在前往付款頁」、回來等結果與等滿、假的付款通知入帳、取消、付款頁連不上、沒有金鑰。
- 軌與走查都不連外、不讀真的金鑰檔：軌把 `keys.KEY_FILE` 指到暫存夾裡不存在的檔、`xsolla._post_json` 換成一律丟錯，只在要用的那一段才指到現寫的假金鑰檔、換成假的換 token；走查的 `scripts/webqa/serve.py` 同樣換掉 `_post_json`、`rules.secrets` 與 `KEY_FILE`（只有 extra 回合指到假金鑰檔），`driver.mjs` 攔掉往 xsolla.com 的請求、chrome 也解析不到那個網域。細節看導覽〈量表與教訓〉「第 294～302 批」。
- 第二批的三條新路（第 306、308 批）：`strongbox` 多三段——`takeback` 退款扣回（加贈兩張各扣各的、幣別從單上讀；重送不再扣；花掉一半再退扣到剩的、單上「還差」那一句；`partial_refund` 不做事、金額一半的 `refund` 整張扣回）、`desk` 管理者看單（200 讀回單號、順序、`credited`、owner；一般帳號 403、沒登入 401、關著 404）、`mend` 補入帳（擋下的不動、管理者補成、付款通知晚到不再入、已退款與早就入過帳的不動、failed 的單補得進去、沒建角色的帳號補「沒有角色」、建角色之後補成）；要扣要入的數從單上算（`pack_want`），看單的 `credited` 由軌自己下 SQL 查帳本。走查 extra 回合在儲值十一景之後多管理頁儲值單三景（`tu_ad_list`、`tu_ad_need_note`、`tu_ad_credited`，都進必到）：讀單、不填原因按補入帳被擋、填了補成。走得到、還沒排的兩項：付了、還沒建角色就退款（`REFUND_NONE` 的 `no_owner` 那一支）；`dry_run` 的退款通知退正式單。
