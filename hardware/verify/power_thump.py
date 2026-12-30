"""Power-on, power-off and mains-dropout transients in ngspice: rhythm.py's whole netlist on supply.py's real supply
(supply=rheo, the old v0.3 rheostat element at 0: esag=0; Sag the v0.5 knob as rhythm.py builds it), the LM3886 on its live rails and
muted by its pin 8, the speaker behind the speaker switch (power05 follow-up: spk_switch.py's MOSFET pair and VOM1271, as parts; a relay
until then), and supply.protection() (the AC sense, the timing node, the reference's fast start, the mute, the switch's drive and the DC
detector), everything discharged at t = 0 (uic). The mains feeds the transformer from t = 0 and is
cut (in 0.1 ms) at TOFF (power-off), or, with drop=T:D, cut at T for D seconds and restored (a dropout, a quick off and on).
The parts' supplies follow the reservoirs: the 18 V supply, the pair's +/-15 V regulators and (combo-ss, 2026-12-15) the small-signal
+/-15 V (VCC15 / VEE15: LM317 / LM337 from the reservoirs, supply.py SUPPLY_LOADS), each with 2 V dropout (2026-12-14: LAUT's and
SUMME's mutes are their pots' own modules, with no gate drive). Until 2026-12-15 VCC15 / VEE15 stayed ideal through every power event,
so B3's gate resistor kept -15 V while the board was dead: rail15=0 restores that, as a diagnostic only (it
prints a warning, and its figures are not power-event results). NOT modelled (approximations): the other op-amp macros' fixed rails (the OPA2197 /
OPA2134 stages are ideal from t = 0), the DC references and the controller's DACs (constant from t = 0), the LM3886's own under-voltage
protection (an extra hold the data sheet describes but does not quantify).
Reported per phase: the speaker (after the switch) and the LM3886's output (before it): peak, and DC (mean over 20 ms) 100 ms after the
event and after the switch closes (a 100 ms window from 50 ms after it closes, or the phase's last 100 ms); the AMP jack (the netlist's jack node,
after the speaker switch: 19.1k / 1k, RLD and JJK, rhythm.jack(); 2.4 V peak = 0 dBFS) and the REC jack (that through the engine's cab simulator) peaks; the switch's, the mute's and the reference
switch's times. The switch counts as closed once its gates reach VGS 4.5 V (softsw: the CSD19536KCS's fitted card at 3.2 mOhm there,
2.5 at 6 V) and open once they fall under 1.0 V (under its VGS(th) minimum, 2.1 V at 25 C, moved along Fig. 4-6 to 150 C: 1.1 V):
'relay' in the report is the switch; the output's peak in the 1 ms after it opens is listed. power_order.py reads the run's .npz for
the order of the mute and the switch, the gates' time in the linear region and the band-passed speaker peaks.
before=1: the circuit before power05 (no fast start, the mute pin's 22k straight to -V, no speaker switch; the protection's other parts stay, unconnected to the signal) on the same models.
vto=V: both J177s' pinch-off at V volts (data sheet 0.8..2.5; the card 1.5), BETA the weakest the data sheet allows there.
bf=min|max: the protection's transistors at their sheets' lowest / highest gain; prot=cold|hot: 0 C with the lowest gain / 70 C with the highest
and every sheet-maximum leakage built in; vz=lo|hi: its zeners at their sheet's ends (spice/power.py).
sig=A:F:T0[:T1]: a sine of A volts at F Hz at the input from T0 on (until T1) (playing through the protection).
level=V: a driven run's level at the speaker, V rms, as the engine gives it for the setting (within 1.5 dB, or the run gives no result: a muted amp is always quiet).
probe=FILE:VECS: a second wrdata of VECS to FILE (one time column); saveonly=1: ngspice keeps only the written vectors. clamps=1: every op-amp's
input-clamp current (R096: at most 1 mA in any power event, none while the path is live).
di=FILE:T0:S0:DUR[:G]: a recording at the input from T0 (its S0..S0+DUR s, x G at the engine's 1.6 V per full scale; FILE under
tests/reference/signals or absolute).
chord=A:T0[:T1]: strummed E major chords (E2 B2 E3 G#3 B3 E4, 8 ms apart, each string A/6 V, 0.4 s decay) every 0.5 s from T0 (to T1).
fault=T:V: the LM3886's output stuck at V volts from T on (a failed amp: the DC detector's test).
Each phase prints the speaker peak band-passed 20 Hz-20 kHz against the bar (20 dB over the idle hiss at the speaker), raw beside it.
order=p|n[:S[:X]]: the +/-15 V rails out of step (p: + first up and first down; n: the reverse); und=1: the detector's LM393Bs sink
where their sheet leaves the output unspecified; nospk=1|R: no speaker plugged in (or R across the switch's speaker side); plug=T:in|out: the speaker plugged in / pulled out at T (contact over 1 ms); vos=V: the LM3886's offset at V (SNAS091C 10 mV max).
corner=NAMES (2026-12-17, the s13 corner design, ported by hand from treeL3h): build at the named tolerance corners (supply.TOL_CORNERS:
res-20, res+20, mains108, mains132, load-min, load-8; comma-separated), lm3886q=typ|max|low the LM3886's quiescent corner; both stated
in the deck ("* corner") so the stamp stays real (mains=0.9 / 1.1 are mains108 / mains132). The real-supply rails, the mains events,
sig= and fault= are the builder's own arguments ("* stimulus" lines); every option is the builder's
(spice/power.py power.deck): this script adds only analysis cards. rail15=0: the small-signal +/-15 V ideal through the event (tree_S's behaviour until this port; a diagnostic only).
mkstuck=T:V: the make-up op-amp's output stuck at V volts from T on (a single fault ahead of the DC-coupled gate 1).
ledopen=1: the mute's optocoupler LED open from the start (a single fault).
muteoff=T: every mute held off from T on (the ride-through windows' runs, not a power-off result).
usage: power_thump.py label [k=v knobs] [pair=NAME hold=A:F:T0 muteoff=T ramp=T0:T1:M1 order=p|n[:S[:X]] und=1 nospk=1|R plug=T:in|out corner=NAMES lm3886q=C rail15=0 toff=6 tend=7 dt=20u mains=1.0 xf=PART drop=T:D fault=T:V sig=A:F:T0[:T1] chord=A:T0[:T1] vto=V bf=B before=1 tree=PATH]
SPDX-License-Identifier: AGPL-3.0-or-later"""
import sys, os, re, subprocess, numpy as np
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
H = os.path.dirname(os.path.abspath(__file__))
lab = sys.argv[1]
args = dict(a.split('=', 1) for a in sys.argv[2:])
TREE = os.path.expanduser(args.pop('tree', os.path.join(H, '../..')))
TOFF = float(args.pop('toff', 6)); TEND = float(args.pop('tend', 7)); DT = args.pop('dt', '20u')
DROP = args.pop('drop', None); FAULT = args.pop('fault', None); BEFORE = int(args.pop('before', 0)); SIG = args.pop('sig', None); VTO = args.pop('vto', None)
BF = args.pop('bf', None); PROT = args.pop('prot', None); VZ = args.pop('vz', None); CHORD = args.pop('chord', None); MAINS = float(args.pop('mains', 1.0))   # the mains as a fraction of nominal (0.9 = -10 %)
CORNER = args.pop('corner', None); IQC = args.pop('lm3886q', None); RAIL15 = int(args.pop('rail15', 1))   # (2026-12-17) the corner design
# (2026-12-17, the power.deck port) the treeL3h options, now builder arguments (spice/power.py), and the analysis-only probe= / saveonly=
ORDER = args.pop('order', None); VOS = args.pop('vos', None); NOSPK = args.pop('nospk', None); PLUG = args.pop('plug', None); DI = args.pop('di', None)
UND = args.pop('und', None); DROPOUT = float(args.pop('dropout', 2.0)); REST_V = float(args.pop('rest_v', 10.0)); HOLD = args.pop('hold', None); MOFF = args.pop('muteoff', None); RFM = args.pop('refmute', None); LEDOPEN = int(args.pop('ledopen', 0)); MKS = args.pop('mkstuck', None)
LEVEL = args.pop('level', None); PROBE_ = args.pop('probe', None); SAVEONLY = int(args.pop('saveonly', 0)); CLAMPS = int(args.pop('clamps', 0))
RAMP = args.pop('ramp', None); PAIR = args.pop('pair', None); OUTSIG = args.pop('outsig', None)   # (from treeL3h) outsig= is its name for hold=
HOLD = HOLD or OUTSIG
sys.path.insert(0, os.path.join(TREE, 'hardware/spice')); os.chdir(os.path.join(TREE, 'hardware/spice'))
import rhythm, supply, power
XF = args.pop('xf', None)
kn = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=0, sag=0)
kn.update({k: float(v) for k, v in args.items()})
if PAIR: kn['pair'] = PAIR   # rhythm.PAIRS' named corners (card, edge, edge_r, edge_lo, edge_hi)
D = os.path.join(os.environ.get('TMPDIR', '/tmp'), 'power_thump'); os.makedirs(D, exist_ok=True)
out = os.path.join(D, f'{lab}.txt'); cir = os.path.join(D, f'{lab}.cir')
# (2026-12-17, the stamp ruling) every circuit line comes from the builder, spice/power.py (power.deck, registered with ngrun):
# the corner, the real-supply mode, the mains and the circuit variants are its arguments; the events are its "* stimulus" lines.
# This script adds only analysis cards (.tran, wrdata) below.
if CORNER: kn['corner'] = CORNER
if IQC: kn['lm3886q'] = IQC
if not RAIL15:
    print(f"WARNING {lab}: rail15=0, the small-signal +/-15 V ideal through the power event: a diagnostic, not a power-event result", flush=True)
