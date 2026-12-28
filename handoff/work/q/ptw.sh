export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
# pt LABEL OUTDIR ARGS...: one power_thump run from the opx worktree with the standard probes
export PY="$P"
export PR="v(rp) v(rn) v(rph) v(rnh) v(vcc15) v(vee15) v(dd) v(vp) v(vn) v(prt) v(lmm) v(gb3) v(out) v(prh) v(p1t) v(spk) v(xspk.g) v(xspk.s) v(prqbb) v(pracn) v(prvib) v(prmvb) v(prlb) v(mw) v(lpo) v(kp) v(ko) v(d3b) v(mv) v(mkb) v(mki) v(mko) v(lg1) v(lg2) v(svx) v(rfa) v(xlm) v(lfm) v(pin) v(pinm) v(p6) v(tail)"
pt() { l=$1; o=$2; shift 2; mkdir -p $o/$l; TMPDIR=$o/$l "$PY" $UH20_WORK/m050/dcgw/hardware/verify/power_thump.py $l saveonly=1 clamps=1 "probe=$o/$l/pr.txt:$PR" "$@" > $o/$l.log 2>&1; }
