"""wait_row.py ROW DROP LEN: a quiet loss during the hold (whole amp): mute, switch, un-mute, band-passed peak in each stretch, the rails' least, the shunts' gates while muted"""
import sys,os,numpy as np; sys.path.insert(0,os.path.expandvars("$UH20_WORK/exp")); F=os.path.expandvars(f"$UH20_WORK/m050/proof/{os.environ['FZD']}/"); os.environ["FZ"]=F; import fz
r,a,L=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]); d=fz.load(r); t,x,gb,vg,p1=d.T; K=lambda c: next((float(z) for z in t[c]),None)
m=K((t>a)&(gb>-3)); u=K((t>m+.05)&(gb<-3)); E=float(t[-1]); past=u is None; u=E if past else u; u2=K((t>u)&(gb<-12)) or E; o=K((t>m)&(vg<1)); c=o and (K((t>o)&(vg>4.5)) or E)
print(f"{r}: muted {1e3*(m-a):.1f} ms after the mains goes, un-mute {u-m:.3f} s later (its gates at -3 V; at -12 V {u2-u:.3f} s on); the switch "+(f"opens {o-m:.3f} s after the mute, closes {u-c:.3f} s before the un-mute" if o else f"never opens: VGS at least {vg[(t>a)&(t<u2)].min():.2f} V"))
k=(t>m+.03)&(t<u-.05); print(f"  the shunts' gates while muted: at least {gb[k].min():.2f} V")
z=np.load(F+f"{r}/pr_tail.npz"); C=list(z["C"]); T=z["d"][:,0]; k=(T>a); print(f"  rails at least {z['d'][k,C.index('rp')].min():.2f} / {z['d'][k,C.index('rn')].max():.2f} V (probe file from {T[0]:.2f} to {T[-1]:.2f} s)")
W=[("mute",a,min(m+.3,o-.01) if o else m+.3)]+([("wait",m+.3,o-.01),("opening",o-.01,o+.3),("closing",c-.05,c+.4)] if o else [("muted",m+.3,u-.05)])+[("un-mute",u-.05,t[-1])]; bad=0
for n,p,q in W:
    if q>p: b,raw=fz.peak(t,x,p,q)[:2]; bad+=b>fz.BAR; print(f"  {n:8s} {p:.3f} to {q:.3f} s: {b:.2f} mV in band ({raw:.2f} raw), limit {fz.BAR:g}")
if past: print(f"  STILL MUTED at the run's end, {E:.2f} s: this row says nothing about the un-mute (the times 'before the un-mute' above are to the run's end)")
print("wait_row:",bad,"FAIL")