t0_, t1_ = 0.0, 1e9
sig_ = None
if SIG and not CHORD:
    sp_ = list(map(float, SIG.split(':'))); sig_ = (sp_[0], sp_[1], sp_[2], sp_[3] if len(sp_) > 3 else 1e9); t0_, t1_ = sig_[2], sig_[3]
chord_ = None
di_ = None
if DI:
    p_ = DI.split(':'); di_ = (p_[0], *map(float, p_[1:])); t0_, t1_ = di_[1], di_[1] + di_[3]
plug_ = None
if PLUG:
    tp_, how_ = PLUG.split(':')[:2]; tp_ = float(tp_); plug_ = (tp_, how_)
if CHORD:
    sp_ = list(map(float, CHORD.split(':'))); chord_ = tuple(sp_); t0_ = sp_[1]; t1_ = sp_[2] if len(sp_) > 2 else 1e9; SIG = f"{sp_[0]}:0:{t0_}"
n = power.deck(kn, out, rail15=bool(RAIL15), mains=MAINS, xf=XF, toff=None if DROP or RFM else TOFF, drop=tuple(map(float, DROP.split(':'))) if DROP else None,
               ramp=tuple(map(float, RAMP.split(':'))) if RAMP else None, before=bool(BEFORE), vto=float(VTO) if VTO else None, bf=BF, prot=PROT, vz=VZ, sig=sig_, chord=chord_,
               fault=tuple(map(float, FAULT.split(':'))) if FAULT else None, di=di_, plug=plug_, order=ORDER, und=UND,
               vos=float(VOS) if VOS else None, nospk=float(NOSPK) if NOSPK else None, dropout=DROPOUT, rest_v=REST_V,
               hold=tuple(map(float, HOLD.split(':'))) if HOLD else None, muteoff=float(MOFF) if MOFF else None, refmute=float(RFM) if RFM else None, ledopen=bool(LEDOPEN), mkstuck=tuple(map(float, MKS.split(':'))) if MKS else None)
