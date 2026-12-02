"""江湖頁重排的數字（Config.jianghu；手冊第十五節「波次 B、C」第 15 條）。不 import models（models 引用這裡），所以不繼承 _Strict，自己寫 extra="forbid"。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class JianghuTuning(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    dashi: bool = False  # 大勢排眼下那張卡的第一件（Joy 2026-12-01、12-02）：這一步、下一件大事與時刻、兩軍態勢一句話
