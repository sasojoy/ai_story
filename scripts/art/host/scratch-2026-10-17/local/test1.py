import comfy
REF="../sprites/final/hero_slash.png"
P="""Redraw the attached sprite sheet exactly: the same child, same six frames in the same 3x2 grid, same poses, same style. Remove the sword completely and remove the scabbard at the hip completely. In every frame both hands are empty closed fists pressed together. Pure white background, no ground line, no text."""
for name,fn in (("klein",comfy.klein),("qwen",comfy.qwen)):
    for i in "ab":
        try: print(name,i,fn(P,[REF],f"t1/{name}_{i}.png"),flush=True)
        except Exception as e: print(name,i,"ERR",e,flush=True)
