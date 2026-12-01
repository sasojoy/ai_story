# 儲值（`tianxia/features/topup/`）

- 做什麼：玩家用新台幣買元寶。金流商是 Xsolla（Pay Station）；Joy 2026-11-29「金流的事情現在來處理吧」（先選藍新），2026-12-01「改成用Xsolla好了」。
- 導覽：`docs/guide/商城.md` 的「儲值」那一節
- 計畫書：https://claude.ai/artifact/5c5oFA2zpDb2Eji4fivGC4（金流上線計畫 v1：誰要申請什麼、我們做什麼、面額建議）

| 檔 | 管什麼 |
|---|---|
| `__init__.py` | 登記：開關（`Config.topup.enabled` 而且商城開著）、`main.topup`、路由、畫面 |
| `rules.py` | 開不開、面額、單號、入帳（只有 `credit()` 一條路：帳本原因 `topup`、編號 `topup:<單號>`，加贈 `topup:<單號>:bonus`） |
| `xsolla.py` | 跟 Xsolla 換付款 token（唯一連網路的一支）、驗 webhook 簽章（sha1(body＋密鑰)）；照開發者文件，第一次實測要再對的寫在檔頭 |
| `keys.py` | 金鑰檔 `.local/payment.json`（`xsolla` 底下 merchant_id、project_id、api_key、webhook_secret；測試、正式同一組） |
| `store.py` | 訂單小檔 `<db>-topup.sqlite`（只加不刪；資料庫不升版） |
| `routes.py` | `/api/topup`、`/api/topup/order`、`/api/topup/order/{單號}`，Xsolla 打回來的 webhook `/topup/xsolla` |
| `web/topup.js`、`web/topup.css` | 萬寶閣錢袋旁的「＋儲值」、拉起的「儲值」那一塊、付完回來輪那一張單 |

相關的測試：這一包的 `tests/`（沒有 slow）；畫面掛在 `web/wanbao.js`（`wbTopHtml`、`wbBodyHtml` 兩處 `typeof`）與 `web/mall.js`（`mallShop`、`mallHtml`）。
