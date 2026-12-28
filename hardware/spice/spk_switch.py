"""(power05) The speaker switch: a reusable block for any of the amps (UH-20, Hanwell, Rickhouse, Rindu). It replaces the speaker relay
and is built from plain parts:
  - two N-channel MOSFETs, common source, in the hot lead (softsw: Texas Instruments CSD19536KCS, 100 V, TO-220; the IRLB4030PbF until
    then: see below);
  - a photovoltaic MOSFET driver floating their gates (Vishay VOM1271, integrated fast turn-off). Its LED is driven by the amp's
    existing protection (power-up delay, mains loss, DC detector) in place of a relay coil;
  - (softsw) a soft gate: RGX (30k) from the driver's + output to the gates and CGX (0.47 uF film; 0.68 uF until 2026-12-23) gate to
    source. The gates fall from VGS 4.5 to 1.0 V in about 21 ms (tau 14 ms) instead of 0.1 ms (the channel itself lets go over 2-5 ms), so the switch lets go of the speaker's standing current gently (the band-passed
    step at the speaker 1.5-1.65 x the standing DC on opening, against 7.2-8.0 x abrupt; 0.2-0.6 x on closing, against 0.9 x);
  - a bidirectional TVS across the switch for the inductive break (Vishay SMCJ..CA, chosen by rail).
Place it after the Zobel and output coil, outside the power amp's current-sense and global-feedback take-off. The loop must stay
closed with the switch open.

Why the CSD19536KCS (softsw). With the soft gate a stuck output (a failed power amp) is broken in the linear region: at a 32.5 V fault
the pair carries about 62 W at 29 V / 2.1 A for about 2 ms, up to 42 V / 1.7 A as the speaker's own EMF adds. The IRLB4030's SOA
(its Fig. 8) gives about 3 A there at Tc 25 C at best: no margin once derated. The linear-rated parts
(Littelfuse L2, Infineon OptiMOS Linear FET 2) need 7-10 V of gate; the VOM1271 gives 5.25 V at its worst corner. The CSD19536KCS is
a large-die trench part whose SOA TI builds on measured thermal-runaway points (TI SSZTCR5): at 26.7 V its Fig. 4-10 gives 30 A for
1 ms, 10.8 A for 10 ms, 5.5 A DC at Tc 25 C, and its RDS(on) is specified at VGS 6 V. Every point of the worst fault holds against the
SOA derated to Tc 80 C (TI SLUAAO2 eq. 1) with a margin of 3.1 or more (spk_switch_check.py check 6).

This file is self-contained (no imports from the amp it sits in), so another amp copies it unchanged:
  models(corner)            the parts' SPICE text (the VOM1271 subcircuit, the CSD19536KCS card, the TVS)
  subckt(rail, corner, ..)  ".SUBCKT SPKSW la lk a b": la / lk the driver's LED (anode / cathode), a the amp side, b the speaker side
  tvs_for(rail)             the SMCJ..CA whose standoff covers the rail (the reservoir at +10 % mains, no load)
  rds_table(..), vds_table(..), soa_i(..), parts(rail)   the datasheet checks and the BOM lines
  hardware/verify/spk_switch_check.py                    the verifier (Vds, Rds over temperature, distortion, the stuck fault and its
                                                         SOA, switching and the soft steps)

WHAT THE BLOCK ASSUMES OF ITS HOST AMP (the R3, 2026-12-16; for Hanwell and Rickhouse, who copy this file). Every figure in
this file and in hardware/verify/spk_switch_check.py (sections 1-7) rests on these; an amp that differs in any one re-runs the
sections named, with its own parts:
  1. Rails. The reservoir at +10 % mains with no load (rail=V) sets the TVS (tvs_for) and the stuck-output break (sections 1, 4, 6).
     UH-20 39.04 V, Hanwell 38 V, Rickhouse 30 V all pass at 0.68 uF, and UH-20 at 0.47 (DESIGN.md "The soft gate's CGX"; a smaller CGX
     only adds SOA margin); the margin falls as the rail rises, so a rail above 39.04 V re-runs section 6 with CGX at 0.517 uF (cgx tolerance end) and the VGS(th) corners.
  2. The speaker. Sections 3, 4 and 6 use the UH-20's 8 ohm driver (re=6.4, le=0.6e-3, motional=53,19.9e-3,176e-6). The speaker's own
     EMF adds to the rail in the break, so each amp re-runs them with the lightest speaker it is sold for.
  3. The LED drive. The VOM1271 LED at 12.6-19.4 mA (the host's resistor from its + reservoir, -10 % full load to +10 % rest) and a
     70 C worst ambient at the driver (iled=, tamb=): VOC and ISC, so the closing and the opening, follow them (VOC_TYP, Fig. 3 / 4).
     Another drive current or a hotter driver re-runs sections 5-7 at its own iled / tamb.
  4. The opening time the host may count on: VGS under 1 V 31.6 ms after the LED goes out, 34.8 ms at CGX + 10 % (0.47 uF). A host whose rail-level mute (p1_block.py) is placed on this time re-runs holdup_check.py section 1 with its
     own LED current, and re-places P1's thresholds (p1_block.design) from its own supply: its reservoirs, hold-ups and loads, and its
     false-trip rows on its own loudest playing.
  5. Order. The host opens the switch only through its mute and closes it with the amp muted (section 7's mirror: the mute never
     begins to release before the switch has closed); its loop stays closed with the switch open (feedback taken ahead of the block).
     The soft steps (section 6: opening < 2 x, closing < 1 x the standing DC) are ratios: the band-passed bar is met only if the host's
     standing DC at the speaker is small enough (UH-20: the pair's servo; a host re-reads its own standing DC against its own bar).
  6. Placement. After the Zobel and output coil, outside the power amp's sense and feedback take-off; line / REC taps ahead of it; the
     TVS across a-b; CGX a film part (an X7R's value falls at 8-11 V of gate bias).
  7. The whole-amp rows that include an opening (power-off while playing, mains dips, the DC fault, plugging in under signal) are the
     host's own runs (its power_thump), at CGX 0.47 uF and at its +/-10 % (the named corners cgx-10 / cgx+10 on the UH-20's tree).

Sources (the makers' own data sheets; each number below names its table or figure):
  VOM1271: Vishay doc. 83469 rev. 1.9 (08-Aug-2023): Electrical Characteristics (VOC 7.8 V min / 8.4 typ at IF 10 mA, 8.1 / 8.7 /
    8.9 typ at 5 / 20 / 30 mA; ISC 6.0 uA min / 15 typ at 10 mA; VF 1.2-1.6 V at 10 mA; IF max 50 mA), Switching (ton 53 / toff 65 us
    typ, 200 pF, IF 20 mA), Fig. 3 (ISC vs Tamb), Fig. 4 (VOC vs Tamb: about -36 mV/C), Fig. 9 (the bidirectional MOSFET driver
    application, this circuit). SPICE: Vishay's VOM1271.lib (spicemodelvom1271.zip, 23.10.2024), ported to ngspice below.
  CSD19536KCS: Texas Instruments SLPS485C (January 2014, revised May 2024): BVDSS 100 V min; RDS(on) 2.5 / 3.2 mOhm typ / max at VGS
    6 V and 2.3 / 2.7 at 10 V (ID 100 A, 25 C); VGS(th) 2.1 / 2.5 / 3.2 V at 250 uA; VGS +/-20 V; TJ -55..175 C; RthJC 0.4, RthJA 62 C/W;
    Ciss / Coss / Crss 9250 / 1820 / 47 pF at 50 V; Fig. 4-3 (transfer), Fig. 4-5 (capacitances), Fig. 4-6 (VGS(th) vs Tc), Fig. 4-7
    (RDS(on) vs VGS), Fig. 4-8 (normalized RDS(on) vs Tc), Fig. 4-9 (body diode), Fig. 4-10 (SOA, Tc 25 C, single pulse). TI SLUAAO2
    (March 2023), section 5, eq. 1: the SOA current derated linearly to Tc, I(Tc) = I(25) (TJmax - Tc) / (TJmax - 25). TI SSZTCR5
    (May 2015): TI's SOA lines are drawn from measured thermal-runaway failures, derated 30-40 %. No vendor card is used: the VDMOS
    card below is fitted to the figures (the fit's points: models()).
  IRLB4030PbF (the part until softsw): Infineon data sheet rev. 2.1 (2026-08-12): RDS(on) 4.5 mOhm max at VGS 4.5 V, VGS +/-16 V,
    Fig. 8 (SOA). Kept in the history only.
  SMCJ..CA: Vishay General Semiconductor doc. 88394 (rev. 09-Jan-2024), Electrical Characteristics (VBR min / max at IT 1 mA,
    VWM, ID 1 uA at VWM, IPPM, VC at IPPM, 10/1000 us), Fig. 1 (peak pulse power vs pulse width), Fig. 2 (derating vs TJ).
  The soft gate's CGX: a 0.47 uF film capacitor (polyester, 63 V): its value does not fall with the 8-11 V of gate bias as an X7R's would.

SPDX-License-Identifier: AGPL-3.0-or-later"""
import math

