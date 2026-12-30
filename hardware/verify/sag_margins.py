"""sag_margins.py: Sag's electrical margins at worst tolerance (2026-12-16, v0.5 final 8.47 V droop): the limiter node (LTT), the ideal
diode (SAS), the reservoir buffer (SRV), the tail sink (LTS, cure D + 100k, and its leakage corner) and the two injections (INN / INP) against their knees at minimum supply
(opamp_headroom.py's own limits(): OPA2197 guaranteed swing at 10k, hot, knee 0.25 V), and the pair's regulators at 108 V mains.
Constants from the tree (blocks.py, opamp_headroom.py); part tolerances from the sheets named inline. Prints the tree stamp.
    python3 hardware/verify/sag_margins.py   (exit 1 on any FAIL)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, math
import scratch
TREE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(TREE, "hardware", "spice")); sys.path.insert(0, os.path.join(TREE, "hardware", "verify"))
import treestamp; treestamp.emit()
import blocks as B, pots as P
sys.argv = ["opamp_headroom.py", "--static", "OUT=" + scratch.folder(prefix="sag_margins_")]
import opamp_headroom as OH
VT = lambda tc: 1.380649e-23 * (273.15 + tc) / 1.602176634e-19
def vbe(i, tc, Is=6.734e-15, n=1.0, xti=3.0, eg=1.11):   # SPICE's diode law with Is(T) (Xti, Eg): the 2N3904 / 1N4148 models in blocks.py
    T, T0 = 273.15 + tc, 300.15; IsT = Is * (T / T0) ** (xti / n) * math.exp((T / T0 - 1) * eg / (n * VT(tc)))
    return n * VT(tc) * math.log(i / IsT + 1)
KN = OH.KNEE; fails = 0
def row(ok, s):
    global fails; fails += not ok; print(f"  {'PASS' if ok else 'FAIL'}  {s}")
# Vr: the 18 V (opamp_headroom's V18, LM317AT worst tolerance) through 20k / 10k (1 %), the OPA2197 follower (VOS 250 uV max, SBOS737C)
ra, rb = B.VR_DIV
vr_max = OH.V18[1] * rb * 1.01 / (ra * 0.99 + rb * 1.01) + 250e-6
vr_min = OH.V18[0] * rb * 0.99 / (ra * 1.01 + rb * 0.99) - 250e-6
# Dmax: LM4040C25 (TI SNOS633: C grade +/-0.5 % at 25 C, tempco 100 ppm/C max over 0-70 C: +/-0.45 % more), the tail's 29.4k and the
# transimpedance 100k at 1 %, the sink's VOS 250 uV, alpha <= 1, DURCHHANG at its CW end (the divider 0.99998)
vref_max = B.LT_VREF * (1 + 0.005 + 0.0045)
dmax_max = (vref_max + 250e-6) / (B.LT_RE * 0.99) * B.LT_R * 1.01
dmax_nom = B.LT_VREF / B.LT_RE * B.LT_R * 0.9963
print(f"== Sag's soft limiter and reservoir at worst tolerance (Vr {vr_min:.3f}-{vr_max:.3f} V; full-scale droop {dmax_nom:.2f} V nominal, at most {dmax_max:.3f} V)")
# the sense rectifier (SNA, SNB) and the limiter's input stage (LTI) at the largest speaker current: the LM3886's output current
# limit, 11.5 A typical (TI SNAS091C p. 4; 7 A min, no maximum given). Past it nothing changes: at 1 A the limiter already sits at
# tanh(Reff / Dmax x 1 A) of its full scale, so a sense held at its swing limit cannot move the droop.
I_SPK = 11.5; sat1 = math.tanh(42.35 / 8.47 * 1.0)   # Reff 42.35 ohm, Dmax 8.47 V (blocks.sag_tanh)
vs = 0.1 * I_SPK * 1.001; vf_sr = max(vbe(vs / 1e3, tc, Is=4.352e-9, n=1.906) + vs / 1e3 * 0.6458 for tc in (0.0, 25.0, 70.0))
(lo, hi), _ = OH.limits("SNA"); sna = -(vs * 1.002) - vf_sr
row(sna >= lo + KN, f"SNA, the sense's half-wave stage at {I_SPK:g} A: {sna:.3f} V (-0.1 ohm x i x 1k / 1k less the 1N4148, cold) against its low knee {lo + KN:.2f} V: margin {sna - lo - KN:+.2f} V")
(lo, hi), _ = OH.limits("SNB"); snb = I_SPK * 1.004
row(snb <= hi - KN, f"SNB, the sense's summer at {I_SPK:g} A (LM3886 limit, typical; 1 V/A, 0.1 % parts): {snb:.3f} V against {hi - KN:.2f} V: margin {hi - KN - snb:+.2f} V "
    f"(past it: the limiter is at {100 * sat1:.3f} % of full scale from 1 A, so clipping here moves nothing)")
(lo, hi), _ = OH.limits("LTI"); lti = -snb * B.LT_RF / B.LT_RIN * 1.002
row(lti >= lo + KN, f"LTI, the limiter's input stage: -{B.LT_RF / 1e3:g}k / {B.LT_RIN / 1e3:g}k x {snb:.2f} V = {lti:.3f} V against {lo + KN:.2f} V: margin {lti - lo - KN:+.2f} V")
# the rows where less current is the bad direction: none of the headroom rows (each is worse with more current). The one statement that
# needs the current large is SNB's consequence (past its knee nothing moves because the limiter is saturated): it holds from 1 A, and
# the LM3886's guaranteed minimum limit is 7 A (SNAS091C p. 4).
I_MIN = 7.0; sat7 = math.tanh(42.35 / 8.47 * I_MIN)
row(1.0 <= I_MIN, f"SNB's consequence at the LM3886's 7 A minimum limit: the limiter at {100 * sat7:.4f} % of full scale (saturated from 1 A, {100 * sat1:.3f} %)")
(lo, hi), _ = OH.limits("LTT"); node = vr_max + dmax_max
row(node <= hi - KN, f"LTT, the limiter node: at most Vr {vr_max:.3f} + {dmax_max:.3f} = {node:.3f} V against its knee {hi - KN:.2f} V "
    f"(+18 V at its minimum {OH.V18[0]:.2f} V less the guaranteed swing; the 17.98 V macro top less the swing and knee is {17.98 - 0.3 - KN:.2f} V): margin {hi - KN - node:+.2f} V")
low_node = vr_min - dmax_max   # the tanh is odd: the node's other excursion
row(low_node >= lo + KN, f"LTT's other excursion: at least {low_node:.3f} V against its low knee {lo + KN:.2f} V: margin {low_node - lo - KN:+.2f} V")
ich = (dmax_max) / 33e3; vf = max(vbe(ich, tc, Is=4.352e-9, n=1.906, xti=3.0, eg=1.11) + ich * 0.6458 for tc in (0.0, 25.0, 70.0))
(lo, hi), _ = OH.limits("SAS"); sas = node + vf
row(sas <= hi - KN, f"SAS, the ideal diode charging: node {node:.3f} + the 1N4148 at {1e3 * ich:.2f} mA, cold, {vf:.3f} V = {sas:.3f} V against its knee {hi - KN:.2f} V: margin {hi - KN - sas:+.2f} V")
(lo, hi), _ = OH.limits("SRV")
row(node <= hi - KN, f"SRV, the reservoir's buffer: at most {node:.3f} V against {hi - KN:.2f} V: margin {hi - KN - node:+.2f} V")
inj = dmax_max * 1.002   # 0.1 % resistors, the difference amplifier's gain 1.0
(lo, hi), _ = OH.limits("INN")
row(inj <= hi - KN, f"INN, the LM337's injection: 1.0 x (dsg - Vr) at most {inj:.3f} V against {hi - KN:.2f} V: margin {hi - KN - inj:+.2f} V")
injp = -inj * B.IN_P[1] / B.IN_P[0]
row(injp >= lo + KN, f"INP, the LM317's injection: -{B.IN_P[1] / 1e3:g}k / {B.IN_P[0] / 1e3:g}k x at most {injp:.3f} V against {lo + KN:.2f} V: margin {injp - lo - KN:+.2f} V")
# the tail sink (cure D + 100k, blocks.sag_tanh): the OPA2197 half drives QLTA's base through LT_RQ[0] (49.9k), LT_RQ[1] (10k) from the
# base to V-, so its output sits at (1 + 49.9k / 10k) x the base's height above V- plus 49.9k x QLTA's base current; LT_RBE (100k)
# across QLTB's base-emitter carries the whole tail while it is under about 5 uA (QLTB off: one junction), both junctions above that.
# The base's height: Ve (frac x 2.5 V) + VbeB + VbeA, Gummel-Poon DC with the 2N3904 card's numbers (blocks.MODELS: Is, Ise, Ne, Bf,
# Xti, Xtb, Eg, Vaf; checked against the tree's ngspice deck at nominal parts, leak_law, within 5 mV). Spread: the card's Is (and Ise)
# x3 / /3, about -/+30 mV per junction (the sheet gives no VBE at these currents: a stated spread, the one the cure study used);
# LT_RQ at 1 % corners; the reference at its tolerance; RE 1 %. Temperatures 0 / 25 / 70 C ("hot" is 70 C for electrical margins).
IS3904, ISE3904, NE3904, BF3904, XTI3904, XTB3904, EG3904, VAF3904 = 6.734e-15, 6.734e-15, 1.259, 416.4, 3.0, 1.5, 1.11, 74.03
assert all(f"{k}={v}" in B.MODELS for k, v in (("Is", "6.734f"), ("Ise", "6.734f"), ("Ne", "1.259"), ("Bf", "416.4"), ("Vaf", "74.03"), ("Xtb", "1.5"))), "the 2N3904 card changed: update the sink arithmetic"
def _card(tc, kis):
    r = (273.15 + tc) / 300.15; vt = VT(tc)
    return (kis * IS3904 * r ** XTI3904 * math.exp((r - 1) * EG3904 / vt),
            kis * ISE3904 * r ** (XTI3904 / NE3904) * math.exp((r - 1) * EG3904 / (NE3904 * vt)) / r ** XTB3904, BF3904 * r ** XTB3904, vt)
def _iq(v, vce, c):   # (Ic, Ib) of one 2N3904 at Vbe v
    ist, iset, bf, vt = c; ic = ist * math.expm1(v / vt) * (1 + vce / VAF3904); return ic, ic / bf + iset * math.expm1(v / (NE3904 * vt))
def _bis(f, target, lo=0.0, hi=1.2):
    for _ in range(200):
        m = 0.5 * (lo + hi); lo, hi = (m, hi) if f(m) < target else (lo, m)
    return 0.5 * (lo + hi)
def sink_out(frac, tc, kis=1.0, vref=B.LT_VREF, re=B.LT_RE, r1=B.LT_RQ[0], r2=B.LT_RQ[1], vcol=14.4):
    """the sink op-amp's output above V- (V) and the tail (A)"""
    c = _card(tc, kis); ve = frac * vref; it = ve / re
    vbb = _bis(lambda v: sum(_iq(v, vcol - ve, c)) + v / B.LT_RBE, it)
    iea = _iq(vbb, vcol - ve, c)[1] + vbb / B.LT_RBE
    vba = _bis(lambda v: sum(_iq(v, vcol - ve - vbb, c)), iea)
    return (ve + vbb + vba) * (1 + r1 / r2) + r1 * _iq(vba, vcol - ve - vbb, c)[1], it
