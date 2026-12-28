"""leak.py: leakage corners, built into a deck (2026-12-16, the ruling on the Sag sink; one mechanism for every block, and one
table for the three amps: UH-20, Hanwell and Rickhouse read the same sheet figures).

Leakage moves the operating point, so it is a corner of the circuit, like a tolerance, not a measurement. A named corner adds each
listed part's sheet-maximum leakage at the corner's temperature as a built element: a DC current source from n1 to n2 (a transistor's
collector -> base for ICBO / ICEX / ICES, a phototransistor's collector -> emitter for ICEO, a diode's cathode -> anode for IR). Default:
no corner, nothing added. leak() writes a "* leakage corner <name>: ..." comment line ahead of the source; ngrun reads it into the
stamp's corner= field, so every figure from such a deck names its corner.

Two kinds of entry.
  SHEET (semiconductors, a current): either
    - one number: the sheet's maximum at 25 C, the only temperature it gives; scaled by doubling per 10 C (DOUBLING_C), a stated
      assumption, not a sheet figure; or
    - a list of (C, A) sheet maxima; between two of them the larger of doubling per 10 C from the cooler (up to the hotter one's figure) and the line in log between the points (an assumption: the leakage is exponential in temperature
      between them; outside them, the end segment's slope). Where the sheet's two points are at different test voltages, the
      interpolation is between the points as printed (stated per entry).
  CAP (electrolytics, a formula in C and V, not a current): the sheet's leakage bound at rated voltage and its reference temperature,
    a stated temperature factor at the corner, and below rated voltage the bound taken linear in the voltage; cap_leak_r() gives the
    resistance across the part. A different kind on purpose: the bound scales with the part's value and voltage, not its type.
Parts with no sourced figure are not listed; a deck built at a corner with an unlisted part gets no element for it.

Each part's provenance is PROV[model]: the sheet, its revision and page, each point's temperature and test voltage, the leakage
quantity (ICBO / ICEX / ICES / ICEO / IR / formula), interpolated or doubled, and how the figure was read: "text" (pdftotext) or
"rendered page" (the page image, used wherever a micro sign decides the unit: pdftotext prints it as "m"). A part whose sheet is not on
disk says so. Fixed figures quoted beside a point (the 70 C value) are this module's own arithmetic, checked in selftest().
SPDX-License-Identifier: AGPL-3.0-or-later"""
import math

