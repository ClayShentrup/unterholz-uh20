. $UH20_WORK/q/pt42.sh; o=$UH20_WORK/m050/proof/f42; l=P_QAopen_loud; mkdir -p $o/$l
PT=$UH20_WORK/m050/r42/hardware/verify/power_thump.py TMPDIR=$o/$l "$PY" $UH20_WORK/q/pt_edit.py "QA prdm prqab 0 BC846B" "RQAO prdm 0 1e12" $l saveonly=1 clamps=1 "probe=$o/$l/pr.txt:$PR" lm3886q=max sag=0 rest_v=1 volume=10 master=10 vz=hi prot=cold corner=lm-trim+ level=15.69 sig=0.5:220:9.5 toff=7.503417 tend=10.5 > $o/$l.log 2>&1; r=$?
FZ=$o/ "$PY" -c "import sys;sys.path.insert(0,'$UH20_WORK/exp');import fz;fz.load('$l')" 2>> $o/$l.log; bash $UH20_WORK/q/keep14.sh f42 $l >> $o/$l.log 2>&1; exit $r
