"""noise_rank.py ROOT [N]: ngspice's per-device noise at the speaker (REC 'out'), input shorted, A-weighted 20 Hz-20 kHz, on ROOT's
rhythm.py netlist (op-amp en as in tone_pots_noise.py), at D5/M6.5 and D10/M9.5: the top N contributors and their shares (a device's
total only, never its components as well, so the shares add up to the total).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, subprocess, numpy as np
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
ROOT = os.path.abspath(sys.argv[1]); TOPN = int(sys.argv[2]) if len(sys.argv) > 2 else 8
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import input_noise_speaker as M
sys.path.insert(0, os.path.join(ROOT, "hardware", "spice")); import rhythm
W = scratch.folder(prefix="noise_rank_")
def parse_raw(fn):
    t = open(fn).read(); blocks = t.split("Plotname:")
    for b in blocks:
        if "Integrated" in b.split("\n")[0] or "No. Variables" not in b: continue
        nv = int(re.search(r"No\. Variables:\s*(\d+)", b).group(1)); npnt = int(re.search(r"No\. Points:\s*(\d+)", b).group(1))
        vs = re.search(r"Variables:\n(.*?)\nValues:\n", b, re.S).group(1).strip().split("\n"); names = [v.split()[1] for v in vs]
        vals = re.search(r"Values:\n(.*)", b, re.S).group(1).split()
        nums = []; i = 0
        while len(nums) < npnt * nv:
            tok = vals[i]; i += 1
            if len(nums) % nv == 0: tok = vals[i]; i += 1   # the point index precedes each point
            nums.append(float(tok.split(",")[0]))
        return names, np.array(nums).reshape(npnt, nv)
for name, o in [("D5/M6.5", dict(drive=5, master=6.5)), ("D10/M9.5", dict(drive=10, master=9.5))]:
    kn = dict(M.BASE, **o); f = os.path.join(W, re.sub(r"\W+", "_", name))
    n = M.source(rhythm.netlist(0.1, kn, f + ".txt"), "short"); n, k = M.en_macros(n)
    n = re.sub(r"^\.tran .*$", ".noise v(out) VIN dec 30 20 20000 1", n, flags=re.M)
    n = re.sub(r"\nrun\n.*?\n\.endc", f"\nrun\nset filetype=ascii\nsetplot noise1\nwrite {f}.raw\n.endc", n, flags=re.S)
    open(f + ".cir", "w").write(n); ngrun.run(f + ".cir")
    names, d = parse_raw(f + ".raw"); fr = d[:, 0]; A = M.aw(fr) ** 2
    tot = None; contrib = {}; devs = {(v[2:-1] if v.startswith('v(') else v)[7:] for v in names if (v[2:-1] if v.startswith('v(') else v).startswith('onoise_')}
    for j, nm in enumerate(names):
        nm = nm[2:-1] if nm.startswith("v(") else nm
        if not nm.startswith("onoise_") or nm.startswith("onoise_total") or nm == "onoise_spectrum": continue
        dev = nm[7:]
        if any(dev != o and dev.startswith(o + "_") for o in devs): continue   # a component of a device whose total is listed
        contrib[dev] = np.trapezoid(d[:, j] ** 2 * A, fr)
    js = [i for i, v in enumerate(names) if v in ("onoise_spectrum", "v(onoise_spectrum)")][0]; T = np.trapezoid(d[:, js] ** 2 * A, fr)
    top = sorted(contrib.items(), key=lambda t: -t[1])[:TOPN]
    print(f"{name}: total {10*np.log10(T):.2f} dBV(A) at the speaker ({k} op-amp en sources); sum of parts {10*np.log10(sum(contrib.values())):.2f}")
    for dev, p in top: print(f"   {dev:28s} {10*np.log10(p):7.2f} dBV(A)  {100*p/T:5.1f} %")
