"""(2026-12-16, P1: the rail-level mute and the hold-up) the timing that the rail-level mute must meet, by simulation:
(2026-12-25: the levels against steady play, the ride and the time ratio are supply_quick.py's now, which holds every row's corner; this one keeps the opening, the falls and the inrush.)

  1. the speaker switch's controlled opening (spk_switch.py, its corners): from its LED going out to the switch current under 10 %
     and to VGS under 1.0 V (fully open), with the speaker carrying a standing current;
  2. the supply (supply.py: the transformer as its named part, the main reservoirs, the hold-ups behind their rectifiers and diodes, the loads) at
     108 / 132 V, at rest and at full load (supply_rails.py's: a 1 kHz sine into 8 ohm, its peak the loaded trough less 3 V), every
     capacitor at -20 %, the regulators at their maximum load (x LOADX: OPA197 IQ 1.5 mA max over temperature against 1 mA typical,
     SBOS737C 6.5; OPA2134 5 against 4 mA, SBOS058B), settled 3 s, then the mains lost at each of 12 phases of a cycle:
     - in normal running (before the loss): the main reservoirs' troughs and the hold-ups' minima (what a threshold must stay under:
       the false-trip margin);
     - after the loss: each hold-up's fall to each of its regulators' highest regulation input (VOUT max + 3 V: LM317A SNVSAC2A
       VREF 1.270 V max, LM337 SLVS047L 1.287 V max; regulation specified from 3 V), and the main reservoirs' fall to the LM3886's
       operating minimum (20 V total, SNAS091C: 10 V a side);
     - the threshold each sense needs: the level from which that fall takes at least MARGIN x the opening (1.), at the worst phase.

usage: holdup_check.py [only=opening|chipmin|chipsense|surge|falsetrip|brownout|inrush] [cgx=F (default CGX +10 %)] [chold=4700e-6,6800e-6,10000e-6] [ctol=0.8] [loadx=1.5] [margin=1.8] [mains=0.9,1.1] [opening=S (skip 1.)] [out=FILE]
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, subprocess, tempfile
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, "../spice"))
import supply, spk_switch as sw

A = dict(a.split("=", 1) for a in sys.argv[1:])
CHOLD = [float(x) for x in A.get("chold", "4700e-6,6800e-6,10000e-6").split(",")]
CTOL = float(A.get("ctol", 0.8)); LOADX = float(A.get("loadx", 1.5)); MARGIN = float(A.get("margin", 1.8)); OUT = A.get("out", "")
MAINS = [float(x) for x in A.get("mains", "0.9,1.1").split(",")]
CGXV = float(A.get("cgx", sw.CGX * 1.1))   # the soft gate's CGX at its +10 % (the film's tolerance): the slowest opening
# the regulators' highest regulation inputs (VOUT max + 3 V), V
VHR_MAX, V18_MAX, V15_MAX, VN15_MAX = 22.59, 18.88, 15.0 * 1.270 / 1.25, 15.0 * 1.287 / 1.25
LIM_P = {"VHR (21.5 V)": VHR_MAX + 3, "18 V": V18_MAX + 3, "+15 V": V15_MAX + 3}
LIM_N = {"-15 V": VN15_MAX + 3}
LINES = []
def say(s=""): print(s, flush=True); LINES.append(s)
def ngspice(cir):
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as f: f.write(cir); fn = f.name
    r = ngrun.run(fn, nice=10); os.unlink(fn); return r


def opening():
    """1. LED off -> switch current < 10 %, -> VGS < 1.0 V, at the block's corners (the LED at the UH-20's rest current)"""
    say("## 1. The speaker switch's controlled opening (spk_switch.py), from its LED going out")
    say("| corner | LED off -> current < 10 %, ms | -> VGS < 1.0 V (fully open), ms |"); say("|---|---|---|")
    res = []
    for c, vth, nm in (("typ", None, "typical"), ("worst", 2.1, "VGS(th) 2.1 V, worst VOM1271 (70 C)"), ("worst", 3.2, "VGS(th) 3.2 V, worst VOM1271 (70 C)")):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: fo = f.name
        iled = 16.5e-3
        body = (f"VLED lv 0 PWL(0 30 1.0 30 1.00001 0)\nRLED lv la {(30 - 1.45) / iled:.1f}\nVS a0 0 DC 10\nRZ a0 a 0.01\nXSW la 0 a b SPKSW\n"
                "RSE b sp2 6.4\nLSE sp2 sp3 0.6m\nRES sp3 0 53\nLES sp3 0 19.9m\nCES sp3 0 176u\n")
        cir = (f"* opening {c} {vth}\n{sw.models(c, iled, 70.0, vth)}{sw.subckt(supply.RAIL_HI, c, i_led=iled, tamb_worst=70.0, cgx=CGXV)}{body}"
               f".options reltol=1e-4 abstol=1e-10\n.tran 20u 1.2 0 20u\n.control\nrun\nwrdata {fo} i(VS) v(xsw.g) v(xsw.s)\nquit\n.endc\n.end\n")
        r = ngspice(cir); d = np.loadtxt(fo); os.unlink(fo); t = d[:, 0]; i = -d[:, 1]; vgs = d[:, 3] - d[:, 5]
        i0 = np.interp(0.999, t, i); k = t > 1.0
        t10 = t[k][np.argmax(np.abs(i[k]) < 0.1 * abs(i0))] - 1.0; t1 = t[k][np.argmax(vgs[k] < 1.0)] - 1.0
        say(f"| {nm} | {t10 * 1e3:.1f} | {t1 * 1e3:.1f} |"); res.append((t10, t1))
    return max(r[0] for r in res), max(r[1] for r in res)


def supply_run(m, ipk, chold, phase):
    """the supply at mains m, speaker sine ipk (A peak, 1 kHz; 0 = rest), hold-ups chold, mains lost at 3 s + phase (cycles)"""
    mp, mn, hp, hn = supply.hold_load(False)
    toff = 3.0 + phase / 60.0
    tr = supply.transformer(part=None, mains=m)
    w = f"min(max(({toff:.6f}-time)/0.1m,0),1)"
    tr = re.sub(r"\nBSA ssa 0 V=([^\n]+)\n", lambda q: f"\nBSA ssa 0 V={w}*({q.group(1)})\n", tr)
    tr = re.sub(r"\nBSB ssb 0 V=([^\n]+)\n", lambda q: f"\nBSB ssb 0 V={w}*({q.group(1)})\n", tr)
    load = (f"VSPK spa 0 0\nBSPK 0 spa I={ipk:.6g}*sin(2*pi*1k*time)*min(max(V(rp)/10,0),1)*min(max(-V(rn)/10,0),1)\n" if ipk > 0 else "VSPK spa 0 0\n")
    cir = f"""* holdup {m} {ipk} {chold} {phase}
{supply.MODELS}
{tr}
{supply.element('rheo', 0, '+')}{supply.element('rheo', 0, '-')}CRP rp 0 {supply.C_MAIN * CTOL:.6g}
CRN 0 rn {supply.C_MAIN * CTOL:.6g}
BIP rp 0 I=(max(i(VSPK),0)+{mp:.6g})*min(max(V(rp)/10,0),1)
BIN 0 rn I=(max(-i(VSPK),0)+{mn:.6g})*min(max(-V(rn)/10,0),1)
{supply.holdup(hp * LOADX, hn * LOADX, chold * CTOL)}{load}.options method=gear reltol=1e-4
.control
save all @dhup[id]
tran 20u {toff + 0.6:.6f} 2.5 20u
wrdata FILE v(rp) v(rn) v(rph) v(rnh) @dhup[id] i(VAP)
quit
.endc
.end
"""
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: fo = f.name
    r = ngspice(cir.replace("FILE", fo))
    if not os.path.exists(fo) or os.path.getsize(fo) == 0: raise RuntimeError(r.stdout[-2000:])
    d = np.loadtxt(fo); os.unlink(fo)
    return toff, d[:, 0], d[:, 1], d[:, 3], d[:, 5], d[:, 7], d[:, 9], d[:, 11]


def inrush(m, hold, drop=None):
    """3. the charging inrush: the primary's peak (referred to a half, i(VAP)) and the hold-up diode's, at power-on or at the mains' return after a dropout of drop cycles at 3 s, at rest; hold=0 without the hold-ups"""
    mp, mn, hp, hn = supply.hold_load(False)
    tr = supply.transformer(part=None, mains=m); t0 = 0.0
    if drop:
        t0 = 3.0 + drop / 60.0; w = f"(1-min(max((time-3.0)/0.1m,0),1)*min(max(({t0:.6f}-time)/0.1m,0),1))"
        tr = re.sub(r"\nBSA ssa 0 V=([^\n]+)\n", lambda q: f"\nBSA ssa 0 V={w}*({q.group(1)})\n", tr)
        tr = re.sub(r"\nBSB ssb 0 V=([^\n]+)\n", lambda q: f"\nBSB ssb 0 V={w}*({q.group(1)})\n", tr)
    ld = (f"BIP rp 0 I={mp:.6g}*min(max(V(rp)/10,0),1)\nBIN 0 rn I={mn:.6g}*min(max(-V(rn)/10,0),1)\n" + supply.holdup(hp, hn)) if hold else \
         f"BIP rp 0 I={supply.IQP:.6g}*min(max(V(rp)/10,0),1)\nBIN 0 rn I={supply.IQN:.6g}*min(max(-V(rn)/10,0),1)\n"
    tend = t0 + 0.5 if drop else 1.0
    cir = (f"* inrush\n{supply.MODELS}\n{tr}\n{supply.element('rheo', 0, '+')}{supply.element('rheo', 0, '-')}CRP rp 0 {supply.C_MAIN:.6g}\nCRN 0 rn {supply.C_MAIN:.6g}\n"
           f"{ld}VSPK spa 0 0\n.options method=gear reltol=1e-4\n.control\n" + ("save all @dhup[id]\n" if hold else "") +
           f"tran 10u {tend:.6f} 0 10u\nmeas tran ip max i(VAP) from={t0:.6f} to={tend:.6f}\n" + (f"meas tran idh max @dhup[id] from={t0:.6f} to={tend:.6f}\n" if hold else "") + "quit\n.endc\n.end\n")
    r = ngspice(cir); v = {k: float(x) for k, x in re.findall(r"(?m)^(\w+)\s*=\s*([-\d.eE+]+)", r.stdout)}
    return v.get("ip", float("nan")), v.get("idh", float("nan"))


