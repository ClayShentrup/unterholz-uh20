"""hiss_noise.py (2026-12-16, the audit of behavioural and ideal elements): exec'd by hiss.py after its inject().

audit(n) lists, mechanically, every V / I source, every B / E / G / F / H element and every X instance of the hiss netlist and says, for
each, what real part it stands for and whether its noise is counted; add(n, srcs) puts in the noise of every element the netlist writes as
an ideal source (op-amp blocks written as one expression, the regulators and references as DC sources), each from its part's data sheet,
as a resistor whose thermal noise is that density at 1 kHz (rescaled to the sheet's curve afterwards, as hiss3 does for the op-amps):
  - at an op-amp macro's + input (hiss.py's RENZ form) when the block is a macro with an input pair (B<NM>I),
  - at a block's output, in series (an E source of gain 1 driven by the noise resistor's open-circuit voltage) otherwise,
  - in series with each DC rail / reference.
guard(rows) fails (SystemExit) when any element on the signal path is neither counted nor marked out of the path.
Densities in V/rtHz; "typical" where the sheet gives only that."""
import re, numpy as np
_KB4 = 4 * 1.380649e-23 * 300.15
def _th(r): return np.sqrt(_KB4 * r)
def _loglog(pts):
    """a density through the sheet's points (f, nV/rtHz), log-log, flat beyond the ends"""
    f0 = np.log10([p[0] for p in pts]); e0 = np.log10([p[1] * 1e-9 for p in pts])
    return lambda f: 10 ** np.interp(np.log10(np.maximum(np.asarray(f, float), 1e-3)), f0, e0)
# the parts' en (typical; TI SBOS737C p7: OPA2197 10.5 / 5.5 nV at 100 Hz / 1 kHz, VCM below (V+) - 3 V; SBOS901C p6: OPA1655 11.8 / 4.3 / 2.9
# at 100 Hz / 1 kHz / 10 kHz; SBOS058B p7: OPA2134 8 nV at 1 kHz, the only figure in the table; SBOS498F p7: OPA2140 8 / 5.8 / 5.1 at 10 / 100 / 1k)
EN197 = _loglog([(100, 10.5), (1e3, 5.5)])
EN1655 = _loglog([(100, 11.8), (1e3, 4.3), (1e4, 2.9)])
EN2134 = _loglog([(1e3, 8.0)])
EN2140 = _loglog([(10, 8.0), (100, 5.8), (1e3, 5.1)])
# PGA2311 (TI SBOS218D p5): output noise 2.5 uVrms typ (4 max) over 10 Hz-20 kHz at gain 0 dB, VIN = AGND; no figure against gain.
# Taken as its output noise at every gain, flat: 17.7 nV/rtHz (PGA_HI=1: scaled by the gain above 0 dB, the other bound)
PGA0 = 2.5e-6 / np.sqrt(20e3 - 10)
# LM317A / LM337 (SLVS044Z, SLVS047L): RMS output noise 0.003 % of VOUT, 10 Hz-10 kHz, typical. With the 10 uF adjust bypass (BOM) the
# reference's noise reaches the output at unity above a few Hz: 0.003 % x 1.25 V over 10 kHz, flat (labelled: typical, bypass assumed)
REG = 3e-5 * 1.25 / np.sqrt(10e3 - 10)
def _clip_gains(n):
    m = re.search(r"^BCL co 0 V=.*?([0-9.]+)\*V\(cip\)", n, flags=re.M); g1 = float(m.group(1)) if m else None
    m = re.search(r"^BREF b1c 0 V=\(V\(cl\)-V\(vbf\)\)\*([0-9.]+(?:e[+-]?[0-9]+)?)", n, flags=re.M); g2 = float(m.group(1)) if m else None
    return g1, g2
def _bcl_out(g1, hi=False):
    """Clip's drive at co (bom_parts BCL): 1/4 (30k / 10k), PGA2311 ch1 at g1 / (1/4 x 4), an OPA2134 half at x4 (30k / 10k)"""
    gp = g1 / (0.25 * 4); epga = PGA0 * (max(gp, 1.0) if hi else 1.0)
    return lambda f: np.sqrt((4 * EN2134(f)) ** 2 + (4 * _th(7.5e3)) ** 2 + (4 * epga) ** 2 + (gp * 4 * _th(7.5e3)) ** 2)
