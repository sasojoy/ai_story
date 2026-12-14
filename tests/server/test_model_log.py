"""模型紀錄（model_log.py、ollama_client.OBSERVER；Joy 2026-12-13 盤點第 1 項）：每一次叫模型記一列，每日短報多一行。"""
import datetime as dt
import sqlite3
import sys
from pathlib import Path

import pytest
import requests
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import daily_report  # noqa: E402
import model_log  # noqa: E402
from tianxia import ollama_client  # noqa: E402
from tianxia.ollama_client import OllamaClient  # noqa: E402

REAL = {name: getattr(OllamaClient, name) for name in ("chat_text", "chat_structured")}  # conftest 每個測試都把它們假掉


class Reply(BaseModel):
    text: str = ""


class FakeRes:
    def __init__(self, content: str, ms: int = 1500, status: int = 200):
        self.status_code, self._content, self._ms = status, content, ms

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)

    def json(self):
        return {"message": {"content": self._content}, "total_duration": self._ms * 1_000_000}


@pytest.fixture
def seen(monkeypatch):
    got: list[dict] = []
    monkeypatch.setattr(ollama_client, "OBSERVER", got.append)
    return got


def _client(monkeypatch, replies):
    queue = list(replies)

    def post(url, json=None, timeout=None):  # noqa: A002
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(ollama_client.requests, "post", post)
    for name, real in REAL.items():
        monkeypatch.setattr(OllamaClient, name, real)
    return OllamaClient(model="m", timeout=30)


def ask_the_model(client):  # 這個檔的函式名就是紀錄上的「誰叫的」
    return client.chat_structured([{"role": "user", "content": "hi"}], Reply, required_fields=["text"])


def test_first_try_is_ok_with_ollamas_own_seconds(monkeypatch, seen):
    client = _client(monkeypatch, [FakeRes('{"text": "好"}', ms=2300)])
    assert ask_the_model(client).text == "好"
    assert seen == [{"who": "test_model_log.ask_the_model", "kind": "ok", "posts": 1, "model_ms": 2300,
                     "limit_s": 30.0, "inlock": False, "model": "m"}]


def test_retry_then_ok_and_timeout_and_down(monkeypatch, seen):
    client = _client(monkeypatch, [FakeRes("不是 JSON", ms=1000), FakeRes('{"text": "好"}', ms=2000)])
    ask_the_model(client)
    assert (seen[-1]["kind"], seen[-1]["posts"], seen[-1]["model_ms"]) == ("retry_ok", 2, 3000)
    client = _client(monkeypatch, [requests.Timeout("slow"), requests.Timeout("slow")])
    with pytest.raises(requests.Timeout):
        ask_the_model(client)
    assert seen[-1]["kind"] == "timeout"
    client = _client(monkeypatch, [requests.ConnectionError("x"), requests.ConnectionError("x")])
    with pytest.raises(requests.ConnectionError):
        client.chat_text([{"role": "user", "content": "hi"}])
    assert seen[-1]["kind"] == "down"


def test_in_lock_copy_is_marked_and_a_broken_observer_never_breaks_the_call(monkeypatch):
    client = _client(monkeypatch, [FakeRes('{"text": "好"}')])
    got = []
    monkeypatch.setattr(ollama_client, "OBSERVER", got.append)
    quick = ollama_client.quick_client(client, 15, ollama_client.ModelBudget())
    ask_the_model(quick)
    assert got[-1]["inlock"] is True and got[-1]["limit_s"] == 15.0

    def boom(_):
        raise OSError("disk full")

    monkeypatch.setattr(ollama_client, "OBSERVER", boom)
    client = _client(monkeypatch, [FakeRes('{"text": "還是好"}')])
    assert ask_the_model(client).text == "還是好"


def test_log_counts_one_day_and_reads_in_plain_words(tmp_path):
    clock = [dt.datetime(2026, 12, 12, 12, tzinfo=daily_report.TAIWAN).timestamp()]
    log = model_log.ModelLog(tmp_path / "x-model.sqlite", clock=lambda: clock[0])
    see = model_log.observer(log)
    for who, kind, ms in [("companions.companion_agent.prepare_turn", "ok", 7000), ("companions.companion_agent.prepare_turn", "timeout", 0),
                          ("event_llm.judge_event_gamble", "retry_ok", 3000), ("narration.write", "ok", 5000),
                          ("queue", "queue_timeout", 0), ("some.unknown_module.fn", "bad", 0)]:
        see({"who": who, "kind": kind, "model_ms": ms})
    clock[0] += 86400  # 隔天的不算進前一天
    see({"who": "narration.write", "kind": "ok", "model_ms": 4000})
    lo, hi = daily_report.day_window(dt.date(2026, 12, 12))
    summary = model_log.summarize(tmp_path / "x-model.sqlite", lo, hi)
    short, detail = model_log.lines(summary)
    assert short == "模型：叫了 6 次，寫成 3（重問才成 1）、沒寫成 2、排隊被擋 1；一般 5 秒、最慢 7 秒"
    text = "\n".join(detail)
    assert "跟人物說話：2 次，寫成 1，沒寫成 逾時 1，一般 7 秒" in text and "排隊被擋：1 次" in text and "其他：" in text
    assert "unknown" not in text and "companion" not in text  # 短報與細項不印英文代號
    assert model_log.lines(None)[0] == "模型：還沒有紀錄"


def test_old_rows_are_dropped_when_the_log_opens(tmp_path):
    path = tmp_path / "x-model.sqlite"
    now = 2_000_000_000.0
    model_log.ModelLog(path, clock=lambda: now - 40 * 86400).add({"who": "naming.generate", "kind": "ok"})
    model_log.ModelLog(path, clock=lambda: now)
    assert sqlite3.connect(path).execute("SELECT COUNT(*) FROM calls").fetchone()[0] == 0


def test_daily_report_carries_the_model_line(tmp_path):
    from test_daily_report import NOW, TODAY, _status, make_db

    db = make_db(tmp_path)
    short, _ = daily_report.render(daily_report.collect(db, TODAY, status=_status(tmp_path), now=NOW), TODAY)
    assert "模型：還沒有紀錄" in short
    y = TODAY - dt.timedelta(days=1)
    at = dt.datetime.combine(y, dt.time(12), tzinfo=daily_report.TAIWAN).timestamp()
    model_log.ModelLog(model_log.path_beside(db), clock=lambda: at).add({"who": "yiwen.writer.write", "kind": "ok", "model_ms": 9000})
    short, full = daily_report.render(daily_report.collect(db, TODAY, status=_status(tmp_path), now=NOW), TODAY)
    assert "模型：叫了 1 次，寫成 1（重問才成 0）、沒寫成 0、排隊被擋 0；一般 9 秒、最慢 9 秒" in short
    assert "異聞：1 次，寫成 1，一般 9 秒" in full
