"""(power05) Verifier for the speaker switch block (hardware/spice/spk_switch.py), checks 1-7, on testbenches built from the block alone
(so any amp runs it unchanged, with its own rail, speaker and amp output impedance):
  1 Vds: VDSS against 2 x the rail (and the other amps' rails), the TVS's clamp against VDSS
  2 Rds(on): the datasheet worst case over ambient (spk_switch.rds_table), the simulated switch at 5 A both ways (typ / worst corners),
    and what it does to the amp's output impedance and damping
  3 distortion with the switch closed at full power: the speaker current's harmonics through the switch against a 1 uOhm link
  4 the inductive break: the switch opening a DC fault (the rail into the speaker, both polarities): the clamp, the MOSFETs' Vds, the
    TVS's peak power and pulse width against its Fig. 1 rating, the energy the MOSFETs take
  5 switching: the LED on / off to the gates' VGS 4.5 V / 1.0 V, and what the gate charge puts on the speaker (the thump) with the amp's
    output at rest; the open switch's leakage of a full-level signal
  6 (softsw) the soft gate: the band-passed step at the speaker (20 Hz-20 kHz, 2nd-order Butterworth each side) when the switch opens
    and closes on a standing DC, against that DC; the stuck output broken in the linear region (the amp's output stepped to 20 V and to
    the rail, the LED dropped 60 ms later) and the switch closing while the amp plays at full power, each against the MOSFET's SOA
    (Fig. 4-10) derated to Tc 80 C, every point of the event held for the event's whole width: margin >= 2; corners: VGS(th) 2.1 / 3.2 V
    (the worst VOM1271 at 70 C) and typical
  7 (softsw) the mirror half: the hold (UH-20 supply.protection()) keeps the mute from releasing until the switch has closed: the
    switch's slowest closing against the shortest hold (>= 2 x), and the order on the hold's falling node (the fast start, the mute JFETs
    shunts, the un-mute, the veto armed again) in every corner
usage: spk_switch_check.py [rail=supply.RAIL_HI] [iled=17e-3] [zamp=0.01] [re=6.4] [le=0.6e-3] [motional=53,19.9e-3,176e-6] [only=1,2,3,4,5,6,7] [out=report.txt]
The speaker defaults are the UH-20's (supply.py SPEAKER); zamp is the amp's own output impedance at the switch (resistive).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, re, subprocess, math, json
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice"))
import spk_switch as sw, supply, leak

A = dict(rail=supply.RAIL_HI, iled=17e-3, zamp=0.01, re=6.4, le=0.6e-3, motional="53,19.9e-3,176e-6", out="", tamb=70.0, only="1,2,3,4,5,6,7")
for a in sys.argv[1:]:
    k, v = a.split("=", 1); A[k] = v if k in ("motional", "out", "only") else float(v)
TMP = os.path.normpath(os.path.join(os.environ.get("TMPDIR", "/tmp"), "spk_switch_check")); os.makedirs(TMP, exist_ok=True)
LINES = []
def say(s=""): print(s); LINES.append(s)


def speaker(n):
    t = f"RSE {n} sp2 {A['re']}\nLSE sp2 sp3 {A['le']}\n"
    if A["motional"]:
        r, l, c = A["motional"].split(","); t += f"RES sp3 0 {r}\nLES sp3 0 {l}\nCES sp3 0 {c}\n"
    else: t += "VSP3 sp3 0 0\n"
    return t


def run(name, body, cols, tstop, step, corner="typ", opts="", uic=True, vth=None):
    """one transient; returns (t, columns) from wrdata. vth: the MOSFETs' VGS(th) at 25 C (spk_switch.models)"""
    f = os.path.join(TMP, name)
    n = (f"* {name}\n{sw.models(corner, A['iled'], A['tamb'], vth)}{sw.subckt(A['rail'], corner, i_led=A['iled'], tamb_worst=A['tamb'])}{body}"
         f".options {opts or 'reltol=1e-4 abstol=1e-10'}\n.tran {step} {tstop} 0 {step}{' uic' if uic else ''}\n.control\nrun\nwrdata {f}.txt {' '.join(cols)}\nquit\n.endc\n.end\n")
    open(f + ".cir", "w").write(n)
    r = ngrun.run(f + ".cir")
    if not os.path.exists(f + ".txt") or "Timestep too small" in r.stdout + r.stderr: raise SystemExit(f"{name}: ngspice failed\n{r.stdout[-2000:]}")
    d = np.loadtxt(f + ".txt"); os.remove(f + ".txt")
    if d[-1, 0] < tstop * (1 - 1e-6): raise SystemExit(f"{name}: ngspice stopped at {d[-1, 0]:.6g} s of {tstop:g}\n{r.stdout[-2000:]}")
    return d[:, 0], [d[:, 2 * i + 1] for i in range(len(cols))]


