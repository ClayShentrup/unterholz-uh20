from stack_bass import run
import numpy as np
fr = np.linspace(4e-4, 1 - 4e-4, 41)
g = np.array([run(0.1, treble=f, freqs=(4000,))[0] - run(0.1, treble=f, freqs=(500,))[0] for f in fr])
tot = g[-1] - g[0]; print("4k re 500 range:", round(tot, 2))
for q in (0.25, 0.5, 0.75, 1.0): print(q, round(float(np.interp(g[0] + q * tot, g, fr)), 4))
