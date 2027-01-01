"""bom_parts.py: the orderable parts behind rhythm.py's netlist, read by bom.py (which writes hardware/BOM.md).

PARTS        every real-part netlist reference (R, C, J, D) -> (manufacturer, part number, key rating, note)
SWITCHED     netlist resistors whose value is a switch contact's model, with the real part's value
MODEL_ONLY   the netlist's model artefacts (op-amp macros, behavioural sources, probes, wiper and speaker models), each with the real
             part(s) it stands for
EXTRA        parts that exist in the hardware but not in the netlist, grouped

Part numbers were checked on 2026-12-03 against the manufacturers' data sheets or distributor listings (Digi-Key regional pages, LCSC,
Arrow, Future, element14, RS). Where a check found only weak evidence, the note says so. On 2026-12-25 every resistor and capacitor code
without a listing until then was looked up by its exact code (findchips.com, Digi-Key): twelve resistor values had none and are now
two or more listed parts in series with the same total; other wrong or unlisted codes were corrected. Four parts are
in the maker's data sheet but in no listing found: the hold-up 381LQ153M050K452, the reservoir 381LQ682M063K042, the third secondary
resistor AC10 1.3 ohm, and CK3S2 at 5 % (listed at 10 %). "Listed" is not "in stock": many 0.1 % values are made to order in thousands; any 0.1 %, 25 ppm or better metal film part of the value does. Through-hole build: Yageo MFR-25 metal film
(1%, 1/4 W, 250 V working, 100 ppm; FBF52 = bulk, FTF52 / FRF52 for tape), KEMET R82 / R60 PET film, TDK FG28 C0G (100 V),
Nichicon UES bipolar electrolytics. Ratings against the netlist: every capacitor's DC (operating point over the knob grid, at most
12.9 V) plus the largest swing its nodes can make stays under half its rating; the digital pots: hardware/verify/digital_pot_ratings.py.
"""

Y = "Yageo"
def mfr(code, note=""): return (Y, f"MFR-25FBF52-{code}", "1%, 1/4 W, 250 V", note)
def yr1(code, v, note=""): return ("TE Connectivity (Neohm)", f"YR1B{code}CC", f"{v}, 0.1%, 15 ppm, 1/4 W", note)
def c0g2(pn, v, note=""): return ("KEMET", pn, f"C0G (GoldMax 300), 2%, {v} V, 5.08 mm (sheet C1049)", note)   # (2026-12-24) Presence's capacitors: DESIGN "Unit to unit"
def c0g3(code, v, tol, note=""): return ("KEMET", f"C317C{code}1G5TA", f"{v}, C0G (GoldMax 300), {tol}, 100 V, 5.08 mm (sheet C1049)", note)
def r82(pn, v, note=""): return ("KEMET", pn, f"PET film, 5%, {v} V, 5 mm", note)
def mkp4(pn, dims, note=""): return ("WIMA", pn, f"polypropylene film (MKP 4), 5%, 100 V, {dims}", note)   # (2026-12-15) WIMA MKP 4 data sheet: 100 VDC column; the order code's last four characters (tolerance, packing) are chosen at order
def fg(pn, note=""): return ("TDK", pn, "C0G, 5%, 100 V, 5 mm", note)
UES = lambda pn, note="": ("Nichicon", pn, "bipolar (non-polar) electrolytic, 20%, 50 V", note)
POT = "Microchip"
P11 = "Vishay Sfernice"   # (2026-12-13) the panel pots: P11A conductive plastic modules (up to 7 on a shaft), specific tapers made to the laws
P11S_RATING = "cermet, 12.5 mm modular (P11S non-linear tapers 100 ohm-2.2M, data sheet 51031; P11A's stop at 250k), total +/-10 % (required, measured at incoming inspection), 0.5 W, 2 ohm ends"
P11_RATING = "conductive plastic, 12.5 mm modular (up to 7 on one shaft), total +/-10 % (required, measured at incoming inspection; the standard grade is +/-20 %), taper conformity +/-3 % of the local value, 0.25 W, 2 ohm ends"
P11_5 = P11_RATING.replace("total +/-10 % (required, measured at incoming inspection; the standard grade is +/-20 %)", "total +/-5 %, picked with an ohmmeter (lug to lug) from +/-10 % parts, code K: the maker's own +/-5 % is cermet only, and cermet has twice the contact resistance at the wiper")
P11_J145 = P11_RATING.replace("taper conformity +/-3 % of the local value", "independent linearity +/-2 %, the maker's code J145")
P11S_5 = P11S_RATING.replace("total +/-10 % (required, measured at incoming inspection)", "total +/-5 %, code J")
SHELF_POT = "rheostat; terminals at the follower's rest (11.9 V) +/- the swing: run it from V+ = +18 V, V- = -15 V (33 V, in the part's 36 V)"

