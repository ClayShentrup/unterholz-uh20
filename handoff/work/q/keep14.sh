# keep14.sh FOLDER ROW : after a run is in: judge it on the whole probe file, then keep what the judging, the replay and the stamp gate read. Kept whole: fz.npy (5 columns), the deck, the log, the
# solver's npz. The probe file: from FROM s on (the replay needs 1.55 s before the loss; the others 0.3 s). The solver's text dump holds the npz's columns again: not kept.
F=$1; R=$2; D=$UH20_WORK/m050/proof/$F; cd $D; PY="$P"
case $R in *early*) T=6.728417;; *quickloud*) T=7.503417;; *quick*) T=7.0;; *on132*) T=6;; *enote*) T=6.728417;; *steady*) T=7.0;; *_W*) T=5.5;; *swell*) T=6.6;; *) T=7.503417;; esac
T=${KT:-$T}
case $R in *ch_*|*hh*|*early*|*ride*|*collapse*|*ledopen*|*quickloud*) L=1.65;; *) L=0.35;; esac
case $R in *sil_*|*soft_*) L=0.35;; *_W*|*steady*|*swell*) L=0.6;; esac
[ -s $R/fz.npy ] && [ -s $R/power_thump/$R.npz ] || { echo "keep14: $R has no summary: everything stays"; exit 1; }
"$PY" $UH20_WORK/q/before.py $F $R > $R/before.txt; cat $R/before.txt
FZD=$F zsh $UH20_WORK/q/judgez14.sh $R $T > $R/judge.txt 2>&1
[ -s $R/ev.txt ] && [ -s $R/pr_tail.npz ] || { echo "keep14: $R could not be judged: everything stays"; exit 1; }
if [ -s $R/pr.txt ]; then awk -v a=$(echo "$T - $L" | bc) '$1+0>=a+0 && NF>40' $R/pr.txt | zstd -10 -T1 -q -f -o $R/pr.txt.zst && zstd -tq $R/pr.txt.zst && [ $(zstd -dc $R/pr.txt.zst | wc -l) -gt 100 ] && rm -f $R/pr.txt $R/power_thump/$R.txt || { echo "keep14: $R: the cut file is not sound: everything stays"; exit 1; }; fi
[ -s $R/tail.txt ] && zstd -10 -T1 --rm -q -f $R/tail.txt; du -sh $R | cut -f1
