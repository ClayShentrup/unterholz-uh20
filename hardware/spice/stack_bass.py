"""stack_bass.py: the stock Mark III-style tone stack (250k treble, 250k bass, 25k mid, 250 pF, 100k slope, 0.1u, 0.047u; 68k source, 1M Volume at
0.1) in ngspice: its output at 100, 500 and 4000 Hz against the bass pot position. The reference for the UH-20's Bass floor and taper
(tests/sanity/uh20.json small_signal: 6.4 dB at 100 Hz, so the floor is 6.0)."""
import subprocess, numpy as np, re
import os
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
def run(bass, treble=0.4, mid=0.7, vol=0.1, freqs=(100, 500, 4000)):
    t = min(max(treble, 4e-4), 1 - 4e-4); b = max(bass, 4e-4); m = max(mid, 4e-3)
    cir = f"""* Mark III-style TMB, stock values (250p, 250k treble, 100k slope, 0.1u bass cap, 0.047u mid cap, 250k bass, 25k mid)
VIN src 0 AC 1
RS src a 68k
CT a tt 250p
RT1 tt w {250e3*(1-t)}
RT2 w tb {250e3*t}
RSL a x 100k
CB x tb 0.1u
RB tb mt {250e3*b}
CM x mt 0.047u
RM mt 0 {25e3*m}
RV1 w vw {1e6*(1-vol)}
RV2 vw 0 {1e6*vol}
.ac dec 50 20 20k
.control
run
wrdata out.txt vdb(vw)
.endc
.end
"""
    open('s.cir', 'w').write(cir); ngrun.run('s.cir', text=False)
    d = np.loadtxt('out.txt'); f, g = d[:, 0], d[:, 1]
    return [float(np.interp(fq, f, g)) for fq in freqs]
if __name__ == "__main__":
    for bass in (0, 0.25, 0.5, 0.75, 1.0): print(bass, run(bass))
