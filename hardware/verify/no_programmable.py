"""no_programmable.py: the amp ships no controller (2026-12-09: no MCU, no digital pots; every curve from standard parts and
trimmers). FAILs if the BOM or the netlist contains a digital pot, a microcontroller, a DAC, an ADC, a digitally set gain or any other
programmable part, found two ways:
  - by part-number family (FAMILIES below: Microchip MCP4xxx pots and DACs, Analog Devices AD5xxx / AD8400 pots, TI PGA23xx / TPL0
    / DACxxxx / ADSxxxx, Renesas X9C / ISL22-23, Maxim DS1xxx / MAX54xx pots, AVR / PIC / STM32 / ESP32 / RP2040 / MSP430 MCUs,
    EEPROM, CPLD / FPGA), in every part-number and description field of bom_parts.py's tables and the generated hardware/BOM.md;
  - by class (CLASSES below: a BOM group or section named Controller / MCU / Digital, and the words microcontroller, firmware,
    digital pot, codec, DSP board, and MCU, DAC, ADC, SPI, I2C in capitals only, in a row's class, rating or role), in the same places;
  - DSP boards and codecs (Daisy Seed, AK4556, PCM3060, WM8731) are families too;
and in the netlist (rhythm.netlist at the defaults and with discrete=1): any element or comment line naming one.
A hit in a part-number field, a BOM group or section, a model element's stand-in part, or a netlist element line FAILs; one in a
description, note or netlist comment is listed for REVIEW (history notes name parts that are gone). Every hit is printed with where
it is. 74HC / CD40 logic is reported too (it exists here only to serve a controller).
ALLOWED: an explicit list (ALLOW below), one entry per part with its scope and reason, printed as ALLOWED with the reason, exit
status unaffected; everything not on it still FAILs. For Clay's 2026-12-09 ruling on effects chips; empty on UH-20.

usage: no_programmable.py [--quiet]   exit 1 on any FAIL
"""
import os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, "../spice"))
FAMILIES = [r"MCP4[0-9]{1,2}[A-Z0-9]*", r"MCP41HV\w*", r"AD5[0-9]{3}\w*", r"AD84[0-9]{2}\w*", r"PGA23[0-9]{2}\w*", r"PGA4311\w*",
            r"TPL0[0-9]{3}\w*", r"DAC[0-9]{3,4}\w*", r"ADS[0-9]{3,4}\w*", r"X9C[0-9]{3}\w*", r"ISL2[23][0-9]{3}\w*", r"DS1[0-9]{3}\w*",
            r"MAX54[0-9]{2}\w*", r"AT ?MEGA\w*", r"ATTINY\w*", r"ATXMEGA\w*", r"PIC1[0-9]F\w*", r"PIC32\w*", r"STM32\w*", r"ESP32\w*",
            r"RP2040\w*", r"MSP430\w*", r"24LC[0-9]+\w*", r"EPM[0-9]+\w*", r"ICE40\w*", r"XC[0-9]S\w*",
            r"Daisy\s+Seed\w*", r"AK4556\w*", r"PCM3060\w*", r"WM8731\w*"]   # DSP boards and codecs (from Hanwell's copy, 2026-12-16)
LOGIC = [r"74HC[0-9]+\w*", r"SN74\w+", r"CD40[0-9]{2}\w*"]
CLASSES = [r"\bcontroller\b", r"\bmicrocontroller\b", r"\bfirmware\b", r"\bdigital[- ]pots?\b", r"\bdigitally set\b",
           r"\bcodecs?\b", r"\bDSP board\b"]