def led(t_on=1e-3, t_off=None, name="LED"):
    """the LED from a 30 V source through the resistor that gives iled (VF about 1.45 V): a voltage drive, as the protection's
    Darlington is (Vishay's model needs one: a current source into its LED cannot turn off)"""
    r = (30 - 1.45) / A["iled"]
    src = f"PULSE(0 30 {t_on} 10u 10u {t_off - t_on} 10)" if t_off else f"PWL(0 0 {t_on} 0 {t_on + 10e-6} 30)"
    return f"V{name} lv 0 {src}\nR{name} lv la {r:.1f}\n"


def check1():
    say("## 1. Vds: VDSS against twice the rail, and the TVS clamp against VDSS (CSD19536KCS VDSS 100 V min; SMCJ..CA VC max at IPPM)")
    say("| rail (+10 % mains, no load), V | 2 x rail, V | VDSS, V | TVS | VC max, V | VDSS - VC, V | pass |")
    say("|---|---|---|---|---|---|---|")
    ok = True
    for r, r2, vd, tv, vc, m in sw.vds_table(sorted({30.0, 32.53, 38.0, float(A["rail"])})):
        p = vd >= r2 and m > 0; ok &= p
        say(f"| {r:g} | {r2:g} | {vd:g} | {tv} | {vc:g} | {m:.1f} | {'yes' if p else 'NO'} |")
    return ok


def check2():
    say("\n## 2. On-resistance (data sheet worst case; simulated at 5 A)")
    say(f"Gate drive = the VOM1271's VOC at IF {A['iled'] * 1e3:.0f} mA (min = typical - 0.6 V, Fig. 4 slope -36 mV/C). RDS(on) = the CSD19536KCS's "
        "maximum at VGS 6 V (3.2 mOhm) x Fig. 4-8 at TJ (Tamb + 5.1 A rms in one FET x 62 C/W) x the fitted card's rise from the 6 V overdrive to "
        "this one, VGS(th) at its 3.2 V maximum moved along Fig. 4-6 (spk_switch.rds_max). The overdrive stays above 2 V and VGS under 20 V:")
    say("| Tamb, C | VGS min, V | VGS max, V | TJ, C | 2 x RDS(on) max, mOhm |")
    say("|---|---|---|---|---|")
    ok = True; worst = 0
    for ta, vmin, vmax, tj, r in sw.rds_table(A["iled"]):
        ok &= math.isfinite(r) and vmax <= sw.VGS_MAX; worst = max(worst, r)
        say(f"| {ta:g} | {vmin:.2f} | {vmax:.2f} | {tj:.0f} | {r * 1e3:.1f} |")
    res = {}
    for c in ("typ", "worst"):
        for i in (5.0, -5.0):
            body = f"VLED lv 0 30\nRLED lv la {(30 - 1.45) / A['iled']:.1f}\nXSW la 0 a b SPKSW\nIT 0 a DC {i}\nRB b 0 1m\n"   # on from the .op
            t, (va, vb) = run(f"rds_{c}_{i:+g}", body, ["v(a)", "v(b)"], 1e-3, 20e-6, c, uic=False)
            k = t > 0.5e-3; res[(c, i)] = float(np.mean(va[k] - vb[k]) / i)
    say("| simulated (25 C card / worst corner: VOM1271 min at 70 C, RDS(on) max and VGS(th) max at 80 C) | +5 A, mOhm | -5 A, mOhm |")
    say("|---|---|---|")
    for c in ("typ", "worst"): say(f"| {c} | {res[(c, 5.0)] * 1e3:.2f} | {res[(c, -5.0)] * 1e3:.2f} |")
    rw = max(worst, res[("worst", 5.0)], res[("worst", -5.0)])
    zs = A["re"]; dfa, dfb = zs / A["zamp"], zs / (A["zamp"] + rw)
    say(f"Output impedance at the speaker: {A['zamp'] * 1e3:.1f} mOhm (amp) -> {(A['zamp'] + rw) * 1e3:.1f} mOhm with the switch at its worst "
        f"({rw * 1e3:.1f} mOhm); damping factor at Re {zs} ohm {dfa:.0f} -> {dfb:.0f}; level at the speaker -{20 * math.log10(1 + rw / zs):.4f} dB "
        f"(at Re, the speaker's lowest impedance: at most)")
    return ok and worst <= 0.050, rw


