from stack_bass import run
import numpy as np
fr = np.concatenate([[4e-3], np.geomspace(0.01, 2.0, 40)])
g = np.array([run(0.1, mid=f, freqs=(500,))[0] for f in fr])   # bass at 0.1 of 25k (old bass 5)
tot = g[-1] - g[0]; print("range at 500 Hz, mid 0 -> 2.0 (5k scaled):", round(tot, 2), "0->1.0:", round(float(np.interp(1.0, fr, g) - g[0]), 2))
for q in (0.25, 0.5, 0.75, 1.0): print(q, round(float(np.interp(g[0] + q * tot, g, fr)), 4))
print("old law points: middle 7 -> 0.7, at 0.7:", round(float(np.interp(0.7, fr, g) - g[0]), 2), "dB of", round(tot, 2))
