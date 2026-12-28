"""fz.py [RUN..]: the whole final set in proof/fz, one line a row. Silent rows: the speaker's peak in 20 Hz-20 kHz (and raw) at the power-on, the un-mute, the power-off (mute, opening), a quick off and on whole.
Bar 8.67 mV. Loss rows are judged by q/judgez.sh, soft rows by soft_mute.py."""
import sys,os,re,subprocess,numpy as np
from scipy import signal
O=os.path.expandvars(os.environ.get("FZ","$UH20_WORK/m050/proof/fz/")); S=signal.butter(2,[20,20000],btype="band",fs=1e6,output="sos"); BAR=8.67
def load(r):
    f=O+r+"/fz.npy"
    if not os.path.exists(f):
        q=O+r+"/pr.txt"; c="cat '%s'"%q if os.path.exists(q) else "zstd -dc '%s.zst'"%q; p=subprocess.run(["bash","-c","set -o pipefail; "+c+" | awk 'NF>40{print $1,$17,$13,$18-$19,$16}'"],capture_output=True,text=True,check=True).stdout.split("\n"); L=[]
        for l in p:
            try: L.append([float(v) for v in l.split()])
            except ValueError: pass
        d=np.array([l for l in L if len(l)==5]); k=np.concatenate([[True],np.diff(np.maximum.accumulate(d[:,0]))>0]); np.save(f,d[k])
    return np.load(f)
def peak(t,x,a,b,fs=1e6):
    k=(t>=a-.05)&(t<=b); tu=np.arange(max(a-.05,t[0]),b,1/fs); v=np.interp(tu,t[k],x[k]); y=signal.sosfilt(S,v-v[0]); m=tu>=a; return abs(y[m]).max()*1e3,abs(v[m]).max()*1e3
def main():
    rows=sys.argv[1:] or sorted(f[:-4] for f in os.listdir(O) if re.match(r"[NP]_(idle|sil|on|quick(?!loud)).*\.log$",f)); bad=0
    print(f"{'run':18s} {'stamp':38s} speaker peaks, mV band-passed (raw)")
    for r in rows:
        L=open(O+r+".log").read(); st=re.search(r"STAMP tree=(\S+ \S+).*?(overrides=\S+)",L); cmd=subprocess.run(f"grep -h ' {r} ' $UH20_WORK/q/*/*{r}.sh $UH20_WORK/q/held/rest/*{r}.sh 2>/dev/null | tail -1",shell=True,capture_output=True,text=True).stdout
        if not os.path.exists(O+r+"/pr.txt") and not os.path.exists(O+r+"/fz.npy"): print(f"  FAIL  {r}: NO RESULT"); bad+=1; continue
        d=load(r); t,x,gb,vg,p1=d.T; T=float(re.search(r"toff=(\S+)",cmd)[1]); dr=re.search(r"drop=([\d.]+):([\d.]+)",cmd); end=float(re.search(r"tend=(\S+)",cmd)[1]); w=[]
        if t[-1]<min(end,1e9)-2e-3: print(f"  FAIL  {r}: stopped at {t[-1]:.4f} of {end} s, NO RESULT"); bad+=1; continue
        cl=lambda a: next((float(z) for z in t[(t>a)&(vg>3)]),None)
        ev=dr and float(dr[1]) or min(T,end); k0=(t>ev-.05)&(t<ev); live=bool(k0.any() and vg[k0].min()>6 and gb[k0].max()<-8)   # before the event the switch is closed and the shunts are off: a muted amp proves nothing
        if not live: print(f"  FAIL  {r}: muted before the event (VGS {vg[k0].min():.1f}, shunt gates {gb[k0].max():.1f} V), NO RESULT"); bad+=1; continue
        w.append(("on",0.05*0+1e-6,1.0)); u=cl(.5); w.append(("un-mute",max(u-.05,1.0) if u else 1.0,(u or 1.8)+.6))
        if dr:
            a,g=map(float,dr.groups()); back=[float(z) for z in t[(t>a+g+.5)&(gb<-12)][:1]]
            if not back or back[0]>t[-1]-.5: print(f"  FAIL  {r}: still muted at the run's end, NO RESULT"); bad+=1; continue
            w.append(("un-mute again",back[0]-.05,back[0]+.5))
            w+=[("off",a,a+g),("on again",a+g,a+g+1.0),("the rest",a+g+1.0,t[-1])]
        elif T<end:
            op=[float(z) for z in t[(t>T)&(vg<3)][:1]]; w.append(("off: mute",T,op[0] if op else t[-1]))
            if op: w.append(("opening",op[0],t[-1]))
        res=[(n,*peak(t,x,a,b)) for n,a,b in w if b>a+1e-4]; ok=all(q<=BAR for _,q,_ in res) and st and st[1].endswith("clean") and st[2]=="overrides=none" and bool(re.search(r"STAMP .*corner=\S*dropout:2;.*restload:v1[;\s]",L)); bad+=not ok
        print(f"  {'PASS' if ok else 'FAIL'}  {r:18s} {(st[1]+' '+st[2]) if st else '?':48s} "+"  ".join(f"{n} {q:.2f} ({z:.2f})" for n,q,z in res),flush=True)
    print(f"fz: {bad} FAIL of {len(rows)}")
if __name__=="__main__": main()
