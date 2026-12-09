# 人物情誼（`tianxia/features/companions/`）

跟歷史人物打交道的事：招募同伴與名下（歷史武將同行）、人物心意（勸他做什麼）、託付與勸降、來信與委託、人物頁。全部拆包第 19 批（人物情誼一）搬進來；第 20 批（人物情誼二）搬進人物對話與 NPC 智能 2.0（`companion_agent`、`parley`，`talk:`、`parley:`）；交友求見是第 21 批。

- 導覽：`docs/guide/大勢人物與賽季.md` 的「人物情誼（功能包 `tianxia/features/companions/`）」那一節，規則在同一份的「人物心意與託付」「人物活起來」。
- 設計稿：沒有版本號——減法季整合設計 5.4、5.5、5.9（主機側計畫 Task 6-1、6-2：心意與託付，企劃者 2026-10-24）；大勢人物擴充第二批「人與人」第五節（書信，https://claude.ai/code/artifact/03df3760-b4bd-417c-935f-96dda0f500c2）；歷史武將同行 `docs/superpowers/specs/2026-10-18-歷史武將同行-design.md`。
- 計畫：`docs/superpowers/plans/2026-11-04-人物情誼包-第1批.md`、`2026-11-04-人物情誼包-第2批.md`。
- 設計稿（第 20 批；沒有版本號）：NPC 智能 2.0 設計稿 https://claude.ai/artifact/KtRz62jWShogpaXEzv2sbt（Joy 2026-10-23「先做看看」）；人物記得上次談了什麼（Joy 2026-10-23）；交友重做（Joy 10/6）。

## 裡面有什麼

