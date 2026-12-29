"""LAUT's and SUMME's pots (2026-12-14, plain P11A modules): DC on their tracks and wipers from the op-amps' input offset and bias
current at their datasheet maxima, at 25 and 85 C, in ngspice (rhythm.py's whole netlist, silent input).

The op-amps whose inputs or outputs touch the two shafts' modules get their errors as sources: the offset in series with the
+ input, the bias current out of the input node; one source at a time in a .op (the circuit is linear in them), each source's
change at every node against the error-free operating point, and the worst case as the sum of their magnitudes (every sign
aligned). The op-amp sources: MK (the make-up x2, SUMME's mute wiper its input). (2026-12-15, topology B: BUFT, BUFR and
CVMB are gone; no op-amp touches LAUT's modules.) Datasheet maxima (OPA2134 halves unless --opamp says otherwise):
  OPA2134 (TI SBOS058B, 5.7): VOS 3.5 mV max at 25 C; dVOS/dT 2 uV/C typical, no maximum given (10 uV/C used, five times it, for 0
                              and 85 C); IB 100 pA max at 25 C, 5 nA max over -40..85 C (used at 0 and 85 C)
  OPA2140 (TI SBOS498F, 6.7): VOS 120 uV max at 25 C, 220 uV max over -40..125 C; IB 10 pA max at 25 C, 3 nA max over -40..125 C
  OPA2197 (TI SBOS737C, 6.7): VOS 100 uV max at 25 C; dVOS/dT 4.5 uV/C max (VOS max + drift max x |T - 25|: 212 uV at 0 C, 370 uV at
                              85 C); IB 20 pA max at 25 C, 5 nA max over -40..125 C, D package (used at 0 and 85 C)
(2026-12-14, this audit's changes: BUFT and BUFR an OPA2197ID on +/-15 V, and a 22 uF DC block, CVMB, from BUFT to LAUT's mute module:
with BUFT's offset on the mute track its land crossing stepped up to 0.375 mV into the trim, 72 mV at the speaker in a 5 ms flick;
the makeup an OPA2140 (IB 3 nA max at 85 C, against the OPA2134's 5 nA). --opamp NAME=PART reruns with another part's maxima.) Each source is solved once at 1 mV / 1 nA and scaled (linear).
Limits (the 2026-12-14 ruling): 3 mV on any wiper; a control move under about 10 mV at the speaker with Master full; the coupling caps
next to the modules hold their charge as a wiper moves (the DC across them does not depend on the knob).

LAUT's sources (topology B): the leakage of the film and C0G capacitors next to its modules, each a current V / IR from the side at the
higher DC to the other (V the error-free DC across it; physical, so its sign is not chosen): CT (2.2 nF + 330 pF C0G, TDK FG28: IR at
least 10,000 MOhm each, TDK's FG C0G sheets; the 12.9 V from the stack's input A onto HÖHEN's top), CB (1 uF) and CM (470 nF) (KEMET
R82, F3101_R82 2026-10-29: IR at least 5,000 MOhm.uF for 0.33-1 uF, the same 12.9 V onto TIEFEN's and MITTEN's tracks), C2A (15 nF)
C2B (150 + 56 nF) and C2D (68 nF) (R82, at least 15,000 MOhm each below 0.33 uF; Q2's gate side). At 25 C the data sheets' minima; neither gives a
figure at 85 C, so 85 C and 0 C use the basis (2026-12-15, leak_audit.py): the 25 C minimum x 0.5 (endurance) x the
dielectric's guaranteed 25 -> 85 C factor, PET 1/25 (Dearborn's metalized polyester), C0G 1/10 (Vishay's GA C0G at 125 C). (Before:
R82's end-of-life criterion, 0.005 of the initial limit, for the C0G parts too.)

--tran: the speaker side of a knob move in a transient. The moving module's two legs are resistors driven by a PWL (the knob path
through pots.level_legs / pots.mute_legs), the knob held, then moved from K0 to K1 in TM seconds; the run with the error sources
(signs aligned on the moving wiper) minus the same move without them is the pulse the errors make (the move itself carries no
signal: the input is silent). Moves: each shaft 0 -> 0.2 (the land crossing) in 20 ms and 5 ms, 0.2 -> 10 (land to track) in 300 ms,
the other knob at 10; SUMME's three moves again at Clip 10 (the makeup's largest gain).
usage: level_pots_dc.py [--tran] [--no-leaks] [--opamp NAME=OPA2197 ...] [--json PATH]
SPDX-License-Identifier: AGPL-3.0-or-later"""
import sys, os, re, json, subprocess, argparse
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '../spice')); os.chdir(os.path.join(H, '../spice'))
import rhythm, pots
TEMPS = (0, 25, 85)
from scipy.signal import butter, sosfilt
BP = butter(2, [20, 20000], "bandpass", fs=192000, output="sos")   # power_thump.py's band
def TG(t): return np.arange(0, t[-1], 1 / 192000)
SPEC = {"OPA2134": {0: (3.5e-3 + 25 * 10e-6, 5e-9), 25: (3.5e-3, 100e-12), 70: (3.5e-3 + 45 * 10e-6, 5e-9), 85: (3.5e-3 + 60 * 10e-6, 5e-9)},
        "OPA2197": {0: (100e-6 + 25 * 4.5e-6, 5e-9), 25: (100e-6, 20e-12), 70: (100e-6 + 45 * 4.5e-6, 5e-9), 85: (100e-6 + 60 * 4.5e-6, 5e-9)},
        "OPA2140": {0: (220e-6, 3e-9), 25: (120e-6, 10e-12), 70: (220e-6, 3e-9), 85: (220e-6, 3e-9)}}