if DI:   # the recording's level, for the playing report below
    SIG = f"{di_[0]}:0:{t0_}:{t1_}"
def sub(pat, rep, s, cnt=1):
    # (2026-12-17) every edit must find exactly what it edits, or the run fails here (an explicit raise: python -O drops asserts)
    s2, k = re.subn(pat, rep, s)
    if k != cnt: raise SystemExit(f"power_thump.py: an edit matched {k} times, not {cnt}: {pat[:120]}")
    return s2
n = sub(r"\.tran [^\n]*", f".tran {DT} {TEND} 0 {DT} uic", n)   # the solver options: rhythm.SOLVER, in the netlist ahead of this line
FS_G, FS_S = ("v(prjg)", "v(prsw)") if "\nJRS " in n else ("v(prt)", "v(rfa)")   # (pairdc round 4) no fast start with the common-mode reference: its columns repeat prt / rfa
n = re.sub(r"wrdata \S+ [^\n]*", f"wrdata {out} v(out) v(spk) v(rp) v(rn) v(dd) v(mv) v(prt) i(VRC) v(lmm) {FS_G} v(rfa) {FS_S} v(m8p) v(prdc) v(pin) v(pinm) v(prqbb) {'v(prlb) v(prlb)' if BEFORE else 'v(xspk.g) v(xspk.s)'} v(jack) v(gb3) v(lpo){' v(prdt) v(prfq) v(vcc15) v(vee15)' if ' prdt ' in n else ''}", n)   # before=1: no switch (VGS reads 0, closed throughout)
if PROBE_:   # (from treeL3h) probe=FILE:VECS: a second wrdata of the vectors VECS (space-separated) to FILE, one time column (analysis only)
    pf_, pv_ = PROBE_.split(':', 1)
    n = sub(r"(\nwrdata [^\n]*)", lambda m: m.group(1) + f"\nset wr_singlescale\nwrdata {pf_} {pv_}", n)
