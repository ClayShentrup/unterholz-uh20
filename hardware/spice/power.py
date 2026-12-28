"""power.py (2026-12-17, the stamp ruling): the power-event deck's builder. Every circuit line of a power-on / power-off /
mains-loss deck is made here, inside the tree's builder root, and the result is registered with ngrun as "power.deck"; the verify tools
(verify/power_thump.py, the T3 rows) call deck() and add only analysis cards (.tran, .meas, wrdata, save) and nothing else.

deck(kn, out, **opts) = rhythm.netlist(0, kn, out) on the real supply (supply=rheo, esag 0), with:
  the build corner     kn["corner"] (supply.TOL_CORNERS names) and kn["lm3886q"] (typ / max / low): "* corner" lines (supply.corner())
  the real-supply mode rail15=True (the small-signal +/-15 V on their reservoirs; False: ideal, a diagnostic), dropout=V (the
                       regulators' dropout, default 2; "* corner dropout=" when not), rest_v=V (supply()'s rest load scaled to zero below
                       V volts, default 10; "* corner restload=" when not): supply.live()
  mains=F              the mains as a fraction of nominal: 0.9 / 1.1 are the named corners mains108 / mains132; any other value is built
                       here (supply.MAINS) and stated as "* corner mains=F"
  xf=PART              the transformer by part number (supply.XFMRS), stated as "* corner xfmr=PART"
  circuit variants     (each stated as "* power.deck option k=v"; the net= hash covers the text):
    before=1           the circuit before power05 (no fast start, the mute pin's 22k straight to -V, no speaker switch)
    vto=V              both J177s at pinch-off V (data sheet 0.8..2.5), BETA the weakest the sheet allows there
    bf=min|max         the protection's BC846B / BC856B at their sheets' lowest / highest gain (hFE 200 / 450, PNP 220 / 475 at 2 mA against
                       the cards' 290; BF scaled up and ISE down together, so the whole gain curve moves by that ratio)
    order=p|n[:S[:X]]  the +/-15 V rails out of step (p: + up first, - held at 0 until S (default 50 ms) then a 1 ms ramp, and + lets go
                       X V earlier (default 2) on the way down; n: the reverse). Needs rail15
    vos=V              the LM3886 at its offset limit both ways (V at its input, unmuted; its integrator pulled to V while muted)
    nospk=1|R          no speaker (1: 1 G) or R ohms in its place after the switch
    prot=cold|hot      the protection at its corner temperature: cold 0 C with the transistors' lowest gain; hot 70 C with their highest and every
                       listed part's sheet-maximum leakage (leak.py) built in, voltage-limited so an unbiased part carries none
    vz=lo|hi           its BZX79 zeners at their sheet's ends (11.4 / 12.7 V, 16.8 / 19.1 V at 5 mA)
    block=1            the supply, the protection and the speaker switch alone (the amp's parts left out, its LM3886's output at rest, or as
                       hold= / fault= drive it): the sequences' timing over corners, seconds instead of minutes a run
    dcstate=S          one DC state of the protection for the leakage check (an .op, no transient): the mains sources at their positive peaks;
                       play: everything else solved; hold: the timing node prt held at 1.5 V (early power-up: muted, switch open; under both
                       latches' release, above which the DC solve also has latched solutions); mainsloss: the mains at 0 and the four
                       reservoirs held at +/-30 V. The supply, the protection and the switch alone (its subcircuit at the top level), BJT_DECL's declarations in the deck
  events (each a "* stimulus" line; treestamp stim=):
    toff=T | drop=(T, D) | ramp=(T0, T1, M1)   the mains (supply.live())
    sig=(A, F, T0, T1)   a sine at the input jack (rhythm.netlist)
    fault=(T, V)         the LM3886's output stuck at V from T (rhythm.netlist)
    chord=(A, T0, T1)    strummed E major chords every 0.5 s at the input (each string a decaying sine, 8 ms apart)
    di=(FILE, T0, S0, DUR, G)   a recording at the input from T0 (its S0..S0+DUR s x G x rhythm.INPUT_VOLTS), a PWL include beside out
    plug=(T, "in"|"out") the speaker plugged in / pulled out at T (contact 1 nS <-> 1 kS over 1 ms)
    refmute=T            the amp's own mute engaged at T, the mains on, the speaker switch held closed: ruling R040's reference refM
    mkstuck=(T, V)       the make-up op-amp's (MK's) output stuck at V from T: a single fault ahead of the DC-coupled gate 1 (R042)
    ledopen=1            the mute's optocoupler with its LED open from the start (a single fault: the JFET mute never engages)
    hold=(A, F, T0)      the LM3886's output held to a sine of A volts at F Hz from T0, inside its swing (3 V from each reservoir) and
                         muted with its pin 8 (V(lmm)): the full-power stand-in of the T3 rows (the drive, not the amp's own loop)
Returns the registered text (ngrun.register("power.deck", ...)).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re
import numpy as np
import rhythm, supply, ngrun, leak


def _sub(pat, rep, s, cnt=1):
    s2, k = re.subn(pat, rep, s)
    if k != cnt: raise SystemExit(f"power.deck: an edit matched {k} times, not {cnt}: {pat[:120]}")
    return s2


# (2026-12-25) what a corner or a knob's position may leave out of the deck, and why. Anything else missing stops the build: a load corner had dropped Sag's sense resistor and Sag at 0
# its whole block, for weeks, and no stamp said so
MAY_LEAVE = {"LSPK": "a resistor in place of the speaker has no coil", "RESP": "nor a cone", "LCES": "nor a cone", "CMES": "nor a cone",
             "CBR": "Bright's branch, open at its switch", "RBR": "Bright's branch", "RDEEP": "Shift's depth network, shorted by its switch", "CDEEP": "the same", "CFBT": "Shift's second contact shorts it"}
SAME = {"RPNT": "RPNA", "RPNL": "RPNB", "RDOT": "RDOA", "RDOL": "RDOB"}   # ANTRIEB's modules with the wiper on the end land: the same track, drawn the other way (blocks.blend)
_FULL = {}


def parts_in(n):
    """the names of a deck's elements, the subcircuits' own aside"""
    out = set(); sub = False
    for l in n.split("\n.control", 1)[0].splitlines()[1:]:
        lo = l.lower()
        if lo.startswith(".subckt"): sub = True
        elif lo.startswith(".ends"): sub = False
        elif not sub and l[:1].isalpha(): x = l.split(None, 1)[0].upper(); out.add(SAME.get(x, x))
    return out - {"VIN", "BIN"}   # the test's own source at the jack


def leaves_out(kn, n, out):
    """the parts that deck n lacks and the same amp has with every knob at 5, both switches on, the named corner off: "none", or their names joined with +"""
    ref = {k: v for k, v in kn.items() if k not in ("corner", "lm3886q", "live", "sig", "fault")}
    ref.update({k: 5 for k in ("volume", "treble", "middle", "bass", "presence", "jubilee", "master", "drive", "sag")}); ref.update(bright=1, shift=1, live=dict(rail15=True, toff=None, drop=None, ramp=None))
    key = repr(sorted((k, repr(v)) for k, v in ref.items()))
    if key not in _FULL: _FULL[key] = parts_in(rhythm.netlist(0.0, ref, out))
    gone = sorted(_FULL[key] - parts_in(n)); bad = [x for x in gone if x not in MAY_LEAVE]
    if bad: raise SystemExit(f"power.deck: this setting leaves out {', '.join(bad)}: the amp has them at every setting (MAY_LEAVE)")
    return "+".join(gone) or "none"


BF_LIM = {"min": (200.0, 220.0), "max": (450.0, 475.0)}   # hFE at 2 mA, NPN / PNP (BC846ALT1/D rev. 21, BC856ALT1/D rev. 18)
# (2026-12-23) the DC states of the leakage check (verify/offstate.py, verify/offstate_uh20.py): what must stay off in each, and the current each
# transistor carries when it is on (its working current, or what it must sink; (2026-12-25) QLS, QDT1 and QP1 what feeds the
# base they take, at 108 V and full load, the least; QDT2, QP2 and QP3, 14.3 V over their 22k, what they are driven to sink); the optocouplers' transistors by
# their dark current. QP3's 0.34 uA at 70 C out of QVI's divider, where 2.6 uA flows at the end of the hold, is over 1 % of it and stays: it only ends the hold
# of about 1.9 s 0.24 s sooner, the order of events is the same, and it is in every hot row
BJT_DECL = """* bjt QB offstate states=mainsloss ion=77u
* bjt QA offstate states=play,hold ion=0.85m
* bjt QL offstate states=play,hold ion=170u
* bjt QLS offstate states=play,hold ion=48u
* bjt QLE offstate states=mainsloss ion=170u
* bjt QLI offstate states=play ion=80u
* bjt QR1 offstate states=hold,mainsloss ion=0.23m
* bjt QR2 offstate states=hold,mainsloss ion=17m
* bjt QMV offstate states=play ion=1.6m
* bjt QVD offstate states=play ion=35u
* bjt QH offstate states=hold,mainsloss ion=50u
* bjt QB3 offstate states=play ion=75u
* bjt QB3D offstate states=play ion=7.6m
* bjt QB3M offstate states=play ion=75u
* bjt QMZ offstate states=hold,mainsloss ion=80u
* bjt QVI offstate states=play ion=72u
* bjt QDT1 offstate states=play,hold ion=48u
* bjt QDT2 offstate states=play,hold ion=0.65m
* bjt QF offstate states=play,hold ion=10m
* bjt QP1 offstate states=play ion=48u
* bjt QP2 offstate states=play ion=0.65m
* bjt QP3 offstate states=play ion=0.65m
* bjt QB3P photo states=play ion=3.8m dark=VO617A-3
* bjt QFP photo states=play,hold,mainsloss ion=10m dark=VO617A-3
"""


def _flatten_spksw(n):
    """SPKSW's one instance (XSPK) at the top level, so its fast-opening phototransistor QFP can be checked (it keeps its name)"""
    L = n.split("\n")
    i0 = next(i for i, l in enumerate(L) if l.upper().startswith(".SUBCKT SPKSW")); i1 = next(i for i in range(i0, len(L)) if L[i].upper().startswith(".ENDS"))
    pins = L[i0].split()[2:]; xi = next(i for i, l in enumerate(L) if l.upper().startswith("XSPK ")); xs = L[xi].split()
    mp = dict(zip(pins, xs[1:1 + len(pins)])); mp["0"] = "0"; nm = lambda a: mp.get(a, "xspk_" + a); out = []
    for l in L[i0 + 1:i1]:
        f = l.split()
        if not f or l.startswith("*"): continue
        if l.startswith("+"): raise SystemExit("power.deck: SPKSW has a continued line: flatten by hand")
        if l.lower().startswith(".model"): out.append(l); continue
        k = f[0][0].upper(); name = f[0] if f[0].upper() == "QFP" else k + "SPK" + f[0][1:]
        if k in "RCLDV": out.append(" ".join([name, nm(f[1]), nm(f[2])] + f[3:]))
        elif k in "QM": out.append(" ".join([name] + [nm(x) for x in f[1:4]] + f[4:]))
        elif k == "X": out.append(" ".join([name] + [nm(x) for x in f[1:-1]] + [f[-1]]))
        elif k == "B": out.append(re.sub(r"(?i)I\((V\w+)\)", lambda m: f"I(VSPK{m.group(1)[1:]})", " ".join([name, nm(f[1]), nm(f[2])] + f[3:])))
        else: raise SystemExit(f"power.deck: SPKSW: unhandled {l}")
    return "\n".join(L[:i0] + L[i1 + 1:xi] + out + L[xi + 1:])


