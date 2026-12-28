"""ratings.py [out=DIR] [limit=0.8] [tree=DIR] [whole=0] [list=1]: every capacitor, diode, transistor and chip of the amp against its voltage rating, and every resistor against its power rating, at 132 V mains.

Two registered decks, every node saved: the supply, protection and speaker switch alone (spice/power.py block=1) at 132 V with no load margin taken off (reservoirs +20 %)
through power-on, a DC fault of each sign and a mains loss; and the whole amp at 132 V, everything on 10, a 1 V chord (its own supply), from power-on through a mains loss, and
through a quick off and on (0.8 s). Per part: the largest voltage each
way after time zero, both decks. The rating is the part's DC working voltage in bom_parts.py (a diode's repetitive reverse voltage); a polar capacitor also fails when it is reversed by
more than 1 V. FAIL: a part over its rating, a polar capacitor reversed, a part with no rating found, and a case left out (whole=0): nothing is skipped in silence. A part
over the limit (80 % of a voltage, 60 % of a power) but inside its rating is listed. Prints each, then one summary line; exits 1 on any FAIL.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys
import scratch
import numpy as np
A = dict(a.split("=", 1) for a in sys.argv[1:]); H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(os.path.expanduser(A.get("tree", os.path.join(H, "../.."))), "hardware/spice")
sys.path.insert(0, S); os.chdir(S)
import ngrun, power, bom_parts as BP
OUT = os.path.expanduser(A.get("out", scratch.folder(prefix="ratings_"))); os.makedirs(OUT, exist_ok=True); LIM = float(A.get("limit", 0.8))
HI = dict(rest_v=1.0); KC = dict(corner="res+20,mains132", lm3886q="low")
KN = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=0, sag=0)


# references the parts list gives only in words: (rated volts, polar, part)
NAMED = {**{f"DBR{i}": (200.0, False, "GBU8D (one of the bridge's four)") for i in "1234"}, "CRP": (63.0, True, "381LQ682M063K042"), "CRN": (63.0, True, "381LQ682M063K042"),
         "CHUP": (50.0, True, "381LQ153M050K452"), "CHUN": (50.0, True, "381LQ153M050K452"), **{d: (200.0, False, "1N5402G") for d in ("DHUP", "DHPA", "DHPB", "DHUN", "DHNA", "DHNB")},
         "DG1": (75.0, False, "BAV199,215"), "DG2": (75.0, False, "BAV199,215"), "DGR1": (100.0, False, "BAV99LT1G"), "DGR2": (100.0, False, "BAV99LT1G"),
         "CGX": (63.0, False, "MKS2C034701A00KSSD"),
         **{f"CP1{c}": (100.0, False, "FG28C0G2A102JNT06") for c in "HMNK"}, "CPL": (100.0, False, "FG28C0G2A102JNT06"),
         **{d: (6.0, False, "VO617A's LED (VR 6 V)") for d in ("DHPL", "DHNL", "DB3")}}
NOT_PARTS = {"CMES": "the speaker's own mechanics", "DM8": "the LM3886's pin 8, inside the chip", "CLM": "the LM3886 model's own integrator"}


def rating(ref):
    """(volts, polar, part) from the parts list"""
    if ref in NAMED: return NAMED[ref]
    txt = None
    if ref in BP.PARTS: p = BP.PARTS[ref]; part, txt = p[1], p[2]
    else:
        for x in BP.EXTRA:
            if re.search(rf"\b{ref}\b", x[5]) and re.search(r"\b\d+(\.\d+)? ?V\b|DO-35", x[4]) and re.search(r"\d ?[unp]F\b|film" if ref[0] == "C" else r"diode|DO-35|DO-41|DO-201|rectifier|TVS|film", x[4]): part, txt = x[3], x[4]; break
    if txt is None or "TBD" in part and not re.search(r"\d+ V", part + txt): return None
    if part.startswith("TLHR"): return 6.0, False, part            # an LED's reverse voltage (data sheet 6 V)
    v = [float(q) for q in re.findall(r"(\d+(?:\.\d+)?) ?V(?:dc| DC)?\b", (part if "TBD" in part else "") + " " + txt)]
    return (min(v[:2]) if "63 / 100" in txt else v[0], bool(re.match(r"EEU|381LQ", part)), part) if v else None


# transistors by model card: (what, between which pins, volts); the pins in SPICE's order
Q_ = {"BC846B": (65, 80, 6), "BC856B": (65, 80, 5), "Q2N5551": (160, 180, 6), "TCETQ": (80, 80, 7)}      # VCEO, VCBO, VEBO: BC846 / BC856 (onsemi), 2N5551, VO617A p. 3
J_ = {"J4393": 40.0, "J177": 30.0, "J201": 40.0, "J111": 35.0}                                           # gate-drain and gate-source
CHIP = [("LM3886", "rp", "rn", 94.0, "94 V with no signal, 84 V with (SNAS091C p. 3)"), ("LM317 headroom", "rph", "vhr", 40.0, "SNVSAC2A p. 5"), ("LM317 18 V", "rph", "dd", 40.0, "the same"),
        ("LM317 +15 V", "rph", "vcc15", 40.0, "the same"), ("LM317 pair", "rph", "vp", 40.0, "the same"), ("LM337 -15 V", "vee15", "rnh", 40.0, "SLVS047L p. 4"),
        ("LM337 pair", "vn", "rnh", 40.0, "the same"), ("OPA2197, LM393B on +/-15 V", "vcc15", "vee15", 38.0, "the LM393B's 38 V (SLCS005AH); the OPA2197's 40 V")]
MODELS_OF = ("SPKSW", "VOM1271")


def watts(ref):
    """a resistor's power rating from the parts list, W"""
    t = BP.PARTS[ref][2] if ref in BP.PARTS else next((x[4] for x in BP.EXTRA if re.search(rf"\b{ref}\b", x[5]) and re.search(r"\d ?W\b", x[4])), None)
    m = t and re.search(r"(\d+)/(\d+) ?W\b|(\d+(?:\.\d+)?) ?W\b", t)
    return None if not m else float(m.group(1)) / float(m.group(2)) if m.group(1) else float(m.group(3))


