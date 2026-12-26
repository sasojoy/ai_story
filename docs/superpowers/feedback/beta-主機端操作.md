# 分享版試玩伺服器：主機端操作

給企劃者，也給幫忙重開伺服器的 PM session。目的是讓 joy 這種不在同一個地方的朋友，連到這台電腦上的試玩伺服器。

做法是 `server.py --share`：伺服器會叫 cloudflared 開一個 trycloudflare 臨時公開網址。不用帳號、不用設定，但**每次重開，網址都會換**。

> QA 2026-10-04 在這台電腦上實測過（main `0335664`，7890 埠、全新資料庫）。結果見下面各節，以及 [試玩回饋.md](試玩回饋.md) 的 FB-011、FB-020、FB-021。

## 第一次要先做的

1. **裝 cloudflared**：
   - 在 PowerShell 打 `winget install Cloudflare.cloudflared`。這台已經裝好了，版本 2026.9.3，裝在 `C:\Program Files (x86)\cloudflared`。
   - 裝之前就開著的 PowerShell 視窗或 Claude session 找不到它，要**另開一個新的** PowerShell 視窗，打 `cloudflared --version`，看到版本號就好了。
   - session 沒辦法重開時，在啟動伺服器之前先補一行：`$env:Path += ";C:\Program Files (x86)\cloudflared"`。
2. **電腦不能睡眠**：電腦一睡，伺服器和網址都會斷。
   - Windows 設定 → 系統 → 電源 →「螢幕、睡眠與休眠逾時」：把接上電源時的睡眠設成「永不」。螢幕關掉沒關係。
   - 筆電闔上蓋子也會睡：控制台 →「電源選項」→「選擇闔上螢幕時的行為」，接上電源時改成「不執行任何動作」。
3. **本機 AI（Ollama）要開著**：人物對話、隨口應對、煉製新配方取名都靠它。Ollama 沒開時，那一輪對話會取消。

## 開伺服器和假人

開兩個 PowerShell 視窗，兩邊都先進專案資料夾，**設同一個資料庫**。下面用企劃者現在在玩的那個資料庫當例子：照用它，角色和進度都會留著。

**視窗一：伺服器**

```powershell
cd C:\Ray\專案\天下大勢
$env:TIANXIA_DB = "C:\Ray\tianxia-play\tianxia.db"
.venv\Scripts\python.exe -u server.py --port 7861 --share
```

**視窗二：假人**

```powershell
cd C:\Ray\專案\天下大勢
$env:TIANXIA_DB = "C:\Ray\tianxia-play\tianxia.db"
.venv\Scripts\python.exe -u run_bots.py
```

- `$env:TIANXIA_DB` 只對打這行的那個視窗有效，所以兩個視窗都要打。
- 沒設 `TIANXIA_PROFILE` 就是 `season21`（21 天季；第 14 批起，週末設定與不帶設定的 14 天季關門了）；要 7 天的季，兩個視窗都多打一行 `$env:TIANXIA_PROFILE = "week7"`。`weekend` 起不來（「找不到設定覆寫檔」）。啟動時印的「設定：…」兩邊要一樣。
- 兩個程式啟動時都會印一行「資料庫：…」，**兩行要一樣**。不一樣就是設錯了，假人會跑在另一個世界。
- 假人照作息只在晚上（19～24 點）和中午前後（11:30～13:00 開始）上線，其他時間沒動靜是正常的。

## 重啟 Ollama：一定要連 `llama-server.exe` 一起砍

2026-10-13 踩過一次，造成線上的對話、取名中斷約 25 分鐘。

砍掉 `ollama app` 與 `ollama` **不會**帶走它開出來的 runner `llama-server.exe`。留著的那一個繼續佔著顯卡與模型檔，之後每一次載入模型都失敗，而 API 回的錯誤完全看不出原因：

```
llama_init_from_model: failed to initialize the context: Gemma4Assistant requires ctx_other to be set
error loading model: vector
```

真正的原因要看 `%LOCALAPPDATA%\Ollama\server.log`：

```
common_speculative_init_result: failed to load draft model, '...blobs\sha256-491f38...'
srv  llama_server: exiting due to model loading error
```

`gemma4` 這一家是用 speculative decoding 的，本體之外還要載一個 draft model；殘留的 runner 一卡住那個檔，整個模型就起不來（API 回 500、`ollama ps` 是空的、每個請求卡快 30 秒才失敗）。

正確的重啟順序：

```powershell
Get-Process -Name "ollama app","ollama","llama-server" -ErrorAction SilentlyContinue |
  ForEach-Object { Stop-Process -Id $_.Id -Force }
Start-Sleep -Seconds 5
Start-Process "C:\Users\User\AppData\Local\Programs\Ollama\ollama app.exe"
```

- 砍乾淨之後 `nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader` 只剩 1 GiB 左右。
- 接著**暖機**：帶 `num_ctx` 8192（跟遊戲一樣，不然遊戲第一次呼叫會整個重載）。`ollama ps` 要列出模型、`PROCESSOR` 寫 `100% GPU`。
- **改 `OLLAMA_*` 環境變數之後要另開一次 PowerShell 再重啟 Ollama**：`SetEnvironmentVariable(...,"User")` 不會改到當下這個 PowerShell 自己的環境區塊，同一次呼叫裡 `Start-Process` 起來的 Ollama 繼承的還是舊值。

## 伺服器自己的排程（2026-10-24 起打開）

打開之後，伺服器每隔幾秒自己推一次全服的事：世界時間、時刻表的大事、時間到了開決戰、決戰的集結與回合逾時、季末。沒有人開著網頁時也照樣跑。關著的時候跟以前一樣，要有人連線（或假人程式在跑）世界才會動。

- **現在是開的**（減法季批 0，設計稿第十章「伺服器排程打開」）：開關是 `world_tick_seconds`，`content/config.json` 寫 10，每一份設定（season21、week7）都照它。程式本身的預設還是 0（關），測試內容照那個。
- 要關：在用的設定檔加上 `"world_tick_seconds": 0`（例如 `content/profiles/week7.json`），重開伺服器。數字是 0（關）或至少 1 秒，寫 0.5 之類的伺服器會開不起來。
- 重開伺服器之後，啟動訊息在「設定：…」下面會多一行 `排程：每 10 秒推一次全服的事…`；關著時是 `排程：關（世界時間等有人連線才推）`。
- 假人程式照舊另外開，兩個可以同時開。
- **打開之後，有決戰的時候本機 AI（Ollama）要開著**：沒有人在線時，決戰的回合也由伺服器自己結算，結算時會請模型寫一段戰況。Ollama 沒開的話不影響勝負（戰況改用固定的文字），但決戰期間每隔幾分鐘會印一對「鎖內的模型呼叫失敗或逾時…」「…暫停滿 180 秒，下一次再試模型。」。
- 排程出錯時，伺服器會印一行「排程這一下出錯：KeyError」這樣的話，下一輪照跑。
  - 只寫錯誤的種類，不寫錯誤的內容：內容可能夾著角色的名號。主控台寫不出某個字、或寫紀錄本身出錯，也不會讓排程停下來。
  - 同一個錯一直重複時只印第一次；之後換了別的錯、或每過 10 分鐘，印一行「排程這一下又出錯 N 次：…（同一個地方，細節同上）」。
  - 在視窗裡開的：這一行和後面出錯的程式位置都在伺服器視窗。
  - 照下面「給 session 用」在背景開的：這一行在 `server_out.log`，出錯的程式位置在 `server_err.log`。
  - 看到這一行請回報：視窗就截圖，背景開的就把兩個 log 一起附上。

## 伺服器推送（預設關）

打開之後，網頁有變化時伺服器會主動通知，不用等下一次輪詢：自己的另一個分頁做了動作，1～2 秒內跟著更新；大事發生、決戰打完一回合（「世界變了」），**預設設定下反而比輪詢慢**：平均約 7.5 秒、最慢約 25 秒才更新（每 10 秒輪詢是平均 5 秒、最慢 10 秒）。要等的三段是：兩次通知至少隔 10 秒、看守每 5 秒看一次世界、各分頁再隨機等 0～10 秒才去抓（免得全服同時擠進來）。所以推送省的是**請求數**（平常每 60 秒才問一次，輪詢是每 10 秒），不是延遲；試玩要快就照下面把兩個數字調小。關著的時候跟以前一樣，每 10 秒問一次。

- **`season21`、`week7` 是開的**：開關是 `push_events`，預設 `false`，`content/config.json` 沒寫，兩份設定檔（`content/profiles/season21.json`、`week7.json`）打開。
- 怎麼打開：在用的設定檔加上 `"push_events": true`，重開伺服器（跟排程一樣：寫在 `content/profiles/<名字>.json`；沒帶設定的伺服器是 `season21.json`）。
  - 啟動訊息在排程那一行下面會多一行 `推送：開（SSE；世界每 5 秒看一次，兩次通知至少隔 10 秒）`；關著時是 `推送：關（分頁每 10 秒輪詢）`。
  - 另外兩個數字可以不動：`push_watch_seconds`（看守每幾秒看一次世界，預設 5，要大於 0）、`push_world_min_seconds`（兩次「世界變了」的通知至少隔幾秒，也是各分頁收到之後隨機等多久才去抓，預設 10，0 是不限制）。想讓世界的變化更快出現，就把兩個都調小。**試玩建議 `push_watch_seconds` 寫 2、`push_world_min_seconds` 寫 2～3**（平均約 2.5 秒、最慢約 8 秒）；代價是同一時間更多人一起來問，所以 `push_world_min_seconds` 要大於等於開著的分頁數 ÷ 30（一百個分頁以內 2～3 秒；三百個分頁就是預設的 10 秒）。
  - **推送和排程請一起開**（兩個都加：`"push_events": true` 和 `"world_tick_seconds": 10`，排程見上一節）。看守只看世界、不推進世界；時間到了該結算的事（決戰回合與集結的期限、時刻表的大事），平常是排程或假人程式推進的。只開推送、排程關著、也沒有假人程式在跑（例如一兩個人的小型試玩）時，過了期限沒有人動作，就要等某個人的下一次輪詢才結算；推送開著時輪詢是每 60 秒一次（以前 10 秒），所以最多晚 60 秒才結算，結算之後世界的通知又晚 5～10 秒才到。排程開著，期限一到最多 10 秒內就結算，推送再把它送出去。有假人程式在跑時，假人每 20 秒一輪也會推進決戰，影響比較小，但兩個一起開還是對的。
- 推送斷了（例如伺服器重開），網頁會自動回到每 10 秒問一次，不用做什麼；重開後不必重新登入（登入狀態在資料庫，審查 S-10），推送自己再連上。
- 怎麼知道連上了：網頁開發者工具（F12）的「網路」頁，會有一個叫 `events` 的請求一直開著（類型 eventsource），點進去每 15 秒一個 `ping`。推送連著的時候，`/api/main` 大約每 60 秒才出現一次，另外加上收到通知時的幾次。
- 看不到的分頁（切到別的分頁、手機鎖屏）會自動放掉推送連線，回來的時候再連、補抓一次。
- 看到伺服器視窗印「推送的看守這一下出錯：KeyError」這樣的話，請截圖回報。
  - 那一輪沒有發出通知，下一輪照看；一直出錯的話，大事、決戰回合這類「世界變了」的通知就送不出去，網頁只能靠每 60 秒一次的慢速輪詢跟上（自己另一個分頁做的動作不受影響）。
  - 跟排程同一個規矩：只寫錯誤的種類，不寫錯誤的內容（內容可能夾著角色的名號）；同一個錯一直重複時只印第一次，之後每過 10 分鐘印一行「推送的看守這一下又出錯 N 次：…（同一個地方，細節同上）」。
  - 在視窗裡開的：這一行和後面出錯的程式位置都在伺服器視窗。照下面「給 session 用」在背景開的：這一行在 `server_out.log`，出錯的程式位置在 `server_err.log`。

## 手機通知（Web Push；減法季批 9，2026-10-24）

分頁關著、手機鎖著也跳一則通知：來信、約戰、決戰集結、被截殺、被〈天下形勢〉提到。跟上一節的「伺服器推送」（SSE，只叫醒開著的分頁）是兩回事。**主機的開關是開的**（`content/config.json` 的 `"web_push": {"enabled": true}`），玩家在設定頁自己打開「手機通知」（預設關；第一次有人來信時，信的小卡底下也會問一次）。

- **第一次要做**：`pip install -r requirements.txt`（這一版多了 `cryptography`，簽名與加密要它）。沒裝也開得起來，只是啟動訊息會寫「手機通知：關（這台主機沒裝 cryptography…）」，設定頁不畫那一顆。
- 啟動訊息多一行：`手機通知：開（每 30 秒看一次開了通知的人；金鑰 …\.local\webpush_vapid.pem）`。
- 金鑰：第一次開時自動產生在 `.local/webpush_vapid.pem`（不進版控）。**不要刪、不要換**；換了之後所有人要到設定頁把通知關掉再打開一次。備份 `.local/` 時一起帶走。
- 誰開了通知記在資料庫旁邊的 `saves/tianxia-push.sqlite`（`TIANXIA_DB` 換了檔，它跟著換名字）。丟了只是大家要再按一次，不影響遊戲。
- 要 https 才收得到（瀏覽器的規矩）：走固定網域 https://tianxiadashi.com 就可以，127.0.0.1 在本機也可以試；區網的 `http://192.168…` 不行。
- 09:00 來信：減法季的季（`season21`、`week7`）人物的信每天當地 09:00 起才送（`jianfa.morning_mail`、`mail_hour`）；開了通知的人，看守 9 點一到就替他送、手機跳「某某派人送來一封信」，不必等他上線。沒開通知的人照舊上線才收到。
- 正在玩的人（2 分鐘內動過、分頁開著）不跳：畫面上已經看得到。伺服器重開後第一輪只記下、不補跳停機那段時間的事。

**驗收（要真手機收到一次）**：
1. 主機 `pip install -r requirements.txt`、重開 `server.py`，確認啟動訊息有「手機通知：開」。
2. Android（Chrome）：用手機開 https://tianxiadashi.com 登入 → 右上角齒輪 → 勾「手機通知」→ 允許通知。**幾秒內手機會跳一則「手機通知開了：……」**，這一則就是驗收。
3. iPhone（iOS 16.4 以上）：Safari 開網址 → 分享 → 「加入主畫面」→ 從主畫面的圖示打開、登入 → 齒輪 → 勾「手機通知」→ 允許。一樣會跳「手機通知開了」。沒加到主畫面時設定頁會寫要先加。
4. 真的事件：關掉遊戲，等 09:00 來信，或請另一個人截殺你、等決戰集結；30 秒內跳一則。
5. 沒跳：看手機系統的通知設定有沒有擋 Chrome／這個網站；伺服器視窗印「通知的看守這一下出錯：…」請截圖回報（同排程的規矩，只寫錯誤的種類）。

## 事件旁白每週改寫（減法季批 10，2026-10-25）

減法季的季（`season21`、`week7`）裡，事件卡上那一段旁白每週由本機模型重寫一次，全服同一份；選項、檢定、效果一個字都不變。序章、開局、伏筆、晉升召見、一次性奇遇不改。模型沒開、寫壞了，照原文，遊戲不受影響。

- 啟動訊息多一行：`旁白改寫：開（每 20 秒一則，排在真人後面；寫在 …\saves\tianxia-narration.sqlite）`。關著時是 `旁白改寫：關`。
- 一週約兩百四十則短呼叫，每 20 秒一則，一個多小時寫完；排在真人後面。**省電模式開著、10 分鐘內沒人玩時不寫**，讓模型卸得掉；有人回來再接著寫。
- 改寫存在 `saves/tianxia-narration.sqlite`（跟著 `TIANXIA_DB` 換名字）。丟了只是這一週照原文、背景再寫一次，不必備份。
- 要關：在用的設定檔（`content/profiles/season21.json` 或 `week7.json`）把 `"jianfa": {"enabled": true}` 改成 `"jianfa": {"enabled": true, "rewrite_narration": false}`（`enabled` 要留著，不然整個減法季都關了），重開伺服器。

**看品質（上線前先跑一次）**：伺服器不必停，但這台的 Ollama 同時在給線上用，先少量試：

```
.venv/Scripts/python.exe scripts/try_narration.py                 # 十則
.venv/Scripts/python.exe scripts/try_narration.py -n 30 --random  # 隨機三十則
.venv/Scripts/python.exe scripts/try_narration.py --all --out narration_week.txt  # 整週，全文存檔慢慢看
```

