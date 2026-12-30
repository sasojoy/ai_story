import av,os,sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from scipy import ndimage as nd
D=os.path.dirname(os.path.abspath(__file__)); W,H,F=720,1280,24
def clip(n,a,b,z=None):
    fr=[f.to_image() for f in av.open(f"{D}/clips/{n}_r12.mp4").decode(video=0)][a:b]; o=[]
    for i,im in enumerate(fr):
        s=max(W/im.width,H/im.height); q=z(i/(len(fr)-1)) if z else 1
        w,h=W/s/q,H/s/q; cx,cy=im.width/2,im.height/2
        o.append(np.asarray(im.resize((W,H),Image.LANCZOS,box=(cx-w/2,cy-h/2,cx+w/2,cy+h/2))).astype(np.float32))
    return o
rng=np.random.default_rng(7)
def noise(sig,sh=(H//4,W//4)):
    n=nd.gaussian_filter(rng.standard_normal(sh),sig,mode="wrap"); return (n-n.min())/np.ptp(n)
def up(m): return np.asarray(Image.fromarray(m.astype(np.float32)).resize((W,H),Image.BICUBIC))
def rank(m): r=np.empty(m.size); r[np.argsort(m,axis=None)]=np.linspace(0,1,m.size); return r.reshape(m.shape).astype(np.float32)
yy,xx=np.mgrid[:H,:W]; X,Y=xx/W,yy/H
cloud=up(noise(14)*.6+noise(6)*.28+noise(2.5)*.12)
smoke=rank(-1.0*Y-.35*abs(X-.5)+.95*cloud)                    # rolls up from the ground and the sides
burst=rank(-1.0*Y+.35*np.hypot(X-.5,Y-.8)+.8*cloud)          # dirt thrown up by the hooves
st=nd.rotate(nd.gaussian_filter(rng.standard_normal((560,560)),(1.1,95)),12,reshape=False,mode="wrap")[120:440,190:370]
st=(st-st.min())/np.ptp(st); brush=rank(1.0*X+.22*Y+.2*up(st))  # follows the blade, left to right
im=Image.open(D+"/ff/occ_smoke.png").convert("RGB"); w,h=im.size
ink=np.asarray(im.crop((int(w*.40),int(h*.12),int(w*.85),int(h*.12+w*.45*H/W))).resize((W,H),Image.LANCZOS)).astype(np.float32); ink=ink.mean(2,keepdims=True)*np.float32([.62,.58,.55])
stroke=(26+34*up(st)[...,None])*np.float32([1,.95,.92])
def trans(A,B,n,field,tex,gap,soft=.10):
    """n frames: ink covers A, then lets go of B; both shots keep moving underneath"""
    o=[]
    for i in range(n):
        p=(i+1)/(n+1)*(1+soft+gap); ma=np.clip((p-field)/soft,0,1)[...,None]; mb=np.clip((p-gap-field)/soft,0,1)[...,None]
        a=A[len(A)-n+i]; o.append((a*(1-ma)+tex*ma)*(1-mb)+B[i]*mb)
    return A[:-n]+o+B[n:]
def seam(A,B,mix=0,N=10):
    d=B[0].mean((0,1))-A[-1].mean((0,1)); print("seam",d.round(1),round(float(np.abs(B[0]-A[-1]).mean()),1))
    for i in range(min(N,len(A),len(B))): k=.5*(1-i/N); A[-1-i]=A[-1-i]+d*k; B[i]=B[i]-d*k
    if mix: return A[:-mix]+[A[len(A)-mix+k]*(1-(k+1)/(mix+1))+B[k]*(k+1)/(mix+1) for k in range(mix)]+B[mix:]
    return A+B[1:]
night=seam(clip("camp2_s31",3,81),clip("altar_s21",6,75,lambda t:1+.0*t),mix=6)
n0=len(night)
for i in range(16):                                            # lunge into the fire while the smoke rises
    q=1+.7*((i+1)/16)**2; a=Image.fromarray(night[n0-16+i].clip(0,255).astype("uint8")); ww,hh=W/q,H/q
    night[n0-16+i]=np.asarray(a.resize((W,H),Image.BICUBIC,box=((W-ww)/2,(H-hh)*.42,(W+ww)/2,(H-hh)*.42+hh))).astype(np.float32)
c=clip("c1b_s61",7,33)
A=trans(night,c,18,smoke,ink,.8); t1=n0-18
A=seam(A,clip("ride2_s31",32,75)); A=seam(A,clip("b2_s51",0,49)); A=seam(A,clip("leap_s21",18,72)); 
t2=len(A)-13; A=trans(A,clip("caocao3_s11",3,40),13,burst,ink,.55)
t3=len(A)-11; A=trans(A,clip("toast_s21",0,48),11,brush,stroke,.45)
for i in range(8): A[i]=A[i]*(i/8)+10*(1-i/8)
L=Image.fromarray(A[-1].clip(0,255).astype("uint8")); f=ImageFont.truetype("C:/Windows/Fonts/kaiu.ttf",158)
m=Image.new("L",(W,H),0); ImageDraw.Draw(m).text((W//2,H//2-40),"天下大勢",font=f,fill=255,anchor="mm"); m=np.asarray(m)/255.
t4=len(A); edge=rank(1.0*X+.12*up(st))
for i in range(66):
    e=min(1,i/20); e=e*e*(3-2*e); q=1+.0016*i; ww,hh=W/q,H/q
    b=np.asarray(L.resize((W,H),Image.BICUBIC,box=((W-ww)/2,(H-hh)/2,(W+ww)/2,(H+hh)/2)).filter(ImageFilter.GaussianBlur(9*e))).astype(np.float32)*(1-.72*e)
    a=(m*np.clip(((i-9)/20*1.1-edge)/.1,0,1))[...,None]; A.append(b*(1-a)+np.float32([244,236,218])*a)
O=D+"/sample_v3.mp4"; o=av.open(O,"w"); v=o.add_stream("libx264",rate=F); v.width,v.height,v.pix_fmt=W,H,"yuv420p"; v.options={"crf":"18","preset":"medium","movflags":"+faststart"}
for q in A: o.mux(v.encode(av.VideoFrame.from_ndarray(q.clip(0,255).round().astype("uint8"),format="rgb24")))
o.mux(v.encode()); o.close(); print("total",len(A)/F,os.path.getsize(O),[round(t/F,2) for t in(t1,t2,t3,t4)])
d=[float(np.abs(a[::4,::4]-b[::4,::4]).mean()) for a,b in zip(A,A[1:])]
print("median",round(float(np.median(d)),1),"jumps",sorted(((round(z,1),round((i+1)/F,2)) for i,z in enumerate(d)),reverse=True)[:14])
s=Image.new("RGB",(12*150,4*267))
for r,t in enumerate((t1,t2,t3,t4)):
    for i in range(12): s.paste(Image.fromarray(A[min(len(A)-1,t-1+round(i*(15 if r<3 else 40)/11))].clip(0,255).astype("uint8")).resize((149,266)),(i*150,r*267))
s.save(D+"/j3.jpg",quality=88)
s=Image.new("RGB",(12*150,4*267))
for i in range(48): s.paste(Image.fromarray(A[round(i*(len(A)-1)/47)].clip(0,255).astype("uint8")).resize((149,266)),(i%12*150,i//12*267))
s.save(D+"/v3_sheet.jpg",quality=88)
