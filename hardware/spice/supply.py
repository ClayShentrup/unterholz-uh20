"""The UH-20 power-amp supply as ngspice netlist text: a centre-tapped secondary (XFMR, a named part with its maker's no-load voltage and
winding resistances; until 2026-12-16 an idealised 2 x 22 V at 31.1 V peak behind 0.3 ohm, the full-load rating taken as the EMF),
a bridge, the Sag element, and 6800 uF per rail; the rails rp / rn carry the speaker's current (on its own half-cycle) and the whole
amp's rest load (REST_LOAD). (power05) lm3886_live(): the LM3886 as its macro on the live rails, muted by its pin 8; speaker(): the
speaker behind the speaker switch (spk_switch.py); protection(): the speaker protection and the power-up sequence (DESIGN.md "Power-up, mains loss
and speaker DC"). The supply's internal nodes carry an s prefix (ssa / ssb the secondary's sources, sta / stb its ends, sbq / sbm the
bridge, sbp / sbn the bridge's outputs ahead of the Sag element): until power05 they were sa / sb / ta / tb / bq / bm / bp / bn, and bn
and tb collided with rhythm.py's Clip bias node and the treble pot's bottom.

Sag element (the v0.3 experiments, kept for the record), per rail, between the bridge output (sbp / sbn) and the reservoir (rp / rn):
  kind "rheo":   the original 0-2.7 ohm power rheostat (2.7 * sag / 10 ohm).
  kind "active": the active rheostat. A pass MOSFET (IRF4905 P-channel on the + rail, IRF3205 N-channel on the - rail) in series with
                 a 25 mOhm sense resistor. An OPA197 floating on the bridge output (isolated +/-12 V, e.g. a Murata NMA1512SC) compares
                 a fixed 1/108 tap of the element's voltage (100 ohm / 10.7k across it) with the Sag pot's wiper (100k linear across the
                 sense resistor, fraction g = sag / 10) and drives the gate, forcing  V_element / 108 = g * I * 0.025, i.e. the element
                 is 2.7 * g ohm. The pot carries microamps. Sag 0 is the pot's switch: a relay (10 mOhm contacts) shorts the element.
The mains goes straight on the transformer: the amp has no soft start (2026-12-24: the model carried one, 47 ohm for 0.5 s, that was
in no parts list, a leftover of the active element above)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spk_switch   # (power05 follow-up) the speaker switch block
import aol   # (2026-12-17) the op-amp macros' open-loop DC gain
import p1_block     # (2026-12-16) P1, the rail-level mute block


# (fid05; computed from the parts list since 2026-12-23, R132) the reservoirs' DC load at rest: every regulator's output current (its loads,
# plus its own set resistors, 1.25 V / 249 ohm = 5.02 mA) and the LM3886 itself, from typical data-sheet currents: OPA2197 1.0 mA per
# amplifier (SBOS737C), OPA197 1.0, OPA2134 4.0 (SBOS058B), OPA1655 3.9 (SBOS901C), OPA140 1.8 (SBOS498F), LT1012 0.38, LM393B 0.275 per half, LM3886 50. The op-amp
# halves per rail are bom_parts.OPAMP_HALVES and the single packages bom_parts.SUPPLIED_ICS, so a stage that moves takes its current along.
# The resistor-fed references are V / R of their feeds; the stages' own currents the netlist's .op. (Until 2026-12-23 the list was typed by
# hand and still carried a DAC, a digital volume control and their two 5 V regulators, none of them in the amp, and missed the DC
# detector's references: 82.9 mA against 81.2 from +15 V, 101.8 against 90.3 from -15 V before VRN's 12.5.)
def _halves():
    import bom_parts as B
    q = {}
    for part, rail, _ in B.OPAMP_HALVES: q[(part, rail)] = q.get((part, rail), 0) + 1
    for part, rail, n, _ in B.SUPPLIED_ICS: q[(part, rail)] = q.get((part, rail), 0) + n
    ma = {"OPA2197ID": 1.0, "OPA197ID": 1.0, "OPA2134PA": 4.0, "OPA1655DR": 3.9, "OPA140AID": 1.8, "LT1012ACS8#PBF": 0.38}
    def on(*rails): return [(f"{part} x {n} on {rail} V", ma[part] * n) for (part, rail), n in q.items() if rail in rails]
    return on
_on = _halves(); _SET = ("set resistors", 5.02)
REST_LOAD = {   # mA, per regulated rail: (what, mA)
    "headroom rail (LM317, from +)": _on("VHR/-2.5") + [_SET],
    "18 V (LM317, from +)": _on("18", "+18/-15") + [("the netlist's 18 V loads (J201 stages, dividers)", 0.4), ("the 9 V reference's, Vp's, Vq's and Vr's dividers (blocks / off-netlist)", 2.34), _SET],
    "+15 V (LM317, from +)": _on("+/-15") + [("the DC detector's reference through 1.5k", 8.33), ("P1's reference through 4.7k", 2.66), ("the LM393Bs, 6 halves", 1.65), _SET],
    "-15 V (LM337, from -)": _on("+/-15", "+18/-15") + [("the DC detector's reference through 1.5k", 8.33), ("the LM393Bs, 6 halves", 1.65), ("the LM4040C20's feed, 10k", 1.3),
                              ("the LM4040C25's feed, 10k", 1.25), ("the headroom rail's return, 1.0k (its op-amps' current is in it)", 12.5), _SET],
    "pair +15 V (LM317, from +)": [("the long-tailed pair (netlist .op)", 0.505), ("its least load, 2.0k to ground (2026-12-23: the LM317 needs up to 10 mA)", 7.5), _SET],
    "pair -15 V (LM337, from -)": [("the long-tailed pair (netlist .op)", 0.505), _SET],
    "LM3886 (from both)": [("quiescent", 50.0)],
    "-30 V direct": [("LM3886 mute pin (22k to -V, 1.226 mA at -29.58 V)", 1.226)],
    # (power05) the speaker protection and the power-up sequence (protection() below), from +, at rest: the speaker switch's VOM1271 LED
    # with its resistor from the + reservoir, Q_A's 470k pull-up held low by Q_B, and the timing node's 100k (from the hold-up since 2026-12-26, which the + winding feeds too)
    "protection (from +)": [("VOM1271 LED through its 2.0k (16.47 mA at the AN-2225's 35.19 V rest)", 16.47), ("Q_A's 470k pull-up (through Q_B)", 0.0625),
                            ("the timing node's 100k (29.437 - 20.038 V)", 0.0940)],
}
# the loads protection() puts in the netlist as parts: left out of the B-source rest load when they are (explicit=True)
EXPLICIT = {("-30 V direct", "LM3886 mute pin (22k to -V, 1.226 mA at -29.58 V)"), ("protection (from +)", None)}
def rest_load(explicit=False):
    """the + and - reservoirs' rest currents in A (explicit=True: less what protection() draws as parts)"""
    t = {k: sum(v for w, v in r if not (explicit and ((k, w) in EXPLICIT or (k, None) in EXPLICIT))) for k, r in REST_LOAD.items()}
    pos = t["headroom rail (LM317, from +)"] + t["18 V (LM317, from +)"] + t["+15 V (LM317, from +)"] + t["pair +15 V (LM317, from +)"] + t["LM3886 (from both)"] + t["protection (from +)"]
    neg = t["-15 V (LM337, from -)"] + t["pair -15 V (LM337, from -)"] + t["LM3886 (from both)"] + t["-30 V direct"]
    return pos / 1e3, neg / 1e3
IQP, IQN = rest_load()
IQP_X, IQN_X = rest_load(True)
# (2026-12-16, P1: the hold-up) the small-signal regulators (the headroom rail, the 18 V, +15 V and the pair's +15
# from +; -15 V and the pair's -15 from -) draw from their own reservoir behind a diode, one per side, so their inputs outlast the
# LM3886's reservoirs by a time set by C and their own load alone, not by the music: the rail-level mute (P1) then opens the speaker
# switch through its controlled opening before any regulator leaves regulation. The LM3886, the protection and pin 8's resistor stay
# on the main reservoirs. Diode: onsemi 1N5401G (1N5400/D rev. 12, Aug 2021: VRRM 100 V, IO 3 A, IFSM 200 A one 60 Hz half-cycle,
# VF 1.0 V max at 3 A, 25 C); the card below puts VF at that maximum (1.00 V at 3 A, 0.81 V at 0.15 A), the low side for the hold-up.
# Capacitor: CDE 381LQ153M050K452 (381LQ catalogue: 15000 uF +/-20 %, 50 Vdc / 63 V surge, ESR 0.028 ohm max at 120 Hz, 4.80 A rms at
# 120 Hz and 105 C, 30 x 45 mm). hardware/verify/holdup_check.py at 108 V full load, every C at -20 % and the regulators at 1.5 x their
# rest load: the + hold-up's sense needs 26.38 V at its low end with 15000 uF (26.77 with 10000, 26.13 with 22000); with 10000 uF the
# music's least hold-up level (the DIs and chord at 108 V, section 6: 28.91 V) left 1.36 V over the sense's high end, under the 1.5 V
# floor (2026-12-16: 10000 -> 15000 uF).
# (2026-12-25) Since the secondaries' resistors the main reservoir stands lower in loud play, and a hold-up fed from it alone fell to its own sense's
# level (the 40 ms ride muted on it, and steady loud play at 108 V could). So each hold-up also has its own two rectifiers from the secondaries,
# after the fuses and ahead of the resistors, through HUP_R: in play it stands about 2.4 V higher and no longer sags with the music. The diode from
# the main reservoir stays: at power-on it lifts the hold-up with the main reservoir, so the op-amps wake while the LM3886 still has under 12 V in all
# (its under-voltage protection's level, SNAS091C); without it the wake pulse at the speaker was 11 mV (band-passed), with it 4. In play it is off.
# All of them onsemi 1N5402G (200 V: the ones at the secondaries see up to twice the crest, 80 V, in reverse).
HOLDUP = int(os.environ.get("UH20_HOLDUP", "1"))
C_HOLD = float(os.environ.get("UH20_CHOLD", "15000e-6"))   # each side's hold-up (a tolerance row scales it)
C_MAIN = float(os.environ.get("UH20_CMAIN", "6800e-6"))   # each main reservoir (2026-12-25: 4700 -> 6800 uF, the 40 ms ride with the windings at their highest)
MAIN_KEYS = ("LM3886 (from both)", "protection (from +)", "-30 V direct")
def hold_load(explicit=False):
    """(main +, main -, hold-up +, hold-up -) rest currents in A: the regulators on the hold-ups, the rest on the main reservoirs"""
    t = {k: sum(v for w, v in r if not (explicit and ((k, w) in EXPLICIT or (k, None) in EXPLICIT))) for k, r in REST_LOAD.items()}
    hp = t["headroom rail (LM317, from +)"] + t["18 V (LM317, from +)"] + t["+15 V (LM317, from +)"] + t["pair +15 V (LM317, from +)"]
    hn = t["-15 V (LM337, from -)"] + t["pair -15 V (LM337, from -)"]
    mp = t["LM3886 (from both)"] + t["protection (from +)"]; mn = t["LM3886 (from both)"] + t["-30 V direct"]
    return mp / 1e3, mn / 1e3, hp / 1e3, hn / 1e3
