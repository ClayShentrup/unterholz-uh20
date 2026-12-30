"""leak_audit.py: every capacitor's leakage in rhythm.py's whole netlist at once, and the DC it leaves across the pots' elements and on
the speaker when a knob moves (2026-12-15, the leakage ruling).

THE BASIS (the sentence, 2026-12-15): "A film capacitor's leakage is bounded by its data sheet's guaranteed insulation-resistance
minimum at 25 C, times the guaranteed fraction remaining after endurance (0.5), times the guaranteed factor from 25 to 85 C for its
dielectric (PET 1/25 from the Dearborn sheet; each other dielectric from a sheet that states one), unless its own sheet guarantees a
figure at temperature."

  dielectric  25 C minimum (the part's own series)                            x endurance  x 25 -> 85 C        bound
  PET         KEMET R82 (F3101_R82, 2026-10-29): 15,000 MOhm for C <= 0.33 uF,      0.5     1/25 (Dearborn Section B,  0.02
              5,000 MOhm.uF for 0.33-1 uF, 1,000 MOhm.uF above;                              metalized polyester 430P /
              KEMET R60 (F3103_R60 Table 1B): 1,250 MOhm.uF                                  431P / 442P: 25,000 -> 1,000
                                                                                             MOhm.uF guaranteed)
  PP          WIMA MKP 4 (+20 C, 100 V / 1 min): 1 x 10^5 MOhm for C <= 0.33 uF,      0.5     1/20 (Dearborn Section C,  0.025
              30,000 s (MOhm x uF) above                                                     metalized polypropylene 720P:
                                                                                             300,000 -> 15,000; 731P:
                                                                                             200,000 -> 10,000 MOhm.uF)
  C0G         TDK FG (the series' C0G sheets): 10,000 MOhm                            0.5     1/10 (Vishay GA C0G: 100,000   0.05
                                                                                             MOhm or 1,000 MOhm.uF at 25 C,
                                                                                             10,000 MOhm or 100 MOhm.uF at
                                                                                             125 C; taken for 85 C)
  bipolar     Nichicon UES: I <= 0.03 C V or 3 uA after 1 min at rated voltage (taken linear in V from VR = 50 V); the data
  electrolytic sheet's figure is at 25 C and is used as it stands (no factor)

The endurance fraction: R82's endurance test, IR at least 50 % of the initial limit (its "IR < 0.005 x initial limit" is the
reliability failure criterion, not a guaranteed minimum); Dearborn's sheets give the same 50 %. Each capacitor's dielectric and series
come from bom_parts.PARTS (its part number and description).

op (the default): per context and knob position, the operating point; each capacitor's leak, a current source of the DC across it
over its bound IR (and over the 25 C minimum, for comparison), two passes (the leaks from the leaked operating point); the DC each
leaves across every pot element (POTS), and on the speaker. Limit: 3 mV across any pot element (LIMIT_MV).
--tran: each knob's move (0 -> 10 and 10 -> 0 in 300 ms, 0 -> 2.5 in 50 ms; Drive from 0.5) in the default and hot contexts, with
the leaks at the bound minus the same move without them: the speaker pulse (to be in single millivolts).
usage: leak_audit.py [--tran] [--quick] [--json PATH]
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, json, argparse, itertools, subprocess
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "../spice")); os.chdir(os.path.join(H, "../spice"))
import rhythm, bom_parts as B

ENDURANCE = 0.5
T85 = {"PET": 1 / 25, "PP": 1 / 20, "C0G": 1 / 10}
LIMIT_MV = 3.0
W = scratch.folder(prefix="leak_audit_")
BASE = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0.0, master=7.8, drive=0, sag=0, bright=0, shift=0)
POTS = ["RT1", "RT2", "RM", "RB", "RTBB", "RTBC", "RPW1", "RPW2", "RPR", "RV1", "RV2", "RVM1", "RVM2", "RBT", "RBTD", "RM1", "RM2", "RMM1",
        "RMM2", "RP1", "RP2", "R3B"]
CTX = [("defaults", {}), ("Drive 8", dict(drive=8)), ("Clip 10", dict(jubilee=10)), ("Drive 8, Clip 10", dict(drive=8, jubilee=10)),
       ("Sag 10", dict(sag=10)), ("hot", dict(drive=9.47, master=9.5)), ("Bright, TIEF", dict(bright=1, shift=1))]
KNOBS = ("treble", "middle", "bass", "presence", "volume", "master", "drive")

def dielectric(nm):
    """(dielectric, series) of a netlist capacitor from its BOM part, or (None, None) for the model's own capacitors"""
    p = B.PARTS.get(nm)
    if p is None: return None, None
    pn, d = p[1], p[2]
    if "electrolytic" in d: return "electrolytic", pn
    if "polypropylene" in d or pn.startswith("MKP4"): return "PP", "MKP4"
    if "C0G" in d: return "C0G", "FG"
    if "PET" in d: return "PET", ("R82" if "R82" in pn else "R60" if "R60" in pn else pn)
    raise SystemExit(f"{nm}: no leakage basis for {pn} ({d})")