每一則印原文、改寫、幾秒；寫壞照原文的印原因（太長太短、冒出原文沒有的名字……）。最後一行是總計：寫成幾則、照原文幾則、平均幾秒。照原文的超過三成、或讀起來走味，把 `narration_week.txt` 傳回來。

## 異聞說書人實測（AI 波第 252 批，2026-11-23；第 265 批起照伺服器的時間限制量）

異聞（`yiwen` 包，兩種季都還沒開）的每一幕由本機模型寫，寫壞了重問一次、再壞存引擎的替身句。**異聞二做完、異聞三開工之前跑一次**。這台也是企劃者的遊戲電腦，跑之前先跟他約時間。

- 先開 Ollama（照設定的 `ollama_url`、`ollama_model`）。在主要那份 clone（`C:\Ray\專案\天下大勢`）用 venv 跑；伺服器不必開。
- 世界開在暫存資料庫（每一趟一份，`TIANXIA_DB` 腳本自己指到暫存資料夾），跑完整個資料夾刪掉；不碰 `saves/` 與線上資料庫。模型的呼叫跟伺服器同一份提示、同一套檢查與重問，只是不經佇列與行動鎖。

```
.venv/Scripts/python.exe scripts/try_yiwen.py                                   # 預設：season21、七種走法各三趟（共 21 趟，每趟三幕）
.venv/Scripts/python.exe scripts/try_yiwen.py --runs 1 --ways 胡鬧,認親           # 只跑幾種、每種一趟
.venv/Scripts/python.exe scripts/try_yiwen.py --model gemma4:26b                # 換一個模型試（預設用設定的 ollama_model）
.venv/Scripts/python.exe scripts/try_yiwen.py --uncapped                        # 不套時間限制（舊量法）
.venv/Scripts/python.exe scripts/try_yiwen.py --budget 90                       # 這一趟把一步的預算換成 90 秒，比較用
.venv/Scripts/python.exe scripts/try_yiwen.py --drafts                          # 沒過檢查的草稿整段印出來
```

- 七種走法：正經、胡鬧、要獎勵、真實人物、平鋪直敘、轉身就走、認親；`--profile` 換設定覆寫檔（預設 season21）。`--fake` 是假的模型（不連模型），只驗腳本本身，開發用。
- **要在跑伺服器的那一台量才算數**：秒數跟顯卡走，別台量出來的替身率不能拿來定數字。11/23 在企劃者的遊戲電腦量過一次，26b 載不起來、還把 Ollama 弄到要重開機——17 GB 的模型不要在 8 GB 的顯卡上試。
- **兩種量法**（第 265 批起；開頭那一行與最後一行都寫這一趟是哪一種）：
  - **預設＝照伺服器的時間限制**：跟伺服器寫一幕同一套切法。一步從開單起算 `yiwen.step_budget_seconds`（現在 60 秒）；自己說的先審字（另一份 12 秒），審完剩不到 `step_min_write_seconds`（15 秒）就是「正忙」（伺服器什麼都不存，腳本另數一類、那一趟停）；寫幕每一趟的逾時是 min(模型逾時, 剩下的秒數 ÷ 2)，所以第一次大約只能等 30 秒，超過就是替身；分不到 1 秒就不叫。不經模型佇列與行動鎖，正式伺服器上排隊的秒數也吃預算，伺服器只會比這裡差。
  - **`--uncapped`＝沒套時間限制**：第 252 批的舊量法，模型慢慢寫完也算寫成，只看模型本身寫不寫得出來；替身率比伺服器樂觀（企劃者的遊戲電腦上那一次，照伺服器切是 71%，舊量法報 29%；見 `2026-11-24-異聞說書人實測.md`），不能拿來判斷要不要停。
  - `--budget <秒>` 只改這一趟在記憶體裡的設定，不寫任何設定檔；給企劃者比較「預算放寬到幾秒才夠」用。
- 每一步印第幾步、玩家說的、順逆、幾秒、寫成／替身／正忙，底下一次呼叫一行：`〔審字〕`、`〔第一次〕`、`〔重問〕`，寫花幾秒（上限幾秒）、結果（過、程式檢查的代碼、逾時、連不上、回不成 JSON，或「沒叫（剩 n 秒）」）、段長（每一段幾字）與做法（每一個幾字）。`--drafts` 再把沒過的草稿整段印出來（`✗ ` 開頭），看檢查擋得對不對。
- 最後「總計」怎麼讀：
  - `寫成 a　替身 b　正忙 c（共 n 幕；替身 幾成）`：替身率的分母是寫成＋替身（正忙沒寫、不算幕）；底下各步、各走法各一行同樣格式。
  - `第一次就過`：第一次呼叫就過檢查的幕數；`重問 r 次、救回 s 次`：重問之後寫成的幕數。
  - `每一次呼叫秒數（寫幕）／（審字）`：中位／九成／最久（只算真的叫了的）；`沒叫（預算不夠）`：剩下的秒數分不到一趟、沒叫的次數。
  - `第一次擋了什麼`、`重問擋了什麼`：代碼×次（含逾時、連不上、回不成 JSON）。
  - `自己說被擋：A 段 i、審字 j、improper k`，後面列被擋的那幾句。
- **替身超過三成就停**（照伺服器量的那一種才算；腳本會多印一行「替身超過三成……」）：異聞三不開工，把整段輸出傳回來，回頭談換模型或改呈現。`--uncapped` 超過三成印的是「這是沒套時間限制的數，照伺服器量再看」。

## 網址在哪、怎麼給 joy

- 伺服器視窗會先印「天下大勢：http://127.0.0.1:7861」和「資料庫：…」，**大約 7 秒後**再印：
  `公開網址：https://xxxx.trycloudflare.com（給手機用；有網址的人都進得來，不要外流）`
- 把 `https://` 開頭那一串複製給 joy。企劃者自己在這台電腦上玩，照樣開 http://127.0.0.1:7861 就好。
- **伺服器一重開，網址就會換**，要把新網址重新給 joy。舊網址在 cloudflared 跟著關掉之後就失效，打開會看到 Cloudflare 的錯誤頁（HTTP 530）。
- 伺服器重開後**每個人都要重新登入一次**。帳號、角色、進度都還在。
- 有網址的人都能進來註冊，所以網址只私下給，不要貼在公開的地方。

## 固定網域（Cloudflare 具名 Tunnel）——2026-10-13 已經做好了

**網址是 https://tianxiadashi.com**（`www.tianxiadashi.com` 指同一條），隧道叫 `tianxia`。重開伺服器網址不會變，所以 LINE、Google 登入登記的回傳網址、分享出去的連結都可以寫死它。

- **伺服器從此不要加 `--share`**。`--share` 是開 trycloudflare 臨時網址用的，每次重開都換一組；兩個一起開只是多一條沒人用的網址。
- 隧道是**獨立的行程**，跟伺服器各自開關：伺服器重開不必動隧道。
- 設定在 `C:\Users\User\.cloudflared\config.yml`（隧道 id、憑證檔、兩個 hostname 都指 `http://127.0.0.1:7861`）。`cert.pem` 與 `<UUID>.json` 是密鑰：**不要進 git、不要貼進任何對話或頻道**。
- **上線那次驗兩件長快取**（只有設了 `TIANXIA_PUBLIC_URL` 才有，這是唯一驗到 Cloudflare 邊緣的地方）：
  1. `curl -I "https://tianxiadashi.com/static/app.js?v=<從首頁抄>"` 要看到 `immutable`。
  2. 接著 `curl -I "https://tianxiadashi.com/static/app.js?v=0000000000"` 要看到 `no-cache`，`cf-cache-status` 不是 `HIT`。這一行驗邊緣有把查詢字串算進快取鍵，是長快取安全的前提（Cloudflare 預設會算，但這個 zone 的快取設定 repo 裡沒有紀錄，沒人驗過；第一件驗不出來）。看到 `immutable` 或 `HIT` 就是邊緣忽略了查詢字串：下次更版，`?v=新雜湊` 會從邊緣拿到舊檔，瀏覽器再存一年，手機端收不回來。**先改 zone 的快取設定或退版，再往下做**。
  退版也安全，網址上的雜湊跟內容綁在一起。
- **設了 `TIANXIA_PUBLIC_URL` 的伺服器（線上、內測），改 `web/` 一定要重開**：首頁的 `?v=` 是開機時算一次的（`server.py` 的 `PAGE`）。手機與 Cloudflare 邊緣已經存了 `immutable` 的舊網址就不會再回來問，沒重開的話檔案改了也拿不到。照這份文件換版本來就是先停伺服器再開，不受影響；不行的是「線上直接改 `web/` 的檔、不重開」這條熱修的路。
- **分享的「傳」要用這個網址**：啟動伺服器前設 `TIANXIA_PUBLIC_URL=https://tianxiadashi.com`，不然公開的傳會照「這次請求的網址」組，trycloudflare 時代那些連結過幾天就死了。

怎麼開隧道（Claude session 用 WMI 分離啟動，跟伺服器同一套做法）：

```powershell
$cf  = "C:\Program Files (x86)\cloudflared\cloudflared.exe"
$log = "C:\Users\User\.cloudflared\tunnel.log"
$cmd = "cmd.exe /c `"`"$cf`" tunnel run tianxia > `"$log`" 2>&1`""
Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine = $cmd; CurrentDirectory = "C:\Users\User\.cloudflared"}
```

`tunnel.log` 出現四行 `Registered tunnel connection`（實測是 tpe01／khh01，台北與高雄的邊緣節點）就通了。要停：挑 `cloudflared.exe` 跑 `tunnel run tianxia` 的行程砍掉。

怎麼驗（**先看 HTTP，不要只看 HTTPS**）：

```powershell
curl -o /dev/null -w "%{http_code}`n" http://tianxiadashi.com/
```

- **200**＝伺服器也開著，整條路都通。
- **502**＝隧道通、DNS 對，只是遊戲伺服器沒開。這是伺服器停著時的正常回應，不是故障。
- 連不上、`000`＝DNS 或隧道的問題，看 `tunnel.log`。
- **新網域剛接上時 HTTPS 會先失敗**（TLS handshake 被拒）：Cloudflare 的 Universal SSL 還沒簽發，等 15 分鐘到幾小時。HTTP 已經回 502 或 200 就表示 DNS 與隧道都對了，只差憑證。一直不好就看 Cloudflare 後台 SSL/TLS → Edge Certificates 是不是 Active。**憑證還沒好之前不要把網址發給玩家**，他們只會看到連不上。
- 登入 cookie 不受影響：`server.py` 的 `tx_session` 只有 `httponly` 與 `samesite=lax`，沒有綁 scheme。

下面是當初建起來的步驟，留著備查（換網域、或要在另一台機器重建時照它做一次）。指令裡的 `tianxia-game.com` 換成你的網域。

> 這台電腦已經裝好 cloudflared（2026.9.3），下面的指令都是它內建說明裡有的。哪一步出了沒寫到的訊息，截圖給 PM。

**一、買網域，交給 Cloudflare 管**

1. 登入 Cloudflare 的網站，左邊「網域註冊」→「註冊網域」，搜尋想要的名字，照畫面付款。在 Cloudflare 買的網域，DNS 自動就在 Cloudflare，不用另外設。
2. 已經在別家買了網域：在 Cloudflare 按「新增網站」加進來，照畫面把那家的名稱伺服器（nameserver）改成 Cloudflare 給的兩個。改好之後可能要等幾小時才生效。

**二、讓這台電腦登入 Cloudflare、建隧道**（一次就好）

開一個 PowerShell 視窗：

```powershell
cloudflared tunnel login
```

- 瀏覽器會打開 Cloudflare 的授權頁，選你的網域、按「授權」。
- 回到視窗，看到檔案寫進 `C:\Users\<你>\.cloudflared\cert.pem` 就好。這個檔是你的 Cloudflare 憑證，**不要給任何人、不要放進 git 或貼在對話裡**。

```powershell
cloudflared tunnel create tianxia
```

- 會印出一串隧道編號（UUID），並在同一個資料夾寫一個 `<UUID>.json`。這也是密鑰，同樣不外流。

```powershell
cloudflared tunnel route dns tianxia tianxia-game.com
```

- 在 Cloudflare 的 DNS 加一筆紀錄，讓 `tianxia-game.com` 指到這條隧道。
- 想用子網域（例如 `play.tianxia-game.com`），就把最後那一段換成子網域。

**三、平常怎麼開**

伺服器照平常開，**不要加 `--share`**（`--share` 是開臨時網址的）：

```powershell
cd C:\Ray\專案\天下大勢
$env:TIANXIA_DB = "C:\Ray\tianxia-play\tianxia.db"
.venv\Scripts\python.exe -u server.py --port 7861
```

另開一個視窗開隧道：

```powershell
cloudflared tunnel run --url http://127.0.0.1:7861 tianxia
```

- 看到幾行「Registered tunnel connection」就通了，手機打開 `https://tianxia-game.com` 試試。
- 這個網址重開也不會變，所以 LINE、Google 的回傳網址都填它：
  - `https://tianxia-game.com/auth/line/callback`
  - `https://tianxia-game.com/auth/google/callback`
- 帳號計畫的 `.local/oauth.json` 裡，`base_url` 也寫 `https://tianxia-game.com`。
- 要停：在隧道視窗按 Ctrl+C。伺服器那個視窗照舊。

**四、（選擇性）讓隧道開機自己跑**

先用第三步的視窗方式跑順，再考慮這一步。要用系統管理員身分開 PowerShell。

1. 在 `C:\Users\<你>\.cloudflared\` 建一個 `config.yml`，內容如下：
   - `<UUID>` 換成第二步印出來的那一串；
   - 檔案路徑寫完整。

   ```yaml
   tunnel: <UUID>
   credentials-file: C:\Windows\System32\config\systemprofile\.cloudflared\<UUID>.json
   ingress:
     - hostname: tianxia-game.com
       service: http://127.0.0.1:7861
     - service: http_status:404
   ```

2. 系統服務是用系統帳號跑的，讀不到你自己資料夾的檔。所以要把 `config.yml` 與 `<UUID>.json` 兩個檔，複製到 `C:\Windows\System32\config\systemprofile\.cloudflared\`；資料夾沒有就建一個。
3. 在系統管理員的 PowerShell 打 `cloudflared service install`。
4. 到「服務」程式找 Cloudflared，確認是「執行中」、啟動類型是「自動」。
5. 服務起不來時：先 `cloudflared service uninstall`，回到第三步的視窗方式，截圖給 PM。

伺服器本身要不要也開機自動跑，是部署那一期的事；在那之前，伺服器照舊用視窗開。

## 監控頁（只給管理者看）

`scripts/monitor.py`：在線人數、賽季、行程、模型、最近的錯誤，一頁看完。跟遊戲**完全分開**（自己一個行程、自己一個埠 7899、資料庫一律唯讀），它掛了不影響遊戲。

- 本機：<http://127.0.0.1:7899>
- 外面（2026-10-14 加的，企劃者「我在外面根本看不到」）：**<https://monitor.tianxiadashi.com>**，走同一條具名 Tunnel（`~/.cloudflared/config.yml` 多一條 ingress 指 `http://127.0.0.1:7899`）。
- **要密碼**（HTTP Basic，帳號隨便打）：這一頁把真人與假人分開數，而「誰是假人」任何玩家都不能看到（伺服器假人設計第五節）。隧道來的連線在監控頁看起來跟本機一模一樣（cloudflared 跑在同一台），擋不了來源，只能擋密碼。密碼在 `.local/monitor.txt`（第一次啟動自己產生、也印在啟動訊息裡；`.local/` 不進版控）。想換密碼就改那一行、重開 monitor.py。環境變數 `TIANXIA_MONITOR_PASSWORD` 優先。
- 怎麼開（session 用，跟伺服器同一套分離啟動）：`.venv\Scripts\python.exe -u scripts/monitor.py > monitor_out.log 2> monitor_err.log`。
- 改了 `config.yml` 的 ingress 要**重開隧道**才生效（砍掉跑 `tunnel run tianxia` 的 cloudflared 再照「固定網域」那一節開起來）；遊戲網址會中斷幾秒。
- 驗法：`curl -u admin:<密碼> https://monitor.tianxiadashi.com/` 回 200，不帶密碼回 401。

## 看守：重開機、當掉都自己站起來（2026-10-14 加的）

起因：2026-10-14 11:45 Windows 更新的**強制期限**到了，`TrustedInstaller` 自己重開機（事件 1074「作業系統: 升級（計劃之中）」）——它蓋過當時設的活動時間 8–17，而且更新重開後 Windows 不會自動登回帳號，所以整台機器空著、服務斷到有人來開。

