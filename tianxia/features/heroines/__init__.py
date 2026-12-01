"""女子（功能包；開發規範手冊 3.2）：幾位女子透過一條奇事出場、走完留在當地可以交談，跟她們只是正常聊天
（設計稿「三位女子出場」，Joy 2026-11-06「開工」；2026-11-30 拿掉隱線：「女子隱線的成人內容直接先拿掉 也不用特別提什麼親密情節
就沒有那種東西 正常聊天而已」）。README.md 寫這一包做什麼、導覽與設計稿。

- rules.py：純規則（她出不出現、給模型的那幾行、過濾）。
- 接在別處的：figures.placed_characters（還不出現的女子不在任何地方）、companion_agent（提示多幾行、扮演誰、寫回來的過濾）。
"""
from __future__ import annotations

from tianxia.core.features import Feature

PREFIX = "heroines"


class HeroinesFeature(Feature):
    name = "heroines"
    # 這一包 content/ 底下：三位女子的設定與她們三條奇事的段落事件檔（content.py 照它到這一包的 content/ 載；線本身在根上的 content/storylines.json）
    content = ("heroines.json", "events/story_yesanniang.json", "events/story_sugu.json", "events/story_duruo.json")

    def enabled(self, ctx) -> bool:
        from . import rules  # noqa: PLC0415

        return rules.on(ctx.content)

    def check_content(self, content, need) -> None:
        from . import checks  # noqa: PLC0415

        checks.check(content, need)


FEATURE = HeroinesFeature()