def ir25(nm, c):
    """the 25 C guaranteed minimum IR (ohm), None for an electrolytic (a current) or a model capacitor"""
    die, ser = dielectric(nm)
    if die in (None, "electrolytic"): return None
    k = B.PARTS[nm][1].count("+") + 1; c = c / k; uf = c * 1e6   # a value made of k parts in parallel (as c / k each): k leaks
    if ser == "R82": r = 15000e6 if c <= 0.33e-6 else (5000e6 / uf if c <= 1e-6 else 1000e6 / uf)
    elif ser == "R60": r = 1250e6 / uf
    elif ser == "MKP4": r = 100e9 if c <= 0.33e-6 else 30000e6 / uf
    elif ser == "FG": r = 10000e6
    else: raise SystemExit(f"{nm}: no 25 C minimum for its series {ser}")
    return r / k
def ir_bound(nm, c):
    """the bound IR (ohm): the 25 C minimum x ENDURANCE x its dielectric's 25 -> 85 C factor"""
    r = ir25(nm, c); return None if r is None else r * ENDURANCE * T85[dielectric(nm)[0]]
def ecap_i(c, v):   # Nichicon UES: I <= 0.03 C V or 3 uA at rated voltage (50 V), taken linear in V
    return max(0.03 * c * 1e6 * 50, 3.0) * 1e-6 * abs(v) / 50.0

def num(s):
    m = re.match(r"^([-+0-9.eE]+)(meg|Meg|k|m|u|n|p|f)?$", s.strip())
    if not m: return None
    return float(m.group(1)) * {None: 1, "Meg": 1e6, "meg": 1e6, "k": 1e3, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}[m.group(2)]
def netl(kn, tag):
    f = os.path.join(W, tag + ".txt"); return rhythm.netlist(0.0, kn, f), f
def op_nodes(n, f, tag):
    n = re.sub(r"\.tran .*\n", ".op\n", n); n = re.sub(r"wrdata \S+ .*", f"print all > {f}", n)
    c = os.path.join(W, tag + ".cir"); open(c, "w").write(n)
    if os.path.exists(f): os.remove(f)
    ngrun.run(c)
    if not os.path.exists(f): raise SystemExit(f"no operating point: {c}")
    v = {"0": 0.0}
    for l in open(f):
        m = re.match(r"^(\S+) = (\S+)", l)
        if m and not m.group(1).startswith(("i(", "@")): v[m.group(1).lower()] = float(m.group(2))
    return v
def caps(n):
    out = []
    for l in n.splitlines():
        m = re.match(r"^(C\S+) (\S+) (\S+) (\S+)", l)
        if m: out.append((m.group(1), m.group(2).lower(), m.group(3).lower(), num(m.group(4))))
    return out