AMPS = {"MK": ("mki", "OPA2197")}   # (2026-12-23) C3's make-up x2 (R122); until then BMKF, an OPA2140
# (2026-12-15, topology B) the capacitor leaks next to LAUT's modules: name -> (the netlist's element, IR minimum at 25 C in ohms)
LEAKS = {"CT": ("CT", 1 / (2 / 10e9)), "CB": ("CB", 5000e6 / 1.0), "CM": ("CM", 5000e6 / 0.47), "C2A": ("C2A", 15e9), "C2B": ("C2B", 15e9 / 2), "C2D": ("C2D", 15e9)}
# (2026-12-23) the mute's 4393s while they are off, the current (A) at 25, 70 and 85 C: IGSS max at 25 C and at 100 C (Central CMPF4393 R4, 0.5 nA and 0.2 uA,
# the most of the parts considered; its PN4393 0.1 nA and 0.2 uA), a straight line in log between them; JB3A sits ahead of C4
JLK = {t: 0.5e-9 * 400 ** ((t - 25) / 75) for t in (0, 25, 70, 85)}
LEAKS.update({nm: (nm, 15 / JLK[25]) for nm in ("JB3B", "JB3C", "JB3D")})
# (2026-12-15, the leakage ruling) the bound at 0 and 85 C: the 25 C minimum x the endurance fraction x the dielectric's guaranteed
# 25 -> 85 C factor (leak_audit.py's basis: PET 0.5 / 25, C0G 0.5 / 10); until then R82's failure criterion, 0.005 (4x more leakage)
LEAK_BOUND = {"CT": 0.5 / 10, "CB": 0.5 / 25, "CM": 0.5 / 25, "C2A": 0.5 / 25, "C2B": 0.5 / 25, "C2D": 0.5 / 25}
def leak_ir(nm, temp): return 15 / JLK[temp] if nm.startswith("JB3") else LEAKS[nm][1] * (1.0 if temp == 25 else LEAK_BOUND[nm])
WIPERS = {"LAUT level wiper (vw)": "vw", "LAUT mute wiper (vwk)": "vwk", "SUMME level wiper (mv)": "mv", "SUMME mute wiper (mki)": "mki"}
MWT = "mwt" if pots.R_SUMME_TOP > 0 else "mw"   # (2026-12-15, Master (b)) SUMME's top lug: on R4 directly when RMS is gone
TRACKS = {"LAUT level (vwt-0)": ("vwt", None), "LAUT mute (vw-0)": ("vw", None), f"SUMME level ({MWT}-0)": (MWT, None), "SUMME mute (mv-0)": ("mv", None)}
CAPS = {"C2A (vwk-g2)": ("vwk", "g2"), "C2B (vwk-nbt)": ("vwk", "nbt"), "C2D (vwk-ntd)": ("vwk", "ntd"), "C4 (d3b-a4)": ("d3b", "a4")}
BASE = dict(volume=10, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=10, drive=0, sag=0)
WORK = scratch.folder(prefix="level_pots_dc_")

