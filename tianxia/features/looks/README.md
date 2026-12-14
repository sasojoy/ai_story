# 擂台形象（`tianxia/features/looks/`）

- **做什麼**：玩家在萬寶閣用元寶買一套擂台形象，在「形象」那一頁換上；擂台動畫照兩邊穿的那一套畫。預設是斗笠小子。買到的形象綁帳號，換季也帶著走；退款的形象收回。假人不買，照名號挑一套 `bots` 開著的。
- **導覽**：`docs/guide/商城.md` 的「擂台形象」那一節
- **設計稿**：擂台動畫＋付費自建形象 v3（https://claude.ai/artifact/5NMJiMhXFPYwdnMA2TQi3U；Joy 2026-10-31「都按照建議」），第二期的基礎版

`Game` 上的名字掛在 `game_api.py` 的表；`_battle_ult` 在表上留小 def，因為 `test_looks_mvp` 與 `same_behavior` 換的是 `looks.actions.battle_ult`，要晚綁定。

| 檔 | 是什麼 |
|---|---|
| `__init__.py` | 登記（`LooksFeature`）：`enabled`＝商城開著＋這一包的 `content/looks.json` 有東西、`web`＝`looks.js`、`looks.css`、`routes`、`check_content`（id 當資料夾名、名字過命名過濾） |
| `rules.py` | 純規則：買到哪幾套（`owned`，照核心 `core.services.look_ids`）、穿哪一套（`worn`／`wear`，記在 `mall_entitlements` 的 `look`／`wear`）、假人挑哪一套（`bot_look`）、畫面資料（`view`） |
| `actions.py` | `look_of`（`Game.arena_look` 經 `game_api.py` 的表叫它）、`view`、`wear`；第二批 `order`、`admin_view`／`admin_upload`／`admin_release`／`admin_reject`、`gen_mode`（`TIANXIA_LOOK_GEN`） |
| `orders.py` | 自建形象的訂單（第二批）：下單、狀態、圖的檔頭驗證與存放（資料庫旁邊的 `looks/u<id>/`）、假的生圖器、上架與退回、給生圖工具的提示詞 |
| `routes.py` | `GET /api/looks`、`POST /api/looks/wear {look}`、`POST /api/looks/order`、`GET /api/looks/img/<u數字>/<張>`、`GET /api/admin/looks`、管理者工具 `looks_upload`／`looks_release`／`looks_reject`；關著 404 |
| `moves.py` | 招式動畫（第三批）：替自己的武功下單、招式庫、每季綁到一門武功（同打法免費）、擂台記哪一招；2026-11-01 起下單是一句話自創（`scenes.py`） |
| `scenes.py` | 一句話自創絕招：一句話 → 導演稿（動作表、夾參數、時間照表排）、要畫的法相巨物、給生圖工具的提示詞 |
| `studio.py` | 畫坊的流程（2026-11-01）：抓等圖的單（絕招的法相巨物、自建形象的定裝照與擂台十張、走一趟六張；做好的形象缺走一趟那六張也補畫）、畫、切、審、不過照意見改最多三張、收或停手、管理者「再畫一次」 |
| `studio_local.py` | 本機生圖（2026-11-02）：這台的 ComfyUI 跑 FLUX.2 klein 4B。不要錢，所以重畫上限 10（雲端是 3）；只有 `run_studio.py --local`／`TIANXIA_STUDIO_BACKEND=local` 用 |
| `studio_screen.py` | 畫坊的本機初篩（2026-12-13）：送 Claude 審之前先問這台的 Ollama 看圖模型三個是非題（同一個人、手上拿東西、有字），只篩自建形象的動作圖；`TIANXIA_STUDIO_SCREEN` 沒設就沒有。預設只記不擋（shadow），量過誤擋夠少才改 gate。每畫一次的紀錄在圖的資料夾 `studio_log.jsonl`（`studio.write_log`），`scripts/studio_stats.py` 統計 |
| `studio_api.py` | 畫坊真的去叫的：Nano Banana（Gemini 生圖，`GEMINI_API_KEY`）、Claude 審圖（`ANTHROPIC_API_KEY`）；只有 `run_studio.py` 用 |
| `cutting.py` | 去背、切格（畫坊與 `scripts/cut_look.py` 共用；Pillow、numpy、scipy，伺服器不 import）。3×2 的圖切在兩排之間的空白（`row_cuts`）；切完自己先驗（`sheet_problems`：空格、貼邊、地面線、一格不只一塊、只剩一小塊、動得太少） |
| `pose/` | 畫坊畫圖用的姿勢剪影（2026-11-03）：閃避、被擊倒兩張的第一張參考圖換成斗笠小子塗灰的剪影（`studio.POSE`），彩色原圖會被當成要畫的人。`scripts/make_pose_refs.py` 產；量測用 `scripts/studio_bench.py` |
| `hand_table.py` | 斗笠小子每一格的手（兵器掛在哪的基準表，同 `web/arena_anim.js` 的 `RING_HAND`）；單獨一支、不用 numpy，沒裝的環境也讀得到（PM 2026-11-02） |
| `market.py` | 形象市集（第四批）：自建形象定價上架、撤下、別人買一份、分成五五押七天才入帳、儲值限定的開關 |
| `tests/` | `test_looks.py`（買、換上、換季、退款、假人、關著）、`test_looks_orders.py`（自建形象）、`test_looks_moves.py`（招式動畫）、`test_looks_scenes.py`（導演稿）、`test_looks_studio.py`（畫坊，生圖審圖都是假的）、`test_looks_market.py`（市集）、`test_looks_server.py`、`test_looks_web.py`（萬寶閣「形象」那一頁、管理者區）、`looks_stage.py` |

