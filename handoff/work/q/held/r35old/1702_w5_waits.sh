export DROPOUTS_KEEP=$UH20_WORK/runs34
D=$UH20_WORK/m050/proof/f34; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1; cd $UH20_WORK/m050/proof
"$P" $UH20_WORK/m050/r35/hardware/verify/dropouts.py $D/P_sil_hh_q50_late/power_thump/P_sil_hh_q50_late.cir $D/P_sil_ch_evm_p/power_thump/P_sil_ch_evm_p.cir waits "only=^cold, idle, high$" > $UH20_WORK/exp/duck/waits/w35_5.txt 2>&1