PARTS = {
    # ---- JFETs (onsemi's J201 is obsolete)
    **{j: ("Linear Integrated Systems", "J201 TO-92 3L ROHS", "N-JFET, 40 V, 350 mW, TO-92 (pinout D-S-G)", n) for j, n in (
        ("X1", "Q1, the input stage"), ("X2", "Q2"), ("X3", "Q3"), ("XD", "the Drive stage"), ("XL", "the Drive limiter's VCR (channel between v and the 9 V reference): selected, beta 0.92-1.66 mA/V^2 and |Vp| 0.30-1.15 V by the two-resistor test (1.00k / 10.0k, a battery and a meter), then TR-LIM set per unit (DESIGN, Calibration)"),
        ("XA", "the long-tailed pair, side 1: (round 4) pair XA / XB on hardware/verify/j201_select.py, Vs1 within 0.05 V and beta_meas within +/-8 % (DESIGN \"No servo\"); InterFET J201 (Mouser 106-J201) is a second source"),
        ("XB", "the long-tailed pair, side 2 (within the Vs1 window of XA)"))},
    # ---- the Clip LEDs (2026-12-10: the model is this part, its datasheet Fig. 5 fitted as N 2, IS 2.5e-16 A, RS 12 ohm)
    **{d: ("Vishay", "TLHR5400", "red 5 mm LED (GaAsP on GaP), 2.0 V typ at 20 mA", "Clip strings: DC1 + DC2 in series on the negative swing, DC3 + DB1 + DB2 on the positive") for d in ("DC1", "DC2", "DC3")},
    # (c0, the decision 2026-12-11) the positive string's two silicon diodes: simulated with NXP's 1N4148 model (blocks.py, as every
    # 1N4148 in the amp); Nexperia's own 1N4148 (DO-35) is obsolete (production licensed to Tak Cheong), so the BOM takes Vishay's, as elsewhere
    **{d: ("Vishay", "1N4148-TAP", "75 V, 300 mA, DO-35", "Clip's positive string, in series with DC3 (knees +2.20 / -2.61 V at Rs 4.7k)") for d in ("DB1", "DB2")},

    # ---- input and Q1
    "RJK": mfr("1M8", "the input jack's bleeder; with RINB 0.99M, the load a pickup sees"),
    "CIN": ("KEMET", "R82EC2470AA60J", "PET film, 5%, 100 V, 5 mm", "input coupling, 47 nF into 2.2M: 1.5 Hz"), "CJK": fg("FG28C0G2A220JNT06", "at the jack: the pickup sees v0.4's loading (Q1's ~25 pF through the 1k, gone with the follower), and RF goes to ground ahead of the CMOS input"),
    "RIN": mfr("100R", "gate stopper (DC-coupled from the input follower; v0.5 hiss: 100R, not 1k)"), "RINB": mfr("2M2", "the input follower's input bias (the 47n's return)"), "RGD": mfr("1K", "the input clamps' guard feed from the follower's output (DESIGN \"Input\": the guard follows the input, so the BAV199 sees only the op-amp's offset; in a fault it limits the op-amp's output current to the guard's BAV99 clamp, about 3 mA at most)"), "RPI": mfr("330R", "the input follower's input protection: limits the op-amp's own input current while the BAV199 clamps conduct"),
    "RD1": mfr("68K"), "RS1": mfr("3K3"), "RS1B": mfr("1K5"),
    # (2026-12-16: each JFET feed its own RC) the 18 V to each drain through 100 ohm with 220 uF to ground (7.2 Hz)
    "RDDF1": mfr("100R", "Q1's drain feed (with the Drive stage's RDQ / CDQ and the makeup's rest divider RLMR1)"),
    "CDDF1": ("Panasonic", "EEU-FR1H221", "220 uF, 50 V, 105 C", "Q1's drain feed filter (about 18 V DC)"),
    "RDDF2": mfr("100R", "Q2's drain feed"), "CDDF2": ("Panasonic", "EEU-FR1H221", "220 uF, 50 V, 105 C", "Q2's drain feed filter (about 18 V DC)"),
    "RDDF3": mfr("100R", "Q3's drain feed"), "CDDF3": ("Panasonic", "EEU-FR1H221", "220 uF, 50 V, 105 C", "Q3's drain feed filter (about 18 V DC)"),
    "CS1": r82("R82DC3680AA60J", 63, "Q1's source bypass (0.11 V DC)"),
    "CS1T": UES("UES1H220MPM", "TIEF's 22 uF, through TIEF's first contact; bipolar: 0.11 V of DC and the source's swing reverse a polar part"),
    "RS1T": mfr("100K", "the bleed across TIEF's first contact (the netlist's 1 ohm when TIEF is in is the closed contact)"),
    # ---- Q1's follower, the Clip stage
    "CCIN": ("KEMET", "R82DC3470AA60J + R82DC3150AA60J", "PET film, 5%, 63 V, 5 mm", "Clip's input coupling (12.9 V DC): 0.62 uF as 0.47 uF + 0.15 uF in parallel, 11.6 Hz into RCIA + RCIB"),
    "RCIA": ("TE Connectivity (Neohm)", "YR1B6K65CC", "6.65k, 0.1%, 15 ppm, 1/4 W", "(R164) the Clip block's level, 0.698 of the follower's: the divider's top"),
    "RCIB": ("TE Connectivity (Neohm)", "YR1B15K4CC", "15.4k, 0.1%, 15 ppm, 1/4 W", "the divider's bottom, to ground"),
    # (2026-12-14, the design rule 2026-12-09: no MCU, no digital pots, no PGA or DAC) Clip on plain pots: six P11A modules on the Clip
    # shaft (CLIP-D, -R, -H, -M, -B, -X) and one on SUMME's (SUMME-B), specific tapers made to c0's laws (hardware/BOM.md's tables, from
    # conv-clip 743f0f3's hardware/verify/clip_pots.py spec, which comes with Clip's build); the gangs' fixed parts 0.1 % where the drive x return product rests on them (CLIP-D's and
    # CLIP-R's lands over Clip 0..0.5: fixed parts only). Option (b): CLIP-X crossfades the clean path to the
    # clipped one over Clip 0..0.5
    "RCDA": (P11, "P11A module on the Clip shaft, specific taper with a land at the CCW stop to 5 % (BOM table CLIP-D), 10k", P11_RATING, "CLIP-D: a divider across CLA's output (CW lug) to ground (CCW lug); RCDA its CW lug to the wiper (buffered by CLW)"),
    "RCDB": (P11, "(the same module)", "", "CLIP-D's wiper to its CCW lug"),
    "RCTA": ("TE Connectivity (Neohm)", "YR1B2K67CC", "2.67k, 0.1%, 15 ppm, 1/4 W", "CLIP-D's summing node from CLA (the fixed share: the land's drive, Clip 0..0.5)"),
    "RCTW": ("TE Connectivity (Neohm)", "YR1B1K3CC", "1.30k, 0.1%, 15 ppm, 1/4 W", "CLIP-D's summing node from the wiper's follower CLW"),
    "RCTG": ("TE Connectivity (Neohm) + Yageo", "YR1B13KCC + MFR-25FBF52-200R", "13.0k, 0.1%, 15 ppm + 200 ohm, 1%, both 1/4 W, in series; or one 13.2k, 0.1%", "CLIP-D's summing node to ground"),
    "RCRA": (P11, "P11A module on the Clip shaft, specific taper with a land at the CCW stop to 5 % (BOM table CLIP-R), 10k", P11_RATING, "CLIP-R: a divider across the return stage's output (CW lug) to ground (CCW lug); RCRA its CW lug to the wiper (buffered by CRW)"),
    "RCRB": (P11, "(the same module)", "", "CLIP-R's wiper to its CCW lug"),
    "RCRF": ("TE Connectivity (Neohm)", "YR1B2K94CC", "2.94k, 0.1%, 15 ppm, 1/4 W", "CLIP-R: the return stage's inverting input from its output"),
    "RCRW": ("TE Connectivity (Neohm) + Yageo", "YR1B1K65CC + MFR-25FBF52-20R", "1.65k, 0.1%, 15 ppm + 20 ohm, 1%, both 1/4 W, in series; or one 1.67k, 0.1%", "CLIP-R: the inverting input from the wiper's follower CRW"),
    "RCRG": ("TE Connectivity (Neohm)", "YR1B5K9CC", "5.90k, 0.1%, 15 ppm, 1/4 W", "CLIP-R: the inverting input to ground"),
    "RCXA": (P11, "P11A module on the Clip shaft, specific taper with a land at the CW stop from 5 % (BOM table CLIP-X), 10k", P11_RATING, "CLIP-X: the crossfade, a pan from the clean lug (CCW: CLA's output through CCX) to the clipped lug (CW: CLR's output); RCXA its CCW lug to the wiper (into CLX)"),
    "RCXB": (P11, "(the same module)", "", "CLIP-X's wiper to its CW lug (CLR's output)"),
    "CCX": UES("UES1H101MHM", "CLIP-X's clean lug from CLA (0.16 Hz with the track); its far side floats at CLR's DC through the track, so the track carries no DC and the pan never steps it; at most the OPA2197s' few hundred uV across it. Nichicon UES catalogue CAT.8100K: bi-polarized (the nichicon MUSE acoustic series), 50 V, 100 uF +/-20 %, 12.5 x 25 mm, -40..+85 C, leakage at most 0.03 C V = 150 uA after 1 min at the rated 50 V and 20 C (tens of nA at the few hundred uV here)"),
    "RCXF": ("TE Connectivity (Neohm)", "YR1B107RCC", "107 ohm, 0.1%, 15 ppm, 1/4 W", "CLX's feedback: x(1 + 107 / 16.7k) = 1.006407, the law's drive x return at Clip 0.5 (mk(0.5) 1.006408)"),
    "RCXG": ("TE Connectivity (Neohm) + Yageo", "YR1B16K5CC + MFR-25FBF52-200R", "16.5k, 0.1%, 15 ppm + 200 ohm, 1%, both 1/4 W, in series; or one 16.7k, 0.1%", "CLX's gain leg to ground"),
    "RCOA": ("TE Connectivity (Neohm)", "YR1B10KCC", "10.0k, 0.1%, 15 ppm, 1/4 W", "Clip's output stage (CO): CLX's output into its + input"), "RCOB": ("TE Connectivity (Neohm)", "YR1B10KCC", "10.0k, 0.1%, 15 ppm, 1/4 W", "CO: its fixed rest (vrco) into its + input"),
    "RCOF": ("TE Connectivity (Neohm)", "YR1B16K5CC", "16.5k, 0.1%, 15 ppm, 1/4 W", "CO's feedback (R164: x 1.325 from CLX: the block's level back to 0.925 of the follower's; Volume's RVS makes up the rest)"), "RCOG": ("TE Connectivity (Neohm)", "YR1B10KCC", "10.0k, 0.1%, 15 ppm, 1/4 W", "CO's gain leg to ground"),
    "RBA": (P11, "P11A module on the Clip shaft, specific taper with a land at the CCW stop to 25 % (BOM table CLIP-B), 1k", P11_RATING, "CLIP-B: the bias's Clip half, a divider after SUMME-B's follower; RBA its CW lug to the wiper"),
    "RBB": (P11, "(the same module)", "", "CLIP-B's wiper to its CCW lug (ground)"),
    "RSS": ("Yageo + Bourns", "MFR-25FBF52-12K1 + 3296W-1-502LF", "1%, 1/4 W + 5k 25-turn cermet trimmer", "SUMME-B's feed from the reference (12.1k + the trimmer, 12.1-17.1k: 14.375k nominal; the Monte Carlo needs 12.41-16.45k), set per unit so the bias at SUMME 5, Clip 10 (its peak) is 0.3677 V: SBV's output (the strings' return) at -0.3677 V"),
    "RSA": (P11, "P11A module on SUMME's shaft, specific taper with lands at both stops (BOM table SUMME-B), 10k", P11_RATING, "SUMME-B: its CCW lug to the wiper (the CCW lug grounded)"),
    "RSB": (P11, "(the same module)", "", "SUMME-B's wiper to its CW lug (grounded through RSU)"),
    "RSU": mfr("2K61", "SUMME-B's CW lug to ground: sets the bump's fall (0.700 of the peak at the CW stop; the law needs 0.706 at SUMME 9.5)"),
    "RBRC": mfr("10K", "the bias glide, 10 ms (with CLIP-B's source resistance, to 10.25 ms)"), "CBRC": r82("R82DC4100AA60J", 63),
    "RCS": ("TE Connectivity (Neohm) + Yageo", "YR1B3K83CC + MFR-25FBF52-49R9", "3.83k, 0.1%, 15 ppm + 49.9 ohm, 1%, both 1/4 W, in series; or one 3.88k, 0.1%", "Rs, the LED strings' series resistor: with CLIP-D's summing node's Thevenin resistance (2.67k || 1.30k || 13.2k = 820.0 ohm, CLA and CLW stiff) the engine's 4.7k (+0.026 %); the node drives it directly, no follower"),
    # (2026-12-16, C3, the law refit) the stage ahead of the power amp is a unity follower: CLIP-M, MKV and D's make-up half (RMKF / RMKW / RMKG / CMKG) gone
    # (2026-12-16, the CO / BN ruling) the fixed +4 V rests (blocks.rest_parts()): CO's return (vrco) and the blend's reference
    # (vrbl), each 75.0k / 10.0k from the 18 V with 100 uF at the node (0.18 Hz), CO's with no follower, the blend's with one (BRB, R154); VR, RREF and CREF are gone
    "RCSA": mfr("75K", "CO's rest (vrco): 18 V x 10.0k / 85.0k = 2.12 V"), "RCSB": mfr("10K"),
    "CCSD": ("Panasonic", "EEU-FR1E101", "100 uF, 25 V, 105 C, 20 %; leakage 25 uA max at 25 V after 2 min (0.01CV)", "CO's rest filter (1.5 V DC: its divider is loaded by CO's return; CO's output rests at 1.9): the leakage at its rating through the 8.8k Thevenin would move the rest 0.22 V, at 2 V of its 25 far less (the 18 V and 1 % resistors: 1.99 to 2.26 V)"),
    "RBSA": mfr("75K", "the blend's rest (vrbl): 2.12 V, as CO's"), "RBSB": mfr("10K"),
    "CBSD": ("Panasonic", "EEU-FR1E101", "100 uF, 25 V, 105 C, 20 %; leakage 25 uA max at 25 V after 2 min (0.01CV)", "the blend's rest filter (2.1 V DC), as CCSD"),
    # ---- the Drive limiter and Drive stage
    "CLIB": r82("R82DC4100AA60J", 63, "3.9 V DC"), "CLIN": ("TDK", "FG28C0G1H103JNT06 + FG28C0G1H332JNT06", "C0G, 5%, 50 V, 5 mm, two in parallel (13.3 nF)", "the shelf: 10n || 3.3n"), "RLSH": mfr("82K5"),
    "RLA": mfr("88K7"), "RLB": mfr("10K"), "RLG1": mfr("1M"), "RLG2": mfr("1M"),
    "RLMF": mfr("13K7", "makeup gain 11.54 (2026-12-16, was 21k: x 22.0)"), "RLMG": mfr("1K3"),
    "CLMG": UES("UES1H470MPM", "the makeup's gain leg return, to ground (its output rests at 2.77 V: 2.77 V DC on it, signal both ways)"),
    "CLMC": r82("R82DC4100AA60J", 63, "the makeup's input coupling from the divider (9 V on one side, 2.77 V on the other)"),
    "RLMB": mfr("1M", "the makeup's input bias, to its rest (1 s with CLMC)"),
    "RLMR1": mfr("100K", "the makeup's rest: 100k / 18.2k from the 18 V supply (2.77 V)"), "RLMR2": mfr("18K2"),
    "CLMR": UES("UES1H100MPM", "the rest divider's filter (0.23 s; 2.77 V DC)"),
    "RLAV": mfr("150K", "the detector's 150k (150 ms with CLA)"), "CLA": r82("R82DC4100AA60J", 63),
    "RTHA": mfr("10K", "threshold glide"), "CTHA": r82("R82DC4100AA60J", 63),
    "RDS": mfr("1K"), "CDB": mkp4("MKP4D041005D00", "7 x 16.5 x 26.5 mm, 22.5 mm pitch", "8.3 V DC; polypropylene for its leakage (2026-12-15)"),
    "CDR": fg("FG24C0G2A562JNT06", "the shelf: 5.6n || 680p = 6.28 nF (2026-12-16, was 3.3 nF into 347k)"),
    "CDR2": fg("FG28C0G2A681JNT06", "the shelf's second part, beside CDR"),
    "RDSH": mfr("140K", "the shelf: 140k + 2.00k = 142k (2026-12-16, was 270k: the chain's top 165k removed)"), "RDSH2": mfr("2K"),
    "RP1": (P11, "P11S module on ANTRIEB's shaft, specific taper (DESIGN \"ANTRIEB on plain pots\", DRV-P), 100k", P11S_5,
            "DRV-P: the Drive pot, a divider (2026-12-16, was an AD5292 on the firmware law): RP1 its top lug to the wiper; the share below the wiper is the law levelLaw(driveTaper(knob) / 10), 2 ohm ends, one of the matched set P / O / T (DESIGN: tracking and its incoming test)"),
    "RP2": (P11, "(the same module)", "", "DRV-P's wiper to its bottom lug"),
    "RBOT": mfr("36K5", "DRV-P's 36.5k bottom leg into TR-D's bypassed wiper (CDVB 22 uF)"),
    "CDVB": UES("UES1H220MPM", "TR-D's wiper bypass to ground (0.26 Hz with the 28k Thevenin; 0.6 V DC, bipolar: keeps +/-15 V regulator noise off the Drive gate and holds RBOT at 36.5k across trim)"),
    "RSTOP": mfr("47K", "gate stopper"),
    "RDQ": mfr("100K", "Drive stage drain resistor (4.00 V rest with TR-D)"), "CDQ": fg("FG28C0G2A102JNT06"), "RSQ": (Y, "MFR-25FRF52-6K2", "1%, 1/4 W, 250 V", "degeneration, no bypass"),
    "RRF1": mfr("1M", "the blend's clean reference; as built (blocks.blend) the 0.33 uF is in series from b1c and this 1M returns to the blend's +2.1 V rest (vrbl): the same 0.33 s high-pass"), "CRF1": r82("R82DC3330AA60J", 63, "film: an electrolytic's microamps through 1M would shift the reference by volts (about 0 V DC as built); 0.33 uF since 2026-12-24 (10 uF held the DC that clipping leaves for 10 s, and a Drive move after loud playing popped)"),
    "RRFD": ("Yageo", "MFR-25FBF52-1M + MFR-25FBF52-80K6", "1%, 1/4 W, two in series (1.0806M)", "the Drive inverter's input resistor (its summing node at the blend's rest) behind the 10 nF; (R164) 1.0806M, the clean branch's level"), "CRFD": ("TDK", "FG28C0G1H103JNT06", "C0G, 5%, 50 V, 5 mm", "10 nF C0G (10.8 ms with RRFD): clears the 4.00 V Drive stage's asymmetric-clipping DC shift within 10 ms so a loud pluck attack does not duck; 1.9 V DC as built (bd 4.0 V, the rest 2.1 V)"),
    "RTH1": mfr("6K8", "the stack's feed (68k / 10)"),
    # ---- the tone stack (2026-12-13: plain pot modules made to their laws, hardware/spice/pots.py; DESIGN "The tone pots as built")
    "R47": mfr("470R"), "CT": ("TDK", "FG28C0G2A222JNT00 + FG28C0G2A331JNT06", "C0G, 5%, 100 V", "2.5 nF as 2.2 nF + 330 pF in parallel (2.53 nF, +1.2%)"),
    "RT1": (P11, "P11A, one module, specific taper (DESIGN table HÖHEN), 25k", P11_5, "HÖHEN: a divider; RT1 its top lug to the wiper (the Volume pot's top)"),
    "RT2": (P11, "(the same module)", "", "HÖHEN's wiper to its bottom lug"),
    "RSL": mfr("10K", "slope resistor (100k / 10)"),
    "CB": r82("R82DC4100AA60J", 63, "12.9 V DC"), "CM": r82("R82DC3470AA60J", 63, "12.9 V DC"),
    "RB": (P11, "P11A module on TIEFEN's shaft, specific taper (DESIGN table TIEFEN stack), 15k", P11_5, "TIEFEN's stack rheostat (CCW lug to wiper)"),
    "RM": (P11, "P11A, one module, specific taper (DESIGN table MITTEN), 2.5k", P11_5, "MITTEN: a rheostat (CCW lug to wiper)"),
    "RV1": (P11, "P11S module on LAUT's shaft, specific taper (DESIGN table LAUT level module), 71.3k", P11S_5, "LAUT's level divider: RV1 the top lug to the wiper (with RVS, 28.7k ahead of the lug), RV2 the wiper to ground (the CCW lug); (2026-12-15, topology B) the 71.3k module with its fixed resistor refit (RVS) for its load (the 2.2M mute on its land in parallel with the trim's 100k): within 0.053 dB of (A)'s gain; 2 ohm at each end: at 0 the wiper sits on the CCW termination"),
    "RV2": (P11, "(the same module)", "", "LAUT's level module, wiper to the CCW (ground) lug"),
    "RVS": ("TE Connectivity (Neohm) + Yageo", "YR1B21KCC + MFR-25FBF52-301R", "21.0k, 0.1%, 15 ppm + 301 ohm, 1%, both 1/4 W, in series; or one 21.3k, 0.1%", "ahead of LAUT's level module's top lug (2026-12-15, topology B, laut0: 28.7k, E96 and E192, with SUMME's 71.3k module and no series resistor at its wiper (RVSR, 1.30k, removed: its noise into Q2's gate); the fit's worst 0.053 dB, at knob 0.05)"),
    "RVM1": (P11, "P11S module on LAUT's shaft, specific taper with a conductive land joined to its CW lug over 2-100 % (DESIGN table LAUT mute module, topology B), 2.2M", P11S_RATING, "LAUT's mute (2026-12-15, topology B): a divider from LAUT's level wiper (through RVSR, 1.30k, to the CW lug) to ground; its wiper drives the bass trim. RVM1 the CW lug to the wiper: 2 ohm from LAUT 0.2 up, the track below (pots.laut_mute_share). 2.2M (P11S's largest non-linear value) is past P11A's non-linear range (250k): a cermet P11S, and the land on cermet is a question for Vishay"),
    "RVM2": (P11, "(the same module)", "", "LAUT's mute module, wiper to the CCW (ground) lug: pots.laut_mute_share of the track, its 2 ohm end at 0"),
    "CBR": ("Murata", "RDE5C2A391J0K1H03B", "C0G, 5%, 100 V, 5 mm", "HELL (bright), through its switch (every TDK 390 pF C0G is NRND)"),
    "RBR": mfr("33K", "HELL"),
    # ---- the crunch's bass trim (2026-12-15, topology B: unscaled, no follower, no replica, no digital pots)
    "C2A": r82("R82EC2150AA50J", 100),
    "C2B": ("KEMET", "R82DC3150AA60J + R82EC2560DQ60J", "PET film, 5%, 63 V", "205 nF as 150 nF + 56 nF in parallel (206 nF, +0.5%)"),
    "C2D": r82("R82EC2680AA60J", 100, "ANTRIEB's own capacitor in the bass trim (2026-12-26): with one capacitor behind both modules, full Volume and full Drive put 220 nF on Q2's gate and a loud passage left the next note weak"),
    "RBTD": (P11, "P11S module on ANTRIEB's shaft, specific taper, 1M, as a rheostat (wiper to terminal 1) (DESIGN table bass trim, AN)", P11S_5, "behind C2D: rd = (249 ohm + 2 + 1M AN(ANTRIEB / 10)) || 1.74M (Engine::bassTrimRD); the two resistors under \"Bass trim\", below"),
    "RBT": (P11, "P11S module on LAUT's shaft, specific taper, 1M, as a rheostat (wiper to terminal 1) (DESIGN table bass trim, LA)", P11S_5, "behind C2B: rv = 2 + 1M LA(LAUT / 10) (Engine::bassTrimRV)"),
    "RG2": mfr("100K", "Q2's gate leak"),
    # ---- (2026-12-26, R184) the op-amp stages' margin capacitors (rhythm.MARGIN_CAPS); the blocks' own are off-netlist parts, below
    "CMG5": c0g3("100J", "10 pF", "5%", "SHP's phase margin"),
    "CMG8": c0g3("220J", "22 pF", "5%", "SHQ's phase margin"),
    "CMG10": c0g3("150J", "15 pF", "5%", "CO's phase margin"),
    "CMG11": c0g3("470J", "47 pF", "5%", "K3INV's phase margin"),
    "CMG12": c0g3("220J", "22 pF", "5%", "LPO's phase margin"),
    "CMG13": c0g3("220J", "22 pF", "5%", "MK's phase margin"),
    "CMG15": c0g3("100J", "10 pF", "5%", "SHB's phase margin"),
    "CMG16": c0g3("470J", "47 pF", "5%", "CLR's phase margin"),
    "RLR1": mfr("10K", "the 9 V reference's divider, top"), "RLR2": mfr("10K", "the 9 V reference's divider, bottom"),
    "CLRD": ("Panasonic", "EEU-FR1H470", "47 uF, 50 V, 105 C, 20 % (polar: + at the divider, 9 V DC)", "the 9 V reference's filter, 0.68 Hz: the 18 V regulator's noise and hum stay off the limiter's input"),
    "RTQ1S": mfr("57K6", "TR-Q1's wiper onto its divider (+/-0.62 V at Q1's gate return)"), "RTQ1G": mfr("2K49", "TR-Q1's divider, bottom"),
    "RTQ2S": mfr("57K6", "TR-Q2's wiper onto its divider"), "RTQ2G": mfr("2K49", "TR-Q2's divider, bottom"),
    "RTQ3S": mfr("57K6", "TR-Q3's wiper onto its divider"), "RTQ3G": mfr("2K49", "TR-Q3's divider, bottom"),
    "CTQ1": UES("UES1H100MPM", "TR-Q1's decoupling (within +/-0.6 V, either way)"), "CTQ2": UES("UES1H100MPM", "TR-Q2's decoupling (within +/-0.6 V, either way)"),
    "CTQ3": ("Nichicon", "UES1H101MHM", "bipolar (non-polar) electrolytic, 100 uF, 20%, 50 V", "TR-Q3's decoupling: the pad's three legs stand on it"),
    # ---- Q2, the pad, Q3
    "RD2": mfr("47K"), "RS2": mfr("2K2"), "CS2": UES("UES1H220MPM", "Q2's source bypass (0.29 V DC)"),
    "C3": mkp4("MKP4D022202B00", "3 x 8.5 x 10 mm, 7.5 mm pitch", "11.9 V DC; polypropylene for its leakage (2026-12-15)"), "R3": mfr("100K"),
    "RD3": mfr("47K"), "RS3": mfr("2K2"), "CS3": ("KEMET", "R60DR52205040J", "PET film, 5%, 63 V, 27.5 mm (F3103, 2025-11-18; the same part as CPBK)", "Q3's source bypass, its bottom on C3's follower (k3cm; 0.29 V DC across it). (2026-12-16, C3: criterion (ii)) +/-5 % is the loosest tolerance that keeps every Clip within 0.5 dB of Clip 0 from 40 Hz up and under +1 dB below 40 Hz, with the summer's C2 at +/-5 % too (DESIGN, C3: the low end); was a UES1H220MPM bipolar electrolytic, +/-20 %"),
    # (2026-12-16, C3; R064) the pad's node is Q3's gate: CLIP-H's divider is gone, a fixed 10.0k in its place (today's Clip 0 load), and
    # the V / D leg as its parts (antrieb 48bb78d's PAD-V / PAD-D, pots.py; R0's small part 52.3 ohm for the 10.0k): no digital pot in the pad
    "R3H": mfr("10K", "the pad's fixed load at Q3's gate (C3: CLIP-H's 10k track on its Clip 0 land until now)"),
    "R3VR": ("TE Connectivity (Neohm) + Yageo", "YR1B21KCC + MFR-25FBF52-357R", "21.0k, 0.1%, 15 ppm + 357 ohm, 1%, both 1/4 W, in series; or one 21.35k, 0.1%", "the pad leg's R0, across 3.57k + PAD-V + PAD-D: the pad's 6.8k rest exact with R3H's 10.0k at Drive 0, Volume <= 5"),
    "R3VS": ("TE Connectivity (Neohm)", "YR1B3K57CC", "3.57k, 0.1%, 15 ppm, 1/4 W", "in series with PAD-V (the leg's value at Volume 10, PAD-V on its termination)"),
    "R3VV": (P11, "P11S module on LAUT's shaft, specific taper (DESIGN table PAD-V), 2.2M, as a rheostat (wiper to terminal 1)", P11S_RATING, "PAD-V: a land joined to its far lug at Volume <= 5 (the whole track), its termination (2 ohm) at Volume 10; in series with R3VS and PAD-D"),
    "R3VD": (P11, "P11S module on ANTRIEB's shaft, specific taper (DESIGN table PAD-D), 2.2M, as a rheostat (wiper to terminal 1)", P11S_RATING, "PAD-D: the whole track at ANTRIEB 0, a land at its near lug from ANTRIEB 7.5"),
    # ---- (2026-12-16, C3) Clip's local feedback at Q3: the inverter, Clip's module and its follower on CS3's bottom, the summer, the x2
    "CK3I": ("Panasonic", "EEU-FR1H221", "220 uF, 50 V, 20 %, 105 C (polar: + at b3, 11.9 V DC)", "C3's inverter input coupling from BUF3 (2.2 s with RK3I); its leakage (0.01 CV bound) puts at most 1.1 V on w, blocked from the signal path by CTBR and CS3"),
    "RK3I": ("TE Connectivity (Neohm)", "YR1B4K99CC + YR1B4K99CC", "4.99k + 4.99k, 0.1%, 15 ppm, 1/4 W, in series; or one 9.98k, 0.1%", "C3's inverter input (form B: gain 1.47k / 9.98k)"),
    "RK3F": ("TE Connectivity (Neohm)", "YR1B1K47CC", "1.47k, 0.1%, 15 ppm, 1/4 W", "C3's inverter feedback (form B: w = -0.1473 v_d; its ratio is in Clip 0's level with RK3S1's, hence 0.1 %)"),
    "RK3HA": (P11, "P11A module on the Clip shaft, specific taper with a land at the CCW stop (DESIGN table CLIP (C3)), 10k", P11_RATING, "Clip's feedback module (C3, form B): straight across the inverter's output (CW lug) to ground (CCW lug); RK3HA its CW lug to the wiper; on its land at Clip 0"),
    "RK3WS": mfr("2K2", "C3: the wiper's series resistor into CK3C and the follower (the loop's dominant pole at every position; its noise rides v_cm and cancels in the summer)"),
    "RK3HB": (P11, "(the same module)", "", "Clip's feedback module, wiper to its grounded CCW lug"),
    "CK3C": fg("FG28C0G2A331JNT06", "C3's loop compensation, after RK3WS to ground (the dominant pole with 2.2k plus the module's Thevenin)"),
    "RK3S1": ("TE Connectivity (Neohm)", "YR1B1K47CC", "1.47k, 0.1%, 15 ppm, 1/4 W", "C3's summer: w's input (form B: s = 4.99k x (1.47k / 9.98k) / 1.47k = 0.5000)"),
    "RK3S2": ("TE Connectivity (Neohm)", "YR1B237RCC + YR1B21RCC", "237 ohm + 21.0 ohm, 0.1%, 15 ppm, 1/4 W, in series; or one 258 ohm, 0.1%", "C3's summer: the follower's input, with CK3S2 (G0' = 4.99k / (0.5 x 258) = 38.68 against the tree's G0 38.54: +0.03 dB at Clip 10)"),
    "CK3S2": ("KEMET", "R60DR56805030J", "PET film, 5%, 63 V, 27.5 mm, 22 x 37 x 32 mm (F3103, 2025-11-18; about 0 V DC across it); listed is the 10 % one, R60DR5680AA40K: take one that measures 68 uF within 5 %", "C3's summer: C2, the replica of the source node's high-pass (258 x 68 uF = 17.5 ms against CS3 (RS3 || 1/gm) 17.3 ms); +/-5 % with CS3 at +/-5 %: criterion (ii)"),
    "RK3SF": ("TE Connectivity (Neohm)", "YR1B4K99CC", "4.99k, 0.1%, 15 ppm, 1/4 W", "C3's summer feedback"),
    "RMKG": ("TE Connectivity (Neohm)", "YR1B4K99CC", "4.99k, 0.1%, 15 ppm, 1/4 W", "MK's x2 (R108): its gain leg, to ground"),
    "RMKF": ("TE Connectivity (Neohm)", "YR1B5K9CC", "5.90k, 0.1%, 15 ppm, 1/4 W", "MK's gain 2.18 (R108's x2, and gate 1's divider made up, R042): its feedback"),
    # ---- the bass shelf (two modules on TIEFEN's shaft)
    "RTBR": mfr("1M", "the shelves' input bias to ground (v0.5 final: AC-coupled, about 0 V)"), "CTBR": mkp4("MKP4D044706D00", "13 x 24 x 31.5 mm, 27.5 mm pitch", "the shelves' input coupling (11.9 V DC across it); polypropylene for its leakage (2026-12-15)"),
    "CTBG": mkp4("MKP4D044706D00", "13 x 24 x 31.5 mm, 27.5 mm pitch", "in series with RTBG: the shelf's DC gain 1 (about 0 V DC across it)"),
    "CPBK": ("KEMET", "R60DR52205040J", "PET film, 5%, 63 V, 27.5 mm", "the Presence stage's DC block (about 0 V DC across it)"), "RPBK": mfr("22K", "the Presence stage's input return behind CPBK"),
    "RTB1": mfr("15K"), "RTB2": mfr("10K"), "RTBF": mfr("15K"), "RTBG": mfr("10K"),
    "RTBB": (P11, "P11A module on TIEFEN's shaft, specific taper with a conductive land over 0-51 % (DESIGN table TIEFEN boost), 21.5k", P11_5, "the boost element Rb (CCW lug to wiper): its land below Bass 5.1, 0..21.5k above"),
    "RTBC": (P11, "P11A module on TIEFEN's shaft, specific taper with a conductive land over 51-100 % (DESIGN table TIEFEN cut), 50k", P11_RATING, "the cut element Rc (wiper to CW lug): 50k..0 below Bass 5.1, its land above"),
    "CTBB": r82("R82EC2150AA50J", 100), "CTBC": r82("R82EC2220AA50J", 100),
    # ---- the Presence shelf (gang B, 2026-12-13: plain pots): a Baxandall treble stage and a unity inverter
    "RPA1": yr1("47K5", "47.5k", "the treble stage's input resistor"), "RPA2": yr1("47K5", "47.5k", "its feedback resistor (unity in the lows with RPA1)"),
    "RPW1": (P11, "P11A module, 4.7k, taper A (linear), special code J145", P11_J145, "PRÄSENZ's gang B (a module on the Presence shaft) from the stage's input to its output: RPW1 is its input end to the wiper, RPW2 the wiper to the output end; the wiper at 1 - knob / 10 from the input end"),
    "RPW2": (P11, "(the same module)", "", "gang B's module, wiper to the output end"),
    "RP3": yr1("47K5", "47.5k", "the wiper's resistor to the treble capacitor"), "CP": ("KEMET", "C317C122F2G5TA", "C0G (GoldMax 300), 1%, 200 V, 5.08 mm (sheet C1049)", "the treble capacitor, 1.2 nF, to the inverting input"),
    "RPI1": yr1("10K", "10.0k", "the unity inverter's input"), "RPI2": yr1("10K", "10.0k", "the unity inverter's feedback"),
    # ---- HALL: analog three-spring reverb (Accutronics 9EB3C1B, OPA2134 driver RD, OPA1655 recovery RR, dual B10K pot -> SHQ pvi)
    "RDV1": mfr("10K", "HALL reverb send divider from SHP (pbx), top"), "RDV2": mfr("7K5", "HALL reverb send divider, bottom"),
    "CSD1": fg("FG28C0G2A103JRT06", "reverb driver 150 Hz Sallen-Key high-pass, first 10 nF"), "CSD2": fg("FG28C0G2A103JRT06", "reverb driver 150 Hz Sallen-Key high-pass, second 10 nF"),
    "RSD1": mfr("68K1", "reverb driver Sallen-Key high-pass feedback leg"), "RSD2": mfr("158K", "reverb driver Sallen-Key high-pass ground leg"),
    "RSDF": mfr("3K32", "reverb driver pre-emphasis feedback"), "RSDG": mfr("1K", "reverb driver pre-emphasis gain leg"),
    "CSDG": r82("R82EC3100AA70J", 100, "reverb driver pre-emphasis 100 nF"),
    "RRDS": mfr("47R", "reverb driver build-out into 9EB3C1B input coil (127 mH / 58 ohm)"),
    "RRLD": mfr("332K", "reverb tank output coil load (409 mH / 200 ohm)"),
    "RRG": mfr("110R", "reverb recovery (OPA1655) gain leg to ground"),
    "RRF": mfr("8K45", "reverb recovery de-emphasis upper pole"), "CRF": fg("FG28C0G2A272JNT06", "reverb recovery de-emphasis upper pole, 2.7 nF"),
    "RRL": mfr("35K7", "reverb recovery de-emphasis lower pole"), "CRL": r82("R82EC2120AA50J", 100, "reverb recovery de-emphasis lower pole, 12 nF"),
    "CRV": mkp4("MKP4D044706D00", "13 x 24 x 31.5 mm, 27.5 mm pitch", "reverb recovery output coupling, 4.7 uF"),
    "RREVS": mfr("499R", "reverb return series resistor ahead of dual-gang HALL pot"),
    "RREV2": ("Alpha (Taiwan)", "RV16AF-10-15R1-B10K (dual gang B10K)", "16 mm dual-gang conductive/carbon pot, 10k linear (taper B), 20 %, 2 ohm ends", "HALL pot gang 2: shunts reverb return node (rvt) to ground at HALL = 0 (-120.6 dB off-isolation with gang 1)"),
    "RREV1A": ("Alpha (Taiwan)", "(the same dual-gang pot)", "", "HALL pot gang 1: top lug (rvt) to wiper (rvw)"),
    "RREV1B": ("Alpha (Taiwan)", "(the same dual-gang pot)", "", "HALL pot gang 1: wiper (rvw) to ground"),
    "RREVP": mfr("1M", "HALL wiper pull-down to ground (keeps wiper referenced if pot opens)"),
    "RMXR": yr1("10K", "10.0k", "reverb return mix resistor into SHQ's virtual ground (pvi), unity with RPI2"),
    # ---- Master and the pair
    "RTH3": mfr("4K7"), "C4": r82("R82DC4100AA60J", 63, "11.9 V DC"), "R4": mfr("4K7"),
    "RMS": ("TE Connectivity (Neohm)", "YR1B42K2CC", "42.2k, 0.1%, 15 ppm, 1/4 W (sold by Arrow and RS)", "ahead of SUMME's level module's top lug (as RVS); 29.4k until its table was eased at the top (2026-12-24)"),
    "RM1": (P11, "P11A module on SUMME's shaft, specific taper of its own (DESIGN table SUMME level module), 57.5k", P11_RATING, "SUMME's level divider (as LAUT's): RM1 the top lug to the wiper (RMS ahead of the lug), RM2 the wiper to ground"),
    "RM2": (P11, "(the same module)", "", "SUMME's level module, wiper to the CCW (ground) lug"),

    "RMM1": (P11, "P11A module on SUMME's shaft, specific taper with a conductive land joined to its CW lug over 2-100 % (DESIGN table LAUT / SUMME mute module), 100k", P11_RATING, "SUMME's mute (2026-12-14, replacing the J113s and their DAC, and the makeup stage's 100k input bias it was): a divider from the level module's wiper (the CW lug) to ground; its wiper is the makeup stage's input"),
    "RMM2": (P11, "(the same module)", "", "SUMME's mute module, wiper to the CCW (ground) lug: 1 - (1 - SUMME / 0.2)^3 of the track, its 2 ohm end at 0"),
    "RSTP": mfr("7K5", "(R042) MK into the pair's gate 1, DC-coupled: the gate's conduction current returns to the op-amp"), "RL1B": mfr("84K5", "the gate's load to ground (R153)"),
    "RDA": mfr("22K", "drain 1"), "RDB": mfr("22K", "drain 2"),
    # (2026-12-16) the pair's rails filtered, each through 100 ohm with 220 uF to ground (7.2 Hz)
    "RVPF": mfr("100R", "the pair's + rail filter (RDA / RDB feed)"), "CVPF": ("Panasonic", "EEU-FR1H221", "220 uF, 50 V, 105 C", "the pair's + rail filter (15 V DC)"),
    "RVNF": mfr("100R", "the pair's - rail filter (RTL feed)"), "CVNF": ("Panasonic", "EEU-FR1H221", "220 uF, 50 V, 105 C", "the pair's - rail filter (-15 V DC: its + lead to ground)"),
    "RTL": mfr("30K", "tail"), "CCMP": fg("FG28C0G2A221JNT06", "loop compensation (9.4 V DC)"),
    "C6": r82("R82DC4100AA60J", 63, "9.4 V DC"), "RPIN": mfr("47K"),
    # (pairdc round 4) the reference: the drains' common mode (rhythm._ref(); DESIGN.md "No servo"); the fast start is gone
    "RRFA": mfr("2M2", "the reference: drain 1's 2.2M into CRFA (the drains' common mode, 0.11 s)"),
    "RRFB": mfr("2M2", "the reference: drain 2's 2.2M into CRFA"),
    "CRFA": ("KEMET", "R82EC3100AA70J", "PET film, 5%, 100 V, 5 mm", "the reference's 0.1 uF (with 2.2M || 2.2M: 0.11 s); 9.4 V DC"),
    "JB3A": ("InterFET", "PN4393", "N-JFET, TO-92 (1 source, 2 drain, 3 gate), rDS(on) 100 ohm max, Vgs(off) -0.5..-3 V, IDSS 5 mA min, Crss 3.5 pF max at -5 V, IGSS 0.1 nA max at 25 C and 0.2 uA max at 150 C, V(BR)GSS -40 V (IF35060.R00, December 2018); this maker's only: Central's PN4393 may leak 0.2 uA at 100 C already, and the mute then clicks in a hot amp", "(softsw, B3, the mute) the pair's input path held at ground at d3b while the amp is muted: against RTH3's 4.7k; gate at -15 V through RB3G (off) unless the protection's VO617A-3 pulls it to ground"),
    "JB3B": ("InterFET", "PN4393", "as JB3A", "(softsw, B3) the same at mw, against R4"),
    "JB3D": ("InterFET", "PN4393", "as JB3A", "(combo-ss, the mute's depth) the same at SUMME's level wiper mv, the makeup's input through SUMME's mute module: the last active stage before the pair is muted at its input, so its own power-off excursion is not shaped by the shunt"),
    "JB3C": ("InterFET", "PN4393", "as JB3A", "(combo-ss, the mute's depth) the same at Q2's gate g2 (100k to ground): the front end cannot rail while muted; with JB3D the muted speaker is under the power-event bar with a hot DI at +12 dB, everything 10, the shunts at 153 ohm (Vishay 70232: +0.7 %/C, 100 C)"),
    "RB3G": mfr("1M", "(softsw, B3) the PN4393s' gate resistor to the -15 V supply (off), at gb3e, ahead of RB3S: the gates rest at 0 V while muted"),
    "RB3S": mfr("6K81", "(combo-ss) from the VO617A-3 to the gates gb3 (JB3A, JB3B, JJK): the mute's edge, 1.5 ms with CB3G: slow enough for the click bar at the PN4393's most capacitance, fast enough for a loud note at its least VGS(off)"),
    "CB3G": r82("R82DC3220AA60J", 63, "(softsw, B3) the PN4393s' gate capacitor: they let go over 0.22 s once the hold drops, all of it under the mute"),
    "RB3X": mfr("3M3", "(combo-ss, the mute's depth) JB3C / JB3D's gate resistor from gb3 (no DC load: their gates reach gb3's level)"),
    "CB3X": ("KEMET", "R82EC2470AA60J", "PET film, 5%, 100 V, 5 mm", "(combo-ss) JB3C / JB3D's gate capacitor: 155 ms behind gb3, so they move after JB3A / JB3B, slowly (their gate charge clicked on gb3 directly)"),
    "RDP": mfr("5K6"), "RDM": mfr("5K6"),
    "RDG": mfr("7K87", "(L, 2026-12-16) the loop's difference amplifier (an OPA2197 half): gain 7.87k / 5.6k (DESIGN's R2)"),
    "RDF": mfr("7K87", "(L) the loop's difference amplifier's feedback resistor, from the tap (lpo)"),
    # ---- the global feedback, TIEF's depth network, Presence gang A
    "RNF": mfr("28K", "global feedback, from the tap (L: refitted to the tap's level, 0.2851 of the old speaker voltage)"), "RFB": mfr("5K23", "(L) refitted"),
    "CFB": ("KEMET", "R82DC4100AA60J + R82DC3330AA60J", "PET film, 5%, 63 V, 5 mm", "the feedback's DC block (a closed-loop subsonic): 1.33 uF as 1.0 uF + 0.33 uF in parallel (L, refitted; R82 comes in E6 values, KEMET F3101_R82 Table 1)"),
    "CFBT": ("KEMET", "R82DC4150AA60J + R82EC2680AA60J", "PET film, 5%, 63 / 100 V, 5 mm", "TIEF's 1.568 uF (1.5 uF + 68 nF in parallel; R82 is E6, KEMET F3101_R82 Table 1), through its second contact (L, refitted)"),
    "RDEEP": mfr("20K5", "TIEF's depth network, shorted by TIEF's third contact when out (L, refitted)"),
    "CDEEP": r82("R82EC2330AA50J", 100, "TIEF's depth network (L, refitted: 33 nF)"),
    # ---- (L) after the loop: the tap -> RKA / RKB -> the Sallen-Key high-pass (20 Hz, Q 0.71) -> the LM3886 at 1 + RLF / RLG = 3.21, its
    # noise gain raised above the band by RNC + CNC between its inputs (R1, the ruling 2026-12-16; TI SNOA486B input lead-lag)
    "RKA": mfr("1K00", "(L) the tap's divider, top (the Sallen-Key's source: 972 ohm with RKB)"), "RKB": mfr("34K8", "(L) the tap's divider, bottom (0.972 of the tap)"),
    "CK1": r82("R82DC3330AA60J", 63, "(L) the Sallen-Key's first 0.33 uF"), "CK2": r82("R82DC3330AA60J", 63, "(L) the Sallen-Key's second 0.33 uF"),
    "RK1": mfr("16K5", "(L) the Sallen-Key's resistor to its output"), "RK2": mfr("34K", "(L) the Sallen-Key's resistor to ground"),
    "RLF": mfr("2K74", "(L) the LM3886's feedback resistor: signal gain 1 + 2.74k / 1.24k = 3.21, near RLP so the bias current cancels; above the band the noise gain is RNC / CNC's (21.2), SNAS091C's 10 or more"),
    "RLG": mfr("1K24", "(L) the LM3886's gain resistor, returned through CLG"),
    "ROI": (Y, "MFR-25FBF52-2M2 + MFR-25FBF52-470K", "2.2M + 470k, 1%, 1/4 W, 250 V, in series", "TR-OUT's wiper into the foot of the LM3886's feedback divider: +/-15.4 mV at the output"),
    "RLP": mfr("2K7", "(L) the data sheet's RB, in series with the LM3886's + input (SNAS091C application note 5: no current into the pin at power-down, when its rails are below 1.5 V and the Sallen-Key's are not); with RNC it sets the noise gain above the band"),
    "RNC": mfr("634R", "(L) input lead-lag: in series with CNC between the LM3886's + and - inputs (TI SNOA486B AN-1604; SBOA528): 1 / beta 21.2 above 30.6 kHz"),
    "CNC": ("KEMET", "C317C822F2G5TA", "C0G (GoldMax 300), 1%, 200 V, 5.08 mm", "(L) input lead-lag, 8.2 nF, with RNC (KEMET C1049 GoldMax C0G): lm3886_stability.py has the phase margins"),
    "CLG": ("Nichicon", "UES1H101MHM", "bipolar (non-polar) electrolytic, 100 uF, 20%, 50 V", "(L) RLG's return: DC gain 1 (the LM3886's offset is not multiplied), 0.80 Hz; millivolts across it"),
    "CPR": ("KEMET", "C322C104F1G5TA", "C0G (GoldMax 300), 1%, 100 V, 5.08 mm (sheet C1049)", "Presence gang A's 0.1 uF"),
    "RPRS": yr1("49R9", "49.9 ohm", "Presence gang A's series resistor (L, refitted; the 10k module as built)"),
    "RPR": (P11, "P11A module, 10k, specific taper (made to order: hardware/BOM.md's table)", P11_RATING, "PRÄSENZ's gang A: a rheostat (wiper to its CW end) behind RPRS; its track the v0.5 final law (sqrt(R^2 + 60^2), R the PCHIP through 10.047k / 6.047k / 2.047k / 1.366k / 0 at 0 / 2.5 / 5 / 7.5 / 10) less 57.6 + 2 ohm; worst 0.84 V across it"),
    # ---- Sag
    "RSF": mfr("2K", "the sense filter, 2 ms"), "CSF": r82("R82DC4100AA60J", 63),
    "RRS": mfr("100K", "the reservoir's recovery"), "CRS": r82("R82DC4100AA60J", 63, "the reservoir (as built, blocks.sag_reservoir: returned to Vr, 6.0 V, not ground)"),
}