def leaks(n, v0, bound=True):
    """the current sources (name, a, b, I from a to b) and a table, at the bound (or the 25 C minima)"""
    src, tab = [], []
    for nm, a, b, c in caps(n):
        if c is None: continue
        dv = v0.get(a, 0.0) - v0.get(b, 0.0)
        if abs(dv) < 1e-3: continue
        die = dielectric(nm)[0]
        if die == "electrolytic": i = np.sign(dv) * ecap_i(c, dv)
        elif die is None: continue
        else: i = dv / (ir_bound(nm, c) if bound else ir25(nm, c))
        src.append((nm, a, b, i)); tab.append(dict(cap=nm, dielectric=die, a=a, b=b, v=dv, nA=1e9 * i))
    return src, tab
def with_leaks(n, src): return n.replace("\n.tran", "".join(f"\nILK{nm} {a} {b} DC {i:.6g}" for nm, a, b, i in src) + "\n.tran", 1)
def pot_nodes(n):
    out = {}
    for l in n.splitlines():
        m = re.match(r"^(R\S+) (\S+) (\S+) ", l)
        if m and m.group(1) in POTS: out[m.group(1)] = (m.group(2).lower(), m.group(3).lower())
    return out

def op_audit(quick):
    res = []
    for (cn, co), k in itertools.product(CTX[:2] if quick else CTX, KNOBS):
        if k in co: continue
        for kv in ((0, 10) if quick else (0, 0.2, 2.5, 5, 7.5, 10)):
            kn = dict(BASE, **co); kn[k] = kv; tag = re.sub(r"\W+", "_", f"{cn}_{k}_{kv}")
            n, f = netl(kn, tag); v0 = op_nodes(n, f, tag + "_0"); pn = pot_nodes(n)
            row = dict(ctx=cn, knob=k, k=kv)
            for T, bound in (("25C", False), ("bound", True)):
                v1 = v0
                for _ in range(2):   # the leaks from the leaked operating point: the caps the first pass charges leak too
                    src, tab = leaks(n, v1, bound); v1 = op_nodes(with_leaks(n, src), f, tag + "_" + T)
                row[T] = dict(leaks=tab, out_mV=1e3 * (v1.get("out", 0) - v0.get("out", 0)),
                              across={p: 1e3 * abs((v1.get(a, 0) - v1.get(b, 0)) - (v0.get(a, 0) - v0.get(b, 0))) for p, (a, b) in pn.items()})
            res.append(row); print(f"{cn}, {k} {kv:g}: " + " ".join(f"{p} {row['bound']['across'][p]:.3g}" for p in pn), flush=True)
    return res

def elems(n):
    out = {}
    for l in n.splitlines():
        m = re.match(r"^(R\S+) (\S+) (\S+) (\S+)\s*$", l)
        if m: out[m.group(1)] = (m.group(2), m.group(3), num(m.group(4)), l)
    return out
def move(kn0, knob, k0, k1, tm, tag, leak):
    """the move k0 -> k1 in tm s from 50 ms: every resistor the knob changes on a PWL (other elements stay at the start); with the
    leaks of the start's operating point at the bound, or without"""
    n0, f = netl(dict(kn0, **{knob: k0}), tag)
    ks = np.linspace(k0, k1, 21); es = [elems(netl(dict(kn0, **{knob: k}), tag + "_s")[0]) for k in ks]
    e0 = es[0]; var = [nm for nm in e0 if all(nm in e for e in es) and any(e[nm][2] != e0[nm][2] for e in es) and e0[nm][2] is not None]
    n = n0; ts = np.concatenate([[0, 0.05], 0.05 + tm * np.linspace(0, 1, 21)[1:], [0.05 + tm + 0.45]])
    for nm in var:
        vals = [e0[nm][2], e0[nm][2]] + [e[nm][2] for e in es[1:]] + [es[-1][nm][2]]
        a, b = e0[nm][0], e0[nm][1]; pwl = " ".join(f"{t:.9g} {max(r, 1e-3):.9g}" for t, r in zip(ts, vals))
        n = n.replace(e0[nm][3] + "\n", f"B{nm} {a} {b} I=(V({a})-V({b}))/V(r{nm.lower()})\nV{nm}C r{nm.lower()} 0 PWL({pwl})\n", 1)
    if leak: n = with_leaks(n, leaks(n0, op_nodes(n0, f, tag + "_op"))[0])
    tend = ts[-1]; n = re.sub(r"\.tran [^\n]*", f".tran 10u {tend} 0 10u", n); n = re.sub(r"wrdata \S+ [^\n]*", f"wrdata {f}.dat v(out)", n)
    c = os.path.join(W, tag + ("_lk" if leak else "_0") + ".cir"); open(c, "w").write(n)
    if os.path.exists(f + ".dat"): os.remove(f + ".dat")
    ngrun.run(c)
    d = np.loadtxt(f + ".dat"); return d[:, 0], d[:, 1], var
