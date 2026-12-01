"""門派的數字（Config.zongmen；手冊第十五節「波次 B、C」第 15 條）。不 import models（models 引用這裡），所以不繼承 _Strict，自己寫 extra="forbid"。
設計稿 v6（Joy 2026-11-08「不錯，按照設計稿動工」）；數字是初稿，照平衡檢查清單量過再定。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ZongmenTuning(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    # 師門武譜（第二批）
    offer_seconds: float = 3 * 86400  # 獻上來的一式等同門試練多久（現實秒），過了沒湊滿就退回
    need_min: int = 2  # 至少要幾個同門試練過才入譜（不含獻的人）
    need_max: int = 5  # 最多要幾個（門人再多也不超過）
    trial_xinde: int = 10  # 試練一次花的心得
    learn_xinde: int = 40  # 學一式花的心得
    pending_per_giver: int = 1  # 一個人同時最多有幾式在等試練
    # 第三批：獻武學、重學、殘頁
    relearn_share: float = 0.5  # 學過的人（上一季學過、換季歸零了）再學只花這麼多成的心得
    inner_learned: int = 2  # 學過本門武譜幾式算親傳（有一式入譜刻名的也算）
    page_chance: float = 0.3  # 截殺打贏別門的親傳，撿到一張殘頁的機會
    page_xinde: int = 60  # 照殘頁偷學一式花的心得（學到的那份是下品）
    # ── 四門獨門玩法（設計稿 https://claude.ai/artifact/C58E2PRC7yeMJn68uAE53d；Joy 2026-11-30「四個都做！」）──
    # 每一門一個小開關，掛在 enabled 底下（預設關，開發完先給 Joy 看截圖，她說開才開）；那一門的門規跟著它
    baima_on: bool = False  # 白馬寺・度化
    lulin_on: bool = False  # 青旗寨・聚義廳（含上供、剿寨、下山）
    songyang_on: bool = False  # 嵩陽劍廬・劍塚（第二批）
    academy_on: bool = False  # 潁川書院・清議（第二批）
    traitor_on: bool = False  # 叛門與清理門戶
    # 日數一律寫 21 天季的；7 天的季照 short_share 縮（設計稿「3 天（7 天的季是 1 天）」）
    short_share: float = 1 / 3
    # 白馬寺・度化（數字是初稿）
    duhua_loss: float = 2.0  # 截殺、設伏打輸給寺裡的人記幾點
    duhua_spare: float = 5.0  # 寺裡的人按「點化」打贏記幾點
    duhua_full: float = 10.0  # 到幾點強行度化
    duhua_warn: float = 5.0  # 到幾點起他聽得見鐘聲
    duhua_decay: float = 1.0  # 每天自己退幾點
    ordain_days: float = 3.0  # 受戒幾天才能還俗
    breach_days: float = 1.0  # 破戒：幾天之內打倒誰都不記度化值
    # 青旗寨・聚義廳
    flags: tuple[int, int, int] = (1000, 3000, 5000)  # 公庫到這幾個數插一面旗
    ambush_save: float = 0.25  # 一旗・哨卡：設伏少花幾成體力
    leave_silver: int = 300  # 交錢下山要往公庫交多少
    tribute_silver: int = 800  # 上供白馬寺從公庫拿多少
    tribute_days: float = 7.0  # 上供之後寺裡的人幾天度化不到寨裡的人
    official_days: float = 3.0  # 通官：揭了官府那一邊的懸賞，幾天沒有旗的好處
    siege_take: float = 0.1  # 攻寨打贏拿走公庫幾成
    siege_rest_hours: float = 12.0  # 攻贏之後寨子幾個時辰（世界的小時）不能再被攻
    siege_stamina: int = 10  # 攻寨花的體力
    # 書院、劍廬的門規（第二批的玩法讀）
    academy_days: float = 7.0  # 有辱斯文：截殺之後幾天不能發議、附議
    coward_days: float = 1.0  # 怯戰：婉拒切磋之後幾天進不了劍塚
    # 嵩陽劍廬・劍塚（第二批；數字是初稿）
    tomb_days: float = 3.0  # 季末最後幾天可以葬劍
    tomb_cap: int = 30  # 劍塚最多幾座（滿了最老的那座風化掉）
    ticket_silver: int = 500  # 外人問劍的試劍帖
    # 潁川書院・清議
    second_hours: float = 24.0  # 發議之後幾個時辰（世界的小時）內湊滿附議
    second_need: int = 2  # 要幾位同門附議才上榜
    verdict_days: float = 7.0  # 上榜之後那一句印在名帖上幾天
    verdict_fame: int = 20  # 上榜時被評的人名望 ±
    debate_fame: int = 5  # 辯贏了發議的人反扣的名望
    picks_week: int = 3  # 書院的人一週最多拿幾份四階
    petition_need: int = 3  # 聯名上書剿青旗寨要幾個人
    # 叛門與清理門戶
    traitor_days: float = 3.0  # 名帖上掛「叛徒」幾天
