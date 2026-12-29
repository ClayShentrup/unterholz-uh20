"""opamp_headroom.py [--quick] [--static] [--netlist] [--pulses] [--engine] [OUT=DIR]: the amp's op-amp headroom check (2026-12-16; it
grew from the Drive limiter's makeup check). The criterion: no op-amp adds distortion of its own that can be heard, so every
op-amp in the amp, on real playing (the four reference DIs at +12 dB, a held chord, a pick after silence), stays out of its knee with
its supply at the guaranteed minimum and its output at its guaranteed swing into its load, hot, and keeps its input inside its
guaranteed common-mode range; on the pulse family the real-against-ideal difference at the speaker is at least 50 dB down, with clean
recovery. Where a stage's input is bounded by a JFET's cutoff, a regulator or another stage's rails, the bound is an inequality too.

Parts (no flag: all of them; each flag selects):
--static   the supplies at worst tolerance (the LM317AT, TI SNVSAC2A: reference 1.225 / 1.270 V over line, load and temperature; the
           LM337, TI SLVS047L: 1.213 / 1.287 V; adjust current 100 uA max; the set resistors 1 %), each part's supply against its recommended operating maximum, and the
           bounds by construction (the headroom rail, the JFETs' floors, the detector's rectifier, the stages after the jacks' divider)
--netlist  the netlist (discrete parts) with every op-amp's output limits opened wide (rhythm.RAILMAP; the LM3886 as built: its own
           criterion is the power section's): each stage's unclipped demand, at its output and its non-inverting input (the common
           mode), against its knee and common-mode range at minimum supply. Stimuli: the four DIs' loudest 2.4 s at +12 dB, a held E
           chord (2.5 s, its peak the DIs' loudest +12 dB), the riff's hardest pick after 0.5 s of silence; settings: everything 10, the
           same at Clip 0 / Sag 0, lead (the base tones, Drive 10, Master 9.5), clean (the same at Drive 0)
--pulses   the netlist's pulse family: 110 Hz trains at the DIs' peak +12 dB, duty 10..90 % in 20 % steps, both polarities, held 2 s,
           0.3 s of silence and a pluck; every op-amp at its minimum-supply limits against wide open, at the power amp's output (every
           100 ms window while held at least 50 dB under the signal, the pluck likewise); everything 10 and the same at Clip 0 / Sag 0.
           pulse_db=0,3,6,9 other levels over the DIs' peak; only=SETTING:PULSE,...; --pulse-selftest a real clip in Sag's diode op-amp is caught
--engine   the limiter's makeup (BLMK) in the engine over the whole stress set, Drive 2.5 / 5 / 7.5 / 10 (makeup_probe, built by
           build.sh: its rails at minimum against wide open, the limiter live: its detector reads the makeup's output)
Netlist runs take about a minute of ngspice per second of audio; OUT keeps their results (JSON) so a rerun reads them; --netlist only=SETTING:STIMULUS,...
runs those cases alone.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, json, subprocess, numpy as np, soundfile as sf
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(H, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.join(ROOT, "hardware", "spice"))
KV = dict(a.split("=", 1) for a in sys.argv[1:] if not a.startswith("--") and "=" in a)
FLAGS = {a for a in sys.argv[1:] if a.startswith("--")}; QUICK = "--quick" in FLAGS
SEL = {p for p in ("static", "engine", "netlist", "pulses") if f"--{p}" in FLAGS} or (set() if "--pulse-selftest" in FLAGS else {"static", "engine", "netlist", "pulses"})
OUT = os.path.abspath(os.path.expanduser(KV.get("OUT", scratch.folder(prefix="opamp_headroom_")))); os.makedirs(OUT, exist_ok=True)
FLOOR = 1.0   # (R100, 2026-12-17; applied 2026-12-23) every stage in linear operation keeps its output at least 1 V off its knee
SR = 48000; G12 = 10 ** (12 / 20); fails = 0
def verdict(ok):
    global fails; fails += not ok; return "PASS" if ok else "FAIL"

# ---------------------------------------------------------------- supplies at worst tolerance, parts, stages
def lm317(r1, r2, lo, vref=(1.225, 1.270)):
    """an LM317AT's (or, with vref, an LM337's) output magnitude with 1 % set resistors: lo = its guaranteed minimum, else its maximum"""
    v, r1x, r2x, iadj = (vref[0], r1 * 1.01, r2 * 0.99, 0.0) if lo else (vref[1], r1 * 0.99, r2 * 1.01, 100e-6)
    return v * (1 + r2x / r1x) + iadj * r2x
LM337 = (1.213, 1.287)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice"))
import supply as _sup
VOMAX = max(_sup.RAIL_HI, _sup.RAIL_HI_N)    # the LM3886's output can be no more than its rails: the reservoirs' crest at 132 V, at rest
TROUGH108_FULL = {"AN-2225": 27.327, "1182N22": 26.611, "AS-2224": 26.726, "AS-2225": 28.745}[_sup.XFMR]   # supply_rails.py: + trough, 108 V, full load (AN-2225 restated 2026-12-24 with the secondaries' 0.41 ohm: 28.77 without; the others as read before it)
V18 = (lm317(249, 3320, True), lm317(249, 3320, False))      # the JFETs' 18 V (LM317AT from the + reservoir)
VHR = (lm317(249, 4020, True), lm317(249, 4020, False))      # the headroom rail (LM317AT from the + reservoir, beside the 18 V; 21.5 V)
VRN = (2.5 * (1 - 0.005 - 0.0045), 2.5 * (1 + 0.005 + 0.0045))   # (2026-12-23, R102) the headroom rail's return: LM4040C25, 0.5 % and 100 ppm/C over 0-70 C (TI SNOS633)
V15 = (lm317(249, 2740, True), lm317(249, 2740, False))      # +15 V (LM317AT from the + reservoir)
V15N = (lm317(249, 2740, True, LM337), lm317(249, 2740, False, LM337))   # -15 V (LM337 from the - reservoir)
REST = (V18[0] * 18.2 / 118.2, V18[1] * 18.2 / 118.2)         # the limiter makeup's rest (100k / 18.2k from the 18 V)
SUP = {"18": ((0.0, 0.0), V18), "VHR/-2.5": (VRN, VHR), "+18/-15": (V15N, V18), "+/-15": (V15N, V15)}   # (|V-| min, max), (V+ min, max)
# TI data sheets: recommended operating maximum supply, absolute maximum, output swing from (V-, V+) at the load class, common-mode range
# ((V-) + a, (V+) + b). OPA2197 SBOS737C: 125 / 500 mV max at 10k / 2k, 25 C; hot (Figs. 14-15) 0.3 V at >= 5k, the 2k figure + 0.1.
# OPA2134 SBOS058B: (V-) + 0.5 / (V+) - 1.2 at 10k, 1.2 / 1.5 at 2k, 25 C only: + 0.2 V allowed for hot. OPA2140 SBOS498F: 0.2 / 0.35 at
# 10k / 2k. OPA1655 SBOS901C: 0.25.
PART = {"OPA2197": dict(ds="SBOS737C", rec=36.0, absmax=40.0, cm=(-0.1, 0.1), sw={"10k": (0.3, 0.3), "2k": (0.6, 0.6)}),
        "OPA2134": dict(ds="SBOS058B", rec=36.0, absmax=36.0, cm=(2.5, -3.5), sw={"10k": (0.7, 1.4), "2k": (1.4, 1.7)}),
        "OPA2140": dict(ds="SBOS498F", rec=36.0, absmax=40.0, cm=(-0.1, -3.5), sw={"10k": (0.2, 0.2), "2k": (0.35, 0.35)}),
        "OPA1655": dict(ds="SBOS901C", rec=36.0, absmax=40.0, cm=(0.0, -2.25), sw={"10k": (0.25, 0.25), "2k": (0.25, 0.25)})}
# every op-amp the netlist models: macro name -> (part, supply, load class, what it is). In: the cures ruled 2026-12-16 (the drain followers
# and the blend on the headroom rail; the bass shelf and Presence gang B on OPA2197 halves on +18 / -15 V)
# (R129) stages whose loop is open while the diode in it is off: the output rests at a rail by design. They stay as built: against the same stages with a hundredfold
# faster recovery the whole amp differs by -69 to -77 dB (worst third octave -55 dB, at 12.8 kHz)
DIODE_OFF = {"SAS": "Sag's ideal diode: off whenever the supply droops less than the reservoir", "CLH": "the limiter's upper clamp: off unless it limits", "CLL": "the limiter's lower clamp: off unless it limits"}
ENGINE_RAIL = {"CLA": "softRail(CK * cinOut, CL_LO, CL_HI", "CLR": "softRail(gMk * (vo - il * cp.Rs), CL_LO, CL_HI", "CLX": "xc), CL_LO, CL_HI", "K3SUM": "softRail(-C3_RF * (w / C3_R1 + i2)",
               "SHB": "softRail(bsh.process(bsg.process(v))", "SHP": "softRail(psh.process(b3 - q3.vd0)"}
STAGE = {
    "BUFI": ("OPA1655", "+/-15", "10k", "the input follower"),
    "BUF1": ("OPA2197", "VHR/-2.5", "10k", "Q1's drain follower"), "BUFD": ("OPA2197", "VHR/-2.5", "10k", "the Drive stage's drain follower"),
    "BUF3": ("OPA2197", "VHR/-2.5", "10k", "Q3's drain follower"), "BN1": ("OPA2197", "+18/-15", "10k", "the blend's clean follower (about the +2.1 V rest)"),
    "BRB": ("OPA2197", "+18/-15", "10k", "the blend's rest follower"),
    "BN2": ("OPA2197", "+18/-15", "10k", "the blend's Drive inverter"), "BN3": ("OPA2197", "+18/-15", "10k", "the blend's pan follower"),
    "BLMK": ("OPA2197", "+18/-15", "10k", "the limiter's makeup"),
    "TH": ("OPA2197", "VHR/-2.5", "10k", "the threshold amp (VTHA)"), "TRB": ("OPA2197", "18", "10k", "the threshold's trim follower"),
    "THB": ("OPA2197", "VHR/-2.5", "10k", "the threshold buffer"), "CT": ("OPA2197", "18", "10k", "the control amp (BLVC)"),
    "TRD": ("OPA2197", "18", "10k", "the gate-rest trim's difference amp (K1)"), "CLL": ("OPA2197", "18", "10k", "BLVC's lower clamp"),
    "CLH": ("OPA2197", "18", "10k", "BLVC's upper clamp"),
    "SHB": ("OPA2197", "+18/-15", "10k", "the bass shelf"), "SHP": ("OPA2197", "+18/-15", "10k", "Presence gang B's treble stage"),
    "SHQ": ("OPA2197", "+18/-15", "10k", "gang B's inverter"),
    "BD2": ("OPA2197", "18", "10k", "the pair's drive buffer"),
    "LPO": ("OPA2197", "+18/-15", "2k", "(L) the loop's difference amplifier (the tap; RKA + RKB 35.8k || RNF 28k)"), "BSK": ("OPA2197", "+18/-15", "2k", "(L) the post-loop Sallen-Key (above the band RLP + Rc 5.52k into the chip's - input || RK1 16.5k)"), "BRF": ("OPA2197", "18", "10k", "the pair's reference buffer"),
    "SNA": ("OPA2197", "+/-15", "10k", "Sag's sense rectifier"), "SNB": ("OPA2197", "+/-15", "10k", "Sag's sense summer"),
    "VRB": ("OPA2197", "18", "10k", "Sag's Vr buffer"), "LTI": ("OPA2197", "+/-15", "10k", "Sag's limiter input stage"),
    "LTT": ("OPA2197", "+18/-15", "10k", "Sag's transimpedance stage"), "LTS": ("OPA2197", "+/-15", "10k", "Sag's tail sink"),
    "SAS": ("OPA2197", "+18/-15", "10k", "Sag's ideal diode"), "SRV": ("OPA2197", "+18/-15", "10k", "Sag's reservoir buffer"),
    "INN": ("OPA2197", "+/-15", "10k", "the LM337's injection"), "INP": ("OPA2197", "+/-15", "10k", "the LM317's injection"),
    # (tree_S, 2026-12-16) Clip on plain pots (conv-clip 743f0f3, c0b2296): its op-amps as Clip states them built (load class: the
    # heaviest network on each output; 2k where it is under about 5k)
    "CLA": ("OPA2197", "+/-15", "2k", "Clip's input follower (CLIP-D's module 10k || DA 3.83k)"),
    "CLW": ("OPA2197", "+/-15", "2k", "CLIP-D's wiper buffer (DW 1.87k)"),
    "CLR": ("OPA2197", "+/-15", "2k", "CLIP-R's return stage (its module 10k || RF 2.46k)"),
    "CRW": ("OPA2197", "+/-15", "2k", "CLIP-R's wiper buffer (RW 1.4k)"),
    "CLX": ("OPA2197", "+/-15", "10k", "CLIP-X's stage (XF + XN 16.8k || RCOA 10k)"),
    "CO": ("OPA2197", "+18/-15", "2k", "Clip's output summer (RTH1 6.8k || its 20k feedback pair: 5.1k)"),
    "SBF": ("OPA2134", "+/-15", "10k", "SUMME-B's buffer"), "SBV": ("OPA2134", "+/-15", "10k", "CLIP-B's buffer (the strings' return)"),
    "MK": ("OPA2197", "+18/-15", "2k", "C3's make-up, x2.18 ahead of the power amp (RMKF + RMKG 10.89k || the 7.5k stopper while the pair's gate conducts: 4.4k, so the 2k swing)"),
    # (2026-12-16, C3) Clip's local feedback at Q3 (load class: the heaviest network on each output)
    "K3INV": ("OPA2197", "+18/-15", "2k", "C3's inverter, form B (RK3F 1.47k || module 10k || RK3S1 1.47k: 0.68k)"),
    "K3FOL": ("OPA2197", "+18/-15", "2k", "C3's follower on CS3's bottom (Q3's source through 22u: 785 ohm)"),
    "K3SUM": ("OPA2140", "+18/-15", "2k", "C3's summer (RK3SF 4.99k || CTBR into RTB1 + RTB2 25k: 4.2k)")}   # (2026-12-17, R108) K3X2 gone: MK is the x2
SKIP = {"OUT"}   # the LM3886: the power section's own criterion
KNEE = 0.25
def limits(nm):
    """the stage's output limits (lo, hi) and common-mode range (lo, hi), at minimum supply and guaranteed swing"""
    part, sup, load, _ = STAGE[nm]; P = PART[part]; (nlo, _), (plo, _) = SUP[sup]; a, b = P["sw"][load]
    return (-nlo + a, plo - b), (-nlo + P["cm"][0], plo + P["cm"][1])

