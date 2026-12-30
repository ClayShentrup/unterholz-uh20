"""level_pots_noise.py: idle hiss and SNR for LAUT and SUMME as built (plain modules, 2026-12-14) against the digital pots and the J113
mutes before them: tone_pots_noise.py's method (ngspice .noise on rhythm.py's netlist, 20 Hz - 20 kHz, unweighted and A-weighted, the
op-amps' input noise; SNR = G_total - noise) at Volume 0 / 5 / 8 / 10 and Master 0 / 5 / 8 / 10 on the clean base, the crunch and the lead.
At a knob's 0 the gain is the mute's and the SNR means nothing: read the hiss.
--makeup PART (2026-12-14) adds Clip's makeup stage's noise, which tone_pots_noise.py leaves out (its two halves are behavioural sources,
not macros), as one resistor's in series with the follower's input (V(mki)): referred there, the follower's en, then twice (the 1/2
divider ahead of the gain stage) the divider's 5k Thevenin, the gain stage's en and its feedback leg's (324 ohm || R, R = 324 ohm x
(2 x 10^(post_db / 20) - 1) from the netlist's makeup gain: 162 ohm at Clip 0); flat, at 1 kHz; current noise left out (3 fA/rtHz into the wiper's 25k at most: 75 pV/rtHz). PART: OPA2134 (8 nV/rtHz,
TI SBOS058B) or OPA2140 (5.1 nV/rtHz, TI SBOS498F).
--clip V runs every setting at Clip (jubilee) V instead of 0.
    python3 hardware/verify/level_pots_noise.py ROOT LABEL [--makeup PART] [--clip V] [--json PATH]   (ROOT: a checkout with its built hardware/verify/clip_ctl)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tone_pots_noise as T
T.SETS = ([(f"clean, Volume {v:g}", dict(volume=v)) for v in (0, 5, 8, 10)] + [(f"clean, Master {v:g}", dict(master=v)) for v in (0, 5, 8, 10)]
          + [(f"crunch, Volume {v:g}", dict(volume=v, master=7.5)) for v in (0, 5, 7.5, 8, 10)] + [("crunch, Master 0", dict(volume=7.5, master=0))]
          + [(f"lead, Volume {v:g}", dict(volume=v, master=9.5, drive=8.876)) for v in (0, 5, 8, 10)] + [("lead, Master 0", dict(master=0, drive=8.876))])
EN_MK = {"OPA2134": 8e-9, "OPA2140": 5.1e-9}
if "--clip" in sys.argv:
    CLIP = float(sys.argv[sys.argv.index("--clip") + 1]); T.SETS = [(f"{nm}, Clip {CLIP:g}", dict(o, jubilee=CLIP)) for nm, o in T.SETS]
if "--makeup" in sys.argv:
    import re
    e = EN_MK[sys.argv[sys.argv.index("--makeup") + 1]]; seen = set()
    _net = T.rhythm.netlist
    def netlist(*a, **k):
        t = _net(*a, **k); db = float(re.search(r"^\* Clip's makeup stage \(([-+0-9.]+) dB\)", t, flags=re.M).group(1))
        r = 324.0 * (2 * 10 ** (db / 20) - 1); rfb = r * 324.0 / (r + 324.0)
        er2 = e * e + 4 * (e * e + 4 * T.KB * (5e3 + rfb))   # V^2/Hz at the follower's input
        if db not in seen: seen.add(db); print(f"(the makeup at {db:+.2f} dB: its noise at its input {math.sqrt(er2) * 1e9:.1f} nV/rtHz, {sys.argv[sys.argv.index('--makeup') + 1]})", flush=True)
        n = t.split("\n"); i = [j for j, l in enumerate(n) if l.startswith("BMKF ")]
        assert len(i) == 1 and "V(mki)" in n[i[0]], "the makeup's follower input"
        n[i[0]] = n[i[0]].replace("V(mki)", "V(mkn)"); n.insert(i[0], f"RMKN mki mkn {er2 / (4 * T.KB):.6g}"); return "\n".join(n)
    T.rhythm.netlist = netlist
if __name__ == "__main__":
    T.main()
