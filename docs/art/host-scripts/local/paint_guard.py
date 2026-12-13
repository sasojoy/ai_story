"""一次性：親衛隊長 teen 立繪（本機 klein）。python paint_guard.py <worktree> <outdir> m|f [次數]"""
import io, json, sys, time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
WT, OUT, sex = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
n = int(sys.argv[4]) if len(sys.argv) > 4 else 1
sys.path.insert(0, str(WT))
import numpy as np
from PIL import Image
from tianxia.features.looks.studio_local import LocalPainter

G = WT / "web/img/guard"
REFS = {"m": ["face/m", "child/m-grown", "study/m-shuyuan"],
        "f": ["face/f", "child/f-grown", "study/f-shuyuan"]}
WHO = {
 "m": ("the same boy as in the reference portraits, now grown to about fifteen or sixteen years old, visibly older than in the second reference and nearly as old as in the third reference: "
       "taller, longer and narrower face, less baby fat, thinner cheeks, a more defined jaw and cheekbones, longer neck, broader shoulders, but still a teenage boy. Same face, same eyes and eyebrows, a few freckles. "
       "His hair is tied up in a small topknot bound with a strip of plain cloth. He wears a plain Eastern Han commoner's wrap-collar tunic "
       "(collar wrapping left over right, no fasteners), tied with a cloth sash, one patched sleeve."),
 "f": ("the same girl as in the reference portraits, now grown to about fifteen or sixteen years old, visibly older than in the second reference and nearly as old as in the third reference: "
       "taller, longer and slimmer face, less baby fat, slightly more defined cheekbones and chin, longer neck, but still a teenage girl. Same face, same eyes and eyebrows. "
       "Her hair is in a single long braid hanging over one shoulder. She wears a plain Eastern Han commoner's wrap-collar tunic "
       "(collar wrapping left over right, no fasteners), tied with a cloth sash, one patched sleeve."),
}
PROMPT = ("Close half-length portrait from the top of the head down to the waist only, framed exactly like the reference portraits: the head is large, "
          "the face fills the upper part of the picture, shoulders spanning most of the width, a little blank paper above the head. "
          "Facing front and turned slightly to one side, looking straight at the viewer, "
          "calm neutral expression with a hint of quiet determination, not smiling, not angry. {who} "
          "Painted exactly in the same style as the reference portraits: Chinese ink wash with light color, fine brown-black ink lines on the face; "
          "the clothes are mostly blank white paper with loose bold black ink brush strokes for the folds and a faint grey wash, exactly like the robes in the references; "
          "a few warm orange watercolor blooms and black ink splatters around the lower edge, plain warm cream-white paper background, "
          "the figure fading out into the blank paper at the bottom and sides. "
          "No background scenery, no colored background, no modern clothing, no zippers, no buttons, no Chinese frog buttons or knot fasteners, "
          "no full-body view, no legs, no flat brown fabric, no leather boots, no armor, no weapons, "
          "no silk finery, no thick black comic outlines, no anime big eyes, no text, no seal stamps.")
PAPER = np.array([254, 254, 241], np.float32)


def finish(raw: bytes) -> Image.Image:
    im = Image.open(io.BytesIO(raw)).convert("RGB").resize((768, 1024), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    # 紙白往舊圖的米白靠：越接近純白的像素越往 PAPER 拉
    w = np.clip((a.min(2) - 225) / 30, 0, 1)[..., None]
    a = a * (1 - w) + np.minimum(a, PAPER) * w
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB")


def main():
    p = LocalPainter()
    refs = [(G / f"{r}.webp").read_bytes() for r in REFS[sex]]
    d = OUT / f"{sex}-teen"; d.mkdir(parents=True, exist_ok=True)
    for _ in range(n):
        k = len(list(d.glob("raw_*.png"))) + 1
        t = time.time()
        raw = p.paint(PROMPT.format(who=WHO[sex]), refs, "3:4", "")
        (d / f"raw_{k}.png").write_bytes(raw)
        out = finish(raw)
        out.save(d / f"out_{k}.webp", "WEBP", quality=80)
        sz = (d / f"out_{k}.webp").stat().st_size
        print(f"{sex}-teen #{k} {time.time() - t:.1f}s {sz // 1024}KB corner={out.getpixel((2, 2))}", flush=True)


main()