- `actions.py`：原本 `Game` 上的 29 個方法（名字去掉前導底線），加上原位搬來的 `recruit_options`（選單招募那一段）、`deliver_mail`（同步書信那一格）、`errand_ask`（勸降只叫出輸入框）、`errand_title`（`choose` 掛鉤的標題）。
- `talk_actions.py`（第 20 批）：原本 `Game` 上人物對話的 9 個方法——對話的 A 段 `dialogue_request`、C 段重驗 `checked_prepared`、開口 `open_dialogue`、一輪 `talk`、帶路的路上說一句 `road_say`、「自己說」最多幾個字 `say_max`、談話畫面的「上回」`last_talk_line`、一輪寫進行狀 `annal_talk`、模型叫不動 `dialogue_unavailable`——加上原位搬來的 `talk_options`（`_everyday_options` 裡跟人物談著的整個選單），與對話框 `talk_view`（正在跟誰說話；主幹合回 D 段從 `Game` 搬來，陣營的名字走共用層 `figures.side_name`）。
- `parley_actions.py`（第 20 批）：原本 `Game` 上 NPC 智能 2.0 的 19 個方法（名字去掉前導的 `_parley_`）——兩份清單與提示 `lists`、`prompt`、C 段驗並擲骰 `decide`、他答應的事真的去做 `do`、先做後付 `owe`、接不接條件與還債 `answer`、`pay`、他主動開口求你 `plea_*`、出陣前商量打法 `plan_*`、帶路的路上 `road_option`、並肩出陣 `backing_here`——加上 `forsake_all`（叛投之後欠著的都算食言）。
- `companion_agent.py`、`parley.py`（第 20 批）：人物對話的模型三段式（組單子 `build_request`、請模型 `prepare_turn`、套用 `start_dialogue`／`continue_dialogue`／`say_dialogue`）與 NPC 智能 2.0 的純規則。`companion_agent.prepared_turn`（採用鎖外生成的結果）是原本 `Game._prepared_turn`。好感度 tag 表 `AFFINITY_TAG_DELTAS`、`DIALOGUE_TAGS` 在核心 `models.py`（核心的 `content.py` 驗內容要讀）。
- `bots.py`（第 20 批）：假人看到 `talk:`、`parley:` 的選項怎麼按（原本 `bot_policy.score` 的 talk 那一段）——只按「告辭」。第 60 批：`act:recruit:<人物>` 假人不招（`Verb.tail_bot` 回 None、`tail_bot_skip`；`act:recruit` 不寫，照舊 `ACT_SCORES` 的 0.0）；`bot_always` 加 `talk:clue:`、`talk:opp:`，`Feature.bot_idle` 比相等 `TEXT_TALKS`（都原本在 `bot.pick`）。
- `stances.py`（行動那一半：跟人物說話記一筆、人物頁、行狀、假人挑心意）、`errands.py`、`letters.py`：原本都在 `tianxia/` 最外層（`monkeypatch.setattr(letters, "write", …)` 換的是這一份）。
- **心意的世界那一半在共用規則層 `tianxia/stance_world.py`**（這一週的計數、誰照哪一個做事、門檻、換手、每週歸零）：核心的 `rules`、`world`、事件檢定與共用層 `figures`、`events` 讀它；`stances.py` re-export 同一批。
- `bond.py`（交情線丙，Joy 2026-12-09）：你們之間——人物記得你替他做過、失約過的事（`PlayerState.bond_notes`，QUIET，每筆記著季數、在 `carried`；上一季那一句 `bond.past` 現算）；記的地方是 `errands.lapse`／`decline`、`actions.errand_reward`／`errand_persuade`、`parley_actions.do`，與同步時 `bond.catch_up`（盤算、挑戰打贏）；讀的地方是對話提示（`companion_agent.build_system_prompt`）、`/api/talk_log` 的 `bond`。大事託付（交情線甲）在 `errands.py` 的 `beat_pool`、`lend`；盤算的託付（`content/itineraries.json` 的 `contest.errands`）`plan_errands`、`_plan_lend`，驗證 `checks.check_plan_errands`（`check_content`）。開關 `Config.jianfa.bond`；測試 `tests/test_bond.py`。
- `talk_log.py`（主幹合回 D 段從 `tianxia/talk_log.py` 整檔搬來，程式一字不改）：往來紀錄的小檔 `<db>-talk.sqlite`（兩季以前搬去 `<db>-talk-archive.sqlite`，不進角色存檔）與動作前後比出多談的幾輪（`snapshot`、`affinity_before`、`new_lines`）。
- `routes.py`：`/api/figure`（原本在 `server.py`）、`/api/talk_log`（主幹合回 D 段；只讀，不拿行動鎖）、動作表與鎖外工作（見最後兩段）。
- 掛鉤：`enabled` 一直是 True（招募 `Config.companions`、書信 `Config.figure_life.letters`、心意與託付 `Config.jianfa`、NPC 智能 2.0 `Config.parley` 各有自己的開關，包本身沒有總開關）；`prefix = ("errand", "talk", "parley")`；`choose`（`errand:` 那幾顆，加上 `talk:`、`parley:road`，見下）；`bot_pick`（`talk:`、`parley:`）；`routes`；`bot_always`（`errand:`：整季機器人不收託付，原本寫在 `bot.pick` 的清單）；`player_fields`；叛投那一刻的格 `defection()`（`after` 位置的 `parley`：`parley_actions.forsake_all`，欠著的都算食言；全部拆包第 32 批）。
- 「你這一步」的格 `steps()`（全部拆包第 36 批；順序在核心的 `STEP_ORDER`，排最前面）：`errand`（身上還在辦的人物託付，`errands.step_items`；原本 `weekcard._steps` 第一行直接叫）。自己帶好 `id` 與 `target`、不掛 `_ref`，所以沒有 `ref`、`place`；託付關著（`errands.on`）回空的，不問 `enabled`。懸賞列裡的委託（書信附的、求援）是懸賞榜包那一格（`commission`，第 45 批換主人），不在這一包。釘住這一格的測試是這一包的 `tests/test_errands_weekcard.py`。
- **`bots.py` 只管 `talk:`、`parley:`**：`bot_policy.score` 沒有 `errand:` 那一段（`take_turn` 打分數之前就濾掉，那一行留著）；假人直接記一筆心意走 `Game.voice_stance`（`bot_policy.voice_stance` 叫，不是選項）；假人不跟人物閒聊、不求事，萬一停在對話裡只按「告辭」（`take_turn` 也會先 `choose("talk:leave")`）。

## 認領的欄位（手冊 3.5：留在原地）