VDSS = 100.0                  # CSD19536KCS BVDSS min, 25 C (SLPS485C, Electrical Characteristics)
VGS_MAX = 20.0                # CSD19536KCS VGS absolute max (Absolute Maximum Ratings)
RDS_MAX_6V = 3.2e-3           # CSD19536KCS RDS(on) max at VGS 6 V, ID 100 A, TA 25 C (Electrical Characteristics)
VTH_MAX = 3.2                 # CSD19536KCS VGS(th) max at 250 uA, 25 C
VTH_MIN = 2.1                 # and min
TJ_MAX = 175.0
RTHJA = 62.0                  # CSD19536KCS junction to ambient, C/W (no heatsink; Thermal Information)
# CSD19536KCS Fig. 4-8, normalized RDS(on) vs Tc at VGS 6 V, ID 100 A (digitised from the data sheet's curve)
RDS_TJ = [(-55, 0.65), (-25, 0.775), (0, 0.885), (25, 1.00), (50, 1.14), (75, 1.29), (100, 1.46), (125, 1.635), (150, 1.84),
          (175, 2.06)]
# CSD19536KCS Fig. 4-6, VGS(th) typ vs Tc at 250 uA (digitised); the min / max parts are taken to move with it
VTH_TJ = [(-55, 2.95), (-25, 2.80), (0, 2.66), (25, 2.50), (50, 2.32), (75, 2.15), (100, 1.95), (125, 1.75), (150, 1.50), (175, 1.24)]
# the fitted card's RDS(on) at 5 A against the gate overdrive VGS - VGS(th) (ngspice, the card in models(); the data sheet gives
# RDS(on) max only at 6 and 10 V): used to carry the 6 V maximum down to the driver's lowest VOC at the part's highest threshold
RDS_OD = [(2.0, 3.16), (2.5, 2.78), (2.75, 2.68), (3.0, 2.62), (3.5, 2.51), (5.0, 2.39), (7.5, 2.30)]
# CSD19536KCS Fig. 4-10 (Tc 25 C, single pulse, RthJC max 0.4 C/W), digitised by colour from the data sheet's figure at 400 dpi and
# fitted in log-log over VDS 4-100 V: pulse width -> (b, a), log10 I = b + a log10 VDS (100 us / 1 ms / 10 ms / DC)
SOA = [(1e-4, 4.178, -1.428), (1e-3, 3.517, -1.430), (1e-2, 3.077, -1.432), (None, 2.781, -1.431)]
# (softsw) the soft gate. (2026-12-16, combo-ss) CGX 1 uF -> 0.68 uF: at the AN-2225's 39.04 V rail the stuck-output break at
# VGS(th) 2.1 V with the worst VOM1271 had an SOA margin of 2.0 (check 6, NO against >= 2: 51.4 V / 1.81 A over 5.18 ms). With 0.68 uF
# (+/-10 %, its film's tolerance) the least margin is 2.49 at 0.748 uF and the opening's band-passed step 1.59 x the standing DC at
# 0.612 uF (bar 2 x): spk_switch_check.py at 39.04 / 38 / 30 V (UH-20 / Hanwell / Rickhouse) in DESIGN.md "P1's hold-up"
# (2026-12-23) CGX 0.68 -> 0.47 uF: after a lasting mains loss at full power the switch has to be open before the power amp runs out of
# supply, and with 0.68 uF it had 1.09 x its opening from the rail-level mute's trip (P1's rule: 1.25 x)
RGX, CGX = 30e3, 0.47e-6
# VOM1271: typical VOC by IF at 25 C (Electrical Characteristics), the minimum's distance below typical (7.8 vs 8.4 at 10 mA), and
# the temperature slope of Fig. 4 (10 mA: 10.4 V at -40 C, 5.3 V at 100 C)
VOC_TYP = [(5e-3, 8.1), (10e-3, 8.4), (20e-3, 8.7), (30e-3, 8.9)]
VOC_MIN_BELOW_TYP = 0.6
VOC_TC = -0.036
ISC_MIN_OVER_TYP = 6.0 / 15.0  # ISC min 6.0 uA against 15 typ at IF 10 mA
# Vishay SMCJ..CA (doc. 88394): name, VWM, VBR min, VBR max (IT 1 mA), IPPM (A), VC max at IPPM (V). (2026-12-24, R161) SMBJ..CA, the
# same voltages in the 600 W size, until then: a chip failed to a rail into 4 ohm took it to 116 % of its rating at 70 C
TVS = [("SMCJ28CA", 28, 31.1, 34.4, 33.0, 45.4), ("SMCJ30CA", 30, 33.3, 36.8, 31.0, 48.4), ("SMCJ33CA", 33, 36.7, 40.6, 28.1, 53.3),
       ("SMCJ36CA", 36, 40.0, 44.2, 25.8, 58.1), ("SMCJ40CA", 40, 44.4, 49.1, 23.3, 64.5), ("SMCJ43CA", 43, 47.8, 52.8, 21.6, 69.4),
       ("SMCJ45CA", 45, 50.0, 55.3, 20.6, 72.7)]
