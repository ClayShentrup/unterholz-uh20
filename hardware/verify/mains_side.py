#!/usr/bin/env python3
"""The mains side: what the fuses, the bridge and the transformer's windings carry when switched on, running, overloaded and with a part shorted (2026-12-24).
usage: mains_side.py [f1=6.3] [f2=5]     F1 in the live lead, F2 and F3 in the two secondaries' leads ahead of the bridge (A, time-lag)
A small deck of its own: the transformer from supply.XFMRS (its maker's load test), supply.R_SEC in each secondary after its fuse, the bridge, each rail's reservoir, its hold-up on its own rectifiers ahead of R_SEC and on the diode from the reservoir (supply.holdup()), a steady
current on each rail. The amp has no soft start.
Fuses: Littelfuse 218 series, 5 x 20 mm, 250 V, time-lag; nominal melting I2t and the longest opening times (120 s at 2.1 x, 10 s at 2.75 x, 3 s at 4 x, 0.3 s at 10 x) from its sheet; at 1.5 x
one may hold for an hour or for ever. How many pulses one stands, from the maker's Fuseology guide (nominal melting I2t, time to cool between them): 22 % 100,000 times, 29 % 10,000, 38 % 1,000, 48 % 100.
Limits, set before the results: switch-on: a fuse stands at least WANT = 3000 of the very worst ones (the worst phase, F1 with the core's magnetizing bound: one half-cycle at the mains' peak over
the primary's resistance alone), once a day for eight years, when almost none is that one; running, a sine without end at the worst setting of all, at most 70 % of a fuse's rating (100 % for the 4 ohm speaker plugged in by mistake: a fault); a short: by the
longest time the fuse's sheet allows, no winding hotter by more than 60 C, all its heat kept in the copper.
An overload that no fuse opens for is the thermal cutoff's (SEFUSE SF94R: opens at 92 to 96 C, 99 C rated; may sit at 84 C). Limits (2026-12-24, corrected: one
figure, 105 C, had stood for both): a winding at most 100 C in the worst normal use and at most 150 C when the cutoff opens (class A, since the transformer's sheet names none; COSEL's table for
IEC 62368-1, a manufacturer's summary: https://www.cosel.com/en/contact/product/faq/a0066.html), and the hottest surface in normal use (the recordings at +12 dB, no pause, at the setting that draws the most, 8 ohm, 132 V) stays 10 C under what it holds. With 4 ohm by mistake it holds
that playing too; a sine without end into 4 ohm is a fault, in which it may open (and must then be replaced), no winding over 150 C.
The currents are the engine's own worst ones, each searched for by itself over every knob, Sag, the level and 82 Hz to 5 kHz (DESIGN, "132 V dissipation"): "everything at 10" is not the worst.
supply.R_SECS: three Vishay AC10 in parallel a side, 1.2, 1.2 and 1.3 ohm (doc 28730: 10 W at 40 C, 8.4 W at 70 C, nothing at 250 C; one short pulse, page 6: 130 J per ohm). Limits: 2 x the worst steady heat in the hottest of them, half its
pulse at switch-on. Its faults: any one open (the other two within their ratings, at the current taken with all three in: a little too much), all of a side open (one half winding then feeds both rails: a fuse opens, or the cutoff, or the winding stays at or under 150 C).
The surface: core loss from the maker's open-circuit test at 120 and 140 V, copper as above; free convection and radiation (0.9) from the top and the side, nothing through the foot. The box: everything that
heats its air (core, copper, R_SEC, the bridge, REST for the regulators and what they feed; not the LM3886, whose heatsink stands outside) leaves through its walls (ASSUMED 0.3 m2 at 4.5 W/m2 C) and by the air
rising between openings in base and lid, VENT cm2 clear in each, 90 mm apart. ASSUMED: 40 C outside, the winding 10 C over the surface at
8.9 W (the worst 8 ohm playing before R_SEC), and more in proportion to the heat that has to get out (copper and core: the core sits inside the windings). To be measured on the first build.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, subprocess, sys, tempfile, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice"))
import supply
A = dict(a.split("=", 1) for a in sys.argv[1:]); F1, F2 = float(A.pop("f1", 6.3)), float(A.pop("f2", 5)); assert not A, f"unknown option {A}"
X = supply.XFMRS[supply.XFMR]; NT = X["vnl"] / X["vpri"]; RS = X["rsec"]; RP = X["rpri_ref"] / NT ** 2 if "rpri_ref" in X else X["rpri"]; RATED = X["isec"]
RX = supply.R_SEC; RL = supply.R_SECS; VENT, REST = 300.0, 10.0   # cm2; W: supply.IQP / IQN less the LM3886's own 50 mA, at 132 V's 37 V
W0 = 2 * RATED ** 2 * RS + (2 * NT * RATED) ** 2 * RP                      # the copper's loss at the rated current in both secondaries
MELT = {3.15: 38.15, 4: 69.1, 5: 111.0, 6.3: 198.5}; WANT = 3000; bad = 0
def pulses(share):   # how many pulses of this share of the melting I2t: a straight line in log against log
    return float(np.exp(np.interp(np.log(share), np.log([.22, .29, .38, .48]), np.log([1e5, 1e4, 1e3, 1e2]), left=np.log(1e5), right=0.0)))
def many(share): n = pulses(share); return "100,000 or more" if n >= 1e5 else "under 100" if n < 100 else f"{float(f'{n:.1g}'):,.0f}"
def heat(i, r, share):   # C per second in a winding's copper with nothing carried off; its mass from the rated loss at 4 A/mm2 (ASSUMED: the least copper a toroid is wound with)
    return i * i * r / (share * W0 / ((4e6) ** 2 * 1.9e-8 / 8960) * 385)
def longest(i, rating):
    x = i / rating; return np.inf if x < 2.1 else float(np.exp(np.interp(np.log(x), np.log([2.1, 2.75, 4, 10]), np.log([120, 10, 3, .3]))))
def run(*a, **k):
    with tempfile.TemporaryDirectory() as f: return deck(f, *a, **k)
def deck(f, mains, phase, amps, T, fault="", save=10e-6, rxa=None):
    c, h, rh = supply.C_MAIN, supply.C_HOLD, supply.HUP_R; assert "\nDHPA swa rpx DHU\n" in supply.holdup(0, 0), "the hold-ups' rectifiers have moved"
    open(f + "/c.cir", "w").write(f"""* mains side
