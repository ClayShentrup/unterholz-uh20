"""Write and run the UH-20 as an ngspice netlist: the circuit the plug-in simulates (source/dsp/UH20Engine.h), part by part.
The input jack (2.2M bleeder, 100 nF film coupling, 1k, 1M) into Q1 (J201) and its follower; the Clip stage at the follower (always in
circuit: at Clip 0 the PGA2311 pair runs at its minimum and the path is unity; the LEDs' bias DAC and level shifter); the Drive branch
(the JFET-VCR limiter, the Drive pot, the degenerated J201 stage, the blend) when ANTRIEB is on (the engine runs it always; switched
out it does not reach the stack, so a static netlist leaves it out); the Mark
III stack with the tone pots as built (plain pot modules made to their laws: pots.py), Volume (HELL), the crunch's bass trim
(follower, scaled trim and its replica); Q2 and Q3 (J201) with the pad; the bass and Presence shelves (AC-coupled op-amps on +/-15 V,
within their swing); Master; Clip's makeup stage; the J201 long-tailed pair into the LM3886 (its op-amp macro, a servoed difference
stage), global feedback with Presence's gang A and TIEF's depth network; the speaker's impedance; Sag (a source impedance on the pair's
rails); the REC / AMP divider. Every J201 is the smooth-cutoff J201X / J201MX (j201_ps.lib; level1=1 for the vendor level-1 card).
Knob laws are the engine's (the tone, Sag, LAUT, SUMME and ANTRIEB pots from pots.py, the engine's Engine::Pots and AntPots; ANTRIEB's
four modules as built since 2026-12-16, no switch and no pot_pos floor).
(2026-12-03) discrete=1 swaps hardware/spice/blocks.py's parts in for the last behavioural blocks (the Drive blend, the limiter's
threshold and control amps, Sag's sense, soft limiter, reservoir and the regulators' injection; it also selects ngspice's KLU
solver, klu=1 alone for the macros; at TIEF + Sag it starts from tief_seed()); temp=T runs ngspice at T C.
Usage: rhythm.py AMP CLIP [k=v...]"""
import sys, subprocess, os, math, re
import aol   # (2026-12-17) the op-amp macros' open-loop DC gain
import importlib.util as _ngu; _ngs = _ngu.spec_from_file_location("ngrun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ngrun.py")); ngrun = _ngu.module_from_spec(_ngs); _ngs.loader.exec_module(ngrun)   # (2026-12-16) every ngspice run through ngrun.py: it counts only if ngspice exited cleanly and every analysis reached its end
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import supply
import blocks
import pots
# (2026-12-15) The one solver-option set every rhythm netlist runs under (emitted ahead of its .tran; power_thump.py, compare.py and
# every other user of netlist() inherit it): ngspice's gear integration at its default reltol 1e-3, and abstol 1e-11 A in place of the
# 1e-12 default. Why abstol: with the speaker switch's protection in (supply.protection()), the mutes' and the hold's JFET gates (J177
# JMH on pin 8, the B3 shunts JB3A / JB3B) sit at picoamp gate currents (pin 8's current -1.68 pA at 2.87 s, for example) and with
# 1 pA as the absolute current tolerance gear's step control chases them to a 2.5e-17 s step and ngspice aborts (2.8944 s into a
# power-on, "timestep too small" on JB3B; with JB3A / JB3B taken out it moves to JMH at 2.8753 s: no single device's model, the
# tolerance). abstol 1e-11 alone cures it (vntol at its default 1e-6 V); the circuit's smallest current that matters is mA.
# (2026-12-23) 1e-10 A: at 1e-11 the merged netlist (the pair's servo and the four JFET mutes in one deck) still stopped 26 ns into two
# audio runs of 14 (JB3A; Clip 10 / Drive 8 and Presence 10 at 3 kHz). Against 1e-11 the runs that finish differ by -96 dB or less at
# every probed node (Clip 0; Clip 5 / Drive 8 / Sag 10), the means by under 0.3 uV
SOLVER = "method=gear reltol=1e-3 abstol=1e-10"
def _vp(beta, vs1, r=1e3): return -(vs1 + (vs1 / (r * beta)) ** 0.5)   # the smooth card's Vto from the selection test's Vs1 at 1k
# (2026-12-15) The pair's named corners, pair=NAME (hardware/DESIGN.md "Calibration": each J201 accepted at beta 0.92..1.66 mA/V^2,
# the pair matched to Vs1 within 0.05 V; beta in A/V^2, Vto in V). Each sets jbA / jvA / jbB / jvB; a knob given
# explicitly wins. Nothing nulls the difference: it stands at the tap (at most 0.05 V), ahead of the Sallen-Key high-pass (R153). edge is the pair's round-4 corner (beta at the window's two ends, Vs1 0.20 / 0.25 V); edge_r the same
# two parts swapped; edge_lo / edge_hi both halves at one end of beta, Vs1 0.20 / 0.25 V.
PAIRS = {
    "card": dict(),
    "edge": dict(jbA=0.92e-3, jvA=_vp(0.92e-3, 0.20), jbB=1.66e-3, jvB=_vp(1.66e-3, 0.25)),
    "edge_r": dict(jbA=1.66e-3, jvA=_vp(1.66e-3, 0.25), jbB=0.92e-3, jvB=_vp(0.92e-3, 0.20)),
    "edge_lo": dict(jbA=0.92e-3, jvA=_vp(0.92e-3, 0.20), jbB=0.92e-3, jvB=_vp(0.92e-3, 0.25)),
    "edge_hi": dict(jbA=1.66e-3, jvA=_vp(1.66e-3, 0.20), jbB=1.66e-3, jvB=_vp(1.66e-3, 0.25)),
}
def with_pair(kn):
    """kn with pair=NAME expanded into PAIRS[NAME] (explicit knobs win)"""
    if "pair" not in kn: return kn
    k = {a: b for a, b in kn.items() if a != "pair"}
    if kn["pair"] not in PAIRS: raise SystemExit(f"rhythm.py: pair={kn['pair']}: one of {sorted(PAIRS)}")
    for a, b in PAIRS[kn["pair"]].items(): k.setdefault(a, b)
    return k
def taperA(x): return 0.2 * x if x <= 0.5 else 0.1 + 1.8 * (x - 0.5)
def audioLaw(x): return (81.0 ** x - 1) / 80   # the smooth audio law (v0.5)
def levelLaw(x):   # LAUT, SUMME, ANTRIEB (v0.5); (v0.5 final) below 0.02 a cubic fade meeting the exponential C2 (the engine's)
    if x >= 0.02: return 10 ** (-2 * (1 - x))
    k = 2 * math.log(10); L0 = 10 ** -1.96; S0 = k * L0; C0 = k * k * L0; X0 = 0.02   # a cubic matching value, slope and curvature at 0.02
    c = (C0 * X0 * X0 / 2 - S0 * X0 + L0) / X0 ** 3; b = (C0 - 6 * c * X0) / 2; a = S0 - 2 * b * X0 - 3 * c * X0 * X0; return x * (a + x * (b + c * x))
def cap_c1(h, w):   # (v0.5 final) the engine's capC1 / rampC1: the firmware laws' corners eased over +/- w
    return h if h < 1 - w else (1.0 if h > 1 + w else h - (h - (1 - w)) ** 2 / (4 * w))
def ramp_c1(x, w): return 0.0 if x < -w else (x if x > w else (x + w) ** 2 / (4 * w))
def pot_pos(v):   # (v0.5 final) the engine's potPos: a level pot's floor reached smoothly
    return min(math.sqrt(v * v + 0.0005 ** 2), 0.9995)
# (2026-12-13, no digital pots) PRÄSENZ: one shaft of four P11-class modules (Vishay Sfernice P11A), each its track with 2 ohm at
# each end (the engine's PresPots); the wiper of the linear modules from the input end, 1 - q / 10
PRES = dict(rend=2.0, a_rs=57.6, a_rm=10e3, a_rw=60.0, b_ra=47.5e3, b_r3=47.5e3, b_p=4.7e3, b_c=1.2e-9, pbk_c=22e-6, pbk_r=22e3)
def pres_wiper(p10): return min(max(1 - min(max(10 * p10, 0), 10) / 10, 0.0), 1.0)
def presence_track_a(p10):
    """gang A's 10k specific-taper module: its share of the track at knob 10 p10 (the v0.5 final law, sqrt(R^2 + 60^2) with R the
    PCHIP through (0, 10.047k) (2.5, 6.047k) (5, 2.047k) (7.5, 47 + 2k 0.5^0.6) (10, 0), less the 57.6 ohm and the module's end)"""
    q = min(max(10 * p10, 0), 10)
    return max(0.0, (math.hypot(presence_taper(q), PRES["a_rw"]) - PRES["a_rs"] - PRES["rend"]) / PRES["a_rm"])
def presenceR(p10):
    """Presence gang A: 57.6 ohm + the module (its end, then its track), as RPRS + RPR: the engine's presenceR"""
    return PRES["a_rs"] + PRES["rend"] + PRES["a_rm"] * presence_track_a(p10)
BSH = pots.BS
# (2026-12-15, the leakage ruling: the G form) the shelf's input coupling 4.7 uF polypropylene (was 10 uF PET) and a 4.7 uF bipolar
# electrolytic in its gain leg (CTBG, in series with RTBG): the stage's DC gain is 1, so CTBR's leakage into RTBR's 1M is not
# multiplied onto TIEFEN's and PRÄSENZ's elements; a 22 uF film DC block with 22k to ground (CPBK / RPBK) into the Presence stage
BS_CTBR, BS_CTBG = 4.7e-6, 4.7e-6
def bass_shelf(bass):
    """(v0.5 final) the BASS shelf (the engine's bassShelf, placement (c)): between Q3's follower (b3) and the Presence shelf (b3b), an
    op-amp half AC-coupled (4.7u polypropylene, 1M to ground: the follower rests at 11.9 V, and an op-amp referenced there could not
    swing up on these rails); (2026-12-16, the op-amp headroom check) an OPA2197 half on +18 / -15 V (was an OPA2134 on +/-15 V: on the
    hot rows its demand passed the OPA2134's guaranteed swing at the regulators' minimum), its output within its swing (srail -14.98 /
    +17.98 V, knee 0.25, as the engine): a 1/G0 divider (Rf over Rg) into
    its + input, gain 1 + Zf / Zg with Zf = Rf + (Rb || Cb) and Zg = Rg + (Rc || Cc). (2026-12-13) Rb and Rc are two specific-taper
    modules on TIEFEN's shaft (pots.shelf_rb_built / shelf_rc_built), each on its conductive land (its end resistance) over its idle half:
    at the reference Bass both are, and the stage is flat"""
    b = BSH; rb = pots.shelf_rb_built(bass); rc = pots.shelf_rc_built(bass)
    # (2026-12-16, C3: the law refit) the b3s cut D's halves replaced by C3's: its 1/2 summer ahead of CTBR is the cut (SHB, SHP and SHQ
    # stay inside their swing at +12 dB) and MK's x2 the make-up; RTB2 is Rg again
    return (f"* BASS shelf ({'boost' if pots.shelf_rb(bass) > 0 else 'cut' if pots.shelf_rc(bass) > 0 else 'flat'}: Rb {rb:.6g}, Rc {rc:.6g})\nCTBR k3sumo bsx {BS_CTBR:.6g}\nRTBR bsx 0 1Meg\n"
            f"RTB1 bsx bsi {b['rf']:.6g}\nRTB2 bsi 0 {b['rg']:.6g}\n{opamp('SHB', 'bsi', 'V(bsn)', 'b3b', aol.gbw(OPA), OPA['sr'], -14.98, 17.98, 0.25, srail('1e6*(V(bsi)-V(bsn))', -14.98, 17.98, 0.25))}\nRTBF b3b nbf {b['rf']:.6g}\nRTBB nbf bsn {rb:.6g}\nCTBB nbf bsn {b['cb']:.6g}\n"
            f"CTBG bsn bsg {BS_CTBG:.6g}\nRTBG bsg nbg {b['rg']:.6g}\nRTBC nbg 0 {rc:.6g}\nCTBC nbg 0 {b['cc']:.6g}")
def presence_shelf(pres, kn=None):
    """Presence gang B (2026-12-13, plain pots): a Baxandall treble stage between the bass shelf (b3b, 0 V DC) and the Master network
    (b3s), one OPA2134 half (SHP), inverting: 47.5k in (RPA1) and 47.5k back (RPA2); a 4.7k linear P11A module from the stage's input to
    its output (RPW1 / RPW2: its two sections, 2 ohm at each end), its wiper through 47.5k (RP3) and 1.2 nF (CP) to the inverting input;
    the other half (SHQ) a unity inverter (RPI1 / RPI2, 10.0k). Flat at 5 (the wiper mid-track), +/-6 dB about 2 kHz at the ends: the
    engine's PresPots::shelfB. (2026-12-16, the op-amp headroom check) both OPA2197 halves on +18 / -15 V (were an OPA2134 on +/-15 V),
    within their swing (srail -14.98 / +17.98 V, knee 0.25; the engine's combined stage: +/-14.98 V, the inverter's turn of the other)."""
    P = PRES; a = pres_wiper(pres)
    return (f"* PRESENCE gang B: Baxandall treble, wiper at {a:.4f} of the 4.7k module from the input end\n"
            f"CPBK b3b b3c {P['pbk_c']:.6g}\nRPBK b3c 0 {P['pbk_r']:.6g}\n"
            f"RPA1 b3c pvg {P['b_ra']:.6g}\nRPA2 pbx pvg {P['b_ra']:.6g}\nRPW1 b3c pw {P['rend'] + a * P['b_p']:.6g}\nRPW2 pw pbx {P['rend'] + (1 - a) * P['b_p']:.6g}\n"
            f"RP3 pw pwc {P['b_r3']:.6g}\nCP pwc pvg {P['b_c']:.6g}\n{opamp('SHP', '0', 'V(pvg)', 'pbx', aol.gbw(OPA), OPA['sr'], -14.98, 17.98, 0.25)}\n"
            f"RPI1 pbx pvi 10k\nRPI2 b3s pvi 10k\n{opamp('SHQ', '0', 'V(pvi)', 'b3s', aol.gbw(OPA), OPA['sr'], -14.98, 17.98, 0.25)}")
def reverb_circuit(reverb, kn=None):
    """HALL (v0.6): analog three-spring reverb (Accutronics 9EB3C1B) tapped from SHP's output (pbx) and summed into SHQ's virtual
    ground (pvi) through RMXR (10k), ahead of SUMME so both REC and AMP hear it and dry polarity matches without an extra stage.
    Send: 10k / 7.5k divider into a 150 Hz Sallen-Key high-pass (10 nF x2, 68.1k, 158k) and OPA2134 driver (RD, +/-15 V) with
    pre-emphasis (3.32k, 1.0k, 100 nF) driving the 127 mH / 58 ohm input coil via 47 ohm (RRDS). Recovery: 409 mH / 200 ohm output
    coil into 332k (RRLD) and OPA1655 (RR, +/-15 V) with matching de-emphasis (110 ohm, 8.45k || 2.7 nF + 35.7k || 12 nF).
    Return: 4.7 uF (CRV) + 499 ohm (RREVS) into a dual-gang 10k linear HALL pot (gang 2 shunting rvt to ground, gang 1 dividing
    rvt -> rvw; -120.6 dB off-isolation at HALL = 0) and RMXR = 10k into pvi."""
    x = min(max(float(reverb) / 10.0, 0.0), 1.0)
    r2 = 2.0 + x * 10e3
    r1a = 2.0 + (1.0 - x) * 10e3
    r1b = 2.0 + x * 10e3
    return (f"* HALL (spring reverb, knob {float(reverb):.4g}: Accutronics 9EB3C1B, OPA2134 driver RD, OPA1655 recovery RR, dual B10K pot -> SHQ pvi)\n"
            f"RDV1 pbx rdv 10k\nRDV2 rdv 0 7.5k\nCSD1 rdv rdm 10n\nCSD2 rdm rdp 10n\nRSD1 rdm rdn 68.1k\nRSD2 rdp 0 158k\n"
            f"RSDF rdo rdn 3.32k\nRSDG rdn rdg 1k\nCSDG rdg 0 100n\n"
            f"{opamp('RD', 'rdp', 'V(rdn)', 'rdo', aol.gbw(OPA2134), OPA2134['sr'], -14.5, 14.5, 0.5, None, kn)}\n"
            f"RRDS rdo tki 47\nLTKI tki tkia 127m\nRTKI tkia 0 58\n"
            f"VTK tke 0 DC 0\nLTKO tke tkoa 409m\nRTKO tkoa rrp 200\nRRLD rrp 0 332k\n"
            f"RRG rrn 0 110\nRRF rro rrm 8.45k\nCRF rro rrm 2.7n\nRRL rrm rrn 35.7k\nCRL rrm rrn 12n\n"
            f"{opamp('RR', 'rrp', 'V(rrn)', 'rro', aol.gbw(OPA1655), OPA1655['sr'], -14.5, 14.5, 0.5, None, kn)}\n"
            f"CRV rro rvc 4.7u\nRREVS rvc rvt 499\n"
            f"RREV2 rvt 0 {r2:.6g}\nRREV1A rvt rvw {r1a:.6g}\nRREV1B rvw 0 {r1b:.6g}\nRREVP rvw 0 1Meg\nRMXR rvw pvi 10k")
