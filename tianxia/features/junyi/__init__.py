"""軍議（功能包；開發規範手冊 3.2）。這一包做什麼、導覽在哪一節、設計稿是哪一份：README.md。

- rules.py：純規則（內容檔、開帳與散會的時刻、散會定哪一路、議事錄點名誰）。
- actions.py：赴會、告假、附議、無異議（junyi:go、junyi:skip、junyi:back:<路>、junyi:none）、自己獻策歸好之後記一筆（speak）、
  散會定策（誰先同步誰定）、議事錄、畫面那一份（main.junyi）。
- judge.py：自己獻策的那一句請模型扮主公聽（歸路、說服力、回一句；鎖外）。routes.py：/api/do/junyi_speak 三段式。
- bots.py：補位的人照公開行動赴會、附議。checks.py：內容檔的驗證。
新寫給玩家看的字標「待 joy 潤」。
"""
from __future__ import annotations

from tianxia.core.features import Feature, Outcome


class JunyiFeature(Feature):
    name = "junyi"
    prefix = "junyi"  # junyi:go（赴會）、junyi:skip（告假）、junyi:back:<路>（附議主張那一路的同僚）、junyi:none（無異議）
    web: tuple[str, ...] = ("junyi.js", "junyi.css")  # 江湖頁眼下那一件與點開的那一層（main.junyi）
    content: tuple[str, ...] = ("junyi.json",)  # 包自己讀（rules.FILE），Content 不加欄位
    player_fields: tuple[str, ...] = ()  # 沒有玩家欄位：帳全在 WorldState.junyi
    carried: tuple[str, ...] = ()

    def enabled(self, ctx) -> bool:
        return ctx.content.config.junyi.enabled  # 預設關：讀 Config.junyi.enabled；數字在 tianxia/core/tuning/junyi.py

    def options(self, ctx):
        from . import actions  # noqa: PLC0415

        return actions.options(ctx)

    def choose(self, ctx, kind, arg):
        if kind != self.prefix:
            return None
        from . import actions  # noqa: PLC0415

        return Outcome(title=actions.title(ctx), run=lambda: actions.act(ctx, arg))

    def status(self, ctx):
        from . import actions  # noqa: PLC0415

        return actions.status(ctx)

    def on_sync(self, ctx, elapsed) -> None:
        from . import actions  # noqa: PLC0415

        actions.on_sync(ctx)

    def bot_pick(self, ctx, option):
        from . import bots  # noqa: PLC0415

        return bots.score(ctx, option)

    def outlock(self, shell):
        from . import routes  # noqa: PLC0415

        return routes.outlock(shell)

    def check_content(self, content, need) -> None:
        from . import checks  # noqa: PLC0415

        checks.check_content(content, need)


FEATURE = JunyiFeature()
