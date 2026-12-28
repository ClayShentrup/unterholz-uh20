"""hiss.py OUT.json [tree=DIR] [sets=NAME,...] [base=KNOB=V,...] [panels=FILE.json] [pickup=1]   the amp's hiss, ngspice .noise at the speaker, typical parts, per setting:
A-weighted 20 Hz-20 kHz, 1-10 kHz, every third octave 25 Hz-20 kHz, the gain at each centre (so two amps compare at matched sound) and the largest sources.
hiss.py compare NEW.json REF.json [limit=0.5] [bands=all|audible]             NEW against REF per setting both hold, at equal 1 kHz level: the worst third octave,
100 Hz-16 kHz; bands=audible for the released v0.4.1 (the rule: within 0.5 dB of it at every audible band): from 10 dB under the hearing threshold up, through the
Eminence Legend V128 at 1 m; the other bands are printed with their figures. hiss.py selftest REF.json plants a rise in an audible and an inaudible band.

Every noise source is counted (hiss_noise.py: the op-amps' voltage and current noise with 1/f, the regulators and their filters, the pair's tail, the diodes; its
audit lists each behavioral or ideal element and stops the run if one in the signal path is uncounted). The J201's flicker is the sheet's (70233 Rev. G, p. 5), not
the card's. A setting that the tree's version does not know stops the run (--plant shows it). panels= {name: {knob: value}} replaces the sets (old sessions, each amp at its own settings). The input is shorted; pickup=1 puts the shared pickup fixture there instead.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, json, numpy as np
import scratch
import importlib.util as _ilu

HERE = os.path.dirname(os.path.abspath(__file__))
# what is audible (the written rule, DESIGN "The rules the rows are judged by": from 10 dB under the hearing threshold up): the louder of the two amps' hiss in a third octave, at the
# speaker and at equal level, through the Eminence Legend V128 (100.9 dB average at 2.83 V / 1 m; its curve read off the sheet's graph at these centres, +/-1 dB), heard at 1 m on axis
# in a silent room, against ISO 389-7:2005's free-field threshold (tools/perceptual.py). The amp's own idle hiss: no other loudness is assumed
V128 = np.array([75, 77.5, 80.5, 84, 88, 93, 96.5, 98, 98.7, 97.5, 98.3, 98.2, 99, 99, 99.2, 101, 102, 98.5, 103, 107.5, 106, 106, 101, 93, 86, 82.5, 76.5, 77.5, 79, 72]); UNDER = 10.0
def compare(a, b, lim, audible):
    """NEW against REF: the FAILs. audible: only bands from UNDER dB below the threshold up are judged, the others over the limit are printed; else every band from 100 Hz to 16 kHz"""
    sys.path.insert(0, os.path.join(HERE, "../../tools")); import perceptual; fails = 0
    for k in [k for k in a if k in b]:
        fc = np.array(a[k]["fc"]); q = (fc >= 99) & (fc <= 16500); g = 20 * np.log10(a[k]["g1k"] / b[k]["g1k"]) if min(a[k]["g1k"], b[k]["g1k"]) > 1e-3 else 0.0; y, z = np.array(a[k]["bands"]) - g, np.array(b[k]["bands"]); x = y - z
        if audible: over = np.maximum(y, z) + V128 - 20 * np.log10(2.83) - perceptual.tq_iso389_7(fc); q = over >= -UNDER
        j = int(np.argmax(np.where(q, x, -99))); ok = x[j] <= lim; fails += not ok
        print(f"  {'PASS' if ok else 'FAIL'}  {k:24s} {a[k]['aw']:7.2f} / {b[k]['aw']:7.2f} dBV(A), level {g:+.2f} dB; at equal level the worst third octave {x[j]:+.2f} dB at {fc[j]:.0f} Hz" + (f" of {fc[q][0]:.0f} to {fc[q][-1]:.0f} Hz, {over[j]:+.0f} dB re the threshold" if audible else ""))
        out = [f"{fc[i]:.0f} Hz {x[i]:+.2f} ({over[i]:+.0f})" + (" OVER" if x[i] > lim else "") for i in range(len(fc)) if audible and not q[i]]
        if out: print(f"          inaudible, not judged (dB re the threshold in brackets): {', '.join(out)}")
    for k in sorted(set(a) ^ set(b)): fails += 1; print(f"  FAIL  {k}: only one of the two amps has this setting")
    return fails
if sys.argv[1] == "compare":
    a, b = (json.load(open(p)) for p in sys.argv[2:4]); O = dict(t.split("=", 1) for t in sys.argv[4:]); lim = float(O.pop("limit", 0.5)); aud = {"audible": True, "all": False}[O.pop("bands", "all")]; assert not O, f"unknown option {O}"
    print(f"hiss: a third octave may rise {lim:g} dB; judged: " + (f"bands from {UNDER:g} dB under the hearing threshold up (Eminence Legend V128's curve, the amp's idle hiss, 1 m, a silent room)" if aud else "every band from 100 Hz to 16 kHz"))
    fails = compare(a, b, lim, aud); print(f"hiss: {fails} FAIL"); sys.exit(1 if fails else 0)
if sys.argv[1] == "selftest":   # hiss.py selftest REF.json: a rise of 0.6 dB planted in one band of REF against itself: at 2 kHz it must FAIL, at 100 Hz it must be printed as not judged, and with every band judged both must FAIL
    b = json.load(open(sys.argv[2])); k = list(b)[0]; bad = 0
    for f, aud, want in ((2000, True, 1), (100, True, 0), (100, False, 1), (2000, False, 1)):
        a = json.loads(json.dumps({k: b[k]})); i = int(np.argmin(np.abs(np.log(np.array(a[k]["fc"]) / f)))); a[k]["bands"][i] += 0.6; got = compare(a, {k: b[k]}, 0.5, aud); bad += got != want
        print(f"  {'PASS' if got == want else 'FAIL'}  self-test: +0.6 dB planted at {f} Hz, {'audible bands' if aud else 'every band'}: {got} FAIL, {want} due")
    print(f"hiss selftest: {bad} FAIL"); sys.exit(1 if bad else 0)
OUTJ = os.path.abspath(sys.argv[1]); A = dict(t.split("=", 1) for t in sys.argv[2:] if not t.startswith("--")); ROOT = os.path.abspath(os.path.expanduser(A.get("tree", os.path.join(HERE, "../.."))))
_ngs = _ilu.spec_from_file_location("ngrun", os.path.join(HERE, "../spice/ngrun.py")); NG = _ilu.module_from_spec(_ngs); _ngs.loader.exec_module(NG); LMEN = 16.9e-9
KB = 1.380649e-23 * 300.15
sys.path.insert(0, os.path.join(ROOT, "hardware", "spice")); import rhythm
SPEC = json.load(open(os.path.join(ROOT, "tests/sanity/uh20.json"))); BASE = {("jubilee" if k == "clip" else k): v for k, v in SPEC["base"].items()}
if "jubilee" in open(rhythm.__file__).read() and "jubilee" not in BASE: BASE["jubilee"] = SPEC.get("base", {}).get("jubilee", 5)
BASE.update({k: float(v) for k, v in (t.split("=") for t in A.get("base", "").split(",") if t)})   # the released default panel where the spec's base is another one (v0.4.1: Treble 3, Presence 5)
def aw(f):
    f2 = f * f; r = 12194.0 ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194.0 ** 2)); return r / 0.79434
EN = {10e6: ("OPA2197", lambda f: 5.5e-9 + 0 * f), 11e6: ("OPA140", lambda f: 5.1e-9 + 0 * f), 2.5e6: ("OPA454", lambda f: 35e-9 * np.sqrt(1 + 725 / f))}
def inject(t):
    out, cur, srcs = [], None, {}
    for l in t.splitlines():
        m = re.match(r"^\* (\w+): op-amp macro, GBW ([0-9.]+) MHz", l)
        if m: cur = (m.group(1), float(m.group(2)) * 1e6)
        mi = re.match(r"^B(\w+)I 0 x\1 I=.*\*\(V\(([^)]+)\)-\(", l)
        if mi and cur and mi.group(1) == cur[0]:
            nm = mi.group(1); e = (lambda f: LMEN + 0 * f) if nm == "OUT" else (EN[cur[1]][1] if cur[1] in EN else None)
            if e is not None:
                p = mi.group(2); q = f"enz{nm.lower()}"; e1k = float(e(np.array([1e3]))[0])
                # additive: the macro's input stage is I = a tanh(b Vdiff), so e at its + input is a current a b e into its integrator at the
                # operating point (closed loop, Vdiff ~ 0); RENZ's open-circuit thermal voltage is e
                mg = re.search(r"I=([0-9.eE+-]+)\*tanh\(([0-9.eE+-]+)\*\(", l); gm = float(mg.group(1)) * float(mg.group(2))
                out.append(f"RENZ{nm} {q} 0 {e1k * e1k / (4 * KB):.6g}\nGENZ{nm} 0 x{nm} {q} 0 {gm:.9g}")
                srcs[f"renz{nm.lower()}"] = e
        mo = re.match(r"^BOUT out 0 V=max\(min\(([0-9.e+-]+)\*V\(pin\)", l)   # v0.4.1's ideal LM3886
        if mo:
            out.append(f"RENZOUT pin enzout {LMEN * LMEN / (4 * KB):.6g}"); l = l.replace("V(pin)", "V(enzout)"); srcs["renzout"] = lambda f: LMEN + 0 * f
        out.append(l)
    t = "\n".join(out) + "\n"
    HN = {}; exec(open(os.path.join(HERE, "hiss_noise.py")).read(), HN)   # every ideal element's noise in, and the guard
    t, srcs, _ = HN["add"](t, srcs, pga_hi=False, mk=(10e3, 0.5)); HN["guard"](HN["audit"](t, srcs))
    return t, srcs
def parse_raw(fn, want):
    t = open(fn).read(); res = {}
    for b in t.split("Plotname:"):
        if "No. Variables" not in b: continue
        if want not in b.split("\n")[0]: continue
        nv = int(re.search(r"No\. Variables:\s*(\d+)", b).group(1)); npnt = int(re.search(r"No\. Points:\s*(\d+)", b).group(1))
        vs = re.search(r"Variables:\n(.*?)\nValues:\n", b, re.S).group(1).strip().split("\n"); names = [v.split()[1] for v in vs]
        vals = re.search(r"Values:\n(.*)", b, re.S).group(1).split(); nums = []; i = 0
        while len(nums) < npnt * nv:
            tok = vals[i]; i += 1
            if len(nums) % nv == 0: tok = vals[i]; i += 1
            nums.append(float(tok.split(",")[0]))
        return names, np.array(nums).reshape(npnt, nv)
# (2026-12-23) the J201 card's flicker (KF 60.54e-18, AF 0.5) is about 4x the sheet's at 1 kHz: each J201's flicker share is taken out and
# the sheet's excess over its 100 kHz floor (Vishay J/SST201 70233 Rev. G, p. 5, the 100 uA curve) put at the same gate, by the device's own gm and Id
_JF = np.array([10, 30, 100, 300, 1e3, 3e3, 1e4, 3e4, 1e5]); _JE = np.array([17.3, 14.6, 12.0, 9.9, 8.0, 6.3, 5.1, 4.4, 4.25]) * 1e-9; KFJ, AFJ = 60.54e-18, .5
def j_excess(f): return np.maximum(np.interp(np.log(f), np.log(_JF), _JE) ** 2 - _JE[-1] ** 2, 0)
def jdev(n): return [f"j.{m.group(1).lower()}.j1" for m in re.finditer(r"^(X\w+) \S+ \S+ \S+ J201MX\b", n, re.M)] + [m.group(1).lower() for m in re.finditer(r"^(J\w+) \S+ \S+ \S+ J201\w*", n, re.M)]
def JP(n): return " ".join(f"@{j}[gm] @{j}[id]" for j in jdev(n))
W = scratch.folder(prefix="hiss_")
res = {}
SETS = [("defaults", {}), ("Master 0", dict(master=0)), ("Master 1", dict(master=1)), ("Master 2", dict(master=2)), ("Master 3", dict(master=3)), ("Volume 0", dict(volume=0)),
        ("Clip 5", dict(jubilee=5)), ("Clip 10", dict(jubilee=10)), ("Drive 5", dict(drive=5)), ("Presence 0", dict(presence=0)), ("Presence 10", dict(presence=10)),
        ("Master 0 Presence 10", dict(master=0, presence=10)), ("Volume 0 Presence 10", dict(volume=0, presence=10)), ("Drive 5 Presence 10", dict(drive=5, presence=10))]
if A.get("panels"): SETS = list(json.load(open(os.path.expanduser(A["panels"]))).items())
if A.get("sets"): SETS = [t for t in SETS if t[0] in A["sets"].split(",")]
# (2026-12-24) a setting the tree's version doesn't know would be left out in silence and the wrong panels compared: every knob must be in that version's own
# list, and one that stands away from its base must move that version's netlist. --plant puts in a knob no version has: the run must stop
def known(tree_knobs, name, o):
    bad = [k for k in o if {"jubilee": "clip"}.get(k, k) not in tree_knobs]
    if bad: raise SystemExit(f"hiss: STOP, {ROOT.split(os.sep)[-1]} does not know {', '.join(bad)} (set '{name}'); it has {', '.join(sorted(tree_knobs))}")
    strip = lambda kn: re.sub(r"^wrdata .*$|" + re.escape(W), "", rhythm.netlist(0.1, kn, os.path.join(W, "known.txt")), flags=re.M); full = dict(BASE, **o)
    dead = [k for k in o if o[k] != BASE.get(k, 0) and strip(dict(full, **{k: BASE.get(k, 0)})) == strip(full)]
    if dead: raise SystemExit(f"hiss: STOP, {ROOT.split(os.sep)[-1]}'s netlist does not follow {', '.join(dead)} (set '{name}')")
_K = {k if isinstance(k, str) else k.get("name") for k in SPEC["knobs"]}
if "--plant" in sys.argv: SETS = [("planted", dict(growl=5))]
for _n, _o in SETS: known(_K, _n, _o)
FC = 1000 * 2 ** (np.arange(-16, 14) / 3)   # third-octave centres 25 Hz .. 20 kHz
for name, o in SETS:
    kn = dict(BASE, **o); f = os.path.join(W, re.sub(r"\W+", "_", name))
    n = rhythm.netlist(0.1, kn, f + ".txt")
    n = re.sub(r"^VIN in 0 .*$", "VIN in 0 DC 0 AC 1", n, count=1, flags=re.M)
    if A.get("pickup") == "1":
        _HNP = {}; exec(open(os.path.join(HERE, "hiss_noise.py")).read(), _HNP); n = _HNP["pickup"](n, NG)
    n, srcs = inject(n)
    if not re.search(r"^\.tran .*$", n, flags=re.M): raise SystemExit("no .tran line")
    n = re.sub(r"^\.tran .*$", ".noise v(out) VIN dec 60 20 23000 1", n, flags=re.M)
    n = re.sub(r"\nrun\n.*?\n\.endc", f"\nrun\nset filetype=ascii\nsetplot noise1\nwrite {f}.raw\nop\nprint {JP(n)}\n.endc", n, flags=re.S)
    NG.register_measurement("hiss_noise", sorted({ln.split()[0] for ln in n.splitlines() if re.match(r"^(RENZ|GENZ|EZ)\w+ ", ln)}))   # (2026-12-17) measurement, not design
    open(f + ".cir", "w").write(n); r = NG.run(f + ".cir", nice=10)
    if not os.path.exists(f + ".raw"): print(r.stdout[-2000:], r.stderr[-2000:]); raise SystemExit("ngspice failed")
    names, d = parse_raw(f + ".raw", "Noise Spectral"); names = [v[2:-1] if v.startswith("v(") else v for v in names]
    fr = d[:, 0]; on = d[:, names.index("onoise_spectrum")] ** 2; inn = d[:, names.index("inoise_spectrum")] ** 2; gain = np.sqrt(on / inn)
    # the shaped en sources: their flat-1 kHz contribution rescaled to en(f)^2
    contrib = {}
    for s_, e in srcs.items():
        k = f"onoise_{s_}"
        if k in names:
            c = d[:, names.index(k)] ** 2; e1k = float(e(np.array([1e3]))[0]); cs = c * (e(fr) / e1k) ** 2; on = on - c + cs; contrib[s_] = cs
    for j in jdev(n):
        k = f"onoise_{j}_1overf"; assert k in names, (k, [x for x in names if j in x])
        gm, i_ = (abs(float(re.search(rf"@{re.escape(j)}\[{q}\]\s*=\s*(\S+)", r.stdout).group(1))) for q in ("gm", "id")); c = d[:, names.index(k)] ** 2
        cs = c / (KFJ * i_ ** AFJ / fr / gm ** 2) * j_excess(fr); on = on - c + cs; contrib[j] = d[:, names.index(f"onoise_{j}")] ** 2 - c + cs
    WT = aw(fr) ** 2; band = (fr >= 1e3) & (fr <= 10e3); g1k = float(np.interp(1e3, fr, gain))
    tot = 10 * np.log10(np.trapezoid(on * WT, fr)); b110 = 10 * np.log10(np.trapezoid(on[band], fr[band]))
    parts = {}
    for j, nm in enumerate(names):
        if not nm.startswith("onoise_") or nm in ("onoise_spectrum", "onoise_total") or nm.startswith("onoise_total"): continue
        dev = nm[7:]
        if any(dev != o2 and dev.startswith(o2 + "_") for o2 in [x[7:] for x in names if x.startswith("onoise_")]): continue
        c = contrib.get(dev, d[:, j] ** 2); parts[dev] = np.trapezoid(c * WT, fr)
    top = sorted(parts.items(), key=lambda t: -t[1])[:14]
    bands = []
    for fc in FC:
        k = (fr >= fc * 2 ** (-1 / 6)) & (fr < fc * 2 ** (1 / 6)); bands.append(float(10 * np.log10(np.trapezoid(on[k], fr[k]))))
    res[name] = dict(aw=tot, b110=b110, g1k=g1k, parts={k: 10 * np.log10(v) for k, v in parts.items() if v > 0}, top=[(k, 10 * np.log10(v)) for k, v in top], fc=FC.tolist(), bands=bands, gb=[float(20 * np.log10(np.interp(np.log(f_), np.log(fr), gain))) for f_ in FC])
    print(f"{name:9s}: {tot:7.2f} dBV(A), 1-10 kHz {b110:7.2f} dBV; gain at 1 kHz {20 * np.log10(g1k):+.3f} dB | top: " + ", ".join(f"{k} {v:.1f}" for k, v in res[name]["top"]), flush=True)
json.dump(res, open(OUTJ, "w"), indent=1)