def srail(x, lo, hi, k):
    """the engine's softRail as an ngspice expression: x (a V(node)) itself up to k from a limit, then an exponential approach to it
    (an output stage saturating smoothly, as the engine's buf() (k 0.25 V) and LM3886 (k 1 V) do; a hard clamp aliased)"""
    a, b = f"({hi - k:.9g})", f"({lo + k:.9g})"
    return f"(({x}) > {a} ? ({hi:.9g})-{k:g}*exp(-(({x})-{a})/{k:g}) : (({x}) < {b} ? ({lo:.9g})+{k:g}*exp((({x})-{b})/{k:g}) : ({x})))"
def opx(kn):
    """(combo-ss) the power-event netlists (the real supply with the protection) put the stages whose behaviour at a power event
    matters on uh20_opamps.lib's OPAMPX (live supply pins, input range, input steering diodes, load-dependent swing, current limit; copied
    from Rickhouse): every stage in OPX_STAGES. opx=0 keeps the round-6 macros (the engine's), opx=1 forces OPAMPX"""
    return kn is not None and kn.get("opx", 1 if (kn.get("supply", "ideal") != "ideal" and kn.get("protect", 1) > 0.5) else 0) > 0.5
# (combo-ss, 2026-12-15, the OPAMPX port) each op-amp stage's part and supply pins: stage -> (uh20_opamps.lib part, + supply node, - supply
# node). With opx(kn) (the power-event netlists) opamp() puts a stage listed here on that part with its pins on those nodes, so it sees
# the supplies collapse and its own input range and swing; the round-6 macro (constant rails) stays for the engine's netlists. A part or
# supply change is an entry here (lmk15, 3bd90e8: the shelves and BLMK to OPA2197 on +18 / -15 V, the followers and the blend on VHR).
# Not here: the LM3886 (its own live model).
OPX_STAGES = {
    "BUFI": ("OPA1655X", "vcc15", "vee15"),   # the input follower, OPA1655DR on +/-15 V (bom_parts)
    "BUF1": ("OPA197X", "vhr", "vrn"),
    "BUF3": ("OPA197X", "vhr", "vrn"),
    "BUFD": ("OPA197X", "vhr", "vrn"),   # Q1's, Q3's and the Drive stage's followers: OPA2197 halves on the 21.5 V headroom rail and its -2.5 V return
    "BD2": ("OPA197X", "dd", "0"),
    "BRF": ("OPA197X", "dd", "0"),   # the difference stage's two buffers, 18 V
    "BLMK": ("OPA197X", "dd", "vee15"),
    "DTA": ("OPA197X", "dd", "vee15"),
    "DTB": ("OPA197X", "dd", "vee15"),
    "LSB": ("OPA197X", "dd", "vee15"),
    "SHB": ("OPA197X", "dd", "vee15"),
    "SHP": ("OPA197X", "dd", "vee15"),
    "SHQ": ("OPA197X", "dd", "vee15"),
    "BN1": ("OPA197X", "dd", "vee15"),
    "BRB": ("OPA197X", "dd", "vee15"),
    "BN2": ("OPA197X", "dd", "vee15"),
    "BN3": ("OPA197X", "dd", "vee15"),
    "CO": ("OPA197X", "dd", "vee15"),
    "K3INV": ("OPA197X", "dd", "vee15"),
    "K3FOL": ("OPA197X", "dd", "vee15"),
    "K3SUM": ("OPA2140X", "dd", "vee15"),   # (2026-12-24, R165) an OPA140
    "MK": ("OPA197X", "dd", "vee15"),
    "LPO": ("OPA197X", "dd", "vee15"),
    "BSK": ("OPA197X", "dd", "vee15"),
    "LTT": ("OPA197X", "dd", "vee15"),
    "SAS": ("OPA197X", "dd", "vee15"),
    "SRV": ("OPA197X", "dd", "vee15"),   # +18 / -15 V: the limiter's makeup, rectifier (2) and detector buffer; the shelves; the blend; Clip's output stage; C3; the x2; the loop's difference amplifier and Sallen-Key; Sag's limiter output, ideal diode and reservoir buffer
    "TH": ("OPA197X", "vhr", "vrn"),
    "TRB": ("OPA197X", "dd", "0"),
    "THB": ("OPA197X", "vhr", "vrn"),
    "CT": ("OPA197X", "dd", "0"),
    "TRD": ("OPA197X", "dd", "0"),
    "CLL": ("OPA197X", "dd", "0"),
    "CLH": ("OPA197X", "dd", "0"),
    "VRB": ("OPA197X", "dd", "0"),   # 18 V: the threshold amp, the control amp with its trim and clamps, Sag's reference
    "CLA": ("OPA197X", "vcc15", "vee15"),
    "CLW": ("OPA197X", "vcc15", "vee15"),
    "CLR": ("OPA197X", "vcc15", "vee15"),
    "CRW": ("OPA197X", "vcc15", "vee15"),
    "CLX": ("OPA197X", "vcc15", "vee15"),
    "SNA": ("OPA197X", "vcc15", "vee15"),
    "SNB": ("OPA197X", "vcc15", "vee15"),
    "LTI": ("OPA197X", "vcc15", "vee15"),
    "LTS": ("OPA197X", "vcc15", "vee15"),
    "INN": ("OPA197X", "vcc15", "vee15"),
    "INP": ("OPA197X", "vcc15", "vee15"),   # +/-15 V: Clip's modules and their rest; Sag's sense rectifier, limiter input, tail sink and injections
    "SBF": ("OPA2134", "vcc15", "vee15"),
    "SBV": ("OPA2134", "vcc15", "vee15"),   # the LEDs' bias followers, one OPA2134 on +/-15 V
    "RD": ("OPA2134", "vcc15", "vee15"),    # HALL spring reverb driver (OPA2134 half on +/-15 V)
    "RR": ("OPA1655X", "vcc15", "vee15"),   # HALL spring reverb recovery (OPA1655DR on +/-15 V)
}
# (2026-12-23) every op-amp stage of the netlist is listed: with opx(kn) a stage missing here stops the build (opamp()), so a new stage
# cannot stay on constant rails in a power-event netlist unseen. The macros-only build (discrete=0) keeps ideal sources for the blocks
# discrete=1 builds, so the power-event netlists need discrete=1 (netlist() refuses the pair).
# (2026-12-16) the reference followers written as ideal sources, on OPAMPX in the power-event netlists: each an OPA2197 half on the
# 18 V supply (bom_parts' op-amp packing), its input the divider it buffers
PORT_FOLLOWERS = [
    ("BLREF lref 0 V=V(lrd)", "* LREF: OPA197X on dd / 0 (the 9 V reference's follower)\nXLREF lrd lref lref dd 0 OPA197X"),
    ("BLMR lmr 0 V=V(lmrd)", "* BLMR: OPA197X on dd / 0 (the makeup's rest follower)\nXBLMR lmrd lmr lmr dd 0 OPA197X"),
    ("VSREF srf 0 DC -2.048", "* VSREF: the LM4040C20 as a part, its feed 10k from -15 V\nXSUR 0 srf LM4040X25 vr=2.048\nRSUV srf vee15 10k"),
    ("VRN vrn 0 DC -2.5", "* VRN: the headroom rail's return, an LM4040C25 as a part, its feed 1.0k from -15 V, 100 uF across it\nXVRN 0 vrn LM4040X25\nRVRN vrn vee15 1k\nCVRN 0 vrn 100u"),
    ("VGN vgn 0 DC -15", "* Sag's -15 V is the op-amps' own rail\nVGN vgn vee15 DC 0"),
]
def port_followers(n):
    for old, new in PORT_FOLLOWERS:
        n = re.sub(rf"(?m)^{re.escape(old)}$", lambda m: new, n)
    return n
_OPXKN = None   # the knobs of the netlist being built (set by _netlist()), for the call sites that pass no kn
def opx_stage(nm, inp, inn, out):
    """the OPAMPX instance line for a stage in OPX_STAGES"""
    part, vp_, vn_ = OPX_STAGES[nm]; return f"X{nm} {inp} {inn} {out} {vp_} {vn_} {part}"
# (2026-12-16, opamp_headroom.py) per-op-amp output limits, name -> (lo, hi): the check sets every op-amp's limits wide (its unclipped
# demand) or at its supply's guaranteed minimum less its guaranteed swing; empty (the default) leaves every macro as written
RAILMAP = {}
def opamp(nm, inp, fb, out, gbw, sr, lo, hi, k, ideal_expr=None, kn=None):
    """an op-amp macro (round 6): an integrator x with x' = SR tanh(2 pi GBW e / SR), e = V(inp) - fb (fb: the inverting input, an
    expression in V(out)): open-loop gain 2 pi GBW / s for small errors, slew-limited at SR for large ones (a differential input stage's
    tanh); the output is srail(x), and the anti-windup Gaw (x - srail(x)) holds x within C SR tanh(...) / Gaw <= C SR / Gaw (20 mV
    for the OPA2197, 19 mV for the LM3886) of the output (no wind-up). That hold, not srail's asymptote, sets the ceiling: the output
    tops out where x - srail(x) reaches C SR / Gaw, inside lo / hi by 0.163 V at k 0.25 (0.65 k: the followers' 17.82 V) and 0.817 V
    at k 1 (the LM3886), through a C1 corner about 0.2 V wide; srail() alone would reach the rails. (fid05: this said the output
    saturates "at its rails as srail()"; the engine models the macro as it is: opRail, LongTailPair's LM.) kn['ideal'] = 1: the
    round-5 ideal stage, ideal_expr (as the engine's buf / softRail). (2026-12-17) R{nm}X = a0 / (2 pi GBW C) across x: the part's
    open-loop DC gain (aol.py, the sheet's typical at RL 2k; aol.CORNER = 'min' its minimum), the integrator's DC path"""
    if kn is not None and kn.get("ideal", 0) > 0.5: return f"B{nm} {out} 0 V={ideal_expr}"
    k2 = kn if kn is not None else _OPXKN
    m_ = re.fullmatch(r"V\((\w+)\)", fb.strip())
    if opx(k2) and nm != "OUT" and not (nm in OPX_STAGES and m_): raise SystemExit(f"opamp {nm}: no supply pins in rhythm.OPX_STAGES (a power-event netlist puts every op-amp on its live rails)")
    if nm in OPX_STAGES and m_ and opx(k2): return f"* {nm}: {OPX_STAGES[nm][0]} on {OPX_STAGES[nm][1]} / {OPX_STAGES[nm][2]} (OPX_STAGES)\n" + opx_stage(nm, inp, m_.group(1), out)
    lo, hi = RAILMAP.get(nm, (lo, hi))
    C, gaw = 1e-9, 1.0
    part = getattr(gbw, "part", None)   # (2026-12-17) the part's own open-loop DC gain: aol.py; every call site passes aol.gbw(PART)
    if part is None: raise ValueError(f"opamp {nm}: pass the GBW as aol.gbw(PART) so the macro carries its part's a0")
    rx = aol.leak(part, 2 * math.pi * gbw * C)   # a0 / gm, gm = 2 pi GBW C: the pole at GBW / a0
    return (aol.corner_line() + f"* {nm}: op-amp macro, GBW {gbw / 1e6:g} MHz, slew {sr / 1e6:g} V/us, rails {lo:g} / {hi:g} V (knee {k:g} V)\n"
            f"B{nm}I 0 x{nm} I={C * sr:.9g}*tanh({2 * math.pi * gbw / sr:.9g}*(V({inp})-({fb})))\n"
            f"C{nm} x{nm} 0 {C:g}\n"
            f"B{nm}W x{nm} 0 I={gaw:g}*(V(x{nm})-{srail(f'V(x{nm})', lo, hi, k)})\n"
            f"R{nm}X x{nm} 0 {rx:.6g}\n"
            f"B{nm} {out} 0 V={srail(f'V(x{nm})', lo, hi, k)}")
OPA = dict(gbw=10e6, sr=20e6, part="OPA2197")      # OPA2197 (the rail-to-rail followers): 10 MHz, 20 V/us
OPA2140 = dict(gbw=11e6, sr=20e6, part="OPA2140")   # OPA140 / OPA2140 (C3's summer, for its hiss: R165): 11 MHz, 20 V/us (TI SBOS498F)
OPA1655 = dict(gbw=20e6, sr=24e6, part="OPA1655")  # OPA1655 (the input follower, v0.5): unity-gain bandwidth 20 MHz, 24 V/us (TI SBOS901C)
LM3886 = dict(gbw=8e6, sr=19e6, part="LM3886")
PRT_REST = 20.038   # (power05) the protection's timing node at rest on the real supply (supply.protection(): power_thump.py prints it, 20.038 V with the speaker switch's LED driver; 20.015 V with the G9EB's, 19.982 V with the G2RL's Darlington)
# (L) the loop's difference amplifier: an OPA2197 half on +18 / -15 V, gain 7.87k / 5.6k (the tap at 0.2851 of the old speaker voltage)
L_PARTS = dict(cpr=0.1e-6, rnf=28.0e3, rdeep=20.5e3, cdeep=33e-9, rfb=5.23e3, cfb=1.33e-6, cfbt=1.568e-6, rprs=49.9,
               rka=1.00e3, rkb=34.8e3, ck=0.33e-6, rk1=16.5e3, rk2=34.0e3, rlf=2.74e3, rlg=1.24e3, clg=100e-6, rb=2.7e3, rc=634, cc=8.2e-9,
               rot=100e3, roi=2.67e6)
# (R155, 2026-12-24) RLF 2.74k (was 4.42k), RLG 1.24k (2.00k): the same gain, and RLF next to RLP 2.7k, so the LM3886's bias current meets nearly the same
# resistance at both inputs and the output's worst DC goes from 12.9 to 11.0 mV. RNC 634 (750) and CNC 8.2n (7.5n; a KEMET GoldMax C0G, 1 %) keep the loop
# where it was: verify/lm3886_stability.py
# (2026-12-24, the output's offset trimmer, TR-OUT) 100k, 25 turns, across +/-15 V, its wiper through ROI 2.67M to the foot of the LM3886's feedback divider
# (lfc: CLG shorts it for audio, so neither the rails' noise nor ROI's own reaches the sound). At DC its current runs through RLF: +/-15.4 mV at the
# output, 1.4 times the worst offset (11.0 mV: LM_ERR). It is there for the speaker switch: when that opens, the cone springs back from whatever DC stood
# on it and the speaker itself makes about DC / Qes. verify/offset_trim.py: range, set point, drift
# (L, 2026-12-16 R1) the LM3886's signal gain is 1 + RLF / RLG = 3.21 through the band (the divider throws away less: 0.972 of the tap)
# and only its noise gain rises above the band: Rc + Cc in series between its inputs (input lead-lag, TI SNOA486B AN-1604 sections 3
# and 5; SBOA528 circuit 1). With RLP as the + input's source, 1 / beta = (1 + RLF / RLG || (Rc + RLP)) (Rc + RLP) / Rc = 21.2 above
# the 1/beta pole 1 / (2 pi Rc Cc) = 30.6 kHz; its zero 1 / (2 pi Cc (Rc + RLP + RLF || RLG)) = 4.6 kHz. Cc blocks DC: the signal
# gain and the DC path are those of RLF / RLG alone.
def out_trim(dc=None):
    """TR-OUT's wiper, 0 (vee15) to 1 (vcc15): the middle with no offset in the deck, else where the output stands at dc (V) with supply.LM_OS's offset"""
    if dc is None: return 0.5
    a, e = L_PARTS, supply.LM_ERR; os_ = supply.LM_OS * (e["vos"] + (e["ib"] + e["ios"] / 2) * a["rlf"] - (e["ib"] - e["ios"] / 2) * a["rb"]); w = 0.5
    for _ in range(20): w = 0.5 + (os_ - dc) * (a["roi"] + a["rot"] * w * (1 - w) + a["rlg"]) / a["rlf"] / 30.0
    if not 0 <= w <= 1: raise SystemExit(f"rhythm.out_trim: {dc} V is out of TR-OUT's range")
    return w
