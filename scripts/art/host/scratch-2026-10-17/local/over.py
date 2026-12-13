from PIL import Image
import sheets,os
order=list(sheets.SH)
for k in ("xianv","lishi","shusheng","miaonv"):
    rows=[]
    for sh in order:
        p=f"cut/{k}/{sh}.webp"
        if not os.path.exists(p): continue
        im=Image.open(p).convert("RGBA"); bg=Image.new("RGB",im.size,(238,232,220)); bg.paste(im,(0,0),im); rows.append(bg)
    o=Image.new("RGB",(1320,sum(r.height for r in rows)),"white"); y=0
    for r in rows: o.paste(r,(0,y)); y+=r.height
    o.save(f"cut/_{k}.jpg",quality=88); print(k,len(rows))