def cap_nodes(n, el):
    m = re.search(rf"^{el} (\S+) (\S+) ", n, flags=re.M); assert m, el; return m.group(1), m.group(2)
def inject(n, nm, vos, ib):
    """the offset in series with nm's + input, its bias current out of that node; for a leak (LEAKS) vos is the current (A) from the
    capacitor's first node to its second"""
    if nm in LEAKS:
        a, b = cap_nodes(n, LEAKS[nm][0]); return (ngrun.register_measurement("level_pots_dc", [f"ILK{nm}"]), n)[1].replace("\n.tran", f"\nILK{nm} {a} {b} DC {vos:.6g}\n.tran", 1)
    inp, _ = AMPS[nm]
    m = re.search(rf"^B{nm}I 0 x{nm} I=([0-9.eE+-]+)\*tanh\(([0-9.eE+-]+)\*\(", n, flags=re.M); assert m, nm   # rhythm.opamp()'s macro: the offset as the current it
    gm = float(m.group(1)) * float(m.group(2)); ngrun.register_measurement("level_pots_dc", [f"IVO{nm}", f"IIB{nm}"])   # makes in the input stage (additive: nothing built is rewritten)
    n = n.replace("\n.tran", f"\nIVO{nm} 0 x{nm} DC {gm * vos:.6g}\n.tran", 1)
    return n.replace("\n.tran", f"\nIIB{nm} {inp} 0 DC {ib:.6g}\n.tran", 1)

def op(kn, srcs, tag):
    """the operating point with the error sources srcs = {nm: (vos, ib)}: every node's voltage"""
    f = os.path.join(WORK, tag + ".txt"); n = rhythm.netlist(0.0, kn, f)
    for nm, (vos, ib) in srcs.items(): n = inject(n, nm, vos, ib)
    n = re.sub(r"\.tran .*\n", ".op\n", n); n = re.sub(r"wrdata \S+ .*", f"print all > {f}", n)
    c = os.path.join(WORK, tag + ".cir"); open(c, "w").write(n)
    if os.path.exists(f): os.remove(f)
    r = ngrun.run(c)
    if "Transient op started" in r.stdout + r.stderr or not os.path.exists(f): raise SystemExit(f"no operating point: {c}")
    v = {"0": 0.0}
    for line in open(f):
        m = re.match(r"^(\S+) = (\S+)", line)
        if m and "#" not in m.group(1) and not m.group(1).startswith(("i(", "@")): v[m.group(1)] = float(m.group(2))
    return v

UNIT = {"vos": 1e-3, "ib": 1e-9}
def unit_ops(knob, ks, other):
    """per knob position: the error-free operating point and each source's change per unit (1 mV, 1 nA)"""
    out = {}
    for k in ks:
        kn = dict(BASE, **other, **{knob: k}); v0 = op(kn, {}, f"op_{knob}_{k:g}_0"); du = {}
        for nm in AMPS:
            for s in ("vos", "ib"):
                v1 = op(kn, {nm: (UNIT["vos"], 0.0) if s == "vos" else (0.0, UNIT["ib"])}, f"op_{knob}_{k:g}_{nm}_{s}")
                du[f"{nm}.{s}"] = {x: (v1[x] - v0[x]) / UNIT[s] for x in v0 if x in v1}
        n0 = rhythm.netlist(0.0, kn, os.path.join(WORK, "nl.txt"))
        for nm in LEAKS:   # per nA from the capacitor's first node to its second; the DC across it (error-free)
            a, b = cap_nodes(n0, LEAKS[nm][0]); v1 = op(kn, {nm: (UNIT["ib"], 0.0)}, f"op_{knob}_{k:g}_{nm}_lk")
            du[f"{nm}.lk"] = {x: (v1[x] - v0[x]) / UNIT["ib"] for x in v0 if x in v1}; du[f"{nm}.v"] = v0.get(a, 0.0) - v0.get(b, 0.0)
        out[k] = (v0, du)
    return out
