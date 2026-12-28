export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
. $UH20_WORK/q/ptw.sh
export PR="${PR/ v(mkb)/ v(mv)} v(g2) v(gb3x) v(gb3e) v(vwk) v(nbt) v(b3s)"
export PR="${PR/ v(svx)/ v(kb)}"
pt() { l=$1; o=$2; shift 2; mkdir -p $o/$l; TMPDIR=$o/$l "$PY" $UH20_WORK/m050/r6/hardware/verify/power_thump.py $l saveonly=1 clamps=1 "probe=$o/$l/pr.txt:$PR" "$@" > $o/$l.log 2>&1; }
