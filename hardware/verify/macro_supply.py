"""macro_supply.py: the amp family's supply-pin selftest for every op-amp / comparator / power-chip macro a power deck uses
(UH-20, 2026-12-17; the ruling after Hanwell's finding; Hanwell's four gaps closed the same day).

A correct macro:
  (a) draws nothing from a dead rail (0 / 0 V) or from rails crossed by 1 V;
  (b) never puts its output beyond the actual rails (dead, half the sheet's minimum supply, crossed, nominal);
  (c) never lets its positive supply pin sink or its negative supply pin source, in any state;
  (d) draws the sheet's quiescent current at nominal (between the table's typical and maximum), and follows the sheet's
      quiescent-current-against-supply curve (iq_vs_supply.txt, read by eye from each sheet's figure): each point passes if the
      model meets the sheet's value within 8 % of nominal in current, OR meets it at a supply voltage within the reading's stated
      error of the tabulated voltage (one rule for every point of every curve; the ruling 2026-12-17, after a 0.1 V
      difference in reading the LM3886's near-vertical step became 7 mA). Each curve states its reading error in volts on an
      "XERR <part> <V>" line of the table (in the curve's own x quantity); a point may override it with a trailing "xerr=<V>". A
      curve with no stated error fails.
  (e) (with --ref OLD) is unchanged powered: at nominal supply a follower (at 0, +5 and -5 V in) and both driven-hard limits
      (open loop, +/-0.2 V in, 10k load) agree with the old macro within 2 mV.

Parts are entries in SHEETS (sheet figures) and INST (how to instance the part). An INST entry names either a subcircuit
("X1 {p} {n} {o} {vp} {vn} OPA197X") or a parameter set applied to a generic card ("X1 {p} {n} {o} {vp} {vn} OPAMP gbw=8e6 ...
iq=3.6m"): any instance line with the placeholders {p} {n} {o} {vp} {vn} works. Kinds: "opamp" (inp inn out vcc vee), "oc" (an
open-collector comparator: its output gets a 10k pull-up to the + rail), "supply" (a two-pin quiescent element: checks (a), (c), (d)).
An amp adds or overrides instances with --inst FILE (JSON: part -> [kind, instance line]) and its own libraries with --lib (repeat).

(fix 5, 2026-12-17, Rickhouse's run) in the dead and crossed states the inputs are driven through 10M, so the input steering
diodes' current (the source's, as in a real part) is not counted as the macro's own supply draw; and with the rails crossed, a
current that restores the rails (the input steering diodes conducting from the - pin through an input to the + pin, as a real part's
diodes do with its supply reversed) is reported on its own line; only a draw that would deepen the crossing is bounded (1 uA).

(f) (2026-12-17, after Hanwell's diff of Rickhouse's first corrected macro) the output is funded from the rails only: a follower
into 1k, its input held, with a rail dead or partly up; load current = what the supply pins and the input deliver, none from ground.

Usage:  macro_supply.py --lib LIB [--lib LIB2] [--inst inst.json] [--parts A,B] [--ref OLDLIB] [--table iq_vs_supply.txt]
        macro_supply.py --selftest      (proves the checker fails a fixed-current macro and passes a gated one)
        macro_supply.py                 (UH-20's own macros: its two op-amp libraries and supply.py's comparator, Sag servo op-amp and LM3886 draw)
Exit 1 on any FAIL. Every ngspice run is one .op (well under a minute for the whole family at nice 10)."""
import json, os, re, subprocess, sys, tempfile
import scratch
NG = os.environ.get("NGSPICE", "/opt/homebrew/bin/ngspice")
HERE = os.path.dirname(os.path.abspath(__file__))
# part -> (sheet minimum total supply V, nominal (vcc, vee), IQ typ, IQ max (A, per instance), curve key, curve scale, source)
#   curve scale: what one instance draws as a fraction of the curve's quantity (LM393B's curve is both comparators: 0.5 per half;
#   LM3886: the table's 50 mA typical at +/-28 V over the figure's 45 there)
SHEETS = {
    "OPA2134":  (5.0, (15, -15), 4e-3, 5e-3, None, 1, "TI SBOS058B: +/-2.5..18 V; IQ 4 typ / 5 max per amp (no IQ-vs-supply figure)"),
    "OPA197":   (4.5, (15, -15), 1e-3, 1.5e-3, "OPA197", 1, "TI SBOS737C: +/-2.25..18 V; IQ 1 typ, 1.3 max 25 C, 1.5 max -40..125 C"),
    "OPA2140":  (4.5, (15, -15), 1.8e-3, 2e-3, "OPA2140", 1, "TI SBOS498F: +/-2.25..18 V; IQ 1.8 typ / 2.0 max"),
    "OPA1655":  (4.5, (15, -15), 3.9e-3, 4.6e-3, "OPA1655", 1, "TI SBOS901C: +/-2.25..18 V; IQ 3.9 typ / 4.6 max"),
    "OPA1612":  (4.5, (15, -15), 3.6e-3, 4.5e-3, "OPA1612", 1, "TI SBOS450C: +/-2.25..18 V; IQ 3.6 typ / 4.5 max per channel"),
    "OPA1642":  (4.5, (15, -15), 1.8e-3, 2.3e-3, None, 1, "TI SBOS484D: +/-2.25..18 V; IQ 1.8 typ / 2.3 max (its Figure 24 not on disk as a page)"),
    "LT1012":   (2.4, (15, -15), 380e-6, 600e-6, "LT1012", 1, "LT 1012afbs: +/-1.2..20 V; IS 380 typ / 600 max (full range)"),
    "LM393B":   (2.0, (15, -15), 275e-6, 400e-6, "LM393B", 0.5, "TI SLCS005AH: 2..36 V; IQ 550 typ / 800 max both halves (36 V)"),
    "LM3886":   (20.0, (28, -28), 50e-3, 85e-3, "LM3886", 50 / 45, "TI SNAS091C: 20..84 V; IQ 50 typ / 85 max at +/-28 V (Fig. 6 reads 45)"),
    "OPA_SAG":  (4.5, (12, -12), 1e-3, 1.5e-3, "OPA197", 1, "UH-20 supply.py's Sag servo OPA197-class macro; OPA197 sheet"),
}
# part -> (kind, instance line); UH-20's macros by default (opampx.lib, supply.py's LM393BX / OPA, lm3886q.lib)
INST = {
    "OPA2134":  ("opamp", "X1 {p} {n} {o} {vp} {vn} OPA2134"),
    "OPA197":   ("opamp", "X1 {p} {n} {o} {vp} {vn} OPA197X"),
    "OPA2140":  ("opamp", "X1 {p} {n} {o} {vp} {vn} OPA2140X"),
    "OPA1655":  ("opamp", "X1 {p} {n} {o} {vp} {vn} OPA1655X"),
    "LT1012":   ("opamp", "X1 {p} {n} {o} {vp} {vn} LT1012X"),
    "LM393B":   ("oc", "X1 {p} {n} {vp} {vn} {o} LM393BX"),
    "OPA_SAG":  ("opamp", "X1 {p} {n} {vp} {vn} {o} OPA"),
    "LM3886":   ("supply", "X1 {vp} {vn} LM3886Q"),
}
SLACK_V = 1e-3        # output past a rail
DEAD_A = 1e-6         # current from a dead / crossed rail
DIR_A = 1e-9          # wrong-direction pin current
CURVE_TOL = 0.08      # curve shape, as a fraction of nominal
EQ_V = 2e-3           # old vs new, powered
SINGULAR = []         # (2026-12-17, the ruling after the ngrun audit) every run's singular-matrix nodes: any one fails the part