- `player_fields`：`stance_notes`、`errands`、`bond_notes`（交情線；換季照帶）、`letters`、`letter_day`、`letter_seq`、`cheers`（換季全部跟著新角色重來）；第 20 批補認領：對話的 `pending_companion`、`dialogue_history`、`used_dialogue_options`、`last_offered_dialogue`、`turns_since_consolidation`、`talk_memos`、`talk_prev`，與 NPC 智能 2.0 的 `parley_days`、`parley_terms`、`parley_owed`、`parley_backing`、`parley_debts`、`parley_records`、`parley_escort`、`parley_road_leg`（都是這一季的，換季重來）。`carried`（換季照帶，`Game._reset_player_for_new_season`）是 `dialogue_history`、`used_dialogue_options`、`turns_since_consolidation`、`bond_notes`；`history_start` 是從 `dialogue_history` 的長度算的，不另認領。`talks_today`、`picking_audience` 留給第 21 批（交友求見）。`parted_done`（同伴回江湖的減半記號）第 7 批決戰包認領了，寫它的 `settle_partings` 還在決戰包，照留。
- 季上的：`WorldState.stance_counts`、`stance_active`、`stance_week`（世界那一半讀寫，`stance_world`）；全服名下：`CompanionProgress`（共用規則層 `roster`）。
- 內容：這一包的 `content/events/stances.json`（`content` 宣告；`content.py` 照它到這一包的 `content/` 載）；人物表上的 `stances`、`errands` 在 `content/figures.json`、驗證在 `content.py`（核心，這一批不動）。
- 動身被擋（`atlas.travel_block`）：第 56 批選單收接縫起這一包登記 `MENU_ORDER["block"]` 自己那一格，讀 `pending_companion` 的只剩包裡；字與先後一字不動（`atlas` 不再讀）。

## 委派與留在原位的接縫

`Game` 上的名字掛在 `game_api.py` 的表（第 32 批拿掉 `_parley_forsake`：叛投改接核心的叛投掛鉤；第 66 批拿掉 `talk_view`、`errands_view`：`/api/main` 改走 `status_slots`）：第 19 批 27 個（`_stance_before`、`_stance_credit` 兩個第 20 批拿掉了，只有搬走的 `_talk`、`_road_say` 在叫，現在包裡互相叫）加第 20 批 14 個——server 與測試在叫的 `dialogue_request`、`say_max`、`_checked_prepared`、`_parley_lists`、`_parley_prompt`、`_parley_options`、`_annal_talk`（`test_annals` 直接叫）；核心原位叫的 `_open_dialogue`（交友與求見開口，第 21 批）、`affinity_text`（談話那張人物卡，測試直接叫；場景文字與人像第二輪第 91 批改登記 `SCENE_ORDER` 的 `own/talk`、`art/talk`，本體 `talk_actions.talk_scene`、`talk_art`）、`_parley_road_option`（路上的選單）、`_talk_options`（跟人物談著的整個選單）；出陣包經 `ctx` 問的 `_parley_backing_here`。其餘 16 個（`_dialogue_unavailable`、`_parley_finish`、`_parley_decide`……與 `_prepared_turn`）只有包裡叫，沒有委派；`add_to_team`、`remove_from_team`、`release_companion` 帶 `@_not_while_preparing`；`_errand_act`、`_errand_reward`、`_errand_persuade` 只有包裡叫，沒有委派。`SELF_IN_TEAM`、`FOLLOWER_IN_TEAM` 這兩格是字（第 98 批，邊界名單 `GAME_TABLE_TEXTS`；`test_ranks` 讀）；`_persuade_said`、`_talk_turn`、`_talk_said`、`_parley_decision` 由這一包的 `scratch()` 宣告（第二輪第 92 批，不再是 `Game` 的類別屬性；`_talk_turn`、`_talk_said` 仍由 `Game.choose` 寫）。`talk_actions.overhear`（第 99 批從 `Game` 搬來，人物原字原句引出口訣；表上留 `_overhear` 給測試）。

往來紀錄留在殼的：`TALK_LOG`、`talk_store`、`_log_talk` 與 `server.act` 動作前後那兩行（認了留殼，架構收尾第 105 批）。括號的理由只解釋 act 前後那兩行：鎖外包裝，`after_action` 拿不到動作前的那一份，接不了掛鉤；`_log_talk` 的本體搬得動，不急。殼 import 這一包的 `talk_log`；路由一律當下讀 `shell._game`、`shell.talk_store`、`shell.name_key`、`shell.figure_face`（測試換掉的看得到）。

核心原位碰這一包的都沒有第 11 批的掛鉤，改叫委派、記進邊界測試的 `GAME_DELEGATE_CALLERS`，**沒有新增 `GAME_DIRECT`**：