PLAY = 1.09   # A rms in the speaker, everything on 10 and Sag 0, 1 V at 110 Hz, 132 V: the engine (10.5 W); the netlist has to play within 1.5 dB of it
def run(tag, n, tend, tp=None, play=None):
    """one deck: per pair of nodes its largest and least voltage after power-on, and per resistor its mean power over the last 0.4 s (before tp, the event, if given).
    play: the speaker's A rms in that time, within 1.5 dB, or the run stops here: a muted amp has nothing over its rating"""
    tp = tp or tend
    f = os.path.join(OUT, tag); els = {}; pw = {}
    top = re.sub(r"^\.subckt.*?^\.ends[^\n]*$", "", n.split("\n.control")[0], flags=re.S | re.M | re.I)   # the parts themselves; a subcircuit's insides are its model
    if "XSPK" in top: els["CGX"] = ("xspk.g", "xspk.s", ""); els["MA (CSD19536) D-S"] = ("out", "xspk.s", 100.0); els["MB (CSD19536) D-S"] = ("spk", "xspk.s", 100.0); els["MA, MB G-S"] = ("xspk.g", "xspk.s", 20.0)
    for l in top.splitlines():
        w = l.split()
        if re.match(r"^[CD][A-Z0-9_]* ", l) and w[0] not in els: els[w[0]] = (w[1], w[2], w[3])
        elif l[:1] == "Q" and w[4] in Q_:
            c, b, e = w[1:4]; a = Q_[w[4]]; els[f"{w[0]} ({w[4]}) C-E"] = (c, e, a[0]); els[f"{w[0]} ({w[4]}) C-B"] = (c, b, a[1]); els[f"{w[0]} ({w[4]}) E-B"] = (e, b, float(a[2]) * (1 if w[4] != "BC856B" else -1))
        elif l[:1] == "J" and any(w[4].startswith(k) for k in J_):
            v = next(J_[k] for k in J_ if w[4].startswith(k)); els[f"{w[0]} ({w[4]}) G-D"] = (w[2], w[1], v); els[f"{w[0]} ({w[4]}) G-S"] = (w[2], w[3], v)
        elif re.match(r"^R[A-Z0-9_]* \S+ \S+ [\d.e+-]+(k|meg|m)?$", l, re.I):
            m = re.match(r"([\d.e+-]+)(k|meg|m)?$", w[3], re.I); pw[w[0]] = (w[1], w[2], float(m.group(1)) * {"": 1, "k": 1e3, "meg": 1e6, "m": 1e-3}[(m.group(2) or "").lower()])
    nodes_in = set(re.findall(r"\S+", re.sub(r"^\*[^\n]*$", "", top.lower(), flags=re.M)))
    for nm, a, b, v, _ in CHIP:
        if a in nodes_in and b in nodes_in: els[nm] = (a, b, v)
    V = lambda a, b: f"v({a})" if b == "0" else f"-v({b})" if a == "0" else f"v({a})-v({b})"
    nodes = sorted({x for e in list(els.values()) + list(pw.values()) for x in e[:2] if x != "0"}); c = [".control", "save " + " ".join(f"v({x})" for x in nodes), "run"]; K = list(els); P = list(pw)
    for k, e in enumerate(K): c += [f"let z={V(*els[e][:2])}", f"let hi{k}=vecmax(z)", f"let lo{k}=vecmin(z)", f"print hi{k} lo{k}"]
    for k, r in enumerate(P): c += [f"let z={V(*pw[r][:2])}", f"let q=z*z/{pw[r][2]:g}", f"meas tran pp{k} AVG q from={tp - 0.4:g} to={tp:g}"]   # meas weighs by time; mean() counts the solver's points, which crowd where the signal moves fast
    n = re.sub(r"\.control\n.*?\.endc", lambda m: "\n".join(c + [".endc"]), n, count=1, flags=re.S)
    open(f + ".cir", "w").write(n); r = ngrun.run(f + ".cir", nice=10, quiet=True); print("  " + r.ngrun_stamp, flush=True)
    g = {m.group(1): float(m.group(2)) for m in re.finditer(r"^((?:hi|lo|pp)\d+)\s+=\s+(\S+)", r.stdout, re.M)}
    lv = (g[f"pp{P.index('RSPK')}"] / pw["RSPK"][2]) ** 0.5 if "RSPK" in pw else 0.0; print(f"  {tag}: {lv:.3f} A rms in the speaker before the event" + (f" ({play:g} asked, {20 * np.log10(max(lv, 1e-9) / play):+.2f} dB)" if play else ""), flush=True)
    if play and abs(20 * np.log10(max(lv, 1e-9) / play)) > 1.5: sys.exit(f"ratings: {tag}: the amp does not play as it should: NO RESULT. 1 FAIL")
    return {K[k]: (g[f"hi{k}"], g[f"lo{k}"], els[K[k]][2]) for k in range(len(K))}, {P[k]: g[f"pp{k}"] for k in range(len(P))}