本機生圖跟遊戲搶同一張卡：klein 要 9～10 GiB、`gemma4:12b` 要 9.1 GiB，12.2 GiB 的卡放不下兩個。可行的條件是**省電模式**（`keep_alive` 5 分鐘＋小模型，沒人講話時 Ollama 不佔卡）——2026-11-02 實測13:00～15:18 有真人在線、klein 佔著卡，一次模型失敗都沒有。所以 `run_studio.py` 走本機時預設只在省電模式動工（`--anytime` 蓋過去）。手臂與身體圍住的那一塊白底由 `cutting.drop_white_holes` 挖掉，角色本來就穿白衣的不挖（`cutting.wears_white` 照定裝照判，門檻 5%）。

兵器掛在哪：`web/arena_anim.js` 的 `RING_HAND` 是照斗笠小子量的，共用會讓別套形象的兵器懸在空中（Joy 2026-11-02 看出來的，量四套新形象，49 格裡各有 7～11 格落在身體以外）。每一套自己的手位表存在圖旁邊的 `hands.json`（`cutting.hand_row` 算：從斗笠小子那一點往外找最近的身體像素；官方形象跑 `scripts/look_hands.py`，自建的在 `orders.save_sheet` 存圖時順手算），網頁抓得到就用它的位置、角度與層次照舊讀 `RING_HAND`，抓不到整個照 `RING_HAND`。

切圖：`scripts/cut_look.py`（開發機或主機；Pillow、numpy、scipy）。畫坊：根目錄 `run_studio.py`（主機，跟 `server.py`、`run_bots.py` 一起開；裝 `requirements-studio.txt`）。

**賣是商城包的事**：商品 `kind` 寫 `look`、`look` 寫哪一套、效果只寫 `{"look": 1}`（`mall.item_problems` 驗）；購買那一列 `data` 多記 `look_id`（商品下架了也認得）；同一套買過了不再賣（`LOOK_OWNED`）。
**認領的欄位**：沒有角色上的欄位；`ArenaEntry.look`、`ArenaFight.skins`、`ArenaResult.skins` 是擂台的（`tianxia/state.py`），網頁的 `looks.me_look`／`foe_look`。

**第二輪 E 波補註**（上面對不上的以這裡為準）：
- 畫面 `web/looks.js`（第 94 批從 `mall.js` 切出來，615 行）：形象頁、自建形象、市集、絕招、管理者區自建形象與成品牆，`looksClick` 26 個 act；`LooksFeature.web = ("looks.js", "looks.css")`。樣式沒寫字級的 84 行第 104 批搬到 `web/looks.css`（排在 `mall.css` 前面），手機字級與電腦寬共 60 行還在 `web/mall.css`。

