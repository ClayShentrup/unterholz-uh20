"""readset.py NN : the speaker block's full set (mkjobs.py NN), read from its result files alone. One line per scan, then the sum. A scan passes only if its file ends with the tool's own sum, with cases, 0 FAIL,
0 without a result, no control that FAILS, judged by the run tree's own tool. A missing or unfinished file is NOT RUN / RUNNING, never a pass. The scans oNN_* are the OLD circuit: at least one of them must FAIL (the
known hang), or the random scan is too small to show anything."""
import sys,os,re,glob,hashlib
N=sys.argv[1]; H=os.path.expandvars("$UH20_WORK/"); jobs=sorted(set(glob.glob(f"{H}q/new{N}/*.sh")+[p for d in ("todo","run","done","failed","held") for p in glob.glob(f"{H}q/{d}/*.sh") if f"/r{N}/hardware/verify/dropouts.py" in open(p,errors="ignore").read()]),key=os.path.basename)
seen={}; tool=hashlib.sha256(open(f"{H}m050/r{N}/hardware/verify/dropouts.py","rb").read()).hexdigest()[:9]; ok=bad=wait=0; old=[]; tot=[0,0,0]
for p in jobs:
    m=re.search(r"waits/(\S+?)\.txt",open(p).read())
    if m: seen[m[1]]=(os.path.basename(p),re.search(r"\.cir ([^>]*) >",open(p).read())[1].split(".cir ")[-1])
for o,(j,a) in seen.items():
    f=f"{H}exp/duck/waits/{o}.txt"; name=f"{o:8s} {a:38s}"; isold=o.startswith("o"+N)
    if not os.path.exists(f): print("NOT RUN ",name); wait+=1; continue
    t=open(f,errors="ignore").read(); s=re.findall(r"^dropouts: (\d+) FAIL of (\d+) cases, (\d+) without a result.*$",t,re.M); h=re.search(r"judged by (\w+), commit (.+)",t); ctl=len(re.findall(r"^\s+(?:FAIL|STOP)\s+control",t,re.M))
    if not s or not h: print("RUNNING " if os.path.exists(f"{H}q/run/{j}") else "NO RESULT",name,"(no sum at the end of the file)"); wait+=1; q=re.findall(r"^\s+(?:FAIL|STOP)\s.*$",t,re.M); q and print(f"            ALREADY {len(q)} FAIL lines: {q[0].strip()[:200]}"); continue
    F,C,S=map(int,s[-1]); why=[f"{F} FAIL"]*(F>0)+[f"{S} without a result"]*(S>0)+["no cases"]*(C==0)+[f"{ctl} controls FAIL"]*(ctl>0)+[f"judged by {h[1]}, not by r{N}'s {tool}"]*(h[1]!=tool)+["tree with changes"]*("with changes" in h[2]); w=re.search(r"the longest wait[^;\n]*",t)
    if isold: old.append(F); print("OLD     ",name,f"{F} FAIL of {C}, {S} without a result"); continue
    tot=[a+b for a,b in zip(tot,(C,F,S))]; good=not why; ok+=good; bad+=not good
    print("PASS    " if good else "FAIL    ",name,f"{C} cases",("| "+"; ".join(why)) if why else "","| "+w[0][:110] if w else "")
    if not good:
        for l in re.findall(r"^\s+(?:FAIL|STOP)\s.*$",t,re.M)[:3]: print("            ",l.strip()[:260])
print(f"SET {N}: {'PASS' if ok and not bad and not wait and any(old) else 'NOT PASSED'}: {ok} scans pass, {bad} fail, {wait} not finished; {tot[0]} cases, {tot[1]} FAIL, {tot[2]} without a result; tool {tool}; old circuit's hang found: {'yes' if any(old) else 'NO' if old else 'not run yet'}")
