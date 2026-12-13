import cutting_repo as c, sheets, shutil, io, numpy as np
from PIL import Image
GAP=" Keep each frame fully inside its own equal-width column with wide white gaps; nothing crosses into the next column."
D={"hero_bare_dodge":" Strict side profile in every frame: the face and body always point to the right, the face is always visible, never show the back, never turn away from the viewer. Frames: 1 stance; 2 leaning far back away to the left, weight on the back foot, hands pulled to the chest; 3 very low crouch leaning far back, head well behind the hips; 4 back up in stance. Each frame clearly different and the body visibly shifts left and right.",
"hero_bare_hit":" Frames: 1 flinching, head snapped back, eyes shut, arms in; 2 thrown backward with arms flung wide and one foot off the ground, body tilted far back; 3 stumbling, leaning forward, one leg raised. Three very different silhouettes.",
"hero_bare_fall":" Same clothes as image 2 in every frame, including lying down; no armor, no hat. In the last two frames the character lies on the back with nothing beside the head.",
"hero_bare_block":" Frames: 1 low wide stance; 2 fists raised and crossed before the chest; 3 pushed back with the back foot sliding; 4 firm guard.",
"hero_bare_idle":" Both feet stay on the ground in every frame; no kicking; the body sways gently forward and back."}
J=[("xianv","hero_bare_dodge"),("lishi","hero_bare_dodge")]
def edge_clip(b,n):
    a=np.array(Image.open(io.BytesIO(b)).convert("RGBA"))[...,3]>32
    return any(a[:,i*220-1:i*220+1].any() for i in range(1,n)) or a[:,:1].any() or a[:,-1:].any()
for k,sh in J:
    f=sheets.SH[sh][2]; ok=False; last=""
    for t in range(1,16):
        sheets.gen(k,sh,suffix="_fx",extra=D[sh]+GAP)
        try:
            b=c.sheet_bytes(open(f"t3/{k}/{sh}_fx.png","rb").read(),sh)
            if edge_clip(b,f): last="clip"; continue
            open(f"cut/{k}/{sh}.webp","wb").write(b); shutil.move(f"t3/{k}/{sh}_fx.png",f"t3/{k}/{sh}.png"); ok=True; break
        except c.CutError as e: last=repr(e)[:80]
    print(k,sh,ok,t,last.encode("ascii","ignore")[:40],flush=True)
