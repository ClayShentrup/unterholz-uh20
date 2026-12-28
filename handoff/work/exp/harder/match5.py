"""part b) against v0.4.1 at the same SOUND (COMMON.md 305): for every row of the grid files that fails b), v0.4.1's panel for that sound, then the new amp's Master moved until the loudest softer pick of the worst reading is as loud as in v0.4.1 (.05 LU, K-weighted, that reading's window), then both falls.  match5.py CLI OUT.json g4_*.json ; resumable
If the new amp can't get that loud at Master 10, v0.4.1's Master comes down instead (the highest level both reach)."""
import sys; from grid4 import *; from scipy.signal import lfilter
WT=dict((nm,(a,b)) for nm,a,b in W)
def kw(y):      # ITU-R BS.1770 at 48 kHz
    y=lfilter([1.53512485958697,-2.69169618940638,1.19839281085285],[1,-1.69065929318241,.73248077421585],y); return lfilter([1.,-2.,1.],[1,-1.99004745483398,.99007225036621],y)
def phon(q_,m,pos,t,n):
    json.dump(pos,open(t+"/pos.json","w")); f=f"{t}/{NM[m]}.wav"; sf.write(f,q_.astype("f4"),FS,subtype="FLOAT")
    if os.path.exists(t+"/ph.json"): os.remove(t+"/ph.json")
    p=subprocess.run(PHON+[t+"/ph.json",f],env=dict(os.environ,POS=t+"/pos.json"),capture_output=True,text=True); assert p.returncode==0,p.stderr[-500:]
    return sorted((v[i]-max(v[:i]),k.split("|")[1],I_[w],-36+3*(11-n)+3*i,int(np.argmax(v[:i])),k.split("|")[0]) for k,q in json.load(open(t+"/ph.json"))[NM[m]].items() for w,v in enumerate(q) for i in range(1,len(v)))
if __name__=="__main__":
    cli,out=sys.argv[1:3]; n=8; x,pos=stream_n(n); D=json.load(open(out)) if os.path.exists(out) else {}; t=tempfile.mkdtemp(prefix="uh_match_")
    par=lambda K:dict(zip(K.split()[::2],map(float,K.split()[1::2])))
    try:
        for f in sys.argv[3:]:
            for K,d in json.load(open(f)).items():
                for m in (1,0):
                    N=NM[m]; key=f"{K} {N}"
                    if not d.get("over7",{}).get(N) or key in D: continue
                    s=par(K); o=par(d["v041"]["panel"]); r=phon(ren(cli,x,s,m,t),m,pos,t,n)[0]; k,w,i0=r[1],r[2],r[4]; a,b=WT[w]; P=[pos[k][i0]]
                    lu=lambda c,z:lev(kw(ren(c,x,z,m,t)),P,a,b)[0]
                    aim=lu(C41,o); top=lu(cli,dict(s,master=10)); note=""
                    def solve(c,z,aim):
                        lo,hi=0.,10.
                        for _ in range(12):
                            q=(lo+hi)/2; e=lu(c,dict(z,master=q))-aim
                            if abs(e)<=.04: break
                            lo,hi=(lo,q) if e>0 else (q,hi)
                        return round(q,3),e
                    if top>=aim-.04: q,e=(10.,top-aim) if abs(top-aim)<=.04 else solve(cli,s,aim); s1,o1=dict(s,master=q),o
                    else: q,e=solve(C41,o,top); s1,o1=dict(s,master=10.),dict(o,master=q); note="v0.4.1 brought down to the new amp's most"
                    A_=phon(ren(cli,x,s1,m,t),m,pos,t,n)[0]; B_=phon(ren(C41,x,o1,m,t),m,pos,t,n)[0]
                    D[key]=dict(master=s1["master"],old=nm(o1),lu=e,new=A_,v041=B_,before=r,digits=d["v041"]["phon"].get("digits "+N,[None])[0],note=note); json.dump(D,open(out+".n","w")); os.replace(out+".n",out)
                    print(f"{'WORSE   ' if A_[0]<B_[0]-.03 and A_[0]<-.7 else 'no worse'} {key}: as set {r[0]:+.2f}; at Master {s1['master']:g}, as loud as v0.4.1 ({e:+.2f} LU): {A_[0]:+.2f} phon ({A_[1]}, {A_[2]}, {A_[3]} dBFS) against {B_[0]:+.2f} ({B_[1]}, {B_[2]}, {B_[3]}) at v0.4.1's {nm(o1)}; same digits {D[key]['digits'] if D[key]['digits'] is None else round(D[key]['digits'],2)}{'; '+note if note else ''}{'; panel off by '+str(d['v041']['miss']) if d['v041']['miss'] else ''}",flush=True)
        print(f"DONE {out}: {len(D)} rows, {sum(v['new'][0]<v['v041'][0]-.03 and v['new'][0]<-.7 for v in D.values())} worse than v0.4.1 at matched loudness")
    finally: shutil.rmtree(t,ignore_errors=True)
