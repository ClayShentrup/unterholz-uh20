"""touch.py for a list of part changes: mean of the four recordings at -12, -6, 0, +6 dB. touch2.py DRIVES 'name|ENV=x ENV=y;..'"""
import sys; A_=sys.argv[:]; src=open("drvknob.py").read().split("try:")[0].replace("A=sys.argv[:]",'A=["x"]'); exec(src)
import numpy as np
G=(-12,-6,0,6)
try:
    for v in A_[2].split(";"):
        n,e=v.split("|"); e=dict(q.split("=") for q in e.split())
        for d in map(float,A_[1].split(",")):
            s=dict({k:0. for k in KN},**dict(BASE,drive=d,volume=5,treble=4.4,middle=8.2,bass=5.1,master=7.8)); D=np.zeros((4,4)); L=np.zeros((4,4))
            for i,a in enumerate(X.values()):
                for j,g in enumerate(G): x=(a*10**(g/20)).astype("float32"); y=ren("./cli_hw",x,s,1,t,e); D[i,j]=pd(x,y); L[i,j]=M.integrated_loudness(y)
            sl=np.polyfit(np.array(G)/6,D.T,1)[0]; ll=np.polyfit(np.array(G)/6,L.T,1)[0]
            print(f"{n:22s} Drive {d:4.1f}  {sl.mean():+5.1f} points/6 dB, {ll.mean():+4.2f} LU/6 dB; distortion "+" ".join(f"{q:5.1f}" for q in D.mean(0))+"; at 0 dB "+"/".join(f"{q:.1f}" for q in D[:,2])+f"; {L[:,2].mean():6.1f} LUFS",flush=True)
finally: shutil.rmtree(t)
print("DONE")
