import cutting_repo as c, sheets, os, io, sys
from PIL import Image
for k in ("xianv","lishi","shusheng","miaonv"):
    os.makedirs(f"cut/{k}",exist_ok=True)
    for sh in sheets.SH:
        raw=open(f"t3/{k}/{sh}.png","rb").read()
        try:
            out=c.sheet_bytes(raw,sh); open(f"cut/{k}/{sh}.webp","wb").write(out); print(k,sh,"ok",Image.open(io.BytesIO(out)).size)
        except Exception as e: print(k,sh,"FAIL",type(e).__name__,str(e)[:200])