def fall(t, x, lvl, t0):
    """first time after t0 that x (made positive) is under lvl"""
    k = (t > t0) & (x < lvl); return float(t[k][0]) if k.any() else float("nan")


LM_IQ_MAX = 85e-3   # SNAS091C 7.6: total quiescent 50 typ / 85 max mA (the rest load carries 50)
LM_DROP = float(A.get("drop", 1.6))   # SNAS091C 7.6: |V+ - VO| 1.6 V typ / 2.0 max at 100 mA, no minimum: the typical, the low side for the drain
VPK = float(A.get("vpk", 32.38))   # the drive held at the level of full power at 132 V (supply_rails: 4.048 A pk into 8 ohm)


def chip_run(m, phase, mode, tc=None, tp=None, tn=None, corner="typ", vth=None, pin8=False, tend=0.25, ramp=None, tcn=None, step=10e-6):
    """4. the mains lost at 3 s + phase cycles with a continuous clipped sine playing: the LM3886 as its output clamp (VPK sine held
    LM_DROP inside the main reservoirs, its IQ at the maximum) through the speaker switch (spk_switch.py at corner / vth, its LED from
    the + main reservoir through RLED 2.0k) into 8 ohm; every capacitor at -20 %, the regulators at x LOADX.
    mode "closed": the LED never goes out (the drain runs on: the rails' fall with the speaker connected);
    mode "sense": the rail-level mute's comparator shunts the LED when the + hold-up < tp, the - hold-up > -tn, or (tc) either main
    reservoir < tc (the falling thresholds, as set; hysteresis not needed for a single fall). pin8: the same comparator mutes the
    LM3886 at once (the note: how much the row depends on pin 8)."""
    mp, mn, hp, hn = supply.hold_load(False)
    mp += LM_IQ_MAX - 50e-3; mn += LM_IQ_MAX - 50e-3
    toff = 2.5 + phase / 60.0
    tr = supply.transformer(part=None, mains=m)
    w = f"min(max(({toff:.6f}-time)/0.1m,0),1)"
    if ramp:   # (brown-out) no loss: the mains from m at 2.5 s to ramp[1] at 2.5 + ramp[0] s, linearly
        toff = 2.5; w = f"(1+{ramp[1] / m - 1:.6g}*min(max((time-2.5)/{ramp[0]:.6g},0),1))"
    tr = re.sub(r"\nBSA ssa 0 V=([^\n]+)\n", lambda q: f"\nBSA ssa 0 V={w}*({q.group(1)})\n", tr)
    tr = re.sub(r"\nBSB ssb 0 V=([^\n]+)\n", lambda q: f"\nBSB ssb 0 V={w}*({q.group(1)})\n", tr)
    terms = []
    if tp: terms.append(f"{tp:.6g}-V(rph)")
    if tn: terms.append(f"{tn:.6g}+V(rnh)")
    if tc: terms += [f"{tc:.6g}-V(rp)", f"{(tcn or tc):.6g}+V(rn)"]
    # the comparator: on once any sensed node is under its threshold (after the settling, so power-up's rising rails don't count)
    def nmax(xs): return xs[0] if len(xs) == 1 else f"max({xs[0]},{nmax(xs[1:])})"
    ctl = "0" if mode == "closed" else f"(time>2.0)*{nmax(terms)}"
    mute = "(1-V(cmf))" if pin8 else "1"   # pin 8: the amp muted over about 0.1 ms once the comparator trips (no sheet figure: a note)
    iled = 16.5e-3
    amp = (f"BAMP ao 0 V=max(min({VPK:.6g}*{mute}*sin(2*pi*1k*time),V(rp)-{LM_DROP:.6g}),V(rn)+{LM_DROP:.6g})" if VPK > 0 else
           "BAMP ao 0 V=1m*sin(2*pi*1k*time)")   # no signal: 1 mV (-90 dB re 32 V; exactly 0 V leaves the switch's common source without a DC path for ngspice)
    cir = f"""* chipmin {m} {phase} {mode} {tc} {tp} {tn}
{supply.MODELS}
{tr}
{supply.element('rheo', 0, '+')}{supply.element('rheo', 0, '-')}CRP rp 0 {supply.C_MAIN * CTOL:.6g}
CRN 0 rn {supply.C_MAIN * CTOL:.6g}
BIP rp 0 I=(max(i(VSPK),0)+{mp:.6g})*min(max(V(rp)/10,0),1)
BIN 0 rn I=(max(-i(VSPK),0)+{mn:.6g})*min(max(-V(rn)/10,0),1)
{supply.holdup(hp * LOADX, hn * LOADX, supply.C_HOLD * CTOL)}{sw.models(corner, iled, 70.0, vth)}{sw.subckt(supply.RAIL_HI, corner, i_led=iled, tamb_worst=70.0, cgx=CGXV)}
{amp}
VSPK ao ao2 0
XSW la 0 ao2 spk SPKSW
RSPK spk 0 8
RLED rp la 2.0k
BCMP cmi 0 V={ctl}
SCMP la 0 cmi 0 SWC
BCMO cmo 0 V=0.5*(1+tanh(V(cmi)/1m))
RCMO cmo cmf 1k
CCMO cmf 0 100n
.model SWC SW(VT=0 VH=1m RON=5 ROFF=1G)
.options method=gear reltol=1e-4
.control
tran {step:.3g} {toff + tend:.6f} 0 {step:.3g}
wrdata FILE v(rp) v(rn) v(rph) v(rnh) i(VSPK) v(spk) v(cmi) v(ao)
quit
.endc
.end
"""
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: fo = f.name
    r = ngspice(cir.replace("FILE", fo))
    if not os.path.exists(fo) or os.path.getsize(fo) == 0: raise RuntimeError(r.stdout[-2000:] + r.stderr[-2000:])
    d = np.loadtxt(fo); os.unlink(fo)
    return toff, d[:, 0], d[:, 1], d[:, 3], d[:, 5], d[:, 7], d[:, 9], d[:, 11], d[:, 13], d[:, 15]


