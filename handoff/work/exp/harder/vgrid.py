"""HARDER IS NEVER QUIETER, part b), in volts at the jack (vpicks.py: 16 real + 12 synthetic picks, -12 to +12 dB, both polarities), terminals and REC, 80 and 100 dB SPL, limit .7 phon.
vgrid.py OUT.json 'name|CLI|ENV=x ENV=y;..' ROWS   ROWS: a file of 'knob v knob v ..' lines, or such lines with / between them. One render a polarity (REC is the terminals through the cab simulator, linear). Resumable."""
import sys; A=sys.argv[:]; from match5 import *; import vpicks
C041=C41; x,pos,V=vpicks.bank(); t=tempfile.mkdtemp(prefix="uh_vg_"); out=A[1]; R=json.load(open(out)) if os.path.exists(out) else {}; Z={}
rows=[l.strip() for l in (open(A[3]).read().split("\n") if os.path.exists(A[3]) else A[3].split("/")) if l.strip()]; json.dump({k:[[int(q),int(L)] for q,L in P] for k,P in pos.items()},open(t+"/pos.json","w"))
try:
    for v in A[2].split(";"):
        n,c,e=v.split("|"); c=C041 if c=="041" else "./"+c; e=dict(q.split("=") for q in e.split()); over=0; W=9.
        for K in rows:
            k=f"{n} | {K}"
            if k not in R:
                s=dict({z:0. for z in KN},**dict(BASE,**dict(zip(K.split()[::2],map(float,K.split()[1::2]))))); F=[]
                if c not in Z: Z[c]=response(c,t)
                for sg,sn in ((1,"as is"),(-1,"turned")):
                    y=ren(c,sg*x,s,1,t,e)
                    for m,z in ((1,y),(0,rec(y,Z[c]))): F.append(f"{t}/{sn}_{m}.wav"); sf.write(F[-1],z.astype("f4"),FS,subtype="FLOAT")
                import time; T0=time.time()
                if os.path.exists(t+"/ph.json"): os.remove(t+"/ph.json")
                p=subprocess.run(PHON+[t+"/ph.json"]+F,env=dict(os.environ,POS=t+"/pos.json"),capture_output=True,text=True); assert p.returncode==0,p.stderr[-500:]; J=json.load(open(t+"/ph.json")); print(f"(loudness {time.time()-T0:.0f} s)",file=sys.stderr,flush=True); r=[]
                for f,H in J.items():
                    for h,q in H.items():
                        spl,pk=h.split("|")
                        for w,u in enumerate(q): r+=[(round(u[i]-max(u[:i]),3),f.split("_")[0],NM[int(f[-1])],spl,pk,I_[w],round(V[pk][i],2),round(V[pk][int(np.argmax(u[:i]))],2)) for i in range(1,len(u))]
                r.sort(); R[k]=dict(worst={sn:next(z for z in r if z[1]==sn) for sn in ("as is","turned")},over=[z for z in r if z[0]<-.7],real=[z for z in r if z[4] in list(V)[:16]][0]); json.dump(R,open(out+".n","w")); os.replace(out+".n",out)
            d=R[k]; b=min(z[0] for z in d["worst"].values()); W=min(W,b); over+=b<-.7
            print(f"{'FAIL' if b<-.7 else 'pass'} {k}: "+"; ".join(f"{sn} {z[0]:+.2f} ({z[2]}, {z[4]}, {z[5]}, {z[6]:.2f} V against {z[7]:.2f})" for sn,z in d["worst"].items())+f"; {len(d['over'])} readings over .7"+(f", from {min(z[6] for z in d['over']):.2f} V" if d["over"] else ""),flush=True)
        print(f"= {n}: worst {W:+.2f}, {over} of {len(rows)} settings over .7",flush=True)
finally: shutil.rmtree(t)
print("DONE")
