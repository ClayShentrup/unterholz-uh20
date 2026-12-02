"""Write and run the UH-20 preamp (with the DRIVE stage when drive > 0, the CLIP stage when clip > 0) + power section as an ngspice
netlist (the smooth-cutoff J201: j201_ps.lib's J201X, the vendor card's gate junctions; level1=1 for the vendor level-1 card), LEDs, Mark III stack, J201 long-tailed pair, LM3886 as a gain block limited at fixed rails, or at the live
rails of the real supply with supply=rheo|active sag=S (the v0.3 rheostat experiments), feedback with Presence, and (ideal supply,
sag=S > 0) the v0.5 Sag: an emulated source impedance on the pair's rails (v0.3.1-v0.4.1: a transconductor on its tail, sag1=S).
Usage: rhythm.py AMP CLIP [k=v...]"""
import sys, subprocess, os, math
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import supply
def taperA(x): return 0.2 * x if x <= 0.5 else 0.1 + 1.8 * (x - 0.5)
def audioLaw(x): return (81.0 ** x - 1) / 80   # the smooth audio law (v0.5)
def levelLaw(x): return 10 ** (-2 * (1 - x)) if x >= 0.02 else 10 ** -1.96 * x / 0.02   # LAUT, SUMME, ANTRIEB (v0.5)
def masterLaw(x):   # (round 9c) the engine's masterLaw: the level law to 7.5, the slope easing to 2.5 dB per unit by 8.5
    u = 10 * x
    if u <= 7.5: return levelLaw(x)
    a = min(u - 7.5, 1.0); db = -10 + 4 * a - 1.5 * (a ** 3 - a ** 4 / 2) + (2.5 * (u - 8.5) if u > 8.5 else 0.0)
    return 10 ** (db / 20)
def bassLaw(x): return 0.1752 * x + 0.4248 * (2000.0 ** x - 1) / 1999   # the 15k pot with a taper-shaping resistor, as a fraction of the stack's 25k (v0.5 final; 0.6 (28^x - 1) / 27 from round 5)
def middleLaw(x): return (4.5 ** x - 1) / 3.5   # the stock 2.5k mid pot on an audio taper (v0.5 final; (4^x - 1) / 3 in round 10b, (9^x - 1) / 8 from round 5)
def presenceR(p10):
    """Presence gang A (v0.5): 47 ohm + 2k ((10 - q) / 5)^0.6 from 5 up, 2.047k to 10.047k below (as the engine's presenceR)"""
    q = min(max(10 * p10, 0), 10); return 47 + 2000 * ((10 - q) / 5) ** 0.6 if q >= 5 else 2047 + 8000 * (5 - q) / 5
BSH = dict(rf=15e3, rg=10e3, cb=15e-9, cc=22e-9, bmax=21.5e3, cmax=50e3, bp=1.0, cp=2.0, ref=5.1239)
def bass_shelf(bass):
    """(v0.5 final) the BASS shelf (the engine's bassShelf, placement (c)): between Q3's follower (b3) and the Presence shelf (b3b), an
    OPA2134 half about the rest: a 1/G0 divider (Rf over Rg) into its + input, gain 1 + Zf / Zg with Zf = Rf + (Rb || Cb) and
    Zg = Rg + (Rc || Cc); Rb and Rc are the dual 100k digital pot ganged to TIEFEN (both 0 at the reference Bass: flat)"""
    b = BSH; q = min(max(bass, 0.0), 10.0)
    rb = b["bmax"] * ((q - b["ref"]) / (10 - b["ref"])) ** b["bp"] if q > b["ref"] else 0.0
    rc = b["cmax"] * ((b["ref"] - q) / b["ref"]) ** b["cp"] if q < b["ref"] else 0.0
    return (f"* BASS shelf ({'boost' if rb > 0 else 'cut' if rc > 0 else 'flat'}: Rb {rb:.6g}, Rc {rc:.6g})\nRTBR b3 vtbr 1Meg\nCTBR vtbr 0 10u\nBTBR vtbs 0 V=V(vtbr)\n"
            f"RTB1 b3 bsi {b['rf']:.6g}\nRTB2 bsi vtbs {b['rg']:.6g}\nETB b3b 0 bsi bsn 1e6\nRTBF b3b nbf {b['rf']:.6g}\nRTBB nbf bsn {max(rb, 1e-3):.6g}\nCTBB nbf bsn {b['cb']:.6g}\n"
            f"RTBG bsn nbg {b['rg']:.6g}\nRTBC nbg vtbs {max(rc, 1e-3):.6g}\nCTBC nbg vtbs {b['cc']:.6g}")
def presence_shelf(pres):
    """Presence gang B (v0.5): an active treble shelf of up to +/-6 dB around 2 kHz between Q3's follower (b3) and the Master
    network (b3s), flat at 5. Boost: a non-inverting op-amp, gain 1 + Rf / (Rg + 1/sC) (Rf = Rg (A - 1), Rg C = t); cut: a passive
    shelf, R1 then R2 + C to the rest reference (R2 C = t, (R1 + R2) C = t A); t = 1 / (2 pi 2 kHz sqrt A)."""
    q = min(max(10 * pres, 0), 10); dbv = 6 * (q - 5) / 5
    if dbv == 0: return "VSH b3s b3b 0"
    A = 10 ** (abs(dbv) / 20); t = 1 / (2 * math.pi * 2000 * math.sqrt(A)); C = 10e-9
    ref = "RSR b3 vsr 1Meg\nCSR vsr 0 10u\nBSR vrs 0 V=V(vsr)"
    if dbv > 0:
        Rg = t / C; Rf = Rg * (A - 1)
        return f"* PRESENCE gang B: +{dbv:.2f} dB shelf (non-inverting op-amp about the rest)\n{ref}\nEPS b3s 0 b3b psn 1e6\nRPF b3s psn {Rf:.6g}\nRPG psn psc {Rg:.6g}\nCPG psc vrs {C:.6g}"
    R2 = t / C; R1 = t * A / C - R2
    return f"* PRESENCE gang B: {dbv:.2f} dB shelf (passive, buffered)\n{ref}\nRP1 b3b psm {R1:.6g}\nRP2 psm psc {R2:.6g}\nCPC psc vrs {C:.6g}\nEPB b3s 0 psm 0 1"