def curves(path):
    c, xerr = {}, {}
    for ln in open(path):
        ln = ln.split("#")[0].split()
        if len(ln) == 3 and ln[0] == "XERR": xerr[ln[1]] = float(ln[2]); continue
        if len(ln) < 7 or ln[6] != "25C": continue
        part, xq, x, iq, unit = ln[0], ln[1], float(ln[2]), float(ln[3]), ln[4]
        iq *= {"mA": 1e-3, "uA": 1e-6, "A": 1.0}[unit]
        own = [float(t[5:]) for t in ln[7:] if t.startswith("xerr=")]
        c.setdefault(part, {"xq": xq, "pts": []})["pts"].append((x, iq, own[0] if own else None))
    for p, v in c.items():
        v["pts"].sort(); v["xerr"] = xerr.get(p)
    return c

def interp(pts, x):
    pts = [p[:2] for p in pts]
    if x <= pts[0][0]: return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1: return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y1
    return pts[-1][1]

def deck(libs, kind, inst, vcc, vee, mode, hiz=False):
    """mode: follow[V] (a follower, in at V), hi / lo (open loop +/-0.2 V into 10k); hiz: the input driven through 10M (dead and
    crossed states: an input held at 0 V forward-biases a real part's steering diodes into crossed rails, as the part would; that
    current is the source's, not the macro's own supply draw, which is what the 1 uA bound is for)"""
    vin = {"hi": 0.2, "lo": -0.2}.get(mode, 0.0) if not mode.startswith("follow") else float(mode[6:] or 0)
    if kind == "supply":
        body = inst.format(vp="vcp", vn="vcn")
    elif kind == "oc":
        body = inst.format(p="inp", n="0", o="out", vp="vcp", vn="vcn") + "\nRPU out vcc 10k\nRL out 0 10k\n"
        vin = 0.2 if mode == "hi" or mode.startswith("follow") else -0.2
    elif mode.startswith("fund"):    # a follower into 1k to ground through an ammeter, in at the given V
        vin = float(mode[4:]); body = inst.format(p="inp", n="out", o="out", vp="vcp", vn="vcn") + "\nVLD out ld DC 0\nRLD ld 0 1k\n"
    elif mode.startswith("follow"):
        body = inst.format(p="inp", n="out", o="out", vp="vcp", vn="vcn")
    else:
        body = inst.format(p="inp", n="0", o="out", vp="vcp", vn="vcn") + "\nRL out 0 10k\n"
    inc = "".join(f".include {l}\n" for l in libs)
    return f"""* macro_supply {mode}
{inc}VCC vcc 0 DC {vcc}
VEE vee 0 DC {vee}
VPP vcc vcp DC 0
VPN vcn vee DC 0
{"VIN inx 0 DC " + str(vin) + chr(10) + "RIN inx inp 10Meg" if hiz else "VIN inp 0 DC " + str(vin)}
{body}
.options gmin=1e-12 itl1=500 itl6=200
.control
op
print i(VPP) i(VPN) {"v(out)" if kind != "supply" else "v(vcp)"}{" i(VLD) i(VIN)" if mode.startswith("fund") else ""}
.endc
.end
"""

