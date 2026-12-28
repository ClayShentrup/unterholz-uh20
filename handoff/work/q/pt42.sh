. $UH20_WORK/q/ptn.sh
# after a run: fz.npy (5 columns, whole run), then the text dumps packed; nothing is deleted
pt() { l=$1; o=$2; shift 2; mkdir -p $o/$l; TMPDIR=$o/$l "$PY" $UH20_WORK/m050/r42/hardware/verify/power_thump.py $l saveonly=1 clamps=1 "probe=$o/$l/pr.txt:$PR" "$@" > $o/$l.log 2>&1; r=$?
  FZ=$o/ "$PY" -c "import sys;sys.path.insert(0,'$UH20_WORK/exp');import fz;fz.load('$l')" 2>> $o/$l.log
  bash $UH20_WORK/q/keep14.sh $(basename $o) $l >> $o/$l.log 2>&1 || { for f in $o/$l/pr.txt $o/$l/power_thump/$l.txt; do [ -s $f ] && zstd -3 -T1 --rm -q $f; done; }; return $r; }
