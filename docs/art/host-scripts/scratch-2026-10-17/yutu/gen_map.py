import importlib.util, sys
from concurrent.futures import ThreadPoolExecutor
spec = importlib.util.spec_from_file_location("nb", "C:/Users/User/.claude/mcp/nano-banana/server.py")
nb = importlib.util.module_from_spec(spec); spec.loader.exec_module(nb)
D = "C:/Users/User/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/scratch-workspaces/db30d122-00ac-4f2c-9881-278fc0004be1/5d4711cb-36ae-4623-907c-7fe08f0e95ed/scratch-2026-10-17-99e4d2"
REFS = [D + "/yutu/control.png", D + "/yutu/style.jpg", D + "/tianxia-art/places/world.png"]
P = """Repaint the FIRST reference image as a finished traditional Chinese ink-wash map painting, top-down map view. The first image is an exact layout plan: keep every shape at exactly the same position, size and direction — do not move, add or remove any mountain range, river, forest or region.
Layout key for the first image: grey-blue bands = mountain ranges; the pale olive-grey bands = low hills; dark green quadrilaterals = forests; the thin blue lines = rivers; the thick ochre line = the Yellow River; the pale peach blobs = regions.
How to paint each part:
- Background: aged xuan rice paper, warm cream (#F1E8D6), subtle paper grain and fibres, corners slightly darker. Paint all the way to every edge, no white border, no frame.
- Regions: soft ochre and pale rose watercolour washes that bleed out at the edges like water stains, no hard outline, no dotted line.
- Mountain ranges: rows of small textured ink peaks (cun brushwork) in blue-grey with ink, overlapping back to front, following the band exactly along its length and width.
- Hills: lower, fainter, smaller rounded mounds along the hill band.
- Forests: clusters of dark-green moss dots and small ink tree clumps filling each quadrilateral area loosely, without the straight polygon edges.
- Rivers: a pale blue-green wash with one ink brush line of varying thickness along the blue line, same path. Yellow River: an earthy ochre wash with a thicker ink line, same path.
Style: like the second reference (the current map) but much richer and hand-painted, with the brushwork of the third reference. Low saturation, bright midtones, airy; plain open paper between features.
Strictly forbidden: any text, characters, labels, seal stamps or inscriptions; any city, wall, building, temple, camp or bridge; any road or path; borders, compass, frame, people, boats; clouds or mist over the land. No 3D shading, no satellite realism, no fantasy style."""
def run(s):
    for _ in range(3):
        try: return nb.generate(P, f"{D}/yutu/base_{s}.png", REFS, "2:3", "4K")[-40:]
        except Exception as e: err = str(e)
    return "ERROR " + err[:300]
if __name__ == "__main__":
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(run, sys.argv[1:] or ["a", "b", "c"]): print(r, flush=True)