def run(libs, kind, inst, vcc, vee, mode, hiz=False):
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as f: f.write(deck(libs, kind, inst, vcc, vee, mode, hiz)); fn = f.name
    try:
        r = subprocess.run(["nice", "-n", "10", NG, "-b", fn], capture_output=True, text=True, timeout=60)
        out = r.stdout
        for m in re.finditer(r"singular matrix:?\s*check nodes?\s+(\S+)|singular matrix", r.stdout + "\n" + r.stderr, re.I):
            SINGULAR.append((f"{mode} {vcc:g}/{vee:g}" + (" hiz" if hiz else ""), (m.group(1) or "(unnamed)").lower()))
    finally: os.unlink(fn)
    v = {}
    for k, pat in (("ip", r"i\(vpp\) = (\S+)"), ("in", r"i\(vpn\) = (\S+)"), ("vo", r"v\((?:out|vcp)\) = (\S+)"),
                   ("ild", r"i\(vld\) = (\S+)"), ("iin", r"i\(vin\) = (\S+)")):
        m = re.search(pat, out, re.I); v[k] = float(m.group(1)) if m else None
    return v      # ip: into the part's + pin; in: out of the part's - pin

def check_part(libs, part, kind, inst, cv, ref=None, out=sys.stdout):
    vmin, nom, iqt, iqm, ckey, cscale, src = SHEETS[part]
    print(f"== {part} [{kind}] {inst.strip()}   ({src})", file=out)
    bad = 0
    del SINGULAR[:]
    def row(name, ok, txt):
        nonlocal bad; bad += not ok; print(f"  {name:26s} {txt}  {'ok' if ok else 'FAIL'}", file=out)
    states = [("dead 0/0", 0.0, 0.0), (f"half min ({vmin / 2:g} V)", vmin / 4, -vmin / 4), ("crossed 1 V", -0.5, 0.5), ("nominal", *nom)]
    for nm, vcc, vee in states:
        hz = nm.startswith(("dead", "crossed"))
        f = run(libs, kind, inst, vcc, vee, "follow", hz)
        if None in (f["ip"], f["in"], f["vo"]): row(nm, False, "no operating point"); continue
        over = 0.0
        if kind != "supply":
            lo_r, hi_r = min(vcc, vee), max(vcc, vee)
            for m in ("hi", "lo"):
                r = run(libs, kind, inst, vcc, vee, m, hz)
                if r["vo"] is None: over = 1e9; continue
                over = max(over, r["vo"] - hi_r, lo_r - r["vo"])
        crossed = nm.startswith("crossed")
        # crossed: a current that would deepen the crossing (drawn into the + pin, out of the - pin: positive here) is the
        # macro's own draw and is bounded; a restoring current (the junctions between the pins conducting, as a real part's
        # steering and substrate diodes do with its supply reversed) is reported on its own line and not counted
        dirn = crossed or (f["ip"] >= -DIR_A and f["in"] >= -DIR_A)
        if nm == "nominal":
            ok = 0.95 * iqt <= f["ip"] <= iqm and abs(f["in"] - f["ip"]) <= 0.02 * iqt
        elif crossed:
            ok = f["ip"] < DEAD_A and f["in"] < DEAD_A
            if min(f["ip"], f["in"]) < -DIR_A:
                print(f"  {'crossed: junctions':26s} restoring current {-min(f['ip'], f['in']) * 1e6:.3f} uA between the pins "
                      f"(the part's own diodes; information, not bounded)", file=out)
        elif nm.startswith("dead"):
            ok = abs(f["ip"]) < DEAD_A and abs(f["in"]) < DEAD_A
        else:
            ok = f["ip"] <= 1.25 * iqt
        row(nm, ok and dirn and over <= SLACK_V, f"I+ {f['ip'] * 1e3:+9.4f} mA  I- {f['in'] * 1e3:+9.4f} mA  past rails {max(over, 0):.4f} V"
            + ("" if dirn else "  WRONG DIRECTION"))
    # (f) (2026-12-17, the ruling after Hanwell's diff of Rickhouse's 1926160c) the output is funded from the rails only:
    # a follower into 1k to ground, its input at a held level, in states where a rail is dead or partly up; the current into the
    # load must equal what the supply pins and the input deliver, none from ground (1 uA + 0.05 % of the load current)
    if kind == "opamp":
        h = nom[0]
        for nm, vcc, vee, vin in (("fund nominal +5", h, -h, 5.0), ("fund nominal -5", h, -h, -5.0),
                                  ("fund + rail dead, in +2", 0.0, -h, 2.0), ("fund + rail dead, in mid", 0.0, -h, -h / 2),
                                  ("fund - rail dead, in -2", h, 0.0, -2.0), ("fund - rail dead, in mid", h, 0.0, h / 2),
                                  ("fund half min, in +0.3", vmin / 4, -vmin / 4, 0.3), ("fund half min, in -0.3", vmin / 4, -vmin / 4, -0.3),
                                  ("fund at min, in +1", vmin / 2, -vmin / 2, 1.0)):
            r = run(libs, kind, inst, vcc, vee, f"fund{vin}")
            if None in (r["ip"], r["in"], r["ild"], r["iin"]): row(nm, False, "no operating point"); continue
            ignd = r["ild"] - r["ip"] + r["in"] - (-r["iin"])   # into the part from ground (VIN's i is into its + node)
            ok = abs(ignd) <= 1e-6 + 5e-4 * abs(r["ild"])
            row(nm, ok, f"load {r['ild'] * 1e3:+8.4f} mA  rails {(r['ip'] - r['in']) * 1e3:+8.4f} mA  from ground {ignd * 1e3:+8.4f} mA  out {r['vo']:+.3f} V")
    # (d) the curve, normalised at nominal
    if ckey and ckey in cv:
        c = cv[ckey]; pm = c["xq"] == "VS_pm_V"
        xn = nom[0] if pm else nom[0] - nom[1]
        sheet_n = interp(c["pts"], xn); model_n = run(libs, kind, inst, nom[0], nom[1], "follow")["ip"]
        def ratio(x):
            vcc, vee = (x, -x) if pm else (x / 2, -x / 2)
            m = run(libs, kind, inst, vcc, vee, "follow")["ip"]
            return m, (m / model_n if (m is not None and model_n) else float("nan"))
        if c["xerr"] is None: row("curve reading error", False, "the table states no reading error (XERR) for this curve")
        for x, y, own in c["pts"]:
            e = own if own is not None else (c["xerr"] or 0.0)
            m, rm = ratio(x)
            rs = y / sheet_n
            i_ok = abs(rm - rs) <= CURVE_TOL
            v_ok, where = False, ""
            if not i_ok and e > 0:
                # the model meets the sheet's value somewhere in [x - e, x + e]: it straddles it at the samples (continuity)
                xs = [max(x + k * e / 2, 0.0) for k in (-2, -1, 1, 2)]
                rr = [rm] + [ratio(xx)[1] for xx in xs]
                v_ok = min(rr) <= rs <= max(rr)
                where = f"  (in V: {min(rr):.3f}..{max(rr):.3f} of nominal over {x - e:g}..{x + e:g} V: " + ("meets it)" if v_ok else "misses)")
            row(f"curve {x:g} V {'+/-' if pm else 'total'}", i_ok or v_ok,
                f"sheet {y * cscale * 1e3:8.4f} mA ({rs:.3f} of nominal)  model {(m or 0) * 1e3:8.4f} mA ({rm:.3f})  read +/-{e:g} V" + where)
    elif ckey is None:
        print("  curve: none on the sheet's pages on disk (nominal only)", file=out)
    # (e) powered equivalence against the old macro
    if ref and kind != "supply":
        worst = 0.0
        for m in ("follow", "follow5", "follow-5", "hi", "lo"):
            a = run(libs, kind, inst, *nom, m)["vo"]; k0 = len(SINGULAR); b = run(ref, kind, inst, *nom, m)["vo"]
            SINGULAR[k0:] = [("REF " + w, n) for w, n in SINGULAR[k0:]]
            worst = max(worst, abs(a - b) if None not in (a, b) else 1e9)
        row("powered = old (nominal)", worst <= EQ_V, f"worst |new - old| {worst * 1e3:.3f} mV over follower 0/+5/-5 and both limits")
    # (g) every operating point reached with no singular-matrix message (a node with no DC path is a model defect, whatever stepping
    # then finds); the old macro's (--ref) runs are not counted here
    own = [x for x in SINGULAR if not x[0].startswith("REF ")]
    nodes = sorted({n for _, n in own})
    row("no singular node", not own, (f"{len(own)} runs: node(s) {', '.join(nodes)} (first in {own[0][0]})" if own else "every state's operating point regular"))
    return bad

