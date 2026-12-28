"""check 4: faults (python c4.py cable esd 18v line spk; env RPI, CL), peak currents, charge, recovery
SPDX-License-Identifier: AGPL-3.0-or-later"""
import numpy as np, g
import sys
# (2026-12-14) every run saves only the vectors read (.save list, never "all"), and the fast edges run alone over 20 us: the first
# version saved every node at 1 ns steps over 300 ms and grew to 11 GB. Each case: a peak run (the event, fine steps, bounded) and a
# recovery run (coarse maximum step; ngspice still shrinks its step at the edge) for the gate's return.
F = {  # name: (source lines, peak tran, recovery tran, fault end time)
 "cable": ("charged cable 1 kV / 600 pF, 50 ohm", "CCH cc 0 600p IC=1000\nRCH cc in 50", ".tran 1n 20u 0 2n uic", ".tran 10u 0.6 0 20u uic", 0),
 "esd": ("IEC 61000-4-2 8 kV contact, 150 pF / 330 ohm", "CCH cc 0 150p IC=8000\nRCH cc in 330", ".tran 1n 20u 0 2n uic", ".tran 10u 0.6 0 20u uic", 0),
 "18v": ("18 V switched in (10 ohm), 0.3 s, then out", "VF f 0 PWL(0 0 1m 0 1.001m 18 301m 18 301.001m 0)\nRF f in 10", ".tran 0.1u 1.2m 0 0.2u", ".tran 10u 1.3 0 20u", 0.301),
 "line": ("line +24 dBu (17.4 V pk, 1 kHz, 100 ohm), 0.1 s", "BF f 0 V=time<0.1 ? 17.4*sin(2*pi*1000*time) : 0\nRF f in 100", ".tran 1u 5m 0 2u", ".tran 10u 1.0 0 10u", 0.1),
 "spk": ("speaker 100 W / 8 ohm (40 V pk, 1 kHz, 0.1 ohm), 0.1 s", "BF f 0 V=time<0.1 ? 40*sin(2*pi*1000*time) : 0\nRF f in 0.1", ".tran 1u 5m 0 2u", ".tran 10u 1.0 0 10u", 0.1),
}
F = {k: v for k, v in F.items() if k in sys.argv[1:]}
import os; RPI = float(os.environ.get('RPI', 220)); CL = os.environ.get('CL', 'plain,guard').split(',')
for key, (nm, src, trp, trr, tend) in F.items():
    print(f"\n{nm}")
    for c in CL:
        dv = {"plain": "@dp1[id] @dp2[id]", "guard": "@dg1[id] @dg2[id] @db1[id] @db2[id] i(vrgd)"}[c]
        sv = dv.replace(" i(vrgd)", "")
        extra = "VRGD gin gin2 0\n" if c == "guard" else ""
        sv2 = sv + (" vrgd#branch" if c == "guard" else "")
        text = g.net(c, src, rpi=RPI, analysis=f"{trp}\n.save v(g1) vout#branch {sv2} @de1[id] @de2[id]\n.control\nrun\nwrdata @OUT@ v(g1) i(vout) @de1[id] @de2[id] {dv}\n.endc", extra=extra)
        if c == "guard": text = text.replace("RGD gin grd", "RGD gin2 grd")
        a = g.run(text, [], "f"); t = a[:, 0]; col = lambda k: a[:, 2 * k + 1]
        tx = g.net(c, src, rpi=RPI, analysis=f"{trr}\n.save v(g1)\n.control\nrun\nwrdata @OUT@ v(g1)\n.endc", extra=extra)
        if c == "guard": tx = tx.replace("RGD gin grd", "RGD gin2 grd")
        b = g.run(tx, [], "r"); tb, vgb = b[:, 0], b[:, 1]
        vg, iout, de1, de2 = col(0), col(1), col(2), col(3)
        iin = np.maximum(np.abs(de1), np.abs(de2)).max(); qin = np.trapezoid(np.abs(de1) + np.abs(de2), t)
        w = np.abs(de1) + np.abs(de2) > 0.5 * iin; tw = (t[w].max() - t[w].min()) if w.any() else 0
        if c == "plain": cl = f"BAV199 {1e3*np.abs(col(4)).max():8.1f} / {1e3*np.abs(col(5)).max():8.1f} mA pk"; q = np.trapezoid(np.maximum(col(4), 0) + np.maximum(col(5), 0), t)
        else:
            cl = f"BAV199 {1e3*np.abs(col(4)).max():8.1f} / {1e3*np.abs(col(5)).max():8.1f}, BAV99 {1e3*np.abs(col(6)).max():8.1f} / {1e3*np.abs(col(7)).max():8.1f} mA pk, RGD {1e3*np.abs(col(8)).max():6.2f} mA"
            q = np.trapezoid(np.maximum(col(6), 0) + np.maximum(col(7), 0), t)
        after = tb > tend + 1e-3; rec = tb[after][np.where(np.abs(vgb[after]) > 0.01)[0]]; trec = (rec.max() - tend) if len(rec) else 0
        print(f"  {c:5s}: {cl}; op-amp input {1e3*iin:6.2f} mA pk ({1e9*qin:.1f} nC, {1e9*tw:.0f} ns over half),  output {1e3*np.abs(iout).max():6.2f} mA pk; clamp charge {1e6*q:7.3f} uC; gate back within 10 mV {1e3*trec:7.1f} ms after")