現在有一個看守工作：`C:\Users\User\tianxia-ops\watchdog.ps1`，工作排程器裡叫 **`tianxia-watchdog`**（**登入時**跑一次＋之後**每 5 分鐘**一次，無限重複；跑在 `JOY\User` 的工作階段，不必管理員權限）。每一輪看五樣，缺哪樣就補開哪樣，**不會去砍還活著的行程**：

1. `server.py`（看行程在不在；在、但 7861 沒在聽只寫一行警告，不自動重開——那通常要人看一下）
2. `run_bots.py`
3. `scripts/monitor.py`
4. `cloudflared tunnel run tianxia`
5. Ollama：API 不回應就開 `ollama app.exe`；模型不在記憶體裡就暖機（帶 `num_ctx` 8192，跟遊戲一樣）

- 做了什麼都寫在 `C:\Users\User\tianxia-ops\watchdog.log`（一切正常時它不寫東西）。補開之前會把死掉那一支的 `*_err.log` 複製成 `crash-<時間>-<名字>_err.log` 留證。
- 啟動參數在 `C:\Users\User\tianxia-ops` 的 `start_server.cmd`／`start_bots.cmd`／`start_monitor.cmd`（設定 `week7`、`TIANXIA_PUBLIC_URL=https://tianxiadashi.com`、資料庫用工作樹裡的 `saves\tianxia.db`）。**換設定或換資料庫要改這三個檔**，不然看守補開的還是舊的那一套。
- **要停服務之前先暫停看守**，不然五分鐘內它就幫你開回來：

```powershell
New-Item C:\Users\User\tianxia-ops\PAUSED -ItemType File   # 暫停看守
Remove-Item C:\Users\User\tianxia-ops\PAUSED               # 恢復看守
```

- 手動跑一次（不用等五分鐘）：`Start-ScheduledTask -TaskName tianxia-watchdog`。要拿掉：`Unregister-ScheduledTask -TaskName tianxia-watchdog`。
- **還缺一件要管理員權限的事**：更新重開之後要 Windows 自動登回帳號，看守才會在沒人的時候跑起來（設定 → 帳戶 → 登入選項 →「使用我的登入資訊在更新後自動完成裝置設定」打開；登錄檔是 `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon` 的 `ARSOUserConsent`＝1）。沒打開的話，重開機後要有人登入，看守才會動。
- 要少挨一次強制重開（都要管理員權限，Home 版不保證每一條都生效，所以看守才是真正的保險）：活動時間拉到最大 18 小時（`HKLM\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings` 的 `ActiveHoursStart`＝9、`ActiveHoursEnd`＝3、`SmartActiveHoursState`＝0），加上 `HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU` 的 `NoAutoRebootWithLoggedOnUsers`＝1 與 `HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate` 的 `ConfigureDeadlineNoAutoReboot`＝1。大型試玩之前最穩的還是直接在設定 → Windows Update 按「暫停更新」（最多 5 週）。

## 怎麼停

> **先暫停看守**：`New-Item C:\Users\User\tianxia-ops\PAUSED -ItemType File`。不然 `tianxia-watchdog` 會在五分鐘內把你剛停掉的東西全部開回來（見上一節）。事情做完記得把 `PAUSED` 刪掉。

在兩個視窗各按一次 **Ctrl+C**。伺服器和 cloudflared 會一起關掉，不會留下東西。直接關掉視窗也可以。

伺服器關機時最多等 3 秒，讓還沒結束的連線收掉才結束。推送開著、網頁還開著的時候，每個網頁都有一條一直開著的推送連線，所以 Ctrl+C 之後多等幾秒是正常的，不必再按一次。還在處理的請求會先做完；等到時間才被取消的連線，伺服器視窗可能多印一行「Cancel N running task(s)…」，只是個數，不是錯誤。

- **換成決戰改版 1（強攻、固守、奇襲三招）之前，先確認沒有決戰在集結或在打。** 有的話，先用 `Rayal` 登入，⚙ → 管理者工具 →「⚠ 取消決戰」→「確定取消」，再停伺服器換版。
  - 原因：換版前就加入的人沒有三招的份量快照，跨過換版的那一場由「哪一邊的人先連線補上」決定勝負（實測：只有一個玩家連線補上時，第 6 回合官軍就大勝到 92）。
  - 取消的是時刻表上的決戰時，那一場不會自己再開，要用「定結果」收尾（見上面「換成第一季濃縮版的那一天」第 4 步）。

## 要停很久的時候：先讓賽季時鐘暫停

伺服器關著的那段時間，賽季照樣在算：開回來之後第一個連上的人，會把整段停機時間一次補進賽季（大事照時間結算、決戰照時間開打或判掉）。要停一兩個鐘頭以上（大改版、搬電腦），**關伺服器之前先暫停賽季時鐘**，伺服器開回來之後再讓它繼續：停的那一段不算進賽季，季末跟著往後延。

- 遊戲裡：用管理者登入，⚙ → 管理者工具 →「⏸ 暫停賽季時鐘」→「確定暫停」。開回來之後同一個地方按「▶ 繼續」。
- 主機上（不用登入；伺服器開著或關著都可以，但 `resume` 請等伺服器開回來再跑：時間已經過了的決戰會在那一刻開始集結）：

  ```powershell
  $env:TIANXIA_DB = "C:\Ray\tianxia-play\tianxia.db"
  $env:TIANXIA_PROFILE = "week7"   # 跟伺服器同一份設定；伺服器沒設就不要設（沒帶兩邊都是 season21）
  .venv\Scripts\python.exe scripts\season_clock.py pause     # 關伺服器之前
  .venv\Scripts\python.exe scripts\season_clock.py resume    # 伺服器開回來之後
  .venv\Scripts\python.exe scripts\season_clock.py status    # 看現在是停著還是在走
  ```

- 暫停中玩家看得到畫面，江湖頁只剩一顆灰的「賽季暫停中（停機維護）」，按什麼都回這一句；假人程式不出手。
- 決戰打到一半暫停：集結、這一回合剩下的時間停住，繼續之後接著倒數。
- **排好的三場決戰照原本約好的現實時間開**，不用重排。原本的時間落在停機那段裡的，按「繼續」（或跑 `resume`）的那一刻就開始集結。停得很久（週末那季 7 個多鐘頭以上）時，決戰不會搶在原本排在它前面的大事之前，那時會晚一點開。
- 季末與一般的大事往後延停的長度（照季曆的整點算：週末那季不足 1 分 47 秒的零頭照算進賽季）。所以停得比一個季曆鐘頭短（週末那季不到 1 分 47 秒、12 週的正式季不到 1 小時）的話，什麼都不會另外扣、季末也不延——繼續那一行會直接這麼說。
- `resume` 讀的設定要跟伺服器同一份。對不上這一季開季時蓋的章（第一季規則開／關、季長）的話它會拒絕、時鐘還停著：先確認 `--profile` 或 `TIANXIA_PROFILE` 跟伺服器開的一樣；已經一樣的話（開季之後設定改過），改在遊戲裡用管理者工具的「▶ 繼續」，那一個用的是伺服器自己那一份設定，沒有這個問題。
- 玩家自己的體力、氣血照現實時間回，停機期間也回，這不算在賽季裡。
- 忘了按繼續，賽季就一直停著：設定頁的管理者工具會寫「已暫停 N 分鐘」。

## 這台電腦還要做別的事：省電模式與睡／醒（2026-10-18）

量過了（線上 1 個真人、近一小時 3 個）：**吃掉這台機器的不是遊戲程式，是常駐的模型。**

| | CPU（單核％，12 核） | RAM | VRAM |
|---|---|---|---|
| `server.py` | 1.7%（8.8 小時平均） | 151 MB | – |
| `run_bots.py` | 0.7% | 97 MB | – |
| `monitor.py`、`warm_keeper.py`、隧道 | ~0.1% | 各 30～45 MB | – |
| **gemma4:12b（`llama-server.exe`）** | 0.7%（閒置） | 10.5 GB | **約 9.1 GiB** |

所以**不要去砍假人、調巡邏頻率**（量到省不了，只會讓江湖變冷清）。要省就省模型那一塊。

### 省電模式：遊戲照開，模型只在有人玩的時候佔 VRAM

開關是旗標檔 `.local/power_save`（`tianxia/power_save.py`）：在的時候模型的 `keep_alive` 改成檔裡寫的（預設 `5m`），沒人玩就讓 Ollama 卸掉模型。**不必重開伺服器、玩家不必重新登入**——`OllamaClient.keep_alive` 是個 property，每次模型呼叫都問一次旗標檔，所以 `server.py` 與 `run_bots.py` 兩個行程、每個角色那一份 client 都當場跟著換。

```powershell
powershell -ExecutionPolicy Bypass -File C:\Users\User\.claude\tianxia-powersave.ps1 on      # 開（順手請 Ollama 現在就卸掉模型）
powershell -ExecutionPolicy Bypass -File C:\Users\User\.claude\tianxia-powersave.ps1 off     # 關（順手把模型暖回來）
powershell -ExecutionPolicy Bypass -File C:\Users\User\.claude\tianxia-powersave.ps1 status  # 看現在開著沒、VRAM 多少、模型載著沒
```

配套的是 `scripts/warm_keeper.py`（ensure-up 會一起開）：**有真人在線就每分鐘替模型續一次命**，沒人在線就不送、省電模式下還請 Ollama 現在就卸掉。有它才不會踩 2026-10-10 那個坑（模型卸掉之後第一個要模型的動作撞上冷啟動）——連「只走路、半小時沒叫過模型」的人也一直是熱的。登入那一下另外由 `server.py::_warm_model` 預熱（射後不理，登入請求不等）。

代價寫清楚：模型真的卸掉之後，下一次載回來**實測 11.4 秒**（`num_ctx` 8192，2026-10-18 的 Ollama 版本；CLAUDE.md 記的 24 秒與 10-10 記的 89 秒是舊版與別的 ctx）。遊戲的讀取逾時 30 秒、鎖內 15 秒、斷路器 180 秒，所以 11.4 秒撐得過去，但鎖內那 15 秒沒有太多餘裕——這就是為什麼要有暖機看守與登入預熱。

### 睡的時候外面看到「江湖暫歇」，不是 502（2026-10-18）

Joy：「這可以線上不要 502，顯示伺服器維修中嗎」。做法是 `scripts/maintenance.py`：**在同一個埠（7861）上接管**，
於是隧道連得到來源、回的是我們自己的頁面——Cloudflare 只有在「連不到來源」時才塞它自己的 502，
來源真的回應了就原樣送出去。驗過（拿監控頁那條路試，不動遊戲）：外面收到的是 `HTTP/1.1 503`、
`retry-after: 30`、我們那一頁的 HTML，整份裡沒有 cloudflare 字樣。

- 狀態碼是 **503 ＋ Retry-After**，不是 200：這才是「暫時不能服務」，瀏覽器與爬蟲不會把它當成正式內容。
- `/api/` 回 JSON（`{"maintenance": true}`），其餘回那一頁：網頁每 10 秒打 `/api/main` 並解析 JSON，回 HTML 會在那邊炸開。
- 頁面每 30 秒自己探一次，伺服器一回來就跳回江湖，玩家不必自己重整。第 209 批起維修頁的探測程式改成外部檔 `/_maintenance/probe.js`（回 200，其他路徑照舊 503；回 503 的 script 瀏覽器不執行），頁面沒有 inline script。
- `--note "換電腦，約一小時"` 多寫一句給玩家看。
- **埠被佔著它就起不來**（`allow_reuse_address = False`）：Windows 的 SO_REUSEADDR 允許綁上一個已經有人在聽的埠、
  兩個行程分著收請求——維修頁要是這樣綁上 7861，玩家的請求會一半進遊戲、一半看到「維修中」（實機踩到：
  監控頁跟維修頁同時聽著 7899，外面看到的是維修頁）。寧可起不來，也不能從活著的伺服器手上偷走流量。
- `tianxia-sleep.ps1` 停完伺服器就把它開起來，`tianxia-wake.ps1` 與 `tianxia-ensure-up.ps1` 都會**先把它收掉**再開伺服器
  （兩個都要聽 7861，順序弄反伺服器綁不上）。
- 行程比對一律用「`-u <腳本>`」這個樣式，**不要加工作樹路徑**：`.venv` 的 `python.exe` 是啟動器，
  它開出來的真行程命令列寫的是基礎安裝那個 python 的路徑，要求路徑會整個漏掉（實機踩到：維修頁沒被收掉）。

### 睡／醒：要打遊戲、算圖，整疊停乾淨

```powershell
powershell -ExecutionPolicy Bypass -File C:\Users\User\.claude\tianxia-sleep.ps1   # 暫停賽季時鐘 → 停四支 python → 卸模型
powershell -ExecutionPolicy Bypass -File C:\Users\User\.claude\tianxia-wake.ps1    # 繼續賽季時鐘 → ensure-up → 暖機看守 → 驗證
```

- 睡的時候**隧道刻意留著**（44 MB／0.1%）：網址還在，外面看到的是維修頁（上一段），醒來不必重設。
- 賽季時鐘由腳本 pause／resume（見上一節），停的那一段不算進賽季。
- **公告要自己發**（Discord 中繼在 session 裡，腳本不碰它）。

## 怎麼備份資料庫

伺服器開著也可以備份。備份腳本用 SQLite 內建的線上備份，做出來的是一個獨立的 `.db` 檔，先驗過才放上去。備份先放在這台電腦的資料夾 `C:\Ray\tianxia-play\backup`，不上雲端（企劃者 2026-10-06 定）；之後要上雲，看下面「之後要上雲時怎麼改」。

**封存檔**（2026-10-31，審查 S-12）：開下一季時，上上季的傳聞與決戰回合紀錄會搬到資料庫旁邊的 `tianxia-archive.sqlite`（跟著 `TIANXIA_DB` 換名字），遊戲本身不再讀它、是備用的。備份腳本只備份主檔，要留著封存的資料就把這個檔一起複製走（換季之後做一次就好，它只在換季時變）。

**往來紀錄**（2026-11-06，介面重整）：玩家跟大勢人物說過的話記在資料庫旁邊的 `tianxia-talk.sqlite`，兩季以前的搬到 `tianxia-talk-archive.sqlite`（都跟著 `TIANXIA_DB` 換名字）。備份腳本只備份主檔，這兩個檔跟封存檔一樣自己複製走（伺服器開著也可以複製，最多少掉剛寫的那幾句）。丟了只是看不到舊的往來紀錄，遊戲照玩。

**正式站的每日備份與每日數字**（2026-11-25）：05:00 備份（多帶 mail、talk、archive、push、tale 這幾個旁檔，另開一份讀一次）、08:00 每日玩家數字貼 Discord，安裝步驟在 `scripts/daily_ops/README.md`。下面「每天自動備份」那一段是舊的寫法，以那份為準。

**手動備份**：換程式、收季、出事之前做。手動備份永遠留著，不會被刪。

```powershell
cd C:\Ray\專案\天下大勢
$env:TIANXIA_DB = "C:\Ray\tianxia-play\tianxia.db"
.venv\Scripts\python.exe scripts\backup_db.py --dest C:\Ray\tianxia-play\backup
```

成功會印：`已備份：C:\Ray\tianxia-play\backup\tianxia-manual-20261006-050000.db（結構第 2 版、帳號 3、角色 5、季 2、江湖史 120）`。失敗會印「備份失敗：…」，原因寫在後面。備份先寫成 `.partial`，驗過才改成正式的檔名，所以資料夾裡看到 `tianxia-…db` 的，都是驗過的。

**每天自動備份**：企劃者自己設一次就好。下面的 `schtasks` 是**給企劃者自己貼的**：它會改這台電腦的排程設定，PM 和其他 Claude session 不要代貼、不要代跑。

1. 開一個 PowerShell 視窗，貼下面這一段。排程設在每天早上 5 點，備份放 `C:\Ray\tianxia-play\backup`：

   ```powershell
   $py = "C:\Ray\專案\天下大勢\.venv\Scripts\python.exe"
   $script = "C:\Ray\專案\天下大勢\scripts\backup_db.py"
   $taskArgs = "`"$script`" --db C:\Ray\tianxia-play\tianxia.db --dest C:\Ray\tianxia-play\backup --tag daily --prune"
   schtasks /Create /TN "天下大勢每日備份" /SC DAILY /ST 05:00 /TR "`"$py`" $taskArgs" /F
   ```