DOUBLING_C = 10.0
CORNERS = {"sheet70": 70.0}
SHEET = {
    "PN4393": [(25.0, 0.1e-9), (150.0, 0.2e-6)],   # IGSS at VGS 20 V (ID(OFF) at VDS 20 V the same figures)
    "J201": 100e-12,                               # 25 C only: doubled
    "GBU8D": [(25.0, 5e-6), (125.0, 500e-6)],      # IR at the rated voltage, per diode
    "1N5402": [(25.0, 10e-6), (100.0, 50e-6)],     # IR at the rated voltage
    "SMCJ43CA": 1e-6,                              # 25 C only (at 43 V): doubled
    "CSD19536": 1e-6,                              # IDSS, 25 C only (at VDS 80 V): doubled
    "SSM2212": 500e-12,                            # 25 C only (the hot row is a typical figure): doubled
    "Q2N3904": 50e-9,                              # 25 C only: doubled
    "MMBT5551": [(25.0, 50e-9), (100.0, 50e-6)],   # sheet points: interpolated in log
    "MMBT5401": [(25.0, 50e-9), (100.0, 50e-6)],
    "BZX79C10": 0.2e-6,                            # 25 C only (at VR 7 V): doubled
    "BZX79C12": 0.1e-6,                            # 25 C only (at VR 8 V): doubled
    "BZX79C13": 0.1e-6,                            # 25 C only (at VR 8 V): doubled
    "BZX79C15": 0.05e-6,                           # 25 C only (at VR 10.5 V): doubled
    "BZX79C18": 0.05e-6,                           # 25 C only (at VR 12.6 V): doubled
    "VO617A-3": 100e-9,                            # 25 C only (ICEO at VCE 10 V): doubled
    "TCET1100": 100e-9,                            # 25 C only (ICEO at VCE 20 V): doubled
    "BC556B": [(25.0, 100e-9), (125.0, 4.0e-6)],   # ICES, magnitudes (PNP); 40 V / 20 V points
    "BC546B": [(25.0, 15e-9), (125.0, 4.0e-6)],    # ICES; 70 V / 30 V points
    "BC846B": [(25.0, 15e-9), (150.0, 5.0e-6)],    # ICBO at VCB 30 V
    "BC856B": [(25.0, 15e-9), (150.0, 4.0e-6)],    # ICBO, magnitudes (PNP), at VCB 30 V
    "D1N4148": [(25.0, 25e-9), (150.0, 50e-6)],    # IR at VR 20 V
    "D1N4007": [(25.0, 10e-6), (100.0, 50e-6)],    # IR at the rated voltage
    "BAV199": [(25.0, 5e-9), (150.0, 80e-9)],      # IR at VR 75 V, per diode
}
CAP = {
    # k: the bound's coefficient (A per uF per V) at rated voltage; floor: the bound's minimum (A); t_ref: its temperature;
    # hot: the stated factor at each corner temperature (no factor at a temperature -> no figure: cap_leak_r raises)
    "UEP": dict(k=0.03e-6, floor=3e-6, t_ref=20.0, hot={70.0: 3.5}),
    "UES": dict(k=0.03e-6, floor=3e-6, t_ref=20.0, hot={70.0: 3.5}),
    "FR": dict(k=0.01e-6, floor=0.0, t_ref=20.0, hot={70.0: 3.5}),
}
PROV = {
    "UES": "Nichicon UES (MUSE ES, bipolar) series page: after 1 minute at rated voltage, not more than 0.03CV or 3 uA, whichever is greater; x3.5 at 70 C as the others: no UES sheet gives a factor; Nichicon's technical note, Fig. 1-12, shows about 2.0 from 20 to 70 C for a 50 V part and 3.8 for a 200 V one (typical curves, polar parts). Read from a distributor's copy (2026-12-25), sheet not on disk.",
    "PN4393": "InterFET 2N/PN/SMP4391-3 IF35060.R00 (December 2018), p. 2: IGSS 0.1 nA max at VGS 20 V, 25 C; 0.2 uA max at 150 C -> 2.26 nA at 70 C (doubled from 25 C, the larger); ID(OFF) at "
              "VGS 5 V the same two figures. Read: text. Not Central's PN4393 (0.2 uA at 100 C, 9.6 nA at 70 C): in the mute's place it clicks when hot (DESIGN).",
    "J201": "Linear Integrated Systems J201 series: IGSS 100 pA max at VGS -20 V, 25 C -> doubled, 2.3 nA at 70 C (at under 2 V here). Sheet not on disk. Read: neither.",
    "GBU8D": "Vishay GBU8A..GBU8M doc. 88616, p. 2: IR 5 uA max at 25 C, 500 uA at 125 C, rated voltage, per diode -> 113 uA at 70 C. Read: text.",
    "1N5402": "onsemi 1N5400/D, p. 2: IR 10 uA max at 25 C, 50 uA at 100 C, rated voltage -> 50 uA at 70 C (the 100 C figure). Read: text (the micro sign from the values).",
    "SMCJ43CA": "Littelfuse SMCJ series: IR 1 uA max at 43 V, 25 C -> doubled, 23 uA at 70 C. Read: text.",
    "CSD19536": "Texas Instruments CSD19536KCS SLPS485C, p. 3: IDSS 1 uA max at VDS 80 V, 25 C -> doubled, 23 uA at 70 C. Its IGSS (100 nA max at VGS 20 V, 25 C) is a gate oxide's "
                "and is taken the same at 70 C (power.py). Read: text.",
    "SSM2212": "Analog Devices SSM2212 rev. B (July 2010), p. 3: ICBO 25 pA typ, 500 pA max at VCB = VMAX, 25 C -> doubled, 11.3 nA at 70 C. Over -40 to 85 C the "
               "sheet prints 3 nA in the typical column and no maximum, so that row isn't used. Read: text (pA, nA).",
    "Q2N3904": "onsemi 2N3903/D rev. 9 (August 2021), p. 2: ICEX (VCE 30 V, VEB 3 V) and IBL 50 nA max at 25 C; no hot point -> "
               "doubled. Read: text (nA, no micro sign). The copy fetched 2026-12-16 is stamped Obsolete on p. 1; an earlier copy of "
               "the same rev. 9 is not.",
    "MMBT5551": "onsemi MMBT5551/D rev. 3 (September 2021), p. 2: ICBO 50 nA max at VCB 120 V, 25 C; 50 uA max at VCB 120 V, "
                "100 C -> interpolated. Read: rendered page (the 100 C unit). Stamped OBSOLETE on p. 2. SPICE name in the trees: "
                "Q2N5551.",
    "MMBT5401": "onsemi MMBT5401LT1/D rev. 16 (November 2026; MMBT5401L / SMMBT5401L / NSVMMBT5401L, active, no Obsolete "
                "stamp), p. 2: ICBO -50 nA max at VCB -120 V, 25 C; -50 uA max at VCB -120 V, 100 C -> interpolated. Read: "
                "rendered page (the 100 C unit). Second maker: Fairchild / onsemi MMBT5401/D rev. 2 (September 2017), PDF p. 3 "
                "(printed p. 2), the same two points, stamped OBSOLETE; rendered page. (Fairchild's 2N5401 rev. 2.1, the TO-92 "
                "part, prints one 25 C row, ICBO -50 uA, on its rendered page; not used.)",
    "BZX79C10": "onsemi BZX79C2V4/D rev. 5 (December 2023), p. 2: IR 0.2 uA max at VR 7 V, 25 C only -> doubled. Read: rendered "
                "page (pdftotext prints the column as mA).",
    "BZX79C12": "onsemi BZX79C2V4/D rev. 5 (December 2023), p. 2: IR 0.1 uA max at VR 8 V, 25 C only -> doubled. Read: rendered "
                "page (pdftotext prints the column as mA).",
    "BZX79C13": "onsemi BZX79C2V4/D rev. 5 (December 2023), p. 2: IR 0.1 uA max at VR 8 V, 25 C only -> doubled. Read: rendered "
                "page (pdftotext prints the column as mA).",
    "BZX79C15": "onsemi BZX79C2V4/D rev. 5 (December 2023), p. 2: IR 0.05 uA max at VR 10.5 V, 25 C only -> doubled. Read: rendered "
                "page (pdftotext prints the column as mA).",
    "BZX79C18": "onsemi BZX79C2V4/D rev. 5 (December 2023), p. 2: IR 0.05 uA max at VR 12.6 V, 25 C only -> doubled. Read: rendered "
                "page (pdftotext prints the column as mA); also read on the rendered page for the soft switch.",
    "VO617A-3": "Vishay VO617A doc. 83430 rev. 2.8 (22-Jan-2025), p. 3: ICEO 5 nA typ, 100 nA max at VCE 10 V, 25 C only -> doubled (up to 15 V here: taken the same). Read: text.",
    "TCET1100": "Vishay TCET1100 doc. 83503 rev. 2.5 (14-Apr-2026), p. 3: ICEO 100 nA max at VCE 20 V, IF 0, 25 C only -> doubled. "
                "Read: text (nA).",
    "BC556B": "onsemi BC556B/D rev. 3 (March 2007), p. 2: ICES 100 nA max at VCES -40 V, 25 C; 4.0 uA max at VCES -20 V, 125 C "
              "(different voltages: interpolated between the points as printed) -> 2.26 uA at 70 C. Read: rendered page (the "
              "125 C unit). No Obsolete stamp on this revision (p. 1 checked); the sheet gives no ICBO.",
    "BC546B": "onsemi BC546/D rev. 8 (August 2021), p. 2: ICES 15 nA max at VCE 70 V, VBE 0, 25 C; 4.0 uA max at VCE 30 V, 125 C "
              "(different voltages: interpolated between the points as printed) -> 0.339 uA at 70 C. Read: rendered page (the "
              "125 C unit). Stamped Obsolete (View Replacements) on p. 1.",
    "BC846B": "onsemi BC846ALT1/D rev. 21 (September 2026), p. 2: ICBO 15 nA max at VCB 30 V, 25 C; 5.0 uA max at VCB 30 V, 150 C -> "
              "0.339 uA at 70 C (nothing given above 30 V: the protection's 39 V taken at the same figure). Read: rendered "
              "page (the 150 C unit).",
    "BC856B": "onsemi BC856ALT1/D rev. 18 (November 2026), p. 3: ICBO -15 nA max at VCB -30 V, 25 C; -4.0 uA max at VCB -30 V, 150 C -> "
              "0.339 uA at 70 C. Read: rendered page (the 150 C unit).",
    "D1N4148": "Vishay / onsemi 1N4148 sheets, per Hanwell's citation (design.py, 2026-12-16), sheet not on disk: IR 25 nA max at "
               "VR 20 V, 25 C; 50 uA max at VR 20 V, 150 C -> 0.566 uA at 70 C; nothing given under 20 V, so the 20 V "
               "figure stands for any reverse bias. Read: neither (not on disk).",
    "D1N4007": "onsemi 1N4001/D rev. 18 (June 2024), p. 2: maximum reverse current at rated DC voltage 10 uA at 25 C, 50 uA at 100 C -> "
               "50 uA at 70 C, the 100 C figure (at 1000 V; 81 V here). Read: text, the unit's micro sign from the values.",
    "BAV199": "NXP BAV199 product data sheet (2001 Oct 12; Nexperia cover notice), PDF p. 4: IR 5 nA max at VR 75 V, 25 C; 80 nA max "
              "at VR 75 V, Tj 150 C -> 80 nA at 70 C (the 150 C figure); per diode. Read: text (nA).",
    "FR": "Panasonic FR (EEU-FR1H220), catalog page: not more than 0.01CV uA after 2 minutes at 20 C, rated voltage (11 uA for 22 uF, 50 V). Read: text, a distributor's copy. The factor "
          "x3.5 at 70 C is UEP's, assumed.",
    "UEP": "Nichicon UEP (bipolar) series page, leakage row: after 5 minutes at rated voltage, 20 C, not more than 0.03CV or 3 uA, "
           "whichever is greater (C in uF, V in volts, result in uA). Read: text, an extract on disk whose PDF and revision are not. "
           "Factor x3.5 at 70 C per Hanwell's citation, sheet not on disk: Nichicon CAT.8101C 2-5-2 (2-3x at 65 C, 3-5x at 85 C, "
           "the upper bounds interpolated). Below rated voltage taken linear in the voltage: a bound (CAT.8101C Fig. 2-2 falls "
           "faster), formula.",
}
ALIASES = {"J4393X": "PN4393", "J201MX": "J201", "DBR": "GBU8D", "DHU": "1N5402", "DSMCJ43CA": "SMCJ43CA", "QSSM2212": "SSM2212", "Q2N5551": "MMBT5551", "Q2N5401": "MMBT5401", "1N4148": "D1N4148"}
# the names blocks.py used before this module (kept so its callers need no change)
LEAK_SHEET, LEAK_CORNERS, LEAK_DOUBLING_C = SHEET, CORNERS, DOUBLING_C


