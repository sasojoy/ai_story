"""FEATURES：登記的功能包（有順序；開發規範手冊 3.3）。核心唯一 import 功能包的地方。

新的一包用 `scripts/new_feature.py <包名>` 生：它在下面兩個標記前面各加一行（import 與清單）。順序就是核心問的順序
（選項怎麼排、哪一包先接走選單）。搬一包進來時照它在 engine.py 裡原本的位置排，行為才一個字不變。
"""
from __future__ import annotations

from .features import Feature

# explore
from ..features import explore  # 探索（走一趟、探索一顆）：主動搬六包第 3＋4 批（沒有選項、選單、狀態，排在哪裡結果都一樣）
from ..features import feast, mall  # 商城（萬寶閣）：第 1 階搬進來的示範；宴客：第 1 階多搬的有按鈕的小包（3.10）
# tavern
from ..features import tavern  # 酒肆：主動搬六包第 10 批（只接 tavern:* 的 choose 與假人分數，都照前綴認，排在哪裡結果都一樣）
from ..features import sortie  # 出陣：主動搬六包第 1 批（沒有選項、選單、狀態，排在哪裡結果都一樣）
# battle
from ..features import battle  # 全服決戰：主動搬六包第 5 批（「看」那一半；沒有選項、選單、狀態，排在哪裡結果都一樣）
from ..features import looks  # 擂台形象
# guide
from ..features import guide  # 新手引導：全部拆包第 22 批（沒有選項、選單、狀態，排在哪裡結果都一樣；check_content 的錯誤排在別包之後——
# 第 12 批合進 develop 時單挑包接在它後面，只有碰到才說與場邊事件同時寫壞時錯誤的先後不同）
# companions
from ..features import companions  # 人物情誼：全部拆包第 19 批（只接 errand:* 的 choose 與 /api/figure；都照前綴、路徑認，排在哪裡結果都一樣）
# sense
from ..features import sense  # 有所感與頓悟：全部拆包第 24 批（choose 只吃 sense:；場景卡的先後由 core/features.py 的 SCENE_ORDER 決定）
# cultivation
from ..features import cultivation  # 修練：全部拆包第 23 批（只接 learn:* 的 choose，照前綴認，排在哪裡結果都一樣）
# story
from ..features import story  # 一條線：全部拆包第 30 批（只接 story:* 的 choose，照前綴認，排在哪裡結果都一樣）
# checkin
from ..features import checkin  # 簽到：全部拆包第 30 批（沒有選項、選單；排在哪裡結果都一樣）
# socialize
from ..features import socialize  # 交友求見：全部拆包第 21 批（只接 call: 的 choose 與假人分數，照前綴認，排在哪裡結果都一樣）
# figure_acts
from ..features import figure_acts  # 大勢人物的行動：全部拆包第 31 批（只接 aid:、plan: 的 choose 與假人分數，照前綴認，排在哪裡結果都一樣；同步補名望 _deliver_guard_credits 不接 deliver_notices，留 Game 的委派原位）
# zhuan
from ..features import zhuan  # 列傳：全部拆包第 29 批（只接 zhuan: 的 choose 與 5 條路由，照前綴、路徑認，排在哪裡結果都一樣）
# military
from ..features import military  # 軍情：全部拆包第 33 批（沒有選項、選單、狀態、掛鉤，排在哪裡結果都一樣；選單那幾顆和按下去都在核心原位叫 Game 的委派）
# outlets
from ..features import outlets  # 銀兩出口與捐軍備：全部拆包第 43 批（兩間店的店面登記排在酒肆之後、擂台之前，entry 都回 None；只有同時坐在兩間店裡才分先後，正常不會）
# craft
from ..features import craft  # 煉製與自創：全部拆包第 44 批（只接 routes、content、on_drop_stale，排在哪裡結果都一樣；on_drop_stale 的 prune 只動 creating）
# smithy
from ..features import smithy  # 鐵匠鋪：全部拆包第 41 批（choose 前綴 smith 與 act:smith 的 Verb、路由、content；沒有店面登記，排在哪裡結果都一樣）
# territory_acts
from ..features import territory_acts  # 地盤的行動與畫面：全部拆包第 46 批（只接 /api/xingshi、管理者五個工具與〈天下形勢〉句型的 check_content，排在哪裡結果都一樣；22:00 換天沒有掛鉤，留 Game 的委派原位）
# bout
from ..features import bout  # 單挑（頭目戰、擂台）：全部拆包第 12 批。擂台的店面登記接在酒肆後面（「此地還能做」的入口原本就在酒肆之後）；後面接的 stamina_plays、seclusion（第 39 批）與 peers（第 37 批）沒有店面登記、沒有 menu 掛鉤，bout 的店面與 menu 位置不變
# legacy、hire（合回 develop 2026-11-06，PM 認定第 4 條：獨立包；FEATURES 裡緊接在 bout 後面，develop 的相對位置）
from ..features import legacy  # 傳承
from ..features import hire  # 招募同伴
# persona（合回 develop 第 4 段 2026-11-06，PM 定：留成包、規則本體在共用層 persona_rules；FEATURES 裡緊接在 hire 後面，develop 的相對位置）
from ..features import persona  # 人物性子
# stamina_plays
from ..features import stamina_plays  # 體力玩法（設伏、屯糧）：全部拆包第 39 批。choose 與 bot_pick 的前綴 ambush／works 與別的包不重疊；world() 的格有表序；選項不走 FEATURES（見該包 actions.py）
# seclusion
from ..features import seclusion  # 閉關：全部拆包第 39 批。只有 verbs()（act:break），沒有選項、選單
# peers
from ..features import peers  # 玩家互動一（此地還有、玩家卡、邀請框、打招呼、贈物、名帖）：全部拆包第 37 批（只接 invite: 的 choose、換季的頭銜簿與路由，排在哪裡結果都一樣）
# travel
from ..features import travel  # 移動一（移動選單、路上小事、喊停、折返、/api/travel）：全部拆包第 47 批（choose 前綴 move、road；Verb halt；路由）
# map
from ..features import map as map_feature  # 輿圖：全部拆包第 49 批（包名就叫 map，這裡換個名字免得蓋掉內建的 map；只接 routes 與網頁的宣告，沒有選項、選單、狀態，排在哪裡結果都一樣）
# faction
from ..features import faction  # 陣營：全部拆包第 35 批（接 faction:、defect:、sect: 三個前綴的 choose 與假人分數、叛投 clear／after 兩格；三個前綴與別的包都不重疊，排在哪裡結果都一樣）
# gear
from ..features import gear  # 裝備（馬市、換上、拆解、餵馬、寄放補送、名將贈禮、本命兵器、神器譜）：全部拆包第 42 批（choose 前綴 market 與 act:market 的 Verb、content；沒有路由、沒有店面登記）
# seal
from ..features import seal  # 玉璽碎片的季流程：全部拆包第 27 批（沒有前綴、選項、選單、店面、路由；事件、世界層、效果的格都有表序，排在哪裡結果都一樣）
# bounties
from ..features import bounties  # 懸賞榜：全部拆包第 45 批（choose 前綴 bounty 與 act:bounties 的 Verb；事件、世界層、你這一步、叛投的格都有表序；沒有店面登記，排在哪裡結果都一樣）
# tale
from ..features import tale  # 戰記：全部拆包第 52 批（只接 routes 與 threads，沒有選項、選單、店面；路徑與別的路由不重疊，順序不影響結果）
# notify
from ..features import notify  # 手機通知：全部拆包第 53 批（只接 routes 與 threads，沒有選項、選單、店面；五條 /api/push 與 /sw.js 的路徑跟別的路由不重疊，順序不影響結果）
from ..features import heroines  # 女子（Joy 2026-11-06「開工」；規則本體在共用層 heroine_rules）
# admin
from ..features import admin  # 管理者：第二輪第 90 批（只接 routes 與 admin_tools，沒有選項、選單、店面；路徑與別的路由不重疊，順序不影響結果）
from ..features import identity  # 帳號綁定
# support
from ..features import support  # 客服（帳號與客服第 211 批；開關 Config.support.enabled 預設關。只接 routes、on_own_turn、status_slots，路徑 /api/support/* 不跟別的重疊，順序不影響結果）
from ..features import news  # 見聞
from ..features import titles  # 稱號與官職
from ..features import terms  # 條款
from ..features import jieyi  # 結義
from ..features import mail  # 帖友書信
from ..features import zongmen  # 門派
from ..features import guard  # 親衛隊長
from ..features import horses  # 馬的來路
from ..features import intro  # 開局前導
from ..features import codex  # 江湖錄
from ..features import yiwen  # 異聞
from ..features import unfold  # 慢慢長出來
from ..features import jianghu  # 江湖頁重排
from ..features import lingyan  # 凌煙閣
from ..features import xiake  # 俠客頁重排
from ..features import difang  # 地方大事
from ..features import jianwen  # 見聞頁重排
from ..features import tiepu  # 鐵匠鋪重排
from ..features import wanbao  # 萬寶閣重排
from ..features import lunjian  # 門派論劍
from ..features import topup  # 儲值
from ..features import junyi  # 軍議
from ..features import dianmian  # 店面重排
# ── import（new_feature.py 接在這一行前面）──