2. 馬上試跑一次：`schtasks /Run /TN "天下大勢每日備份"`。然後到 `C:\Ray\tianxia-play\backup`，看有沒有一個 `tianxia-daily-…db`。
3. 之後在「工作排程器」程式裡，可以看到這個工作的「上次執行結果」：`0x0` 是成功，`0x1` 是失敗。
4. 在「工作排程器」找到這個工作，雙擊打開，**改兩個預設值**（`schtasks` 建出來的工作，預設在沒插電、或錯過時間的時候都不會跑）：
   - 「條件」分頁 →「電源」：取消勾選「只有在電腦使用 AC 電源時，才啟動這個工作」（英文介面：Start the task only if the computer is on AC power），也取消「電腦改用電池電源時停止」（Stop if the computer switches to battery power）。新建的工作預設兩個都是勾著的，筆電沒插電那天就不備份；中文字樣可能和這裡寫的略有出入，認得出電源那兩條就是。
   - 「設定」分頁：勾「若錯過排定的開始時間，儘快啟動工作」。電腦在 5 點關機或睡眠，那一天就不會備份，勾了之後開機會補跑。

- **只在這個使用者登入時才會跑**：上面的指令沒有 `/RU`，工作是用目前這個使用者的身分建的，登出或鎖在登入畫面時不會執行。這台試玩主機要一直保持登入。要改成沒登入也跑，得在工作的「一般」分頁選「不論使用者登入與否，都要執行」，會要你輸入 Windows 密碼，自己決定要不要。
- 每日備份只留最近 14 天每天一份，加最近 8 週每週一份，其餘自動刪掉；最新的一份不管多舊都會留著。手動備份和資料夾裡別的檔都不會被刪。
- 某一份舊備份刪不掉（被別的程式開著）時，其他能刪的照刪，腳本最後把刪不掉的檔一份一份列出來、印「刪舊備份失敗」，「上次執行結果」會是 `0x1`；今天的備份已經做好，隔天會再試。
- 資料夾裡有 `.bad` 結尾的檔，是驗證沒通過的備份，留著給人查原因（把檔案和那次印出的訊息給開發的人），不會被自動刪。資料庫自己壞掉時（腳本印「資料庫本身壞了」），複製到一半的檔也會留成 `.bad`，每天跑一次就多一份，壞掉修好之後記得自己清掉。
- **旁檔**（J 波，2026-11-08）：資料庫旁邊有 `<db>-identity.sqlite`（帳號綁定）、`<db>-support.sqlite`（客服單）時，`backup_db.py` 驗過主檔之後把它們一起備份成 `<備份檔名>-identity.sqlite`、`-support.sqlite`（同一個時間戳，例 `tianxia-daily-20261108-050000-identity.sqlite`；每做成一份多印一行「已備份旁檔：…」）。旁檔壞了留成 `.bad`、印警告，主檔照留、結果照樣成功。刪舊備份時一起刪同名的旁檔。兩個開關都關著時這兩個檔不會出現，什麼都不多印。`<db>-terms.sqlite`（條款同意紀錄，Joy 的條款包；第 206 批起註冊也寫它）也一起備份與還原（第 206 批合併時補進 `backup_db.py` 的名單 `SIDE_FILES`，`restore_db.py` 用同一個名單），備份檔名 `-terms.sqlite`；條款開關關著時不會出現。**`<db>-terms.sqlite` 一定要跟主資料庫一起帶**（備份、還原、搬機、換資料夾都一樣）：第 249 批起伺服器照它擋，旁檔一丟，所有帳號都查不到同意紀錄、全體變成要重新同意，會改東西的動作全部被擋（管理者除外）；伺服器啟動時會在 log 印一行 `!!! terms: ... side file lost or not copied? ...`，這時先停兩個程式、把旁檔放回主資料庫旁邊再開（看誰會被擋用 `scripts\list_terms_must.py`，見「開真人客服之前」第 2之3 步）。`<db>-yiwen.sqlite`（異聞）從第 247 批起也在 `SIDE_FILES` 裡：`backup_db.py` 一起備份成 `-yiwen.sqlite`、`restore_db.py` 一起還原；資料庫旁邊沒有這個檔時備份就跳過（還原時備份旁邊沒有、現在卻有的，照「怎麼還原」那一句改名留著、印警告）；異聞開關關著、或還沒有發掘者走過第一步時不會出現（第 251 批起第一次真的要寫才建：撞見了還沒走第一步也沒有這個檔）。客服單的截圖（客服自動受理第 215 批）放在資料庫旁邊的資料夾 `<db>-support-files/`（`<單號>/<序號>.png` 這種），`backup_db.py` 有就整夾複製成 `<備份檔名>-support-files/`（多印一行「已備份資料夾：…」）、刪舊備份時連資料夾一起刪；`restore_db.py` 一起還原，現有的改名成 `.pre-restore-<時間>` 留著。客服關著、沒人傳過圖時這個資料夾不會出現。
- 遊戲的資料庫換了位置（例如換到線上版資料夾），第 1 步要重貼一次，`/F` 會蓋掉舊的。
- 備份和遊戲資料在同一顆硬碟：硬碟壞掉時兩份一起沒。在還沒上雲之前，偶爾把 `C:\Ray\tianxia-play\backup` 整個資料夾複製到隨身碟或別台電腦。

### 之後要上雲時怎麼改

腳本不用動，只要把每天備份的目的地換成雲端硬碟的同步資料夾：

1. 決定同步資料夾，例如 `C:\Users\<你>\OneDrive\tianxia-backup`，或 Google 雲端硬碟電腦版的資料夾。
2. 自己貼下面這一段（一樣是企劃者自己貼）。雲端資料夾的路徑常常有空白（例如 `OneDrive - 公司`），**一定要照這個寫法**，把 `<你>` 換成你的使用者名稱：

   ```powershell
   $py = "C:\Ray\專案\天下大勢\.venv\Scripts\python.exe"
   $script = "C:\Ray\專案\天下大勢\scripts\backup_db.py"
   $taskArgs = "\`"$script\`" --db C:\Ray\tianxia-play\tianxia.db --dest \`"C:\Users\<你>\OneDrive - 公司\tianxia-backup\`" --tag daily --prune"
   schtasks /Create /TN "天下大勢每日備份" /SC DAILY /ST 05:00 /TR "\`"$py\`" $taskArgs" /F
   ```

   - 字串裡的雙引號要寫成 ``\`"``（反斜線、反引號、雙引號，三個字元連在一起）。這台電腦的 Windows PowerShell 5.1 把字串交給 `schtasks` 之前，會吃掉只寫 `` `" ``（反引號加雙引號）的那種引號，路徑就在空白處被切成好幾段，工作建得起來、每天卻跑錯；寫成 ``\`"`` 才會原封不動送到（2026-10-06 在這台電腦上，用一支只把收到的引數印出來的小程式代替 `schtasks` 試過：三種寫法裡只有這一種收到的 `/TR` 是完整、引號都在的）。
   - 上面「每天自動備份」那段本機指令的路徑沒有空白，引號被吃掉也不影響，所以不用改；只有目的地有空白才要用這個寫法。
   - `/F` 會蓋掉舊的排程，不會多出第二個。重貼之後，「工作排程器」裡的「條件」「設定」兩個勾（第 4 步）要再確認一次。
   - 貼完先看一眼：在「工作排程器」雙擊這個工作 →「動作」，「新增引數」裡 `--dest` 後面的路徑要有雙引號包著。
3. 馬上試跑一次：`schtasks /Run /TN "天下大勢每日備份"`，到雲端資料夾看有沒有 `tianxia-daily-…db`，再等雲端程式顯示同步完成。
4. 本機 `C:\Ray\tianxia-play\backup` 裡原本的備份留著，之後不會再被自動刪（保留規則只看目的地那個資料夾），要清就自己清。想兩邊都留，就另外建一個工作：`/TN` 換一個名字、`--dest` 各填各的。
5. 備份檔是單一個 `.db`、先寫成 `.partial` 驗過才改名，所以雲端程式不會同步到寫到一半的檔。雲端程式正在同步舊檔時，刪舊備份可能失敗：今天的備份已經做好，腳本會印「刪舊備份失敗」、「上次執行結果」是 `0x1`，隔天會再刪一次。

## 怎麼還原

1. **先停掉伺服器和假人程式**，兩個視窗各按 Ctrl+C。沒停掉的話，還原腳本會拒絕，什麼都不動。
   - 這個保護**只在 Windows 有用**：它靠的是 Windows 上還開著的檔案改不了名。在 Linux 或 macOS 上，改名不管檔案有沒有被打開都會成功，腳本攔不住，會把還開著的資料庫搬走。這台試玩主機是 Windows，沒問題；之後資料庫搬到別的系統上，要自己先確定兩個程式都停了。
2. 找到要還原的備份檔，然後：

   ```powershell
   cd C:\Ray\專案\天下大勢
   .venv\Scripts\python.exe scripts\restore_db.py <備份檔> --db C:\Ray\tianxia-play\tianxia.db
   ```
3. 成功會印「已還原：…」，以及「還原前的資料庫留在：…pre-restore-…」。原本的檔改了名留著。如果舊的資料庫旁邊還有 `-wal`、`-shm`、`-journal`（伺服器當機留下的），它們也一起改了名，腳本會把這些檔的路徑一個一個印出來。複製不過去（例如磁碟滿了）會印「還原失敗」，現在的資料庫一點都沒動。主檔還原好之後，腳本會找備份旁邊同一個時間戳的旁檔（`-identity.sqlite`、`-support.sqlite`、`-terms.sqlite`、`-yiwen.sqlite`，名單是 `backup_db.py` 的 `SIDE_FILES`）一起還原，現有的改名成 `.pre-restore-<時間>` 留著；備份沒有旁檔、現在卻有的，現有的會改名留著並印「警告：備份旁邊沒有同一個時間的旁檔…」；旁檔還原失敗只印警告，主檔已經還原好。
4. 照平常的方式開伺服器和假人。所有人都要重新登入一次。

**還原錯了、要退回去**：先停掉伺服器和假人，再把還原出來的檔移開，把舊的改名回去，**舊的 `-wal`、`-shm`、`-journal` 有印出來的也要一起改回去**（不然舊的資料庫會少掉還沒寫進主檔的最後一段）。以腳本印出的檔名為準，下面是例子：

```powershell
cd C:\Ray\tianxia-play
Rename-Item tianxia.db tianxia.db.restored
Rename-Item tianxia.db.pre-restore-20261006-050000 tianxia.db
Rename-Item tianxia.db.pre-restore-20261006-050000-wal tianxia.db-wal   # 腳本有印出 -wal 才做
Rename-Item tianxia.db.pre-restore-20261006-050000-shm tianxia.db-shm   # 腳本有印出 -shm 才做
```

**還原前的舊檔（`tianxia.db.pre-restore-…`）什麼時候可以清**：
- 確定還原回來的資料庫沒問題就可以清：大家照常玩過一天，而且還原之後的每日備份至少成功一次（備份資料夾裡有一份時間在還原之後的 `tianxia-daily-…db`）。
- 清的時候連它旁邊同名的 `-wal`、`-shm`、`-journal` 一起刪，例如 `Remove-Item C:\Ray\tianxia-play\tianxia.db.pre-restore-20261006-050000*`。
- 這些舊檔不在備份資料夾裡，保留規則不會自動刪它們，不清就會一直留著。

**每個月實際還原一次**，確認備份真的能用（線上架構設計 8.5）：

1. 拿最新的一份每日備份，還原到一個**練習用的檔**，不要還原到正式的那一份：

   ```powershell
   .venv\Scripts\python.exe scripts\restore_db.py <最新的每日備份> --db C:\Ray\tianxia-play\restore-drill.db
   ```
2. 再用這個練習檔開一個伺服器，看角色在不在。**另開一個新的 PowerShell 視窗**，三行都要打：

   ```powershell
   cd C:\Ray\專案\天下大勢
   $env:TIANXIA_DB = "C:\Ray\tianxia-play\restore-drill.db"
   .venv\Scripts\python.exe -u server.py --port 7899
   ```

   - 第二行一定要打。如果在剛做過手動備份的同一個視窗開，`$env:TIANXIA_DB` 還指著正式的 `tianxia.db`，開起來的就是正式資料庫。
   - 啟動時印的「資料庫：…」要是 `restore-drill.db`，不是就馬上 Ctrl+C。
   - 不加 `--share`：只在這台電腦上看，不開公開網址。
   - 正式的伺服器（7861）可以照常開著，兩邊用的是不同的檔、不同的埠。
   - 打開 http://127.0.0.1:7899，用平常的帳號登入（練習檔是正式資料的複本，帳號密碼都一樣），看角色、江湖史都在。
3. 看完在這個視窗按 Ctrl+C 停掉伺服器，再把練習檔刪乾淨：

   ```powershell
   Remove-Item C:\Ray\tianxia-play\restore-drill.db*
   ```

   - 結尾的 `*` 會一起刪掉 `restore-drill.db-wal`、`restore-drill.db-shm`（直接關視窗時常常留著），以及之前演練留下的 `restore-drill.db.pre-restore-…`。
   - 要先按 Ctrl+C 停掉，檔案還開著時刪不掉，會出現「正由另一個處理程序使用」。
   - 這個指令只會刪檔名開頭是 `restore-drill.db` 的檔，正式的 `tianxia.db` 不受影響。

**裝備一上線之後要退回舊程式**：先停伺服器和假人，再拿上線前的備份照上面還原。舊程式會把裝備庫裡的防具當成種類空白的兵器讀（畫面當兵器列、換得上手），身上的防具（`armor`）會被略過、下次存檔就丟了；資料庫版本沒變，所以舊程式打得開檔、不會報錯——不還原就退版，玩家的防具會悄悄不見。

**裝備二（坐騎）上線之後要退回舊程式**：同裝備一，先停伺服器和假人，再拿上線前的備份照上面還原。要退回的是裝備一那一版（`9c87ed96`）：它的 `Equipment.slot` 認得「mount」，但欄位表 `SLOTS` 只有武器、防具，表外的欄位一律當關著。所以身上騎著的那一匹（`PlayerState.mount`）、飽足提醒（`hunger_warned`）、馬市選單的旗標（`picking_market`）舊程式不認得，讀檔時略過、下次存檔就丟了——騎著的馬就這樣不見；裝備庫裡的馬不會丟，存檔照留，但舊程式不列、換不上、拆不了，看不見卻照樣佔裝備庫的格子（`rack_full` 算整個裝備庫的長度，滿了會擋住新東西）；路上的人照存檔裡排好的抵達時刻走到，抵達的時間不變；但出發時騎的馬的步調（`Journey.pace`）舊程式不認得、略過，它的 `atlas.road_spot` 反推位置時照沒騎馬的整段時間算，所以那一趟還在路上的人，輿圖上的路上標記會比實際位置靠前一些，中途改道、折返時算的半段路也會跟著歪——只影響那一趟，走完就沒事，不傷存檔。資料庫版本沒變，舊程式打得開檔、不會報錯——不還原就退版，玩家騎著的馬會悄悄不見、裝備庫裡的馬看不見又佔格子。

**裝備三（寶物與好馬）上線之後要退回舊程式**：同裝備一、二，先停伺服器和假人，再拿上線前的備份照上面還原。舊程式會略過身上的寶物（`treasure`）、寄放的東西（`held_gear`）與掉過寶物的人物，下次存檔就丟了；裝備庫裡的寶物看不到、但照樣佔格子（裝備一已經寫齊四種 `slot`，舊程式照欄位過濾；裝備二開發時實際驗過退回裝備一的情形，PM 2026-10-12 照它改正）；全服的名將贈禮名單（`general_gifts`）、天機蓋章（`tianji`）與懸賞榜上還沒交差的重賞（`Bounty.prize`，那幾張討伐交差時就不給寶物、良駒了）也會在下一次存季時丟掉。資料庫版本沒變，舊程式打得開檔、不會報錯——不還原就退版，玩家的寶物會悄悄不見。

**打造第一批（隱藏配方與防具）上線之後要退回舊程式**：資料庫版本沒變（第 4 版），舊程式打得開檔、不會壞檔：隱藏配方的發現記在 `gear_recipes` 裡「鑄|」開頭的列，舊程式不讀（名字欄是鍵本身，不佔名字空間）；角色存檔多的 `forge_manual`、裝備上的 `secret` 舊程式略過；名器照存檔裡的名字照穿照用，只是加成變回一般的；打出來的防具照穿（減損照算淬煉次數），打到一半的防具單子在讀檔時被舊程式當成不認識的種類清掉。退回去之後打造會照舊叫模型取名、登記一般配方。照慣例先停伺服器和假人、拿上線前的備份還原最乾淨，不還原也不會丟玩家的東西。

