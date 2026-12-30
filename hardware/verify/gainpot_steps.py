# the 0.2 dB step check for ANTRIEB on its AD5292 digital pot (10-bit; -100: 97.66 ohm per code); (2026-12-14) LAUT and SUMME are plain
# P11A modules (DESIGN "LAUT and SUMME on plain pots"): no taps
import math, sys
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'spice')); import rhythm as R
def db(x): return 20 * math.log10(x)
# ANTRIEB: the pot (100k) between the chain's top (Rtop, 0 since 2026-12-16: the makeup's headroom) and Rbot 82k: one AD5292-100 (pot mode); the stage's input ratio (100k dv + Rbot) / (Rtop + 100k + Rbot)
worst = 0
for i in range(5, 1001):
    k = i / 100; d = R.drive_taper(k); dv = R.pot_pos(R.levelLaw(d / 10))
    f = lambda x: (100e3 * x + 82e3) / (100e3 + 82e3); step = abs(db(f(dv + 1 / 1024) / f(dv))); worst = max(worst, step)
print(f"ANTRIEB (Drive pot, one AD5292-100, 82k below it): worst tap {worst:.3f} dB (the pot spans {db((182e3)/(82e3)):.1f} dB of the stage's input)")
