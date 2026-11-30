# 俠客頁重排（`tianxia/features/xiake/`）

- 做什麼：俠客頁照江湖頁重排的元件重排——人像滿版、眼下一張卡、六面牌（武學、裝備、同伴、師門、屬性、江湖錄），點一面從底下拉起那一塊；同伴排成立繪方格、點一位拉起他的卡。只換畫法，規則不動。
- 開關：`Config.xiake.enabled`（`tianxia/core/tuning/xiake.py`），預設關；week7、season21 2026-11-26 打開（Joy「好了就可以上正式」）。
- 導覽：`docs/guide/地圖與介面.md` 的「俠客頁重排」那一節
- 設計稿：示意稿 https://claude.ai/artifact/QYC9xRw99gfH3ULcRLxLJC（Joy 2026-11-26「好 很棒」；原始檔 `/mnt/project-files/ui/hero-redraw/mock/index.html`）
- 畫面：`web/xiake.js`、`web/xiake.css`；伺服器那一半 `view.py`（`main.xiake`）。
- 測試：`tests/test_xiake_smoke.py`、`tests/test_xiake_web.py`。
- 網頁走查：走到俠客頁的回合都走新俠客頁（`coverage.json` 裡 `web/xiake.js` 在 z、cs 以外的每一回合），flows 用 `scripts/webqa/flows/common.mjs` 的 `hero(c,K)`／`XK(K)` 拉起那一面牌；只驗這一包的樣式用 `scripts/webqa/selftest.py --xk-only`（突變 `xk-padding`，在 v 回合）。