def envelope(t, x, win=1.05e-3):
    """the running max of |x| over the last win seconds (one cycle of the 1 kHz note and a bit)"""
    tu = np.arange(t[0], t[-1], 5e-6); xu = np.abs(np.interp(tu, t, x)); n = int(round(win / 5e-6))
    from numpy.lib.stride_tricks import sliding_window_view
    e = np.concatenate([np.full(n - 1, np.nan), sliding_window_view(xu, n).max(axis=1)])
    return tu, e


def bandpass_max(t, v, t0):
    """the speaker's voltage band-passed 20 Hz - 20 kHz (2nd-order Butterworth each side), its largest |value| from t0 on"""
    from scipy.signal import butter, sosfilt
    fs = 200e3; tu = np.arange(t[0], t[-1], 1 / fs); vu = np.interp(tu, t, v)
    sos = np.vstack([butter(2, 20.0, "highpass", fs=fs, output="sos"), butter(2, 20e3, "lowpass", fs=fs, output="sos")])
    y = sosfilt(sos, vu); k = tu >= t0
    return float(np.abs(y[k]).max()) if k.any() else float("nan")


def bandpass_quiet(t, v, t0, bar):
    """the first time from t0 after which the band-passed speaker stays under bar"""
    from scipy.signal import butter, sosfilt
    fs = 200e3; tu = np.arange(t[0], t[-1], 1 / fs); vu = np.interp(tu, t, v)
    sos = np.vstack([butter(2, 20.0, "highpass", fs=fs, output="sos"), butter(2, 20e3, "lowpass", fs=fs, output="sos")])
    y = np.abs(sosfilt(sos, vu)); k = np.nonzero((tu >= t0) & (y >= bar))[0]
    return float(tu[k[-1]]) if len(k) else t0