def _bref_out(g2, hi=False):
    """Clip's return at b1c (bom_parts BREF): the LED string's buffer (OPA2134 follower), 1/4 (30k / 10k), PGA2311 ch2 at g2 / (1/4 x 4),
    x4 (OPA2134, 30k / 10k), the output stage adding vref (OPA2197, four 10k: gain 1, noise gain 2)"""
    gp = g2 / (0.25 * 4); epga = PGA0 * (max(gp, 1.0) if hi else 1.0)
    return lambda f: np.sqrt((g2 * EN2134(f)) ** 2 + (gp * 4 * _th(7.5e3)) ** 2 + (4 * epga) ** 2 + (4 * EN2134(f)) ** 2 + (4 * _th(7.5e3)) ** 2
                             + (2 * EN197(f)) ** 2 + 2 * _th(10e3) ** 2)
def _mk_in(rt=10e3, d=0.5):
    """Clip's makeup referred to mki (bom_parts BMK): OPA2140 follower, divider (top rt over 10.0k; d = 1: none), OPA2140 at 1 + R / 324 (Clip 0: 324 || 324)"""
    return lambda f: np.sqrt(EN2140(f) ** 2 + ((0.0 if d >= 1 else _th(rt * 10e3 / (rt + 10e3)) ** 2) + EN2140(f) ** 2 + _th(162.0) ** 2) / d ** 2)
OUT_OF_PATH = {"VIN": "the test input (the guitar shorted: hiss.py's convention, the same in v0.4.1's reference)",
               "VSPK": "0 V probe in series with the speaker (a wire)", "BJACK": "the REC / AMP jacks' divider: not the speaker",
               "BSG": "v0.4.1 only, Sag: left noiseless (the reference is understated: the stricter side)", "BINJ": "v0.4.1 only, Sag: as BSG",
               "VPRT": "the speaker protection's timing node (relay drive, not in the audio path)"}
MACRO = {"10": ("OPA2197 half", EN197), "11": ("OPA140", EN2140), "20": ("OPA1655", EN1655), "8": ("OPA2134 half, or the LM3886 (OUT: hiss.py's LMEN, flat, the IHF-A figure)", None), "2.5": ("OPA454", None)}
def _macro_en(n, nm, p, e1k):
    """(2026-12-17) an op-amp macro's en, additive: its input stage is I = a tanh(b Vdiff) into x<NM>, so e at its + input is a current
    a b e into the integrator at the operating point (closed loop, Vdiff ~ 0); RENZ<NM>'s open-circuit thermal voltage is e. Nothing
    built is rewritten (ngrun: measurement)."""
    q = f"enz{nm.lower()}"
    m_ = re.search(rf"^B{nm}I 0 x{nm} I=([0-9.eE+-]+)\*tanh\(([0-9.eE+-]+)\*\(", n, flags=re.M); gm = float(m_.group(1)) * float(m_.group(2))
    return n.replace(f"\nB{nm}I ", f"\nRENZ{nm} {q} 0 {e1k * e1k / _KB4:.6g}\nGENZ{nm} 0 x{nm} {q} 0 {gm:.9g}\nB{nm}I ", 1)