(lo, hi), _ = OH.limits("LTS"); sw_lo = OH.PART["OPA2197"]["sw"]["10k"][0]; vneg_hi = -OH.V15N[0]
vref_min = B.LT_VREF * (1 - 0.005 - 0.0045)
lowk = dict(kis=3.0, vref=vref_min, re=B.LT_RE * 1.01, r1=B.LT_RQ[0] * 0.99, r2=B.LT_RQ[1] * 1.01)
for sag_k in (0.0, 0.1, 10.0):
    frac = P.sag_built(sag_k); outs = [(tc, *sink_out(frac, tc, **lowk)) for tc in (0.0, 25.0, 70.0)]
    o70 = outs[-1][1]
    row(o70 >= sw_lo + KN, f"LTS, the tail sink at Sag {sag_k:g} ({1e6 * outs[-1][2]:.4g} uA), low corner (Is x3, divider gain "
        f"{1 + lowk['r1'] / lowk['r2']:.3f}): output above V- " + " / ".join(f"{o:.3f}" for _, o, _ in outs) + f" V at 0 / 25 / 70 C against "
        f"swing + knee {sw_lo + KN:.2f} V (its load 40.1k: the 10k figure is conservative): margin at 70 C {o70 - sw_lo - KN:+.2f} V")
highk = dict(kis=1 / 3.0, vref=vref_max, re=B.LT_RE * 0.99, r1=B.LT_RQ[0] * 1.01, r2=B.LT_RQ[1] * 0.99)
o_hi = max(sink_out(P.sag_built(10.0), tc, **highk)[0] for tc in (0.0, 25.0, 70.0)); out_abs = vneg_hi + o_hi
row(out_abs <= hi - KN, f"LTS, the top side, Sag 10, cold, high corner (Is /3, divider gain {1 + highk['r1'] / highk['r2']:.3f}): output "
    f"{out_abs:+.3f} V (absolute, V- at its least negative {vneg_hi:.2f} V) against its high knee {hi - KN:+.2f} V: margin {hi - KN - out_abs:+.2f} V")