def l_chain(kn):
    a = L_PARTS; w = out_trim(supply.TRIM_DC)
    return (f"* (L) the tap -> RKA / RKB -> the Sallen-Key high-pass (OPA2197, +18 / -15 V) -> the LM3886 at 1 + RLF / RLG (RLG through CLG)\n"
            f"RKA lpo kd {a['rka']:g}\nRKB kd 0 {a['rkb']:g}\nCK1 kd k1 {a['ck']:g}\nCK2 k1 kp {a['ck']:g}\nRK1 k1 ko {a['rk1']:g}\nRK2 kp 0 {a['rk2']:g}\n"
            f"* RLP, the data sheet's RB (SNAS091C application note 5): in series with the LM3886's + input; no current into the pin when its rails are below 1.5 V and the SK's are not\nRLP ko kb {a['rb']:g}\n"
            f"* Rc + Cc between the LM3886's inputs: the noise gain above the band (input lead-lag); no signal current while the chip holds its inputs together\nRNC kb nca {a['rc']:g}\nCNC nca lfm {a['cc']:g}\n"
            + opamp('BSK', 'kp', 'V(ko)', 'ko', aol.gbw(OPA), OPA['sr'], -14.98, 17.98, 0.25, srail('V(kp)', -14.98, 17.98, 0.25), kn) + "\n"
            f"RLF out lfm {a['rlf']:g}\nRLG lfm lfc {a['rlg']:g}\nCLG lfc 0 {a['clg']:g}\n"
            f"* TR-OUT, the output's offset trimmer, its wiper at {w:.4f}\nROTA vcc15 ofw {(1 - w) * a['rot'] + 1:.8g}\nROTB ofw vee15 {w * a['rot'] + 1:.8g}\nROI ofw lfc {a['roi']:g}\n")
DIFF = dict(r1=5.6e3, r2=7.87e3)   # (round 7b) the difference amplifier: R2 = 22k + 5.6k, gain 1 + 22k / 5.6k as round 6's LM3886 stage    # LM3886: 8 MHz gain-bandwidth, 19 V/us; its own 22k / 5.6k feedback (gain 4.93)
def jm(kn):
    """the J201: (element letter, model, card). Default J201MX (j201_ps.lib: the smooth cutoff with the knee fitted to the datasheet's
    measured output curves, as the engine); smooth=1 J201X (level 1's knee); level1=1 the vendor level-1 card"""
    if kn.get("level1", 0) > 0.5: return ("J", "J201", "j201_level1.lib")
    return ("X", "J201X", "j201_ps.lib") if kn.get("smooth", 0) > 0.5 else ("X", "J201MX", "j201_ps.lib")
def _ref(kn):
    """the LM3886 difference stage's reference. (round 4, refcm=1) the drains' common mode: 2.2M from each drain into 0.1 uF (0.11 s), so
    the reference follows the pair's common mode (the supply, Sag's regulators, warm-up) instead of lagging drain 1 by 10 s; in the
    audio band it is still a fixed voltage, so the LM3886 sees drain 2 as before. refcm=0: drain 1 through 10M / 1 uF, with the J177
    fast start (round 7b, power05)"""
    if kn.get("refcm", 1) > 0.5:
        return "* (round 4) the reference: the drains' common mode, 2.2M from each into 0.1 uF (0.11 s)\nRRFA pa rfa 2.2Meg\nRRFB pb rfa 2.2Meg\nCRFA rfa 0 0.1u\n"
    return "RRFA pa rfa 10Meg\nCRFA rfa 0 1u\n* (power05) the reference's fast start: a J177 (1k from drain 1) holds the reference\n*   at drain 1 while the timing node prt is low (power-up, mains loss, a DC fault), so the reference has no 10 s settling on the\n*   power-up path, and the servo sees the pair's own difference (drain 2 - drain 1) and balances it before the mute lets go; prt lifts\n*   its gate through 10M and it lets go at prt ~ 11 V (1.1 s); at rest the gate sits at prt (20.04 V, held there by the switch\n*   driver's BZX79C18), past the J177's 2.5 V cutoff at drain 1's highest swing and within its 25 V rating at its lowest\nRSW " + ("bd2" if kn.get("servo", 1) < 0.5 else "pa") + " prsw 1k\nJRS prsw prjg rfa J177\nRRG prt prjg 10Meg\n"
def power(pres, rail, kn):
    """Long-tailed pair, LM3886 and feedback with Presence, from the pair's first gate lg1. Rails: fixed at +/-rail by default (a pair
    (lo, hi): the - and + rails apart, as netlist() passes them)
    (an ideal supply); supply=rheo or supply=active builds the real supply (supply.py) and limits the LM3886 at its live rails: (power05)
    esag=S sets the v0.3 element (default: sag), sag the v0.5 Sag as on the ideal supply, protect=0 leaves out
    the speaker protection (supply.protection(), the LM3886's mute and the speaker switch)."""
    rlo, rhi = rail if isinstance(rail, tuple) else (-rail, rail)
    t = """* long-tailed pair, compensation, coupling into the LM3886 (gain 1 + 22k/5.6k, limited at the rails)
@A pa lg1 tail @M
@B pb lg2 tail @M
RDA vpf pa 22k
RDB vpf pb 22k
RTL tail vnf 30k
* (2026-12-16) the pair's rails filtered: each through 100 ohm with 220 uF to ground (corner 7.2 Hz)
RVPF vp vpf 100
CVPF vpf 0 220u
RVNF vn vnf 100
CVNF vnf 0 220u
CCMP pb 0 220p
"""
    if kn.get("ac", 0) > 0.5:   # (round 6 and before) drain 2 AC-coupled into the LM3886's + input, inside the global loop
        t += "C6 pb pin 1u\nRPIN pin 0 47k\n"
    else:   # (round 7b) DC-coupled: the LM3886 as a difference amplifier on (drain 2 - ref); both buffered; the reference: _ref()
        d = DIFF
        t += f"""* the LM3886 as a difference amplifier (round 7b, DC-coupled): gain {d['r2'] / d['r1']:.6g} on (drain 2 - ref), ref = drain 1 through 10M / 1u
*   (0.16 Hz), both buffered (OPA2197 followers on the 18 V supply); drain 2 keeps round 6's 1u / 47k as its load
C6 pb p6 1u
RPIN p6 0 47k
{_ref(kn)}{opamp('BD2', 'pb', 'V(bd2)', 'bd2', aol.gbw(OPA), OPA['sr'], 0.02, 17.98, 0.25, 'V(pb)', kn)}
{opamp('BRF', 'rfa', 'V(brf)', 'brf', aol.gbw(OPA), OPA['sr'], 0.02, 17.98, 0.25, 'V(rfa)', kn)}
RDP bd2 pin {d['r1']:g}
RDG pin 0 {d['r2']:g}
RDM brf pinm {d['r1']:g}
RDF pinm lpo {d['r2']:g}
"""
    t = t.replace("@A", jm(kn)[0] + "A").replace("@B", jm(kn)[0] + "B").replace("@M", jm(kn)[1])
    kind = kn.get("supply", "ideal")
    prot = kind != "ideal" and kn.get("protect", 1) > 0.5
    t += supply.SWITCH_MODELS
    if kind == "ideal" and kn.get("ac", 0) < 0.5:   # the timing node at its rest (protection() is on the real supply; protect=0 below)
        t += f"* (power05) the protection's timing node at rest (supply.protection(), the real supply's .op)\nVPRT prt 0 DC {PRT_REST:g}\n"
    if kind == "ideal":
        if kn.get("ac", 0) > 0.5:
            t += opamp('OUT', 'pin', f'V(out)*{5.6 / 27.6:.9g}', 'out', aol.gbw(LM3886), LM3886['sr'], rlo, rhi, 1.0, srail(f'{1 + 22 / 5.6:.9g}*V(pin)', rlo, rhi, 1.0), kn) + "\n"
        else:   # (L) the loop's difference amplifier is an OPA2197 half on +18 / -15 V
            t += opamp('LPO', 'pin', 'V(pinm)', 'lpo', aol.gbw(OPA), OPA['sr'], -14.98, 17.98, 0.25, srail(f'{DIFF["r2"] / DIFF["r1"]:.9g}*(V(bd2)-V(brf))', -14.98, 17.98, 0.25), kn) + "\n"
            t += l_chain(kn) + opamp('OUT', 'kb', 'V(lfm)', 'out', aol.gbw(LM3886), LM3886['sr'], rlo, rhi, 1.0, srail(f'{1 + L_PARTS["rlf"] / L_PARTS["rlg"]:.9g}*V(kb)', rlo, rhi, 1.0), kn) + "\n"
        t += "* the speaker (round 5): Re 6.4, Le 0.6m, motional 85 Hz resonance (Res 53, Lces 19.9m, Cmes 176u); VSPK senses its current\n" + supply.speaker(relay=False, sense=kn.get("discrete", 0) > 0.5).split("\n", 1)[1]
    else:   # (power05) the real supply (supply.py): the LM3886 macro on its live rails (the difference stage's own inputs), muted by its
        #     pin 8, the speaker after the speaker switch, and the protection itself (protect=0: without them, as before power05)
        if kn.get("ac", 0) > 0.5: raise SystemExit("supply=rheo|active is built for the DC-coupled stage (ac=0)")
        t += (supply.MODELS + ("" if kn.get("discrete", 0) > 0.5 else blocks.MODELS if prot else "")
              + supply.supply(kind, kn.get("esag", kn.get("sag", 0)), explicit=prot)
              + opamp('LPO', 'pin', 'V(pinm)', 'lpo', aol.gbw(OPA), OPA['sr'], -14.98, 17.98, 0.25, srail(f'{DIFF["r2"] / DIFF["r1"]:.9g}*(V(bd2)-V(brf))', -14.98, 17.98, 0.25), kn) + "\n"
              + l_chain(kn) + supply.lm3886_live("kb", "lfm", mute=prot) + supply.speaker(relay=prot, sense=kn.get("discrete", 0) > 0.5) + (supply.protection() if prot else ""))
        if not prot: t += f"VPRT prt 0 DC {PRT_REST:g}\n"   # (protect=0) the timing node at its rest: the fast start open, the speaker straight on the output
    g = min(max(kn.get("sag1", 0) / 10, 0), 1)
    if g > 0: t += f"""* SAG (v0.3.1 to v0.4.1, sag1=S): speaker current (0.1 ohm sense in the speaker's return, precision full-wave rectifier, 1 V/A) -> 2k / 1u (2 ms)
*   -> Sag pot (100k lin, fraction {g:g}) -> x4.8 on a 5 V rail (limits at 5 V) -> 100k / 0.68u (68 ms) -> buffer
*   -> 30k V-to-I -> PNP mirror sourcing that current into the pair's tail
BSNS sn 0 V=abs(I(VSPK))
RSF sn sf 2k
CSF sf 0 1u
BSG sg 0 V=min(4.8*{g:g}*V(sf),5)
RSC sg vc 100k
CSC vc 0 0.68u
BINJ 0 tail I=V(vc)/30k
"""
    if kn.get("discrete", 0) > 0.5:   # at every setting, 0 too: the parts are there whatever the knob says (2026-12-25; at 0 the whole block used to be left out)
        S = SAG; frac = pots.sag_built(kn.get("sag", 0))   # (2026-12-13) DURCHHANG's module as built (pots.py)
        t += f"* SAG (v0.5) in parts (blocks.py, discrete=1): DURCHHANG's fraction {frac:.5f}\n" + blocks.sag_blocks(frac, leak_corner=kn.get("leak") or None)
    elif kn.get("sag", 0) >= 0.05:
        S = SAG; frac = pots.sag_built(kn["sag"])
        t += f"""* SAG (v0.5): the pair's rails given a source impedance. Speaker current (0.1 ohm sense in the speaker's return, precision
*   full-wave rectifier, 1 V/A) -> 2k / 1u (2 ms) -> Sag pot (100k specific-taper module, the v0.5-final table: fraction {frac:.5f})
*   a soft limiter, {S['dmax']:g} V tanh({S['reff']:g} ohm x i / {S['dmax']:g} V), after which the pot scales it -> reservoir model: an ideal diode (op-amp)
*   charges {S['c']:.3g} through {S['ra']:.3g} when the droop must grow, {S['rr']:.3g} returns it -> the pair's regulators: the tail rail rises by
*   {S['kl']:g} x the droop, the drain rail falls by {S['kp']:.4f} x that (Rd / 2 Rt: the pair's output stays at its resting voltage)
BSNS sn 0 V=abs(I(VSPK))
RSF sn sf 2k
CSF sf 0 1u
BTG tg 0 V={frac * S['dmax']:.9g}*tanh({S['reff'] / S['dmax']:.9g}*V(sf))
RRS tg dsg {S['rr']:.6g}
BAS 0 dsg I=max(V(tg)-V(dsg),0)/{S['ra']:.6g}
CRS dsg 0 {S['c']:.6g}
"""
    return t + f"""* feedback (L): RNF from the tap (lpo) to the pair's second gate, RFB down; Presence gang A: CPR + RPRS + a 10k specific-taper module
{f"RNF lpo nfb {L_PARTS['rnf']:g}" + chr(10) + f"RDEEP nfb lg2 {L_PARTS['rdeep']:g}" + chr(10) + f"CDEEP nfb lg2 {L_PARTS['cdeep']:g}" + chr(10) + "* TIEF (shift=1): the depth network, 68k || 10n in series with the feedback's 100k" if kn.get("shift", 0) > 0.5 else f"RNF lpo lg2 {L_PARTS['rnf']:g}"}
{f"RFB lg2 0 {L_PARTS['rfb']:g}" if kn.get("fbdc", 1) < 0.5 else f"RFB lg2 fbc {L_PARTS['rfb']:g}" + chr(10) + f"CFB fbc fbt {L_PARTS['cfb']:g}" + chr(10) + (f"CFBT fbt 0 {L_PARTS['cfbt']:g}" + chr(10) + "RFBT fbt 0 1G" + chr(10) + "* (round 7c) TIEF's second contact (open): 1.5u in series with the DC block, so its deeper lows shelve off below the guitar's range" if kn.get("shift", 0) > 0.5 else "RFBT fbt 0 1") + chr(10) + "* (round 7c) the DC block in the feedback's ground leg: unity gain at DC, a closed-loop subsonic at 22.6 Hz"}
CPR lg2 pn {L_PARTS['cpr']:.6g}
RPRS pn pnr {L_PARTS['rprs']:.6g}
RPR pnr 0 {PRES['rend'] + PRES['a_rm'] * presence_track_a(pres):.9g}
"""
# DRIVE stage parts (v0.3.1): kn may override them (dcc, drtop, drbot, drstop, drs, dcs, dcd) to try alternatives
DRIVE = dict(dcc=5.6e-9, dcc2=0.68e-9, drtop=0.0, drbot=36.5e3, drstop=47e3, drs=6.2e3, dcs=0.0, dcd=1e-9, dvb=0.5955, dsh=140e3, dsh2=2.0e3, dgf=0.0, dgv=0.0)   # (2026-12-29, 4 V Drive stage) 100k drain, 36.5k bottom leg (CDVB bypassed), 4.0 V rest
# (v0.5, 2026-12-16, the makeup's headroom: the engine's DriveParts / LimParts) the Drive chain's top resistor 165k -> 0 (drtop 0: a wire),
# the makeup x 22 -> x 11.54 (13.7k / 1.30k, E96: in band x 1.07 from Q1's follower, was x 2.04), so the chain passes 182 / 182 instead of
# 182 / 347 and the Drive law is unchanged; the chain's shelf rescaled to its load (270k -> 142k as 140k + 2.00k, 3.3n -> 6.28n as 5.6n + 680p C0G: its zero +0.1 %, depth -0.01 dB); the detector x detg
# (the rectifier's summer: its input 20.0k, the half-wave 10k, 38.3k feedback: x 1.915; 22 / 11.54 = 1.907) so it sees what it saw; the threshold gang keeps its own 165k (rtopt). lm_lo / lm_hi: the makeup's supply; lm_rest:
# its output's rest (9 = the limiter's reference, DC-coupled; otherwise its + input is AC-coupled from v, lm_cc, biased by lm_rb)
# (round 9) the Drive limiter (the engine's LimParts): a J201 VCR shunt in Ra / Rb, the half-drain feedback 1M / 1M, makeup x G, peak
# detector (round 9b: the rectifier averaged by Ratt into Ca, 20 ms), control Vc = K (env - Vth) - Voff in [VcMin, 0]
# (v0.5, 2026-12-15, the attack squash at its cause) the averager 150k into 1 uF (150 ms; 50 ms before) and the divider's ratio / 4: Ra
# 390k -> 97.6k, the shelf 3.3n || 330k -> 12.2n (10n + 2.2n C0G) || 88.7k (the same zero and depth with Rb 10k), the makeup x 81.6 ->
# x 22.0 (21.0k / 1k). VcMin = -(Voff + 0.9): one trimmer sets both per unit (the VCR J201's pinch-off; DESIGN "Calibration"); the
# defaults are the card's part, trimmed. kn may set lim_voff alone: lim_vcmin follows it unless given.
LIM = dict(cin=13.3e-9, lsh=82.5e3, ra=88.7e3, rb=10e3, g=1 + 13.7e3 / 1.30e3, rg=1e6, ratt=150e3, rrel=100e3, ca=1e-6, rsm=100.0, csm=1e-6, k=0.7, voff=1.6, thr=1.35, vcmin=-2.5, vcmax=0.0, rgain=1.30e3, cgain=47e-6, rbott=330e3, lo_db=8.0, detg=38.3 / 20.0, rtopt=165e3,
           lm_lo=-15.0, lm_hi=18.0, lm_rest=18.0 * 18.2e3 / (100e3 + 18.2e3), lm_rb=1e6, lm_cc=1e-6)   # the +18 / -15 V pair, the rest 2.77 V (100k / 18.2k from 18 V; R164: it centers BLMK's swing on a pulse train)
