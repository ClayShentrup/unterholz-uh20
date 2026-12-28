import sys,numpy as np
l,T=sys.argv[1],float(sys.argv[2]); z=np.load(f"{l}/power_thump/{l}.npz"); t=z["t"]; s=z["spk"]
print("  after s |  spk max  min  mean | vgs  gb3  rp rn out")
for a,b in ((-.1,0),(0,.02),(.02,.04),(.04,.06),(.06,.08),(.08,.1),(.1,.15),(.15,.2),(.2,.3),(.3,.6),(.6,1),(1,1.2),(1.2,1.5),(1.5,1.8),(1.8,2),(2,2.2),(2.2,2.5),(2.5,3),(3,3.5),(3.5,4.4)):
    k=(t>T+a)&(t<=T+b)
    if k.any(): i=np.flatnonzero(k)[-1]; w=np.gradient(t)[k]; print(f"{a:5.2f}..{b:5.2f} {s[k].max():9.4f} {s[k].min():9.4f} {(s[k]*w).sum()/w.sum():9.4f} | {z['vgs'][i]:.1f} {z['gb3'][i]:.1f} {z['rp'][i]:.1f} {z['rn'][i]:.1f} {z['out'][i]:.3f}")
k=(t>T); j=np.argmax(np.abs(s)*k); print("largest",s[j],"at",t[j]-T); q=np.flatnonzero(k&(np.abs(s)>.1)); print("over .1 V from",t[q[0]]-T if len(q) else None,"to",t[q[-1]]-T if len(q) else None)
