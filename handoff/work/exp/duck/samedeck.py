# the built deck's block against the study deck's: the same elements?
import os,sys,re; sys.path.insert(0,os.path.expandvars("$UH20_WORK/m050/w16/hardware/verify")); sys.path.insert(1,os.path.expandvars("$UH20_WORK/exp/duck"))
import dropouts as D, novS
B=os.path.expandvars("$UH20_WORK/")
for f in ("P_sil_hh_q50_late","P_sil_ch_evm_p"):
    a=open(B+f"m050/proof/d41/{f}/power_thump/{f}.cir").read(); b=open(B+f"exp/duck/dS8/{f}/power_thump/{f}.cir").read()
    for x,y in novS.S8: a=re.sub(x,y,a,flags=re.M)
    A,C=(set(" ".join(l.split()) for l in D.cut(t,True) if l[0]!="*") for t in (a,b)); print(f,len(A),len(C),"only study:",sorted(A-C)[:12],"only built:",sorted(C-A)[:12]); print("hash",D.block_hash(b))