def add(n, srcs, pga_hi=False, mk=(10e3, 0.5)):
    rows = []; g1, g2 = _clip_gains(n)
    def series_out(el, node, e, part):
        nonlocal n
        pat = rf"^({el} ){node}( .*)$"; n2, c = re.subn(pat, rf"\g<1>{node}_n\g<2>", n, count=1, flags=re.M)
        if c != 1: return
        k = f"renz{el.lower()}"; e1k = float(e(np.array([1e3]))[0])
        n = n2.replace(f"\n{el} {node}_n", f"\nEZ{el} {node} {node}_n enz{el.lower()} 0 1\nRENZ{el} enz{el.lower()} 0 {e1k * e1k / _KB4:.6g}\n{el} {node}_n", 1)
        srcs[k] = e; rows.append((el, part, "counted (hiss_noise: series at its output)", e1k))
    # the op-amp macros' shaped en: hiss3 put them in flat at 1 kHz; give them the sheet's curve
    for k in list(srcs):
        nm = k[4:].upper()
        m = re.search(rf"^\* {nm}: op-amp macro, GBW ([0-9.]+) MHz", n, flags=re.M)
        if m and m.group(1) in ("10", "11"): srcs[k] = MACRO[m.group(1)][1]
    # BUFI (OPA1655, the 20 MHz macro: hiss3 has no en for it)
    m = re.search(r"^BBUFII 0 xBUFI I=.*\*\(V\(([^)]+)\)-\(", n, flags=re.M)
    if m and "renzbufi" not in srcs:
        p = m.group(1); e1k = float(EN1655(np.array([1e3]))[0])
        n = _macro_en(n, "BUFI", p, e1k)
        srcs["renzbufi"] = EN1655; rows.append(("BUFI", "OPA1655DR (macro, 20 MHz)", "counted (hiss_noise: at its + input)", e1k))
    # the OPA2134 macros (8 MHz; hiss.py's table has none for them; OUT, the LM3886, is the other 8 MHz macro and hiss3 counts it)
    for m in list(re.finditer(r"^\* (\w+): op-amp macro, GBW 8 MHz.*\n(?:.*\n)*?B(\1)I 0 x\1 I=.*?\*\(V\(([^)]+)\)-\(", n, flags=re.M)):
        nm, p = m.group(1), m.group(3); k = f"renz{nm.lower()}"
        if nm == "OUT" or k in srcs: continue
        e1k = float(EN2134(np.array([1e3]))[0])
        n = _macro_en(n, nm, p, e1k); srcs[k] = EN2134
        rows.append((nm, "OPA2134 half (macro, 8 MHz)", "counted (hiss_noise: at its + input)", e1k))
    if g1 is not None: series_out("BCL", "co", _bcl_out(g1, pga_hi), f"Clip's drive: PGA2311 ch1 at {20 * np.log10(g1):+.1f} dB overall + OPA2134 x4")
    if g2 is not None: series_out("BREF", "b1c", _bref_out(g2, pga_hi), f"Clip's return: OPA2134 buffer, 1/4, PGA2311 ch2, x4, OPA2197 output stage ({20 * np.log10(g2):+.1f} dB overall)")
    series_out("BVR", "vref", EN197, "the return reference's follower (OPA2197 half)")
    # EBS: the LEDs' bias level shifter (OPA2134, 10k / 10k): its en at the + input (r1024)
    if re.search(r"^EBS vbias 0 r1024 lbn ", n, flags=re.M):
        e1k = float(EN2134(np.array([1e3]))[0])
        n = re.sub(r"^EBS vbias 0 r1024 lbn ", f"RENZEBS r1024 enzebs {e1k * e1k / _KB4:.6g}\nEBS vbias 0 enzebs lbn ", n, count=1, flags=re.M)
        srcs["renzebs"] = EN2134; rows.append(("EBS", "the LEDs' bias level shifter (OPA2134 half)", "counted (hiss_noise: at its + input)", e1k))
    # Clip's makeup (BMKF / BMK): referred to mki, in series ahead of the follower (hcut.py's form)
    m = re.search(r"^RENZMK mki enzmk (\S+)$", n, flags=re.M)
    if m and "renzmk" not in srcs:   # put in by the caller (hcut.py): flat, its value
        e1k = float(np.sqrt(_KB4 * float(m.group(1)))); srcs["renzmk"] = (lambda v: (lambda f: v + 0 * np.asarray(f, float)))(e1k)
        rows.append(("BMKF/BMK", "Clip's makeup (the caller's figure)", "counted (caller)", e1k))
    if re.search(r"^BMKF mkf 0 V=", n, flags=re.M) and "renzmk" not in srcs:
        e = _mk_in(*mk); e1k = float(e(np.array([1e3]))[0])
        n = re.sub(r"^(BMKF mkf 0 V=.*)$", lambda q: q.group(1).replace("V(mki)", "V(enzmk)"), n, count=1, flags=re.M)
        n = n.replace("\nBMKF ", f"\nRENZMK mki enzmk {e1k * e1k / _KB4:.6g}\nBMKF ", 1); srcs["renzmk"] = e
        rows.append(("BMKF/BMK", "Clip's makeup: OPA2140 follower, 1/2 divider (2 x 10.0k), OPA2140 at 1 + R / 324", "counted (hiss_noise: referred to mki)", e1k))
    # v0.4.1's ideal followers (its DESIGN: "rail-to-rail follower", OPA2197 class)
    for el, node in (("BBUF1", "b1"), ("BBUF3", "b3"), ("BBUFD", "bd")):
        if re.search(rf"^{el} {node} 0 V=max\(min\(V\(", n, flags=re.M): series_out(el, node, EN197, "v0.4.1's rail-to-rail follower (OPA2197 class)")
    # the Drive branch (ANTRIEB on): its followers / amps written as ideal sources; estimates from their parts (bom_parts), labelled
    _f = lambda e: (lambda f: e + 0 * np.asarray(f, float))
    for el, node, e, part in (("BLREF", "lref", EN197, "the 9 V reference follower (OPA2197 half)"), ("BLMR", "lmr", EN197, "the limiter makeup's rest follower (OPA2197 half)"),
                              ("BREC", "lrc", lambda f: 2 * 1.915 * EN197(f), "the detector's rectifier (two OPA2197 halves, gain 1.915; noise gain 2 assumed)"),
                              ("BLSB", "lsm", EN197, "the detector's buffer (OPA2197 half)"),
                              ("BLVC", "lvc", lambda f: np.sqrt((1.7 * EN197(f)) ** 2 + 2 * (1.7 * _th(11.5e3)) ** 2), "the control amp (OPA2197, 28.0k / 19.6k difference amp)"),
                              ("BBLD", "bdx", lambda f: np.sqrt((2 * EN197(f)) ** 2 + 2 * _th(10e3) ** 2), "the Drive blend's summer (OPA2197; noise gain 2 and two 10k assumed)")):
        if re.search(rf"^{el} {node} ", n, flags=re.M): series_out(el, node, e, part)
    for el, node, e, part in (("VLREF", "lref", lambda f: np.sqrt((0.5 * REG) ** 2 + _th(5e3) ** 2 + EN197(f) ** 2), "the 9 V reference (10k / 10k from 18 V, OPA2197 follower; the 18 V's noise taken as independent)"),
                              ("VTHA", "lthsrc", lambda f: 2 * EN197(f), "the threshold amp (OPA2197; noise gain 2 assumed; its divider is 1 uF-filtered)"),
                              ("VDVB", "dvb", _f(0.7 / 18 * REG), "the Drive stage's 0.7 V gate return (MCP41HV51 divider from 18 V; its Thevenin is in RBOT)")):
        if re.search(rf"^{el} {node} 0 DC ", n, flags=re.M): series_out(el, node, e, part)
    # Sag (on): the pair's regulators with the droop injected at their feet (BVP / BVN), the sense, the soft limiter, the reservoir's charge
    for el, node, e, part in (("BVP", "vp", lambda f: np.sqrt(REG ** 2 + (2 * EN197(f)) ** 2), "the pair's +15 V: LM317A + its injection difference amp (OPA2197, noise gain 2 assumed)"),
                              ("BVN", "vn", lambda f: np.sqrt(REG ** 2 + (2 * EN197(f)) ** 2), "the pair's -15 V: LM337 + its injection difference amp"),
                              ("BSNS", "sn", EN197, "Sag's sense (its op-amp's en; side chain)"),
                              ("BTG", "tg", lambda f: np.sqrt((10e-9) ** 2 + EN197(f) ** 2), "Sag's soft limiter (SSM2212 pair, bounded at 10 nV) + the ideal diode's en (BAS's input)")):
        if re.search(rf"^{el} {node} ", n, flags=re.M): series_out(el, node, e, part)
    # rails and references (ideal DC sources): the regulators' noise in series
    for el, part, e in (("VDD", "the 18 V supply (LM317A, 10 uF adjust bypass)", REG), ("VHR", "the headroom rail (LM317A)", REG), ("VRN", "the headroom rail's return (LM4040C25: 35 uVrms, 10 Hz-10 kHz)", 35e-6 / np.sqrt(10e3 - 10)),
                        ("VP", "the pair's +15 V: LM317A + its injection amp (OPA2197, noise gain 2), there at Sag 0 too", np.sqrt(REG ** 2 + (2 * 5.5e-9) ** 2)), ("VN", "the pair's -15 V: LM337 + its injection amp", np.sqrt(REG ** 2 + (2 * 5.5e-9) ** 2)),
                        ("VCC15", "+15 V (LM317)", REG), ("VEE15", "-15 V (LM337)", REG),
                        ("VSREF", "SUMME-B's LM4040C20 (-2.048 V; TI SLOS456Q: wideband noise 35 uVrms typ, 10 Hz-10 kHz)", 35e-6 / np.sqrt(10e3 - 10)),
                        ("VREF2", "the MCP4822's 2.048 V reference: no sheet on disk, bounded at 1 uV/rtHz", 1e-6), ("VDAC", "the MCP4822 DAC output: bounded at 1 uV/rtHz", 1e-6)):
        m = re.search(rf"^{el} (\S+) (\S+) DC ", n, flags=re.M)   # (2026-12-17, Clip) any return node: in series at the first
        if m: series_out(el, m.group(1), (lambda v: (lambda f: v + 0 * np.asarray(f, float)))(e), part)
    return n, srcs, rows