def srail(x, lo, hi, k):
    """the engine's softRail as an ngspice expression: x (a V(node)) itself up to k from a limit, then an exponential approach to it
    (an output stage saturating smoothly, as the engine's buf() (k 0.25 V) and LM3886 (k 1 V) do; a hard clamp aliased)"""
    a, b = f"({hi - k:.9g})", f"({lo + k:.9g})"
    return f"(({x}) > {a} ? ({hi:.9g})-{k:g}*exp(-(({x})-{a})/{k:g}) : (({x}) < {b} ? ({lo:.9g})+{k:g}*exp((({x})-{b})/{k:g}) : ({x})))"
def opamp(nm, inp, fb, out, gbw, sr, lo, hi, k, ideal_expr=None, kn=None):
    """an op-amp macro (round 6): an integrator x with x' = SR tanh(2 pi GBW e / SR), e = V(inp) - fb (fb: the inverting input, an
    expression in V(out)): open-loop gain 2 pi GBW / s for small errors, slew-limited at SR for large ones (a differential input stage's
    tanh); the output stage saturates smoothly at its rails as srail(); x is held within about C SR / Gaw = 20 mV of the output past
    the knee (no wind-up). kn['ideal'] = 1: the round-5 ideal stage, ideal_expr (as the engine's buf / softRail)"""
    if kn is not None and kn.get("ideal", 0) > 0.5: return f"B{nm} {out} 0 V={ideal_expr}"
    C, gaw = 1e-9, 1.0
    return (f"* {nm}: op-amp macro, GBW {gbw / 1e6:g} MHz, slew {sr / 1e6:g} V/us, rails {lo:g} / {hi:g} V (knee {k:g} V)\n"
            f"B{nm}I 0 x{nm} I={C * sr:.9g}*tanh({2 * math.pi * gbw / sr:.9g}*(V({inp})-({fb})))\n"
            f"C{nm} x{nm} 0 {C:g}\n"
            f"B{nm}W x{nm} 0 I={gaw:g}*(V(x{nm})-{srail(f'V(x{nm})', lo, hi, k)})\n"
            f"B{nm} {out} 0 V={srail(f'V(x{nm})', lo, hi, k)}")
OPA = dict(gbw=10e6, sr=20e6)      # OPA2197 (the rail-to-rail followers): 10 MHz, 20 V/us
LM3886 = dict(gbw=8e6, sr=19e6)
DIFF = dict(r1=5.6e3, r2=27.6e3)   # (round 7b) the difference amplifier: R2 = 22k + 5.6k, gain 1 + 22k / 5.6k as round 6's LM3886 stage    # LM3886: 8 MHz gain-bandwidth, 19 V/us; its own 22k / 5.6k feedback (gain 4.93)
def jm(kn):
    """the J201: (element letter, model, card). Default J201MX (j201_ps.lib: the smooth cutoff with the knee fitted to the datasheet's
    measured output curves, as the engine); smooth=1 J201X (level 1's knee); level1=1 the vendor level-1 card"""
    if kn.get("level1", 0) > 0.5: return ("J", "J201", "j201_level1.lib")
    return ("X", "J201X", "j201_ps.lib") if kn.get("smooth", 0) > 0.5 else ("X", "J201MX", "j201_ps.lib")