## 綁手機才能用（帳號與客服第 205 批；設計 4.5）

`Config.identity.phone_gate`（預設關）開著時，形象市集的上架 `actions.market_list` 與買 `actions.market_buy`（鍵 `looks_market`）在既有「市集沒開」那一行之後問核心 `core/identity_base.phone_ok`，只問動手的人，被擋回 `identity_base.PHONE_NEEDED`；下架 `market_unlist` 不擋。市集的鈕在 `web/looks.js`、沒有可用的欄位，這一批不碰網頁、不灰鈕（按下去回那一句）。沒有新路由、新欄位、新表。測試 `tests/test_looks_phone_gate.py`（小工具 `tests/kit/phone_kit.py`）。另外要跑的：改 `core/identity_base.py` 時跑 `tests/core/test_identity_base.py` 與四包的 `test_*_phone_gate.py`。

## 扣押期（帳號與客服第 208 批；設計 4.3、4.4、6.4）

identity 開著時，被扣押的帳號不能上架形象市集：`actions.market_list` 緊接在 `phone_ok` 那兩行之後問核心 `identity_base.hold_reason(ctx, "looks_market")`，有就回那一句（不灰鈕，`web/looks.js` 沒動）。
下架 `market_unlist` 不擋（第 208 批計畫）；買 `market_buy` 也在花元寶，M 波起買的人被扣押也擋（同一個鍵、同一句，在它的 `phone_ok` 之後）。沒有新路由、新欄位、新表。測試 `tests/test_looks_hold.py`。另外要跑的：改 `core/identity_base.py` 時跑 `tests/core/test_identity_base.py`、四包的 `test_*_phone_gate.py` 與 mall、peers、looks 的 `test_*_hold.py`、admin 的 `test_admin_reset_hold.py`。

## 比對軌

- 論劍禮匣的免費一次（工具批第 284 批）：`scripts/sb/tracks/tourney.py`（`tourney`）後半最後的 `studio` 段。第二季開出絕招動畫（`main.lunjian.moves` 1）的那一位 `POST /api/looks/move` 帶 `free`：還沒有自己的武功（`NO_ART`）→ 直接穿一門全服登記的武功（寫狀態；理由：自創、合成要心得、意境與三段式取名，craft、arts 兩軌守，畫坊只問現在練的是不是全服登記的）→ 下單（`FREE_PLACED`：價錢 0、data 帶論劍的免費一次、免費次數 1→0、錢包不扣）→ 再下一張（有單在做：`OPEN_ORDER`，輪不到數免費次數）→ `POST /api/looks/withdraw` 撤回（免費次數還回來、帳本多一筆）→ 記憶體裡關掉論劍開關再帶 `free` 下一張（照收：畫坊與 `vouchers_left` 不看論劍開關）、撤回 → 沒開過絕招動畫的鳴劍子穿一門、硬帶 `free`（`NO_FREE`）；最後全部撤回。每一步印 `GET /api/looks` 的 `moves.free`、`main.lunjian.moves`、錢包餘額與帳本筆數、每一張絕招單（價錢、是不是免費那一次、狀態、退了沒）。不連外：環境不設 `TIANXIA_LOOK_GEN`（不畫圖），沒帶 draft 時路由在鎖外問的 client 丟連線錯誤、落回關鍵字導演。
  走不到的：產圖、管理者上傳上架（`/api/do/moves_upload` 會寫圖檔）、上架之後免費次數用完的那一種 `NO_FREE`。test 設定沒有門派，`studio` 沒有開出免費一次的人，照實印。
- 另外要跑的（改這一包時）：那一軌的 selftest `python scripts/same_behavior.py selftest --base <那一份程式的夾> --tmp <暫存夾> --tracks tourney`、前後對照 `compare --base <舊的那一份的夾> --head <新的那一份的夾> --tmp <暫存夾> --tracks tourney`（夾是 `git archive` 解開的那一份或工作樹，不是 SHA；`PYTHONHASHSEED=0`，環境裡不帶 `TIANXIA_DB`）。