# SMCJ Fig. 1: peak pulse power (W) vs pulse width (s), and Fig. 2's safe-operating line (fraction vs initial TJ)
TVS_PPPM = [(1e-7, 100e3), (1e-6, 36e3), (1e-5, 12e3), (1e-4, 4.3e3), (1e-3, 1.5e3), (1e-2, 0.55e3)]
TVS_DERATE = [(25, 1.0), (150, 0.0)]


def interp(tab, x, log=False):
    """linear interpolation in a [(x, y)] table (log=True: log-log), held at the ends"""
    if x <= tab[0][0]: return tab[0][1]
    if x >= tab[-1][0]: return tab[-1][1]
    for (x0, y0), (x1, y1) in zip(tab, tab[1:]):
        if x0 <= x <= x1:
            if log: return math.exp(math.log(y0) + (math.log(y1) - math.log(y0)) * (math.log(x) - math.log(x0)) / (math.log(x1) - math.log(x0)))
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def tvs_for(rail):
    """the smallest SMCJ..CA whose standoff (VWM, ID 1 uA max) is 10 % above the rail: an open switch then holds the whole DC fault
    with the TVS below its knee, with room for a mains surge. rail = the reservoir at +10 % mains with no load (the most the open
    switch can see)"""
    for t in TVS:
        if t[1] >= 1.1 * rail: return t
    raise ValueError(f"no SMCJ..CA in the table covers a {rail} V rail")


