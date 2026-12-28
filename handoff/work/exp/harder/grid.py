"""HARDER IS NEVER QUIETER on UH-20 (COMMON.md 224, 292): the 12 real picks of the family's stream (picks.wav: NOT in this pack, private; stream() needs it, vgrid.py and touch*.py don't), -36 to -6 dBFS in 3 dB steps, levels in 0-20 ms, 20-100 ms and held against the loudest softer pick.
grid.py CLI TAG [k:v,v;k:v] [KEEP=dir]   Bass/Treble 0/5/10 x Volume, Drive 5/10 x Master 5/7.5/10, both outputs (1 = AMP = the terminals, 0 = REC); Clip and Sag 0, Middle/Presence 5
alone.py's question here as grid.py CLI TAG alone k=v ..: each pick in a fresh engine against the run's order"""
import sys,os,json,itertools,subprocess,tempfile,shutil,hashlib,numpy as np,soundfile as sf
FS=48000; S=os.environ.get("PICKS","picks"); W=(("first 20 ms",0,.02),("20-100 ms",.02,.1),("held",.1,9)); NM={1:"terminals",0:"REC"}; db=lambda v:20*np.log10(max(v,1e-12)); BASE=dict(clip=0,sag=0,middle=5,presence=5)
def stream():
    p0=json.load(open(S+".json")); x,_=sf.read(S+".wav",dtype="float32"); pos={}; o=[np.zeros(FS//2,"f4")]; n=FS//2
    for k,P in p0.items():
        if k.split()[0] not in ("puzzle","red","shape"): continue
        a,b=P[0][0]-240,P[-1][0]+P[-1][1]+int(.4*FS); pos[k]=[(q-a+n,L) for q,L in P]; o.append(x[a:b]); n+=b-a
    return np.concatenate(o),pos
def ren(cli,x,s,m,t,env={}):
    x.astype("<f4").tofile(t+"/i"); p=subprocess.run([cli,t+"/i",t+"/o",str(FS)]+[f"{k}={v:g}" for k,v in s.items()]+[f"output={m}"],capture_output=True,text=True,env=dict(os.environ,**env)); assert p.returncode==0,p.stderr[-300:]; return np.fromfile(t+"/o","<f4").astype(float)
lev=lambda y,P,a,b:[db(np.sqrt(np.mean(y[q+int(a*FS):q+min(L,int(b*FS))]**2))) for q,L in P]
def falls(y,pos): return [(v[i]-max(v[:i]),k,nm,-36+3*i,-36+3*int(np.argmax(v[:i]))) for k,P in pos.items() for nm,a,b in W for v in [lev(y,P,a,b)] for i in range(1,len(v))]
def response(cli,t):   # REC from the terminals: the cab simulator is linear (0.2 mV noise, Drive 0)
    from scipy.signal import csd,welch
    g=(np.random.default_rng(1).standard_normal(FS*20)*.0005).astype("f4"); a,b=(ren(cli,g,dict(BASE,volume=3,drive=0,bass=5,treble=5,master=4),m,t)[FS:] for m in (1,0)); f,p=welch(a,FS,nperseg=16384); return f,csd(a,b,FS,nperseg=16384)[1]/p
def rec(y,Z):
    n=len(y)+FS; fr=np.fft.rfftfreq(n,1/FS); return np.fft.irfft(np.fft.rfft(y,n)*(np.interp(fr,Z[0],Z[1].real)+1j*np.interp(fr,Z[0],Z[1].imag)),n)[:len(y)]
if __name__=="__main__":
    cli,tag=sys.argv[1:3]; x,pos=stream(); t=tempfile.mkdtemp(prefix="uh_harder_"); print(f"engine {hashlib.sha256(open(cli,'rb').read()).hexdigest()[:12]} {tag}: {len(pos)} picks, {len(x)/FS:.0f} s",flush=True)
    try:
        if len(sys.argv)>3 and sys.argv[3]=="alone":
            s=dict(BASE,**{k:float(v) for k,v in (a.split("=") for a in sys.argv[4:])}); D=0; w=[0,0]
            for m in (1,0):
                y=ren(cli,x,s,m,t)
                for k,P in pos.items():
                    o=np.array([lev(y,P,a,b) for _,a,b in W]); z=[ren(cli,np.r_[np.zeros(FS//2,"f4"),x[q-240:q+L+2400]],s,m,t) for q,L in P]; al=np.array([[lev(y1,[(FS//2+240,L)],a,b)[0] for y1,(q,L) in zip(z,P)] for _,a,b in W])
                    d=abs(o-al).max(); f=lambda v:min(v[j,i]-v[j,:i].max() for j in range(3) for i in range(1,v.shape[1])); D=max(D,d); w=[min(w[0],f(o)),min(w[1],f(al))]; print(f"  {NM[m]} {k}: in order against alone at most {d:.3f} dB; worst fall in order {f(o):+.2f}, alone {f(al):+.2f}",flush=True)
            print(f"ALONE {tag} {s}: at most {D:.3f} dB; worst fall {w[0]:+.2f} in order, {w[1]:+.2f} alone"); sys.exit()
        G=dict(volume=[5,10],drive=[5,10],bass=[0,5,10],treble=[0,5,10],master=[5,7.5,10]); keep=None
        for a in sys.argv[3:]:
            if a.startswith("KEEP="): keep=a[5:]; os.makedirs(keep,exist_ok=True); json.dump(pos,open(keep+"/pos.json","w")); continue
            for q in a.split(";"): k,v=q.split(":"); G[k]=[float(z) for z in v.split(",")]
        A=[]; F=0; Z=response(cli,t); s=dict(BASE,volume=10,drive=10,bass=10,treble=0,master=7.5); a,b=(falls(q,pos) for q in (rec(ren(cli,x,s,1,t),Z),ren(cli,x,s,0,t))); print(f"REC computed from the terminals against REC rendered, V10 D10 B10 T0 M7.5: the falls differ by at most {max(abs(p[0]-q[0]) for p,q in zip(a,b)):.3f} dB",flush=True)
        for v in itertools.product(*G.values()):
            s=dict(BASE,**dict(zip(G,v)))
            y1=ren(cli,x,s,1,t)
            for m in (1,0):
                y=y1 if m else rec(y1,Z); f=falls(y,pos); o=[q for q in f if q[0]<-.3]; w=min(f); F+=bool(o); A.append((w,s,m)); nm=f"{tag}_{NM[m]}_"+"_".join(f"{k[0]}{s[k]:g}" for k in G)
                print(f"  {'over' if o else 'pass'} {NM[m]:9s} "+" ".join(f"{k} {s[k]:g}" for k in G)+f": worst {w[0]:+.2f} dB ({w[1]}, {w[2]}, {w[3]} against {w[4]} dBFS), {len(o)} of {len(f)} readings over",flush=True)
                if keep and o: sf.write(f"{keep}/{nm}.wav",y.astype("f4"),FS,subtype="FLOAT")
        w=min(A,key=lambda q:q[0][0]); print(f"SUMMARY {tag}: {F} of {len(A)} renders with a fall over 0.3 dB; worst {w[0]} at {w[1]} {NM[w[2]]}",flush=True)
    finally: shutil.rmtree(t,ignore_errors=True)