def tran_audit(quick):
    out = []
    for cn, co in (("defaults", {}), ("hot", dict(drive=9.47, master=9.5))):
        for knob in KNOBS:
            if knob in co: continue
            lo = 0.5 if knob == "drive" else 0
            for k0, k1, tm in ((lo, 10, 0.3), (10, lo, 0.3), (lo, 2.5, 0.05))[:1 if quick else 3]:
                kn0 = dict(BASE, **co); tag = re.sub(r"\W+", "_", f"t_{cn}_{knob}_{k0}_{k1}_{tm}")
                t0, o0, var = move(kn0, knob, k0, k1, tm, tag, False); t1, o1, _ = move(kn0, knob, k0, k1, tm, tag, True)
                o1 = np.interp(t0, t1, o1); p = 1e3 * float(np.max(np.abs((o1 - o1[0]) - (o0 - o0[0]))))
                out.append(dict(ctx=cn, knob=knob, k0=k0, k1=k1, tm=tm, pulse_mV=p, moved=var))
                print(f"{cn:8s} {knob:8s} {k0:g} -> {k1:g} in {1e3 * tm:g} ms: speaker pulse from the leaks (bound) {p:8.3f} mV  [{' '.join(var)}]", flush=True)
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tran", action="store_true"); ap.add_argument("--quick", action="store_true"); ap.add_argument("--json")
    a = ap.parse_args()
    if a.tran:
        out = tran_audit(a.quick); worst = max(out, key=lambda r: r["pulse_mV"])
        print(f"\nworst pulse: {worst['pulse_mV']:.3f} mV ({worst['ctx']}, {worst['knob']} {worst['k0']:g} -> {worst['k1']:g} in {1e3 * worst['tm']:g} ms)")
        ok = worst["pulse_mV"] < 10.0
    else:
        out = op_audit(a.quick); worst = {}; w25 = {}; lk = {}
        for r in out:
            for p, v in r["bound"]["across"].items():
                if v > worst.get(p, (-1,))[0]: worst[p] = (v, f"{r['ctx']}, {r['knob']} {r['k']:g}")
            for p, v in r["25C"]["across"].items(): w25[p] = max(w25.get(p, 0), v)
            for t in r["bound"]["leaks"]:
                if abs(t["nA"]) > abs(lk.get(t["cap"], {}).get("nA", 0)): lk[t["cap"]] = t
        print(f"\nthe DC across each pot element at the bound, worst (mV; limit {LIMIT_MV:g}) | at the 25 C minima")
        for p, (v, wh) in sorted(worst.items(), key=lambda t: -t[1][0]): print(f"  {'FAIL' if v > LIMIT_MV else 'PASS'}  {p:5s} {v:8.3f}  ({wh})  | {w25[p]:.4f}")
        print("the leaks at the bound (nA, the DC across): " + ", ".join(f"{c} {t['nA']:.4g} ({t['dielectric']}, {t['v']:.2f} V)" for c, t in sorted(lk.items(), key=lambda kv: -abs(kv[1]["nA"]))))
        ok = all(v <= LIMIT_MV for v, _ in worst.values())
    if a.json: json.dump(out, open(a.json, "w"), indent=0)
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