def static():
    print("== supplies at worst tolerance (1 % set resistors; LM317AT reference 1.225 .. 1.270 V, LM337 1.213 .. 1.287 V, adjust current 100 uA max)")
    for k, ((nlo, nhi), (plo, phi)) in SUP.items():
        print(f"  {k:9s} V+ {plo:6.2f} .. {phi:6.2f} V   V- {-nlo:+7.2f} .. {-nhi:+7.2f} V   total at most {phi + nhi:5.2f} V")
    print("== each part's supply at worst tolerance against its recommended operating maximum (absolute maximum beside it)")
    for part, P in PART.items():
        for s in sorted({s for p, s, _, _ in STAGE.values() if p == part} | ({"+/-15"} if part == "OPA2134" else set())):
            tot = SUP[s][0][1] + SUP[s][1][1]
            print(f"  {verdict(tot <= P['rec'])}  {part} on {s:8s} {tot:5.2f} V  (recommended <= {P['rec']:g} V, absolute {P['absmax']:g} V; {P['ds']})")
    print("== bounds by construction")
    lo_sw, hi_sw = PART["OPA2197"]["sw"]["10k"]
    m = VHR[0] - hi_sw - KNEE - V18[1]
    print(f"  {verdict(m >= 0)}  the headroom rail: its minimum {VHR[0]:.2f} V - swing {hi_sw} - knee {KNEE} against the 18 V's maximum {V18[1]:.2f} V "
          f"(no drain exceeds its supply): margin {m:+.2f} V (the two regulators side by side on the + reservoir, so their ordering through "
          f"power-up, power-off and dropouts is shown by the power events, not by construction)")
    # (2026-12-16) each regulator's input against the + reservoir's full-power trough at 108 V (supply_rails.py, the named part): the
    # LM317's regulation is specified from VIN - VOUT = 3 V (SNVSAC2A 7.5)
    import supply
    tr = TROUGH108_FULL
    for nm, v in (("the headroom rail", VHR[1]), ("the 18 V", V18[1]), ("+15 V", V15[1])):
        m = tr - (v + 3.0)
        print(f"  {verdict(m >= 0)}  {nm}'s input: its maximum {v:.2f} V + 3 V (the sheet's regulation condition) against the + reservoir's "
              f"full-power trough at 108 V, {tr:.2f} V ({supply.XFMR}): margin {m:+.2f} V")
    for nm, rs, rd in (("Q1 (3.3k + 1.5k under 68k)", 4.8e3, 68e3), ("the Drive stage (6.2k under 100k)", 6.2e3, 100e3), ("Q3 (2.2k under 47k)", 2.2e3, 47e3)):
        fl = V18[0] * rs / (rs + rd); lk = lo_sw + KNEE - VRN[0]; m = fl - lk
        print(f"  {verdict(m >= 0)}  {nm}: its drain no lower than its source at cutoff, {fl:.2f} V at the 18 V's minimum, against its follower's "
              f"low knee {lk:.2f} V: margin {m:+.2f} V")
    # the detector's rectifier (2026-12-16): its input is the makeup's swing about the rest, bounded by the makeup's own rails at their
    # maximum. Two forms: (a) AC-coupled from the makeup (1 uF / 1M), ground-referenced: the coupled swing is bounded only by the makeup's
    # whole span (a long excursion can move the coupling's mean to one end), conducting on the negative half; (b) referenced to the
    # buffered rest node (non-inverting inputs on it, no coupling), its output going down from the rest
    span = V18[1] + V15[1]; xp, xn = V18[1] - REST[0], V15[1] + REST[1]
    (lo, hi), _ = (-V15[0] + lo_sw, V18[0] - hi_sw), None
    for form, s_, top, bot in (("(a) AC-coupled, gain 0.40", 0.40, 0.40 * span, 0.0), ("(b) on the rest node, gain 0.75", 0.75, REST[1], REST[0] - 0.75 * max(xp, xn))):
        hw = 0.40 * span if form.startswith("(a)") else REST[0] - 0.75 * xp
        ok = top <= hi - KNEE and bot >= lo + KNEE and (hw <= hi - KNEE if form.startswith("(a)") else hw >= lo + KNEE)
        print(f"  {verdict(ok)}  the detector's rectifier {form} on +18 / -15 V: output {bot:+.2f} .. {top:+.2f} V, half-wave node to {hw:+.2f} V, "
              f"against the knees {lo + KNEE:+.2f} / {hi - KNEE:+.2f} V (the makeup's swing about its rest at most {xn:.2f} / {xp:.2f} V, its span {span:.2f} V)")
    # (L, 2026-12-16) the tap (LPO): the global loop holds it at s = (RDF / RDP) / (27.6 / 5.6) = 0.2851 of what the speaker carried before
    # (the LM3886 in the loop, which could not exceed VOMAX), times the refitted network's worst response against the old one: +0.409 dB
    # over 62 Hz-10 kHz, Presence 0-10, TIEF both ways, the network's resistors 1 % and capacitors 5 % (1000 draws; nominal +0.031 dB;
    # +0.407 with CFB / CFBT as built, 1.33 / 1.568 uF, and +0.409 with the first fit's 1.3 / 1.582: the larger kept)
    s_tap, k_tol = (7.87 / 5.6) / (27.6 / 5.6), 10 ** (0.409 / 20)
    (lo, hi), _ = limits("LPO"); b = VOMAX * s_tap * k_tol
    print(f"  {verdict(b <= min(hi - KNEE, -(lo + KNEE)))}  the tap (LPO, OPA2197 on +18 / -15 V) |v| <= {VOMAX:.2f} V x s {s_tap:.4f} x {k_tol:.4f} = {b:5.2f} V "
          f"against its knees {lo + KNEE:+.2f} / {hi - KNEE:+.2f} V (minimum supply, the 2k-class swing): margin {min(hi - KNEE, -(lo + KNEE)) - b:+.2f} V")
    # (L, R1 2026-12-16) the Sallen-Key (BSK) after the divider: RKB / (RKA + RKB) = 0.972 of the tap (the chip at 3.21; 0.240 at 13),
    # through the unity high-pass (its source the divider's Thevenin, RKA || RKB): its peak |H| over 1 Hz..100 kHz
    import rhythm as _rh
    LP = _rh.L_PARTS; rka, rkb, ck, rk1, rk2 = LP["rka"], LP["rkb"], LP["ck"], LP["rk1"], LP["rk2"]; rth = rka * rkb / (rka + rkb)
    w = 2 * np.pi * np.logspace(0, 5, 4000); z = 1 / (1j * w * ck)
    # nodes: a (after the first capacitor, the source rth + z ahead of it), m (the junction: RK2 to ground, RK1 to the output = m's next cap's far end)
    # unity follower: the output o = V(p), p behind the second capacitor, RK2 from p to ground; RK1 from a to o
    hs = []
    for zz in z:
        Y = np.array([[1 / (rth + zz) + 1 / zz + 1 / rk1, -1 / zz], [-1 / zz, 1 / zz + 1 / rk2]], complex)
        # a's equation: (a - vin)/(rth + z) + (a - p)/z + (a - p)/rk1 = 0 (o = p); p's: (p - a)/z + p/rk2 = 0
        Y[0, 1] -= 1 / rk1; va, vp = np.linalg.solve(Y, np.array([1 / (rth + zz), 0], complex)); hs.append(abs(vp))
    pk = max(hs); kdiv = rkb / (rka + rkb); b_sk = VOMAX * s_tap * k_tol * kdiv * pk; (lo, hi), _ = limits("BSK")
    print(f"  {verdict(b_sk <= min(hi - KNEE, -(lo + KNEE)))}  the Sallen-Key (BSK, OPA2197 on +18 / -15 V) |v| <= the tap's {VOMAX * s_tap * k_tol:5.2f} V x the divider "
          f"{kdiv:.4f} x its peak |H| {pk:.4f} = {b_sk:5.2f} V against its knees {lo + KNEE:+.2f} / {hi - KNEE:+.2f} V (minimum supply, the 2k-class swing): "
          f"margin {min(hi - KNEE, -(lo + KNEE)) - b_sk:+.2f} V")
    for nm, peak, l1 in offnet_bounds():
        (lo, hi), _ = (-V15N[0] + 1.4, V15[0] - 1.7), None; b = VOMAX / 20 * l1
        print(f"  {verdict(b <= min(hi - 0.5, -(lo + 0.5)))}  {nm:36s} (OPA2134) |v| <= {VOMAX:.1f} V / 20 x L1 {l1:5.2f} = {b:5.2f} V against its knees "
              f"{lo + 0.5:+.2f} / {hi - 0.5:+.2f} V (peak |H| {peak:.2f})")

