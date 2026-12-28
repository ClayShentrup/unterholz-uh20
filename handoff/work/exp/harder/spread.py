"""the spread between the four recordings' played distortion at each Drive: v0.4.1 at the same sound of the other knobs, today's circuit, candidate A"""
import sys; A=["x"]; src=open("drvknob.py").read().split("try:")[0].replace("A=sys.argv[:]",'A=["x"]').replace("t=tempfile.mkdtemp","t=tempfile.mkdtemp"); exec(src)
from old041 import sound
import numpy as np
try:
    for n,c,e in (("v0.4.1","../null/cli_041",{}),("today","./cli_hw",{}),("A","./cli_hw",{"DRD":"100000","WMX":"0.47"})):
        for d in (2,4,6,8,10):
            s=dict({k:0. for k in KN},**dict(BASE,drive=d,volume=5,treble=4.4,middle=8.2,bass=5.1,master=7.8))
            if c.endswith("041"): s=sound(s)[0]; s["drive"]=d
            Y={k:ren(c,a,s,1,t,e) for k,a in X.items()}; D=[pd(a,Y[k]) for k,a in X.items()]; print(f"{n:7s} Drive {d:2d}  "+" / ".join(f"{q:5.1f}" for q in D)+f"   spread {max(D)-min(D):5.1f}, shape against the mean of the others {D[list(X).index('shape')]-np.mean([q for k,q in zip(X,D) if k!='shape']):+5.1f}" if 'shape' in X else str(list(X)),flush=True)
finally: shutil.rmtree(t)
