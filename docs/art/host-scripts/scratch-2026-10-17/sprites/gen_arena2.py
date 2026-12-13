from concurrent.futures import ThreadPoolExecutor
from gen_arena import nb, S, OUT

REF = S + "/sprites/final/hero_slash.png"
P = """Redraw the attached sprite sheet exactly: the same child, same six frames in the same 3×2 grid, same poses, same body positions, same size, same style, same colours. Only make these changes:
1. Remove the sword completely, including the blade, guard and handle and the motion blur. Remove the scabbard at the hip completely. Nothing crosses the body or sticks out from the hands.
2. In every frame both hands are visible closed fists pressed together, one fist directly touching and in line with the other, as if both grip one short invisible handle. The fists are never apart.
3. Frames 2 and 3: the two fists together are raised beside and just behind the head, in front of the hat brim, not hiding the face and not touching or lifting the hat.
4. Frames 4 and 5: the two fists together are thrust forward and low with the arms extended. Frame 1 and 6: the two fists together in front at waist height.
5. Where the removed sword or scabbard covered something, paint the vest, sash and trousers that were behind it.
Keep: pure white background, no ground line, no shadow, no text, no frame borders, feet on one level in each row, wide white gaps between frames, hero faces right. Image aspect ratio 3:2."""


def run(s):
    err = ""
    for _ in range(3):
        try:
            return s, nb.generate(P, f"{OUT}/hero_atk_slash_{s}.png", [REF], "3:2", "2K")[-28:]
        except Exception as e:
            err = str(e)
    return s, "ERROR " + err[:200]


with ThreadPoolExecutor(3) as ex:
    for s, r in ex.map(run, ["c", "d", "e"]):
        print(s, r, flush=True)