def thd(t, x, f0, ncyc):
    """harmonics 2..10 relative to the fundamental over the last ncyc cycles (uniform resample, coherent)"""
    T = ncyc / f0; n = 4096 * ncyc
    tt = np.linspace(t[-1] - T, t[-1], n, endpoint=False); y = np.interp(tt, t, x)
    Y = np.fft.rfft(y) / n * 2
    h = [abs(Y[ncyc * k]) for k in range(1, 11)]
    return h[0], [hk / h[0] for hk in h[1:]], Y[ncyc]


def check3():
    say("\n## 3. Distortion with the switch closed, full power (speaker current; ideal sine source behind the amp's zamp)")
    say("| f, Hz | amplitude, V pk | corner | THD through the switch, dB | THD through 1 uOhm, dB | difference residual (switch - link), dB re the signal | level change, dB |")
    say("|---|---|---|---|---|---|---|")
    ok = True
    amp = A["rail"] - 3.0
    for f0 in (40.0, 1000.0):
        ncyc = 4 if f0 < 100 else 20
        tset = 20e-3
        tstop = tset + (ncyc + 2) / f0
        step = 1 / f0 / 4000
        for c in ("typ", "worst"):
            out = {}
            for kind in ("sw", "link"):
                link = "XSW la 0 a b SPKSW\n" if kind == "sw" else "RLK a b 1u\n"
                # the LED on from the operating point (no uic): the switch closed and settled before the sine starts, no switching
                # event in the run (the driver's turn-off switch W1 stalls ngspice's timestep at this run's tight tolerances)
                body = f"VLED lv 0 30\nRLED lv la {(30 - 1.45) / A['iled']:.1f}\n" + f"VS s0 0 SIN(0 {amp} {f0} {tset})\nRZ s0 a {A['zamp']}\n{link}" + speaker("b")
                t, (ib,) = run(f"thd_{int(f0)}_{c}_{kind}", body, ["i(VS)"], tstop, step, c, "reltol=1e-7 abstol=1e-10 vntol=1e-9 method=gear maxord=2", uic=False)
                k = t > tset + 1 / f0
                out[kind] = thd(t[k], -ib[k], f0, ncyc)
            a1, hs, y1 = out["sw"]; a2, hl, y2 = out["link"]
            ths = 10 * math.log10(sum(h * h for h in hs) + 1e-30); thl = 10 * math.log10(sum(h * h for h in hl) + 1e-30)
            resid = 10 * math.log10(sum((hs[i] * a1 - hl[i] * a2) ** 2 for i in range(len(hs))) / a2 ** 2 + 1e-30)
            lvl = 20 * math.log10(a1 / a2)
            ok &= resid < -100
            say(f"| {f0:g} | {amp:.1f} | {c} | {ths:.1f} | {thl:.1f} | {resid:.1f} | {lvl:+.4f} |")
    return ok


