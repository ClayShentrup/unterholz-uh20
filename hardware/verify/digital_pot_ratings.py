"""digital_pot_ratings.py [--shelf-rails=lo,hi]: the worst-case terminal voltage and current at every digital pot in rhythm.py's netlist,
and the DC across every capacitor, over a knob grid.

For each setting ngspice solves the operating point and the small-signal response (20 Hz - 20 kHz, 6 points a decade). Each pot's
network is driven by one rail-limited node: the stack, the Volume pot, the bass trim and its replica by the node feeding the stack
(the blend summer with Drive in, Clip's return otherwise; 0.02..17.98 V), the Q2 -> Q3 pad by Q2's drain (0..18 V), the bass and
Presence shelves and Master by Q3's follower (0.02..17.98 V), the Drive pot by the limiter's makeup amp (0.02..17.98 V), Presence
gang A by the LM3886 (+/-27.2 V). A terminal's worst case is its DC plus |H(terminal) / H(driver)| times the driver's largest
deviation from its own rest (rest to the farther rail), the largest over frequency; a current's likewise. The shelves' nodes are also
held within their op-amps' output range (default -14.9..17.9 V: an OPA2197 on +18 / -15 V; DESIGN's OPA2134 on +/-15 V would be
-13.5,13.5). This is a linear bound: the real circuit clips, so it is pessimistic where the driver path has gain at the frequency of
the largest swing. The grid: Drive 0/5/10 x Presence 0/2.5/5/7.5/10 x Clip 0/5/10 x Sag 0/5 x HELL x TIEF at the defaults, and
Drive x Presence x Volume 0.5/5/10 x Master 0.5/7.8/10 x Treble 0/10 x Bass 0/5.1/10 x Middle 0/10 at Clip 0, Sag 0, switches off.
Run under nice: about 2300 ngspice runs, two minutes."""
import sys, os, re, itertools, tempfile, subprocess, shutil, numpy as np
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "spice")); import rhythm
BASE = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=0, sag=0)
RAIL18 = (0.02, 17.98)
SHELF = {"b3b", "b3s", "nbf", "bsn", "nbg", "pvg", "pbx", "pw", "pwc", "pvi"}   # (2026-12-13) Presence gang B's nodes: the treble stage and its inverter
POTS = ["RV1", "RV2", "RBT", "RBTD", "R3B", "RPW1", "RPW2", "RM1", "RM2", "RP1", "RP2", "RPR"]   # (2026-12-13) HÖHEN, MITTEN, TIEFEN (RT1 / RT2, RM, RB, RTBB / RTBC) are plain modules, not here; PRÄSENZ's modules (RPW1 / RPW2, RPR) kept for their ratings; (2026-12-14) LAUT's and SUMME's level modules (RV1 / RV2, RM1 / RM2) likewise
def driver_for(name, kn):
    if name in ("RV1", "RV2", "RBT", "RBTD"): return ("bdx" if kn["drive"] >= rhythm.drive_taper(0.05) else "b1c"), RAIL18
    if name == "R3B": return "d2", (0.0, 18.0)
    if name in ("RPW1", "RPW2", "RM1", "RM2"): return "b3", RAIL18
    if name in ("RP1", "RP2"): return "lm", RAIL18
    if name == "RPR": return "out", (-26.5808, 26.4819)   # (fid05) the LM3886's rails at rest (rhythm.py; until fid05 +/-27.155)
def parse_raw(path):
    txt = open(path).read().split("\n"); i = 0
    while i < len(txt):
        if txt[i].startswith("No. Variables:"): nv = int(txt[i].split(":")[1])
        if txt[i].startswith("No. Points:"): npnt = int(txt[i].split(":")[1])
        if txt[i].startswith("Flags:"): cplx = "complex" in txt[i]
        if txt[i].startswith("Variables:"):
            names = [txt[i + 1 + k].split()[1].lower() for k in range(nv)]; i += 2 + nv
            toks = " ".join(txt[i:]).split(); p = 0; data = np.zeros((npnt, nv), complex)
            for pt in range(npnt):
                p += 1
                for k in range(nv):
                    t = toks[p]; p += 1
                    data[pt, k] = complex(*map(float, t.split(","))) if cplx else float(t)
            return dict(zip(names, data.T))
        i += 1
