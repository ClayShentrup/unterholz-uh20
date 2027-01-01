"""bom.py: the bill of materials generated from rhythm.py's netlist, so it cannot drift from the schematic.

    python3 hardware/spice/bom.py > hardware/BOM.md

It writes the netlist at several knob settings (with the Drive stage in, every shelf active, HELL and TIEF both ways). A part whose
value is the same in all of them is a fixed part. A part whose value moves is a pot or a digital pot, listed with its range. The
orderable part behind each reference comes from bom_parts.py (PARTS); the netlist's model artefacts (op-amp macros, behavioural
sources, probes, wiper and speaker models) are listed with the parts they stand for (MODEL_ONLY), and the parts the netlist does not
model (supply, jacks, switches, the controller, the cab simulator, ...) after them (EXTRA). The script fails if a netlist element is in
neither PARTS nor MODEL_ONLY, so a new element cannot be left out."""
import os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rhythm, bom_parts as BP
BASE = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=0, sag=0, reverb=0)
SETTINGS = [dict(BASE, drive=9.5, jubilee=5, bass=10, presence=10, sag=5, reverb=5, treble=0, middle=10, bright=1, shift=1), dict(BASE, drive=3, jubilee=10, bass=0, presence=0, sag=10, reverb=10, volume=8, treble=10, middle=0),
            dict(BASE, drive=10, jubilee=2, bass=7, presence=7, reverb=0, volume=10, master=10, bright=1, shift=1), dict(BASE, drive=6, jubilee=7.5, bass=2.5, presence=2.5, reverb=7.5, volume=3, master=3)]
UNIT = {"Meg": 1e6, "G": 1e9, "k": 1e3, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "": 1.0}
TMP = os.path.join(os.environ.get("TMPDIR", "/tmp"), "_bom_unused.txt")
# (2026-12-13, the pots as built; LAUT and SUMME 2026-12-14) the level, tone and Sag controls: plain P11A pot modules on each knob's shaft, specific tapers made to the
# laws in pots.py (the engine's Engine::Pots); their taper tables are in DESIGN.md, "The tone pots as built"
TONE_POTS = [
    ("HÖHEN (RT1 / RT2)", "1 P11A module, 25k, specific taper: a divider", "the share below the wiper t = (6^p - 1) / 5, p = PCHIP through rotation 0 / 2.5 / 5 / 7.5 / 10 -> 0 / 3.00 / 5.75 / 8.05 / 10 (tenths)"),
    ("MITTEN (RM)", "1 P11A module, 2.5k, specific taper: a rheostat", "R = 2.5k (4.5^p - 1) / 3.5, p = PCHIP through rotation 0 / 2.5 / 5 / 7.5 / 8.2334 / 10 -> 0 / 1.70 / 3.35 / 6.90 / 8.2334 / 10 (tenths)"),
    ("TIEFEN (RB, RTBB, RTBC)", "3 P11A modules on one shaft: the stack's 15k rheostat; the shelf's 21.5k boost and 50k cut elements, each with a conductive land over its idle half",
     "RB = 25k (0.1752 x + 0.4248 (2000^x - 1) / 1999), x the rotation 0..1; Rb = 21.5k u^1.5 above Bass 5.1 (u = (Bass - 5.1) / 4.9); Rc = 50k v^2 below it (v = (5.1 - Bass) / 5.1)"),
    ("LAUT (RVS, RV1 / RV2, RVM1 / RVM2, RBT)", "3 modules on one shaft (2026-12-15, topology B): a 71.3k P11S (cermet) level module behind RVS (21.3k, 0.1 %), its wiper on a 2.2M P11S mute module's CW lug (specific taper, a land over 2-100 %), and the bass trim's 1M P11S rheostat (LA)",
     "level: the share below the wiper volumeLaw(x) / volumeLaw(1), x the rotation 0..1 (the engine's law: 40 dB exponential to 7.5, easing to -3 dB at 10); mute: pots.laut_mute_share below 0.2 (the 10k mute's ratio into 10k, as a 2.2M track into 100k), 1 above; trim: DESIGN's LA table"),
    ("SUMME (RMS, RM1 / RM2, RMM1 / RMM2)", "2 P11A modules on one shaft: a 57.5k level module behind RMS (42.2k, 0.1 %), and a 100k mute module (the makeup stage's input bias)", "level: the share below the wiper masterLaw(x) / masterLaw(1): LAUT's law to 8.5, then 2.5 easing to 1.2 dB per unit over 8.5..8.75 (-4.79 dB at 10); mute: pots.mute_share"),
    ("DURCHHANG (RDHA / RDHB in blocks.py)", "1 P11A module, 100k, specific taper: a divider (no switch)", "ratio: the PCHIP through Sag 0 / 2.5 / 5 / 7.5 / 10 -> 0 / 0.35 / 0.65 / 0.85 / 1 (pots.sag_frac); at its CCW end the wiper's 2 ohm, 2e-5 of the droop"),
    ("HALL (RREV2, RREV1A / RREV1B)", "1 off-the-shelf dual-gang 10k linear pot (Alpha RV16 dual B10K, 2 ohm ends)", "gang 2 shunts the 499 ohm return feed to ground (2 + 10k x); gang 1 divides rvt -> rvw into RMXR (10k) at SHQ's virtual ground: -120.6 dB off-isolation at 0, natural pseudo-log rise across 0..10"),
]
def val(s):
    m = re.match(r"^([-+0-9.eE]+)(Meg|G|k|m|u|n|p)?$", s)
    return float(m.group(1)) * UNIT[m.group(2) or ""] if m else None
