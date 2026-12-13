import sheets
FALL=" In the last two frames the character lies on the back with nothing beside the head: no hat, no helmet, no object on the ground."
for k in ("xianv","lishi","shusheng","miaonv"):
    print(k,"fall",sheets.gen(k,"hero_bare_fall",extra=FALL),flush=True)
    if k!="xianv":
        for sh in sheets.SH:
            if sh!="hero_bare_fall": print(k,sh,sheets.gen(k,sh),flush=True)