def power(pres, rail, kn):
    """Long-tailed pair, LM3886 and feedback with Presence, from the pair's first gate lg1. Rails: fixed at +/-rail by default
    (an ideal supply); supply=rheo or supply=active with sag=S builds the real supply (supply.py) and limits the LM3886 at its live rails."""
    t = """* long-tailed pair, compensation, coupling into the LM3886 (gain 1 + 22k/5.6k, limited at the rails)
@A pa lg1 tail @M
@B pb lg2 tail @M
RDA vp pa 22k
RDB vp pb 22k
RTL tail vn 30k
CCMP pb 0 220p
"""
    if kn.get("ac", 0) > 0.5:   # (round 6 and before) drain 2 AC-coupled into the LM3886's + input, inside the global loop
        t += "C6 pb pin 1u\nRPIN pin 0 47k\n"
    else:   # (round 7b) DC-coupled: the LM3886 as a difference amplifier on (drain 2 - ref), ref = drain 1 below 0.16 Hz; both buffered
        d = DIFF
        t += f"""* the LM3886 as a difference amplifier (round 7b, DC-coupled): gain {d['r2'] / d['r1']:.6g} on (drain 2 - ref), ref = drain 1 through 10M / 1u
*   (0.16 Hz), both buffered (OPA2197 followers on the 18 V supply); drain 2 keeps round 6's 1u / 47k as its load
C6 pb p6 1u
RPIN p6 0 47k
RRFA pa rfa 10Meg
CRFA rfa 0 1u
{opamp('BD2', 'pb', 'V(bd2)', 'bd2', OPA['gbw'], OPA['sr'], 0.02, 17.98, 0.25, 'V(pb)', kn)}
{opamp('BRF', 'rfa', 'V(brf)', 'brf', OPA['gbw'], OPA['sr'], 0.02, 17.98, 0.25, 'V(rfa)', kn)}
RDP bd2 pin {d['r1']:g}
RDG pin 0 {d['r2']:g}
RDM brf pinm {d['r1']:g}
RDF pinm out {d['r2']:g}
"""
    t = t.replace("@A", jm(kn)[0] + "A").replace("@B", jm(kn)[0] + "B").replace("@M", jm(kn)[1])
    kind = kn.get("supply", "ideal")
    if kind == "ideal":
        if kn.get("ac", 0) > 0.5:
            t += opamp('OUT', 'pin', f'V(out)*{5.6 / 27.6:.9g}', 'out', LM3886['gbw'], LM3886['sr'], -rail, rail, 1.0, srail(f'{1 + 22 / 5.6:.9g}*V(pin)', -rail, rail, 1.0), kn) + "\n"
        else:
            t += opamp('OUT', 'pin', 'V(pinm)', 'out', LM3886['gbw'], LM3886['sr'], -rail, rail, 1.0, srail(f'{DIFF["r2"] / DIFF["r1"]:.9g}*(V(bd2)-V(brf))', -rail, rail, 1.0), kn) + "\n"
        t += f"* the speaker (round 5): Re 6.4, Le 0.6m, motional 85 Hz resonance (Res 53, Lces 19.9m, Cmes 176u); VSPK senses its current\nVSPK out sp1 0\nRSPK sp1 sp2 6.4\nLSPK sp2 sp3 0.6m\nRESP sp3 0 53\nLCES sp3 0 19.9m\nCMES sp3 0 176u\n"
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
        x = min(max(kn.get("sag", 0) / 10, 0), 1)
        if kn.get("sag", 0) >= 0.05:
            S = SAG; frac = x ** S["law"]
            t += f"""* SAG (v0.5): the pair's rails given a source impedance. Speaker current (0.1 ohm sense in the speaker's return, precision
*   full-wave rectifier, 1 V/A) -> 2k / 1u (2 ms) -> Sag pot (100k, law x^{S['law']:g}: fraction {frac:.5f})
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
    else:   # the v0.3 Sag rheostat experiments on the real supply (kept for the record; here sag sets that rheostat, no transconductor)
        t += supply.MODELS + supply.supply(kind, kn.get("sag", 0), kn.get("soft", 0) > 0) + supply.lm3886(1 + 22 / 5.6)
    return t + f"""* feedback: 100k to the pair's second gate, 4.7k down; Presence: 0.1u + 5k pot
{"RNF out nfb 100k" + chr(10) + "RDEEP nfb lg2 68k" + chr(10) + "CDEEP nfb lg2 10n" + chr(10) + "* TIEF (shift=1): the depth network, 68k || 10n in series with the feedback's 100k" if kn.get("shift", 0) > 0.5 else "RNF out lg2 100k"}
{"RFB lg2 0 4.7k" if kn.get("fbdc", 1) < 0.5 else "RFB lg2 fbc 4.7k" + chr(10) + "CFB fbc fbt 1.5u" + chr(10) + ("CFBT fbt 0 1.5u" + chr(10) + "RFBT fbt 0 1G" + chr(10) + "* (round 7c) TIEF's second contact (open): 1.5u in series with the DC block, so its deeper lows shelve off below the guitar's range" if kn.get("shift", 0) > 0.5 else "RFBT fbt 0 1") + chr(10) + "* (round 7c) the DC block in the feedback's ground leg: unity gain at DC, a closed-loop subsonic at 22.6 Hz"}
CPR lg2 pn 0.1u
RPR pn 0 {presenceR(pres):.9g}
"""
# DRIVE stage parts (v0.3.1): kn may override them (dcc, drtop, drbot, drstop, drs, dcs, dcd) to try alternatives
DRIVE = dict(dcc=3.3e-9, drtop=165e3, drbot=82e3, drstop=47e3, drs=6.2e3, dcs=0.0, dcd=1e-9, dvb=0.7, dsh=270e3)   # (round 9) degenerated (no bypass), 165k / 82k, 3.3n
# (round 9) the Drive limiter (the engine's LimParts): a J201 VCR shunt in Ra / Rb, the half-drain feedback 1M / 1M, makeup x G, peak
# detector (round 9b: the rectifier averaged by Ratt into Ca, 20 ms), control Vc = K (env - Vth) - Voff in [VcMin, 0]
LIM = dict(cin=3.3e-9, lsh=330e3, ra=390e3, rb=10e3, g=81.6, rg=1e6, ratt=50e3, rrel=100e3, ca=1e-6, rsm=100.0, csm=1e-6, k=0.7, voff=1.6, thr=1.35, vcmin=-2.5, vcmax=0.0, rgain=1e3, cgain=47e-6, rbott=330e3, lo_db=8.0)
# (round 9) the crunch's bass trim at Q2's coupling (the engine's BT_*): 15n || (205n + r from LAUT's gang)
# (round 9) the Drive branch in the blend summer: +2 dB (an op-amp summer), and the MCU's digital pot from ANTRIEB easing in -5 dB over 6..10
DOP = dict(base=1.25, k=0.5, lo=6.0)   # (round 10b) +1.25 dB, less half the Drive pot's own gain into the stage above Drive 6 (a gang)
# (v0.5 final, every pot <= 100k) r is two 100k digital pots on one code (MCP41HV51, rheostat, 75 ohm wiper), each 1/10 of r: one in the
# trim scaled 1/10 behind the wiper's follower, one times 10 in the wiper's replica load (see the netlist); rmin = 10 x the wiper
BT = dict(ca=15e-9, cb=205e-9, rmin=750.0, rmax=1e6)
OPA2134 = dict(gbw=8e6, sr=20e6)   # OPA2134 on +/-15 V: 8 MHz, 20 V/us, output within about 1.5 V of its rails
def bass_trim_r(volume, drive=0.0):
    """the crunch trim's digital pot: cubic over Volume 5..8; (round 10b) fading out with ANTRIEB over 0..8.5 evenly in dB at 100 Hz (the MCU solves the pot for that loss)"""
    import cmath
    t = min(max((volume - 5) / 3, 0.0), 1.0); d = min(max(drive / 8.5, 0.0), 1.0); rv = BT["rmin"] + BT["rmax"] * t * t * t
    if d <= 0: return rv
    w = 2 * math.pi * 100.0
    def h(r):
        za = complex(0, -1 / (w * BT["ca"])); zb = complex(r, -1 / (w * BT["cb"])); z = za * zb / (za + zb); return abs(100e3 / (100e3 + z))
    loss = lambda r: 20 * math.log10(h(r) / h(BT["rmin"]))
    target = loss(rv) * (1 - d); lo, hi = math.log(BT["rmin"]), math.log(rv)
    for _ in range(40):
        m = 0.5 * (lo + hi)
        if loss(math.exp(m)) < target: hi = m
        else: lo = m
    return math.exp(0.5 * (lo + hi))