# the crunch's bass trim at Q2's coupling (the engine's BT_*): 15n || (205n + rv, LAUT's module) || (68n + rd, ANTRIEB's)
# (round 9) the Drive branch in the blend summer: +2 dB (an op-amp summer), and the MCU's digital pot from ANTRIEB easing in -5 dB over 6..10
DOP = dict(base=1.25, k=0.5, lo=6.0)   # (round 10b) +1.25 dB, less half the Drive pot's own gain into the stage above Drive 6: the law DRV-O's
# table is made to (pots.dop_law); the netlist takes DRV-O's own gain (pots.dop)
# (2026-12-15, topology B; since 2026-12-26 each behind its own capacitor) two 1M specific-taper rheostat modules: LAUT's (a third module on its shaft) and ANTRIEB's (249 ohm
# in series, 1.74M across the pair), unscaled, with no follower and no replica (the engine's bassTrimRV and bassTrimRD, their tables BT_LA / BT_AN)
BT = dict(ca=15e-9, cb=205e-9, cd=68e-9)
OPA2134 = dict(gbw=8e6, sr=20e6, part="OPA2134")   # OPA2134 on +/-15 V: 8 MHz, 20 V/us, output within about 1.5 V of its rails
def bass_trim_r(kn):
    """the crunch trim's two modules (ohms): LAUT's and ANTRIEB's (Engine::bassTrimRV, bassTrimRD, their tables), read from the engine via clip_ctl"""
    return kn["_ctl"]["bt_rv"], kn["_ctl"]["bt_rd"]
# SAG parts (v0.5), as SagParts in the engine
SAG = dict(reff=42.35, ra=33e3, rr=100e3, c=1e-6, kl=1.0, kp=22e3 / (2 * 30e3), dmax=8.47)   # (v0.5 final, 2026-12-16) Sag 10's brown-out up to 6 dB (the rulings)
# CLIP parts (v0.5, the character Clip): the LED string's series resistor and the drive op-amp's swing (the engine's ClipParts). The
# pot modules' wipers and the networks' fixed parts (2026-12-14: CLIP-D, -R, -H, -M, -B on the Clip shaft and SUMME-B on SUMME's; a
# PGA2311, an AD5293 makeup, a bias DAC and the pad's AD5293 set by an MCU until then) come from the engine itself (source/dsp/UH20Engine.h
# ClipPots / clipController, run by hardware/verify/clip_ctl for the panel setting), not a Python copy of the laws (2026-12-03: a copy
# had drifted, Q3's drain 2.9 dB off the engine at Volume 8 / Master 3 / Clip 10)
CLIP = dict(rs=4.7e3, vsat=13.5, vsat_p=14.5, co_lo=-15.0, co_hi=18.0)   # co_lo / co_hi: (2026-12-15) the output stage's rails (a headroom rail 'vhr', about +24 V to ground, replaces them when the branches meet)   # vsat_p: (2026-12-14, option b) the Clip path's OPA2197 halves (CLA, CLW, CLR, CRW, CLX) on +/-15 V, within 0.5 V of each rail into 2 kohm (SBOS737C's maximum; the engine's CLIP_VSAT); the bias's OPA2134 followers keep vsat
# (c0) the positive string's two 1N4148s: blocks.py's NXP model under its own name (blocks.MODELS is in the netlist only with discrete=1)
CLIP_D4148 = next(l for l in blocks.MODELS.splitlines() if l.startswith(".model D1N4148 ")).replace("D1N4148", "D4148C", 1)
def clip_ctl(panel):
    """Clip's pot networks for a PANEL setting (the knobs as the player sets them): each module's wiper and the parts (clip_ctl's JSON)"""
    exe = os.path.join(H, "../verify/clip_ctl")
    if not os.path.exists(exe): raise SystemExit("build hardware/verify/clip_ctl first (hardware/verify/build.sh)")
    import json as _json
    args = [f"{k}={float(panel[k])}" for k in ("volume", "treble", "middle", "bass", "presence", "master", "drive", "sag", "bright", "shift") if k in panel] + [f"clip={float(panel.get('jubilee', 0))}"]
    return _json.loads(subprocess.run([exe] + args, check=True, capture_output=True, text=True).stdout)
# (2026-12-24, R164) Clip's level: the block runs at 0.698 of the follower's level (CK_A over CK_B at its input) and CO makes it up
# to 0.925 of the follower's ((1 + CK_F / CK_G) / 2 = 1.325); Volume's fixed resistor (28.7k -> 21.3k) makes up the last 0.67 dB. So CLA,
# CLW, CLR and CLX pass a pulse train's swing about ground, and CO and the blend keep a pulse train inside +18 / -15 V. The LEDs see
# the voltage they saw (CLIP-D's and CLIP-R's networks carry the ratio). It replaces the +3.0 V rest (R108 item 2: it centered a one-sided
# swing at full level; a pulse of the other polarity ran into the upper limit)
CK_A, CK_B, CK_C = 6.65e3, 15.4e3, 0.62e-6
CK_G, CK_F = 10.0e3, 16.5e3
CK = CK_B / (CK_A + CK_B)
RCS_NET = 3880.0   # E192 (0.1 %): with CLIP-D's summing node's Thevenin (821.2 ohm, option b's network) the engine's Rs, 4.7k, to +0.026 %
def clip_stage(jub, kn):
    """CLIP at Q1's follower (node b1 -> b1c), on plain pots (2026-12-14; a PGA2311, an MCP4822 and an MCU until then): 1u into a divider (x 0.698, R164) ->
    follower -> CLIP-D's summing node (the module's buffered wiper and the follower; its Thevenin resistance part of Rs) -> Rs -> the LEDs (LED + 2 x 1N4148 on +, two LEDs on -: c0), returned to -bias
    (SUMME-B and CLIP-B) -> CLIP-R's non-inverting stage -> CLIP-X (option b, 2026-12-14: a pan from CLA's output, through CX, to CLR's)
    -> CLX (x mk(0.5)) -> an output stage adding the follower's rest -> b1c. Every module is its track (the wiper's place from clip_ctl,
    the engine's ClipPots laws) plus RE at each lug. kn['clipdc'] (a dict of op-amp name -> volts): input offsets for the DC study"""
    c = CLIP; k = kn["_ctl"]; P = k["pots"]; RE = P["re"]
    assert abs(1 / (1 / P["da"] + 1 / P["dw"] + 1 / P["dg"]) + RCS_NET - c["rs"]) < 2.0, "Rs: the summing node's Thevenin plus RCS must stay the engine's Rs"   # o: an OPA2134 follower (+/-15 V, its swing +/-13.5 V, knee 0.5 V, as the engine's softRail)
    vos = kn.get("clipdc", {}); dv = lambda nm: f"-({vos[nm]:.9g})" if nm in vos else ""   # an input offset: V(+) + Vos against V(-)
    o = lambda nm, inp, fb, out: opamp(nm, inp, fb + dv(nm), out, aol.gbw(OPA2134), OPA2134["sr"], -c["vsat"], c["vsat"], 0.5, srail(f"V({inp})", -c["vsat"], c["vsat"], 0.5), kn)
    vp = c["vsat_p"]   # the OPA2197 halves
    op = lambda nm, inp, fb, out, ideal: opamp(nm, inp, fb + dv(nm), out, aol.gbw(OPA), OPA["sr"], -vp, vp, 0.5, srail(ideal, -vp, vp, 0.5), kn)
    uD, uR, uB, xS, uX = k["u_d"], k["u_r"], k["u_b"], k["x_s"], k["u_x"]
    co_dv = 0.9e3 / (1 / (1 / 6.8e3 + 1 / (CK_F + CK_G)))   # the output stage's swing from its rails at its heaviest load (SBOS737C typ)
    gr = k["gmk"]
    ret = op("CLR", "cl", "V(crn)", "cr", f"{gr:.12g}*V(cl)")
    return f"""* CLIP (c0 on plain pots): drive {k['gdrv']:.6f} (CLIP-D at {uD:.4f}), return x{gr:.5f} (CLIP-R at {uR:.4f}), bias -{k['bias_v']:.5f} V (SUMME-B at {xS:.4f}, CLIP-B at {uB:.4f})
* (2026-12-24, R164) the block's level: 0.698 of the follower's, its coupling 7.2 Hz into the divider
CCIN b1 cin1 {CK_C:.6g}
RCIA cin1 cip {CK_A:g}
RCIB cip 0 {CK_B:g}
{op('CLA', 'cip', 'V(cda)', 'cda', 'V(cip)')}
* CLIP-D: the module ({P['dr']:.4g}) across CLA's output, its wiper buffered (CLW); the tap sums CLA through {P['da']:.4g}, CLW through {P['dw']:.4g}, {P['dg']:.4g} to ground
RCDA cda cdw {RE + P['dr'] * (1 - uD):.9g}
RCDB cdw 0 {RE + P['dr'] * uD:.9g}
{op('CLW', 'cdw', 'V(cdv)', 'cdv', 'V(cdw)')}
RCTA cda cdt {P['da']:.6g}
RCTW cdv cdt {P['dw']:.6g}
RCTG cdt 0 {P['dg']:.6g}
* Rs: the summing node's Thevenin resistance (DA || DW || DG, {1 / (1 / P['da'] + 1 / P['dw'] + 1 / P['dg']):.1f} ohm: CLA and CLW are stiff) plus RCS {RCS_NET:g}
RCS cdt cl {RCS_NET:g}
DC1 cl2 cl LED
DC2 vsn cl2 LED
* (c0, the decision 2026-12-11) the positive string: an LED and two 1N4148s (knees +2.20 / -2.61 V at Rs 4.7k, 1.18:1)
DC3 cl cb1 LED
DB1 cb1 cb2 D4148C
DB2 cb2 vsn D4148C
* CLIP-R: non-inverting on the LED node; the module ({P['rr']:.4g}) across its output, its wiper buffered (CRW); the inverting input sums the output through {P['rf']:.4g}, CRW through {P['rw']:.4g}, {P['rg']:.4g} to ground
{ret}
RCRA cr crw {RE + P['rr'] * (1 - uR):.9g}
RCRB crw 0 {RE + P['rr'] * uR:.9g}
{op('CRW', 'crw', 'V(crv)', 'crv', 'V(crw)')}
RCRF cr crn {P['rf']:.6g}
RCRW crv crn {P['rw']:.6g}
RCRG crn 0 {P['rg']:.6g}
* CLIP-X (option b): the module ({P['xr']:.4g}, at {uX:.4f}: the pan {k['k_x']:.5f} of the way to the clipped lug) from CX's far side (its CCW
*   lug: CLA through {P['cx'] * 1e6:g} uF) to CLR's output (its CW lug); the wiper into CLX, non-inverting x(1 + {P['xf']:.4g} / {P['xn']:.4g})
CCX cda cxa {P['cx']:.6g}
RCXA cxa cxw {RE + P['xr'] * uX:.9g}
RCXB cxw cr {RE + P['xr'] * (1 - uX):.9g}
{op('CLX', 'cxw', 'V(cxn)', 'cxo', f"{k['clx_g']:.12g}*V(cxw)")}
RCXF cxo cxn {P['xf']:.6g}
RCXG cxn 0 {P['xn']:.6g}
* the output stage (2026-12-15: its parts in the netlist, until now a B source): an OPA2197 half, a summer of
*   CLX's output and the reference (rails co_lo / co_hi: {c['co_lo']:g} / {c['co_hi']:g} V): each through {CK_G:.4g} into its + input, {CK_F:.4g} / {CK_G:.4g} feedback (x {(1 + CK_F / CK_G) / 2:.4g}). Its swing from each rail
*   {co_dv:.3f} V: SBOS737C's typical 95 mV at 10 kohm / 430 mV at 2 kohm (about 0.9 V kohm / RL) at its heaviest load, RTH1's 6.8k (Drive
*   off) in parallel with the feedback pair, the followers' knee (0.25 V)
RCOA cxo cop {CK_G:.6g}
RCOB vrco cop {CK_G:.6g}
{opamp('CO', 'cop', 'V(con)' + dv('CO'), 'b1c', aol.gbw(OPA), OPA['sr'], c['co_lo'] + co_dv, c['co_hi'] - co_dv, 0.25, srail(f'{(1 + CK_F / CK_G) / 2:.12g}*(V(cxo)+V(vrco))', c['co_lo'] + co_dv, c['co_hi'] - co_dv, 0.25), kn)}
RCOF b1c con {CK_F:.6g}
RCOG con 0 {CK_G:.6g}
* (2026-12-16, the CO / BN ruling) CO's return and the blend's reference: fixed +2.1 V rests, each its own divider with
*   100 uF (blocks.rest_parts()); the reference follower (VR, RREF 100k / CREF 2.2u, the input coupling's complement) is gone: the
*   stages after CO are AC-coupled, and above 5 Hz the complement's loss is under 0.1 dB (0.72 Hz high-pass: -0.53 dB at 2 Hz)
{blocks.rest_parts()}
* SUMME-B (SUMME's shaft): an LM4040C20 (-2.048 V, from -15 V) through SS {P['ss']:.6g} (12.1k + a 5k trimmer) into the module's wiper
*   ({P['sr']:.4g}: its CCW lug grounded, its CW lug grounded through SU {P['su']:.4g}), buffered
VSREF srf 0 DC {-P['vref']:.6g}
RSS srf sw {P['ss']:.6g}
RSA sw 0 {RE + P['sr'] * xS:.9g}
RSB sw su {RE + P['sr'] * (1 - xS):.9g}
RSU su 0 {P['su']:.6g}
{o('SBF', 'sw', 'V(sbf)', 'sbf')}
* CLIP-B: a {P['br']:.4g} divider (a land below Clip 2.5); (clicks) then 10k / 1u (10 ms) and a follower, the strings' return vsn
RBA sbf bw {RE + P['br'] * (1 - uB):.9g}
RBB bw 0 {RE + P['br'] * uB:.9g}
RBRC bw vbf 10k
CBRC vbf 0 1u
{o('SBV', 'vbf', 'V(vsn)', 'vsn')}"""
# (2026-12-16, C3: structure A as series feedback into Q3's source, divider share 0 dB) Clip relieves Q3 by local
# feedback instead of a divider at its gate. An inverter takes Q3's drain (BUF3's output b3, AC-coupled), w = -v_d; Clip's module (CLIP-H's
# successor, a 10k track under 58.3k) divides w, its wiper (330 pF to ground: the loop's dominant pole) into a follower whose output drives
# CS3's bottom, so Q3's source swings with beta w and its gain falls to G0 / F, F = 1 + G0 beta. At Clip 0 the wiper is on its land at the
# ground lug and CS3 returns to the follower's 0 V: the stage is today's (same DC path, same time constant). A summer makes the drain's level
# up at Q3's output: s (v_d - G0 H v_cm) with H the high-pass the source node puts on v_cm (C2 R2 = CS3 (RS3 || 1/gm)), so its output is
# -s gm Rd v_g at every Clip; s = 1/2, made up in MK (R108). Three OPA2197 halves on +18 / -15 V.
C3 = dict(rh=10.0e3, g0=pots.C3_G0, s=0.5, rf=4.99e3, r1=1.47e3, r2=258.0, c2=68e-6, rmod=10e3, rws=2.2e3, ccomp=330e-12,
          cinv=220e-6, rinv=9.98e3, rinf=1.47e3, rxg=4.99e3, rxf=4.99e3)   # (form B) the inverter's gain 1.47k / 9.98k, R1 1.47k: s = 4.99k x 0.1473 / 1.47k = 0.5000