if SAVEONLY:   # (from treeL3h) saveonly=1: ngspice keeps only the vectors the wrdata lines write; i(V) is saved as V#branch (analysis only)
    vs_ = []
    for m in re.finditer(r"\nwrdata \S+ ([^\n]*)", n):
        for v in m.group(1).split():
            q = re.fullmatch(r"i\((\w+)\)", v, re.I); v = (q.group(1) + "#branch") if q else v
            if v not in vs_: vs_.append(v)
    if "\n.control\nrun\n" not in n: raise SystemExit("power_thump.py saveonly: no '.control / run' to put the save ahead of")
    n = n.replace("\n.control\nrun\n", "\n.control\nsave " + " ".join(vs_) + "\nrun\n", 1)
if CLAMPS:   # (R096) clamps=1: every op-amp input's steering diodes, their largest current in the whole run and while the path is live (analysis only)
    CL_ = [(x.lower(), d) for x in re.findall(r"^(X\w+)(?: \S+){5} (?:OPA197X|OPA2140X|OPA1655X|OPA2134|LT1012X)$", n, re.M) for d in ("dip1", "din1", "dip2", "din2")]
    if not CL_ or n.count("\n.control\n") != 1 or n.count("\nrun\n") != 1: raise SystemExit("power_thump.py clamps: no op-amp on its live rails, or no '.control / run', in this netlist")
    n = n.replace("\n.control\n", "\n.control\nsave " + ("" if SAVEONLY else "all ") + " ".join(f"@d.{x}.x1.{d}[id]" for x, d in CL_) + "\n", 1)
    n = n.replace("\nrun\n", "\nrun\nlet live=((v(xspk.g)-v(xspk.s)) gt 1)*(v(lmm) gt 0.01)\n"
                  + "\n".join(f"let z=@d.{x}.x1.{d}[id]\nlet clm{k}=vecmax(z)\nlet cll{k}=vecmax(z*live)\nprint clm{k} cll{k}" for k, (x, d) in enumerate(CL_)) + "\n", 1)
