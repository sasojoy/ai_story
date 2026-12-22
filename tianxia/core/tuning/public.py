"""內測轉公測的數字（Config.public；Joy 2026-12-22「歸零後每人補一份謝禮」「公測重新叫第一季」）。不 import models（models 引用這裡），
所以不繼承 _Strict，自己寫 extra="forbid"。規則在 tianxia/core/public_base.py。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class PublicTuning(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # 公測從資料庫裡的第幾季算起；0＝沒有公測這回事（季名照舊寫第 N 季、換季照舊帶）。設了之後：比它早的季寫「內測第 N 季」，
    # 它自己叫第一季、往後照數；角色跨過這一季的那一次換季只留帳號與買的東西（public_base.reset_player）
    from_season: int = Field(0, ge=0)
    thanks: int = Field(0, ge=0)  # 跨過去那一刻，送的那一種元寶歸零之後補的謝禮（人人一樣）