_DC_SUPPLY = set("""BDD BVCC15 BVEE15 BSA BSB RWA RWB RXA1 RXA2 RXA3 RXB1 RXB2 RXB3 DBR1 DBR2 DBR3 DBR4 VAP VAN RSAGP RSAGN CRP CRN BIP BIN BLMQ DHUP DHPA DHPB RHUP CHUP DHUN DHNA DHNB RHUN CHUN BIPH BINH VM8 DM8
VI8 VSPK RSPK LSPK RESP LCES CMES RSNS""".split())


def _bf(n, bf):
    if bf not in BF_LIM: raise SystemExit(f"power.deck: bf={bf}: min or max")
    for m_, r_ in (("BC846B NPN", BF_LIM[bf][0] / 290), ("BC856B PNP", BF_LIM[bf][1] / 290)):
        n = _sub(rf"(\.model {m_}\([^\n]*) Bf=(\S+) Ne=1\.5 Ise=(\S+)f ", lambda m: f"{m.group(1)} Bf={float(m.group(2)) * r_:.5g} Ne=1.5 Ise={float(m.group(3)) / r_:.5g}f ", n)
    return n


NO_LEAK = {"BAV199": "the input's guard diodes: 80 nA beside the pickup, and AC-coupled from there", "BAV99": "the guard node's, to the op-amps' supplies", "D4148C": "Clip's string: an op-amp drives it",
           "LED": "Clip's string: an op-amp drives it", "DPIN8": "inside the LM3886's mute pin", "TCETLED": "an optocoupler's LED", "DSMCJ43CA": "with the switch's two MOSFETs, as one element"}   # diodes the hot corner gives no element of their own