# netlist resistors whose value is a switch contact's model; the real part's value (ohms)
SWITCHED = {"RS1T": (100e3, "the 100k bleed; 1 ohm in the netlist = TIEF's first contact closed across it")}

# model artefacts -> the real parts they stand for (names: every netlist element of the group)
_M = lambda nm: (f"B{nm}", f"B{nm}I", f"B{nm}W", f"C{nm}", f"R{nm}X")   # an op-amp macro: output, integrator source, anti-wind-up, 1 nF integrator cap, and (2026-12-17, aol.py) its a0 leak
O197 = "half of an OPA2197ID (TI, 36 V rail-to-rail in/out, SOIC-8) on the 18 V supply"
MODEL_ONLY = [
    (("DG1", "DG2"), "the BAV199 (Protection row): its two diodes antiparallel between the follower's input node and the guard node"),
    (("DGR1", "DGR2"), "the BAV99 (Protection row): the guard node to the small-signal op-amps' +/-15 V"),
    (("VCC15", "VEE15"), "the small-signal op-amps' +/-15 V supply (the input follower and the clamps' guard clamp)"),
    (_M("BUFI"), "the input follower ahead of Q1 (v0.5, the onset fold: Q1's gate DC-coupled through 100R, so a hot pick's gate current charges no capacitor): an OPA1655DR (TI, FET-input single, SOIC-8) on +/-15 V: the Op-amps row"),
    (_M("BUF1"), "Q1's follower: " + O197),
    (_M("BUF3"), "Q3's follower: " + O197),
    (_M("BUFD"), "the Drive stage's follower: " + O197),
    (_M("BD2") + _M("BRF"), "the LM3886 difference stage's two buffers (drain 2 and the drains' common mode): one OPA2197ID, both halves, 18 V"),
    (_M("BLMK"), "the limiter's x11.54 makeup amp: half of an OPA2197ID on +18 / -15 V (2026-12-16; its output rests at 2.77 V)"),
    (("BLMR",), "the makeup's rest (2.77 V) follower: " + O197),
    (_M("LPO") + _M("BSK"), "(L) the loop's difference amplifier on the pair's buffered drains (gain 7.87k / 5.6k; its output the tap) and the Sallen-Key after the tap's divider: one OPA2197ID, both halves, on +18 / -15 V"),
    (_M("OUT"), "the LM3886T/NOPB (TI, bare-tab TO-220-11, on aluminum nitride) power amp, (L) outside the global loop: non-inverting at 1 + 2.74k / 1.24k = 3.21 after the Sallen-Key, RNC + CNC between its inputs; +/-30 V unregulated rails, clipping 3 V inside them"),
    (_M("CLA") + _M("CLW"), "Clip's drive: two OPA2197 followers on +/-15 V (one OPA2197ID; 2026-12-14 option (b): the return's x4.67 multiplies their offsets, at most 100 uV each against the OPA2134's 2 mV): CLA ahead of CLIP-D and CLIP-X's clean lug, CLW CLIP-D's wiper's; the summing node drives Rs itself (rails at +/-14.5 V as modelled)"),
    (_M("CLR") + _M("CRW"), "Clip's return (CLIP-R): an OPA2197 half non-inverting on the LED node (CLR) and its module's wiper follower (CRW): one OPA2197ID, +/-15 V"),
    (_M("CLX"), "CLIP-X's wiper stage (x1.006407): an OPA2197 half on +/-15 V"),
    (_M("CO"), "Clip's output stage: the return plus vref (four 10k): it must swing 0..18 V (its output rests at 12.9 V): an OPA2197 half on +18 / -15 V, not the +/-15 V OPA2134 class (2026-12-15: in the netlist as its parts, rhythm.py RCOA / RCOB / RCOF / RCOG and the CO macro. Its heaviest load is RTH1's 6.8k with the 20k feedback pair, about 5.1k: SBOS737C's typical swing from the rail there is about 0.18 V, so on the 17.9 V supply it tops out about 0.16 V under BUF1 (b1 17.80 V, b1c 17.63 V at 1.0 V in, Clip 0); its lowest output 0.99 V at 3.0 V in. The ruling: its supply becomes the headroom rail vhr, about +24 V to ground, on lmk15)"),
    (_M("SBF") + _M("SBV"), "the LEDs' bias: SUMME-B's follower (SBF) and the strings' return follower after the 10k / 1 uF glide (SBV): one OPA2134PA, +/-15 V"),
    (("VSREF",), "an LM4040C20ILPR 2.048 V shunt reference (TI, TO-92, 0.5%), its cathode grounded, its anode at -2.048 V fed from -15 V through 10k (1.3 mA)"),
    (("BBLD",), "the Drive blend (hardware/spice/blocks.py blend(), rhythm.py discrete=1; DESIGN \"ANTRIEB on plain pots\"): CRF1 / RRF1 and CRFD / RRFD turned round into 0.33 s C-R high-passes about the blend's own +2.1 V rest (75.0k / 10.0k from the 18 V, 100 uF, the follower BRB); the clean one into an OPA2197 follower, the Drive one as the input network of an OPA2197 inverter whose gain DRV-O sets (a 10k P11A divider between its output and the reference: 1.15M + 4.78k from the output, 3.16M + 15.0k from DRV-O's wiper, x0.847-1.155, a land below ANTRIEB 7.13); the pan, DRV-B (a 10k P11A divider, a land from ANTRIEB 6.70), between the two outputs, its wiper into a third OPA2197 follower; all of them on +18 / -15 V, resting at +4 V: see EXTRA (2026-12-16, ANTRIEB on plain pots)"),
    (("RTQ1A", "RTQ1B", "RTQ2A", "RTQ2B", "RTQ3A", "RTQ3B"), "TR-Q1, TR-Q2 and TR-Q3 (Bourns 3296W-1-104LF, EXTRA): each trimmer's two legs from +15 V and -15 V to its wiper, centred for the card's part"),
    (("ROTA", "ROTB"), "TR-OUT (Bourns 3296W-1-104LF, EXTRA): the output's offset trimmer, its two legs from +15 V and -15 V to the wiper, in the middle with no offset in the deck"),
    (("BLREF",), "the limiter's 9 V mid-rail reference: its divider (RLR1 / RLR2, CLRD) into an OPA2197 half"),
    (("BREC",), "the limiter's precision full-wave rectifier about the makeup's rest (blocks.py limiter_rect()): two OPA2197 halves on +18 / -15 V, two 1N4148: an inverting half-wave stage (10k / 10k) and a summer (the makeup's output through 20.0k, the half-wave through 10k, 38.3k feedback: x 1.915; 130k from the 18 V supply takes the rest off its output); 1 % parts: the offset they leave (up to 80 mV) is inside the gate-rest trim"),
    (("BLSB",), "the detector's buffer: " + O197),
    (("BLVC",), "the limiter's control amp (blocks.py control_amp()): Vc = 0.7 (env - Vth) - Voff as a 0.1% difference amplifier (28.0k / 19.6k; its + side's 19.6k from the gate-rest trim's follower, Vq = 16.64 V - Voff, a 10k 25-turn trimmer between 12.1k and 73.2k from the 18 V supply) on an OPA2197 follower of the threshold's 10k / 1 uF glide, then 1k to the gate network, held within -(Voff + 0.9)..0 V of the reference by two precision clamps (OPA2197 ideal diodes with 1N4148; the lower one's reference Vq - 0.9494 x 9 V from a unity difference amp, 16.9k / 17.8k): six OPA2197 halves on 18 V; Voff 1.6 V for the card's part, set per unit (DESIGN, Calibration): see EXTRA"),
    (("VTHA",), "the threshold amp (blocks.py threshold_amp()): an OPA2197 half on 18 V, + input at Vp = 10.91 V (10.0k / 15.4k from the 18 V supply, 1 uF); Rf 100k from its output to its - input, Rg 1.21M + 143k from there to ground, Rx 249k + 1.24k from there to DRV-T's wiper (a 10k P11A divider across the 9 V reference and ground, its share from the reference lug the threshold law's, raise and hold in the one track): vth = Rf (Vp / Rg + (Vp - Vx) / (Rx + Rth)), output Vp + vth, ratiometric to the 18 V supply: see EXTRA (2026-12-16, ANTRIEB on plain pots)"),
    (("RTD1", "RTD2"), "the Drive stage's +0.7 V gate-return bias: TR-D, a 25-turn trimmer between 48.7k to +15 V and 53.6k to -15 V, set per unit (DESIGN, Calibration; 2026-12-16); the netlist's two legs are the trimmer at its nominal setting (0.7 V) with each resistor"),
    (_M("SHB"), "the bass shelf's op-amp: an OPA2197 half on +18 / -15 V (2026-12-16, the op-amp headroom check; was an OPA2134 on +/-15 V), AC-coupled (v0.5 final), its swing -14.98 / +17.98 V as modelled"),
    (_M("SHP") + _M("SHQ"), "Presence gang B's op-amps: the Baxandall treble stage (SHP, inverting) and the unity inverter after it (SHQ): two OPA2197 halves on +18 / -15 V (2026-12-16, the op-amp headroom check; were one OPA2134PA on +/-15 V) about 0 V (AC-coupled after the bass shelf)"),
    (_M("RD"), "HALL reverb driver: half of an OPA2134PA on +/-15 V driving the 9EB3C1B input coil through RRDS (47 ohm)"),
    (_M("RR"), "HALL reverb recovery: an OPA1655DR (TI, FET-input single, SOIC-8) on +/-15 V recovering the 9EB3C1B output coil (low noise into high source impedance)"),
    (("LTKI", "RTKI", "LTKO", "RTKO", "VTK"), "Accutronics Type 9 three-spring reverb tank (9EB3C1B, EXTRA): input coil 127 mH / 58 ohm, output coil 409 mH / 200 ohm, long decay"),
    (_M("K3INV") + _M("K3FOL"), "C3's inverter (w = -v_d) and Clip's module's wiper follower (on CS3's bottom): one OPA2197ID on +18 / -15 V"),
    (_M("K3SUM") + _M("MK"), "C3's summer (s = 1/2, into CTBR) and MK, C3's make-up: the x2 ahead of the power amp (RMKF / RMKG 4.99k, the pair ruling; 2026-12-17, R108: K3X2 and the OPA2140 follower gone): the summer an OPA140AID (2026-12-24, R165: its hiss), MK an OPA2197 half, on +18 / -15 V"),
    (("BJACK",), "the REC / AMP jacks' divider (19.1k over 1k: a plain 1/20; v0.5 final moved Clip's makeup ahead of the power amp, BMK) and the jack buffer: see EXTRA"),
    (("VSPK",), "a zero-volt probe that senses the speaker's current: in the hardware the 0.1 ohm sense resistor in the speaker's return (EXTRA)"),
    (("BSNS",), "Sag's sense (blocks.py sag_sense()): 0.1 ohm (MR3FTR100) in the speaker's return into a precision full-wave rectifier at gain 10 (1 V/A): two OPA2197 halves on +/-15 V, two 1N4148, five 0.1% resistors (1k, 1k, 2k, 1k, 20k): see EXTRA"),
    (("BTG",), "Sag's soft limiter, frac x 8.47 V tanh(42.35 ohm x i / 8.47 V) (blocks.py sag_tanh()): an SSM2212RZ matched NPN long-tailed pair driven by -115k / 453k of the sense (k = 10 VT at 20 C), its tail frac x 85.0 uA from an LM4040C25 2.5 V reference on the -15 V rail through DURCHHANG's 100k specific-taper P11A module (its v0.5-final table, no switch) into a 2N3904 Darlington sink held by an OPA2197 half through 49.9k / 10k (its output 6 x the junctions above -15 V), 100k across the second base-emitter (29.4k); both collectors into one OPA2197 transimpedance stage (100k / 100k, 0.1%) referenced to Vr = 6.0 V (18 V / 3, an OPA2197 follower). Four OPA2197 halves (three on +/-15 V or +18 / -15 V, the Vr buffer on 18 V). Its tanh slope moves with VT: +7.4 / -7.0 % over 0-40 C (calibrated at 20 C): see EXTRA"),
    (("BAS",), "Sag's reservoir charge (blocks.py sag_reservoir()): an op-amp ideal diode (OPA2197 half on +18 / -15 V, 1N4148 in its loop) through 33k (MFR-25FBF52-33K); the reservoir (CRS) returns to Vr, buffered by another OPA2197 half"),
    (("BVP", "BVN", "VP", "VN"), "the pair's +/-15 V regulators (LM317AT/NOPB, LM337KCSE3; 249 ohm / 2.74k set resistors), Sag's droop injected at the foot of their 2.74k (blocks.py sag_reservoir()): two OPA2197 halves on +/-15 V as 0.1% difference amplifiers on (reservoir - Vr), x1.0 (10.0k / 10.0k) for the LM337 and x-11/30 (102k / 37.4k) for the LM317; their adjust bypass returns to that foot, not ground (VP / VN: Sag 0)"),
    (("VDD",), "the 18 V preamp supply: an LM317AT/NOPB (the A grade, VREF 1.225-1.270 V, TI SNVSAC2A) from the + reservoir (249 ohm / 3.32k: 17.9 V; 17.24-18.88 V at worst tolerance)"),
    (("VHR",), "the headroom rail (2026-12-16): an LM317AT/NOPB from the + reservoir, beside the 18 V (249 ohm / 4.02k: 21.5 V; 20.61-22.60 V at worst tolerance), for op-amps that pass a JFET drain's full swing to ground by DC (BUF1, BUF3, BUFD), not for AC-coupled stages that swing about their own rest (CO and the blend: +18 / -15 V about +2.1 V)"),
    (("VRN",), "the headroom rail's -2.5 V return (2026-12-23, R102): an LM4040C25 from ground down, fed 1.0k from -15 V, 100 uF across it (Supply), so a drain follower's output at the bottom of its swing stays 2.6 V off its lower knee"),
    (("VPRT",), "(power05) the speaker protection's timing node at rest (20.0 V: 100k from the hold-up reservoir into 22 uF, held by the switch driver's BZX79C18); its parts are in EXTRA (\"Protection\") and in the real-supply netlist (supply.protection())"),
    (("VIN",), "the test signal (the guitar at the input jack)"),
    (("RSPK", "LSPK", "RESP", "LCES", "CMES"), "the speaker: a 12-inch guitar driver (Re 6.4 ohm, Le 0.6 mH, its 85 Hz resonance as 53 ohm || 19.9 mH || 176 uF); external, or the optional internal load in EXTRA"),
    (("RFBT",), "TIEF's second contact (1 ohm closed: TIEF out; 1 G open: TIEF in, CFBT in series with the DC block)"),
]

