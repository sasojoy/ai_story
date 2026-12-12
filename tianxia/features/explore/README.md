# 探索 `tianxia/features/explore/`

- **做什麼**：減法季的「探索」那一格——**探索一顆**（出門一趟只碰上一件事：遭遇、事件、素材、感悟，照地點的表抽；三道閘的前兩道；頭目擋路；自家營寨跟同袍比劃；城裡的地痞）與**走一趟**（按一次探索走一、三、五段，每一段就是一次探索一顆；停在要選的事上、選完接著走；打輸、氣血見底、體力不夠回頭；走完留一句〔預設三句免費、自己寫的用一張題壁墨；題壁墨寫的不被預設句擠掉、換季帶到下一季，PR #117〕、遊記；路上看到別人的留言與揮手；撿到稀世的東西、以弱勝強記一則行狀）。開關：減法季的 `explore_one`、`outing` 兩個子開關（`rules.jianfa`；season21、week7 開，不帶設定、weekend、測試內容關）。主動搬六包第 3＋4 批（企劃者 10/31「趕快拆」，兩批合成一批）搬進來；**探索三選一**與找素材「自己說」（模組與 Game 上它們的方法）全部拆包第 13 批整套拿掉，還活著的小工具（`find_rng`、`one_of`、`gather_finds`、`home_gather`）搬進這一包。
- **導覽**：`docs/guide/行動與地盤.md` 的「減法季探索一顆」那幾段（模組那一節的 `explore_one`／走一趟兩條、行動那一節的「減法季探索一顆」）、`docs/guide/戰鬥.md` 的「減法季三道閘」；核心與功能包的關係見 `docs/guide/核心與存檔.md` 的「核心、功能包、FEATURES、掛鉤、服務清單」。
- **設計稿**：沒有版本號，兩份：探索一顆是 `docs/superpowers/specs/2026-10-24-減法季-整合設計.md` 4.1（4.2 三道閘）；走一趟是企劃者 2026-10-29～30 的設計稿（artifact，網址在 `outing_rules.py` 開頭；不在 specs/），之後 Joy 10/30～31 的幾輪改字、改結算卡照江湖紀錄與程式裡的註記。
- **雜兵的對白**（Joy 2026-12-12，`banter.py`、`content/banter.json`；開關 `Config.jianfa.explore_banter`，config.json 關、week7 與 season21 開）：遭遇拍約 `banter_chance`（三成五）的趟多一句對白——碰上時那一句換掉旁白（後面接只寫勝負的短句），或打完接一句撂話；見你就退那一句後面也可能接。三成是網路梗（`banter_meme`，Joy 選的），其餘一半抽跟你有關的（等級差、又碰上同一夥、陣營、同伴、門派、名號、兵器）。只加字、不動數值，亂數用 `explore_rules.rng_for`，存檔不多鍵；包自己讀 json（Content 不加欄位），驗證在 `banter.check`。

## 名字陷阱

名字帶 outing 的有兩樣東西：`explore_actions.py` 裡的 `outing_on`、`outing_foe`、`outing_weights`、`outing_plan_at`（原 `Game._outing_plan`）、`outing_plan`、`outing_option`、`outing_fight`、`outing_event`、`outing_ledger` 是**探索一顆**的（減法季批 2 起叫「出門一趟」）；**走一趟**是疊在上面的一層，在 `outing_actions.py`／`outing_rules.py`。這一批兩樣都進這一包，**不改名**（PM 10/31）。`PlayerState.outing_last` 也是探索一顆的（上一趟要選的那件事），`PlayerState.outing` 才是走一趟的。走一趟與探索一顆之間的互相讀（`Game._beat`、`rare_boost`、`FEAT_*`、`foe_look`）現在是包內。

