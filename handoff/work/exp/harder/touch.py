"""how the amp answers to playing harder: played distortion and loudness of each recording at -12, -6, 0, +6 dB, at Drive 2 4 6 8: v0.4.1 at the same sound, today's circuit, candidate A and its two halves alone. touch.py [names]"""
import sys; src=open("drvknob.py").read().split("try:")[0].replace("A=sys.argv[:]",'A=["x"]'); exec(src)
from old041 import sound; NM=sys.argv[1:]
import numpy as np
V={"v0.4.1":("../null/cli_041",{}),"today":("./cli_hw",{}),"A":("./cli_hw",{"DRD":"100000","WMX":"0.47"}),"100k":("./cli_hw",{"DRD":"100000"}),"share":("./cli_hw",{"WMX":"0.47"})}; G=(-12,-6,0,6)
try:
    print("recordings:"," / ".join(X)," peaks V at the jack, 0 dB:"," / ".join(f"{1.6*abs(a).max():.2f}" for a in X.values()),flush=True)
    for n in NM or V:
        c,e=V[n]
        for d in (2,4,6,8):
            s=dict({k:0. for k in KN},**dict(BASE,drive=d,volume=5,treble=4.4,middle=8.2,bass=5.1,master=7.8))
            if n=="v0.4.1": s=sound(s)[0]; s["drive"]=d
            D=np.zeros((4,4)); L=np.zeros((4,4))
            for i,a in enumerate(X.values()):
                for j,g in enumerate(G): x=(a*10**(g/20)).astype("float32"); y=ren(c,x,s,1,t,e); D[i,j]=pd(x,y); L[i,j]=M.integrated_loudness(y)
            sl=np.polyfit(np.array(G)/6,D.T,1)[0]; ll=np.polyfit(np.array(G)/6,L.T,1)[0]
            for i,k in enumerate(X): print(f"{n:7s} Drive {d} {k:7s} distortion "+" ".join(f"{q:5.1f}" for q in D[i])+f"  slope {sl[i]:+5.1f} points/6 dB | LUFS "+" ".join(f"{q:6.1f}" for q in L[i])+f"  {ll[i]:+4.2f} LU/6 dB",flush=True)
            print(f"{n:7s} Drive {d} MEAN    slope {sl.mean():+5.1f} points/6 dB, {ll.mean():+4.2f} LU/6 dB; mean distortion "+" ".join(f"{q:5.1f}" for q in D.mean(0)),flush=True)
finally: shutil.rmtree(t)
print("DONE")