# (2026-12-16) P1, the rail-level mute (p1_block.py; DESIGN.md "P1, the rail-level mute"): the falling thresholds and hysteresis of
# its four senses (the hold-ups and the main reservoirs, V); UH20_P1=0 leaves it out; the named corners p1-low / p1-high (TOL_CORNERS)
# put every threshold at its lowest / highest (the timing rows / the false-trip rows)
P1 = int(os.environ.get("UH20_P1", "1"))
P1_CORNER = ""   # set by the named corners
MUTE_FET = (12.0, 12.0, -3.0, 100.0)   # the mute's PN4393s at their sheets' limits: Cgd and Cgs at 0 V in pF, VGS(off), ohm on at 0 V (the named corners
#   mute-fast / mute-slow). Crss 4.0 pF max at -5 V (Central Semiconductor R5; InterFET IF35060.R00: 3.5) is 9.8 pF at 0 V, Ciss 14 pF max leaves Cgs under 12:
#   both at 12, because the two makers' TO-92s have drain and source the other way round
EDGE_K = 1.0         # the mute's edge, RB3S x CB3G as a fraction of its value (the same corners)
CGX_K = 1.0       # the soft gate's CGX as a fraction of its value (the named corners cgx-10 / cgx+10)
CTD_K = 1.0       # the timing node's CTD as a fraction of its value (the named corners ctd-20 / ctd+20)
VETO_K = (1.0, 1.0)   # the veto's delay: RVD x CVD and the divider RVB / RVA as fractions of their values (the named corners veto-lo / veto-hi)
# (2026-12-23, R148) t_main 14.4 V (+ 14.34-14.68, - 14.22-14.58 V over the corners; it was 14.8, and 20.7 before that): the parts list's own rest load
# took the - reservoir's lowest in a 40 ms loss from 15.24 to 15.06 V (+ 15.32), 0.13 V over the old level's high corner; now 0.48 V (+ 0.64). Lower down, the mute
# (3.4 ms) lands three times over before 11 V from 13.75 V up: 0.47 V under the low corner. RMUTE 22k -> 18k goes with it. The two-cycle
# ride-through's window at 6.4 ohm, 108 V, reservoirs -20 %, LM3886 max. Playing a clipped 1 kHz at Volume and Master 10, the
# reservoirs' lowest in a 40 ms loss is 15.46 V (+) / 15.24 V (-) (15.87 / 16.06 with a full-power sine). The rows: RULINGS.md R140.
# the + hold-up by hand: 95.3k / 10.2k / 715k (2026-12-25; 97.6k / 10.2k and 26.76 V until then): falling 26.19 V nominal, 25.93-26.47 over the
# corners (the LM4050A, drift and bias counted). The most even place between its three limits (verify/supply_quick.py; DESIGN.md "The hold-ups on their own rectifiers"): steady loud play,
# the 40 ms ride, and the headroom regulator's input when the switch opens
P1_PARAMS = p1_block.design(t_hold=26.2, t_hold_n=22.0, t_main=14.4, hys_hold=2.0, hys_hold_n=2.0, hys_main=4.0,
                            fix={"HP": dict(r1=95.3e3, r2=10.2e3, rh=715e3)})
HUP_R = 0.47   # ohm, one a rail between the hold-up's own rectifiers and its capacitor (Vishay AC05): the charging at power-on
DHOLD_MODEL = ".model DHU D(IS=1.5n N=1.7 RS=20m CJO=50p TT=3u BV=200)\n"
def holdup(iqhp, iqhn, chold=None):
    """the two hold-up reservoirs rph / rnh behind their own rectifiers from the secondaries (swa / swb) and a diode each from rp / rn, loaded by the regulators (scaled to zero under 10 V)"""
    c = C_HOLD if chold is None else chold
    return (DHOLD_MODEL + f"DHPA swa rpx DHU\nDHPB swb rpx DHU\nRHUP rpx rph {HUP_R * WIND_K[1]:g}\nDHUP rp rph DHU\nCHUP rph 0 {c:.6g}\n"
            f"DHNA rnx swa DHU\nDHNB rnx swb DHU\nRHUN rnh rnx {HUP_R * WIND_K[1]:g}\nDHUN rnh rn DHU\nCHUN 0 rnh {c:.6g}\n"
            f"BIPH rph 0 I={iqhp:.6g}*min(max(V(rph)/10,0),1)\nBINH 0 rnh I={iqhn:.6g}*min(max(-V(rnh)/10,0),1)\n")

# (2026-12-17, the ruling on the macro check) the LM3886's quiescent current against its supply, TI SNAS091C (rev. March 2013)
# PDF p. 9 Figure 6 (25 C), read by eye from the graph on the rendered page (UH-20 macrochk/iq_vs_supply.txt): 0 below about +/-4 V,
# 9 mA at +/-8.2 V (its undervoltage region), a step to 35.5 mA at +/-8.5 V (the release), 40.5 at +/-20, 45 at +/-28, 52 at +/-40;
# x = half the total supply. Scaled to the electrical table at +/-28 V: typ 50 mA (k = 50/45), max 85 mA (k = 85/45, the named
# corner UH20_LM3886_IQ=max). One factor over the whole curve is a labelled assumption (the sheet gives no maximum curve). It draws
# only from + to - and only while + is above - (none from a dead or crossed supply); macrochk/macro_supply.py checks the element.
# Corner per row (the corner rule, the rulings 2026-12-17: each row at the corner worst for it), with why the chip's draw reaches
# the row at all:
#   - the AC sense's trip time (Q_B lets go): pracn decays on its own network (CAC 4.7 uF x RAC 10k, 47 ms, fed by DAC1 / DAC2 from the
#     secondary), not on the reservoirs: the corner is MOOT for the trip instant itself (run at typ).
#   - ride-through (must not fire at 40 ms) and the must-fire window: the gate level (the LM3886 at +/-11 V, the op-amps at their
#     minimum + 1 V) is reached on the reservoirs the chip loads, so the margin between the trip and that level is the chip's: max.
#   - hold-up (P1's senses on rph / rnh and the main reservoirs), every power event's order on the way down, idle droop, Sag's rest
#     point, headroom at low mains, reservoir ripple: on the reservoirs the chip loads: max.
#   - the rails' crest at rest (part ratings: the LM393's 38 V, the diodes' VRRM), the power-down tail (the dump latch's release, the
#     time to the LM3886's own undervoltage), restart after a short loss: a lighter draw leaves the rails higher and falling slower: low.
#   - graded rows at typical parts: typ.
# Corner "low" (a stated minimum; the sheet gives none): Figure 6's 75 / 125 C curve, the lower one, at the same scale (about 42 mA at
# +/-28 V); for the rows where a slower fall or a higher rail is the bad direction.
LM3886_IQ = os.environ.get("UH20_LM3886_IQ", "typ")
LM3886_IQ_K = {"typ": 50.0 / 45.0, "max": 85.0 / 45.0, "low": 50.0 / 45.0}
LM3886_FIG6 = [(0, 0), (4.0, 0), (8.1, 9.2), (8.5, 35.6), (10, 36), (20, 40.5), (25, 43), (28, 45), (30, 46), (35, 49), (40, 52), (60, 52)]
LM3886_FIG6_HOT = [(0, 0), (4.0, 0), (8.1, 9.2), (8.5, 33.5), (20, 38), (30, 42.5), (40, 48), (60, 48)]
def lm3886q(corner=None):
    c = corner or LM3886_IQ
    k = LM3886_IQ_K[c]
    tab = ", ".join(f"{x:g},{y:g}" for x, y in (LM3886_FIG6_HOT if c == "low" else LM3886_FIG6))
    return (f"* LM3886 quiescent ({corner or LM3886_IQ}: k {k:.6g}), SNAS091C Figure 6 scaled to the table at +/-28 V\n"
            f"BLMQ rp rn I={k:.9g}*1e-3*pwl(max(V(rp,rn)/2,0), {tab})\n")


# (2026-12-17, s13 corner design, approved by the builder) the named tolerance corners: a deck built at one says so in its own text
# ("* corner supply=<names>", "* corner lm3886q=<name>": ngrun / treestamp print them as corner=), so a row at a tolerance corner keeps
# a real stamp. The UH20_MAINS / UH20_CMAIN / UH20_CHOLD / UH20_LM3886_IQ env vars stay as study knobs (they stamp as overrides).
# Each entry: what it sets, and the sheet or requirement that sets it.
# (tree_S port, 2026-12-17) tree_S's reservoirs as named values, so the corners can set them: C_MAIN the two main
# reservoirs (supply(): CRP / CRN), C_HOLD the two hold-ups (both above, with HOLDUP)
TOL_CORNERS = {
    "res-20": dict(c_main=0.8, c_hold=0.8, src="every electrolytic reservoir at its low end: CDE 381LQ catalogue, Specifications, "
                   "Capacitance Tolerance +/-20 % (text) for the main reservoirs (381LQ682M063K042, 6800 uF) and the hold-ups "
                   "(381LQ153M050K452, 15000 uF)"),
    "res-mix": dict(c_main=1.2, c_hold=0.8, src="the least hold-up in steady loud play: the main reservoirs at their high end (the lowest crest), the hold-ups at their low end"),
    "wind-hi": dict(wind=(1.42, 1.05), src="the transformer's copper at 100 C (x 1.295, the most a winding may reach) and +10 % for the part, primary and secondaries; the wirewounds behind it +5 %"),
    "wind-lo": dict(wind=(0.9, 0.95), src="the same at 25 C and -10 %, the wirewounds -5 %: the hardest cold start"),
    "res+20": dict(c_main=1.2, c_hold=1.2, src="the same, at the high end"),
    "mains108": dict(mains=0.9, src="IEC 62368-1 B.2.3: -10 % about the rated 120 V"),
    "mains132": dict(mains=1.1, src="IEC 62368-1 B.2.3: +10 % about the rated 120 V"),
    "load-min": dict(load=6.4, src="a 6.4 ohm resistor after the switch: the driver's Re, its lowest impedance (SPEAKER's RSPK); the "
                     "same definition as tree_S's (2026-12-17)"),
    "p1-low": dict(p1="low", src="P1's thresholds at their lowest: p1_block.corner() (LM4040B-2.5 +/-21 mV over -40..85 C, SNOS633N 5.8; "
                   "LM393B VIO +/-4 mV over -40..85 C, SLCS005AH 5.5; 0.1 % dividers)"),
    "p1-high": dict(p1="high", src="the same, at their highest"),
    "cgx-10": dict(cgx=0.9, src="the speaker switch's soft gate, CGX at its low end: WIMA MKS2, +/-10 % film"),
    "cgx+10": dict(cgx=1.1, src="the same, at its high end (the slowest opening)"),
    "veto-lo": dict(veto=(0.94, 0.96), src="the speaker switch's veto at its earliest: CVD -5 % (R82 film), RVD -1 %, RVA / RVB +/-1 % apart, QVD's VBE 80 mV low (BC856B, 580 mV)"),
    "veto-hi": dict(veto=(1.06, 1.03), src="the same at its latest: +5 %, +1 %, +/-1 %, VBE 40 mV high (700 mV)"),
    "mute-fast": dict(edge=0.94, src="the mute's loudest edge: the PN4393s at the most capacitance and VGS(off) their sheet allows (the nominal card), RB3S -1 %, CB3G -5 % (R82 film)"),
    "mute-2v": dict(mute_fet=(12.0, 12.0, -2.0, 75.0), src="a middling shunt for the playing rows: VGS(off) -2 V, 75 ohm on, the nominal card's capacitance"),
    "mute-slow": dict(mute_fet=(2.0, 2.0, -0.5, 50.0), edge=1.06, src="its slowest: VGS(off) -0.5 V (the sheet's least) with IDSS 5 mA (its least), so 50 ohm on; 2 pF (no least given); RB3S +1 %, CB3G +5 %"),
    "ctd-20": dict(ctd=0.8, src="the protection's timing node, CTD at its low end: Panasonic FR, +/-20 % (the mute's and the latch's earliest)"),
    "ctd+20": dict(ctd=1.2, src="the same, at its high end"),
    "lm-os+": dict(lm_os=1, src="the LM3886's input offset and bias currents at SNAS091C's limits (VOS 10 mV, IB 1 uA, IOS 0.2 uA, each the way that "
                   "raises the output's DC, through RLP and RLF) with the Sallen-Key op-amp's own (LM_ERR)"),
    "lm-os-": dict(lm_os=-1, src="the same, all the other way"),
    "lm-trim+": dict(lm_os=1, trim_dc=2.5e-3, src="lm-os+ after TR-OUT is set: +2.5 mV left at the speaker, the most that the set point and everything that moves it "
                     "from 0 to 70 C leave together (verify/offset_trim.py)"),
    "lm-trim-": dict(lm_os=-1, trim_dc=-2.5e-3, src="the same, all the other way"),
    "spk-q50": dict(load="spk-q50", src="a cone that springs back longest: Qms 20 (Eminence Double-T 12: 19.6), resonance 50 Hz, the rest as SPEAKER"),
    "spk-q120": dict(load="spk-q120", src="the same at 120 Hz (Jensen C12N: 113 Hz)"),
    "spk-evm": dict(load="spk-evm", src="the strongest motor: Electro-Voice EVM12L Classic, 55 Hz, Qms 4.37, Qes 0.245 (its data sheet), Re 5.4 ohm, Le 1.27 mH (a dealer). The voltage a "
                    "speaker makes when the switch opens is about the standing DC / Qes; SPEAKER's Qes is 0.60"),
    "load-8": dict(load=8.0, src="an 8 ohm resistor after the switch: the rated load, as supply_rails.py uses it"),
    "spk-4": dict(load="spk4", src="a 4 ohm speaker plugged in by mistake (R158): the speaker model with every impedance halved (Re 3.2, Le 0.3 mH, the same resonance)"),
}
LM_OS = 0   # (R153) the output chip's input errors, a named corner (lm-os+ / lm-os-): 0 none, +1 / -1 every one at its limit, the output's DC up / down
TRIM_DC = None   # the DC (V) TR-OUT leaves at the speaker (corners lm-trim+ / lm-trim-); None: the wiper in the middle
LM_ERR = dict(vos=10e-3 + 0.42e-3, ib=1e-6, ios=0.2e-6)   # SNAS091C: VOS 10 mV, IB 1 uA, IOS 0.2 uA max; 0.42 mV: the Sallen-Key's OPA2197 (0.25 mV, and 5 nA in RK2 34k)
LOAD = None   # a named load corner's resistance (speaker() builds a resistor in place of the speaker model), or "spk4", the 4 ohm speaker