- 選單（`_everyday_options` × `_recruit_options`、`_errand_options`、`_talk_options`、`_parley_road_option`）：選項的順序算行為，`options` 掛鉤在體力玩法之後、`menu` 掛鉤要照包排（總表第 55～57 批）。
- 同步（第 55 批起是 `sync.deliver` 的 `stances`、`mail` 兩格，委派拿掉）：紀錄與行狀的先後算行為，`deliver_notices`、`on_sync` 位置不對。欠人物的事過了期限（`parley.lapse`）第 20 批併進 `deliver_mail`（第 19 批是 `sync` 先叫、把句子傳進去）。
- `act:recruit`、`act:recruit:<id>`：第 57 批接進 `Verb`（同一個 `Verb` 的 `run`、`title` 與 `tail_run`、`tail_title`；`_action_title` 的招募那一格跟著搬）。FB-363（兩個分頁搶人，回 `Refused`）第二輪第 92 批改登記 `MENU_ORDER["stale"]` 的 `recruit` 格（`actions.stale_cell`）。
- `choose` 前段：勸降只叫出輸入框第 57 批換成 `MENU_ORDER["quick"]` 的 `errand` 那一格（委派 `_errand_ask` 拿掉）；進鎖後重驗（`_checked_prepared`）、「自己說」的字數（`say_max`）仍在 `choose` 前段（`talk:`、`parley:road` 之外的 `act:`、`call:` 也要驗）。**`talk:`、`parley:road` 按下去第 20 批審查接上了 `choose` 掛鉤**：驗過的 `prepared` 與那句話經 `ctx._talk_turn`、`ctx._talk_said` 寄放（同勸降的 `_persuade_said`），標題（「交談・某人」「同行・某人」）在動作之前拿；`Game._talk`、`_road_say` 兩個委派跟著拿掉。
- 交友與求見開口（`_socialize`、`_precise_socialize`、`_call` × `_open_dialogue`）：交友求見第 21 批搬進 `socialize` 包，那一包經 `ctx._open_dialogue` 問，核心原位不再叫它。
- 叛投之後的食言：全部拆包第 32 批接上核心的叛投掛鉤（`DEFECT_ORDER` 的 `after` 位置，排在同伴回江湖 `leave_behind` 之後；回話的先後算行為），不再是這裡的接縫。場景文字與人像：登記 `own/talk`、`art/talk`，位置在 `SCENE_ORDER`（第二輪第 91 批）。

假人殼、殼與腳本讀這一包：`bot_policy`（`stances.bot_pick`）、`server`（`companion_agent`〔鎖外三段式的 `prepare_turn`、`PreparedTurn`〕；`letters` 那一行 import 沒人讀，留著是載入先後；鎖外重寫信、勸降、對話的三段式第 69 批搬進這一包的 `routes.py`，`server` 留一行包裝）、`scripts/try_*.py`、`scripts/figure_ask_trial.py`。`server` 的 `main_view`、`MAIN_ACTIONS`（`letter_read`、`letter_decline`）、`MENXIA_ACTIONS`（`join`、`leave`、`release`）照舊叫 `Game` 委派（總表第 66、68 批）。出陣包的 `act:train` 並肩出陣那一句（`BACKED_LINE`、`PLAN_MISS`）搬進核心 `services`，出陣包不再 import `parley`。手機通知包的送信日經服務 `ctx.mail_day_at` 問（第二輪第 102 批）。

## import 的規矩（手冊 3.11）

