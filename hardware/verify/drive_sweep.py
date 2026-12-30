"""drive_sweep.py WALK.npz T0 T1 OUTDIR: a fast Drive move while a chord rings, in the engine and in ngspice.

(v0.5, the knob walks' Drive bursts) The engine renders the walk's input over [T0, T1] (a 20 ms fade-in) with the walk's own Drive moves
(the CLI's 64-sample handling) and records, per sample, the circuit's Drive position d (after the knob's glide) and the speaker voltage.
rhythm.py's netlist is then written at the starting setting and every Drive-dependent element is replaced by its time-varying form,
driven by that same d(t): DRV-P's two legs (RP1, RP2), DRV-B's pan and DRV-O's gain (BBLD: dw, dop) and DRV-T's threshold
(VTHA, ahead of its 10k / 1u), each module at the rotation d(t) is (pots.py). At Volume 5 the bass trim and the Q3 pad do not move with Drive. ngspice runs the
transient at 2.6 us; both speakers are compared as the energy above 4 kHz in 2 ms frames, re each one's own level over the window.
WALK.npz: a knob walk saved by amp-sanity's walk reproducer (x, sr, moves). The engine probe is drive_traj (hardware/verify/build.sh,
stamped). Needs ngspice with XSPICE (filesource)."""
import sys, os, re, json, math, subprocess, numpy as np
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "spice")); import rhythm, pots
sys.path.insert(0, os.path.join(H, "..", "..", "tools")); from check_fresh import assert_fresh
from scipy.signal import butter, sosfilt, resample_poly

def hf_profile(y, sr, t0):
    h = sosfilt(butter(4, 4000.0, "hp", fs=sr, output="sos"), y); n = int(0.002 * sr); k = len(h) // n
    hf = 10 * np.log10(np.mean(h[:k * n].reshape(k, n) ** 2, 1) + 1e-30); lvl = 10 * np.log10(np.mean(y ** 2) + 1e-30)
    return t0 + np.arange(k) * 0.002, hf - lvl

