"""tone_pots_ac.py: HÖHEN, MITTEN and TIEFEN as built (plain pot modules, hardware/spice/pots.py) in the engine against ngspice: the amp's
small-signal response, the input jack to the speaker at the octave bands 125 Hz - 4 kHz (the engine's acGain, printed by clip_ctl, and
ngspice's .ac on rhythm.py's netlist: gain_total.py's two sides), at each knob's 0 / 2.5 / 5 / 7.5 / 10 in the clean, crunch and lead
contexts, with the other two tone knobs at the reference and at their ends. With BASE=path/to/an older clip_ctl it also reports the
change against that engine (today's laws on the digital pots) at the same settings. Exit 1 if any band is off ngspice by more than
gain_total's BAND_DB (0.15 dB).
    python3 hardware/verify/tone_pots_ac.py [--json PATH]   (build hardware/verify/build.sh first)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, json, subprocess
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import gain_total as G
CTX = [("clean", dict(volume=5, master=7.8)), ("crunch", dict(volume=7.5, master=7.5)), ("lead", dict(volume=5, master=9.5, drive=8.876))]
REF = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, master=7.8, drive=0, sag=0, bright=0, shift=0)
def base_engine(pn):
    out = subprocess.run([os.environ["BASE"]] + [f"{k}={float(pn[k])}" for k in G.KNOBS if k in pn] + ["clip=0"], check=True, capture_output=True, text=True).stdout
    return json.loads(out)
def settings():
    for cn, c in CTX:
        for knob in ("treble", "middle", "bass"):
            others = [k for k in ("treble", "middle", "bass") if k != knob]
            for oname, o in [("ref", {})] + [(f"{k} {v:g}", {k: v}) for k in others for v in (0, 10)]:
                for v in (0, 2.5, 5, 7.5, 10):
                    yield (cn, knob, oname, v), dict(REF, **c, **o, **{knob: v})
def main():
    a = sys.argv[1:]; js = a[a.index("--json") + 1] if "--json" in a else None
    rows = []; worst = {}; wbase = {}
    for (cn, knob, oname, v), pn in settings():
        e = G.engine(pn)["h_db"]; s = G.spice(f"tp_{cn}_{knob}_{oname.replace(' ', '')}_{v:g}", pn)
        d = max(abs(x - y) for x, y in zip(e, s)); r = dict(context=cn, knob=knob, others=oname, value=v, engine_db=e, spice_db=s, err=d)
        if "BASE" in os.environ:
            b = base_engine(pn)["h_db"]; r["base_db"] = b; r["vs_base"] = max(abs(x - y) for x, y in zip(e, b))
            k2 = (knob, v); wbase[k2] = max(wbase.get(k2, 0), r["vs_base"])
        rows.append(r); worst[knob] = max(worst.get(knob, 0), d)
        print(f"  {cn:6s} {knob:6s} {v:4g} ({oname:9s}) engine - ngspice worst band {d:.3f} dB" + (f"; vs the old engine {r['vs_base']:.3f} dB" if "BASE" in os.environ else ""), flush=True)
    for k, w in worst.items(): print(f"{k}: engine against ngspice, worst band {w:.3f} dB (limit {G.BAND_DB})")
    if wbase:
        for (k, v), w in sorted(wbase.items()): print(f"  {k} {v:g}: against the old engine (digital pots), worst band {w:.3f} dB")
    bad = [r for r in rows if r["err"] > G.BAND_DB]
    print(f"tone_pots_ac: {len(rows)} settings, {'FAIL' if bad else 'PASS'}")
    if js: json.dump(dict(rows=rows, worst=worst, vs_base={f"{k} {v:g}": w for (k, v), w in wbase.items()}), open(js, "w"), indent=1)
    sys.exit(1 if bad else 0)
if __name__ == "__main__":
    main()