def chipmin():
    """4. the rails at the switch's opening with a clipped sine playing (the criterion, 2026-12-16)"""
    phases = [float(x) for x in A.get("phases", ",".join(str(i / 12) for i in range(12))).split(",")]
    mains = MAINS
    say(f"## 4. The main rails at the switch's opening, a continuous clipped sine playing (every C -20 %, regulators x {LOADX:g}, LM3886 IQ 85 mA, "
        f"dropout {LM_DROP:.1f} V, drive {VPK:.2f} V pk into 8 ohm)")
    # 4a. closed: the rails' fall with the speaker connected (the drain the threshold must outrun); for each threshold T the time
    # from T to 10 V a side, at each phase
    TS = [float(x) for x in A.get("tcs", "20,21,22,23,24,25,26,26.5,27").split(",")]
    say("\n### 4a. The switch held closed: from the main rail's crossing of T (either side) to either side's 10 V, ms (worst phase)")
    say("| mains | " + " | ".join(f"T {x:g}" for x in TS) + " | worst phase (T 24) | main + trough before the loss |")
    say("|---|" + "---|" * (len(TS) + 2))
    for m in mains:
        worst = {x: (np.inf, None) for x in TS}; trough = np.inf
        for ph in phases:
            toff, t, rp, rn, rph, rnh, isp, vsp, cmi, vao = chip_run(m, ph, "closed")
            k = (t > toff - 0.2) & (t < toff); trough = min(trough, rp[k].min(), -rn[k].max())
            lo = np.minimum(rp, -rn)
            t10 = fall(t, lo, 10.0, toff)
            for x in TS:
                tx = fall(t, lo, x, toff - 0.0)
                d = t10 - tx if np.isfinite(t10) and np.isfinite(tx) else np.inf
                if d < worst[x][0]: worst[x] = (d, ph)
        say(f"| {120 * m:.0f} V | " + " | ".join(f"{worst[x][0] * 1e3:.1f}" for x in TS) + f" | {worst[24.0][1] if 24.0 in worst else ''} | {trough:.2f} |")
    if OUT: open(OUT, "w").write("\n".join(LINES) + "\n")