def audit(n, srcs):
    """every V / I / B / E / G / F / H element and X instance: counted, or out of the path, or UNCOUNTED"""
    rows = []; cur = None; macro_parts = set()
    sub = False
    for l in n.splitlines():
        if l.lower().startswith(".subckt"): sub = True   # (m050) a macro's body: its instances are judged, not its lines
        if l.lower().startswith(".ends"): sub = False; continue
        if sub: continue
        m = re.match(r"^\* (\w+): op-amp macro, GBW ([0-9.]+) MHz", l)
        if m: cur = (m.group(1), m.group(2)); continue
        if not l or l[0] in "*.+": continue
        el = l.split()[0]; t = el[0].upper()
        if t not in "VIBEGFHX": continue
        if el.startswith(("EZ",)) and f"renz{el[2:].lower()}" in srcs: continue
        if el.startswith("GENZ"):   # (2026-12-17) the en injection beside RENZ<NM> (hiss.py's macro form): skipped only when the audit finds
            # RENZ<NM> in the netlist, on the node the injection senses, and counted in srcs; a name match alone flags as before
            nm = el[4:]; g = l.split(); r = re.search(rf"^RENZ{re.escape(nm)} (\S+) (\S+) ", n, flags=re.M)
            if r and len(g) >= 6 and (g[3], g[4]) == (r.group(1), r.group(2)) and f"renz{nm.lower()}" in srcs: continue
            rows.append((el, f"en injection for RENZ{nm}", "UNCOUNTED")); continue
        if t == "X":
            rows.append((el, l.split()[-1], "native (J201MX: a JFET card with Kf / Af and its junction diodes; ngspice counts their noise)")); continue
        if el in OUT_OF_PATH: rows.append((el, OUT_OF_PATH[el], "out of the speaker path")); continue
        if cur and el in (f"B{cur[0]}I", f"B{cur[0]}W", f"B{cur[0]}"):
            k = f"renz{cur[0].lower()}"; part = MACRO.get(cur[1], ("?", None))[0]
            rows.append((el, f"{cur[0]}: {part}", "counted (en at its + input)" if k in srcs else "UNCOUNTED")); continue
        k = f"renz{el.lower()}"
        if el in ("BMKF", "BMK"): k = "renzmk"
        if el == "BAS": k = "renzbtg"
        if el == "BOUT": k = "renzout"   # v0.4.1's ideal LM3886 (hiss.py's LMEN at its input)   # the reservoir's ideal-diode charge: its input noise is BTG's series term
        rows.append((el, "", "counted (hiss_noise)" if k in srcs else "UNCOUNTED"))
    return rows + [r for r in KNOWN_UNCOUNTED if re.search(r"^BOUT", n, flags=re.M)]
