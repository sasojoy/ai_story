"""跟本機 Ollama 溝通的輕量 client，供 companion_agent.py 使用。

從 ai_story（征服路線引擎）的 src/ollama_client.py 移植並精簡：拿掉串流版本
（tianxia 這邊規模小、同步呼叫可接受，見設計文件八.1），保留已經驗證過的可靠度機制——
JSON schema 用完整 schema（而非字串 "json"）啟用文法約束解碼、截斷 JSON 的修復、
options 類欄位缺席時視為失敗觸發 re-prompt 重試。
"""
from __future__ import annotations

import copy
import json
import logging
import re
import sys
import threading
from typing import TYPE_CHECKING, Any, Callable, Type, TypeVar

import requests
from pydantic import BaseModel, ValidationError
from pydantic_core import PydanticUndefined

from . import power_save

if TYPE_CHECKING:
    from .models import Config

T = TypeVar("T", bound=BaseModel)

logger = logging.getLogger(__name__)

WARM_TIMEOUT = 600.0  # 暖機請求讓它跑多久：要跑到模型載完（這台 12b 約 11 秒），斷線就等於沒載
WARM_FLOOR = 30.0  # 暖機逾時的下限：呼叫端給太短（例：舊的 2 秒）等於冷的模型永遠載不起來，一律抬到這裡
_warming = threading.Lock()  # 同時只送一件暖機請求


def _trim_schema_properties(schema: dict[str, Any], fields: list[str]) -> dict[str, Any]:
    trimmed = dict(schema)
    trimmed["properties"] = {k: v for k, v in schema.get("properties", {}).items() if k in fields}
    return trimmed


def _require_in_schema(schema: dict[str, Any], fields: list[str]) -> dict[str, Any]:
    """把呼叫端宣告的必填欄位寫進送出去的 schema 的 required。

    不寫的話：欄位只要在 pydantic 有預設值（例 `LetterText.letter: str = ""`），schema 就沒有 required，
    於是結構化輸出的語法允許模型回一個 `{}`——接著 _ensure_required_present 判定缺欄位、重問一趟才拿到。
    2026-10-19 線上實測：書信**每一封都**這樣白跑第一趟（三次複現三次中），而 NameReply 本來就有 required，
    所以取名第一趟就成功。一次模型呼叫在這台約 1～2 秒、而且一次只服務一件，白跑一趟等於這個功能的吞吐腰斬。
    只加 required、不動 properties：模型照舊可以多寫別的欄位。
    """
    if not fields:
        return schema
    out = dict(schema)
    known = set(out.get("properties", {}))
    out["required"] = sorted(set(out.get("required", [])) | {f for f in fields if f in known})
    return out


def _non_null(schema: dict[str, Any], fields: list[str]) -> dict[str, Any]:
    """把這幾個欄位的型別裡的 null 拿掉：`willing: int | None` 的 schema 是 anyOf [integer, null]，
    光寫進 required 的話模型照樣可以回 `"willing": null`（2026-10-24 主機複驗：商量打法 willing 漏填 5/30，
    鍵已經強制要寫了還是漏，就是寫成 null）。只動 anyOf 裡有 null 的那幾個，其他照舊。"""
    props = dict(schema.get("properties", {}))
    for name in fields:
        prop = props.get(name)
        if not prop or "anyOf" not in prop:
            continue
        kept = [t for t in prop["anyOf"] if t.get("type") != "null"]
        if len(kept) == len(prop["anyOf"]):
            continue
        fixed = {k: v for k, v in prop.items() if k not in ("anyOf", "default")}
        fixed.update(kept[0] if len(kept) == 1 else {"anyOf": kept})
        props[name] = fixed
    out = dict(schema)
    out["properties"] = props
    return out