def offnet_bounds():
    """the stages after the jacks' divider (bom_parts.py values): each op-amp output's impulse response from the divider, its L1 norm
    (sup |v| <= L1 x sup |input|, for any waveform); the input at most the LM3886's output (no more than the reservoirs' crest at 132 V, supply.RAIL_HI) / 20"""
    import scipy.signal as S
    fs = 384000.0; wn = lambda f0: 2 * np.pi * f0
    def z(f0, q, kind):
        b = {"hp": [1, 0, 0], "lp": [wn(f0) ** 2], "bp": [wn(f0) / q, 0]}[kind]; return S.bilinear(b, [1, wn(f0) / q, wn(f0) ** 2], fs)
    n = int(fs * 0.5); x = np.zeros(n); x[0] = 1.0; rows = []
    hp = S.lfilter(*z(100.9, 1.274, "hp"), x); rows += [("the cab simulator's high-pass", hp), ("its inverter", -hp)]
    b1 = -1.003 * S.lfilter(*z(277.9, 1.406, "bp"), hp); b2 = -1.003 * S.lfilter(*z(2790.5, 2.709, "bp"), hp)
    rows += [("band-pass 1", b1), ("band-pass 2", b2)]
    rf = 17.24e3; sm = -(rf / 34e3 * (-hp) + rf / 14.3e3 * b1 + rf / 16.2e3 * b2); rows.append(("the summer", sm))
    l1 = S.lfilter(*z(4863, 1.148, "lp"), sm); l2 = S.lfilter(*z(4863, 1.148, "lp"), l1); rows += [("low-pass 1", l1), ("low-pass 2", l2)]
    for q in (0, 5, 10):   # gang C as the engine models it (PresPots::tiltC: (c0 + c1 s) / (c2 + c3 s), inverting), Presence 0 / 5 / 10
        t = tiltC(q); tl = S.lfilter(*S.bilinear([t[1], t[0]], [t[3], t[2]], fs), l2)
        rows += [(f"gang C's tilt stage (Presence {q})", -tl), (f"gang C's inverter (Presence {q})", tl)]
    return [(nm, float(np.abs(np.fft.rfft(h)).max()), float(np.sum(np.abs(h)))) for nm, h in rows] + [("the jack buffer", 1.0, 1.0)]