KNOWN_UNCOUNTED = [("OUT in", "the LM3886's input current noise into RLP / Rc / the feedback network",
                    "uncounted, no figure: SNAS091C gives no input current noise, only eIN (IHF-A, RIN 600 ohm), which is what LMEN carries")]
def guard(rows):
    import sys as _s
    for r in rows:
        if r[2].startswith("uncounted, no figure"): print(f"hiss_noise: KNOWN UNCOUNTED {r[0]}: {r[1]} ({r[2]})", file=_s.stderr)
    bad = [r for r in rows if r[2] == "UNCOUNTED"]
    if bad: raise SystemExit("hiss_noise.guard: uncounted ideal elements on the signal path: " + ", ".join(r[0] for r in bad))


# ---- (2026-12-17) the pickup fixture: one shared source impedance at the input for every amp's hiss figure,
# in place of hiss.py's shorted input. A measurement fixture, not design: its elements carry exact registered names (ngrun
# register_measurement("hiss_noise.pickup", ...)), it attaches only at the input node (the deck's single "VIN in 0 ..." line becomes
# the fixture's source), a name that would shadow a design element is refused, and fixture_id() lets a run prove that the design and
# the v0.4.1 reference carry the identical fixture (same_fixture()). Values: PICKUP (provenance in "src"; a stated typical is labelled).
PICKUP = dict(r=8.2e3, l=4.4, c=470e-12,   # (2026-12-17: 8.2k / 4.4 H / 470 pF, replacing 10k + 3 H, which had no resonance)
              src="typical humbucker with cable, a stated typical, not a measured pickup")
