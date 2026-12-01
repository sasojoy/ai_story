"""江湖頁重排的數字（Config.jianghu；手冊第十五節「波次 B、C」第 15 條）。不 import models（models 引用這裡），所以不繼承 _Strict，自己寫 extra="forbid"。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class JianghuTuning(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    dashi: bool = False  # 大勢那一條（Joy 2026-12-01）：江湖頁大圖底下固定一條，下一件大事、兩軍態勢、章回這一步；本週與章回不再排進眼下。只換畫法
