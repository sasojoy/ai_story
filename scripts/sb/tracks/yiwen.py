"""same_behavior 一軌一檔：yiwen（這一檔登記 yiwen）。"""
from __future__ import annotations

import json
from pathlib import Path

from sb import harness
from sb.harness import ADMIN, MODEL, emit, register_track
from sb.tracks.peers import PeersScenario

# ── yiwen（異聞第 247 批；開關 Config.yiwen.enabled 預設關＋開季蓋章 WorldState.yiwen_on）：異聞一之一 ──────────────

# 第 269 批：假的說書人回的草稿（原創的字；不連網路）。鍵是（第幾步, 第幾次問：1 第一次、2 重問）；查不到的照 _setup_child 那一層丟連線錯誤（＝替身）。
# 丙（說書人段）：第一步三段、第三段空的、第二段八十字上下（整理後合格）；第二步第一次一段一百字以上（length）、重問合格；第三步合格。
SCRIBE_DRAFTS = {
    (1, 1): {"text": ["你順著那撐篙的人看去，霧裡那條小船停在灘頭，不再往前。",
                      "那啞巴放下竹篙，朝你比了個手勢，又指了指對岸的山腳。你看見山腳下有一間塌了半邊的草屋，屋前掛著一盞還沒熄的燈籠，夜風吹得它不住地左右搖晃，像是在等誰回去。",
                      ""],
             "options": ["跟他上船過去", "先問他從哪裡來", "繞到山腳去看"],
             "ledger": ["在場：你、撐篙的啞巴", "你手上：無", "你知道：對岸草屋有燈", "未了：那燈是給誰留的"]},
    (2, 1): {"text": ["你跨上小船，啞巴一言不發，撐著篙往對岸去。",
                      "船行到河心，水聲忽然大了起來，你低頭看見船底的木板裂開一道細縫，河水從縫裡慢慢滲上來。啞巴卻像沒看見似的，只顧著撐篙，你只好脫下外衫塞住那道縫，雙手按著，直到船頭碰上對岸的沙灘，才鬆了一口氣，抬頭望向那間草屋。"],
             "options": ["推門進草屋", "喊一聲屋裡的人", "守在門外等著"],
             "ledger": ["在場：你、撐篙的啞巴", "你手上：濕了的外衫", "你知道：草屋裡有人咳嗽", "未了：咳嗽的是誰"]},
    (2, 2): {"text": ["你跨上小船，啞巴一言不發，撐著篙往對岸去。",
                      "船頭碰上沙灘，你聽見草屋裡有人咳嗽，燈籠跟著晃了一下。"],
             "options": ["推門進草屋", "喊一聲屋裡的人", "守在門外等著"],
             "ledger": ["在場：你、撐篙的啞巴", "你手上：無", "你知道：草屋裡有人咳嗽", "未了：咳嗽的是誰"]},
    (3, 1): {"text": ["你推門進去，屋裡一個老婦人正替燈添油，見了你也不驚。",
                      "她說這盞燈是替撐船的兒子點的，你回頭，岸邊的船已經不見了。"]},
}
# 甲（接替段，新的一季）：第一步合格；第二步兩次都不合格（只有一段、做法只有兩個）＝替身；第三步合格。
RELAY_DRAFTS = {
    (1, 1): {"text": ["你撥開路旁的荊棘，看見一塊石碑半埋在土裡，碑上刻著模糊的字。",
                      "碑後有個背柴的少年探頭看你，手裡攥著一枚磨得發亮的銅片。"],
             "options": ["蹲下細看碑文", "問那少年銅片", "裝作沒看見走開"],
             "ledger": ["在場：你、背柴的少年", "你手上：無", "對方手上：銅片", "未了：碑上刻的是什麼"]},
    (2, 1): {"text": ["你蹲下身子，用袖子拂去碑上的塵土，那少年也湊過來看。"],
             "options": ["念出碑上的字", "問少年認不認得", "把碑扶正"],
             "ledger": ["在場：你、背柴的少年", "你手上：無", "未了：碑上刻的是什麼"]},
    (2, 2): {"text": ["你蹲下身子，用袖子拂去碑上的塵土。", "那少年也湊過來看，指著碑角一道刻痕。"],
             "options": ["念出碑上的字", "問少年認不認得"],
             "ledger": ["在場：你、背柴的少年", "你手上：無", "未了：碑上刻的是什麼"]},
    (3, 1): {"text": ["你照著碑上的刻痕往前走，在一棵老樹下停住腳步。",
                      "樹根底下壓著半截銅片，跟那少年手裡的正好合得上。"]},
}
# 第 284 批（異聞三）岔路段：沈鐵衣在第二步開的那一條（第三條岔路），第一次就合格。
BRANCH_DRAFTS = {
    (2, 1): {"text": ["你換了個念頭，繞到石碑背面，碑底壓著一片燒過的竹簡。",
                      "竹簡上只剩半行字，寫著某年某月有人在此埋過一只木匣。"],
             "options": ["挖開碑底的土", "把竹簡收進懷裡", "去問村裡的老人"],
             "ledger": ["在場：你", "你手上：燒過的竹簡", "你知道：碑底埋過木匣", "未了：木匣還在不在"]},
}
# 第 287 批 mine 段：柳如眉在第二步開的那一條（整則第四條岔路），第一次就合格。
MINE_DRAFTS = {
    (2, 1): {"text": ["你不看碑，反倒順著荊棘叢往低處走，聽見草裡有細細的水聲。",
                      "一道山泉從石縫裡流出來，泉邊擱著一只缺了口的陶碗，碗底還是濕的。"],
             "options": ["端起陶碗細看", "順著泉水往上找", "在泉邊坐下等人"],
             "ledger": ["在場：你", "你手上：無", "你知道：泉邊有人剛喝過水", "未了：喝水的人去了哪裡"]},
}
# 第 287 批 seek 段：帶尋異符撞見的那一則的第一幕：第一次只有一段（paras，不合格）、重問兩段三個做法（合格）＝寫成、扣一張。
SEEK_DRAFTS = {
    (1, 1): {"text": ["你走到渡口，船家正收起纜繩，說今晚不再開船了。"],
             "options": ["問船家為何不開", "在渡口等到天黑", "沿著河岸往下走"],
             "ledger": ["在場：你、收纜的船家", "你手上：無", "未了：今晚為何不開船"]},
    (1, 2): {"text": ["你走到渡口，船家正收起纜繩，說今晚不再開船了。",
                      "你瞥見他腳邊放著一盞沒點的燈，燈罩上貼著一張寫了字的黃紙。"],
             "options": ["問船家為何不開", "看清燈罩上的字", "沿著河岸往下走"],
             "ledger": ["在場：你、收纜的船家", "你手上：無", "對方手上：纜繩", "未了：燈罩上寫的是什麼"]},
}
# 第 290 批 reports2 段：拂衣客重放甲的第一幕、在第二步自己說一句（SAID_OUT），第一次就合格（自己說寫成的那一幕，給檢舉原話用）。
OUTSIDER_DRAFTS = {
    (2, 1): {"text": ["你彎腰撿起那截斷箭，箭桿上纏著一圈褪了色的紅線。",
                      "執旗的小兵看見斷箭，臉色一白，伸手要拿回去，又縮了手。"],
             "options": ["把斷箭還給小兵", "問紅線是誰纏的", "揣進懷裡不作聲"],
             "ledger": ["在場：你、執旗的小兵", "你手上：斷箭", "你知道：小兵認得這截箭", "未了：紅線是誰纏的"]},
}
_YIWEN_CLIENTS: dict[type, type] = {}


def _yiwen_client(base: type) -> type:
    """說書人的假模型（base 是 _setup_child 那一層換好的 client 類別；同 _arts_client）：MODEL["yiwen"] 開著時照（第幾步, 第幾次問）
    回寫死的草稿、收到的訊息記在 MODEL["yiwen"]["seen"]；查不到、或沒開著，照 base（丟連線錯誤）。不看 schema 名、不讀提示判第幾步。"""
    if base not in _YIWEN_CLIENTS:
        class YiwenClient(base):
            def chat_structured(self, messages, schema, *a, **k):
                fake = MODEL.get("yiwen")
                if fake is None:
                    return super().chat_structured(messages, schema, *a, **k)
                fake["seen"].append([dict(m) for m in messages])
                ask = sum(1 for m in messages if m.get("role") == "user")
                draft = fake["drafts"].get((fake["step"], ask))
                if draft is None:
                    return super().chat_structured(messages, schema, *a, **k)
                return schema(**draft)

        _YIWEN_CLIENTS[base] = YiwenClient
    return _YIWEN_CLIENTS[base]


