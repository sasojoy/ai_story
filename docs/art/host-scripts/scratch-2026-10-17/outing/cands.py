import gen,os,shutil,cut_new as c
from PIL import Image
gen.TOL["hero_slash"]=.08; gen.TOL["hero_lift"]=.08
gen.D["hero_lift"]+=" Frame 3: body and face stay in side profile to the right, head tilted up looking at the pearl, the face is never turned to the viewer or to the left. Exactly one pearl in the whole frame."
gen.D["hero_slash"]+=" Frame 3: both hands above the head gripping the hilt, the long blade pointing up and back. Frame 6: side profile facing right, face visible, never the back, sword held forward."
gen.D["hero_push"]+=" Both hands are empty open palms; no sword in the hands, the sword stays in the scabbard."
gen.D["hero_pickup"]+=" Frame 3 must be a low crouch, never standing."
J=[(k,s) for k in "xianv lishi shusheng miaonv".split() for s in ("hero_slash","hero_lift")]+[("xianv","hero_pickup"),("miaonv","hero_push")]
for k,sh in J:
    f=gen.SH[sh][0]*gen.SH[sh][1]; os.makedirs(f"cand/{k}",exist_ok=True); n=0;t=0
    while n<4 and t<16:
        t+=1; (_,out)=gen.gen(k,sh,out=f"raw/{k}/{sh}_c.png")
        try:
            b=c.sheet_bytes(open(out,"rb").read(),sh)
            if gen.edge_clip(b,f) or gen.pose_bad(b,sh): continue
            open(f"cand/{k}/{sh}_{n}.webp","wb").write(b); n+=1
        except c.CutError: pass
    print(k,sh,n,t,flush=True)
for k in "xianv lishi shusheng miaonv".split():
    o=Image.new("RGB",(2040,880),(238,232,220))
    for i in range(4):
        for sh,x in (("hero_slash",0),("hero_lift",1360)):
            p=f"cand/{k}/{sh}_{i}.webp"
            if os.path.exists(p): im=Image.open(p).convert("RGBA"); o.paste(im,(x,i*220),im)
    o.save(f"cand/_{k}.jpg",quality=85)
o=Image.new("RGB",(2240,880),(238,232,220))
for i in range(4):
    for p,x in ((f"cand/xianv/hero_pickup_{i}.webp",0),(f"cand/miaonv/hero_push_{i}.webp",1340)):
        if os.path.exists(p): im=Image.open(p).convert("RGBA"); o.paste(im,(x,i*220),im)
o.save("cand/_extra.jpg",quality=85)
print("DONE")