def selftest():
    """a fixed-current macro must fail; a supply-gated one must pass (dead, crossed, direction, equivalence); exit 1 otherwise"""
    import io
    d = scratch.folder(prefix="macro_supply_selftest_")
    common = ("B1 0 x I=1e-3*tanh(1e3*(V(inp)-V(inn)))\nC1 x 0 1n\nR1 x 0 1e9\n"
              "Bt t 0 V=max(V(vcc),V(vee))\nBb b 0 V=min(V(vcc),V(vee))\n"
              "Bo o1 0 V=min(max(V(x),V(b)),V(t))\nRo o1 o3 40\nVis o3 out 0\n")
    bad_lib = os.path.join(d, "bad.lib"); good_lib = os.path.join(d, "good.lib")
    open(bad_lib, "w").write(".subckt TOY inp inn out vcc vee\n" + common + "Bsp vcc 0 I=1m\nBsn 0 vee I=1m\n.ends\n")
    g = "0.5*(1+tanh((V(vcc,vee)-1)/0.2))"
    open(good_lib, "w").write(".subckt TOY inp inn out vcc vee\n" + common +
                              f"Bsp vcc 0 I=1m*{g}+max(i(Vis),0)\nBsn 0 vee I=1m*{g}+max(-i(Vis),0)\n.ends\n")
    unf_lib = os.path.join(d, "unfunded.lib")   # the quiescent draw gated, the output funded from ground (Hanwell's fault in 1926160c)
    open(unf_lib, "w").write(".subckt TOY inp inn out vcc vee\n" + common + f"Biq vcc vee I=1m*{g}\n.ends\n")
    SHEETS["TOY"] = (4.5, (15, -15), 1e-3, 1.2e-3, None, 1, "selftest toy")
    inst = "X1 {p} {n} {o} {vp} {vn} TOY"
    b1 = check_part([bad_lib], "TOY", "opamp", inst, {}, out=io.StringIO())
    b2 = check_part([good_lib], "TOY", "opamp", inst, {}, out=io.StringIO())
    b3 = check_part([good_lib], "TOY", "opamp", inst, {}, ref=[good_lib], out=io.StringIO())
    b4 = check_part([good_lib], "TOY", "opamp", inst, {}, ref=[bad_lib], out=io.StringIO())   # powered: the same, so 0 here too
    buf = io.StringIO(); b5 = check_part([unf_lib], "TOY", "opamp", inst, {}, out=buf)
    f5 = sum(1 for ln in buf.getvalue().splitlines() if ln.strip().startswith("fund") and ln.endswith("FAIL"))
    # the curve rule on a step: the toy's draw steps (0.1 V wide) at 5.05 V total; the sheet point is read at 5.0 V
    step_lib = os.path.join(d, "step.lib"); sg = "0.5*(1+tanh((V(vcc,vee)-5.05)/0.02))"
    open(step_lib, "w").write(".subckt TOY inp inn out vcc vee\n" + common +
                              f"Bsp vcc 0 I=1m*{sg}+max(i(Vis),0)\nBsn 0 vee I=1m*{sg}+max(-i(Vis),0)\n.ends\n")
    SHEETS["TOY"] = (4.5, (15, -15), 1e-3, 1.2e-3, "TOY", 1, "selftest toy")
    def stepcase(err):
        cvt = {"TOY": {"xq": "VS_total_V", "xerr": err, "pts": [(4.0, 0.0, None), (5.0, 0.5e-3, None), (6.0, 1e-3, None), (30.0, 1e-3, None)]}}
        b = io.StringIO(); n = check_part([step_lib], "TOY", "opamp", inst, cvt, out=b)
        return sum(1 for ln in b.getvalue().splitlines() if ln.strip().startswith("curve") and ln.endswith("FAIL"))
    s_in, s_out, s_none = stepcase(0.1), stepcase(0.01), stepcase(None)
    SHEETS["TOY"] = (4.5, (15, -15), 1e-3, 1.2e-3, None, 1, "selftest toy")
    flo_lib = os.path.join(d, "float.lib")   # the gated toy with its integrator's only DC branch an anti-windup that is zero inside the rails
    open(flo_lib, "w").write(".subckt TOY inp inn out vcc vee\nB1 0 x I=1e-3*tanh(1e3*(V(inp)-V(inn)))\nC1 x 0 1n\n"
                             "BW x 0 I=V(x)-min(max(V(x),-20),20)\nBt t 0 V=max(V(vcc),V(vee))\nBb b 0 V=min(V(vcc),V(vee))\n"
                             "Bo o1 0 V=min(max(V(x),V(b)),V(t))\nRo o1 o3 40\nVis o3 out 0\n"
                             f"Bsp vcc 0 I=1m*{g}+max(i(Vis),0)\nBsn 0 vee I=1m*{g}+max(-i(Vis),0)\n.ends\n")
    bf = io.StringIO(); check_part([flo_lib], "TOY", "opamp", inst, {}, out=bf)
    sg = any(ln.strip().startswith("no singular node") and ln.endswith("FAIL") for ln in bf.getvalue().splitlines())
    b2s = io.StringIO(); check_part([good_lib], "TOY", "opamp", inst, {}, out=b2s)
    sg_ok = any(ln.strip().startswith("no singular node") and ln.endswith("ok") for ln in b2s.getvalue().splitlines())
    ok = sg and sg_ok and b1 >= 2 and b2 == 0 and b3 == 0 and b4 == 0 and f5 >= 2 and s_in == 0 and s_out == 1 and s_none >= 1
    print(f"macro_supply selftest: fixed-current toy {b1} FAIL (want >= 2), gated toy {b2} (want 0), equivalence to itself {b3}, "
          f"to the fixed-current form powered {b4} (want 0), ground-funded output {f5} funding FAILs (want >= 2), a step met within +/-0.1 V {s_in} curve FAILs (want 0), outside +/-0.01 V {s_out} (want 1), "
          f"no stated error {s_none} (want >= 1), integrator with no DC path flagged {sg}, regular toy clean {sg_ok}: {'ok' if ok else 'FAIL'}")
    return 0 if ok else 1