def audit(uo, temp):
    """per knob position: each node's worst DC (sum of |each source's change| at the datasheet maxima) and the error-free DC"""
    rows = []
    for k, (v0, du) in uo.items():
        dv = {}
        for nm, (_, part) in AMPS.items():
            vos, ib = SPEC[part][temp]
            dv[f"{nm}.vos"] = {x: vos * d for x, d in du[f"{nm}.vos"].items()}; dv[f"{nm}.ib"] = {x: ib * d for x, d in du[f"{nm}.ib"].items()}
        lk = {}
        for nm in LEAKS:   # physical: the current V / IR flows from the higher side, signed
            i = du[f"{nm}.v"] / leak_ir(nm, temp); lk[nm] = i; dv[f"{nm}.lk"] = {x: i * d for x, d in du[f"{nm}.lk"].items()}
        dl = {x: sum(dv[f"{nm}.lk"].get(x, 0) for nm in LEAKS) for x in v0}   # the leaks together, signed (their sum, not the worst sum)
        dv = {k_: v for k_, v in dv.items() if not k_.endswith(".lk")}; dv["leaks"] = dl
        worst = lambda x, y=None: sum(abs(d.get(x, 0) - (d.get(y, 0) if y else 0)) for d in dv.values())
        rows.append(dict(k=k, leak_nA={nm: 1e9 * i for nm, i in lk.items()}, base={x: v0.get(x, 0) for x in set(WIPERS.values()) | {"out", "mkb", "mko"}},
                         wipers={w: worst(x) for w, x in WIPERS.items()}, tracks={t: worst(a) for t, (a, _) in TRACKS.items()},
                         caps={c: worst(a, b) for c, (a, b) in CAPS.items()}, out=worst("out"),
                         signed={x: {s: d.get(x, 0) for s, d in dv.items()} for x in ("vw", "vwk", "mki", "out")}))
    return rows

