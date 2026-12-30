import av,sys,os
from PIL import Image,ImageDraw
D="C:/Users/User/promo-render/v14b"; Z=D+"/zj_ext/out"; os.makedirs(Z,exist_ok=True)
CUT=int(sys.argv[1]); seeds=sys.argv[2:]
def frames(p): return [f.to_image() for f in av.open(p).decode(video=0)]
def write(fr,p):
    o=av.open(p,"w"); v=o.add_stream("libx264",rate=24); v.width,v.height=fr[0].size; v.pix_fmt="yuv420p"; v.options={"crf":"18","movflags":"+faststart"}
    for im in fr: o.mux(v.encode(av.VideoFrame.from_image(im.convert("RGB"))))
    o.mux(v.encode()); o.close()
alt=frames(D+"/clips/altar_s21_r12.mp4")
for s in seeds:
    e=frames(f"{D}/clips/zjext_s{s}_r12.mp4"); print(s,len(e),e[0].size)
    ext=e[:CUT+1]; write(ext,f"{Z}/zhangjiao_ext_s{s}.mp4")
    full=alt[6:50]+ext; write(full,f"{Z}/zhangjiao_full_s{s}.mp4")   # 祭壇鏡頭原本那段 + 延續
    pick=[0,30,60,CUT]; sh=Image.new("RGB",(4*360,640),"white"); d=ImageDraw.Draw(sh)
    for k,i in enumerate(pick): sh.paste(ext[i].resize((360,640)),(k*360,0)); d.text((k*360+6,6),f"{i/24:.2f}s",fill="red")
    sh.save(f"{Z}/zhangjiao_ext_s{s}_4f.jpg",quality=88)
    dn=Image.new("RGB",(10*144,2*256))
    for k in range(20): i=round(k*(len(e)-1)/19); dn.paste(e[i].resize((144,256)),(k%10*144,k//10*256)); ImageDraw.Draw(dn).text((k%10*144+3,k//10*256+3),str(i),fill="red")
    dn.save(f"{Z}/all_s{s}.jpg",quality=85)
    print(s,"ext",len(ext)/24,"full",len(full)/24)