def check4():
    say("\n## 4. The inductive break: the switch opens a DC fault (the rail into the speaker, settled from the .op) at t = 20 ms")
    say("| fault, V | corner | current at opening, A | clamp (a - b) peak, V | MOSFET Vds peak, V | TVS peak power, W | TVS energy, mJ | "
        "worst TVS window (mean power / Fig. 1 rating at that width, derated to 70 C) | MOSFETs' energy, mJ | speaker after opening, V | pass |")
    say("|---|---|---|---|---|---|---|---|---|---|---|")
    ok = True
    t_ = sw.tvs_for(A["rail"])
    for vf in (A["rail"], -A["rail"]):
        for c in ("typ", "worst"):
            body = (f"VLED lv 0 PWL(0 30 20m 30 20.01m 0)\nRLED lv la {(30 - 1.45) / A['iled']:.1f}\n"
                    f"VS a0 0 {vf}\nRZ a0 a {A['zamp']}\nXSW la 0 a b SPKSW\n" + speaker("b"))
            cols = ["v(a)", "v(b)", "v(xsw.s)", "i(VS)", "v(xsw.t1)", "v(xsw.t2)"]
            t, (va, vb, vs, ivs, vt1, vt2) = run(f"brk_{c}_{vf:+g}", body, cols, 150e-3, 2e-6, c, uic=False)
            itvs = (vt1 - vt2) / float(sw.tvs_model(t_, c)[1])
            k = t > 19.9e-3; ko = t > 20e-3
            i0 = float(np.interp(19.99e-3, t, -ivs))
            vab = va - vb; vds_a = va - vs; vds_b = vb - vs
            ptvs = np.abs(vab * itvs)
            pk = float(ptvs[k].max())
            # the TVS against Fig. 1 over every pulse width: the largest mean power in any window of width w, against PPPM(w) derated
            tu = np.arange(19.9e-3, t[-1], 0.2e-6); pu = np.interp(tu, t, ptvs); cs = np.concatenate([[0], np.cumsum(pu) * 0.2e-6])
            worst = (0, 0, 0)
            for w in np.logspace(-6, -1.7, 40):
                n = int(round(w / 0.2e-6))
                if n < 1 or n >= len(pu): continue
                pm = float(((cs[n:] - cs[:-n]) / (n * 0.2e-6)).max()); rt = sw.interp(sw.TVS_PPPM, w, log=True) * sw.interp(sw.TVS_DERATE, 70)
                if pm / rt > worst[0]: worst = (pm / rt, w, pm)
            e_tvs = float(np.trapezoid(ptvs[k], t[k]))
            e_fet = float(np.trapezoid(np.abs(vab[k] * (-ivs[k]) - vab[k] * itvs[k]), t[k]))   # the switch path's share (the current not in the TVS)
            vds = float(max(np.abs(vds_a[k]).max(), np.abs(vds_b[k]).max()))
            p = vds < sw.VDSS and worst[0] < 1; ok &= p
            say(f"| {vf:+.2f} | {c} | {i0:.2f} | {float(np.abs(vab[k]).max()):.1f} | {vds:.1f} | {pk:.0f} | {e_tvs * 1e3:.1f} | "
                f"{worst[2]:.0f} W over {worst[1] * 1e6:.0f} us = {worst[0] * 100:.0f} % | {e_fet * 1e3:.3f} | "
                f"{float(vb[ko].min()):+.1f} / {float(vb[ko].max()):+.1f} | {'yes' if p else 'NO'} |")
    say("(After the electrical kick the speaker's cone, held off-centre by the DC, swings back: its motional EMF drives the clamp for a few "
        "ms more. That is most of the TVS energy.)")
    say(f"(CSD19536KCS EAS 806 mJ, single pulse avalanche; with the soft gate the MOSFETs take the break in their linear region: their SOA "
        f"is check 6's; {t_[0]}: 1500 W 10/1000 us, Fig. 1 / Fig. 2)")
    return ok


def check5():
    say("\n## 5. Switching: the LED on at 1 ms (off at 1.5 s), the amp's output at rest (0 V behind zamp)")
    say("| corner | LED on -> VGS 4.5 V, ms | -> VGS 90 % of final, ms | final VGS, V | LED off -> VGS 1.0 V, ms | speaker peak at turn-on, mV | at turn-off, mV | "
        "open switch: 20 V pk 1 kHz at a, speaker level, dB | slow off (the LED ramped down over 2 ms and left at 0.1 uA, as a Darlington "
        "turning off leaves it): LED < 1 uA -> VGS 1.0 V, ms (pass: within 1.2 x the stepped LED's) |")
    say("|---|---|---|---|---|---|---|---|---|")
    ok = True
    for c in ("typ", "worst"):
        body = led(t_on=1e-3, t_off=1.5) + f"VS a0 0 0\nRZ a0 a {A['zamp']}\nXSW la 0 a b SPKSW\n" + speaker("b")
        t, (vg, vs, vb) = run(f"sw_{c}", body, ["v(xsw.g)", "v(xsw.s)", "v(b)"], 1.7, 20e-6, c)
        vgs = vg - vs
        t45 = t[np.argmax(vgs > 4.5)] - 1e-3
        fin = vgs[(t > 1.4) & (t < 1.5)].mean()
        t10 = t[np.argmax(vgs > 0.9 * fin)] - 1e-3
        k = t > 1.5; t1 = t[k][np.argmax(vgs[k] < 1.0)] - 1.5
        pon = float(np.abs(vb[(t > 1e-3) & (t < 1.5)]).max()); poff = float(np.abs(vb[t > 1.5]).max())
        body = led(t_on=1.0, t_off=2.0) + f"VS a0 0 SIN(0 20 1k)\nRZ a0 a {A['zamp']}\nXSW la 0 a b SPKSW\n" + speaker("b")
        t, (vb2, va2) = run(f"leak_{c}", body, ["v(b)", "v(a)"], 10e-3, 1e-6, c)
        k = t > 5e-3; lk = 20 * math.log10(float(np.abs(vb2[k]).max()) / 20)
        # the LED from 30 V through its resistor, ramped down to 0.9 V over 2 ms from 10 ms (0.1 uA left: an off driver's leakage, never
        # exactly 0 A): the fast turn-off must still engage (VOM1271 doc. 83469 rev. 1.9 p. 2, Switching Characteristics: toff 65 us typ)
        body = (f"VLED lv 0 PWL(0 30 10m 30 12m 0.9)\nRLED lv la {(30 - 1.45) / A['iled']:.1f}\n"
                f"VS a0 0 0\nRZ a0 a {A['zamp']}\nXSW la 0 a b SPKSW\n" + speaker("b"))
        t, (vg3, vs3, il3) = run(f"slow_{c}", body, ["v(xsw.g)", "v(xsw.s)", "i(VLED)"], 0.3, 5e-6, c, uic=False)
        k = t > 10e-3; il3 = -il3
        tl = t[k][np.argmax(il3[k] < 1e-6)] if (il3[k] < 1e-6).any() else None
        tg = t[k][np.argmax((vg3 - vs3)[k] < 1.0)] if ((vg3 - vs3)[k] < 1.0).any() else None
        slow = (tg - tl) if (tl is not None and tg is not None) else float("inf")
        ok &= pon < 1e-3 and lk < -60 and slow < 1.2 * t1
        say(f"| {c} | {t45 * 1e3:.1f} | {t10 * 1e3:.1f} | {fin:.2f} | {t1 * 1e3:.1f} | {pon * 1e3:.3f} | {poff * 1e3:.3f} | {lk:.1f} | "
            f"{slow * 1e3:.1f} |")
    return ok


