import cutting_repo as c, sheets, numpy as np, os, io, shutil, zipfile
from PIL import Image
from scipy import ndimage as ni
from chars import C
os.makedirs("deliver",exist_ok=True); bad=[]; removed={}
for k in C:
    os.makedirs(f"deliver/{k}",exist_ok=True)
    shutil.copy(f"t2/{k}_b.png",f"deliver/{k}/design.png")
    frames=[]
    for sh,(w,h,f) in sheets.SH.items():
        im=Image.open(f"cut/{k}/{sh}.webp").convert("RGBA"); a=np.array(im)
        if k!="shusheng":  # white robe keeps its whites
            white=(a[...,:3].min(axis=2)>=238)&(a[...,3]>0)
            lab,m=ni.label(white); n=0
            for i in range(1,m+1):
                r=lab==i
                if r.sum()>=30: a[r,3]=0; n+=1
            removed[k]=removed.get(k,0)+n
        im=Image.fromarray(a); p,_=c.sheet_problems(im,f,sh)
        if p: bad.append((k,sh))
        im.save(f"deliver/{k}/{sh}.webp",lossless=True)
        for i in range(f):
            bg=Image.new("RGB",(220,220),(238,232,220)); fr=im.crop((i*220,0,(i+1)*220,220)); bg.paste(fr,(0,0),fr); frames.append(bg)
    frames[0].save(f"deliver/{k}_動作預覽.gif",save_all=True,append_images=frames[1:],duration=180,loop=0)
print("recheck fails",bad,"holes",removed)
ims=[]
for k in C:
    ims.append(Image.open(f"deliver/{k}/hero_atk_slash.webp"))
o=Image.new("RGB",(1320,880),(238,232,220))
for i,im in enumerate(ims): o.paste(im,(0,i*220),im)
o.save("deliver/_揮砍對照.jpg",quality=90)
p="../四種人物-本機klein.zip"
with zipfile.ZipFile(p,"w") as z:
    for k in C:
        for f in os.listdir(f"deliver/{k}"): z.write(f"deliver/{k}/{f}",f"{k}/{f}")
        z.write(f"deliver/{k}_動作預覽.gif",f"{k}_動作預覽.gif")
print(os.path.getsize(p)/1e6,"MB")
