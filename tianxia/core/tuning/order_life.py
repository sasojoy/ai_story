"""每天的軍令活起來（Config.order_life；軍令改版第一批，Joy 2026-12-09 決定卡「四塊都做，分三批」）。不 import models（models 引用這裡），
所以不繼承 _Strict，自己寫 extra="forbid"。數字全是【預設】，上線之後照真人的完成率再調。

只在軍令每天一道的季（calendar.orders_daily：week7、season21）才有作用；開關關著（config.json 那一層、測試內容）一個字都不變。不蓋開季章：
軍令每天 00:00 重發，季中打開或關掉，下一道起照新的算。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class OrderLifeTuning(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False  # 總開關（預設關；week7、season21 打開）
    # 額度照這一陣營真的在出力的人數算（push.active_count 那一份名單，時窗 Config.active_window_days），不照伺服器的人數上限：
    # 額度＝ceil(人數 × quota_per_head)，最少 quota_floor，最多照舊的算法（orders.quota）
    quota_per_head: float = Field(default=0.7, gt=0)
    quota_floor: int = Field(default=2, ge=1)
    recent_days: int = Field(default=3, ge=1)  # 同一種令、同一個目標（戰線或人物）幾天內不再發（被對面逼得要回應的不算）
    # 頭一回照某一道令做到（那一道你的次數從 0 變 1）當場給的賞：經驗＝這一級升下一級 × exp_ratio、銀兩＝等級 × silver_per_level
    exp_ratio: float = Field(default=0.06, ge=0)
    silver_per_level: int = Field(default=3, ge=0)
