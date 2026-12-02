"""軍議的數字（Config.junyi；手冊第十五節「波次 B、C」第 15 條）。不 import models（models 引用這裡），所以不繼承 _Strict，自己寫 extra="forbid"。
數字全是草案（Joy 2026-12-01「可以 這是其中一種」：先做長社火攻一場樣板）。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class JunyiTuning(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False  # 總開關（預設關；week7、season21 也還沒開）。不蓋開季章
    open_hours: float = 20.0  # 那件大事前幾個小時（世界秒 ÷ 3600）發議帖、開帳
    close_hours: float = 2.0  # 大事前幾個小時散會定策（之後主公照定的那一路做事，直到這一週過完）
    weight_back: float = 1.0  # 附議一位同僚的份量
    weight_speak: float = 1.5  # 自己獻策的底（模型評的說服力再加，最多加 speak_bonus_max）；說服力零分的照 weight_back
    speak_bonus_max: float = 1.5
    weight_form: float = 1.5  # 在桌上擺一陣的份量（跟獻策的底一樣；另外多說一句、模型評了說服力才再加）
    weight_bot: float = 0.5  # 補位的人附議的份量（人少的服會也開得成，又不蓋過真人）
    names_max: int = 3  # 議事錄點名幾位
    speak_max: int = 60  # 自己獻策最多幾個字
    speak_budget_seconds: float = 40.0  # 獻策那一句等模型最久幾秒（從開單算起）；等不到照關鍵字歸
    # 定下的那一陣影響那一仗（Joy 2026-12-02）：三條全中時替這一邊在那件大事的章回帳上加多少份量（中幾條給幾分之幾）。
    # 走 WorldState.chapter_weights：擲骰的大事最多動 jianfa.chapter_roll_cap、決戰起點最多挪 chapter_edge_cap，越多越慢。0＝不影響
    form_beat_weight: float = 4.0