class corner:
    """with supply.corner("res-20,mains108,load-min", lm3886q="max") as lines: build the netlist inside; lines are the deck's
    "* corner" comment lines. Sets MAINS, C_MAIN, C_HOLD, LOAD and LM3886_IQ for the build and puts them back after."""
    def __init__(self, names=None, lm3886q=None):
        self.names = [x.strip() for x in (names or "").split(",") if x.strip()]; self.iq = lm3886q
        for x in self.names:
            if x not in TOL_CORNERS: raise SystemExit(f"supply.corner: no named corner {x!r} (TOL_CORNERS: {', '.join(TOL_CORNERS)})")
        if self.iq is not None and self.iq not in LM3886_IQ_K: raise SystemExit(f"supply.corner: lm3886q {self.iq!r} not in {list(LM3886_IQ_K)}")
        keys = [k for x in self.names for k in TOL_CORNERS[x] if k != "src"]
        if len(keys) != len(set(keys)): raise SystemExit(f"supply.corner: {self.names} set the same quantity twice")

    def __enter__(self):
        g = globals(); self.saved = {k: g[k] for k in ("MAINS", "C_MAIN", "C_HOLD", "LOAD", "LM3886_IQ", "P1_CORNER", "CGX_K", "VETO_K", "CTD_K", "MUTE_FET", "EDGE_K", "LM_OS", "TRIM_DC", "WIND_K")}
        for x in self.names:
            c = TOL_CORNERS[x]
            if "mains" in c: g["MAINS"] = c["mains"]
            if "c_main" in c: g["C_MAIN"] = 6800e-6 * c["c_main"]
            if "c_hold" in c: g["C_HOLD"] = 15000e-6 * c["c_hold"]
            if "wind" in c: g["WIND_K"] = c["wind"]
            if "load" in c: g["LOAD"] = c["load"]
            if "p1" in c: g["P1_CORNER"] = c["p1"]
            if "cgx" in c: g["CGX_K"] = c["cgx"]
            if "veto" in c: g["VETO_K"] = c["veto"]
            if "ctd" in c: g["CTD_K"] = c["ctd"]
            if "mute_fet" in c: g["MUTE_FET"] = c["mute_fet"]
            if "edge" in c: g["EDGE_K"] = c["edge"]
            if "lm_os" in c: g["LM_OS"] = c["lm_os"]
            if "trim_dc" in c: g["TRIM_DC"] = c["trim_dc"]
        if self.iq is not None: g["LM3886_IQ"] = self.iq
        return (([f"* corner supply={','.join(self.names)}"] if self.names else [])
                + ([f"* corner lm3886q={self.iq}"] if self.iq is not None else []))

    def __exit__(self, *a):
        globals().update(self.saved)


def live(n, rail15=True, toff=None, drop=None, ramp=None, mains=None, dropout=2.0, rest_v=10.0):
    """(2026-12-17, moved here from power_thump.py unchanged: the real-supply mode as a builder step, not a post-edit) the regulated
    rails follow their reservoirs (2 V dropout; on the hold-ups when they are in), and the mains switches: off at toff, or a dropout
    drop=(T, D) (each edge 0.1 ms), ramp=(T0, T1, M1) a straight line from the mains fraction to M1. Returns (netlist, stimulus lines)
    (2026-12-17, tree_S) two named design-model options, each stated as a "* corner" line when not at its default (so the stamp shows it):
      dropout=V  the regulators' dropout (default 2 V, as before); the T3 gate levels use 3.0 V (the 7815 / 7915 / LM317 family at their
                 rated current: the gate-level ruling's figure)
      rest_v=V   the rest load (BIP / BIN, supply()) scaled to zero below V volts on its rail (default 10, supply()'s form, which lets the
                 power-up operating point exist); rest_v=1 keeps the full rest load down to 1 V, where the T3 gate levels sit. The
                 call (a design-model change): both are buildable, neither is an edit after the builder"""
    import re
    def sub(pat, rep, s, cnt=1):
        s2, k = re.subn(pat, rep, s)
        if k != cnt: raise SystemExit(f"supply.live: an edit matched {k} times, not {cnt}: {pat[:100]}")
        return s2
    stim = []
    # (2026-12-23, R073) the LM337s 1 V more than the LM317s: SLVS047L names no dropout; its recommended conditions start at 2.5 V between input and output
    # and its reference is specified from 3 V (p. 4, 5). The LM317A's Figure 4 (SNVSAC2A p. 7) reads 1.3 to 1.8 V at 20 to 200 mA, 0 to 70 C: 2 V is over it.
    d_ = float(dropout); dS = f"{d_:g}"; dN = f"{d_ + 1:g}"
    stim.append(f"* corner dropout={dS}"); stim.append(f"* corner restload=v{float(rest_v):g}")   # always stated, the default too (2026-12-25): both had been dropped on the way here, unseen
    if float(rest_v) != 10.0:
        n = sub(r"\nBIP rp 0 I=([^\n]*)\*min\(max\(V\(rp\)/10,0\),1\)\n", lambda m: f"\nBIP rp 0 I={m.group(1)}*min(max(V(rp)/{float(rest_v):g},0),1)\n", n)
        n = sub(r"\nBIN 0 rn I=([^\n]*)\*min\(max\(-V\(rn\)/10,0\),1\)\n", lambda m: f"\nBIN 0 rn I={m.group(1)}*min(max(-V(rn)/{float(rest_v):g},0),1)\n", n)
        if "\nBIPH " in n:   # the hold-ups' share too (2026-12-25)
            n = sub(r"(?m)^(BIPH rph 0 I=[^\n]*V\(rph\)|BINH 0 rnh I=[^\n]*V\(rnh\))/10,0\),1\)$", lambda m: f"{m.group(1)}/{float(rest_v):g},0),1)", n, 2)
    if re.search(r"\nVHR vhr 0 DC ", n):
        n = sub(r"\nVDD dd 0 DC 18\nVHR vhr 0 DC ([\d.]+)\n", lambda m: f"\nBHR vhr 0 V=max(min({m.group(1)},V(rp)-{dS}),0)\nBDD dd 0 V=max(min(18,V(rp)-{dS}),0)\n", n)
    else:
        n = sub(r"\nVDD dd 0 DC 18\n", f"\nBDD dd 0 V=max(min(18,V(rp)-{dS}),0)\n", n)
    if "\nVP vp 0 DC 15\nVN vn 0 DC -15\n" in n:
        n = sub(r"\nVP vp 0 DC 15\nVN vn 0 DC -15\n", f"\nBVP vp 0 V=max(min(15,V(rp)-{dS}),0)\nBVN vn 0 V=min(max(-15,V(rn)+{dN}),0)\n", n)
    elif "\nBRGP vp 0 V=" in n:   # (2026-12-23) discrete=1's Sag block: the pair's LM317 / LM337 with their dropout
        n = sub(r"\nBRGP vp 0 V=([^\n]+)\n", lambda m: f"\nBRGP vp 0 V=max(min({m.group(1)},V(rp)-{dS}),0)\n", n)
        n = sub(r"\nBRGN vn 0 V=([^\n]+)\n", lambda m: f"\nBRGN vn 0 V=min(max({m.group(1)},V(rn)+{dN}),0)\n", n)
    else:
        n = sub(r"\nBVP vp 0 V=([^\n]+)\n", lambda m: f"\nBVP vp 0 V=max(min({m.group(1)},V(rp)-{dS}),0)\n", n)
        n = sub(r"\nBVN vn 0 V=([^\n]+)\n", lambda m: f"\nBVN vn 0 V=min(max({m.group(1)},V(rn)+{dN}),0)\n", n)
    if rail15:
        n = sub(r"\nVCC15 vcc15 0 DC 15\nVEE15 vee15 0 DC -15\n", f"\nBVCC15 vcc15 0 V=max(min(15,V(rp)-{dS}),0)\nBVEE15 vee15 0 V=min(max(-15,V(rn)+{dN}),0)\n", n)
    if "\nDHUP " in n:
        n, k_ = re.subn(r"(?m)^(B(?:HR|DD|VP|VN|RGP|RGN|VCC15|VEE15) \S+ 0 V=.*)$", lambda m: m.group(1).replace("V(rp)", "V(rph)").replace("V(rn)", "V(rnh)"), n)
        assert k_ >= 2, k_
    if toff is None and drop is None: return n, stim
    if drop:
        t0, dd = drop; W = f"(1-min(max((time-{t0})/0.1m,0),1)*min(max(({t0 + dd}-time)/0.1m,0),1))"; stim.append(f"* stimulus mains=drop:{t0:g}:{dd:g}")
    else:
        W = f"min(max(({toff}-time)/0.1m,0),1)"; stim.append(f"* stimulus mains=off:{toff:g}")
    if ramp:
        r0_, r1_, m1_ = ramp; m = MAINS if mains is None else mains
        W = f"({W})*(1+({m1_ / m - 1:.6g})*min(max((time-{r0_})/{r1_ - r0_:.6g},0),1))"; stim.append(f"* stimulus mains=ramp:{r0_:g}:{r1_:g}:{m1_:g}")
    n = sub(r"\nBSA ssa 0 V=([^\n]+)\n", lambda m: f"\nBSA ssa 0 V={W}*({m.group(1)})\n", n)
    n = sub(r"\nBSB ssb 0 V=([^\n]+)\n", lambda m: f"\nBSB ssb 0 V={W}*({m.group(1)})\n", n)
    return n, stim