| 檔 | 是什麼 |
|---|---|
| `__init__.py` | 登記（`ExploreFeature`）：`enabled`＝`rules.jianfa(..., "explore_one")`（不擲骰）、`web = ("outing.js", "explore.js", "explore.css")`（`outing.js` 本來就是獨立的檔；找素材的分支輪 `gatherWheel` 與走一趟的樣子第 67 批從 `main.js`、`style.css` 切出來）、`content`（`outing_lines.json`；探索補寫的事件池 `events/explore_*.json` 六個，全部拆包第 63 批）、`player_fields`、`check_content`；`prefix` 是 None（那一格是核心的 `act:explore`） |
| `checks.py` | 內容驗證：探索表（每個地點歸得到一張、城裡的地痞、旅人事件）與段落句子（這一包的 `content/outing_lines.json`）。原本是核心 `content.py` 的 `check_explore_one`、`check_outing_lines`（核心不 import 包）；「旅人」與至少幾則（`TRAVELER_TAG`、`TRAVELER_MIN`）照舊寫在核心，這裡讀那兩個模組屬性 |
| `explore_rules.py` | 探索一顆的純規則（原 `tianxia/explore_one.py`）：表、比重、抽、自己的亂數、鈕上的小字、段落句子、帳 |
| `explore_actions.py` | 原本 `Game` 上探索一顆的 15 個方法與模組層的 `OutingPlan` |
| `bots.py` | 假人（第 60 批）：`act:explore` 的分數（`score`：探索一顆開著走 `_outing_score`，關著有打探懸賞給 `BOUNTY_SCORE`，不然 `ACT_SCORES`；`Verb.bot` 問）、`_short_of_materials`、`OUTING_CRIPPLED_SHARE`、`NEED_MATERIAL_BELOW`。條件與分數常數還在 `bot_policy`（`bp.` 讀）。改 `bots.py` 的 `act:` 分數時另外跑 `tests/bots/test_bot_policy.py`、`tianxia/features/sortie/tests/test_bot_policy_conquest.py`、`tests/bots/test_bot_policy_stuck.py`（`test_for` 挑不到，第 60 批）。 |
| `outing_rules.py` | 走一趟的純規則（原 `tianxia/outing.py`）：開關、倍數、這一趟在不在路上、留言與路碑、畫面那一份、遊記 |
| `outing_actions.py` | 原本 `Game` 上走一趟的 12 個方法 |
| `explore_base.py` | 原本 `Game` 上舊探索的底 8 個方法（全部拆包第 18 批）：`explore`（不帶設定、weekend、測試內容走的舊探索）、`explore_outcome`（含序章草廬四景與有所感版）、`explore_weights`／`explore_can`（三支的比重與做不做得了）、`wild_foes`／`here_squads`（野怪）、`legend_find`（撿破境丹）、`practice_tier`（練功分級）。`Game` 上的名字掛在 `game_api.py` 的表（`_explore_outcome`、`_here_squads` 只有這一包叫，不留） |
| `tests/` | `test_explore_package.py`（8 條，含煙霧兩條：包的內容驗證擋得下壞的內容、week7 按一次探索再走一趟一段；核心與包的「旅人」同一個字；留言擋「假人」那三個字、禁字從核心拿；中途離開收成 LEFT、素材那一拍問領地多給、悟錯過感悟歸 0 這三條審查修正補的）與原本在 `tests/` 底下、整檔屬於這一包的 11 個檔（連 `test_explore_package.py` 不含 slow 一共 226＋48＝274 條，含 slow 287 條；48 是第 18 批搬進來的兩個檔）：`test_explore_one.py`、`_2e`、`_fix`、`_polish`、`_single`（原 `tests/battle/`）、`test_explore.py`（原 `tests/battle/`，舊探索本體、序章草廬、破境丹）、`test_explore_one_2f.py`、`test_explore_one_rules.py`、`test_explore_variety.py`（原 `tests/core/`，探索補寫的事件結構）、`test_outing.py`（原 `tests/acts/`）、`test_outing_web.py`（原 `tests/web/`） |