- 包只 import 核心、共用層、自己這一包（第二輪第 102 批硬規矩，手冊 3.11，寫註也放行不了），沒有過渡 import。
- 第 45 批合完重印 **1 處**：`companion_agent.py` → `seal_acts`；`letters.py`、`parley.py` 讀懸賞榜改讀核心 `core/bounty_base`。懸賞榜包寫的那一半（道謝信、守約、兌現）經 `Game` 上 5 個名字（`game_api.py` 的表）問這一包（`_letter_thank`、`_parley_settle_task`、`_parley_keep`、`_parley_owed_line`、`_parley_ask_label`，PM 認定乙案）；`letters.view` 沒有 ctx，書信卡的賞叫 `bounty_base.commission_line`。
- 第 50 批合完重印 **3 處**：`companion_agent.py` → `seal_acts`、`letters.py` → `bounties`、`parley.py` → `bounties`（原本 `atlas`、`bounties`、`figure_life`、`figures` 同一行，拆成兩行）；`errands.py`、`letters.py` 函式裡、`parley_actions.py` 讀的 `atlas` 第 50 批收進共用規則層，改註。
- 第 45、51 批都合完重印 **0 處**：`letters.py`、`parley.py` 讀懸賞榜改讀核心 `core/bounty_base`（第 45 批）；`companion_agent.py` 讀的 `seal_acts` 留原名收進共用規則層（第 51 批），改註。
- **`letters._feast_letter` 問 `figure_life.feast_invites`**：書信不能 import 宴客包（包 import 包）；第 40 批 `figure_life` 收進共用規則層，`feast_invites` 改讀核心的 `core/feast_base`（宴客包 re-export 同一批），設宴改成世界層 `life` 那一格（宴客包登記），`figure_life` 不再 import 宴客包。
- `figure_life.spread` 記道賀走核心 `services.note_cheer`（`letters.note_cheer` 是同一個函式）；`_settle_partings` 是決戰包的查詢服務（服務清單二）。
- 服務清單（`tianxia/core/services_list.md`）這一包加的：一、共用 `_deed_points`、`_apply`、`note_cheer`、`CHEERS_KEEP`（第 19 批）、`SAY_OPTION`、`PLAN_OPTION`、`ROAD_SAY`、`TEXT_TALKS`、`SAY_MAX`、`say_text`、`BACKED_LINE`、`PLAN_MISS`（第 20 批，原本在 `engine.py`、`parley.py`）；二、查詢 `_settle_partings`、`_recruit_target`、`_recruitable_here`、`_parley_backing_here`；三、過渡 `_can_meet`、`_socialize_figure`、`_count_talk`（交友求見第 21 批）、`_depart`（移動）；四、寄放 `_persuade_said`、`_talk_turn`、`_talk_said`、`_parley_decision`（這一包的 `scratch()` 宣告）。

## 測試

