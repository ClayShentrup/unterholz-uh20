"""the whole hard-pick grid: every tone and feedback knob. grid2.py CLI_OWN OUT.json [k:v,v;..] [levels=8]   resumable; per setting the terminals with OWN=0 and, where a fall is over 0.3 dB at either output, OWN=4096 (own chain without memory);
REC through its response, measured at the setting's Presence (gang C tilts it). Knobs: volume drive master bass middle treble presence clip sag"""
import sys,re; from grid import *; from old041 import sound
C41=os.path.expandvars("$UH20_WORK/exp/null/cli_041")
PHON=[os.environ.get("PHON_PY","python3"),"-W","ignore",os.path.join(os.path.dirname(os.path.abspath(__file__)),"phonfast.py")]
I_=("first 20 ms","20-100 ms","held")
KN="volume drive master bass middle treble presence clip sag".split(); nm=lambda s:" ".join(f"{k} {s[k]:g}" for k in KN)
def stream_n(n):
    x,pos=stream()
    if n>=11: return x,pos
    o=[np.zeros(FS//2,"f4")]; q0=FS//2; q={}
    for k,P in pos.items():
        P=P[11-n:]; a,b=P[0][0]-240,P[-1][0]+P[-1][1]+int(.4*FS); q[k]=[(z-a+q0,L) for z,L in P]; o.append(x[a:b]); q0+=b-a
    return np.concatenate(o),q
def fl(y,pos,n): return [(d,k,w,l+3*(11-n),j+3*(11-n)) for d,k,w,l,j in falls(y,pos)]
def resp(cli,p,t):
    from scipy.signal import csd,welch
    g=(np.random.default_rng(1).standard_normal(FS*20)*.0005).astype("f4"); a,b=(ren(cli,g,dict(BASE,volume=3,drive=0,bass=5,treble=5,master=4,presence=p),m,t)[FS:] for m in (1,0)); f,P=welch(a,FS,nperseg=16384); return f,csd(a,b,FS,nperseg=16384)[1]/P
if __name__=="__main__":
    cli,out=sys.argv[1:3]; n=8; G=dict(volume=[10],drive=[10],master=[10],bass=[0,5,10],middle=[0,5,10],treble=[0,5,10],presence=[0,5,10],clip=[0],sag=[0])
    E={}
    for a in sys.argv[3:]:
        if re.fullmatch(r"[A-Z0-9]+=.*",a): E.update([a.split("=")]); continue
        if a.startswith("levels="): n=int(a[7:]); continue
        for q in a.split(";"): k,v=q.split(":"); assert k in G,k; G[k]=[float(z) for z in v.split(",")]
    x,pos=stream_n(n); D=json.load(open(out)) if os.path.exists(out) else {}; t=tempfile.mkdtemp(prefix="uh_grid2_"); Z={}
    try:
        for v in itertools.product(*(G[k] for k in KN)):
            s=dict(zip(KN,v)); K=nm(s)
            if "phon" in D.get(K,{}): continue      # phon at every setting (COMMON.md, 12-26: .7 phon holds also where the level falls under .3 dB)
            p=s["presence"]; Z.setdefault(p,None)
            if Z[p] is None: Z[p]=resp(cli,p,t)
            y=ren(cli,x,s,1,t,E); R={NM[m]:[r for r in fl(y if m else rec(y,Z[p]),pos,n)] for m in (1,0)}
            over={m:[r for r in q if r[0]<-.3] for m,q in R.items()}; D[K]=dict(worst={m:min(q) for m,q in R.items()},rows=[])
            if any(over.values()):
                y7=ren(cli,x,s,1,t,dict(E,OWN="4096")); O={NM[m]:{r[1:4]:r[0] for r in fl(y7 if m else rec(y7,Z[p]),pos,n)} for m in (1,0)}; D[K]["rows"]=[[m,*r,O[m][r[1:4]]] for m,q in over.items() for r in q]
            if True:
                def phon(wavs):
                    json.dump(pos,open(t+"/pos.json","w")); F=[]
                    for a_,(q_,m) in wavs.items(): F.append(f"{t}/{a_}.wav"); sf.write(F[-1],q_.astype("f4"),FS,subtype="FLOAT")
                    if os.path.exists(t+"/ph.json"): os.remove(t+"/ph.json")
                    q_=subprocess.run(PHON+[t+"/ph.json"]+F,env=dict(os.environ,POS=t+"/pos.json"),capture_output=True,text=True); assert q_.returncode==0,q_.stderr[-500:]
                    H=json.load(open(t+"/ph.json"))
                    return {m:sorted((v[i]-max(v[:i]),k.split("|")[1],I_[w],-36+3*(11-n)+3*i,k.split("|")[0]) for k,q in H[m].items() for w,v in enumerate(q) for i in range(1,len(v))) for m in H}
                Q=phon({NM[m]:(y if m else rec(y,Z[p]),m) for m in (1,0)}); D[K]["phon"]={m:q[0] for m,q in Q.items()}; D[K]["over7"]={m:[r for r in q if r[0]<-.7] for m,q in Q.items()}
                so,miss=sound(s); D[K]["v041"]=dict(panel=nm(so),miss=miss); V={(w_,m):ren(C41,x,z,m,t) for w_,z in (("sound",so),("digits",s)) for m in (1,0)}
                D[K]["v041"]["level"]={f"{w_} {NM[m]}":min(fl(q,pos,n)) for (w_,m),q in V.items()}
                N_={f"{w_} {NM[m]}":(q,m) for (w_,m),q in V.items() if D[K]["over7"][NM[m]]}
                if N_: q=phon(N_); D[K]["v041"]["phon"]={m:z[0] for m,z in q.items()}; D[K]["v041"]["same"]={m:[[*r,next(z[0] for z in q[m] if z[1:]==r[1:])] for r in D[K]["over7"][m.split()[1]]] for m in q}
            json.dump(D,open(out+".n","w")); os.replace(out+".n",out); W_=D[K]["rows"]; b=min((r[1]-r[6] for r in W_),default=0)
            print(f"{'over' if W_ else 'pass'} {K}: "+"; ".join(f"{m} {q[0]:+.2f} ({q[1]}, {q[2]}, {q[3]} dBFS)" for m,q in D[K]["worst"].items())+(f"; {len(W_)} over .3, {sum(r[1]-r[6]<-.15 for r in W_)} of them over .15 beyond the own chain, at most {b:+.2f}" if W_ else ""),flush=True)
            for m,q in D[K].get("phon",{}).items():
                o7=D[K]["over7"][m]; L_=f"     {'FAIL b' if o7 else 'pass b'} {m:9s} {q[0]:+.2f} phon ({q[1]}, {q[2]}, {q[3]} dBFS, {q[4]} dB SPL), {len(o7)} over .7"
                if o7: z=D[K]["v041"]["phon"]; wo=[w_ for w_ in ("sound","digits") if q[0]<z[f"{w_} {m}"][0]-.03]; L_+=f"; v0.4.1 same sound {z['sound '+m][0]:+.2f}, same digits {z['digits '+m][0]:+.2f}: "+("WORSE THAN THE RELEASE at the same "+" and ".join(wo) if wo else "no worse")
                print(L_,flush=True)
            if D[K].get("v041"): print(f"     v0.4.1's panel for the same sound: {D[K]['v041']['panel']}, off by {D[K]['v041']['miss']}",flush=True)
        print(f"DONE {out}: {len(D)} settings, {sum(bool(q['rows']) for q in D.values())} over .3 dB")
    finally: shutil.rmtree(t,ignore_errors=True)
