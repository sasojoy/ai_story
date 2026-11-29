"""儲值的數字（Config.topup；手冊第十五節「波次 B、C」第 15 條）。不 import models（models 引用這裡），所以不繼承 _Strict，自己寫 extra="forbid"。

金流商是藍新（NewebPay，Joy 2026-11-29 在決定卡上選「照原計畫：藍新為主」）。金鑰不在這裡：在跑伺服器那一份程式的 .local/payment.json
（topup 包的 keys.py），讀不到就當沒開。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TopupPack(BaseModel):
    """一種面額：付 amt 元新台幣、得 coins 元寶，另外多送 bonus（種類照 TopupTuning.bonus_coin）。"""
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9_]{1,20}$")
    amt: int = Field(ge=1, le=50000)
    coins: int = Field(ge=1)
    bonus: int = Field(default=0, ge=0)


# 面額：1 元＝4 元寶（月卡、一套形象都是 600 元寶＝150 元）；計畫書 https://claude.ai/artifact/5c5oFA2zpDb2Eji4fivGC4 的建議，Joy 還沒定
DEFAULT_PACKS = [
    TopupPack(id="p30", amt=30, coins=120),
    TopupPack(id="p150", amt=150, coins=600),
    TopupPack(id="p300", amt=300, coins=1200),
    TopupPack(id="p750", amt=750, coins=3000, bonus=150),
    TopupPack(id="p1500", amt=1500, coins=6000, bonus=450),
]


class TopupTuning(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # 開著（而且商城開著、金鑰讀得到）：萬寶閣多一頁「儲值」。關著：/api/topup* 與 /topup/* 一律 404，一個字都不變。
    enabled: bool = False
    # 用藍新的測試環境（ccore.newebpay.com，刷測試卡不扣真錢）；正式收錢改 false。金鑰檔裡測試與正式各一組，照這一格挑
    sandbox: bool = True
    packs: list[TopupPack] = Field(default_factory=lambda: [p.model_copy() for p in DEFAULT_PACKS])
    # 多送的那一份記哪一種：paid＝元寶（買得了形象）、gift＝送的那一種（五銖）。Joy 還沒定，先照「付了錢買到的都算元寶」
    bonus_coin: str = Field(default="paid", pattern=r"^(paid|gift)$")
    # 付款方式（藍新的參數名）：CREDIT 信用卡、VACC ATM 轉帳；超商代碼 CVS 之後再加
    methods: list[str] = Field(default_factory=lambda: ["CREDIT", "VACC"])
    # 一個帳號同時掛著還沒付的單最多幾張（ATM 取了號還沒轉的也算）；擋連點與亂開單
    open_orders_max: int = Field(default=5, ge=1)
    # ATM 轉帳的繳費期限（天，藍新的 ExpireDate）；過了期限還沒轉的單不算「掛著」。期限過後通知才來的照樣入帳
    expire_days: int = Field(default=3, ge=1, le=180)

    @model_validator(mode="after")
    def _packs_unique(self):
        ids = [p.id for p in self.packs]
        if len(ids) != len(set(ids)):
            raise ValueError("topup.packs 的 id 重複了")
        if any(m not in ("CREDIT", "VACC", "WEBATM", "CVS") for m in self.methods):
            raise ValueError("topup.methods 只收 CREDIT、VACC、WEBATM、CVS")
        return self