def chipmin_sense():
    """4b. the full event: the sense, the controlled opening, the rails at the switch current < 10 %, the speaker band-passed"""
    phases = [float(x) for x in A.get("phases", ",".join(str(i / 12) for i in range(12))).split(",")]
    tc = float(A["tc"]) if A.get("tc") else None; tp = float(A.get("tp", 0)) or None; tn = float(A.get("tn", 0)) or None
    corner = A.get("corner", "typ"); vth = float(A["vth"]) if A.get("vth") else None; pin8 = A.get("pin8", "0") == "1"
    say(f"\n### 4b. The event: sense tc={tc} tp={tp} tn={tn} (falling, low ends), switch corner {corner} {vth or ''}, pin 8 {'with' if pin8 else 'not'} driven")
    say("| mains | phase | trip after the loss, ms | trip -> current < 10 %, ms | main + / - at current < 10 %, V | least main rail before it, V | "
        "speaker band-passed from current < 10 %, mV pk | -> band-passed under 8.67 mV for good, ms | the note's envelope (current, x its level at the trip) at "
        "trip + 0 / 5 / 10 / 15 / 20 / 25 / 30 / 35 ms | largest rise of the envelope after the trip | the switch's own gain (speaker / amp envelope) 90 % -> 10 %, ms after the trip |")
    say("|---|---|---|---|---|---|---|---|---|---|---|")
    for m in MAINS:
        for ph in phases:
            toff, t, rp, rn, rph, rnh, isp, vsp, cmi, vao = chip_run(m, ph, "sense", tc, tp, tn, corner, vth, pin8)
            ttrip = fall(t, -cmi, 0.0, toff)
            if not np.isfinite(ttrip):
                lo = np.minimum(rp, -rn); say(f"| {120 * m:.0f} V | {ph:.3f} | no trip in {(t[-1] - toff) * 1e3:.0f} ms | | main rails' least {lo[t > toff].min():.2f} V "
                    f"(10 V a side at {(fall(t, lo, 10.0, toff) - toff) * 1e3:.1f} ms) | | |"); continue
            k0 = (t > ttrip - 3e-3) & (t < ttrip); i0 = np.abs(isp[k0]).max()
            tu, e = envelope(t, isp); kk = (tu > ttrip + 1.1e-3) & (e < 0.1 * i0)
            t10 = float(tu[kk][0]) if kk.any() else float("nan")
            if i0 < 1e-3: t10 = ttrip   # no signal: the speaker from the trip on
            vp, vn = float(np.interp(t10, t, rp)), float(np.interp(t10, t, rn))
            kl = (t > toff) & (t <= t10); least = float(np.minimum(rp[kl], -rn[kl]).min()) if kl.any() else float("nan")
            bp = bandpass_max(t, vsp, t10) * 1e3 if np.isfinite(t10) else float("nan")
            tq = bandpass_quiet(t, vsp, t10, 8.67e-3)
            ev = [float(np.interp(ttrip + dt * 1e-3, tu, e)) / i0 for dt in (0, 5, 10, 15, 20, 25, 30, 35)]
            ka = tu >= ttrip; ea = e[ka] / i0; rise = float(np.max(ea - np.minimum.accumulate(ea)))
            _, ev_ao = envelope(t, vao); g = np.where(ev_ao > 0.05, 8.0 * e / np.maximum(ev_ao, 1e-9), np.nan)
            kg = (tu > ttrip + 1.1e-3) & np.isfinite(g)
            t90 = float(tu[kg][np.argmax(g[kg] < 0.9)]) if (g[kg] < 0.9).any() else float("nan")
            t10g = float(tu[kg][np.argmax(g[kg] < 0.1)]) if (g[kg] < 0.1).any() else float("nan")
            say(f"| {120 * m:.0f} V | {ph:.3f} | {(ttrip - toff) * 1e3:.1f} | {(t10 - ttrip) * 1e3:.1f} | {vp:.2f} / {vn:.2f} | {least:.2f} | {bp:.2f} | "
                f"{(tq - t10) * 1e3:.1f} | {' / '.join(f'{x:.2f}' for x in ev)} | {rise:.3f} | {(t90 - ttrip) * 1e3:.1f} -> {(t10g - ttrip) * 1e3:.1f} |")
    if OUT: open(OUT, "w").write("\n".join(LINES) + "\n")


