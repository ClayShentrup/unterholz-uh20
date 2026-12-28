"""aol.py: each op-amp macro part's open-loop DC gain (2026-12-17, the ruling on the ngrun singular audit: rhythm.opamp()'s
integrator had no DC conductance in its linear region, so any operating point that saturated an input tanh was singular and ngspice
reached it only by gmin stepping). Every macro now carries its part's own a0 as a leak across its integrator (R = a0 / gm, gm the
macro's small-signal input transconductance: 2 pi GBW C for rhythm.opamp()), so its pole sits at GBW / a0. a0 is the sheet's typical
at RL = 2 kOhm (one condition for every part), read on the rendered page; CORNER = "min" builds at the sheet minimum (the full-range
minimum where the sheet gives one), the named corner aol:min for the rows that depend on low-frequency loop gain (servo and DC-offset
rows): a builder sets aol.CORNER before it builds, and every macro then writes "* corner aol=min" (ngrun stamps it). Nothing else may
change a0 (no stand-ins: the 1G blocks._op carried and the Sag servo's 100 dB are gone).

The aol:min rows (every other row builds at typ): hardware/verify/level_pots_dc.py (the pots' DC from the op-amps' offset and
bias); the Clip DC studies (kn['clipdc']); power_thump.py's speaker-DC figures (the LPO / LM3886 servoed difference);
blocks_check.py's sag and reservoir rows, and any row built with supply.element('active') (the Sag servo)."""
CORNER = "typ"
A0 = {   # part: (typ dB, min dB, source)
    "OPA2197": (134.0, 110.0, "TI SBOS737C (rev. March 2018) p. 7, 6.7 Electrical Characteristics VS = +/-4..+/-18 V, OPEN-LOOP GAIN, VS = +/-18 V, "
                              "(V-) + 0.6 V < VO < (V+) - 0.6 V, RLOAD = 2 kOhm: 120 min / 134 typ at 25 C; TA = -40..+125 C: 110 min / 126 typ"),
    "OPA1655": (154.0, 134.0, "TI SBOS901C (rev. September 2022) p. 6, 6.6 Electrical Characteristics (25 C, VS = +/-18 V), AOL, "
                              "(V-) + 0.5 V <= VO <= (V+) - 0.5 V, RL = 2 kOhm: 134 min / 154 typ (no full-range row)"),
    "OPA2134": (120.0, 104.0, "TI SBOS058B (rev. November 2024) p. 7, 5.7 Electrical Characteristics (25 C, VS = +/-15 V), AOL, RL = 2 kOhm, "
                              "-13.8 V <= VO <= 13.5 V: 104 min / 120 typ (no full-range row)"),
    "OPA2140": (126.0, 108.0, "TI SBOS498F (rev. March 2023) p. 7, 6.7 Electrical Characteristics, AOL, VO = (V-) + 0.35 V to (V+) - 0.35 V, "
                              "RL = 2 kOhm: 114 min / 126 typ at 25 C; TA = -40..+125 C: 108 min"),
    "LM3886":  (115.0, 90.0,  "TI SNAS091C (rev. March 2013) p. 4, Electrical Characteristics, AVOL (DC test, note 8), |V+| = |V-| = 28 V, "
                              "RL = 2 kOhm, dVO = 40 V: 115 typical / 90 dB limit (AOQL)"),
    "LT1012":  (120.0, 106.0206, "Linear Technology LT1012A/LT1012 (1012afbs) p. 3, Electrical Characteristics (VS = +/-15 V, 25 C), AVOL, "
                              "VOUT = +/-10 V, RL >= 2 kOhm, LT1012AM/AC/AI: 300 min / 1000 typ V/mV; p. 6, 0..70 C, LT1012AC: 200 min V/mV "
                              "(120 / 106.02 dB; rendered pages)"),
}
def a0(part, corner=None):
    """the part's open-loop DC gain (V/V) at the corner (aol.CORNER unless given)"""
    c = corner or CORNER
    if c not in ("typ", "min"): raise ValueError(f"aol: corner {c!r} (typ or min)")
    return 10 ** (A0[part][0 if c == "typ" else 1] / 20)
def leak(part, gm, corner=None):
    """the leak across a macro's integrator for its part's a0: R = a0 / gm (ohm)"""
    return a0(part, corner) / gm
def corner_line():
    """the deck line that stamps the corner (none at typ, the design default)"""
    if CORNER not in ("typ", "min"): raise ValueError(f"aol: corner {CORNER!r}")
    return "" if CORNER == "typ" else f"* corner aol={CORNER}\n"
class GBW(float):
    """a part's GBW figure carrying the part's name, so rhythm.opamp() finds its a0 from the dict a call site passes"""
    def __new__(cls, v, part): o = float.__new__(cls, v); o.part = part; return o
def gbw(d):
    """d['gbw'] as a GBW that names d['part'] (rhythm.opamp()'s call sites pass aol.gbw(PART))"""
    return GBW(d["gbw"], d["part"])