from scipy.signal import butter, sosfilt
CORNERS = (("typ", None, "typical"), ("worst", 2.1, "VGS(th) 2.1 V, worst VOM1271"), ("worst", 3.2, "VGS(th) 3.2 V, worst VOM1271"))


def band_peak(t, x, a):
    """the band-passed (20 Hz-20 kHz, 2nd-order Butterworth each side, 1 MHz grid) peak of x after a, the start value removed"""
    tu = np.arange(t[0], t[-1], 1e-6); xu = np.interp(tu, t, x)
    y = sosfilt(butter(2, [20, 20000], btype="bandpass", fs=1e6, output="sos"), xu - xu[0]); return float(np.abs(y[tu >= a]).max())


def traj(t, v, i, p):
    """every point of the event (FET power above 10 % of its peak, first to last) held for the event's whole width: the least
    SOA margin I_SOA(V, width, Tc 80 C) / I, where, and the width"""
    k = np.nonzero(p > p.max() / 10)[0]; a, b = k[0], k[-1] + 1; tp = t[k[-1]] - t[k[0]]
    r = np.array([abs(ii) / sw.soa_i(max(abs(vv), 1.0), tp) for vv, ii in zip(v[a:b], i[a:b])]); j = int(np.argmax(r))
    return 1 / r[j], abs(v[a:b][j]), abs(i[a:b][j]), tp