def voc(i_led, tamb, minimum=True):
    """the VOM1271's open-circuit output (the gate drive: the MOSFETs' gates draw only leakage, 100 nA max each) at an LED current
    and ambient: the typical table, less the minimum's 0.6 V, along Fig. 4's slope"""
    v = interp(VOC_TYP, i_led) + VOC_TC * (tamb - 25)
    return v - VOC_MIN_BELOW_TYP if minimum else v


def rds_max(vgs, tj):
    """one CSD19536KCS's data-sheet worst RDS(on) at a gate drive and junction temperature: the 6 V maximum (3.2 mOhm, 25 C) x Fig. 4-8
    at TJ x the fitted card's change from the 6 V overdrive at 25 C (6 - VGS(th) max) to this one (vgs - VGS(th) max at TJ, Fig. 4-6),
    never less than 1"""
    od = vgs - (VTH_MAX + interp(VTH_TJ, tj) - interp(VTH_TJ, 25))
    if od < RDS_OD[0][0]: return float("inf")
    return RDS_MAX_6V * interp(RDS_TJ, tj) * max(1.0, interp(RDS_OD, od) / interp(RDS_OD, 6.0 - VTH_MAX))


def rds_table(i_led, tambs=(-40, 0, 25, 50, 70, 85, 100), i_rms=5.1):
    """the switch's on-resistance, datasheet worst case: rds_max() at the driver's lowest VOC and TJ = Tamb + the dissipation's rise
    (i_rms through one FET, no heatsink). Rows: (Tamb, VGS min, VGS max, TJ, total ohm)"""
    rows = []
    for ta in tambs:
        vmin, vmax = voc(i_led, ta, True), voc(i_led, ta, False) + VOC_MIN_BELOW_TYP   # max: typical + the same spread
        r1 = rds_max(vmin, ta)
        for _ in range(4): r1 = rds_max(vmin, ta + i_rms ** 2 * r1 * RTHJA)
        rows.append((ta, vmin, vmax, ta + i_rms ** 2 * r1 * RTHJA, 2 * r1))
    return rows


