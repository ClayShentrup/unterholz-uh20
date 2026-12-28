"""a v0.5 panel as v0.4.1's: 'sound' = the panel that session migration (UH20Migrate.h) turns into it, or the nearest there is; 'digits' = the same pot positions"""
import re,os,numpy as np
S=open(os.path.expandvars("$UH20_WORK/m050/pre/source/dsp/UH20Migrate.h")).read()
def tab(n): b=re.search(rf"{n}(?:\[\d*\])+ = (\{{.*?\}});",S,re.S)[1]; return np.array([float(v) for v in re.findall(r"-?\d+\.?\d*",re.sub(r"//.*","",b))])
from scipy.interpolate import PchipInterpolator as PI, RegularGridInterpolator as G
k=tab("kKnob"); D=np.arange(1,1001)/100; ax=np.arange(11.)
def inv(y,v):
    f=np.interp(D,k,y) if 0 else PI(k,y)(np.clip(D,k[0],k[-1])); e=abs(f-v); i=int(np.flatnonzero(e<=e.min()+1e-3)[0]); return float(D[i]),float(f[i]-v)
T,P=(G((ax,ax),tab(n).reshape(11,11)) for n in ("kTreble","kPresence")); g=np.stack(np.meshgrid(np.arange(101)/10,np.arange(101)/10,indexing="ij"),-1); GT,GP=T(g),P(g)
def sound(s):
    o=dict(s); m={}
    for n,t in (("volume","kVolume"),("master","kMaster"),("middle","kMiddle"),("bass","kBass")):
        if s[n]>0: o[n],m[n]=inv(tab(t),s[n])
    e=(GT-s["treble"])**2+(GP-s["presence"])**2+1e-3*(g[...,1]-s["presence"])**2; i,j=np.unravel_index(int(e.argmin()),e.shape); o["treble"],o["presence"]=float(i/10),float(j/10); m["treble"],m["presence"]=GT[i,j]-s["treble"],GP[i,j]-s["presence"]
    if s["sag"]>0: d=np.arange(0,1001)/100; f=PI(tab("kSagOld"),tab("kSagNew"))(d); q=int(abs(f-s["sag"]).argmin()); o["sag"],m["sag"]=float(d[q]),float(f[q]-s["sag"])
    return o,{n:round(float(v),2) for n,v in m.items() if abs(v)>.1}
if __name__=="__main__":
    B=dict(volume=10,drive=10,master=7.5,bass=0,middle=5,treble=10,presence=5,clip=0,sag=0)
    for x in ({},dict(master=10),dict(treble=0,bass=10),dict(presence=10),dict(treble=0,presence=10),dict(sag=5),dict(volume=5,master=7.8,treble=4.4,middle=8.2,bass=5.1)): print(x,*sound({**B,**x}))