# SAG parts (v0.5), as SagParts in the engine
SAG = dict(law=0.75, reff=50.0, ra=33e3, rr=100e3, c=1e-6, kl=0.5, kp=22e3 / (2 * 30e3), dmax=17.0)
# CLIP parts (v0.5, the character Clip), as ClipParts and clipGain in the engine: the MCU's law from its ONSET table
# (source/dsp/UH20Onset.inc), the two PGA2311 channels as gain blocks (the plug-in, like this netlist, moves the gain continuously)
CLIP = dict(rs=4.7e3, vsat=13.5, vk=1.45, g0=0.2, gmax=101, cpow=0.35, k_lo=3.9, k_hi=1.0, km_lo=3.0, km_hi=9.5, onset_clean=1.05, onset_hot=0.55, hot_pow=1.0, mkb=0.09, mkh=0.0, mk_on=0.5, gmin=0.035, ease=0.5)   # mkh 0 as the engine since 6bac2b7 (alias_music)
def onset_table():
    import re
    src = open(os.path.join(H, "../../source/dsp/UH20Onset.inc")).read()
    nums = [float(x) for x in re.findall(r"[-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?", src[src.index("= {"):])]
    return [[[nums[(d * 11 + v) * 11 + m] for m in range(11)] for v in range(11)] for d in range(11)]
def onset_at(drive, volume, master):
    t = onset_table(); x = [min(max(q, 0), 10) for q in (drive, volume, master)]; i = [min(int(q), 9) for q in x]; f = [q - k for q, k in zip(x, i)]; l = 0
    for c in range(8):
        a, b, d = c & 1, (c >> 1) & 1, (c >> 2) & 1
        w = (f[0] if a else 1 - f[0]) * (f[1] if b else 1 - f[1]) * (f[2] if d else 1 - f[2])
        if w > 0: l += w * math.log(max(t[i[0] + a][i[1] + b][i[2] + d], 1e-3))
    return math.exp(l)
def kappa_at(master):
    c = CLIP; t = min(max((min(max(master, 0), 10) - c["km_lo"]) / (c["km_hi"] - c["km_lo"]), 0), 1)
    return math.exp(math.log(c["k_lo"]) + (math.log(c["k_hi"]) - math.log(c["k_lo"])) * t)
def clip_gain(clip, drive, volume, master):
    c = CLIP; on = onset_at(drive, volume, master); x = min(max(clip / 10, 0), 1) ** c["cpow"]
    g10 = c["vk"] / (kappa_at(master) * max(1.0, on / c["onset_clean"]) * max(1.0, c["onset_hot"] / on) ** c["hot_pow"] * on)
    g = min(max(c["g0"] ** (1 - x) * max(g10, c["g0"]) ** x, c["g0"]), c["gmax"])
    t = min(max(clip / c["ease"], 0.0), 1.0); w = t * t * (3 - 2 * t)   # (round 9) eased up from gmin over the first 0.5
    return math.exp(math.log(c["gmin"]) + (math.log(g) - math.log(c["gmin"])) * w)
# (round 10, the calibrated Clip) the hold and the post-distortion makeup, as the engine's clipTrimDb / clipPostDb
CLIPCAL = dict(tr_a=-5.23, tr_b=-5.04, tr_m=0.393, tr_h=0.452, tr_g=-0.15, tr_pow=1.0, xb_a=-5.64, xb_b=-4.614, xb_m=1.116, xb_d=4.552, xb_p=2.0, pb_k=1.0, pb_0=0.1224, pb_b=0.0926, pb_m=-0.1217, pb_d=1.0309, cbias=-0.8, cb_lo=2.5, cb_p=1.0, cb_m=-0.08, cb_on0=0.95, cb_on1=1.1, cb_ld0=2.0, cb_ld1=7.0, px_a=4.057, px_b=6.712, px_m=-0.687, px_d=-0.752, px_pow=1.312, px_q1=-0.323, px_h=-0.625, px_g=-0.11)
def clip_trim_db(clip, drive, volume, master):
    if clip < 0.05: return 0.0
    c = CLIPCAL; on = max(onset_at(drive, volume, master), 1e-3); t = min(max(clip / 10, 0.0), 1.0)
    return base_hold_law(drive, volume, master) * t ** c["tr_pow"] + bias_hold_db(clip, drive, volume, master)
def base_hold_law(drive, volume, master):   # the base hold at Clip 10 (engine baseHoldLaw): TR_H above SUMME 7.84, TR_G past a drive G of 5 dB
    c = CLIPCAL; on = max(onset_at(drive, volume, master), 1e-3)
    return (min(0.0, c["tr_a"] + c["tr_b"] * math.log(on) + c["tr_m"] * (min(max(master, 3), 10) - 7.84) + c["tr_h"] * max(0.0, min(max(master, 0), 10) - 7.84))
            + c["tr_g"] * hot_excess_db(drive, volume, master))