def c3_F(kn):
    """the feedback factor Clip asks for: today's hold as tree_S's netlist delivered it at Q3 (the CLIP-H module's ratio at u_h; its loaded
    .ac at Q3's gate agrees within 0.002 dB at Clip 2.5 / 5 / 10, 2026-12-17) as F = 1 / k, until the law refit. The engine follows it
    (Engine::c3BetaFor ports conv-clip's holdLaw; clip_ctl's c3_beta is the check)"""
    k = kn["_ctl"]; P = k["pots"]; kk = (P["re"] + P["hr"] * k["u_h"]) / (2 * P["re"] + P["hr"]); return 1.0 / kk
def c3_stage(kn):
    """the inverter, Clip's divider and its follower (on CS3's bottom), the summer (into CTBR, BUF3's place)"""
    c = C3; F = c3_F(kn); ra, rb = pots.c3_legs(F)
    o = lambda nm, inp, fb, out, P=OPA: opamp(nm, inp, fb, out, aol.gbw(P), P["sr"], -14.98, 17.98, 0.25, None, None)
    return (f"* C3: Clip's local feedback at Q3 (F {F:.5f}: the module's share below its wiper {pots.c3_share(F):.5f})\n"
            f"* the inverter: b3 AC-coupled ({c['cinv'] * 1e6:g} uF into {c['rinv'] / 1e3:g}k), {c['rinf'] / 1e3:g}k feedback: w = -{c['rinf'] / c['rinv']:.6g} v_d (form B)\n"
            f"CK3I b3 k3nci {c['cinv']:.6g}\nRK3I k3nci k3ninv {c['rinv']:.6g}\nRK3F k3w k3ninv {c['rinf']:.6g}\n" + o("K3INV", "0", "V(k3ninv)", "k3w") + "\n"
            f"* Clip's module ({c['rmod'] / 1e3:g}k, {pots.RE:g} ohm at each end) straight across w (form B); its wiper on a land at the ground lug at Clip 0;\n"
            f"* {c['rws'] / 1e3:g}k in series from the wiper, {c['ccomp'] * 1e12:g} pF to ground there (the loop's dominant pole at every position)\n"
            f"RK3HA k3w k3wip {ra:.9g}\nRK3HB k3wip 0 {rb:.9g}\nRK3WS k3wip k3wf {c['rws']:.6g}\nCK3C k3wf 0 {c['ccomp']:.6g}\n"
            + o("K3FOL", "k3wf", "V(k3cm)", "k3cm") + "\n"
            f"* the summer (s = {c['s']:g}): w through {c['r1'] / 1e3:g}k, the follower's output through {c['r2']:g} + {c['c2'] * 1e6:g} uF, {c['rf'] / 1e3:g}k feedback\n"
            f"RK3S1 k3w k3nsum {c['r1']:.6g}\nCK3S2 k3cm k3nc2 {c['c2']:.6g}\nRK3S2 k3nc2 k3nsum {c['r2']:.6g}\nRK3SF k3sumo k3nsum {c['rf']:.6g}\n"
            + o("K3SUM", "0", "V(k3nsum)", "k3sumo", OPA2140))
def pad_r(kn):
    """the Q2 -> Q3 pad's LAUT / ANTRIEB leg as one resistance (the engine's padVdR; kept for the tools that read it)"""
    return kn["_ctl"]["pad_vd_r"]
TRQ = dict(pot=100e3, rs=57.6e3, rg=2.49e3, c={1: 10e-6, 2: 10e-6, 3: 100e-6})
def jfet_trim(q, kn):
    """(2026-12-23; ruled 2026-12-15, DESIGN "Every J201 position: one bin, then a trim", and missing from the netlist until now) TR-Q1 / TR-Q2 /
    TR-Q3: the DC each stage's gate returns to, set per unit: a 100k 25-turn trimmer across the +/-15 V supply, its wiper through 57.6k onto
    2.49k to ground (+/-0.62 V at its ends; the bin needs -0.40..+0.55 V), a capacitor across it: 7 Hz against the rails' noise ahead of
    the 2.2M and the 100k (Q1, Q2), 0.7 Hz (100 uF) under Q3's pad, whose three legs all return here, so the trim does not move with the knobs.
    tq1 / tq2 / tq3 are the volts at that point; 0, the wiper centred, for the card's part"""
    v = float(kn.get(f"tq{q}", 0.0)); P, S, G = TRQ["pot"], TRQ["rs"], TRQ["rg"]; at = lambda p: 15 * (2 * p - 1) * G / (G + S + P * p * (1 - p))
    if abs(v) > at(1.0): raise SystemExit(f"rhythm.py: TR-Q{q} cannot reach {v} V")
    lo, hi = 0.0, 1.0
    for _ in range(60): lo, hi = (lo, (lo + hi) / 2) if at((lo + hi) / 2) > v else ((lo + hi) / 2, hi)
    p = min(max((lo + hi) / 2, 1e-5), 1 - 1e-5)
    return (f"* TR-Q{q} at {p:.4f}: {v:g} V\nRTQ{q}A vcc15 tqw{q} {(1 - p) * P:.8g}\nRTQ{q}B tqw{q} vee15 {p * P:.8g}\nRTQ{q}S tqw{q} trq{q} {S:g}\n"
            f"RTQ{q}G trq{q} 0 {G:g}\nCTQ{q} trq{q} 0 {TRQ['c'][q]:g}")
def pad_leg_parts(kn):
    """(2026-12-16, C3; R064) the pad's V / D leg as its parts (pots.py, antrieb's tables): R0 (21.3k + 52.3) from Q3's gate to ground,
    and across it 3.57k, PAD-V (LAUT's shaft) and PAD-D (ANTRIEB's shaft) in series; the knobs as their rotation"""
    v, d = kn["volume"], kn["_drive_knob"]; pv = pots.pad_v(v) - pots.PAD_RSV; pd = pots.pad_d(d)
    return (f"* the pad's V / D leg (R3VR || (R3VS + PAD-V + PAD-D): {pots.pad_leg(v, d):.6g} ohm)\nR3VR g3 trq3 {pots.PAD_R0:.6g}\nR3VS g3 pdv {pots.PAD_RSV:.6g}\n"
            f"R3VV pdv pdd {pv:.9g}\nR3VD pdd trq3 {pd:.9g}")
def pad_hold(kn):
    """(2026-12-16, C3) the pad's node N is Q3's gate: CLIP-H's divider is gone (Clip relieves Q3 by local feedback, c3_stage()), and in
    its place a fixed 10.0k from the node to ground, today's Clip 0 load on the pad (CLIP-H's 10k track with its wiper on the land)"""
    return f"R3H g3 trq3 {C3['rh']:.6g}"
def drive_stage(kn):
    """(2026-12-16, ANTRIEB on plain pots) the Drive branch, at every setting (no switch): its modules from pots.py at the knob's rotation
    (kn["_drive_knob"]): DRV-P's legs, DRV-B's pan, DRV-O's pad and DRV-T's threshold"""
    d = {k: kn.get(k, v) for k, v in DRIVE.items()}; J, JM, LIB = jm(kn); kr = kn["_drive_knob"]
    dtop = 'dtop' if d['drtop'] > 0 else 'dp'
    if d["drbot"] != pots.R_DRV_BOT: raise SystemExit(f"drbot: DRV-O's and DRV-T's tables are made to RBOT {pots.R_DRV_BOT / 1e3:g}k (pots.R_DRV_BOT)")
    dw, dop, vth = pots.blend_frac(kr), pots.dop(kr), pots.thr(kr)   # DRV-B, DRV-O, DRV-T as built
    rp1, rp2 = pots.drv_legs(kr); s_p = pots.drv_share(kr)
    L = {k: kn.get("lim_" + k, v) for k, v in LIM.items()}
    if "lim_voff" in kn and "lim_vcmin" not in kn: L["vcmin"] = -(L["voff"] + 0.9)   # the trimmer moves both
    if any(L[k] != LIM[k] for k in ("thr", "rtopt", "rbott", "lo_db")): raise SystemExit("lim_thr / rtopt / rbott / lo_db: the threshold is DRV-T's network now (pots.thr)")
    vb = d["dvb"]   # (round 10) the gate return's bias
    if kn.get("live") is not None and not kn.get("discrete", 0) > 0.5:
        raise SystemExit("a power-event netlist (live=) needs discrete=1: the macros keep ideal supplies for the blend, the limiter and Sag")
    disc = kn.get("discrete", 0) > 0.5   # (2026-12-03) blocks.py's parts for VTHA, BLVC and BBLD
    if disc and (any(L[k] != LIM[k] for k in ("k", "vcmax", "thr", "rbott")) or abs(L["vcmin"] + L["voff"] + 0.9) > 1e-9):
        raise SystemExit("discrete=1 is built for the default limiter (LIM), its gate's rest trimmed (lim_voff) with VcMin = -(Voff + 0.9)")
    dcm = abs(L["lm_rest"] - 9.0) < 1e-9   # the makeup DC-coupled at the limiter's reference (lref), or AC-coupled and resting at lm_rest
    mref, mpin = ("lref", "lv") if dcm else ("lmr", "lmp")
    # the rest: 100k / 18.2k from the 18 V supply, 10 uF across the lower leg (0.23 s), into an OPA2197 half as a follower (lmr; the
    # detector's rectifier and RLMB return there); lm_rest is what that gives from 18 V (other values: an ideal source, for studies)
    rr = abs(L['lm_rest'] - 18.0 * 18.2e3 / 118.2e3) < 1e-6
    mk_in = "" if dcm else (f"* the makeup's input: v through {L['lm_cc']:.3g}, biased at its rest ({L['lm_rest']:.4g} V) by {L['lm_rb']:.3g}\n"
                            + ("RLMR1 ddf1 lmrd 100k\nRLMR2 lmrd 0 18.2k\nCLMR lmrd 0 10u\nBLMR lmr 0 V=V(lmrd)\n" if rr else f"VLMR lmr 0 DC {L['lm_rest']:.9g}\n")
                            + f"CLMC lv lmp {L['lm_cc']:.6g}\nRLMB lmp lmr {L['lm_rb']:.6g}\n")
    vtha = blocks.threshold_amp(kr) if disc else f"VTHA lthsrc 0 DC {vth:.9g}"
    blvc = blocks.control_amp(lthr_rest=blocks.vp() + vth, voff=L['voff']) if disc else f"BLVC lvc 0 V=V(lref)+min(max({L['k']:.9g}*(V(lsm)-V(lthr))-{L['voff']:.9g},{L['vcmin']:.9g}),{L['vcmax']:.9g})"
    # (2026-12-23, the family's rule: no ideal buffer or source where a part belongs) the rectifier, its buffer and TR-D as parts
    brec = blocks.limiter_rect(ref=mref) if disc else f"BREC lrc 0 V={L['detg']:.9g}*abs(V(lm)-V({mref}))"
    blsb = blocks._op("LSB", "lenv", "V(lsm)", "lsm", blocks.RPM, 0) if disc else "BLSB lsm 0 V=V(lenv)"
    bbld = blocks.blend(kr) if disc else f"""RRF1 b1c rf1 1Meg
CRF1 rf1 0 0.33u
RRFD bd rfd {pots.O_RIN:.6g}
CRFD rfd 0 10n
BBLD bdx 0 V=V(rf1)+{1 - dw:.9g}*(V(b1c)-V(rf1))-{dw * dop:.9g}*(V(bd)-V(rfd))"""
    return f"""* DRIVE: Q1 follower -> 1k -> {d['dcc']:.3g} -> {d['drtop']:.3g} -> DRV-P, a 100k module (share {s_p:.6f}; {d['drbot']:.3g} below) -> {d['drstop']:.3g} gate stopper
*   -> cascaded J201 (100k || {d['dcd']:.3g}, {d['drs']:.3g} || {d['dcs']:.3g}) -> its follower
* the limiter's reference: the 18 V supply's mid-rail, a divider with 47 uF across its lower leg (0.68 Hz) and a follower. (2026-12-23)
* unfiltered (as built until then), half the 18 V regulator's noise and hum reached the makeup's input, whose own rest is another
* node, at the limiter's full gain: the loudest hiss in the amp at every Drive above 0
RLR1 dd lrd 10k
RLR2 lrd 0 10k
CLRD lrd 0 47u
BLREF lref 0 V=V(lrd)
* (round 9) the DRIVE LIMITER (a JFET-VCR limiter, the 1176's form): b1c -> {L['cin']:.3g} -> {L['ra']:.3g} -> lv ({L['rb']:.3g} and a J201 to the reference);
*   the J201's gate: 1M from the control voltage, 1M from its drain; makeup x{L['g']:g}; detector on the makeup's output
* (round 10) the trim is a shelf: 1 uF DC block, then {L['cin']:.3g} with {L['lsh']:.3g} across it
CLIB b1c lcb 1u
CLIN lcb lci {L['cin']:.6g}
RLSH lcb lci {L['lsh']:.6g}
RLA lci lv {L['ra']:.6g}
RLB lv lref {L['rb']:.6g}
{J}L lv lgt lref {JM}
RLG1 lvc lgt {L['rg']:.6g}
RLG2 lv lgt {L['rg']:.6g}
* the makeup amp: x G in band, x 1 at DC (its gain leg {L['rgain']:.3g} returns through {L['cgain']:.3g}), so the control voltage's DC through RLG2 stays off the detector
{mk_in}RLMF lm lmf {(L['g'] - 1) * L['rgain']:.6g}
RLMG lmf lmc {L['rgain']:.6g}
CLMG lmc {mref if dcm else 0} {L['cgain']:.6g}
{opamp('BLMK', mpin, "V(lmf)", 'lm', aol.gbw(OPA), OPA['sr'], L['lm_lo'] + 0.02, L['lm_hi'] - 0.02, 0.25, None, None)}
* precision full-wave rectifier into an averaging RC (round 9b: no peak diode, so a pick cannot charge it past the sustain and duck the note),
*   buffered, then the control amp held within [VcMin, 0] by diodes;
*   the threshold is DRV-T's (a 10k module across the reference and ground into the threshold amp's summing node): {vth:.6g} V
{brec}
RLAV lrc lenv {L['ratt']:.6g}
CLA lenv 0 {L['ca']:.6g}
{blsb}
* (v0.5 final) the threshold amp's output reaches the control amp through 10k / 1u (10 ms), so a fast Drive move cannot swing the VCR's gain
{vtha}
RTHA lthsrc lthr 10k
CTHA lthr 0 1u
{blvc}
* (round 9) the makeup amp drives the Drive pot; the unity inverter follows the Drive stage (in the blend below)
RDS lm dn0 1k
* (round 10) the trim is a shelf: 1 uF DC block, then {d['dcc'] + d['dcc2']:.3g} with {d['dsh'] + d['dsh2']:.3g} across it
CDB dn0 dcb 1u
CDR dcb {dtop} {d['dcc']:.6g}
{f"CDR2 dcb {dtop} {d['dcc2']:.6g}" if d['dcc2'] > 0 else ''}
RDSH dcb {'dsh2' if d['dsh2'] > 0 else dtop} {d['dsh']:.6g}
{f"RDSH2 dsh2 {dtop} {d['dsh2']:.6g}" if d['dsh2'] > 0 else ''}
{f"RTOP dtop dp {d['drtop']:.6g}" if d['drtop'] > 0 else '* (2026-12-16) no top resistor: the shelf feeds the pot directly'}
RP1 dp dw {rp1:.9g}
RP2 dw dbot {rp2:.9g}
{blocks.drive_return(vb, d['drbot'])}
* (2026-12-29) the pot's bottom returns to +{vb:.4g} V (TR-D, bypassed by CDVB 22u): 4.00 V drain rest with RDQ 100k
RSTOP dw dg {d['drstop'] + d['dgf'] + d['dgv'] * s_p:.6g}
{J}D dq dg sd {JM}
RDQ ddf1 dq 100k
CDQ ddf1 dq {d['dcd']:.6g}
RSQ sd 0 {d['drs']:.6g}
{f"CSQ sd 0 {d['dcs']:.6g}" if d['dcs'] > 0 else "* (round 9) no source bypass: the stage degenerated"}
{opamp('BUFD', 'dq', 'V(bd)', 'bd', aol.gbw(OPA), OPA['sr'], *blocks.RHR, 0.25, srail('V(dq)', *blocks.RHR, 0.25), kn)}
* DRV-B (v0.5 round 4's pan, a module on the shaft since 2026-12-16): from the clean follower (b1c) to the Drive stage (fed inverted, so at the
*   clean path's polarity); the pan is {dw:.6f} of the way to the Drive stage, DRV-O's gain x{dop:.6f}
{bbld}
RTH1 bdx d1b 6.8k"""
def up_node(kn): return "vwa" if abs(kn["_ctl"].get("up_db", 0.0)) > 1e-9 else "vwk"
def up_stage(kn):
    """(probe, UH20_TUNE clip_ctl UPSH / UPAT 1) a share of Clip's hold at Q2's gate: an AD5293 divider on the trim follower's output into
    an OPA2134 follower (BUPA), ahead of the trim's two capacitors; absent (the follower drives them directly) when the controller gives none"""
    db = kn["_ctl"].get("up_db", 0.0)
    return "" if abs(db) <= 1e-9 else f"* the upstream hold at Q2's gate ({db:+.2f} dB)\nBUPA vwa 0 V={10 ** (db / 20):.9g}*V(vwk)\n"