def own_libs():
    """UH-20's macros as libraries: the two files, and those that live in supply.py's text"""
    S = os.path.join(HERE, "..", "spice"); sys.path.insert(0, S); import supply
    t = open(os.path.join(S, "supply.py")).read(); f = os.path.join(scratch.folder(prefix="msup_"), "supply.lib")
    sub = lambda n: re.search(rf"^\.subckt {n} .*?^\.ends", t, re.S | re.M)[0]
    q = next(l for l in supply.lm3886q("typ").splitlines() if l.startswith("BLMQ"))
    open(f, "w").write("* from supply.py\n" + sub("OPA") + "\n" + sub("LM393BX") + "\n.subckt LM3886Q rp rn\n" + q + "\n.ends\n")
    return [os.path.join(S, "uh20_opamps.lib"), f]


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--lib", action="append", default=[]); ap.add_argument("--inst"); ap.add_argument("--parts")
    ap.add_argument("--ref", action="append"); ap.add_argument("--table", default=os.path.join(HERE, "iq_vs_supply.txt"))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest: return selftest()
    inst = dict(INST); a.lib = a.lib or own_libs()
    if a.inst: inst.update({k: tuple(v) for k, v in json.load(open(a.inst)).items()})
    parts = a.parts.split(",") if a.parts else [p for p in inst if p in SHEETS]
    cv = curves(a.table)
    bad = sum(check_part([os.path.abspath(l) for l in a.lib], p, *inst[p], cv,
                         ref=[os.path.abspath(l) for l in a.ref] if a.ref else None) for p in parts)
    print(f"macro_supply: {bad} FAIL")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
