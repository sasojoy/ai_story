import sys,os
from PIL import Image
for k in sys.argv[1:]:
    o=Image.new("RGB",(1760,1320),(238,232,220))
    for i,n in enumerate("hero_run hero_pickup hero_lift hero_slash hero_meditate hero_push".split()):
        p=f"cut/{k}/{n}.webp"
        if os.path.exists(p):
            im=Image.open(p).convert("RGBA");o.paste(im,(0,i*220),im)
    o.save(f"cut/_{k}.jpg",quality=88)