def hot_excess_db(drive, volume, master):   # how far the drive G at Clip 10 is past 5 dB (the hottest settings)
    return max(0.0, 20 * math.log10(clip_gain(10, drive, volume, master)) - 5.0)
def bias_hold_db(clip, drive, volume, master):   # the bias's own hold, in step with the bias's share squared
    c = CLIPCAL
    if clip < 0.05 or c["cbias"] == 0: return 0.0
    on = max(onset_at(drive, volume, master), 1e-3)
    xb = min(0.0, c["xb_a"] + c["xb_b"] * math.log(on) + c["xb_m"] * (min(max(master, 3), 9.5) - 7.84) + c["xb_d"] * min(max(drive, 0), 10) / 10)
    return xb * bias_fade(drive, volume, master) * bias_frac(clip) ** c["xb_p"]
def base_led_drive_db(drive, volume, master):   # how hard the LEDs are driven at Clip 10 by the base hold alone
    return 20 * math.log10(clip_gain(10, drive, volume, master)) + base_hold_law(drive, volume, master)
def bias_fade(drive, volume, master):   # the bias fades out where the stages after the LEDs barely squash (clean onsets), and where the LEDs are driven hard (touch)
    c = CLIPCAL; x = min(max((onset_at(drive, volume, master) - c["cb_on0"]) / (c["cb_on1"] - c["cb_on0"]), 0.0), 1.0)
    y = min(max((base_led_drive_db(drive, volume, master) - c["cb_ld0"]) / (c["cb_ld1"] - c["cb_ld0"]), 0.0), 1.0)
    return (1 - x * x * (3 - 2 * x)) * (1 - y * y * (3 - 2 * y))
def bias_volts(drive, volume, master):   # the bias at Clip 10, set from SUMME by the controller (CLIPCAL cbias at SUMME 7.84)
    c = CLIPCAL; return c["cbias"] * min(max(1 + c["cb_m"] * (min(max(master, 3), 9.5) - 7.84), 0.5), 1.5) * bias_fade(drive, volume, master)
def bias_frac(clip):   # the share of the LEDs' bias (the drive op-amp's reference) at this Clip position
    c = CLIPCAL; return min(max((clip - c["cb_lo"]) / (10 - c["cb_lo"]), 0.0), 1.0) ** c["cb_p"]
def clip_post_db(clip, drive, volume, master):
    if clip < 0.05: return 0.0
    c = CLIPCAL; on = max(onset_at(drive, volume, master), 1e-3); t = min(max(clip / 10, 0.0), 1.0)
    qp = min(max(c["px_pow"] + c["px_q1"] * math.log(on), 0.3), 4.0)
    return (max(0.0, c["px_a"] + c["px_b"] * math.log(on) + c["px_m"] * (min(max(master, 3), 10) - 7.84) + c["px_h"] * max(0.0, min(max(master, 0), 10) - 7.84) + c["px_d"] * min(max(drive, 0), 10) / 10) * t ** qp
            + c["px_g"] * hot_excess_db(drive, volume, master) * t ** CLIP["cpow"]
            - c["pb_k"] * bias_hold_db(clip, drive, volume, master)
            + (0.0 if c["cbias"] == 0 else (c["pb_0"] + c["pb_b"] * math.log(on) + c["pb_m"] * (min(max(master, 3), 9.5) - 7.84) + c["pb_d"] * min(max(drive, 0), 10) / 10) * bias_fade(drive, volume, master) * bias_frac(clip) ** c["xb_p"]))