def check6():
    say(f"\n## 6. The soft gate (RGX {sw.RGX / 1e3:g}k, CGX {sw.CGX * 1e6:g} uF): steps at a standing DC, the stuck output, closing while playing")
    say("Steps: the amp's output at a standing DC behind zamp; the switch opens (the LED stepped off) and closes (stepped on); the band-passed "
        "peak at the speaker against the DC (an abrupt gate: about 7.5 x opening, 0.9 x closing)")
    say("| corner | DC, mV | opening: band peak, mV (x DC) | LED off -> VGS 1.0 V, ms | closing: band peak, mV (x DC) |")
    say("|---|---|---|---|---|")
    ok = True
    led_r = (30 - 1.45) / A["iled"]
    for c, vth, nm in CORNERS:
        for vdc in (0.010, 0.031):
            body = f"VLED lv 0 PWL(0 30 0.5 30 0.50001 0)\nRLED lv la {led_r:.1f}\nVS a0 0 {vdc}\nRZ a0 a {A['zamp']}\nXSW la 0 a b SPKSW\n" + speaker("b")
            t, (vb, vg, vs) = run(f"so_{c}_{vth}_{vdc}", body, ["v(b)", "v(xsw.g)", "v(xsw.s)"], 1.3, 10e-6, c, uic=False, vth=vth)
            po = band_peak(t, vb, 0.5); k = t > 0.5; tg = t[k][np.argmax((vg - vs)[k] < 1.0)] - 0.5
            body = f"VLED lv 0 PWL(0 0 0.2 0 0.20001 30)\nRLED lv la {led_r:.1f}\nVS a0 0 {vdc}\nRZ a0 a {A['zamp']}\nXSW la 0 a b SPKSW\n" + speaker("b")
            t, (vb,) = run(f"sc_{c}_{vth}_{vdc}", body, ["v(b)"], 1.6, 10e-6, c, vth=vth)
            pc = band_peak(t, vb - vb[0], 0.2)
            ok &= po < 2.0 * vdc and pc < 1.0 * vdc
            say(f"| {nm} | {vdc * 1e3:g} | {po * 1e3:.2f} ({po / vdc:.2f}) | {tg * 1e3:.1f} | {pc * 1e3:.2f} ({pc / vdc:.2f}) |")
    say("\nThe stuck output: the amp's output stepped to V at 1.5 s, the LED dropped at 1.56 s; and closing while playing: the LED on at 50 ms "
        f"with the amp at {A['rail'] - 3:.1f} V peak, 220 Hz. Margin: the SOA current (Fig. 4-10, derated to Tc 80 C) / the current, every point "
        "held for the event's whole width (P above 10 % of its peak)")
    say("| event | corner | FETs' energy, mJ | peak power, W | width, ms | least margin, at | pass (>= 2) |")
    say("|---|---|---|---|---|---|---|")
    for c, vth, nm in CORNERS:
        for v in (20.0, A["rail"]):
            body = (f"VLED lv 0 PWL(0 30 1.56 30 1.56001 0)\nRLED lv la {led_r:.1f}\nVS a0 0 PWL(0 0 1.5 0 1.50001 {v})\nRZ a0 a {A['zamp']}\n"
                    f"XSW la 0 a b SPKSW\n" + speaker("b"))
            t, (va, vb, ivs, vt1, vt2) = run(f"st_{c}_{vth}_{v}", body, ["v(a)", "v(b)", "i(VS)", "v(xsw.t1)", "v(xsw.t2)"], 2.0, 2e-6, c, uic=False, vth=vth)
            m = t > 1.5; itv = (vt1 - vt2) / float(sw.tvs_model(sw.tvs_for(A["rail"]), c)[1]); vds = va - vb; ifet = -ivs - itv
            pf = vds * ifet; mg, vv, ii, tp = traj(t[m], vds[m], ifet[m], pf[m]); p = mg >= 2; ok &= p
            say(f"| stuck at {v:+.1f} V | {nm} | {np.trapezoid(pf[m], t[m]) * 1e3:.1f} | {pf[m].max():.1f} | {tp * 1e3:.2f} | {mg:.2f} at {vv:.1f} V / {ii:.2f} A | {'yes' if p else 'NO'} |")
        body = (f"VLED lv 0 PWL(0 0 50m 0 50.01m 30)\nRLED lv la {led_r:.1f}\nVS a0 0 SIN(0 {A['rail'] - 3:.2f} 220)\nRZ a0 a {A['zamp']}\n"
                f"XSW la 0 a b SPKSW\n" + speaker("b"))
        t, (va, vb, ivs, vg, vs) = run(f"pl_{c}_{vth}", body, ["v(a)", "v(b)", "i(VS)", "v(xsw.g)", "v(xsw.s)"], 0.9, 5e-6, c, vth=vth)
        m = t > 0.05; vds = va - vb; ifet = -ivs; pf = vds * ifet; mg, vv, ii, tp = traj(t[m], vds[m], ifet[m], pf[m]); p = mg >= 2; ok &= p
        g = vg - vs; t45 = t[np.argmax(g > 4.5)] - 0.05
        say(f"| closing while playing (VGS 4.5 V at +{t45 * 1e3:.0f} ms) | {nm} | {np.trapezoid(pf[m], t[m]) * 1e3:.1f} | {pf[m].max():.1f} | {tp * 1e3:.2f} | "
            f"{mg:.2f} at {vv:.1f} V / {ii:.2f} A | {'yes' if p else 'NO'} |")
    say("(Steps pass at opening < 2 x and closing < 1 x the standing DC: the abrupt gate's 7.5 x is what the soft gate is for. The bar for the "
        "whole amp, the band-passed speaker peak against its idle hiss + 20 dB, is the amp's harness's: power_thump.py)")
    return ok


def hold_models(bf=None):
    """(check 7) the amp's own cards (supply.PROTECT_MODELS: BC846B / BC856B, the VO617A-3's LED) and the 1N4148's; bf "min" / "max": the
    transistors at their sheets' gain limits (power._bf)"""
    import power
    m = "\n".join(l for l in supply.PROTECT_MODELS.splitlines() if l.startswith((".model BC846B", ".model BC856B", ".model TCETLED")))
    return (power._bf(m, bf) if bf else m) + "\n.model D1N4148 D(IS=4.352n N=1.906 BV=110 IBV=0.0001 RS=0.6458 CJO=0.7048p VJ=0.869 M=0.03 FC=0.5 TT=3.48n)\n"