class YiwenScenario(PeersScenario):
    """異聞的一軌（第 247 批；--track yiwen，自己一個資料庫）。借 peers 一軌的小工具（edit_state、begin 清榜單快取）。班底的名字都是原創。
    關著段（記憶體裡把開關關掉）：探索一段、/api/do/yiwen_step 回空、讀 /api/main 的 yiwen 鍵與存檔那一格。
    開著段（記憶體裡打開、這一季補蓋章、撞見機率調成 1）：甲在野地探索撞見、撞見卡、三步都按第一顆（每一幕是替身）、收起。
    後半第一件事無條件重新登入、再打開：乙在同一處重走（重走機率調成 1）、先按別人沒走過的那一顆（異聞三之後是 free：開自己的岔路），
    接著兩步寫新幕（替身），第三下卡已經走完、回空；存檔的 own_from 不是 -1（第 295 批讀回來對）。重放由 omenprep、reports2 守。
    收季、開下一季：眼前那一則清空、下一季照開關蓋章。
    說書人段（第 252 批，前半最後一段 scribe）：第 269 批起走真的 writer.write_scene（整理、檢查、重問的話），假的說書人換在
    OllamaClient.from_config 那一層（SCRIBE_DRAFTS 照第幾步、第幾次問回寫死的草稿，不連網路），server.screen_text 照字回 ok／bad；
    丙在山地探索撞見另一句（全服每天的名額記憶體調成 2），第一步自己說一句審得過的（草稿三段、第三段空的，整理後寫成）、第二步自己說一句審字擋的
    （refuse_typed、tries 1、什麼都沒寫）、再按第一顆（第一次一段太長，重問那一句印出來，重問寫成），第三步寫成（收場）；每一下印那一幕的 fallback。
    接替段（第 269 批，後半最後一段 relay，新的一季）：甲在野地撞見，第一步寫成、第二步自己說要等級的（ask 那一道擋：refuse_typed、tries 不加）、
    再按第一顆兩次都不合格＝替身（做法是第一步沒被選的兩顆加補位）、第三步寫成（提示裡的帳是第一步的，印出來）。
    以下是異聞三（#354：Joy 2026-11-30 拿掉問路香，一個人在一則上免費開一條自己的路〔per_player_branches〕、整則到 branch_cap 就滿；尋異符）：
    岔路段（第 284 批，branches）：整則的上限記憶體調成 3；乙、晚來的顧長風在第一步各開一條，沈鐵衣重放甲的第一幕、在第二步開第三條（寫成），
    柳如眉在同一處看到那一顆 full、按下去回 full_here。
    開過了段（第 287 批，mine）：上限放回 5；顧長風收起、重走、重放到第二步：沒人走過的那一顆是 mine、自己說 locked，按與自己說都回 mine_here；
    柳如眉在同一處是 free、開第四條（寫成）。
    全圖段（第 287 批，tree）：沈鐵衣第三步寫成、柳岸生兩幕替身，各走完印全圖（card.tree，只在走完的卡上）與 left；上限記憶體調成 4 看 branches 0；
    沈鐵衣用易名帖改名（管理者補發五銖〔mall_reissue 不帶 coin；season21、week7 元寶拆兩種開著，易名帖與尋異符都收五銖；test 設定沒有商城〕、
    買帖、/api/mall/rename）：旁檔的鍵跟著換（own、left.mine），署名（by_shown）照舊。
    尋異符段（第 287 批，seek；第 295 批改）：新帳號沒有符按帶著回空；異聞記憶體關著買不到、打開買兩張（餘額印元寶、五銖兩種）；
    帶著到野地之前，這一季野地還空著的開場先用佔位佔滿（記憶體裡寫進 world.yiwen.taken，段裡 finally 整批刪掉、讀回來跟放之前一樣）：
    探索回 seek_none 那一句、沒有卡、符沒扣（have 2、存檔 [True, 0]）；到渡口必定撞見渡口類的一句（mark first）、看開場、放下都不扣；
    再撞見，叫不到說書人回 paid_retry 不扣；第一次不合格、重問合格＝寫成，扣一張、多 SEEK_USED；
    一季上限記憶體調成 1 後回到原本的機率（調成 0：撞不到）；發掘天數記憶體調成 0 帶著探索回 full；收起符。
    這一軌走不到的：測試內容（test 設定）走舊探索，撞不到異聞（總計畫「對不上的」第 13 條）：那一種設定兩邊照樣一樣，第 295 批讀回來對的檢查只在
    season21、week7 擋；真的模型、B 段排隊與 busy（佇列在測試裡守）；C 段重數的 full_paths／mine_here 與旁檔 add_node 的 mine、full（要 A、C 之間有人搶先寫）、
    taken；商品下架之後手上的符、季中關開關。
    檢舉段（#355 異聞四，reports；接在 branches 後面、mine 前面：沈鐵衣還沒改名）：岔路段那一則的第一幕，柳如眉按讀不通、三個人檢舉這一段（到門檻先遮）、
    管理頁的「異聞檢舉」、管理者看過還原。
    定論段（#355，verdict；它把時間快轉過定論的時刻）：世界那一格定論：全服的定論記號、甲的異聞錄、那一則的全圖、柳如眉那一張卡。
    以下是第 290 批補的（#355 其餘的路；verdict 之前的段一步不動，omenprep 插在 verdict 前，其餘接在後面）：
    兆頭段（omenprep）：四個新帳號投官軍、在野地重走甲那一條（重放 0、0、0）走完：定論那條路足跡五、官軍四比黃巾零＝兆頭給官軍；
    負笈生在野地撞見另一句、看開場、一幕都不寫。印野地那一條戰線、甲的名望、全服佔著的開場。
    定論段多印：戰線推力之後（推了 omen_push；season21 看得出 +3，week7 那 73 小時裡戰線另外動了、看不出來）、甲的名望之後與「異聞定論」那一則紀錄、
    負笈生過了 pending_hours（名額放回、gone 那一句）、兆頭的人那張卡的定論框。
    檢舉二段（reports2）：甲第一幕的原話三人檢舉＝先遮（卡的 pick、朱批、重放的回聲換 removed；路牌的 label 照舊是原話）；
    拂衣客重走、第二步自己說寫成一幕，他與顧長風（按 zhupi 重放）檢舉那一句（兩人，不到門檻）；不是自己說的第二步、不合法的 target／kind、
    讀不通配 words 都 404；讀不通到門檻（甲第一幕：三人、看過的九人兩成在預設值下一定過）＝那一幕換梗概；別季那一則的幕 404。
    第 295 批段尾：甲的第二步那一幕，記憶體把 unreadable_share 調高（門檻比 unreadable_reports 多一票），三票還不是梗概、第四票才換（兩成那一半）。
    管理者段（admin）：不是管理者打五個動作各一次（400 同一句）；禁寫（預設天數）→ 卡上自己說那一格 spent、自己說回 locked 那一句、管理頁 muted；
    解禁 → open；再禁寫按一顆現成的照樣寫下去（禁寫只擋自己說）；禁寫找不到的人；下架一幕（乙開的那一條第一幕）、抹掉原話（拂衣客那一幕）、
    看過沒事（甲第一幕的原話）、下架找不到的；之後印卡、全圖、異聞錄、管理頁。
    往季段（past）：上一季的異聞錄（book?season=1）與那兩則的全圖；定論之後聽松客重走那一則走完，卡上的定論框。
    撤下段（takedown；撤了那一則就沒了，排在後面）：負笈生重走停在第二步、管理者撤下整則；負笈生、柳如眉、顧長風下一次同步卡清掉、紀錄多 gone 那一句；
    異聞錄與全圖只剩標題、對那一則的幕檢舉 404、撤下找不到的。
    關著二段（closed2）：記憶體關掉開關，三條路由與五個管理者動作都 404（gate 先於登入），段尾開回。
    逾時公開段（第 295 批，lapse；接在最後，前面的段一步不動）：宿雁生在野地撞見、第一步寫成、卡留著（WALKING）：別人看那一則 404；
    管理者快轉 pending_hours 多一小時（小於 verdict_hours，不碰定論）、世界那一格把它照已寫的公開：同一個 GET 200、OPEN；
    宿雁生下一次同步卡清掉、紀錄多 gone 那一句。異聞錄 book() 不看狀態，不印。
    第 290 批走不到的：讀不通到門檻之後還原（程式沒有這條路）；禁寫跨季（季鐘）；
    原話的 abuse 自己說那一幕到門檻（看過那一幕的只有兩個人）；test 設定照舊撞不到異聞。"""

    LEAD, TRAIL, SCRIBE = "霜橋客", "柳岸生", "墨池翁"
    PLAYERS = {LEAD: None, TRAIL: None, SCRIBE: None}
    SAID_OK, SAID_BAD = "一個撐篙的啞巴", "罵他是個蠢貨"  # 說書人段：自己說的兩句（後一句假的審字判 bad）
    NEWBIE = "遠客"
    PHASES_FIRST = ["setup", "seat", "closed", "meet", "walk", "scribe"]
    PHASES_SECOND = ["resume", "trail", "season", "relay", "branches", "reports", "mine", "tree", "seek", "omenprep", "verdict",
                     "reports2", "admin", "past", "takedown", "closed2", "lapse"]  # 第 290 批：omenprep 插在 verdict 前，其餘接在後面；第 295 批 lapse 接在最後
    OMEN = ("鐵笛翁", "問渠生", "折柳郎", "聽潮叟")  # 第 290 批 omenprep：投官軍、重走甲那一條走完（定論那條路的足跡湊兩軍差）
    PENDING = "負笈生"  # 第 290 批：在野地撞見、一幕都不寫（過了 pending_hours 名額放回）；takedown 段再重走、被整則撤下
    LAPSER = "宿雁生"  # 第 295 批 lapse：撞見、第一步寫成、卡留著，過了 pending_hours 被照已寫的公開
    OUTSIDER = "拂衣客"  # 第 290 批：重走時自己說寫成一幕；不是管理者時打管理者動作；被禁寫與解禁
    SAID_OUT = "撿起地上的斷箭"  # 第 290 批 reports2：拂衣客第二步自己說的那一句（假的審字判 ok）
    SAID_MUTED = "朝營門喊一聲"  # 第 290 批 admin：禁寫之後自己說的那一句（A 段就擋：locked）
    LATE = ("顧長風", "沈鐵衣", "柳如眉")  # 第 284 批岔路段才開帳號的三個人（開第二條、在第二步開第三條、整則開滿了）
    SAID_MINE = "回頭看一眼來時的路"  # 第 287 批 mine 段：開過一條的人在別處自己說（A 段就擋：mine_here）
    RENAMED = "寒汀叟"  # 第 287 批 tree 段：沈鐵衣用易名帖改成的名號（原創）
    SEEKER = "聽松客"  # 第 287 批 seek 段才開帳號的人（帶尋異符）
    SAID_ASK = "把我的等級加滿"  # 接替段：自己說一句要等級的（typed_problem 的 ask 那一道擋）

    def __init__(self, root: Path, profile: str, db: Path):
        super().__init__(root, profile, db)
        from tianxia import ollama_client

        inner = ollama_client.OllamaClient.from_config.__func__  # _setup_child 換好的那一層（不連網路）

        def from_config(cls, cfg):  # 第 269 批：假的說書人換在最外層（Game.client 每個請求都經這裡重建；within_budget 的複本保留類別）
            client = inner(cls, cfg)
            if client is not None:
                client.__class__ = _yiwen_client(type(client))
            return client

        ollama_client.OllamaClient.from_config = classmethod(from_config)

    def press(self, who: str, body: dict, step, drafts):
        """打一下 /api/do/yiwen_step；給了 drafts 就在這一個請求前後開著假的說書人（第幾步由這裡定）。回（回話, 假模型收到的訊息）。"""
        if drafts is None:
            return self.do(who, "yiwen_step", body), []
        MODEL["yiwen"] = {"step": step, "drafts": drafts, "seen": []}
        try:
            return self.do(who, "yiwen_step", body), MODEL["yiwen"]["seen"]
        finally:
            MODEL["yiwen"] = None

    def fallback_of(self, who: str) -> None:
        """剛寫的那一幕是寫成的（0）還是替身（1）：旁檔那個節點的 fallback（只印這一格，不印節點的其他欄）。"""
        from tianxia.features.yiwen import store

        w = self.chars.load(who).player.yiwen
        side = store.store_of_world(self.world)
        node = side.node(w.node) if side is not None and w is not None and w.node is not None else None
        emit(f"{who} 這一幕 fallback", node.get("fallback") if isinstance(node, dict) else None)

    def live(self) -> bool:
        """這一包進了 base 才比（波 AF 修正）：base 還沒有 Config.yiwen（新包那一波），或這一次是 compare --new yiwen（head 那一邊），
        兩邊都只寫同一行、不走異聞的段，免得 base 那一邊 AttributeError、head 那一邊整段都是新包的差異。selftest 與之後的波照整段跑。"""
        return hasattr(self.c.config, "yiwen") and "yiwen" not in harness.NEW["packages"]

    def switch(self, on: bool) -> None:
        t = self.c.config.yiwen
        t.enabled = on
        t.discover_chance = 1.0 if on else 0.0  # 第 290 批：關著放回開世界時的值（base.Scenario 壓成 0）
        t.rewalk_chance = 1.0 if on else 0.0
        if on:
            self.world.mutate(lambda st: setattr(st.season, "yiwen_on", True))

    def wild(self) -> str:
        from tianxia.core import explore_base

        if "yingchuan_wilds" in self.c.locations:  # 正式內容：潁川郊野（野地，沒有決戰的大區）
            return "yingchuan_wilds"
        return next((lid for lid, loc in sorted(self.c.locations.items()) if explore_base.kind_of(self.c.config.jianfa, loc).kind == "wild"),
                    self.hub())

    def yiwen_of(self, who: str, tag: str) -> None:
        main = self.main(who)
        main = main.get("main", main) if isinstance(main, dict) else {}
        emit(f"{who} {tag}：main.yiwen", main.get("yiwen") if isinstance(main, dict) else None)
        w = self.chars.load(who).player.yiwen
        emit(f"{who} {tag}：存檔", w.model_dump(mode="json") if w is not None else None)
        emit(f"{who} {tag}：選單", sorted(i for i in self.ids(main) if i.startswith("yiwen:")))

    def card(self, who: str):
        main = self.main(who)
        main = main.get("main", main) if isinstance(main, dict) else {}
        y = main.get("yiwen") if isinstance(main, dict) else None
        return y.get("card") if isinstance(y, dict) else None

    def expect(self, ok: bool, what: str) -> None:
        """第 295 批（手冊 AW 第 3 條）：要緊的一步讀回來對；沒成就停、不往下比（兩邊一樣不等於走到了）。test 設定撞不到異聞，只在別的設定擋。"""
        if not ok and self.profile != "test":
            raise RuntimeError(f"yiwen 軌的前提不成立（第 {harness.STEP[0]} 步）：{what}")

    def explore(self, who: str):
        """探索一段；回探索那一下的回應（第 295 批：seek 段要讀回話；選單上沒有探索回 None）。"""
        self.edit(who, lambda p: setattr(p, "stamina", float(self.c.config.stamina_max)))
        if "act:explore" not in self.ids(self.main(who)):
            emit(f"{who} 選單上沒有探索", sorted(self.ids(self.main(who)))[:20])
            return None
        got = self.choose(who, "act:explore")
        emit(f"{who} 探索", got)
        return got

    def steps(self, who: str, picks=(0, 0, 0), first=None, drafts=None):
        """照 picks 一步一步按；給了 drafts（第 269 批）就開著假的說書人，first 是第一下的第幾步，每一下多印 fallback。回最後一下假模型收到的訊息。"""
        seen = []
        for n, i in enumerate(picks):
            card = self.card(who)
            if card is None:
                emit(f"{who} 沒有撞見卡", None)
                return seen
            body = {"tale": card["tale"], "opening": card["opening"], "node": card["node"], "pick": i}
            got, seen = self.press(who, body, None if first is None else first + n, drafts)
            emit(f"{who} 按第 {i} 顆", got)
            emit(f"{who} 那一張卡", self.card(who))
            if drafts is not None:
                self.fallback_of(who)
        return seen

    # ── 段落 ──

    def seat(self) -> None:
        here = self.wild()
        for who in self.PLAYERS:
            self.place(who, here)
            self.edit(who, lambda p: setattr(p.member, "level", 20))
        emit("坐在", here)
        for who in self.PLAYERS:
            self.main(who)

    def closed(self) -> None:
        if not self.live():
            emit("異聞這一軌", "這一包還沒進 base（或 --new yiwen）：異聞的段不比")
            return
        self.switch(False)
        self.explore(self.LEAD)
        emit("關著按 yiwen_step", self.do(self.LEAD, "yiwen_step", {"tale": 1, "opening": "fog_figure", "node": 0, "pick": 0}))
        self.yiwen_of(self.LEAD, "關著")

    def meet(self) -> None:
        if not self.live():
            return
        self.switch(True)
        self.c.config.guard.enabled = False  # 親衛隊長第一段就撞見那個孩子（接管選單）：這一軌只看異聞
        self.explore(self.LEAD)
        self.yiwen_of(self.LEAD, "撞見")

    def walk(self) -> None:
        if not self.live():
            return
        self.steps(self.LEAD)
        self.yiwen_of(self.LEAD, "走完")
        emit("收起", self.choose(self.LEAD, "yiwen:drop"))
        self.yiwen_of(self.LEAD, "收起")

    def place_of(self, kind: str) -> str:
        from tianxia.core import explore_base

        return next((lid for lid, loc in sorted(self.c.locations.items()) if explore_base.kind_of(self.c.config.jianfa, loc).kind == kind),
                    self.hub())

    def say(self, who: str, text: str, step=None, drafts=None):
        card = self.card(who)
        if card is None:
            emit(f"{who} 沒有撞見卡", None)
            return []
        body = {"tale": card["tale"], "opening": card["opening"], "node": card["node"], "pick": "typed", "text": text}
        got, seen = self.press(who, body, step, drafts)
        emit(f"{who} 自己說「{text}」", got)
        emit(f"{who} 那一張卡", self.card(who))
        w = self.chars.load(who).player.yiwen
        emit(f"{who} 自己說之後 tries", w.tries if w is not None else None)
        if drafts is not None:
            self.fallback_of(who)
        return seen

    def scribe(self) -> None:
        if not self.live():
            return
        import server

        # 第 269 批：走真的 writer.write_scene（假的說書人換在 from_config，見 __init__ 與 press）；審字照舊用假的
        real = (server.screen_text, self.c.config.yiwen.free_daily_cap)
        server.screen_text = lambda game, text, kind: "bad" if "蠢" in text else "ok"
        self.c.config.yiwen.free_daily_cap = 2
        try:
            here = self.place_of("hill")
            self.place(self.SCRIBE, here)
            self.edit(self.SCRIBE, lambda p: setattr(p.member, "level", 20))
            emit("丙坐在", here)
            self.explore(self.SCRIBE)
            self.yiwen_of(self.SCRIBE, "撞見")
            self.say(self.SCRIBE, self.SAID_OK, 1, SCRIBE_DRAFTS)
            self.say(self.SCRIBE, self.SAID_BAD, 2, SCRIBE_DRAFTS)
            card = self.card(self.SCRIBE)
            if card is None:
                emit(f"{self.SCRIBE} 沒有撞見卡", None)
            else:
                body = {"tale": card["tale"], "opening": card["opening"], "node": card["node"], "pick": 0}
                got, seen = self.press(self.SCRIBE, body, 2, SCRIBE_DRAFTS)
                emit(f"{self.SCRIBE} 按第 0 顆", got)
                emit(f"{self.SCRIBE} 那一張卡", self.card(self.SCRIBE))
                self.fallback_of(self.SCRIBE)
                emit(f"{self.SCRIBE} 重問那一句", seen[-1][-1]["content"] if seen and len(seen[-1]) > 1 else None)
                self.steps(self.SCRIBE, (0,), 3, SCRIBE_DRAFTS)
            self.yiwen_of(self.SCRIBE, "說完")
        finally:
            server.screen_text, self.c.config.yiwen.free_daily_cap = real

    def resume(self) -> None:
        if not self.live():
            return
        # 後半是另一個行程：記憶體裡的設定先照前半收尾的樣子擺回去（不打請求），再無條件重新登入
        self.c.config.yiwen.enabled = True
        self.c.config.yiwen.discover_chance = 0.0
        self.c.config.yiwen.rewalk_chance = 1.0
        self.c.config.guard.enabled = False
        self.login_all()

    def trail(self) -> None:
        if not self.live():
            return
        self.explore(self.TRAIL)
        self.yiwen_of(self.TRAIL, "重走")
        card = self.card(self.TRAIL)
        if card is not None:
            emit("別人沒走過的那一顆", self.do(self.TRAIL, "yiwen_step", {"tale": card["tale"], "opening": card["opening"], "node": 0, "pick": 1}))
        self.steps(self.TRAIL)
        self.yiwen_of(self.TRAIL, "重走完")
        w = self.chars.load(self.TRAIL).player.yiwen
        self.expect(w is not None and w.own_from != -1, "trail：按了別人沒走過的那一顆，存檔的 own_from 還是 -1（沒開成自己的岔路）")

    def season(self) -> None:
        if not self.live():
            return
        self.do(ADMIN, "end_season")
        self.main(self.TRAIL)
        self.do(ADMIN, "next_season")
        self.yiwen_of(self.TRAIL, "下一季")
        emit("下一季的章 yiwen_on", getattr(self.world.get_season(), "yiwen_on", None))

    def relay(self) -> None:
        """第 269 批：新的一季，甲撞見一則：第一步寫成、第二步先自己說要等級的（ask 擋）、再按第一顆兩次都不合格＝替身
        （寫成的一幕之後接替身）、第三步寫成（提示裡的帳是第一步的）。放在最後一段：前面每一段的步數都不動。"""
        if not self.live():
            return
        self.switch(True)
        t = self.c.config.yiwen
        real = (t.free_daily_cap, t.free_per_player)
        t.free_daily_cap, t.free_per_player = 9, 9
        try:
            self.main(self.LEAD)  # 新的一季第一次同步（開季準備卡、回起點）先過，再擺到野地
            self.place(self.LEAD, self.wild())
            self.edit(self.LEAD, lambda p: setattr(p.member, "level", 20))
            self.explore(self.LEAD)
            self.yiwen_of(self.LEAD, "接替撞見")
            self.steps(self.LEAD, (0,), 1, RELAY_DRAFTS)
            self.say(self.LEAD, self.SAID_ASK, 2, RELAY_DRAFTS)
            self.steps(self.LEAD, (0,), 2, RELAY_DRAFTS)
            seen = self.steps(self.LEAD, (0,), 3, RELAY_DRAFTS)
            prompt = seen[0][0]["content"] if seen else ""
            head = "【帳】（上一幕結束時）"
            tail = prompt.split(head, 1)[1].splitlines()[1:] if head in prompt else []
            ledger = []
            for line in tail:
                if not line.startswith("- "):
                    break
                ledger.append(line)
            emit(f"{self.LEAD} 第三步的帳", ledger)
            self.yiwen_of(self.LEAD, "接替")
        finally:
            t.free_daily_cap, t.free_per_player = real


    def late_player(self, who: str) -> None:
        """岔路段才開的帳號（放在最後一段：前面每一段的步數都不動）：開帳號、建角色、跳過序章、選完開季的事。"""
        self.clients[who] = self.TestClient(self.server.app)
        self.passwords[who] = "pw-" + self.login_of(who)
        self.sign_up(who)
        self.call(who, "POST", "/api/character", {"name": who, "gender": "男"})
        self.do(who, "skip_tutorial")
        self.settle_choices(who)

    def branches(self) -> None:
        """第 284 批（異聞三；Joy 2026-11-30 拿掉問路香：每個人在每一則上免費開一條自己的路，整則有上限）：甲接替段那一則公開之後，
        乙按沒人走過的那一顆開第一條、晚來的顧長風開第二條；沈鐵衣重放第一幕、在第二步開第三條（說書人寫成）；
        這一段把整則的上限調成 3，柳如眉走到沒人走過的那一顆被擋（只能走前面的人選過的）。"""
        if not self.live():
            return
        t = self.c.config.yiwen
        real = (t.discover_chance, t.rewalk_chance, t.branch_cap)
        t.discover_chance, t.rewalk_chance, t.branch_cap = 0.0, 1.0, 3
        try:
            emit("甲收起", self.choose(self.LEAD, "yiwen:drop"))
            here = self.wild()
            for who in self.LATE:
                self.late_player(who)
            for who in (self.TRAIL, *self.LATE):
                self.main(who)
                self.settle_choices(who)  # 新的一季的開季準備卡（丙這一季還沒同步過）
                self.place(who, here)
                self.edit(who, lambda p: setattr(p.member, "level", 20))
                for _ in range(4):  # 探索一段先撞上別的事（事件、有所感）：選掉再探一次
                    self.explore(who)
                    if self.card(who) is not None:
                        break
                    self.settle_choices(who)
            third, fifth, sixth = self.LATE
            for who, pick in ((self.TRAIL, 1), (third, 2)):
                card = self.card(who)
                emit(f"{who} 路牌", [c.get("state") for c in card["choices"]] if card else None)
                self.steps(who, (pick,))
            self.steps(fifth, (0,))  # 重放第一幕
            card = self.card(fifth)
            emit(f"{fifth} 第二步的路牌", [c.get("state") for c in card["choices"]] if card else None)
            emit(f"{fifth} 還能開", card.get("left") if card else None)
            if card is not None:
                body = {"tale": card["tale"], "opening": card["opening"], "node": card["node"], "pick": 1}
                got, _ = self.press(fifth, body, 2, BRANCH_DRAFTS)
                emit(f"{fifth} 開自己的路", got)
                self.fallback_of(fifth)
                emit(f"{fifth} 那一張卡", self.card(fifth))
            self.steps(sixth, (0,))
            card = self.card(sixth)
            emit(f"{sixth} 第二步的路牌", [c.get("state") for c in card["choices"]] if card else None)
            if card is not None:
                body = {"tale": card["tale"], "opening": card["opening"], "node": card["node"], "pick": 2}
                emit(f"{sixth} 開滿了", self.press(sixth, body, None, None)[0])
            self.yiwen_of(sixth, "開滿了")
        finally:
            t.discover_chance, t.rewalk_chance, t.branch_cap = real

    # ── 第 287 批：#354 補的三段（mine、tree、seek；接在 branches 後面，前面每一段的步數都不動）──

    def signs(self, who: str, tag: str):
        """印路牌（每一顆的 state）、left、自己說那一格的 state；回那一張卡。"""
        card = self.card(who)
        emit(f"{who} {tag}：路牌", [c.get("state") for c in card["choices"]] if card else None)
        emit(f"{who} {tag}：還能開", card.get("left") if card else None)
        emit(f"{who} {tag}：自己說", card["typed"].get("state") if card else None)
        return card

    def mine(self) -> None:
        """「你開過了」：顧長風（第一步開過第二條）收起、重走這一則，重放甲的第一幕到第二步：沒人走過的那一顆是 mine、自己說那一格 locked，
        按下去與自己說都回 mine_here；柳如眉（還沒開過）停在同一個節點，那一顆是 free，開第四條（說書人寫成）；顧長風再看一次三顆都 walked。"""
        if not self.live():
            return
        t = self.c.config.yiwen
        real = (t.discover_chance, t.rewalk_chance)
        t.discover_chance, t.rewalk_chance = 0.0, 1.0
        third, _, sixth = self.LATE
        try:
            emit(f"{third} 收起", self.choose(third, "yiwen:drop"))
            for _ in range(4):  # 同 branches：探索先撞上別的事就選掉再探
                self.explore(third)
                if self.card(third) is not None:
                    break
                self.settle_choices(third)
            self.signs(third, "重走第一步")
            self.steps(third, (0,))  # 重放甲的第一幕
            card = self.signs(third, "第二步")
            if card is not None:
                body = {"tale": card["tale"], "opening": card["opening"], "node": card["node"], "pick": 2}
                emit(f"{third} 按沒人走過的那一顆", self.press(third, body, None, None)[0])
                self.say(third, self.SAID_MINE)
            card = self.signs(sixth, "第二步")
            if card is not None:
                body = {"tale": card["tale"], "opening": card["opening"], "node": card["node"], "pick": 2}
                got, _ = self.press(sixth, body, 2, MINE_DRAFTS)
                emit(f"{sixth} 開自己的路", got)
                self.fallback_of(sixth)
                self.signs(sixth, "開了之後")
            self.signs(third, "柳如眉開了之後")
        finally:
            t.discover_chance, t.rewalk_chance = real

    def tree(self) -> None:
        """走完看全圖：沈鐵衣在自己開的那一條走第三步（寫成）、柳岸生在自己那一條按兩下（替身）走完，各印全圖（card.tree）與 left；
        整則的上限在記憶體調成 4（已經開了四條）再讀一次：left.branches 0、沒人走過的做法照列。
        沈鐵衣用易名帖改名（管理者發元寶、買帖、POST /api/mall/rename）：旁檔的鍵跟著換，全圖的 own、left.mine 照新的鍵算；
        署名（by，存的是說話那一刻的名號）照舊。"""
        if not self.live():
            return
        t = self.c.config.yiwen
        _, fifth, _ = self.LATE
        real = t.branch_cap
        try:
            seen = self.steps(fifth, (0,), 3, RELAY_DRAFTS)
            emit(f"{fifth} 第三步問了幾次", len(seen))
            self.done_card(fifth, fifth, "走完")
            self.steps(self.TRAIL, (0, 0))
            self.done_card(self.TRAIL, self.TRAIL, "走完")
            t.branch_cap = 4
            self.done_card(self.TRAIL, self.TRAIL, "上限 4")
        finally:
            t.branch_cap = real
        self.do(ADMIN, "mall_reissue", {"name": fifth, "amount": 300, "note": "易名", "ref": "sb287-rename-grant"})
        self.call(fifth, "POST", "/api/mall/buy", {"item": "rename", "ref": "sb287-rename-buy"})
        self.call(fifth, "POST", "/api/mall/rename", {"name": self.RENAMED})
        name = self.RENAMED if self.chars.load(self.RENAMED) is not None else fifth  # 改成了就是新名號（伺服器的 session 跟著帳號走）
        emit(f"{fifth} 改名之後的名號", name)
        self.done_card(fifth, name, "改名之後")
        self.done_card(self.TRAIL, self.TRAIL, "沈鐵衣改名之後")

    def done_card(self, who: str, name: str, tag: str) -> None:
        """走完的那張卡：done、全圖、left、存檔的 done。who 是登入用的（client 照開帳號時的名號），name 是現在的名號。"""
        card = self.card(who)
        emit(f"{name} {tag}：done", card.get("done") if card else None)
        emit(f"{name} {tag}：全圖", card.get("tree") if card else None)
        emit(f"{name} {tag}：還能開", card.get("left") if card else None)
        state = self.chars.load(name)
        w = state.player.yiwen if state is not None else None
        emit(f"{name} {tag}：存檔的 done", list(w.done) if w is not None else None)

    def roam(self, who: str) -> None:
        """探索一次；選單被別的事接管（有所感、事件）就照第一顆選掉再探（最多四次），直到撞見卡、或這一段探索走完回到閒著
        （選單上又有探索＝異聞那一格這一下擲過了）。回每一下探索的回應（第 295 批：seek 段讀回話；不改這裡的步數）。"""
        got = []
        for _ in range(4):
            got.append(self.explore(who))
            main = self.main(who)
            ids = self.ids(main)
            if "act:explore" in ids or any(i.startswith("yiwen:") for i in ids):
                return got
            for _ in range(6):
                first = [i for i, o in ids.items() if i.startswith(("choice:", "sense:")) and o.get("enabled")]
                if not first:
                    break
                pick = "sense:let" if "sense:let" in first else first[0]  # 有所感的「畫下來」要另送一筆畫：順其自然
                ids = self.ids(self.choose(who, pick))
        return got

    def seek_of(self, who: str, tag: str):
        """main.yiwen.seek、錢包兩種各剩多少（Wallet.balances：paid 元寶、gift 五銖；第 295 批起不印兩種相加）、存檔的 seek_on／seeks_used。"""
        from tianxia.characters import name_key
        from tianxia.wallet import Wallet

        main = self.main(who)
        main = main.get("main", main) if isinstance(main, dict) else {}
        y = main.get("yiwen") if isinstance(main, dict) else None
        emit(f"{who} {tag}：main.yiwen.seek", y.get("seek") if isinstance(y, dict) else None)
        w = self.chars.load(who).player.yiwen
        emit(f"{who} {tag}：存檔", [w.seek_on, w.seeks_used] if w is not None else None)
        emit(f"{who} {tag}：餘額（paid 元寶、gift 五銖）", Wallet(self.world.db).balances(name_key(who)))
        return y.get("seek") if isinstance(y, dict) else None

    PLACEHOLDER = "sb295-佔位-"  # 第 295 批 seek 段：佔滿野地開場的那幾筆 claim 的 by（段尾整批刪掉）

    def fill_wild(self) -> list[str]:
        """第 295 批：這一季野地還空著的開場（擺法同 actions._discover：不在旁檔這一季的則、也不在 world.yiwen.taken），各放一筆佔位的 claim。
        為什麼不走公開的路：要九個帳號各在野地撞見一次、卡都留著不放下，還要調 free_per_player／free_daily_cap，步數太多。
        at 用現在的季鐘：world_step 只把 tale 0、過了 pending_hours 的放回，段裡不快轉，佔位不會被當逾時放回。回放了哪幾句。"""
        from tianxia.core import explore_base
        from tianxia.features.yiwen import rules, store
        from tianxia.state import YiwenClaim, YiwenWorld

        kind = explore_base.kind_of(self.c.config.jianfa, self.c.locations[self.wild()]).kind
        season = int(self.chars.load(self.SEEKER).player.season_number or 0)
        side = store.store_of_world(self.world)
        used = {x["opening"] for x in (side.tales(season) if side is not None else [])}
        yw = self.world.get_season().yiwen
        used |= set(yw.taken if yw is not None else {})
        free = sorted(o["id"] for o in rules.openings().values() if kind in o.get("kinds", []) and o["id"] not in used)
        taken_n = len(yw.taken) if yw is not None else 0
        self.expect(bool(free), f"seek：野地（{kind}）這一季已經沒有空著的開場，佔不出 seek_none")
        self.expect(taken_n + len(free) < self.c.config.yiwen.season_cap, "seek：佔滿野地之後名額到頂，回的會是 full 不是 seek_none")

        def fn(st) -> None:
            st.yiwen = st.yiwen or YiwenWorld()
            at = rules.season_clock(st, self.c)
            for n, oid in enumerate(free):
                st.yiwen.taken[oid] = YiwenClaim(by=f"{self.PLACEHOLDER}{n}", at=at, seek=False)

        self.world.mutate_season(fn)
        return free

    def unfill_wild(self) -> None:
        def fn(st) -> None:
            if st.yiwen is not None:
                for oid in [o for o, claim in st.yiwen.taken.items() if claim.by.startswith(self.PLACEHOLDER)]:
                    del st.yiwen.taken[oid]

        self.world.mutate_season(fn)

    def taken_keys(self) -> list[str]:
        yw = getattr(self.world.get_season(), "yiwen", None)
        return sorted(yw.taken) if yw is not None else []

    def seek(self) -> None:
        """尋異符：聽松客沒有符按帶著（回空）；異聞在記憶體關著時買不到（沒上架）、打開買兩張；帶著到野地探索之前，野地還空著的開場用佔位佔滿
        （fill_wild；finally 整批刪掉）：探索回 seek_none、沒有卡、符沒扣（第 295 批改；以前只有五句開場時野地唯一那句被佔了，三十句進來之後撞見的是野地另一句）；
        到渡口探索必定撞見渡口類的一句、看開場、放下（不扣）；再撞見，叫不到說書人回 paid_retry（不扣）、說書人第一次不合格重問合格＝寫成（扣一張、多 SEEK_USED 那一句）；
        放下（提早公開）、一季上限在記憶體調成 1：再探索回到原本的機率（調成 0：撞不到）；上限放回、季的發掘天數調成 0：帶著探索回 full 那一句；收起符。"""
        if not self.live():
            return
        who = self.SEEKER
        t = self.c.config.yiwen
        real = (t.discover_chance, t.rewalk_chance, t.seek_per_player, t.discover_until_day, t.enabled)
        t.discover_chance, t.rewalk_chance = 0.0, 0.0
        try:
            self.late_player(who)
            self.main(who)
            self.settle_choices(who)
            self.place(who, self.wild())
            self.edit(who, lambda p: setattr(p.member, "level", 20))
            emit(f"{who} 沒有符按帶著", self.choose(who, "yiwen:seek:on"))
            self.seek_of(who, "沒有符")
            self.do(ADMIN, "mall_reissue", {"name": who, "amount": 1000, "note": "尋異", "ref": "sb287-seek-grant"})
            t.enabled = False
            self.call(who, "POST", "/api/mall/buy", {"item": "yiwen_seek_1", "ref": "sb287-seek-off"})
            t.enabled = real[4]
            for n in (1, 2):
                self.call(who, "POST", "/api/mall/buy", {"item": "yiwen_seek_1", "ref": f"sb287-seek-{n}"})
            self.seek_of(who, "買了兩張")
            emit(f"{who} 帶著", self.choose(who, "yiwen:seek:on"))
            from tianxia.features.yiwen import rules as yiwen_rules

            before = self.taken_keys()
            try:
                emit(f"{who} 野地佔滿的開場", self.fill_wild())
                got = self.roam(who)
                card = self.card(who)
                emit(f"{who} 野地被佔滿了的卡", card)
                seek = self.seek_of(who, "野地被佔滿了")
                self.expect(isinstance(seek, dict) and seek.get("have") == 2 and seek.get("on") is True, f"seek：seek_none 之後符不是兩張、帶著（{seek}）")
                said = json.dumps(got, ensure_ascii=False)
                self.expect(card is None, f"seek：野地佔滿了還撞見 {card and card.get('opening')}")
                self.expect(any(x in said for x in yiwen_rules.lines()["seek_none"]), "seek：野地佔滿了，探索的回話沒有 seek_none 那一句")
                w = self.chars.load(who).player.yiwen
                self.expect(w is not None and [w.seek_on, w.seeks_used] == [True, 0], "seek：seek_none 之後存檔不是 [True, 0]")
            finally:
                self.unfill_wild()
            self.expect(self.taken_keys() == before, "seek：佔位刪完，全服佔著的開場跟放之前不一樣")
            ford = self.place_of("ford")
            self.place(who, ford)
            self.roam(who)
            card = self.card(who)
            emit(f"{who} 渡口撞見的卡", [card.get(k) for k in ("place", "kind", "mark", "opening", "tale")] if card else None)
            opening = yiwen_rules.openings().get(card.get("opening")) if card else None
            self.expect(card is not None and card.get("place") == ford and card.get("mark") == "first"
                        and opening is not None and card.get("kind") in opening.get("kinds", []),
                        f"seek：帶符到渡口沒有撞見渡口類的一句（{card and [card.get('place'), card.get('mark'), card.get('opening')]}）")
            self.seek_of(who, "撞見")
            emit(f"{who} 看開場", self.choose(who, "yiwen:open"))
            emit(f"{who} 放下", self.choose(who, "yiwen:drop"))
            self.seek_of(who, "放下")
            self.roam(who)
            card = self.card(who)
            emit(f"{who} 再撞見的卡", [card.get("mark"), card.get("opening"), card.get("tale")] if card else None)
            if card is not None:
                body = {"tale": card["tale"], "opening": card["opening"], "node": card["node"], "pick": 0}
                emit(f"{who} 叫不到說書人", self.press(who, body, None, None)[0])
                self.seek_of(who, "叫不到")
                got, seen = self.press(who, body, 1, SEEK_DRAFTS)
                emit(f"{who} 第一幕", got)
                emit(f"{who} 第一幕問了幾次", len(seen))
                self.fallback_of(who)
            self.seek_of(who, "寫成")
            emit(f"{who} 放下寫成的那一則", self.choose(who, "yiwen:drop"))
            t.seek_per_player = 1
            self.roam(who)
            emit(f"{who} 用滿了之後的卡", self.card(who))
            self.seek_of(who, "用滿了")
            t.seek_per_player = real[2]
            t.discover_until_day = 0
            self.roam(who)
            emit(f"{who} 季的發掘期過了的卡", self.card(who))
            t.discover_until_day = real[3]
            emit(f"{who} 收起符", self.choose(who, "yiwen:seek:off"))
            self.seek_of(who, "收起")
        finally:
            t.discover_chance, t.rewalk_chance, t.seek_per_player, t.discover_until_day, t.enabled = real

    # ── #355（異聞四）：檢舉、定論兩段 ──

    def scenes_of(self, who: str) -> None:
        card = self.card(who)
        emit(f"{who} 每一幕", [{k: sc.get(k) for k in ("node", "text", "summary", "hidden", "report")} for sc in card["scenes"]] if card else None)

    def reports(self) -> None:
        """第 285 批（異聞四）：甲寫的第一幕（甲、沈鐵衣、柳如眉都看過；乙開的是自己的岔路，沒看過）：柳如眉按讀不通；
        甲、沈鐵衣、柳如眉檢舉這一段（門檻 3：先遮起來）；甲檢舉同一處第二次不算；沒看過的乙檢舉回 404；
        管理頁的「異聞檢舉」；管理者看過沒事還原（之後不再自動遮）。"""
        if not self.live():
            return
        third, fifth, sixth = self.LATE
        card = self.card(sixth)
        if card is None or not card["scenes"]:
            emit(f"{sixth} 沒有撞見卡", None)
            return
        nid = card["scenes"][0]["node"]

        def report(who, target, kind):
            got = self.call(who, "POST", "/api/yiwen/report", {"node": nid, "target": target, "kind": kind})[1]
            return got.get("message") if isinstance(got, dict) else got

        emit(f"{sixth} 讀不通", report(sixth, "scene", "unreadable"))
        emit(f"{self.TRAIL} 沒看過也檢舉", report(self.TRAIL, "scene", "abuse"))
        for who in (self.LEAD, fifth, sixth):
            emit(f"{who} 檢舉這一段", report(who, "scene", "abuse"))
        emit(f"{self.LEAD} 再檢舉一次", report(self.LEAD, "scene", "abuse"))
        self.scenes_of(sixth)
        _, data = self.call(ADMIN, "GET", "/api/admin")
        emit("管理頁 異聞檢舉", data.get("yiwen") if isinstance(data, dict) else None)
        emit("管理者還原", self.do(ADMIN, "yiwen_keep", {"node": nid, "target": "scene"}))
        self.scenes_of(sixth)
        _, data = self.call(ADMIN, "GET", "/api/admin")
        emit("管理頁 異聞檢舉（還原之後）", data.get("yiwen") if isinstance(data, dict) else None)

    def verdict(self) -> None:
        """第 285 批：快轉過定論的時刻（verdict_hours＋1），世界那一格定論；甲的異聞錄、那一則的全圖、乙那一張卡的定論框。"""
        if not self.live():
            return
        self.do(ADMIN, "fast_forward", {"hours": int(self.c.config.yiwen.verdict_hours) + 1})
        self.main(self.LEAD)
        emit("定論記號", self.world.get_season().yiwen.model_dump(mode="json") if getattr(self.world.get_season(), "yiwen", None) else None)
        _, book = self.call(self.LEAD, "GET", "/api/yiwen/book")
        emit(f"{self.LEAD} 異聞錄", book)
        tid = next((t.get("tid") for t in (book.get("tales") or [])), None) if isinstance(book, dict) else None
        if tid is not None:
            emit(f"{self.LEAD} 那一則的全圖", self.call(self.LEAD, "GET", f"/api/yiwen/tale/{tid}")[1])
        self.yiwen_of(self.LATE[2], "定論之後")
        self.yiwen_of(self.LEAD, "定論之後")
        # 第 290 批（加印，上面的行不動）：那一條戰線推力之後、甲的名望與江湖紀錄、待放回那個人同步、兆頭的人那一張卡
        self.front_of("定論之後")
        self.fame_of(self.LEAD, "定論之後")
        from tianxia.features.yiwen import actions

        state = self.chars.load(self.LEAD)
        emit(f"{self.LEAD} 異聞定論的紀錄", [[e.title, list(e.lines)] for e in state.journal if e.title == actions.VERDICT_TITLE][:3])
        self.main(self.PENDING)
        self.journal_top(self.PENDING, "名額放回之後")
        self.yiwen_of(self.PENDING, "名額放回之後")
        self.taken_of("定論之後")
        card = self.card(self.OMEN[0])
        emit(f"{self.OMEN[0]} 定論之後的定論框", card.get("verdict") if card else None)

    # ── 第 290 批：#355（異聞四）其餘的路——兆頭、待放回、檢舉的各種組合、管理者五個動作、往季、整則撤下、關著的 404 ──

    def front_of(self, tag: str) -> None:
        """野地那一條戰線的推力（兆頭 omen_push 推的那一條；只讀全服狀態）。"""
        from tianxia import rules as core_rules

        world = self.world.get_season()
        line = core_rules.resolve_trend(self.c, world, "front", self.wild())
        emit(f"{tag} 野地的戰線", [line, core_rules.world_trend_value(world, self.c, line) if line else None])

    def fame_of(self, who: str, tag: str) -> None:
        state = self.chars.load(who)
        emit(f"{who} {tag}：名望", state.player.stats.get("fame", 0) if state is not None else None)

    def journal_top(self, who: str, tag: str) -> None:
        state = self.chars.load(who)
        emit(f"{who} {tag}：最新三則紀錄", [[e.title, list(e.lines)] for e in state.journal[:3]] if state is not None else None)

    def taken_of(self, tag: str) -> None:
        yw = getattr(self.world.get_season(), "yiwen", None)
        emit(f"{tag}：全服佔著的開場", sorted(yw.taken) if yw is not None else None)

    def find_card(self, who: str) -> None:
        """探索到撞見卡為止（最多四次；同 roam：先撞上別的事〔事件、有所感〕就照第一顆選掉、有所感順其自然，再探）。"""
        for _ in range(4):
            self.explore(who)
            if self.card(who) is not None:
                return
            ids = self.ids(self.main(who))
            for _ in range(6):
                first = [i for i, o in ids.items() if i.startswith(("choice:", "sense:")) and o.get("enabled")]
                if not first:
                    break
                ids = self.ids(self.choose(who, "sense:let" if "sense:let" in first else first[0]))

    def brief(self, got) -> list:
        """（狀態碼, 回話）只留狀態碼與那一句（message／detail）；完整的回應 call 已經印過。"""
        status, data = got
        return [status, (data.get("message") or data.get("detail") or data.get("error")) if isinstance(data, dict) else data]

    def report_of(self, who: str, nid, target: str, kind: str) -> list:
        return self.brief(self.call(who, "POST", "/api/yiwen/report", {"node": nid, "target": target, "kind": kind}))

    def omenprep(self) -> None:
        """兆頭與待放回（排在 verdict 前：定論在 verdict 快轉那一下）：四個人投官軍、在野地重走甲那一條（重放 0、0、0）走完，
        定論那條路的足跡 1＋4、官軍 4 比黃巾 0（omen_min_steps 5、omen_margin 2）；負笈生在野地撞見另一句、看開場、一幕都不寫。
        印那一條戰線推力之前、甲的名望之前、全服佔著的開場。"""
        if not self.live():
            return
        t = self.c.config.yiwen
        real = (t.discover_chance, t.rewalk_chance, t.free_daily_cap, t.free_per_player)
        guan = next((f for f in self.c.scenario.factions if f.id == "guan" and f.join_at), None)
        try:
            self.front_of("定論之前")
            self.fame_of(self.LEAD, "定論之前")
            t.discover_chance, t.rewalk_chance = 0.0, 1.0
            for who in self.OMEN:
                self.late_player(who)
                self.main(who)
                self.settle_choices(who)
                if guan is not None and self.place(who, guan.join_at[0]):
                    self.choose(who, "faction:guan")
                    self.choose(who, "faction:confirm")
                    self.settle_choices(who)
                self.place(who, self.wild())
                self.edit(who, lambda p: setattr(p.member, "level", 20))
                self.find_card(who)
                self.steps(who)
                state = self.chars.load(who)
                emit(f"{who} 陣營與走完", [state.player.faction, self.card(who).get("done") if self.card(who) else None])
            t.discover_chance, t.rewalk_chance, t.free_daily_cap, t.free_per_player = 1.0, 0.0, 9, 9
            who = self.PENDING
            self.late_player(who)
            self.main(who)
            self.settle_choices(who)
            here = self.wild()  # 城鎮每一段探索都先撞上事件（試過四次都撞不到）；野地那一則重走機率這裡是 0，撞的是野地另一句開場
            self.place(who, here)
            self.edit(who, lambda p: setattr(p.member, "level", 20))
            emit(f"{who} 坐在", here)
            self.find_card(who)
            emit(f"{who} 看開場", self.brief(self.call(who, "POST", "/api/choose", {"id": "yiwen:open"})))
            self.yiwen_of(who, "撞見")
            self.taken_of("定論之前")
        finally:
            t.discover_chance, t.rewalk_chance, t.free_daily_cap, t.free_per_player = real

    def reports2(self) -> None:
        """檢舉的其餘組合（定論之後、這一季、那一則還在）：甲第一幕的原話（words）三個看過的人檢舉 → 遮原話（卡的 pick、朱批、路牌、重放的回話）；
        拂衣客重走、在第二步自己說寫成一幕，他與顧長風（重放那一幕）檢舉原話（兩人，不到門檻）；不是自己說的第二步檢舉原話、不合法的 target／kind、
        讀不通配原話都回 404；讀不通到門檻（三個人、也過看過的人兩成）→ 那一幕換梗概；別季那一則的幕檢舉回 404。"""
        if not self.live():
            return
        import server
        from tianxia.characters import name_key
        from tianxia.features.yiwen import store

        third, fifth, sixth = self.LATE
        card = self.card(sixth)
        if card is None or not card["scenes"]:
            emit(f"{sixth} 沒有撞見卡", None)
            return
        nid = card["scenes"][0]["node"]
        for who in (self.LEAD, fifth, sixth):
            emit(f"{who} 檢舉原話", self.report_of(who, nid, "words", "abuse"))
        self.scenes_of(sixth)
        card = self.card(sixth)
        emit(f"{sixth} 第一幕的朱批", [card["scenes"][0].get("pick"), card["scenes"][0].get("zhupi_text")] if card else None)
        t = self.c.config.yiwen
        real = (t.discover_chance, t.rewalk_chance, server.screen_text)
        t.discover_chance, t.rewalk_chance = 0.0, 1.0
        server.screen_text = lambda game, text, kind: "ok"
        who = self.OUTSIDER
        try:
            self.late_player(who)
            self.main(who)
            self.settle_choices(who)
            self.place(who, self.wild())
            self.edit(who, lambda p: setattr(p.member, "level", 20))
            self.find_card(who)
            card = self.card(who)
            emit(f"{who} 第一步的路牌", [[c.get("label"), c.get("state"), c.get("shown")] for c in card["choices"]] if card else None)
            self.steps(who, (0,))  # 重放甲的第一幕（回話裡的那一句）
            self.say(who, self.SAID_OUT, 2, OUTSIDER_DRAFTS)
        finally:
            t.discover_chance, t.rewalk_chance, server.screen_text = real
        w = self.chars.load(who).player.yiwen
        typed = w.node if w is not None else None
        side = store.store_of_world(self.world)
        card = self.card(third)
        if card is not None:
            body = {"tale": card["tale"], "opening": card["opening"], "node": card["node"], "pick": "zhupi", "text": self.SAID_OUT}
            emit(f"{third} 重放自己說的那一幕", self.press(third, body, None, None)[0])
        for x in (who, third):
            emit(f"{x} 檢舉自己說的原話", self.report_of(x, typed, "words", "abuse"))
        self.scenes_of(who)
        lead_second = next((n["id"] for n in side.children(int(card["tale"]), nid) if n["by"] == name_key(self.LEAD)), None) if card else None
        emit(f"{self.LEAD} 第二步（不是自己說的）檢舉原話", self.report_of(self.LEAD, lead_second, "words", "abuse"))
        emit(f"{self.LEAD} target 不合法", self.report_of(self.LEAD, nid, "x", "abuse"))
        emit(f"{self.LEAD} kind 不合法", self.report_of(self.LEAD, nid, "scene", "x"))
        emit(f"{self.LEAD} 讀不通配原話", self.report_of(self.LEAD, nid, "words", "unreadable"))
        emit(f"{self.LEAD} 讀不通", self.report_of(self.LEAD, nid, "scene", "unreadable"))
        self.scenes_of(sixth)
        emit(f"{self.OMEN[0]} 讀不通", self.report_of(self.OMEN[0], nid, "scene", "unreadable"))
        self.scenes_of(sixth)
        emit("第一幕看過的人數", len(side.viewers(int(card["tale"]), nid)) if card else None)
        _, past = self.call(self.LEAD, "GET", "/api/yiwen/book?season=1")
        old = next((x.get("tid") for x in (past.get("tales") or [])), None) if isinstance(past, dict) else None
        if old is not None:
            _, view = self.call(self.LEAD, "GET", f"/api/yiwen/tale/{old}")
            paths = view.get("tree", {}).get("paths", []) if isinstance(view, dict) else []
            first = paths[0]["steps"][0]["node"] if paths and paths[0].get("steps") else None
            emit(f"{self.LEAD} 別季那一則的第一幕檢舉", self.report_of(self.LEAD, first, "scene", "abuse"))
        self.unreadable_share(side, card, lead_second)

    def unreadable_share(self, side, card, nid) -> None:
        """第 295 批：讀不通「也要過看過的人幾成」那一半（甲第一幕看過九人、三票過 1.8，那一半永遠成立，不動那一格）：甲的第二步那一幕
        （甲與兆頭四人看過），記憶體把 unreadable_share 調成（unreadable_reports＋0.5）／看過人數，門檻多一票；看過的人照順序按，
        到 unreadable_reports 票還不是梗概、多一票才換。段尾放回。"""
        from tianxia.characters import name_key

        t = self.c.config.yiwen
        tid = int(card["tale"]) if card else None
        seen = side.viewers(tid, nid) if side is not None and tid is not None and nid is not None else set()
        emit(f"{self.LEAD} 第二步那一幕看過的人數", len(seen))
        self.expect(len(seen) > t.unreadable_reports, f"reports2：甲第二步那一幕看過的只有 {len(seen)} 人，排不出兩成那一半")
        voters = [x for x in (self.LEAD, *self.OMEN) if name_key(x) in seen][: t.unreadable_reports + 1]
        if len(voters) <= t.unreadable_reports:
            emit("讀不通兩成：看過的人不夠", len(voters))
            return
        real = t.unreadable_share
        t.unreadable_share = (t.unreadable_reports + 0.5) / len(seen)
        try:
            emit("讀不通兩成：記憶體調成", round(t.unreadable_share, 4))
            for x in voters[:-1]:
                emit(f"{x} 第二步那一幕讀不通", self.report_of(x, nid, "scene", "unreadable"))
            self.scenes_of(self.OMEN[0])
            self.expect("unreadable" not in side.marks(nid), "reports2：票數到 unreadable_reports、還沒過看過的人那一成，那一幕就換了梗概")
            emit(f"{voters[-1]} 第二步那一幕讀不通", self.report_of(voters[-1], nid, "scene", "unreadable"))
            self.scenes_of(self.OMEN[0])
            self.expect("unreadable" in side.marks(nid), "reports2：多一票過了看過的人那一成，那一幕還沒換梗概")
        finally:
            t.unreadable_share = real

    def admin(self) -> None:
        """管理者五個動作：拂衣客不是管理者各打一次；禁寫拂衣客（預設天數）→ 卡上自己說那一格、自己說一句（擋）；解禁 → 那一格；
        再禁寫 → 按一顆沒人走過的做法（不擋，同審查）；解禁；管理頁「異聞檢舉」前後。下架一幕（乙開的那一條第一幕）、抹掉原話（拂衣客自己說的那一幕）、
        看過沒事（甲第一幕的原話），各印之後的卡、全圖、異聞錄。"""
        if not self.live():
            return
        who = self.OUTSIDER
        if who not in self.clients:  # 檢舉二段一開始就沒有撞見卡（test 設定撞不到異聞）：拂衣客沒開帳號
            emit(f"{who} 沒有帳號", None)
            return
        card = self.card(who)
        typed = card["scenes"][-1]["node"] if card and card["scenes"] else None
        first = card["scenes"][0]["node"] if card and card["scenes"] else None
        trail = self.card(self.TRAIL)
        branch = trail["scenes"][0]["node"] if trail and trail["scenes"] else None
        ops = (("yiwen_remove_scene", {"node": branch}), ("yiwen_remove_words", {"node": typed}), ("yiwen_remove_tale", {"tid": 0}),
               ("yiwen_keep", {"node": first, "target": "words"}), ("yiwen_mute", {"name": self.LEAD}))
        for op, body in ops:
            emit(f"{who} 不是管理者 {op}", self.brief(self.call(who, "POST", f"/api/do/{op}", body)))
        _, data = self.call(ADMIN, "GET", "/api/admin")
        emit("管理頁 異聞檢舉（禁寫之前）", data.get("yiwen") if isinstance(data, dict) else None)
        emit("禁寫", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_mute", {"name": who})))
        card = self.signs(who, "禁寫之後")
        self.say(who, self.SAID_MUTED)
        _, data = self.call(ADMIN, "GET", "/api/admin")
        emit("管理頁 異聞檢舉（禁寫之後）", data.get("yiwen") if isinstance(data, dict) else None)
        emit("解禁", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_mute", {"name": who, "days": 0})))
        self.signs(who, "解禁之後")
        emit("再禁寫", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_mute", {"name": who, "days": 2})))
        self.steps(who, (0,))  # 禁寫只擋自己說：按現成的照樣寫下去（同審查）
        emit("解禁", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_mute", {"name": who, "days": 0})))
        emit("禁寫找不到的人", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_mute", {"name": "無此人"})))
        emit("下架一幕", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_remove_scene", {"node": branch})))
        self.scenes_of(self.TRAIL)
        emit("抹掉原話", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_remove_words", {"node": typed})))
        self.scenes_of(who)
        emit("看過沒事（原話）", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_keep", {"node": first, "target": "words"})))
        self.scenes_of(self.LATE[2])
        emit("下架一幕找不到的", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_remove_scene", {"node": 99999})))
        _, data = self.call(ADMIN, "GET", "/api/admin")
        emit("管理頁 異聞檢舉（處理之後）", data.get("yiwen") if isinstance(data, dict) else None)
        card = self.card(who)
        emit(f"{who} 全圖", card.get("tree") if card else None)
        emit(f"{self.TRAIL} 異聞錄", self.call(self.TRAIL, "GET", "/api/yiwen/book")[1])

    def past(self) -> None:
        """往季：上一季的異聞錄（/api/yiwen/book?season=1）與那幾則的全圖；定論之後聽松客在野地重走那一則走完，卡上的定論框。"""
        if not self.live():
            return
        _, book = self.call(self.LEAD, "GET", "/api/yiwen/book?season=1")
        emit(f"{self.LEAD} 上一季的異聞錄", book)
        for x in (book.get("tales") or []) if isinstance(book, dict) else []:
            emit(f"上一季那一則 {x.get('tid')}", self.call(self.LEAD, "GET", f"/api/yiwen/tale/{x.get('tid')}")[1])
        t = self.c.config.yiwen
        real = (t.discover_chance, t.rewalk_chance)
        t.discover_chance, t.rewalk_chance = 0.0, 1.0
        who = self.SEEKER
        try:
            self.place(who, self.wild())
            self.find_card(who)
            self.steps(who)
            card = self.card(who)
            emit(f"{who} 定論之後重走完的定論框", card.get("verdict") if card else None)
        finally:
            t.discover_chance, t.rewalk_chance = real

    def takedown(self) -> None:
        """整則撤下（排在後面：撤了那一則就沒了）：負笈生在野地重走那一則停在第一步；管理者撤下；負笈生、柳如眉、顧長風下一次同步（卡清掉、gone 那一句）；
        異聞錄只剩標題、全圖只剩標題、對那一則的幕檢舉回 404。"""
        if not self.live():
            return
        t = self.c.config.yiwen
        real = (t.discover_chance, t.rewalk_chance)
        t.discover_chance, t.rewalk_chance = 0.0, 1.0
        who = self.PENDING
        try:
            self.place(who, self.wild())
            self.find_card(who)
            self.steps(who, (0,))
        finally:
            t.discover_chance, t.rewalk_chance = real
        card = self.card(who)
        tid = card["tale"] if card else None
        nid = card["scenes"][0]["node"] if card and card["scenes"] else None
        emit("撤下整則", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_remove_tale", {"tid": tid})))
        for x in (who, self.LATE[2], self.LATE[0]):
            self.yiwen_of(x, "撤下之後")
            self.journal_top(x, "撤下之後")
        emit(f"{self.LEAD} 撤下之後的異聞錄", self.call(self.LEAD, "GET", "/api/yiwen/book")[1])
        emit(f"{self.LEAD} 撤下之後的那一則", self.call(self.LEAD, "GET", f"/api/yiwen/tale/{tid}")[1])
        emit(f"{self.LEAD} 撤下之後檢舉", self.report_of(self.LEAD, nid, "scene", "abuse"))
        emit("撤下找不到的", self.brief(self.call(ADMIN, "POST", "/api/do/yiwen_remove_tale", {"tid": 99999})))

    def closed2(self) -> None:
        """異聞在記憶體關著：三條路由與五個管理者動作（gate 先於登入），印狀態碼；段尾開回來。"""
        if not self.live():
            return
        t = self.c.config.yiwen
        t.enabled = False
        try:
            emit("關著 異聞錄", self.brief(self.call(self.LEAD, "GET", "/api/yiwen/book")))
            emit("關著 那一則", self.brief(self.call(self.LEAD, "GET", "/api/yiwen/tale/1")))
            emit("關著 檢舉", self.report_of(self.LEAD, 1, "scene", "abuse"))
            for op, body in (("yiwen_remove_scene", {"node": 1}), ("yiwen_remove_words", {"node": 1}), ("yiwen_remove_tale", {"tid": 1}),
                             ("yiwen_keep", {"node": 1, "target": "scene"}), ("yiwen_mute", {"name": self.OUTSIDER})):
                emit(f"關著 {op}", self.brief(self.call(ADMIN, "POST", f"/api/do/{op}", body)))
        finally:
            t.enabled = True

    def lapse(self) -> None:
        """第 295 批（world_step 的逾時公開：WALKING → OPEN）：宿雁生在野地撞見（記憶體撞見機率 1、重走 0、每天與每人的名額調高，段尾放回），
        第一步寫成（RELAY_DRAFTS 的第一步，第一次就合格）、卡留著：旁檔那一則 WALKING，甲 GET 那一則 404；管理者快轉 pending_hours 多一小時
        （小於 verdict_hours，不碰定論；verdict 那一次快轉不拆）、甲同步一下讓世界那一格走：同一個 GET 200、OPEN；宿雁生下一次同步卡清掉、
        紀錄多 gone 那一句。異聞錄 book() 不看狀態、兩邊都列，不印。"""
        if not self.live():
            return
        from tianxia.characters import name_key
        from tianxia.features.yiwen import rules as yiwen_rules
        from tianxia.features.yiwen import store

        t = self.c.config.yiwen
        who = self.LAPSER
        real = (t.discover_chance, t.rewalk_chance, t.free_daily_cap, t.free_per_player)
        t.discover_chance, t.rewalk_chance, t.free_daily_cap, t.free_per_player = 1.0, 0.0, 9, 9
        try:
            self.late_player(who)
            self.main(who)
            self.settle_choices(who)
            self.place(who, self.wild())
            self.edit(who, lambda p: setattr(p.member, "level", 20))
            self.find_card(who)
            card = self.card(who)
            emit(f"{who} 撞見的卡", [card.get(k) for k in ("place", "mark", "opening", "tale")] if card else None)
            self.expect(card is not None and card.get("mark") == "first", f"lapse：宿雁生在野地沒有撞見新的一則（{card}）")
            if card is None:
                return
            self.steps(who, (0,), 1, RELAY_DRAFTS)
        finally:
            t.discover_chance, t.rewalk_chance, t.free_daily_cap, t.free_per_player = real
        w = self.chars.load(who).player.yiwen
        tid = int(w.tale) if w is not None and w.tale else None
        side = store.store_of_world(self.world)
        row = side.tale(tid) if side is not None and tid else None
        emit(f"{who} 寫了第一幕：那一則", [tid, row["status"] if row else None, row["discoverer"] == name_key(who) if row else None])
        self.expect(row is not None and row["status"] == yiwen_rules.WALKING, f"lapse：第一步寫成之後那一則不是 WALKING（{row and row['status']}）")
        got = self.brief(self.call(self.LEAD, "GET", f"/api/yiwen/tale/{tid}"))
        emit(f"{self.LEAD} 看還在寫的那一則", got)
        self.expect(got[0] == 404, f"lapse：別人看還在寫的那一則不是 404（{got[0]}）")
        self.yiwen_of(who, "寫了第一幕")
        hours = int(t.pending_hours) + 1
        self.expect(hours < t.verdict_hours, f"lapse：快轉 {hours} 小時會碰到定論（verdict_hours {t.verdict_hours}）")
        self.do(ADMIN, "fast_forward", {"hours": hours})
        self.main(self.LEAD)  # 世界那一格走一步
        self.expect(not self.world.get_season().ended, "lapse：快轉之後這一季收了，逾時公開看不到")
        row = side.tale(tid) if side is not None else None
        emit(f"{who} 過了 pending_hours：那一則", row["status"] if row else None)
        self.expect(row is not None and row["status"] == yiwen_rules.OPEN, f"lapse：過了 pending_hours 那一則沒有照已寫的公開（{row and row['status']}）")
        got = self.brief(self.call(self.LEAD, "GET", f"/api/yiwen/tale/{tid}"))
        emit(f"{self.LEAD} 公開之後看那一則", got)
        self.expect(got[0] == 200, f"lapse：公開之後別人看那一則不是 200（{got[0]}）")
        self.yiwen_of(who, "公開之後")
        self.journal_top(who, "公開之後")
        state = self.chars.load(who)
        gone = yiwen_rules.lines()["gone"]
        said = json.dumps([[e.title, list(e.lines)] for e in state.journal[:3]], ensure_ascii=False)
        self.expect(self.card(who) is None and any(x in said for x in gone), "lapse：公開之後宿雁生的卡沒清掉、或紀錄沒有 gone 那一句")


# 改一個字（selftest）：第 295 批起改成「整則撤下之後卡還算數」（valid 拿掉 REMOVED），season21 takedown 那一段（撤下之後負笈生的卡還在）抓到。
# 原本那一字（重走的擲骰反過來）每一段都跟著變，碰上第 295 批讀回來對的檢查（seek 段野地佔滿了還重走到別的則）mutant 那一趟丟例外，
# selftest 的 _run_set 整個倒；改成一句只動到後面、全程跑得完的（單軌 run 實跑過：exit 0、第一個不同在 takedown）。
register_track("yiwen", YiwenScenario, (("tianxia/features/yiwen/actions.py",), ('tale["status"] != rules.REMOVED', "True")),
               "season21",
               covers=("admin", "battle", "bounties", "bout", "checkin", "codex", "companions", "cultivation", "difang", "explore",
                       "faction", "feast", "figure_acts", "gear", "guard", "guide", "hire", "horses", "identity", "jianghu",
                       "junyi", "legacy", "looks", "lunjian", "mail", "mall", "military", "outlets", "peers", "seal",
                       "sense", "smithy", "socialize", "sortie", "stamina_plays", "story", "tavern", "territory_acts", "titles", "travel",
                       "unfold", "yiwen", "zhuan", "zongmen"))