res = {}; power_ = {}
def add(tag, rp):
    for k, (hi, lo, m) in rp[0].items():
        o = res.get(k, (-1e9, 1e9, m, "", "")); res[k] = (max(o[0], hi), min(o[1], lo), m, tag if hi > o[0] else o[3], tag if lo < o[1] else o[4])
    for k, p in rp[1].items():
        if p > power_.get(k, (-1, ""))[0]: power_[k] = (p, tag)


for tag, ev, tend in (("on and loss", dict(toff=7.5), 8.3), ("fault +", dict(fault=(7.0, 35.0)), 7.5), ("fault -", dict(fault=(7.0, -35.0)), 7.5), ("rest", {}, 7.4)):
    n = power.deck(dict(KN, **KC), os.path.join(OUT, "x"), block=True, **HI, **ev); add(tag, run(re.sub(r"\W+", "_", tag), re.sub(r"\.tran [^\n]*", f".tran 50u {tend:g} 0 50u uic", n, count=1), tend))
if A.get("whole", "1") == "1":
    kn = dict(KN, **KC, volume=10, treble=10, middle=10, bass=10, presence=10, jubilee=10, master=10, drive=10, sag=0)
    for tag, ev, tend in (("whole amp, all 10, on, play and loss", dict(toff=7.0), 8.5), ("whole amp, all 10, quick off and on", dict(drop=(7.0, 0.8)), 10.0)):
        n = power.deck(kn, os.path.join(OUT, "x"), sig=(1.0, 110.0, 0.5, 1e9), **HI, **ev); add(tag, run(re.sub(r"\W+", "_", tag), re.sub(r"\.tran [^\n]*", f".tran 50u {tend:g} 0 50u uic", n, count=1), tend, 7.0, PLAY))