ACRONYMS = [r"\bMCU\b", r"\bDAC\b", r"\bADC\b", r"\bSPI\b", r"\bI2C\b"]   # in capitals only: a lower-case node such as "dac" is not one
# (found by Hanwell's copy, 2026-12-16)
FAM = re.compile(r"\b(" + "|".join(FAMILIES) + r")\b", re.I)
LOG = re.compile(r"\b(" + "|".join(LOGIC) + r")\b", re.I)
CLS = re.compile("|".join(CLASSES), re.I)
ACR = re.compile("|".join(ACRONYMS))
# The allow-list: one entry per part, (part regex, scope: a regex the hit's place or line must match, reason with its ruling and date).
# A hit it matches is printed as ALLOWED with the reason and does not change the exit status; anything not on it still FAILs. The
# ruling it serves is Clay's of 2026-12-09, "for effects we can have a chip": a chip only for a time-based effect that genuinely needs
# one, each entry justified. UH-20 has no effects DSP, so its list is empty.
ALLOW = []
def allowed(what, where, text):
    for pat, scope, why in ALLOW:
        if re.fullmatch(pat, what, re.I) and (re.search(scope, where) or re.search(scope, text)): return why
    return None
hits = []
def scan(where, text, field):
    """field: 'part' (a part number, a model's stand-in or an element line: FAIL on a family or a class word), 'class' (a BOM group or
    section: FAIL on a class word), 'text' (a description, note or comment: listed for review, not failed, since history notes name
    parts that are gone)"""
    st = "REVIEW" if field == "text" else "FAIL"
    if field in ("part", "text"):
        for m in FAM.finditer(text): hits.append((st, "part family", m.group(0), where, text))
        for m in LOG.finditer(text): hits.append((st, "logic for a controller", m.group(0), where, text))
    for m in CLS.finditer(text): hits.append((st, "class", m.group(0), where, text))
    for m in ACR.finditer(text): hits.append((st, "class", m.group(0), where, text))

import bom_parts as BP
def walk(obj, path, field="text"):
    if isinstance(obj, str): scan(path, obj, field)
    elif isinstance(obj, dict):
        for k, v in obj.items(): walk(v, f"{path}[{k!r}]", field)
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj): walk(v, f"{path}[{i}]", field)
for r_i, r in enumerate(getattr(BP, "EXTRA", [])):   # (group, qty, maker, part number, rating, role)
    walk(r[0], f"EXTRA[{r_i}] group", "class"); walk(r[3], f"EXTRA[{r_i}] part number", "part")
    for k in (2, 4, 5): walk(r[k] if len(r) > k else "", f"EXTRA[{r_i}][{k}]", "text")
for k, v in getattr(BP, "PARTS", {}).items():          # ref -> (maker, part number, rating, note)
    walk(v[1], f"PARTS[{k}] part number", "part"); walk([v[0]] + list(v[2:]), f"PARTS[{k}]", "text")
for r_i, r in enumerate(getattr(BP, "MODEL_ONLY", [])):  # (refs, what the model element stands for: its part)
    walk(r[1], f"MODEL_ONLY[{r_i}] {r[0]}", "part")
for k, v in getattr(BP, "SUPPLY_PINS", {}).items(): walk(k, f"SUPPLY_PINS key", "part"); walk(v, f"SUPPLY_PINS[{k}]", "text")
for r_i, r in enumerate(getattr(BP, "SUPPLIED_ICS", [])): walk(r[0], f"SUPPLIED_ICS[{r_i}] part number", "part"); walk(list(r[1:]), f"SUPPLIED_ICS[{r_i}]", "text")
bom_md = os.path.join(H, "..", "BOM.md")
for i, line in enumerate(open(bom_md), 1):
    if line.startswith("## "): scan(f"BOM.md:{i} section", line.strip(), "class")
    elif line.startswith("| ") and not line.startswith("| ref"):
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) >= 7: scan(f"BOM.md:{i} part number", c[4], "part"); scan(f"BOM.md:{i}", " | ".join(c[:4] + c[5:]), "text")
        else: scan(f"BOM.md:{i}", line.strip(), "text")
import rhythm
KN = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=5, sag=0)
for lab, extra in (("defaults", {}), ("discrete=1", {"discrete": 1})):
    try: net = rhythm.netlist(0.0, {**KN, **extra}, "/dev/null")
    except SystemExit as e: print(f"  note: netlist {lab} not built ({e})"); continue
    for i, line in enumerate(net.splitlines(), 1):
        com = line.lstrip().startswith("*")
        scan(f"netlist[{lab}]:{i}{' (comment)' if com else ''}", line.strip(), "text" if com else "part")

