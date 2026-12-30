"""c3_g0.py: Q3's open-loop gain G0 = gm x its drain load, which Clip's law rests on (F = 1 + G0 beta), measured on the netlist and held against the figure pots.py
(read by rhythm.py) and the engine use, and the summer's own G0' = RF / (s R2). Limit 1 % (0.08 dB of Clip's relief at Clip 10). (R122)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys
import scratch
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, "..", "spice"); sys.path.insert(0, S); os.chdir(S)
import rhythm, pots, ngrun
fails = 0; eng = float(re.search(r"C3_G0 = ([0-9.]+)", open(os.path.join(H, "../../source/dsp/UH20Engine.h")).read())[1]); c = rhythm.C3
for name, kn in (("defaults", {}), ("Volume 10, Drive 10", dict(volume=10, drive=10))):
    f = os.path.join(scratch.folder(prefix="g0_"), "g0"); pn = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=0, sag=0); pn.update(kn)
    n = rhythm.netlist(0.1, pn, f + ".txt"); n = re.sub(r"^VIN in 0 .*$", "VIN in 0 DC 0 AC 1", n, flags=re.M); n = re.sub(r"^\.tran .*$", ".ac lin 1 1000 1000", n, flags=re.M)
    n = re.sub(r"wrdata \S+ .*", f"wrdata {f}.txt vm(d3) vm(g3,s3)", n); open(f + ".cir", "w").write(n); ngrun.run(f + ".cir")
    r = [float(x) for x in open(f + ".txt").read().split()]; g = r[1] / r[3]
    for who, v in (("pots.py", pots.C3_G0), ("engine", eng), ("the summer", c["rf"] / (c["s"] * c["r2"]))):
        e = 100 * (v / g - 1); lim = 1.0; bad = abs(e) > lim; fails += bad; print(f"  {'FAIL' if bad else 'PASS'}  {name}: Q3's gain {g:.3f}, {who} {v:.3f} ({e:+.2f} %)")
print(f"c3_g0: {fails} FAIL"); sys.exit(1 if fails else 0)
