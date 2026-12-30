"""pres_noise.py: the speaker's idle noise with PRÄSENZ's plain-pot gang B (2026-12-13) against v0.5 final's digital-pot shelf
(embedded below as built), on rhythm.py's netlist with clip_noise.py's noise model (the op-amps' and gain blocks' voltage noise as
resistors at their inputs; the guitar 10k + 3 H). At the spec's base (the reference tone, Volume 5), its crunch and lead contexts and Volume 0 / 8 / 10 on the base, Presence 0 / 2.5 / 5 /
7.5 / 10: output noise (dBV, unweighted and A-weighted) and, as the signal-to-noise measure, the noise referred to the input jack
(ngspice's inoise: output noise over the gain, so a change in the signal's level is already taken out). Gang A is the same law in both
(the same resistance), and gang C sits after the speaker, on the REC path, outside this netlist.
    python3 hardware/verify/pres_noise.py   (build hardware/verify/build.sh first)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, json, math
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, "..", "..")
sys.path.insert(0, H); import clip_noise as CN
rhythm = CN.rhythm
def old_presence_shelf(pres):
    """v0.5 final (696c017) as built: four MCP41HV51-103 rheostats in two cascaded stages, both always in circuit (bom_parts: "built in
    cascade (the unused one's rheostats at zero scale)"): the boost stage (SHP, non-inverting, Rf + (Rg + 10 nF)) and the buffered cut
    network (R1 then R2 + 10 nF to ground, SHQ). Its netlist wrote only the active stage (a 0 V probe at 5), which leaves one or both
    op-amps' noise out; here both are in, the idle one's rheostats at zero scale (its 75 ohm wiper; the boost stage a follower, the cut
    network a 75 ohm series leg)"""
    q = min(max(10 * pres, 0), 10); dbv = 6 * (q - 5) / 5; C = 10e-9; O = rhythm.OPA2134; RW = 75.0
    A = 10 ** (abs(dbv) / 20); t = 1 / (2 * math.pi * 2000 * math.sqrt(A))
    rf, rg, r1, r2 = RW, 5.6e3, RW, 5.6e3   # idle: zero scale (rg / r2 at the flat codes' value; they hang on 10 nF and carry nothing)
    if dbv > 0: rg = t / C; rf = rg * (A - 1)
    elif dbv < 0: r2 = t / C; r1 = t * A / C - r2
    return (f"{rhythm.opamp('SHP', 'b3b', 'V(psn)', 'psb', rhythm.aol.gbw(O), O['sr'], -13.5, 13.5, 0.5)}\nRPF psb psn {max(rf, RW):.6g}\nRPG psn psc {rg:.6g}\nCPG psc 0 {C:.6g}\n"
            f"RPS1 psb psm {max(r1, RW):.6g}\nRPS2 psm psd {r2:.6g}\nCPC psd 0 {C:.6g}\n{rhythm.opamp('SHQ', 'psm', 'V(b3s)', 'b3s', rhythm.aol.gbw(O), O['sr'], -13.5, 13.5, 0.5)}")
def old_presence_shelf_written(pres):   # v0.5 final's netlist as written: the active stage only, a 0 V probe at 5
    q = min(max(10 * pres, 0), 10); dbv = 6 * (q - 5) / 5
    if dbv == 0: return "VSH b3s b3b 0"
    A = 10 ** (abs(dbv) / 20); t = 1 / (2 * math.pi * 2000 * math.sqrt(A)); C = 10e-9; O = rhythm.OPA2134
    if dbv > 0:
        Rg = t / C; Rf = Rg * (A - 1)
        return f"{rhythm.opamp('SHP', 'b3b', 'V(psn)', 'b3s', rhythm.aol.gbw(O), O['sr'], -13.5, 13.5, 0.5)}\nRPF b3s psn {Rf:.6g}\nRPG psn psc {Rg:.6g}\nCPG psc 0 {C:.6g}"
    R2 = t / C; R1 = t * A / C - R2
    return f"RPS1 b3b psm {R1:.6g}\nRPS2 psm psc {R2:.6g}\nCPC psc 0 {C:.6g}\n{rhythm.opamp('SHQ', 'psm', 'V(b3s)', 'b3s', rhythm.aol.gbw(O), O['sr'], -13.5, 13.5, 0.5)}"
def measure(name, panel):
    v, _ = CN.run(name, panel); f = v["frequency"]; A = CN.aweight(f)
    return dict(out=CN.dbv(CN.integ(f, v["onoise_spectrum"])), out_a=CN.dbv(CN.integ(f, v["onoise_spectrum"], A)),
                ein_a=CN.dbv(CN.integ(f, v["inoise_spectrum"], A)), ein=CN.dbv(CN.integ(f, v["inoise_spectrum"])))
if __name__ == "__main__":
    spec = json.load(open(os.path.join(ROOT, "tests", "sanity", "uh20.json")))
    ctx = [(c["name"], c["knobs"]) for c in spec["contexts"] if c.get("role") in ("clean", "crunch", "lead")] + [(f"volume {v:g}", dict(volume=v)) for v in (0, 8, 10)]   # DESIGN (Method): Volume 0 / 5 (the base) / 8 / 10 and the crunch
    new_shelf = rhythm.presence_shelf; res = {}
    print("context | Presence | A-weighted output noise, dBV: v0.5 final as written / as built -> plain pots | referred to the input (A), dBV: as written / as built -> plain pots | SNR change against as built (dB)")
    for cn, kn in ctx:
        for q in (0, 2.5, 5, 7.5, 10):
            panel = dict(spec.get("fixed", {})); panel.update(spec["base"]); panel.update(kn); panel["presence"] = q; panel.setdefault("sag", 0)
            panel = {("jubilee" if a == "clip" else a): float(b) for a, b in panel.items() if a != "output"}
            tag = f"{cn}_{q}".replace(" ", "_").replace(",", ""); r = {}
            for lab, fn in (("written", old_presence_shelf_written), ("built", old_presence_shelf), ("new", new_shelf)):
                rhythm.presence_shelf = fn
                try: r[lab] = measure(f"{lab}_{tag}", panel)
                finally: rhythm.presence_shelf = new_shelf
            res[f"{cn}|{q}"] = r; w, b, n = r["written"], r["built"], r["new"]
            print(f"{cn} | {q:g} | {w['out_a']:.2f} / {b['out_a']:.2f} -> {n['out_a']:.2f} | {w['ein_a']:.2f} / {b['ein_a']:.2f} -> {n['ein_a']:.2f} | {b['ein_a'] - n['ein_a']:+.2f}", flush=True)
    json.dump(res, open(os.path.join(CN.W, "pres_noise.json"), "w"), indent=1); print("json:", os.path.join(CN.W, "pres_noise.json"))
