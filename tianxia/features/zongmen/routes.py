"""門派的玩家動作（手冊第十五節 G10）：俠客頁門下那一段「師門武譜」的獻式、學式、照殘頁偷學（/api/do/zongmen_offer、zongmen_learn、zongmen_page）。
試練走此地還能做的選項（zongmen:try:…，假人也按得到）。只在殼建動作表時才 import。"""
from tianxia.core.services import not_while_preparing

from . import actions, life, qingyi


def _amount(body) -> int:
    try:
        return max(0, int(body.get("amount", 0)))
    except (TypeError, ValueError):
        return 0


def main_actions(shell) -> dict:
    return {
        "zongmen_offer": not_while_preparing(lambda g, b: g._log(actions.offer(g, str(b.get("id", ""))))),
        "zongmen_learn": not_while_preparing(lambda g, b: g._log(actions.learn(g, str(b.get("id", ""))))),
        "zongmen_page": not_while_preparing(lambda g, b: g._log(actions.page_learn(g, str(b.get("sect", "")), str(b.get("id", ""))))),
        "zongmen_give": not_while_preparing(lambda g, b: g._log(life.give(g, _amount(b)))),  # 青旗寨上繳（師門頁打數目）
        "zongmen_claim": not_while_preparing(lambda g, b: g._log(life.claim(g, str(b.get("id", ""))))),  # 門派給的四階挑一樣
        "zongmen_second": not_while_preparing(lambda g, b: g._log(qingyi.second(g, str(b.get("id", ""))))),  # 書院清議附議（師門頁）
    }