def run(kn):
    net = rhythm.netlist(0.1, kn, os.devnull)
    net = re.sub(r"^VIN in 0 .*$", "VIN in 0 DC 0 AC 1", net, flags=re.M); net = net[:net.index(".tran")]
    d = tempfile.mkdtemp()
    try:
        open(f"{d}/n.cir", "w").write(net + f".control\nset filetype=ascii\nop\nwrite {d}/op.raw all\nac dec 6 20 20k\nwrite {d}/ac.raw all\n.endc\n.end\n")
        ngrun.run(f"{d}/n.cir")
        return {k: v[0].real for k, v in parse_raw(f"{d}/op.raw").items()}, parse_raw(f"{d}/ac.raw"), net
    finally: shutil.rmtree(d)
def elements(net):
    el = {}
    for line in net.splitlines():
        t = line.split()
        if t and t[0][0] in "RC" and len(t) >= 4:
            m = re.match(r"^([-+0-9.eE]+)(Meg|k|m|u|n|p|G)?$", t[3])
            el[t[0]] = (t[1].lower(), t[2].lower(), float(m.group(1)) * {"Meg": 1e6, "G": 1e9, "k": 1e3, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, None: 1}[m.group(2)])
    return el
def grid():
    for d, p, c, s, br, sh in itertools.product((0, 5, 10), (0, 2.5, 5, 7.5, 10), (0, 5, 10), (0, 5), (0, 1), (0, 1)):
        yield dict(BASE, drive=d, presence=p, jubilee=c, sag=s, bright=br, shift=sh)
    for d, p, vol, ma, tr, ba, mi in itertools.product((0, 5, 10), (0, 2.5, 5, 7.5, 10), (0.5, 5, 10), (0.5, 7.8, 10), (0, 10), (0, 5.1, 10), (0, 10)):
        yield dict(BASE, drive=d, presence=p, volume=vol, master=ma, treble=tr, bass=ba, middle=mi)
if __name__ == "__main__":
    rails = (-14.9, 17.9)
    for a in sys.argv[1:]:
        if a.startswith("--shelf-rails="): rails = tuple(float(x) for x in a.split("=")[1].split(","))
    worst, capw, n = {}, {}, 0
    for kn in grid():
        n += 1; op, ac, net = run(kn); el = elements(net)
        V = lambda x: (0.0, np.zeros(len(ac["frequency"]), complex)) if x == "0" else (op[f"v({x})"], ac[f"v({x})"])
        for nm in POTS:
            if nm not in el: continue
            a, b, R = el[nm]; drv, (lo, hi) = driver_for(nm, kn)
            vd0, hd = V(drv); dev = max(vd0 - lo, hi - vd0); va0, ha = V(a); vb0, hb = V(b)
            ga, gb = np.abs(ha / hd).max(), np.abs(hb / hd).max()
            def span(node, v0, g):
                l, u = v0 - g * dev, v0 + g * dev
                return (max(l, rails[0]), min(u, rails[1])) if node in SHELF else (l, u)
            (la, ua), (lb, ub) = span(a, va0, ga), span(b, vb0, gb)
            i = abs(va0 - vb0) / R + np.abs((ha - hb) / hd).max() / R * dev
            w = worst.setdefault(nm, dict(vmax=-1e9, vmin=1e9, imax=0, rmin=1e18, rmax=0))
            w["vmax"] = max(w["vmax"], ua, ub); w["vmin"] = min(w["vmin"], la, lb)
            if i > w["imax"]: w["imax"], w["r_imax"] = i, R
            w["rmin"] = min(w["rmin"], R); w["rmax"] = max(w["rmax"], R)
        for nm, (a, b, C) in el.items():
            if nm[0] == "C":
                dc = V(a)[0] - V(b)[0]; c = capw.setdefault(nm, [0.0, 0.0]); c[0] = min(c[0], dc); c[1] = max(c[1], dc)
    print(f"{n} settings; shelf op-amp rails {rails}")
    print("| element | R range | terminal V (worst) | current (worst) |\n|---|---|---|---|")
    for nm in POTS:
        w = worst[nm]; print(f"| {nm} | {w['rmin']:.4g}..{w['rmax']:.4g} ohm | {w['vmin']:.2f} .. {w['vmax']:.2f} V | {1e3 * w['imax']:.3f} mA (at {w['r_imax']:.4g} ohm) |")
    print("\ncapacitors, DC across (min..max over the grid):")
    for nm, (l, u) in sorted(capw.items()): print(f"  {nm:6s} {l:+.2f} .. {u:+.2f} V")