def falsetrip_run(m, drv, tsig, inc):
    """6. the supply at mains m with every C at -20 %, the regulators at x LOADX, the LM3886's IQ at its maximum, the amp's output
    the speaker voltage drv (t, v: the engine's, on its ideal supply) from 2.5 s, clamped LM_DROP inside the main reservoirs, into
    8 ohm; no mains loss. Returns t, rp, rn, rph, rnh from 2.4 s"""
    mp, mn, hp, hn = supply.hold_load(False); mp += LM_IQ_MAX - 50e-3; mn += LM_IQ_MAX - 50e-3
    t, v = drv
    # XSPICE filesource (a PWL of 200k+ points is slow to evaluate in ngspice): the samples from 2.5 s, 0 V before
    with open(inc + ".dat", "w") as f:
        f.write("0 0\n2.5 0\n" + "".join(f"{2.5 + a + 1e-6:.9g} {b:.6g}\n" for a, b in zip(t, v))
                + f"{2.5 + max(t[-1], tsig) + 0.01:.9g} {v[-1]:.6g}\n")   # (2026-12-16) the last value held 10 ms past tend: filesource
        #   restarts its table from the first row past its last (ngrun.py refuses a table that ends before tstop)
    with open(inc, "w") as f:
        f.write(f"ADRV %v([drv]) DRVSRC\n.model DRVSRC filesource (file=\"{inc}.dat\" amploffset=[0] amplscale=[1] timeoffset=0 "
                "timescale=1 timerelative=false amplstep=false)\nRDRV drv 0 1G\n")
    tend = 2.5 + tsig
    cir = f"""* falsetrip {m}
{supply.MODELS}
{supply.transformer(part=None, mains=m)}
{supply.element('rheo', 0, '+')}{supply.element('rheo', 0, '-')}CRP rp 0 {supply.C_MAIN * CTOL:.6g}
CRN 0 rn {supply.C_MAIN * CTOL:.6g}
BIP rp 0 I=(max(i(VSPK),0)+{mp:.6g})*min(max(V(rp)/10,0),1)
BIN 0 rn I=(max(-i(VSPK),0)+{mn:.6g})*min(max(-V(rn)/10,0),1)
{supply.holdup(hp * LOADX, hn * LOADX, supply.C_HOLD * CTOL)}.include {inc}
BAMP ao 0 V=max(min(V(drv),V(rp)-{LM_DROP:.6g}),V(rn)+{LM_DROP:.6g})
VSPK ao spk 0
RSPK spk 0 8
.options method=gear reltol=1e-4
.control
tran 20u {tend:.6f} 2.4 20u
wrdata FILE v(rp) v(rn) v(rph) v(rnh) i(VSPK)
quit
.endc
.end
"""
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: fo = f.name
    r = ngspice(cir.replace("FILE", fo))
    if not os.path.exists(fo) or os.path.getsize(fo) == 0: raise RuntimeError(r.stdout[-2000:] + r.stderr[-2000:])
    d = np.loadtxt(fo); os.unlink(fo)
    return d[:, 0], d[:, 1], d[:, 3], d[:, 5], d[:, 7], d[:, 9]


def falsetrip():
    """6. the false trip: the loudest sustained playing at -10 % mains (the four DIs at +12 dB, their loudest 4 s, and the held chord:
    the op-amp check's stress set; the engine's speaker voltage at Volume / Master 10, Drive 0 / 10, Sag 0 / 10, rendered by
    spk_engine (drv=DIR: DIR/<name>_d<D>_s<S>.txt, two columns t, v)), and the continuous clipped sine (section 4's): each sense's
    worst level against P1's thresholds at their highest corner (supply.P1_PARAMS, p1_block.corner('high'))"""
    import glob, p1_block
    hi = p1_block.thresholds(supply.P1_PARAMS, *p1_block.corner("high"))
    D = A["drv"]; m = float(A.get("fmains", 0.9))
    say(f"## 6. The false trip at {120 * m:.0f} V (every C -20 %, regulators x {LOADX:g}, LM3886 IQ 85 mA, dropout {LM_DROP:.1f} V into 8 ohm): "
        f"P1's falling thresholds at their highest corner: + hold-up {hi['HP'][0]:.2f}, - hold-up {hi['HM'][0]:.2f}, mains +/- {hi['MP'][0]:.2f} / {hi['MM'][0]:.2f} V")
    if float(A.get("scale", 1.0)) != 1.0:
        say(f"(the engine's speaker voltage x {float(A['scale']):g}: its own ideal rails clip it at about 20.3 V; scaled so that clip sits at the "
            "132 V full-power peak, 32.4 V, and the real rails clamp it: the louder side)")
    say("| signal | + main trough | - main trough (abs) | + hold-up min | - hold-up min (abs) | least margin to its threshold, V (sense) |")
    say("|---|---|---|---|---|---|")
    inc = os.path.join(tempfile.gettempdir(), f"falsetrip_{os.getpid()}.inc")
    for fn in sorted(glob.glob(os.path.join(D, A.get("pat", "*") + ".txt"))):
        d = np.loadtxt(fn); tsig = float(d[-1, 0]); sc = 1.0 if os.path.basename(fn).startswith("sine") else float(A.get("scale", 1.0))
        d[:, 1] *= sc
        t, rp, rn, rph, rnh, isp = falsetrip_run(m, (d[:, 0], d[:, 1]), tsig, inc)
        k = t > 2.5
        v = dict(MP=rp[k].min(), MM=-rn[k].max(), HP=rph[k].min(), HM=-rnh[k].max())
        mg = {s: v[s] - hi[s][0] for s in v}; w = min(mg, key=mg.get)
        say(f"| {os.path.basename(fn)[:-4]} (peak {np.abs(d[:, 1]).max():.1f} V, speaker {np.abs(isp[k]).max():.2f} A pk) | {v['MP']:.2f} | {v['MM']:.2f} | {v['HP']:.2f} | {v['HM']:.2f} | {mg[w]:+.2f} ({w}) |")
    for f_ in (inc, inc + ".dat"): os.path.exists(f_) and os.unlink(f_)
    if OUT: open(OUT, "w").write("\n".join(LINES) + "\n")