open(cir, 'w').write(n)
if os.path.exists(out): os.remove(out)   # never read a previous run's output
r = ngrun.run(cir)
if not os.path.exists(out): print(r.stdout[-3000:], r.stderr[-3000:]); sys.exit(1)
d = np.loadtxt(out); t = d[:, 0]; col = lambda k: d[:, 2 * k + 1]
vo, sp, rp, rn, vdd, mv, prt, irc, lmm, jg, rfa, rsw, m8, dcn, pin, pinm, qbb, sg, ss, jk, gb3, lpo = (col(k) for k in range(22))
vgs = sg - ss
if SIG or CHORD:   # (2026-12-24) a driven run counts only if the amp plays: the speaker's V rms over the last 0.2 s before the event (or the note's end), against what the setting gives in the engine
    b_ = min(float(DROP.split(':')[0]) if DROP else TOFF, float(FAULT.split(':')[0]) if FAULT else 1e9, t1_, t[-1]); k_ = (t > b_ - 0.2) & (t < b_); u_ = np.arange(b_ - 0.2, b_, 1e-5); v_ = np.interp(u_, t[k_], sp[k_]); lv_ = float(np.std(v_))
    ok_ = LEVEL is not None and abs(20 * np.log10(max(lv_, 1e-9) / float(LEVEL))) <= 1.5
    print(f"{lab} plays {lv_:.4g} V rms at the speaker before the event; " + (f"{float(LEVEL):g} asked, {20 * np.log10(max(lv_, 1e-9) / float(LEVEL)):+.2f} dB: {'PASS' if ok_ else 'FAIL: NO RESULT, the amp does not play as it should'}" if LEVEL else "no level asked (level=V): the figures below are NOT a result"))
    if LEVEL and not ok_: sys.exit(1)
if ' prdt ' in n:   # (combo-ss) the referenced detector: its wired output and QF's collector (the fast opening's LED drive)
    pdt_, pfq_, v15p_, v15n_ = col(22), col(23), col(24), col(25); kd_ = np.argmin(pdt_)
    print(f"{lab} detector: prdt min {pdt_[kd_]:+.3f} V at {t[kd_]:.4f} s (vcc15 {v15p_[kd_]:+.2f}, vee15 {v15n_[kd_]:+.2f}); prdt < -1 V "
          + (f"from {t[np.argmax(pdt_ < -1)]:.4f} s" if (pdt_ < -1).any() else "never")
          + "; QF on (prfq > 1 V) " + (f"from {t[np.argmax(pfq_ > 1)]:.4f} s" if (pfq_ > 1).any() else "never"))
if CLAMPS:
    g_ = {m.group(1): float(m.group(2)) for m in re.finditer(r"^(cl[ml]\d+) = (\S+)", r.stdout, re.M)}
    if len(g_) != 2 * len(CL_): raise SystemExit(f"power_thump.py clamps: {len(g_)} of {2 * len(CL_)} figures read")
    w_ = sorted(((g_[f"clm{i}"], g_[f"cll{i}"], x, d) for i, (x, d) in enumerate(CL_)), reverse=True); bad_ = [w for w in w_ if w[0] > 1e-3 or w[1] > 1e-6]
    print(f"{lab} op-amp input clamps ({len(CL_) // 4} op-amps): the largest " + ", ".join(f"{x[1:]} {'+' if d.endswith('1') else '-'} input to V{'+' if d.startswith('dip') else '-'} {a * 1e3:.3g} mA ({b * 1e6:.2g} uA while the path is live)" for a, b, x, d in w_[:6])
          + f": {'FAIL' if bad_ else 'PASS'} (at most 1 mA, and 1 uA while the path is live; R096)")