**打造第二批（神器）上線之後要退回舊程式**：這一批沒改資料庫結構（維持第 5 版；第 5 版是玩家傳第一批升的，要退到那一批之前看那一段），退回打造第二批之前的程式打得開檔、不會壞檔：神器原品的主人、定的名字、仿品數記在 `gear_recipes` 裡「鑄|」那幾列的 `data`，舊程式讀成名器那一筆、不認得神器；定了名的那一列名字欄是定的名字，舊程式照樣當它被佔，不會撞名。手上的原品、仿品照存檔的名字照用，只是加成變回一般三階上品，原品也拆得掉、交得了（舊程式不認 `original`）。三階素材的新來源跟著沒了，已經拿到的照留。照慣例先停伺服器和假人、拿上線前的備份還原最乾淨，不還原也不會丟玩家的東西。

**打造第三批（名將本命兵器）上線之後要退回舊程式**：這一批沒改資料庫結構（維持第 5 版），退回打造第二批的程式打得開檔、不會壞檔：本命兵器變成沒有 `secret` 的神器原品（舊程式不認 `Equipment.signature`，讀檔時略過），手上的那一把加成、「・神器」的階品、拆不得、交不得照舊（舊程式的 `original` 那幾支），名字照存檔寫的（舊程式不重寫它，joy 之後改的名字跟不上）；舊程式的 `forge_secrets.unnamed_originals`、`refresh_names` 都先看 `secret`，本命兵器沒有 `secret`，所以不會出現在「等著定名」裡、名字也不會被神器那一列改掉。本命兵器的歸屬（`WorldState.signature_arms`）與這一季打贏名將的次數（`PlayerState.figure_wins`）舊程式不認得，下一次存季、存角色就丟了：這一季那位名將可能再給一次，已經收了的季（`seasons` 表裡舊的那幾列）不受影響，只是神器譜上本命兵器那幾行（舊程式不讀）看不到。照慣例先停伺服器和假人、拿上線前的備份還原最乾淨，不還原也不會丟玩家手上的東西。

**玉璽一（玉璽碎片）上線之後要退回舊程式**：資料庫版本沒變（第 5 版），舊程式打得開檔，但**會丟碎片**：舊程式讀 world 那一列時略過不認得的 `seal`、`seal_duels`，下一次寫入就整個沒了（誰持有哪一片、密鹽、單挑都不在了）；角色身上的 `heirloom`、`seal_seen`、`seen_real` 也一樣。**更糟的是拿過「奪璽」戰報的角色**（戰報的 kind 是 `seal`，舊程式不認得）：舊程式讀不進他的存檔，會把它備份起來、替他開一個新角色（「舊存檔的格式已不相容」）——人整個重來，不只是丟碎片。所以退版一定要停伺服器和假人、拿上線前的備份還原；不還原的話，再升回新程式時七片全部回到未現世。

**大勢平衡（trend-balance）上線之後要退回舊程式**：不改資料庫結構、不改內容，退回去打得開檔。規則關著的季照舊：遊歷打贏推的大勢不照季長縮放、黃巾聲勢推過 60 當下就開黃巾決戰；已經累積的零頭（`trend_accum`）照舊留著用。週末設定（第一季規則開著）兩邊一樣。

**玉璽二（天命之爭）上線之後要退回舊程式**：資料庫版本沒變（第 5 版），但舊程式會丟天命之季的章（`mandate`、`mandate_result`、登記的 `mandate_season`、`mandate_pending`）：正在跑的天命之季會變回一般季（提前收季、璽動照 7%、天命之爭從時刻表消失）。退版一定要停伺服器和假人、拿上線前的備份還原。

**挑戰大勢人物每季都有上線之後要退回舊程式**：先試緊急開關——`content/config.json` 加一行 `"figure_challenge_every_season": false`，兩個程式重開：第一季以外的季沒有挑戰鈕、不閉門、求見照 `talk_at`、聲威不回、虛擬玩家照常出手、輿圖跟以前一樣（已經記下的 `bocai_defeated` 留著）。真的要退版：資料庫結構沒變（第 5 版），舊程式打得開檔；`PlayerState.figure_rare_drops`、`trend_accum` 的 `regen:`、`lost:` 鍵、14 天的季寫進去的 `WorldState.figures` 舊程式都不讀或略過；退版前先把 `content/config.json` 裡這一批新的設定（`figure_challenge_every_season`、`figure_prestige_regen`、`figure_daily_loss_cap`、`figure_rare_cap`、`figure_treasure_cap`）拿掉，`content/figures.json` 的 `out_flag` 跟著程式一起退——舊程式的 `Config`、`FigureDef` 不認得這些欄位，讀設定就會報錯。`tier3_per_figure` 退回 2 照舊程式的值。照慣例先停伺服器和假人、拿上線前的備份還原最乾淨。

## 帳號綁定與客服（J 波，2026-11-08；兩個開關都預設關，AA 波 2026-11-20 起 week7、season21 開著客服的真人那一半）

**帳號綁定（identity）的金鑰**：開關 `identity.enabled` 要打開，主機還要放 `.local/identity.json`，內容一行 `{"key": "<至少 16 字的亂數>"}`。可以這樣生：

```powershell
.venv\Scripts\python.exe -c "import json, secrets, pathlib; p = pathlib.Path('.local/identity.json'); p.parent.mkdir(exist_ok=True); p.write_text(json.dumps({'key': secrets.token_urlsafe(32)}), encoding='utf-8') if not p.exists() else print('已經有了，不蓋')"
```

（不要用 PowerShell 5.1 的 `Set-Content -Encoding utf8` 寫：它會加 BOM，伺服器讀不進來就當關著。）

- `.local/` 在 `.gitignore` 裡，**不進版控、不貼給任何人**；讀不到這個檔就當開關關著（`/api/identity/gate` 回 404、登入頁不變）。
- **金鑰不要換**：Email、手機是用它算雜湊存的，換了舊的就對不上。跟資料庫一起另外備份一份到安全的地方。
- 開之前先查一次正式資料庫有沒有名號以 `id:` 開頭、或叫客服、官方、管理員、GM 的舊角色（開關只擋新取的名號）。
- 哪幾條登入的路出現在登入頁，看設定覆寫的 `identity.ways`（預設空；可以放 `line`、`google`、`email`、`phone`）。只想關某一條，就把它從 `ways` 拿掉、兩個程式重開。

**開 LINE、Google 登入（K 波第 202 批）**：
1. 先到 LINE（LINE Login channel）、Google（OAuth 用戶端）的後台登記回呼網址：`<redirect_base>/auth/line/callback`、`<redirect_base>/auth/google/callback`（例 `https://tianxiadashi.com/auth/line/callback`）。沒登記，對方會擋下來。
2. `.local/identity.json` 在 `key` 旁邊加兩欄（只加要開的那一家）：`{"key": "…", "line": {"client_id": "…", "client_secret": "…"}, "google": {"client_id": "…", "client_secret": "…"}}`。同樣不要用 `Set-Content -Encoding utf8` 寫（BOM）。
3. 設定覆寫裡設 `identity.redirect_base` 寫這台對外的網址（正式機 `https://tianxiadashi.com`；企劃者的測試環境寫它自己的，各寫各的），`identity.ways` 加 `line`、`google`。`redirect_base` 是空的、或缺那一家的 `client_id`、`client_secret`，那一家的鈕就不出現。
- 查不到帳號的人先留在旁檔的 `pending`（30 分鐘），建角色成功那一下才開帳號；開帳號跟密碼註冊共用同一份註冊限制（同一個來源一小時 5 個）。
- 只想關第三方：從 `ways` 拿掉 `line`、`google`，或從 `.local/identity.json` 拿掉那一家的兩欄。

**Google 登入的金鑰與備份（現況，2026-11-30 補）**：
- 設定：`content/profiles/season21.json`、`week7.json` 現在都是 `"identity": {"enabled": true, "ways": ["google"], "redirect_base": "https://tianxiadashi.com"}`；`content/config.json` 那一層沒寫，照 `tianxia/core/tuning/identity.py` 的預設關著。
- 主機的 `.local/identity.json` 要有：`key`（至少 16 字的字串，`tianxia/core/identity_base.py` 的 `read_key`），加上 `google` 底下的 `client_id`、`client_secret` 兩欄（都要是不空的字串，`tianxia/features/identity/oauth.py` 的 `secrets`）。identity 算不算開著看 `identity_base.on`：開關開著**而且** `key` 讀得到；Google 鈕畫不畫看 `oauth.ready`：`ways` 有 `google`、`redirect_base` 不空、那兩欄都在（`routes.gate_info` 只列 ready 的那幾家）。
- **備份不帶 `.local/`**：手動備份與每日備份都是 `scripts/backup_db.py`，它只備份主資料庫、`SIDE_FILES` 那幾個旁檔、`<db>-support-files/` 夾與同一層的 `looks/`（自建形象與招式的圖，2026-12-26 起；`SIDE_DIRS`），`.local/` 底下的檔一個都不抄（`scripts/daily_ops/README.md` 也寫了「每日備份不帶 `.local/`」）。所以換機器、重灌、搬資料夾，**要另外把 `.local/identity.json` 搬過去**，平常也另外找安全的地方存一份。
- 丟了（或讀不到、格式不對）會怎樣：
  - identity 整包算關著（`identity_base.on` 回假）：identity 的路由一律 404（`/api/identity/gate`、`/api/identity/start`、`/auth/google/callback`……，不用登入的路由第一行就是 `gate`；要登入的路由先查登入、沒登入回 401，登入了才過 `gate` 回 404），登入頁不畫 Google 鈕。
  - **用 Google 開的帳號沒有密碼**（`/api/identity/character` 用 `accounts.create_without_password` 開，帳號鍵是 `id:<n>`），密碼登入那條路找不到他們，所以登不進來；在設定裡補設過密碼的（`/api/identity/password/set`）照樣用那一組帳號密碼登得進。把 `identity.enabled` 關掉、或退回沒有 identity 包的程式，結果一樣。
  - 只剩 `key`、`google` 那兩欄沒了：identity 照開，但 Google 鈕不畫，`/api/identity/start` 回 404，Google 帳號一樣登不進。
  - **生一把新的 `key` 頂替**：Google 帳號登得回來（`logins` 存的是 Google 給的身分原文，`accounts.login_key` 照原文查，不經金鑰），但 Email、手機綁定的雜湊（`identity_base.subject_hmac`）全部對不上，解綁之後 30 天內不能拿同一個身分開新帳號那一道（`identity/binding.py` 的 `subject_hash`）也認不出以前解綁的；Email、手機登入存的身分本身就是舊 `key` 的雜湊，換了新的那兩種方式也查不回原帳號（現在只開 Google，暫時碰不到；以後開了這一條就是最重的）。新的檔也要留著 `google` 那兩欄，只寫一個 `key` 的話 Google 鈕不畫。所以丟了先找存的那一份放回去，不要先生新的。

**開 Email、手機驗證碼登入（K 波第 203 批）**：
- `.local/identity.json` 要有 `key` 與 `turnstile_secret`（Cloudflare Turnstile 的 secret；網站金鑰是設定的 `identity.turnstile_site_key`）。伺服器端驗的時候 siteverify 回的 action 要等於設定的 `identity.turnstile_action`（預設 `identity_code`），Turnstile 元件那邊的 action 要寫一樣的。
- **正式機的 `identity.fake_services` 一定要是 `false`**：開著時用假的寄送（不真的寄，只記在行程裡）與假的 Turnstile（L 波起不看 token、一律放行），只給開發、測試、QA 用。L 波起的擋法：開著時伺服器啟動一律印一行「警告：identity.fake_services 開著（假的簡訊、Email 與 Turnstile），正式機必須關。」；**`TIANXIA_PUBLIC_URL` 是正式網域（`tianxiadashi.com`、`www.tianxiadashi.com`）就拒絕啟動**（印原因後結束）。其他網址或沒設照常起，所以企劃者的測試環境（season21）可以開假寄送驗驗證碼登入。開正式伺服器照舊一定設 `TIANXIA_PUBLIC_URL=https://tianxiadashi.com`，這道擋才有用。
- **Turnstile 網站金鑰**：設定的 `identity.turnstile_site_key` 沒設時，驗證碼那一頁不載 Cloudflare 的 script、不畫 Turnstile 格子；本機 QA 開 `fake_services` 不用設金鑰（假的 Turnstile 一律過）。正式機要設網站金鑰、`.local/identity.json` 放 `turnstile_secret`，`fake_services` 關。CSP 已經放行 `https://challenges.cloudflare.com` 的 script。
- 簡訊（三竹）、Email（Resend）的寄送服務商**還沒接**，`.local/identity.json` 也還沒有它們的金鑰欄位；接上之前正式機一律用 `NoSender`，一寄就回「現在無法寄送」，不會亂寄。接上那一批再補這裡的欄位。
- 全服分池上限在設定的 `identity.sms_caps`、`identity.mail_caps`（池 → [每天, 每小時]，預設 login 400/100、bind 300/75、anon 200/50），照服務商額度調；滿了記在旁檔，M 波第 208 批起同一格一小時最多通知一次：推播給管理者名單上每個名號綁的帳號（有訂推播才收得到），**管理頁「現在」那幾格底下會多一行**「驗證碼全服上限到了：…起暫停寄送。」（列 24 小時內的）。一號一分鐘、每日、來源那幾種滿了不通知。
- **綁定通知（M 波第 208 批，選填）**：`.local/identity.json` 可以在 `key` 旁邊加一把 `notify_key`（至少 16 字的亂數，跟 `key` 不要同一把；生法同上，把 `'key'` 換成 `'notify_key'`、改成讀舊檔再加一欄）。有它才把綁定時的 Email、手機加密另存一份，綁、解綁、補設密碼、忘記密碼時寄通知；沒有就只寫遊戲裡的「帳號」紀錄、不寄。**這一把也不要換**：換了舊的密文解不開，等於那些人收不到通知（重新綁一次就好）。只想停通知：拿掉 `notify_key`、兩個程式重開。只有這一批以後、用綁定流程綁的才存得到號碼。
- `fake_services` 開著時，寄通知那一下 `server_out.log` 會印一行「identity 通知 <provider> <遮罩過的號碼>：<內文>」給 QA 看（驗證碼不會印進 log）。
- 緊急開關：`identity.enabled`，或從 `ways` 拿掉 `email`、`phone`（只關這兩條）。

**綁手機才能用（`identity.phone_gate`，L 波第 205 批，預設關）**：開著時截殺、掛通緝、揭與交玩家掛的單、贈物、切磋與論武、形象市集上架與買、商城購買、封測元寶要先綁手機（名單在 `identity.phone_required`）。**等簡訊寄送真的接上之後才開**：沒接之前沒人綁得了手機，一開等於這些功能全部鎖死。關掉（設 `false`、兩個程式重開）就回到原本的樣子，逐位元組一樣；開閘時帳本會多出 `grant:beta:phone:<…>` 的 0 元寶列，關掉也留著無害。

**帳號綁定的管理者工具（L 波第 204 批）**：identity 開著時管理頁有三個工具：看某個帳號的綁定與時間（`identity_view`）、幫他解綁某一種（`identity_unbind`；密碼不從這裡拿掉）、刪帳號（`identity_delete`：刪 `accounts`、`logins`、`sessions` 列，所有裝置登出、**不能復原**；名號仍被占住、錢包留著；不能刪自己）。管理頁「重設密碼」那一塊找到帳號後會列綁定；M 波第 208 批起解綁、刪帳號做完會自己重找那一列（刪掉的就不見了）。

**identity 開著時管理者要用密碼登入（M 波第 207 批）**：管理者要**用帳號密碼登入、6 小時內登入或重驗過**才有管理者權限；用驗證碼或 LINE、Google 進來的、或密碼登入超過 6 小時的，管理頁與管理者工具都當成不是管理者（回話一模一樣，不會提示原因）。用驗證碼進來的事後在設定裡重驗也拿不回，要登出、用密碼重新登入。名單上的帳號（管理者、客服名單）**密碼至少 12 字**（註冊、改密碼、補設、忘記密碼、管理頁重設、`scripts/set_password.py` 都要；現有的短密碼照樣登得進去，但開 identity 之前最好先用 `set_password.py` 換成 12 字以上）。identity 關著時一個字不變。管理者幫人重設密碼之後，identity 開著時那個帳號 72 小時（`identity.reset_hold_hours`）不能花元寶、贈物、上架或買市集、綁新的登入方式，遊戲紀錄會寫一則給本人看；回給管理者的字不變。

