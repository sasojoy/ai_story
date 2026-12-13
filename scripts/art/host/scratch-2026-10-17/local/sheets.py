import comfy,sys,os
from chars import C,STYLE
SH={"hero_bare_idle":(2048,512,4),"hero_bare_hit":(1536,512,3),"hero_bare_kneel":(2048,512,4),"hero_bare_dodge":(2048,512,4),"hero_bare_block":(2048,512,4),"hero_bare_fall":(1248,832,6),"hero_atk_slash":(1248,832,6),"hero_atk_pole":(1248,832,6),"hero_atk_fist":(1248,832,6),"hero_atk_shoot":(1248,832,6)}
def gen(k,sh,suffix="",extra=""):
    n,d=C[k]; w,h,f=SH[sh]
    p=f"""{STYLE} Image 1 is an animation sprite sheet with {f} frames. Image 2 shows a character: {d}. Redraw image 1 with the exact same layout, the same number of frames, every frame in exactly the same position and exactly the same body pose, arm position and leg position as image 1, each frame a different pose, but replace the boy with the character from image 2: same face, hair, clothes and colours as image 2. No straw hat, no scarf from image 1. Same character size in every frame. Hands are empty, no weapon. Pure white background, no ground line, no shadow, no text.{extra}"""
    src=f"../sprites/final4/{sh}.png"
    if not os.path.exists(src): src=f"../block/{sh}.png"
    return comfy.klein(p,[src,f"t2/{k}_b.png"],f"t3/{k}/{sh}{suffix}.png",w=w,h=h)
if __name__=="__main__":
    for k in sys.argv[1:]:
        for sh in SH: print(k,sh,gen(k,sh),flush=True)