**認領的欄位**（3.5，留在原地）：`PlayerState.outing`（`Outing`、`OutingBeat`）、`outing_last`、`explore_seq`（第幾次探索：`seal.find`、`epiphany` 讀）、`fight_day`、`fights_today`（遭遇的疲勞，三道閘的第一道）——換季都跟著新角色重來（`carried` 是空的）；`WorldState.inscriptions`、`inscription_seq`（走一趟的留言；換季時題壁墨寫的連 id 帶到新的一季、預設句清掉——PR #117；那兩行原本寫在核心 `sqlite_world.next_season`，全部拆包第 25 批開了世界層掛鉤之後交回這一包：世界層 `next` 的 `inscriptions` 那一格，`__init__.py` 的 `world()` → `outing_rules.world_next`，排在神器、天命之季、藏碎片之前，先後在核心的 `WORLD_ORDER`，不問 `enabled`）；`Config.jianfa` 的 `explore_one`、`outing` 兩個子開關與 `explore_stamina`、`explore_tables`、`town_foes`、`town_loot_scale`、`camp_spar_share`、`outing_*` 那幾個數字（`jianfa_numbers.py`）；這一包的 `content/outing_lines.json`。題壁墨這件商品（`inscribe_ink`）在商城的 `mall.json`，經核心的錢包服務（`ctx.wallet`）用。

**`Game` 上的名字掛在 `game_api.py` 的表**（第二輪第 72 批之前是一行委派：第 3＋4 批是 18 個、6 個私有；第 11 批拿掉探索一顆的 `_outing_option`、`_explore_one` 之後 16 個、4 個私有，見下一段；第 18 批舊探索的底又加 6 個（`_explore_weights`、`_explore_can`、`_legend_find`、`_wild_foes`、`_explore_outcome`、`_here_squads`），共 22 個；另有第 13 批的 `_home_gather`〔見下面「import」那一段〕、第 24 批的查詢服務 `_rare_boost`〔見「還留在原位的接縫」〕，`Game` 上一共 24 個；server、假人、腳本、測試與核心原位還在叫）：走一趟 9 個 `outing_go`、`outing_view`、`outing_can_go`、`_outing_watched`（核心的裝飾器 `outing_watch`〔`tianxia/core/services.py`；全部拆包第 24 批從 engine 模組層的 `_outing_watch` 搬去〕套在 `choose`、`answer_event` 與有所感包的 `epiphany_names`、`sense_draw` 上叫它；邊界測試記在 `CORE_DELEGATE_CALLERS`）、`outing_say`、`outing_tale_request`、`outing_set_tale`、`outing_ink_left`、`admin_erase_inscription`；探索一顆 7 個 `_outing_on`、`_outing_plan`、`mostly_here`、`outing_plan`、`map_mostly`、`_outing_fight`、`fatigue_next`（第 11 批之前還有 `_outing_option`、`_explore_one`）。包裡經 `ctx` 叫的是 `_outing_plan`、`outing_plan`、`odds`（這一包的 `tests/test_explore_one.py` 換掉 `game._outing_plan`、`test_explore_one_2e`／`_single` 換掉 `game.odds`）與 `outing_plan`、`map_mostly` 照搬原本寫法的 `ctx._outing_on()`；第 11 批的 `verbs()` 與 `outing_note` 直接叫 `explore_actions.outing_on`（沒有測試換掉它，手冊第十五節）；`explore_one.draw`（測試 12 處換掉它）、`team.fight` 一律寫模組屬性；這一處今天選錯過做法沒問有所感包的查詢服務 `ctx._sense_missed(loc)`（全部拆包第 24 批：原本 import `sensing`，有所感成包之後是包 import 包；Game 上那一行照舊叫 `sensing.missed_today` 這個模組屬性，`test_explore_one_2f`、`test_explore_package` 換掉它照樣換到）。

**全部拆包第 11 批（核心收接縫，計畫 `docs/superpowers/plans/2026-11-01-核心收接縫.md`）換成接縫掛鉤的**：act 子動詞 `verbs()`（`Verb("explore", …)`，都先問 `outing_on`）——`_everyday_options` 探索那一格（只剩那一顆，問 `enabled`）、`_act` 最前面的出門一趟、`action_notes` 底下那一行（`explore_actions.outing_note`，經 `ctx._outing_plan`）、`_action_title`（「出門一趟・某地」）；`_outing_option`、`_explore_one` 兩個委派沒人叫了，拿掉（`Game` 上還留 16 個）。