**CSP 標頭（L 波第 213 批，整站、不是開關）**：伺服器每個回應都帶 `Content-Security-Policy`（只准載自己網域與 Cloudflare Turnstile 的 script、不准 inline 的程式）。線上要是哪一頁被擋（主控台有 `Refused to …`、按鈕沒反應），緊急做法是 **revert 那一筆**（`efe6ac12b`，`server.py` 的 `CSP` 常數與那一個 middleware）再重開兩個程式；`web/battle.js` 與兩支公開頁 script（`web/zhuan_page.js`、`web/tale_page.js`）的搬家留著也沒事。資料庫、存檔、旁檔都不動，季中能換。維修頁（`scripts/maintenance.py`）是另一支行程，不帶這個標頭。第 209 批起同一個 middleware 多送 HSTS（`max-age=31536000; includeSubDomains`，不加 preload）、`Referrer-Policy`、`nosniff`，CSP 多 `frame-ancestors 'self'`（只准同源：遊戲裡「戰記 ›」用 iframe 嵌自家 `/zhanji`，`'none'` 連它也擋，第 P 波修）；要退就 revert `4cac6269c` 那一筆裡 `server.py` 的 CSP 段（維修頁的探測檔是同一筆的 `scripts/maintenance.py`），HSTS 瀏覽器已經記住的一年內照樣只走 https。

**客服人員名單怎麼設**：客服認帳號，不認名號。**一律寫帳號的數字編號（`accounts.id`），而且只寫已經存在的帳號**（寫法、放哪、怎麼查編號看下面「開真人客服之前」第 1 步）。三個來源合起來：
- `.local/support.txt`（跑線上伺服器的那份程式旁邊的 `.local/`）：一行一個編號，`#` 開頭是註解；改了不用重開（照修改時間重讀）。
- `TIANXIA_SUPPORT=7,12`（逗號分隔，臨時用；要重開）。
- 設定檔的 `support.staff`（要重開）。

名單上的人（不是管理者）登入之後，設定抽屜頂上有「客服單 ›」，進 `/admin` 看到的是客服頁，管理者工具與 `/api/admin*` 一條都打不過。**管理者本人不自動算客服**：沒列進名單的管理者沒有客服頁；列進名單的管理者從設定抽屜「管理者工具 ›」進管理頁，頂上那一列多一顆「客服單 ›」，點了進客服頁（網址換成 `/admin#support`，重新整理也留在客服頁；直接開這個網址也一樣），客服頁頂上有「‹ 管理者工具」回去（第 228 批；以前管理者列進名單畫面上也沒有入口）。客服要**用帳號密碼登入、登入 6 小時內**（`identity.staff_hours`）才有客服權限，細節看「開真人客服之前」。客服單存在 `<db>-support.sqlite`（有人送單才建），截圖在 `<db stem>-support-files\`（有人附圖才建），備份還原見上面「怎麼備份資料庫」「怎麼還原」的旁檔那一句。

**緊急開關**：`identity.enabled`、`support.enabled` 設 `false`、兩個程式重開，就回到原本的行為；兩邊都沒有存檔欄位、不改資料庫結構（現在是第 10 版，見「現在是第 10 版」那一節），季中能換，旁檔留著不讀。**只關客服**：設定覆寫檔（`content/profiles/season21.json` 或 `week7.json`，線上用哪一份改哪一份）的 `support.enabled` 設 `false`、兩個程式重開；客服旁檔與截圖夾留著不讀，再打開時單與截圖都還在。

### 客服的橋（第 217 批）

橋把新單、玩家再回、找真人、補的截圖貼到 Discord 的 #客服（只讀客服旁檔、不寫；規則見 `tianxia/features/support/README.md`「主機端」）。要先在 `.local/support.json` 寫好 `discord_webhook`（與找真人要點的 `mention`）；沒寫就只記 log、不貼。跟 `server.py` 用同一個 `TIANXIA_DB`。

**開橋之前**：橋貼到 Discord 的東西第 250 批已經寫進隱私權條款第三條（`2026-11-v2`）；**條款 `2026-11-v2` 上線之後才開橋**（上線那天的順序在「開真人客服之前」第 3 步）。2026-11-30 起橋記下 Discord 的訊息 id（進度檔 `posted`），單到期刪了、貼滿一年就由橋刪掉那幾則；人在 #客服 打的字照舊要人工清。

1. **第一次開之前先試一輪、把舊單記成貼過**（進度檔不在時會把現有的單全部當新單貼一次）：
   `& "C:\Ray\專案\天下大勢\.venv\Scripts\python.exe" -u "C:\Ray\專案\天下大勢\scripts\support_bridge.py" --once --dry-run --db <線上資料庫檔> --log C:\Ray\tianxia-support\bridge.log`
   `--db` 是跟 `server.py` 同一個主資料庫檔（橋自己找旁邊的 `<db>-support.sqlite`）；沒帶 `--db` 照這個終端機的 `TIANXIA_DB`，也沒設就讀預設的 `<repo>\saves\tianxia.db`（`support_bridge.py` 的參數預設值）。線上的庫不在預設位置，所以一定帶 `--db`（或先在同一個終端機設好 `TIANXIA_DB`）；下面第 2 步的 `Start-Process` 也一樣，沒帶 `--db` 就吃這個終端機的 `TIANXIA_DB`。
   印出的 `NEW 12（只記不貼）` 那幾行就是記成貼過的；進度在 `.local/support_bridge.json`。
2. **分離開**（跟伺服器一樣用 `Start-Process`、一定加 `-u`、記下 PID）：
   `$p = Start-Process -PassThru -WindowStyle Hidden -FilePath "C:\Ray\專案\天下大勢\.venv\Scripts\python.exe" -ArgumentList "-u","C:\Ray\專案\天下大勢\scripts\support_bridge.py","--log","C:\Ray\tianxia-support\bridge.log" -WorkingDirectory C:\Ray\tianxia-support -RedirectStandardOutput C:\Ray\tianxia-support\bridge-out.log -RedirectStandardError C:\Ray\tianxia-support\bridge-err.log; $p.Id`
   `bridge-out.log` 每 5 分鐘一行 `ALIVE`（橋還活著）；`bridge.log` 只有 `NEW`、`REPLY`、`HUMAN`、`FILE` 四種行。貼不出去連續 10 輪會在 `bridge-err.log` 寫一行，webhook 壞了（4xx）也寫在那裡。
3. **停**：`taskkill /PID <上面那個 PID> /T /F`。停了遊戲照常，玩家照樣送單；再開會從進度檔接著貼（停著的那段時間的單會補貼）。
- 緊急開關：停橋；或拿掉 `discord_webhook`（只記不貼、進度照走，之後補上也不補貼舊的）。資料庫、存檔、旁檔都不動，季中能換。

### 客服官（第 216、218 批）

客服官是一個 Claude Code session，替客服先回單（自動回覆）、要真人的轉到 `#客服`；它的手只有 `scripts/support_cli.py`（打 Bearer）。規則見 `tianxia/features/support/README.md`「客服官、找真人、自動結單」與「主機端」。

**開客服官之前**：隱私權條款第三條的 AI 那一句（「給誰」，現在寫了「不送到外部 AI 服務」）要先改、而且要換條款版號（見「開真人客服之前」第 2之2 步）。

1. **開 token**：`.local/support.json` 寫 `{"bot_token": "<至少 32 字>"}`（跟 `discord_webhook`、`server_url`、`mention` 同一個檔；值不寫進任何文件、不貼進任何頻道），設定檔寫 `support.bot_account`（寫帳號的數字編號 `accounts.id`，理由同客服名單；登入名也認、名號不認）。`bot_token` 伺服器照檔的修改時間重讀；設定檔照舊要重開伺服器才讀得到。
2. **建工作夾**：先建 `C:\Ray\tianxia-support`，再
   `& "C:\Ray\專案\天下大勢\.venv\Scripts\python.exe" "C:\Ray\專案\天下大勢\scripts\support_session_init.py" C:\Ray\tianxia-support`
   （範本在 `docs/support/session/`；已經在的檔不蓋，重跑安全）。
3. **匯出知識**（改版資訊、FAQ、玩法說明三樣；改版、改 FAQ 之後重跑）：
   `& "C:\Ray\專案\天下大勢\.venv\Scripts\python.exe" "C:\Ray\專案\天下大勢\scripts\support_knowledge.py" C:\Ray\tianxia-support`
4. **填空**：工作夾裡 `CLAUDE.md` 的 `<填>`（頻道 ID、白名單的 Discord ID），與 `start.cmd` 的 `TIANXIA_DB`（線上那份資料庫的路徑，跟 `server.py` 同一個；沒填 `start.cmd` 會停下不開）。
5. **開、停**：雙擊 `start.cmd` 開（橋在背景、PID 在 `bridge.pid`）；`stop.cmd` 停。企劃者要先做的五樣看 `docs/superpowers/discord/客服官-設定.md`。
- **金鑰檔不能放進工作夾**：客服官讀得到工作夾裡每一個檔（Claude Code 本來就放行工作夾裡的唯讀指令）；`support_session_init.py` 遇到 `--config` 指進工作夾會拒絕。
- 緊急停用：拿掉 `bot_token`，或清掉 `support.bot_account`（token 路一律 404，玩家照常送單、真人客服照常回）。資料庫、存檔都不動，季中能換。

### 開真人客服之前（企劃者 2026-11-19「這一波落地後先開真人客服」）

AA 波（2026-11-20）起 week7、season21 兩份設定覆寫檔開著 `support.enabled`，只開真人那一半：`support.bot_account` 空著（沒有客服官、沒有自動回覆、沒有「找真人」鈕）、identity 關著、Discord 的橋不開。自動受理那一半（客服官、橋）還沒開，開法在上面兩小節；橋第 250 批起照下面第 2之4 步在條款 `2026-11-v2` 上線之後開（企劃者 2026-11-22「要，上線時一起開橋」）。

**1. 名單檔先放好**
- **檔放哪**：跑線上伺服器的那份程式旁邊的 `.local\support.txt`（伺服器在 `C:\Ray\專案\天下大勢` 跑，就是 `C:\Ray\專案\天下大勢\.local\support.txt`；程式照 `tianxia/content.py` 的 `LOCAL_DIR`，就是程式所在那份 checkout 的 `.local`）。資料庫所在的資料夾（`TIANXIA_DB` 指的地方，例 `C:\Ray\tianxia-play`）**不是**，放那裡不會被讀。
- **一律寫帳號的數字編號（`accounts.id`），而且只寫已經存在的帳號**，一行一個。整行是數字的只當編號；不是數字的會當登入名比對（不分大小寫）。寫登入名有一個洞：名單上寫了一個還沒註冊的登入名，誰先用那個名字註冊誰就是客服（看得到所有客服單、帳號資料與元寶帳本）。帳號改不了登入名、編號也不會變，所以寫編號。名號不認。
- **第一行放一行 `#` 開頭的註解**（例 `# 客服名單：一行一個帳號編號`）：這個檔照 UTF-8 讀、不去 BOM，用 Windows 記事本存成「UTF-8（含 BOM）」時第一行前面會多三個位元組，第一行寫的編號就對不上；第一行是註解就沒事。也可以存成不含 BOM 的 UTF-8。
- **怎麼查編號**（唯讀，不改資料庫；伺服器開著也可以查）：在 `C:\Ray\專案\天下大勢` 開 PowerShell，`<資料庫檔>` 換成線上那份（跟 `server.py` 同一個 `TIANXIA_DB`），`<登入名>` 換成客服那個帳號登入時打的名字：
  ```powershell
  .venv\Scripts\python.exe -c "import sqlite3, sys, pathlib; c = sqlite3.connect(pathlib.Path(sys.argv[1]).resolve().as_uri() + '?mode=ro', uri=True); print(c.execute('SELECT account_id, display FROM logins WHERE provider = ? AND subject = ?', ('password', sys.argv[2].strip().lower())).fetchall())" <資料庫檔> <登入名>
  ```
  印出 `[(7, 'JoyQA')]` 的 `7` 就是編號；印 `[]` 是沒有這個帳號（先註冊或用 `scripts/set_password.py` 建好再查）。登入名存在 `logins` 表（`accounts` 表沒有登入名那一欄）。
- **改這個檔不用重開**（伺服器照檔的修改時間重讀）；另外兩個來源（設定檔的 `support.staff`、環境變數 `TIANXIA_SUPPORT`）要重開兩個程式才算數，寫法一樣寫編號。

**2. 客服的登入**
- **客服要用帳號密碼登入，而且 6 小時內登入過**（`identity.staff_hours`）。identity 關著時所有 session 都是帳號密碼登入，權限只看這個 session 是不是 6 小時內建的（`identity_base.staff_session_ok` 關著那一支），所以真人客服可以單獨先開，不必等帳號功能。
- **超過 6 小時**：登入本身還在（cookie 能活 30 天），設定抽屜的「客服單 ›」照樣亮著，點進去只會看到一行「讀不到客服單，請按重新整理；還是讀不到，請登出再用帳號密碼登入一次（客服的登入每隔幾小時要重來）。」。登出、再用帳號密碼登入一次就好。（identity 打開之後，用驗證碼或 LINE、Google 進來的 session 也進不了客服頁，標題下另有一行請他改用帳號密碼重新登入。）
- **客服帳號的密碼**用 `scripts/set_password.py <登入名>` 設（它自己產生一組 12 字的亂數密碼、寫到 `.local\<登入名>_password.txt`，不印在畫面上）。identity 關著時密碼只要 6 字，但名單上的帳號看得到所有人的單與帳本，一律照 12 字以上設，不要用自己挑的短密碼。
- 名單上的管理者怎麼進客服頁，看上面「客服人員名單怎麼設」。
- **替客服建角色時名號可以含「客服」**：`scripts/set_password.py <登入名> --character <名號>` 不經擋名號那條檢查（第 240 批起玩家建角色、易名帖都擋像官方的名號，主機這支不擋）。

**2之1. 先看有沒有人已經叫像官方的名號**（第 240 批，企劃者 2026-11-20「現在就擋」）
- 上線前在主機的 `C:\Ray\專案\天下大勢` 開 PowerShell 跑（`<線上資料庫檔>` 換成跟 `server.py` 同一個 `TIANXIA_DB`）：
  ```powershell
  .venv\Scripts\python.exe scripts\list_staff_like_names.py <線上資料庫檔>
  ```
  唯讀（sqlite `mode=ro` 開檔、不跑遷移、不改資料），伺服器開著也可以跑；一行印一個名號、最後一行印共幾個，只印名號。打不開（路徑打錯、不是資料庫）印一句、結束碼 1。
- 有人已經叫這類名號（含客服、官方、管理員、系統、營運這類字或獨立的 GM）：他登入、玩都照舊，只是不能再用易名帖改成另一個這類名字。要不要請他改名由企劃者決定。
- 緊急開關：設定覆寫檔寫 `"staff_names_on": false`、兩個程式重開，像官方的名號就全部不擋（連帳號綁定開著時的客服、官方、管理員、GM 也不擋）；平常不要關。

**2之2. 條款 2026-11-v2 的上線日**（第 241 批，企劃者 2026-11-20「現在就出新版條款」）
- **部署條款 2026-11-v2 的那一天**，把 `tianxia\features\terms\content\terms.json` 的 `published`、`docs.terms.updated` 與 `docs.privacy.updated`（現在都寫 `2026-11-21`，是預定日；第 244 批隱私權條款補了客服單，日期一起寫成這一天）改成真的上線那一天。
- **期限從 `published` 起算**：預設是 15 天考慮期（`terms.update_must` 預設關，第 246 批；企劃者 2026-11-21 下午「這次用 15 天考慮期」，跟使用條款第九條一致；兩份設定覆寫檔沒寫就是考慮期）。期限是 `published` 那天臺灣 0 點起 15 天（`terms.grace_days`）：`published` 填早了期限跟著縮短，上線比 `published` 晚超過 15 天就沒有人會被問，所以**一定要改成真的上線那一天**。
- **上線那一刻會怎樣**：同意過舊版的人在期限以前每次登入進遊戲都會看到改版那一層（寫著「某天以前沒有表示反對，就視為接受新版」、列這次改了什麼），三顆鈕：同意、稍後再看、我不同意；按稍後再看只關掉這一次，過了期限就不再跳、視為接受。從沒同意過的人照舊一定要按同意。第 249 批起伺服器也擋：一定要按同意而還沒按的人（不是管理者），會改東西的動作伺服器回「請先看過並同意使用條款與隱私權條款……」那一句、畫面跳一行提示，讀取照常；考慮期內按「稍後再看」的人不擋。誰會被擋看下面第 2之3 步，細節看 `tianxia/features/terms/README.md`「伺服器端擋」。
- **要強制才開**（給以後大改的版，開之前先問法律專業）：在設定覆寫檔（`content/profiles/season21.json` 或 `week7.json`，線上用哪一份改哪一份）把 `terms` 那一格（現在是 `"terms": {"enabled": true}`）改成 `"terms": {"enabled": true, "update_must": true}`、兩個程式重開：同意過舊版的人進遊戲先看到改版那一層（開頭是改版那一句、沒有「稍後再看」），按了同意才關得掉；這時期限用不到 `published`，但它仍是條款頁上印的生效日。改回考慮期就把 `update_must` 拿掉（或寫 `false`）、重開。
- `scripts/support_bridge.py`（把單貼到 Discord）第 250 批已經寫進 `2026-11-v2` 的隱私權條款第三條，**條款 `2026-11-v2` 上線之後才開橋**（下面第 2之4 步）。之後要開客服官（自動受理）**之前**，隱私權條款第三條的 AI 那一句（「給誰」，現在寫了「不送到外部 AI 服務」）要先改，而且要換條款版號（`version` 與 `published`）。
- 這個檔照修改時間重讀，改了不用重開伺服器。

