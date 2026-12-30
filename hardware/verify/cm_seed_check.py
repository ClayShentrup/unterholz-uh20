"""cm_seed_check.py (hardware/verify): needs_cm_seed changes only ngspice's starting guess. The converged operating point seeded from Sag 0's (as
netlist_run does) against the same point seeded from another converged point (Sag 5's, which ngspice finds unseeded), at Sag 10
and at Sag 5 (there also against ngspice's own unseeded point): the largest node difference
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, re, subprocess
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "spice")); import rhythm
import tempfile; W = os.path.join(tempfile.gettempdir(), "cm_seed_check"); os.makedirs(W, exist_ok=True)
K = dict(volume=5, treble=3, middle=7, bass=5, presence=5, jubilee=0.0, master=6.5, drive=0, freq=220)
def op(kn, tag, seed=None):
    f = f"{W}/{tag}.txt"; n = re.sub(r"\.tran .*\n", ".op\n", rhythm.netlist(0.1, kn, f)); n = re.sub(r"wrdata \S+ .*", f"print all > {f}", n)
    if seed: n = n.replace(".control\n", "".join(f".nodeset v({k})={x:.12g}\n" for k, x in sorted(seed.items()) if "." not in k) + ".control\n", 1)
    open(f[:-4] + ".cir", "w").write(n); r = subprocess.run(["ngspice", "-b", f[:-4] + ".cir"], capture_output=True, text=True)
    v = {}
    if os.path.exists(f):
        for line in open(f):
            m = re.match(r"^(\S+) = (\S+)", line)
            if m and "#" not in m.group(1) and not m.group(1).startswith(("i(", "@")): v[m.group(1)] = float(m.group(2))
    return v, "Transient op started" in r.stdout + r.stderr or "failed" in (r.stdout + r.stderr).lower()
s0, _ = op(dict(K, sag=0), "s0"); s5, f5 = op(dict(K, sag=5), "s5")
def cmp(a, b):
    ks = [k for k in a if k in b]; d = max(ks, key=lambda k: abs(a[k] - b[k])); return len(ks), d, abs(a[d] - b[d])
for sg in (10, 5):
    a, fa = op(dict(K, sag=sg), f"s{sg}_from0", s0); b, fb = op(dict(K, sag=sg), f"s{sg}_from5", s5)
    n, k, x = cmp(a, b); print(f"Sag {sg}: seeded from Sag 0 vs from Sag 5: {n} nodes, largest difference {x:.3g} V at {k} (out {a.get('out', float('nan'))*1e3:+.4f} / {b.get('out', float('nan'))*1e3:+.4f} mV; failure flags {fa}/{fb})", flush=True)
c, fc = op(dict(K, sag=5), "s5_own"); n, k, x = cmp(a, c)
print(f"Sag 5: seeded from Sag 0 vs ngspice's own unseeded point: {n} nodes, largest difference {x:.3g} V at {k} (flag {fc})")
