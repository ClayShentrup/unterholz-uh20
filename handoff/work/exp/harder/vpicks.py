"""HARDER IS NEVER QUIETER in volts (COMMON.md 334): 16 real picks (4 per recording, cut as Hanwell's picks.py cuts them: 5 ms before the onset) at their own level in the recording -12 to +12 dB in 3 dB steps, and the family's 12 synthetic ones (A2, D3, E4, E5 chord; soft, medium, hard) likewise.
Every pick starts at the same place in the loudness blocks (1.2 s apart). bank() -> stream (full scale = 1.6 V), positions, peaks in V per pick and level."""
import os,json,numpy as np,soundfile as sf
FS=48000; VFS=1.6; ST=list(range(-12,13,3)); REF=os.path.expandvars("$UH20_WORK/exp/harder/refs_full/")      # whole recordings, made by refs.sh from the four public Opus files. The owner's own runs cut the picks from the WAV masters, so single readings may differ a little
RECS=dict(puzzle="the-puzzle-remains-lead",red="red-rocks-riff",shape="shape-of-the-almost-rhythm",chorus="shape-of-the-almost-chorus-lead")
def real(n=4):
    out=[]
    for r,rec in RECS.items():
        y,fs=sf.read(REF+rec+".wav"); assert fs==FS; y=y if y.ndim==1 else y[:,0]; h=240; e=np.sqrt(np.array([np.mean(y[i:i+h]**2) for i in range(0,len(y)-h,h)]))+1e-7; pk=e.max(); on=[]
        for i in range(8,len(e)-100):
            a,b=e[i-8:i-1].mean(),e[i:i+3].max()
            if b>.25*pk and b>3.0*a and (not on or i-on[-1][0]>12): on.append((i,b/a))
        o=[]
        for j,(i,q) in enumerate(on):
            nx=on[j+1][0] if j+1<len(on) else len(e); L=min(nx-i,160)*h/FS
            if L>.22: o.append((min(L,.6)*min(q,20),i*h/FS,y[i*h-240:i*h-240+int(min(L,.8)*FS)]))
        o.sort(key=lambda q:-q[0])
        for _,t,s in o[:n]: w=np.array(s,float); k=144; w[-k:]*=np.linspace(1,0,k); w[:24]*=np.linspace(0,1,24); out.append((f"{r} {t:.2f} s",w))
    return out
def synth():      # the suite's ladder: A2, D3, E4 and an E5 chord, soft, medium, hard, as the family uses them (peaks at +12 dB .32 to 3.18 V)
    import sys; sys.dont_write_bytecode=True; sys.path.insert(0,os.path.expandvars("$UH20_WORK/m050/pre/tools")); import amp_sanity as A_
    x,ons=A_.onset_stimulus(False); x=np.asarray(x,float); o=[]
    for n,q in ons:
        if " s" in n and n.split()[-1]=="s": continue
        w=x[q-240:q+int(.795*FS)].copy(); w[-144:]*=np.linspace(1,0,144); w[:24]*=np.linspace(0,1,24); o.append((n,w))
    assert len(o)==12,[n for n,_ in o]; return o
def bank(which="all",steps=ST):
    R=real(); A=(R if which!="synthetic" else [])+(synth() if which!="real" else []); o=[np.zeros(FS//2,"f4")]; n=FS//2; pos={}; V={}
    for k,w in A:
        pos[k]=[]; V[k]=[abs(w).max()*VFS*10**(s/20) for s in steps]
        for s in steps: pos[k].append((n+240,len(w)-240)); b=np.zeros(57600*(1+(len(w)>50000)),"f4"); b[:len(w)]=w*10**(s/20); o.append(b); n+=len(b)
        o.append(np.zeros(19200,"f4")); n+=19200
    return np.concatenate(o),pos,V
if __name__=="__main__":
    x,pos,V=bank(); print(f"{len(pos)} picks, {len(x)/FS:.0f} s, peak {abs(x).max():.2f} of full scale; starts in the 2 ms blocks {({q%96 for P in pos.values() for q,L in P})}"); [print(f"  {k:36s} {v[0]:.2f} to {v[-1]:.2f} V, {pos[k][0][1]/FS:.2f} s") for k,v in V.items()]
