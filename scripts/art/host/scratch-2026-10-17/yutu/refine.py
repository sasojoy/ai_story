import importlib.util, sys
from concurrent.futures import ThreadPoolExecutor
spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)
D = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2"
REFS = [D + "/yutu/base_c.png", D + "/tianxia-art/places/world.png"]
P = """Edit the FIRST image (an ink-wash map). Keep the whole composition exactly as it is: every mountain range, hill, river, the Yellow River, the four forests and the colour washes stay at exactly the same position, size and direction. Do not add or remove any feature, do not move anything, keep the same paper colour and the same edges.
Improve only the brushwork, more refined and hand-painted, like the brushwork of the second image:
- Forests: remove the flat green square fills. Repaint each forest as loose clusters of dark-green moss dots and small ink tree clumps occupying the same area, with irregular soft edges and paper showing between the clumps.
- Mountain ranges: richer cun texture strokes, varied ink tone from dark ridge lines to pale washes, small peaks overlapping back to front, same footprint as now.
- Hills: keep them low and faint, a little more texture.
- Rivers: keep the same paths; make the ink line vary in thickness like a real brush.
Strictly forbidden: any text, characters, seal stamps, buildings, cities, roads, borders, frame, people, boats, clouds over the land."""
def run(s):
    for _ in range(3):
        try: return nb.generate(P, f"{D}/yutu/refine_{s}.png", REFS, "2:3", "4K")[-40:]
        except Exception as e: err = str(e)
    return "ERROR " + err[:300]
with ThreadPoolExecutor(3) as ex:
    for r in ex.map(run, sys.argv[1:] or ["a", "b"]): print(r, flush=True)
