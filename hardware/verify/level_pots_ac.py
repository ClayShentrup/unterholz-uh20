"""level_pots_ac.py: LAUT and SUMME as built (2026-12-14: 29.4k into a 71.3k specific-taper P11A module each, hardware/spice/pots.py
level_legs; the wiper on the module's end at 0) in the engine against ngspice: the amp's small-signal response, the input jack to the
speaker at the octave bands 125 Hz - 4 kHz (the engine's acGain, printed by clip_ctl, and ngspice's .ac on rhythm.py's netlist:
gain_total.py's two sides), at each knob's 0 / 0.05 / 0.1 / 0.2 / 1 / 2.5 / 5 / 7.5 / 10 in the clean, crunch and lead contexts (LAUT also with HELL on).
Knob 0 is the mute (both of the shaft's modules on their ends); 0..0.2 the mute module's track. With BASE=path/to/an older clip_ctl it also reports the change against that engine (the AD5292
legs and the J113 mutes) at the same settings. Exit 1 if any band is off ngspice by more than gain_total's BAND_DB (0.15 dB).
Also the low corners at Q2's gate: ngspice .ac from LAUT's level wiper (vw) to Q2's gate (g2), LAUT 0.2 / 5 / 7.5 / 10 (2026-12-15,
topology B: the mute module and the trim, 15 nF || (205 nF + r) into 100k, with no follower and no DC block between them).
    python3 hardware/verify/level_pots_ac.py [--json PATH]   (build hardware/verify/build.sh first)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, json, subprocess
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spice", "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import gain_total as G, re, math
import rhythm
CTX = [("clean", dict(volume=5, master=7.8)), ("crunch", dict(volume=7.5, master=7.5)), ("lead", dict(volume=5, master=9.5, drive=8.876))]
REF = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, master=7.8, drive=0, sag=0, bright=0, shift=0)
VALS = (0, 0.05, 0.1, 0.2, 1, 2.5, 5, 7.5, 10)   # 0..0.2: the mute modules' tracks
def base_engine(pn):
    out = subprocess.run([os.environ["BASE"]] + [f"{k}={float(pn[k])}" for k in G.KNOBS if k in pn] + ["clip=0"], check=True, capture_output=True, text=True).stdout
    return json.loads(out)
def settings():
    for cn, c in CTX:
        for knob, extra in (("volume", {}), ("volume", dict(bright=1)), ("master", {})):
            for v in VALS:
                yield (cn, knob + (" HELL" if extra else ""), v), dict(REF, **dict(c, **extra, **{knob: v}))
def lf(tag, pn):
    """|V(g2) / V(vw)| (dB) from 0.5 Hz to 2 kHz, 20 points a decade"""
    f = os.path.join(G.W, tag); n = rhythm.netlist(0.1, dict(pn, jubilee=0.0), f + ".txt")
    n = re.sub(r"^VIN in 0 .*$", "VIN in 0 DC 0 AC 1", n, flags=re.M); n = re.sub(r"^\.tran .*$", ".ac dec 20 0.5 2000", n, flags=re.M)
    n = re.sub(r"wrdata \S+ .*", f"let r = vm(g2) / vm(vw)\nwrdata {f}.txt r", n); open(f + ".cir", "w").write(n)
    ngrun.run(f + ".cir")
    rows = [list(map(float, l.split())) for l in open(f + ".txt") if l.strip()]
    return [r[0] for r in rows], [20 * math.log10(r[1]) for r in rows]
def corners():
    out = []
    for v in (0.2, 5, 7.5, 10):
        pn = dict(REF, volume=v); fr, a = lf(f"lf_{v:g}", pn)
        f3 = next((f for f, x in zip(fr, a) if x >= max(a) - 3), float("nan"))
        at = {f_: x - max(a) for f_, x in zip(fr, a) if any(abs(f_ - q) / q < 0.03 for q in (10, 20, 40, 82, 100))}
        print(f"  LAUT {v:g}: Q2's gate over the level wiper, -3 dB at {f3:.2f} Hz; " + ", ".join(f"{d:+.3f} dB at {f_:.3g} Hz" for f_, d in sorted(at.items())))
        out.append(dict(volume=v, f3=f3, rel_db={f"{f_:.3g}": d for f_, d in at.items()}))
    return out
def main():
    a = sys.argv[1:]; js = a[a.index("--json") + 1] if "--json" in a else None
    rows = []; worst = {}; wbase = {}
    for (cn, knob, v), pn in settings():
        e = G.engine(pn)["h_db"]; s = G.spice(f"lv_{cn}_{knob.replace(' ', '_')}_{v:g}", pn)
        d = max(abs(x - y) for x, y in zip(e, s)); r = dict(context=cn, knob=knob, value=v, engine_db=e, spice_db=s, err=d)
        if "BASE" in os.environ:
            b = base_engine(pn)["h_db"]; r["base_db"] = b; r["vs_base"] = max(abs(x - y) for x, y in zip(e, b))
            k2 = (knob, v); wbase[k2] = max(wbase.get(k2, 0), r["vs_base"])
        rows.append(r); worst[knob] = max(worst.get(knob, 0), d)
        print(f"  {cn:6s} {knob:11s} {v:4g}: speaker {max(e):7.2f} dB; engine - ngspice worst band {d:.4f} dB" + (f"; vs the old engine {r['vs_base']:.3f} dB (old {max(b):7.2f})" if "BASE" in os.environ else ""), flush=True)
    for k, w in worst.items(): print(f"{k}: engine against ngspice, worst band {w:.4f} dB (limit {G.BAND_DB})")
    lfc = corners()
    for (k, v), w in sorted(wbase.items()): print(f"  {k} {v:g}: against the old engine, worst band {w:.3f} dB")
    bad = [r for r in rows if r["err"] > G.BAND_DB]
    print(f"level_pots_ac: {len(rows)} settings, {'FAIL' if bad else 'PASS'}")
    if js: json.dump(dict(rows=rows, worst=worst, lf_corners=lfc, vs_base={f"{k} {v:g}": w for (k, v), w in wbase.items()}), open(js, "w"), indent=1)
    sys.exit(1 if bad else 0)
if __name__ == "__main__":
    main()