# CPU (the cable's capacitance, with the pickup's own) is from the input node in to ground: the cable's position, across the amp's input,
# so the source is (RPU + LPU) || CPU as seen from the jack (the same placement as the trees' input_hiss.py: Zs = Zp || Zc)
FIXTURE_NAMES = ("VIN", "RPU", "LPU", "CPU")   # VIN keeps its name (the .noise input source); RPU / LPU / CPU are the fixture's own
def fixture_lines(fix=None):
    f = dict(PICKUP if fix is None else fix)
    t = (f"* pickup fixture (hiss_noise.PICKUP): {f['r']:g} ohm + {f['l']:g} H" + (f" || {f['c']:g} F" if f["c"] > 0 else "") + f"; {f['src']}\n"
         f"VIN pk 0 DC 0 AC 1\nRPU pk pk1 {f['r']:.6g}\nLPU pk1 in {f['l']:.6g}\n" + (f"CPU in 0 {f['c']:.6g}\n" if f["c"] > 0 else ""))
    return t
def fixture_id(n):
    """the fixture's own lines in deck n (its comment and elements), for same_fixture(); None if it has none"""
    ls = [l for l in n.splitlines() if l.startswith("* pickup fixture") or re.match(r"^(VIN pk |RPU |LPU |CPU )", l)]
    return "\n".join(ls) if ls else None
def same_fixture(design, reference):
    """the design deck and the v0.4.1 reference must carry the identical fixture in the same run"""
    a, b = fixture_id(design), fixture_id(reference)
    if a is None or b is None or a != b:
        raise SystemExit(f"hiss_noise.same_fixture: the design and the reference do not carry the identical pickup fixture:\n{a}\n--\n{b}")
    return True