**2之3. 先看有多少帳號會被伺服器擋**（條款第 249 批，企劃者 2026-11-21「照這個做，兩處可以動」）
- 上線前在主機的 `C:\Ray\專案\天下大勢` 開 PowerShell 跑（`<線上資料庫檔>` 換成跟 `server.py` 同一個 `TIANXIA_DB`；設定照這個終端機的 `TIANXIA_PROFILE`，沒帶是 season21，跟伺服器同一份）：
  ```powershell
  .venv\Scripts\python.exe scripts\list_terms_must.py <線上資料庫檔>
  ```
  唯讀（主資料庫與 `<db>-terms.sqlite` 都用 sqlite `mode=ro` 開、不跑遷移、不建檔），伺服器開著也可以跑。一行一個 `<登入名>　最後同意：<版號或「沒有」>`，管理者後面多「　管理者，不擋」，最後一行 `共 N 個`（含管理者那幾行）；條款關著印「條款關著：伺服器什麼都不擋。」；打不開印一句、結束碼 1。
- 列出來的多半是條款功能打開之前就有的老帳號：他們下次進遊戲按一次同意就好（沒按之前讀得到畫面、動不了）。管理者不擋。考慮期內同意過舊版的人不在表上（不擋）。
- **列出來的是全部帳號**（或比預期多很多）：先看 `<db>-terms.sqlite` 在不在、是不是跟主資料庫同一台、同一個資料夾（下面「怎麼備份資料庫」的旁檔那一句）；伺服器啟動時這種情形會在 log 印一行 `!!! terms: ... has accounts but no consent for the current version in ...`（剛換版號那一刻旁檔裡還沒有新版紀錄，也會印這一行，這時看這份清單為準）。
- 緊急開關：設定覆寫檔的 `terms.enabled` 設 `false`、兩個程式重開：伺服器不擋，網頁的同意層與註冊的兩個勾選一起收掉。

**2之4. 開橋**（第 250 批，企劃者 2026-11-22「要，上線時一起開橋」；**條款 `2026-11-v2` 上線之後**才做，放在下面第 3 步的最後）
1. 企劃者在 Discord 開一個只有客服看得到的私密頻道：頻道設定 → 整合 → Webhook → 新 Webhook → 複製網址。
2. 把網址寫進跑線上伺服器那份程式的 `.local\support.json` 的 `discord_webhook`（找真人要點的人寫 `mention`）。網址等於金鑰：不貼給任何人、不貼進任何頻道、不進版控、不寫進任何文件。
3. 第一次先跑 `--once --dry-run --db <線上資料庫檔>`，把現有的舊單記成貼過（指令照上面「客服的橋（第 217 批）」第 1 步）。
4. 再分離啟動、記 PID（照「客服的橋（第 217 批）」第 2 步）。
- 驗：送一張測試單，過了 `--grace`（60 秒）或附一張圖之後，私密頻道出現一則（頭一行是單號・類別・名號・遊戲版本・送單時間），`bridge.log` 多一行 `NEW <單號>`。沒出現看 `bridge-err.log`。

**3. 上線那一天的順序**
1. 名單檔先放好（上面第 1 步），客服帳號的密碼設好（第 2 步），跑過第 2之1 步的清單，條款的日期改成這一天（第 2之2 步），跑過第 2之3 步的清單（看有多少帳號會被伺服器擋）。
2. Joy 把 develop 合上 `main`；主機照這份文件原本的做法換版：停伺服器與假人（「怎麼停」），拉新的程式，照「開伺服器和假人」重開兩個程式。啟動時印的「設定：…」兩邊都要是 season21（或 week7）。
3. 驗（網址用 `http://127.0.0.1:7861` 舉例，線上換成自己的網址）：
   - 沒登入打 `GET http://127.0.0.1:7861/api/support/mine` 應該是 **401**。是 404 表示客服開關沒開，先看啟動時印的設定是不是 season21 或 week7。
   - 帶 `Authorization: Bearer x`（不帶 cookie）打客服那一側的路，例 `GET /api/support/queue`，應該是 **404**（客服官那條路沒開，是對的）。客服那一側是 `queue`、`ticket/<單號>`、`answer`、`close`、`lookup`、`sweep` 與看圖；玩家那幾條（`ticket`、`mine`、`reply`、`human`、上傳）不看 `Authorization`、照 cookie 走，沒登入就是 401，`mailbox` 不用登入、回 200。
   - 名單上的帳號（不是管理者）登入之後，設定抽屜頂上有「客服單 ›」；名單上的管理者從「管理者工具 ›」進管理頁，頂上有「客服單 ›」。
   - 一般玩家的設定抽屜有一行「客服 ›」。
   - 送一張測試單之後，資料庫旁邊出現 `<db stem>-support.sqlite`（例 `tianxia-support.sqlite`）；附一張圖之後出現 `<db stem>-support-files\`。
4. 第一張單送出之後，照「怎麼備份資料庫」的**手動備份**跑一次，看印出來多了「已備份旁檔：…-support.sqlite」，附過圖的話再多一行「已備份資料夾：…-support-files」。
5. 條款 `2026-11-v2` 上線、上面幾項都驗過之後，照第 2之4 步開橋。

**4. 截圖吃磁碟**
- 一張單最多 `support.files_max`（3）張、每張 `support.file_bytes_max`（3 MB），**沒有全服總量上限**。
- 備份時 `backup_db.py` 把整個截圖夾**整夾複製**成 `<備份檔名>-support-files\`，刪舊的每日備份時同名的資料夾一起刪。每日備份最多留最近 14 天每天一份加最近 8 週每週一份（最多約 22 份），手動備份永遠留著，所以留 N 份備份就是 N 倍的截圖。
- 要盯的是資料庫那顆磁碟的剩餘空間（PM 2026-11-19 量主機 C 槽剩 377 GB）。
- **急用**：設定覆寫檔的 `support` 那一塊加 `"files_max": 0`（寫在同一塊，例 `"support": {"enabled": true, "files_max": 0}`），兩個程式重開：寫單頁就不畫挑圖、只收文字（第 226 批），上傳一律回「一張單最多附 0 張圖。」；舊的截圖照樣看得到（看圖那一條不看 `files_max`）。

### 自動結單：只開真人時靠客服開頁；客服官開了才排程

「答完等玩家、3 天沒回自動結」（`support.auto_close_days`，3）不是伺服器自己定時做的：只有 `POST /api/support/sweep` 會掃，伺服器沒有排程。掃到的條件是最後一則（含內部註記）早於「現在減 3 天」、而且沒掛請管理者；系統那一則「自動結單」的回覆與結單時間都記成**掃到的那一刻**，不回填成滿 3 天那一刻。

**只開真人客服的這段期間（現在；`support.bot_account` 空著）**
- `scripts/support_cli.py` 的每一條指令都走客服官的路（Bearer），伺服器回 404，`queue` 跑不起來、也掃不到（結束碼 2）。所以**下面那條排程現在不要建**。
- 這段期間唯一會掃的是真人客服打開客服頁讀清單的那一下（`web/support.js` 先掃再讀）。**客服每天至少開一次客服頁**，不然「答完等玩家、3 天沒回」的單一張都不會自動結。
- 玩家同時最多 `support.open_max`（3）張沒結的單，**已經答覆、在等玩家的也算**（玩家自己結不了）。所以問題答完了就用「回覆並結單」，比較不會卡住玩家再送單；要等玩家回話的才用「回覆並等玩家」。

**客服官開了之後（企劃者 2026-11-19：主機排程跑客服官的指令）**

要先把客服官設好：Discord 那五樣（`docs/superpowers/discord/客服官-設定.md`）、`.local/support.json` 的 `bot_token`（至少 32 字）、設定檔的 `support.bot_account`（客服官用的那個帳號，一樣寫編號）。值不寫進任何文件、不貼給任何人（也不貼給 Claude）。這些都好了，下面這條排程才用得上：每小時掃一次，最多晚一小時結。
- **主機上的做法**：用 Windows 工作排程器每小時跑一次 `queue`、輸出丟掉。在「命令提示字元」（cmd，不是 PowerShell）貼：
  `schtasks /Create /TN "tianxia-support-sweep" /SC HOURLY /MO 1 /F /TR "cmd /c \"\"C:\Ray\專案\天下大勢\.venv\Scripts\python.exe\" \"C:\Ray\專案\天下大勢\scripts\support_cli.py\" queue >NUL 2>&1\""`
  工作目錄不用設：`support_cli.py` 的金鑰檔預設照它自己的位置讀 `<repo>\.local\support.json`（不看工作目錄），網址讀那個檔的 `server_url`，沒寫就是 `http://127.0.0.1:7861`。預設是「使用者登入時才跑」，主機要一直登著。
  看有沒有在跑：`schtasks /Query /TN "tianxia-support-sweep" /V /FO LIST`，看「上次執行時間」與「上次結果」（0 是好的；2 是金鑰沒設或不對、連不上伺服器、或伺服器回錯，客服開關關著、`bot_account` 空著也是 2〔路由 404〕；不是 0 就在 cmd 手動跑一次同一條指令、不加 `>NUL 2>&1`，看印出的那一句）。刪：`schtasks /Delete /TN "tianxia-support-sweep" /F`。
- 金鑰還沒放之前，排程每次都會停在「token 沒設」、什麼都不掃，照舊是有人開客服頁時才掃。

## 商城上線：資料庫升到第 6 版（2026-10-20）

商城（元寶、回體丹、月卡；規則見 `docs/guide/商城.md`）是這一版的程式第一次改資料庫結構：新程式第一次打開資料庫（伺服器、假人程式、`set_password.py` 誰先開都一樣），會把第 5 版的檔就地升到第 6 版——多三張表：元寶的帳 `mall_ledger`、購買紀錄 `mall_purchases`、月卡 `mall_entitlements`。升級在同一筆交易裡做完，中途出錯整筆撤回、檔還是第 5 版。原本的角色、帳號、江湖史一筆都不動。

**升上去就回不去**：舊程式（第 5 版）打開第 6 版的檔，會直接報「資料庫結構是第 6 版，這版程式只認得第 5 版」、開不起來。要退版只能拿升級前的備份還原（上面「怎麼還原」）。所以這一次**部署前一定先手動備份**：

1. 先停伺服器和假人（上面「怎麼停」；記得先放 `PAUSED` 暫停看守）。
2. 手動備份（新舊程式的備份腳本都認得第 5 版，用哪一份都可以）：

   ```powershell
   cd C:\Ray\專案\天下大勢
   $env:TIANXIA_DB = "C:\Ray\tianxia-play\tianxia.db"
   .venv\Scripts\python.exe scripts\backup_db.py --dest C:\Ray\tianxia-play\backup
   ```

   要看到「已備份：…tianxia-manual-…db（**結構第 5 版**、帳號 N、角色 N、季 N、江湖史 N）」才往下走。手動備份永遠留著，不會被每日備份的保留規則刪掉。這一份就是退版要用的那一份，檔名記下來。
3. 換程式，照平常的方式開伺服器和假人。開機印的「資料庫：…」兩邊要一樣。
4. 驗：再做一次手動備份（同上），這一次印的要是「**結構第 6 版**」，帳號、角色、季、江湖史的數字跟第 2 步一樣。

全新的資料庫（例如七天封測另開一份）一開始就直接建成第 6 版，不必備份也沒有升級這一步。

**元寶只在 `TIANXIA_PROFILE=week7` 發**：

- 封測的 5000 元寶寫在 `content/profiles/week7.json` 的 `"mall": {"enabled": true, "beta_grant": 5000}`。兩個程式啟動前都設 `$env:TIANXIA_PROFILE = "week7"`，開機印的「設定：week7（第一季濃縮版規則開啟、季長 7 天、人數上限 20）」兩邊要一樣。
- 每個角色第一次進來（登入之後第一次讀到江湖畫面；假人是它自己那一輪）發一次、江湖紀錄一則「商城」；之後再開新的一季、重新登入都不再發。還沒建角色的帳號要等建了角色才發。
- 其他設定（`season21`，不設也是它）照 `content/config.json` 的 `"mall": {"enabled": true}`：商城照樣開著、看得到，但**不發元寶**（大家都是 0，買不了東西）。
- 要臨時關掉商城：沒設 `week7` 時改 `content/config.json` 的 `"mall"` 成 `{"enabled": false}`；設了 `week7` 時改的是 `content/profiles/week7.json` 那一段的 `"enabled"`（設定覆寫檔是整段蓋過去的，改 `config.json` 沒用）。兩個程式一起重開。關著時沒有入口、商城的網址都回 404、月卡不加回體丹上限、也不發元寶；帳都還在資料庫裡，開回來照舊。

**對帳：`scripts/mall_ledger.py`**（只讀；伺服器開著也可以跑）

```powershell
cd C:\Ray\專案\天下大勢
.venv\Scripts\python.exe scripts\mall_ledger.py --db C:\Ray\tianxia-play\tianxia.db --out C:\Ray\tianxia-play\ledger-20261025.csv
```

- **`--db` 一定要寫**：不寫就照這個視窗的 `$env:TIANXIA_DB`，沒設是 repo 裡的 `saves\tianxia.db`（不是線上那一份）。
- 它用 SQLite 的唯讀模式開檔：不升級、不拿寫入權、不改任何一筆。伺服器沒開著時資料庫旁邊會多出空的 `-wal`、`-shm`，是 SQLite 自己的，不用管。
- `--out` 寫成 CSV（utf-8-sig，Excel 直接開不亂碼）；不給 `--out` 就印在畫面上。一筆帳一列：編號、時間（台灣）、名號、錢包、增減、原因（封測發放／購買／退款／補發／扣回）、單號、購買（連著哪一筆購買）、經手（補發、扣回、退款的管理者）、說明、那一筆之後這個錢包的餘額。
- 畫面最後兩行是總結：

  ```
  帳 128 筆、錢包 25 個；發出 125000、花掉 9600、餘額合計 115400
  負的餘額：沒有
  ```

  怎麼看：封測期間「發出」大約是 5000 × 錢包數，再加補發與退款；「花掉」是購買加扣回。「負的餘額」照理永遠是「沒有」（程式擋著扣到負的）；寫了名號就是出事了，結束碼是 1，把 CSV 和這兩行一起交給開發。
- 檔案還是第 5 版（新程式還沒開過它）：印「這份資料庫還是第 5 版（還沒升級），沒有商城的帳」，不寫 CSV。路徑打錯、不是資料庫：印「打不開資料庫檔：…」，結束碼 1。
- 個別一個人的帳、補發、扣回、退一筆購買在遊戲裡做：用管理者登入，⚙ → 管理者工具 →「商城」那一組（每一筆都寫進帳：誰、何時、為什麼）。

正式開服時整份資料庫換新，元寶、購買紀錄、月卡一起清掉。

### 現在是第 10 版：第 6 版以後每一次升級都一樣回不去（2026-11-30 補）

上面這一節寫的是第 5 版升第 6 版那一次；之後又升了四次，現在的程式是**第 10 版**（`tianxia/database.py` 的 `SCHEMA_VERSION`）。每一版加了什麼（`database.py` 裡 `MIGRATIONS` 每一組前面的註）：