RS = 0.025            # sense resistor (4-terminal, 3 W)
R1, R2 = 100.0, 10.7e3   # fixed divider across the element: tap = 1/108 = RS / 2.7
RK = 0.010            # Sag-0 bypass relay contacts
# (2026-12-16) the transformer as a named part from its maker's sheet: the open-circuit (no-load) secondary voltage at a stated primary
# voltage, each secondary's DC resistance, and the primary's DC resistance referred to one secondary half (n^2 Rp, n = Vnl / Vpri),
# which carries both halves' currents at once (the + and - rails charge on the same half-cycle). The EMF scales with the mains
# (MAINS, a fraction of 120 V nominal: 0.9 the low-mains rows, 1.1 the high, IEC 62368-1 B.2.3's +/-10 % about the rated voltage; ANSI
# C84.1 Range B, the US utility limits, is 106-127 V). Leakage reactance is not modelled: Antek's short-circuit tests (AS-2224: 8.6 V,
# 1.78 A, 15.3 W) give an impedance equal to the resistance within the meter's figures (4.83 / 4.83 ohm).
XFMRS = {
    "1182N22": dict(maker="Hammond", va=160, vsec=22.0, isec=3.64, vnl=23.85, vpri=117.0, rpri=5.10 / 2, rsec=0.200,
                    src="Hammond drawing 1182N22 (21/03/2014): Sec. N.L.V 23.85 V +/-2 % at 117 V 60 Hz; DCR 5.100 ohm each primary "
                        "(two 117 V primaries in parallel: 2.55), 0.200 ohm each secondary, +/-20 %"),
    "1182P22": dict(maker="Hammond", va=225, vsec=22.0, isec=5.11, vnl=23.40, vpri=117.0, rpri=2.85 / 2, rsec=0.140,
                    src="Hammond drawing 1182P22 (21/03/2014): N.L.V 23.40 V at 117 V; DCR 2.850 ohm each primary, 0.140 each secondary"),
    # Antek publishes a load test (120 V 60 Hz, the secondaries in parallel) and a short-circuit test, not the windings' DCR: the
    # load test's slope (24.7 V at 0 A, 23.1 at 7.0 A, 22.4 at 10.1 A: 0.228 ohm, linear within 1 %) is the paralleled windings'
    # resistance Rs / 2 + Rp', split equally between primary and secondary (the usual copper-loss balance; the split moves the
    # rails' coupling, not their level, and is varied in the tolerance rows)
    "AS-2224": dict(maker="Antek", va=200, vsec=24.0, isec=4.17, vnl=24.7, vpri=120.0, rpri_ref=0.114, rsec=0.228,
                    src="Antek AS-2224 test sheet (antekinc.com/content/AS-2224.pdf): 24.7 V at 0 A, 23.1 V at 7.0 A, 22.4 V at 10.1 A "
                        "(secondaries in parallel, 120 V 60 Hz); short-circuit 8.6 V, 1.78 A, 15.3 W"),
    "AS-2225": dict(maker="Antek", va=200, vsec=25.0, isec=4.0, vnl=26.1, vpri=120.0, rpri_ref=0.0845, rsec=0.169,
                    src="Antek AS-2225 test sheet (antekinc.com/content/AS-2225.pdf; digit for digit AN-2225's): 26.1 V at 0 A, 25.6 at "
                        "3.6 A, 24.8 at 7.7 A (parallel, 120 V): 0.139 / 0.169 ohm, the larger taken (0.169 / 2 + 0.0845); short-circuit "
                        "6.8 V, 1.71 A, 12 W"),
    "AN-2225": dict(maker="Antek", va=200, vsec=25.0, isec=4.0, vnl=26.1, vpri=120.0, rpri_ref=0.0845, rsec=0.169,
                    src="Antek AN-2225 test sheet (antekinc.com/content/AN-2225.pdf): 26.1 V at 0 A, 25.6 V at 3.6 A, 24.8 V at 7.7 A "
                        "(secondaries in parallel, 120 V 60 Hz): 0.139 / 0.169 ohm, the larger taken (0.169 / 2 + 0.0845); short-circuit "
                        "6.8 V, 1.71 A, 12 W"),
    "0160P2-2-025": dict(maker="Talema", va=160, vsec=25.0, isec=3.2, vnl=27.31, vpri=115.0, rpri=5.0 / 2, rsec=0.3772,
                         src="Talema Open-Style 2x115V Primary 0160VA sheet: No Load Vsec 2 x 27.31 V (at the rated 115 V, inferred), "
                             "primary 'approx 5 ohms each', secondary 2 x 0.3772 ohm at 25 C"),
    "0225P2-2-025": dict(maker="Talema", va=225, vsec=25.0, isec=4.5, vnl=27.42, vpri=115.0, rpri=3.7 / 2, rsec=0.2491,
                         src="Talema Open-Style 2x115V Primary 0225VA sheet: No Load Vsec 2 x 27.42 V, primary approx 3.7 ohm each, "
                             "secondary 2 x 0.2491 ohm"),
}
WIND_K = (1.0, 1.0)   # the copper's resistance and the wirewounds', as fractions (the named corners wind-hi / wind-lo)
XFMR = os.environ.get("UH20_XFMR", "AN-2225")   # (2026-12-16) the 2 x 25 V class; until then the 1182N22
MAINS = float(os.environ.get("UH20_MAINS", "1.0"))   # the mains as a fraction of 120 V
def xfmr(part=None, mains=None):
    """(emf_peak, rsec, rpri_ref) for a part at a mains fraction: the no-load voltage scaled from the sheet's primary voltage to
    120 V x mains, as a peak; each secondary's resistance; the primary's referred to one secondary half."""
    x = XFMRS[part or XFMR]; m = MAINS if mains is None else mains
    rp = x["rpri_ref"] if "rpri_ref" in x else x["rpri"] * (x["vnl"] / x["vpri"]) ** 2
    return x["vnl"] * 120.0 * m / x["vpri"] * 2 ** 0.5, x["rsec"] * WIND_K[0], rp * WIND_K[0]
R_SECS = (1.2, 1.2, 1.3); R_SEC = 1 / sum(1 / r for r in R_SECS)   # (2026-12-24) in each secondary, after its fuse and ahead of the bridge: 1.2, 1.2 and 1.3 ohm wirewounds in parallel, 0.4105 ohm (Vishay AC10): with any one open the other two stay within their rating, into 4 ohm by mistake too. They hold down the charging pulses: the winding, the fuses, the LM3886
RW = xfmr()[1]        # each half of the secondary (the part's own DCR)
# (power05 follow-up) the + reservoir at +10 % mains (132 V) at rest: the most the open speaker switch holds. (2026-12-16) per part,
# the crest of the + reservoir in hardware/verify/supply_rails.py's table (the rest load; - reservoir in RAIL_HI_N); until then 32.53 V,
# the idealised secondary's 34.2 V peak. (2026-12-24) The AN-2225's stays the figure without the secondaries' resistors, a bound: with them 38.410 / 38.549. With no load at all (before any regulator draws) the bound is the EMF's peak.
RAIL_HI_BY = {"1182N22": (36.403, 36.476), "1182P22": (35.923, 35.979), "AS-2224": (36.708, 36.791), "AS-2225": (39.040, 39.106), "AN-2225": (39.040, 39.106),
              "0160P2-2-025": (42.282, 42.419), "0225P2-2-025": (42.735, 42.832)}
RAIL_HI, RAIL_HI_N = RAIL_HI_BY[XFMR]

MODELS = """* pass devices (VDMOS fits to the datasheets: Vth, Rds(on) at 10 V, gfs, Ciss/Crss)
.model IRF4905 VDMOS(pchan Vto=-3.2 Kp=25 Rd=5m Rs=4m Rg=2 lambda=0.01 Cgs=2.8n Cgdmax=2n Cgdmin=0.3n a=0.5 Cjo=1.5n Is=5p Rb=6m ksubthres=0.1)
.model IRF3205 VDMOS(Vto=3.0 Kp=60 Rd=3m Rs=2m Rg=1.5 lambda=0.01 Cgs=3n Cgdmax=1.5n Cgdmin=0.15n a=0.5 Cjo=1n Is=5p Rb=4m ksubthres=0.1)
* bridge rectifier diodes (8 A class, about 0.9 V at 1 A)
.model DBR D(IS=2n N=1.7 RS=8m CJO=60p TT=2u BV=200)
* OPA197-class op-amp: 10 MHz GBW, 20 V/us, rail-to-rail output (to 50 mV of each rail), 1 mA quiescent (OPA197 sheet:
* 1 typ / 1.5 max hot). (2026-12-17, the macro check) Everything it draws comes from its supply pins: the quiescent current
* vh -> vl, gated on the supply span (nothing from a dead or reversed supply: under 1 uA at 0 V, 0.98 mA at the 2.25 V half-minimum,
* the full 1 mA from about 2.5 V); the output stage sources from vh and sinks into vl, toward the gain node bounded 50 mV inside the
* rails (at mid-supply when the span is under 0.1 V), and is off without a supply. The gain stage is a 20 mA transconductance
* (20m / 0.318 V) into RO1 || 1 nF (10 MHz, 20 V/us) referenced to mid-supply; 1G from the output to each rail holds it at mid-supply
* when off. Its current level is internal: BGM is funded by BMID, an ideal source, so none of it reaches vh or vl (the pins carry
* only BQ and the output stage). (2026-12-17) Its DC gain is the OPA197's own a0 (aol.py, SBOS737C: 134 dB typ, 110 dB the aol:min
* corner) as RO1 = a0 / gm, passed per instance (element()); 1.6G (100 dB) stood in until then. The stage was at 20 uA / 1 pF
* that day: at a0 / gm = 79.7 G, ngspice's gmin across DHI and DLO set n1's gain 16 % low; at 20 mA it is 0.016 %.
* The clamp diodes then sit about 37 mV further past hc / lc at full drive (N = 0.2: 0.148 V against 0.111 V):
* that bounds n1's windup only; the output's ceiling is BT's hard limit at hc / lc, unchanged.
.subckt OPA inp inn vh vl out params: ro=7.96888e+07
BMID m 0 V=(V(vh)+V(vl))/2
CI1 inp m 5p
CI2 inn m 5p
BGM m n1 I=20m*tanh((V(inp)-V(inn))/0.318)
CC n1 m 1n
RO1 n1 m {ro}
BHI hc 0 V=max(V(vh)-0.05,(V(vh)+V(vl))/2)
BLO lc 0 V=min(V(vl)+0.05,(V(vh)+V(vl))/2)
DHI n1 hc DCLMP
DLO lc n1 DCLMP
.model DCLMP D(IS=1e-14 N=0.2)
BG g 0 V=1/(1+exp(-(V(vh)-V(vl)-1.5)/0.2))
BQ vh vl I=1m*V(g)
BT t 0 V=max(min(V(n1),V(hc)),V(lc))
BOH vh out I=V(g)*max(V(t)-V(out),0)/20
BOL out vl I=V(g)*max(V(out)-V(t),0)/20
RZH out vh 1G
RZL out vl 1G
.ends
"""


