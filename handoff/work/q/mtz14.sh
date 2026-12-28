export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1; [ "$(ps -o nice= -p $$)" -lt 10 ] && renice 10 -p $$ >/dev/null 2>&1
# mt.sh RUN T0 [NOTE, nafter]: mute_tail of the c5 tree on a judged run (tail.txt there)
D=$UH20_WORK/m050; N=$D/proof/${FZD:-f14}/${NOTE:-G_note}; [ -f $D/proof/${FZD:-f14}/${NOTE:-G_note}/tail.txt ] && N=$D/proof/${FZD:-f14}/${NOTE:-G_note}
[ -n "$3" ] && N=$3
"$P" $D/${MT:-w16}/hardware/verify/mute_tail.py $1/tail.txt $N/tail.txt f=1000 after=$2 nafter=${4:-7.503417} cols=mw,spk,out,gb3,g,s ncols=mw,spk,out,gb3 deck=$1/power_thump/$(basename $1).cir | cut -c1-430
