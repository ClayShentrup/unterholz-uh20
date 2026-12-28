# faultsS8.py DECKDIR CORNER.. : every part of the block open and shorted, one at a time: loss .3 s, loss 3 s, trip, 3 V DC while playing
import sys,os,re,numpy as np
V=os.environ.get("VER",os.path.expandvars("$UH20_WORK/m050/w16/hardware/verify")); sys.path.insert(0,V); import dropouts as D
L0=D.level
def lev(*z):
    try: return L0(*z)
    except D.Stopped: return 1.5,20.,.2      # a part whose fault keeps the mute from ever coming on
D.level=lev
S0=D.started; N=[0]; D.STEPS=D.STEPS[:2]
def st(a):      # a part whose fault keeps the amp muted for good: twice is enough to say so
    if S0(a): return True
    N[0]+=1; return N[0]>2
D.started=st
D.KEEP=os.path.expandvars("$UH20_WORK/runs34"); X=sys.argv[1]
for i in map(int,sys.argv[2:]):
    c0=c=D.CORNERS[i]; n=("P_sil_hh_q50_late","P_sil_ch_evm_p")[c[1]]; t=open(f"{X}/{n}/power_thump/{n}.cir").read()
    B=[l for l in D.cut(t,True) if l[:1] in "RCDQJMX" and not re.match(r"(BLK|RLK|DLK|CLK)_",l) and l.split()[0] in {z.split()[0] for z in t.splitlines() if z.strip()}]
    if os.environ.get("PARTS"): B=[l for l in B if l.split()[0] in os.environ["PARTS"].split(",")]
    print(c[0],len(B),"parts",flush=True); n0=None
    for l in [None]+B:
        w=l.split() if l else None; S=[None] if not l else ["open"]+{"Q":["C-E short","B-E short"],"J":["D-S short","G-S short"]}.get(w[0][0],["short"] if w[0][0] in "RCD" else [])
        for how in S:
            v=t; N[0]=0; c=c0
            if l:
                assert t.count("\n"+l+"\n")==1,l
                nm0=w[0]
                if nm0=="RVD": c=(*c0[:6],1e-5 if how=="short" else 1e7,*c0[7:])
                elif nm0=="CTD" and how=="open": c=(*c0[:3],1e-6,*c0[4:])
                elif nm0=="CTD": v=t.replace("\n"+l+"\n","\n"+l+f"\nRSH {w[1]} {w[2]} 1\n")
                elif nm0=="RQBF": v=t.replace("\n"+l+"\n",f"\nRQBF {w[1]} {w[2]} {'1' if how=='short' else '1e12'}\n")
                else:
                    k={"short":(1,2),"C-E short":(1,3),"B-E short":(2,3),"D-S short":(1,3),"G-S short":(2,3)}.get(how); v=t.replace("\n"+l+"\n",f"\n{'RSH %s %s 1'%(w[k[0]],w[k[1]]) if k else f'ROP_{w[0]} {w[1]} {w[2]} 1e12'}\n" if k else f"\nROP1 {w[1]} 0 1e12\nROP2 {w[2]} 0 1e12\n"+(f"ROP3 {w[3]} 0 1e12\n" if w[0][0] in "QJ" else ""))
            out=[]
            for nm,ev in (("loss .3",[(0,.3)]),("loss 3",[(0,3.)]),("trip",[(0,.02,"trip")])):
                D.LAST.clear()
                try:
                    D.ROUNDS[0]=6; ok,_,say=D.case(v,c,ev)
                    if ok is None: D.HASTY[0]=2; ok,_,say=D.case(v,c,ev); D.HASTY[0]=0; say="(NOT SETTLED) "+str(say)
                    if ok: out.append(nm+": ok"); continue
                    if "g" not in D.LAST: out.append(nm+": "+str(say)[:110]); continue
                    L=D.LAST; g,tt=L["g"],L["t"]; a=(tt>0)&(tt<3.); o=np.flatnonzero(a&(g<1)); rp=np.interp(tt,L["u"],L["q"]["rp"]); m=np.flatnonzero(a&L["mute"])
                    out.append(f"{nm}: "+("not playing before" if "NOT PLAYING" in say else f"mute {tt[m[0]]*1e3:.0f}" if len(m) else "never mutes")+(f", open {tt[o[0]]*1e3:.0f} ms at {rp[o[0]]:.0f} V" if len(o) else ", NEVER OPENS")+f" [{say[:90]}]")
                except (Exception,SystemExit) as e: out.append(f"{nm}: NO RESULT {str(e)[-70:]!r}")
            try: s=D.dc(v,c,[(0,3.,"dc")])[2]; dc=re.search(r"for good (\S+) ms",s); dc=dc[1]+" ms" if dc else s[:90]
            except (Exception,SystemExit) as e: dc="NO RESULT "+str(e)[-60:]
            print(f"{c[0]} | {l.split()[0]+' '+how if l else 'healthy'} | "+" | ".join(out)+f" | DC 3 V: open {dc}",flush=True)
print('DONE')