def transformer(part=None, mains=None):
    """The secondary halves as EMF sources: each half's own DCR (RWA / RWB), and the primary's DCR, referred to a half, in the sources, carrying both rails' charging currents (the + and - rails charge on the same
    half-cycle, through the one primary)."""
    x = XFMRS[part or XFMR]; m = MAINS if mains is None else mains; vpk, rs, rp = xfmr(part, mains)
    e = f"{vpk:.6g}*sin(2*pi*60*time)-sgn(sin(2*pi*60*time))*{rp:.6g}*(i(VAP)+i(VAN))"
    src = f"BSA ssa 0 V={e}\nBSB ssb 0 V=-({e})\n"
    RXN = "".join(f"RX{h}{k} sw{l} st{l} {r * WIND_K[1]:.6g}\n" for h, l in (("A", "a"), ("B", "b")) for k, r in enumerate(R_SECS, 1))
    return f"""* transformer {part or XFMR} ({x['maker']}, {x['va']} VA, 2 x {x['vsec']:g} V at {x['isec']} A): {x['src']}
* at {120 * m:.4g} V mains: EMF {vpk:.4f} V peak per half, {rs:.4g} ohm per half, primary {rp:.4g} ohm referred to a half (shared)
{src}RWA ssa swa {rs:.6g}
RWB ssb swb {rs:.6g}
* after each secondary's fuse: {', '.join(f'{r:g}' for r in R_SECS)} ohm in parallel
{RXN}DBR1 sta sbq DBR
DBR2 stb sbq DBR
DBR3 sbm sta DBR
DBR4 sbm stb DBR
* ammeters: i(VAP) charges the + rail, i(VAN) the - rail
VAP sbq sbp DC 0
VAN sbn sbm DC 0
"""


def element(kind, sag, rail):
    """One rail's Sag element. rail '+' : sbp -> rp (current into the + reservoir); '-' : rn -> sbn (current out of the - reservoir)."""
    g = min(max(sag / 10, 0), 1)
    b, r, s = ("sbp", "rp", "p") if rail == "+" else ("sbn", "rn", "n")
    if kind == "rheo":
        return f"RSAG{s} {b} {r} {max(2.7 * g, 1e-4):.6g}\n"
    gp = max(g, 1e-4)
    t = aol.corner_line() + f"""* active rheostat ({rail} rail): sense {RS} ohm, pass FET, divider 1/108 across the element, Sag pot (100k lin) across the sense R
* the controller's isolated +/-12 V (Murata NMA1512SC, from the +15 V LM317 on the + reservoir; DESIGN "Sag is an active rheostat"),
* floating on the bridge output: (2026-12-17, the macro check; was an ideal +/-12 V that stayed up with the reservoirs at 0) the
* +15 V as the LM317 allows it, min(15, V(rp) - 3 V of headroom), smoothly to 0; the converter unregulated, its outputs 12 / 15 of its
* input (an assumption: the NMA1512SC sheet is not on disk)
BF{s}H svh{s} {b} V=0.8*max(min(V(rp)-3,15),0)
BF{s}L {b} svl{s} V=0.8*max(min(V(rp)-3,15),0)
RSN{s} {b} sx{s} {RS}
R1{s} {b} st1{s} {R1:g}
R2{s} st1{s} {r} {R2:g}
RPA{s} {b} st2{s} {100e3 * gp:.6g}
RPB{s} st2{s} sx{s} {100e3 * (1 - gp) + 0.1:.6g}
RI1{s} st1{s} si1{s} 1k
RI2{s} st2{s} si2{s} 1k
XOA{s} si1{s} si2{s} svh{s} svl{s} sgd{s} OPA ro={aol.leak('OPA2197', 0.02 / 0.318):.6g}
RG{s} sgd{s} sg{s} 47
"""
    t += f"MP{s} {r} sg{s} sx{s} IRF4905\n" if rail == "+" else f"MN{s} {r} sg{s} sx{s} IRF3205\n"
    if g < 0.005:
        t += f"RK{s} {b} {r} {RK}\n"   # Sag 0: the pot's switch closes the bypass relay
    return t


def supply(kind, sag, explicit=False):
    """Rails rp / rn from the secondary through the Sag element into 6800 uF each, loaded by the speaker current (VSPK, the speaker
    after the switch: speaker()) and the rest load (explicit=True: protection() is in the netlist and draws its own share as parts)."""
    iqp, iqn = (IQP_X, IQN_X) if explicit else (IQP, IQN)
    hold = ""
    if HOLDUP:   # (2026-12-16) the regulators on the hold-ups: the main reservoirs carry the LM3886, the protection and pin 8
        iqp, iqn, hp, hn = hold_load(explicit); hold = holdup(hp, hn)
    # (2026-12-17, the ruling on the macro check) the LM3886's quiescent draw is its own element, LM3886Q between the main
    # reservoirs, shaped to SNAS091C Figure 6 (lm3886q()): out of the scaled B-source rest load
    lmq = sum(v for _, v in REST_LOAD["LM3886 (from both)"]) / 1e3
    iqp, iqn = iqp - lmq, iqn - lmq
    return (transformer() + element(kind, sag, "+") + element(kind, sag, "-") + """CRP rp 0 {CM:.6g}
CRN 0 rn {CM:.6g}
* the loads: the speaker current on its own half-cycle, plus the rest load (REST_LOAD: the LM3886's 50 mA and the regulators; with
* the hold-up, the regulators' share is on rph / rnh)
* (scaled to zero while a rail is below 10 V, i.e. only at power-up, so the operating point exists)
BIP rp 0 I=(max(i(VSPK),0)+{IQP:.6g})*min(max(V(rp)/10,0),1)
BIN 0 rn I=(max(-i(VSPK),0)+{IQN:.6g})*min(max(-V(rn)/10,0),1)
""".format(IQP=iqp, IQN=iqn, CM=C_MAIN) + lm3886q() + hold)


# (power05) the LM3886's mute pin (TI SNAS091C, LM3886 data sheet, rev. March 2013): "Pin 8 open or at 0V, Mute: On; current out of
# pin 8 > 0.5 mA, Mute: Off" (mute attenuation 115 dB typ, 80 dB min); RM <= (|VEE| - 2.6 V) / I8, I8 >= 0.5 mA, so the pin sits 2.6 V
# below ground while it sources: here an internal -1.97 V behind a diode (2.60 V at 0.5 mA). The attenuation against the pin's current
# is the data sheet's Figure 44 (1 kHz, +/-30 V, 8 ohm), read off the graph (log10 mA, dB), with the electrical table's 115 dB typical
# at no current; the amp's input stage is scaled by 10^(-dB/20), and its integrator is pulled to 0 V as it mutes.
MUTE_DB = [(-4.0, 115.0), (-3.0, 96.0), (-2.5, 94.5), (-2.2, 90.0), (-2.0, 86.0), (-1.7, 70.0), (-1.52, 60.0), (-1.3, 41.5), (-1.11, 26.0),
           (-1.0, 19.0), (-0.85, 9.0), (-0.7, 3.0), (-0.52, 0.5), (-0.34, 0.0), (3.0, 0.0)]
# (power05 follow-up) the last point (3, 0): ngspice's pwl() extrapolates past its ends along the end segments, so without it the
# table's last slope (-2.8 dB / decade) carried on above 0.46 mA and the "attenuation" went negative: 1.08 at the 33k's 0.82 mA (the
# input stage's gain and its integrator's pull 8% wrong), 4.4 at 20 A. The input is also held inside the table (-4 .. 3, 0.1 uA .. 1 A).
LM3886 = dict(gbw=8e6, sr=19e6, drop=3.0, part="LM3886")


def lm3886_live(inp="pin", inn="pinm", mute=True):
    """The LM3886 on its live rails: rhythm.opamp()'s macro (an integrator, 8 MHz, 19 V/us, held from wind-up) on (V(inp) - V(inn)),
    its output clamped 3 V inside the reservoirs (rp / rn; nothing while a rail is under 3 V), and (mute=True) muted by its pin 8
    (node m8p: RM and the mute switch are protection()'.
    The macro's assumption while muted: its output is held at 0 V (the integrator pulled to 0 as the gain falls), and it has no input
    offset except at the corners lm-os+ / lm-os- (LM_ERR: a source in series with its + input, two currents at its pins). SNAS091C gives the mute's attenuation (80 dB min) but no output DC while muted, so every result that reads the speaker
    while the LM3886 is muted rests on that 0: a muted-state output DC is a bench measurement owed before hardware (softsw / combo-ss,
    2026-12-15)."""
    C, gaw, L = 1e-9, 1.0, LM3886
    sat = "max(min(V(xlm),max(V(rp)-{d:g},0)),min(V(rn)+{d:g},0))".format(d=L["drop"])
    t = ""
    m = "1"
    if mute:
        tab = ",".join(f"{x:g},{y:g}" for x, y in MUTE_DB)
        t += f"""* LM3886 pin 8: sources current only when pulled 2.6 V below ground; VI8 reads it; LMM is the data sheet's mute (Figure 44)
VM8 m8s 0 DC -1.97
DM8 m8s m8i DPIN8
VI8 m8i m8p DC 0
.model DPIN8 D(IS=1e-14 N=1)
BLMM lmm 0 V=pow(10,-pwl(min(log10(max(i(VI8)*1e3,1e-4)),3),{tab})/20)
"""
        m = "V(lmm)"
    os = ""
    if LM_OS:   # each term the way that moves the output's DC to LM_OS's side: the - input's current through RLF up, the + input's through RLP
        e = LM_ERR; os = f"{LM_OS * e['vos']:.6g}+"
        t += (f"* the LM3886's bias currents at their limits (corner lm-os{'+' if LM_OS > 0 else '-'})\n"
              f"ILMN {inn} 0 DC {LM_OS * (e['ib'] + e['ios'] / 2):.6g}\nILMP {inp} 0 DC {LM_OS * (e['ib'] - e['ios'] / 2):.6g}\n")
    t += aol.corner_line() + f"""* the LM3886 (macro, {L['gbw'] / 1e6:g} MHz, {L['sr'] / 1e6:g} V/us) on the live rails, clamped {L['drop']:g} V inside them
BLMI 0 xlm I={C * L['sr']:.9g}*tanh({2 * 3.141592653589793 * L['gbw'] / L['sr']:.9g}*({os}V({inp})-V({inn})))*{m}-(1-{m})*1m*V(xlm)
CLM xlm 0 {C:g}
RLMX xlm 0 {aol.leak(L['part'], 2 * 3.141592653589793 * L['gbw'] * C):.6g}
BLMW xlm 0 I={gaw:g}*(V(xlm)-{sat})
BOUT out 0 V={sat}
"""
    return t


# {n}: the hot side; {r}: the return, which in the parts build goes through Sag's 0.1 ohm sense (MR3FTR100). Every load model has to use both (2026-12-25: a resistor in place of the speaker
# returned straight to ground, and Sag, its sense resistor gone, no longer heard the speaker)
SPEAKER = "VSPK {n} sp1 0\nRSPK sp1 sp2 6.4\nLSPK sp2 sp3 0.6m\nRESP sp3 {r} 53\nLCES sp3 {r} 19.9m\nCMES sp3 {r} 176u\n"
SPEAKER4 = "VSPK {n} sp1 0\nRSPK sp1 sp2 3.2\nLSPK sp2 sp3 0.3m\nRESP sp3 {r} 26.5\nLCES sp3 {r} 9.95m\nCMES sp3 {r} 352u\n"