def soa_i(vds, tp, tc=80.0):
    """the CSD19536KCS's SOA current at VDS for a single pulse tp (Fig. 4-10, log-log between its lines; from 10 ms the line moves to
    DC by 100 ms), derated to the case temperature tc (TI SLUAAO2 eq. 1)"""
    li = lambda k: SOA[k][1] + SOA[k][2] * math.log10(vds)
    if tp <= SOA[0][0]: lg = li(0)
    elif tp >= SOA[2][0]: lg = li(2) + (li(3) - li(2)) * min(math.log10(tp / SOA[2][0]), 1.0)
    else:
        k = 0 if tp < SOA[1][0] else 1
        lg = li(k) + (li(k + 1) - li(k)) * math.log10(tp / SOA[k][0]) / math.log10(SOA[k + 1][0] / SOA[k][0])
    return 10 ** lg * (TJ_MAX - tc) / (TJ_MAX - 25)


def vds_table(rails):
    """VDSS against twice each rail, and the TVS's clamp (VC max at IPPM) against VDSS. Rows: (rail, 2 x rail, VDSS, TVS, VC, margin)"""
    return [(r, 2 * r, VDSS, tvs_for(r)[0], tvs_for(r)[5], VDSS - tvs_for(r)[5]) for r in rails]


def models(corner="typ", i_led=17e-3, tamb_worst=70.0, vth=None):
    """SPICE text for the parts. corner "typ": Vishay's VOM1271 model (typical, 25 C), the CSD19536KCS card typical (VGS(th) 2.5 V),
    the TVS at its mid breakdown. corner "worst": the VOM1271 at its minimum and tamb_worst (ISC x 6/15 x Fig. 3's fall, VOC per
    voc()), the CSD19536KCS at RDS(on) max x Fig. 4-8 at tamb_worst + 10 C and VGS(th) max (3.2 V) moved along Fig. 4-6 to that
    temperature, the TVS at VBR max / VC max (the most voltage on the MOSFETs). vth: the MOSFETs' VGS(th) at 25 C instead (2.1 / 2.5 /
    3.2 V: the soft gate's corners), moved to the corner's temperature as above"""
    vt = 0.025852
    if corner == "typ":
        g1, pd_is = 0.0015, 8.377e-12
    else:
        isc_typ = 0.0015 * i_led                    # the model's own ISC (15 uA at 10 mA, as the table's typical)
        isc = isc_typ * ISC_MIN_OVER_TYP * (1 - 0.0045 * (tamb_worst - 25))   # Fig. 3: about -0.45 %/C at 10 mA
        g1 = 0.0015 * isc / isc_typ
        pd_is = isc / math.exp(voc(i_led, tamb_worst, True) / (22.5173 * vt))
    tj = 25.0 if corner == "typ" else tamb_worst + 10
    rfix = 2.18e-3 if corner == "typ" else RDS_MAX_6V * interp(RDS_TJ, tj) - 0.33e-3   # the card's channel adds 0.33 mOhm at 6 V
    vth25 = vth if vth is not None else (2.5 if corner == "typ" else VTH_MAX)
    vto = 3.7374 + (vth25 - 2.5) + (interp(VTH_TJ, tj) - interp(VTH_TJ, 25))
    return f"""* VOM1271 (Vishay's VOM1271.lib, 23.10.2024, ported to ngspice: the 13 series photodiodes (LTspice's n=13) as one diode with
*   N and RS x 13; nodes renamed; .backanno dropped; the LED's RS 1 uOhm -> 0.1 ohm: 1 uOhm stalls ngspice's timestep in a whole amp
*   (a 1e6 S conductance), and 0.1 ohm adds 1.7 mV to VF at 17 mA, inside the data sheet's 1.2-1.6 V.
*   The fast turn-off's sense switch W1: Ih 10 uA -> 9 uA (on above 19 uA, off below 1 uA). Vishay's It = Ih puts its off threshold
*   at exactly 0 A, so the fast turn-off engaged only if the LED current went negative: a real driver's off-state leakage (pA from an
*   off Darlington) held it on and the gates bled down over seconds (in the whole amp: VGS still 2.0 V 17 s after a -28 V fault had
*   dumped the timing node). At 1 uA the LED gives about 1.5 nA of photocurrent (ISC / IF, 15 uA / 10 mA): it is off.
*   That 1 uA is the family's assumption, not Vishay's figure. (2026-12-25) RLDK, 47k across the LED (supply.py), makes it irrelevant: what leaks into the dark
*   LED's pins at 70 C passes it by, and the switch opens at the same 0.1 ms with the threshold at 1 uA and at 0.1; every hot deck runs at 0.1 (power.py _leakage).
*   Checked against the data sheet (doc. 83469 rev. 1.9, p. 2, Switching Characteristics: toff 65 us typ, CL 200 pF, IF 20 mA, PW 2 ms;
*   p. 3, Fig. 5: toff about 60-70 us over IF 10-50 mA): with the LED ramped down over 2 ms and left at 0.1 uA (verifier check 5,
*   "slow off") the patched model takes VGS from the LED's 1 uA to 1.0 V in 65 us, typical and worst corners; the original never did
*   (4 ms observed); with the LED stepped to 0 V both take 85 us. In the whole amp (-28 V fault) 58 us from LED < 1 uA to VGS < 1 V.
*   The data sheet gives no turn-off discharge current: the turn-off switch is Vishay's own (S1, 1 ohm), unchanged. corner {corner}: G1 {g1:.6g} S/V, PD13 IS {pd_is:.6g})
.SUBCKT VOM1271 A K OP OM
D1 A N005 TS8510VA
Vsense N005 K 0
H1 N001 0 Vsense 1
R1 N002 N001 10k
C1 N002 0 160p
RDUMMY OM 0 1G
G1 OM OP N002 0 {g1:.6g}
D2 OP OM PD13
S1 OM OP N004 0 FastTurnOff
V1 N003 0 1
R2 N004 0 10
C3 N004 0 10u
W1 N003 N004 Vsense CSW_1
.model TS8510VA D(IS=59.194E-18 N=1.6363 RS=0.1 IKF=10.526E-3 CJO=1.0000E-12 M=.3333 VJ=.75 BV=100 IBV=100.00E-6 TT=5.0000E-9)
.model PD13 D(IS={pd_is:.6g} N=22.5173 RS=208 IKF=9)
.model FastTurnOff SW(Ron=100Meg Roff=1 VT=521mV VH=0)
.model CSW_1 CSW(Ron=1m Roff=100Meg It=10uA Ih=9uA)
.ENDS
* CSD19536KCS (TI SLPS485C, May 2024), fitted (the TI model is not used; ngspice VDMOS): Vto / Kp / ksubthres / Rd + Rs least-squares to
*   Fig. 4-3 (VDS 5 V, 25 C: 25.9 / 46.8 / 84.5 / 169 / 220 A at VGS 3.85 / 3.97 / 4.12 / 4.36 / 4.48 V against the curve's 20 / 60 /
*   100 / 160 / 200), VGS(th) 2.51 V at 250 uA (2.5 typ), RDS(on) 2.51 / 2.30 mOhm at VGS 6 / 10 V (2.5 / 2.3 typ), 2.78 at 5 V (Fig.
*   4-7: about 2.9); Crss / Coss 866 / 14000 pF at 0.1 V, 514 / 4690 at 8 V, 387 / 3745 at 13 V, 144 / 1937 at 50 V (Fig. 4-5: 1100 /
*   15000, 600 / 4500, 400 / 3800, 47 / 1820: the step at 14 V is not in a VDMOS card; above it Crss is high, which slows the
*   switching, and next to CGX's 1 uF it is nothing); body diode 0.42 / 0.66 / 0.73 / 0.88 V at 0.1 mA / 1 / 10 / 100 A (Fig. 4-9:
*   0.43 / 0.63 / 0.71 / 0.88); breakdown 105 V at 250 uA (100 V min); RG 1.4 ohm typ. corner {corner}: VGS(th) {vth25:.2f} V at 25 C,
*   fixed resistance {rfix * 1e3:.3f} mOhm, at TJ {tj:.0f} C (Vto {vto:.4f})
.model CSD19536 VDMOS(Vto={vto:.4f} Kp=1334.2 ksubthres=0.21079 Rd={rfix * 0.616:.6g} Rs={rfix * 0.384:.6g} Rg=1.4 lambda=0.001 Cgs=9.2n
+ Cgdmax=1.4n Cgdmin=0.04n A=0.1 Cjo=14n Vj=0.7 M=0.48 Is=1e-11 N=1 Rb=1.1m BV=105 IBV=250u)
"""


