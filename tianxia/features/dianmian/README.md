# 店面重排（`tianxia/features/dianmian/`）

- 做什麼：擂台、打點、懸賞榜最上面換成跟鐵匠鋪、萬寶閣同一套的圖頭（滿版的圖、出店、錢或次數、大字店名與朱印、掌櫃那一句）；底下那一塊照舊是各店自己畫的。只換畫法，沒有選項、欄位、路由。
- 開關：`Config.dianmian.enabled`（`config.json` 關；week7、season21 開）。`/api/main` 多 `main.dianmian`（假人不給）。
- 畫面：`web/dianmian.js`（`dmOn`、`dmShopHtml`），殼 `web/app.js` 的 `shopHtml` 一行掛鉤；`web/dianmian.css`。擂台打到一半、懸賞榜替求兵挑東西時照舊畫舊的。
- 圖：暫用事件圖（`img/events/fight.webp`、`office.webp`、`town.webp`）；之後畫了專屬的店內景換掉就好。
- 導覽：`docs/guide/地圖與介面.md` 的「店面重排」那一節
- 來由：2026-12-26 上線前介面檢查（Joy 12/26「介面一致性」，協調者轉：比照鐵匠鋪重排）。酒肆 11/10 已經翻過（tavern.css 的頁首），不在這一包。
- 測試：`tests/test_dianmian_web.py`；舊招牌那幾條（`outlets/tests/test_dadian_shop.py`）把開關關掉驗。
