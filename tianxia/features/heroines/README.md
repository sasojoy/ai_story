# 女子（`tianxia/features/heroines/`）

- 做什麼：幾位女子透過一條奇事出場，走完留在當地可以交談，說話跟著結局走。跟她們只是正常聊天，沒有別的線。
- 導覽：`docs/guide/大勢人物與賽季.md` 的「女子」那一節
- 設計稿：https://claude.ai/artifact/UBuM248hcNqTV9JWQsfUNb（Joy 2026-11-06「開工」；阿蘭「先把她這條整個拿掉」）。設計稿第三節的隱線 2026-11-30 整個拿掉（Joy「女子隱線的成人內容直接先拿掉 也不用特別提什麼親密情節 就沒有那種東西 正常聊天而已 相關說有成人內容的地方都拿掉」）。
- 開關：沒有 Config 開關。`tianxia/features/heroines/content/heroines.json` 有人就開（測試內容沒有這個檔＝關著）。

| 檔 | 是什麼 |
|---|---|
| `__init__.py` | 登記：content、check_content（沒有選項、路由、畫面、欄位） |
| `rules.py` | 純規則：她出不出現（`present`）、給模型的那幾行（`prompt_lines`、`role`）、過濾（`clean`） |
| `checks.py` | `heroines.json` 的檢查（人物、奇事、結局、stay） |
| `tests/` | `test_heroines.py`、`test_heroines_smoke.py`（2 條 smoke）、`heroines_stage.py` |

**接在別處的**：`figures.placed_characters` 問共用規則層的 `figures.heroine_ending`（`heroines.json` 的 `stay` 寫了結局之後換去的地點；還不出現的女子不在任何地方：求見、交友、地圖都沒有她）；`companion_agent` 叫 `role`（提示開頭扮演誰）、`prompt_lines`（故事之後、分寸：只寫交情）、`clean`（`_apply_turn` 開頭：寫回來的與玩家打的過一次，親密與調情的字一律擋）。
**欄位**：沒有。以前的 `PlayerState.heroines`、`heroines_adult` 2026-11-30 拿掉，舊存檔讀進來丟掉。
