import sys,os,numpy as np
sys.path.insert(0,os.path.expandvars("$UH20_WORK/m050/w16/hardware/verify")); import dropouts as D
R=os.path.expandvars("$UH20_WORK/m050/proof/d43/P_sil_hh_q50_late/power_thump/P_sil_hh_q50_late.cir")
T=open(R).read()
c=D.CORNERS[1]; print(c[0])
for ev in ([(0,.3),(2.33,.15)],[(0,.3),(2.43,.15)],[(0,.3),(2.53,.15)]):
    r=D.case(T,c,ev); L=D.LAST; t,g,u,q,prt,mute=(L[k] for k in ("t","g","u","q","prt","mute")); S=D.SENSED
    s=np.where(g>4.5,1,np.where(g<1,-1,0)); i=np.flatnonzero(s); f=s[i]; tr=[(round(float(t[i[k]]),3),int(f[k])) for k in range(1,len(f)) if f[k]!=f[k-1] and t[i[k]]>0]
    e=np.flatnonzero(np.diff(np.r_[0,mute.astype(int),0])).reshape(-1,2); print(ev,r[0],str(r[2])[:90]); print("  switch",tr,"mutes",[(round(float(t[a]),3),round(float(t[min(b,len(t)-1)]),3)) for a,b in e if t[min(b,len(t)-1)]>0]); print("  sensed",S)
    for w in np.arange(ev[1][0]-.04,ev[1][0]+.14,.01):
        p=np.interp(w,u,q["pracn"]); n=np.interp(w,t,prt); print(f"   {w:.3f} pracn {p:6.2f} level {S[0]+S[2]*(S[1]-n):6.2f} node {n:6.2f} rail {np.interp(w,u,q['rp']):5.1f} gate {np.interp(w,t,g):5.1f}")
