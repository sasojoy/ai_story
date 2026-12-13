import cutting_repo as c, sheets, os, shutil, json
os.makedirs("cut",exist_ok=True)
res={}
for k in ("xianv","lishi","shusheng","miaonv"):
    os.makedirs(f"cut/{k}",exist_ok=True)
    for sh in sheets.SH:
        path=f"t3/{k}/{sh}.png"; tries=0; fix=""; passed=False; bad=None
        while True:
            try:
                open(f"cut/{k}/{sh}.webp","wb").write(c.sheet_bytes(open(path,"rb").read(),sh)); passed=True; break
            except c.CutProblem as e:
                bad=e.args[0]; fix=" "+str(e.args[1]) if len(e.args)>1 else ""
            except c.CutError as e:
                bad=str(e)
            if tries>=10: break
            tries+=1
            x=fix+(" In the last two frames the character lies on the back with nothing beside the head: no hat, no object on the ground." if sh=="hero_bare_fall" else "")
            sheets.gen(k,sh,suffix="_try",extra=x); shutil.move(f"t3/{k}/{sh}_try.png",path)
        res[f"{k}/{sh}"]=(passed,tries); print(k,sh,passed,tries,flush=True)
json.dump(res,open("cut/result.json","w"))
print("FAILED",[a for a,b in res.items() if not b[0]],flush=True)