def main():
    wf, T0, T1, od = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]; os.makedirs(od, exist_ok=True)
    probe = os.path.join(H, "drive_traj"); assert_fresh(probe)
    d = np.load(wf); sr = int(d["sr"]); x = d["x"].astype(float); mv = json.loads(str(d["moves"]))
    ev = sorted((float(k.split("@")[1]), float(v)) for k, v in mv.items() if k.startswith("drive@"))
    d0 = [v for t, v in ev if t < T0]; d0 = d0[-1] if d0 else float(mv.get("drive", 0))
    xs = x[int(T0 * sr):int(T1 * sr)].copy(); nf = int(0.02 * sr); xs[:nf] *= np.linspace(0, 1, nf)
    xs.astype(np.float32).tofile(f"{od}/in.f32")
    with open(f"{od}/moves.txt", "w") as f:
        f.write(f"drive -1 {d0}\n")
        for t, v in ev:
            if T0 <= t < T1: f.write(f"drive {t - T0:.6f} {v}\n")
    subprocess.run([probe, f"{od}/in.f32", f"{od}/moves.txt", str(sr), f"{od}/eng.txt"], check=True)
    eng = np.loadtxt(f"{od}/eng.txt"); dd, spk_e = eng[:, 0], eng[:, 1]
    # the netlist at the start, then its Drive-dependent elements as functions of d(t)
    base = dict(volume=5, treble=4.385631, middle=8.2334, bass=5.1239, presence=5, jubilee=0, master=7.841, drive=d0, tstart=0.0)
    out = os.path.abspath(f"{od}/spice.txt"); net = rhythm.netlist(1.0, base, out)
    t = np.arange(len(dd)) / sr
    # (2026-12-16) the modules as built (pots.py) at the rotation each sample's d is: DRV-P's share, DRV-B's pan, DRV-O's gain, DRV-T's threshold
    kr = np.array([pots.drive_knob_for(q) for q in dd])
    dv = np.array([pots.drv_share(k) for k in kr]); dw = np.array([pots.blend_frac(k) for k in kr])
    dop = np.array([pots.dop(k) for k in kr]); vth = np.array([pots.thr(k) for k in kr])
    def src(name, node, col):
        # (2026-12-16) the table runs two samples past tstop, holding its last value: XSPICE's filesource starts its table again from
        # t = 0 once time passes the last row, so a table that ended one sample before tstop stepped every source back to its first
        # value in the last 23 us, and ngspice stopped there ("Timestep too small" at the J201, Dec 3's sweeps 24 us short of tstop)
        tx = np.concatenate([t, t[-1] + np.array([1.0, 2.0]) / sr]); cx = np.concatenate([col, [col[-1], col[-1]]])
        np.savetxt(f"{od}/{name}.txt", np.column_stack([tx, cx]), fmt="%.9g")
        return f"A{name} %v([{node}]) M{name}\n.model M{name} filesource (file=\"{od}/{name}.txt\" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)"
    vin = xs * 1.6   # the engine's input calibration (involts 1.6)
    lines = [src("cin", "in", vin), src("cdv", "cdv", dv), src("cdw", "cdw", dw), src("cdop", "cdop", dop), src("cvth", "cvth", vth)]
    net = re.sub(r"^VIN in 0 .*$", "\n".join(lines[:1]), net, flags=re.M)
    net = re.sub(r"^RP1 dp dw .*$", f"BRP1 dp dw I=V(dp,dw)/({pots.RE:g}+{pots.R_DRV:g}*(1-V(cdv)))", net, flags=re.M)
    net = re.sub(r"^RP2 dw dbot .*$", f"BRP2 dw dbot I=V(dw,dbot)/({pots.RE:g}+{pots.R_DRV:g}*V(cdv))", net, flags=re.M)
    net = re.sub(r"^VTHA lthsrc 0 DC .*$", "BTHA lthsrc 0 V=V(cvth)", net, flags=re.M)
    net = re.sub(r"^BBLD bdx 0 V=.*$", "BBLD bdx 0 V=V(rf1)+(1-V(cdw))*(V(b1c)-V(rf1))-V(cdw)*V(cdop)*(V(bd)-V(rfd))", net, flags=re.M)
    for k in ("BRP1", "BRP2", "BTHA", "BBLD", "Acin"): assert k in net, k
    net = net.replace(".control", "\n".join(lines[1:]) + "\n.control", 1)
    net = re.sub(r"^\.tran .*$", f".tran 2.6u {len(dd) / sr:.6f} 0 2.6u", net, flags=re.M)
    open(f"{od}/sweep.cir", "w").write(net)
    r = ngrun.run(f"{od}/sweep.cir")
    if not os.path.exists(out): print(r.stdout[-3000:], r.stderr[-3000:]); raise SystemExit("ngspice failed")
    s = np.loadtxt(out); ts, vout = s[:, 0], s[:, 2 * 3 + 1]   # wrdata: (t, v) pairs; the 4th is v(out)
    spk_s = np.interp(t, ts, vout)
    for nm, y in (("engine", spk_e), ("ngspice", spk_s)):
        tt, p = hf_profile(y, sr, T0); np.save(f"{od}/hf_{nm}.npy", np.column_stack([tt, p]))
    te, pe = np.load(f"{od}/hf_engine.npy").T; tsp, ps = np.load(f"{od}/hf_ngspice.npy").T
    print("time    d      engine  ngspice   (HF > 4 kHz in 2 ms frames, dB re the speaker's level over the window)")
    for k in range(len(te)):
        print(f"{te[k]:.3f} {dd[min(len(dd) - 1, int((te[k] - T0) * sr))]:6.2f}  {pe[k]:7.1f} {ps[k]:7.1f}")
    lvl = lambda y: 20 * np.log10(np.sqrt(np.mean(y ** 2)))
    print(f"speaker level over the window: engine {lvl(spk_e):.2f} dBV, ngspice {lvl(spk_s):.2f} dBV; residual {20 * np.log10(np.sqrt(np.mean((spk_e - spk_s) ** 2)) / np.sqrt(np.mean(spk_s ** 2))):.1f} dB")

if __name__ == "__main__": main()