def tvs_model(t, corner="typ"):
    """one SMCJ..CA as two junctions back to back with a series resistance: VBR (at 1 mA) at its midpoint ("typ") or its maximum
    ("worst"), and VC at IPPM the table's maximum in both (the resistance takes the rest). Junction capacitance from Fig. 4 (about
    2 nF at 0 V for one junction of the 33-45 V types; two in series)"""
    name, vwm, vbr_min, vbr_max, ippm, vc = t
    vbr = vbr_max if corner == "worst" else (vbr_min + vbr_max) / 2
    vt, nf, isf = 0.025852, 1.5, 1e-12
    vf = lambda i: nf * vt * math.log(i / isf + 1)
    bv = vbr - vf(1e-3)                                   # at 1 mA: the forward junction's drop + BV
    r = (vc - bv - vt * math.log(ippm / 1e-3) - vf(ippm)) / ippm
    return (f".model D{name} D(IS={isf:g} N={nf} BV={bv:.4f} IBV=1m NBV=1 CJO=2n M=0.33)\n", f"{r:.4f}")


def subckt(rail, corner="typ", name="SPKSW", i_led=17e-3, tamb_worst=70.0, rgx=RGX, cgx=CGX, fast=False):
    """the switch as a subcircuit: SPKSW la lk a b. The two CSD19536KCS's sources meet at s and their gates at g; the VOM1271 floats
    on them (its + output through RGX to g, - on s; CGX from g to s: the soft gate), as Vishay's Fig. 9. The TVS sits across a-b.
    rgx=0: the gates straight on the driver (abrupt, as before softsw). Include models(corner) once in the netlist.
    fast=True (combo-ss, the fault-only fast opening): a fifth pin fa, the anode of a VO617A-3's LED (cathode to ground), whose
    phototransistor sits across CGX (collector g, emitter s) and empties the soft gate when the DC detector lights it
    (supply.protection()); its base fed CTR / hFE x IF (CTR 50 % min at 5 mA, Vishay doc 83503 rev 2.5; the 2N5551 card's hFE 242.6
    for the transistor), RFPE the dark base's path. Needs supply.PROTECT_MODELS (TCETLED, TCETQ)"""
    t = tvs_for(rail); tm, rt = tvs_model(t, corner)
    gate = f"XDRV la lk gd s VOM1271\nRGX gd g {rgx:g}\nCGX g s {cgx:g}\n" if rgx else "XDRV la lk g s VOM1271\n"
    fst = ("* the fast opening's VO617A-3: LED fa -> 0, phototransistor across CGX\nVFL fa fl 0\nDFL fl 0 TCETLED\n"
           "BFP s fpb I=0.5/242.6*max(I(VFL),0)\nQFP g fpb s TCETQ\nRFPE fpb s 10Meg\n") if fast else ""
    return f"""* {name}: the speaker switch (spk_switch.py): VOM1271 on the gates of two CSD19536KCS (common source){f', soft gate {rgx / 1e3:g}k / {cgx * 1e6:g} uF' if rgx else ''}, {t[0]} across it
.SUBCKT {name} la lk a b{' fa' if fast else ''}
{gate}{fst}MA a g s CSD19536
MB b g s CSD19536
DTA a t1 D{t[0]}
RTV t1 t2 {rt}
DTB b t2 D{t[0]}
{tm}.ENDS
"""


