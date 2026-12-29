"""pots.py: the knobs' pot laws as built (2026-12-13: no MCU and no digital pots ship). Each function is one pure function of the knob
(0..10, the shaft's rotation in tenths of its electrical travel) returning what the pot network sets; the engine's Engine::Pots
(source/dsp/UH20Engine.h), rhythm.py's netlist and hardware/verify/tone_pots.py all read these laws, and the specific-taper modules
are made to them (hardware/DESIGN.md, "The tone pots as built").

  HÖHEN     treble_t(k)   the share of the 25k divider below its wiper: (6^p - 1) / 5, p the PCHIP through 0/2.5/5/7.5/10 -> 0/3.00/5.75/8.05/10
  MITTEN    middle_r(k)   ohms, a 2.5k rheostat: 2.5k (4.5^p - 1) / 3.5, p through 0/2.5/5/7.5/8.2334/10 -> 0/1.70/3.35/6.90/8.2334/10
  TIEFEN    bass_r(k)     ohms, the stack's rheostat: 25k (0.1752 x + 0.4248 (2000^x - 1) / 1999), x = k / 10 (15k at 10)
            shelf_rb(k)   ohms, the bass shelf's boost element: 21.5k u^1.5 above Bass 5.1 (u = (k - 5.1) / 4.9), its land below
            shelf_rc(k)   ohms, the cut element: 50k v^2 below Bass 5.1 (v = (5.1 - k) / 5.1), its land above
  DURCHHANG sag_frac(k)   the 100k divider's ratio: the PCHIP through 0/2.5/5/7.5/10 -> 0/0.35/0.65/0.85/1 (v0.5 final), continuous to
            its CCW end (no switch: 2e-5 of the droop there, the wiper's 2 ohm)
  LAUT      level_frac(k / 10)  the divider's ratio, the engine's volumeLaw (2026-12-14): 21.3k into the top lug of a 71.3k specific-taper
            module whose share below the wiper is level_share(k) = level_frac(k / 10) / level_frac(1) (-3 dB at 10)
  SUMME     master_frac(k / 10)  the engine's masterLaw: LAUT's law to 8.5, then 2.5 easing to 1.2 dB per unit (2026-12-24): 42.2k into a
            57.5k module of its own table, master_share(k) (0.576 at 10, -4.79 dB)
  LAUT, SUMME mute_share(k)  each shaft's second module, the mute: a divider whose wiper sits on a conductive land joined to its top lug
            from knob 0.2 up (ratio 1) and runs down its track to the ground lug below: 1 - (1 - k / 0.2)^3 (C2 into the land), 0 at 0.
            SUMME's (100k, the makeup stage's input bias) after the wiper's 1u. (2026-12-15, topology B) LAUT's: laut_legs (27.7k
            into its 71.3k module) and laut_mute_legs (2.2M, through 1.30k from the level wiper, into the bass trim), see the end

As built every module adds its end resistance (P11: 2 ohm typical) at each end of its track: the *_built functions.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import math

RE = 2.0   # Vishay P11 end resistance (typical), each end of a track: the wiper on a conductive land reads this too


def knob_taper(xs, ys):
    """a monotone cubic (PCHIP: Fritsch-Carlson slopes with SciPy's end slopes) through (xs, ys): the engine's KnobTaper"""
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


TREBLE_P = knob_taper([0, 2.5, 5, 7.5, 10], [0, 3.00, 5.75, 8.05, 10])
MIDDLE_P = knob_taper([0, 2.5, 5, 7.5, 8.2334, 10], [0, 1.70, 3.35, 6.90, 8.2334, 10])
R_TREBLE, R_MIDDLE, R_BASS = 25e3, 2.5e3, 25e3
BS = dict(rf=15e3, rg=10e3, cb=15e-9, cc=22e-9, bmax=21.5e3, cmax=50e3, bp=1.5, cp=2.0, ref=5.1)   # the shelf (bp 1.5: 2026-12-13)
SAG_P = knob_taper([0, 2.5, 5, 7.5, 10], [0, 0.35, 0.65, 0.85, 1.0])   # (v0.5 final) DURCHHANG's share against the knob
R_SAG = 100e3


def _k(k): return min(max(float(k), 0.0), 10.0)
def treble_t(k): return (6.0 ** (TREBLE_P(_k(k)) / 10) - 1) / 5
def middle_r(k): return R_MIDDLE * (4.5 ** (MIDDLE_P(_k(k)) / 10) - 1) / 3.5
def bass_r(k): x = _k(k) / 10; return R_BASS * (0.1752 * x + 0.4248 * (2000.0 ** x - 1) / 1999)
def shelf_rb(k):
    k = _k(k); return BS["bmax"] * ((k - BS["ref"]) / (10 - BS["ref"])) ** BS["bp"] if k > BS["ref"] else 0.0
def shelf_rc(k):
    k = _k(k); return BS["cmax"] * ((BS["ref"] - k) / BS["ref"]) ** BS["cp"] if k < BS["ref"] else 0.0
def sag_frac(k): return min(max(SAG_P(_k(k)), 0.0), 1.0)
R_LEVEL, R_LEVEL_TOP = 71.3e3, 29.4e3   # the 2026-12-14 design's module and the E96 resistor ahead of its top lug (both shafts until 2026-12-24): legs 100k together, ratio 0.708 at 10
# SUMME's divider: RMS (R_SUMME_TOP, 42.2k) ahead of its 57.5k module's top lug, R4 (R_SUMME_SER, 4.7k) ahead of that; the legs' total stays
# 100k, so nothing below Master 8.5 moves (0.015 dB). 29.4k and 71.3k until its top was eased (master_frac).
# (2026-12-15) Master (b) (RMS 0, R4 1k: 82931a7) is withdrawn: it drove the power section 4.4 dB harder at the same Master number
# (DESIGN, "SUMME's range"); the top of Master is the design's own, the law the pristine grid was drawn on
R_SUMME, R_SUMME_TOP, R_SUMME_SER = 57.5e3, 42.2e3, 4.7e3
def level_law(x):
    """the engine's levelLaw: 40 dB exponential (4 dB per knob unit, 0.1 at half); below 0.02 a cubic meeting it C2, 0 at 0"""
    X0 = 0.02
    if x >= X0: return 10 ** (-2 * (1 - x))
    k = 2 * math.log(10); L0 = 10 ** (-2 * (1 - X0)); S0 = k * L0; C0 = k * k * L0
    c = (C0 * X0 * X0 / 2 - S0 * X0 + L0) / X0 ** 3; b = (C0 - 6 * c * X0) / 2; a = S0 - 2 * b * X0 - 3 * c * X0 * X0
    return x * (a + x * (b + c * x))
def level_frac(x):
    """LAUT's track (x = rotation 0..1): the engine's volumeLaw, the level law to 7.5, then its slope easing from 4 to
    2.5 dB per unit over 7.5..8.5 (smoothstep); 10 is -3 dB"""
    x = min(max(float(x), 0.0), 1.0); u = 10 * x
    if u <= 7.5: return level_law(x)
    a = min(u - 7.5, 1.0); db = -10 + 4 * a - 1.5 * (a ** 3 - a ** 4 / 2) + (2.5 * (u - 8.5) if u > 8.5 else 0.0)
    return 10 ** (db / 20)
def master_frac(x):
    """SUMME's track (2026-12-24): the engine's masterLaw, LAUT's law to 8.5, then its slope easing from 2.5 to 1.2 dB per unit over
    8.5..8.75 (smoothstep); 10 is -4.79 dB. At 2.5 to the top a chord's intermodulation spread past every reference amp's"""
    u = 10 * min(max(float(x), 0.0), 1.0); v = level_frac(x)
    if u <= 8.5: return v
    b = min((u - 8.5) * 4, 1.0); return v * 10 ** (-1.3 * (0.25 * (b ** 3 - b ** 4 / 2) + max(u - 8.75, 0.0)) / 20)

# ---- as built: each module's end resistance at both ends of its track
def treble_legs(k):
    """(upper, lower): HÖHEN's track from its top lug to the wiper and from the wiper to its bottom lug, ohms"""
    t = treble_t(k); return RE + R_TREBLE * (1 - t), RE + R_TREBLE * t
def middle_built(k): return RE + middle_r(k)
def bass_built(k): return RE + bass_r(k)
def shelf_rb_built(k): return RE + shelf_rb(k)
def shelf_rc_built(k): return RE + shelf_rc(k)
def level_share(k): return level_frac(_k(k) / 10) / level_frac(1.0)
def master_share(k): return master_frac(_k(k) / 10) / master_frac(1.0)
def level_legs(k, top=None):
    """(top, bottom): SUMME's divider, ohms: the source through R_SUMME_TOP (RMS, 42.2k; top= another) and the module's track
    to the wiper, and the wiper to its ground lug; at the CCW stop the wiper sits on the end (2 ohm to ground: the knob's own mute)"""
    s = master_share(k); return (R_SUMME_TOP if top is None else top) + RE + R_SUMME * (1 - s), RE + R_SUMME * s
MUTE_KM, R_MUTE_V, R_MUTE_M = 0.2, 2.2e6, 100e3   # (2026-12-15, topology B) LAUT's mute 2.2M (P11S's largest), its CW lug on the level wiper (no follower, no DC block)
def mute_share(k):
    """the mute module's share below its wiper: 1 (the land) from knob MUTE_KM up, 1 - (1 - k / MUTE_KM)^3 below, 0 at 0"""
    k = _k(k); return 1.0 if k >= MUTE_KM else 1 - (1 - k / MUTE_KM) ** 3
def mute_legs(k, total):
    """(top, bottom): a mute module of the given total, its top lug to the wiper and the wiper to its ground lug, ohms"""
    s = mute_share(k); return RE + total * (1 - s), RE + total * s
def sag_built(k):
    """DURCHHANG's divider ratio as built (the wiper into an op-amp's input: unloaded); RE / (R + 2 RE) = 2e-5 at its CCW end"""
    return (RE + R_SAG * sag_frac(k)) / (R_SAG + 2 * RE)


# ---- (2026-12-15, topology B) LAUT: no follower at its wiper. Its level module drives its mute module (2.2M) directly, and the mute's wiper
# the bass trim (15n || (205n + r) into Q2's 100k). The engine's Pots::lautShare / lautMuteShare; the design model and the reasons are there.
# (2026-12-24, R164) R_LAUT_TOP 28.7k -> 21.3k: the signal reaches the stack at 0.925 of the drain follower's level (rhythm.CK_*), and this
# resistor gives the 0.67 dB back. What follows is the 28.7k's fit.
# LAUT keeps the 2026-12-14 module and table (R_LEVEL, level_share) with its fixed resistor refit: R_LAUT_TOP (28.7k, 0.1 %, E192) ahead of its
# top lug, fitted minimax to (A)'s gain (the module into 100k behind 29.4k, a 10k source): worst 0.053 dB over knob 0.05..10, at 0.05
# (the engine's LAUT_RT). (2026-12-15, laut0) R_LAUT_SER, the 1.30k from the wiper to the mute's CW lug, is gone (0): it trimmed the fit
# to 0.023 dB, and its noise straight into Q2's gate was LAUT's whole hiss excess against v0.4.1 (+0.15 dB A at the defaults, matched)
R_LAUT, R_LAUT_TOP, R_LAUT_SER = 71.3e3, 21.3e3, 0.0
MUTE_RVA, MUTE_ZA, MUTE_ZB = 10e3, 10e3, 100e3
def _par(a, b): return a * b / (a + b)
def leg_for(g, T, Z):
    """the bottom leg b (ohms) of a divider of total T into a load Z giving the ratio g: g b^2 + (Z - g T) b - g T Z = 0"""
    q = Z - g * T; return 2 * g * T * Z / (q + math.sqrt(q * q + 4 * g * g * T * Z)) if g > 0 else 0.0
def laut_share(k):
    """LAUT's level module's share below the wiper"""
    return level_share(k)
def laut_legs(k):
    """(top, bottom): LAUT's divider, ohms: 27.7k and its module's track to the wiper, the wiper to its ground lug"""
    s = laut_share(k); return R_LAUT_TOP + RE + R_LAUT * (1 - s), RE + R_LAUT * s
def laut_mute_share(k):
    """LAUT's mute module refit: below its land its loaded ratio (into 100k) is the 10k module's into 10k (its track's, without the
    ends), each against its own land; 1 on the land"""
    k = _k(k)
    if k >= MUTE_KM: return 1.0
    r = lambda t, b, z: _par(b, z) / (t + _par(b, z)) if b > 0 else 0.0
    sh = mute_share(k); gA = r(MUTE_RVA * (1 - sh), MUTE_RVA * sh, MUTE_ZA) / r(0.0, MUTE_RVA, MUTE_ZA)
    g = gA * r(R_LAUT_SER + RE, RE + R_MUTE_V, MUTE_ZB)   # R_LAUT_SER ahead of its CW lug is part of the divider
    return min(max((leg_for(g, R_LAUT_SER + R_MUTE_V + 2 * RE, MUTE_ZB) - RE) / R_MUTE_V, 0.0), 1.0)
def laut_mute_legs(k):
    s = laut_mute_share(k); return RE + R_MUTE_V * (1 - s), RE + R_MUTE_V * s


# ---- (2026-12-16, C3) CLIP: Clip's feedback module at Q3 (CLIP-H's successor). Clip relieves Q3 by series feedback into its source
# (rhythm.py c3_stage, DESIGN "Clip at Q3: series feedback (C3)"): the inverted drain w = -v_d through C3_RTOP into the CW lug of a 10k
# module whose CCW lug is grounded (form B: the inverter attenuates, the module sits straight across w); its wiper (a follower) drives CS3's bottom. The share below the wiper sets beta = v_wiper / w, and
# Q3's gain falls by F = 1 + G0 beta (G0 = gm Rd on the J201 card, the figure the summer's R2 is cut to). At Clip 0 the wiper sits on a
# land at the CCW lug (RE to ground: beta 2.9e-5, F 1.0011: Q3's drain 0.010 dB below today's, the summer's output exact); at Clip 10 (F 6.63, today's -16.43 dB as feedback) it
# is 0.9939 of the track (form B): the module's whole travel carries the knob.
# (2026-12-17, form B) the module straight across an attenuating inverter's output (gain C3_GI = 1.47k / 9.98k)
# instead of under a fixed 58.3k: its total no longer enters beta (the hold's unit spread at Clip 10: 0.21 dB p95 against 0.62)
C3_G0, C3_RMOD, C3_GI = 38.45, 10e3, 1.47e3 / 9.98e3
def c3_beta(F): return max(float(F) - 1.0, 0.0) / C3_G0
def c3_share(F):
    """the C3 module's share below its wiper for the feedback factor F: beta / GI = (RE + RMOD p) / (2 RE + RMOD) (0 on the land)"""
    return min(max((c3_beta(F) / C3_GI * (2 * RE + C3_RMOD) - RE) / C3_RMOD, 0.0), 1.0)
def c3_legs(F):
    """(top, bottom): the module's CW lug to its wiper and the wiper to its grounded CCW lug, ohms (RE at each end)"""
    p = c3_share(F); return RE + C3_RMOD * (1 - p), RE + C3_RMOD * p
# (2026-12-16, R063 / R4: conv-clip 9823efa, a candidate) the hold's profile 'f81': the hold's fraction of its Clip 10 value at Clip 1..9
# (the minimax fit over Masters 1.5..10), read between the steps by a monotone cubic through 0, the nine values and 1 (each end extended
# linearly): the engine's HOLD_R4 / stepAt. Under C3 the hold is a feedback factor, F = 10^(-hold dB / 20); this table is the law refit's
# starting profile and is NOT yet read by the netlist, which takes the hold from the engine's controller (tree_S's clip_ctl, the drive's
# own taper) until the refit (DESIGN "Clip at Q3: series feedback (C3)").
HOLD_R4 = (0.023, 0.053, 0.097, 0.160, 0.250, 0.383, 0.683, 0.858, 0.950)
def _pchip4(p, t):
    sl = lambda a, b: 2 / (1 / a + 1 / b) if a * b > 0 else 0.0
    d0, d1, d2 = p[1] - p[0], p[2] - p[1], p[3] - p[2]; m1, m2 = sl(d0, d1), sl(d1, d2)
    return (2 * t ** 3 - 3 * t ** 2 + 1) * p[1] + (t ** 3 - 2 * t ** 2 + t) * m1 + (-2 * t ** 3 + 3 * t ** 2) * p[2] + (t ** 3 - t ** 2) * m2
def hold_r4(k):
    """the f81 profile at knob k (0..10): 0 at Clip 0, 1 at Clip 10 (the engine's stepAt over HOLD_R4)"""
    x = min(max(float(k), 0.0), 10.0); i = min(9, int(math.floor(x))); fr = x - i; tb = HOLD_R4
    at = lambda j: -tb[0] if j < 0 else 0.0 if j == 0 else 1.0 if j == 10 else 2.0 - tb[8] if j > 10 else tb[j - 1]
    return _pchip4([at(i - 1), at(i), at(i + 1), at(i + 2)], fr)


# ---- (2026-12-16, C3; R064: the pad leg as plain parts, owned by Clip) the Q2 -> Q3 pad's V / D leg, ported from antrieb 48bb78d
# (hardware/spice/pots.py, DESIGN "The pad's V / D leg"): PAD-V (2.2M P11S on LAUT's shaft) + 3.57k + PAD-D (2.2M P11S on ANTRIEB's
# shaft) in series, R0 across, from Q3's gate to ground beside R3H. In rhythm.py as its parts (pad_leg_parts); the knobs as rotation.
# PAD-V / PAD-D: the engine's AntPots::padV / padD (tables at 2.5 % of rotation). PADV_R: PAD-V's wiper-to-lug resistance (its 2 ohm
# end in it) plus the fixed PAD_RSV in series, PCHIP through the log of that sum (the module ends on its termination at Volume 10);
# PADD_R: PAD-D's, PCHIP through log ohms. R3VD = PAD_R0 || (PAD_RSV + PAD-V + PAD-D)
# (2026-12-16, C3) in this tree the leg's load is C3's fixed 10.0k (R3H), not CLIP-H's 10.004k track: R0's small part 52.3 ohm (was
# 34.8) keeps the pad's 6.8k rest exact (G0 = 1 / RREST - 1 / (2 (RT + RE) + RSV), RREST = 1 / (1 / 6800 - 1 / RH))
PAD_RT, PAD_RSV, PAD_R0, PAD_RH = 2.2e6, 3.57e3, 21.3e3 + 52.3, 10.0e3
# ---- ANTRIEB (2026-12-16, the design rule 2026-12-09: no MCU and no digital pots ship): the Drive knob's shaft on plain P11 modules, the
# engine's AntPots and its laws (source/dsp/UH20Engine.h; hardware/DESIGN.md, "ANTRIEB on plain pots": tables, tolerances, the matched
# set). k is the knob's rotation (0..10); d = drive_taper(k) the circuit position the firmware's laws were written in. Each module's
# share is its law read back through its own network, so the nominal netlist is the law.
#   DRV-P  drv_legs(k)    100k divider (P11S, +/-5 %): (the shelf to the wiper, the wiper to RBOT), share level_law(d / 10)
#   DRV-B  blend_legs(k)  10k divider, CCW lug at BN1 (clean), CW lug at BN2 (Drive inverter), wiper to BN3; a land joined to its CW lug
#   DRV-O  dop_legs(k)    10k divider across the Drive inverter's output (CW) and the reference (CCW), its wiper through O_RF2 to the
#                         inverter's summing node (O_RF1 from the output, O_RIN 1M from the stage); a land joined to its CCW lug
#   DRV-T  thr_legs(k)    10k divider across the 9 V reference (its reference lug) and ground, its wiper through T_RX into the
#                         threshold amp's summing node (T_RG to ground, T_RF from the output; + input at Vp)
#   PAD-D  pad_d(k)       ohms, a 2.2M rheostat; in series with LAUT's PAD-V and its 3.57k (pad_v(volume)), PAD_R0 across: pad_leg(volume, k)
DT_A, DT_C = 0.50, 0.28
def drive_taper(x):
    x = min(max(float(x), 0.0), 10.0); B = (10 - 10 * DT_A) / math.expm1(10 * DT_C); return DT_A * x + B * math.expm1(DT_C * x)
def drive_knob_for(d):
    lo, hi = 0.0, 10.0
    for _ in range(60):
        m = 0.5 * (lo + hi)
        if drive_taper(m) < d: lo = m
        else: hi = m
    return 0.5 * (lo + hi)
def _pot_pos(v): return min(math.sqrt(v * v + 0.0005 ** 2), 0.9995)   # the AD5292's floors: inside the DOP and threshold laws only (the firmware wrote them so)
def _cap_c1(h, w): return h if h < 1 - w else (1.0 if h > 1 + w else h - (h - (1 - w)) ** 2 / (4 * w))
def _ramp_c1(x, w): return 0.0 if x < -w else (x if x > w else (x + w) ** 2 / (4 * w))
R_DRV, R_BLD, R_BLD_TOP, R_DOP, R_THR, R_DRV_BOT = 100e3, 10e3, 11.3e3, 10e3, 10e3, 36.5e3
O_RIN, O_RF1, O_RF2 = 1e6 + 80.6e3, 1.15e6 + 4.78e3, 1e6 + 866e3 + 13.0e3
T_RF, T_RX, T_RG = 100e3, 249e3 + 1.24e3, 1.21e6 + 143e3
T_VP, T_VL = 18.0 * 15.4e3 / 25.4e3, 9.0
LIM_LAW = dict(thr=1.35, rtopt=165e3, rbott=330e3, lo_db=8.0, da=-3.0, db=8.0, hi_db=-1.5, ha=7.5, hb=10.0)   # the round 9-10b threshold law (DRV-T's table)
DOP_LAW = dict(base=1.25, k=0.5, lo=6.0)   # (2026-12-29, 4 V Drive stage) k=0.5 with R_DRV_BOT=36.5k and O_RF2=1.879M (dop(10)=0.6619)
BLEND_LAW = dict(k=2.5, span=0.5)          # (2026-12-29, 4 V Drive stage) round-10 pan law capped by R_BLD_TOP (11.3k) at 0.470
def _thev(s, R): a, b = RE + R * s, RE + R * (1 - s); return a / (a + b), a * b / (a + b)
def _invert(f, t, up):
    lo, hi = 0.0, 1.0
    for _ in range(56):
        m = 0.5 * (lo + hi)
        if (f(m) < t) == up: lo = m
        else: hi = m
    return 0.5 * (lo + hi)
# the laws (of the circuit position d)
def blend_law(d): u = min(max(d / 10 / BLEND_LAW["span"], 0), 1.2); return _cap_c1((BLEND_LAW["k"] ** u - 1) / (BLEND_LAW["k"] - 1), 0.05)
def dop_law(d):
    g = lambda x: 20 * math.log10(100e3 * _pot_pos(level_law(x / 10)) + R_DRV_BOT)
    return 10 ** ((DOP_LAW["base"] - DOP_LAW["k"] * _ramp_c1(g(d) - g(DOP_LO := DOP_LAW["lo"]), 0.25)) / 20)
def thr_law(d):
    L = LIM_LAW; dv = _pot_pos(level_law(d / 10)); v = L["thr"] * (L["rtopt"] + 100e3 + L["rbott"]) / (100e3 * dv + L["rbott"])
    t = min(max((d - L["da"]) / (L["db"] - L["da"]), 0), 1); v *= 10 ** (L["lo_db"] * (1 - t * t * (3 - 2 * t)) / 20)
    u = min(max((d - L["ha"]) / (L["hb"] - L["ha"]), 0), 1); return v * 10 ** (L["hi_db"] * u * u * (3 - 2 * u) / 20)
# the networks
def blend_ratio(s, land):
    tot = R_BLD + 2 * RE + R_BLD_TOP
    return (R_BLD + 2 * RE) / tot if land else (RE + R_BLD * s) / tot
def dop_gain(s, land):
    w, rth = (0.0, RE) if land else _thev(s, R_DOP); return 1 / (O_RIN * (1 / O_RF1 + w / (O_RF2 + rth)))
def thr_v(s):
    w, rth = _thev(1 - s, R_THR); return T_RF * (T_VP / T_RG + (T_VP - T_VL * w) / (T_RX + rth))
# the modules' shares (of the knob)
def drv_share(k): return min(max(level_law(drive_taper(_k(k)) / 10), 0.0), 1.0)
def drv_legs(k):
    """(the shelf (CW lug) to the wiper, the wiper to the CCW lug), ohms"""
    s = drv_share(k); return RE + R_DRV * (1 - s), RE + R_DRV * s
def blend_share(k):
    """(share from the CCW lug, on the land)"""
    raw = blend_law(drive_taper(_k(k)))
    tot = R_BLD + 2 * RE + R_BLD_TOP
    tmax = (R_BLD + 2 * RE) / tot
    return (1.0, True) if raw >= 1 else (min(max((tmax * raw * tot - RE) / R_BLD, 0.0), 1.0), False)
def blend_frac(k): return blend_ratio(*blend_share(k))
def dop_share(k):
    """(share from the CCW (reference) lug, on the land)"""
    t = dop_law(drive_taper(_k(k)))
    if t >= 10 ** (DOP_LAW["base"] / 20) * (1 - 1e-12): return 0.0, True
    return _invert(lambda s: dop_gain(s, False), t * 1e6 / O_RIN, False), False   # (R164) the clean branch's level
def dop(k): return dop_gain(*dop_share(k))
def thr_share(k): return _invert(thr_v, thr_law(drive_taper(_k(k))), True)
def thr(k): return thr_v(thr_share(k))
def blend_legs(k):
    """(BN1 (CCW lug) to the wiper, the wiper to DRV-B CW lug), ohms; R_BLD_TOP sits from DRV-B CW lug to BN2; on the land the wiper is joined to the CW lug (2 ohm) and the track
    (10k + both ends) runs from BN1 to the CW lug on its own: (None, None)"""
    s, land = blend_share(k); return (None, None) if land else (RE + R_BLD * s, RE + R_BLD * (1 - s))
def dop_legs(k):
    """(the reference (CCW lug) to the wiper, the wiper to the inverter's output (CW lug)), ohms; on the land (None, None): the wiper is
    joined to the CCW lug (2 ohm)"""
    s, land = dop_share(k); return (None, None) if land else (RE + R_DOP * s, RE + R_DOP * (1 - s))
def thr_legs(k):
    """(the reference (its reference lug) to the wiper, the wiper to ground), ohms"""
    s = thr_share(k); return RE + R_THR * s, RE + R_THR * (1 - s)
# PAD-V / PAD-D: the engine's AntPots::padV / padD (tables at 2.5 % of rotation). PADV_R: PAD-V's wiper-to-lug resistance (its 2 ohm
# end in it) plus the fixed PAD_RSV in series, PCHIP through the log of that sum (the module ends on its termination at Volume 10);
# PADD_R: PAD-D's, PCHIP through log ohms. R3VD = PAD_R0 || (PAD_RSV + PAD-V + PAD-D)
# (2026-12-23, the 0.5.0 merge) the constants are the ones above (R0's small part 52.3 ohm for C3's fixed 10.0k load, not antrieb's 34.8)
PADV_X = [0, 2.5, 5, 5.25, 5.5, 5.75, 6, 6.25, 6.5, 6.75, 7, 7.25, 7.5, 7.75, 8, 8.25, 8.5, 8.75, 9, 9.25, 9.5, 9.75, 10]
PADV_R = [2.20357e+06, 2.20357e+06, 2.20357e+06, 656770, 168664, 81393.5, 50725.2, 35723.5, 26951.6, 21247, 17267.8, 14350.6, 12131.1, 10393.2,
          9001.07, 7865.12, 6924, 6132.06, 5574.37, 5133.02, 4450.7, 3901.7, 3572]
PADD_X = [0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3, 3.25, 3.5, 3.75, 4, 4.25, 4.5, 4.75, 5, 5.25, 5.5, 5.75, 6, 6.25, 6.5, 6.75, 7, 7.25, 7.5, 8.75, 10]
PADD_R = [2.2e+06, 236197, 185256, 118220, 83728.3, 63195.8, 49714.8, 40230.1, 33219.5, 27842.1, 23596.5, 20166.2, 17341.3, 14978.1, 12974.3,
          11255.7, 9767, 8466.28, 7321.19, 6306.43, 5401.98, 4591.99, 3863.72, 3206.48, 2611.77, 2068.87, 1437.21, 1245.8, 583.413, 583.407, 2, 2, 2]
_PADV = knob_taper(PADV_X, [math.log(r) for r in PADV_R]); _PADD = knob_taper(PADD_X, [math.log(r) for r in PADD_R])
def pad_v(volume): return math.exp(_PADV(_k(volume)))   # PAD_RSV + PAD-V
def pad_d(k): return math.exp(_PADD(_k(k)))
def pad_leg(volume, k): return 1 / (1 / PAD_R0 + 1 / (pad_v(volume) + pad_d(k)))
def pad_db(volume, k):
    """the pad's depth (dB) the leg sets, read with R3H (10.0k) across it against the 6.8k rest (the engine's padDb)"""
    r3 = pad_leg(volume, k); rn = r3 * PAD_RH / (r3 + PAD_RH); return 20 * math.log10(rn / (100e3 + rn) * 106.8 / 6.8)