FEATURES: list[Feature] = [
    # explore（排最前面不是排最後：同時在拆的別條線都在標記前面接自己的一行，各佔各的行合併才不撞；這一包只有 check_content，
    # 其餘掛鉤都是預設的，順序唯一的影響是 content.validate 裡探索的錯誤排在商城前面——審查修正，不是「忘了排最後」）
    explore.FEATURE,
    mall.FEATURE,
    feast.FEATURE,
    # tavern
    tavern.FEATURE,
    sortie.FEATURE,
    # battle
    battle.FEATURE,
    looks.FEATURE,
    # guide
    guide.FEATURE,
    # companions
    companions.FEATURE,
    # sense
    sense.FEATURE,
    # cultivation
    cultivation.FEATURE,
    # story
    story.FEATURE,
    # checkin
    checkin.FEATURE,
    # socialize
    socialize.FEATURE,
    # figure_acts
    figure_acts.FEATURE,
    # zhuan
    zhuan.FEATURE,
    # military
    military.FEATURE,
    # outlets
    outlets.FEATURE,
    # craft
    craft.FEATURE,
    # smithy
    smithy.FEATURE,
    # territory_acts
    territory_acts.FEATURE,
    # bout（店面登記的入口排在酒肆之後、menu 掛鉤排在宴客之後，都是原本那一行的位置；計畫 2026-11-03-單挑包-第1批.md 1.4。
    # 後面接的 stamina_plays、seclusion、peers 沒有店面登記、沒有 menu 掛鉤，bout 的店面與 menu 位置不變）
    bout.FEATURE,
    # legacy、hire（develop 的相對位置：緊接在 bout 後面）
    legacy.FEATURE,
    hire.FEATURE,
    # persona（develop 的相對位置：緊接在 hire 後面；只有 on_sync 與 check_content，沒有選項、選單、店面）
    persona.FEATURE,
    # stamina_plays（排在 bout 後面：choose 前綴與別的包不重疊，順序不影響結果）
    stamina_plays.FEATURE,
    # seclusion
    seclusion.FEATURE,
    # peers（排在 seclusion 後面〔照合併先後〕：只接 invite: 的 choose、on_season_start 與路由，跟 stamina_plays、seclusion、territory_acts 的掛鉤不重疊，順序不影響結果）
    peers.FEATURE,
    # travel（排在 peers 後面〔照合併先後〕：choose 前綴 move、road 與別的包不重疊；Verb halt 與別的包的 verb 不同名；路由 /api/travel 不重疊；順序不影響結果）
    travel.FEATURE,
    # map（排在 travel 後面〔照合併先後〕：只有 routes〔三條 /api/map 路由，跟 /api/travel 不重疊〕與網頁的宣告；順序不影響結果）
    map_feature.FEATURE,
    # faction（排在 map 後面〔照合併先後〕：前綴 faction／defect／sect 不跟別的包重疊，叛投的格有 DEFECT_ORDER 定先後，順序不影響結果）
    faction.FEATURE,
    # gear（排在 faction 後面〔照合併先後〕：choose 前綴 market 與別的包不重疊；Verb market 與別的包的 verb 不重疊；不登記 Shop，排在哪裡結果都一樣）
    gear.FEATURE,
    # seal（排在 gear 後面〔照合併先後〕：沒有選項、選單、店面、路由；bus、world、effects 的格照 BUS_ORDER、WORLD_ORDER、EFFECT_ORDER 定先後，順序不影響結果）
    seal.FEATURE,
    # bounties
    bounties.FEATURE,
    # tale（排在最後〔照合併先後〕：只有 routes 與 threads，路徑與別的路由不重疊，順序不影響結果）
    tale.FEATURE,
    # notify（排在最後〔照合併先後〕：只有 routes 與 threads，路徑與別的路由不重疊，順序不影響結果）
    notify.FEATURE,
    heroines.FEATURE,
    # admin（排在最後〔照合併先後〕：只有 routes 與 admin_tools，路徑與別的路由不重疊，順序不影響結果）
    admin.FEATURE,
    identity.FEATURE,
    # support（帳號與客服第 211 批；排在最後〔照合併先後〕）
    support.FEATURE,
    news.FEATURE,
    titles.FEATURE,
    terms.FEATURE,
    jieyi.FEATURE,
    mail.FEATURE,
    zongmen.FEATURE,
    guard.FEATURE,
    horses.FEATURE,
    intro.FEATURE,
    codex.FEATURE,
    yiwen.FEATURE,
    unfold.FEATURE,
    jianghu.FEATURE,
    lingyan.FEATURE,
    xiake.FEATURE,
    difang.FEATURE,
    jianwen.FEATURE,
    tiepu.FEATURE,
    wanbao.FEATURE,
    lunjian.FEATURE,
    topup.FEATURE,
    junyi.FEATURE,
    dianmian.FEATURE,
    # ── 清單（new_feature.py 接在這一行前面）──
]

