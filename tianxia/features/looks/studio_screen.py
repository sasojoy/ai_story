"""畫坊的本機初篩（功能包 looks；studio.py 是流程、studio_api.py 是雲端審圖）：送雲端審圖之前，先讓這台的 Ollama 看圖模型篩一輪。

為什麼要有這一支（Joy 2026-12-13 盤點「畫坊跟模型」）：一套自建形象十六張，正式站實際畫了 39～128 次、平均約 88 次才過，
本機 klein 畫一次不要錢，但每一張切得出來的都送雲端的 Claude 審，畫幾次就付幾次。機械驗（cutting.sheet_problems）擋得下空格、
貼邊、多一塊；擋不下的是「不是同一個人」「手上拿了東西」「有字」這種要看得懂圖的。這一支只問這幾樣是非題，
本機模型看出明顯不對就當場退回重畫，不花審圖的錢；它看不出來、叫不到、回答看不懂，一律照舊送雲端（初篩只能少花，不能多擋）。

兩種模式（環境變數，只有 run_studio.py 讀）：
- TIANXIA_STUDIO_SCREEN：看圖的模型（例 gemma3:4b）。沒設＝沒有初篩，跟以前一模一樣。
- TIANXIA_STUDIO_SCREEN_MODE：shadow（預設）＝初篩照問、答案寫進畫坊紀錄，但**每一張照舊送雲端**——用來量本機跟雲端的
  看法對不對得上（scripts/studio_stats.py 印對照表）；gate＝初篩說不過就不送雲端。量過、誤擋夠少才改 gate。
- TIANXIA_OLLAMA_URL：Ollama 在哪（預設 http://127.0.0.1:11434）。

只篩自建形象的那幾張動作圖（一套的大宗）；定裝照與絕招的法相照舊直接送雲端。
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
from dataclasses import replace

import requests
from PIL import Image

from .studio import Verdict

MODEL_ENV, MODE_ENV, URL_ENV = "TIANXIA_STUDIO_SCREEN", "TIANXIA_STUDIO_SCREEN_MODE", "TIANXIA_OLLAMA_URL"
DEFAULT_URL = "http://127.0.0.1:11434"
SHADOW, GATE = "shadow", "gate"

SCREEN_PROMPT = (
    "You check an animation strip for a 2D game. Image 1 is the character design. Image 2 is a strip of {frames} frames "
    "side by side, cut out on a white background. Answer only about what you can clearly see.\n"
    "- same_character: true if every frame shows the same character as image 1 (same hair, headwear and clothes colours). "
    "False only if some frame clearly shows a different character or clearly different clothes or headwear.\n"
    "- holds_object: true only if some frame clearly holds a weapon or object in a hand (loose sleeves, ribbons, sashes and "
    "long hair are not objects).\n"
    "- has_text: true only if there are clearly letters, numbers, a signature or a watermark.\n"
    "- note: one short English sentence on what is wrong, or empty."
)
SCHEMA = {
    "type": "object",
    "properties": {"same_character": {"type": "boolean"}, "holds_object": {"type": "boolean"},
                   "has_text": {"type": "boolean"}, "note": {"type": "string"}},
    "required": ["same_character", "holds_object", "has_text", "note"],
}
# 本機說不過時退回的理由（寫給管理者的中文）與丟回生圖的英文改法
WHY = {
    "same_character": ("本機初篩：有一格不像定裝照上的人（髮型、頭飾或衣服顏色不一樣）",
                       "keep exactly the same face, hair, headwear, clothes and colours as the character design in every frame"),
    "holds_object": ("本機初篩：有一格手上拿著東西", "the character holds nothing in any frame — empty hands"),
    "has_text": ("本機初篩：圖上有字", "no text, letters, numbers, signature or watermark anywhere"),
}


def _white_png(data: bytes) -> str:
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    base = Image.new("RGBA", im.size, (255, 255, 255, 255))
    base.alpha_composite(im)
    out = io.BytesIO()
    base.convert("RGB").save(out, "PNG")
    return base64.standard_b64encode(out.getvalue()).decode("ascii")


class OllamaScreen:
    """問這台的 Ollama 看圖模型三個是非題。回 Verdict（by="screen"），看不出來、叫不到回 None。"""

    def __init__(self, model: str, url: str | None = None, session=None, timeout: float = 90.0):
        self.model = model
        self.url = (url or os.environ.get(URL_ENV, "") or DEFAULT_URL).rstrip("/")
        self.session = session or requests.Session()
        self.timeout = timeout

    def check(self, frames: int, image: bytes, design: bytes) -> Verdict | None:
        body = {
            "model": self.model, "stream": False, "keep_alive": "2m", "format": SCHEMA,
            "options": {"temperature": 0, "num_predict": 200},
            "messages": [{"role": "user", "content": SCREEN_PROMPT.format(frames=frames),
                          "images": [_white_png(design), _white_png(image)]}],
        }
        try:
            r = self.session.post(f"{self.url}/api/chat", json=body, timeout=self.timeout)
            r.raise_for_status()
            got = json.loads(r.json()["message"]["content"])
        except Exception:  # noqa: BLE001  初篩只是省錢：叫不到、看不懂都照舊送雲端
            return None
        if not isinstance(got, dict):
            return None
        bad = [k for k in ("same_character", "holds_object", "has_text")
               if isinstance(got.get(k), bool) and got[k] == (k != "same_character")]
        if not bad:
            return Verdict(True, by="screen")
        note = str(got.get("note") or "")[:200]
        return Verdict(False, [WHY[k][0] for k in bad], "; ".join(WHY[k][1] for k in bad) + (f". ({note})" if note else ""),
                       by="screen")


class ScreenedCritic:
    """先本機初篩、再送雲端的審圖（介面同 ClaudeCritic；describe_* 那幾個照舊轉給雲端）。"""

    def __init__(self, cloud, screen: OllamaScreen, mode: str = SHADOW):
        self.cloud, self.screen, self.mode = cloud, screen, mode if mode in (SHADOW, GATE) else SHADOW
        self.model = f"{getattr(cloud, 'model', '')}（本機初篩 {screen.model}，{'先擋' if self.mode == GATE else '只記不擋'}）"

    def __getattr__(self, name):  # describe_text、describe_image、describe_object
        return getattr(self.cloud, name)

    def review(self, checklist: str, image: bytes, refs: list[bytes]) -> Verdict:
        frames = _frames(checklist)
        first = self.screen.check(frames, image, refs[1]) if frames and len(refs) >= 2 else None
        if first is not None and not first.ok and self.mode == GATE:
            return first
        verdict = self.cloud.review(checklist, image, refs)
        if first is None:
            return verdict
        return replace(verdict, screen={"ok": first.ok, "problems": list(first.problems)})


def _frames(checklist: str) -> int:
    """這一張是自建形象的動作圖才篩（清單開頭寫「{frames} frames side by side」）；定裝照、法相回 0。"""
    m = re.search(r"(\d+) frames side by side", checklist)
    return int(m.group(1)) if m else 0


def from_env(cloud):
    """run_studio.py 用：有設 TIANXIA_STUDIO_SCREEN 就包一層初篩，沒設原樣回傳。"""
    model = (os.environ.get(MODEL_ENV, "") or "").strip()
    if not model:
        return cloud
    return ScreenedCritic(cloud, OllamaScreen(model), (os.environ.get(MODE_ENV, "") or SHADOW).strip().lower())

