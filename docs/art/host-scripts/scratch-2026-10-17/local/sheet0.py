import comfy,sys
from chars import C,STYLE
REF="../sprites/final4/hero_bare_idle.png"
for k,(n,d) in C.items():
    p=f"""{STYLE} Character sheet of one single new character: {d}. Full body, standing, side view facing right, hands empty closed fists, no weapon, no object. The attached image shows only the chibi proportions and drawing style; do not copy that boy or his hat or clothes. Pure white background, no shadow, no text."""
    for s in "ab":
        print(k,s,comfy.klein(p,[REF],f"t2/{k}_{s}.png",w=1024,h=1024),flush=True)