- 這一包的（第 19 批整檔搬進來，審查修正加 6 條；第 20 批再搬 109 條、加 `test_talk_bots` 15 條，共 269 條，全部不是 slow，`-n 4` 約 12 秒）：`tests/test_companions.py`（17：十五位、招募、放走、叛投帶不走）、`test_recruit_gate.py`（5：情誼門檻）、`test_errands.py`（15）、`test_errands_fix6.py`（16）、`test_errands_weekcard.py`（4）、`test_stances.py`（21）、`test_stances_bots.py`（5）、`test_stances_fix6.py`（9）、`test_stances_server.py`（7，連 `/api/figure` 與勸降三段式）、`test_stances_tie.py`（17）、`test_relations_letters.py`（24：書信與委託）、`test_companions_smoke.py`（1）；第 20 批：`test_companion_agent.py`（45：對話的組單子、好感度查表、記憶整理、本命武學）、`test_parley.py`（22：NPC 智能 2.0 的清單、擲骰、條件、食言）、`test_parley_schema.py`（13：送出去的 schema 與必填欄位）、`test_parley_two.py`（18：他主動開口、先做後付、帶路、商量打法）、`test_talk_memo.py`（11：「上回」）、`test_talk_bots.py`（15：假人只按告辭，新寫的）。`tests/kit/stances_kit.py` 留在 kit。
- **`test_for` 挑不到的、另外要跑的**（這一輪不搬、不拆）：
  - 動作表（書信小卡、名冊）：`tests/server/test_action_tables.py`（主人與先後）。
  - 改世界那一半（`tianxia/stance_world.py`）：共用規則層只挑自己檔名的測試＋煙霧＋邊界（總表第六節第 5 條），沒有 `test_stance_world`——連這一包一起跑。
  - 改 `talk_view`：`tests/web/test_revamp_web.py`（對話框，`test_for` 挑不到）。
  - 網頁：`test_errands_web.py`（4，1 條 slow）、`test_parley_web.py`（2，都不 slow）第 61 批搬進這一包（第 230 批起網頁測試不再整檔 slow，單條超過 0.5 秒的才標；`test_for` 不含 slow，那一條要跑加 `--slow` 或直接給檔名）；還在別處的：`tianxia/features/guide/tests/test_opening_web.py`、`tests/web/test_hero_mates_web.py`（`from test_companions import _player`）、`tests/web/test_say_web.py`（2，都不 slow）。
  - 混著別的功能的：`tests/core/test_engine.py`（名下、對話的 A 段與重驗）、`tests/battle/test_ranks.py`（部下那一句）、`tianxia/features/battle/tests/test_companions_battle.py`（第 7 批，同伴隨你出陣）、`tests/server/test_server.py`（換掉 `Game.roster_lines`、`remove_from_team`；對話與「自己說」的三段式、預算）、`tianxia/features/notify/tests/test_web_push.py`（09:00 來信）、`tests/season/test_real_content.py`（`_recruit_targets`）、`tests/figures/test_figure_life.py`、`test_figure_life_batch3.py`（道賀、邀宴）、`tests/core/test_jianfa_switch.py`、`tests/bots/test_zh.py`、`tests/bots/test_bot_policy.py`（假人在對話裡）、`tests/core/test_precise_actions.py`、`test_choose_refusal.py`、`test_renown_affinity.py`（情誼起步用 `CompanionTurn`）、`tianxia/features/military/tests/test_foreshadow.py`、`test_opportunities.py`、`test_opportunities_two.py`（對話裡的伏筆片段、機緣話題）、`tests/arts/test_signature_arts.py`、`test_in_lock_model_timeout.py`、`tianxia/features/seal/tests/test_seal_acts.py`、`tests/figures/test_day_scale.py`、宴客包 `test_feast.py`、引導包 `test_opening.py`、商城包 `test_deep_no_cap.py`；第 20 批審查補列：`tianxia/features/zhuan/tests/test_annals.py`（直接叫 `game._annal_talk`，第一次 `test_for` 就紅在這個）、`tianxia/features/guide/tests/test_explain.py`（換 `companion_agent._generate`、`talk:0`、`talk:leave`）、`tests/bots/test_ollama_client.py`（`CompanionTurn`、`generate_turn`、`DialogueUnavailable`）、`tests/battle/test_one_art.py`（`build_system_prompt`）、`tests/core/test_scene_art.py`（談話畫面、`affinity_text`）、`tianxia/features/military/tests/test_real_foreshadows.py`（談著的選單上的伏筆）。
  - 改這一包時連它們一起跑：`python scripts/test_for.py --base HEAD tianxia/features/companions/actions.py tianxia/stance_world.py tianxia/features/companions/tests/test_errands_web.py tianxia/features/guide/tests/test_opening_web.py tests/web/test_hero_mates_web.py tianxia/features/companions/tests/test_parley_web.py tests/web/test_say_web.py tests/core/test_engine.py tests/battle/test_ranks.py tianxia/features/battle/tests/test_companions_battle.py tests/server/test_server.py tianxia/features/notify/tests/test_web_push.py tests/season/test_real_content.py tests/figures/test_figure_life.py tests/figures/test_figure_life_batch3.py tests/core/test_jianfa_switch.py tests/bots/test_zh.py tests/bots/test_bot_policy.py tests/core/test_precise_actions.py tests/core/test_choose_refusal.py tests/core/test_renown_affinity.py tianxia/features/military/tests/test_foreshadow.py tianxia/features/military/tests/test_opportunities.py tianxia/features/military/tests/test_opportunities_two.py tests/arts/test_signature_arts.py tests/arts/test_in_lock_model_timeout.py tianxia/features/seal/tests/test_seal_acts.py tests/figures/test_day_scale.py tianxia/features/feast/tests/test_feast.py tianxia/features/guide/tests/test_opening.py tianxia/features/mall/tests/test_deep_no_cap.py tianxia/features/zhuan/tests/test_annals.py tianxia/features/guide/tests/test_explain.py tests/bots/test_ollama_client.py tests/battle/test_one_art.py tests/core/test_scene_art.py tianxia/features/military/tests/test_real_foreshadows.py`。