**舊探索的底（全部拆包第 18 批）**：`explore_base.py` 的本體叫 `Game` 上被測試換掉的名字一律經 `ctx`——`_explore_weights`、`_explore_can`、`_legend_find`、`_wild_foes`（`scripts/same_behavior.py`、`test_treasures`、`test_explain` 在 `Game` 上換掉它們，直接叫模組函式就換不到）；`_explore_outcome`、`_here_squads` 沒人換過，包內直接叫。`Game._practice_tier`、`_wild_foes` 是查詢服務（引導包、輿圖地點詳情問）。`tianxia/training.py` 的分級（`tier_of`、`TIER_WORDS`、`PLACE_LINE`、`is_town`、`PRACTICE`）不進這一包，登記在共用規則層（`registry.SHARED`）。這一批搬進來的程式碰的 `PlayerState` 欄位：`legend_items`（破境丹：修練包用，這一包只加一、不讀）、`explore_seq`（上面已認領）、`sense_misses`（有所感包的）、`faction`（核心）——不新增認領。

**還留在原位的接縫（不是核心的接縫）**：`_act` 裡關著時的舊探索（扣體力、晉升奇遇、序章的舊探索都在那裡）、輿圖（第 49 批成包：`map_base`、`map_state` 叫 `map_mostly` 那兩對在包裡經 ctx 叫，邊界清單拿掉）、探索包回答有所感包的查詢服務 `ctx._rare_boost()`（Game 上一行叫 `outing_rules.rare_boost`：擲特殊頓悟乘它；全部拆包第 24 批，原本 `Game._sense` 直接讀）；換季那一下題壁墨的字照帶（PR #117）原本寫在核心 `sqlite_world.next_season`（PR #117 原本叫 `outing.carry`，可是核心不准 import 包、那時世界那一層的換季沒有掛鉤，合 develop 時把那兩行寫回核心），全部拆包第 25 批開了世界層掛鉤之後交回這一包（世界層 `next` 的 `inscriptions` 那一格，見「認領的欄位」）；收尾的掉落（回體丹 `explore_actions.pill_find`、殘譜 `explore_base.scrap_find`〔表上留 `_scrap_find` 給測試〕、破境丹 `_legend_find`；第二輪第 99 批）照原本的順序在包裡經 `ctx` 叫，接著打探懸賞與玉璽碎片照第 26 批的寫法發事件（`explore_actions.py` 291 `ctx.publish("outing", loc.id)`，核心 `engine._BUS_CORE` 代叫 `bounties.on_explore`，撿碎片那一格第 27 批起由玉璽包登記〔`features/seal/actions.seal_find`〕；見下面「事件的發布點」）；`server` 的 `/api/do/outing`、`outing_say`（鎖外審字）、`outing_tale`（鎖外三段式）、`outing_erase`、`/api/main` 的 `outing` 與 `mostly`、輿圖的 mostly；`bot.py` 的 `outing_segments`、`outing_say`；`bot_policy.take_turn` 那兩段（停著的那一趟先接著走、挑到探索就挑段數出發；分數第 60 批搬進 `bots.py`）；`howto`、`mapdata`（`explore_rules`，舊稱 `explore_one`）；網頁一行沒動。`tests/core/boundary_tables.py` 的 `GAME_DELEGATE_CALLERS`（`GAME_DIRECT` 原本那一筆 `_sense` 第 24 批換成查詢服務 `_rare_boost`、拿掉）（探索第 11 批之前 9 對，換掉 7 對之後剩輿圖的兩對，第 49 批輿圖成包拿掉，現在 0 對）逐條寫理由。