def parts(rail):
    """BOM lines: (qty, maker, part, description, role)"""
    t = tvs_for(rail)
    return [(1, "Vishay", "VOM1271T", "photovoltaic MOSFET driver with integrated fast turn-off, SOP-4, 3750 Vrms (doc. 83469 rev. 1.9)",
             "floats the switch's gates: VOC 7.8 V min at IF 10 mA (the LED replaces the relay coil in the protection's driver)"),
            (2, "Texas Instruments", "CSD19536KCS", "N-MOSFET 100 V, RDS(on) 3.2 mOhm max at VGS 6 V (2.7 at 10 V), VGS(th) 2.1-3.2 V, "
             "VGS +/-20 V, TO-220 (SLPS485C, May 2024)", "the speaker switch, back to back (common source) in the hot lead; under 0.15 W "
             "each at full power, no heatsink; Fig. 4-10's SOA covers the soft gate's linear-region break of a stuck output"),
            (1, "Yageo", "MFR-25FBF52-30K", "30k, 1%, 1/4 W", "RGX, the soft gate's resistor (the driver's + output to the gates)"),
            (1, "WIMA", "MKS2C034701A00KSSD", "0.47 uF, 63 V, 10 %, polyester film, 5 mm pitch (order code from WIMA's MKS2 coding, not "
             "individually checked)", "CGX, the soft gate's capacitor (gates to the common source); film, so its value holds at the 8-11 V "
             "of gate bias; 0.47 uF since 2026-12-23 (0.68 uF until then)"),
            (1, "Vishay", f"{t[0]}-M3/52", f"bidirectional TVS, VWM {t[1]} V, VBR {t[2]}-{t[3]} V, VC {t[5]} V at {t[4]} A, 600 W 10/1000 us, SMB "
             "(doc. 88392)", "across the switch: clamps the speaker's inductive kick when it opens under current")]