def sheet_max(model, temp_c):
    """a part's sheet-maximum leakage (A) at temp_c, or 0 for an unlisted part"""
    e = SHEET.get(ALIASES.get(model, model))
    return 0.0 if e is None else at(e, temp_c)


def at(e, temp_c):
    """a sheet entry (one 25 C maximum, or a list of (C, A) maxima) taken to temp_c by the rule above"""
    if not isinstance(e, (list, tuple)): return e * 2.0 ** ((temp_c - 25.0) / DOUBLING_C)
    pts = sorted(e)
    if len(pts) == 1: return pts[0][1] * 2.0 ** ((temp_c - pts[0][0]) / DOUBLING_C)
    i = 0
    while i < len(pts) - 2 and temp_c > pts[i + 1][0]: i += 1
    (t0, a0), (t1, a1) = pts[i], pts[i + 1]
    line = math.exp(math.log(a0) + (math.log(a1) - math.log(a0)) * (temp_c - t0) / (t1 - t0))
    # (2026-12-25, the family's rule) between two points the larger of the line and doubling per 10 C from the cooler one, but never over the hotter point's own maximum: leakage only grows with heat
    return max(line, min(a0 * 2.0 ** ((temp_c - t0) / DOUBLING_C), a1)) if t0 < temp_c < t1 else line