**改這一包時 `test_for` 挑不到、要另外跑的**（混在別人檔裡的測試，這一輪不拆，批次表第二節）：改包的檔只挑這一包的 `tests/` 與核心契約，下面這幾個蓋著搬過來的程式卻不在包裡——
- 探索事件池（`content/events/explore_*.json`）的獎勵上限：`tests/core/test_event_reward_caps.py`（只寫 `explore_` 前綴，照檔名挑不到；搬進包之前就是這樣）。
- 屬性五段與探索一顆的互動：`tianxia/features/cultivation/tests/test_stat_milestones_engine.py`（整檔 slow）；走一趟、探索一顆的開關與表：`tests/core/test_jianfa_switch.py`（整檔 slow）；一條線的開頭、特殊頓悟的倍數：`tianxia/features/story/tests/test_storyline.py`、`tianxia/features/story/tests/test_story_wangyue.py`（整檔 slow）；週解鎖的四格小字：`tests/figures/test_week_unlock.py`；真實內容：`tests/season/test_real_content.py`。
- 練功分級與新手目標：`tests/acts/test_training.py`（8 條，分級加新手目標，新手目標歸引導包）；野怪與練功點：`tests/acts/test_practice_spots.py`（1 條，整檔是出陣的練功點）；舊探索的比重與說明那一行：`tianxia/features/guide/tests/test_explain.py`、`tianxia/features/guide/tests/test_explain2.py`、`tianxia/features/gear/tests/test_treasures.py`（破境丹門檻、`_explore_weights` 帶寶物）、`tests/figures/test_day_scale.py`、`tests/map/test_atlas.py`；`tianxia/features/bout/tests/test_duel.py`（頭目戰換掉 `_explore_weights`）。
- 自家領地多給一個（`home_gather`，第 13 批搬進來）：`tests/acts/test_conquest_rules.py`（`test_gather_bonus_only_at_home`；包裡的 `test_explore_package.py` 只驗換得掉，不執行本體）。
- 一起跑：`scripts/test_for.py --base <分支> <改的包檔> tests/acts/test_conquest_rules.py tianxia/features/explore/tests/test_drill_gates_engine.py tianxia/features/cultivation/tests/test_stat_milestones_engine.py tests/core/test_jianfa_switch.py tianxia/features/story/tests/test_storyline.py tianxia/features/story/tests/test_story_wangyue.py tests/figures/test_week_unlock.py tests/acts/test_training.py tests/acts/test_practice_spots.py tianxia/features/guide/tests/test_explain.py tianxia/features/guide/tests/test_explain2.py tianxia/features/gear/tests/test_treasures.py tests/figures/test_day_scale.py tests/map/test_atlas.py tianxia/features/bout/tests/test_duel.py`（直接給的測試檔連 slow 一起跑）；要不要讓 `test_for` 把混合檔算進包，交 PM 定（出陣包第 1 批同一題）。
- `test_outing.py` 只有幾條超過一秒的標 slow：改走一趟的引擎時帶 `--slow` 才跑得到那幾條。

**import**：包只 import 核心、共用層、自己這一包（第二輪第 102 批硬規矩，手冊 3.11，寫註也放行不了），沒有過渡 import。找素材的小工具 `find_rng`、`one_of`、`gather_finds` 在 `explore_rules.py`，`_home_gather` 本體在 `explore_actions.home_gather`（`Game._home_gather` 掛在 `game_api.py` 的表）；留言的禁字 `BANNED_WORDS` 在核心 `naming.py`；頭目戰此刻遇得上的頭目問查詢服務 `ctx._boss_ready()`。

**事件的發布點**（全部拆包第 26 批「事件機制」；順序在核心 `core/features.py` 的 `BUS_ORDER`）：`explore_actions.outing_fight` 遭遇打贏（不是城裡）發 `win`（懸賞討伐）、`explore_actions.explore_one` 收尾發 `outing`（懸賞打探→撿玉璽碎片）、`explore_base.explore` 舊探索（序章外）發 `explore`（懸賞打探）；位置照原本直接叫懸賞與 `ctx._seal_find` 的那一行，回話照舊接回 `done`、`extras`、`scouted`。這一包不再直接叫 `bounties.on_*`、`ctx._seal_find`（懸賞那幾格第 45 批由懸賞榜包登記；撿碎片那一格第 27 批起玉璽包登記）。改這幾行時連 `tianxia/features/bounties/tests/test_bounties.py`、`tests/acts/test_conquest_rules.py` 一起跑。

**行狀記一筆讀核心**（全部拆包第 29 批之二）：`from tianxia.core import annal_base as annals`（核心本體）。

`howto.py`（全部拆包第 59 批「引導二」）：玩法說明自己那一節（探索那一行與說明頁探索那一條），順序在核心 `HOWTO_ORDER`，掛鉤見新手引導包的 README。

**第 59 批**：`howto` 改讀包裡那一份。行動列底下舊探索那一行（`Game.action_notes` 原位）併進這一包的 `Verb.note`：`outing_note` 關著探索一顆時不再回 `None`，寫舊探索那一行（`ctx._explore_weights`、`explore_actions.insight_blocked`、`rules.day_turn`；engine 那一段只剩問 `act_note`）。