def tiltC(q):
    """UH20Engine.h PresPots::tiltC (gang C: 46.4k in and feedback, 59k + 820 pF, 137k, two 4.7k linear modules, 2 ohm ends)"""
    RA, R1, C, R2, P, RE = 46.4e3, 59.0e3, 820e-12, 137e3, 4.7e3, 2.0; a = min(max(1 - q / 10, 0), 1)
    def thev(a):
        r1, r2 = RE + a * P, RE + (1 - a) * P; t = r1 + r2; return r2 / t, r1 / t, r1 * r2 / t
    w1i, w1o, r1 = thev(a); w2o, w2i, r2 = thev(a); g = 1 / RA; y2 = 1 / (R2 + r2); gi, go = g + w2i * y2, g + w2o * y2; t1 = C * (R1 + r1)
    return gi, gi * t1 + w1i * C, go, go * t1 + w1o * C

# ---------------------------------------------------------------- the netlist: demand (wide) and the pulse family (minimum against wide)
SETTINGS = {"all10": dict(volume=10, treble=10, middle=10, bass=10, presence=10, jubilee=10, master=10, drive=10, sag=10),
            "hot_c0s0": dict(volume=10, treble=10, middle=10, bass=10, presence=10, jubilee=0, master=10, drive=10, sag=0),
            "lead": dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, sag=0, master=9.5, drive=10),
            "clean": dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, sag=0, master=9.5, drive=0)}