def brownout():
    """7. the slow brown-out: the mains falling linearly from 120 V at 2.5 s to fend (75 V) over tramp (10 s), every C at -20 %, the
    regulators at x LOADX; the continuous clipped sine (section 4's) or no signal; P1's falling thresholds (supply.P1_PARAMS) at their
    nominal and both corners: the mains at the trip (the README's mute-below figure) and the sensed node that tripped"""
    import p1_block
    T = float(A.get("tramp", 10.0)); m1 = float(A.get("fend", 75.0)) / 120.0
    say(f"## 7. The slow brown-out: mains 120 V -> {120 * m1:.0f} V over {T:g} s (every C -20 %, regulators x {LOADX:g}, LM3886 IQ 85 mA); "
        "P1's falling thresholds; the switch typical")
    say("| signal | P1 corner | thresholds + hold / - hold / + main / - main, V | trip at mains, V (rms) | sense | main rails at the trip | hold-ups at the trip |")
    say("|---|---|---|---|---|---|---|")
    global VPK
    v0 = VPK
    for sig in A.get("sigs", "sine,quiet").split(","):
        VPK = v0 if sig == "sine" else 0.0
        for cn in A.get("p1c", "nom,low,high").split(","):
            th = p1_block.thresholds(supply.P1_PARAMS) if cn == "nom" else p1_block.thresholds(supply.P1_PARAMS, *p1_block.corner(cn))
            tp, tn, tc, tcn = th["HP"][0], th["HM"][0], th["MP"][0], th["MM"][0]
            toff, t, rp, rn, rph, rnh, isp, spk, cmi, vao = chip_run(1.0, 0.0, "sense", tc, tp, tn, "typ", None, False, tend=T + 0.3,
                                                                    ramp=(T, m1), tcn=tcn, step=float(A.get("step", 20e-6)))
            k = np.where((cmi > 0) & (t > 2.5))[0]
            if len(k) == 0 and t[-1] < 2.5 + T:   # the solver stopped: say so, never a "no trip"
                say(f"| {sig} | {cn} | | the simulation stopped at {t[-1]:.4f} s (no row) | | | |"); continue
            thr = f"{tp:.2f} / {tn:.2f} / {tc:.2f} / {tcn:.2f}"
            if len(k) == 0:
                say(f"| {sig} | {cn} | {thr} | no trip down to {120 * m1:.0f} V | | | |"); continue
            i = k[0]; vm = 120 * (1 + (m1 - 1) * min(max((t[i] - 2.5) / T, 0), 1))
            mg = {"+ hold-up": rph[i] - tp, "- hold-up": -rnh[i] - tn, "+ main": rp[i] - tc, "- main": -rn[i] - tcn}
            which = min(mg, key=mg.get)
            say(f"| {sig} | {cn} | {thr} | {vm:.1f} | {which} | {rp[i]:+.2f} / {rn[i]:+.2f} | {rph[i]:+.2f} / {rnh[i]:+.2f} |")
    VPK = v0
    if OUT: open(OUT, "w").write("\n".join(LINES) + "\n")