| 版 | 哪一次 | 改了什麼 |
|---|---|---|
| 6 | 商城（2026-10-20） | 新表 `mall_ledger`、`mall_purchases`、`mall_entitlements` |
| 7 | 減法季批 0（2026-10-24），真人量表 | 新表 `action_counts`、`action_firsts`（只給 `scripts/play_metrics.py` 算總數） |
| 8 | 審查 S-12（2026-10-31） | 拿掉沒人讀寫的 `rumor_heard` |
| 9 | 審查 S-10（2026-10-31） | 新表 `sessions`：登入狀態存進資料庫，重開伺服器不再全服登出 |
| 10 | 元寶拆兩種（2026-11-26，Joy） | `mall_ledger` 多一欄 `coin`（`gift`／`paid`），舊帳全算 `gift`，儲值那幾筆改 `paid` |

- 新程式第一次打開舊版的檔（伺服器、假人程式、`set_password.py` 誰先開都一樣），照 `MIGRATIONS` 一版一版升到第 10 版，在同一筆交易裡做完，中途出錯整筆撤回、檔還是原本那一版（`Database._ensure_schema`）。第 10 版不看 `mall.two_coins` 開不開，新程式一打開就升。
- **舊程式打開新版的檔開不起來**：程式認得的版號比檔小，會直接報「資料庫結構是第 10 版，這版程式只認得第 N 版：<檔>」（`_ensure_schema` 那一句 `RuntimeError`）。所以要退回第 10 版以前的程式（2026-11-26 元寶拆兩種那一筆以前），**只能拿升級前的備份還原**，步驟照上面「怎麼還原」，不能直接換程式。升級之後玩家做的事（那之後的帳、角色、江湖史）會跟著備份回到升級前那一刻。
- 所以每一次會升版的部署之前，照上面「商城上線：資料庫升到第 6 版」那一節的四步（停服、手動備份、換程式、再備份驗版號）先**手動備份**（「怎麼備份資料庫」的手動備份；手動備份永遠留著），看備份印的「結構第 N 版」是升級前的版號，換程式之後再備份一次看到「結構第 10 版」、帳號角色季江湖史的數字對得上。
- 上面「裝備一」到「挑戰大勢人物每季都有」那幾段「退回舊程式」寫的第 4、5 版是當時的版號；現在要退到那些程式，一律先過這一條（拿當時升級前的備份還原）。

## 換成第一季濃縮版的那一天

> **這一節是 2026-10-04 那一次的紀錄，已經做完了。** 週末設定第 14 批拿掉了（`TIANXIA_PROFILE=weekend` 起不來，回「找不到設定覆寫檔」），沒帶設定的伺服器套 `season21`。現在要照這個順序做，第 1 步就不是「先不套」（沒帶也是 season21），第 3 步帶要的設定（下面的指令已經換成 `week7`）。

企劃者定了「換季重來、不開新資料庫」：帳號和江湖史留著，beta 這一季收掉，開新的一季。順序照下面走（PM 2026-10-04 定）。

> QA 2026-10-04 演練過全部五步：先用舊程式建一份 beta 季、跑了 3 天，再換新程式收季、套週末設定、開季（第 1、2、4、5 步在 main `94a93ce`，第 3 步在 `8d34ea3`）。結果見 [濃縮版-驗收清單.md](濃縮版-驗收清單.md) 的 T0、T2。

0. **先備份資料庫**（上一節）。
1. **換程式，先不套週末設定**：照平常的方式開伺服器。
   - 這時第一季的開關還是關的，beta 這一季照原本 14 天的規則跑，角色、進度都在。
   - 週末試玩**不開假人**（企劃者 2026-10-04），只開伺服器那個視窗。
2. **立刻收季**：用 `Rayal` 登入，右上角 ⚙ → 管理者工具 →「⚠ 立刻收季」→「確定收季」。
   - 畫面變成「休季中，等待管理者開啟下一季」；管理者的江湖紀錄多一則「收季」，裡面是結局與武學榜。
   - 有決戰正在集結或在打，會直接收掉、不算結果。
3. **套週末設定再開伺服器**：停掉伺服器，在同一個視窗多打一行再開：

   ```powershell
   $env:TIANXIA_PROFILE = "week7"
   .venv\Scripts\python.exe -u server.py --port 7861 --share
   ```

   - 它會換掉第一季開關、季長與人數上限（`content/profiles/week7.json`；2026-10-04 那一次是週末設定：一季 2.5 天、人數上限 2、測試期一鍵補滿體力）。
   - 啟動時「資料庫：…」下面會印 `設定：week7（第一季濃縮版規則開啟、季長 7 天、人數上限 20）`。沒設的時候印 `設定：season21（第一季濃縮版規則開啟、季長 21 天、人數上限 20）`（第 14 批起）。
   - 建議先做完第 2 步（收季）再設這一行，但順序弄反也不會出事：現在這一季是舊版開的，沒有記下季長，新程式一律照它開季時的 14 天算，不會因為週末設定變成 2.5 天而自己收掉，也不會跑時刻表（FB-037，QA 2026-10-04 在 main `610174e` 複測過）。
   - QA 2026-10-04 在 main `8d34ea3` 演練過這一步：收季後帶設定重開、開下一季，新的一季記下「濃縮版、2.5 天」，照季曆跑。
4. **開啟下一季**：⚙ → 管理者工具 →「⚠ 開啟下一季」→「確定開啟下一季」。
   - 這一句確認會提醒排時間（FB-050，main `4b643ee` 複測過），記得接著排。
   - **排三場大戲與季末**：同一個抽屜往下是「時刻表」，十二件各一列。
     - 長社火攻、宛城之戰、廣宗決戰、下曲陽・季末四列，各有一個日期時間欄和「排定」。
     - 預設排在第 6、9、11 週中與第 12 週末，也就是開季後 60 小時收季。不改就照預設跑。
     - 要改：填現實的日期時間 → 按「排定」→ 確認。回覆會寫排在季曆的哪一刻；決戰會對齊到下一個整點（季曆），那一刻剛好有別的大事就再往後挪一個時辰。
     - 不能排在已經過去的時間；四件要照順序；宛城要排在第 3 週（張曼成攻殺南陽太守）之後。
   - 救場工具（跳到下一件大事、定戰況、定結果、清鎖定、取消決戰）怎麼用，見驗收清單 T10。
     - **決戰要換時間，在集結開始之前改排**。集結開始之後按「取消決戰」，那一場就不會再開、也排不了，只能用「定結果」收尾（QA 10/5 演練過）。
     - 豪強割據的漲速照這一季投靠的人數算（15 人才是全速），兩個人時漲得很慢，不會再在第 10 週以群雄並起提早收季（FB-053，main `4b643ee`）。
   - QA 2026-10-05 在 main `d45b9cc` 照第 1～5 步加排時間演練過一次（驗收清單 T10）。
5. **大家重新登入**：
   - 帳號、密碼照舊。
   - 角色重來：陣營、武學、素材、銀兩、心得都回到新角色的樣子。
   - 跟人物的好感度只帶一成（80 變 8），對話紀錄與引導進度留著；上一季的江湖史看得到。

## 截殺太兇時：緊急開關

懸賞榜第一批起，截殺、通緝、懸賞榜、遊俠名號每一季都有。上線之後要是假人截殺真人太兇（假人每一輪有一成機會截殺此地勝算「穩勝」「有把握」的敵對陣營玩家），不必退版：

1. 在 `content/config.json` 最外層加一段 `"raid": {"enabled": false}`（已經有 `"raid"` 就在裡面加 `"enabled": false`）。
2. 照上面「怎麼停」把 `server.py` 與 `run_bots.py` 都停掉，再照「開伺服器和假人」一起重開（兩邊啟動時印的「設定：…」要一樣）。

關著時：玩家卡上沒有「截殺」，假人也不截殺；通緝一起收——卡上沒有「通緝」、押不了，已經押的不在懸賞榜上、揭了的人手上不算它，到期照退押金給掛單的人。要再打開就把那一行刪掉、兩個程式一起重開，還沒到期的通緝照常出現。開關關了又開之後，同一個人手上可能暫時超過 3 張（關著時通緝不佔格）；拒絕句照實寫手上幾張，交掉之前不能再揭。整個懸賞榜也有一個開關（`"bounties": {"enabled": false}`），一般用不到。

**要退回懸賞榜第一批之前的程式時**，先把 `content/config.json` 裡這兩個開關的 `"enabled": false` 拿掉：舊程式不認得 `enabled` 這個欄位，啟動時讀設定就報錯、開不起來。

## 給 session 用：不開視窗的啟動與停止

Claude session 不能開互動視窗，改用 `Start-Process` 在背景啟動，輸出寫進 log。**記下回傳的 PID**，停的時候要用：

> **2026-10-14 這台機器的實際位置**：工作樹是 `C:\Users\User\Documents\ai_story-tianxia`（`.venv` 也在裡面），資料庫就用它的 `saves\tianxia.db`（**不必設 `TIANXIA_DB`**），設定是 `TIANXIA_PROFILE=week7`（第一季規則開、季長 7 天、人數上限 20）。下面指令裡的 `C:\Ray\專案\天下大勢` 與 `TIANXIA_DB` 是舊的那份 clone，照抄會開到另一個世界——**開工前先用 `git worktree list` 核對，並且比對 `server_out.log` 的「資料庫：…」「設定：…」兩行**。
> Windows 自動更新重開機之後，四樣都要重開：隧道、`server.py`、`run_bots.py`、`scripts/monitor.py`，再把 Ollama 暖機（`ollama ps` 要寫 `100% GPU`）。


```powershell
cd C:\Ray\專案\天下大勢
$env:TIANXIA_DB = "C:\Ray\tianxia-play\tianxia.db"
$env:TIANXIA_PUBLIC_URL = "https://tianxiadashi.com"   # 分享的「傳」用固定網域
$srv = Start-Process .venv\Scripts\python.exe -ArgumentList "-u","server.py","--port","7861" -RedirectStandardOutput server_out.log -RedirectStandardError server_err.log -WindowStyle Hidden -PassThru
$bots = Start-Process .venv\Scripts\python.exe -ArgumentList "-u","run_bots.py" -RedirectStandardOutput bots_out.log -RedirectStandardError bots_err.log -WindowStyle Hidden -PassThru
"server $($srv.Id)  bots $($bots.Id)"
```

- **2026-10-13 起不加 `--share`**：網址是固定的 https://tianxiadashi.com（見上面「固定網域」），隧道另外開一個行程，伺服器重開網址不變、不必再等 log 印網址、也不必重新發給玩家。還要臨時網址時才加 `--share`（公開網址印在 `server_out.log`，大約 7 秒後出現；用 `Get-Content server_out.log -Encoding UTF8` 讀，不加 `-Encoding UTF8` 中文會變亂碼）。
- 啟動訊息還是要對：`server_out.log` 與 `bots_out.log` 的「資料庫：…」「設定：…」兩行要一樣。第 14 批起沒帶 `TIANXIA_PROFILE` 印 season21，這台是 `week7` 的話兩個程式都要帶（上面的 `Start-Process` 沿用這個視窗的環境變數）。
- `-u` 一定要加。沒加的話，Python 寫檔時會先存在緩衝裡，伺服器其實已經開好了，log 卻一直是空的。
- **停的時候用 `/T` 關整棵**：`taskkill /PID <server 的 PID> /T /F`，假人也一樣。實測這樣會連 cloudflared 一起關掉。
- **不要只關「正在聽 7861 的那個 PID」**：`.venv` 的 python.exe 會再開一個真正的 python，cloudflared 是那個 python 開出來的。只關它的話，cloudflared 會留著、繼續連 7861，**重開後舊網址照樣進得到新伺服器**（FB-021）。
- 不確定有沒有殘留時，先停掉伺服器，再跑下面這行清掉，**最後才重開**。順序不能倒過來：這行會把連到 7861 的 cloudflared 全部關掉，包括新開的那個。

```powershell
Get-CimInstance Win32_Process -Filter "Name='cloudflared.exe'" | Where-Object CommandLine -match '127.0.0.1:7861' | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

## 內測 develop（企劃者 2026-10-31：在這台主機跑；還沒開過）

企劃者 10/31（開發規範手冊第十一節第 5 題）：之後內測 `develop` **在這台主機跑**——另一個資料庫、另一個埠，不碰線上那一份——先在上面開一次 21 天的季試玩。**對外網址、埠、叫不叫模型待定**：下面標【待定】的，第一次開之前 PM 先問企劃者，照他的答案填回這一節。以下是 PM 2026-10-31 寫的做法（規範盤點 G4），還沒實際跑過，第一次開的人照實改。

- **程式**：一份只給內測用的 checkout，跟線上那一份、每日整套的 `.local/nightly/checkout` 都分開。先明確 fetch（`git -C C:\Ray\專案\天下大勢 fetch origin +refs/heads/develop:refs/remotes/origin/develop`），再 `git -C C:\Ray\專案\天下大勢 worktree add --detach .local\devtest\checkout <SHA>`。
  - 只從 `origin/develop` 換，而且換到**每日整套綠的那一筆**（`.local/nightly/latest.txt` 寫的 SHA）：先備份資料庫（上面「怎麼備份資料庫」），再停伺服器、`git -C .local\devtest\checkout checkout --detach <SHA>`、重開。
  - 季中換程式先看那幾批的〈退版風險〉（季中能不能換、要不要休季部署；`tianxia-flow`「照舊的規矩」）。
- **資料庫與設定**：`TIANXIA_DB` 指到內測自己的檔（PM 建議 `C:\Ray\專案\天下大勢\.local\devtest\tianxia-dev.db`），`TIANXIA_PROFILE` 是 `season21`。啟動時印的「資料庫：…」「設定：…」與埠，一定要跟線上那一份不一樣。
- **埠【待定】**：PM 建議 7862（線上是 7861；PM 線的子代理用 8150～8199）。開之前 `Get-NetTCPConnection -LocalPort <埠> -State Listen` 看一眼沒人佔著。
- **叫不叫模型【待定】**：甲、照舊叫這台的 Ollama（跟線上搶顯卡；人物對話、隨口應對、取名都跟線上一樣）；乙、不叫：把 `content/profiles/season21.json` 抄一份到 `.local\devtest\season21-dev.json`、加一行 `"ollama_url": "http://127.0.0.1:9"`，`TIANXIA_PROFILE` 給它的絕對路徑（不寫 `.json`），模型的那幾處走固定句與退路。
- **對外【待定】**：甲、只給區網（`--lan`）；乙、具名 Tunnel 另開一個子網域（改 Tunnel 是這台機器的持久設定：企劃者自己按，或同意 PM 改；做法照上面「固定網域」）。
- **管理者**：`.local/admins.txt` 是照**程式所在那一份 checkout** 讀的（`tianxia/content.py` 的 `LOCAL_DIR`），內測的 checkout 底下沒有：抄一份到 `.local\devtest\checkout\.local\admins.txt`，或啟動前設 `TIANXIA_ADMINS`。開季在設定頁按「開季」（`season21` 是現實 21 天）。
- **假人**：先不開 `run_bots.py`（照試玩的慣例；要開等企劃者說）。
- **啟動與停止**：照上面「給 session 用：不開視窗的啟動與停止」，`-WorkingDirectory` 是內測的 checkout、log 寫在 `.local\devtest\`；記下 PID，停的時候 `taskkill /PID <PID> /T /F`。**不要動 7861 那一台**；`TIANXIA_PUBLIC_URL` 照對外那一條定的網址設（只給區網就不設）。
- **回饋**：內測的回饋照 `試玩回饋.md` 那一串接著編，來源寫「內測」（`tianxia-flow`「回饋單號段」）。
- **記錄**：開季、收季、換程式（哪一筆 SHA、幾點、資料庫路徑、埠）都記進交接第一節。

## 已知限制

- 推送開著、而且是直接用 `http://127.0.0.1` 或 `--lan` 連（不是經過 trycloudflare 的 https）時，瀏覽器對同一個網址最多同時開 6 條連線，每個看得到的分頁佔一條推送連線：同一個瀏覽器同時看著 6 個以上的視窗，請求會卡住。背景的分頁會自動放掉連線，所以只有同時看得到的才算；經過 trycloudflare（HTTP/2）沒有這個問題。
- trycloudflare 是 Cloudflare 給測試用的免費服務，不保證不斷線。斷了就重開伺服器，再給一次新網址。實測開著 22 分鐘，每分鐘從外面打一次，都正常（每次 0.4～1.5 秒）。
- Cloudflare 對單一請求大約只等 100 秒。實測本機 AI 都遠低於這個數字（模型 `gemma4:26b` 已載入時），經過公開網址也一樣：
  - 求見人物：11.5 秒；交談一輪：11～12 秒。
  - 隨口應對：9 秒；5 個人同時送，最慢 27 秒。
  - 煉製新配方取名：4 秒。