# input bias, A: (25 C, the sheet's hot point) maxima, taken to the corner by leak.py's rule. OPA2197 SBOS737 20 pA, 5 nA at 125 C; OPA140 SBOS498 10 pA, 3 nA at 125 C; OPA2134 SBOS058 100 pA, 5 nA at 85 C;
#   OPA1655: 20 pA (the OPA1656's maximum, the sheet gives the single's as typical), doubled
IB = {"OPA197X": [(25.0, 20e-12), (125.0, 5e-9)], "OPA2140X": [(25.0, 10e-12), (125.0, 3e-9)], "OPA2134": [(25.0, 100e-12), (85.0, 5e-9)], "OPA1655X": [(25.0, 20e-12)]}
IB_LM393, IGSS_SW = 50e-9, 100e-9       # A: LM393B SLCS005AH, -40 to 85 C; CSD19536KCS SLPS485C, each gate


def _ib(model, corner):
    return leak.at(IB[model], leak.CORNERS[corner])


# every capacitor's kind (BOM): the hot corner walks through the whole netlist, and one without an entry stops the build. Electrolytics: (the leakage rule, the rated voltage)
CAP_KIND = {**{c: "PET" for c in "CIN CS1 CCIN CBRC CLIB CLMC CLA CTPF CTHA CRF1 CRFD CB CM C2A C2B C2D CB3X CTBB CTBC C4 CB3G C6 CRFA CK1 CK2 CVD CSF CVRF CRS CFB".split()},
            **{c: "PET-R60" for c in "CS3 CK3S2 CPBK CDDC".split()}, "CHH": "PET-MKS2", "CGX": "PET-MKS2", **{c: "PP" for c in "CDB C3 CTBR CTBG".split()},
            **{c: "C0G" for c in "CJK CLIN CDR CDR2 CDQ CT CK3C CP CCMP CNC CPR CDTL CP1H CP1M CP1N CP1K CPL CLTF CLTR CDK".split() + list(rhythm.MARGIN_CAPS)}, "CDTP": "X7R", "CDTN": "X7R",
            **{c: ("FR", 50) for c in "CDDF1 CDDF2 CDDF3 CLRD CK3I CVPF CVNF CAC CTD".split()}, **{c: ("FR", 25) for c in "CCSD CBSD CVRN".split()},
            **{c: ("UES", 50) for c in "CTQ1 CTQ2 CTQ3 CS1T CCX CLMR CLMG CS2 CLG".split()}, "CRP": ("CDE", 63), "CRN": ("CDE", 63), "CHUP": ("CDE", 50), "CHUN": ("CDE", 50)}
