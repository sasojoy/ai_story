import os,io,zipfile,numpy as np,cut_new as c
from PIL import Image
from scipy import ndimage as ni
N=["hero_run","hero_pickup","hero_lift","hero_slash","hero_meditate","hero_push"]
F={"hero_run":8,"hero_pickup":6,"hero_lift":3,"hero_slash":6,"hero_meditate":4,"hero_push":4}
BODY={"hero_run":155,"hero_pickup":161,"hero_lift":182,"hero_slash":174,"hero_meditate":177,"hero_push":153}
# 來源：數字＝cand 第幾列，"c"＝第一輪成品；(來源, 第幾格)
def s(*rows): return [(r,i) for i,r in enumerate(rows)]
P={("xianv","hero_slash"):s(1,1,1,1,1,0),("xianv","hero_lift"):[("c",0),("c",1),(0,1)],("xianv","hero_pickup"):s(1,1,2,2,1,1),
("lishi","hero_slash"):s(2,2,2,2,3,2),("lishi","hero_lift"):s(2,2,1),
("shusheng","hero_slash"):s(3,2,3,3,3,3),("shusheng","hero_lift"):s(1,1,0),
("miaonv","hero_slash"):s(0,1,0,1,1,0),("miaonv","hero_lift"):s(1,0,3),("miaonv","hero_push"):s(2,2,2,2)}
fail=[]
for k in "xianv lishi shusheng miaonv".split():
    os.makedirs(f"deliver/{k}",exist_ok=True); rows=[]
    for n in N:
        f=F[n]; o=Image.new("RGBA",(f*220,220),(0,0,0,0))
        if (k,n) in P:
            for i,(r,j) in enumerate(P[(k,n)]):
                src=Image.open(f"cut/{k}/{n}.webp" if r=="c" else f"cand/{k}/{n}_{r}.webp").convert("RGBA")
                o.paste(src.crop((j*220,0,(j+1)*220,220)),(i*220,0))
        else: o=Image.open(f"cut/{k}/{n}.webp").convert("RGBA")
        a=np.array(o); holes=0
        if k!="shusheng":
            w=(a[...,:3].min(axis=2)>=238)&(a[...,3]>0); lab,m=ni.label(w)
            for i in range(1,m+1):
                t=lab==i
                if t.sum()>=30: a[t,3]=0; holes+=1
        o=Image.fromarray(a); bad,_=c.sheet_problems(o,f,n)
        al=a[...,3]>32; hs=[];feet=[]
        for i in range(f):
            y=np.nonzero(al[:,i*220:(i+1)*220].max(1))[0]; hs.append(int(y.max()-y.min()+1)); feet.append(int(y.max()))
        buf=io.BytesIO(); o.save(buf,"WEBP",quality=82,method=6); open(f"deliver/{k}/{n}.webp","wb").write(buf.getvalue())
        print(k,n,o.size,"tall",max(hs),"/",BODY[n],"feet",min(feet),max(feet),"holes",holes,"bad",bad)
        if bad or o.size!=(f*220,220): fail.append((k,n))
        rows.append(o)
    v=Image.new("RGB",(1760,1320),(238,232,220))
    for i,o in enumerate(rows): v.paste(o,(0,i*220),o)
    v.save(f"deliver/_{k}.jpg",quality=88)
    fr=[]
    for o in rows:
        for i in range(o.width//220):
            bg=Image.new("RGB",(220,220),(238,232,220)); ce=o.crop((i*220,0,(i+1)*220,220)); bg.paste(ce,(0,0),ce); fr.append(bg)
    fr[0].save(f"deliver/{k}_走一趟預覽.gif",save_all=True,append_images=fr[1:],duration=180,loop=0)
print("FAIL",fail)
z=zipfile.ZipFile("../四種人物-走一趟六張.zip","w")
for k in "xianv lishi shusheng miaonv".split():
    for n in N: z.write(f"deliver/{k}/{n}.webp",f"{k}/{n}.webp")
    z.write(f"deliver/{k}_走一趟預覽.gif",f"{k}_走一趟預覽.gif")
z.close(); print(os.path.getsize(z.filename)/1e6,"MB")