# the hold as UH-20 builds it (supply.protection()): CHH, RHH1, RHH2, QB3's divider on it and QVI's, which hangs on the dump's collector (at prt while no dump runs)
HOLD = dict(chh=4.7e-6, rhh1=2.2e3, rhh2=1e6, rled=2.0e3, rb3h=1e6, divs=(("B3", 64.9e3, "h"), ("VI", 220e3, "prt")))   # combo05: no fast start, no QFS;
# combo-ss (the loop-closed mute): B3 is the mute, so QMG / JMH are gone, and the veto QMV reads the VO617A-3 LED's anode (prb3a)


def check7():
    """(softsw, the mirror half) the mute never begins to release unless the switch has closed. The bench is the amp's own drive: the
    VOM1271's LED from the + reservoir through RLED, its cathode taken from the reservoir to 0.8 V (the Darlington) at 0.5 s; the
    hold charged from the LED's anode; each transistor on its own load as in UH-20 (combo-ss, the loop-closed mute: B3 is the mute):
    QB3 on QB3D's divider (the VO617A-3 and the shunts' gate network: the un-mute begins once the gates are under -0.5 V, the PN4393's
    least VGS(off), and is complete under -3 V, its greatest), QVI on the veto's base (QMV: through its delay, RVD / CVD / QVD, from the VO617A-3 LED's anode, against half of the 18 V supply, 100k to
    ground, so the veto can act only while B3 is engaged). Pass: the switch's slowest closing (LED on -> VGS 4.5 V, any corner) at most
    half the shortest hold (LED on -> the un-mute begins; CHH -10 %, the reservoir at -10 % mains, the transistors' least gain); in every hold
    corner the un-mute begins and completes, and the veto's base stays under 0.5 V from the switch's closing to the end (QVI
    holds it down for as long as no dump runs, 2026-12-27)"""
    say("\n## 7. (softsw) The mirror half: the mute never begins to release unless the switch has closed")
    rest = A["rail"] / 1.1                                   # the reservoir at rest, nominal mains (A['rail'] is +10 %, no load)
    def bench(name, rp, chh, bf, corner, vth, tend=7.0, hot=False):
        h = HOLD; rled = h["rled"]
        body = (f"VRP rp 0 {rp:.3f}\nVDD dd 0 18\nVEE vee 0 -15\nRLEDX rp la {rled:g}\nVLK lk 0 PWL(0 {rp:.3f} 0.5 {rp:.3f} 0.50001 0.8)\n"
                f"XSW la lk a b SPKSW\nRZ a 0 {A['zamp']}\n" + speaker("b") +
                f"RHH1 la ha {h['rhh1']:g}\nDHH ha h D1N4148\nCHH h 0 {chh:g}\nRHH2 h 0 {h['rhh2']:g}\n" + (f"RLK h 0 {leak.ins_r('PET-MKS2', HOLD['chh'], 'sheet70'):g}\n" if hot else ""))
        for nm, r2, src in h["divs"]: body += f"R{nm}1 {src} b{nm} 1Meg\nR{nm}2 b{nm} 0 {r2:g}\nQ{nm} c{nm} b{nm} 0 BC846B\n"
        body += f"RB3H la bB3 {h['rb3h']:g}\n"      # (2026-12-25) a dark LED mutes by itself
        body += (("VPRT prt 0 19.3\nRRG prt jg 10Meg\nRFSC jg cFS 4.7Meg\n" if any(d[0] == "FS" for d in h["divs"]) else "VPRT prt 0 19.3\nRRG prt jg 10Meg\n") +
                 "RB3P dd p3 100k\nRB3Q p3 cB3 220k\nQB3D l3 p3 dd BC856B\nVB3L l3 l3b 0\nDB3 l3b k3 TCETLED\nRB3L k3 0 2.2k\n"
                 "BB3 0 gb3e I=0.5*max(I(VB3L),0)*min(max(-V(gb3e)/0.3,0),1)\nRB3G gb3e vee 1Meg\nRB3S gb3e gb3 6.81k\nCB3G gb3 0 220n\n"
                 "RVD l3 vd 267k\nCVD vd 0 0.22u\nRVA dd vr 100k\nRVB vr 0 100k\nDVD vd ve D1N4148\nRVE ve vr 1Meg\nQVD cVI vr ve BC856B\nRMV2 cVI 0 100k\nRMGX cMG 0 1Meg\n")
        f = os.path.join(TMP, name)
        n = (f"* {name}\n{sw.models(corner, A['iled'], A['tamb'], vth)}{hold_models(bf)}{sw.subckt(A['rail'], corner, i_led=A['iled'], tamb_worst=A['tamb'])}"
             f"{body}.options reltol=1e-4 abstol=1e-11\n.tran 100u {tend} 0 100u\n.control\nrun\nwrdata {f}.txt v(xsw.g) v(xsw.s) v(h) v(jg) v(gb3) v(cMG) v(cVI) v(la)\nquit\n.endc\n.end\n")
        open(f + ".cir", "w").write(n); r = ngrun.run(f + ".cir")
        if not os.path.exists(f + ".txt"): raise SystemExit(f"{name}: ngspice failed\n{r.stdout[-2000:]}")
        d = np.loadtxt(f + ".txt"); os.remove(f + ".txt"); t = d[:, 0]; c = [d[:, 2 * i + 1] for i in range(8)]
        k = t > 0.5
        def first(m): return float(t[k][np.argmax(m[k])] - 0.5) if m[k].any() else float("nan")
        kc = t > 0.5 + max(first(c[0] - c[1] > 4.5), 0) if (c[0] - c[1] > 4.5)[k].any() else t > 1e9
        return dict(close=first(c[0] - c[1] > 4.5), fs=first(c[3] > 9.4 + 0.8), b3=first(c[4] < -3.0), um0=first(c[4] < -0.5),
                    um1=first(c[4] < -3.0), veto=float(c[6][kc].max()) if kc.any() else float("nan"), h0=float(np.interp(0.5, t, c[2])))
    ok = True
    say("Closing (LED on -> VGS 4.5 V) at the switch's corners, the hold at its nominal parts:")
    say("| switch corner | LED on -> VGS 4.5 V, ms |")
    say("|---|---|")
    tcl = []
    for c, vth, nm in CORNERS:
        r = bench(f"h7c_{c}_{vth}", rest, HOLD["chh"], None, c, vth, tend=1.5); tcl.append(r["close"])
        say(f"| {nm} | {r['close'] * 1e3:.0f} |")
    say("\nThe hold (LED on at 0 ms; each time the moment that stage has let go):")
    say("| hold corner | hold at LED on, V | un-mute begins (gates < -0.5 V), ms | un-mute complete (gates < -3 V), ms | veto's base after the closing, max V | order | hold / slowest closing |")
    say("|---|---|---|---|---|---|---|")
    for nm, rp, chh, bf in (("nominal", rest, HOLD["chh"], None), ("CHH -10 %, -10 % mains", rest * 0.9, HOLD["chh"] * 0.90, None),
                            ("CHH -10 %, -10 % mains, least gain", rest * 0.9, HOLD["chh"] * 0.90, "min"), ("CHH +10 %, +10 % mains, least gain", rest * 1.1, HOLD["chh"] * 1.10, "min"),
                            ("CHH -10 % and leaking at 70 C (2026-12-25), -10 % mains, least gain", rest * 0.9, HOLD["chh"] * 0.90, "min")):
        r = bench(f"h7h_{len(nm)}_{rp:.1f}_{chh:.3g}", rp, chh, bf, "typ", None, hot="leaking" in nm)
        order = r["um0"] <= r["um1"] and r["veto"] < 0.5; ratio = r["um0"] / max(tcl); p = order and ratio >= 2.0; ok &= p
        say(f"| {nm} | {r['h0']:.1f} | {r['um0'] * 1e3:.0f} | {r['um1'] * 1e3:.0f} | {r['veto']:.3f} | "
            f"{'yes' if order else 'NO'} | {ratio:.2f}{'' if p else ' (FAIL)'} |")
    say("(Pass: the order holds and the hold is at least twice the slowest closing. The whole amp's runs give the same order on the real "
        "supply: UH-20 DESIGN.md 'The mirror half')")
    return ok


if __name__ == "__main__":
    say(f"# Speaker switch check: rail {A['rail']} V, LED {A['iled'] * 1e3:.0f} mA, amp output {A['zamp'] * 1e3:.1f} mOhm, speaker Re {A['re']} / "
        f"Le {A['le'] * 1e3:.2f} mH, motional {A['motional'] or 'none'}; worst corner at {A['tamb']:g} C; TVS {sw.tvs_for(A['rail'])[0]}")
    ON = set(A["only"].split(",")); r = {}   # only=6 (e.g.): just those checks
    if "1" in ON: r["vds"] = check1()
    if "2" in ON: r["rds"], rw = check2()
    if "3" in ON: r["thd"] = check3()
    if "4" in ON: r["break"] = check4()
    if "5" in ON: r["switching"] = check5()
    if "6" in ON: r["soft gate"] = check6()
    if "7" in ON: r["mirror"] = check7()
    say("\n" + " ".join(f"{k}: {'PASS' if v else 'FAIL'}" for k, v in r.items()))
    if A["out"]: open(A["out"], "w").write("\n".join(LINES) + "\n")
