# 主機上臨時的畫圖腳本（2026-12-13 盤點時收進來）

這些是線上主機上一次性的畫圖腳本，原本散在 `.local/`、Claude 的暫存資料夾、`tianxia-ops/`。
放在 `docs/art/host-scripts/`（不放 `scripts/`：那裡的 .py 會被舊名與邊界掃描當正式程式掃）。
**只是存檔，不是正式程式**：路徑多半寫死在主機上，不保證能直接跑；沒有任何測試或程式 import 它們。
不含圖、不含金鑰（金鑰都從使用者環境變數讀）。

| 檔 | 原本在 | 做什麼 |
|---|---|---|
| `local/paint_gear.py` | `.local/` | 本機 klein 畫裝備、素材、寶物、碎片、名駒（11/10） |
| `local/paint_guard.py` | `.local/` | 親衛隊長少年少女立繪（11/10） |
| `local/gear_sheet.py`、`local/attempts_sheet.py` | `.local/` | 拼審圖用的格子圖 |
| `junyi/paint_junyi.py` | `Documents/junyi-raw/` | 軍議會議桌那一頁的候選圖（12/2） |
| `chapter-art/gen_chapter2.py` | 暫存 `s/140224748598` | 章回圖第二章（12/4） |
| `chapter-art/gen_chapter_1345.py` | 暫存 `s/435216972761` | 章回圖一三四五章（12/9） |
| `ops/start_studio.cmd`、`ops/start_comfy.cmd`、`ops/start_test_studio.cmd` | `tianxia-ops/` | 正式站畫坊、ComfyUI、測試站畫坊的啟動檔（看守程式叫它們） |
| `ops/studio_review_notify.py` | `tianxia-ops/` | 畫坊有單待審時發通知 |
| `scratch-2026-10-17/` | Claude 桌面版暫存工作區 | 10/17～11/2 畫坊起步的實驗：`local/comfy.py` 是 ComfyUI 小客戶端（klein 4B、Qwen-Image-Edit 量時間與顯存），`local/` 四個角色擂台十張、`fix*.py` 修閃避與中招的提示詞、`outing/` 走一趟六張、`sprites/` 用 Nano Banana 畫斗笠小子與敵人與背景、`yutu/` 輿圖、`tianxia_gen*.py` 早期試畫 |

## bench/

整台機器找不到 `scripts/studio_bench.py` 寫的 `bench.jsonl`（11/03 量的那幾輪輸出資料夾已經不在了）。
收進來的量測紀錄：
- `scratch-2026-10-17/local/cut/result.json`（11/02）：四個角色 × 十張，`[過了沒, 重畫幾次]`。
- `bench/gear-*.log`（11/10）：裝備圖每一張畫了第幾次、每次幾秒。
