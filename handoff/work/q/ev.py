"""ev.py PR T0 : a whole-amp event's timing from its probe file (saves the tail window as npz beside it)"""
import numpy as np,sys,os,subprocess
C="rp,rn,rph,rnh,vcc15,vee15,dd,vp,vn,prt,lmm,gb3,out,prh,p1t,spk,g,s,prqbb,pracn,prvib,prmvb,prlb,mw,lpo,kp,ko,d3b,mv,mkb,mki,mko,lg1,lg2,svx,rfa,xlm,lfm,pin,pinm,p6,tail".split(",")
X2="g2,gb3x,gb3e,vwk,nbt,b3s".split(",")
f,T0=sys.argv[1],float(sys.argv[2]); un=None; pg=None; L=[]
S=open(f) if os.path.exists(f) else subprocess.Popen(['zstd','-dc',f+'.zst'],stdout=subprocess.PIPE,text=True).stdout
for l in S:
    try: t=float(l[:18].split()[0])
    except Exception: continue
    if t<T0-.3:
        if len(l)>150:
            g=float(l.split()[12])
            if pg is not None and pg>-3>=g: un=t
            pg=g
        continue
    p=l.split(); L.append([float(x) for x in p[:49]])
if len(L[-1])==49: C+=X2
d=np.array(L); np.savez_compressed(f[:-4]+"_tail.npz",d=d,C=["t"]+C); t=(d[:,0]-T0)*1e3; X={c:d[:,i+1] for i,c in enumerate(C)}
F=lambda m:round(float(t[np.flatnonzero(m&(t>0))[0]]),2) if (m&(t>0)).any() else None
v=X["g"]-X["s"]; tr=F(X["p1t"]<-7); mu=F(X["gb3"]>-3); op=F(v<1); r=F((X["rp"]<11)|(X["rn"]>-11))
print(f"un-mute {un}; from the event: trip {tr}, muted {mu}, VGS<4.5 {F(v<4.5)}, open {op}, rail 11 V {r}, ratio {None if None in(r,tr,op) else round((r-tr)/(op-tr),3)}")
k=t>0; print(f"gb3 max {X['gb3'][k].max():.2f}, VGS min {v[k].min():.2f}, rails min {X['rp'][k].min():.2f}/{X['rn'][k].max():.2f} (0-60 ms: {X['rp'][(t>0)&(t<60)].min():.2f}/{X['rn'][(t>0)&(t<60)].max():.2f}), prt min {X['prt'][k].min():.2f}; spk pk before {np.abs(X['spk'][(t<0)&(t>-50)]).max():.2f} V")