def leak_amps(model, corner):
    """the sheet-maximum leakage of a part at a named corner (0 with no corner or an unlisted part)"""
    if not corner: return 0.0
    if corner not in CORNERS: raise ValueError(f"unknown leakage corner {corner!r} (known: {sorted(CORNERS)})")
    return sheet_max(model, CORNERS[corner])


def cap_leak_r(model, c_farads, v_rated, corner, v_applied=None):
    """the leakage resistance (ohms) across an electrolytic at a named corner: the bound at rated voltage x the corner's stated
    factor, linear in the voltage below rating (so the same resistance at any applied voltage up to v_rated); None with no corner
    or an unlisted series; a corner temperature with no stated factor raises"""
    if not corner: return None
    if corner not in CORNERS: raise ValueError(f"unknown leakage corner {corner!r} (known: {sorted(CORNERS)})")
    e = CAP.get(model)
    if e is None: return None
    t = CORNERS[corner]
    if t not in e["hot"]: raise ValueError(f"{model}: no stated leakage factor at {t:g} C")
    if v_applied is not None and v_applied > v_rated: raise ValueError(f"{model}: {v_applied} V over its {v_rated} V rating")
    i_rated = e["hot"][t] * max(e["k"] * c_farads * 1e6 * v_rated, e["floor"])
    return v_rated / i_rated