R_STP = 7.5e3   # (R042) gate 1's stopper
MK_K = 1 + 5.90 / 4.99   # MK's gain: 2 x (R_STP + RL) / RL, RL = 100k || (511k + the trimmer's 2.5k) = 83.7k: 2.179, built 5.90k / 4.99k: 2.182, +0.012 dB
MK_R = 4.99e3   # (2026-12-17, R108) MK's x2 feedback pair (RMKF = RMKG): the ruling on the pair table (1k / 2k / 4.99k): 4.99k, the only one
# at which no MK row degrades (the sheet's THD+N into 2k is about 10 dB over 10k at 10 kHz; hiss passes at every pair)
def mk_r():
    """MK's feedback pair: MK_R, or (study) env MK_R, declared as an override"""
    v = os.environ.get("MK_R")
    if v:
        import treestamp; treestamp.override(f"MK_R={v}", "MK's x2 pair (R108 sweep)")
        return float(v)
    return MK_R
def makeup(kn):
    """(2026-12-17, R108: the end-of-chain ruling) the stage ahead of the power amp is C3's make-up: the summer's 1/2 runs through the
    Presence stage, SUMME and its mute untouched, and MK, an OPA2197 half on +18 / -15 V from the mute module's wiper, is a non-inverting
    x2 (RMKF = RMKG to ground) into the pair's gate (1u, 100k). K3X2 is gone. (v0.5 final .. 2026-12-16: a unity OPA2134 follower; C3's
    x2 sat after the Presence stage)"""
    r = mk_r()
    return (f"* MK: C3's make-up, x2 and the stopper's divider made up ({(MK_K - 1) * r / 1e3:.4g}k / {r / 1e3:g}k), OPA2197 on +18 / -15 V\nRMKG mkn 0 {r:.6g}\nRMKF mko mkn {(MK_K - 1) * r:.6g}\n"
            + opamp("MK", "mki", "V(mkn)", "mko", aol.gbw(OPA), OPA["sr"], -14.98, 17.98, 0.25, srail(f"{MK_K:.6g}*V(mki)", -14.98, 17.98, 0.25), kn))
def pair_in(kn):
    """(2026-12-23, R042) the pair's gate 1, DC-coupled from MK through a stopper (RSTP 7.5k): when a clipped wave makes the gate conduct, the current
    returns to the op-amp and charges nothing. Until now it charged C5B (1 uF) to -1.23 V on a full-power clipped note, a bias shift that outlived the
    note (0.1 s) and swung the speaker when the drive stopped. RL1B 84.5k to ground is the gate's load; MK's gain makes up the divider (MK_K).
    (R153) No DC servo and no static trim: the pair's DC stops at the Sallen-Key high-pass (l_chain()), so it never reaches the speaker"""
    return f"* gate 1 DC-coupled through a stopper\nRSTP mko lg1 {R_STP:g}\nRL1B lg1 0 84.5k"
def jack(kn):
    """the REC / AMP jacks: the speaker through the 19.1k / 1k divider (1/20); both jacks read it (REC through the cab simulator after
    it, AMP direct). (v0.5 final) Clip's makeup is ahead of the power amp (makeup()), no longer in the jacks"""
    prot = kn.get("supply", "ideal") != "ideal" and kn.get("protect", 1) > 0.5   # (combo-ss) with the speaker switch: after it
    if not prot: return "\n* the jacks' divider\nBJACK jack 0 V=V(out)/20"
    # (combo-ss) after the speaker switch, as parts: with no speaker plugged in the divider is the switch's only load (the open switch's
    #   capacitance couples the LM3886's start-up swing into 20k), so a JFET on B3's gate node shunts the divider's 1k leg whenever B3 is
    #   engaged (from power-on to B3's release, and from B3's engage at power-off or a dropout): 100 ohm max against 1k
    # (lead 2026-12-15) RLD: 470 ohm 2 W fitted permanently across the output after the switch (Vishay PR02, 2 W at 70 C, doc. 28729):
    #   a defined load with no speaker, an open cable or coil, or a worn shunt contact; 0.74 W at full output (18.6 V rms).
    #   JJK, the JFET on the 1k leg gated with B3 (InterFET PN4393, a J113 until 2026-12-23), adopted 2026-12-15
    return ("\n* the jacks' divider, after the switch, the permanent 470 ohm load, and JJK (the 1k leg shunted while B3 is engaged)\n"
            "RJK1 spk jkd 19.1k\nRJK2 jkd 0 1k\nRLD spk 0 470\nJJK jkd gb3 0 J4393X\nBJACK jack 0 V=V(jkd)*20.1/20")
def drive_taper(x):
    """(v0.5 final) ANTRIEB's pot law, as the engine's driveTaper: the knob x (0..10) to the circuit's position d"""
    x = min(max(x, 0.0), 10.0); A, C = 0.50, 0.28; B = (10 - 10 * A) / math.expm1(10 * C); return A * x + B * math.expm1(C * x)
def knob_taper(xs, ys):
    """(v0.5 final) a custom pot taper, as the engine's KnobTaper: a monotone cubic (PCHIP, Fritsch-Carlson slopes, SciPy's end
    slopes) through the fixed points (xs, ys); returns the function knob -> position on the pot's own law"""
    n = len(xs); h = [xs[k + 1] - xs[k] for k in range(n - 1)]; m = [(ys[k + 1] - ys[k]) / h[k] for k in range(n - 1)]; d = [0.0] * n
    for k in range(1, n - 1):
        if m[k - 1] * m[k] > 0:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]; d[k] = (w1 + w2) / (w1 / m[k - 1] + w2 / m[k])
    def edge(h0, h1, m0, m1):
        e = ((2 * h0 + h1) * m0 - h0 * m1) / (h0 + h1)
        if (e > 0) != (m0 > 0) or e == 0: return 0.0
        return 3 * m0 if (m0 > 0) != (m1 > 0) and abs(e) > 3 * abs(m0) else e
    d[0] = edge(h[0], h[1], m[0], m[1]); d[-1] = edge(h[-1], h[-2], m[-1], m[-2])
    def f(v):
        v = min(max(v, xs[0]), xs[-1]); k = 0
        while k + 2 < n and v > xs[k + 1]: k += 1
        hh = xs[k + 1] - xs[k]; t = (v - xs[k]) / hh
        return (2 * t**3 - 3 * t**2 + 1) * ys[k] + (t**3 - 2 * t**2 + t) * hh * d[k] + (-2 * t**3 + 3 * t**2) * ys[k + 1] + (t**3 - t**2) * hh * d[k + 1]
    return f
# HÖHEN's and MITTEN's knob laws (the engine's trebleT / middleT): pots.TREBLE_P / pots.MIDDLE_P, composed with their pot laws in pots.py
treble_taper, middle_taper = pots.TREBLE_P, pots.MIDDLE_P
presence_taper = knob_taper([0, 2.5, 5, 7.5, 10], [10047, 6047, 2047, 47 + 2000 * 0.659753955, 0.0])   # PRÄSENZ gang A's law (ohms), before its 60 ohm floor: the specific taper's track
INPUT_VOLTS = 1.6   # the engine's Params::inputVolts: volts at the jack for 0 dBFS
def pwl_source(amp, kn):
    """(2026-12-03) pwl=PATH: the input jack driven by a recording, raw float32 mono at pwl_rate (48 kHz), from pwl_t0 s for the run's
    length (tend), times amp (a gain on the file) times INPUT_VOLTS: the engine's input at 0 dBFS. The samples join linearly, as a PWL,
    from a time / volts table beside the deck (pwl_inc, default rhythm_pwl_*.txt in the working directory)"""
    import numpy as np
    fs = kn.get("pwl_rate", 48000.0); t0 = kn.get("pwl_t0", 0.0); T = kn.get("tend", 0.5)
    x = np.fromfile(kn["pwl"], dtype="<f4").astype(float); i0 = int(round(t0 * fs)); x = x[i0:i0 + int(round(T * fs)) + 2] * amp * INPUT_VOLTS
    inc = os.path.abspath(kn.get("pwl_inc", f"rhythm_pwl_{os.path.basename(kn['pwl'])}_{amp:g}_{t0:g}_{T:g}.txt"))
    # (2026-12-23) XSPICE's file source: an inline PWL is searched from its start at every step (460k points: hours). The last value is
    # held 10 ms past tend, since the source starts over at its file's end (ngrun checks it)
    with open(inc, "w") as f:
        f.write("".join(f"{k / fs:.12g} {v:.9g}\n" for k, v in enumerate(x)) + f"{max(len(x) / fs, T) + 0.01:.12g} {x[-1]:.9g}\n")
    return (f"* the input: {kn['pwl']} from {t0:g} s, x{amp:g} x {INPUT_VOLTS:g} V per full scale (XSPICE filesource, linear between samples)\n"
            f"AIN %v([in]) PWLSRC\n.model PWLSRC filesource (file=\"{inc}\" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)")
# (2026-12-15) every knob name the netlist reads; netlist() refuses any other, so a misspelt knob (clip= for jubilee=) fails loudly
#   instead of leaving the default in place. A branch that adds a knob adds its name here.
KNOBS = {"volume", "treble", "middle", "bass", "presence", "jubilee", "master", "drive", "sag", "reverb", "bright", "level1", "ac", "burst",
         "discrete", "dvb", "tq1", "tq2", "tq3", "esag", "fbdc", "freq", "ideal", "klu", "protect", "pwl", "pwl_inc", "pwl_rate", "pwl_t0", "rin", "sag1", "shift",
         "smooth", "supply", "temp", "tend", "tstart", "tstep", "turn", "_ctl", "_seed", "_noseed", "_drive_knob", "opx",
         "corner", "lm3886q", "live", "sig", "fault", "outsig",   # (2026-12-17) the builder's corner and events (netlist())
         "refcm"}
def check_knobs(kn):
    ok = KNOBS | {"lim_" + k for k in LIM} | {f"j{b}{q}" for b in "bv" for q in "123DLAB"}
    bad = sorted(k for k in kn if k not in ok)
    if bad: raise SystemExit(f"rhythm.py: unknown knob name(s) {bad} (Clip is 'jubilee'); known: {sorted(ok)}")
def master_turn(amp, kn, out):
    """(2026-12-17) turn="master:K0:K1:T0:T1": SUMME's shaft turned from K0 to K1 between T0 and T1 s (linear in knob travel), the deck
    otherwise netlist()'s at master=K0. Both gangs follow the knob on pots.py's laws: the level module (RM1, RM2) and the mute module
    (RMM1, RMM2), each a B element whose resistance is a PWL of the knob's law (81 points over the turn). A "* stimulus turn=" line
    states it (ngrun prints stim=). Only the Master shaft so far."""
    import re, numpy as np
    knob, k0, k1, t0, t1 = kn["turn"].split(":"); k0, k1, t0, t1 = float(k0), float(k1), float(t0), float(t1)
    if knob != "master" or not t1 > t0: raise SystemExit(f"rhythm.py: turn={kn['turn']!r}: master:K0:K1:T0:T1 with T1 > T0")
    kq = {k: v for k, v in kn.items() if k != "turn"}; kq["master"] = k0
    n = _netlist_unregistered(amp, kq, out); ks = np.linspace(k0, k1, 81); ts = t0 + (t1 - t0) * np.linspace(0, 1, 81)
    def pwl(v): return f"PWL(0 {v[0]:.9g} " + " ".join(f"{t:.9g} {x:.9g}" for t, x in zip(ts, v)) + ")"
    top = pots.R_SUMME_TOP if pots.R_SUMME_TOP > 0 else 0.0
    legs = {"RM1": ("mwt" if top else "mw", "mv", [pots.level_legs(k)[0] - top for k in ks]), "RM2": ("mv", "0", [pots.level_legs(k)[1] for k in ks]),
            "RMM1": ("mkb", "mki", [pots.mute_legs(k, pots.R_MUTE_M)[0] for k in ks]), "RMM2": ("mki", "0", [pots.mute_legs(k, pots.R_MUTE_M)[1] for k in ks])}
    for nm, (a, b, v) in legs.items():
        n, c = re.subn(rf"^{nm} {a} {b} \S+$", f"* {nm} on the knob's law over the turn\nVR_{nm} r_{nm} 0 {pwl(v)}\nB{nm} {a} {b} I=V({a},{b})/V(r_{nm})", n, flags=re.M)
        if c != 1: raise SystemExit(f"rhythm.py: turn: {nm} {a} {b} not found once")
    return n.replace("\n.control", f"\n* stimulus turn={kn['turn']}\n.control", 1)
def netlist(amp, kn, out):
    """_netlist(), with (2026-12-15) one J201's part moved: jbP=BETA (A/V^2) and / or jvP=VTO (V) for P in 1 2 3 D L A B (Q1, Q2, Q3, the
    Drive stage, the limiter's VCR, the pair's two sides) give that instance its own copy of the card with Beta and Vto changed (the
    J201's spread, for the positions' accept windows in hardware/DESIGN.md); pair=NAME: one of PAIRS (the pair's named corners)"""
    import re
    kn = with_pair(kn); check_knobs(kn)
    if "turn" in kn: return master_turn(amp, kn, out)
    n = _netlist(amp, kn, out); ov = [q for q in "123DLAB" if f"jb{q}" in kn or f"jv{q}" in kn]
    if opx(kn):   # (2026-12-16) the power-event netlists start from zero (uic): the blend's .nodeset (an operating point's start) stalled
        #           ngspice's first timepoint on BN1 there, so they are left out
        n = port_followers(n)
        if kn.get("supply", "ideal") != "ideal": n = re.sub(r"(?m)^\.nodeset [^\n]*\n", "", n)
    if not ov: return n
    J, JM, LIB = jm(kn)
    if J != "X": raise SystemExit("jbP / jvP: the smooth card only (not level1=1)")
    lib = open(os.path.join(H, LIB)).read(); blk = re.search(rf"^\.subckt {JM} .*?^\.ends {JM}\n", lib, re.M | re.S).group(0)
    for q in ov:
        n, k = re.subn(rf"^({J}{q} \S+ \S+ \S+ ){JM}$", rf"\g<1>{JM}_{q}", n, flags=re.M)
        if k != 1: raise SystemExit(f"jb{q} / jv{q}: no single instance {J}{q}")
        b = blk.replace(f".subckt {JM} ", f".subckt {JM}_{q} ").replace(f".ends {JM}", f".ends {JM}_{q}")
        if f"jb{q}" in kn: b, k1 = re.subn(r"Beta=\S+", f"Beta={kn[f'jb{q}']:.6g}", b); assert k1 == 1
        if f"jv{q}" in kn: b, k2 = re.subn(r"Vto=\S+", f"Vto={kn[f'jv{q}']:.6g}", b); assert k2 == 1
        n = n.replace(f".include {H}/{LIB}\n", f".include {H}/{LIB}\n* (jb{q} / jv{q}) {J}{q}'s own part\n{b}", 1)
    return n