def clean_json_text(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    start_idx = text.find("{")
    end_idx = text.rfind("}")
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        text = text[start_idx:end_idx + 1]
    return text


def repair_truncated_json(s: str) -> str:
    s = s.strip()
    start_idx = s.find("{")
    if start_idx != -1:
        s = s[start_idx:]
    s = re.sub(r",\s*$", "", s)
    s = re.sub(r":\s*$", ': ""', s)
    in_string = False
    escape = False
    stack = []
    for char in s:
        if escape:
            escape = False
            continue
        if char == "\\":
            escape = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if not in_string:
            if char in "{[":
                stack.append(char)
            elif char in "}]":
                if stack:
                    stack.pop()
    if in_string:
        s += '"'
    while stack:
        top = stack.pop()
        s += "}" if top == "{" else "]"
    return s


def parse_json_robustly(text: str) -> dict:
    cleaned = clean_json_text(text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    fixed = re.sub(r",\s*([\}\]])", r"\1", cleaned)
    try:
        return json.loads(fixed)
    except json.JSONDecodeError:
        pass
    fixed_newlines = re.sub(r"(?<!\\)\n", r"\\n", cleaned)
    fixed_newlines = re.sub(r",\s*([\}\]])", r"\1", fixed_newlines)
    try:
        return json.loads(fixed_newlines)
    except json.JSONDecodeError:
        pass
    repaired = repair_truncated_json(cleaned)
    repaired_clean = re.sub(r",\s*([\}\]])", r"\1", repaired)
    return json.loads(repaired_clean)


def _ensure_required_present(data: dict, response_model: type, required: list[str]) -> None:
    """呼叫端指定「這個 schema 缺這個欄位就視同截斷失敗」的欄位清單（見 ai_story 對
    options 欄位踩過的坑：GameStateDelta.options 有 default_factory，Pydantic 驗證
    不會報錯，會靜默套用寫死的預設清單）。

    判斷的是「沒有這個鍵／是 None／是空的容器或字串（只有空白也算空）」，**不是 falsy**：`success_rate: 0`
    是完全合法的答案（防灌水的提示詞就是要模型對「我必定成功」這類寫法給 0~10），
    以前用 `not data.get(name)` 會把它當成截斷丟掉、重試再拿到 0 再丟一次，最後退回
    保底 40——比正常評出來的低分還高，等於把最該壓低的寫法往上抬。"""
    fields = getattr(response_model, "model_fields", {})
    for name in required:
        if name not in fields:
            continue
        value = data.get(name)
        empty = value is None or (isinstance(value, str) and not value.strip()) or (
            isinstance(value, (bytes, list, tuple, set, dict)) and len(value) == 0)
        if empty:
            raise ValueError(f"LLM 回應缺少必要欄位 {name!r}，疑似被截斷")


# 日文假名（FB-104：董卓的回話裡出現過「這酒い好！」）：平假名、片假名（含擴充與半形）。
# 不含片假名的中點「・」（U+30FB）與半形中點（U+FF65）：遊戲裡的標題、時刻一直用「・」，模型照抄是對的
KANA = re.compile(r"[ぁ-ゟ゠-ヺー-ヿㇰ-ㇿｦ-ﾟ]")
KANA_RUN = re.compile(KANA.pattern + "+")  # 連在一起的一段假名（「さくら」「ああ」）

# 結構化回答裡從來不上畫面的欄位（評成功率的 reasoning）：夾了假名也不管（審查 I1）
HIDDEN_FIELDS = frozenset({"reasoning"})


def has_kana(text: str) -> bool:
    return bool(KANA.search(text or ""))


class ModelSpokeKana(ValueError):
    """模型回的文字夾了日文假名：當成這一段字失敗（FB-104；審查 I1 縮到「只有那一段」）。
    - chat_text：那一段就是整個回答，丟這個例外，呼叫端走退路的固定文字（點綴不插句、潤色用 effect 原文）；
    - chat_structured：只看會上畫面的欄位（HIDDEN_FIELDS 不看）。夾了假名的欄位是這個回答的主體（必填欄位，或回答的類別
      在 KANA_ESSENTIAL 寫明的，例如對話的敘事與選項、取的名字）才丟這個例外——會重問的（鎖外）照樣重問一趟、提醒用繁體中文；
      其他欄位（放手一搏的兩版劇情、大場面的兩版過程、名字的說明）只把那一欄清成預設值（空字串），呼叫端照例用固定文字，
      **數字（成功率、優勢）與其他乾淨的欄位照用、不重問**——不然評分就退回保底 40，模型壞了又偽裝成中庸的答案（CLAUDE.md）。
    - 玩家自己寫的假名（隨口應對、放手一搏的做法、名號）會出現在送出去的 messages 裡：回答裡跟它一模一樣的一段假名是照抄，不算。
    不偷偷把假名從句子中間拿掉：拿掉之後的句子常常不通，看起來像模型正常回答。是 ValueError 的子類，chat_structured 的重問接得到。
    模型本身沒壞（有回、只是不能用），所以鎖內的 InLockClient 不因為它把這次拿鎖的額度用完、也不打開全服斷路器。"""


def _strings(value: Any):
    """結構化回答裡的每一段字（dict、list、pydantic 物件一路往下找）。"""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _strings(v)
    elif hasattr(value, "model_dump"):
        yield from _strings(value.model_dump())


def echoed_kana(messages: list[dict[str, str]] | None) -> frozenset[str]:
    """送出去的 messages 裡出現過的每一段假名：玩家自己寫的做法、名號（審查 I1）。回答裡一模一樣的一段是照抄，不算模型說日文。"""
    return frozenset(run for m in messages or () for run in KANA_RUN.findall(str(m.get("content", ""))))


def model_kana(value: Any, echoed: frozenset[str] = frozenset()) -> bool:
    """這一段（字串或結構化）裡有沒有模型自己寫的假名：一段連續的假名跟送出去的某一段一模一樣才算照抄（「さくら」可以，
    「さくらは」不行）。"""
    return any(run not in echoed for s in _strings(value) for run in KANA_RUN.findall(s))


def reject_kana(value: Any, echoed: frozenset[str] = frozenset()) -> None:
    """回答（字串或結構化）裡有任何一段夾了模型自己寫的假名就丟 ModelSpokeKana。"""
    if model_kana(value, echoed):
        raise ModelSpokeKana("模型的回答夾了日文假名")


def screen_kana(result: Any, echoed: frozenset[str], essential: set[str]) -> Any:
    """chat_structured 的回答過一遍假名（審查 I1）：不上畫面的欄位不看；主體欄位（essential）夾了模型的假名丟 ModelSpokeKana；
    其他欄位夾了就清成那一欄的預設值（字串清成空字串；清單只清掉夾了的那幾項、換成空字串，順序不動——對話的選項與 tag 是一一對應的）。
    數字欄位沒有字，永遠照用。"""
    fields = getattr(type(result), "model_fields", {})
    bad = [name for name in fields if name not in HIDDEN_FIELDS and model_kana(getattr(result, name), echoed)]
    if not bad:
        return result
    if essential.intersection(bad):
        raise ModelSpokeKana("模型的回答夾了日文假名")
    update: dict[str, Any] = {}
    for name in bad:
        value = getattr(result, name)
        if isinstance(value, list):
            update[name] = ["" if model_kana(v, echoed) else v for v in value]
        else:
            default = fields[name].get_default(call_default_factory=True)
            update[name] = "" if default is PydanticUndefined else default
    logger.warning(f"模型的回答在 {bad} 夾了日文假名：那幾欄走固定文字，其他欄位照用")
    return result.model_copy(update=update)


# 每一次叫模型的紀錄（Joy 2026-12-13「除了真人以外的問題先處理」：盤點第 1 項，線上看不到模型寫成、逾時、失敗各幾次）。
# 殼（server.py）啟動時設成一個收紀錄的函式；沒設（測試、假人、腳本）就什麼都不做。引擎不讀時鐘：這裡只交出 Ollama 自己量的
# 秒數（回應裡的 total_duration），什麼時候叫的由殼補。收紀錄的函式丟例外一律吞掉，紀錄壞了不能讓模型呼叫跟著壞。
OBSERVER: Callable[[dict[str, Any]], None] | None = None


def _caller() -> str:
    """叫模型的是哪一支：往外找第一個不在這個檔裡的函式，寫成「模組.函式」（tianxia.features. 與 tianxia. 拿掉）。"""
    frame = sys._getframe(1)
    while frame is not None and frame.f_globals.get("__name__") == __name__:
        frame = frame.f_back
    if frame is None:
        return "?"
    module = str(frame.f_globals.get("__name__", "?"))
    for prefix in ("tianxia.features.", "tianxia."):
        if module.startswith(prefix):
            module = module[len(prefix):]
            break
    return f"{module}.{frame.f_code.co_name}"


def _fail_kind(error: BaseException) -> str:
    if isinstance(error, requests.Timeout):
        return "timeout"
    if isinstance(error, requests.ConnectionError):
        return "down"
    if isinstance(error, ModelSpokeKana):
        return "kana"
    if isinstance(error, (json.JSONDecodeError, ValidationError, ValueError)):
        return "bad"
    return "error"


class _Trip:
    """一次 chat_text／chat_structured（含重問那一趟）的帳：送了幾趟、Ollama 自己量的毫秒數加總。"""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.who = _caller()
        self.posts = 0
        self.model_ms = 0

    def post(self, url: str, payload: dict[str, Any]) -> Any:
        self.posts += 1
        res = requests.post(url, json=payload, timeout=self.client.timeout)
        try:
            self.model_ms += int(res.json().get("total_duration", 0) or 0) // 1_000_000
        except Exception:  # noqa: BLE001  假的回應、不是 JSON：不算秒數就好
            pass
        return res

    def done(self, kind: str) -> None:
        observer = OBSERVER
        if observer is None:
            return
        try:
            observer({
                "who": self.who, "kind": kind, "posts": self.posts, "model_ms": self.model_ms,
                "limit_s": float(getattr(self.client, "timeout", 0) or 0),
                "inlock": not getattr(self.client, "retry", True), "model": str(getattr(self.client, "model", "")),
            })
        except Exception:  # noqa: BLE001  紀錄壞了不能讓模型呼叫跟著壞
            logger.debug("模型紀錄寫不進去", exc_info=True)


class ModelGaveUp(RuntimeError):
    """這一次拿鎖期間已經有一次模型呼叫逾時或失敗了：之後的呼叫不送出去，各處照例走退路的固定文字。"""


class ModelBudget:
    """行動鎖內的模型「額度」：一次拿鎖的期間，只要有一次模型呼叫逾時或失敗，gave_up 就設起來，之後鎖內的模型呼叫一律不送
    （引擎不讀時鐘，靠這面旗子就夠）。由 Game 持有，server._locked 與 bot_runner._bot_game 每次拿到鎖先歸零（Game.reset_model_budget）。"""

    def __init__(self) -> None:
        self.gave_up = False


class InLockClient:
    """鎖內呼叫端拿到的 client：包著一個短逾時、不重問的複本，並看著 ModelBudget——額度用完（這次拿鎖期間已經有一次失敗）
    就不送、直接丟 ModelGaveUp；這一次呼叫失敗就把額度設成用完。其他欄位（timeout、retry、base_url、model……）讀的是裡面那個複本。
    呼叫端（flavor、battle_instance、event_llm、companion_agent、naming）本來就把任何例外當作「沒取到」走退路，不必改。"""

    def __init__(self, client: Any, budget: ModelBudget) -> None:
        self._client = client
        self._budget = budget

    def __getattr__(self, name: str) -> Any:
        if name in ("_client", "_budget"):  # 還沒 __init__ 完（copy、pickle）時別遞迴
            raise AttributeError(name)
        return getattr(self._client, name)

    def chat_text(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("chat_text", args, kwargs)

    def chat_structured(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("chat_structured", args, kwargs)

    def _call(self, method: str, args: tuple, kwargs: dict) -> Any:
        if self._budget.gave_up:
            raise ModelGaveUp("這一次拿鎖期間已經有一次模型呼叫失敗，這一次不再叫模型")
        try:
            return getattr(self._client, method)(*args, **kwargs)
        except ModelSpokeKana:  # 模型有回、只是那一句不能用（FB-104）：這一步走退路，額度與斷路器不動
            raise
        except Exception:
            self._budget.gave_up = True
            raise


def capped(client: Any, seconds: int | float, retry: bool | None = None) -> Any:
    """client 的複本，HTTP 逾時最多 seconds 秒（client 自己的逾時比較短就用它的；沒有 timeout 欄位的假物件就是 seconds）；
    retry 給了就一併設上。原本的 client 不動（同一個角色別的請求可能正在用它）。鎖內的 quick_client、鎖外照預算分的
    naming.propose、fight_llm.judge、server.within_budget、悟意境取名的一趟都用它。"""
    copied = copy.copy(client)
    own = getattr(client, "timeout", None)
    copied.timeout = min(float(own), seconds) if isinstance(own, (int, float)) else seconds
    if retry is not None:
        copied.retry = retry
    return copied


def quick_client(client: Any, seconds: int | float, budget: ModelBudget) -> Any:
    """行動鎖內叫模型用的 client（Game._quick_client）：client 的複本，HTTP 逾時最多 seconds 秒、不重問（retry=False：
    chat_structured 失敗直接丟出第一次的例外，不再多送一趟），外面包一層 InLockClient 看 budget。這樣鎖內任何一步模型呼叫
    最多等 seconds 秒，這次拿鎖期間第一次失敗之後的呼叫都不送。沒有 client（None，伺服器假人）、或這次拿鎖期間額度已經用完
    就是 None，呼叫端本來就把 None 當成不叫模型。原本的 client 不動（同一個角色鎖外的請求在用它，照舊有自己的逾時與重問）。
    引擎不讀時鐘（CLAUDE.md），上限靠 HTTP 的逾時，跟 naming.propose 同一個做法。拿簡單的假物件（沒有 timeout 欄位）當 client
    的測試與腳本也一樣給複本、設上上限。"""
    if client is None or budget.gave_up:
        return None
    return InLockClient(capped(client, seconds, retry=False), budget)


class OllamaClient:
    def __init__(
        self, base_url: str = "http://localhost:11434", model: str = "qwen2.5:14b",
        timeout: int = 120, context_length: int = 8192, think: bool | None = None, keep_alive: str = "30m",
        repeat_penalty: float = 1.18, presence_penalty: float = 0.3, frequency_penalty: float = 0.3,
        swap_model: bool = False,
    ):
        self.base_url = base_url.rstrip("/")
        self._model = model  # 實際送出去的看 model 這個 property（省電模式可能換成小的）
        # 省電模式要不要換模型：只有照設定建的 client（from_config，也就是真的在跑遊戲的那些）會換。
        # 實測腳本自己指定模型（--model），不能被主機此刻的省電模式偷偷改掉，不然量出來的是別的模型
        self._swap_model = swap_model
        self.timeout = timeout
        self.context_length = context_length
        self.think = think  # None：不送 think 欄位（沒有思考模式的模型）
        self._keep_alive = keep_alive  # 實際送出去的看 keep_alive 這個 property（省電模式會把它改短）
        self.repeat_penalty = repeat_penalty
        self.presence_penalty = presence_penalty
        self.frequency_penalty = frequency_penalty
        # chat_structured 失敗（逾時、格式不對）時要不要再問一趟：預設要；行動鎖內用的複本設成 False（見 quick_client），
        # 一次呼叫最多只送一趟，失敗就丟出那一次的例外讓呼叫端走退路
        self.retry = True

    @property
    def keep_alive(self) -> str:
        """模型要 Ollama 留多久：省電模式（tianxia/power_save.py）開著時照它的短值。

        故意每次調用都問一次，不存成欄位：這樣開關換了不必重開伺服器（重開就是全服重新登入），
        已經建好的 client（每個角色一份，還有 capped 複本）也跟著換。
        """
        return power_save.keep_alive(self._keep_alive)

    @property
    def model(self) -> str:
        """這一次要叫哪個模型：省電模式（tianxia/power_save.py）指定了小模型就換成它。

        同 keep_alive，故意每次調用都問一次：開關換了不必重開伺服器（重開就是全服重新登入），
        已經建好的 client（每個角色一份，還有 capped 複本）也跟著換。
        """
        return power_save.model(self._model) if self._swap_model else self._model

    @classmethod
    def from_config(cls, cfg: Config) -> OllamaClient:
        """照設定建一個 client（Game 與伺服器假人程式共用同一套參數）。"""
        return cls(
            base_url=cfg.ollama_url, model=cfg.ollama_model, timeout=cfg.ollama_timeout, think=cfg.ollama_think,
            keep_alive=cfg.ollama_keep_alive, repeat_penalty=cfg.ollama_repeat_penalty,
            presence_penalty=cfg.ollama_presence_penalty, frequency_penalty=cfg.ollama_frequency_penalty,
            swap_model=True,  # 真的在跑遊戲的這些 client 才跟著省電模式換模型
        )

    def warm(self, seconds: float = WARM_TIMEOUT, block: bool = False) -> bool:
        """叫 Ollama 把模型載起來（/api/generate 只帶 model 與 keep_alive，不產生任何字），不等它載完。

        **在背景執行緒裡送，而且讓那個請求跑到載完**（2026-10-18 改）：這一版的 Ollama 會跟著「客戶端斷線」
        一起取消載入，所以舊寫法（2 秒就逾時斷線、把逾時當成「送到了」）其實一次都沒把模型載起來過——
        實測 2 秒斷線之後等 25 秒，`ollama ps` 還是空的；請求跑完整段才會載（這台 12b 約 11 秒）。
        悟意境的畫布預熱（insight_llm.warm）、登入預熱（server._warm_model）、暖機看守
        （scripts/warm_keeper.py）都靠它。

        呼叫端一律馬上拿到 True（送出去了），不會被擋住。同時只送一件：每分鐘呼叫也不會疊一堆執行緒。

        `block=True` 在呼叫端自己的執行緒裡送、等它載完才回：**馬上就要結束的程式一定要用它**——
        背景那條是 daemon thread，行程一結束就被砍，請求跟著斷，Ollama 把載入取消（熱的模型看起來
        正常，因為續命回得快；冷的模型永遠載不起來，2026-10-18 實機踩到）。
        連不上、出錯都只記一行警告，不丟例外——暖機是方便，不能讓它弄壞呼叫端。
        """
        if not _warming.acquire(blocking=False):
            return True  # 已經有一件在載了，再送也是同一個模型

        def run() -> None:
            try:
                res = requests.post(
                    f"{self.base_url}/api/generate",
                    json={"model": self.model, "keep_alive": self.keep_alive,
                          "options": {"num_ctx": self.context_length}},  # ctx 要跟真正呼叫時一樣，不然 Ollama 會整個重載
                    timeout=max(float(seconds), WARM_FLOOR),  # 給太短就抬上來：短到請求先斷，Ollama 會把載入取消
                )
                if res.status_code != 200:  # 不記的話「模型就是不載」會看不出原因（例：keep_alive 夾到 BOM → 400）
                    logger.warning(f"Ollama 暖機回 {res.status_code}：{res.text[:200]}")
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Ollama 暖機失敗: {e}")
            finally:
                _warming.release()

        if block:  # 馬上要結束的程式（開服腳本的 --warm-now）：在這裡等它載完
            run()
            return True
        threading.Thread(target=run, daemon=True).start()
        return True

    def _model_missing(self) -> RuntimeError:
        """Ollama 回 404（模型沒裝）時丟的錯：第一趟、HTTPError、重問那一趟都是這一句。"""
        return RuntimeError(f"Ollama 回傳 404：模型 '{self.model}' 未找到，請先 `ollama pull {self.model}`。")

    def _build_payload(
        self, messages: list[dict[str, str]], temperature: float, num_predict: int = 1024,
        json_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": temperature,
                "repeat_penalty": self.repeat_penalty,
                "repeat_last_n": self.context_length,
                "top_p": 0.9,
                "presence_penalty": self.presence_penalty,
                "frequency_penalty": self.frequency_penalty,
                "num_predict": num_predict,
                "num_ctx": self.context_length,
            },
        }
        if self.think is not None:
            payload["think"] = self.think
        if json_schema is not None:
            payload["format"] = json_schema
        return payload

    def chat_text(self, messages: list[dict[str, str]], temperature: float = 0.8, num_predict: int = 120) -> str:
        """非結構化的自由文字生成（flavor.py 用），不走 JSON schema、不重試——這類呼叫是
        錦上添花的裝飾句，失敗直接讓呼叫端省略即可，不值得重試拖慢行動流程。"""
        trip = _Trip(self)
        try:
            payload = self._build_payload(messages, temperature, num_predict=num_predict)
            res = trip.post(f"{self.base_url}/api/chat", payload)
            res.raise_for_status()
            content = res.json().get("message", {}).get("content", "")
            reject_kana(content, echoed_kana(messages))  # 夾了模型自己寫的日文假名：當成失敗（FB-104），呼叫端照例不插那一句
        except BaseException as e:
            trip.done(_fail_kind(e))
            raise
        trip.done("ok")
        return content

    def chat_structured(
        self, messages: list[dict[str, str]], response_model: Type[T], temperature: float = 0.8,
        schema_fields: list[str] | None = None, required_fields: list[str] | None = None,
        num_predict: int = 1024, require_in_schema: bool = False, schema_required: list[str] | None = None,
    ) -> T:
        trip = _Trip(self)
        try:
            result = self._chat_structured(
                trip, messages, response_model, temperature, schema_fields, required_fields, num_predict,
                require_in_schema, schema_required,
            )
        except BaseException as e:
            trip.done(_fail_kind(e))
            raise
        trip.done("ok" if trip.posts <= 1 else "retry_ok")
        return result

    def _chat_structured(
        self, trip: _Trip, messages: list[dict[str, str]], response_model: Type[T], temperature: float,
        schema_fields: list[str] | None, required_fields: list[str] | None, num_predict: int, require_in_schema: bool,
        schema_required: list[str] | None,
    ) -> T:
        schema = response_model.model_json_schema()
        if schema_fields:
            schema = _trim_schema_properties(schema, schema_fields)
        if require_in_schema:  # 要語法強制必填的呼叫自己開（opt-in；預設不動，見 _require_in_schema 的說明）
            schema = _require_in_schema(schema, required_fields or [])
        if schema_required:  # 只要模型一定寫出這個鍵、空字串也算答了（NPC 智能 2.0的 ask「只是閒聊」就是空字串）：只進 schema，不進缺欄位的檢查
            schema = _non_null(_require_in_schema(schema, schema_required), schema_required)  # 也不准寫 null（見 _non_null）
        payload = self._build_payload(messages, temperature, num_predict=num_predict, json_schema=schema)
        url = f"{self.base_url}/api/chat"
        required = required_fields or []
        # 假名（FB-104、審查 I1）：主體欄位＝回答類別寫明的（KANA_ESSENTIAL），沒寫就是必填的；玩家自己寫進 messages 的假名照抄不算。
        # 必填是「沒有就是被截斷」，主體是「這一段字壞了整個回答就沒用」：大場面的兩版過程必填、卻不是主體（壞一版用範本回合，優勢照用）
        essential = set(getattr(response_model, "KANA_ESSENTIAL", required))
        echoed = echoed_kana(messages)

        try:
            res = trip.post(url, payload)
            if res.status_code == 404:
                raise self._model_missing()
            res.raise_for_status()
            content = res.json().get("message", {}).get("content", "")
            data = parse_json_robustly(content)
            _ensure_required_present(data, response_model, required)
            result = response_model.model_validate(data)
            # 主體欄位夾了日文假名：當成這一趟失敗（FB-104），底下照格式不對一樣重問一趟；其他欄位只清掉那一欄（審查 I1）
            return screen_kana(result, echoed, essential)
        except (json.JSONDecodeError, ValidationError, requests.RequestException, ValueError) as e:
            if isinstance(e, requests.HTTPError) and e.response is not None and e.response.status_code == 404:
                raise self._model_missing()
            if not self.retry:  # 行動鎖內的複本：不重問，鎖最多被這一趟佔住 timeout 秒；例外照原樣丟給呼叫端走退路
                raise
            logger.warning(f"首次 LLM JSON 解析/請求失敗 ({e})，觸發 re-prompt 重試...")
            reminder = (
                "【錯誤提醒】你上一次的回答夾了日文假名。請全部用繁體中文重寫，照樣只輸出符合 Schema 的合法 JSON 物件。"
                if isinstance(e, ModelSpokeKana) else
                "【錯誤提醒】你上一次輸出的內容無法解析為合法的 JSON 或不符 Schema。請務必且僅輸出符合 Schema 的合法 JSON 物件，嚴禁 Markdown 標記或額外文字。"
            )
            retry_messages = list(messages) + [{"role": "user", "content": reminder}]
            retry_payload = self._build_payload(retry_messages, temperature, num_predict=num_predict, json_schema=schema)
            res = trip.post(url, retry_payload)
            if res.status_code == 404:
                raise self._model_missing()
            res.raise_for_status()
            content = res.json().get("message", {}).get("content", "")
            data = parse_json_robustly(content)
            _ensure_required_present(data, response_model, required)
            result = response_model.model_validate(data)
            return screen_kana(result, echoed, essential)  # 重問那一趟主體欄位也夾了：丟給呼叫端走退路