CAP_NONE = {"CLM": "the LM3886's own", "CMES": "the speaker's resonance"}      # and, in the sub-circuits, everything but CGX: the op-amp, comparator and optocoupler models' own


def _farads(x):
    m = re.fullmatch(r"(?i)([0-9.]+(?:e-?[0-9]+)?)([munp]?)f?", x); return float(m[1]) * {"": 1, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12}[m[2].lower()]


def _cap_r(name, c, corner):
    k = CAP_KIND[name]
    if isinstance(k, str): return leak.ins_r(k, c, corner)
    if k[0] == "CDE": u = {63: 6800, 50: 15000}[k[1]]; return k[1] / (3.5 * 3e-6 * (u * k[1]) ** .5)      # CDE 381LQ: 3 sqrt(CV) uA at the rated voltage, 25 C; x3.5 at 70 C as the small ones, linear in the voltage
    return leak.cap_leak_r(k[0], c, float(k[1]), corner)


def _leakage(n, corner):
    """every part's sheet-maximum leakage at corner, as built elements: the bipolars' collector-base, the diodes' and Zeners' reverse current, the optocouplers' dark current, the JFETs' gates,
    the speaker switch and its clamp, the op-amps' and comparators' input currents, the capacitors (every one: CAP_KIND). Each is I x tanh(V / 0.5 V), so it flows only under its own reverse voltage; the op-amps'
    inputs all draw, the sign that adds to the mute JFETs' own. A semiconductor with neither a figure nor a line in NO_LEAK stops the build"""
    out, sub, seen, left, el = [], False, set(), {},  lambda name, a, b, i: f"BLK_{name} {a} {b} I={i:.4g}*tanh(max(V({a})-V({b}),0)/0.5)"
    for l in n.split("\n"):
        lo = l.lower(); f = l.split()
        if re.match(r"IB[12] vcc in[pn] DC 3\.5n$", l): l = l.replace("3.5n", f"{IB_LM393 * 1e9:g}n")
        if l.startswith(".model CSW_1 "): l = l.replace("Ih=9uA", "Ih=9.9uA"); assert "Ih=9.9uA" in l   # the driver's fast turn-off under 0.1 uA of LED current, not 1 (spk_switch.py)
        out.append(l)
        if lo.startswith(".subckt"):
            sub = "spksw" not in lo
            if not sub: out += [el("GSW", "g", "s", 2 * IGSS_SW), f"BLK_SW a b I={leak.leak_amps('CSD19536', corner) + leak.leak_amps('SMCJ43CA', corner):.4g}*tanh(V(a,b)/0.5)"]
        if lo.startswith(".ends"): sub = False
        if re.match(r"(?i)^c", l):
            if sub: left[f[0] + " " + "(a model's)"] = 1
            elif f[0] in CAP_KIND: seen.add(f[0]); out.append(f"RLK_{f[0]} {f[1]} {f[2]} {_cap_r(f[0], _farads(f[3]), corner):.5g}")
            elif f[0] in CAP_NONE: left[f[0]] = 1
            else: raise SystemExit(f"power.deck: {f[0]}: a capacitor without a kind at the hot corner (CAP_KIND)")
            continue
        if sub or not f or l[0] in "*+.": continue
        if re.match(r"(?i)^q", l):
            photo = f[0].upper() in ("QB3P", "QFP"); m = "VO617A-3" if photo else f[4]; a, b = (f[1], f[3]) if photo else (f[1], f[2])
            if m == "BC856B": a, b = b, a
        elif re.match(r"(?i)^d", l):
            if f[3] in NO_LEAK: continue
            m, a, b = f[3], f[2], f[1]
        elif re.match(r"(?i)^j", l): m, a, b = f[4], f[1], f[2]      # all of the gate's current from the drain: every shunt's source is at ground
        elif re.match(r"(?i)^x", l) and f[-1] == "J201MX": m, a, b = f[4], f[1], f[2]
        elif re.match(r"(?i)^x", l) and f[-1] in IB: out += [f"BLK_{f[0]}{k} {v} 0 I={_ib(f[-1], corner):.4g}*tanh(max(V({f[4]}),0))" for k, v in (("P", f[1]), ("N", f[2])) if v != "0"]; continue
        elif re.match(r"(?i)^m", l) and f[4] == "CSD19536": continue      # above, with its clamp
        elif re.match(r"(?i)^[mx]", l) and not re.match(r"(?i)^x\S* .*\b(LM393BX|P1LM393|LM4040X25|P1LM4040|SPKSW|VOM1271)\b", l): raise SystemExit(f"power.deck: {f[0]} ({f[-1]}): no figure at the hot corner")
        else: continue
        i = leak.leak_amps(m, corner)
        if i <= 0: raise SystemExit(f"power.deck: {f[0]} ({m}): no figure at the hot corner")
        out.append(el(f[0], a, b, i))
    out.insert(1, f"* leakage corner {corner}: {len(seen)} capacitors; left out: {', '.join(sorted(left)) or 'none'}")
    return "\n".join(out)