def _netlist(amp, kn, out):
    ctl = clip_ctl(kn)   # the Clip controller reads the panel
    kn = dict(kn, drive=drive_taper(kn.get("drive", 0)), _drive_knob=min(max(float(kn.get("drive", 0)), 0.0), 10.0), _ctl=ctl)   # ANTRIEB in the circuit's position (the laws' d) and its rotation (the modules, pots.py); the tone and Sag knobs stay knobs
    global _OPXKN; _OPXKN = kn
    J, JM, LIB = jm(kn)
    tu, tl = pots.treble_legs(kn["treble"])
    vt, vb = pots.laut_legs(kn["volume"]); mt, mb = pots.level_legs(kn["master"])
    vmt, vmb = pots.laut_mute_legs(kn["volume"]); mmt, mmb = pots.mute_legs(kn["master"], pots.R_MUTE_M)
    jub = kn["jubilee"]; con = True   # (v0.5 final) the Clip stage is never bypassed: at Clip 0 it runs at the PGA2311's minimum, unity overall
    pres = min(max(kn["presence"] / 10, 0), 1); rail = (-(35.320 - 3.0), 35.210 - 3.0)   # (2026-12-16) on supply.py's named transformer (AN-2225 at 120 V: supply_rails.py's rest means, the engine's railRestP / N within 3 mV); until then 29.4374 / 29.5819. (power05) the LM3886's rails, 3 V inside the real supply's reservoirs at rest in ngspice with the speaker protection (supply.protection(), the whole netlist, power_thump.py sw_q_onoff 3.8-4 s: + 29.4374, - 29.5819 V mean; + rest load 211.7 + 17.15 mA, the speaker switch's VOM1271 LED most of it, the mute pin's 33k 0.82 mA on -; 29.2778 V with the G9EB relay's 87.9 mA, 29.4396 V with the G2RL-1-E's 16.9 mA); (fid05) 29.4819 / 29.5808 V with REST_LOAD alone (+ 211.7 mA, - 173.0 mA); until fid05 +/-(31.1 - 0.9 - 3 x 0.05 x 0.3 - 3) = 27.155 V, the engine's old formula with the LM3886's 50 mA alone
    # (2026-12-12, the shared TLHR5400 card from Rickhouse) BV 15, IBV 10u, CJO 50p (Vishay doc 83012 rev 2.7), VJ .75, M .333, TT 90n
    # (HP HLMP-0301 / C215 tau_s, the same chip type); IS / N / RS unchanged, so the I-V is identical to the engine's fit
    isled, rsled = 2.5e-16, 12.0   # (2026-12-10, the LED audit) Vishay TLHR5400 red (GaAsP on GaP), its datasheet Fig. 5 fitted as N 2, IS 2.5e-16, RS 12 (within 0.03 V over 1-50 mA); until then 1.8 V at 10 mA with no RS, the knee about 0.17 V high per LED
    return f"""* UH-20 RHYTHM + power section (generated by rhythm.py)
.include {H}/{LIB}
{'.include ' + H + '/uh20_opamps.lib' + chr(10) if opx(kn) else ''}.model LED D(IS={isled:.6e} N=2 RS={rsled:g} BV=15 IBV=10u CJO=50p VJ=.75 M=.333 TT=90n)
{CLIP_D4148}
{blocks.MODELS if kn.get("discrete", 0) > 0.5 else ""}{f".options temp={kn['temp']:g}" + chr(10) if "temp" in kn else ""}{"* (discrete=1: with blocks.py's op-amps in, SPARSE's gmin and source stepping fail the operating point; KLU, with the blocks' .nodeset rests, solves it)" + chr(10) + ".options klu" + chr(10) if kn.get("klu", kn.get("discrete", 0)) > 0.5 else ""}* the mute's PN4393 (a J113 until 2026-12-23): a card on the data sheet's worst case (supply.MUTE_FET: Vgs(off) -3 V; rDS(on) 100 ohm at Vgs 0,
* Beta = 1 / (2 x 100 x 3); its most capacitance, M 0.4, Pb 0.6)
.model J4393X NJF(VTO={supply.MUTE_FET[2]:g} BETA={1e3 / (2 * supply.MUTE_FET[3] * -supply.MUTE_FET[2]):.4g}m LAMBDA=0.01 IS=1e-14 CGS={supply.MUTE_FET[1]:g}p CGD={supply.MUTE_FET[0]:g}p M=0.4 PB=0.6)
* the input clamps (DESIGN "Input"): BAV199 (Nexperia) fitted to its VF maxima, 0.9 V at 1 mA, 1.0 at 10 mA, 1.1 at 50 mA; Cd 2 pF;
* trr 3 us; BAV99 (onsemi BAV99LT1) to its VF maxima, 715 mV at 1 mA, 855 at 10 mA, 1.0 V at 50 mA, 1.25 at 150 mA; Cd 1.5 pF
.model BAV199 D(IS=9.6e-13 N=1.68 RS=0.6 CJO=2p M=0.33 VJ=0.7 TT=2u BV=85 IBV=1u)
.model BAV99 D(IS=7.9e-9 N=2.36 RS=1.5 CJO=1.5p M=0.33 VJ=0.7 TT=6n BV=100 IBV=1u)
VDD dd 0 DC 18
VHR vhr 0 DC {blocks.VHR:g}
VRN vrn 0 DC {blocks.VRN:g}
{"VP vp 0 DC 15" + chr(10) + "VN vn 0 DC -15" if kn.get("sag", 0) <= 0 and kn.get("discrete", 0) <= 0.5 else ("* (discrete=1) the pair's regulators are in the Sag block" if kn.get("discrete", 0) > 0.5 else f"BVP vp 0 V=15-{SAG['kp'] * SAG['kl']:.9g}*V(dsg)" + chr(10) + f"BVN vn 0 V=-15+{SAG['kl']:g}*V(dsg)")}
{pwl_source(amp, kn) if "pwl" in kn else "VIN in 0 SIN(0 " + str(amp) + " " + str(kn.get("freq", 220)) + ")" if kn.get("burst", 1) == 1 else f"BIN in 0 V={amp}*sin(2*pi*{kn.get('freq', 220)}*time)*(1+{kn['burst'] - 1}*(time<0.1))"}
* the input jack: 1.8M bleeder and 22p C0G (an RF path ahead of the CMOS input), 47n film into the input follower's 2.2M (no DC path from the jack onward): 0.99M || 22p, v0.4's pickup loading (R084; 2026-12-23, from 2.2M and 1M, 0.69M, which took 1.8 dB off a humbucker's peak); (v0.5, the onset fold) the
* follower (an OPA1655 on +/-15 V, within its swing as the engine: srail +/-13.5 V, knee 0.5) drives Q1's gate DC-coupled through
* the 100R stopper (kn 'rin' to vary it), so a hot pick's gate current comes from the op-amp and charges no capacitor (with the 100n at the gate it did: the
* bias shifted for 0.1 s after every pick above 1.5 V peak); Q1: source 3.3k then 1.5k || 0.68u
RJK in 0 1.8Meg
CJK in 0 22p
CIN in bin 47n
RINB bin trq1 2.2Meg
{jfet_trim(1, kn)}
* (input protection, guarded) RPI 330R from the clamp node to the op-amp's + input; the BAV199's two diodes antiparallel between bin
* and the guard node GRD (pins 1 and 2 at GRD, the common pin at bin), GRD fed from the follower's output through RGD 1k and clamped to
* the +/-15 V rails by a BAV99: playing, GRD follows bin to the op-amp's offset, so the BAV199 sees about 1 mV (its leakage and its
* capacitance leave the input node); a fault goes bin -> BAV199 -> GRD -> BAV99 -> rail (DESIGN "Input")
RPI bin bpi 330
DG1 grd bin BAV199
DG2 bin grd BAV199
RGD gin grd 1k
* (the small-signal op-amps' +/-15 V supply, which the Sag block's sagging power rails vp / vn are not)
VCC15 vcc15 0 DC 15
VEE15 vee15 0 DC -15
DGR1 grd vcc15 BAV99
DGR2 vee15 grd BAV99
{opamp('BUFI', 'bpi', 'V(gin)', 'gin', aol.gbw(OPA1655), OPA1655['sr'], -13.5, 13.5, 0.5, srail('V(bpi)', -13.5, 13.5, 0.5), kn)}
RIN gin g1 {kn.get('rin', 100):g}
{J}1 d1 g1 s1 {JM}
* (2026-12-16: the family rule, each JFET feed its own RC) the 18 V to each drain through 100 ohm with 220 uF to
*   ground (corner 7.2 Hz): Q1's (with the Drive stage's RDQ / CDQ and the makeup's rest divider RLMR1), Q2's, Q3's
RDDF1 dd ddf1 100
CDDF1 ddf1 0 220u
RDDF2 dd ddf2 100
CDDF2 ddf2 0 220u
RDDF3 dd ddf3 100
CDDF3 ddf3 0 220u
RD1 ddf1 d1 68k
RS1 s1 m1 3.3k
RS1B m1 0 1.5k
CS1 m1 0 0.68u
* TIEF's 22u joins through its contact in the ground leg; a 100k bleed across the contact keeps it charged to the source's DC while open (no click)
CS1T m1 tfb 22u
RS1T tfb 0 {"1" if kn.get("shift", 0) > 0.5 else "100k"}
* drain -> rail-to-rail follower -> 6.8k (68k/10) -> 470 -> A -> Mark III stack (every R /10, every C x10)
{opamp('BUF1', 'd1', 'V(b1)', 'b1', aol.gbw(OPA), OPA['sr'], *blocks.RHR, 0.25, srail('V(d1)', *blocks.RHR, 0.25), kn)}
{clip_stage(jub, kn) if con else "VB1C b1c b1 0"}
{drive_stage(kn)}
R47 d1b a 470
CT a tt 2.5n
* (2026-12-13, the pots as built) HÖHEN, TIEFEN and MITTEN are specific-taper pot modules made to their laws (pots.py, the engine's
*   Pots): HÖHEN a 25k divider (top lug tt, wiper w, bottom lug tb), TIEFEN a 15k rheostat, MITTEN a 2.5k rheostat; each track with
*   its end resistance ({pots.RE:g} ohm)
RT1 tt w {tu:.6g}
RT2 w tb {tl:.6g}
RSL a x 10k
CB x tb 1u
RB tb mt {pots.bass_built(kn["bass"]):.6g}
CM x mt 0.47u
RM mt 0 {pots.middle_built(kn["middle"]):.6g}
* LAUT (2026-12-14, a plain pot; 2026-12-15, topology B: SUMME's module, its resistors refit for its load): {pots.R_LAUT_TOP / 1e3:g}k into the top lug of a {pots.R_LAUT / 1e3:g}k specific-taper
*   module (pots.laut_legs; each end {pots.RE:g} ohm); RV1 its top lug to the wiper, RV2 the wiper to its ground lug
RVS w vwt {pots.R_LAUT_TOP:.6g}
RV1 vwt vw {vt - pots.R_LAUT_TOP:.6g}
RV2 vw 0 {vb:.6g}
{"* HELL (bright): 390p + 33k from the Volume pot's top to its wiper" + chr(10) + "CBR w nbr 390p" + chr(10) + "RBR nbr vw 33k" if kn.get("bright", 0) > 0.5 else ""}
* LAUT's mute (2026-12-15, topology B): its shaft's second module ({pots.R_MUTE_V / 1e6:g}M), its CW lug on the level wiper, the wiper on a land joined to
*   that lug from knob {pots.MUTE_KM:g} up and down its track to ground below (pots.laut_mute_share); its wiper drives the trim. No op-amp touches it
RVM1 vw vwk {vmt:.6g}
RVM2 vwk 0 {vmb:.6g}
* the bass trim: 15n || (205n + rv) || (68n + rd) into Q2's 100k gate leak; rv is LAUT's trim module, rd ANTRIEB's (bass_trim_r). (2026-12-15,
*   topology B) unscaled and unbuffered, as round 9 built it: the follower, its replica and their digital pots are gone
{up_stage(kn)}C2A {up_node(kn)} g2 {BT['ca']:.6g}
C2B {up_node(kn)} nbt {BT['cb']:.6g}
RBT nbt g2 {bass_trim_r(kn)[0]:.6g}
C2D {up_node(kn)} ntd {BT['cd']:.6g}
RBTD ntd g2 {bass_trim_r(kn)[1]:.6g}
RG2 g2 trq2 100k
{jfet_trim(2, kn)}
* (combo-ss, the mute's depth, 2026-12-15) JB3C: a third PN4393 on B3's gate node, Q2's gate to ground while B3 is engaged, so the front
*   end cannot rail while muted (b3s 13 V -> 1.2 V with a hot DI); 100 ohm max against the gate's network; off it sits at -15 V gate,
*   g2 swings under +/-1.5 V. With JB3D at the makeup's input (mki, below), the muted speaker is under the power-event bar. Their
*   gates follow gb3 through RB3X 3.3M / CB3X 47n (155 ms, no DC load, so they reach gb3's own level): on gb3 directly their gate
*   charge (Cgd x 15 V) gave the engage a click (power-off at everything 10: 35 mV band-passed against 4.7 mV without them); behind
*   the RC they move after JB3A / JB3B are on, and slowly. (2026-12-23) RB3X 1M -> 3.3M: JB3C's charge goes through the whole front end, and
*   at the sheet's most capacitance it was half of the engage's click; 1M also held gb3 up to 0.45 V low through RB3S, which kept a
*   shunt of -0.5 V VGS(off) from closing on a loud note
RB3X gb3 gb3x 3.3Meg
CB3X gb3x 0 47n
JB3C g2 gb3x 0 J4393X
* Q2: 47k / 2.2k || 22u -> 22n -> 100k / 6.8k
{J}2 d2 g2 s2 {JM}
RD2 ddf2 d2 47k
RS2 s2 0 2.2k
CS2 s2 0 22u
C3 d2 a3 22n
R3 a3 g3 100k
{pad_leg_parts(kn)}
{pad_hold(kn)}
{jfet_trim(3, kn)}
* Q3: 47k / 2.2k || 22u -> 100n -> 47k -> Master 1M log -> 0.1u -> LTP gate (1M)
{J}3 d3 g3 s3 {JM}
RD3 ddf3 d3 47k
RS3 s3 0 2.2k
* (C3) CS3's bottom is the Clip follower's output (k3cm), not ground: the DC path and its time constant are today's
CS3 s3 k3cm 22u
{c3_stage(kn)}
{opamp('BUF3', 'd3', 'V(b3)', 'b3', aol.gbw(OPA), OPA['sr'], *blocks.RHR, 0.25, srail('V(d3)', *blocks.RHR, 0.25), kn)}
* (v0.5 final) Clip's makeup stage sits between the Master network and the pair (makeup(), the firmware's post_db)
{bass_shelf(kn["bass"])}
{presence_shelf(pres, kn)}
{reverb_circuit(kn.get("reverb", 0), kn)}
* (2026-12-17, R108) K3X2 gone: the Presence stage's output (half level) straight into SUMME's network
RTH3 b3s d3b 4.7k
C4 d3b a4 1u
R4 a4 mw {pots.R_SUMME_SER:.6g}
* (softsw, B3) the pair's input held at ground while the amp comes back muted: JB3A at d3b and JB3B at mw (PN4393, 100 ohm on against
*   RTH3's 4.7k and R4's 4.7k), their gates at -15 V through RB3G (off: VGS(off) -3 V at worst, so a drain swing of 12 V still leaves them
*   off) unless supply.protection()'s VO617A-3 pulls them to ground, which it does only while the switch's hold is up (after any opening,
*   until about 0.3 s before the un-mute)
JB3A d3b gb3 0 J4393X
JB3B mw gb3 0 J4393X
RB3G gb3e vee15 1Meg
RB3S gb3e gb3 6.81k
CB3G gb3 0 {220 * supply.EDGE_K:g}n
* SUMME (2026-12-14, a plain pot): RMS into its module's top lug (Master (b), RMS 0 and R4 1k, withdrawn 2026-12-15); the wiper straight to
* the mute module. (2026-12-23) C5, 1 uF between them, is out: C4 already blocks the DC, and C5 held a charge at the node JB3D shorts. With the mains lost
*   within about 0.3 s of an un-mute JB3D closed 20 ms after JB3A / JB3B, the switch still shut, and put C5's 0.12 V through the amp: 2.7 V at the speaker
{f"RMS mw mwt {pots.R_SUMME_TOP:.6g}" + chr(10) + f"RM1 mwt mv {mt - pots.R_SUMME_TOP:.6g}" if pots.R_SUMME_TOP > 0 else f"RM1 mw mv {mt:.6g}"}
RM2 mv 0 {mb:.6g}
* SUMME's mute (2026-12-14): its shaft's second module ({pots.R_MUTE_M / 1e3:g}k, the makeup stage's input bias), as LAUT's: its wiper is the makeup stage's input
RMM1 mv mki {mmt:.6g}
RMM2 mki 0 {mmb:.6g}
* (combo-ss, the mute's depth) JB3D: a fourth PN4393 on gb3x, the makeup's input (SUMME's mute wiper) to ground while B3 is engaged.
*   At the input, not the divider (mkd, first place): the makeup's OPA2140s leave their common-mode range as vcc15 collapses at
*   power-off (input above (V+) - 3.5 V, SBOS498F) and go to + rail; with mkd held the gain stage dropped faster out of it (defaults
*   power-off 5.63 mV against 0.96 without it); at mki both halves follow alike (1.01 mV), and the depth is better (worst gate 1.10 mV
*   against 3.68)
JB3D mv gb3x 0 J4393X
*   (2026-12-23) at SUMME's level wiper, ahead of the mute module: at mki its leakage met the module's resistance as Master left 0, up to
*   36 mV at the speaker for a 5 ms move to 0.2 at 85 C. From Master 0.2 up the module is 2 ohm and the two places are one
{makeup(kn)}
{pair_in(kn)}
{power(pres, rail, kn)}{jack(kn)}
.options {SOLVER}
.tran {kn.get("tstep", 2.6e-6):.4g} {kn.get("tend", 0.5)} {kn.get("tstart", 0.3)} {kn.get("tstep", 2.6e-6):.4g}
.control
run
wrdata {out} v(dq) v(d3) v(pb) v(out) v(jack) v(gin) v(g1)
.endc
.end
"""
def op_all(kn, prefix):
    """every node's operating point (ngspice .op, print all) at kn, through prefix.cir / prefix.txt; fails if ngspice fell back to its
    transient-op. (2026-12-25) With Sag's block in parts ngspice doesn't find every setting's rest unaided: then it starts from the rest found at
    another Sag, the solver's other matrix package in turn, and only a solution that stands on its own counts (ngrun judges each)"""
    sag = kn.get("sag", 0)
    if kn.get("discrete", 0) <= 0.5: return _op_one(kn, prefix)
    err = None
    for klu in (True, False):
        for s0 in [None] + [x for x in (5, 3, 0, 1, 7, 9) if abs(x - sag) > 0.01]:
            try: return _op_one(kn, prefix, _op_one(dict(kn, sag=s0), prefix + f"_s{s0}", klu=klu) if s0 is not None else None, klu)
            except (ngrun.NgRunError, SystemExit) as e: err = e
    raise err
