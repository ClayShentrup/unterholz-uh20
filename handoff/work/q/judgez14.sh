export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1; [ "$(ps -o nice= -p $$)" -lt 10 ] && renice 10 -p $$ >/dev/null 2>&1
# judge.sh RUN T0 [NOTE]: timing, rails at the opening, and the tail
export PY="$P"; D=$UH20_WORK/m050/proof/${FZD:-fz}; R=$1; T=$2; N=${3:-$UH20_WORK/m050/proof/${FZD:-fz}/${NOTE:-G_note}}
cd $D; grep -h STAMP $R.log | head -1 | cut -c1-330; [ -f $R/ev.txt ] || "$PY" $UH20_WORK/q/ev.py $R/pr.txt $T > $R/ev.txt; cat $R/ev.txt   # once, on the whole run: the probe file is cut to its span afterwards
"$PY" - $R $T <<'P'
import sys,numpy as np
z=np.load(sys.argv[1]+"/pr_tail.npz"); d=z["d"]; C=list(z["C"]); t=d[:,0]; q=lambda n:d[:,C.index(n)]; a=float(sys.argv[2])
import os
if not os.path.exists(sys.argv[1]+"/tail.txt.zst"): np.savetxt(sys.argv[1]+"/tail.txt",d[:,[0]+[C.index(n) for n in ("mw","spk","out","gb3","g","s")]],fmt="%.9g")
v=q("g")-q("s"); tr=np.flatnonzero((q("p1t")<-7)&(t>a)); 
if len(tr):
    i=tr[0]; o=[j for j in np.flatnonzero((v<1)&(t>t[i]))][:1]
    k=np.flatnonzero((q("prlb")>8)&(t>t[i]+1e-4))
    if o: print("LED drive off %.1f ms after the trip; at the opening (%.1f ms) rails %.2f / %.2f V, out %.3f V"%((t[k[0]]-t[i])*1e3 if len(k) else -1,(t[o[0]]-t[i])*1e3,q("rp")[o[0]],q("rn")[o[0]],q("out")[o[0]]))
P
bash $UH20_WORK/q/mtz14.sh $R $T "$3" "$4" | grep -vE 'speaker peak  |STAMP'
