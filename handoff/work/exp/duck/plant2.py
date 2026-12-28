import os,sys; sys.path.insert(0,os.path.expandvars("$UH20_WORK/m050/w16/hardware/verify")); import dropouts as D
D.KEEP=os.path.expandvars("$UH20_WORK/runs34"); text=[open(os.path.expandvars(f"$UH20_WORK/m050/proof/d42/{n}/power_thump/{n}.cir")).read() for n in ("P_sil_hh_q50_late","P_sil_ch_evm_p")]; mid=D.CORNERS[7]
late=D.phases(text[1],mid)[3]-.2; print(late)
print(D.case(text[1],mid,[(0,.3),(late,.4)])); print(D.case(D.FLICK(text[1],60,late+.03),mid,[(0,.3),(late,.02)]))
