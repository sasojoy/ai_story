import sys; sys.path.insert(0,"C:/Users/User/promo-render/v14b")
from refine import *
P="Static camera. The man in the yellow robe stands firmly on the altar and raises his arm high toward the sky, proclaiming, sleeves and robe billowing in the hot wind, flames roaring and black smoke churning behind him. Stern commanding face, never smiling."
for s in sys.argv[1:]: refine(f"zjext_s{s}",P,steps=12)
post("/free",{"unload_models":True,"free_memory":True})