if t[-1] < TEND - 1e-3: print(f"{lab}: ngspice stopped at {t[-1]:.4f} s"); print(r.stdout[-2000:])
# REC: the jack through the engine's cab simulator (its analog prototypes, bilinear at 48 kHz after resampling: hp2 101.09/1.2775,
# bp2 276.845/1.4134 x(10^(10.5098/20)-1), bp2 2791.552/2.7093 x(10^(9.8481/20)-1), lp2 4855.70/1.1474 twice; input scale 4.12/14.12)
from scipy import signal
fs = 48000; tt = np.arange(0, t[-1], 1 / fs); y = np.interp(tt, t, jk)   # (combo-ss) the netlist's own jack node: after the switch, as parts (rhythm.jack())
w = lambda f: 2 * np.pi * f
def hp2(f, Q): return signal.bilinear([1, 0, 0], [1, w(f) / Q, w(f) ** 2], fs)
def lp2(f, Q): return signal.bilinear([w(f) ** 2], [1, w(f) / Q, w(f) ** 2], fs)
def bp2(f, Q): return signal.bilinear([w(f) / Q, 0], [1, w(f) / Q, w(f) ** 2], fs)
c = signal.lfilter(*hp2(101.090, 1.2775), y * 4.12 / 14.12)
c = c + (10 ** (10.5098 / 20) - 1) * signal.lfilter(*bp2(276.845, 1.4134), c) + (10 ** (9.8481 / 20) - 1) * signal.lfilter(*bp2(2791.552, 2.7093), c)
c = signal.lfilter(*lp2(4855.70, 1.1474), signal.lfilter(*lp2(4855.70, 1.1474), c))
db = lambda v: 20 * np.log10(max(v, 1e-30))
# the switch: closed from VGS 4.5 V until VGS falls under 1.0 V (the CSD19536KCS: see the docstring)
closed = np.zeros(len(t), bool); st = False
for i_, v_ in enumerate(vgs):
    st = (v_ > 4.5) or (st and v_ > 1.0); closed[i_] = st
if BEFORE: closed[:] = True
TREL = 1e-3
# (2026-12-15) the bar for power events: the speaker's peak band-passed 20 Hz-20 kHz (2nd-order Butterworth each side, on a 1 MHz
#   resample) at most 20 dB above the amp's idle hiss at the speaker (DESIGN "Noise": -61.24 dBV(A) at defaults, Drive 0, input
#   shorted -> 0.866 mV rms -> 8.67 mV), at guaranteed-maximum parts after calibration over 0-50 C; every event (on, off,
#   dropouts, mute, un-mute). The raw peak is reported beside it. A slow return from DC is not a thump; an ultrasonic ring no
#   cone reproduces is not either.
HISS_DBVA = -61.24
BAR = 10 ** ((HISS_DBVA + 20) / 20)
_SOS = signal.butter(2, [20, 20000], btype='bandpass', fs=1e6, output='sos')
def band_peak(a, b):
    k = (t >= max(a - 0.3, t[0])) & (t < b)
    if k.sum() < 4: return float('nan')
    tu = np.arange(t[k][0], t[k][-1], 1e-6); xu = np.interp(tu, t[k], sp[k]); yb = signal.sosfilt(_SOS, xu - xu[0])
    return float(np.max(np.abs(yb[tu >= a]))) if (tu >= a).any() else float('nan')
def edges(a, b, x):
    k = (t >= a) & (t < b); s = x[k].astype(int); i = np.nonzero(np.diff(s))[0]
    return [(round(float(t[k][j + 1]), 3), 'on' if s[j + 1] else 'off') for j in i]
def mean(x, a, b):
    k = (t >= a) & (t < b); return float(np.sum(0.5 * (x[k][1:] + x[k][:-1]) * np.diff(t[k])) / (t[k][-1] - t[k][0])) if k.sum() > 1 else float('nan')   # over time: the solver's steps are uneven