.model DB D(IS=2e-9 N=1.75 RS=0.012)
VM m 0 SIN(0 {2 ** .5 * 120 * mains:.3f} 60 0 0 {phase})
RP m p {RP}
EA a0 0 p 0 {NT}
EB 0 b0 p 0 {NT}
FA p 0 VIA {NT}
FB p 0 VIB {-NT}
VIA a0 a1 0
VIB b0 b1 0
RSA a1 as {RS}
RSB b1 bs {RS}
RXA as a {RX if rxa is None else rxa}
RXB bs b {RX}
D1 a bp DB
D2 b bp DB
D3 bn a DB
D4 bn b DB
CP bp cp {c}
RCP cp 0 10m
CN bn cn {c}
RCN cn 0 10m
DP1 as hx DB
DP2 bs hx DB
RHP hx hp {rh}
DP3 bp hp DB
CHP hp h1 {h}
RHC1 h1 0 10m
DN1 hy as DB
DN2 hy bs DB
RHN hn hy {rh}
DN3 hn bn DB
CHN hn h2 {h}
RHC2 h2 0 10m
BQ bp bn I={amps}*min(1,max(0,v(bp,bn)/20-1))
{fault}
.options method=gear reltol=1e-4 abstol=1e-9
.save i(VM) i(VIA) i(VIB) v(bp) v(bn)
.tran {save:g} {T} 0 10u uic
.control
run
wrdata {f}/o.txt i(VM) i(VIA) i(VIB) v(bp) v(bn)
.endc
.end
""")
    o = subprocess.run(["ngspice", "-b", f + "/c.cir"], capture_output=True, text=True, timeout=600); z = np.loadtxt(f + "/o.txt"); assert o.returncode == 0 and z[-1, 0] > .99 * T, o.stderr[-300:]
    return z[:, 0], -z[:, 1], z[:, 3], z[:, 5], z[:, 7], z[:, 9]
def rms(t, x, t0): k = t >= t0; return float(np.sqrt(np.trapezoid(x[k] ** 2, t[k]) / (t[k][-1] - t[k][0])))
def check(ok, s): global bad; bad += not ok; print(("  PASS  " if ok else "  FAIL  ") + s, flush=True)
print(f"{X['maker']} {supply.XFMR}: {RP:.3f} ohm primary, {RS:.3f} ohm each secondary, {W0:.1f} W of copper loss at its rated {RATED:g} A; F1 T{F1:g}A, F2 and F3 T{F2:g}A")
t, p, a, b, bp, bn = run(1, 90, 0.0, .5); check(np.abs(p - NT * (a - b)).max() < 1e-3 * np.abs(p).max(), f"the deck itself: no load at 120 V, the reservoirs at {bp[-1]:.1f} / {bn[-1]:.1f} V, the primary's current is the secondaries' by the turns ratio")
for m in (.9, 1, 1.1):
    for ph in (90, 0):
        t, p, a, b, *_ = run(m, ph, .2, .3); q = float(np.trapezoid(p * p, t)); mg = (2 ** .5 * 120 * m / RP) ** 2 * .5 / 120; s1 = (q + mg) / MELT[F1]; s2 = max(float(np.trapezoid(x * x, t)) for x in (a, b)) / MELT[F2]
        check(min(pulses(s1), pulses(s2)) >= WANT, f"on at {120 * m:.0f} V, {ph} deg: primary {np.abs(p).max():.0f} A at most, {q:.1f} A2s, with the core's bound {mg:.1f} {s1:.0%} of F1's melting: {many(s1)} such switch-ons; F2, F3 {s2:.0%}: {many(s2)}; the bridge's peak {max(np.abs(a).max(), np.abs(b).max()):.0f} A of its 200")
HU = 1.02   # (2026-12-25) the winding's rms with the hold-ups' share taken ahead of R_SEC, over the engine's supply, which takes it behind: 2.96 against 2.91 A at 132 V (the supply alone)
PLAY8, SINE8, PLAY4, SINE4 = (2.38 * HU, 1.21), (2.64 * HU, 1.37), {.9: (3.77 * HU, 2.18), 1: (3.84 * HU, 2.18), 1.1: (3.90 * HU, 2.18)}, {.9: (4.22 * HU, 2.51), 1: (4.30 * HU, 2.51), 1.1: (4.37 * HU, 2.51)}   # the engine's searches: a secondary's A rms, a rail's A mean (8 ohm at 132 V; 4 ohm by mains)
for nm, i, lim in (("8 ohm, a full-power sine without end", 32 / np.pi / 8 + .15, .7), ("4 ohm by mistake, the worst sine without end", max(v[1] for v in SINE4.values()), 1.0)):
    for m in (.9, 1, 1.1):
        t, p, a, b, *_ = run(m, 90, i, 1.0); r = [rms(t, x, .7) for x in (p, a, b)]; pw = r[0] ** 2 * RP + (r[1] ** 2 + r[2] ** 2) * RS; w = max(r[1:])
        check(r[0] <= lim * F1 and w <= lim * F2, f"{nm}, {i:.2f} A a rail, {120 * m:.0f} V: primary {r[0]:.2f} A rms ({r[0] / F1:.0%} of F1), each secondary {w:.2f} A ({w / F2:.0%} of F2; limit {lim:.0%}), copper loss {pw:.0f} W of the rated {W0:.0f}")
for nm, f in (("a reservoir shorted", "RF bp 0 5m"), ("a bridge diode shorted", "RF a bp 5m"), ("one of the hold-ups' rectifiers shorted", "RF as hx 5m"), ("a hold-up shorted", "RF hp 0 5m"), ("the secondaries' leads shorted together after F2 and F3, ahead of R_SEC", "RF as bs 5m")):
    for m in (.9, 1.1):
        t, p, a, b, *_ = run(m, 90, .2, .4, f, 20e-6); r = [rms(t, x, .3) for x in (p, a, b)]; w = max(r[1:]); T = min(longest(r[0], F1), longest(w, F2)); h = max(heat(r[0], RP, .5), heat(w, RS, .25)) * T
        check(h <= 60, f"{nm}, {120 * m:.0f} V: primary {r[0]:.0f} A rms, worse secondary {w:.0f} A; its fuse opens in {1e3 * MELT[F2] / w ** 2:.0f} ms (melting I2t), {T:.2f} s at the longest, the hottest winding {h:.0f} C up (60)")
D, HT, C1, C2 = 4.5 * .0254, 2.3 * .0254, 2.0, 6.0   # AN-2225's sheet: 4.5 x 2.3 in; no-load loss 2 W at 120 V, 6 W at 140 V
HOLD, OPEN = 84, 99
def box(Q):   # the air in the box over the room, C
    d = 5.0
    for _ in range(300): d = .5 * d + .5 * Q / (.3 * 4.5 + 1200 * .6 * VENT * 1e-4 * np.sqrt(9.8 * .09 * d / (313 + d)))
    return d
def surface(W, ta):
    af, sd, T = np.pi * D * D / 4, np.pi * D * HT, ta + 20
    for _ in range(200):
        x = max(T - ta, .1); hr = .9 * 5.67e-8 * ((T + 273) ** 2 + (ta + 273) ** 2) * (T + ta + 546); T = .5 * T + .5 * (ta + W / (af * (1.32 * (x / D) ** .25 + hr) + sd * (1.42 * (x / HT) ** .25 + hr)))
    return T
assert supply.XFMR in ("AN-2225", "AS-2225"), "the thermal rows hold the AN-2225's size and core loss"
NORMAL, FAULT = 100, 150; WREF = 8.9   # W: ASSUMED, the winding 10 C over the surface at this heat, 1.12 C per W (the worst 8 ohm playing before R_SEC; it is a property of the transformer, so it stays); the first build measures it
def over(W): return 10 * W / WREF
def core(m): return C1 * m ** (np.log(C2 / C1) / np.log(140 / 120))
def rated(t): return float(np.interp(t, [40, 70, 250], [10, 8.4, 0]))   # one AC10 at that air temperature, W
for nm, (i2, ir), m, room, lim in [("8 ohm, the worst playing", PLAY8, 1.1, 10, NORMAL), ("8 ohm, the worst sine", SINE8, 1.1, 0, NORMAL)] + [("4 ohm by mistake, the worst playing", v, k, 0, NORMAL) for k, v in PLAY4.items()] + \
                                  [("4 ohm by mistake, the worst sine (a fault)", v, k, None, FAULT) for k, v in SINE4.items()]:
    co = core(m); cu = 2 * i2 ** 2 * RS + (2 * NT * i2) ** 2 * RP; rx = i2 * i2 * RX; Q = co + cu + 2 * rx + 2 * ir + REST; tb = 40 + box(Q); T = surface(co + cu, tb); tw = (T if room is not None else max(T, OPEN)) + over(co + cu)
    check((room is None or HOLD - T >= room) and tw <= lim, f"{nm}, {120 * m:.0f} V: {i2:.2f} A, core {co:.1f} W, copper {cu:.1f} W, {Q:.0f} W in the box, its air at {tb:.0f} C, the surface at {T:.0f} C, the winding at {tw:.0f} ({lim}); " +
          (f"the cutoff holds {HOLD}, {HOLD - T:.1f} C of room ({room} asked)" if room is not None else f"the cutoff may open (holds {HOLD}, open by {OPEN}: the winding is judged there)"))
    h = rx * RX / min(RL); check(rated(tb) >= 2 * h, f"   R_SEC: {rx:.1f} W a side, {h:.1f} W in the hottest of the three, good for {rated(tb):.1f}: {rated(tb) / h:.1f} x (2)")
    for k, r in enumerate(RL):
        l = [x for n, x in enumerate(RL) if n != k]; rp = 1 / sum(1 / x for x in l); h = i2 * i2 * rp * rp / min(l); check(h <= rated(tb), f"   resistor {k + 1} ({r:g} ohm) open: the hotter of the other two takes at most {h:.1f} W, good for {rated(tb):.1f}")
for m in (.9, 1.1):
    t, p, a, b, *_ = run(m, 90, .2, .3); e = max(float(np.trapezoid(x * x, t)) for x in (a, b)) * RX; r = min(RL); h = e * RX / r; check(h <= .5 * 130 * r, f"R_SEC at switch-on, {120 * m:.0f} V: {h:.1f} J in the hottest of the {130 * r:.0f} it stands")
for nm, ir in (("8 ohm, the worst playing", PLAY8[1]), ("8 ohm, the worst sine", SINE8[1]), ("4 ohm by mistake, the worst playing", PLAY4[1.1][1]), ("4 ohm by mistake, the worst sine", SINE4[1.1][1])):
    t, p, a, b, *_ = run(1.1, 90, ir, 1.0, rxa=1e7); q, w = rms(t, p, .7), rms(t, b, .7); cu = q * q * RP + w * w * RS; co = core(1.1); rx = w * w * RX; tb = 40 + box(co + cu + rx + 2 * ir + REST); T = surface(co + cu, tb)
    tw = min(T, OPEN) + 2 * over(co + cu); check(tw <= FAULT or w >= 2.1 * F2, f"all of one side open, {nm}, 132 V: the other secondary alone carries {w:.2f} A ({w / F2:.0%} of its fuse), its resistors {rx:.1f} W; copper {cu:.1f} W, the surface at {T:.0f} C (the cutoff {'holds' if T <= HOLD else 'may open: it is open by 99'}), "
          f"the winding at {tw:.0f} C with twice the usual step, all the heat in half of it ({FAULT})")
s = 1.5 * F2; pw = (2 * NT * s) ** 2 * RP + 2 * s * s * RS; c0 = core(1.1); tw = OPEN + over(pw + c0); most = 1.5 * (((FAULT - OPEN) * WREF / 10 - c0) / pw) ** .5
check(tw <= FAULT, f"an overload F2 and F3 may hold for ever ({s:.1f} A each, 1.5 x): {pw:.0f} W in the copper, {c0:.1f} in the core; the cutoff is open at {OPEN} C at the surface, the winding {over(pw + c0):.0f} C over it, at {tw:.0f} ({FAULT})")
print(f"  the winding reaches {FAULT} C at {most:.2f} x the fuses' rating; the sheet lets them hold 1.5 x and promises an opening (120 s) only from 2.1 x")
print(f"  the thermal cutoff's: F1 alone may hold {1.5 * F1:.1f} A for ever, {(1.5 * F1) ** 2 * (RP + 2 * RS / (2 * NT) ** 2):.0f} W in the copper; with F2, F3 {s:.1f} A each, {pw:.0f} W, {pw / W0:.1f} x the rated")
print(f"mains_side: {bad} FAIL"); sys.exit(bool(bad))
