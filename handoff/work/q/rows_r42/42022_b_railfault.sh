. $UH20_WORK/q/pt42.sh
export PR="v(xspk.g) v(xspk.s) v(out) v(spk) i(vspk) v(xspk.t1) v(xspk.t2) v(prc) v(gb3) v(prqbb) v(rp) v(rn)"
O=$UH20_WORK/m050/proof/f42r; mkdir -p $O
# an output stuck at either rail, 4 ohm, 132 V, hot: in the power-on mute with the switch closed (4 s), and playing (9 s)
for c in p4p:38.8:9 p4n:-38.8:9; do l=${c%%:*}; r=${c#*:}; v=${r%%:*}; T=${r#*:}; pt F_$l $O volume=10 master=10 vz=hi prot=hot corner=mains132,spk-4 fault=$T:$v toff=30 tend=$((T+1)); for f in $O/F_$l/pr.txt $O/F_$l/pr.txt.zst; do [ -s $f ] && { [ ${f##*.} = zst ] && zstd -dqf --keep $f -o $O/F_$l/pr.txt; "$PY" $UH20_WORK/exp/flt3.py $O/F_$l/pr.txt $T >> $O/rows.txt 2>&1; break; }; done; done