# (2026-12-16, the lead: the check must not depend on the BOM's wording) every netlist element whose value moves with a front-panel
# control must be declared as an analog control: its PARTS part number or its MODEL_ONLY stand-in names a pot module (P11 / module /
# trimmer / switch) and no programmable family. Anything that moves with a knob and is not so declared FAILs, whatever the BOM says:
# a law realised as a plain resistor whose value only firmware could set is a programmable part too.
ANALOG = re.compile(r"\bP11[AS]?\b|\bmodules?\b|\btrimmer\b|\b3296\w*|\bswitch(?:ed)?\b", re.I)
def _els(kn):
    d = {}; ctl = False
    for line in rhythm.netlist(0.0, kn, "/dev/null").splitlines():
        t = line.strip(); lo = t.lower()
        if lo.startswith(".control"): ctl = True
        if lo.startswith(".endc"): ctl = False; continue
        if ctl: continue   # (2026-12-16, C3 build) the .control block is measurement (wrdata's probe list), not an element
        if t and t[0] not in "*.+": d[t.split()[0].upper()] = t
    return d
def _decl(el):
    out = []
    pr = getattr(BP, "PARTS", {})
    for k, v in pr.items():
        if k.upper() == el: out.append(f"PARTS[{k}] {v[1]}")
    for r in getattr(BP, "MODEL_ONLY", []):
        if el in [x.upper() for x in r[0]]: out.append(f"MODEL_ONLY {r[0]} {r[1]}")
    for k in getattr(BP, "SWITCHED", {}):
        if k.upper() == el: out.append(f"SWITCHED[{k}] switch")
    return out
KNOBS = [k for k in KN]
try:
    base = _els(KN); moved = {}
    for k in KNOBS:
        for v in (0.0, 2.5, 7.5, 10.0):
            if v == KN[k]: continue
            try: o = _els({**KN, k: v})
            except SystemExit: continue
            for el, t in base.items():
                if el in o and o[el] != t: moved.setdefault(el, set()).add(k)
    for el, ks in sorted(moved.items()):
        d = _decl(el)
        txt = " || ".join(d)
        where = f"netlist[setting-dependent {el}, moves with {','.join(sorted(ks))}]"
        if not d: hits.append(("FAIL", "undeclared control element", el, where, "no PARTS / MODEL_ONLY / SWITCHED entry"))
        elif FAM.search(txt): hits.append(("FAIL", "programmable control", el, where, txt[:300]))
        elif not ANALOG.search(txt): hits.append(("FAIL", "control without a pot module", el, where, txt[:300]))
except SystemExit as e:
    print(f"  note: control scan not built ({e})")

seen, rows = set(), []
for h in hits:
    k = (h[1], h[2].upper(), h[3])
    if k not in seen: seen.add(k); rows.append(h)
quiet = "--quiet" in sys.argv
by, al = {}, {}
for st, kind, what, where, text in rows:
    why = allowed(what, where, text)
    if why: al.setdefault((kind, what.upper(), why), []).append((where, text)); continue
    by.setdefault((st, kind, what.upper()), []).append((where, text))
nf = len({k for k in by if k[0] == "FAIL"}); nr = len(by) - nf
print(f"no_programmable: {len(rows)} hits; {nf} distinct FAIL, {nr} distinct REVIEW (named in descriptions / comments only)")
for (st, kind, what), places in sorted(by.items()):
    print(f"  {st:6s} {kind:24s} {what:22s} {len(places):3d} place(s); first: {places[0][0]}")
    if not quiet:
        for where, text in places[:6]: print(f"          {where}: {text[:150]}")
for (kind, what, why), places in sorted(al.items()):
    print(f"  ALLOWED {kind:23s} {what:22s} {len(places):3d} place(s): {why}")
    if not quiet:
        for where, text in places[:6]: print(f"          {where}: {text[:150]}")
print(f"no_programmable: {nf} FAIL, {nr} REVIEW, {len(al)} ALLOWED")
sys.exit(1 if nf else 0)