def clip_stage(jub, kn):
    """CLIP at Q1's follower (node b1 -> b1c): 2.2u into the drive (PGA2311 channel 1 with its x1/4 and x4: a gain block G), Rs, the
    LEDs (two in series +, one -), buffer, channel 2 at 1/G, a buffer referenced to the follower's resting voltage"""
    c = CLIP; G0_ = clip_gain(jub, kn.get("drive", 0), kn["volume"], kn["master"]); G = G0_ * 10 ** (clip_trim_db(jub, kn.get("drive", 0), kn["volume"], kn["master"]) / 20)   # (round 10) the held drive
    VB = bias_volts(kn.get("drive", 0), kn["volume"], kn["master"]) * bias_frac(jub)   # (v0.5 final) the LEDs' bias: the drive op-amp's and the return buffer's reference (a DAC set with the Clip pot)
    return f"""* CLIP (v0.5, character): b1 -> 10u -> drive G = {G:.6f} (op-amp output, saturating smoothly within 0.5 V of +/-{c['vsat']:g} V, as the engine's softRail) -> Rs {c['rs']:.3g} -> LEDs
*   (two red in series on the positive swing, one on the negative), both op-amps referenced to the bias VB = {VB:.6g} V -> buffer -> 1/G -> buffer at the follower's rest -> b1c
CCIN b1 cip 2.2u
RCIB cip 0 100k
* (v0.5 final) the LEDs' bias: an MCP4822 DAC channel (0-4.095 V, 1 mV steps, its 2.048 V reference x2) set by the controller, into an
*   OPA2134 inverting level shifter (10k / 10k, + input at 1.024 V from the reference through 10k / 10k): vbias = 2.048 - V(dac),
*   buffered; vbias is the drive op-amp's and the return buffer's reference
VDAC dac 0 DC {2.048 - VB:.6f}
VREF2 r2048 0 DC 2.048
RBD1 r2048 r1024 10k
RBD2 r1024 0 10k
RBI dac bn 10k
RBF bn vbias 10k
EBS vbias 0 r1024 bn 1e6
* (clicks) the references take vbias through 10k / 1u (10 ms), so a knob move that shifts the bias glides
RBRC vbias vbf 10k
CBRC vbf 0 1u
BCL co 0 V=({G:.9g}*V(cip)+V(vbf) > {c['vsat'] - 0.5:g}) ? {c['vsat']:g} - 0.5*exp(-({G:.9g}*V(cip)+V(vbf) - {c['vsat'] - 0.5:g})/0.5) : (({G:.9g}*V(cip)+V(vbf) < -{c['vsat'] - 0.5:g}) ? -{c['vsat']:g} + 0.5*exp(({G:.9g}*V(cip)+V(vbf) + {c['vsat'] - 0.5:g})/0.5) : {G:.9g}*V(cip)+V(vbf))
RCS co cl {c['rs']:.6g}
DC1 cl cl2 LED
DC2 cl2 0 LED
DC3 0 cl LED
BREF b1c 0 V=(V(cl)-V(vbf))*{(max(G, c["g0"]) / c["g0"]) ** (c["mkb"] + c["mkh"] * max(0.0, math.log(c["mk_on"] / max(onset_at(kn.get("drive", 0), kn["volume"], kn["master"]), 1e-3)))) / G0_:.9g}+V(vref)
* (round 9) the return's reference: the follower through 100k / 2.2u, buffered: the input coupling's exact complement, so Clip switches in seamlessly
RREF b1 vrf 100k
CREF vrf 0 2.2u
BVR vref 0 V=V(vrf)"""
PAD_LEAD, PAD_EASE = 0.0, 0.5   # (round 9) the lead's level is set at the Drive branch (DOP) instead
PAD_STACK, PAD_DF = 1.8, 6.0
def pad_ease(x): return 0.0 if x <= 0 else (x * x / (2 * PAD_EASE) if x < PAD_EASE else x - PAD_EASE / 2)
def pad_r(volume, drive):
    """the Q2 -> Q3 pad's bottom leg, 1k + a 100k digital pot the MCU sets from the Volume and Drive pots' second gangs, as the engine's
    padR: 6.8k at rest (Drive <= 5); (round 9) ANTRIEB takes it PAD_LEAD dB below its rest, easing in from 5 to 8 (smoothstep); stacked,
    Volume above 5 takes it below its rest by PAD_STACK dB per unit (fading in with Drive over 0..PAD_DF)"""
    f = min(max(drive / PAD_DF, 0.0), 1.0); t = min(max((drive - 5) / 3, 0.0), 1.0)
    db = PAD_LEAD * t * t * (3 - 2 * t) - PAD_STACK * f * pad_ease(volume - 5)
    if db == 0: return 6800.0
    r = 6.8 / 106.8 * 10 ** (db / 20); return min(max(100e3 * r / (1 - r), 1e3), 101e3)
