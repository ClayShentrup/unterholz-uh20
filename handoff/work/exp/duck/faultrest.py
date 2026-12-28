# faultrest.py DECKDIR LIST.. : the faults that faultsS8.py couldn't judge because the amp isn't playing before the event: what the switch and the mute then do, over a loss of .3 s and of 3 s, with the amp taken as muted
import sys,os,re,numpy as np
V=os.environ.get("VER",os.path.expandvars("$UH20_WORK/m050/w16/hardware/verify")); sys.path.insert(0,V); import dropouts as D
D.STEPS=D.STEPS[:4]; D.started=lambda a: True; R0=D.ngrun.run; D.ngrun.run=lambda *a,**k: R0(*a,settle=False,**k)      # with the fault there is no playing rest point: the start is ngspice's own, and nothing is read from it, only what the block does in the seconds after
X=sys.argv[1]
DEF="RQ1B:short QR1:open QR2:open RLDK:short QMV:C-E_short RHB:short RHC:short QVI:open QVI:B-E_short DZR:short RB3B:short RB3E:open RB3H:short QB3:C-E_short QB3D:C-E_short DB3:open RB3L:open RVIB:open RVIB:short RVIE:short RQBF:open RQBF:short QB:open QB:B-E_short RQA:short QA:C-E_short RQAC:open DP2:short QL:C-E_short QLS:C-E_short RTD:open RTD:short CTD:open CTD:short RLED:open RLED:short RVD:open RVD:short CDK:short RQB1:open RQB1:short RQB2:short XSPK:open"
for i in map(int,sys.argv[2:]):
    c0=D.CORNERS[i]; n=("P_sil_hh_q50_late","P_sil_ch_evm_p")[c0[1]]; t=open(f"{X}/{n}/power_thump/{n}.cir").read()
    for z in os.environ.get("LIST",DEF).split():
        nm,how=z.split(":"); how=how.replace("_"," "); l=[q for q in t.splitlines() if q.split()[:1]==[nm]]; assert len(l)==1,(nm,l); l=l[0]; w=l.split(); v=t; c=c0; out=[]
        if nm=="RVD": c=(*c0[:6],1e-5 if how=="short" else 1e7,*c0[7:])
        elif nm=="CTD" and how=="open": c=(*c0[:3],1e-6,*c0[4:])
        elif nm=="CTD": v=t.replace("\n"+l+"\n","\n"+l+f"\nRSH {w[1]} {w[2]} 1\n")
        elif nm=="RQBF": v=t.replace("\n"+l+"\n",f"\nRQBF {w[1]} {w[2]} {'1' if how=='short' else '1e12'}\n")
        elif nm=="XSPK": v=t.replace("\n"+l+"\n","\n"+l.replace(f" {w[1]} "," xopen ",1)+"\nROPX xopen 0 1e12\n")
        else:
            k={"short":(1,2),"C-E short":(1,3),"B-E short":(2,3)}.get(how)
            v=t.replace("\n"+l+"\n",f"\nRSH {w[k[0]]} {w[k[1]]} 1\n" if k else f"\nROP1 {w[1]} 0 1e12\nROP2 {w[2]} 0 1e12\n"+(f"ROP3 {w[3]} 0 1e12\n" if nm[0]=="Q" else ""))
        for ev in ([(0,.3)],[(0,3.)]):
            q0=[(0.,99.)]
            try:
                u,q=D.wave(ev,c[2],c[4],c[5],q0,0 if c[1] else D.LEAK,[]); a=D.solve(v,u,q,c[3],c[6]); T,_,m,g=a[:4]; dt=np.diff(T,append=T[-1]); s=(~m)&(g>4.5); on=g>4.5
                sw=np.flatnonzero(np.diff(on.astype(int))); mu=np.flatnonzero(np.diff(m.astype(int)))
                out.append(f"loss {ev[0][1]:g}: "+("plays "+f"{dt[s].sum():.2f} of {T[-1]-T[0]:.1f} s" if s.any() else "never plays")+f", switch closed {dt[on].sum():.2f} s, changes "+(" ".join(f"{T[k]:.2f}{'+' if on[k+1] else '-'}" for k in sw[:8]) or "none")+f", muted {dt[m].sum():.2f} s, changes "+(" ".join(f"{T[k]:.2f}{'+' if m[k+1] else '-'}" for k in mu[:8]) or "none")+(f" and {len(mu)-8} more" if len(mu)>8 else ""))
            except (Exception,SystemExit) as e: out.append(f"loss {ev[0][1]:g}: NO RESULT {type(e).__name__} {str(e)[-80:]!r}")
        if os.environ.get("DC"):
            try: out.append("DC 3 V: "+D.dc_(v,c,[(0,3.,"dc")])[2])
            except (Exception,SystemExit) as e: out.append("DC 3 V: NO RESULT "+str(e)[-80:])
        print(f"{c[0]} | {nm} {how} | "+" | ".join(out),flush=True)
print("DONE")