- 前後一字不變：`scripts/same_behavior.py` 的 `companions`（第 19 批）與 `talk`（第 20 批：人物對話二）兩軌（`--tracks companions,talk`）；對話框是 `here` 軌（主幹合回 D 段）。
- **往來紀錄不在 `same_behavior` 裡**（小檔只清不比）：`test_talk_log.py`（3，主幹合回 D 段整檔從 `tests/server/` 搬來，只改找路由那一行與文件字串）；搬的那一次用 `docs/superpowers/pm-workflows/tools/talk_log_http.py` 兩台真伺服器比過（計畫 `2026-11-06-develop合回-D.md` 第九節）。
- **只有 `companions` 一軌抓得到、pytest 守不到的**（第 19 批審查的突變；這一軌只比 base 對 head，合併之後不再守，改這幾處要自己驗）：`stance_annals` 的 `time`（行狀記門檻那一刻）、`persuade` 把分數夾在 0～100、`recruit_one` 的 `ctx._settle_partings()`（按招募那一下結清回江湖的記號）、`decline_letter` 寫江湖紀錄。暫停那兩支（`persuade_request`、`voice_stance` 的 `paused_at`）連這一軌也走不到。
- **`morning_mail` 的季數檢查從伺服器那條路走不到**：看守進鎖就換了季（`server._locked` → `_reload` → `_reconcile_season`），要直接拿存檔裡原樣的那一列問（`test_the_watcher_skips_someone_still_in_last_season`、`companions` 一軌的換季那一段）。
- **鎖外三段式的 B 段第 69 批進了 `routes.py`**：`prepare_dialogue`、`say` 叫 `companion_agent.prepare_turn`（模型不在鎖裡；殼留一行包裝 `server.prepare_dialogue`、`server.say`，測試與 `choose` 在叫）；A 段 `dialogue_request`、C 段 `checked_prepared` 在 `talk_actions.py`。`tests/server/test_server.py` 換掉的 `companion_agent.generate_turn`。

**行狀記一筆讀核心**（全部拆包第 29 批之二）：`from tianxia.core import annal_base as annals`（核心本體）。

**補算與換季的格**（core_seams，全部拆包第 55 批；順序在 `core/features.py` 的 `SEAM_ORDER`，都不問 `enabled`，叫到才照模組屬性或 `ctx` 找）：`sync.deliver` 的 `stances`（`actions.stance_annals`）、`mail`（`actions.deliver_mail(ctx, ctx.now)`：`now` 是 `sync` 開頭設的）；`stale.early` 的 `companions`（`actions.drop_stale`，舊的招募確認）；`season.carry` 的 `companions`（`actions.carry_season`，對話歷史）。

**第 56 批（選單收接縫，核心批）**：`take/talk`、`road/parley`、`here/recruit`、`here/errand`、`block/talk` 是這一包登記的格；先後在 `core/features.py` 的 `MENU_ORDER`；委派 `_talk_options`、`_parley_road_option`、`_recruit_options`、`_errand_options` 拿掉；上面寫「留委派」「原位」的以這一句為準。

**第 57 批（分派與標題收接縫，核心批）**：`verbs()` 是新開的（`recruit`）；`quick/errand` 是這一包登記的格（回 None 照舊往下走 `choose` 掛鉤：送信、探營是 `errand:` 的正常路）。委派 `_recruit`、`_recruit_one`、`_errand_ask` 拿掉；上面寫「留委派」「原位」的以這一句為準。selftest：`levy` 一軌的目標句 `招募・{c` 在 `__init__.py` 的 `tail_title` 那一行，舊招募那一格用 `here(ctx)`，不要內聯（內聯了那個目標句會出現兩次）。同一件事比對走 `scripts/same_behavior.py`（招募某一位與調息另開 `levy` 一軌）。

`howto.py`（全部拆包第 59 批「引導二」）：玩法說明自己那一節（「情誼」那一節），順序在核心 `HOWTO_ORDER`，掛鉤見新手引導包的 README。

## 畫面與狀態列（全部拆包第 66 批）

- 畫面：`web/companions.js`（託付的勸降那一句；書信、點人物、對話、往來紀錄、`figTalk` 第 67 批從 `main.js` 切進來；`sayLine` 第 104 批從 `app.js` 搬來）、`web/companions.css`。
- 狀態列與江湖畫面的格 `status_slots()`（順序在核心的 `STATUS_ORDER`；不問 `enabled`）：`main` 表 `say_max`、`companions`（`talk_actions.main_slot`：`talk`、`figure`、`errands`，`face` 經 `frame.shell.figure_face`）、`letter`。

**動作表**（全部拆包第 68 批；原本寫在 `server.py`）：`routes.py` 的 `main_actions`：`letter_read`、`letter_decline`；`menxia_actions`：`join`、`leave`、`release`。名冊的核對（`api_menxia_do` 在鎖裡先查 `roster_lines`）留在殼；勸降（`persuade_text`）第 69 批進 `routes.py`（見下一段）。 `join`、`leave`、`release` 的 `Game` 的委派上掛著 `@_not_while_preparing`、包裡的函式沒有，所以表上那一條包 `not_while_preparing(lambda g, b: …)`（同一支裝飾器），籌備中的擋法不丟。 殼的 `MAIN_ACTION_ORDER`、`MENXIA_ACTION_ORDER` 寫死表的先後（`action_table`；少一個開機就丟例外），暫停中照做的名單 `PAUSE_OK_ACTIONS` 留在殼。`scripts/same_behavior.py` 的 `switchboard` 一軌逐字記包裡的函式收到什麼。`Game` 的委派一個沒拿（假人、測試還在叫）。