def drive_stage(dv, kn):
    d = {k: kn.get(k, v) for k, v in DRIVE.items()}; J, JM, LIB = jm(kn)
    u = min(max(kn.get("drive", 0) / 10 / 0.5, 0), 1); dw = (2.5 ** u - 1) / 1.5   # the blend gang over the first half, in even dB steps (round 10b: (2.5^u - 1) / 1.5)
    L = {k: kn.get("lim_" + k, v) for k, v in LIM.items()}
    gdb = lambda dd: 20 * math.log10(100e3 * min(max(10 ** (-2 * (1 - dd / 10)) if dd / 10 >= 0.02 else 10 ** -1.96 * (dd / 10) / 0.02, 0.0005), 0.9995) + d["drbot"])
    dop = 10 ** ((DOP["base"] - DOP["k"] * max(0.0, gdb(kn.get("drive", 0)) - gdb(DOP["lo"]))) / 20)
    vb = d["dvb"]   # (round 10) the gate return's bias
    vth = L["thr"] * (d["drtop"] + 100e3 + L["rbott"]) / (100e3 * dv + L["rbott"])
    tl = min(max((kn.get("drive", 0) + 3.0) / 11.0, 0.0), 1.0); vth *= 10 ** (L["lo_db"] * (1 - tl * tl * (3 - 2 * tl)) / 20)   # (round 9c) the MCU's raise at low Drive (smoothstep -3..8)
    th = min(max((kn.get("drive", 0) - 7.5) / 2.5, 0.0), 1.0); vth *= 10 ** (-1.5 * th * th * (3 - 2 * th) / 20)   # (round 10b) the hold eased 1.5 dB over Drive 7.5..10
    return f"""* DRIVE: Q1 follower -> 1k -> {d['dcc']:.3g} -> {d['drtop']:.3g} -> 100k log pot ({d['drbot']:.3g} below) -> {d['drstop']:.3g} gate stopper
*   -> cascaded J201 (68k || {d['dcd']:.3g}, {d['drs']:.3g} || {d['dcs']:.3g}) -> its follower
* the limiter's reference: the 18 V supply's mid-rail (a divider and a buffer)
VLREF lref 0 DC 9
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
RLMF lm lmf {(L['g'] - 1) * L['rgain']:.6g}
RLMG lmf lmc {L['rgain']:.6g}
CLMG lmc lref {L['cgain']:.6g}
{opamp('BLMK', 'lv', "V(lmf)", 'lm', OPA['gbw'], OPA['sr'], 0.02, 17.98, 0.25, None, None)}
* precision full-wave rectifier into an averaging RC (round 9b: no peak diode, so a pick cannot charge it past the sustain and duck the note),
*   buffered, then the control amp held within [VcMin, 0] by diodes;
*   the threshold amp's input resistor is the Drive pot's third gang: Vth = {L['thr']:g} x ({d['drtop']:.3g} + 100k + {L['rbott']:.3g}) / (100k dv + {L['rbott']:.3g}) = {vth:.6g} V
BREC lrc 0 V=abs(V(lm)-V(lref))
RLAV lrc lenv {L['ratt']:.6g}
CLA lenv 0 {L['ca']:.6g}
BLSB lsm 0 V=V(lenv)
* (v0.5 final) the threshold amp's output reaches the control amp through 10k / 1u (10 ms), so a fast Drive move cannot swing the VCR's gain
VTHA lthsrc 0 DC {vth:.9g}
RTHA lthsrc lthr 10k
CTHA lthr 0 1u
BLVC lvc 0 V=V(lref)+min(max({L['k']:.9g}*(V(lsm)-V(lthr))-{L['voff']:.9g},{L['vcmin']:.9g}),{L['vcmax']:.9g})
* (round 9) the makeup amp drives the Drive pot; the unity inverter follows the Drive stage (in the blend below)
RDS lm dn0 1k
* (round 10) the trim is a shelf: 1 uF DC block, then {d['dcc']:.3g} with {d['dsh']:.3g} across it
CDB dn0 dcb 1u
CDR dcb dtop {d['dcc']:.6g}
RDSH dcb dtop {d['dsh']:.6g}
RTOP dtop dp {d['drtop']:.6g}
RP1 dp dw {100e3*(1-dv):.6g}
RP2 dw dbot {100e3*dv:.6g}
RBOT dbot dvb {d['drbot']:.6g}
* (round 10) the pot's bottom returns to +{vb:.4g} V (the MCU's digital-pot divider from the 18 V supply; its Thevenin is part of RBOT): the stage idles nearer mid-supply
VDVB dvb 0 DC {vb:.6g}
RSTOP dw dg {d['drstop']:.6g}
{J}D dq dg sd {JM}
RDQ dd dq 68k
CDQ dd dq {d['dcd']:.6g}
RSQ sd 0 {d['drs']:.6g}
{f"CSQ sd 0 {d['dcs']:.6g}" if d['dcs'] > 0 else "* (round 9) no source bypass: the stage degenerated"}
{opamp('BUFD', 'dq', 'V(bd)', 'bd', OPA['gbw'], OPA['sr'], 0.02, 17.98, 0.25, srail('V(dq)', 0.02, 17.98, 0.25), kn)}
* the Drive pot's second gang (v0.5 round 4): a pan from the clean follower (b1c) to the Drive stage (fed inverted, so at the
*   clean path's polarity); the pan is {dw:.6f} of the way to the Drive stage
RRF1 b1c rf1 1Meg
CRF1 rf1 0 10u
RRFD bd rfd 1Meg
CRFD rfd 0 10u
BBLD bdx 0 V=V(rf1)+{1 - dw:.9g}*(V(b1c)-V(rf1))-{dw * dop:.9g}*(V(bd)-V(rfd))
RTH1 bdx d1b 6.8k"""
def jack(kn):
    """(round 10) the REC / AMP jacks: the speaker through the 19.1k / 1k divider (1/20), its lower leg carrying Clip's makeup
    (clip_post_db: unity at Clip 0); both jacks read it (REC through the cab simulator after it, AMP direct)"""
    jb = kn.get("jubilee", 0); db = clip_post_db(jb, kn.get("drive", 0), kn["volume"], kn["master"]) if jb >= 0.05 else 0.0
    return f"\n* the jacks' divider with Clip's makeup ({db:+.2f} dB)\nBJACK jack 0 V=V(out)*{10 ** (db / 20) / 20:.9g}"
def drive_taper(x):
    """(v0.5 final) ANTRIEB's pot law, as the engine's driveTaper: the knob x (0..10) to the circuit's position d"""
    x = min(max(x, 0.0), 10.0); A, C = 0.45, 0.45; B = (10 - 10 * A) / math.expm1(10 * C); return A * x + B * math.expm1(C * x)
