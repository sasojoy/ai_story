"""異聞的鎖外工作與路由（手冊 G10）。只在殼建鎖外工作時才 import（__init__ 的掛鉤裡面才 from . import routes）（第 285 批起也掛路由，照書信包在檔頭 import fastapi）。
殼的東西一律照 shell.<名字> 當下讀。第 285 批起也掛異聞四的三條路由（router，同書信包）。

- /api/do/yiwen_step {tale, opening, node, pick, text, pay}：撞見卡上按一顆（第 252 批起三段式，照 features/guard/routes.py 的 guard_say；
  請求與回應的鍵跟異聞一一樣）。
  A shell._open_request → actions.step_request（鎖內只讀、開單；已經寫過那一顆回 Replay，C 照樣進鎖重放、不叫模型、不審字）；
  B 鎖外：自己說的先 shell.screen_text 審字（最多 12 秒），剩下的不到 step_min_write_seconds 回 busy 那一句、什麼都不動；
    再 shell.model_call → writer.write_scene（預算 step_budget_seconds 從 A 開單算起，每一趟用 within_budget 的複本）；
    同一個人已經有一件在排回 busy 那一句、排太久回殼的 BUSY_QUEUE_TIMEOUT（都是 GameError：什麼都不扣、不推進）；
  C shell.act → actions.apply_step（重驗再寫；寫壞或兩次都沒過存替身），回話經 g._log（第 261 批：名望的差距由 renown.after_action
    在 _log 裡接，不經 _log 的話收尾那一則永遠接不到；回話也跟其他動作一樣寫進紀錄）。
  text 殼不截，這裡截 120 字（同 guard_say）；自己說的上限 typed_max 由 A 段擋。
關著的時候回空清單（不進鎖、不動帳）。"""
from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Request

from tianxia import speech
from tianxia.core.features import AdminTool, Outlock
from tianxia.core.services import not_while_preparing

from . import actions, rules, writer


def outlock(shell) -> Outlock:
    return Outlock(ops={"yiwen_step": lambda g, b: yiwen_step(shell, g, b)})


def _body(b: dict) -> dict:
    pick = b.get("pick")
    if not (isinstance(pick, int) and not isinstance(pick, bool)) and pick not in ("zhupi", "typed"):
        pick = None
    return {"tale": b.get("tale"), "opening": str(b.get("opening", ""))[:40], "node": b.get("node"), "pick": pick,
            "text": str(b.get("text", ""))[:120], "pay": bool(b.get("pay"))}


def yiwen_step(shell, game, b: dict) -> list[str]:
    if not game.content.config.yiwen.enabled or not rules.on(game.content, game.state.world):
        return []
    body = _body(b if isinstance(b, dict) else {})
    started, req = shell._open_request(game, lambda: not_while_preparing(lambda g: actions.step_request(g, body))(game))
    if isinstance(req, list):
        return req
    if isinstance(req, rules.Replay):
        return shell.act(game, not_while_preparing(lambda g: g._log(actions.apply_step(g, req, None, ""))))
    t = game.content.config.yiwen

    def left() -> float:
        return t.step_budget_seconds - (shell._monotonic() - started)

    busy = actions.busy_line(game, req)
    screened = shell.screen_text(game, req.text, speech.MOTTO) if req.typed else ""
    if left() < t.step_min_write_seconds:
        return [busy]  # 審字吃掉了預算：不寫、什麼都不動，字留著、再按一次會重審
    draft = None
    if screened != "bad":
        draft = shell.model_call(game, lambda: writer.write_scene(lambda: shell.within_budget(game.client, left()), req, t, left, game.content),
                                 fallback=None, left=left(), busy=busy)
    return shell.act(game, not_while_preparing(lambda g: g._log(actions.apply_step(g, req, draft, screened))))


# ── 異聞四（第 285 批）：異聞錄、全圖、回報三條路由與管理者工具（手冊 G10；同書信包）──
# GET  /api/yiwen/book?season=：異聞錄（這一季或往季；actions.book）
# GET  /api/yiwen/tale/{tid}：一則的定論框與全圖（自己走過的幕才有正文；actions.tale_view）
# POST /api/yiwen/report {node, target, kind}：這一段讀不通（scene／unreadable）、檢舉（scene 或 words／abuse）；沒看過那一幕 404 同一句
# 管理者工具（管理頁「異聞檢舉」）：yiwen_remove_scene、yiwen_remove_words {node}、yiwen_remove_tale {tid}、yiwen_keep {node, target}、
#   yiwen_mute {name, days}。關著一律 404（先於登入）；開著沒登入 401（殼的 _game）。


def _gate(shell):
    def gate() -> None:
        if shell.CONTENT.config.yiwen.enabled:
            return
        raise HTTPException(404)
    return gate


def admin_tools(shell) -> dict:
    gate = _gate(shell)

    def days(b):
        raw = b.get("days")
        return None if raw in (None, "") else shell._int(raw, 0)
    return {
        "yiwen_remove_scene": AdminTool(gate, lambda g, b: actions.admin_remove(g, shell._int(b.get("node"), 0), "scene")),
        "yiwen_remove_words": AdminTool(gate, lambda g, b: actions.admin_remove(g, shell._int(b.get("node"), 0), "words")),
        "yiwen_remove_tale": AdminTool(gate, lambda g, b: actions.admin_remove_tale(g, shell._int(b.get("tid"), 0))),
        "yiwen_keep": AdminTool(gate, lambda g, b: actions.admin_keep(g, shell._int(b.get("node"), 0), str(b.get("target", "")))),
        "yiwen_mute": AdminTool(gate, lambda g, b: actions.admin_mute(g, str(b.get("name", ""))[:40], days(b))),
    }


def router(shell):
    r = APIRouter()
    gate = _gate(shell)

    def found(view):
        if view is None:
            raise HTTPException(404)
        return view

    @r.get("/api/yiwen/book")
    def api_yiwen_book(request: Request, season: int | None = None):
        gate()
        game = shell._game(request)
        return found(shell.look(game, lambda g: actions.book(g, season)))

    @r.get("/api/yiwen/tale/{tid}")
    def api_yiwen_tale(tid: int, request: Request):
        gate()
        game = shell._game(request)
        return found(shell.look(game, lambda g: actions.tale_view(g, tid)))

    @r.post("/api/yiwen/report")
    def api_yiwen_report(request: Request, body: dict = Body(default={})):
        gate()
        game = shell._game(request)
        got = shell.act(game, lambda g: actions.report(g, shell._int(body.get("node"), 0), str(body.get("target", "")), str(body.get("kind", ""))) or [])
        if not got:
            raise HTTPException(404)
        return {"ok": True, "message": shell.joined(got), "main": shell.look(game, shell.main_view)}

    return r
