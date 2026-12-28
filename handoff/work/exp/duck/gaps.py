# gaps.py CORNERS : how soon after the mute's drive the switch opens, for a loss at each moment round the un-mute
import os,sys,numpy as np; sys.path.insert(0,os.path.expandvars("$UH20_WORK/m050/r42/hardware/verify")); import dropouts as D
D.KEEP=os.path.expandvars("$UH20_WORK/runs34"); t=[open(os.path.expandvars(f"$UH20_WORK/m050/proof/d42/{n}/power_thump/{n}.cir")).read() for n in ("P_sil_hh_q50_late","P_sil_ch_evm_p")]
for i in map(int,sys.argv[1:]):
    c=D.CORNERS[i]; ok,w,s=D.case(t[c[1]],c,[(0,.3)]); print(c[0],w,s,flush=True)
    for g in list(np.round(np.arange(-.13,-.02,.005),4))+[0.,.05,.1]:
        ok,b,s=D.case(t[c[1]],c,[(0,.3),(round(.3+w+g,4),.4)]); L=D.LAST; T=L["t"]; m=np.flatnonzero(np.diff(L["mute"].astype(int))); e=[(T[k+1],"+" if L["mute"][k+1] else "-") for k in m if T[k+1]>.35]; o=[T[k+1] for k in np.flatnonzero((L["g"][:-1]>=4.5)&(L["g"][1:]<4.5)) if T[k+1]>.35]
        un=[x for x,z in e if z=="-"]; on=[x for x,z in e if z=="+"]
        print(f"  gap {g*1e3:5.0f} ms: ok {ok}; played {(on[0]-un[0])*1e3 if on and un and on[0]>un[0] else 0:.1f} ms, then the switch begins to open {(o[0]-on[0])*1e3 if on and o else float('nan'):.1f} ms after the mute",flush=True)