# the leakage corner (leak.py, leak:sheet70): QLTA's and QLTB's sheet-maximum ICEX at 70 C reach the tail whatever the op-amp does, so
# the tail cannot go below their sum; under it the sink's op-amp saturates low. A graded consequence (the corner rule):
# reported here, judged by the corner rows against the ceiling (0.5 LU / 0.5 dB at every position Sag 0-0.5, non-decreasing).
import leak as LK
i_floor = 2 * LK.leak_amps("Q2N3904", "sheet70"); f_floor = i_floor * B.LT_RE / B.LT_VREF
s_floor = _bis(lambda k: P.sag_built(k), f_floor, 0.0, 10.0)
print(f"  INFO  LTS at leak:sheet70 (QLTA + QLTB ICEX at their sheet maximum, leak.py's Q2N3904 entry): the tail cannot go below {1e6 * i_floor:.3f} uA "
      f"(frac {f_floor:.4f}, the tail of Sag {s_floor:.3f}); below that setting the sink's op-amp saturates low and the law is flat; "
      f"above it, the leakage adds to the tail (continuous, non-decreasing). Its consequence: the corner rows (leak_level), not a margin row")
print("== the pair's regulators at 108 V mains (the + and - reservoirs' full-power trough, supply_rails.py)")
tr = OH.TROUGH108_FULL; vp_max0 = OH.V15[1]; vn_max0 = OH.V15N[1]
row(tr - (vp_max0 + 3) >= 0, f"LM317 (the pair's +15 V) at Sag 0: max {vp_max0:.2f} + 3 V against {tr:.2f} V: margin {tr - vp_max0 - 3:+.2f} V; "
    f"Sag moves its output down by up to {abs(injp):.2f} V, so its margin only grows (Sag 10: {tr - (vp_max0 + injp) - 3:+.2f} V)")
print(f"  INFO  LM337 (the pair's -15 V): |V-| max {vn_max0:.2f} V at Sag 0; Sag moves it toward ground by up to {inj:.2f} V (|V-| down to "
      f"{OH.V15N[0] - inj:.2f} V at Sag 10, worst tolerance), so its dropout margin only grows")
print(f"sag_margins: {fails} FAIL"); treestamp._last = None; treestamp.emit(); sys.exit(1 if fails else 0)