# 共用規則層（全部拆包總表第六節第 5 條；第 11 批 PM 定的格式）：還沒、也不會搬進任何一包的規則模組（tianxia/<名字>.py），好幾包都讀。
# 模組名 → 一句誰在用、為什麼在共用層。包可以直接 import 這裡的模組；這幾個模組跟核心一樣不准 import 包
# （tests/core/test_feature_boundaries.py 守）。核心本體（tianxia/core/__init__.py 的 MODULES）可以 import 這一層、這一層可以 import 核心
# 本體與同一層，其他一律不准（第二輪第 102 批）。第 11 批放了主人已經寫成「共用規則層」的 siege；第 15 批（# shared 那一段）登記其餘 59 個。
# scripts/test_for.py 照語法樹讀這一份（改這一層的模組只挑自己檔名的測試＋煙霧＋邊界測試）：值只寫字面的字串（相鄰的字串可以接）。
SHARED: dict[str, str] = {
    "siege": "攻城的開集結與留守（攻城戰的名字、誰佔著、開集結、留守、範本驗證）：世界層、內容檢查、決戰包的攻城、地盤都讀；誰站哪一格、收場那一半第二輪第 97 批進了決戰包 siege_rules.py",
    # shared（全部拆包第 15 批「共用規則層登記」，計畫 docs/superpowers/plans/2026-11-01-共用規則層登記.md 1.2）：只登記、不搬程式。
    # 戰鬥引擎（9 個）：核心的 team 打每一場都讀，每一種打一場的包都用，放進哪一包都會變成包 import 包
    "encounter": "單次判定（威力差、勝算、四種結果）：核心的 team、content 讀，Game 的單打服務（大場面判讀、切磋、截殺、設伏、頭目戰與擂台的"
                 "收場、戰力快照）也叫；出陣、酒肆的殺手那一場與大勢人物的護衛（figure_aid）都叫，門下頁的說明（art_view）也讀",
    "rounds": "一般的仗一回合一回合的演出（from_clash）：核心的 team 照它寫戰報的回合；戰報 battlelog 也讀",
    "tactics": "回合與本命戰法、相剋：核心的 team、state、world_state、content 都讀；決戰包的戰況、出陣約戰的三招、擂台、單挑都叫",
    "styles": "大場面對手的路數（一門打不遍）：核心的 team 算威力時讀；單打服務的戰報那一句、人物對話也用",
    "terrain": "地利（武學隨地理環境）：核心的 team 算威力時讀；勝算的字、輿圖也照它",
    "rise": "江湖水漲（大場面、頭目跟得上變強的人）：核心的 rules 讀；單打服務的劇情戰與勝算都經它",
    "battlelog": "戰報的資料與拆得失：核心的 journal 讀；決戰、探索、出陣、酒肆四包都寫戰報",
    "fight_llm": "大場面的模型判讀（三段式的單子與夾過的優勢）：單打服務（fight_request、_checked_fight）與殼的 prepare_fight 用，每一種打一場都可能經它",
    # 武學與裝備的規則（22 個；總表寫 25 個，fusion 第 87 批才收，skillview、shopview 第 88、93 批切開，殼第 103 批收掉）：核心的 team、content 算威力、驗內容都讀，修練、煉製、鐵匠鋪、裝備好幾包共用
    "martial_arts": "武學的品質、熟練度、威力：核心的 content、rules、state、team、world_state、sqlite_world 都讀；二十幾個舊模組在用",
    "arts": "武學的評分、裝卸、意境格（arts.score）：核心的 team 讀；修練、煉製、榜單、序章都叫",
    "insight_fx": "意境效果池與層數：武學 arts、意境 insights、功法庫、序章讀；修練、有所感成包之後也要",
    "insights": "意境（基本意境與悟得）：核心的 content、rules 讀；探索包的悟意境、合成、有所感都叫",
    "traits": "武學的功效（八個一般功效與特別功效）：核心的 team 打仗時讀；武學 arts、鐵匠鋪、修練頁都用",
    "moves": "以意成招（自創武學的招）：戰法 tactics、武學 arts、功效 traits 讀；認勢用到的擺式幾何在 pose（第 44 批從 create 抽出來）",
    "might": "戰力（全身加總的數）：修練頁、自創、破境讀；它自己讀 arts、equipment、encounter 這一層",
    "signature": "本命武學（本命戰法）：核心的 team 讀；人物對話、功法庫也用",
    "library": "功法庫（持有上限、熔煉、學基礎武學）：核心的 rules 讀；商城包的深交名額上限 cap_of（手冊 3.10）、修練、自創、名帖都叫",
    "growth": "成長的三道閘（疲勞、今天第幾場、對手的檔）：核心的 team 讀；探索包的遭遇照它打折",
    "secret_recipes": "口訣與秘方：意境效果、鑄器的隱藏配方 forge_secrets 讀；合成、自創、人物對話也叫",
    "forge_secrets": "打造的隱藏配方與神器譜：核心的 content 驗內容時讀；鐵匠鋪、榜單、店面、假人都叫",
    "divine": "神器輪替（這個伺服器現世過哪幾件、每一季開哪幾件）：核心的 sqlite_world 換季時讀",
    "equipment": "裝備四欄的共用部分（耐久、損耗）：核心的 team 讀；酒肆包、鐵匠鋪、馬市、懸賞、寶物都叫",
    "weapons": "兵器（加成、損耗、本命兵器）：核心的 team、content 讀；鐵匠鋪、懸賞、店面都叫",
    "armor": "防具（少扣的氣血與內傷、耐久）：核心的 team、content 讀；鐵匠鋪、店面都叫",
    "mounts": "坐騎（移動省體力、騎兵加成）：核心的 team 讀；決戰包的進場快照、輿圖、截殺、馬市都叫",
    "treasures": "寶物與好馬的來源與加成：核心的 rules、team 讀；出陣、酒肆兩包與修練、玉璽都叫",
    "materials": "素材的掉落與背包：核心的 content、rules 讀；決戰、探索、出陣三包的掉落都經它",
    "four_tiers": "素材四階的小規則：決戰、出陣兩包的掉落與鐵匠鋪、經濟、名聲都讀",
    "silver": "銀兩出口的數（21 天季多的花銀兩的地方）：修練、鐵匠鋪、店面讀",
    "economy": "素材與經濟的純規則（升階、捐軍備的上限）：店面、玩法說明、假人讀；銀兩出口、鐵匠鋪、馬市成包之後都還要",
    # 季的世界模型第一批（11 個；第 40 批再收 figures、figure_life、plans、orders、ranks、chapters）：核心的 rules、content、sqlite_world 讀，
    # 決戰、出陣、酒肆與之後的軍情、陣營、大勢人物都靠它們知道這一季的局面
    "timetable": "時刻表（季曆上的大事什麼時候發生、怎麼結算）：核心的 content、rules、sqlite_world、world_state 讀；決戰包的管理者工具、"
                 "軍情、地盤都叫（讀的大勢人物 figures、章回 chapters 第 40 批收進這一層）",
    "front_lines": "戰況變化的說法（大勢@<線> 換成一句話）：核心的 content、journal、rules 讀；決戰包的戰況也用",
    "push": "推力的算式（陣營人數緩衝、每人每日上限、貢獻）：出陣包的約戰與大勢人物、軍令、四勝利都讀",
    "allied": "豪強分屬兩軍（依附哪一軍）：核心的 rules、sqlite_world 讀；決戰、出陣、酒肆三包與懸賞、叛投都叫",
    "wins": "三陣營四勝利（豪強兩本帳、季末四階）：核心的 content、rules 讀；決戰、出陣兩包與列傳、軍情都叫",
    "relations": "人物之間的關係：大勢人物、人物活起來、懸賞、人物對話讀",
    "deeds": "世界記事（你做的事被世界記住）：探索包的走一趟、人物活起來、章回都讀",
    "place_state": "地點會變樣（太平、戰火、淪陷、饑荒、重建；世界活起來第二批）：核心的 rules 讀（事件條件），地盤、領地爭奪、時刻表、"
                   "坐騎（馬市開不開）、人物活起來、盤算都改它或讀它",
    "seats": "第四階席次與每週輪替：叛投、晉升、世界一步讀（讀的 ranks 稱號第 40 批收進這一層）",
    "factions": "陣營規模的換算：席次 seats 讀；陣營包（features/faction，第 35 批）也讀",
    "week_unlock": "功能照週解鎖與三週主題：擂台、懸賞、輿圖、本週卡讀",
    "roster": "同伴的名下與全服唯一：核心的 rules 讀；決戰、出陣、酒肆三包與人物情誼、懸賞、叛投都叫",
    # 地盤與攻城（siege 第 11 批已登記，在最上面）、醫館、散人、一類一顆（行動與地盤＋散人區）
    "territory": "地盤易手（誰控制、駐軍、大本營）：核心的 content、rules、team 讀；探索、出陣、酒肆三包與輿圖、懸賞、經濟都叫",
    "conquest": "領地爭奪的規則（區塊、進度、推、拉、易手）：核心的 content、rules 讀；決戰、出陣兩包與輿圖、軍令、之後的地盤包都叫"
                "（讀璽效 seal_acts：第 51 批進了這一層）",
    "clinic": "醫館（只在城鎮療傷、最近的醫館在哪）：核心的 team 讀；修練頁的療傷、名師指點、買破境丹都問（總表附錄甲：醫館是核心的服務）"
              "（讀輿圖的路線 atlas：第 50 批收進這一層）",
    "ranger": "遊俠名號（散人的成長階梯、經驗倍數）：核心的 rules 讀，Game 的戰後獎勵與狀態列也叫；出陣包與懸賞（bounties）、同伴招募（roster）、"
              "玩家卡（social）、行狀（annals：列傳讀它記下的名號）都叫",
    "precise": "一類一顆（每一顆行動鈕只給一類東西）與算不算城鎮（is_town）：出陣、探索、引導三包的獎勵與懸賞、有所感、玩法說明讀",
    # explore（全部拆包第 18 批）
    "training": "城外分級（最弱的對手分一二三級、江湖話、輿圖地點詳情那一句）：探索包的 _practice_tier、輿圖的地點卡與詳情、引導包的提示與新手目標都讀",
    # 其餘（12 個；總表寫 20 個，rumor_view 第 40 批才收，events、tiers、narration 第 87 批，leaderboard 第 88 批）
    "renown": "名聲（名望、善惡稱號、跨段）：核心的 rules、team、world_state 讀；決戰、探索、宴客、酒肆四包與十幾個舊模組都叫（總表附錄甲裁定）",
    "speech": "玩家寫給別人看的一句話（擋髒話）：探索包的題壁、形象包的招式名與名帖、挑釁共用（總表附錄甲裁定）",
    "jianfa_numbers": "減法季的數字（自己的 pydantic 模型、不 import models）：核心的 models 掛它（總表附錄甲裁定）",
    "outcomes": "隨口應對分岔的純規則：事件檢定（engine，總表第 16 批搬進核心）讀；接 event_llm 的評分",
    "marks": "地方痕跡看得見的純規則：事件、世界一步、天下形勢讀",
    "ollama_client": "本機模型的 client：核心的 naming 讀；人物對話、取名、判讀十幾個舊模組與殼、腳本都經它（模型服務）",
    "power_save": "省電模式（模型卸不卸）：ollama_client 讀；殼 server.py（有人登入就叫模型載起來）與主機端的 warm_keeper 也用（模型服務）",
    "zh": "簡繁轉換（模型寫的字轉成台灣正字）：核心的 content、naming 讀；探索、酒肆兩包與十幾個舊模組都叫（模型服務）",
    "event_llm": "探索的隨口應對（模型只評一個機率）：事件檢定（engine）、隨口應對分岔 outcomes 讀；殼的三段式也用（模型服務）",
    "flavor": "重複內容的模型潤色（世界事件傳聞全服只潤一次）：核心的 sqlite_world 讀；世界一步也叫（模型服務）",
    "playlog": "真人量表（每個帳號每天按了哪幾顆）：只 import 核心的 database；殼記帳、量表腳本讀",
    "prologue": "序章（草廬那幾步）：決戰、探索、出陣、酒肆四包都問「還在序章裡」，引導、開局、輿圖也讀",
    # battle（全部拆包第 8 批：generals 進決戰包時，共用規則層的 siege 讀的那一塊留在這一層；第 15 批 PM 認定第 2 條）
    "chiefs": "龍頭上陣的挑法（誰上陣、份量、池子；原本 generals 的 on、pick）：決戰包開集結派人上陣、共用規則層 siege 的攻城留守都讀",
    # companions（全部拆包第 19 批「先做」：stances 拆兩半，總表附錄甲；行動那一半在人物情誼包）
    "stance_world": "人物心意的世界那一半（這一週的計數、誰照哪一個做事、門檻、換手、每週歸零）：核心的 rules、事件檢定與舊模組 world、figures、events 都讀",
    # story（全部拆包第 30 批：storyline 拆兩半，換字那一小段與別包也要讀的底座在這一層，一條線自己的走法在一條線包）
    "story_base": "一條線的底座與換字：核心的 rules〔fill_marks 換字〕、事件檢定〔記自己寫的那一句〕讀；探索包的擲開頭、有所感包登記頓悟那一條線的鉤子也讀"
                  "（讀輿圖的大區 atlas 第 50 批、章回的大事結果 chapters 第 40 批收進這一層）",
    # craft（全部拆包第 44 批「煉製與自創」：create 進煉製包，認勢要用的擺式幾何抽出來留在這一層）
    "pose": "擺式的幾何（火柴人九個角度 → 勢與偏向，原本在 create.py）：以意成招 moves 認勢讀；煉製包的 create 照名字 re-export，門下頁的說明也讀",
    # core_world2（全部拆包第 40 批「世界模型二」：季的世界模型第一批之後收的六個，與量出來的 rumor_view；這幾個不 import 包，
    # 讀包認領的欄位改問核心的查詢服務 omen_base、feast_base 與底座 story_base，設宴是世界層 life 那一格）
    "figures": "大勢人物（聲威、在場、退場與回來、自然回復與犒軍共用一天的上限 aid_*）：核心的 world〔世界一步〕、rules、timetable 讀；"
               "決戰、人物情誼、大勢人物、軍情、銀兩出口、酒肆、引導、輿圖八包都叫（讀璽效 seal_acts：第 51 批進了這一層）",
    "figure_life": "人物活起來（人物此刻在哪、心事、募兵、走動、求援；每一位對話人物設宴是世界層 life 那一格）：核心的 world 每一步叫；"
                   "宴客、大勢人物、酒肆、決戰、人物情誼五包都讀（讀璽效 seal_acts 第 51 批進了這一層；懸賞第 45 批成包，求援與人物懸賞改讀核心 core/bounty_base；輿圖的大區 atlas 第 50 批收進這一層）",
    "plans": "人物的盤算（每一步推、送到的那一下）：核心的 world 每一步叫、engine.sync 送；人物活起來、大勢人物包的盤算行動讀"
             "（讀璽效 seal_acts：第 51 批進了這一層）",
    "orders": "軍令（每週與每天發令、截糧的站、目標）：核心的 world 週初與每天叫；決戰、軍情、出陣、引導、輿圖五包與假人、見聞的分層讀",
    "ranks": "階級與晉升（稱號、召見、提拔）：核心的 world、rules〔效果 patron、summons_next、promote〕與共用層的 seats 讀；"
             "人物情誼、陣營、引導、軍情、玩家互動、交友、出陣、地盤行動、行路九包都讀（讀輿圖的大區 atlas：第 50 批收進這一層）",
    "chapters": "章回（主線一回一回的規則、份量、做成、卡；開回與收回在一條線包）：核心的 weekcard〔本週卡的章回那一件〕、world、content、"
                "timetable 與底座 story_base 讀；一條線包叫",
    "rumor_view": "見聞的分層（天下、地方、個人線索）：核心的 engine〔見聞頁〕讀；個人線索讀伏筆、機緣（核心的查詢服務 omen_base）與軍令 orders",
    # map2（全部拆包第 50 批「輿圖二」：atlas 拆兩半，這一半不再 import 出陣包、讀包認領的 fs_asking、tagalong 改問核心的 omen_base、travel_base）
    "atlas": "江湖輿圖的地點、大區、路線與走法時間、打擊點、安排前往的條件（圖層、詳情、勝算那一半第 50 批進了輿圖包 layers.py；軍令卡的寫法第二輪第 97 批進了軍情包 order_cards.py）："
             "核心的 engine、content、rules 讀；移動、地盤、設伏、軍情、出陣、人物情誼、酒肆、決戰、引導、輿圖十包與假人都讀",
    # seal（全部拆包第 51 批「玉璽三」：seal_acts 拆兩半，包這一半是 features/seal/acts.py）
    "seal_acts": "璽效查詢（引將釘人、頒詔、承露、傳檄、收心、鎮地的此刻生效與期滿回原處）：核心的 world、rules、team 讀；"
                 "懸賞、人物、宴客、修練、有所感、出陣包與領地爭奪、人物活起來、盤算都讀",
    # persona（合回 develop 第 4 段，PM 定：人物性子留成包，純規則搬到這一層）
    "persona_rules": "人物性子的純規則（值與段、記一筆、每天結算、換段、對話提示、簡介）：人物情誼包的 companion_agent 每一輪對話都叫 ends_for、prompt_lines、hear、covers、NONE，"
                     "手上沒有 ctx；交友包的簡介 socialize/intro.py 讀 view；人物性子包的 rules re-export 同一批物件。只 import 核心的 calendar、rules、models、state",
    # heroines（女子，Joy 2026-11-06「開工」：照 persona_rules 的做法，純規則在這一層）
    "heroine_rules": "女子的純規則（出不出現、給模型的角色與分寸、寫回來的過濾）：人物情誼包的 companion_agent 每一輪對話都叫 role、"
                     "prompt_lines、clean，手上沒有 ctx；女子包的 rules re-export 同一批物件。只 import 核心的 models、state 與同一層的 figures",
    # core_shared（第二輪第 87 批「收口一」：這四格收進來；計畫 docs/superpowers/plans/2026-11-07-第二輪-第87批.md）
    "events": "事件抽選：核心的事件檢定 core/event_check、engine 讀；探索、交友、陣營、軍情、出陣、引導六包都叫；同一層的 narration 讀。只 import 核心與同一層",
    "tiers": "事件分級（五道門、照階抽）：核心的事件檢定 core/event_check、engine、同一層的 events 讀；擂主那道門的名次第 87 批改讀核心的 arena_ranks，不再經舊名 arena",
    "narration": "事件旁白每週改寫：核心的事件檢定 core/event_check、engine 讀；只 import 核心與同一層的 events",
    "fusion": "合成與揣摩：煉製、鐵匠鋪、玩家互動（論武）三包叫，假人 bot、門下頁 art_cards、煉製頁 forge_view 讀；私有意境的取名與收進存檔第 87 批搬進共用層 insights，不再 import 有所感包。"
              "不進任何一包（第二輪總表不做的清單）",
    # core_shared（第二輪第 88 批：art_cards 從 skillview 切出來；leaderboard 收進來；計畫 docs/superpowers/plans/2026-11-07-第二輪-第88批.md）
    "art_cards": "武學與裝備的唯讀卡片（狀態列的用途與提示、療傷鈕、榜單的功法卡與裝備卡、修練頁裝備那一塊）：engine、同一層的 leaderboard、鐵匠鋪、修練、煉製、"
                 "裝備四包讀；只 import 核心與同一層，函式裡也不 import 包",
    "leaderboard": "賽季榜單：核心的 world（收季、江湖史）與 server 讀，人物舉措（月旦評）、玩家互動（名帖）兩包讀；只 import 核心與同一層，功法卡、裝備卡讀 art_cards "
                   "在函式裡（world import 這裡，art_cards 牽動多）",
    # core_bots（第二輪第 89 批「假人一」）
    "bot_base": "假人好幾包都讀的那一半（分數常數、內傷、出陣的值、一次 pick 的快取，第二輪第 101 批再加素材留多少、取名的單子、下一站）：出陣、探索、挑戰本人、移動、決戰、陣營、鐵匠鋪、捐軍備、煉製、修練、有所感、玩家互動這幾包的 bots.py 都叫，放進哪一包都會變成包 import 包，"
                "留在假人殼又得在函式裡跳回去；共用層只有它准拿 Game，碰的名字列在邊界測試的 BOT_BASE_GAME（第二輪第 102 批）；只 import 核心的 rules、team、state、naming、core.bounty_base 與同一層的 allied、atlas、conquest、four_tiers",
}