# ---- (2026-12-14) the op-amp packages and the decoupling row, computed so they cannot drift from the circuit
# Every op-amp half the hardware has, with its rails. A package's two halves share its supply pins, so halves are packed by part and
# rails; the Op-amps rows and the decoupling count both come from this list. Rails: "VHR/-2.5" = the headroom rail over its -2.5 V return (R102, 2026-12-23), "18" = the 18 V supply alone (V- at ground),
# "+18/-15", "+/-15". (The netlist's macros are in MODEL_ONLY; the cab simulator, gang C and the jack buffer are off-netlist.)
OPAMP_HALVES = [
    # OPA2197ID
    *[("OPA2197ID", "VHR/-2.5", n) for n in ("BUF1", "BUF3", "BUFD", "the threshold amp (VTHA)", "the control amp's glide follower")],
    *[("OPA2197ID", "18", n) for n in ("BD2", "BRF", "the makeup's rest (BLMR)", "the 9 V reference (BLREF)",
                                         "the control amp (BLVC)",
                                         "BLVC's -2.5 V clamp", "BLVC's 0 V clamp", "Sag's Vr buffer",
                                         "the limiter gate-rest trim's follower (K1)", "the lower clamp's difference amp (K1)")],
    *[("OPA2197ID", "+18/-15", n) for n in ("the blend's clean follower (BN1)", "the blend's rest follower (BRB)", "the blend's Drive inverter (BN2)", "the blend's pan follower (BN3)", "the loop's difference amplifier (LPO)", "the post-loop Sallen-Key (BSK)", "the limiter's makeup (BLMK)", "the envelope's follower (BLSB)", "the detector's half-wave stage (BREC)", "the detector's summer (BREC)",
                                              "the bass shelf (SHB)", "Presence gang B's treble stage (SHP)", "gang B's inverter (SHQ)",
                                              "Clip's output stage (CO)", "C3's inverter (K3INV)", "C3's follower (K3FOL)", "C3's make-up x2 (MK)",
                                              "Sag's transimpedance stage (BTG)", "Sag's ideal diode (BAS)",
                                              "Sag's reservoir buffer")],
    *[("OPA2197ID", "+/-15", n) for n in ("Clip's drive follower (CLA)", "CLIP-D's wiper follower (CLW)", "Clip's return (CLR)", "CLIP-R's wiper follower (CRW)", "CLIP-X's wiper stage (CLX)",
                                            "Sag's sense rectifier (BSNS)", "BSNS's summer", "Sag's limiter input stage (BTG)", "Sag's tail sink (BTG)",
                                            "the LM337's injection (BVN)", "the LM317's injection (BVP)")],
    # OPA2134PA (the Op-amps row)
    *[("OPA2134PA", "+/-15", n) for n in ("the LEDs' bias: SUMME-B's follower (SBF)", "the strings' return follower (SBV)", "reverb driver (RD)", "the jack buffer", "the cab simulator's high-pass", "its inverter",
                                            "its band-pass 1", "its band-pass 2", "its summer", "its low-pass 1", "its low-pass 2",
                                            "gang C's tilt stage", "gang C's inverter")],
]
def opamp_packages(part, halves=OPAMP_HALVES):
    """{rails: (packages, [halves])} for one op-amp part: two halves a package, never mixing rails"""
    out = {}
    for pt, r, n in halves:
        if pt == part: out.setdefault(r, []).append(n)
    return {r: ((len(ns) + 1) // 2, ns) for r, ns in out.items()}
def opamp_row(group, part, mfr_, rating):
    pk = opamp_packages(part); q = sum(v[0] for v in pk.values()); h = sum(len(v[1]) for v in pk.values())
    what = f"{h} halves in {q} packages (two halves a package, packed by rails; {2 * q - h} spare): " + "; ".join(
        f"{r} V ({len(ns)}): " + ", ".join(ns) for r, (_, ns) in pk.items()) + " (bom_parts.py OPAMP_HALVES)"
    return (group, q, mfr_, part, rating, what)
# decoupled supply pins (a 100 nF each, ground pins excluded) by part and rails, with the data sheet that gives the pins
SUPPLY_PINS = {
    "OPA2197ID": ({"VHR/-2.5": 2, "18": 1, "+18/-15": 2, "+/-15": 2}, "TI SBOS737C: V+ pin 8, V- pin 4; section 10.1: a single bypass capacitor from V+ to ground for single-supply use"),
    "OPA2134PA": ({"+/-15": 2}, "TI OPA2134: V+ pin 8, V- pin 4"),
    "OPA140AID": ({"+18/-15": 2}, "TI SBOS498F (the OPA140 single, SOIC-8): V+ pin 7, V- pin 4"),
    "OPA1655DR": ({"+/-15": 2}, "TI SBOS901C (the OPA1655 single, SOIC-8): V+ pin 7, V- pin 4"),
}
# the other ICs with supply pins: (part, rails, quantity, which); the op-amps come from OPAMP_HALVES
SUPPLIED_ICS = [
    ("OPA1655DR", "+/-15", 2, "the input follower (BUFI) and HALL reverb recovery (RR)"),
    ("OPA140AID", "+18/-15", 1, "C3's summer (K3SUM)"),
]
def decoupling():
    """(count, breakdown): one 100 nF per decoupled supply pin"""
    n, parts = 0, []
    for part in ("OPA2197ID", "OPA2134PA"):
        for r, (q, _) in opamp_packages(part).items():
            k = q * SUPPLY_PINS[part][0][r]; n += k; parts.append(f"{q} {part} on {r} V x {SUPPLY_PINS[part][0][r]}")
    for part, r, q, _ in SUPPLIED_ICS:
        k = q * SUPPLY_PINS[part][0][r]; n += k; parts.append(f"{q} {part} on {r} V x {SUPPLY_PINS[part][0][r]}")
    return n, parts

# parts not in the netlist: (group, qty, manufacturer, part number, rating, what and where)
EXTRA = [
    # ---- mains and the unregulated rails
    ("Supply", 1, "Antek", "AN-2225", "toroid, 200 VA, 115 / 230 V primaries, 2 x 25 V; its test sheet: 26.1 V at no load at 120 V, 25.6 V at 3.6 A, 24.8 V at 7.7 A (secondaries in parallel)", "the LM3886's rails (2026-12-16; was a Hammond 1182N22, whose 22 V is a full-load figure: 23.85 V at no load at 117 V): +/-35.2 V at rest at 120 V, +39.04 / -39.11 V crest at 132 V (78.1 V total against the LM3886's 84 V with signal; the open-circuit bound 2 x 40.6 = 81.2 V). Substitution window, in the model's terms (supply.py XFMRS): no-load 25.8-26.3 V at 120 V and the paralleled windings' resistance (secondary / 2 + the primary referred) 0.12-0.20 ohm; a '2 x 25 V' toroid from another maker can sit several volts away (Talema 0160P2-2-025: 28.5 V at 120 V, over the 84 V at 132 V), so check its no-load figure, not its rating. Antek's sheet gives no insulation class, no temperature rise and no thermal fuse: the winding is held to class A's limits, 100 C in normal use and 150 C at an overload, by the thermal cutoff (R163) [RWA, RWB: its windings]"),
    ("Supply", 1, "Schurter", "DD11.0114.1111", "IEC C14 inlet, 10 A 250 VAC, 5x20 fuse holder, 2-pole lit switch", "mains inlet, fuse and power switch [not in the netlist]"),
    ("Supply", 1, "Littelfuse", "021806.3MXP", "5x20 mm, 6.3 A time-lag (T6.3AL250V), 250 V, nominal melting I2t 198.5 A2s (218 series sheet, revised BA.08/26/20)", "F1, in the live lead ahead of everything, in the inlet's holder (2026-12-24; was T4A, which rested on a soft start the amp does not have): 1.4 A rms at 132 V with a continuous full-power sine; the worst switch-on, the core's magnetizing bound included, is 26 % of its melting I2t, which it stands 20,000 times: verify/mains_side.py, DESIGN \"The mains side\". At 230 V: 0218004.MXP [not in the netlist]"),
    ("Supply", 2, "Littelfuse", "0218005.MXP", "5x20 mm, 5 A time-lag (T5AL250V), 250 V, nominal melting I2t 111 A2s (218 series sheet, revised BA.08/26/20)", "F2, F3: one in a lead of each secondary, ahead of the bridge (2026-12-24): 3.1 A rms at 132 V with a continuous full-power sine, 4.3 A with a 4 ohm speaker by mistake; the worst switch-on 31 %, which they stand 5,000 times; a shorted reservoir or bridge opens them in 14 to 32 ms [not in the netlist]"),
    ("Supply", 2, "Schurter", "0031.8201", "OGN, open 5x20 fuse holder, solder pins, 10 A 250 VAC", "F2's and F3's holders [not in the netlist]"),
    ("Supply", 4, "Vishay", "AC10000001208JAB00", "1.2 ohm, 5 %, 10 W at 40 C (8.4 W at 70 C), cemented wirewound (AC series, doc 28730)", "(2026-12-24) in each secondary two of these and one 1.3 ohm in parallel (0.4105 ohm), after its fuse and ahead of the bridge: they hold down the charging pulses, so the winding, the fuses and the LM3886 run cooler. The three take at most 6.2 W playing (4 ohm by mistake); with any one open the other two still stay within their rating (verify/mains_side.py). They run hot: clear of the board and the wiring, in the air stream [RXA1, RXA2, RXB1, RXB2]"),
    ("Supply", 2, "Vishay", "AC10000001308JAC00", "1.3 ohm, 5 %, 10 W at 40 C (8.4 W at 70 C), cemented wirewound (AC series, doc 28730)", "(2026-12-24) the third in each secondary [RXA3, RXB3]"),
    ("Supply", 1, "SCHOTT", "SF94R0", "SEFUSE thermal cutoff, does not reset: opens at 94 +/-2 C (rated functioning temperature 99 C), may sit at 84 C for a week at its rated current, 15 A 250 VAC (SEFUSE catalog, 2026)", "TCO, clamped to the transformer's surface under an insulating sleeve, in the primary's live lead before the two primaries part (2026-12-24): what no fuse opens for, a slow overload; open before a winding passes 150 C (class A at an overload: the transformer's sheet names no class). Crimped, not soldered beside its body: solder heat opens it [not in the netlist]"),
    ("Supply", 1, "Vishay", "GBU8D-E3/51", "bridge, 8 A, 200 V, 200 A surge", "rectifies both secondaries into the +/-30 V rails [DBR1, DBR2, DBR3, DBR4]"),
    ("Supply", 2, "Cornell Dubilier", "381LQ682M063K042", "6800 uF, 63 V, 105 C, 3.60 A ripple at 120 Hz / 105 C, 30 x 40 mm snap-in", "the reservoirs, one per rail (CDE 381LQ sheet). (2026-12-25) 4700 -> 6800 uF: with the windings at 100 C and +10 %, 108 V and the capacitor at -20 %, a 40 ms loss in loud play must not reach P1's level (5600 uF misses it by 0.2 V). Voltage: 39.1 V crest at 132 V at rest, 40.6 V open-circuit bound, against 63 V. Ripple with the secondaries' resistors in: 2.76 A rms at 132 V and full power (2.71 at 120 V), 0.77 x the 105 C rating [CRP, CRN]"),
    ("Supply", 2, "CDE", "381LQ153M050K452", "15000 uF +/-20 %, 50 Vdc (63 V surge), 105 C, ESR 0.028 ohm max at 120 Hz, 4.80 A rms at 120 Hz / 105 C, 30 x 45 mm snap-in (381LQ catalogue)", "(2026-12-16, P1; 10000 -> 15000 uF for the + sense's false-trip floor) the hold-ups, one per side: the small-signal regulators' own reservoirs (supply.holdup()); 38.97 V crest at 132 V at rest, 40.6 V open-circuit bound (the EMF's peak) against 50 V; 0.27-0.51 A rms (supply_rails.py) [CHUP, CHUN]"),
    ("Supply", 6, "onsemi", "1N5402G", "rectifier, 200 V, 3 A, IFSM 200 A one 60 Hz half-cycle, VF 1.0 V max at 3 A, DO-201AD (1N5400/D rev. 12)", "(2026-12-25; two 1N5401G until then) the hold-ups' own rectifiers, two a rail from the secondaries after the fuses and ahead of the 0.41 ohm: up to 80 V in reverse; and one a rail from the main reservoir, which lifts the hold-up with it at power-on and is off in play. At a cold start at 132 V they peak at 47 A at most [DHPA, DHPB, DHNA, DHNB, DHUP, DHUN]"),
    ("Supply", 2, "Vishay", "AC05000004707JAC00", "0.47 ohm, 5 %, 5 W at 40 C, cemented wirewound (AC series, doc 28730)", "(2026-12-25) between each hold-up's own rectifiers and its capacitor: the charging at power-on. 0.5 A rms in play, 0.12 W; 6.4 J at a cold start at 132 V, against about 14 J for a single short pulse (the sheet's curve) [RHUP, RHUN]"),
    ("Supply", 2, "TI", "LM317AT/NOPB", "adjustable +regulator, 40 V in-out, TO-220", "+15 V for the pair (Sag-modulated, BVP) and +15 V for the op-amps; small heatsinks [not in the netlist]"),
    ("Supply", 2, "TI", "LM337KCSE3", "adjustable -regulator, 40 V in-out, TO-220", "-15 V for the pair (Sag-modulated, BVN) and -15 V general [not in the netlist]"),
    ("Supply", 1, "TI", "LM317AT/NOPB", "TO-220", "the 18 V preamp supply (VDD), from the + reservoir [not in the netlist]"),
    ("Supply", 1, "TI", "LM317AT/NOPB", "TO-220", "the headroom rail (VHR, 21.5 V) from the + reservoir (2026-12-16) [not in the netlist]"),
    ("Supply", 1, "Yageo", "MFR-25FBF52-2K", "2.0k, 1%, 1/4 W", "from the pair's +15 V to ground: with the set resistors it holds that LM317 over its 10 mA least load (SNVSAC2A p. 6); 0.11 W [not in the netlist]"),
    ("Supply", 4, Y, "MFR-25FBF52-249R", "1%, 1/4 W", "the four +/-15 V regulators' upper set resistors [RGP1, RGN1; two not in the netlist]"),
    ("Supply", 4, Y, "MFR-25FBF52-2K74", "1%, 1/4 W", "their lower set resistors, 1.25 V x (1 + 2.74k / 249) = 15.0 V [RGP2, RGN2; two not in the netlist]"),
    ("Supply", 1, Y, "MFR-25FBF52-249R", "1%, 1/4 W", "the 18 V regulator's upper set resistor [not in the netlist]"),
    ("Supply", 1, Y, "MFR-25FBF52-3K32", "1%, 1/4 W", "the 18 V regulator's lower set resistor: 17.9 V [not in the netlist]"),
    ("Supply", 1, Y, "MFR-25FBF52-249R", "1%, 1/4 W", "the headroom rail's upper set resistor [not in the netlist]"),
    ("Supply", 1, Y, "MFR-25FBF52-4K02", "1%, 1/4 W", "the headroom rail's lower set resistor: 1.25 V x (1 + 4.02k / 249) + 50 uA x 4.02k = 21.4 V [not in the netlist]"),
    ("Supply", 1, "TI", "LM4040C25ILPR", "2.5 V shunt reference, 0.5%, 15 mA max., TO-92", "the headroom rail's -2.5 V return (VRN): cathode at ground [XVRN]"),
    ("Supply", 1, Y, "MFR-50FRE52-1K", "1.0k, 1%, 1/2 W", "its feed from -15 V: 11.7-13.6 mA, 0.18 W [RVRN]"),
    ("Supply", 1, "Panasonic", "EEU-FR1E101", "100 uF, 25 V, 105 C, 20 %", "across it (+ at ground) [CVRN]"),
    ("Supply", 11, "Panasonic", "EEU-FR1H100", "10 uF, 50 V, 105 C", "regulator input / output / adjust bypass (the headroom rail's three added 2026-12-16) [not in the netlist]"),
    # ---- the power amp's own parts (LM3886 data sheet)
    ("Power amp", 1, "TI", "LM3886T/NOPB", "68 W, 84 V total supply with signal, bare-tab TO-220-11 (NDJ0011B)", "the power amp (BOUT); its tab is at the negative rail: the mounting kit in the next row. Not the isolated LM3886TF: 2 C/W junction to case, not 1 [not in the netlist]"),
    ("Power amp", 1, "Innovacera or alike", "aluminum nitride washer, TO-264 size, 28 x 22 x 1 mm, 140 W/mK or more (larger than the 20.0 x 17.5 mm package); insulating shoulder bush for an M3 screw in the 3.81 mm tab hole; a thin coat of DOWSIL TC-5121C LV (2.8 W/mK) or better on both faces", "0.15 C/W with compound (calculated: 1 mm of nitride 0.024, two coats of 50 um 0.06 each, on 3.0 cm2); 0.20 at most, checked in every amp (DESIGN, Calibration, step 6: tab to heatsink at most 6 C)", "between the LM3886T and its earthed heatsink. Mica (0.4 C/W) leaves the chip's own protection under 20 % of room on hard playing at 132 V (verify/chip_heat.py). The nitride is brittle: a flat, clean face, the screw tightened by hand and evenly. Ohmmeter from tab to heatsink before the first power-up: open [not in the netlist]"),
    ("Power amp", 1, "Alutronic", "PR 380, 200 mm", "0.35 K/W at 49 W natural convection (measured by the maker: Katalog DE 2018 p. 61), 250 x 80.5 mm profile x 200 mm, 10.5 mm base, 4.3 kg", "the LM3886's heatsink, fins outside the chassis, upright (the rear panel: about 200 x 250 mm of fin face; two feet or brackets carry its weight). At most 140 C at the die on the worst sine without end into 8 ohm (48.8 W, 132 V, 40 C ambient) needs 0.9 C/W or less, with SNAS091C's 1.0 junction to case (bare-tab T) and 0.15 C/W for the washer and its compound; this one gives 113 C. The length is for the chip's own peak protection, which acts by the case's temperature: a hard note at 132 V keeps 20 % under it (verify/chip_heat.py). Bonded to the chassis and mains earth [not in the netlist]"),
    ("Power amp", 1, Y, "MFR-25FBF52-18K", "1%, 1/4 W", "the mute pin's resistor to -V (RMUTE in supply.protection(); at least 0.5 mA out of pin 8 (SNAS091C): 0.59 mA at 13.3 V, where the rail-level mute has landed)"),
    ("Power amp", 1, Y, "FMP100FBF52-2R7", "2.7 ohm, 1%, 1 W", "the data sheet's Zobel resistor [not in the netlist]"),
    ("Power amp", 1, "KEMET", "R82EC3100AA70J", "100 nF, 100 V PET", "the Zobel capacitor [not in the netlist]"),
    ("Power amp", 1, Y, "FMP100JR-52-10R", "10 ohm, 5%, 1 W", "the output coil's damping resistor; the 0.7 uH coil is wound on it (about 12 turns of 0.8 mm enamelled wire) [not in the netlist]"),
    ("Power amp", 2, "Panasonic", "EEU-FR1H221", "220 uF, 50 V, 105 C", "the LM3886's rail bypass at its pins [not in the netlist]"),
    ("Power amp", 1, "Stackpole", "MR3FTR100", "0.1 ohm, 1%, 3 W, non-inductive metal foil", "Sag's current sense in the speaker's return (about 0.9 W at 3 A rms) [RSNS]"),
    # ---- (power05) speaker protection and the power-up sequence: supply.protection() (in the real-supply netlist, power_thump.py);
    #      DESIGN.md "Power-up, mains loss and speaker DC"
    ("Protection", 2, "Texas Instruments", "CSD19536KCS", "N-MOSFET, 100 V, RDS(on) 3.2 mOhm max at VGS 6 V (2.7 at 10 V), VGS(th) 2.1-3.2 V, VGS +/-20 V, TO-220 (SLPS485C, rev. May 2024)", "the speaker switch (spk_switch.py): back to back, common source, in the hot lead between the LM3886's output (after the Zobel and output coil) and the speaker jack; 6.6 mOhm max for the pair at 25 C, 9.9 at 100 C ambient at the VOM1271's least gate drive; no heatsink (0.13 W each at 5.1 A rms). (softsw) Picked for its SOA: the soft gate breaks a stuck output in the linear region, 62 W at 29 V / 2.1 A for about 2 ms, which Fig. 4-10 covers with a margin of 3 or more at Tc 80 C; the IRLB4030PBF until softsw did not [MA, MB]"),
    ("Protection", 1, "Yageo", "MFR-25FBF52-30K", "1%, 1/4 W", "(softsw) RGX, the soft gate's resistor: the VOM1271's + output to the MOSFETs' gates (14 ms with CGX)"),
    ("Protection", 1, "WIMA", "MKS2C034701C00KSSD", "0.47 uF, 63 V DC, 10 %, polyester (PET) film, 5 mm pitch (order code from WIMA's MKS2 coding)", "(softsw) CGX, the soft gate's capacitor: the gates to the common source; film, so its value holds at the 8-11 V of gate bias (an X7R would lose much of it); 0.47 uF since 2026-12-23 (0.68 uF until then: the switch opened too late after a mains loss at full power)"),
    ("Protection", 1, "Vishay", "VOM1271T", "photovoltaic MOSFET driver with integrated fast turn-off, SOP-4, 3750 Vrms (doc. 83469 rev. 1.9): VOC 7.8 V min / 8.4 typ at IF 10 mA, ISC 6 uA min / 15 typ", "floats the switch's gates on their common source (Vishay's Fig. 9 bidirectional driver); its LED takes the relay coil's place in the protection's driver (17.0 mA) [XDRV]"),
    ("Protection", 1, "Vishay", "SMCJ43CA-M3/57T", "bidirectional TVS, VWM 43 V, VBR 47.8-52.8 V, VC 69.4 V at 21.6 A, 1500 W 10/1000 us, 1 uA max at 43 V, SMC (doc. 88394, 09-Jan-2024)", "across the switch: clamps the speaker's inductive kick when it opens under current (R161: sized for a chip failed to a rail with 4 ohm connected, 11.7 A; SMBJ43CA until 2026-12-24) [DTA, DTB, RTV]"),
    ("Protection", 1, "Vishay", "PR02000202001JA100", "2.0 kohm, 5 %, 2 W at 70 C ambient (derated linearly above), 500 V, metal film, 0411 (PR01/PR02/PR03 doc. 28729, rev. 08-Jul-2025)", "the VOM1271 LED's resistor from the + reservoir (RLED; 2026-12-16, on the AN-2225: 16.5 mA at the 35.2 V rest; 12.6-19.4 mA over 108 V full load to 132 V no load with the 5 %; 0.71 W at most, 36 % of its 70 C rating; it was a 1.6k 1 W, 20.6 mA and 0.85 W at 132 V)"),
    ("Protection", 5, "onsemi", "BC846BLT1G", "NPN, VCEO 65 V, VCBO 80 V, 100 mA, hFE 200-450 at 2 mA, ICBO 15 nA max at 25 C, SOT-23 (BC846ALT1/D rev. 21)", "the LED driver's Darlington (QR1, QR2: at most the + reservoir, 32.5 V, when off), the AC sense (QB), the timing node's dump (QA) and (softsw) the switch's veto (QMV: shorts the Darlington's base whenever B3 is engaged, 18 ms late, through QVD) [QR1, QR2, QB, QA, QMV]"),
    ("Protection", 1, "onsemi", "BC856BLT1G", "PNP, VCEO -65 V, VCBO -80 V, VEBO -5 V, 100 mA, hFE 220-475 at 2 mA, ICBO -15 nA max at 25 C, SOT-23 (BC856ALT1/D rev. 18)", "the veto's delay (QVD: turns QMV on once CVD is a VBE above half of the mute LED's drive) [QVD]"),
    ("Protection", 1, "KEMET", "R82EC3220AA70J", "PET film, 5%, 100 V, 5 mm", "the veto's delay (CVD, 0.22 uF)"),
    ("Protection", 1, "onsemi", "BC856BLT1G", "PNP, VCEO -65 V, VCBO -80 V, VEBO -5 V, 100 mA, hFE 220-475 at 2 mA, ICBO -15 nA max at 25 C, SOT-23 (BC856ALT1/D rev. 18)", "(softsw) the switch's latch (QH): holds the Darlington on from the timing node once the switch has closed, so only the veto (the mute) opens it; behind DH, so the open switch's + reservoir never reaches its base-emitter junction"),
    ("Protection", 2, "onsemi", "BC846BLT1G", "NPN, VCEO 65 V, VCBO 80 V, 100 mA, hFE 200-450 at 2 mA, ICBO 15 nA max at 25 C, SOT-23 (BC846ALT1/D rev. 21)", "(combo-ss) the referenced DC detector's outputs (QDT1, QDT2: base at 0, emitter 22k from the comparators' wired output; QDT1 takes Q_B's base, QDT2 lights the fast opening through QF) [QDT1, QDT2]"),
    ("Protection", 2, "onsemi", "1N4007G", "1000 V, 1 A, IFSM 30 A, IR 10 uA max at 25 C, 50 uA at 100 C, DO-41 (1N4001/D rev. 18)", "the AC sense rectifier (DAC1, DAC2: 80.6 V reverse at 132 V mains, and CAC's charge at switch-on)"),
    ("Protection", 1, "Vishay", "1N4148-TAP", "75 V, 300 mA, DO-35", "(softsw) the latch's base diode (DH)"),
    ("Protection", 1, "onsemi", "BZX79C18", "18 V, 5%, 500 mW, DO-35 (BZX79C2V4/D rev. 5)", "the speaker switch's threshold on the timing node (closes at about 2.5 s) [DZR]"),
    # (combo-ss) JMU, the pin-8 mute J177, is gone: B3 is the mute
    ("Protection", 1, "Panasonic", "EEU-FR1H4R7", "4.7 uF, 50 V, 105 C", "the AC sense's reservoir (CAC: 47 ms with 10k; Q_B's base current rides 3 uA of ripple) [CAC]"),
    ("Protection", 1, Y, "MFR-25FBF52-2M7", "1%, 1/4 W", "Q_B's hysteresis from Q_A's collector (RQBF: 6.9 uA, under RQB2's 10.7 uA) [RQBF]"),
    ("Protection", 1, "Panasonic", "EEU-FR1H220", "22 uF, 50 V, 105 C", "the timing node (CTD: 2.2 s with 100k)"),
    ("Protection", 1, Y, "MFR-25FBF52-10K", "1%, 1/4 W", "the AC sense's load (RAC)"),
    ("Protection", 1, Y, "MFR-25FBF52-562K", "1%, 1/4 W", "Q_B's base resistor from the AC sense (RQB1: 43-55 uA, which the DC detector steals)"),
    ("Protection", 1, Y, "MFR-25FBF52-56K2", "1%, 1/4 W", "Q_B's base pull-down (RQB2)"),
    ("Protection", 1, Y, "MFR-25FBF52-470K", "1%, 1/4 W", "Q_A's pull-up from the + reservoir (RQA: 62 uA, which Q_B holds through the AC sense's ripple trough)"),
    ("Protection", 1, Y, "MFR-25FBF52-47K", "1%, 1/4 W", "the Darlington's output base pull-down (RQ2B)"),
    ("Protection", 1, Y, "MFR-25FBF52-47K", "1%, 1/4 W", "across the VOM1271's LED (RLDK): carries the driver transistors' hot leakage, 1.3 uA, so that the LED is dark and the switch opens in time"),
    ("Protection", 1, Y, "MFR-25FBF52-470R", "1%, 1/4 W", "out of the timing node: the dump latch's sense (RQAC)"),
    ("Protection", 1, Y, "MFR-25FBF52-6K98", "1%, 1/4 W", "Q_A's collector to the dump latch's sense (RDMP: how fast the timing node falls, 165 ms with CTD)"),
    ("Protection", 4, Y, "MFR-25FBF52-100K", "1%, 1/4 W", "the timing node's charge resistor (RTD), the veto's base pull-down (RMV2) and its delay's divider across the 18 V supply (RVA, RVB)"),
    ("Protection", 1, Y, "MFR-25FBF52-68K", "1%, 1/4 W", "the Darlington's input base pull-down (RQ1B)"),
    ("Protection", 1, "Vishay", "1N4148-TAP", "75 V, 300 mA, DO-35", "in series with QVD's emitter (DVD: keeps the divider's 9 V off its base-emitter junction)"),
    ("Protection", 1, Y, "MFR-25FBF52-1M", "1%, 1/4 W", "across QVD's junction (RVE)"),
    ("Protection", 1, Y, "MFR-25FBF52-267K", "1%, 1/4 W", "the veto's delay (RVD: 46 ms with CVD)"),
    ("Protection", 1, Y, "MFR-25FBF52-330K", "1%, 1/4 W", "(softsw) the latch's collector resistor into the Darlington's base (RHC: 55 uA)"),
    ("Protection", 1, Y, "MFR-25FBF52-10K", "1%, 1/4 W", "the switch zener's base resistor (RZR)"),
    ("Protection", 1, Y, "MFR-25FBF52-1M", "1%, 1/4 W", "(softsw) the latch's base resistor to the Darlington's collector (RHB)"),
    ("Protection", 1, Y, "MFR-25FBF52-270K", "1%, 1/4 W", "the latch's base-emitter resistor (RHE: its base is never open; 270k, so the latch still holds down to 7 V on the timing node)"),
    ("Protection", 1, "Nexperia", "BAV199,215", "low-leakage double diode (series pair), 75 V, 3 pA typical / 5 nA max at 25 C, 160 mA, IFSM 4 A at 1 us, Cd 2 pF, SOT-23", "the input follower's guarded clamp: pins 1 and 2 to the guard node, the common pin to the input node (bin), so its two diodes sit antiparallel and see only the op-amp's offset while playing (DESIGN \"Input\": what the jack survives, the leakage bound) [not in the netlist]"),
    ("Protection", 1, "onsemi", "BAV99LT1G", "double diode (series pair), 100 V, 215 mA, IFSM 2 A at 1 us, VF 1.0 V max at 50 mA, SOT-23 (BAV99LT1/D)", "the guard node's clamp to the +/-15 V: common pin to the guard, the ends to the rails; its leakage lands on the guard, a 1k node, and adds no hiss [not in the netlist]"),
    # ---- (softsw) the dump latch (A), the hold (the mirror half) and B3's drive: supply.protection(); DESIGN.md "Dropout recovery" and "The mirror half"
    ("Protection", 1, "onsemi", "BC856BLT1G", "PNP, VCEO -65 V, VCBO -80 V, VEBO -5 V, 100 mA, hFE 220-475 at 2 mA, ICBO -15 nA max at 25 C, SOT-23 (BC856ALT1/D rev. 18)", "(softsw) the dump latch's sense (QL: Q_A's current on RQAC)"),
    ("Protection", 1, "onsemi", "BC846BLT1G", "NPN, VCEO 65 V, VCBO 80 V, 100 mA, hFE 200-450 at 2 mA, ICBO 15 nA max at 25 C, SOT-23 (BC846ALT1/D rev. 21)", "(softsw) the dump latch's output (QLS: takes Q_B's base current, as the DC detector does) [QLS]"),
    ("Protection", 2, Y, "MFR-25FBF52-100K", "1%, 1/4 W", "(softsw) the dump latch's divider (RLC, RLS)"),
    ("Protection", 1, "WIMA", "MKS2C044701O00KSSD", "4.7 uF, 63 V DC, 10 %, polyester (PET) film, 5 mm pitch (MKS 2 sheet, order code with the 10 % tolerance)", "(softsw) the hold (CHH): charged from the VOM1271 LED's anode while the switch is commanded open, it keeps the mute on until the switch has closed (tau 2.4 s)"),
    ("Protection", 1, Y, "MFR-25FBF52-2K2", "1%, 1/4 W", "(softsw) the hold's charge resistor (RHH1)"),
    ("Protection", 1, "Vishay", "1N4148-TAP", "75 V, 300 mA, DO-35", "(softsw) the hold's diode (DHH: the closed LED's 2 V does not discharge it)"),
    ("Protection", 1, Y, "MFR-25FBF52-1M", "1%, 1/4 W", "(softsw) the hold's discharge resistor (RHH2)"),
    ("Protection", 2, "onsemi", "BC846BLT1G", "NPN, VCEO 65 V, VCBO 80 V, 100 mA, hFE 200-450 at 2 mA, ICBO 15 nA max at 25 C, SOT-23 (BC846ALT1/D rev. 21)", "(softsw) QB3 (B3's drive: the mute, from the hold and from a dark LED) and QVI (holds the veto off while no dump runs) [QB3, QVI]"),
    ("Protection", 2, Y, "MFR-25FBF52-1M", "1%, 1/4 W", "(softsw) QB3's base resistor from the hold (RB3B) and QVI's from Q_A's collector (RVIB)"),
    ("Protection", 1, Y, "MFR-25FBF52-64K9", "1%, 1/4 W", "(softsw) QB3's base divider (RB3E)"),
    ("Protection", 1, Y, "MFR-25FBF52-1M", "1%, 1/4 W", "(softsw) QB3's base resistor from the VOM1271 LED's anode: a dark LED mutes (RB3H)"),
    ("Protection", 1, Y, "MFR-25FBF52-47K", "1%, 1/4 W", "(softsw) from the mute's drive, through CDK, to the dump latch: every mute starts a dump (RDK)"),
    ("Protection", 1, "TDK", "FG28C0G2A103JRT06", "10 nF C0G, 100 V", "(softsw) the edge of the mute's drive into the dump latch (CDK)"),
    ("Protection", 1, "Vishay", "1N4148-TAP", "75 V, 300 mA, DO-35", "(softsw) keeps the falling edge off the dump latch's base (DDK)"),
    ("Protection", 1, Y, "MFR-25FBF52-220K", "1%, 1/4 W", "(softsw) QVI's base divider (RVIE)"),
    ("Protection", 1, "onsemi", "BC856BLT1G", "PNP, VCEO -65 V, VCBO -80 V, VEBO -5 V, 100 mA, hFE 220-475 at 2 mA, ICBO -15 nA max at 25 C, SOT-23 (BC856ALT1/D rev. 18)", "(softsw) B3's LED driver (QB3D, emitter on the 18 V supply)"),
    ("Protection", 1, Y, "MFR-25FBF52-100K", "1%, 1/4 W", "(softsw) QB3D's base-emitter resistor (RB3P)"),
    ("Protection", 1, Y, "MFR-25FBF52-220K", "1%, 1/4 W", "(softsw) QB3D's base resistor to QB3 (RB3Q)"),
    ("Protection", 1, Y, "MFR-25FBF52-2K2", "1%, 1/4 W", "(softsw) the VO617A-3's LED resistor (RB3L: 7.6 mA)"),
    ("Protection", 1, "Vishay", "VO617A-3", "phototransistor optocoupler, CTR 100-200 % at IF 5 mA, VCEO 80 V, DIP-4 (doc. 83430 rev. 2.8)", "(softsw, B3) its phototransistor pulls the PN4393s' gates (JB3A, JB3B) from -15 V to ground while the hold is up (netlist QB3P / RB3PE: this phototransistor's model, not parts) [QB3P]"),
    # ---- (combo-ss) the fast opening (DESIGN "The fast opening"): on a DC fault only, a VO617A-3 shorts the switch's soft gate
    ("Protection", 1, "onsemi", "BC856BLT1G", "PNP, VCEO -65 V, VCBO -80 V, VEBO -5 V, 100 mA, hFE 220-475 at 2 mA, ICBO -15 nA max at 25 C, SOT-23 (BC856ALT1/D rev. 18)", "QF: the VO617A-3's LED drive from the + reservoir [QF]"),
    ("Protection", 1, Y, "MFR-25FBF52-100K", "1%, 1/4 W", "QF's base-emitter resistor (RFC1)"),
    ("Protection", 1, Y, "MFR-25FBF52-47K", "1%, 1/4 W", "QF's base resistor to QDT2 (RFC2)"),
    ("Protection", 1, "Vishay", "PR02000202701JA100", "2.7 kohm, 5 %, 2 W at 70 C ambient, metal film, 0411 (PR01/PR02/PR03 doc. 28729, rev. 08-Jul-2025)", "the coupler's LED resistor (RFL: up to 13.9 mA, 0.52 W at 39 V, only during a fault; was a 1/2 W part until ratings.py)"),
    ("Protection", 1, "Vishay", "VO617A-3", "phototransistor optocoupler, CTR 100-200 % at IF 5 mA, VCEO 80 V, DIP-4 (doc. 83430 rev. 2.8)", "the fast opening's coupler (spk_switch.py fast=True: LED on pin fa, phototransistor across CGX) [QFP]"),
    # ---- (combo-ss) the referenced DC detector (DESIGN "The referenced DC detector"): the LM4040 pair is the row further down
    ("Protection", 1, "TE Connectivity", "YR1B150KCC", "150k, 0.1 %, 1/4 W", "the filter's series resistor from the LM3886's output (RDC1)"),
    ("Protection", 1, "TE Connectivity", "YR1B75KCC", "75.0k, 0.1 %, 1/4 W", "the filter's shunt resistor (RDC2: k = 1/3, 50k)"),
    ("Protection", 1, "KEMET", "R60DN51005030J", "PET film, 10 uF, 5%, 63 V, 22.5 mm", "the filter's capacitor (CDDC: 0.5 s with 50k; film: at 70 C its insulation, 2.5M at worst, lifts the thresholds by 2 %) [CDDC]"),
    ("Protection", 2, Y, "MFR-25FBF52-1K5", "1%, 1/4 W", "the references' feeds from +/-15 V (RDRP, RDRN: 8.3 mA)"),
    ("Protection", 2, "TE Connectivity", "YR1B27K4CC", "27.4k, 0.1 %, 1/4 W", "the thresholds' upper divider legs (RDP1, RDN1)"),
    ("Protection", 2, "TE Connectivity", "YR1B10KCC", "10k, 0.1%, 15 ppm, 1/4 W", "the thresholds' lower divider legs (RDP2, RDN2: +/-0.668 V)"),
    ("Protection", 2, "TDK", "FG28X7R1H104KNT06", "100 nF X7R, 50 V", "the thresholds' filter capacitors (CDTP, CDTN)"),
    ("Protection", 1, "Texas Instruments", "LM393BIDR", "dual comparator, open collector, 2-36 V, VIO +/-4 mV over -40..85 C, SOIC-8 (SLCS005AH, April 2025)", "the window (XDWA, XDWB) on +/-15 V, outputs wired on prdt"),
    ("Protection", 2, "TDK", "FG28X7R1H104KNT06", "100 nF X7R, 50 V", "the LM393B's supply decoupling (SLCS005AH, D package: VCC pin 8 and GND pin 4, here on +15 / -15 V, each to ground) [not in the netlist]"),
    ("Protection", 3, Y, "MFR-25FBF52-22K", "1%, 1/4 W", "the wired output's pull-down (RDTL) and QDT1 / QDT2's emitter resistors (RDQ1, RDQ2)"),
    ("Protection", 1, "TDK", "FG28C0G2A102JNT06", "1 nF C0G, 5%, 100 V", "the wired output's filter (CDTL: 22 us with 22k)"),
    ("Protection", 5, "TDK", "FG28C0G2A102JNT06", "1 nF C0G, 5%, 100 V", "P1's four sense inputs (CP1H, CP1M, CP1N, CP1K) and TRIP (CPL)"),
    # ---- (2026-12-16) P1, the rail-level mute (p1_block.py; DESIGN "P1, the rail-level mute"): generated from p1_block.parts(supply.P1_PARAMS)
    ("Protection", 1, "Texas Instruments", "LM4050AIM3-2.5/NOPB", "2.5 V shunt reference, grade A, +/-11 mV over -40..85 C (LM4050-N, SNOS455 5.8), SOT-23", "P1's reference (XPRF), fed 4.7k from +15 V"),
    ("Protection", 2, "Texas Instruments", "LM393BIDR", "dual comparator, open collector, 2-36 V, VIO +/-4 mV over -40..85 C, SOIC-8 (SLCS005AH, April 2025)", "P1's four senses on +/-15 V, outputs wired on TRIP [XCHP, XCMP, XCHM, XCMM]"),
    ("Protection", 1, "onsemi", "BC846BLT1G", "NPN, VCEO 65 V, VCBO 80 V, 100 mA, hFE 200-450 at 2 mA, ICBO 15 nA max at 25 C, SOT-23 (BC846ALT1/D rev. 21)", "QP1: the trip into the amp's mains-sense node [QP1]"),
    ("Protection", 1, "Vishay", "1N4148-TAP", "75 V, 300 mA, DO-35", "DP2: from the mute's drive to Q_A's collector: every dump mutes at once"),
    ("Protection", 1, "Yageo", "MFR-25FBF52-4K7", "1 %, 1/4 W", "the reference's feed (RPRF)"),
    ("Protection", 2, "Yageo", "MFR-25FBF52-22K", "1 %, 1/4 W", "TRIP's pull-down (RPL), QP1's emitter (RPQ)"),
    ("Protection", 1, "TE Connectivity", "YR1B95K3CC", "95.3k, 0.1 %, 1/4 W", "P1, the + hold-up: RP1H1"),
    ("Protection", 1, "TE Connectivity", "YR1B10K2CC", "10.2k, 0.1 %, 1/4 W", "P1, the + hold-up: RP1H2"),
    ("Protection", 1, "TE Connectivity", "YR1B715KCC", "715k, 0.1 %, 1/4 W", "P1, the + hold-up: RP1HH"),
    ("Protection", 1, "TE Connectivity", "YR1B45K3CC", "45.3k, 0.1 %, 1/4 W", "P1, the + main reservoir: RP1M1"),
    ("Protection", 1, "TE Connectivity", "YR1B10KCC", "10k, 0.1 %, 1/4 W", "P1, the + main reservoir: RP1M2"),
    ("Protection", 1, "TE Connectivity", "YR1B165KCC", "165k, 0.1 %, 1/4 W", "P1, the + main reservoir: RP1MH"),
    ("Protection", 1, "TE Connectivity", "YR1B10KCC", "10k, 0.1 %, 1/4 W", "P1, the - hold-up: RP1N1"),
    ("Protection", 1, "TE Connectivity", "YR1B88K7CC", "88.7k, 0.1 %, 1/4 W", "P1, the - hold-up: RP1N2"),
    ("Protection", 1, "TE Connectivity", "YR1B715KCC", "715k, 0.1 %, 1/4 W", "P1, the - hold-up: RP1Z1"),
    ("Protection", 1, "TE Connectivity", "YR1B10KCC", "10k, 0.1 %, 1/4 W", "P1, the - hold-up: RP1Z2"),
    ("Protection", 1, "TE Connectivity", "YR1B10KCC", "10k, 0.1 %, 1/4 W", "P1, the - main reservoir: RP1K1"),
    ("Protection", 1, "TE Connectivity", "YR1B57K6CC", "57.6k, 0.1 %, 1/4 W", "P1, the - main reservoir: RP1K2"),
    ("Protection", 1, "TE Connectivity", "YR1B243KCC", "243k, 0.1 %, 1/4 W", "P1, the - main reservoir: RP1Y1"),
    ("Protection", 1, "TE Connectivity", "YR1B10KCC", "10k, 0.1 %, 1/4 W", "P1, the - main reservoir: RP1Y2"),
    # ---- op-amp packages (halves counted from rhythm.py's stages and DESIGN; see MODEL_ONLY)
    opamp_row("Op-amps", "OPA2197ID", "TI", "dual, 36 V, rail-to-rail in/out, SOIC-8"),
    ("Op-amps", 2, "TI", "OPA1655DR", "single, FET input, 36 V, 4.3 nV/rtHz at 1 kHz, SOIC-8", "the input follower BUFI and HALL reverb recovery RR on +/-15 V: picked for low noise into high source impedance (TI SBOS901C: 2.9 nV/rtHz at 10 kHz, 6 fA/rtHz, common-mode 1.9 pF) [XBUFI, XRR]"),
    ("Op-amps", 1, "TI", "OPA140AID", "single, JFET input, 36 V, 5.8 nV/rtHz at 100 Hz, 5.1 at 1 kHz, SOIC-8", "C3's summer K3SUM on +18 / -15 V (2026-12-24, R165): an OPA2197 half has 10.5 nV/rtHz at 100 Hz, and here the low hiss counted (TI SBOS498F) [XK3SUM]"),
    opamp_row("Op-amps", "OPA2134PA", "TI", "dual, +/-18 V max, DIP-8"),
    # ---- HALL analog spring reverb tank
    ("Reverb", 1, "Accutronics / Belton", "9EB3C1B", "Type 9 three-spring (six coupled springs) tank, 16.75 in; input E (600 ohm / 127 mH / 58 ohm DC), output B (2250 ohm / 409 mH / 200 ohm DC), long decay (2.75-4.0 s), insulated input / grounded output", "HALL spring tank (Studio Preamp / classic long 3-spring reverb tank; chassis-mounted on rubber grommets) [LTKI, RTKI, LTKO, RTKO, VTK]"),
    ("Reverb", 2, "Switchcraft", "3501FP", "RCA phono jack, panel mount, insulated", "internal reverb tank send / return jacks [not in the netlist]"),
    # ---- Clip's off-netlist parts
    ("Clip", 1, "TI", "LM4040C20ILPR", "2.048 V shunt reference, 0.5%, TO-92", "VSREF: SUMME-B's reference (-2.048 V) [XSUR]"),
    ("Clip", 1, Y, "MFR-25FBF52-10K", "1%, 1/4 W", "the LM4040C20's feed from -15 V (1.3 mA) [RSUV]"),
    # ---- Drive / limiter off-netlist parts
    # (2026-12-16, ANTRIEB on plain pots) VDVB, the Drive stage's gate return, is TR-D (DESIGN, Calibration: "Each trim's circuit"), not a digital pot
    ("JFET rests", 3, "Bourns", "3296W-1-104LF", "100k, 25-turn cermet trimmer, +/-10%, 100 ppm/C", "TR-Q1, TR-Q2, TR-Q3: the DC return of Q1's, Q2's and Q3's gates, set per unit (DESIGN, Calibration): Q1's drain to 12.89 V, the drops across RD2 and RD3 to 7.99 V / beta [not in the netlist]"),
    ("Output", 1, "Bourns", "3296W-1-104LF", "100k, 25-turn cermet trimmer, +/-10%, 100 ppm/C", "TR-OUT: the LM3886's standing DC, set per unit to 0 at the speaker (DESIGN, Calibration) [ROTA, ROTB]"),
    ("Drive", 1, "Bourns", "3296W-1-103LF", "10k, 25-turn cermet trimmer, +/-10%, 100 ppm/C", "TR-D: the Drive stage's gate-return divider (VDVB, bypassed by CDVB 22 uF), set per unit so its drain reads 4.00 V (DESIGN, Calibration): -0.68 to +1.99 V, mid 0.65 V [RTD1, RTD2 with the next two rows]"),
    ("Drive", 1, Y, "MFR-25FBF52-48K7", "1%, 1/4 W", "TR-D's top, to +15 V [in RTD1]"),
    ("Drive", 1, Y, "MFR-25FBF52-53K6", "1%, 1/4 W", "TR-D's bottom, to -15 V [in RTD2]"),
    ("Drive", 3, Y, "MFR-25FBF52-10K", "1%, 1/4 W", "the precision rectifier: its half-wave stage and the summer's half-wave input [RDT1, RDT2, RDT4]"),
    ("Drive", 1, Y, "MFR-25FBF52-20K", "1%, 1/4 W", "the precision rectifier's summer input [RDT3]"),
    ("Drive", 1, Y, "MFR-25FBF52-38K3", "1%, 1/4 W", "the precision rectifier's summer feedback (x 1.915) [RDT5]"),
    ("Drive", 1, Y, "MFR-25FBF52-210K", "1%, 1/4 W", "the precision rectifier's summer: the rest off its output, from the 18 V supply [RDTR]"),
    ("Drive", 2, "Vishay", "1N4148-TAP", "75 V, 300 mA, DO-35", "the precision rectifier's diodes [DDT1, DDT2]"),
    # (2026-12-03) the blend, the threshold amp and the control amp in parts: hardware/spice/blocks.py, checked by hardware/verify/blocks_check.py
    # (2026-12-16) ANTRIEB on plain pots: DRV-B and DRV-O (DESIGN "ANTRIEB on plain pots"); blocks.py blend()
    ("Drive blend", 1, P11, "P11A module on ANTRIEB's shaft, specific taper (DESIGN table DRV-B), 10k", P11_RATING, "DRV-B: the pan, a divider between the clean follower (CCW lug) and RPNM (CW lug to BN2), its wiper into the pan follower; a land joined to the CW lug from ANTRIEB 6.70 (blocks.py RPNA / RPNB; RPNM caps the Drive share at 0.470) [RPNA, RPNB]"),
    ("Drive blend", 1, "TE Connectivity (Neohm)", "YR1B11K3CC", "11.3k, 0.1%, 15 ppm, 1/4 W", "RPNM: in series between DRV-B's CW lug and BN2, capping the Drive share at 10.004k / 21.304k = 0.4696 (2026-12-29, 4 V Drive stage) [RPNM]"),
    ("Drive blend", 1, P11, "P11A module on ANTRIEB's shaft, specific taper (DESIGN table DRV-O), 10k", P11_RATING, "DRV-O: the Drive output pad, a divider between the Drive inverter's output (CW lug) and the 9 V reference (CCW lug); a land joined to the CCW lug below ANTRIEB 7.13 (RDOA / RDOB); one of the matched set P / O / T [RDOT, RDOL]"),
    ("Drive blend", 1, "TE Connectivity (Neohm)", "YR1B1M0CC + YR1B154KCC + YR1B787RCC", "1.0M + 154k + 787 ohm, 0.1%, 15 ppm, 1/4 W, in series (the series stops at 1M)", "RDF1, the inverter's feedback from its output, 1.1548M"),
    ("Drive blend", 1, "TE Connectivity (Neohm)", "YR1B1M0CC + YR1B866KCC + YR1B13K0CC", "1.0M + 866k + 13.0k, 0.1%, 15 ppm, 1/4 W, in series (the series stops at 1M)", "RDF2, from DRV-O's wiper to the inverter's input, 1.879M (gain 1 / (Rin (1/Rf1 + w / (Rf2 + Rth))), x0.662-1.069)"),
    # (2026-12-16) ANTRIEB on plain pots: DRV-T, the threshold with its low-Drive raise and its hold in one track (blocks.py threshold_amp())
    ("Drive limiter", 1, P11, "P11A module on ANTRIEB's shaft, specific taper (DESIGN table DRV-T), 10k", P11_RATING, "DRV-T: a divider across the 9 V reference (its reference lug) and ground, its wiper into Rx; one of the matched set P / O / T (RTMA / RTMB) [RTMA, RTMB]"),
    ("Drive limiter", 1, "TE Connectivity (Neohm)", "YR1B100KCC", "100k, 0.1%, 15 ppm, 1/4 W", "RTF, the threshold amp's feedback"),
    ("Drive limiter", 1, "TE Connectivity (Neohm)", "YR1B249KCC", "249k, 0.1%, 15 ppm, 1/4 W", "RTX, from DRV-T's wiper: 249k + 1.24k"),
    ("Drive limiter", 1, "TE Connectivity (Neohm)", "YR1B1K24CC", "1.24k, 0.1%, 15 ppm, 1/4 W", "RTX's 1.24k in series"),
    ("Drive limiter", 1, "TE Connectivity (Neohm)", "YR1B1M0CC + YR1B210KCC + YR1B143KCC", "1.0M + 210k + 143k, 0.1%, 15 ppm, 1/4 W, in series (the series stops at 1M)", "RTG, the threshold amp's - input to ground, 1.353M"),
    ("Drive limiter", 1, "TE Connectivity (Neohm)", "YR1B10KCC", "10k, 0.1%, 15 ppm, 1/4 W", "Vp's divider, upper (Vp = 10.913 V from the 18 V supply; the control amp's offset tracks it) [RTPA]"),
    ("Drive limiter", 1, "TE Connectivity (Neohm)", "YR1B15K4CC", "15.4k, 0.1%, 15 ppm, 1/4 W", "Vp's divider, lower [RTPB]"),
    ("Drive limiter", 1, "KEMET", "R82DC4100AA60J", "1 uF PET, 63 V", "Vp's filter [CTPF]"),
    ("Drive limiter", 2, "TE Connectivity (Neohm)", "YR1B28KCC", "28.0k, 0.1%, 15 ppm, 1/4 W", "the control amp's inputs (detector to +, the threshold's follower to -) [RCA1, RCA3]"),
    ("Drive limiter", 1, "TE Connectivity (Neohm)", "YR1B19K6CC", "19.6k, 0.1%, 15 ppm, 1/4 W", "the control amp's feedback (gain 0.700) [RCA4]"),
    ("Drive limiter", 1, "TE Connectivity (Neohm)", "YR1B19K6CC", "19.6k, 0.1%, 15 ppm, 1/4 W", "the control amp's + side return from the gate-rest trim's follower (Vq = 16.64 V - Voff) [RCQ]"),
    ("Drive limiter", 1, "Bourns", "3296W-1-103LF", "10k, 25-turn cermet trimmer, +/-10%, 100 ppm/C", "TR-LIM: the VCR's gate rest, set per unit (DESIGN, Calibration): Voff and the lower clamp together [RTRA, RTRB]"),
    ("Drive limiter", 1, Y, "MFR-25FBF52-12K1", "1%, 1/4 W", "the trim's divider from the 18 V supply, upper [RTRT]"),
    ("Drive limiter", 1, Y, "MFR-25FBF52-73K2", "1%, 1/4 W", "the trim's divider, lower (Voff 0.93-2.81 V over the trimmer) [RTRL]"),
    ("Drive limiter", 2, "TE Connectivity (Neohm)", "YR1B16K9CC", "16.9k, 0.1%, 15 ppm, 1/4 W", "the lower clamp's difference amp: Vq's input and the feedback (Vcl = Vq - 0.9494 x 9 V) [RTDX, RTDF]"),
    ("Drive limiter", 2, "TE Connectivity (Neohm)", "YR1B17K8CC", "17.8k, 0.1%, 15 ppm, 1/4 W", "the lower clamp's difference amp: the + side's leg to 0 and the reference's input [RTDY, RTDI]"),
    ("Drive limiter", 1, Y, "MFR-25FBF52-1K", "1%, 1/4 W", "the control amp's output to the gate network (the clamps act behind it) [RCLO]"),
    ("Drive limiter", 2, "Vishay", "1N4148-TAP", "75 V, 300 mA, DO-35", "the two precision clamps' diodes (inside their op-amps' loops) [DCLL, DCLH]"),
    # ---- (2026-12-16) the Q2 -> Q3 pad's V / D leg (DESIGN "The pad's V / D leg"): the engine's padDb; in the netlist with conv-clip's merge (R3VD, with CLIP-H's track)
    # ---- Sag off-netlist parts
    ("Op-amp margins", 1, "KEMET", "C317C109D1G5TA", "1 pF, C0G (GoldMax 300), 0.5 pF, 100 V, 5.08 mm (sheet C1049)", "BN2's phase margin, the pair CMG1 / CMG18 picked by meter from ten to within 0.1 pF of each other (rhythm.MARGIN_CAPS) [CMG1]"),
    ("Op-amp margins", 1, "KEMET", "C317C479D1G5TA", "4.7 pF, C0G (GoldMax 300), 0.5 pF, 100 V, 5.08 mm (sheet C1049)", "LTI's phase margin (rhythm.MARGIN_CAPS) [CMG2]"),
    ("Op-amp margins", 1, "KEMET", "C317C479D1G5TA", "4.7 pF, C0G (GoldMax 300), 0.5 pF, 100 V, 5.08 mm (sheet C1049)", "TH's phase margin (rhythm.MARGIN_CAPS) [CMG3]"),
    ("Op-amp margins", 1, "KEMET", "C317C100J1G5TA", "10 pF, C0G (GoldMax 300), 5%, 100 V, 5.08 mm (sheet C1049)", "INP's phase margin (rhythm.MARGIN_CAPS) [CMG4]"),
    ("Op-amp margins", 1, "KEMET", "C317C100J1G5TA", "10 pF, C0G (GoldMax 300), 5%, 100 V, 5.08 mm (sheet C1049)", "CT's phase margin (rhythm.MARGIN_CAPS) [CMG6]"),
    ("Op-amp margins", 1, "KEMET", "C317C220J1G5TA", "22 pF, C0G (GoldMax 300), 5%, 100 V, 5.08 mm (sheet C1049)", "TRD's phase margin (rhythm.MARGIN_CAPS) [CMG7]"),
    ("Op-amp margins", 1, "KEMET", "C317C220J1G5TA", "22 pF, C0G (GoldMax 300), 5%, 100 V, 5.08 mm (sheet C1049)", "INN's phase margin (rhythm.MARGIN_CAPS) [CMG9]"),
    ("Op-amp margins", 1, "KEMET", "C317C100J1G5TA", "10 pF, C0G (GoldMax 300), 5%, 100 V, 5.08 mm (sheet C1049)", "DTB's phase margin (rhythm.MARGIN_CAPS) [CMG14]"),
    ("Op-amp margins", 1, "KEMET", "C317C479D1G5TA", "4.7 pF, C0G (GoldMax 300), 0.5 pF, 100 V, 5.08 mm (sheet C1049)", "DTA's phase margin (rhythm.MARGIN_CAPS) [CMG17]"),
    ("Op-amp margins", 1, "KEMET", "C317C109D1G5TA", "1 pF, C0G (GoldMax 300), 0.5 pF, 100 V, 5.08 mm (sheet C1049)", "BN2's phase margin, the pair CMG1 / CMG18 picked by meter from ten to within 0.1 pF of each other (rhythm.MARGIN_CAPS) [CMG18]"),
    ("Bass trim", 1, Y, "MFR-25FBF52-249R", "1%, 1/4 W, 250 V", "in series with ANTRIEB's trim module [in RBTD]"),
    ("Bass trim", 1, Y, "MFR-25FBF52-1M74", "1%, 1/4 W, 250 V", "across ANTRIEB's trim module and its 249 ohm [in RBTD]"),
    ("Sag", 1, P11, "P11A module, specific taper (DESIGN table DURCHHANG), 100k", P11_RATING, "DURCHHANG: the divider that sets the soft limiter's tail (its v0.5-final table, no switch), RDHA / RDHB in blocks.py [RDHA, RDHB]"),
    ("Sag", 1, Y, "MFR-25FBF52-33K", "1%, 1/4 W", "the reservoir's 33k charge resistor (BAS) [RAS]"),
    ("Sag", 3, "Vishay", "1N4148-TAP", "75 V, 300 mA, DO-35", "the sense rectifier (2) and the ideal diode (1) [DSR1, DSR2, DAS]"),
    # (2026-12-03) the sense, the soft limiter, the reservoir and the injection in parts: hardware/spice/blocks.py
    ("Sag", 3, "TE Connectivity (Neohm)", "YR1B1K0CC", "1k, 0.1%, 15 ppm, 1/4 W", "the sense rectifier: the half-wave stage's input and feedback, the summer's half-wave input [RSR1, RSR2, RSR4]"),
    ("Sag", 1, "TE Connectivity (Neohm)", "YR1B2K0CC", "2k, 0.1%, 15 ppm, 1/4 W", "the sense rectifier: the summer's direct input [RSR3]"),
    ("Sag", 1, "TE Connectivity (Neohm)", "YR1B20KCC", "20k, 0.1%, 15 ppm, 1/4 W", "the sense rectifier: the summer's feedback (gain 10: 1 V/A) [RSRF]"),
    ("Sag", 1, "Analog Devices", "SSM2212RZ", "matched NPN pair, VOS 200 uV max, hFE 600 typ, SOIC-8", "the soft limiter's long-tailed pair (an exact tanh: VOS 200 uV is at most 33 mV of droop at rest) [QLX, QLY]"),
    ("Sag", 1, "TE Connectivity (Neohm)", "YR1B453KCC", "453k, 0.1%, 15 ppm, 1/4 W", "the pair's input stage, input (also the sense filter's load: 0.44 %, in its gain) [RLI1]"),
    ("Sag", 1, "TE Connectivity (Neohm)", "YR1B115KCC", "115k, 0.1%, 15 ppm, 1/4 W", "the pair's input stage, feedback: -0.2539, k = 10 VT at 20 C [RLIF]"),
    ("Sag", 2, Y, "MFR-25FBF52-100R", "1%, 1/4 W", "the pair's base stoppers [RLBX, RLBY]"),
    ("Sag", 2, "TE Connectivity (Neohm)", "YR1B100KCC", "100k, 0.1%, 15 ppm, 1/4 W", "the transimpedance stage: feedback and the other collector's return to Vr (their match sets the rest's offset: 5 mV at 0.1 %) [RLTF, RLTR]"),
    ("Sag", 2, "TDK", "FG28C0G2A101JNT06", "100 pF C0G, 100 V", "across the two 100k (10 us) [CLTF, CLTR]"),
    ("Sag", 2, "onsemi", "2N3904BU", "NPN, 40 V, 200 mA, TO-92", "the tail's Darlington current sink (collectors together) [QLTA, QLTB]"),
    ("Sag", 1, Y, "MFR-25FBF52-49K9", "1%, 1/4 W", "the tail sink's op-amp output to the Darlington base (RLTQ: with RLTP its output sits 5.99 x the junction stack above -15 V) [RLTQ]"),
    ("Sag", 1, Y, "MFR-25FBF52-10K", "1%, 1/4 W", "the Darlington base to -15 V (RLTP) [RLTP]"),
    ("Sag", 1, Y, "MFR-25FBF52-100K", "1%, 1/4 W", "the Darlington's second base to its emitter (RLTB: drains that transistor's collector leakage)"),
    ("Sag", 1, "TE Connectivity (Neohm)", "YR1B29K4CC", "29.4k, 0.1%, 15 ppm, 1/4 W", "the tail's emitter resistor: frac x 2.5 V / 29.4k (Dmax 8.47 V with the pair's alpha) [RLTE]"),
    ("Sag", 1, "TI", "LM4040C25ILPR", "2.5 V shunt reference, 0.5%, TO-92", "DURCHHANG's reference on the -15 V rail (Dmax tracks it) [not in the netlist]"),
    ("Sag", 1, Y, "MFR-25FBF52-10K", "1%, 1/4 W", "the LM4040C25's feed from ground (1.25 mA) [RLM4]"),
    ("Sag", 1, Y, "MFR-25FBF52-20K", "1%, 1/4 W", "Vr's divider from the 18 V supply, upper (Vr 6.0 V: its value is common to every Sag node) [RVRA]"),
    ("Sag", 1, Y, "MFR-25FBF52-10K", "1%, 1/4 W", "Vr's divider, lower [RVRB]"),
    ("Sag", 1, "KEMET", "R82DC4100AA60J", "1 uF PET, 63 V", "Vr's filter [CVRF]"),
    ("Sag", 4, "TE Connectivity (Neohm)", "YR1B10KCC", "10k, 0.1%, 15 ppm, 1/4 W", "the LM337's injection (x1.0 on reservoir - Vr): the two inputs, feedback and the + leg to ground [RNI1, RNI2, RNI3, RNI4]"),
    ("Sag", 2, "TE Connectivity (Neohm)", "YR1B102KCC", "102k, 0.1%, 15 ppm, 1/4 W", "the LM317's injection (x-11/30, kP kL): the two inputs [RPV1, RPV3]"),
    ("Sag", 2, "TE Connectivity (Neohm)", "YR1B37K4CC", "37.4k, 0.1%, 15 ppm, 1/4 W", "the LM317's injection: feedback and the + leg to ground (37.4k / 102k = 11/30 exactly) [RPV2, RPV4]"),
    # ---- REC / AMP jacks and the cab simulator (designed here from the engine's targets; the netlist stops at the jacks' divider)
    ("Jacks' divider", 1, Y, "MFR-25FBF52-19K1", "1%, 1/4 W", "the 1/20 divider's top (18 mW at the LM3886's clip) [RJK1]"),
    ("Jacks' divider", 1, Y, "MFR-25FBF52-1K00", "1%, 1/4 W", "the 1/20 divider's lower leg (v0.5 final: Clip's makeup moved ahead of the power amp, see BMK) [RJK2]"),
    ("Jacks", 2, "Nichicon", "UES1H100MPM", "10 uF bipolar, 50 V", "REC and AMP output coupling [not in the netlist]"),
    ("Jacks", 2, Y, "MFR-25FBF52-100R", "1%, 1/4 W", "REC and AMP build-out resistors [not in the netlist]"),
    ("Jacks", 2, Y, "MFR-25FBF52-100K", "1%, 1/4 W", "REC and AMP output bleeders [not in the netlist]"),
    ("Cab simulator", 2, "KEMET", "R82EC3100AA70J", "100 nF PET, 100 V", "Sallen-Key high-pass (unity): C, C; 100.9 Hz, Q 1.274 (target 101.09 Hz, Q 1.2775) [not in the netlist]"),
    ("Cab simulator", 1, Y, "MFR-25FRF52-6K19", "1%", "high-pass: caps' junction to the output [not in the netlist]"),
    ("Cab simulator", 1, Y, "MFR-25FRF52-40K2", "1%", "high-pass: + input to ground [not in the netlist]"),
    ("Cab simulator", 2, Y, "MFR-25FBF52-10K", "1%", "the inverter feeding the summer's direct input (unity) [not in the netlist]"),
    ("Cab simulator", 2, "KEMET", "R82EC2220AA50J", "22 nF PET, 100 V", "MFB band-pass 1 (from the high-pass): 277.9 Hz, Q 1.406, peak gain 1.003 (target 276.85 Hz, Q 1.4134) [not in the netlist]"),
    ("Cab simulator", 1, Y, "MFR-25FBF52-36K5", "1%", "band-pass 1 input [not in the netlist]"), ("Cab simulator", 1, "TE Connectivity (Neohm)", "YR1B12K4CC", "0.1%, 15 ppm, 1/4 W", "band-pass 1 to ground [not in the netlist]"), ("Cab simulator", 1, Y, "MFR-25FBF52-73K2", "1%", "band-pass 1 feedback [not in the netlist]"),
    ("Cab simulator", 2, "TDK", "FG28C0G2A103JRT06", "10 nF C0G, 100 V", "MFB band-pass 2: 2790.5 Hz, Q 2.709, peak gain 1.003 (target 2791.55 Hz, Q 2.7093) [not in the netlist]"),
    ("Cab simulator", 1, Y, "MFR-25FBF52-15K4", "1%", "band-pass 2 input [not in the netlist]"), ("Cab simulator", 1, "TE Connectivity (Neohm)", "YR1B1K13CC", "0.1%, 15 ppm, 1/4 W", "band-pass 2 to ground [not in the netlist]"), ("Cab simulator", 1, Y, "MFR-25FBF52-30K9", "1%", "band-pass 2 feedback [not in the netlist]"),
    ("Cab simulator", 1, Y, "MFR-25FBF52-34K", "1%", "summer: the direct input (Rc) [not in the netlist]"),
    ("Cab simulator", 1, Y, "MFR-25FBF52-14K3", "1%", "summer: band-pass 1 (a1 2.384, target 2.353: +0.1 dB at the 277 Hz peak) [not in the netlist]"),
    ("Cab simulator", 1, Y, "MFR-25FBF52-16K2", "1%", "summer: band-pass 2 (a2 2.106, target 2.108; only a 2022 listing found for this value) [not in the netlist]"),
    ("Cab simulator", 1, "TE Connectivity (Neohm)", "YR1B16K9CC", "0.1%, 15 ppm, 1/4 W", "summer feedback (with 340 ohm in series: 17.24k, the Presence 5 value of the old fixed part and level rheostat; 2026-12-13 the level is in gang C's tilt stage) [not in the netlist]"),
    ("Cab simulator", 1, Y, "MFR-25FBF52-340R", "1%", "summer feedback, the 340 ohm in series with 16.9k [not in the netlist]"),
    ("Cab simulator", 4, "TDK", "FG28C0G2A682JRT06", "6.8 nF C0G, 100 V", "the two Sallen-Key low-passes' feedback caps: 4863 Hz, Q 1.148 each (target 4855.7 Hz, Q 1.1474) [not in the netlist]"),
    ("Cab simulator", 4, "TDK", "FG28C0G2A102JNT06", "1 nF C0G, 100 V", "the low-passes' caps to ground [not in the netlist]"),
    ("Cab simulator", 2, Y, "MFR-25FBF52-7K5", "1%", "the low-passes' first resistors [not in the netlist]"), ("Cab simulator", 2, Y, "MFR-25FBF52-21K", "1%", "the low-passes' second resistors [not in the netlist]"),
    # Presence gang C (2026-12-13, plain pots): a tilt stage after the low-passes (one OPA2134 half, inverting) and a unity inverter (the
    # other half): +/-5 dB about 2.5 kHz, level-neutral (the engine's PresPots::tiltC)
    ("Cab simulator", 2, P11, "P11A module, 4.7k, taper A (linear), special code J145", P11_J145, "PRÄSENZ's gang C: two modules on the Presence shaft; module 1 from the tilt stage's input to its output (the highs), module 2 the other way round (the lows) [not in the netlist]"),
    ("Cab simulator", 2, "TE Connectivity (Neohm)", "YR1B46K4CC", "0.1%, 15 ppm, 1/4 W", "the tilt stage's input and feedback resistors [not in the netlist]"),
    ("Cab simulator", 1, "TE Connectivity (Neohm)", "YR1B59KCC", "0.1%, 15 ppm, 1/4 W", "module 1's wiper to the tilt capacitor [not in the netlist]"),
    ("Cab simulator", 1, "KEMET", "C317C821F1G5TA", "820 pF C0G (GoldMax 300), 1%, 100 V, 5.08 mm (sheet C1049)", "the tilt capacitor, to the inverting input [not in the netlist]"),
    ("Cab simulator", 1, "TE Connectivity (Neohm)", "YR1B137KCC", "0.1%, 15 ppm, 1/4 W", "module 2's wiper to the inverting input [not in the netlist]"),
    ("Cab simulator", 2, "TE Connectivity (Neohm)", "YR1B10KCC", "0.1%, 15 ppm, 1/4 W", "the unity inverter after the tilt stage [not in the netlist]"),
    # ---- jacks and switches
    ("Panel", 1, "Switchcraft", "11", "1/4 in mono, open frame", "input (EINGANG) [not in the netlist]"),
    ("Panel", 2, "Switchcraft", "11", "1/4 in mono, open frame", "REC and AMP outputs [not in the netlist]"),
    ("Panel", 1, "Switchcraft", "12A", "1/4 in mono, tip shunt closed until a plug is in", "speaker: rated power 24 W at the onset of clipping (19.7 V pk sine into 8 ohm); up to 43 W fully driven (18.6 V rms clipped); speaker 60 W or more (DESIGN \"Voice-coil heat at a DC fault\"); panel legend beside the jack: SPEAKER 8 OR 16 OHM, NOT 4. 24 W RATED, 43 W FULLY DRIVEN INTO 8 OHM; USE A SPEAKER RATED 60 W OR MORE. (4 ohm: the LM3886 would make about 90 W of heat, more than any heatsink can take from it, and its thermal shutdown would cut the sound in and out.) Its shunt is for the internal reactive speaker load (owed, below); RLD (470 ohm 2 W, below) is fitted permanently either way [not in the netlist]"),
    ("Panel", 1, "E-Switch", "100SP1T1B1M1QEH", "SPDT on-on, 5 A, solder lug", "HELL (one pole used: CBR / RBR in or out) [not in the netlist]"),
    ("Panel", 1, "C&K", "7301SYZQE", "3PDT on-none-on, 5 A, solder lug", "TIEF: three contacts in rhythm.py (CS1T's ground leg; the depth network's short; CFBT's short, RFBT) [not in the netlist]"),
    # ---- decoupling
    ("Decoupling", decoupling()[0], "TDK", "FG28X7R1H104KNT06", "100 nF X7R, 50 V", "one per decoupled supply pin, recounted per IC (computed: bom_parts.py SUPPLY_PINS, from the data sheets): " + "; ".join(decoupling()[1]) + " [not in the netlist]"),
    ("Decoupling", 6, "Panasonic", "EEU-FR1H470", "47 uF, 50 V", "bulk bypass where each rail enters the preamp, Clip and controller sections (2026-12-16: the controller section is gone with ANTRIEB's digital parts; this count is restated with Clip's +/-5 V at conv-clip's merge) [not in the netlist]"),
    ("Protection", 1, "Vishay", "PR02000204700JA100", "470 ohm, 5 %, 2 W at 70 C ambient (derated linearly above), 500 V, metal film, 0411 (PR01/PR02/PR03 doc. 28729, rev. 08-Jul-2025)", "RLD, fitted permanently across the speaker output after the switch: a defined load with no speaker, an open cable or voice coil, or a worn shunt contact (with JJK, below, the jacks stay under their bar with no speaker); 0.74 W at full output (18.6 V rms, 37 % of its rating up to 70 C inside the case), 26 V peak against 500 V"),
    ("Protection", 1, "InterFET", "PN4393", "N-JFET, TO-92, rDS(on) 100 ohm max, VGS(off) -0.5..-3 V, IGSS 0.1 nA max at 20 V, 25 C, V(BR)GSS -40 V (IF35060.R00, December 2018)", "JJK, the jacks' mute: drain on the jacks' divider tap (the 1k leg), source to ground, gate on B3's gate node gb3 (the same part as JB3A / JB3B), so the jacks are shorted whenever B3 is engaged; off in playing (null -97 dB or better on the four DIs; DESIGN \"The loop-closed mute\") [JJK]"),
    ("Protection", 2, "Texas Instruments", "LM4040BIM3-2.5/NOPB", "2.5 V shunt reference, grade B: +/-21 mV at 100 uA over -40..85 C (SNOS633N 5.8), IRMIN 65 uA max, stable with any capacitive load, SOT-23 (LM4040-N, SNOS633N rev. August 2025)", "the referenced DC detector's two references (+ from vcc15 through 1.5k; - cathode at 0, anode through 1.5k to vee15), each divided 27.4k / 10k to +/-0.668 V: DESIGN \"The referenced DC detector\" (XDRP, XDRN in supply.protection())"),
    # ---- owed
    ("Owed", 1, "", "TBD", "reactive, speaker-like; power rating from 43 W fully driven, with margin", "internal reactive speaker load on the 12A shunt (the designer's intent, 2026-11-27: with no cabinet plugged the power stage and the line-out sound stay the same): owed, not yet designed [not in the netlist]"),
]
