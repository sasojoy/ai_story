import sys; sys.path.insert(0,"C:/Users/User/promo-render/v14b")
from vid import *
import refine as R
Z=D+"/zj_ext"; os.makedirs(Z,exist_ok=True)
st=Z+"/start_f50.png"
if not os.path.exists(st):
    fr=[f.to_image() for f in av.open(D+"/clips/altar_s21_r12.mp4").decode(video=0)]
    print("r12",len(fr),fr[0].size); fr[50].save(st)
P=("Static locked-off camera, no camera movement, the frame stays level. The man in the yellow robe stands firmly on top of the altar, "
   "both feet planted, body upright and steady. He completes one solemn proclamation: he slowly sweeps his open left arm up and raises it high "
   "toward the sky above his head, and lifts the staff high in his right hand, chest out, head raised, proclaiming to the heavens. "
   "His long wide sleeves and yellow robe and his beard billow in the hot wind. Behind him the huge flames roar and thick black smoke churns upward, sparks fly. "
   "His face is stern, fierce and commanding, never smiling.")
seeds=[int(s) for s in sys.argv[1:]] or [71,72,73]
for s in seeds:
    out=render("zjext",P,st,seed=s,length=113)
