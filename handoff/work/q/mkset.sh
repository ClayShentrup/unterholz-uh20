# mkset.sh NN : builds run tree rNN from sagblock's HEAD, its four decks (netlists only, no simulation: ngspice is stood in for by a program that stops), and the block's whole set in q/newNN
set -e; N=$1; M=$UH20_WORK/m050; cd $M/w16; [ -z "$(git status --porcelain)" ] || { echo "w16 dirty"; exit 1; }
git worktree add --detach ../r$N HEAD > /dev/null 2>&1; cp -R ../w16/extern/rootstock/. ../r$N/extern/rootstock/; cd ../r$N; unset AMP_REFS
PY="$P" bash hardware/verify/build.sh > ../proof/build_r$N.log 2>&1; git status --porcelain | head
PY="$P"; O=$M/proof/d$N; mkdir -p $O; B=$(mktemp -d); printf '#!/bin/bash\n[ "$1" = -v ] && exec '"$(command -v ngspice)"' -v\nexit 1\n' > $B/ngspice; chmod +x $B/ngspice
d() { l=$1; shift; mkdir -p $O/$l; TMPDIR=$O/$l PATH=$B:$PATH PYTHONDONTWRITEBYTECODE=1 "$PY" hardware/verify/power_thump.py $l "$@" > $O/$l.log 2>&1 || true; ls $O/$l/power_thump/$l.cir; }
C="lm3886q=max sag=0 rest_v=1 volume=10 master=10 vz=hi"
d P_sil_hh_q50_late $C prot=hot corner=res-20,mains108,p1-low,cgx+10,mute-fast,lm-trim+,spk-q50 toff=8.203417 tend=8.6
d P_sil_ch_evm_p $C prot=cold corner=res-20,mains108,p1-low,cgx+10,mute-fast,lm-trim+,spk-evm toff=7.503417 tend=7.8
for x in hh:hot hh_c:cold; do d ${x%:*} $C prot=${x#*:} corner=res-20,mains108,load-min,wind-hi,p1-low,cgx+10,veto-hi,mute-slow,lm-trim+ level=15.69 sig=0.5:1000:6.6 toff=7.503417 tend=7.8; done
rm -r "$B"
"$P" "$UH20_WORK/q/mkjobs.py" $N; ls "$UH20_WORK/q/new$N" | wc -l
