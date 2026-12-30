"""offstate_uh20.py (2026-12-23): the family's leakage check (offstate.py) on this amp's protection: every transistor that must stay off
does, with every sheet-maximum leakage at 70 C injected at once (leak.py): its own current under 1 % of its on-current, its base moved by at
most 0.2 V, no open base. The three DC states (playing; early power-up, muted with the switch open; mains lost, the reservoirs still up)
are the builder's own (spice/power.py deck(dcstate=)), registered, so each run's STAMP line identifies the circuit.
(2026-12-24) from=min|max|nom: the solver starts from that gain's solution of the same state (.nodeset), for a case whose operating point ngspice does not find
by itself. Only the start: ngrun still counts nothing but a clean operating point without a fallback, at the same tolerances. reltol is
1e-4: at ngspice's own 1e-3 the base movement of a high-impedance node depended on the start by up to 0.05 V (the selftest found it). A case without one prints
NO RESULT and counts as a FAIL. selftest=1: a case that converges by itself gives the same rows from both starts.
usage: offstate_uh20.py [corner=sheet70] [bf=min|max] [from=min|max|nom] [selftest=1] [builder corners, e.g. tol=mains132]
SPDX-License-Identifier: AGPL-3.0-or-later"""
import io, os, re, sys
import scratch
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, "../spice"); sys.path.insert(0, S); sys.path.insert(0, H); os.chdir(S)
import ngrun, leak, power, offstate
A = dict(a.split("=", 1) for a in sys.argv[1:]); D = scratch.folder(prefix="offstate_")
kn = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=0, sag=0)
if A.get("tol"): kn["corner"] = A["tol"]
def deck(s, bf, tag=""):
    p = os.path.join(D, s + tag + ".cir"); t = power.deck(dict(kn), p + ".txt", bf=bf, dcstate=s); i = t.lower().index("\n.control")
    open(p, "w").write(t[:i] + f"\n.options reltol={A.get('reltol', '1e-4')} vntol={A.get('vntol', '1e-6')}" + t[i:]); return p
def nodes(t):   # the top level's nodes between resistors, capacitors, diodes and transistors
    out, sub = set(), False
    for l in t.splitlines():
        w = l.split(); sub = (sub or l.lower().startswith(".subckt")) and not l.lower().startswith(".ends")
        if not sub and w and w[0][0].lower() in "rcdqj": out |= {x.lower() for x in w[1:4 if w[0][0].lower() in "qj" else 3]}
    return sorted(x for x in out if re.fullmatch(r"[a-z_]\w*", x))
def seed(p, s, bf):
    t = open(p).read(); v = ngrun.op_ref(deck(s, None if bf == "nom" else bf, "_from"), nodes(t)); i = t.lower().index("\n.control")
    open(p, "w").write(t[:i] + "\n" + "\n".join(f".nodeset v({a})={x!r}" for a, x in v.items()) + t[i:])
def run(bf, frm, out=sys.stdout):
    st = {s: deck(s, bf) for s in ("play", "hold", "mainsloss")}
    if frm:
        for s, p in st.items(): seed(p, s, frm)
        print(f"  the solver starts from the solution at bf={frm}", file=out)
    return offstate.check(st, leak, A.get("corner", "sheet70"), ngrun, out)
if A.get("selftest"):
    a, b = io.StringIO(), io.StringIO(); run("min", None, a); run("min", "nom", b); num = r"[-+]?\d+\.?\d*(?:e[-+]?\d+)?"
    rows = lambda x: [l for l in x.getvalue().splitlines() if re.match(r"\s*(PASS|FAIL|FLAG)", l)]; ra, rb = rows(a), rows(b); worst = 0.0
    ok = len(ra) == len(rb) > 0
    for x, y in zip(ra, rb):
        ok &= re.sub(num, "#", x) == re.sub(num, "#", y)
        for p, q in zip(re.findall(num, x), re.findall(num, y)):
            p, q = float(p), float(q)
            if abs(p - q) > 1e-6 and abs(p - q) > 0.01 * max(abs(p), abs(q)): print(f"    {x.strip()[:200]}\n    {y.strip()[:200]}")
            worst = max(worst, abs(p - q) / max(abs(p), abs(q), 1e-12) if abs(p - q) > 1e-6 else 0.0)
    ok &= worst <= 0.01; print(f"offstate_uh20 selftest: bf=min from its own start and from the nominal gain's solution: {len(ra)} rows, the largest difference {100 * worst:.3f} % (limit 1): {'PASS' if ok else 'FAIL'}"); sys.exit(not ok)
try: sys.exit(run(A.get("bf"), A.get("from")))
except (ngrun.NgRunError, RuntimeError) as e:
    print(f"offstate: NO RESULT (counts as a FAIL): no clean operating point; try from=min\n  {str(e)[:300]}\noffstate: 1 FAIL"); sys.exit(1)
