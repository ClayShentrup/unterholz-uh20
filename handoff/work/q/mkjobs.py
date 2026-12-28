"""mkjobs.py NN : the block's whole set for run tree rNN and decks dNN into q/newNN (2026-12-27: the scans of the new judge)"""
import os,sys; N=sys.argv[1]; H=os.path.expandvars("$UH20_WORK/q"); D=f"{H}/new{N}"; os.makedirs(D,exist_ok=True); [os.remove(f"{D}/{f}") for f in os.listdir(D) if f.endswith(".sh")]
C=["cold, loud, low","hot, loud, low","cold, loud","hot, loud","cold, idle, high","hot, idle, high","cold, middling","hot, middling"]
def job(name,out,args,decks=N): open(f"{D}/{name}.sh","w").write(f'''export DROPOUTS_KEEP=$UH20_WORK/runs34
D=$UH20_WORK/m050/proof/d{decks}; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1; cd $UH20_WORK/m050/proof
"$P" $UH20_WORK/m050/r{N}/hardware/verify/dropouts.py $D/P_sil_hh_q50_late/power_thump/P_sil_hh_q50_late.cir $D/P_sil_ch_evm_p/power_thump/P_sil_ch_evm_p.cir {args} > $UH20_WORK/exp/duck/waits/{out}.txt 2>&1
''')
for p,(k,m) in enumerate((("p","phase"),("l","losses"),("g","sags"),("m","meet"),("n","length"),("c","dc"),("d","led"))):
    for i,c in enumerate(C,1): job(f"18{p}0_{k}{i}_{m}",f"{k}{N}_{i}",f'{m} "only=^{c}$"')
for i,c in ((9,"cold, loud, veto late"),(10,"hot, loud, veto late")): job(f"1820_h{i}_sags",f"g{N}_{i}",f'sags "only=^{c}$"')
for i,c in ((1,"hot,"),(2,"cold,")): job(f"1870_s{i}_signs",f"s{N}_{i}",f'signs "only=^{c}"'); job(f"1871_e{i}_edge",f"e{N}_{i}",f'edge "only=^{c}"')
for i in range(3): job(f"1805_r{i}_random",f"r{N}_{i}",f"random={100*i}:{100*i+100}")
for i in range(3): job(f"1890_o{i}_random_old",f"o{N}_{i}",f"random={100*i}:{100*i+100}",41)
print(len(os.listdir(D)),"jobs")