INS = {
    # the other capacitors' insulation, ohms at 25 C: up to small uF the least resistance, above it the least resistance x capacitance (ohm x uF); hot: what is left of it at 70 C, endurance included
    "PET": dict(small=0.33, r=15e9, rc=5e9, hot=0.5 / 25),          # KEMET R82 (F3101), 63 / 100 V: >= 15 000 Mohm to 0.33 uF, >= 5000 Mohm x uF to 1 uF
    "PET-R60": dict(small=0.33, r=3.75e9, rc=1.25e9, hot=0.5 / 25), # KEMET R60 (F3103), up to 100 V: >= 3750 Mohm, >= 1250 Mohm x uF
    "PET-MKS2": dict(small=0.33, r=10e9, rc=1.25e9, hot=0.5 / 25),  # WIMA MKS 2, 63 V: 1 x 10^4 Mohm, 1250 s above 0.33 uF
    "PP": dict(small=0.33, r=100e9, rc=30e9, hot=0.5 / 20),         # WIMA MKP 4: 1 x 10^5 Mohm, 30 000 s
    "C0G": dict(small=0.01, r=100e9, rc=1e9, hot=0.1),              # KEMET C1049, TDK FG: 100 Gohm or 1000 Mohm x uF; a tenth of it at 125 C
    "X7R": dict(small=0.05, r=10e9, rc=0.5e9, hot=0.1),             # TDK FG: 10 Gohm or 500 Mohm x uF
}


def ins_r(kind, c_farads, corner):
    """the insulation resistance (ohms) of a film or ceramic capacitor at a named corner (70 C only). The sheets give the 25 C minimum; half of it after endurance; the dielectric's fall to 85 C (PET 25 times,
    PP 20) is taken in full at 70: an assumption on the safe side, the family's (2026-12-25)"""
    if CORNERS[corner] != 70.0: raise ValueError(f"{kind}: no factor at {CORNERS[corner]:g} C")
    e = INS[kind]; u = c_farads * 1e6; return (e["r"] if u <= e["small"] else e["rc"] / u) * e["hot"]


def how(model):
    e = SHEET.get(ALIASES.get(model, model))
    return "interpolated between sheet points" if isinstance(e, (list, tuple)) and len(e) > 1 else f"the 25 C sheet maximum doubled per {DOUBLING_C:g} C"


def leak(tag, c, b, model, corner):
    """the corner's leakage element for one part, current from node c to node b (collector -> base, collector -> emitter, or
    cathode -> anode), preceded by the "* leakage corner" line ngrun reads; "" with no corner or an unlisted part"""
    i = leak_amps(model, corner)
    if i <= 0: return ""
    return (f"* leakage corner {corner}: {model} sheet maximum at {CORNERS[corner]:g} C ({how(model)}), {c} -> {b}\n"
            f"ILK{tag} {c} {b} DC {i:.6g}\n")