def pickup(n, ng, fix=None):
    """put the fixture at the input of deck n (refusals: SystemExit). ng: the tree's ngrun module (register_measurement)"""
    if ng is None or not hasattr(ng, "register_measurement"): raise SystemExit("hiss_noise.pickup: no ngrun to register the fixture with")
    m = re.findall(r"(?m)^VIN (\S+) (\S+) .*$", n)
    if len(m) != 1: raise SystemExit(f"hiss_noise.pickup: the deck has {len(m)} VIN lines (exactly one, the input source, expected)")
    if m[0] != ("in", "0"): raise SystemExit(f"hiss_noise.pickup: VIN is not the input source at node in (VIN {m[0][0]} {m[0][1]}): the fixture attaches only at the input")
    for nm in FIXTURE_NAMES[1:]:
        if re.search(rf"(?mi)^{nm} ", n): raise SystemExit(f"hiss_noise.pickup: {nm} is already an element of the deck: the fixture would shadow a design element")
    for nd in ("pk", "pk1"):
        if re.search(rf"(?m)^\S+(?: \S+)*? {nd}(?: |$)", n): raise SystemExit(f"hiss_noise.pickup: node {nd} already exists in the deck")
    n2 = re.sub(r"(?m)^VIN in 0 .*\n", lambda _: fixture_lines(fix), n, count=1)
    ng.register_measurement("hiss_noise.pickup", [x for x in FIXTURE_NAMES[1:] if re.search(rf"(?m)^{x} ", n2)])
    return n2
def selftest():
    """each refusal, and the good case"""
    class NG:   # a stand-in for ngrun's register_measurement
        def __init__(self): self.got = {}
        def register_measurement(self, tool, names): self.got.setdefault(tool, set()).update(names)
    base = "* t\nVIN in 0 DC 0 AC 1\nRG in 0 1Meg\nC1 in g 10n\n.end\n"
    bad = 0
    def expect_fail(label, fn):
        nonlocal bad
        try: fn(); print(f"  FAIL {label}: accepted"); bad += 1
        except SystemExit as e: print(f"  ok   {label}: refused ({str(e)[:90]})")
    ng = NG(); n2 = pickup(base, ng)
    ok = ("RPU pk pk1 8200" in n2 and "LPU pk1 in 4.4" in n2 and "CPU in 0 4.7e-10" in n2 and "VIN pk 0 DC 0 AC 1" in n2 and "VIN in 0" not in n2
          and ng.got.get("hiss_noise.pickup") == {"RPU", "LPU", "CPU"})
    print(f"  {'ok  ' if ok else 'FAIL'} good case: attached at the input, RPU / LPU / CPU (in to ground) registered"); bad += not ok
    expect_fail("no ngrun", lambda: pickup(base, None))
    expect_fail("two VIN lines", lambda: pickup(base.replace("RG in", "VIN x 0 DC 0\nRG in"), NG()))
    expect_fail("VIN not at the input node", lambda: pickup(base.replace("VIN in 0", "VIN b3 0"), NG()))
    expect_fail("shadows a design element (RPU)", lambda: pickup(base.replace("RG in 0 1Meg", "RG in 0 1Meg\nRPU in 0 1k"), NG()))
    expect_fail("shadows a design element (lpu, any case)", lambda: pickup(base.replace("RG in 0 1Meg", "RG in 0 1Meg\nlpu in x 1m"), NG()))
    expect_fail("shadows a design element (CPU)", lambda: pickup(base.replace("RG in 0 1Meg", "RG in 0 1Meg\nCPU in 0 100p"), NG()))
    expect_fail("shadows a design element (cpu, any case)", lambda: pickup(base.replace("RG in 0 1Meg", "RG in 0 1Meg\ncpu x 0 1n"), NG()))
    expect_fail("reference with a different cable capacitance", lambda: same_fixture(n2, pickup(base, NG(), dict(PICKUP, c=220e-12))))
    expect_fail("reference with no cable capacitance", lambda: same_fixture(n2, pickup(base, NG(), dict(PICKUP, c=0.0))))
    expect_fail("fixture node already used (pk)", lambda: pickup(base.replace("C1 in g", "C1 in pk"), NG()))
    expect_fail("reference without the fixture", lambda: same_fixture(n2, base))
    expect_fail("reference with a different fixture (10k)", lambda: same_fixture(n2, pickup(base, NG(), dict(PICKUP, r=10e3))))
    try: same_fixture(n2, pickup(base, NG())); print("  ok   identical fixtures accepted")
    except SystemExit: print("  FAIL identical fixtures refused"); bad += 1
    print(f"hiss_noise selftest: {bad} FAIL"); return bad
