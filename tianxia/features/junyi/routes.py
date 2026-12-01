"""軍議的鎖外工作（手冊 G10）。只在殼建鎖外工作時才 import；不 import 網頁框架。殼的東西一律照 shell.<名字> 當下讀。

- /api/do/junyi_speak {text}：帳內自己獻策的一句（三段式，照 features/guard/routes.py 的 guard_say）。
  A shell._open_request → actions.speak_request（鎖內只讀、開單；不能開口、字表擋下、太長都回一句話）；
  B 鎖外 shell.model_call → judge.ask（預算 speak_budget_seconds 從 A 開單算起）；同一個人已經有一件在排回殼的那一句；
  C shell.act → actions.apply_speak（重驗再記；模型叫不動照關鍵字歸，關鍵字也歸不了就不記、請他換個說法）。
關著的時候回空清單（不進鎖、不動帳）。"""
from __future__ import annotations

from tianxia.core.features import Outlock

from . import actions, judge, rules


def outlock(shell) -> Outlock:
    return Outlock(ops={"junyi_speak": lambda g, b: junyi_speak(shell, g, b)})


def junyi_speak(shell, game, b: dict) -> list[str]:
    if not rules.on(game.content):
        return []
    text = str((b if isinstance(b, dict) else {}).get("text", ""))[:200]
    started, request = shell._open_request(game, lambda: actions.speak_request(game, text))
    if isinstance(request, list):
        return request
    t = game.content.config.junyi

    def left() -> float:
        return t.speak_budget_seconds - (shell._monotonic() - started)

    judged = shell.model_call(game, lambda: judge.ask(shell.within_budget(game.client, left()), request),
                              fallback=None, left=left(), busy=shell.BUSY_FREE_TEXT)
    return shell.act(game, lambda g: g._log(actions.apply_speak(g, request, judged)))