# core_content（全部拆包第 62 批：內容照包分）：內容檔在誰的資料夾由這一份定，core.features.pack_content 讀它、不讀 FEATURES。契約測試把 FEATURES
# 換成假的包時（monkeypatch），內容的位置不跟著換：內容母本是第一個要它的測試當下建的（conftest.cached_content），碰上被換成 [] 就找不到檔。
DECLARED = tuple(FEATURES)
# core_content（第二輪第 96 批）：共用層那一類的內容驗證回各自模組，14 格的說明在這裡接一句，上面別人的行不動。
for _name in ("timetable", "relations", "plans", "territory", "conquest", "siege", "push", "traits", "signature", "terrain", "battlelog",
              "forge_secrets", "secret_recipes", "orders"):
    SHARED[_name] += "載入時的內容驗證也在這裡：核心的 content 在 validate 裡函式內叫（第二輪第 96 批）。"
# core_content（第二輪第 100 批）：check_figures 從 content.py 搬來，stances、errands 兩格經 features.check_at 問人物情誼包。
SHARED["figures"] += "載入時的內容驗證也在這裡：check_figures，核心的 content 在 validate 裡函式內叫（第二輪第 100 批）。"
# core_rest（第二輪第 99 批）：本體從 Game 搬進這幾格，上面別條線也在改，一句接在這裡
SHARED["renown"] += "一下動作或同步之後接差距、比跨段、寫紀錄（after_action）也在這裡：核心的 engine 留一行委派（第二輪第 99 批）。"
SHARED["marks"] += "同步時的防漏與出過力的行狀（tick、credits）也在這裡：核心的 engine 在 sync.deliver 那一格叫（第二輪第 99 批）。"
SHARED["rumor_view"] += "「你不在的時候」那一則（deliver_away）也在這裡：核心的 sync 最後一句叫（第二輪第 99 批）。"
SHARED["timetable"] += "時刻表大事補進江湖紀錄（deliver_big_events、without_announced）也在這裡：核心的 engine 留一行委派（第二輪第 99 批）。"
SHARED["figures"] += "此地的大勢人物（standing_here）也在這裡：核心的 engine 留一行委派（第二輪第 99 批）。"
SHARED["forge_secrets"] += "說書與殘譜的鑄器口訣（clue_line）也在這裡：核心的事件檢定、探索包直叫（第二輪第 99 批）。"
