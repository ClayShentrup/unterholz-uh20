"""play_row.py ROW DROP LEN [F0]: a steady note through a short loss: the note's level at the speaker (a lock-in at F0 over whole 2 ms) before the loss, in the mute, and through the un-mute, which has to be one rise"""
import sys,os,numpy as np
R=sys.argv[1]; Z,L=map(float,sys.argv[2:4]); F=float(sys.argv[4]) if len(sys.argv)>4 else 1000.
p=os.path.expandvars(f"$UH20_WORK/m050/proof/{os.environ.get('FZD','f26')}/{R}/"); z=np.load(p+"power_thump/"+R+".npz"); t=z["t"]; g=z["gb3"]; v=z["vgs"]
fs=96000; a=max(t[0],Z-.4); u=np.arange(a,t[-1],1/fs); y=np.interp(u,t,z["spk"]); n=int(.002*fs); y=y*np.exp(-2j*np.pi*F*u); c=np.r_[0,np.cumsum(y)]; e=2*abs(c[n:]-c[:-n])/n; ue=u[:len(e)]+.001
db=lambda x: 20*np.log10(max(x,1e-9)/ref); ref=np.median(e[(ue>Z-.3)&(ue<Z-.01)]); G=np.interp(ue,t,g); V=np.interp(ue,t,v)
m=np.flatnonzero((ue>Z)&(G>-.05)); on,k=ue[m[0]],m[-1]; off=ue[k]      # the gates at 0 V: the mute; the last moment there: the un-mute begins
gaps=[(ue[m[i]],ue[m[i+1]]) for i in np.flatnonzero(np.diff(m)>1)]
print(f"{R}: the note {ref:.3f} V peak at the speaker; mute lands {1e3*(on-Z):.1f} ms after the mains goes, un-mute begins {off-on:.3f} s later; the switch's VGS at least {V[(ue>Z)].min():.2f} V")
bad=0
if gaps: bad+=1; print("  FAIL  the shunts' gates leave 0 V and come back:",[(round(b,4),round((d-b)*1e3,1)) for b,d in gaps][:5])
q=(ue>on+.02)&(ue<off-.002); j=np.flatnonzero(q)[np.argmax(e[q])]; print(f"  in the mute: at most {db(e[j]):.1f} dB (at {ue[j]:.3f} s), median {db(np.median(e[q])):.1f} dB; highest gate-to-0 {G[q].min():.2f} V")
w=np.flatnonzero((ue>=off-.002)); r=e[w]; top=np.maximum.accumulate(r); fall=20*np.log10(top/np.maximum(r,1e-9)); aud=top>ref*10**(-60/20); f=fall[aud].max() if aud.any() else 0
for x in (-40,-20,-6,-1): 
    i=np.flatnonzero(r>ref*10**(x/20)); print(f"  {x} dB {1e3*(ue[w[i[0]]]-off):.0f} ms after the un-mute begins" if len(i) else f"  never reaches {x} dB")
print(f"  {'PASS' if f<1 else 'FAIL'}  one rise: the level never falls more than {f:.2f} dB on the way up; at the end {db(np.median(r[-2000:])):+.2f} dB"); bad+=f>=1 or db(np.median(r[-2000:]))<-1
print(f"play_row: {bad} FAIL")
