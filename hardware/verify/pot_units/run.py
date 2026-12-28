#!/usr/bin/env python3
"""pot_units/run.py: how alike two amps sound at the same knob number. For each knob, amps are drawn with the spreads the parts list allows; the
question at every position from 0 to 10, 0.05 apart: with the drawn amp's knob turned by up to a third of a number to match best, how far is it from the
nominal one, in level and in any third octave? PASS: 95 % of the amps within 0.5 dB at every position (the figure's bootstrap range is printed too).
The spreads are assumptions where the pot's data sheet gives no figure: a special track within +/-3 % of its local value, changing over a tenth of the
travel, the rotation 0.25 %. The knob is set on the shaft at the middle of the measured travel, its pointer on 5, within 0.05 of a number. The travel is 270 +/-10 degrees, half the pots at either end, except for LAUT, whose pot is picked (268 to 272).
    run.py [KNOB ...] [travel=LO,HI] [align=K] [window=LO,HI:M,M..] [amps=N]     (HOEHEN MITTEN TIEFEN PRAESENZ DURCHHANG ANTRIEB CLIP LAUT SUMME; numpy, scipy; build.sh first, for clip_ctl; travel: another range of degrees, align: another knob
    number at which the knob is set on the shaft, window: the travel's range for the modules named by their place in the draw, the others as they come; all three studies)"""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
BASE = dict(CONF_MODE="hard", CONF_KEYS="", CONF_HOLD="0.03", CONF_H="10", TRAVEL="corners", TRAVEL_DEG="260,280", FAST="1", BOOT="400", BOOTCI="95")
TONE = dict(TOT_HOEHEN="0.05", TOT_MITTEN="0.05", TOT_STACK="0.05", TOT_RB="0.05", TOT_RC="0.10", CONF_AFLOOR="0.001")
ROWS = {   # knob: (script, amps, settings)
    "HOEHEN": ("tone.py", 3000, dict(TONE, TONE_ONLY="treble", CONF_PIN="HOEHEN")),
    "MITTEN": ("tone.py", 1000, dict(TONE, TONE_ONLY="middle", CONF_KEYS="MITTEN", CONF_B="0.05")),
    "TIEFEN": ("tone.py", 1000, dict(TONE, TONE_ONLY="bass", CONF_KEYS="STACK", CONF_B="0.05")),
    "PRAESENZ": ("presence.py", 1000, dict(CONF_KEYS="PB,PC1,PC2", CONF_B="0", CONF_AFLOOR="0.02", PRES_C_TOL="0.02", PRES_R_TOL="0.001")),
    "DURCHHANG": ("tone.py", 1000, dict(TONE, TONE_ONLY="sag")),
    "ANTRIEB": ("drive.py", 1000, {}),
    "CLIP": ("clip.py", 300, {}),
    "LAUT": ("level.py", 1200, dict(LVL_ONLY="laut", TOT_TRIM="0.05", TOT_LEVEL="0.05", ANCHOR="5", TRAVEL_DEG="268,272")),
    "SUMME": ("level.py", 1000, dict(LVL_ONLY="summe", CONF_KEYS="SUMME", CONF_B="0.05", CONF_AFLOOR="0.001")),
}
def stamp():
    g = lambda *a: subprocess.run(["git", "-C", HERE, *a], capture_output=True, text=True).stdout.strip()
    return f"tree {g('rev-parse', '--short=9', 'HEAD') or '?'} {'dirty' if g('status', '--porcelain', '--untracked-files=no') else 'clean'}"
def main(args):
    n_ = [a[5:] for a in args if a.startswith("amps=")]; tr = [a[7:] for a in args if a.startswith("travel=")]; al = [a[6:] for a in args if a.startswith("align=")]; wi = [a[7:] for a in args if a.startswith("window=")]; knobs = [a for a in args if "=" not in a] or list(ROWS); bad = [k for k in knobs if k not in ROWS]; assert not bad, f"no such knob: {bad}"; fails = n = 0; print(f"pot_units: {stamp()}" + (f", STUDY: travel {tr[0]} degrees" if tr else "") + (f", STUDY: knob set at {al[0]}" if al else ""), flush=True)
    for k in knobs:
        script, amps, env = ROWS[k]; amps = int(n_[0]) if n_ else amps
        with tempfile.TemporaryDirectory() as d:
            e = {a: v for a, v in os.environ.items() if not a.startswith(("CONF_", "TOT_", "TRAVEL", "ANCHOR", "SET_ERR", "PRES_", "CRV", "ALIGN", "PICK", "DRAW_", "LVL_", "TONE_", "XS_"))}
            r = subprocess.run([sys.executable, os.path.join(HERE, script), str(amps)], env=e | BASE | env | dict(OUTJ=d + "/o.json") | (dict(TRAVEL_DEG=tr[0]) if tr else {}) | (dict(ALIGN=al[0], ANCHOR="0") if al else {}) | (dict(PICK=wi[0].split(":")[0], PICK_MODS=wi[0].split(":")[1]) if wi else {}), capture_output=True, text=True)
            if r.returncode or not os.path.exists(d + "/o.json"): fails += 1; n += 1; print(f"  FAIL  {k}: did not run: {(r.stderr.strip().splitlines() or ['no output'])[-1]}", flush=True); continue
            rows = json.load(open(d + "/o.json"))["rows"]
        for q in rows:
            n += 1; ok = q["pass_"]; fails += not ok
            print(f"  {'PASS' if ok else 'FAIL'}  {q['row']}: {q['worst_p95_db']:.3f} dB at {q['at']:g}" + (f" (95 % range {q['boot90'][0]:.3f} to {q['boot90'][1]:.3f})" if "boot90" in q else "") + f", {q['units']} amps", flush=True)
    print(f"pot_units: {n} rows, {fails} FAIL ({stamp()}" + (", STUDY: " + " ".join(a for a in args if "=" in a) if tr or al or wi else "") + ")"); return 1 if fails else 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