BEHAV = {"mki": "Clip's makeup input (MKF's common mode)", "mko": "Clip's makeup output (MK)", "mkf": "Clip's makeup follower (MK's common mode x 1/2)",
         "co": "Clip's drive (CL, OPA2134; conv-clip moves it)", "b1c": "Clip's return output (REF; conv-clip: the headroom rail)",
         "lm": "the makeup's output", "lmr": "the makeup's rest (BLMR)", "lrc": "the detector (BREC; an ideal |x| x 1.915 in the netlist)",
         "lsm": "the averager's buffer (BLSB)", "vref": "the reference follower (BVR)"}

def stimuli():
    S = os.path.join(ROOT, "tests", "reference", "signals"); out = []; pk = 0
    for f, tag in (("puzzle_lead_cut.flac", "puzzle"), ("red-rocks-riff.flac", "redrocks"), ("shape-of-the-almost-chorus-lead.flac", "chorus"),
                   ("shape-of-the-almost-rhythm.flac", "rhythm")):
        x, _ = sf.read(os.path.join(S, f)); x = x.mean(1) if x.ndim > 1 else x; pk = max(pk, np.abs(x).max())
        n = int(2.4 * SR); cs = np.r_[0.0, np.cumsum(x ** 2)]; e = (cs[n:] - cs[:-n]) / n; i = int(np.argmax(e))
        out.append((tag, np.r_[np.zeros(SR // 5), G12 * x[i:i + n]]))
    A = G12 * pk; t = np.arange(int(2.5 * SR)) / SR; ch = np.zeros_like(t)
    for f0 in (82.41, 123.47, 164.81, 207.65, 246.94, 329.63):
        for h in range(1, 12): ch += np.sin(2 * np.pi * f0 * h * t + h) / h ** 1.3 * np.exp(-t * (0.25 + 0.08 * h))
    out.append(("chord", np.r_[np.zeros(SR // 5), ch * A / np.abs(ch).max()]))
    x, _ = sf.read(os.path.join(S, "red-rocks-riff.flac")); x = x.mean(1) if x.ndim > 1 else x
    e = np.convolve(np.abs(x), np.ones(480) / 480, "same"); i = max(0, int(np.argmax(np.diff(e[::48]))) * 48 - 2400)
    out.append(("pick", np.r_[np.zeros(SR // 2), G12 * x[i:i + int(1.5 * SR)]]))
    return out, A

def pulses(A):
    a = np.exp(-2 * np.pi * 10e3 / SR); tp = np.arange(int(0.5 * SR)) / SR; pl = 0.1 * np.sin(2 * np.pi * 196 * tp) * np.exp(-3 * tp); out = []
    for d in ((10, 90) if QUICK else (10, 30, 50, 70, 90)):
        for pol in (1, -1):
            ph = (np.arange(2 * SR) * 110 / SR) % 1; p = np.where(ph < d / 100, 1.0, -1.0) * pol * A; y = np.empty_like(p); s = 0.0
            for k, v in enumerate(p): s = a * s + (1 - a) * v; y[k] = s
            out.append((f"pulse{d}{'p' if pol > 0 else 'n'}", np.r_[np.zeros(SR // 5), y, np.zeros(int(0.3 * SR)), pl], (SR // 5, SR // 5 + 2 * SR, int(2.5 * SR))))
    return out

def macros(n):
    """the netlist's op-amp macros: name -> (output node, non-inverting input node or None, knee)"""
    r = {}
    for m in re.finditer(r"^\* (\w+): op-amp macro, .*?\(knee ([\d.]+) V\)\nB\1I 0 x\1 I=[^\n]*?tanh\([\d.e+-]+\*\(V\((\w+)\)-", n, re.M):
        o = re.search(rf"^B{m.group(1)} (\w+) 0 V=", n, re.M).group(1); r[m.group(1)] = (o, None if m.group(3) == "0" else m.group(3), float(m.group(2)))
    return r

def dead(res):
    """(2026-12-16) a run whose every node measured (0, 0) failed (ngspice stopped early and its .meas read zeros); it must never be read
    as the worst case. Found on R1's --netlist wide all10 runs: 67 of 67 nodes at [0, 0], passed by the old len(res) < 2 guard"""
    v = [x for k, x in res.items() if k not in ("_macros", "_settled")]
    return bool(v) and all(abs(a) < 1e-12 and abs(b) < 1e-12 for a, b in v)
# (2026-12-16, the lead: the settled start) every rest or reference behind tau > 10 ms (whichever the netlist has) must sit within
# SETTLE_TOL of its converged .op value at the stimulus's start, through ngrun's settle check; a run that fails it does not count.
# Converged values: ngrun.op_ref on the run's own netlist, else seeded from the same circuit at its 'min' limits
SLOW = ("vrco", "vrbl", "b1", "b1c", "bnc", "bnd", "bns", "bn1", "bn2", "bdx", "rf1", "rfd", "lref", "lmrd", "lthr", "vbf", "vsn", "sbf",
        "s1", "s2", "s3", "d1", "d2", "d3", "dq", "sd", "lcb", "lci", "dcb", "x", "mt", "a4", "mki", "mkn", "mkg", "cip", "cxa", "vhr",
        "vpf", "vnf", "ddf1", "ddf2", "ddf3", "vq", "vqf", "vrco", "vrbl")
SETTLE_TOL = 0.010
# BLVC's precision clamps idle open-loop at a rail by design (their diodes off): opened wide they swing to +/-1000 V, break their diodes
# down, corrupt the limiter and stop the operating point converging (2026-12-16); 'wide' keeps them at their real limits
CLAMPS = ("CLH", "CLL")
def settled_run(c, n, build_min):
    slow = [v for v in SLOW if re.search(rf"^[A-Za-z]\S*\s(?:\S+\s)*?{re.escape(v)}(?:\s|$)", n, flags=re.M)]
    try: ref = ngrun.op_ref(c, slow)
    except ngrun.NgRunError:
        cm = c[:-4] + "_min.cir"; open(cm, "w").write(build_min()); ref = ngrun.op_ref(c, slow, nodeset=ngrun.op_ref(cm, slow))
    return ngrun.run(c, settle=dict(t0=1e-6, tol=SETTLE_TOL, ref=ref))
def run_net(tag, x, kn, mode, wave=False, keep=(), cut=None):
    """one netlist run, every op-amp 'wide' or at its 'min'imum-supply limits: per node (min, max) after 0.15 s; wave: V(out) at 48 kHz"""
    import rhythm
    js = os.path.join(OUT, f"{tag}.json"); npy = js[:-5] + ".npy"
    if os.path.exists(js) and (not wave or os.path.exists(npy)):
        cr = json.load(open(js))
        if not dead(cr) and cr.get("_settled"): return cr, (np.load(npy) if wave else None)   # (2026-12-16) only a run that passed the settle check
        os.remove(js)   # (2026-12-16) a cached failed run (every node at 0 V) is not data: run it again
    D = scratch.folder(prefix=tag + "_", dir=OUT); raw = os.path.join(D, "x.f32"); x.astype("<f4").tofile(raw); TE = len(x) / SR
    k = dict(kn, bright=0, shift=0, discrete=1, pwl=raw, pwl_rate=float(SR), tend=TE, tstart=0.0, pwl_inc=os.path.join(D, "pwl.txt"))
    def build(wide):
        rhythm.RAILMAP.clear()
        for nm in STAGE: rhythm.RAILMAP[nm] = (-1000.0, 1000.0) if wide and nm not in CLAMPS + tuple(keep) else limits(nm)[0]
        if cut: rhythm.RAILMAP.update(cut)   # the self-test: a stage that really clips
        cwd = os.getcwd(); os.chdir(os.path.join(ROOT, "hardware", "spice"))
        try:
            t = rhythm.netlist_run(1.0, k, os.path.join(D, "s.txt"))
            if os.environ.get("JRS_OFF"):   # (2026-12-16, study) the reference fast-start's J177 as its off state (gate held at prt 20.04 V by VPRT): ngspice aborts on it at t < 1 us
                t, c_ = re.subn(r"^JRS prsw prjg rfa J177$", "RJRS prsw rfa 1G", t, count=1, flags=re.M); assert c_ == 1
                import treestamp; treestamp.override("JRS off", "opamp_headroom: J177 fast-start as 1G (convergence)")
            if os.environ.get("VDD_OVR"):   # (2026-12-16, study) the 18 V at a corner (e.g. 18.88, its maximum): a supply override, STUDY RESULT
                t, c_ = re.subn(r"^VDD dd 0 DC 18$", f"VDD dd 0 DC {float(os.environ['VDD_OVR']):g}", t, count=1, flags=re.M); assert c_ == 1
                import treestamp; treestamp.override(f"VDD={os.environ['VDD_OVR']}", "opamp_headroom supply corner")
            return t
        finally: os.chdir(cwd); rhythm.RAILMAP.clear()
    n = build(mode == "wide")
    mac = macros(n); nodes = sorted({o for o, _, _ in mac.values()} | {i for _, i, _ in mac.values() if i} | {b for b in BEHAV if re.search(rf"\b{b}\b", n)})
    ms = "\n".join(f"meas tran mx_{v} max v({v}) from=0.15 to={TE:g}\nmeas tran mn_{v} min v({v}) from=0.15 to={TE:g}" for v in nodes)
    n = re.sub(r"\.tran [^\n]*", f".tran 5u {TE:g} 0 5u", n)
    n = re.sub(r"wrdata \S+ [^\n]*", lambda _: ms + (f"\nwrdata {os.path.join(D, 'o.dat')} v(out)" if wave else ""), n)
    c = os.path.join(D, "b.cir"); open(c, "w").write(n); r = settled_run(c, n, lambda: re.sub(r"\.tran [^\n]*", f".tran 5u {TE:g} 0 5u", build(False)))
    res = {"_macros": mac, "_settled": True}
    for v in nodes:
        a = re.search(rf"^mn_{v}\s*=\s*([-\d.e+]+)", r.stdout, re.M | re.I); b = re.search(rf"^mx_{v}\s*=\s*([-\d.e+]+)", r.stdout, re.M | re.I)
        if a and b: res[v] = (float(a.group(1)), float(b.group(1)))
    open(os.path.join(D, "ngspice.log"), "w").write(f"returncode {r.returncode}\n--- stdout\n{r.stdout}\n--- stderr\n{r.stderr}")
    if len(res) < 3 or dead(res): raise SystemExit(f"opamp_headroom: ngspice gave no usable measurements for {tag} ({c}; log {os.path.join(D, 'ngspice.log')}): "
                                                   f"{'every node at 0 V, ' if dead(res) else ''}{(r.stdout + r.stderr)[-600:]}")
    json.dump(res, open(js, "w"))
    if wave:
        A = np.loadtxt(os.path.join(D, "o.dat")); np.save(npy, np.interp(np.arange(int(TE * SR)) / SR, A[:, 0], A[:, 1])); os.remove(os.path.join(D, "o.dat"))
    return res, (np.load(npy) if wave else None)

def netlist_demand():
    print(f"== real playing: each op-amp's unclipped demand (the netlist, every op-amp wide) against its knee (at least {FLOOR:g} V off it) and common-mode range at minimum supply")
    st, _ = stimuli(); worst, rng = {}, {}
    for sn, kn in (list(SETTINGS.items())[:2] if QUICK else SETTINGS.items()):
        for nm, x in (st[:2] if QUICK else st):
            if KV.get("only") and f"{sn}:{nm}" not in KV["only"].split(","): continue   # only=SETTING:STIMULUS,... : the cases that decide a question
            res, _ = run_net(f"wide_{sn}_{nm}", x, kn, "wide")
            mac = dict(res["_macros"])   # (2026-12-16, C3) MK is a plain follower macro (mki -> mko)
            for op, (o, i, k) in mac.items():
                if op in SKIP or op not in STAGE or o not in res: continue
                (lo, hi), (cl, ch) = limits(op); vo = res[o]; vi = res.get(i) if i else None
                mo = min(vo[0] - (lo + k), (hi - k) - vo[1]); mc = min(vi[0] - cl, ch - vi[1]) if vi else np.inf
                if op not in worst or min(mo, mc) < min(worst[op][0], worst[op][1]): worst[op] = (mo, mc, sn, nm, vo, k)
            for b in BEHAV:
                if b in res: r0 = rng.get(b, (np.inf, -np.inf)); rng[b] = (min(r0[0], res[b][0]), max(r0[1], res[b][1]))
            print(f"  ({sn} {nm} read)", flush=True)
    print(f"  {'':4s}  {'stage':5s} {'part':8s} {'supply':8s} {'what':40s} {'demand (V)':>16s} {'knee at min (V)':>16s} {'margin':>7s} {'CM margin':>9s}  worst at")
    for op in sorted(worst):
        mo, mc, sn, nm, vo, k = worst[op]; part, sup, load, what = STAGE[op]; (lo, hi), _ = limits(op)
        if op in DIODE_OFF:   # its output's demand means nothing with the loop open: the input's range is what must hold
            print(f"  {verdict(mc >= 0)}  {op:5s} {part:8s} {sup:8s} {what:40s} {'at a rail by design':>16s} {'':>16s} {'':>7s} {mc:+9.2f}  {DIODE_OFF[op]}"); continue
        print(f"  {verdict(mo >= FLOOR and mc >= 0)}  {op:5s} {part:8s} {sup:8s} {what:40s} {vo[0]:+7.2f}..{vo[1]:+7.2f} {lo + k:+7.2f}/{hi - k:+7.2f} "
              f"{mo:+7.2f} {('%+9.2f' % mc) if np.isfinite(mc) else '       --'}  {sn} {nm}")
    # (R124) an op-amp whose demand can reach its knee must be limited in the engine too: the stages with a rail there, by the line that has it
    hdr = open(os.path.join(ROOT, "source/dsp/UH20Engine.h")).read(); reach = [op for op in sorted(worst) if worst[op][0] < 0 and op not in DIODE_OFF]
    miss = [op for op in reach if not (op in ENGINE_RAIL and ENGINE_RAIL[op] in hdr)]
    print(f"  {verdict(not miss)}  can reach its knee at the hottest input and least supply: {', '.join(reach) or 'none (every stage above keeps its margin; the LM3886 has its rails in the engine)'}" + (f"; no rail in the engine: {', '.join(miss)}" if miss else ""))
    for b in sorted(rng): print(f"  range {b:5s} {BEHAV[b]:58s} {rng[b][0]:+7.2f}..{rng[b][1]:+7.2f} V")
    if "lm" in rng:
        xm = max(rng["lm"][1] - REST[0], REST[1] - rng["lm"][0])
        print(f"  the detector's rectifier, its demand from the makeup's: |x| <= {xm:.2f} V about the rest: (a) gain 0.40 -> {0.40 * xm:.2f} V; (b) gain 0.75 -> {0.75 * xm:.2f} V below the rest")

# (2026-12-24, ruled) the comparison amp keeps Sag's ideal diode at its real limits, as it does the limiter's clamps: its output rests at a rail by design, and
# opened wide it ran 90 V off and came back late, a difference that no real amp has (-26 dB; -66 to -81 dB with it at its limits). --pulse-selftest
# shows that a real clip in that op-amp, while Sag pulls, still fails the row
PULSE_KEEP = ("SAS",)
def netlist_pulses():
    print("== the pulse family (netlist): every op-amp at its minimum-supply limits against wide open (the clamps and Sag's diode at their limits), at the power amp's output")
    _, A12 = stimuli(); only = KV.get("only", "").split(",") if KV.get("only") else None
    for db in [float(q) for q in KV.get("pulse_db", "12").split(",")]:   # dB over the loudest recording's peak
        A = A12 * 10 ** ((db - 12) / 20); lv = "" if db == 12 else f"_{db:g}dB"
        for sn in ("all10", "hot_c0s0"):
            for nm, x, (a, b, c) in pulses(A):
                if only and f"{sn}:{nm}" not in only: continue
                _, yr = run_net(f"min_{sn}_{nm}{lv}", x, SETTINGS[sn], "min", wave=True); ri, yi = run_net(f"ref_{sn}_{nm}{lv}", x, SETTINGS[sn], "wide", wave=True, keep=PULSE_KEEP)
                dh, dp = wdiff(yr, yi, a, b), wdiff(yr, yi, c, len(x)); ent = []
                for op, (o, i, k) in ri["_macros"].items():
                    if op in SKIP or op not in STAGE or op in DIODE_OFF or o not in ri: continue
                    (lo, hi), _ = limits(op); v = ri[o]; e = max((lo + k) - v[0], v[1] - (hi - k))
                    if e > 0: ent.append(f"{op} {e:+.2f} V")
                print(f"  {verdict(dh <= -50 and dp <= -50)}  {sn:9s} {nm:9s} {db:+3g} dB  held {dh:6.1f} dB, the pluck after {dp:6.1f} dB; demand past the knee: {', '.join(ent) or 'none'}", flush=True)
def pulse_selftest():
    """Sag's diode op-amp with 2 V less swing than it needs while Sag pulls: the row must fail"""
    _, A = stimuli(); nm, x, (a, b, c) = pulses(A)[0]; ri, yi = run_net(f"ref_all10_{nm}", x, SETTINGS["all10"], "wide", wave=True, keep=PULSE_KEEP); (lo, hi), _ = limits("SAS")
    top = ri[ri["_macros"]["SAS"][0]][1]; _, yr = run_net(f"cut_all10_{nm}", x, SETTINGS["all10"], "min", wave=True, cut={"SAS": (lo, top - 2.0)}); dh, dp = wdiff(yr, yi, a, b), wdiff(yr, yi, c, len(x))
    print(f"  {verdict(dh > -50)}  self-test: SAS kept under {top - 2:.2f} V (it goes to {top:.2f}): held {dh:.1f} dB, the pluck after {dp:.1f} dB: {'caught' if dh > -50 else 'NOT caught'}", flush=True)

def wdiff(a, b, i0, i1, win=SR // 10):
    """the worst 100 ms window of (a - b) re b's own level in that window (dB), over windows where b is within 40 dB of its loudest"""
    w = [(i, i + win) for i in range(i0, i1 - win + 1, win)]; lv = np.array([np.sqrt(np.mean(b[p:q] ** 2)) + 1e-30 for p, q in w])
    dd = [20 * np.log10(np.sqrt(np.mean((a[p:q] - b[p:q]) ** 2)) / l + 1e-30) for (p, q), l in zip(w, lv) if l > lv.max() * 0.01]
    return max(dd)

# ---------------------------------------------------------------- the engine: the limiter's makeup over the whole stress set
def engine_signals():
    S = os.path.join(ROOT, "tests", "reference", "signals"); out = []; pk = 0
    for f in ("puzzle_lead_cut.flac", "red-rocks-riff.flac", "shape-of-the-almost-chorus-lead.flac", "shape-of-the-almost-rhythm.flac"):
        x, _ = sf.read(os.path.join(S, f)); x = x.mean(1) if x.ndim > 1 else x; pk = max(pk, np.abs(x).max())
        n = 4 * SR; e = np.convolve(x ** 2, np.ones(n) / n, "valid"); i = int(np.argmax(e))
        out.append(("di " + f.split(".")[0], "real", np.r_[np.zeros(SR // 10), G12 * x[i:i + n]], None))
    A = G12 * pk; t = np.arange(8 * SR) / SR; ch = np.zeros_like(t)
    for f0 in (82.41, 123.47, 164.81, 207.65, 246.94, 329.63):
        for h in range(1, 12): ch += np.sin(2 * np.pi * f0 * h * t + h) / h ** 1.3 * np.exp(-t * (0.25 + 0.08 * h))
    out.append(("chord", "real", np.r_[np.zeros(SR), ch * A / np.abs(ch).max()], None))
    x, _ = sf.read(os.path.join(S, "red-rocks-riff.flac")); x = x.mean(1) if x.ndim > 1 else x
    e = np.convolve(np.abs(x), np.ones(480) / 480, "same"); i = max(0, int(np.argmax(np.diff(e[::48]))) * 48 - 2400)
    out.append(("pick after silence", "real", np.r_[np.zeros(3 * SR), G12 * x[i:i + 2 * SR]], None))
    a = np.exp(-2 * np.pi * 10e3 / SR); tp = np.arange(int(1.5 * SR)) / SR; pl = 0.1 * np.sin(2 * np.pi * 196 * tp) * np.exp(-3 * tp)
    for d in ((30, 70) if QUICK else range(10, 100, 10)):
        for pol in (1, -1):
            ph = (np.arange(5 * SR) * 110 / SR) % 1; p = np.where(ph < d / 100, 1.0, -1.0) * pol * A; y = np.empty_like(p); s = 0.0
            for k, v in enumerate(p): s = a * s + (1 - a) * v; y[k] = s
            out.append((f"pulse {d}% {'+' if pol > 0 else '-'}", "pulse", np.r_[np.zeros(SR), y, np.zeros(SR // 2), pl], (SR, 6 * SR, int(6.5 * SR))))
    return out

def engine():
    from check_fresh import assert_fresh
    EXE = os.path.join(H, "makeup_probe"); assert_fresh(EXE)
    (nlo, _), (plo, _) = SUP["+18/-15"]; SW = PART["OPA2197"]["sw"]["10k"][0]
    HI_OUT, LO_OUT = plo - SW, -nlo + SW
    REAL = dict(LMLO=f"{LO_OUT - 0.02:.6f}", LMHI=f"{HI_OUT + 0.02:.6f}", LMREST=f"{REST[0]:.6f}")   # opRail's rails sit 0.02 V inside
    IDEAL = dict(LMLO="-1000", LMHI="1000", LMREST=f"{REST[0]:.6f}")
    KN = "volume=5 treble=4.4 middle=8.2 bass=5.1 presence=5 clip=0 sag=0 master=9.5".split(); DRIVES = (5, 10) if QUICK else (2.5, 5, 7.5, 10)
    W = scratch.folder(prefix="eng_", dir=OUT)
    def render(x, d, env):
        i, o = os.path.join(W, "x.f32"), os.path.join(W, "y.f32"); x.astype("<f4").tofile(i)
        r = subprocess.run([EXE, i, o, str(SR), *KN, f"drive={d}"], env=dict(os.environ, LMSTAT="1", **env), capture_output=True, text=True, check=True)
        y = np.fromfile(o, "<f4").astype(float).reshape(-1, 3); s_ = [l for l in r.stderr.splitlines() if l.startswith("LMK")][0].split()
        return y, float(s_[4].rstrip("%")), s_[6]
    print(f"== the limiter's makeup in the engine: output limits {LO_OUT:+.2f} / {HI_OUT:+.2f} V (knee from {LO_OUT + KNEE:+.2f} / {HI_OUT - KNEE:+.2f}), "
          f"its rest {REST[0]:.3f} V; Drive {', '.join(f'{d:g}' for d in DRIVES)}")
    for name, kind, x, seg in engine_signals():
        for d in DRIVES:
            yr, kr, _ = render(x, d, REAL); yi, _, dem = render(x, d, IDEAL)
            lo, hi = (float(v) for v in dem.replace("..", " ").split()); lo += REST[0]; hi += REST[0]
            margin = min(lo - (LO_OUT + KNEE), (HI_OUT - KNEE) - hi)
            if kind == "real":
                dsp, dg = wdiff(yr[:, 0], yi[:, 0], 0, len(x)), wdiff(yr[:, 1], yi[:, 1], 0, len(x))
                print(f"  {verdict(kr == 0.0)}  {name:42s} D{d:<4g} demand {lo:+7.2f}..{hi:+7.2f} V, margin to the knee {margin:+5.2f} V, "
                      f"past the knee {kr:.4f} %; real - ideal: speaker {dsp:6.1f} dB, gate {dg:6.1f} dB", flush=True)
            else:
                a, b, c = seg; dsp, dg = wdiff(yr[:, 0], yi[:, 0], a, b), wdiff(yr[:, 1], yi[:, 1], a, b); dt = wdiff(yr[:, 0], yi[:, 0], c, len(x))
                print(f"  {verdict(dsp <= -50 and dt <= -50)}  {name:42s} D{d:<4g} demand {lo:+7.2f}..{hi:+7.2f} V ({margin:+5.2f} V to the knee); "
                      f"real - ideal held: speaker {dsp:6.1f} dB, gate {dg:6.1f} dB; the pluck after it {dt:6.1f} dB", flush=True)

if __name__ == "__main__":
    print(f"opamp_headroom: {', '.join(sorted(SEL))}{' (quick)' if QUICK else ''}; results in {OUT}")
    if "static" in SEL: static()
    if "netlist" in SEL: netlist_demand()
    if "pulses" in SEL: netlist_pulses()
    if "--pulse-selftest" in FLAGS: pulse_selftest()
    if "engine" in SEL: engine()
    print(f"opamp_headroom: {fails} FAIL"); sys.exit(1 if fails else 0)
