"""(v0.5, hiss) Input hiss, A-weighted 20 Hz-20 kHz, referred to Q1's gate: today's input against the buffered input for each FET-input op-amp and
stopper value. Op-amp en(f) = sqrt(a^2 + b/f) fitted to the datasheet points; in at 1 kHz. Pickup: the shared hiss-audit fixture
(2026-12-17; hiss_noise.PICKUP): 8.2k + 4.4 H with 470 pF from the input to ground (the cable's position), "typical
humbucker with cable, a stated typical, not a measured pickup".
The OPA197 100 Hz point (7.8) and the OPA140 10 Hz point (8.0) are read from the datasheets' curves; ADA4625-1 from its Rev. 0
table 2. Run: python hardware/verify/input_hiss.py (DESIGN.md, "Input": the table).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import numpy as np
k4T = 4 * 1.380649e-23 * 300; f = np.logspace(np.log10(20), np.log10(20000), 4000); w = 2 * np.pi * f
def aw(f):
    f2 = f * f; ra = 12194 ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    return ra / aw1k
f1 = 1000.0; aw1k = 1.0; aw1k = aw(np.array([f1]))[0]; A = aw(f) ** 2
RPU, LPU, CPU = 8.2e3, 4.4, 470e-12   # the shared pickup fixture (hiss_noise.PICKUP): typical humbucker with cable, a stated typical, not a measured pickup
Zp = RPU + 1j * w * LPU; Zc = 1 / (1j * w * CPU); Zs = Zp * Zc / (Zp + Zc)   # CPU from the input to ground
Zin = 1 / (1j * w * 100e-9) + 1e6; Hs = Zin / (Zs + Zin)
vR = np.sqrt(k4T * RPU) * np.abs(Zc / (Zp + Zc)) * np.abs(Hs)
v1M = np.sqrt(k4T / 1e6) * np.abs(Zs * 1e6 / (Zs + 1e6 + 1 / (1j * w * 100e-9)))
Zn = 1 / (1 / Zs + 1 / Zin)                                   # the op-amp input node's impedance, guitar in
Zn0 = 1 / (1j * w * 100e-9) * 1e6 / (1 / (1j * w * 100e-9) + 1e6)   # input shorted: 100 nF to ground || 1M
gm = 2 * np.sqrt(0.463e-3 * 75e-6) / 0.596; eJ = np.sqrt(k4T * (2 / 3) / gm * (1 + 200 / f)); eQ1 = np.sqrt(eJ ** 2 + k4T * 3300)
def fit(pts):   # [(f, en)] -> (a^2, b) least squares on en^2 = a^2 + b/f
    F = np.array([p[0] for p in pts]); E2 = np.array([p[1] for p in pts]) ** 2
    M = np.stack([np.ones_like(F), 1 / F], 1); return np.linalg.lstsq(M, E2, rcond=None)[0]
OPS = {   # name: (datasheet points nV/rtHz, in fA/rtHz at 1 kHz, source)
    "OPA197":    ([(1000, 5.5), (100, 7.8)], 1.5, "TI SBOS737 (5.5 @1k; 1/f corner ~100 Hz from the curve, as in snr.py)"),
    "OPA140":    ([(1000, 5.1), (10, 8.0)], 0.8, "TI SBOS498 (5.1 @1k; curve ~8 @10 Hz)"),
    "OPA1641":   ([(1000, 5.1), (10, 8.0)], 0.8, "TI product page (5.1 @1k; same die family as OPA140)"),
    "OPA827":    ([(1000, 4.0), (10000, 3.8)], 2.2, "TI SBOS376 table: 4.0 @1k, 3.8 @10k; 2.2 fA"),
    "OPA828":    ([(10, 7.5), (100, 4.8), (1000, 4.0)], 1.2, "TI OPA828 table: 7.5 @10, 4.8 @100, 4.0 @1k; 1.2 fA"),
    "ADA4625-1": ([(10, 5.5), (100, 3.6), (1000, 3.3)], 4.5, "ADI ADA4625-1/4625-2 data sheet Rev. 0, table 2: 5.5/3.6/3.3; 4.5 fA"),
    "OPA1655":   ([(100, 11.8), (1000, 4.3), (10000, 2.9)], 6.0, "TI OPA1655/6 table: 11.8 @100, 4.3 @1k, 2.9 @10k; 6 fA (CMOS)"),
}
def tot(*c): return np.sqrt(np.trapezoid(sum(np.abs(x) ** 2 for x in c) * A, f))
dB = lambda v: 20 * np.log10(v)
eR = lambda R: np.sqrt(k4T * R) * np.ones_like(f)
T_g = dB(tot(vR, v1M, eQ1, eR(1e3))); T_s = dB(tot(eQ1, eR(1e3)))
print(f"today: guitar in {T_g:.2f}, shorted {T_s:.2f} dBV A (Q1 alone {dB(tot(eQ1)):.2f}, 1k {dB(tot(eR(1e3))):.2f})")
print(f"{'op-amp':10s} {'en A-wtd':>9s} " + " ".join(f"{'R='+str(R):>16s}" for R in (1000, 470, 330, 220, 100, 0)))
for nm, (pts, inn, src) in OPS.items():
    a2, b = fit(pts); en = np.sqrt(np.maximum(a2 + b / f, 1e-40)) * 1e-9; i_ = inn * 1e-15
    cells = []
    for R in (1000, 470, 330, 220, 100, 0):
        g = dB(tot(vR, v1M, eQ1, eR(R), en, i_ * np.abs(Zn))) - T_g; s = dB(tot(eQ1, eR(R), en, i_ * np.abs(Zn0))) - T_s
        cells.append(f"{s:+6.2f}/{g:+6.2f}  ")
    print(f"{nm:10s} {dB(tot(en)):9.2f} " + " ".join(cells))
print("cells: shorted / guitar-in, dB against today (negative = quieter)")
