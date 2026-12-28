"""what a lower top of Drive loses: played distortion (percent, Rindu's render_samples.py measure) and loudness on the four public guitar recordings, and the thirds, against today's Drive 10 and v0.4.1's at the same sound.
topcost.py CLI 'name|k v k v|ENV=x ENV=y' ..   (each a candidate for what Drive 10 becomes)"""
import sys; from match5 import *; from old041 import sound; from scipy.signal import stft; from scipy.ndimage import uniform_filter1d; import pyloudnorm as pl
R=os.path.expandvars("$UH20_WORK/m050/pre/docs/play/recordings/"); PART=dict(puzzle="the-puzzle-remains-lead",shape="shape-of-the-almost-rhythm",chorus="shape-of-the-almost-chorus-lead",red="red-rocks-riff")
def pd(x,y):
    n=min(len(x),len(y)); f,_,X=stft(x[:n],48000,nperseg=4096); Y=stft(y[:n],48000,nperseg=4096)[2]; m=lambda q:uniform_filter1d(q,25,axis=1,mode="constant")
    c=Y*np.conj(X); S=m(np.abs(Y)**2); lin=(m(c.real)**2+m(c.imag)**2)/(m(np.abs(X)**2)+1e-13); g=np.maximum(f,1.); w=(12194**2*g**4/((g**2+20.6**2)*np.sqrt((g**2+107.7**2)*(g**2+737.9**2))*(g**2+12194**2)))**2; b=(f>60)&(f<12000)
    return 100*np.sqrt(((S-lin)*w[:,None])[b].sum()/(S*w[:,None])[b].sum())
F=1000*2.**(np.arange(-11,11)/3)
def thirds(y): f,P=welch(y,FS,nperseg=8192); return np.array([10*np.log10(P[(f>=c/2**(1/6))&(f<c*2**(1/6))].sum()+1e-20) for c in F])
from scipy.signal import welch
cli=sys.argv[1]; CAND=[(a.split("|")+["",""])[:3] for a in sys.argv[2:]]; t=tempfile.mkdtemp(prefix="uh_tc_"); M=pl.Meter(48000); X={}
CTX=[("default tone",dict(volume=5,treble=4.4,middle=8.2,bass=5.1,master=7.8)),("default tone, Clip 10",dict(volume=5,treble=4.4,middle=8.2,bass=5.1,master=7.8,clip=10)),("sample 26's tone",dict(volume=5,treble=3.4,middle=10,bass=3.4,master=8.5,sag=4)),("Volume 7.5",dict(volume=7.5,treble=5,middle=5,bass=5,master=7.5)),("all level knobs 10",dict(volume=10,treble=5,middle=5,bass=5,master=10)),("Treble 10, Bass 0, Middle 10, Volume and Master 10",dict(volume=10,treble=10,middle=10,bass=0,master=10))]
try:
    for k,n in PART.items(): subprocess.run(["ffmpeg","-loglevel","error","-y","-i",R+n+".opus","-t","30","-ac","1","-ar","48000","-c:a","pcm_f32le",f"{t}/{k}.wav"],check=True); X[k]=sf.read(f"{t}/{k}.wav",dtype="float32")[0]
    for l,c in CTX:
        s=dict({k:0. for k in KN},**dict(BASE,drive=10,**c)); print(f"{l}: distortion % puzzle / shape / chorus / red, loudness against today's Drive 10 (LU), thirds within 20 dB of the loudest: largest rise and fall",flush=True); ref=None
        for n,z,e,b in [("today's Drive 10",s,{},cli),("v0.4.1 at the same sound",sound(s)[0],{},C41),("v0.4.1 at the same digits",s,{},C41)]+[(n,dict(s,**dict(zip(k.split()[::2],map(float,k.split()[1::2])))),dict(q.split("=") for q in e.split()),cli) for n,k,e in CAND]:
            Y={k:ren(b,x,z,1,t,e) for k,x in X.items()}; D=[pd(x,Y[k]) for k,x in X.items()]; L=[M.integrated_loudness(Y[k]) for k in X]; H=[thirds(Y[k]) for k in X]
            if ref is None: ref=(L,H)
            dl=np.subtract(L,ref[0]); lo,hi=0,0
            for h,r,q in zip(H,ref[1],dl): u=r>r.max()-20; d=(h-q-r)[u]; lo,hi=min(lo,d.min()),max(hi,d.max())
            print(f"  {n:34s} "+" / ".join(f"{v:5.1f}" for v in D)+"  | "+" / ".join(f"{v:+5.1f}" for v in dl)+f"  | {hi:+.1f} {lo:+.1f} dB",flush=True)
finally: shutil.rmtree(t)
print("DONE")