def _protection_only(n, live=False):
    """the supply, the protection and the speaker switch out of a whole deck, the LM3886's output held at its 0 V rest. The amp's own parts are left
    out: they touch the protection only through that output and through gates (the mute's JFETs), and with them in ngspice
    finds no DC operating point at these states"""
    keep = _DC_SUPPLY | {"RB3G", "RB3S", "CB3G"} | {l.split()[0].upper() for l in supply.protection().splitlines() if l[:1].isalpha()}
    out, sub, on = [], False, True
    for l in n.split("\n"):
        lo = l.lower()
        if lo.startswith(".subckt"): sub = True
        if sub or l[:1] in "*." or not l.strip(): out.append(l); on = True
        elif l[:1] == "+":
            if on: out.append(l)
        else:
            nm = l.split()[0].upper(); on = nm in keep or (live and nm in ("BOUT", "BLMM")) or nm[1:4] == "SPK" or nm == "QFP"
            if on: out.append(l)
        if lo.startswith(".ends"): sub = False
    return "\n".join(out) if live else "\n".join(out).replace("\n* (power05) AC sense", "\nVOUTDC out 0 DC 0\n* (power05) AC sense", 1)


def deck(kn, out, rail15=True, dropout=2.0, rest_v=10.0, mains=1.0, xf=None, toff=None, drop=None, ramp=None,
         before=False, vto=None, bf=None, order=None, vos=None, nospk=None, und=None,
         sig=None, fault=None, chord=None, di=None, plug=None, hold=None, muteoff=None, refmute=None, dcstate=None, block=False, prot=None, vz=None, ledopen=False, mkstuck=None):
    if fault is not None and hold is not None: raise SystemExit("power.deck: fault= and hold= both set the LM3886's output")
    if sum(x is not None for x in (sig, chord, di)) > 1: raise SystemExit("power.deck: one input event at a time (sig= / chord= / di=)")
    kn = dict(kn); kn.update(supply="rheo", esag=0)
    kn.setdefault("discrete", 1)   # the blend, the limiter and Sag as parts, on their live rails (netlist() refuses the macros here)
    cn = [c for c in (kn.get("corner") or "").split(",") if c]
    head = []
    nm = {0.9: "mains108", 1.1: "mains132"}.get(float(mains))
    if nm:
        if any(c.startswith("mains") for c in cn): raise SystemExit(f"power.deck: mains={mains} and the corner {kn['corner']} both set the mains")
        cn.append(nm); mains = 1.0
    if cn: kn["corner"] = ",".join(cn)
    kn["live"] = dict(rail15=bool(rail15), toff=toff, drop=drop, ramp=ramp, dropout=dropout, rest_v=rest_v)
    if sig is not None: kn["sig"] = tuple(sig)
    if fault is not None: kn["fault"] = tuple(fault)
    m0, x0 = supply.MAINS, supply.XFMR
    try:
        if float(mains) != 1.0:
            if any(c.startswith("mains") for c in cn): raise SystemExit("power.deck: mains= and a mains corner together")
            supply.MAINS = float(mains); head.append(f"* corner mains={float(mains):g}")
        if xf:
            if xf not in supply.XFMRS: raise SystemExit(f"power.deck: xf={xf}: not in supply.XFMRS")
            supply.XFMR = xf; head.append(f"* corner xfmr={xf}")
        n = rhythm.netlist(0.0, kn, out)
        # (2026-12-23) SPARSE for the parts builds from a cold start: KLU stops at 12.9 ms ("singular matrix" at nodes that move with the
        # tolerances, timestep too small) while the rails rise; SPARSE runs through with no singular message on the same netlist
        if kn["discrete"] > 0.5: n = n.replace("\n.options klu\n", "\n")
        head.append("* corner leaves_out=" + leaves_out(kn, n, out))
    finally:
        supply.MAINS, supply.XFMR = m0, x0
    opt = lambda k, v: head.append(f"* power.deck option {k}={v}")
    if not rail15: opt("rail15", 0)
    if before:
        n = _sub(r"\nJRS [^\n]+\n", "\n", n, n.count("\nJRS ")); n = _sub(r"\nJMU [^\n]+\n", "\n", n, n.count("\nJMU "))
        n = _sub(r"\nXSPK prlb prc out spk (?:prfl )?SPKSW\n", "\nVRLY out spk DC 0\nRLEDX prlb prc 100\n", n)
        n = _sub(r"\nRMUTE m8p rn \S+\n", "\nRMUTE m8p rn 22k\n", n); opt("before", 1)
    if vto is not None:
        vp = float(vto); beta = max(1.5e-3 / vp ** 2, 1 / (600 * vp))
        n = _sub(r"\.model J177 PJF\(VTO=-1\.5 BETA=1\.111m ", f".model J177 PJF(VTO=-{vp:g} BETA={beta:.6g} ", n); opt("vto", f"{vp:g}")
    if bf is not None:
        n = _bf(n, bf)
        opt("bf", bf)
    if vz is not None:
        for m_, v_ in (("C12", {"lo": 11.4, "hi": 12.7}), ("C18", {"lo": 16.8, "hi": 19.1})):
            n = _sub(rf"(\.model BZX79{m_} D\([^\n]*) BV=\S+ ", rf"\g<1> BV={v_[vz]:g} ", n)
        opt("vz", vz)
    if prot is not None:
        if prot not in ("cold", "hot") or bf is not None or "temp" in kn: raise SystemExit(f"power.deck: prot={prot}: cold or hot, without bf= / temp=")
        n = n.replace("\n", f"\n.options temp={0 if prot == 'cold' else 70}\n", 1); opt("prot", prot)
        n = _bf(n, "min" if prot == "cold" else "max")
        if prot == "hot": n = _leakage(n, "sheet70"); head.append("* leakage corner sheet70: every semiconductor, the op-amps' inputs and every capacitor")
    if order:
        if not rail15: raise SystemExit("power.deck: order= needs rail15")
        o_ = str(order).split(":"); sk = float(o_[1]) if len(o_) > 1 else 0.05; xd = float(o_[2]) if len(o_) > 2 else 2.0
        up = f"min(max((time-{sk:g})/1m,0),1)"
        if o_[0] == "p":
            n = _sub(r"\nBVEE15 vee15 0 V=([^\n]+)\n", lambda m: f"\nBVEE15 vee15 0 V={up}*({m.group(1)})\n", n)
            n = _sub(r"\nBVCC15 vcc15 0 V=max\(min\(15,V\((rph?)\)-([\d.]+)\),0\)\n",
                     lambda m: f"\nBVCC15 vcc15 0 V=max(min(15,V({m.group(1)})-{float(m.group(2)) + xd:g}),0)\n", n)
        elif o_[0] == "n":
            n = _sub(r"\nBVCC15 vcc15 0 V=([^\n]+)\n", lambda m: f"\nBVCC15 vcc15 0 V={up}*({m.group(1)})\n", n)
            n = _sub(r"\nBVEE15 vee15 0 V=min\(max\(-15,V\((rnh?)\)\+([\d.]+)\),0\)\n",
                     lambda m: f"\nBVEE15 vee15 0 V=min(max(-15,V({m.group(1)})+{float(m.group(2)) + xd:g}),0)\n", n)
        else: raise SystemExit(f"power.deck: order={order}: p or n")
        opt("order", order)
    if und:   # the detector's LM393Bs sink wherever their sheet leaves the output unspecified (supply under 2 V, both inputs out of range)
        n = _sub(r"(\nX\S+ \S+ \S+ vcc15 vee15 prdt LM393BX)", r"\1 und=1", n, 2); opt("und", 1)
    if vos is not None:
        v_ = float(vos)
        n = _sub(r"\nBLMI 0 xlm I=([^\n]*)\*tanh\(([0-9.e+-]+)\*\(V\((\w+)\)-V\((\w+)\)\)\)\*V\(lmm\)-\(1-V\(lmm\)\)\*1m\*V\(xlm\)\n",
                 lambda m: f"\nBLMI 0 xlm I={m.group(1)}*tanh({m.group(2)}*(V({m.group(3)})-V({m.group(4)})+({v_:g})))*V(lmm)-(1-V(lmm))*1m*(V(xlm)-({v_:g}))\n", n)
        opt("vos", f"{v_:g}")
    if nospk is not None:
        r_ = 1e9 if float(nospk) == 1 else float(nospk)
        n = _sub(r"\nVSPK spk sp1 0\n(?:[RLC]\w* sp\d \S+ [^\n]+\n)+", f"\nVSPK spk sp1 0\nRSPKO sp1 {'spr' if chr(10) + 'RSNS spr 0 ' in n else '0'} {r_:g}\n", n); opt("nospk", f"{r_:g}")
    if plug is not None:
        tp_, how_ = float(plug[0]), plug[1]
        if how_ not in ("in", "out"): raise SystemExit(f"power.deck: plug={plug}: in or out")
        w_ = f"min(max((time-{tp_:g})/1m,0),1)"
        n = _sub(r"\nVSPK spk sp1 0\n", f"\nBPLG spk spq I=V(spk,spq)*(1e-9+1e3*{w_ if how_ == 'in' else '(1-' + w_ + ')'})\nVSPK spq sp1 0\n", n)
        head.append(f"* stimulus plug={tp_:g}:{how_}")
    if chord is not None:
        a_, t0_ = float(chord[0]), float(chord[1]); t1_ = float(chord[2]) if len(chord) > 2 else 1e9
        tau = f"(time-{t0_}-0.5*floor((time-{t0_})/0.5))"
        strs = "+".join(f"(({tau})>{0.008 * i:g})*exp(-(({tau})-{0.008 * i:g})/0.4)*sin(2*pi*{fr:g}*(({tau})-{0.008 * i:g}))"
                        for i, fr in enumerate((82.41, 123.47, 164.81, 207.65, 246.94, 329.63)))
        n = _sub(r"\nVIN in 0 SIN\([^\n]*\)\n", f"\nBSIG in 0 V=(time>{t0_})*(time<{t1_})*{a_ / 6:g}*({strs})\n", n)
        head.append(f"* stimulus chord={a_:g}:{t0_:g}:{t1_:g}")
    if di is not None:
        import soundfile as sf_
        fdi, d0_, s0_, du_ = di[0], float(di[1]), float(di[2]), float(di[3]); g_ = float(di[4]) if len(di) > 4 else 1.0
        if not os.path.isabs(fdi): fdi = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests/reference/signals", fdi)
        x_, fs_ = sf_.read(fdi); x_ = x_.mean(1) if x_.ndim > 1 else x_
        x_ = x_[int(round(s0_ * fs_)): int(round((s0_ + du_) * fs_))] * g_ * rhythm.INPUT_VOLTS
        nf_ = int(0.02 * fs_); x_[:nf_] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(nf_) / nf_)
        inc_ = os.path.splitext(out)[0] + "_di.txt"
        with open(inc_, "w") as f_:
            f_.write("VIN in 0 PWL(0 0 " + f"{d0_ - 1e-6:.9g} 0\n" + "".join(f"+ {d0_ + k / fs_:.9g} {v:.9g}\n" for k, v in enumerate(x_))
                     + f"+ {d0_ + len(x_) / fs_ + 1e-6:.9g} 0)\n")
        n = _sub(r"\nVIN in 0 SIN\([^\n]*\)\n", f"\n.include {inc_}\n", n)
        head.append(f"* stimulus di={os.path.basename(fdi)}:{d0_:g}:{s0_:g}:{du_:g}:{g_:g}")
    if hold is not None:
        a_, f_, t0_ = float(hold[0]), float(hold[1]), float(hold[2]) if len(hold) > 2 else 0.0
        d_ = supply.LM3886["drop"]
        n = _sub(r"\nBOUT out 0 V=[^\n]+\n",
                 f"\nBOUT out 0 V=V(lmm)*max(min((time>{t0_:g})*{a_:g}*sin(2*pi*{f_:g}*(time-{t0_:g})),max(V(rp)-{d_:g},0)),min(V(rn)+{d_:g},0))\n", n)
        head.append(f"* stimulus hold={a_:g}:{f_:g}:{t0_:g}")
    if muteoff is not None:   # the ride-through windows: from T on every mute is held off (30 uA keeps Q_B on, so Q_A never dumps prt; 1 mA
        #   more out of pin 8 than RMUTE's, so the LM3886 stays un-muted), and the loss shows what the rails do with the load still on
        w_ = f"min(max((time-{float(muteoff):g})/1m,0),1)"
        n = _sub(r"\nRMUTE m8p rn (\S+)\n", lambda m: f"\nRMUTE m8p rn {m.group(1)}\nBMOFA 0 prqbb I=30u*{w_}\nBMOFB m8p 0 I=1m*{w_}\n", n)
        # P1 (the rail-level mute): its two outputs' emitter currents supplied from outside, so QP1 / QP2 stay off whatever TRIP does
        n = _sub(r"\nRPQ p1t p1qe (\S+)\n", lambda m: f"\nRPQ p1t p1qe {m.group(1)}\nBMOFC 0 p1qe I=max(-V(p1t),0)/{m.group(1)}*{w_}\n", n)
        n = _sub(r"\nRPQ2 p1t p1qf (\S+)\n", lambda m: f"\nRPQ2 p1t p1qf {m.group(1)}\nBMOFD 0 p1qf I=max(-V(p1t),0)/{m.group(1)}*{w_}\n", n)
        if "\nRPQ3 " in n: n = _sub(r"\nRPQ3 p1t p1qg (\S+)\n", lambda m: f"\nRPQ3 p1t p1qg {m.group(1)}\nBMOFE 0 p1qg I=max(-V(p1t),0)/{m.group(1)}*{w_}\n", n)
        head.append(f"* stimulus muteoff={float(muteoff):g}")
    if refmute is not None:   # (R040's refM) from T on the amp's own mute is engaged as P1 engages it (0.6 mA out of QB3D's base network) with the mains
        #   on and the speaker switch held closed (1k across QMV's base, so the veto cannot act)
        w_ = f"min(max((time-{float(refmute):g})/10u,0),1)"
        n = _sub(r"\nQMV prq1b prmvb 0 BC846B\n", f"\nQMV prq1b prmvb 0 BC846B\nBRFMA prb3c 0 I=0.6m*{w_}*tanh(max(V(prb3c),0)/0.1)\nBRFMB prmvb 0 I=1m*{w_}*V(prmvb)\n", n)
        head.append(f"* stimulus refmute={float(refmute):g}")
    if ledopen:   # a single fault: the open circuit is ahead of the LED, so nothing pulls the mute JFETs' gates and QB3D's network sees no load
        n = _sub(r"\nVB3L prb3a prb3l DC 0\n", "\nVB3L prb3a prb3x DC 0\nRLEDO prb3x prb3l 1e12\n", n)
        head.append("* stimulus ledopen=1")
    if mkstuck is not None:   # a single fault: the stopper is driven from V instead of MK's output, 10 us from T
        n = _sub(r"\nRSTP mko lg1 ", f"\nBMKX mkx 0 V=V(mko)+({mkstuck[1]:g}-V(mko))*min(max((time-{mkstuck[0]:g})/10u,0),1)\nRSTP mkx lg1 ", n)
        head.append(f"* stimulus mkstuck={mkstuck[0]:g}:{mkstuck[1]:g}")
    if dcstate is not None:
        if dcstate not in ("play", "hold", "mainsloss"): raise SystemExit(f"power.deck: dcstate={dcstate}")
        if any(x is not None for x in (toff, drop, ramp, sig, fault, chord, di, plug, hold, muteoff, refmute)): raise SystemExit("power.deck: dcstate= takes no events")
        for nm_ in ("BSA ssa", "BSB ssb"):
            n = _sub(rf"\n{nm_} 0 V=([^\n]+)\n", lambda m: f"\n{nm_} 0 V=" + ("0" if dcstate == "mainsloss" else m.group(1).replace("sin(2*pi*60*time)", "1").replace("time", "1.0")) + "\n", n)
        n = _protection_only(_flatten_spksw(n))
        add_ = {"play": "", "hold": "VSTHOLD prt 0 DC 1.5\n",
                "mainsloss": "VSTRP rp 0 DC 30\nVSTRN rn 0 DC -30\nVSTRPH rph 0 DC 30\nVSTRNH rnh 0 DC -30\n"}[dcstate]
        i = n.index("\n"); n = n[:i] + f" (dcstate {dcstate})" + n[i:]   # a title of its own: the registry's key
        n = n[:n.rindex("\n.end")] + "\n" + add_ + BJT_DECL + ".end\n"
        head.append(f"* stimulus dcstate={dcstate}")
    if block:
        if any(x is not None for x in (sig, chord, di, plug, refmute, dcstate)): raise SystemExit("power.deck: block= takes mains events, hold=, fault= and muteoff= only")
        if hold is not None:   # the drive passes the JFET mute in the amp: it goes with the mute's gate line (full below -4 V, none above -1 V: the mute JFETs'
            #   pinch-off is -0.5 to -3 V), so a muted amp stops loading the reservoirs, as the whole amp does
            n = _sub(r"\nBOUT out 0 V=V\(lmm\)\*", "\nBOUT out 0 V=V(lmm)*min(max((-V(gb3)-1)/3,0),1)*", n)
        if fault is not None: n = _sub(r"\nBOUT out 0 V=\(time<([^)]*)\)\*\([^\n]*\)\+\(time>=", r"\nBOUT out 0 V=(time>=", n)   # the block has no LM3886: its output rests at 0 V until the fault
        n = _protection_only(n, live=hold is not None or fault is not None)
        i = n.index("\n"); n = n[:i] + " (block)" + n[i:]; opt("block", 1)
    if head:   # after the title and rhythm's own corner / stimulus lines (the title is the deck's key in ngrun's registry)
        i = n.index("\n"); n = n[:i + 1] + "\n".join(head) + "\n" + n[i + 1:]
    return ngrun.register("power.deck", n)