rows = []; zen = []; top = []; bad = []
if A.get("whole", "1") != "1": bad.append("the whole amp was left out (whole=0)"); rows.append((9, "  FAIL  " + bad[-1]))
for k, (hi, lo, m, th, tl) in sorted(res.items()):
    if A.get("list") and k not in NOT_PARTS: print(f"    {k} -> {rating(k)}")
    if k.startswith("D") and "BZX" in m.upper(): zen.append(k); continue   # a zener's working voltage is its own
    if k in NOT_PARTS: continue
    if isinstance(m, float) or isinstance(m, int):   # a transistor's or a chip's pair of pins
        u = max(hi, -lo) if not k.endswith("E-B") else max(hi * np.sign(m), -lo * np.sign(m) if m < 0 else 0); vr = abs(m)
        if k.startswith("Q") and k.endswith("E-B"): u = max(hi if m > 0 else -lo, 0)   # its reverse direction only
        top.append((u / vr, f"{k} {u:.1f} of {vr:g} V"))
        if u > vr: bad.append(k)
        if u / vr >= LIM: rows.append((u / vr, f"  {k:32s} {u:6.1f} V of {vr:g} V = {100 * u / vr:.0f} %"))
        continue
    r = rating(k)
    if r is None: bad.append(k); rows.append((9, f"  NO RATING FOUND  {k} ({m}): {lo:+.1f} .. {hi:+.1f} V")); continue
    vr, pol, part = r; u = -lo if k.startswith("D") else max(hi, -lo); w = tl if k.startswith("D") or -lo > hi else th; rev = pol and min(hi, -lo) > 1.0; top.append((u / vr, f"{k} {u:.1f} of {vr:g} V"))
    if u > vr or rev: bad.append(k)
    if u / vr >= LIM or rev: rows.append((u / vr, f"  {k:7s} {part:28s} {u:6.1f} V of {vr:g} V = {100 * u / vr:.0f} %  ({w})" + ("; REVERSED by %.1f V" % min(hi, -lo) if rev else "")))
nor = []; hot = []
for k, (p, tag) in sorted(power_.items()):
    w = watts(k)
    if w is None: nor += [k] if p > 0.05 else []; continue
    hot.append((p / w, f"{k} {p:.2f} of {w:g} W"))
    if p > w: bad.append(k)
    if p / w >= 0.6: rows.append((p / w, f"  {k:7s} {p:.3f} W of {w:g} W = {100 * p / w:.0f} %  ({tag})"))
for _, t in sorted(rows, reverse=True): print(t)
print("  hottest resistors: " + ", ".join(f"{t} ({100 * f:.0f} %)" for f, t in sorted(hot, reverse=True)[:8]) + (f"; over 0.05 W with no rating found (windings, the speaker, model parts): {', '.join(nor)}" if nor else ""))
print("  nearest: " + ", ".join(f"{t} ({100 * f:.0f} %)" for f, t in sorted(top, reverse=True)[:8]))
print(f"ratings: {len(res)} voltages (capacitors, diodes, transistors, chips), {len(power_)} resistors ({len(zen)} zeners and {sum(k in NOT_PARTS for k in res)} model-only elements left out); {len(rows)} at or over {100 * LIM:.0f} % of a voltage or 60 % of a power rating, or unmatched; {len(bad)} FAIL"); sys.exit(1 if bad else 0)
