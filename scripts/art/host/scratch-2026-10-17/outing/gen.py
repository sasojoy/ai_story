import sys,os,io,shutil,json,time
L=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,L+"/local"); sys.path.insert(0,L+"/outing")
os.chdir(L+"/outing")
import numpy as np, comfy, cut_new as c
from PIL import Image
from chars import C
SH={"hero_run":(4,2,1536,768),"hero_pickup":(3,2,1248,832),"hero_lift":(3,1,1536,512),"hero_slash":(3,2,1248,832),"hero_meditate":(4,1,2048,512),"hero_push":(4,1,2048,512)}
SW="a plain straight sword in a dark scabbard worn at the waist, the scabbard angled down and backward behind the hip"
D={
"hero_run":f"Eight frames of one full run cycle, running to the right, legs and arms swinging differently in every frame, exactly as image 1. Hands are closed fists. {SW} in every frame.",
"hero_pickup":f"Frames: 1 standing and looking down; 2 knees bending; 3 crouching low, as low as frames 4 and 5; 4 hand reaching to the ground; 5 still crouched, hand at the ground; 6 rising up again. {SW} in every frame. Nothing else in the hands.",
"hero_lift":f"Frames: 1 holding a small glowing pearl in both hands at the chest, smiling; 2 raising the pearl with the right hand; 3 holding the pearl high above the head, delighted. {SW} in every frame. The pearl is the same small glowing pearl in every frame. In frame 2 the arm is raised to head height. Same hair style in all three frames; the face stays in side profile looking right in frame 3 too.",
"hero_slash":"Frames: 1 ready stance, drawn sword held low in front pointing right; 2 sword raised over the head; 3 top of the swing; 4 fast downward slash; 5 follow-through with the blade low in front; 6 back to the ready stance. The drawn straight sword is in the right hand in every frame, and the empty dark scabbard stays at the waist angled backward. In frames 2 and 3 the blade is held high above the head pointing upward and is clearly visible. Exactly one blade in each frame: no second blade, no motion trail, no slash arc.",
"hero_meditate":f"Sitting cross-legged on the ground in all four frames, eyes closed, hands resting on the knees, a slow breathing loop with the chest and shoulders rising and falling slightly. {SW}, lying behind the hip on the ground. Exact same sitting pose as image 1.",
"hero_push":f"Pushing hard with both palms forward at shoulder height against something heavy off-frame to the right, not drawn, legs braced, body leaning in, feet slipping slightly from frame to frame. Do not draw any wall, post, line or object in front of the hands: only empty white. {SW} in every frame.",
}
def ref(sh):
    p=f"ref_{sh}.png"
    if os.path.exists(p): return p
    cols,rows,w,h=SH[sh]; im=Image.open(f"ref/{sh}.png").convert("RGBA"); cw,ch=w//cols,h//rows; s=min(cw,ch)/220; o=Image.new("RGBA",(w,h),"white")
    for k in range(cols*rows):
        cell=im.crop((k*220,0,(k+1)*220,220)).resize((int(220*s),int(220*s)),Image.LANCZOS)
        x=(k%cols)*cw+(cw-cell.width)//2; y=(k//cols)*ch+(ch-cell.height)//2; o.alpha_composite(cell,(x,y))
    o.convert("RGB").save(p); return p
def gen(k,sh,extra="",out=None):
    n,d=C[k]; cols,rows,w,h=SH[sh]; f=cols*rows
    lay=f"{rows} rows of {cols} frames" if rows>1 else f"one row of {cols} frames"
    p=f"""Clean hand-drawn Chinese wuxia game character art, ink outlines with soft flat watercolor colors, chibi proportions: big head about one third of body height. Image 1 is an animation sprite sheet with {f} frames ({lay}). Image 2 shows a character: {d}. Redraw image 1 with the exact same layout, the same number of frames, every frame in exactly the same position and the same body pose as image 1, but replace the boy with the character from image 2: same face, hair, clothes and colours as image 2. No straw hat, no scarf and no armor from image 1. Strict side profile facing right in every frame, face visible, never show the back. Same character size in every frame. {D[sh]} Keep each frame fully inside its own cell with wide white gaps. The whole head is inside the frame. Pure white background, no ground line, no shadow, no text.{extra}"""
    out=out or f"raw/{k}/{sh}.png"
    return comfy.klein(p,[ref(sh),L+f"/local/t2/{k}_b.png"],out,w=w,h=h),out
def edge_clip(b,n):
    a=np.array(Image.open(io.BytesIO(b)).convert("RGBA"))[...,3]>32
    return any(a[:,i*220-1:i*220+1].any() for i in range(1,n)) or a[:,:1].any() or a[:,-1:].any()
def hs(b):
    im=Image.open(io.BytesIO(b)).convert("RGBA"); a=np.array(im)[...,3]>32; o=[]
    for k in range(im.width//220):
        y=np.nonzero(a[:,k*220:(k+1)*220].max(1))[0]; o.append(int(y.max()-y.min()+1) if len(y) else 0)
    return o
TOL={"hero_run":.12,"hero_pickup":.13,"hero_lift":.12,"hero_slash":.14,"hero_meditate":.05,"hero_push":.08}
def pose_bad(b,sh):
    """每格高度比例要接近斗笠小子那一張：蹲的要矮、舉手舉劍的要高、多畫一根柱子的會被抓到。"""
    g=hs(b); r=hs(open(f"ref/{sh}.png","rb").read()); return any(abs(x/max(g)-y/max(r))>TOL[sh] for x,y in zip(g,r))
def one(k,sh,tries=15,extra=""):
    os.makedirs(f"cut/{k}",exist_ok=True); cols,rows,_,_=SH[sh]; f=cols*rows; fix=""; why=""; t=0; secs=[]
    while t<tries:
        t+=1
        (r,out)=gen(k,sh,extra+fix); secs.append(r[0])
        try:
            b=c.sheet_bytes(open(out,"rb").read(),sh)
            if edge_clip(b,f): why="clip"; continue
            if pose_bad(b,sh): why="pose"; continue
            open(f"cut/{k}/{sh}.webp","wb").write(b); return True,t,sum(secs)/len(secs),""
        except c.CutProblem as e: why=str(e)[:60]; fix=" "+e.fix
        except c.CutError as e: why=str(e)[:60]
    return False,t,sum(secs)/len(secs),why
if __name__=="__main__":
    for k in sys.argv[1].split(","):
        for sh in (sys.argv[2].split(",") if len(sys.argv)>2 else SH):
            r=one(k,sh); print(k,sh,r[0],r[1],round(r[2],1),r[3].encode("ascii","ignore")[:50],flush=True)
    print("DONE",flush=True)
