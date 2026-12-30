"""check 2b and 3: a small-signal step at the follower, and normal playing (2.5 / 10 V peak, 82 Hz / 1 kHz): clamp currents
SPDX-License-Identifier: AGPL-3.0-or-later"""
import numpy as np, g
# small-signal step at the follower's output (10 mV, 10 ns edge, through the humbucker; and straight at the jack)
for nm, src in [("humbucker", "VIN pk 0 PULSE(0 10m 10u 10n 10n 1 2)\nRPK pk pk1 8.2k\nLPK pk1 in 4.4\nCPK in 0 470p"),
                ("jack, 0 ohm", "VIN in 0 PULSE(0 10m 10u 10n 10n 1 2)")]:
    for c in ("none", "plain", "guard"):
        a = g.run(g.net(c, nm and src, ".tran 1n 40u 0 1n\n.options method=gear\n.control\nrun\nwrdata @OUT@ v(gin) v(bin)\n.endc"), [], "st")
        t, vo, vb = a[:, 0], a[:, 1], a[:, 3]; m = t > 10e-6; e = vo[m] - vb[m]
        print(f"step {nm:12s} {c:6s}: follower out - in, max {1e3*e.max():+.3f} mV, min {1e3*e.min():+.3f} mV; out overshoot over final {1e3*(vo[m].max()-vo[-1]):.3f} mV")
# normal playing: 2.5 V and 10 V peak at the jack (1 kHz and 82 Hz), clamp currents and the gate's difference from no clamp
for amp in (2.5, 10.0):
    for fq in (82, 1000):
        res = {}
        for c in ("none", "plain", "guard"):
            vecs = "v(g1)" + (" @dp1[id] @dp2[id]" if c == "plain" else " @dg1[id] @dg2[id] i(vout)" if c == "guard" else "")
            an = f".tran 2u {3/fq + 0.05} 0.05 2u\n.save all @dp1[id] @dp2[id] @dg1[id] @dg2[id]\n.options reltol=1e-5\n.control\nrun\nlinearize\nwrdata @OUT@ {vecs}\n.endc"
            an = an.replace(" @dp1[id] @dp2[id] @dg1[id] @dg2[id]", {"none": "", "plain": " @dp1[id] @dp2[id]", "guard": " @dg1[id] @dg2[id]"}[c])
            res[c] = g.run(g.net(c, f"VIN in 0 SIN(0 {amp} {fq})", an), [], "np")
        gn = res["none"][:, 1]
        for c in ("plain", "guard"):
            a = res[c]; dg = np.max(np.abs(a[:, 1] - gn)); ic = max(np.max(np.abs(a[:, 3])), np.max(np.abs(a[:, 5])))
            extra = f", op-amp out {1e6*np.max(np.abs(a[:, 7])):.2f} uA" if c == "guard" else ""
            print(f"{amp:4.1f} V pk {fq:4d} Hz {c:6s}: clamp |I| max {ic*1e9:9.3f} nA, gate vs no clamp max {dg*1e6:8.2f} uV{extra}")
