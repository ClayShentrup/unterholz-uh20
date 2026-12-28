"""bom_check.py [tree=DIR] [list=1]: the netlist and the parts list against each other, both ways, by value.

The deck is the registered whole amp as parts (spice/power.py: supply, protection, speaker switch, the discrete blocks) at typical values; the channel's values also at bom.py's settings.
- Every R, C, D, Q, J, M and op-amp of the deck is a part of bom_parts.py (PARTS, or one row of EXTRA) or stands in INSIDE below with what it is the inside of.
- An EXTRA row names its parts: in square brackets at the end of its text, or else by the references of its own kind in the text. The quantity is their number. A part in two
  places fails, and so does a row that names nothing and does not say [not in the netlist] (regulators, the LM3886's outside parts, jacks, cab simulator, panel).
- An order code that carries a value must carry the netlist's: within 1.1 % for a resistor, 2.6 % for a capacitor.
- The op-amp halves are counted per pair of rails.
- Every behavioral or ideal source (B, V, E, F, G, H, I, S, T, L) stands in SOURCES or MODEL_ONLY with what it is; one that stands for a part names the part, and the parts list must hold it. (2026-12-24)
  No source may act by the clock, apart from the mains' own sine: a soft start with no part behind it (47 ohm until 0.5 s) had hidden in the transformer's expression.
Prints each finding, then one summary line. SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, collections
import scratch
A = dict(a.split("=", 1) for a in sys.argv[1:]); H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(os.path.expanduser(A.get("tree", os.path.join(H, "../.."))), "hardware/spice")
sys.path.insert(0, S); os.chdir(S)
import power, bom, bom_parts as BP
UN = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15, "": 1.0}


def num(s):
    m = re.match(r"^([-+]?[0-9.]+(?:e[-+]?\d+)?)(meg|[tgkmunpf])?[a-z]*$", s, re.I); return float(m[1]) * UN[(m[2] or "").lower()] if m else None


def iec(s):
    """'2K74' 2740, '249R' 249, '1M' 1e6, '4K7'"""
    m = re.match(r"^(\d+)([RKM])(\d*)$", s); return float(m[1] + "." + (m[3] or "0")) * {"R": 1, "K": 1e3, "M": 1e6}[m[2]] if m else None


def value(pn):
    """the value an order code carries (ohm or farad), None when the code carries none; a sum for parts in series"""
    if " + " in pn: v = [value(p) for p in pn.split(" + ")]; return sum(v) if all(v) else None
    for r in (r"^M[FB]R-\d+F[BTR]F52-(\w+)", r"^YR1B(\w+?)CC$", r"^FMP100\w*-(?:52-)?(\w+)$", r"^PR02 (\S+)"):
        m = re.match(r, pn)
        if m: t = m[1].upper(); return iec(t) if "PR02" not in r else num(m[1])
    m = re.match(r"^PR0[123]000(\d+)(\d)", pn)
    if m: return None if not re.match(r"^PR0[123]000\d{2}(\d{2,3})(\d)J", pn) else float(re.match(r"^PR0[123]000\d{2}(\d{2,3})(\d)J", pn)[1]) * 10 ** int(re.match(r"^PR0[123]000\d{2}(\d{2,3})(\d)J", pn)[2])
    m = re.match(r"^AC\d\d000\d\d(\d{3})(\d)J", pn)   # Vishay's: 7, 8, 9 are x 10^-3, -2, -1
    if m: return int(m[1]) * 10.0 ** (int(m[2]) - 10 if int(m[2]) > 6 else int(m[2]))
    m = re.match(r"^R(?:82|60)[A-Z]{2}(\d)(\d{3})", pn)
    if m: return float(m[2]) * 10 ** int(m[1]) * 1e-12
    m = re.match(r"^MK[PS]\d[A-Z](\d\d)(\d\d)", pn)
    if m: return int(m[2]) / 10 * 10 ** (int(m[1]) - 4) * 1e-6
    m = re.match(r"^FG\d\d(?:C0G|X7R)\d[A-Z](\d\d)(\d)", pn)
    if m: return int(m[1]) * 10 ** int(m[2]) * 1e-12
    m = re.match(r"^C3\d\dC(\d\d)(\d)[FGJ]", pn)   # KEMET GoldMax C0G
    if m: return int(m[1]) * 10 ** int(m[2]) * 1e-12
    m = re.match(r"^381LQ(\d\d)(\d)M", pn)
    if m: return int(m[1]) * 10 ** int(m[2]) * 1e-6
    m = re.match(r"^(?:EEU-FR|UES)\d[A-Z](\w{3})", pn)
    if m: t = m[1]; return (float(t.replace("R", ".")) if "R" in t else int(t[:2]) * 10 ** int(t[2])) * 1e-6
    return None


KN = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=5, master=7.8, drive=5, sag=5)
deck = power.deck(KN, os.path.join(scratch.folder(prefix="bomc_"), "x"))
els = {}; srcs = {}; sub = None; SUBS = ("SPKSW",)   # the switch's subcircuit is board parts; every other one is a model
for l in deck.split("\n.control")[0].splitlines():
    t = l.split()
    if not t: continue
    if t[0].lower() == ".subckt": sub = t[1].upper(); continue
    if t[0].lower() == ".ends": sub = None; continue
    if (not sub or sub in SUBS) and re.match(r"^[BVEFGHISTL]\w*$", t[0], re.I): srcs[t[0].upper()] = " ".join(t[1:])
    if sub and sub not in SUBS or not re.match(r"^[RCDQJMXZL]\w*$", t[0], re.I): continue
    k = t[0][0].upper(); els[t[0].upper()] = (k, num(t[3]) if k in "RCL" and len(t) > 3 else None, " ".join(t[1:7]))
ch = {}
for kn in bom.SETTINGS:
    for n, (k, a, b, v) in bom.elements(kn).items(): ch.setdefault(n.upper(), []).append(v)
INSIDE = {"DB3": "VO617A LED", "DFL": "VO617A LED", "DHPL": "VO617A LED", "DHNL": "VO617A LED", "RFPE": "VO617A transistor", "RHPE": "VO617A transistor", "RHNE": "VO617A transistor", "RB3PE": "VO617A transistor",
          "DM8": "LM3886 pin 8", "CLM": "LM3886", "RLMX": "LM3886", "RSAGP": "a numerical short", "RSAGN": "a numerical short"}
# source: (the part it stands for, or None, what it is)
SOURCES = {**dict.fromkeys(("BHR", "BDD", "BVCC15"), ("LM317AT/NOPB", "a + regulator on its live input")), "BVEE15": ("LM337KCSE3", "the -15 V regulator on its live input"),
           "BRGP": ("LM317AT/NOPB", "the pair's +15 V regulator on its set resistors"), "BRGN": ("LM337KCSE3", "the pair's -15 V regulator on its set resistors"),
           **dict.fromkeys(("BSA", "BSB"), ("AN-2225", "the transformer's EMF and its primary's resistance")), **dict.fromkeys(("BIP", "BIN"), ("LM3886T/NOPB", "the chip's signal current from each reservoir")),
           **dict.fromkeys(("BLMQ", "BLMM", "BLMI", "BLMW", "VM8", "VI8"), ("LM3886T/NOPB", "inside the chip")), **dict.fromkeys(("BIPH", "BINH"), (None, "the op-amps' and the regulators' rest currents, the sum of the parts' own")),
           **dict.fromkeys(("VFL", "BFP", "VB3L", "BB3"), ("VO617A-3", "an optocoupler's transfer")), "VLM25": ("LM4040C25", "the 2.5 V reference"),
           **dict.fromkeys(("VAP", "VAN", "VRC", "VGN"), (None, "0 V, a current's probe"))}
KIND = [(r"^(AC10|MF[BR]|YR1B|FMP|PR0|MR3|TBD)", "R"), (r"^(R82|R60|MK[PS]|FG|C3\d\dC|381LQ|EEU|UES)", "C"), (r"^(1N|BZX|SMCJ|GBU)", "D"), (r"^(BC8|2N|SSM|VO617)", "Q"), (r"^J1", "J"), (r"^CSD", "M"), (r"^(LM|LT|OPA|VOM)", "X")]
MANY = {"GBU8D": 4, "SMCJ43CA": 3, "LM393B": 2, "SSM2212": 2, "P11A module": 2}   # elements one package is drawn as
OPA = {("vhr", "vrn"): "VHR/-2.5", ("dd", "0"): "18", ("dd", "vee15"): "+18/-15", ("vcc15", "vee15"): "+/-15"}
if __name__ == "__main__":
    P = {k.upper(): v for k, v in BP.PARTS.items()}; MO = {m.upper() for ns, _ in BP.MODEL_ONLY for m in ns}; where = {}; fails = []; outside = []; nv = 0
    def same(n, v, pn):
        global nv
        w = value(pn)
        if w is None or v is None or n[0] not in "RC": return
        nv += 1
        if abs(v / w - 1) > (0.011 if n[0] == "R" else 0.026): fails.append(f"{n}: netlist {v:g}, parts list {pn} = {w:g}")
    for n, p in P.items():
        where[n] = p[1]; q = [v for v in ch.get(n, []) if isinstance(v, float)]
        if n not in els and n not in ch: fails.append(f"{n} ({p[1]}): in the parts list, not in the netlist")
        elif q and max(q) - min(q) < 1e-9 * max(q): same(n, q[0], p[1])
    serial = collections.defaultdict(float)
    for x in BP.EXTRA:
        if x[3] in ("OPA2197ID", "OPA2134PA"): continue   # counted by rail below
        pn, txt = x[3], x[5]; b = re.search(r"\[([^\]]*)\]$", txt); k = next((k for r, k in KIND if re.match(r, pn)), None); off = bool(b) and "not in the netlist" in b[1]
        r = [w for w in dict.fromkeys(re.findall(r"\b[A-Z][A-Z0-9]*\b", b[1] if b else txt)) if w in els and (b or w[0] == k)]
        if off: outside.append((x[1] - len(r), pn))
        if not r and not off: fails.append(f"{x[0]}: {pn} ({txt[:60]}) names no part of the netlist and does not say so")
        inside = bool(b) and b[1].startswith("in ")
        if r and not off and not inside and k and len(r) != x[1] * next((n for a, n in MANY.items() if pn.startswith(a)), 1): fails.append(f"{x[0]}: {pn}: quantity {x[1]}, names {', '.join(r)}")
        for w in r:
            if "in series" in txt or "RDF1, the" in txt or "RDF2, from" in txt or "RTX, from" in txt or "RTG, the" in txt: serial[w] += value(pn) or 0; where[w] = pn; continue   # two parts, one element
            if w in where and not inside: fails.append(f"{w}: listed twice ({where[w]}; {pn})")
            where[w] = pn
            if k in ("R", "C") and not inside: same(w, els[w][1], pn)
    for w, v in serial.items():
        if els[w][1] and v and w not in P: nv += 1; fails += [f"{w}: netlist {els[w][1]:g}, the parts in series {v:g}"] if abs(v / els[w][1] - 1) > 0.011 else []
    for e, (k, v, t) in els.items():
        if e in where or e in MO or e in INSIDE or k in "LZ" or k == "X" and re.search(r"OPA|SPKSW|LM4040|LM393", t): continue
        fails.append(f"{e} ({t}): in the netlist, not in the parts list")
    names = [x[3] for x in BP.EXTRA] + [p[1] for p in P.values()]
    for e, t in srcs.items():
        pn = SOURCES.get(e, (None,))[0]
        if e not in SOURCES and e not in MO: fails.append(f"{e} ({t[:60]}): a source in the netlist that nothing declares")
        elif pn and not any(str(n).startswith(pn) for n in names): fails.append(f"{e}: stands for {pn}, which the parts list does not hold")
        if re.search(r"\btime\b", t.replace("sin(2*pi*60*time)", "")): fails.append(f"{e}: acts by the clock ({t[:90]}): no part does that")
    fails += [f"{e}: declared as a source, not in the netlist" for e in SOURCES if e not in srcs]
    have = collections.Counter()
    for k, v, t in els.values():
        m = re.search(r" (\S+) (\S+) OPA197X", t)
        if m: have[OPA.get((m[1], m[2]), "?")] += 1
    want = collections.Counter(r for p, r, _ in BP.OPAMP_HALVES if p == "OPA2197ID")
    for r in sorted(set(have) | set(want)):
        if have[r] != want[r]: fails.append(f"OPA2197 halves on {r} V: netlist {have[r]}, parts list {want[r]}")
    if A.get("list"): print("  not in the netlist: " + ", ".join(f"{n} x {p[:24]}" for n, p in outside))
    for f in fails: print("  FAIL  " + f)
    print(f"bom_check: {len(els)} netlist elements and {len(srcs)} sources, {len(where)} matched to a part, {nv} values compared, {len(outside)} rows ({sum(n for n, _ in outside)} parts) outside the netlist: {len(fails)} FAIL"); sys.exit(1 if fails else 0)
