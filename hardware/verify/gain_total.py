"""gain_total.py: a GATE on the small-signal gain model G_total (until c0, 2026-12-11, Clip's LED drive law used it: the LEDs' drive at Clip 10
was a fixed share of the amp's gain, LED_S G_total + LED_K dB; since c0 the drive is a fixed +6.4731 dB). The engine and the MCU compute G_total, the amp's small-signal gain at Clip 0 from the input jack
to the speaker, from the netlist's small-signal model at the pots' settings (UH20Engine.h acGain / gainTotalDb, printed by
hardware/verify/clip_ctl). This checks that model against ngspice's own .ac analysis of hardware/spice/rhythm.py's netlist (the macros):
per octave band (125 Hz .. 4 kHz, the bands G_total weights) and for the weighted total, at every clip_wide and clip_character context
on the spec's base and at 24 random settings (seeded: every knob, Bright, Shift, ANTRIEB across its switch). Exit 1 if any band is off by
more than BAND_DB or any total by more than TOTAL_DB.
    python3 hardware/verify/gain_total.py [--json PATH] [--jobs N]   (build hardware/verify/build.sh first)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, json, math, random, subprocess
import scratch
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..", "..")
sys.path.insert(0, os.path.join(H, "..", "spice")); import rhythm
sys.path.insert(0, H); from clip_noise import contexts
W = scratch.folder(prefix="gain_total_")
F = [125, 250, 500, 1000, 2000, 4000]; WT = [0.0490, 0.3580, 0.3922, 0.1658, 0.0311, 0.0039]   # the engine's STACK_F / STACK_W
BAND_DB, TOTAL_DB = 0.15, 0.08
KNOBS = ("volume", "treble", "middle", "bass", "presence", "master", "drive", "sag", "bright", "shift")
def engine(pn):
    out = subprocess.run([os.path.join(H, "clip_ctl")] + [f"{k}={float(pn[k])}" for k in KNOBS if k in pn] + ["clip=0"], check=True, capture_output=True, text=True).stdout
    return json.loads(out)
def spice(tag, pn):
    """|V(out) / V(in)| (dB) at F: the speaker over the input jack, ngspice .ac on the netlist at Clip 0"""
    f = os.path.join(W, tag)
    n = rhythm.netlist(0.1, dict(pn, jubilee=0.0), f + ".txt")
    n = re.sub(r"^VIN in 0 .*$", "VIN in 0 DC 0 AC 1", n, flags=re.M)
    n = re.sub(r"^\.tran .*$", f".ac oct 1 {F[0]} {F[-1]}", n, flags=re.M)
    n = re.sub(r"wrdata \S+ .*", f"wrdata {f}.txt vm(out)", n)
    open(f + ".cir", "w").write(n)
    ngrun.run(f + ".cir")
    rows = [list(map(float, l.split())) for l in open(f + ".txt") if l.strip()]
    if [round(r[0]) for r in rows] != F: raise SystemExit(f"{tag}: ngspice returned the bands {[r[0] for r in rows]}")
    return [20 * math.log10(r[1]) for r in rows]
def total(db): return 10 * math.log10(sum(w * 10 ** (d / 10) for w, d in zip(WT, db)) / sum(WT))
def settings():
    out = contexts()
    rng = random.Random(20261207)
    for i in range(24):
        pn = {k: round(rng.uniform(0, 10), 2) for k in ("volume", "treble", "middle", "bass", "presence", "master")}
        pn["volume"] = max(pn["volume"], 0.5); pn["master"] = max(pn["master"], 0.5)
        pn.update(drive=round(rng.choice([0, 0, rng.uniform(0, 10)]), 2), sag=0, bright=float(rng.random() < 0.3), shift=float(rng.random() < 0.3))
        out.append((f"random {i:02d}", pn))
    return out
def one(job):
    name, pn = job
    e = engine(pn); s = spice(re.sub(r"\W+", "_", name)[:80], pn)
    d = [a - b for a, b in zip(e["h_db"], s)]
    return dict(name=name, engine_db=e["h_db"], spice_db=s, band_err=max(abs(x) for x in d), total_err=abs(e["g_total_db"] - total(s)), g_total_db=e["g_total_db"])
def main():
    a = sys.argv[1:]; js = a[a.index("--json") + 1] if "--json" in a else None; jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 1   # (2026-12-16) was 4: one ngspice at a time unless asked
    with ThreadPoolExecutor(jobs) as ex: res = list(ex.map(one, settings()))
    bad = [r for r in res if r["band_err"] > BAND_DB or r["total_err"] > TOTAL_DB]
    for r in res: print(f"  {'FAIL' if r in bad else 'ok  '} {r['name'][:56]:56s} G_total {r['g_total_db']:6.2f} dB; worst band {r['band_err']:.3f} dB, total {r['total_err']:.3f} dB")
    wb = max(r["band_err"] for r in res); wt = max(r["total_err"] for r in res)
    print(f"gain_total: {len(res)} settings, worst band {wb:.3f} dB (limit {BAND_DB}), worst total {wt:.3f} dB (limit {TOTAL_DB}): {'FAIL' if bad else 'PASS'}")
    if js: json.dump(dict(results=res, worst_band_db=wb, worst_total_db=wt, band_limit_db=BAND_DB, total_limit_db=TOTAL_DB, pass_=not bad), open(js, "w"), indent=1)
    sys.exit(1 if bad else 0)
if __name__ == "__main__":
    main()