**鎖外工作**（全部拆包第 69 批；原本寫在 `server.py`，計畫 `docs/superpowers/plans/2026-11-06-伺服器分包-第69批.md`）：`routes.py` 的 `prepare_dialogue`、`say`、`persuade_text`（`/api/do/persuade_text`）、書信重寫 `_letter_waiting`、`write_letter`、`letter_once`、`LETTER_RUNNING`（`outlock` 掛鉤那一格 `letter`）。殼留一行包裝：`prepare_dialogue`、`say`、`letter_once`、`persuade_text`；分派（`choose`、`may_generate_dialogue`、`api_say`）留殼。A、C 段照舊經 `Game` 的委派（假人走同一批、測試換 `Game.xxx` 打得到），模型呼叫絕不進鎖；殼的東西一律 `shell.<名字>` 當下讀，函式名不改（`tests/server/test_server.py` 的 `_users_in_server` 掃各包 `routes.py` 認這些名字，參數要叫 `shell`、不要先存成變數）；開執行緒寫 `shell.threading.Thread`、`shell.traceback`，不在包裡 `import threading`（`zhuan` 軌換的是殼上那個）。另外要跑的（`test_for` 挑不到）：`tests/server/test_server.py`、`tests/arts/test_in_lock_model_timeout.py`、`tests/server/test_outlock.py`。

## 第 61 批搬進來的測試（混合測試檔歸位）

整檔搬進 `tests/`（只搬位置、不改斷言；模組層標 `whole_content`，內容照舊是整份）：`test_errands_web.py`（原 `tests/web/`）、`test_parley_web.py`（原 `tests/web/`）。

照條拆來：`test_companions_facade.py`（30 條，從 `tests/core/test_engine.py` 拆來）、`test_companions_shell.py`（14 條，從 `tests/server/test_server.py` 拆來）；兩邊都用的小工具在 `tests/kit/`（`engine_kit`、`server_kit`、`jianghu_kit`）。

這些檔改這一包時 `test_for` 挑得到（整檔 slow 的要加 `--slow` 或直接給檔名）；上面寫「另外要跑」而路徑在這一包 `tests/` 底下的不用另外跑。上面寫 `tests/core/test_engine.py`、`tests/server/test_server.py`、`tests/web/test_jianghu_page_web.py` 找不到的那一條，條名不變，搬到各包的 `test_<包>_facade.py`、`test_<包>_shell.py`、`test_<包>_page_web.py` 了。

**第二輪 E 波補註**（上面對不上的以這裡為準）：
- `_deed_points` 的本體在 `tianxia/core/pushing.py`（第 80 批）。
- `check_stances`、`check_errands`、`check_companions` 在這一包的 `checks.py`，由 `figures.check_figures` 的迴圈與 `validate` 經 `check_at` 叫（第 100 批）。
- 另外要跑的：改 `checks.py` 時 `test_for` 帶得到 `tests/core/test_content.py`（PM 定，第二輪 F 波），帶不到 `tests/core/test_content_packs.py`。

## 比對軌（工具批第 303、305 批）

- `companions` 軌靠 `scripts/sb/base.py` 的預設壓法（`QUIET_SWITCHES` 的 `call`：`figure_life.world_now_call_days` 壓成 0，點將信不寫）走回原本的路，自己不寫點將信；讀回（不成立就停）：柳聽泉 `letters_open` 那一封是帶委託、還開著的求援，`letters_on` 的小卡帶委託、婉拒之後那一封作罷，委託過期之前身上有一封有委託、沒作罷、沒辦成的，過期之後都作罷。守不到的：season21 被點將信換掉的是另外三位的卡（柳聽泉那一封本來就沒被換），讀回只在 week7 擋得到；委託過期那一步量到過期的是開局那一封託付，只守得到「有東西可過期」。
- 點將信、開局那封信帶進眼前的大事、交談時的【天下此刻】與出力、論功點名由 `clarion` 軌守（`scripts/sb/tracks/clarion.py`，`LOUD = ("call",)`；走到與走不到照軌的類別說明）。細節看導覽〈量表與教訓〉「第 303～309 批」。