def surge():
    """3b. the + hold-up diode's (DHUP) current at power-on at rest: per half-cycle peaks and the event's
    I2t, against the 1N5401G's IFSM (200 A, one 8 ms half-sine: 160 A2s; 1N5400/D rev. 12 Maximum Ratings)"""
    fo = os.path.join(tempfile.gettempdir(), f"dsurge_{os.getpid()}.txt"); orig = globals()["ngspice"]
    def ng(cir): return orig(cir.replace("quit\n.endc", f"wrdata {fo} @dhup[id] i(VAP)\nquit\n.endc"))
    globals()["ngspice"] = ng
    say("## 3b. The hold-up diode at power-on (at rest; 1N5401G IFSM 200 A one 8 ms half-sine, 160 A2s)")
    say("| mains | peak, A | the first five half-cycles' peaks, A | I2t over 1 s, A2s |")
    say("|---|---|---|---|")
    for m in MAINS[::-1]:
        ip, idh = inrush(m, True)
        d = np.loadtxt(fo); t, i = d[:, 0], d[:, 1]
        k = (t // (1 / 120)).astype(int); pk = [i[k == j].max() for j in range(k.max() + 1)]
        say(f"| {120 * m:.0f} V | {idh:.1f} | {' / '.join(f'{p:.1f}' for p in pk[:5])} | {np.trapezoid(i ** 2, t):.2f} |")
    globals()["ngspice"] = orig; os.path.exists(fo) and os.unlink(fo)
    if OUT: open(OUT, "w").write("\n".join(LINES) + "\n")


def main():
    if A.get("only") == "surge": return surge()
    if A.get("only") == "brownout": return brownout()
    if A.get("only") == "falsetrip": return falsetrip()
    if A.get("only") == "chipmin": return chipmin()
    if A.get("only") == "chipsense": return chipmin_sense()
    t10, t1 = (float(A["opening"]), float("nan")) if "opening" in A else opening()
    if A.get("only") == "opening":
        if OUT: open(OUT, "w").write("\n".join(LINES) + "\n")
        return
    if "only" in A and A["only"] == "inrush":
        CHOLD.clear()
    need = MARGIN * t10
    say(f"\nThe opening to be covered: {t10 * 1e3:.1f} ms (current < 10 %, slowest corner) x {MARGIN} = {need * 1e3:.1f} ms; fully open (VGS < 1 V) "
        f"{t1 * 1e3:.1f} ms\n")
    ipk_full = {}
    for m in (MAINS if CHOLD else []):   # full load as supply_rails.py: the sine's peak the loaded trough less 3 V, into 8 ohm (main reservoirs as nominal)
        ipk = 0.0
        for _ in range(4):
            toff, t, rp, rn, rph, rnh, idh, iap = supply_run(m, ipk, CHOLD[0], 30.0)
            k = (t > 2.8) & (t < 3.0); new = (min(rp[k].min(), -rn[k].max()) - 3.0) / 8.0
            if abs(new - ipk) < 0.005: break
            ipk = new
        ipk_full[m] = ipk
    if CHOLD: say(f"## 2. The supply: normal running and the mains lost (every capacitor at -20 %, the regulators at x {LOADX:g} of their rest load)")
    for chold in CHOLD:   # (only=inrush: none)
        say(f"\n### Hold-ups {chold * 1e6:.0f} uF each (CDE 381LQ, 50 V), at -20 %: {chold * CTOL * 1e6:.0f} uF")
        say("| mains | load | main + trough | hold-up + min | hold-up + crest | hold-up - min (abs) | + hold-up: worst fall to 25.59 V from T, ms (T = sensed) | "
            "T+ needed (hold-up) | T- needed (hold-up, -) | main +: T needed for 10 V | false-trip margin, + hold-up (min - T) | hold-up diode peak, A | primary peak, A |")
        say("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for m in MAINS:
            for lab, ipk in (("rest", 0.0), ("full", ipk_full[m])):
                need_p = []; need_n = []; need_m = []; mins = None
                for ph in np.arange(12) / 12.0:
                    toff, t, rp, rn, rph, rnh, idh, iap = supply_run(m, ipk, chold, ph)
                    kn_ = (t > 2.6) & (t < toff)
                    if mins is None:
                        mins = (rp[kn_].min(), rph[kn_].min(), rph[kn_].max(), -rnh[kn_].max(), idh[(t > 2.5) & (t < toff)].max(), iap[(t > 2.5) & (t < toff)].max())
                    kk = t >= toff
                    # the level the hold-up must still be at when the sense fires so that MARGIN x opening passes before its limit
                    def level_needed(x, lim):
                        tl = fall(t, x, lim, toff)
                        return float(np.interp(tl - need, t, x)) if np.isfinite(tl) else float("nan")
                    need_p.append(max(level_needed(rph, v) for v in LIM_P.values()))
                    need_n.append(max(level_needed(-rnh, v) for v in LIM_N.values()))
                    need_m.append(level_needed(rp, 10.0))
                tp, tn, tm = np.nanmax(need_p), np.nanmax(need_n), np.nanmax(need_m)
                # the fall time from the needed level (worst phase) to 25.59, for the row
                say(f"| {120 * m:.0f} V | {lab} | {mins[0]:.2f} | {mins[1]:.2f} | {mins[2]:.2f} | {mins[3]:.2f} | {need * 1e3:.0f} (by construction of T) | "
                    f"{tp:.2f} | {tn:.2f} | {tm:.2f} | {mins[1] - tp:+.2f} | {mins[4]:.2f} | {mins[5]:.2f} |")
    if "inrush" in A or True:
        say("\n## 3. The charging inrush, at rest (primary referred to a secondary half; 1N5401G IFSM 200 A, one 60 Hz half-cycle)")
        say("| mains | event | primary pk, no hold-up, A | primary pk, with hold-ups, A | hold-up diode pk, A |"); say("|---|---|---|---|---|")
        for m in MAINS:
            for lab, drop in (("power-on", None), ("mains back after 30 cycles", 30), ("mains back after 3 cycles", 3)):
                a = inrush(m, 0, drop); b = inrush(m, 1, drop)
                say(f"| {120 * m:.0f} V | {lab} | {a[0]:.2f} | {b[0]:.2f} | {b[1]:.2f} |")
    if OUT: open(OUT, "w").write("\n".join(LINES) + "\n")


if __name__ == "__main__":
    main()