def eng(x, unit):
    for f, p in ((1e9, "G"), (1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p")):
        if abs(x) >= f * 0.999: return f"{x / f:.4g} {p}{unit}"
    return f"{x:.3g} {unit}"
def elements(kn):
    """every element of the netlist at kn: name -> (kind, node a, node b, value or model)"""
    out = {}; inside = 0
    for line in rhythm.netlist(0.1, kn, TMP).splitlines():
        t = line.split()
        if t and t[0].lower() == ".subckt": inside += 1   # (combo-ss) a subcircuit's body is its model, not the board's parts
        if t and t[0].lower() == ".ends": inside -= 1; continue
        if inside or not t or t[0][0] in "*.+" or t[0] in ("run", "wrdata"): continue
        n = t[0]; k = n[0].upper()
        if k in "RC" and len(t) >= 4: out[n] = (k, t[1], t[2], val(t[3]))
        elif k == "J" and len(t) >= 5: out[n] = ("J", t[1], t[2], t[4])
        elif k == "X" and len(t) >= 5 and "j" in t[-1].lower(): out[n] = ("J", t[1], t[2], t[-1])   # a JFET as a subcircuit (rhythm.jm)
        elif k == "D" and len(t) >= 4: out[n] = ("D", t[1], t[2], t[3])
        else: out[n] = (k, t[1] if len(t) > 1 else "", t[2] if len(t) > 2 else "", None)
    return out
def cell(s): return str(s).replace("|", "/")
if __name__ == "__main__":
    sets = [elements(kn) for kn in SETTINGS]
    names = sorted(set().union(*sets))
    model = {n: i for i, (ns, _) in enumerate(BP.MODEL_ONLY) for n in ns}
    missing = [n for n in names if n not in BP.PARTS and n not in model]
    every = names + sorted(elements(BASE))   # the coverage check also sees the defaults (Presence 5: gang B's bypass probe)
    stale = [n for n in list(BP.PARTS) + list(model) if n not in every]
    missing += [n for n in every if n not in BP.PARTS and n not in model and n not in missing]
    if missing or stale: sys.exit(f"bom.py: netlist elements without a part or model entry: {missing}; entries not in the netlist: {stale}")
    rows = collections.OrderedDict((k, []) for k in "JDRC")
    for n in names:
        if n in model: continue
        present = [s[n] for s in sets if n in s]; k = present[0][0]
        if k in "RC":
            vs = [p[3] for p in present if p[3] is not None]; lo, hi = min(vs), max(vs); unit = "Ω" if k == "R" else "F"
            if n in BP.SWITCHED: v = f"{eng(BP.SWITCHED[n][0], unit)} ({BP.SWITCHED[n][1]})"
            else: v = eng(lo, unit) if hi - lo <= 1e-9 * max(abs(hi), 1e-30) else f"variable, {eng(lo, unit)} to {eng(hi, unit)} across the settings (a pot)"
        else: v = present[0][3]
        rows[k].append((n, present[0][1], present[0][2], v, len(present) < len(sets)))
    print("# UH-20 bill of materials (generated)\n\nGenerated by `hardware/spice/bom.py` from `hardware/spice/rhythm.py`'s netlist and the part numbers in")
    print("`hardware/spice/bom_parts.py`; do not edit by hand. Every part of the rhythm channel, Clip, Drive and power section as simulated,")
    print("with the orderable part behind it. Parts marked * are only present at some settings (a switch). A pot appears as its two legs")
    print("(two variable resistors). For a JFET the nodes are drain and gate. Part numbers were checked on")
    print("2026-12-03 (bom_parts.py says where the evidence was thin). Op-amps, supplies and references are behavioural in the netlist: they")
    print("are listed under \"Model elements\" with the parts they stand for, and everything the netlist does not model is under \"Off-netlist parts\".\n")
    for k, title in (("J", "JFETs"), ("D", "Diodes and LEDs"), ("R", "Resistors"), ("C", "Capacitors")):
        print(f"## {title} ({len(rows[k])})\n\n| ref | nodes | value | manufacturer | part number | rating | note |\n|---|---|---|---|---|---|---|")
        for n, a, b, v, opt in rows[k]:
            m, pn, rt, note = BP.PARTS[n]
            print(f"| {n}{' *' if opt else ''} | {a}, {b} | {v} | {cell(m or '')} | {cell(pn)} | {cell(rt)} | {cell(note)} |")
        print()
    print("## Model elements and the parts they stand for\n\nThe netlist's op-amps are macros (B<name> the output, B<name>I and B<name>W the integrator and its")
    print("anti-wind-up, C<name> the 1 nF integrator capacitor) or ideal gain blocks (E<name>); supplies, references and the controller's")
    print("outputs are sources; zero-volt sources are probes. None of these is a part as written.\n\n| netlist elements | the real part(s) |\n|---|---|")
    for ns, what in BP.MODEL_ONLY:
        if any(n in every for n in ns): print(f"| {', '.join(n for n in ns if n in every)} | {cell(what)} |")
    print()
    print("## Level, tone and Sag controls: pot modules made to their laws\n\nThe LAUT, SUMME, HÖHEN, MITTEN, TIEFEN and DURCHHANG knobs are plain pots: Vishay P11A conductive-plastic modules")
    print("(up to seven on a shaft) with specific tapers, ordered at +/-10 % total and +/-3 % taper conformity, 2 ohm end resistance. Their")
    print("taper tables, the stock networks that were rejected and the Monte Carlo over these tolerances are in DESIGN.md, \"The tone pots as built\"")
    print("and \"LAUT and SUMME on plain pots\".\n")
    print("| control | parts | law |\n|---|---|---|")
    for c, parts_, law in TONE_POTS: print(f"| {c} | {parts_} | {law} |")
    print()
    print("## PRÄSENZ: one shaft of four P11A modules (2026-12-13, plain pots)\n")
    print("Vishay Sfernice P11A modules (conductive plastic, 12.5 mm modular), all on the Presence shaft, 2 ohm at each end of a track:")
    print("gang A (RPR, behind RPRS 57.6 ohm in the global feedback's presence leg) a 10k specific-taper module as a rheostat; gang B")
    print("(RPW1 / RPW2, the preamp's Baxandall treble stage) a 4.7k linear (taper A) module; gang C (the REC tilt stage, Off-netlist parts)")
    print("two 4.7k linear modules, the second wired the other way round. The linear modules' wiper sits at 1 - knob / 10 from their stage's")
    print("input end. Gang A's part spec: the resistance between the wiper and the CW end as a percentage of the total, against rotation as")
    print("a percentage of electrical travel (0 % = knob 0, fully CCW), smooth and monotone between the points (the engine's")
    print("PresPots::trackA, the v0.5 final law less the 57.6 ohm and the end); taper conformity +/-3 % of the local value, total +/-10 %")
    print("(required, measured at incoming inspection; hardware/verify/pres_pots_mc.py gives what the tolerances do).\n")
    print("| rotation | gang A (10 kΩ): wiper–CW |\n|---|---|")
    # 5 % steps to 90 %, then 1 % (and 99.5 %): the law's last tenth (its 60 ohm floor's curve) needs the finer points; a monotone cubic
    # through these is within 0.033 dB (third octaves, the feedback leg as 1 / beta) of the law over the whole travel, 5 % steps alone 0.94 dB
    for x in [i / 20 for i in range(19)] + [0.91 + 0.01 * i for i in range(9)] + [0.995, 1.0]:
        print(f"| {100 * x:.1f} % | {100 * rhythm.presence_track_a(x):.3f} % |")
    print()
    print("## Off-netlist parts\n\nParts the hardware needs that rhythm.py does not model: the supply, the power amp's own parts, the op-amp packages,")
    print("the panel, the REC path's cab simulator (designed from the engine's filter targets on E96 values) and decoupling.")
    print("\"TBD\" rows are blocks DESIGN.md describes but has not yet put into parts.\n" if any("TBD" in str(r[3]) for r in BP.EXTRA) else "")
    print("| group | qty | manufacturer | part number | rating | what and where |\n|---|---|---|---|---|---|")
    for g, q, m, pn, rt, what in BP.EXTRA: print(f"| {g} | {q} | {cell(m or '')} | {cell(pn)} | {cell(rt)} | {cell(what)} |")
    print()