def switch_replay(n, vout, vgate):
    """the speaker switch, the speaker and the load behind it as they stand in the power deck n, driven by recorded voltages: the power
    amp's output (file vout) and the switch's gate drive (file vgate), each "time volts". verify/mute_tail.py uses it to replay an event with one
    of the two changed. Every part's line is the deck's own"""
    mod = lambda m: re.search(rf"^\.model {m} [^\n]*(?:\n\+[^\n]*)*", n, re.M).group(0)
    sw = re.search(r"^\.SUBCKT SPKSW (.*?)^\.ENDS", n, re.M | re.S).group(1); sw = [l for l in sw.splitlines() if re.match(r"(MA|MB|DTA|DTB|RTV) ", l)]
    ld = [l for l in n.splitlines() if re.match(r"(VSPK|RSPK|LSPK|RESP|LCES|CMES|RSNS|RLD) ", l)]; tm = re.search(r"^\.options temp=(\S+)", n, re.M)
    src = "\n".join(f'A{k} %vd([{p}]) f{k}\n.model f{k} filesource(file="{f}" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)'
                    for k, p, f in (("a", "a 0", vout), ("g", "g s", vgate)))
    body = "\n".join(re.sub(r" b ", " spk ", l, count=1) for l in sw)
    return ngrun.register("power.switch_replay", f"* the switch replayed\n{src}\n{body}\n{mod('CSD19536')}\n{mod('DSMCJ43CA')}\nRS s 0 100meg\n" + "\n".join(ld)
                          + f"\n.options reltol=1e-4 vntol=1e-7 temp={tm.group(1) if tm else 27}\n")