def _speaker(re_, le, fs, qms, qes):
    """a speaker from its maker's figures (Re, Le in H, fs, Qms, Qes): the motional branch RES = Re Qms / Qes, CMES, LCES"""
    r = re_ * qms / qes; w = 2 * 3.141592653589793 * fs; c = qms / (w * r)
    return f"VSPK {{n}} sp1 0\nRSPK sp1 sp2 {re_:g}\nLSPK sp2 sp3 {le:g}\nRESP sp3 {{r}} {r:.6g}\nLCES sp3 {{r}} {1 / (w * w * c):.6g}\nCMES sp3 {{r}} {c:.6g}\n"
SPEAKERS = {"spk4": SPEAKER4, "spk-q50": _speaker(6.4, 0.6e-3, 50, 20, 0.6), "spk-q120": _speaker(6.4, 0.6e-3, 120, 20, 0.6), "spk-evm": _speaker(5.4, 1.27e-3, 55, 4.37, 0.245)}


def speaker(relay=True, sense=False):
    """the speaker (round 5: Re 6.4, Le 0.6m, motional 85 Hz resonance; VSPK senses its current), through the speaker switch
    (relay=True: spk_switch.py's MOSFET pair, its VOM1271's LED driven by protection(), prlb -> prc) or straight from the LM3886's output; sense=True: it returns through the 0.1 ohm sense resistor, as built"""
    spk = SPEAKER if LOAD is None else f"* (a named corner, TOL_CORNERS) the speaker {LOAD}\n" + SPEAKERS[LOAD] if LOAD in SPEAKERS else (f"* (a named load corner, TOL_CORNERS) a {LOAD:g} ohm resistor in place of the speaker model\n"
                                        f"VSPK {{n}} sp1 0\nRSPK sp1 {{r}} {LOAD:g}\n")
    if "{r}" not in spk: raise SystemExit(f"supply.speaker: the load {LOAD} has no return")
    ret = "spr" if sense else "0"; tail = "RSNS spr 0 0.1\n" if sense else ""
    if not relay: return "* the speaker\n" + spk.format(n="out", r=ret) + tail
    return f"""* the speaker switch (power05 follow-up, spk_switch.py): two CSD19536KCS (softsw; IRLB4030 until then) back to back in the hot
*   lead, floated by a VOM1271 through the soft gate (30k / 0.47 uF) whose LED protection() drives (prlb -> prc), an SMCJ43CA across it;
*   all of it as parts (the VOM1271 as Vishay's own model). It replaces the relay (G2RL-1-E until power05's follow-ups, then G9EB-1-B)
{spk_switch.models("typ")}{spk_switch.subckt(RAIL_HI, cgx=spk_switch.CGX * CGX_K, fast=True)}XSPK prlb prc out spk prfl SPKSW
* the speaker, after the switch
{spk.format(n="spk", r=ret)}{tail}"""


PROTECT_MODELS = """* (power05) the protection's parts. J177: onsemi MMBFJ177LT1G (MMBFJ177LT1/D rev. 9, Oct 2024): VGS(off) 0.8..2.5 V (VTO -1.5, mid),
*   rDS(on) 300 ohm max (BETA from it at VTO: 1 / (2 x 300 x 1.5)), IDSS 2.5 mA (in 1.5..20), Crss 5.5 pF and Ciss 11 pF max at 10 V
*   reverse (CGS = CGD = 17.4 pF at 0 V with M 0.4, PB 0.6), IGSS 1 nA max at 20 V (the card's IS: picoamps)
.model J177 PJF(VTO=-1.5 BETA=1.111m LAMBDA=0.01 IS=1e-14 CGS=17.4p CGD=17.4p M=0.4 PB=0.6)
* BZX79C12 / BZX79C18: onsemi BZX79C2V4/D rev. 5, Dec 2023: VZ 11.4..12.7 / 16.8..19.1 V at 5 mA (BV the midpoint), ZZ 25 / 45 ohm max
*   at 5 mA (RS = ZZ less the junction's own 7.8 ohm), 65 / 47 pF at 0 V; NBV 1.5 a generic avalanche knee (0.33 V lower at 1 uA);
*   TBV1 the sheet's temperature coefficient, mid-range (+6..+10 and +12.9..+16 mV/C)
.model BZX79C12 D(IS=1e-14 N=1 BV=12.05 IBV=5m NBV=1.5 TBV1=-6.6e-4 RS=17 CJO=65p M=0.33)
.model BZX79C18 D(IS=1e-14 N=1 BV=17.95 IBV=5m NBV=1.5 TBV1=-8.1e-4 RS=37 CJO=47p M=0.33)
* 2N5551 / MMBT5551 (until 2026-12-23 every NPN in the protection; now the optocouplers' transistors only): the Fairchild
*   (now onsemi) card as its data sheet prints it ("Spice Model", 2N5551 / MMBT5551 NPN General Purpose Amplifier); onsemi MMBT5551/D
*   rev. 3 (Sept 2021): VCEO 160 V, VCBO 180 V, hFE 80 min at 1 and 10 mA (250 max at 10 mA), 30 min at 50 mA
.model Q2N5551 NPN(Is=2.511f Xti=3 Eg=1.11 Vaf=100 Bf=242.6 Ne=1.249 Ise=2.511f Ikf=.3458 Xtb=1.5 Br=3.197 Nc=2 Isc=0 Ikr=0 Rc=1
+ Cjc=4.883p Mjc=.3047 Vjc=.75 Fc=.5 Cje=18.79p Mje=.3416 Vje=.75 Tr=1.202n Tf=560p Itf=50m Vtf=5 Xtf=8 Rb=10)
* (2026-12-23) BC846B / BC856B, the protection's small-signal transistors (the 2N5551 card above stays for the optocouplers' transistors only):
*   onsemi BC846ALT1/D rev. 21 (September 2026) and BC856ALT1/D rev. 18 (November 2026): VCEO 65 V, VCBO 80 V, VEBO 6 / 5 V, 100 mA; hFE
*   150 typ at 10 uA, 200 min / 290 typ / 450 max (PNP 220 / 290 / 475) at 2 mA; VBE(on) 0.58..0.70 V, 0.66 typ (PNP 0.60..0.75) at
*   2 mA; Cob 4.5 pF max at 10 V; fT 100 MHz min; ICBO 15 nA max at 25 C (leak.py). The sheets print no card: a Gummel-Poon card on
*   those points (BF and ISE at NE 1.5 give 150 at 10 uA and 290 at 2 mA; IS from VBE at 2 mA; CJC the Cob maximum; TF from fT's minimum)
.model BC846B NPN(Is=16.4f Xti=3 Eg=1.11 Xtb=1.5 Vaf=100 Bf=350 Ne=1.5 Ise=54f Ikf=0.1 Br=4 Rb=10 Rc=1 Cjc=11.4p Mjc=0.35 Vjc=0.75 Cje=12p Mje=0.35 Vje=0.75 Tf=1.6n)
.model BC856B PNP(Is=16.4f Xti=3 Eg=1.11 Xtb=1.5 Vaf=100 Bf=350 Ne=1.5 Ise=54f Ikf=0.1 Br=4 Rb=10 Rc=1 Cjc=11.4p Mjc=0.35 Vjc=0.75 Cje=12p Mje=0.35 Vje=0.75 Tf=1.6n)
* (2026-12-23) the AC sense's two rectifiers, 1N4007 (onsemi 1N4001/D rev. 18: VRRM 1000 V, IFSM 30 A, 0.93 V typ at 1 A): they see the whole
*   secondary, 80.6 V at 132 V mains, over the 1N4148's 75 V, and charge CAC (4.7 uF) through the winding alone at switch-on
.model D1N4007 D(Is=7.03n N=1.81 Rs=34m Eg=1.11 Xti=3 Bv=1000 Ibv=5u Cjo=15p M=0.33 Tt=4.3u)
* (2026-12-23) the four optocouplers are Vishay VO617A-3 (doc. 83430 rev. 2.8, 22-Jan-2025: DIP-4, pin for pin the TCET1100, whose sheet of 14-Apr-2026 is stamped "Not for New
*   Designs"): CTR 100-200 % at 5 mA and 5 V, VCEO 80 V, ICEO 100 nA max, VCEsat 0.4 V max. The models keep a transfer of 0.5: half the least, for heat and age
* (softsw, B3) its LED, first fitted to the TCET1100's sheet, VF 1.25 V typ / 1.6 V max at IF 50 mA (the VO617A's: 1.35 typ, 1.0 to 1.65 at 60 mA); the card
*   gives 1.28 V at 50 mA, 1.17 V at the 7.6 mA it carries here (a generic IR LED's N 1.4)
.model TCETLED D(IS=1e-16 N=1.4 RS=1)
* (2026-12-23, R073: part_check.py) its phototransistor: a constant gain of 242.6, so the base source CTR / 242.6 x IF gives the transfer ratio it names (50 % at 5 mA,
*   VCE 5 V). Until then the 2N5551 card, whose gain has fallen to 117 at the 10 uA the source gives: 24 %, half the sheet's least. Its capacitances are that card's (the sheet gives none; its 6 to 28 us switching is small beside every time it sits in)
.model TCETQ NPN(Is=2.511f Xti=3 Eg=1.11 Vaf=100 Bf=242.6 Xtb=1.5 Br=3.197 Rc=1 Cjc=4.883p Mjc=.3047 Vjc=.75 Cje=18.79p Mje=.3416 Vje=.75 Tf=560p Tr=1.202n)
* (combo-ss, the referenced DC detector) sheet-fitted models for the two ICs: the repo carries no vendor cards. TI's cards (LM4040-N
*   SNOM541, 2013; LM393B / LM2903B model v1.0, 9/30/2021, TI SLCJ016) were run beside these on the detector's own testbench as the cross-check (DESIGN "The referenced DC
*   detector").
* LM4040X25: LM4040-2.5 shunt reference, TI SNOS633N (rev. August 2025) table 5.8. VR at 100 uA = vr (2.500 V; grade B +/-5 mV at 25 C,
*   +/-21 mV over -40..85 C: the corners move vr); above it the slope is zr (ZR 0.3 ohm typ, 0.8 max at 1 mA; dVR 1..15 mA 2.5 mV typ,
*   8 mV max over temperature, 0.57 ohm: the corners' zr); the knee is a 50 uV softplus (written max(x,0) + ln(1 + exp(-|x|)), which cannot overflow). Its own bias, 45 uA (IRMIN typ, 25 C), once
*   there are 1.5 V across it; forward biased it is a diode (the part's substrate, not specified: never forward biased here).
.subckt LM4040X25 k a params: vr=2.5 zr=0.3
Bq k a I=45u*0.5*(1+tanh((V(k,a)-1.5)/0.2))
Br k a I={50u/zr}*(max((V(k,a)-{vr}+45u*{zr})/50u,0)+ln(1+exp(-abs((V(k,a)-{vr}+45u*{zr})/50u))))
Df a k DLM4040F
.model DLM4040F D(IS=1e-14 N=1)
.ends
* LM393BX: one half of an LM393B, TI SLCS005AH (rev. April 2025) 5.5 / 5.7. Output open collector to V-: it sinks when inp < inn - vos
*   (vos: VIO +/-2.5 mV at 25 C, +/-4 mV over -40..85 C), iol tanh(Vout - V- / vk): IOL 21 mA typ at VOL 1.5 V and VOL 110 mV typ at
*   4 mA give iol 21 mA, vk 0.57 V. The decision's width 0.2 mV (AVD 200 V/mV typ: 75 uV for 15 V), then a 0.3 us lag (tresponse 300 ns
*   TTL step, 1 us at 5 mV overdrive). Input bias 3.5 nA typ out of each input (IB -3.5 nA; -50 nA max over temperature). The sheet
*   specifies the part for VS 2..36 V and inputs from (V-) - 0.1 V to (V+) - 2 V (over temperature; one input in range is enough); outside
*   that its output is not specified: und=0 takes it as off there, und=1 as sinking (both are run). Iq 275 uA per half (550 uA typ for two).
.subckt LM393BX inp inn vcc vee out params: vos=0 iol=21m vk=0.57 und=0
IB1 vcc inp DC 3.5n
IB2 vcc inn DC 3.5n
Bq vcc vee I=275u*pwl(max(V(vcc,vee),0), 0,0, 1.5,0, 2,0.56, 2.4,0.835, 3,0.853, 6,0.879, 10,0.897, 20,0.945, 30,1, 36,1.029, 60,1.1)   ; SLCS005AH's supply-current figure over the table's level
Bd d 0 V=0.5*(1+tanh((V(vcc,vee)-2)/0.05))*((1-(1-0.25*(1+tanh((V(vcc)-2-V(inp))/0.05))*(1+tanh((V(inp)-V(vee)+0.1)/0.05)))*(1-0.25*(1+tanh((V(vcc)-2-V(inn))/0.05))*(1+tanh((V(inn)-V(vee)+0.1)/0.05))))*0.5*(1+tanh((V(inn)-V(inp)+{vos})/0.2m))+(1-0.25*(1+tanh((V(vcc)-2-V(inp))/0.05))*(1+tanh((V(inp)-V(vee)+0.1)/0.05)))*(1-0.25*(1+tanh((V(vcc)-2-V(inn))/0.05))*(1+tanh((V(inn)-V(vee)+0.1)/0.05)))*{und})
Rd d dl 1k
Cd dl 0 0.3n
Bo out vee I={iol}*V(dl)*tanh(max(V(out,vee),0)/{vk})
.ends
"""
SWITCH_MODELS = PROTECT_MODELS   # the reference's fast start needs J177 and BZX79C12


