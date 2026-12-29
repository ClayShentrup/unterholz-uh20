"""blocks.py: v0.5's last behavioural blocks in real, orderable parts (2026-12-03). rhythm.py's discrete=1 swaps these subcircuits in
for the macros; hardware/verify/blocks_check.py checks each against its macro in ngspice; hardware/spice/bom_parts.py lists the parts.

  blend()         BBLD  the Drive blend: the clean and Drive references as C-R high-passes about the blend's +2.1 V rest, the Drive
                        branch's inverter with DRV-O in its feedback, DRV-B (the pan) and its wiper buffer (2026-12-16: modules)
  threshold_amp() VTHA  the limiter's threshold amp: DRV-T (a 10k module across the reference and ground) into its summing node;
                        its output rides on Vp (10.91 V)
  control_amp()   BLVC  the limiter's control amp: a 0.1% difference amplifier (0.7, its offset from the gate's rest trim),
                        precision clamps (two op-amp ideal diodes) at the reference and (Voff + 0.9) below it, set by the same trim
  sag_sense()     BSNS  Sag's sense: 0.1 ohm in the speaker's return, a precision full-wave rectifier at gain 10 (1 V/A)
  sag_tanh()      BTG   Sag's soft limiter: a matched NPN long-tailed pair (SSM2212), its tail current set by DURCHHANG (the
                        frac), a transimpedance stage on both collectors; its output rides on Vr (6.0 V)
  sag_reservoir() BAS, RRS, CRS, BVP, BVN  the op-amp ideal diode, the reservoir (returned to Vr), its buffer and the two regulators'
                        injections (difference amplifiers driving their set resistors' foot)

Models: op-amps are rhythm.opamp() macros of the OPA2197 (10 MHz, 20 V/us) at their supplies' rails; the diodes and BJTs are vendor
cards (MODELS below). The regulators are ideal LM317 / LM337 (their reference between output and adjust, no adjust current; the
reference set to 1.2496 V so the rails rest at 15.000 V, the macro's, where the parts' 1.25 V +/- 1% gives +/-0.15 V): the injection
is what is modelled, and the rails move by exactly the voltage at their set resistors' foot.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import math
import pots   # (2026-12-13) DURCHHANG's module: its end resistance

# vendor SPICE cards
MODELS = """* 1N4148: NXP (Philips) 1N4148 SPICE model, as NXP published it for the 1N4148 / 1N914 family
.model D1N4148 D(IS=4.352n N=1.906 BV=110 IBV=0.0001 RS=0.6458 CJO=0.7048p VJ=0.869 M=0.03 FC=0.5 TT=3.48n)
* 2N3904: onsemi (Fairchild) 2N3904 model
.model Q2N3904 NPN(Is=6.734f Xti=3 Eg=1.11 Vaf=74.03 Bf=416.4 Ne=1.259 Ise=6.734f Ikf=66.78m Xtb=1.5 Br=.7371 Nc=2 Isc=0 Ikr=0
+ Rc=1 Cjc=3.638p Mjc=.3085 Vjc=.75 Fc=.5 Cje=4.493p Mje=.2593 Vje=.75 Tr=239.5n Tf=301.2p Itf=.4 Vtf=4 Xtf=2 Rb=10)
* SSM2212 (ADI, matched NPN pair): the 2N3904 card's junction (an ideal exponential, N = 1) with the SSM2212 data sheet's current gain
*   (hFE 605 typical at 1 mA, held over the pair's 2-100 uA: no recombination term, Ise = 0; the 2N3904's Ise would put its gain near
*   50 there) and base spreading resistance (rbb' 28 ohm typical); VOS 200 uV max (SOIC) is a tolerance, not modelled
.model QSSM2212 NPN(Is=6.734f Xti=3 Eg=1.11 Vaf=74.03 Bf=605 Ne=1.259 Ise=0 Ikf=66.78m Xtb=1.5 Br=.7371 Nc=2 Isc=0 Ikr=0
+ Rc=1 Cjc=3.638p Mjc=.3085 Vjc=.75 Fc=.5 Cje=4.493p Mje=.2593 Vje=.75 Tr=239.5n Tf=301.2p Itf=.4 Vtf=4 Xtf=2 Rb=28)
"""
OPA = dict(gbw=10e6, sr=20e6, part="OPA2197")   # OPA2197
R18 = (0.02, 17.98)    # on the 18 V preamp supply
# (2026-12-16, the headroom rail; its rule restated 2026-12-16 with the CO / BN ruling) the op-amps that pass a JFET drain's full swing
# to ground by DC (BUF1, BUF3, BUFD) run from the headroom rail to VRN (below); AC-coupled stages that swing about their own rest (Clip's
# output stage CO and the Drive blend BN1-3, about the +2.1 V rest below) do not: they are on +18 / -15 V. VHR, an
# LM317AT (the A grade: VREF 1.225-1.270 V over temperature, TI SNVSAC2A) from the + reservoir, 249 / 4.02k: 21.5 V. (2026-12-16, the
# lead's ruling) the 18 V's LM317AT is on the + reservoir too, beside VHR, not behind it (the cascade had no dropout budget: VHR 24 V
# needed 28.9 V in, above the full-power trough at low mains). At worst tolerance (1 % resistors, IADJ 0..100 uA): VHR 20.61..22.60 V,
# the 18 V 17.24..18.88 V; VHR's minimum less the OPA2197's swing (0.3 V at its load, hot) clears the 18 V's maximum by 1.43 V; VHR's
# input (22.60 + 3 V, the sheet's regulation condition) sits 3.15 V under the + reservoir's full-power trough at 108 V (AN-2225: 28.75 V)
VHR = 21.5
# (2026-12-23, R102) the followers' negative pin on a small negative return, VRN: an LM4040C25 (2.5 V) from ground down, fed 1.0k from
# -15 V. A drain at the bottom of its swing (0.68 V at Q3 on the hot chord) sat 0.13 V over the OPA2197's guaranteed swing to ground
# (0.3 V, hot, over a 0.25 V knee); with the pin at -2.5 V the least margin is 2.6 V. The supply between the pins is at most 22.60 + 2.53 =
# 25.1 V (36 V recommended). The threshold amp and buffer (TH, THB: 16.08 V DC, 0.60 V under the 18 V's knee at its minimum) use the same pair.
# The feed: at least 11.7 mA at -15 V's minimum against 7.5 mA (five halves at the sheet's 1.5 mA max.); 13.5 mA through the LM4040 (15 mA
# max.) with the op-amps drawing nothing
VRN, RVRN = -2.5, 1.0e3
RHR = (VRN + 0.02, VHR - 0.02)
RPM = (-14.98, 17.98)  # on +18 / -15 V (36 V part: 33 V)
# (2026-12-16, the CO / BN ruling) the fixed rest Clip's output stage (CO, node vrco) and the Drive blend (BN1-3,
# node vrbl) sit at: each its own divider from the 18 V, 75.0k over 10.0k (1 %; 34.8k until R164), with 100 uF at the node (Thevenin 8.82k: 0.18 Hz),
# no follower (nothing draws DC from either node), no diodes. 18 x 10 / 85 = 2.12 V (R164: it centers the swing of a pulse train, both polarities; +4 V centered real playing's). With 4.02 V, at worst tolerance (the 18 V 17.23..18.88,
# the resistors 1 %, the capacitor's leakage spec) 3.58..4.27 V
REST_RA, REST_RB, REST_C = 75.0e3, 10.0e3, 100e-6
REST_V = 18.0 * REST_RB / (REST_RA + REST_RB)
def rest_parts():
    """the two rest dividers (vrco: CO's return; vrbl: the blend's reference)"""
    return "\n".join(f"* the fixed rest {nd}: 18 V x {REST_RB:g} / ({REST_RA:g} + {REST_RB:g}) = {REST_V:.4g} V, {REST_C * 1e6:g} uF at the node{', then a follower (BRB)' if p == 'B' else ', no follower'}\n"
                     f"R{p}SA dd {nd} {REST_RA:g}\nR{p}SB {nd} 0 {REST_RB:g}\nC{p}SD {nd} 0 {REST_C:g}\n.nodeset v({nd})={REST_V:.6g}"
                     for p, nd in (("C", "vrco"), ("B", "vrbl")))
R15 = (-14.98, 14.98)  # on +/-15 V
def _op(nm, inp, fb, out, rails, x0=None):
    """rhythm.opamp()'s macro (its integrator's DC path the OPA2197's own a0, aol.py: the 1G that stood in until 2026-12-17 is gone)
    and, with x0, a .nodeset at the block's rest. Both help ngspice's
    operating point, which otherwise falls back to its transient-op and starts the run unsettled (rhythm.py warns when it does)"""
    import rhythm   # (lazy: rhythm imports this module)
    t = rhythm.opamp(nm, inp, fb, out, rhythm.aol.gbw(OPA), OPA["sr"], rails[0], rails[1], 0.25)   # (2026-12-17) its DC path is the part's a0 (aol.py), in the macro
    if f"\nX{nm} " in "\n" + t:   # (combo-ss) ported to OPAMPX (rhythm.OPX_STAGES, the power-event netlists): no integrator node x{nm}
        return t + (f"\n.nodeset v({out})={min(max(x0, rails[0]), rails[1]):.6g}" if x0 is not None else "")
    return t + (f"\n.nodeset v(x{nm})={x0:.6g} v({out})={min(max(x0, rails[0]), rails[1]):.6g}" if x0 is not None else "")   # the rest, a start for the operating point

# ---------------------------------------------------------------- 1. the Drive blend (BBLD)
def blend(kr, b1c="b1c", bd="bd", rest="vrbl", out="bdx", ref="vrbo"):
    """BBLD: V(rf1) + (1 - dw) (V(b1c) - V(rf1)) - dw dop (V(bd) - V(rfd)), as built at ANTRIEB's rotation kr (2026-12-16: DRV-B and
    DRV-O, pots.py). The macro's references (1M / 0.33 uF, 0.33 s; 10 uF until 2026-12-24: the DC that clipping leaves sat on them for 10 s, and a Drive
    move after loud playing popped) are the same parts turned round: V(b1c) - V(rf1) is a C-R high-pass of
    b1c, so the capacitor goes in series and the 1M returns to the blend's rest (the clean branch, then a follower); the Drive branch's
    high-pass is the input network of an inverting stage whose summing node sits at the reference, its gain dop set by DRV-O: O_RF1 from
    its output and O_RF2 from the wiper of a 10k module across its output and the reference (on its land, the wiper is the reference
    lug's). DRV-B (a 10k module) runs between the two outputs, its wiper buffered (on its land, the wiper is the CW lug's). Every op-amp
    on +18 / -15 V about the fixed +2.1 V rest (vrbl: REST_V, its own divider with 100 uF, through a follower, vrbo). The blend is
    AC-coupled in (0.33 uF) and out (the stack's 2.5 nF, 1 uF, 0.47 uF), so it swings about its own rest, not a drain's: at the hot settings
    its swing reaches about -12.8 / +6.7 V about the rest (tree_Sg WIDE at the 18 V's maximum), which the +4 V rest
    of that day kept 3.8 V inside +18 / -15 V's range; +2.1 V since R164, for pulses of either polarity (opamp_headroom.py). The rest does not move with ANTRIEB (both pot ends sit at it)."""
    (pa, pb), (oa, ob) = pots.blend_legs(kr), pots.dop_legs(kr)
    re_, rt = pots.RE, pots.R_BLD + 2 * pots.RE
    pan = (f"RPNA bn1 bpw {pa:.9g}\nRPNB bpw bpc {pb:.9g}\nRPNM bpc bn2 {pots.R_BLD_TOP:.9g}" if pa is not None else
           f"RPNT bn1 bpc {rt:.9g}\nRPNL bpc bpw {re_:g}\nRPNM bpc bn2 {pots.R_BLD_TOP:.9g}\n* (DRV-B on its land: the wiper joined to the CW lug, capped by RPNM)")
    dopn = (f"RDOA {ref} bdw {oa:.9g}\nRDOB bdw bn2 {ob:.9g}" if oa is not None else
            f"RDOT {ref} bn2 {pots.R_DOP + 2 * pots.RE:.9g}\nRDOL {ref} bdw {re_:g}\n* (DRV-O on its land: the wiper joined to the reference lug)")
    return f"""* (discrete=1) the Drive blend in parts (blocks.blend): ANTRIEB {kr:.6g}: pan {pots.blend_frac(kr):.6f}, DOP x{pots.dop(kr):.6f}
* the rest's follower (BRB, R154): DRV-O's module draws up to 1.9 mA from its reference lug, and at power-on BN2 stands at its lower rail for a second or more
{_op('BRB', rest, f'V({ref})', ref, RPM, REST_V)}
CRF1 {b1c} bnc 0.33u
RRF1 bnc {ref} 1Meg
{_op('BN1', 'bnc', 'V(bn1)', 'bn1', RPM, REST_V)}
CRFD {bd} bnd 0.33u
RRFD bnd bns {pots.O_RIN:.6g}
{_op('BN2', ref, 'V(bns)', 'bn2', RPM, REST_V)}
RDF1 bn2 bns {pots.O_RF1:.9g}
{dopn}
RDF2 bdw bns {pots.O_RF2:.9g}
{pan}
{_op('BN3', 'bpw', f'V({out})', out, RPM, REST_V)}
.nodeset v(bnc)={REST_V:.6g} v(bn1)={REST_V:.6g} v(bnd)={REST_V:.6g} v(bns)={REST_V:.6g} v(bn2)={REST_V:.6g} v(bdw)={REST_V:.6g} v(bpw)={REST_V:.6g} v({out})={REST_V:.6g}"""

# ---------------------------------------------------------------- 2-3. the limiter's threshold and control amps (VTHA, BLVC)
VP_DIV = (10.0e3, 15.4e3)                  # Vp = 18 x 15.4 / 25.4 = 10.913 V from the 18 V supply (top, bottom)
def vp(vdd=18.0): return vdd * VP_DIV[1] / (VP_DIV[0] + VP_DIV[1])
def threshold_amp(kr, out="lthsrc", vdd="dd"):
    """VTHA in parts at ANTRIEB's rotation kr (2026-12-16: DRV-T, pots.py): a stage whose + input is Vp (a divider from the 18 V supply,
    filtered); its summing node takes T_RG to ground, T_RF from its output and T_RX from the wiper of DRV-T, a 10k module across the 9 V
    reference (its reference lug) and ground: Vth = T_RF (Vp / T_RG + (Vp - Vx) / (T_RX + Rth)), ratiometric to the 18 V supply. One track
    carries what the third gang (AD5292 + 330k) and the MCU's raise / hold (an AD5292 in the feedback) did. Output Vp + vth (12.5 .. 16.1 V),
    on the 18 V supply. The reference here is the netlist's lref (RLR1 / RLR2 with CLRD 47 uF, buffered by BLREF)."""
    ta, tb = pots.thr_legs(kr); vth = pots.thr(kr)
    return f"""* (discrete=1) the threshold amp in parts (blocks.threshold_amp): Vp {vp():.6f} V, DRV-T at ANTRIEB {kr:.6g}: {ta:.6g} / {tb:.6g} ohm, vth {vth:.6f} V
RTPA {vdd} btp {VP_DIV[0]:.6g}
RTPB btp 0 {VP_DIV[1]:.6g}
CTPF btp 0 1u
RTG btn 0 {pots.T_RG:.9g}
RTF {out} btn {pots.T_RF:.9g}
RTX btn btx {pots.T_RX:.9g}
RTMA lref btx {ta:.9g}
RTMB btx 0 {tb:.9g}
{_op('TH', 'btp', 'V(btn)', out, RHR, vp() + vth)}
.nodeset v(btp)={vp():.6g} v(btn)={vp():.6g} v({out})={vp() + vth:.6g} v(lthr)={vp() + vth:.6g}"""
# ---------------------------------------------------------------- 2b. the limiter's rectifier and the Drive stage's gate return
# (2026-12-23) form (b), rest-referenced (DESIGN "The limiter's detector stays rest-referenced"): the values the BOM row listed (10k / 10k,
# 20.0k, 38.3k) put the output up on the makeup's rest (2.77 V), where the control amp reads it from ground; 210k (E96; 130k at the 4.09 V rest) from the 18 V
# supply into the summing node takes that rest off again (exact: 210.4k), and tracks it, the rest being a divider from the same 18 V.
# Alone, 50 mV..9 V at 200 Hz..8 kHz: x 1.915 |x| less a constant 2.3-3.0 mV (with 130.2k)
DT_RH, DT_RX, DT_RF, DT_RR = 10e3, 20.0e3, 38.3e3, 210e3
def limiter_rect(lm="lm", ref="lmr", out="lrc", vdd="dd"):
    """BREC in parts: a precision full-wave rectifier about the makeup's rest, two OPA2197 halves on +18 / -15 V and two 1N4148"""
    return f"""* (discrete=1) the limiter's rectifier in parts (blocks.limiter_rect): 1.915 |{lm} - {ref}| from ground
RDT1 {lm} bdtn {DT_RH:.6g}
{_op('DTA', ref, 'V(bdtn)', 'bdto', RPM, 4.6)}
DDT1 bdth bdto D1N4148
DDT2 bdto bdtn D1N4148
RDT2 bdth bdtn {DT_RH:.6g}
RDT3 {lm} bdts {DT_RX:.6g}
RDT4 bdth bdts {DT_RH:.6g}
RDT5 {out} bdts {DT_RF:.6g}
RDTR {vdd} bdts {DT_RR:.6g}
{_op('DTB', ref, 'V(bdts)', out, RPM, 0)}
.nodeset v(bdtn)=2.77 v(bdts)=2.77 v(bdth)=2.77"""
# TR-D (DESIGN, Calibration): a 10k trimmer between 48.7k to +15 V and 53.6k to -15 V sets the Drive stage's gate return (+0.5955 V for
# 4.00 V drain rest with RDQ 100k). CDVB (22 uF bipolar) bypasses the wiper to ground (0.26 Hz with the 28k Thevenin), removing the
# +/-15 V regulators' noise from the Drive gate and leaving RBOT (47.5k) independent of the trimmer's position.
TRD_T, TRD_P, TRD_B, TRD_R = 48.7e3, 10e3, 53.6e3, 47.5e3
def drive_return(v, rbot):
    tot = TRD_T + TRD_P + TRD_B; low = (v + 15.0) / 30.0 * tot; rth = low * (tot - low) / tot
    if not TRD_B <= low <= TRD_B + TRD_P: raise SystemExit(f"TR-D cannot reach {v} V")
    if abs(TRD_R - rbot) > 0.01 * rbot: raise SystemExit(f"the pot's bottom: {TRD_R:.0f} ohm for {rbot:.0f}")
    return f"* TR-D at {(low - TRD_B) / TRD_P:.4f}: {v:g} V behind {rth:.6g} ohm, bypassed by CDVB 22u\nRBOT dbot dvb {TRD_R:.6g}\nCDVB dvb 0 22u\nRTD1 vcc15 dvb {tot - low:.8g}\nRTD2 dvb vee15 {low:.8g}"

# the control amp: out = 0.7 lsm - 0.7 lthr + Vq (lthr = Vp + vth), Vq = 9 + 0.7 Vp - 1.6 = 15.039 V; all 0.1%
CT_R3, CT_R4, CT_RQ = 28.0e3, 19.6e3, 19.6e3   # the difference amp's inputs, feedback (0.700), and the + side's return from the trim
CL_RO = 1e3                                     # the clamps' series resistor
# (2026-12-15) the gate's rest, trimmed per unit: a 10k 25-turn trimmer between 12.1k and 73.2k from the 18 V supply sets Vq (a follower),
# which is both the control amp's offset (Vc - lref = 0.7 (env - vth) + Vq - 16.64 V, so Voff = 16.64 - Vq) and, through a unity
# difference amp (16.9k / 17.8k, slope exactly 1: Vcl = Vq - 0.9494 x 9 V), the lower clamp: VcMin = -(Voff + 0.905). The VCR J201's
# pinch-off sets where it must sit (DESIGN "Calibration"); the card's part wants Voff 1.6 (the trimmer at 0.643). Range Voff 0.93..2.81
# (Vq 13.83..15.71); with the trimmer 10 % off either way 0.95..2.67 or 0.90..2.96, still covering the selection window's 1.1..2.5.
TR_TOP, TR_POT, TR_BOT = 12.1e3, 10e3, 73.2e3
TR_DX, TR_DY = 16.9e3, 17.8e3                   # the clamp's difference amp: + side Vq through 16.9k, 17.8k to 0; - side lref 17.8k, 16.9k feedback
def vq_voff0(): return 9.0 + CT_R4 / CT_R3 * vp()   # Voff = this - Vq: (1 + 0.7) x 28k / 47.6k = 1 from Vq, the threshold follower at Vp + vth
def trim_pos(voff, vdd=18.0):
    """the trimmer's position (0 = the 75.0k end, 1 = the 11.8k end) for a gate rest Voff"""
    vq = vq_voff0() - voff; tot = TR_TOP + TR_POT + TR_BOT
    return (vq * tot / vdd - TR_BOT) / TR_POT
def control_amp(lsm="lsm", lthr="lthr", ref="lref", out="lvc", vdd="dd", lthr_rest=13.0, voff=1.6):
    """BLVC in parts: Vc = lref + 0.7 (lsm - vth) - Voff as a difference amplifier on a follower of the threshold's glide (10k / 1 uF:
    the amplifier's 28k would load it 1.1 V) (28.0k in, 19.6k feedback; the + side's 28.0k from the detector and 19.6k from the trim's
    follower, Vq = 16.64 - Voff), then 1k to the gate network, held by two op-amp ideal diodes (1N4148) at the reference (0 V) and at
    Vq - 8.545 V (-(Voff + 0.905) V): precision clamps. Voff is the per-unit trim (trim_pos)."""
    u = trim_pos(voff)
    if not 0.0 <= u <= 1.0: raise SystemExit(f"Voff {voff} is outside the trimmer's range")
    vq = 18.0 * (TR_BOT + TR_POT * u) / (TR_TOP + TR_POT + TR_BOT); bcp = vq * CT_R3 / (CT_R3 + CT_RQ)
    bco = bcp + (bcp - lthr_rest) * CT_R4 / CT_R3; vcl = vq * (1 + TR_DX / TR_DY) * TR_DY / (TR_DX + TR_DY) - TR_DX / TR_DY * 9.0
    return f"""* (discrete=1) the control amp, its clamps and the gate's rest trim in parts (blocks.control_amp; trimmer at {u:.4f}: Voff {voff:.4g} V)
RTRT {vdd} btra {TR_TOP:.6g}
RTRA btra btrw {TR_POT * (1 - u):.6g}
RTRB btrw btrb {TR_POT * u + 1e-3:.6g}
RTRL btrb 0 {TR_BOT:.6g}
{_op('TRB', 'btrw', 'V(btrq)', 'btrq', R18, vq)}
RCA1 {lsm} bcp {CT_R3:.6g}
RCQ btrq bcp {CT_RQ:.6g}
{_op('THB', lthr, 'V(bthb)', 'bthb', RHR, lthr_rest)}
RCA3 bthb bcn {CT_R3:.6g}
RCA4 bcn bco {CT_R4:.6g}
{_op('CT', 'bcp', 'V(bcn)', 'bco', R18, bco)}
RCLO bco {out} {CL_RO:.6g}
RTDX btrq btdp {TR_DX:.6g}
RTDY btdp 0 {TR_DY:.6g}
RTDI {ref} btdn {TR_DY:.6g}
RTDF btdn bcl {TR_DX:.6g}
{_op('TRD', 'btdp', 'V(btdn)', 'bcl', R18, vcl)}
{_op('CLL', 'bcl', f'V({out})', 'bcll', R18, vcl + 0.5)}
DCLL bcll {out} D1N4148
{_op('CLH', ref, f'V({out})', 'bclh', R18, 18.0)}
DCLH {out} bclh D1N4148
.nodeset v(btrw)={vq:.6g} v(btrq)={vq:.6g} v(bthb)={lthr_rest:.6g} v(bcp)={bcp:.6g} v(bcn)={bcp:.6g} v(bco)={bco:.6g} v({out})={vcl:.6g} v(bcl)={vcl:.6g} v(bcll)={vcl + 0.5:.6g} v(bclh)=17.9"""

# ---------------------------------------------------------------- 4. Sag's sense (BSNS)
def sag_sense(vs="spr", out="sn"):
    """BSNS in parts: the 0.1 ohm sense (MR3FTR100) in the speaker's return gives vs = 0.1 i; a precision full-wave rectifier (two
    OPA2197 halves on +/-15 V, two 1N4148): an inverting half-wave stage (1k / 1k) and a summer (vs through 2k, the half-wave through
    1k, 20k feedback), |vs| x 10 = |i| x 1 V/A. 0.1% resistors (the two half-cycles' gains match to their tolerance). Low values: the
    diodes' leakage (the NXP card's Is, 4.4 nA at 27 C) through the 20k feedback is 0.09 mV, 0.09 mA of sense (0.9 mA with 10x values)."""
    return f"""* (discrete=1) Sag's sense rectifier in parts (blocks.sag_sense)
RSR1 {vs} bra 1k
{_op('SNA', '0', 'V(bra)', 'bro', R15, 0)}
DSR1 bro bra D1N4148
DSR2 brh bro D1N4148
RSR2 brh bra 1k
RSR3 {vs} brs 2k
RSR4 brh brs 1k
RSRF brs {out} 20k
{_op('SNB', '0', 'V(brs)', out, R15, 0)}
.nodeset v(bra)=0 v(brs)=0 v(brh)=0 v({out})=0"""

# ---------------------------------------------------------------- 5. Sag's soft limiter (BTG)
T0 = 20.0                                         # the design temperature (the middle of 0-40 C ambient)
def vt(tc): return 1.380649e-23 * (273.15 + tc) / 1.602176634e-19
LT_RIN, LT_RF = 453e3, 115e3                      # the pair's input stage: -115k / 453k = -0.2539 (k = 10 VT(20 C) x (453k + 2k) / 453k)
LT_R, LT_RE, LT_VREF, LT_POT = 100e3, 29.4e3, 2.5, 100e3   # transimpedance 100k; tail 2.5 V frac / 29.4k = frac x 85.0 uA (v0.5 final: 8.47 V full scale); LT_POT: DURCHHANG's module
LT_RQ = (49.9e3, 10e3)                              # the sink op-amp's output to the Darlington base / base to -15 V: its output sits at 5.99 x the
                                                  # junction stack above -15 V (v0.5 final, the headroom cure D, ratio raised 2026-12-16 for 0.3 V over the knee hot at the stated
                                                  # Vbe spread; the divider's current is the op-amp's, not the tail's)
LT_RBE = 100e3                                    # QLTB base to emitter: drains its collector leakage so the second transistor does not multiply it
VR_DIV = (20.0e3, 10.0e3)                         # Vr = 6.0 V from the 18 V supply, buffered
# ---------------------------------------------------------------- leakage corners: leak.py (one mechanism for every block; the
# sheets' provenance there). leak_corner names a corner (leak.CORNERS), default none.
from leak import LEAK_SHEET, LEAK_CORNERS, LEAK_DOUBLING_C, leak_amps, leak   # noqa: E402,F401

def sag_tanh(frac, sf="sf", out="tgr", vr="vr", vdd="dd", vneg="vgn", leak_corner=None):
    """BTG in parts: frac Dmax tanh((Reff / Dmax) i) with Dmax 8.47 V, Reff 42.35 ohm (v0.5 final; the knee Dmax / Reff 0.2 A as before). A long-tailed pair (SSM2212) is an exact tanh
    transconductor: Ic1 - Ic2 = alpha It tanh(Vd / 2 VT). Vd = 0.2539 V(sf) (an inverting stage, 115k / 453k, its 453k also the sense
    filter's load: k = 10 VT at 20 C after that loading); the tail It = frac x 2.5 V / 29.4k: an LM4040C25 2.5 V reference on the -15 V
    rail, DURCHHANG's pot (a 100k specific-taper P11 module, a divider: frac = pots.sag_built, its v0.5-final table, no switch) and a current sink held by an op-amp (two
    2N3904 as a Darlington, collectors together: the sink loses 1 / (beta1 beta2) of its current, a single 2N3904 lost 2-4 % at 2-100 uA;
    v0.5 final: the op-amp drives the base through 49.9k with 10k from the base to -15 V, so its output sits at 6 x the junction stack
    above the rail (the stack alone was 0.36-0.42 V hot at Sag 0, inside the op-amp's knee); 100k from the second transistor's base to
    its emitter drains that transistor's collector leakage, which its gain would otherwise multiply into a floor under the tail.
    leak_corner names a leakage corner (leak_amps / LEAK_CORNERS) built into both transistors); both
    collectors into one op-amp (100k feedback from the output to one, 100k from Vr to the other: both collectors sit at the same voltage,
    so the Early effect cancels): out = Vr + 100k (Ic1 - Ic2) = Vr + frac x 8.50 x alpha x tanh. Vr is 6.0 V (18 V / 3, buffered) so
    the collectors stay above the bases (Vcb 1-6 V); the reservoir and both injections are referenced to it."""
    lo = 1e-3
    return f"""* (discrete=1) Sag's soft limiter in parts (blocks.sag_tanh): DURCHHANG at {frac:.6f}
RVRA {vdd} bvra {VR_DIV[0]:.6g}
RVRB bvra 0 {VR_DIV[1]:.6g}
CVRF bvra 0 1u
{_op('VRB', 'bvra', f'V({vr})', vr, R18, 6)}
RLI1 {sf} bli {LT_RIN:.6g}
RLIF bli bbx0 {LT_RF:.6g}
{_op('LTI', '0', 'V(bli)', 'bbx0', R15, 0)}
RLBX bbx0 bbx 100
RLBY 0 bby 100
QLX blcx bbx ble QSSM2212
QLY blcy bby ble QSSM2212
RLTF {out} blcy {LT_R:.6g}
CLTF {out} blcy 100p
RLTR {vr} blcx {LT_R:.6g}
CLTR {vr} blcx 100p
{_op('LTT', 'blcx', 'V(blcy)', out, RPM, 6)}
QLTA ble bltb bltm Q2N3904
QLTB ble bltm blte Q2N3904
RLTB bltm blte {LT_RBE:.6g}
{leak('LTA', 'ble', 'bltb', 'Q2N3904', leak_corner)}{leak('LTB', 'ble', 'bltm', 'Q2N3904', leak_corner)}RLTE blte {vneg} {LT_RE:.6g}
{_op('LTS', 'bdhw', 'V(blte)', 'bltq', R15, -15 + (1 + LT_RQ[0] / LT_RQ[1]) * (2.5 * frac + 0.2 + min(frac / 0.06, 1.0)))}
RLTQ bltq bltb {LT_RQ[0]:.6g}
RLTP bltb {vneg} {LT_RQ[1]:.6g}
VLM25 bref {vneg} DC {LT_VREF:g}
RLM4 0 bref 10k
RDHA bref bdhw {max((1 - frac) * (LT_POT + 2 * pots.RE), lo):.9g}
RDHB bdhw {vneg} {max(frac * (LT_POT + 2 * pots.RE), lo):.9g}
.nodeset v({vr})=6 v(bvra)=6 v({out})=6 v(bli)=0 v(bbx0)=0 v(bbx)=0 v(bby)=0 v(ble)=-0.6 v(blcx)={6 - 5 * frac:.6g} v(blcy)={6 - 5 * frac:.6g} v(bref)=-12.5 v(bdhw)={-15 + 2.5 * frac:.6g} v(blte)={-15 + 2.5 * frac:.6g} v(bltm)={-14.4 + 2.5 * frac:.6g} v(bltb)={-13.7 + 2.5 * frac:.6g}"""

# ---------------------------------------------------------------- 6. the reservoir and the regulators' injection (BAS, BVP, BVN)
REG_R1, REG_R2 = 249.0, 2.74e3
REG_VREF = 15.0 / (1 + REG_R2 / REG_R1)   # 1.2496 V: the rails rest at 15.000 V as the macro's (the LM317A's own reference is 1.25 V +/- 1%)
IN_N = (10.0e3, 10.0e3)       # VN: 1.0 x (dsg - Vr), a difference amplifier (in, feedback), 0.1% (v0.5 final: was 0.5 x)
IN_P = (102e3, 37.4e3)        # VP: -11/30 x (dsg - Vr) (kP kL = 22k / 60k x 1.0), 0.1% (v0.5 final: was 11/60)
def sag_reservoir(tg="tgr", dsg="dsg", vr="vr", ra=33e3, rr=100e3, c=1e-6):
    """BAS, RRS, CRS and BVP / BVN in parts: an op-amp ideal diode (OPA2197, 1N4148 inside its loop) charges the reservoir through 33k
    while tg is above it, 100k returns it; the reservoir's 1 uF returns to Vr. A follower buffers it; two difference amplifiers give
    1.0 (dsg - Vr) and -11/30 (dsg - Vr) at the foot of the pair's regulators' set resistors (2.74k under 249 ohm: LM337 and LM317), so
    their outputs move by exactly that. All on +18 / -15 V (the reservoir reaches Vr + 8.47 V = 14.5 V) or +/-15 V (the injections)."""
    return f"""* (discrete=1) Sag's reservoir and the regulators' injection in parts (blocks.sag_reservoir)
{_op('SAS', tg, 'V(bas)', 'baso', RPM, 5.5)}
DAS baso bas D1N4148
RAS bas {dsg} {ra:.6g}
RRS {tg} {dsg} {rr:.6g}
CRS {dsg} {vr} {c:.6g}
{_op('SRV', dsg, 'V(bsb)', 'bsb', RPM, 6)}
RNI1 bsb bnnp {IN_N[0]:.6g}
RNI2 bnnp 0 {IN_N[1]:.6g}
RNI3 {vr} bnnn {IN_N[0]:.6g}
RNI4 bnnn bvcn {IN_N[1]:.6g}
{_op('INN', 'bnnp', 'V(bnnn)', 'bvcn', R15, 0)}
RPV1 {vr} bnpp {IN_P[0]:.6g}
RPV2 bnpp 0 {IN_P[1]:.6g}
RPV3 bsb bnpn {IN_P[0]:.6g}
RPV4 bnpn bvcp {IN_P[1]:.6g}
{_op('INP', 'bnpp', 'V(bnpn)', 'bvcp', R15, 0)}
* the pair's regulators (ideal LM317 / LM337: {REG_VREF:.6g} V across 249 ohm), their 2.74k set resistors returned to the injections
BRGP vp 0 V=V(badp)+{REG_VREF:.9g}
RGP1 vp badp {REG_R1:g}
RGP2 badp bvcp {REG_R2:.6g}
BRGN vn 0 V=V(badn)-{REG_VREF:.9g}
RGN1 badn vn {REG_R1:g}
RGN2 bvcn badn {REG_R2:.6g}
.nodeset v({dsg})=6 v(bas)=6 v(bsb)=6 v(bnnp)=2 v(bnnn)=2 v(bvcn)=0 v(bnpp)=0.93 v(bnpn)=0.93 v(bvcp)=0 v(vp)=15 v(vn)=-15 v(badp)=13.75 v(badn)=-13.75"""
def sag_blocks(frac, leak_corner=None):
    """blocks 4-6 for the power section (rhythm.power(), discrete=1): the -15 V op-amp rail, the sense, the limiter, the reservoir;
    leak_corner: a named leakage corner (LEAK_CORNERS), default none"""
    return "VGN vgn 0 DC -15\n" + sag_sense() + "\nRSF sn sf 2k\nCSF sf 0 1u\n" + sag_tanh(frac, leak_corner=leak_corner) + "\n" + sag_reservoir() + "\n"