def phase(nm, a, b, ev):
    k = (t >= a) & (t < b); kk = (tt >= a) & (tt < b)
    if not k.any() or not kk.any(): return   # a phase past the run's end (toff beyond tend: playing runs)
    i = np.argmax(np.abs(sp[k])); j = np.argmax(np.abs(vo[k]))
    rl = edges(a, b, closed); cl = [e for e, s in rl if s == 'on']
    after = (cl[-1] + 0.05, min(cl[-1] + 0.15, b)) if cl else (b - 0.1, b)
    op = [e for e, s in rl if s == 'off']
    rel = max((np.abs(vo[(t >= e) & (t < e + TREL)]).max() for e in op), default=0.0)   # the switch's turn-off (VGS under 1 V within 0.1 ms): the output it may still pass
    mu = edges(a, b, lmm > 0.5); sw = edges(a, b, (jg - np.maximum(rfa, rsw)) < (float(VTO) if VTO else 1.5))   # on while Vgs is under the pinch-off
    bp_ = band_peak(a, b); play = " (playing: the music is in it)" if (SIG or CHORD) else ""
    print(f"{lab} {nm}: speaker band-passed 20 Hz-20 kHz {bp_ * 1e3:.3g} mV against the bar {BAR * 1e3:.3g} mV "
          f"({'PASS' if bp_ <= BAR else 'FAIL'}, {db(bp_ / BAR):+.1f} dB){play}, raw {np.abs(sp[k]).max() * 1e3:.4g} mV")
    print(f"{lab} {nm}: speaker peak {np.abs(sp[k]).max():.4g} V at {t[k][i]:.3f} s; DC at +100 ms {1e3 * mean(sp, ev + 0.09, ev + 0.11):+.3g} mV, "
          f"after the relay ({after[0]:.2f}-{after[1]:.2f} s) {1e3 * mean(sp, *after):+.3g} mV | LM3886 out peak {np.abs(vo[k]).max():.4g} V at {t[k][j]:.3f} s, "
          f"DC +100 ms {1e3 * mean(vo, ev + 0.09, ev + 0.11):+.3g} mV, after {1e3 * mean(vo, *after):+.3g} mV | AMP jack {db(np.abs(y[kk]).max() / 2.4):.1f} dBFS, "
          f"REC {db(np.abs(c[kk]).max() / 2.4):.1f} dBFS | relay {rl} (output peak in the {TREL * 1e3:g} ms after opening {rel:.4g} V) mute (lmm > 0.5) {mu} ref switch closed {sw}")
if FAULT:
    tf, vf = map(float, FAULT.split(':')); phase('power-on', 0, tf, 0.0); phase(f'output stuck at {vf:+g} V', tf, TEND, tf)
elif PLUG and TOFF >= TEND:
    phase('power-on', 0, tp_, 0.0); phase(f'speaker plugged {how_} at {tp_:g} s', tp_, TEND, tp_)
elif DROP:
    t0, dd = map(float, DROP.split(':'))
    phase('power-on', 0, t0, 0.0); phase(f'dropout {dd * 1e3:g} ms and return', t0, TEND, t0)
else:
    phase('power-on', 0, TOFF, 0.0); phase('power-off', TOFF, TEND, TOFF)
te = float(DROP.split(':')[0]) if DROP else TOFF
print(f"{lab} at {te:.2f} s: rp {np.interp(te, t, rp):.3f} rn {np.interp(te, t, rn):.3f} dd {np.interp(te, t, vdd):.2f} prt {np.interp(te, t, prt):.3f} "
      f"LED {1e3 * np.interp(te, t, irc):.2f} mA VGS {np.interp(te, t, vgs):.2f} gate {np.interp(te, t, jg):.2f} rfa {np.interp(te, t, rfa):.4f} pin8 {np.interp(te, t, m8):.3f}")
if SIG or CHORD:
    k = (t > t0_) & (t < min(te, t1_, t[-1]))
    print(f"{lab} playing from {t0_:g} s: prt {prt[k].min():.3f}..{prt[k].max():.3f} V, the DC detector's node {dcn[k].min():+.3f}..{dcn[k].max():+.3f} V, "
          f"the fast start's Vgs (gate - max(drain 2 side, ref)) min {np.min(jg[k] - np.maximum(rfa[k], rsw[k])):.2f} V, speaker peak {np.abs(sp[k]).max():.2f} V, "
          f"the switch's VGS {vgs[k].min():.2f}..{vgs[k].max():.2f} V, its state changes {int(np.count_nonzero(np.diff(closed[k].astype(int))))}")
np.savez_compressed(os.path.join(D, f"{lab}.npz"), t=t, out=vo, spk=sp, rp=rp, rn=rn, prt=prt, irc=irc, lmm=lmm, jg=jg, rfa=rfa, m8=m8, dd=vdd, mv=mv, prdc=dcn, pin=pin, pinm=pinm, prqbb=qbb, vgs=vgs, jack=jk, gb3=gb3, lpo=lpo)