def protection():
    """(power05) the speaker protection and the power-up sequence, plain parts (DESIGN.md "Power-up, mains loss and speaker DC"):
    - AC sense: two 1N4007 from the secondary's ends (sta / stb) into 4.7 uF || 10k (47 ms): Q_B (BC846B, base 562k / 56.2k, and 2.7M
      from Q_A's collector: the hysteresis) conducts while
      the mains is there and holds Q_A's base (470k from the + reservoir: 62 uA, so Q_B stays saturated at the AC sense's ripple
      trough, 23 uA of base current, 70x what the BC846B's minimum gain (200) needs) low
    - the timing node prt: 100k from the hold-up rph into 22 uF (2.2 s); Q_A (BC846B, through RDMP, 6.98k) empties it when the mains goes,
      the DC detector (QDT1, through Q_B) when the output carries DC
    - three thresholds on it, in order: the reference's fast start lets go (the J177 at the LM3886's reference, rhythm.power(): its gate
      through 10M from prt), B3, the mute, may let go (combo-ss, the loop-closed mute: Q_A's dump and, until prt is back over about 15 V, the empty node light, through DP2, the
      VO617A-3 that pulls the PN4393s' gates, rhythm.py's JB3A / JB3B, to ground; the LM3886's own pin-8 mute is RMUTE 18k alone, released
      at |V-| 11.6 V at the latest, SNAS091C), and the speaker switch closes (BZX79C18 into a BC846B Darlington, 10k / 68k base network, 47k on
      the output stage's base, sinking the VOM1271's LED, 2.0k from the + reservoir; the switch itself is spk_switch.py's, in speaker())
    - (softsw; combo-ss) the switch opens only through the mute: the veto QMV (BC846B, base 220k / 100k from the VO617A-3 LED's
      anode prb3a) shorts the Darlington's base whenever B3 is engaged, and the latch QH (BC856B, 1M through DH and 270k to its emitter, from the
      Darlington's collector, 330k into its base) holds the closed switch from prt below the BZX79C18's threshold, down to about 7 V,
      under the mute's (DESIGN.md "The soft switch and the order by construction")
    - (softsw, the mirror half) the mute never begins to release unless the switch has closed: the hold CHH, charged from the VOM1271
      LED's anode while the switch is commanded open, holds B3 (QB3 -> the VO617A-3 -> rhythm.py's JB3A /
      JB3B) on until it has run down, about 2.9 s after
      the switch is commanded closed; the switch closes at the BZX79C18's threshold with the amp muted (DESIGN.md "The mirror half")
    - (softsw, dropout recovery A) the dump latch QL / QLS: every mute is a dump of prt and every dump mutes, and once begun it completes, down to 6 to 9 V (lower while the mains stays away), so
      every interruption long enough to mute ends in the power-on sequence, once (DESIGN.md "Dropout recovery")
    - (combo-ss) the referenced DC detector: the LM3886's output through 150k into 75k || 10 uF film (k 1/3, 0.5 s), a window of two
      LM393B halves against +/-0.668 V from two LM4040-2.5 references (trip at +/-2.004 V at the output); its wired output through
      QDT1 takes Q_B's base (Q_A dumps prt, B3 engages, the switch opens, the sequence restarts) and through QDT2 lights the fast
      opening's VO617A-3 across the switch's soft gate (DESIGN.md "The referenced DC detector"; power_thump.py fault=)
    - every NPN here is a BC846B (65 V), every PNP a BC856B (-65 V) (2026-12-23, R146: MMBT5551 / MMBT5401 until then, whose 50 uA
      sheet leakage at 100 C turned stages on at 70 C): none sees more than
      the + reservoir
    The models: blocks.MODELS (the 1N4148 vendor card), PROTECT_MODELS (J177, the BZX79s, the BC846B / BC856B, the 2N5551 of the optocouplers, the VO617A-3's
    LED, and the sheet-fitted LM4040X25 / LM393BX), spk_switch.models()."""
    t = """* (power05) AC sense: Q_B holds Q_A off while the mains is there. RQBF (2.7M, 6.9 uA, under RQB2's 10.7 uA, so it can never hold Q_B on alone) is the
*   hysteresis: it comes from Q_A's own collector (2026-12-27; from prt until then), so the first microamps Q_A draws take Q_B's base down at once and a trip
*   snaps, however slowly the mains fades
* (2026-12-25) RQB1, RQB2 and RQBF at 0.56 of the 1M / 100k / 4.7M until then: at 108 V and full load the base is fed 28 uA through those, and each of the three
*   transistors that take it (QLS, QDT1, QP1) may leak 0.34 uA at 70 C, 1.2 %; now 0.7 %
DAC1 sta pracn D1N4007
DAC2 stb pracn D1N4007
CAC pracn 0 4.7u
RAC pracn 0 10k
RQB1 pracn prqbb 562k
RQB2 prqbb 0 56.2k
RQBF prdm prqbb 2.7Meg
QB prqab prqbb 0 BC846B
RQA rp prqab 470k
QA prdm prqab 0 BC846B
RQAC prt prqac 470
RDMP prqac prdm 6.98k
* RDMP (2026-12-25) sets how fast prt falls: 165 ms with CTD, from 18 V to the latch's 7 V in 135 to 140 ms, hot or cold. Without it, with QL's junction across RQAC,
*   Q_A's own current gain did (5 mA cold, 20 mA hot): 14 ms at the hot corner, before the veto (DESIGN.md "The veto opens the switch in every corner")
* (softsw, recovery; 2026-12-27) THE MUTE AND THE DUMP ARE ONE THING. DP2 lights the mute from Q_A's collector, so every dump mutes the amp in the same
*   microsecond, whatever started it: the mains, the rail detector (QP1), the DC detector (QDT1). CDK starts a dump from the mute's own drive, so every mute, the
*   one of a dark LED too, is a dump. And the veto may open the switch only while a dump runs (RVIB). So each of them ends in one whole sequence: mute, opening,
*   closing, hold, un-mute. Until then the mute had three more ways in (the rail detector's QP2, the timing node's own level at 14.5 V through DZM / QMZ / QB3M, the hold)
*   and the veto was held off by the hold: a second loss at the hold's end met it half on, and the amp could stay muted for good (dropouts.py random=)
* the latch: QL (BC856B) reads Q_A's current on RQAC and, through RLC, turns on
*   QLS (BC846B), which takes Q_B's base current as the DC detector does, so Q_A keeps dumping whatever the mains or the detector
*   do: regenerative, it holds while Q_A carries more than about 0.9 mA (0.4 V on 470 ohm) and lets go once prt is down to 6 V (hot)
*   to 9 V (cold). RQAC must stay small: RTD alone feeds prt up to 0.4 mA, and a sense that this current could hold would never let go (7.5k here: muted for good).
*   Nothing locks it out while the amp plays (QLE / QLI did until 2026-12-27): a dip the amp rides through starts no dump, and there is no dump without the mute
DP2 prb3c prdm D1N4148
QL prlc prqac prt BC856B
RLC prlc prlsb 100k
RLS prlsb 0 100k
QLS prqbb prlsb 0 BC846B
* the timing node (2.2 s). (2026-12-26) It charges from the hold-up rph, not from the + reservoir: hard playing on a low mains pulls that one down
*   and took the node with it to the level where it mutes by itself, and as the mute took the load off, the node came up again and let the mute go after 0.2 s
RTD rph prt 100k
CTD prt 0 """ + f"{22 * CTD_K:g}u" + """
* the speaker switch's drive (power05 follow-up: the switch is spk_switch.py's MOSFET pair, speaker() below): BZX79C18 into a
*   Darlington (two BC846B, 65 V) that sinks the VOM1271's LED, 2.0k from the + reservoir (2026-12-16, on the AN-2225: 16.5 mA at the
*   35.2 V rest; 12.6 mA at 108 V mains under full load (28.75 V, RLED +5 %), 19.4 mA and 0.71 W at 132 V with no load (39.04 V,
*   RLED -5 %); 1.6k until then, which passed 20.6 mA at rest and 0.85 W at 132 V).
*   VRC senses the LED current. Until then a relay coil (G2RL-1-E, then G9EB-1-B) sat where the LED is
DZR przr prt BZX79C18
RZR przr prq1b 10k
RQ1B prq1b 0 68k
QR1 prc prq1b prq2b BC846B
QR2 prc prq2b 0 BC846B
RQ2B prq2b 0 47k
RLED rp prla 2.0k
VRC prla prlb DC 0
* RLDK (2026-12-25) carries what QR1, QR2 and DH leak while the LED is meant to be dark: 1.3 uA at 70 C at their sheets' maximum. Through the LED it held the
*   VOM1271's fast turn-off off (Vishay gives no limit for it; the model lets go under 1 uA), and a hot amp's switch opened 0.9 s late. Here it makes 0.06 V, of the 0.9 V the LED needs
RLDK prlb prc 47k
* (softsw; combo-ss, the loop-closed mute) the switch opens only through the mute, by construction: the veto QMV (BC846B)
*   shorts the Darlington's base whenever B3, the mute, is engaged. It reads the mute's own drive, the VO617A-3 LED's anode prb3a
*   (the 18 V supply less QB3D's saturation while the LED is lit, 0 V through the LED and RB3L when it is not), and waits about 46 ms
*   (2026-12-26, RVD 267k; 52 ms with 301k from 2026-12-25; 18 ms from 2026-12-23, R150): the mute lands in about 3 ms, but the LM3886's output still carries its own recovery, up to 1.1 V, under 30 mV
*   from 65 ms on, and an opening inside it cuts it. CVD charges through RVD toward prb3a; QVD (BC856B), its base on half of the 18 V supply (RVA / RVB),
*   conducts once CVD is a diode and a VBE above that half and turns QMV on (35 uA; RMV2 100k holds QMV's base down otherwise). Half of the same
*   supply cancels the supply, and the two junctions are 12 % of the threshold, so the delay holds to about +/-10 % over parts and 0-70 C (a VBE
*   alone as the threshold gave 9 to 21 ms). DVD (1N4148) in series with QVD's emitter, and RVE across its junction: as the LED lights, the
*   divider is at 9 V and CVD still at 0, which would put 9 V across a base-emitter junction rated 5 (ratings.py found it)
*   (2026-12-25) RVA goes to the 18 V supply, not to prb3a. From prb3a the reference fell at once when the mute let go, with CVD still at 10 V: QVD turned on hard and darkened
*   the switch's LED for a moment. After a long mute that is harmless; after a loss too short to empty prt's 22 uF, prt is still under 19.4 V, the latch QH does not come back from it,
*   and the switch opened during the un-mute. Against a reference that stands QVD can only turn off then (dropouts.py plants the old wiring as a fault)
*   The latch QH below lets go by itself at prt 7 V, 94 ms after the trip at the earliest: the veto comes first, but for a quiet loss inside the hold (QVI below): then the hold's end lets the veto act
*   A stuck output does not wait: QF's coupler opens the switch by itself
RVD prb3a prvd """ + f"{267e3 * VETO_K[0]:.6g}" + """
CVD prvd 0 0.22u
RVA dd prvr 100k
RVB prvr 0 """ + f"{100e3 * VETO_K[1]:.6g}" + """
DVD prvd prve D1N4148
RVE prve prvr 1Meg
QVD prmvb prvr prve BC856B
RMV2 prmvb 0 100k
QMV prq1b prmvb 0 BC846B
*   the latch QH (BC856B): once the switch has closed (the Darlington's collector prc low), QH feeds its base from prt through 330k
*   past the BZX79C18, so the switch stays closed as prt falls until the veto opens it. Without the veto it lets go only when prt is
*   under about 7 V (330k into the Darlington's 18 uA; power_thump.py with QMV removed), and the mute is at -60 dB from prt 14 V: every
*   opening, the veto's and the latch's, is with the amp muted (the latch's 20 ms behind the mute, prt's dump from 14 to 7 V).
*   RHE 270k: QH's base is never open (its and DH's leakage at 70 C, 0.12 V on it), and light enough that the latch still holds at 7 V.
*   DH keeps the open switch's prc (the + reservoir) off QH's base-emitter junction (VEBO -5 V)
QH prhc prhb prt BC856B
DH prhb prhd D1N4148
RHB prhd prc 1Meg
RHE prt prhb 270k
RHC prhc prq1b 330k
* (softsw, the mirror half) the mute never begins to release unless the switch has closed. The hold CHH (4.7 uF film; 6.8 uF with two readers until 2026-12-27) charges
*   through RHH1 and DHH from the VOM1271 LED's anode prla, which sits at the + reservoir while the switch is commanded open and at
*   about 2 V while the LED carries its 17 mA (so nothing is drawn through the LED itself: the VOM1271's turn-off circuit needs it
*   at zero), and runs down through RHH2 and QB3's divider (tau 2.4 s) once the switch is commanded closed:
*   QB3 (1M / 64.9k, about 9.9 V) keeps the pair's input held at ground (B3): through QB3D (BC856B) it lights a VO617A-3 (2.2k from
*     the 18 V supply, 7.6 mA), whose phototransistor pulls the two PN4393s' gates (rhythm.py: JB3A at d3b, JB3B at mw) to ground;
*     let go, the gates fall to -15 V through 1M with 220 nF (0.22 s): that is the un-mute (combo-ss: B3 is the mute)
*   (combo05: the common-mode reference has no fast start, so softsw's QFS stage is gone.) The closed LED's 2 V leaves the node
*   under it. The hold runs down for at least twice the switch's slowest closing
*   (spk_switch_check.py check 7); every opening brings it back (tau 20 ms
*   through RLED and RHH1, long before prt has come back up). (2026-12-25) RHH1 was 100k: an LED that lost its light for 10 to 30 ms while its
*   driver stayed on (a bad joint) had a mute only as long as the dark, and the switch closed unmuted. Now the hold fills while the light fades, and the mute outlasts the switch
RHH1 prla prha 2.2k
DHH prha prh D1N4148
CHH prh 0 4.7u
RHH2 prh 0 1Meg
RB3B prh prb3b 1Meg
RB3E prb3b 0 64.9k
* (2026-12-25) a dark LED is a muted amp, whatever darkened it: RB3H turns QB3 on from the VOM1271 LED's anode as soon as that leaves the lit LED's 1.3 V (from 11 V on the + reservoir up).
* and a dark LED always becomes a whole opening: the mute it brings starts, through CDK and RDK, the dump of prt through QLS, and the dump latch QL carries it on. CDK listens
*   to the mute's drive prb3a, which rises in microseconds whatever lit it (2026-12-27; to the LED's anode until then: a light that faded over 100 ms or more gave it no edge, and the amp came
*   back after 3 to 4 s of mute without a sequence). The switch itself moves from 9.6 ms on. DDK keeps the falling edge, as the mute lets go, off QLS's base (VEBO)
RB3H prla prb3b 1Meg
CDK prb3a prdk 10n
RDK prdk prlsb 47k
DDK 0 prdk D1N4148
QB3 prb3c prb3b 0 BC846B
RB3P dd prb3p 100k
RB3Q prb3p prb3c 220k
QB3D prb3a prb3p dd BC856B
* the VO617A-3: its LED (DB3, model TCETLED) and its phototransistor QB3P, collector at ground, emitter on
*   the PN4393s' gates, its base fed CTR / hFE x IF (CTR 100-200 % at 5 mA, VCE 5 V: half the minimum here, 0.5; the TCETQ card's hFE 242.6
*   for the transistor), so it saturates as a transistor does (until combo-ss a behavioural source with a hard min / max at the gates'
*   0 V; replacing it did not cure the solver's stop inside JB3A / JB3B at 2.89 s under reltol 1e-3 alone: open); RB3PE the dark
*   base's path. At 0.5 it takes 3.8 mA against RB3G's 15 uA
VB3L prb3a prb3l DC 0
DB3 prb3l prb3k TCETLED
RB3L prb3k 0 2.2k
BB3 0 pb3 I=0.5/242.6*max(I(VB3L),0)
QB3P 0 pb3 gb3e TCETQ
RB3PE pb3 gb3e 10Meg
* (combo-ss, accepted 2026-12-15) RB3S from the phototransistor's emitter to the PN4393s' gates: B3 engages over RB3S x CB3G instead of at
*   once, so the engage itself puts no step on d3b / mw. (2026-12-23) 6.81k (1.5 ms) with RB3G on this side
*   of it, so the gates rest at 0 V instead of 0.1 V below it, RB3X 3.3M behind it, and PN4393s for the J113s. The two ends that set it: the most
*   capacitance (mute-fast) gives the idle click (13 mV at the speaker with J113s, 13.7k and RB3X 1M); the least VGS(off) (mute-slow) lets a loud
*   note play on until the gates are at 0 V (with J113s 12 ms after the trip at 10k, 32 ms at 30.1k), and the rails were under 11 V before the
*   switch had opened. The 4393 has 60 % of the J113's gate-drain capacitance and 5 mA of IDSS at least, so both ends hold at 6.81k
*   Both sit with CB3G at the shunts (rhythm.py)
* (2026-12-27) QVI holds the veto QMV off whenever no dump runs: its base hangs on Q_A's collector (1M / 220k), at prt while the amp plays, waits or holds, at ground while the
*   dump runs. So the veto acts only inside a dump, and the switch closes on a timing node that has come back up with the amp still muted. The dump lasts at least 0.1 s, the
*   veto opens the switch 52 to 56 ms after the trip. (From the hold prh until then, with QP3 to end it at a rail trip)
RVIB prdm prvib 1Meg
RVIE prvib 0 220k
QVI prmvb prvib 0 BC846B
* (combo-ss, the loop-closed mute) the mute is B3, at the pair's input, and the LM3886 is never muted for sequencing: B3 engages
*   with every dump (DP2, on QB3D's base beside QB3), stays while prt comes back up to about 15 V (DP2 again), while the LED is dark (RB3H) and while the hold lasts (QB3).
*   The loop stays closed through the mute and the LM3886 stays live: its output holds its own
*   offset only (corners lm-os+ / lm-os-).
*   RMUTE 18k (33k, then 22k until 2026-12-23) from pin 8 to the - reservoir: SNAS091C (Application Information, eq. 1: RM <= (|VEE| - 2.6 V) / I8, I8 >= 0.5 mA)
*   puts the LM3886's own mute release at |V-| = 11.6 V at the latest, under the 13.3 V at which the rail-level mute has landed: the LM3886 keeps one job, muted at supply rise and collapse
*   while the pair's +/-15 V regulators (2 V dropout) cannot hold, with the switch open across both; about 1.8 mA out of pin 8 at rest
RMUTE m8p rn 18k
* (combo-ss) the referenced DC detector on the LM3886's output (before the switch), DESIGN.md "The referenced DC detector": RDC1 150k
*   into RDC2 75k || CDDC 10 uF film (k = 1/3, 50k, 0.5 s); a window of two LM393B halves (one package, open collectors wired on prdt,
*   22k / 1 nF to ground) against +/-0.668 V from two LM4040-2.5 shunt references (+ from vcc15, - to vee15, each through 1.5k, 8.3 mA),
*   each divided 27.4k / 10k (0.1 %), the taps on 100 nF; out past +/-2.004 V pulls prdt to vee15, and QDT1 / QDT2 (BC846B, common
*   base, 22k emitters) take Q_B's base (Q_A dumps prt, as on a mains loss) and QF's (the fault-only fast opening)
RDC1 out prdc 150k
RDC2 prdc 0 75k
CDDC prdc 0 10u
RDRP vcc15 prrfp 1.5k
XDRP prrfp 0 LM4040X25
RDRN prrfn vee15 1.5k
XDRN 0 prrfn LM4040X25
RDP1 prrfp prthp 27.4k
RDP2 prthp 0 10k
RDN1 prrfn prthn 27.4k
RDN2 prthn 0 10k
CDTP prthp 0 100n
CDTN prthn 0 100n
XDWA prthp prdc vcc15 vee15 prdt LM393BX
XDWB prdc prthn vcc15 vee15 prdt LM393BX
RDTL prdt 0 22k
CDTL prdt 0 1n
RDQ1 prdt prt1e 22k
QDT1 prqbb 0 prt1e BC846B
RDQ2 prdt prt2e 22k
QDT2 prfc 0 prt2e BC846B
* the fault-only fast opening: QDT2 sinks RFC2 47k from QF's base (BC856B, RFC1 100k base-emitter), which lights the VO617A-3
*   across the switch's soft gate (spk_switch.subckt fast=True) through RFL 2.7k from the + reservoir (about 10 mA): on a DC fault the
*   gates are emptied in about 3 ms, bypassing the soft opening; ordinary sequencing (the veto, the latch) keeps the soft opening
RFC1 rp prfb 100k
RFC2 prfb prfc 47k
QF prfq prfb rp BC856B
RFL prfq prfl 2.7k
"""
    if HOLDUP and P1:   # (2026-12-16) P1, the rail-level mute (p1_block.py), into Q_B's base as the DC detector's QDT1, and pin 8's line
        c = p1_block.corner(P1_CORNER) if P1_CORNER else (p1_block.VREF, 0.0, 0.0)
        t += p1_block.MODELS + p1_block.netlist(P1_PARAMS, mute=None, vref=c[0], vos=c[1], rt=c[2])
    return t
