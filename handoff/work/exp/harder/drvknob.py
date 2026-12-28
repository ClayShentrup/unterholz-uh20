"""Drive's knob with a changed Drive stage: played distortion and loudness at Drive 1..10 on the four recordings: drvknob.py 'name|ENV=x ..;..' [drives]"""
import sys; A=sys.argv[:]; from match5 import *
src=open("topcost.py").read().split("cli=sys.argv[1]")[0]; src="\n".join(l for l in src.split("\n") if not l.startswith("import sys; from match5")); from scipy.signal import stft; from scipy.ndimage import uniform_filter1d; import pyloudnorm as pl; exec(src)
t=tempfile.mkdtemp(prefix="uh_dk_"); M=pl.Meter(48000); X={k:sf.read(f"refs/{k}.wav",dtype="float32")[0] for k in PART}; DR=[float(v) for v in (A[2] if len(A)>2 else "1 2 3 4 5 6 7 8 9 10").split()]; REF={}
try:
    for v in A[1].split(";"):
        n,e=v.split("|"); e=dict(q.split("=") for q in e.split()); print(f"{n}: Drive | distortion {' / '.join(X)} | loudness, LU against today's at the same knob",flush=True); prev=None
        for d in DR:
            s=dict({k:0. for k in KN},**dict(BASE,drive=d,volume=5,treble=4.4,middle=8.2,bass=5.1,master=7.8)); Y={k:ren("./cli_hw",a,s,1,t,e) for k,a in X.items()}; D=[pd(a,Y[k]) for k,a in X.items()]; L=[M.integrated_loudness(Y[k]) for k in X]
            if d not in REF: REF[d]=(D,L)
            print(f"  {d:4g} | "+" / ".join(f"{q:5.1f}" for q in D)+" | "+" / ".join(f"{q-r:+5.1f}" for q,r in zip(D,REF[d][0]))+" points | "+" / ".join(f"{q-r:+4.1f}" for q,r in zip(L,REF[d][1]))+" LU | "+" / ".join(f"{q:6.1f}" for q in L),flush=True)
finally: shutil.rmtree(t)
print("DONE")