def netlist(amp, kn, out):
    kn = dict(kn, drive=drive_taper(kn.get("drive", 0)))   # every law below is in the circuit's position d
    J, JM, LIB = jm(kn)
    t = min(max((6.0 ** (kn["treble"] / 10) - 1) / 5, 0.0004), 0.9996); b = max(bassLaw(kn["bass"] / 10), 0.0004); m = max(middleLaw(kn["middle"] / 10), 0.004)
    vv = min(max(masterLaw(kn["volume"] / 10), 0.0005), 0.9995); ma = min(max(masterLaw(kn["master"] / 10), 0.0005), 0.9995)
    jub = kn["jubilee"]; con = True   # (v0.5 final) the Clip stage is never bypassed: at Clip 0 it runs at the PGA2311's minimum, unity overall
    dr = kn.get("drive", 0); don = dr >= drive_taper(0.05); dv = min(max(levelLaw(dr / 10), 0.0005), 0.9995)
    pres = min(max(kn["presence"] / 10, 0), 1); rail = 31.1 - 0.9 - 0.05 * 0.3 * 3 - 3.0
    VT = 0.025852; isled = 0.01 / math.exp(1.8 / (2 * VT))
    return f"""* UH-20 RHYTHM + power section (generated by rhythm.py)
.include {H}/{LIB}
.model LED D(IS={isled:.6e} N=2)
VDD dd 0 DC 18
{"VP vp 0 DC 15" + chr(10) + "VN vn 0 DC -15" if kn.get("sag", 0) < 0.05 else f"BVP vp 0 V=15-{SAG['kp'] * SAG['kl']:.9g}*V(dsg)" + chr(10) + f"BVN vn 0 V=-15+{SAG['kl']:g}*V(dsg)"}
{"VIN in 0 SIN(0 " + str(amp) + " " + str(kn.get("freq", 220)) + ")" if kn.get("burst", 1) == 1 else f"BIN in 0 V={amp}*sin(2*pi*{kn.get('freq', 220)}*time)*(1+{kn['burst'] - 1}*(time<0.1))"}
* Q1: 1k stopper, 1M leak; source 3.3k then 1.5k || 0.68u
RIN in g1 1k
RLK g1 0 1Meg
{J}1 d1 g1 s1 {JM}
RD1 dd d1 68k
RS1 s1 m1 3.3k
RS1B m1 0 1.5k
CS1 m1 0 {"22.68u" if kn.get("shift", 0) > 0.5 else "0.68u"}
* drain -> rail-to-rail follower -> 6.8k (68k/10) -> 470 -> A -> Mark III stack (every R /10, every C x10)
{opamp('BUF1', 'd1', 'V(b1)', 'b1', OPA['gbw'], OPA['sr'], 0.02, 17.98, 0.25, srail('V(d1)', 0.02, 17.98, 0.25), kn)}
{clip_stage(jub, kn) if con else "VB1C b1c b1 0"}
{drive_stage(dv, kn) if don else "RTH1 b1c d1b 6.8k"}
R47 d1b a 470
CT a tt 2.5n
RT1 tt w {25e3*(1-t):.6g}
RT2 w tb {25e3*t:.6g}
RSL a x 10k
CB x tb 1u
RB tb mt {25e3*b:.6g}
CM x mt 0.47u
RM mt 0 {2.5e3*m:.6g}
RV1 w vw {100e3*(1-vv):.6g}
RV2 vw 0 {100e3*vv:.6g}
{"* HELL (bright): 390p + 33k from the Volume pot's top to its wiper" + chr(10) + "CBR w nbr 390p" + chr(10) + "RBR nbr vw 33k" if kn.get("bright", 0) > 0.5 else ""}
* (round 9) the bass trim: 15n || (205n + r, set from LAUT's gang) into 100k. (v0.5 final, every pot <= 100k: r reaches 1M) an OPA2134
*   follower at the Volume wiper drives the trim scaled 1/10 (150n || (2.05u + r/10) into 10k); the wiper keeps the original's load with
*   a replica, 100k then 15n || (205n + r) to ground, its r a second 100k pot on the same code times 10 (the other OPA2134 half follows
*   the node into a 100 / 900 ohm divider, 0.1%, and the pot runs from the 0.9 tap back to the node: 10 x (r/10 + 90 ohms))
RRP vw nry 100k
CRA nry 0 {BT['ca']:.6g}
CRB nry nrb {BT['cb']:.6g}
{opamp('BUFR', 'nrb', 'V(orb)', 'orb', OPA2134['gbw'], OPA2134['sr'], -13.5, 13.5, 0.5, 'V(nrb)', kn)}
RMT orb ntp 100
RMB ntp 0 900
RPA ntp nrb {bass_trim_r(kn['volume'], kn.get('drive', 0)) / 10:.6g}
{opamp('BUFT', 'vw', 'V(vwb)', 'vwb', OPA2134['gbw'], OPA2134['sr'], -13.5, 13.5, 0.5, 'V(vw)', kn)}
C2A vwb g2 {10 * BT['ca']:.6g}
C2B vwb nbt {10 * BT['cb']:.6g}
RBT nbt g2 {bass_trim_r(kn['volume'], kn.get('drive', 0)) / 10:.6g}
RG2 g2 0 10k
* Q2: 47k / 2.2k || 22u -> 22n -> 100k / 6.8k
{J}2 d2 g2 s2 {JM}
RD2 dd d2 47k
RS2 s2 0 2.2k
CS2 s2 0 22u
C3 d2 a3 22n
R3 a3 g3 100k
R3B g3 0 {pad_r(kn.get('volume', 5), kn.get('drive', 0)):.6g}
* Q3: 47k / 2.2k || 22u -> 100n -> 47k -> Master 1M log -> 0.1u -> LTP gate (1M)
{J}3 d3 g3 s3 {JM}
RD3 dd d3 47k
RS3 s3 0 2.2k
CS3 s3 0 22u
{opamp('BUF3', 'd3', 'V(b3)', 'b3', OPA['gbw'], OPA['sr'], 0.02, 17.98, 0.25, srail('V(d3)', 0.02, 17.98, 0.25), kn)}
* (round 10) Clip's makeup is in the REC / AMP jacks' dividers (jack(), clip_post_db), after the speaker
{bass_shelf(kn["bass"])}
{presence_shelf(pres)}
RTH3 b3s d3b 4.7k
C4 d3b a4 1u
R4 a4 mw 4.7k
RM1 mw mv {100e3*(1-ma):.6g}
RM2 mv 0 {100e3*ma:.6g}
C5 mv lg1 1u
RL1 lg1 0 100k
{power(pres, rail, kn)}{jack(kn)}
.tran 2.6u 0.5 {kn.get("tstart", 0.3)} 2.6u
.control
run
wrdata {out} v({'dq' if don else 'd1'}) v(d3) v(pb) v(out) v(jack)
.endc
.end
"""
if __name__ == "__main__":
    amp = float(sys.argv[1]); kn = dict(volume=5, treble=3, middle=7, bass=5, presence=5, jubilee=float(sys.argv[2]), master=6.5, drive=0)
    for a in sys.argv[3:]: k, v = a.split("="); kn[k] = v if k == "supply" else float(v)
    out = os.path.abspath(f"rhythm_{amp}_{kn['jubilee']}_d{kn['drive']}_b{kn.get('burst', 1)}_s{kn.get('sag', 0)}.txt"); cir = out[:-4] + ".cir"; open(cir, "w").write(netlist(amp, kn, out))
    subprocess.run(["ngspice", "-b", cir], capture_output=True); print(out)