def _op_one(kn, prefix, start=None, klu=True):
    import re
    kn = {k: v for k, v in kn.items() if not k.startswith("pwl")}   # (2026-12-23) a recording starts from silence: the rest is the same without it
    f = prefix + ".txt"; n = re.sub(r"\.tran .*\n", ".op\n", netlist(0.1, kn, f)); n = re.sub(r"wrdata \S+ .*", f"print all > {f}", n)
    if not klu: n = n.replace(".options klu\n", "")
    if start: n = n.replace(".control\n", "* the operating point from another Sag's\n" + "".join(f".nodeset v({k})={x:.12g}\n" for k, x in sorted(start.items()) if "." not in k) + ".control\n", 1)
    if os.path.exists(f): os.remove(f)
    open(prefix + ".cir", "w").write(n); r = ngrun.run(prefix + ".cir")
    if "Transient op started" in r.stdout + r.stderr or not os.path.exists(f): raise SystemExit(f"op_all: no operating point ({prefix}.cir)")
    v = {}
    for line in open(f):
        m = re.match(r"^(\S+) = (\S+)", line)
        if m and "#" not in m.group(1) and not m.group(1).startswith(("i(", "@")): v[m.group(1)] = float(m.group(2))
    return v
def tief_seed(kn, prefix):
    """(2026-12-03, TIEF with Sag on) discrete=1's operating point, which ngspice does not find there (gmin and source stepping, SPARSE
    and KLU, .nodeset from the macros' operating point and its own ramped-supply transient-op all fail): discrete=1's own without TIEF
    plus what TIEF moves in the macros' (macros with TIEF - macros without), every node, for the transient's .ic / uic. Checked where
    ngspice does converge with TIEF (lead, no Sag): the seeded run against ngspice's own, speaker -107 dB (blocks_check.py)."""
    d0 = op_all(dict(kn, shift=0, discrete=1), prefix + "_d0"); m0 = op_all(dict(kn, shift=0, discrete=0), prefix + "_m0"); m1 = op_all(dict(kn, discrete=0), prefix + "_m1")
    v = dict(d0)
    for k, x in m1.items():
        if k in v and k in m0: v[k] += x - m0[k]
        elif k not in m0 and k not in v: v[k] = x   # the nodes only TIEF has
    return v
def needs_seed(kn): return kn.get("discrete", 0) > 0.5 and kn.get("shift", 0) > 0.5 and kn.get("sag", 0) >= 0.05
def needs_cm_seed(kn):
    """(round 4) the common-mode reference at Sag >= 9: ngspice's operating point fails there (gmin and source stepping,
    .nodeset of the reference alone, itl1 1000 all fail; refcm=0 converges), so the transient's operating point is seeded
    (.nodeset, every node) from Sag 0's. At rest Sag carries no current and its regulators hold the drains' common mode, so Sag 0's
    point is the same rest state (fix05 at Sag 0 and 10: every printed node equal); ngspice still solves the operating point itself.
    (2026-12-23) with discrete=1 above Sag 5 the start is Sag 5's
    point (it converges by itself; Sag 0's lacks the parts of the Sag block, and from it ngspice fell back to its transient-op). It changes only the starting guess, never the circuit: checked (hardware/verify/cm_seed_check.py, 2026-12-15) at Sag 10 seeded from Sag 0's point
    against seeded from Sag 5's, 132 nodes, largest difference 4.1e-11 V (svx); at Sag 5, where ngspice converges unseeded, the
    Sag-0-seeded point against ngspice's own: 1e-12 V"""
    return kn.get("refcm", 1) > 0.5 and kn.get("sag", 0) >= 0.05
def netlist_run(amp, kn, out, seed=None):
    """the netlist as rhythm.py runs it: netlist(), except discrete=1 at TIEF + Sag (needs_seed; seed=True / False forces it), which
    starts from tief_seed() with uic on SPARSE (KLU cannot take .ic on every node; uic needs no operating point). Its .op files go
    next to out (rhythm_seed_*)"""
    import re
    n = netlist(amp, kn, out)
    if needs_cm_seed(kn) and not (needs_seed(kn) if seed is None else seed):
        pre = os.path.join(os.path.dirname(os.path.abspath(out)), "rhythm_cmseed_" + os.path.basename(out)[:-4])
        ns = "".join(f".nodeset v({k})={x:.12g}\n" for k, x in sorted(op_all(dict(kn, sag=5 if kn.get("discrete", 0) > 0.5 and kn.get("sag", 0) > 5 else 0), pre).items()) if "." not in k)
        ngrun.register("rhythm.netlist", n)   # (2026-12-23) the seed's deck has the same title: this one is the builder's text for the run
        if kn.get("discrete", 0) > 0.5: n = n.replace(".options klu\n", "")   # (2026-12-23) KLU aborts ("out of memory") on .nodeset over the parts' nodes; SPARSE takes it
        return n.replace(".control\n", "* (round 4) the operating point from Sag 0's (cm_seed)\n" + ns + ".control\n", 1)
    if not (needs_seed(kn) if seed is None else seed): return n
    pre = os.path.join(os.path.dirname(os.path.abspath(out)), "rhythm_seed_" + os.path.basename(out)[:-4])
    ic = ".ic " + " ".join(f"v({k})={x:.12g}" for k, x in sorted(tief_seed(kn, pre).items()))
    return re.sub(r"(\.tran [^\n]*)", lambda m: "* (discrete=1, TIEF + Sag) started from rhythm.tief_seed()\n" + ic + "\n" + m.group(1) + " uic", n.replace(".options klu\n", ""))
# (2026-12-16) the tree stamp: what netlist() builds is registered with ngrun, so a deck edited after it (an element changed,
# added or removed) reads as an override and its figures as a study result (ngrun.register, treestamp.py)
_netlist_unregistered = netlist
# (2026-12-26, R184) every op-amp stage has 45 degrees of phase margin or more, with the part's own input capacitance and 5 pF of board at its - input (20 pF more where
# wires go to a switch or a pot) and 100 pF at its output (verify/stageloop.py). These stages need a C0G capacitor for it: across the feedback, or, at the end of
# RRFD, for the capacitance the inverter's input would see alone (CMG18, a pair with CMG1 matched to 0.1 pF). name: (node, node, farads, the op-amp)
MARGIN_CAPS = {
    "CMG1": ("bns", "bn2", 1e-12, "BN2"), "CMG2": ("bli", "bbx0", 4.7e-12, "LTI"), "CMG3": ("btn", "lthsrc", 4.7e-12, "TH"), "CMG4": ("bnpn", "bvcp", 10e-12, "INP"),
    "CMG5": ("pvg", "pbx", 10e-12, "SHP"), "CMG6": ("bcn", "bco", 10e-12, "CT"), "CMG7": ("btdn", "bcl", 22e-12, "TRD"), "CMG8": ("pvi", "b3s", 22e-12, "SHQ"),
    "CMG9": ("bnnn", "bvcn", 22e-12, "INN"), "CMG10": ("con", "b1c", 15e-12, "CO"), "CMG11": ("k3ninv", "k3w", 47e-12, "K3INV"), "CMG12": ("pinm", "lpo", 22e-12, "LPO"),
    "CMG13": ("mkn", "mko", 22e-12, "MK"), "CMG14": ("bdts", "lrc", 10e-12, "DTB"), "CMG15": ("bsn", "b3b", 10e-12, "SHB"), "CMG16": ("cr", "crn", 47e-12, "CLR"),
    "CMG17": ("bdtn", "bdto", 4.7e-12, "DTA"), "CMG18": ("bnd", "bns", 1e-12, "BN2")}
def margin_caps(n, kn):
    """the cards of MARGIN_CAPS whose stage is in this netlist as parts (discrete=1: all of them)"""
    have = {x for l in n.split("\n.control\n")[0].splitlines() if l[:1].upper() in "RCJQDXEBG" for x in l.split()[1:4]}
    c = [f"{k} {a} {b} {v:.4g}" for k, (a, b, v, _) in MARGIN_CAPS.items() if a in have and b in have]
    assert kn.get("discrete", 0) <= 0.5 or len(c) == len(MARGIN_CAPS), sorted(set(MARGIN_CAPS) - {x.split()[0] for x in c})
    return n.replace("\n.options ", "\n* the op-amp stages' margin capacitors (MARGIN_CAPS)\n" + "\n".join(c) + "\n.options ", 1) if c else n
def netlist(amp, kn, out):
    """(2026-12-17, s13 corner design) the builder takes the tolerance corner and the power events as its own arguments, so the deck it
    registers is the deck that runs: kn["corner"] (supply.TOL_CORNERS names, comma-separated) and kn["lm3886q"] (typ / max / low) are
    built in and stated as "* corner" lines; kn["live"] = dict(rail15=, toff=, drop=(T, D), ramp=(T0, T1, M1), dropout=, rest_v=) is the real-supply mode
    (supply.live(): the regulated rails on their reservoirs, the mains switched); kn["fault"] = (T, V) the LM3886's output stuck at V from
    T; kn["sig"] = (A, F, T0, T1) a sine at the input; kn["outsig"] = (A, F, T0) the LM3886's output replaced by an A-volt F-Hz sine from
    T0, clamped 3 V inside the live main reservoirs and muted by pin 8 (the level stage's tree_S full-power drive, t3_rows.py v4). Each
    event is stated as a "* stimulus" line (treestamp: stim=, not an override)"""
    with supply.corner(kn.get("corner"), kn.get("lm3886q")) as lines:
        n = margin_caps(_netlist_unregistered(amp, kn, out), kn)
        lv = kn.get("live")
        if lv is not None:
            n, st = supply.live(n, **lv); lines += st
    def sub(pat, rep, s_, cnt=1):
        s2, k = re.subn(pat, rep, s_); assert k == cnt, (pat, k); return s2
    if kn.get("sig") is not None:   # (moved from power_thump.py unchanged) a sine of A volts at F Hz at the input jack from T0 (until T1)
        a_, f_, t0_, t1_ = kn["sig"]
        n = sub(r"\nVIN in 0 SIN\([^\n]*\)\n", f"\nBSIG in 0 V=(time>{t0_})*(time<{t1_})*{a_}*sin(2*pi*{f_}*(time-{t0_}))\n", n)
        lines.append(f"* stimulus sig={a_:g}:{f_:g}:{t0_:g}:{t1_:g}")
    if kn.get("outsig") is not None:   # (2026-12-17, step 2's windows) the full-power drive as tree_S defines it: an ideal sine in place of
        #   the LM3886's output, clamped LM3886["drop"] (3 V) inside the live rp / rn as the macro's own BOUT is, times V(lmm) (pin 8's mute)
        #   when the mute is modelled; the macro runs on behind it (its output unused). The speaker switch and the load stay as built
        a_, f_, t0_ = kn["outsig"]; d_ = supply.LM3886["drop"]; mm_ = "V(lmm)*" if "\nBLMM lmm 0 " in n else ""
        n = sub(r"\nBOUT out 0 V=([^\n]+)\n", f"\nBOUT out 0 V={mm_}(time>{t0_})*max(min({a_}*sin(2*pi*{f_}*(time-{t0_})),max(V(rp)-{d_:g},0)),min(V(rn)+{d_:g},0))\n", n)
        lines.append(f"* stimulus outsig={a_:g}:{f_:g}:{t0_:g}")
    if kn.get("fault") is not None:   # (moved from power_thump.py unchanged) a failed LM3886: its output stuck at V from T on
        tf, vf = kn["fault"]
        n = sub(r"\nBOUT out 0 V=([^\n]+)\n", lambda m: f"\nBOUT out 0 V=(time<{tf})*({m.group(1)})+(time>={tf})*({vf})\n", n)
        lines.append(f"* stimulus fault={tf:g}:{vf:g}")
    if lines:   # after the first line: the deck's title is its key in ngrun's registry
        i = n.index("\n"); n = n[:i + 1] + "\n".join(lines) + "\n" + n[i + 1:]
    return ngrun.register("rhythm.netlist", n)

if __name__ == "__main__":
    amp = float(sys.argv[1]); kn = dict(volume=5, treble=3, middle=7, bass=5, presence=5, jubilee=float(sys.argv[2]), master=6.5, drive=0)
    for a in sys.argv[3:]: k, v = a.split("="); kn[k] = v if k in ("supply", "pwl", "pwl_inc", "pair") else float(v)
    out = os.path.abspath(f"rhythm_{amp}_{kn['jubilee']}_d{kn['drive']}_b{kn.get('burst', 1)}_s{kn.get('sag', 0)}.txt"); cir = out[:-4] + ".cir"; open(cir, "w").write(netlist_run(amp, kn, out))
    r = ngrun.run(cir); print(out)
    if "Transient op started" in r.stdout + r.stderr: print("rhythm.py: ngspice's operating point failed and it started from its transient-op fallback", file=sys.stderr)