def tran(knob, k0, k1, tm, other, srcs, tag, tend):
    """the move k0 -> k1 in tm s from t = 0.05 s; returns t, v(out), the moving module's wiper"""
    kn = dict(BASE, **other, **{knob: k0}); f = os.path.join(WORK, tag + ".txt"); n = rhythm.netlist(0.0, kn, f)
    for nm, (vos, ib) in srcs.items(): n = inject(n, nm, vos, ib)
    ts = np.concatenate([[0.0, 0.05], 0.05 + tm * np.linspace(0, 1, 201)[1:], [tend]])
    kk = np.concatenate([[k0, k0], k0 + (k1 - k0) * np.linspace(0, 1, 201)[1:], [k1]])
    level = pots.laut_legs if knob == "volume" else pots.level_legs; mute = pots.laut_mute_legs if knob == "volume" else (lambda k: pots.mute_legs(k, pots.R_MUTE_M))
    names = (("RV1", "vwt", "vw", 0, level), ("RV2", "vw", "0", 1, level), ("RVM1", "vw", "vwk", 0, mute), ("RVM2", "vwk", "0", 1, mute)) if knob == "volume" else \
            (("RM1", MWT, "mv", 0, level), ("RM2", "mv", "0", 1, level), ("RMM1", "mv", "mki", 0, mute), ("RMM2", "mki", "0", 1, mute))
    for rn, a, b, leg, law in names:
        vals = [law(k)[leg] - (pots.R_LAUT_TOP if rn == "RV1" else pots.R_SUMME_TOP if rn == "RM1" else 0) for k in kk]
        m = re.search(rf"\n{rn} {a} {b} \S+\n", n); assert m, rn
        pwl = " ".join(f"{t:.9g} {r:.9g}" for t, r in zip(ts, vals))
        r0 = float(m.group(0).split()[3]); n = n.replace(m.group(0), m.group(0) + f"B{rn} {a} {b} I=(V({a})-V({b}))*(1/max(V(r{rn.lower()}),1)-1/{r0:.9g})\nV{rn}C r{rn.lower()} 0 PWL({pwl})\n")   # (2026-12-23) beside the resistor it corrects: alone, the source left the wiper without a DC path
    n = re.sub(r"\.tran [^\n]*", f".tran 5u {tend} 0 5u", n)
    wiper = "vwk" if knob == "volume" else "mki"
    n = re.sub(r"wrdata \S+ [^\n]*", f"wrdata {f} v(out) v({wiper}) v(g2) v(lg1)", n)
    c = os.path.join(WORK, tag + ".cir"); open(c, "w").write(n)
    if os.path.exists(f): os.remove(f)
    r = ngrun.run(c)
    if not os.path.exists(f): print(r.stdout[-2000:], r.stderr[-2000:]); raise SystemExit(f"tran failed: {c}")
    d = np.loadtxt(f); return d[:, 0], d[:, 1], d[:, 3], d[:, 5], d[:, 7]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tran", action="store_true"); ap.add_argument("--json")
    ap.add_argument("--no-leaks", action="store_true", help="the op-amps' errors alone (the capacitor leaks off)")
    ap.add_argument("--opamp", action="append", default=[], help="NAME=PART, e.g. BUFT=OPA2197 (the part's datasheet maxima)")
    ap.add_argument("--presence", type=float, default=5); ap.add_argument("--moves", default="volume,master", help="the shafts whose moves run")
    a = ap.parse_args(); BASE["presence"] = a.presence; print(f"Presence {a.presence:g}")
    for s in a.opamp: nm, part = s.split("="); AMPS[nm] = (AMPS[nm][0], part)
    if a.no_leaks: LEAKS.clear()
    print("parts: " + ", ".join(f"{nm} {p}" for nm, (_, p) in AMPS.items()) + "; leaks: " + (", ".join(LEAKS) if LEAKS else "off"))
    out = {"parts": {nm: p for nm, (_, p) in AMPS.items()}, "op": {}, "tran": []}
    KS = [0, 0.05, 0.1, 0.15, 0.2, 0.5, 2.5, 5, 10]
    for knob, other in (("volume", dict(master=10)), ("master", dict(volume=10))):
        uo = unit_ops(knob, KS, other)
        for temp in TEMPS:
            rows = audit(uo, temp); out["op"][f"{knob}@{temp}"] = rows
            print(f"\n{knob.upper()} sweep at {temp} C (the other knob at 10): worst-case DC (mV), every source at its maximum, signs aligned")
            print("  knob  " + "  ".join(f"{w[:24]:>24s}" for w in WIPERS) + "   speaker")
            for r in rows: print(f"  {r['k']:4g}  " + "  ".join(f"{1e3 * r['wipers'][w]:24.4f}" for w in WIPERS) + f"  {1e3 * r['out']:8.4f}")
            mx = lambda key, sub: max(r[key][sub] for r in rows); rng = lambda key, sub: max(r[key][sub] for r in rows) - min(r[key][sub] for r in rows)
            print("  tracks, the most DC on each (mV): " + ", ".join(f"{t} {1e3 * mx('tracks', t):.4f}" for t in TRACKS))
            print("  coupling caps, DC across (mV, worst over the sweep / its change over the sweep, the error-free DC subtracted): " +
                  ", ".join(f"{c} {1e3 * mx('caps', c):.4f} / {1e3 * rng('caps', c):.4f}" for c in CAPS))
            print("  the leaks (nA, signed, from each capacitor's first node to its second; LAUT 10): " + ", ".join(f"{nm} {v:.4g}" for nm, v in rows[-1]["leak_nA"].items()))
            print("  error-free DC at the wipers (uV, the model's own): " + ", ".join(f"{x} {1e6 * max(abs(r['base'][x]) for r in rows):.3g}" for x in WIPERS.values()))
    if a.tran:
        MOVES = [("volume", 0, 0.2, 0.02, {}), ("volume", 0, 0.2, 0.005, {}), ("volume", 0.2, 10, 0.3, {}),
                 ("master", 0, 0.2, 0.02, {}), ("master", 0, 0.2, 0.005, {}), ("master", 0.2, 10, 0.3, {}), ("master", 0, 0.2, 0.005, dict(jubilee=10)),
                 ("master", 0, 0.2, 0.02, dict(jubilee=10)), ("master", 0.2, 10, 0.3, dict(jubilee=10))]
        print("\ncontrol moves (the other knob at 10): the speaker's pulse from the errors (the run with them minus the run without)")
        for knob, k0, k1, tm, extra in MOVES:
            if knob not in a.moves.split(","): continue
            other = dict(extra, **({"master": 10} if knob == "volume" else {"volume": 10})); tend = 0.05 + tm + 0.45
            res = {}; tag = f"tr_{knob}_{k0:g}_{k1:g}_{tm:g}_{extra.get('jubilee', 0):g}"
            t, o0, w0, g0, l0 = tran(knob, k0, k1, tm, other, {}, tag + "_0", tend)
            for temp in (25, 70, 85):   # the sheet's maxima at 25 C, and over temperature (0 C: 212 uV / 5 nA)
                # the signs that add on the moving wiper: from the .op at the move's top (k = 0.2 or 10)
                kt = max(k0, k1); kn = dict(BASE, **other, **{knob: kt}); v0 = op(kn, {}, f"sg_{knob}_{kt:g}_0")
                w = "vwk" if knob == "volume" else "mki"; srcs = {}
                n0 = rhythm.netlist(0.0, kn, os.path.join(WORK, "nl.txt"))
                for nm in LEAKS:   # the leaks at their physical sign (the DC across each at the move's top)
                    na, nb = cap_nodes(n0, LEAKS[nm][0]); srcs[nm] = ((v0.get(na, 0.0) - v0.get(nb, 0.0)) / leak_ir(nm, temp), 0.0)
                for nm, (_, part) in AMPS.items():
                    vos, ib = SPEC[part][temp]
                    sv = op(kn, {nm: (vos, 0.0)}, f"sg_{knob}_{kt:g}_{nm}_v")[w] - v0[w]; si = op(kn, {nm: (0.0, ib)}, f"sg_{knob}_{kt:g}_{nm}_i")[w] - v0[w]
                    srcs[nm] = (vos if sv >= 0 else -vos, ib if si >= 0 else -ib)
                t1, o1, w1, g1, l1 = tran(knob, k0, k1, tm, other, srcs, tag + f"_{temp}", tend)
                o1 = np.interp(t, t1, o1); w1 = np.interp(t, t1, w1)
                res[temp] = dict(band_mV=1e3 * float(np.max(np.abs(sosfilt(BP, np.interp(TG(t), t, o1 - o0))))), speaker_mV=1e3 * float(np.max(np.abs(o1 - o0))), wiper_step_mV=1e3 * float(np.max(w1 - w0) - np.min(w1 - w0)),
                                 base_speaker_mV=1e3 * float(np.max(np.abs(o0 - o0[0]))))
            row = dict(knob=knob, k0=k0, k1=k1, tm=tm, clip=extra.get("jubilee", 0), **{str(T): res[T] for T in res}); out["tran"].append(row)
            print(f"  {knob.upper():6s} {k0:g} -> {k1:g} in {1e3 * tm:g} ms (Clip {extra.get('jubilee', 0):g}): " +
                  "; ".join(f"{T} C: wiper moves {res[T]['wiper_step_mV']:.4f} mV, speaker pulse {res[T]['speaker_mV']:.4f} mV, 20 Hz-20 kHz {res[T]['band_mV']:.4f} mV" for T in res) +
                  f"; without the errors the speaker moves {res[85]['base_speaker_mV']:.4f} mV")
    if a.json: json.dump(out, open(a.json, "w"), indent=1)

if __name__ == "__main__":
    main()