def selftest():
    ok = True
    def chk(name, cond):
        nonlocal ok; ok &= bool(cond); print(f"  {'ok' if cond else 'FAIL'}  {name}")
    near = lambda a, b, rel=1e-3: abs(a - b) <= rel * abs(b)
    chk("MMBT5551 at 70 C: 3.15 uA (interpolated)", abs(leak_amps("MMBT5551", "sheet70") - 3.1548e-6) < 1e-9)
    chk("Q2N5551 alias = MMBT5551", leak_amps("Q2N5551", "sheet70") == leak_amps("MMBT5551", "sheet70"))
    chk("MMBT5401 at 70 C: 3.15 uA", abs(leak_amps("MMBT5401", "sheet70") - 3.1548e-6) < 1e-9)
    chk("Q2N3904 at 70 C: 1.13 uA (doubled)", abs(leak_amps("Q2N3904", "sheet70") - 1.13137e-6) < 1e-10)
    chk("BZX79C12 at 70 C: 2.26 uA", abs(leak_amps("BZX79C12", "sheet70") - 2.26274e-6) < 1e-10)
    chk("BZX79C10 / C13 / C15 / C18 at 70 C: 4.53 / 2.26 / 1.13 / 1.13 uA (doubled)", all(abs(leak_amps(m, "sheet70") - v) < 1e-10 for m, v in (("BZX79C10", 4.52548e-6), ("BZX79C13", 2.26274e-6), ("BZX79C15", 1.13137e-6), ("BZX79C18", 1.13137e-6))))
    chk("Q2N5401 alias = MMBT5401", leak_amps("Q2N5401", "sheet70") == leak_amps("MMBT5401", "sheet70") > 0)
    chk("TCET1100 at 70 C: 2.26 uA", abs(leak_amps("TCET1100", "sheet70") - 2.26274e-6) < 1e-10)
    chk("sheet points reproduced at 25 and 100 C", abs(sheet_max("MMBT5551", 25) - 50e-9) < 1e-15 and abs(sheet_max("MMBT5551", 100) - 50e-6) < 1e-12)
    # the Hanwell entries: every sheet point reproduced at its own temperature, and the 70 C figures quoted in PROV / by Hanwell
    for m in ("BC556B", "BC546B", "D1N4148", "BAV199"):
        chk(f"{m} sheet points reproduced at their temperatures", all(near(sheet_max(m, t), a, 1e-12) for t, a in SHEET[m]))
    chk("BC556B at 70 C: 2.26 uA (doubled from 25 C, the larger)", near(leak_amps("BC556B", "sheet70"), 2.2627e-6))
    chk("BC546B at 70 C: 0.339 uA", near(leak_amps("BC546B", "sheet70"), 0.33941e-6))
    chk("D1N4148 at 70 C: 0.566 uA; 1N4148 alias", near(leak_amps("D1N4148", "sheet70"), 0.56569e-6) and leak_amps("1N4148", "sheet70") == leak_amps("D1N4148", "sheet70"))
    chk("BAV199 and D1N4007 at 70 C: held at the hotter point's own 80 nA / 50 uA", near(leak_amps("BAV199", "sheet70"), 80e-9) and near(leak_amps("D1N4007", "sheet70"), 50e-6))
    hw = lambda c, vr=25.0: vr / (3.5 * max(0.03e-6 * c * 1e6 * vr, 3e-6))   # Hanwell's leak_r_uep, as its design.py states it
    chk("UEP 10 uF 25 V: 952 k at 70 C, = Hanwell's formula", near(cap_leak_r("UEP", 10e-6, 25.0, "sheet70"), 952.38e3) and near(cap_leak_r("UEP", 10e-6, 25.0, "sheet70"), hw(10e-6), 1e-12))
    chk("UEP 1 uF 25 V: the 3 uA floor (2.38 M)", near(cap_leak_r("UEP", 1e-6, 25.0, "sheet70"), 2.381e6) and near(cap_leak_r("UEP", 1e-6, 25.0, "sheet70"), hw(1e-6), 1e-12))
    chk("UEP: no corner -> None; unlisted series -> None", cap_leak_r("UEP", 10e-6, 25.0, None) is None and cap_leak_r("XYZ", 10e-6, 25.0, "sheet70") is None)
    chk("every SHEET and CAP entry has a provenance line", all(m in PROV for m in list(SHEET) + list(CAP)))
    chk("no corner: nothing", leak("X", "c", "b", "Q2N3904", None) == "" and leak_amps("Q2N3904", "") == 0.0)
    chk("unlisted part: nothing", leak("X", "c", "b", "QNOSUCH", "sheet70") == "")
    chk("PN4393 (InterFET) at 70 C: 2.26 nA; J4393X alias", near(leak_amps("PN4393", "sheet70"), 2.2627e-9) and leak_amps("J4393X", "sheet70") == leak_amps("PN4393", "sheet70"))
    chk("FR 22 uF 50 V: 11 uA rated, 1.30 M at 70 C", near(cap_leak_r("FR", 22e-6, 50.0, "sheet70"), 1.2987e6))
    chk("QSSM2212 at 70 C: 11.3 nA (doubled)", near(leak_amps("QSSM2212", "sheet70"), 11.314e-9))
    s = leak("LTA", "ble", "bltb", "Q2N3904", "sheet70")
    chk("element and the ngrun comment line", s.startswith("* leakage corner sheet70: ") and "\nILKLTA ble bltb DC 1.13137e-06\n" in s)
    try: leak_amps("Q2N3904", "nope"); chk("unknown corner raises", False)
    except ValueError: chk("unknown corner raises", True)
    print("leak selftest:", "ok" if ok else "FAIL"); return ok


if __name__ == "__main__":
    import sys
    sys.exit(0 if selftest() else 1)
