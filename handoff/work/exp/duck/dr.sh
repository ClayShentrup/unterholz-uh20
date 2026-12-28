#!/bin/zsh
# dr.sh DECKS OUT args.. : the tool in w16 on study decks
. $UH20_WORK/exp/duck/env.sh; unset AMP_REFS; export PYTHONDONTWRITEBYTECODE=1 DROPOUTS_KEEP=$UH20_WORK/runs34; X=$UH20_WORK/exp/duck/$1; O=$UH20_WORK/exp/duck/$2; shift 2
nice -n 10 "$P" $UH20_WORK/m050/w16/hardware/verify/dropouts.py $X/P_sil_hh_q50_late/power_thump/P_sil_hh_q50_late.cir $X/P_sil_ch_evm_p/power_thump/P_sil_ch_evm_p.cir "$@" > $O 2>&1; echo "EXIT $?" >> $O