## 畫面與狀態列（全部拆包第 66 批）

- 狀態列與江湖畫面的格 `status_slots()`（順序在核心的 `STATUS_ORDER`；不問 `enabled`）：`main` 表 `outing`、`mostly`。
- 寄放的旗標：`_outing_busy`、`_loot_scale`、`_drop_scale`、`_gate_scale`、`_outing_close`、`_beat`、`_outing_upset` 由這一包的 `scratch()` 宣告（第二輪第 92 批，不進存檔）。
- 畫面：`web/outing.js`（走一趟）、`web/explore.js`（`gatherSay` 與 `GATHER_SAY_WAIT` 第 104 批從 `app.js` 搬來；`gatherWheel`，全部拆包第 67 批從 `main.js` 切出來，沒有網頁測試執行，靠 `facade` 軌比字與實機）、`web/explore.css`（全部拆包第 67 批從 `style.css` 切出來）。

**動作表**（全部拆包第 68 批；原本寫在 `server.py`）：`routes.py` 的 `main_actions`：`outing`；`admin_tools`：`outing_erase`。留言（`outing_say`）與遊記（`outing_tale`）是鎖外三段式，第 69 批也搬進來（見下一段）。 殼的 `MAIN_ACTION_ORDER`、`MENXIA_ACTION_ORDER` 寫死表的先後（`action_table`；少一個開機就丟例外），暫停中照做的名單 `PAUSE_OK_ACTIONS` 留在殼。`scripts/same_behavior.py` 的 `switchboard` 一軌逐字記包裡的函式收到什麼。`Game` 的委派一個沒拿（假人、測試還在叫）。

**鎖外工作**（全部拆包第 69 批；原本寫在 `server.py`，計畫 `docs/superpowers/plans/2026-11-06-伺服器分包-第69批.md`）：`routes.py` 的 `outing_say`（自己寫的那一句經 `shell.screen_text` 先在鎖外審）、`outing_tale`（`/api/do/outing_*`，`outlock` 掛鉤）。A、C 段照舊經 `Game` 的委派（假人走同一批、測試換 `Game.xxx` 打得到），模型呼叫絕不進鎖；殼的東西一律 `shell.<名字>` 當下讀，函式名不改（`tests/server/test_server.py` 的 `_users_in_server` 掃各包 `routes.py` 認這些名字，參數要叫 `shell`、不要先存成變數）；開執行緒寫 `shell.threading.Thread`、`shell.traceback`，不在包裡 `import threading`（`zhuan` 軌換的是殼上那個）。另外要跑的（`test_for` 挑不到）：`tests/server/test_outlock.py`。

## 第 61 批搬進來的測試（混合測試檔歸位）

整檔搬進 `tests/`（只搬位置、不改斷言；模組層標 `whole_content`，內容照舊是整份）：`test_drill_gates_engine.py`（原 `tests/battle/`）。

這些檔改這一包時 `test_for` 挑得到（整檔 slow 的要加 `--slow` 或直接給檔名）；上面寫「另外要跑」而路徑在這一包 `tests/` 底下的不用另外跑。上面寫 `tests/core/test_engine.py`、`tests/server/test_server.py`、`tests/web/test_jianghu_page_web.py` 找不到的那一條，條名不變，搬到各包的 `test_<包>_facade.py`、`test_<包>_shell.py`、`test_<包>_page_web.py` 了。

**第二輪 E 波補註**（上面對不上的以這裡為準）：
- `bots.py`：`ACT_SCORES`、`NEED_MATERIAL_SCORE`、`OUTING_SCORE`（第 89 批）、`outing_segments`、`outing_say`、`OUTING_WEIGHTS`、`OUTING_SAY_CHANCE`（第 101 批）搬進這裡，舊名 re-export；`_crippled`、`_bounty_here`、`BOUNTY_SCORE`、`PRACTICE_SCORE` 走共用層 `bot_base`。
- 另外要跑 `tests/core/test_contract_core.py`（`ACT_SCORES`）。另外要跑的：改這一包的 `bots.py` 時 `test_for` 挑不到 `tests/bots/test_bot.py`、`test_bot_policy.py`、`test_bot_runner.py`。
