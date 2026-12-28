"""part_check.py [deck=FILE.cir] [out=DIR] [table=FILE.md]: the stand-in models the power-off and protection rows rest on, against their data sheets (R073).

One line a figure: what the model does on a bench built from the deck's own model text, what the sheet says (table or figure, page), the band allowed, PASS or FAIL. Only the figures
those rows use: the regulators' dropout and least load, the LM3886's supply current, mute pin, output swing and under-voltage condition, the LM393B's output, supply and delay, the
reference, the optocouplers and the switch driver. Without deck= it builds UH-20's own power deck; any amp's deck with the same subcircuit or element names works, and a part the deck
does not hold is skipped by name. The last line counts every other stand-in in the deck as "not validated: n parts", so nothing passes unseen.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys
import scratch
import numpy as np
A = dict(a.split("=", 1) for a in sys.argv[1:]); H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, "../spice"); sys.path.insert(0, S)
OUT = os.path.expanduser(A.get("out", scratch.folder(prefix="part_"))); os.makedirs(OUT, exist_ok=True); CWD = os.getcwd()
import ngrun
if A.get("deck"): D = open(os.path.expanduser(A["deck"])).read()
else:
    os.chdir(S); import power
    D = power.deck(dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=0, sag=0), os.path.join(OUT, "x"), toff=7.0, rest_v=1.0)
SUB = {m.group(1).upper(): m.group(0) for m in re.finditer(r"^\.subckt (\S+).*?^\.ends[^\n]*$", D, re.S | re.M | re.I)}
MOD = {m.group(1).upper(): m.group(0) for m in re.finditer(r"^\.model (\S+)[^\n]*(?:\n\+[^\n]*)*", D, re.M | re.I)}
TOP = re.sub(r"^\.subckt.*?^\.ends[^\n]*$", "", D, flags=re.S | re.M | re.I); rows = []; done = set()


def ng(tag, body, ctl):
    """one bench; the printed scalars, by name"""
    f = os.path.join(OUT, tag + ".cir"); open(f, "w").write(f"* part_check {tag}\n{body}\n.control\n{ctl}\n.endc\n.end\n"); r = ngrun.run(f, nice=10, quiet=True)
    return {m.group(1).lower(): float(m.group(2)) for m in re.finditer(r"^\s*(\w+)\s*=\s*([-+.\deE]+)", r.stdout, re.M)}


def row(part, fig, model, unit, lo, hi, sheet):
    ok = lo <= model <= hi; rows.append((part, fig, f"{model:.4g} {unit}", f"{lo:g} to {hi:g} {unit}", sheet, "PASS" if ok else "FAIL"))


def element(name): m = re.search(rf"^{name} [^\n]*$", TOP, re.M); return m.group(0) if m else None


# the regulators: behavioural sources, min(set, V(in) - dropout)
P317 = "SNVSAC2A p. 7, Fig. 4: 1.3 to 1.8 V at 20 to 200 mA, 0 to 70 C; the model may drop out sooner, not later"
P337 = "SLVS047L p. 4: 2.5 V least input-output difference recommended; p. 5: the reference is specified from 3 V"
for ref, node, ps in (("BHR", "vhr", 1), ("BDD", "dd", 1), ("BVCC15", "vcc15", 1), ("BRGP", "vp", 1), ("BVEE15", "vee15", -1), ("BRGN", "vn", -1)):
    e = element(ref)
    if not e: rows.append((("LM317 " if ps > 0 else "LM337 ") + ref[1:], "dropout", "not in the deck", "-", "a figure that is no longer looked at is not a pass", "FAIL")); continue
    rail = re.search(r"V\((r[pn]h?)\)", e).group(1); r = ng(ref, f"{e}\nR1 {node} 0 10k\nV1 {rail} 0 DC {ps * 10}" + (f"\nVADJ {'badp' if ps > 0 else 'badn'} 0 DC {ps * 13.75}" if ref.startswith("BRG") else ""), f"op\nlet d=abs(v({rail}))-abs(v({node}))\nprint d")
    row(("LM317 " if ps > 0 else "LM337 ") + ref[1:], "dropout", r["d"], "V", *((1.8, 2.5) if ps > 0 else (2.5, 3.5)), P317 if ps > 0 else P337); done.add(ref)
try:
    import supply
    for k, v in supply.REST_LOAD.items():
        if "LM317" in k or "LM337" in k:
            i = sum(x for _, x in v); lm = "LM317" if "LM317" in k else "LM337"
            row(lm + " " + k.split(" (")[0], "its load at rest, over the part's least load", i, "mA", *((10, 1500, "SNVSAC2A p. 6: least load 3.5 mA typ, 10 mA max") if lm == "LM317" else (5, 1500, "SLVS047L p. 5: least load 2.5 mA typ, 5 mA max at 40 V")))
except ImportError: pass
if element("BLMQ"):   # the LM3886
    e = element("BLMQ")
    for v, lo, hi, s in ((28, 45, 85, "SNAS091C p. 4: 50 mA typ, 85 max at +/-28 V"), (12, 33, 43, "SNAS091C p. 9, Fig. 6: 37 mA at +/-12 V, times 50 / 45 (the table over the figure at +/-28 V)"), (4, 0, 1, "the same figure: nothing under about +/-8 V")):
        r = ng(f"lmq{v}", f"{e}\nV1 rp 0 {v}\nV2 rn 0 -{v}", "op\nlet i=-i(v1)*1e3\nprint i"); row("LM3886", f"supply current at +/-{v} V", r["i"], "mA", lo, hi, s)
    done.add("BLMQ")
if element("BLMM"):
    b = "\n".join([element("VM8"), element("DM8"), element("VI8"), MOD["DPIN8"], element("BLMM")])
    r = ng("m8", b + "\nI8 m8p x DC 0.5m\nVX x 0 -30", "op\nlet p=v(m8p)\nlet a=db(v(lmm))\nprint p\nprint a"); row("LM3886", "pin 8 at 0.5 mA", r["p"], "V", -2.7, -2.5, "SNAS091C p. 17, eq. 1: 2.6 V below ground"); row("LM3886", "gain at 0.5 mA out of pin 8", r["a"], "dB", -1, 0, "SNAS091C p. 4: mute off above 0.5 mA; Fig. 44")
    r = ng("m8o", b + "\nR8 m8p 0 1g", "op\nlet a=-db(v(lmm))\nprint a"); row("LM3886", "mute attenuation, pin 8 open", r["a"], "dB", 80, 115, "SNAS091C p. 4: 115 dB typ, 80 min"); done |= {"BLMM", "VM8", "DM8"}
if element("BOUT"):
    m = re.search(r"V\(rp\)-([\d.]+)", element("BOUT")); row("LM3886", "output's distance to either rail", float(m.group(1)), "V", 2.0, 4.0, "SNAS091C p. 4: 1.6 V (+) and 2.5 V (-) typ at 100 mA, 3.0 max; p. 22: 4 V at full output")
    g = re.search(r"^BLMI \S+ \S+ I=([\d.e+-]+)\*tanh\(([\d.e+-]+)", TOP, re.M)
    if g: row("LM3886", "slew rate", float(g.group(1)) / 1e-9 / 1e6, "V/us", 8, 19, "SNAS091C p. 4: 19 typ, 8 min"); row("LM3886", "gain-bandwidth", float(g.group(1)) * float(g.group(2)) / 1e-9 / 2 / np.pi / 1e6, "MHz", 2, 8.01, "SNAS091C p. 4: 8 typ, 2 min"); done |= {"BLMI", "BOUT", "BLMW"}
for n in ("LM393BX", "P1LM393"):   # the comparators
    if n not in SUB: continue
    b = SUB[n] + f"\nVC vcc 0 15\nVE vee 0 -15\nX1 p n vcc vee o {n}\n"
    r = ng(n + "_vol", b + "VP p 0 -1\nVN n 0 0\nI1 0 o 4m\nRO o 0 1meg", "op\nlet v=(v(o)+15)*1e3\nprint v"); row("LM393B " + n, "output low at 4 mA", r["v"], "mV", 60, 400, "SLCS005AH p. 6: 110 mV typ, 400 max")
    r = ng(n + "_iol", b + "VP p 0 -1\nVN n 0 0\nV1 o vee 1.5", "op\nlet i=-i(v1)*1e3\nprint i"); row("LM393B " + n, "output current at 1.5 V", r["i"], "mA", 6, 21, "SLCS005AH p. 6: 21 mA typ, 6 min")
    r = ng(n + "_t", b + "RP vcc o 5.1k\nVN n 0 0\nVP p 0 PULSE(0.1 -0.005 1u 1n 1n 50u 100u)", ".options reltol=1e-4\ntran 5n 20u\nmeas tran t1 when v(o)=0 fall=1\nlet d=(t1-1u)*1e9\nprint d"); row("LM393B " + n, "delay, 5 mV overdrive", r["d"], "ns", 0, 1000, "SLCS005AH p. 7: 1000 ns; under 0.1 % of the 38 ms and 1.3 ms it sits in")
    r = ng(n + "_vs", SUB[n] + f"\nVC vcc 0 DC 3\nX1 p n vcc 0 o {n}\nRP vcc o 10k\nVP p 0 0.1\nVN n 0 0.5", "op\nlet v=v(o)\nprint v"); row("LM393B " + n, "works at a 3 V supply: output low", r["v"], "V", 0, 0.4, "SLCS005AH p. 4: 2 to 36 V"); done.add(n)
for n in ("LM4040X25", "P1LM4040"):   # the references
    if n not in SUB: continue
    for i, lo, hi, s in ((100e-6, 2.495, 2.505, "SNOS633N: grade B 2.5 V +/-5 mV at 100 uA, 25 C (the corners take +/-21 mV)"), (2.66e-3, 2.4975, 2.509, "SNOS633N p. 6: +0.8 mV max to 1 mA, 2.5 mV typ and 8 max from 1 to 15 mA"), (8.3e-3, 2.4975, 2.509, "the same")):
        r = ng(f"{n}_{i * 1e6:.0f}", SUB[n] + f"\nI1 0 k {i}\nX1 k 0 {n}", "op\nlet v=v(k)\nprint v"); row("LM4040-2.5 " + n, f"voltage at {i * 1e3:g} mA", r["v"], "V", lo, hi, s)
    r = ng(n + "_min", SUB[n] + f"\nI1 0 k 75u\nX1 k 0 {n}", "op\nlet v=v(k)\nprint v"); row("LM4040-2.5 " + n, "in regulation at 75 uA", r["v"], "V", 2.49, 2.51, "SNOS633N p. 6: least cathode current 45 uA typ, 75 max; the feeds give 2.7 and 8.3 mA"); done.add(n)
if "TCETLED" in MOD:   # the optocouplers: the LED, and the phototransistor's base source
    for i, lo, hi, s in ((60e-3, 1.0, 1.65, "VO617A doc. 83430 rev. 2.8 p. 3: 1.35 V typ, 1.0 to 1.65 at 60 mA"),):
        r = ng(f"tcet{i * 1e3:.0f}", MOD["TCETLED"] + f"\nI1 0 a {i}\nD1 a 0 TCETLED", "op\nlet v=v(a)\nprint v"); row("VO617A LED", f"forward voltage at {i * 1e3:g} mA", r["v"], "V", lo, hi, s)
    q = re.search(r"^BB3 0 pb3 I=([\d.]+)/([\d.]+)\*", TOP, re.M)
    if q:
        b = "\n".join([MOD["TCETLED"], MOD["TCETQ"], f"V0 a k DC 0\nD1 k 0 TCETLED\nB1 0 pb I={q.group(1)}/{q.group(2)}*max(I(V0),0)\n"])
        r = ng("ctr", b + "Q1 c pb 0 TCETQ\nVC c 0 5\nI1 0 a 5m", "op\nlet x=-i(vc)/5m*100\nprint x"); row("VO617A", "transfer ratio at 5 mA, 5 V", r["x"], "%", 45, 100, "p. 4: VO617A-3 100 to 200 %; the model takes half the least, for heat and age")
        r = ng("sat", b + "Q1 c pb 0 TCETQ\nI2 0 c 1m\nRO c 0 10meg\nI1 0 a 5m", "op\nlet v=v(c)\nprint v"); row("VO617A", "saturation at 5 mA in, 1 mA out", r["v"], "V", 0, 0.4, "p. 3: 0.25 V typ, 0.4 max"); 
        r = ng("tcett", b + "Q1 c pb 0 TCETQ\nRC v c 100\nVC v 0 5\nI1 0 a PULSE(0 10m 1u 0.1u 0.1u 100u 200u)", "tran 20n 60u\nmeas tran t1 when v(c)=4.8 fall=1\nlet d=(t1-1u)*1e6\nprint d"); row("VO617A", "turn-on", r["d"], "us", 0, 9, "p. 4: 3 to 6 us on, 2.3 to 25 off; under 2 % of the 1.3 ms it sits in"); done |= {"BB3", "BHP", "BHN"}
if "VOM1271" in SUB:   # the switch's driver
    x = SUB["VOM1271"]
    for i, lo, hi, s in ((10e-3, 7.8, 8.9, "Vishay VOM1271 p. 2: 7.8 V min, 8.4 typ at 10 mA"), (20e-3, 7.8, 9.1, "the same: 8.7 V typ at 20 mA")):
        r = ng(f"voc{i * 1e3:.0f}", x + f"\nX1 a 0 p 0 VOM1271\nI1 0 a {i}\nR1 p 0 1g", "op\nlet v=v(p)\nprint v"); row("VOM1271", f"open voltage at {i * 1e3:g} mA", r["v"], "V", lo, hi, s)
    r = ng("isc", x + "\nX1 a 0 p 0 VOM1271\nI1 0 a 10m\nV1 p 0 0", "op\nlet i=-i(v1)*1e6\nprint i"); row("VOM1271", "short-circuit current at 10 mA", abs(r["i"]), "uA", 6, 15.5, "the same: 6 uA min, 15 typ"); done.add("VOM1271")
w = [max(len(str(r[i])) for r in rows) for i in range(6)]
for r in rows: print("  " + r[5] + "  " + "  ".join(str(c).ljust(w[i]) for i, c in enumerate(r[:4])) + "  " + r[4])
rest = sorted(n for n in SUB if n not in done) + sorted({m.group(1) for m in re.finditer(r"^\* (\w+): op-amp macro", D, re.M)} and {"the op-amps' behavioural macro"}) + (["Sag's drivers"] if element("BSASI") else [])
rest = [{"SPKSW": "SPKSW (two CSD19536KCS and their gate network)", "OPA": "OPA (Sag's LM317-class servo op-amp)"}.get(n, n) for n in rest] + [f"{n} (diode or transistor card)" for n in sorted(MOD) if n not in ("DPIN8", "TCETLED")]
f_ = sum(r[5] == "FAIL" for r in rows)
if A.get("table"):
    with open(os.path.join(CWD, os.path.expanduser(A["table"])), "w") as t:
        t.write("| part | figure | model | allowed | sheet | |\n|---|---|---|---|---|---|\n" + "".join("| " + " | ".join(r) + " |\n" for r in rows) + f"\nnot validated: {len(rest)} parts: {', '.join(rest)}\n")
print(f"not validated: {len(rest)} parts: {', '.join(rest)}")
print(f"part_check: {len(rows)} figures, {f_} FAIL")
sys.exit(1 if f_ else 0)
