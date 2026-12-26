"""儲值（功能包；開發規範手冊 3.2）：玩家用真錢買元寶，金流商是 Xsolla（Pay Station）。這一包做什麼、導覽在哪一節：README.md。

沒有選項、沒有 PlayerState 欄位：訂單記在 <db>-topup.sqlite 小檔（store.py），元寶記在遊戲資料庫的帳本（核心 wallet，原因 topup）。
只接 status（main.topup：萬寶閣要不要畫「儲值」那一頁）、routes、admin_tools（補入帳）、web。開關 Config.topup.enabled 預設關，也要商城開著。
不在最上層 import routes：FEATURES 登記不拖進 fastapi。
"""
from __future__ import annotations

from tianxia.core.features import Feature


class TopupFeature(Feature):
    name = "topup"
    prefix = None  # 沒有選項：儲值是萬寶閣裡的一頁
    web: tuple[str, ...] = ("topup.js", "topup.css")  # 萬寶閣「儲值」那一頁、付完回來的那一張卡
    content: tuple[str, ...] = ()
    player_fields: tuple[str, ...] = ()
    carried: tuple[str, ...] = ()

    def enabled(self, ctx) -> bool:
        from . import rules  # noqa: PLC0415

        return rules.on(ctx.content)  # Config.topup.enabled 而且 Config.mall.enabled；數字在 tianxia/core/tuning/topup.py

    def status(self, ctx) -> dict:
        """只在開著時才叫到（features.py：status 先問 enabled）。錢袋旁邊那一顆「＋儲值」要按得下去才畫：金鑰讀得到，
        而且不是只有管理者能用的測試環境（介面檢查 2026-12-26：沒金鑰或測試中，玩家按了只看到一整張空頁寫「還沒開放」）。"""
        from . import rules  # noqa: PLC0415

        if rules.ready(ctx.content) is None or (ctx.content.config.topup.sandbox and not ctx.is_admin()):
            return {}
        return {"topup": {"on": True}}

    def admin_tools(self, shell) -> dict:
        from . import routes  # noqa: PLC0415

        return routes.admin_tools(shell)

    def routes(self, shell):
        from . import routes  # noqa: PLC0415  只有殼掛路由時才 import（routes 要 fastapi）

        return routes.router(shell)


FEATURE = TopupFeature()
