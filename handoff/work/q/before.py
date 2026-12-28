"""before.py FOLDER ROW.. : was the amp PLAYING (un-muted, the switch closed) when the event came? From fz.npy (t, spk, mute gate, switch VGS, P1's line; whole run): over the 50 ms before the event the
mute gate stays under -8 V (it rests at -15 V, the shunts let go below -3 V) and the switch's VGS over 6 V. The event is read from the row's own stamp. Not so: VOID, neither passed nor failed.
(2026-12-27) A mute that lands in a running one: the switch closed before the event and the shunts not yet let go (gate over -8 V). That is a case of its own, not VOID. It passes if the switch opens
after the event and what reaches the speaker from the event on stays inside the limits of every other opening: in silence, or with the shunts shut throughout (gate never under -0.25 V), the click bar, 8.67 mV from 20 Hz to
20 kHz; with the note coming through, from 6 ms after the gate has turned, above 500 Hz, the larger of 8.67 mV and 55 dB under the loudest since the event (R151). Plant: P_hh_openplant:inmute (the mute's LED open, so the switch opens on an open amp; ':inmute' has the row judged by these limits though it was playing): must FAIL."""
import sys,re,os,numpy as np
from scipy.signal import butter,sosfiltfilt
def inmute(z,T):
    t=z[:,0]; u=np.arange(T-.3,t[-1],5e-6); s,g,v=(np.interp(u,t,z[:,k]) for k in (1,2,3)); o=np.flatnonzero((v<1)&(u>T))
    if not len(o): return False,"THE SWITCH NEVER OPENS"
    o=o[0]; e=np.searchsorted(u,T); m=e+np.argmin(g[e:o]); low=g[m]; quiet=low>-.25 or np.abs(s[e:]).max()<.05; f=lambda n,w,k: sosfiltfilt(butter(n,w,k,fs=2e5,output="sos"),s)
    if quiet: x=np.abs(f(2,[20,20000],"band"))[e:].max()*1e3; lim=8.67; w="20 Hz to 20 kHz from the event on"
    else: x=np.abs(f(4,500,"high"))[m+1200:].max()*1e3; lim=max(8.67,1e3*np.abs(s[e:m+1200]).max()*10**(-55/20)); w="above 500 Hz from 6 ms after the gate turns"
    return x<=lim,f"the gate at most {-low:.2f} V under ground, the switch open {(u[o]-T)*1e3:.0f} ms after the event and {(u[o]-u[m])*1e3:.0f} ms after the gate's lowest; {x:.2f} mV at the speaker, {w}, limit {lim:.2f}"
F=sys.argv[1]; bad=fail=0; n=0
for r in sys.argv[2:]:
    r,_,force=r.partition(":")
    d=os.path.expandvars(f"$UH20_WORK/m050/proof/{F}/"); s=next((l for l in open(d+r+".log",errors="ignore") if "stim=" in l),""); st=s.split("stim=")[1].split()[0] if s else ""
    m=re.search(r"mains:drop:([\d.]+)",st) or re.search(r"fault:([\d.]+)",st) or re.search(r"mains:off:([\d.]+)",st)
    if not os.path.exists(d+r+"/fz.npy"): print(f"  VOID  {r}: no summary of the whole run"); bad+=1; continue
    z=np.load(d+r+"/fz.npy"); t=z[:,0]
    if not m or float(m[1])>=t[-1]: print(f"  -     {r}: no event inside the run ({st})"); continue
    T=float(m[1]); k=(t>T-.05)&(t<=T); n+=1; g=z[k,2].max(); v=z[k,3].min(); un=t[np.flatnonzero((z[1:,2]<=-3)&(z[:-1,2]>-3)&(t[1:]<T))]; ok=k.sum()>5 and g<-8 and v>6; bad+=not ok
    if v>6 and (g>=-8 or force) and k.sum()>5:
        bad-=not ok; ok,say=inmute(z,T); fail+=not ok; print(f"  {'PASS' if ok else 'FAIL'}  {r}: a mute that lands in a running one, event at {T:.4f} s: {say}"); continue
    print(f"  {'PASS' if ok else 'VOID'}  {r}: before the event at {T:.4f} s the mute gate at most {g:.2f} V, the switch's VGS at least {v:.2f} V; un-muted "+(f"{T-un[-1]:.2f} s before" if len(un) else "NEVER"))
print(f"before: {bad} VOID, {fail} FAIL of {n} rows with an event"); sys.exit(bool(bad or fail))
