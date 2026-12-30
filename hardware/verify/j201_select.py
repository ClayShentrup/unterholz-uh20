"""j201_select.py [BETA_mA/VTO ...] (2026-12-15): the XL selection's two-resistor measurement on the netlist's J201MX (the smooth card) at a given beta and Vto:
drain +9 V, gate to -, source to - through R; prints Vs and ID at each R and beta_meas = ((sqrt I1 - sqrt I2)/(Vs2 - Vs1))^2,
Vp_meas = Vs1 + sqrt(I1)/sqrt(beta_meas). R1 / R2 (env, default 1k / 10k): the XL selection's test (hardware/DESIGN.md, Calibration);
the first line is the card's part.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import subprocess, sys, os, re, numpy as np, tempfile
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "j201_ps.lib")
def vs(beta, vto, R):
    lib = open(LIB).read().replace("Beta=1.304m Vto=-0.5961", f"Beta={beta*1e3:.6g}m Vto={vto:.6g}")
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/m.lib", "w").write(lib)
        open(f"{d}/c.cir", "w").write(f"* sel\n.include {d}/m.lib\nVd d 0 9\nX1 d 0 s J201MX\nRs s 0 {R}\nRm s 0 10Meg\n.op\n.control\nop\nprint v(s)\n.endc\n.end\n")
        o = ngrun.run(f"{d}/c.cir").stdout
    return float(re.search(r"v\(s\) = ([-\d.e+]+)", o).group(1))
R1, R2 = float(os.environ.get("R1", 1e3)), float(os.environ.get("R2", 10e3))
for beta, vto in [(1.304e-3, -0.5961)] + [(float(b) * 1e-3, float(v)) for b, v in (a.split("/") for a in sys.argv[1:])]:
    v1, v2 = vs(beta, vto, R1), vs(beta, vto, R2); i1, i2 = v1 / R1 + v1 / 10e6, v2 / R2 + v2 / 10e6
    bm = ((np.sqrt(i1) - np.sqrt(i2)) / (v2 - v1)) ** 2; vp = v1 + np.sqrt(i1 / bm)
    print(f"beta {beta*1e3:.3f} Vto {vto:+.3f}: Vs(R1) {v1:.4f} V ({i1*1e6:.1f} uA), Vs(R2) {v2:.4f} V ({i2*1e6:.2f} uA) -> beta_meas {bm*1e3:.3f} mA/V2, Vp_meas {vp:.3f} V")
