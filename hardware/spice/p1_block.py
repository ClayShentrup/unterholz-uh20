"""(2026-12-16, combo-ss) P1, the rail-level mute: a reusable block for any of the amps (UH-20, Hanwell, Rickhouse). It watches the
supply's levels and, when one falls under its threshold, starts the amp's own mains-loss sequence (the timing node dumped, the mute
engaged, the speaker switch's controlled opening), so the switch is open before the power amp or any small-signal regulator leaves
its operating range, whatever the race between the reservoirs and the mains-loss sense. Pin 8 of an LM3886 (where the amp has one)
is muted from the same trip as a second line. Plain parts:
  - one LM4050-2.5 shunt reference (grade A; an LM4040B until 2026-12-25) fed from the comparators' + supply;
  - two LM393B packages (four open-collector comparators, wired-OR on node TRIP, pulled to ground by RPL 22k):
      HP: the + hold-up (or, in an amp without a hold-up, the + reservoir) through RP1H1 / RP1H2 on the comparator's + input against the
          reference; HM: the - hold-up through RP1N1 (to the reference) / RP1N2 (to the rail) on its - input against ZH on its + input;
      MP / MM: the main reservoirs (the power amp's own supply) the same way, with their own thresholds;
    hysteresis: TRIP falls to the comparators' - supply when any trips; RP1HH / RP1MH from TRIP lower the + taps, and ZH / ZM (dividers
    RP1Z1 / RP1Z2, RP1Y1 / RP1Y2 from TRIP to ground) lower the - comparators' + inputs: each sense has its own rising threshold, and the
    trip holds until every sense is above its rising threshold (the amp then runs its power-on sequence);
  - QP1 (BC846B, base at ground, emitter through RPQ 22k from TRIP, as the DC detector's QDT1): its collector takes the amp's
    mains-sense node (UH-20: Q_B's base, prqbb), so Q_A dumps the timing node as on a mains loss;
  - QP2 (BC846B, the same; its collector through DP2, a 1N4148, on the mute's drive: UH-20 QB3D's base prb3c, where QB3 / QB3M
    pull): the mute engages at once, the veto QMV reads it and takes the Darlington's base, and the switch's controlled opening starts
    with the mute, in the order by construction. Through QP1 alone the LED went out 38.2 ms after TRIP (Q_A's dump of prt down to the
    mute's threshold, power_thump.py on a brown-out), more than the opening itself;
  - QP3 (BC846B, the same; hold=, optional): its collector on the base of the transistor that holds the switch's veto off after an
    un-mute (UH-20: QVI's base prvib). An amp whose switch closes muted keeps the veto off until its hold has run down (UH-20: 1.7 s past
    the un-mute); a mains loss in that time left the switch closed until the timing node had fallen to the latch's own level, 140 ms
    after TRIP at full power, with the rails already under the power amp's range. From TRIP the veto acts at once; an ordinary un-mute,
    or a mains loss that leaves the rails up, keeps the hold;
  UH-20 has neither QP2 nor QP3 since 2026-12-27: there the mute hangs on the dump itself (supply.py, DP2);
  - (m8=, not built: default None) a VO617A-3 (LED from ground through RP8 to TRIP; its transistor from ground to the LM3886's pin-8
    node m8p): a pin-8 mute from TRIP. Left out (2026-12-16): it mutes the LM3886 through power-up (the rails are under P1's levels)
    and lets go at once when the last sense rises, and the loop-closed mute's LM3886 is never muted for sequencing: power_thump.py
    with it, power-on band-passed 50.8 mV against the 8.67 mV bar (an 0.95 V step at the LM3886's output 0.3 us long, coupled through
    the open switch's capacitances), 0.21 mV without it. Pin 8 stays RMUTE alone (18k: the LM3886's own release at |V-| 11.6 V at the latest).
The comparators run from the regulated +/-15 V (vcc / vee), which the hold-ups keep up through the whole event. The trip and rising
levels come from design(); thresholds() gives them at the parts' tolerance corners (the LM4050A's +/-11 mV over -40..85 C and its change with current;
the LM393B's VIO +/-4 mV over -40..85 C, SLCS005AH 5.5; 0.1 % dividers).

What each amp must check before taking it (DESIGN.md "P1, the rail-level mute"): its own rails' lowest normal levels (the false trip,
>= 1.5 V under the worst trough of loud playing at -10 % mains, every C at -20 %), the time from each falling threshold to the limit
it guards (>= 1.25 x the switch's slowest opening plus the block's own delay to the switch's LED), the rising thresholds against the
rails at rest at -10 % mains (recovery) and against the rails' rise when the speaker is let go (no re-closing in time with the playing),
and the comparators' input range (inputs from (V-) - 0.1 to (V+) - 2 V over temperature).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import math

VREF = 2.5
VREF_TOL = 0.0134         # LM4050A-2.5, +/-11 mV at 100 uA over -40..85 C, and 2.4 mV for its change to the 2.7 mA it runs at (1.2 mV to 1 mA, 8 mV from 1 to 15 mA, at most)
VOS = 4.5e-3              # LM393B VIO, +/-4 mV over -40..85 C (SLCS005AH 5.5), and 0.5 mV for its 50 nA of bias in the dividers' 9k
RTOL = 0.00168            # 0.1 % divider resistors, and 15 ppm/C over 45 C, one against the other
VOL = -14.85              # TRIP when sinking: the LM393B's output at vee + 0.15 V (VOL at 4 mA, SLCS005AH 5.5: 110 mV typ)
E96 = [1.00, 1.02, 1.05, 1.07, 1.10, 1.13, 1.15, 1.18, 1.21, 1.24, 1.27, 1.30, 1.33, 1.37, 1.40, 1.43, 1.47, 1.50, 1.54, 1.58, 1.62,
       1.65, 1.69, 1.74, 1.78, 1.82, 1.87, 1.91, 1.96, 2.00, 2.05, 2.10, 2.15, 2.21, 2.26, 2.32, 2.37, 2.43, 2.49, 2.55, 2.61, 2.67, 2.74,
       2.80, 2.87, 2.94, 3.01, 3.09, 3.16, 3.24, 3.32, 3.40, 3.48, 3.57, 3.65, 3.74, 3.83, 3.92, 4.02, 4.12, 4.22, 4.32, 4.42, 4.53, 4.64,
       4.75, 4.87, 4.99, 5.11, 5.23, 5.36, 5.49, 5.62, 5.76, 5.90, 6.04, 6.19, 6.34, 6.49, 6.65, 6.81, 6.98, 7.15, 7.32, 7.50, 7.68, 7.87,
       8.06, 8.25, 8.45, 8.66, 8.87, 9.09, 9.31, 9.53, 9.76]


def e96(x):
    d = 10 ** math.floor(math.log10(x)); m = x / d
    return min((v * d for v in E96 + [10.0]), key=lambda v: abs(v - x))


def design(t_hold=26.5, t_hold_n=22.0, t_main=21.0, hys_hold=2.0, hys_hold_n=2.0, hys_main=4.0, r_low=10e3, fix=None):
    """resistor values for the falling thresholds (nominal, V) and hysteresis (V) of the four senses. + senses: RX2 = r_low to ground,
    RX1 from the rail, RXH from TRIP (at 0 V when idle, VOL when tripped). - senses: RX1 from the reference to the tap, RX2 from the
    tap to the rail; ZX = TRIP x RZX2 / (RZX1 + RZX2) on the + input (0 idle)."""
    p = {}
    for k, t, h in (("HP", t_hold, hys_hold), ("MP", t_main, hys_main)):
        # rising: V = R1 (VREF (1/R1 + 1/R2 + 1/Rh) - VOL / Rh); falling: V = R1 VREF (1/R1 + 1/R2 + 1/Rh)  ->  h = -R1 VOL / Rh
        # and falling with Rh to 0: t = VREF (1 + R1 / (R2 || Rh))
        r2 = r_low
        rh = None
        for _ in range(50):   # R1 from t, Rh from h (coupled through R2 || Rh)
            r2p = r2 if rh is None else r2 * rh / (r2 + rh)
            r1 = (t / VREF - 1) * r2p
            rh = -r1 * VOL / h
        p[k] = dict(r1=e96(r1), r2=r2, rh=e96(rh))
    for k, t, h in (("HM", t_hold_n, hys_hold_n), ("MM", t_main, hys_main)):
        # falling: |rail| = VREF R2 / R1 (z = 0); rising: |rail| = (VREF R2 - z (R1 + R2)) / R1, z = VOL kz  ->  h = -VOL kz (R1 + R2) / R1
        r1 = r_low; r2 = e96(t / VREF * r1)
        kz = h * r1 / (-VOL * (r1 + r2)); rz2 = 10e3; rz1 = e96(rz2 * (1 - kz) / kz)
        p[k] = dict(r1=r1, r2=r2, rz1=rz1, rz2=rz2)
    for k, v in (fix or {}).items(): p[k] = dict(v)   # a sense set by hand (E96 steps too coarse for its window)
    return p


def thresholds(p, vref=VREF, vos=0.0, rt=0.0, vol=VOL):
    """falling and rising levels (V, magnitudes) of each sense for the reference at vref, the comparators' offset vos (each sinks when
    its + input < its - input + vos: + vos raises every threshold) and the dividers' ratio moved by rt (fraction, + raises them)"""
    out = {}
    for k in ("HP", "MP"):
        r1, r2, rh = p[k]["r1"] * (1 + rt), p[k]["r2"], p[k]["rh"]
        vr = vref + vos
        fall = r1 * vr * (1 / r1 + 1 / r2 + 1 / rh)
        rise = r1 * (vr * (1 / r1 + 1 / r2 + 1 / rh) - vol / rh)
        out[k] = (fall, rise)
    for k in ("HM", "MM"):
        r1, r2 = p[k]["r1"], p[k]["r2"] * (1 + rt)
        kz = p[k]["rz2"] / (p[k]["rz1"] + p[k]["rz2"])
        # the LM393B (P1LM393) sinks when inp < inn + vos: here when node > z - vos, node = (vref r2 + rail r1) / (r1 + r2), rail negative
        fall = (vref * r2 + vos * (r1 + r2)) / r1
        rise = (vref * r2 - (vol * kz - vos) * (r1 + r2)) / r1
        out[k] = (fall, rise)
    return out


def corner(which):
    """(vref, vos, rt) of the corner that puts every threshold lowest ('low') or highest ('high')"""
    sg = -1 if which == "low" else 1
    return VREF + sg * VREF_TOL, sg * VOS, sg * 2 * RTOL


def corners(p):
    """each sense's (lowest falling, highest falling, lowest rising, highest rising) over the reference, offset and divider corners"""
    res = {}
    for k in ("HP", "MP", "HM", "MM"):
        f, r = [], []
        for dv in (-VREF_TOL, VREF_TOL):
            for vo in (-VOS, VOS):
                for rt in (-2 * RTOL, 2 * RTOL):
                    a, b = thresholds(p, VREF + dv, vo, rt)[k]; f.append(a); r.append(b)
        res[k] = (min(f), max(f), min(r), max(r))
    return res


MODELS = """* P1's ICs, sheet-fitted (as supply.PROTECT_MODELS' LM4040X25 / LM393BX, renamed so a netlist may hold both)
.subckt P1LM4040 k a params: vr=2.5 zr=0.3
Bq k a I=45u*0.5*(1+tanh((V(k,a)-1.5)/0.2))
Br k a I={50u/zr}*(max((V(k,a)-{vr}+45u*{zr})/50u,0)+ln(1+exp(-abs((V(k,a)-{vr}+45u*{zr})/50u))))
Df a k DP1LM4040F
.model DP1LM4040F D(IS=1e-14 N=1)
.ends
.subckt P1LM393 inp inn vcc vee out params: vos=0 iol=21m vk=0.57 und=0
IB1 vcc inp DC 3.5n
IB2 vcc inn DC 3.5n
Bq vcc vee I=275u*pwl(max(V(vcc,vee),0), 0,0, 1.5,0, 2,0.56, 2.4,0.835, 3,0.853, 6,0.879, 10,0.897, 20,0.945, 30,1, 36,1.029, 60,1.1)   ; SLCS005AH's supply-current figure over the table's level
Bd d 0 V=0.5*(1+tanh((V(vcc,vee)-2)/0.05))*((1-(1-0.25*(1+tanh((V(vcc)-2-V(inp))/0.05))*(1+tanh((V(inp)-V(vee)+0.1)/0.05)))*(1-0.25*(1+tanh((V(vcc)-2-V(inn))/0.05))*(1+tanh((V(inn)-V(vee)+0.1)/0.05))))*0.5*(1+tanh((V(inn)-V(inp)+{vos})/0.2m))+(1-0.25*(1+tanh((V(vcc)-2-V(inp))/0.05))*(1+tanh((V(inp)-V(vee)+0.1)/0.05)))*(1-0.25*(1+tanh((V(vcc)-2-V(inn))/0.05))*(1+tanh((V(inn)-V(vee)+0.1)/0.05)))*{und})
Rd d dl 1k
Cd dl 0 0.3n
Bo out vee I={iol}*V(dl)*tanh(max(V(out,vee),0)/{vk})
.ends
"""


def netlist(p, hp="rph", hm="rnh", mp="rp", mn="rn", vcc="vcc15", vee="vee15", sink="prqbb", mute="prb3c", hold=None, m8=None, vref=VREF, vos=0.0, rt=0.0):
    """the block as SPICE text (include MODELS once). Nodes: the four sensed rails, the comparators' supplies, the node QP1 sinks
    (sink), the node QP2 sinks through DP2 (mute: the mute's own drive, UH-20 QB3D's base prb3c; None: no QP2), the node QP3 sinks (hold: UH-20 QVI's base prvib; None: no QP3) and the LM3886's
    pin-8 node (m8; None: no pin-8 line). vref / vos / rt: a tolerance corner (thresholds())."""
    s = lambda k, x: p[k][x] * ((1 + rt) if (k in ("HP", "MP") and x == "r1") or (k in ("HM", "MM") and x == "r2") else 1)
    t = f"""* P1, the rail-level mute (p1_block.py): falling / rising {', '.join(f'{k} {a:.2f} / {b:.2f} V' for k, (a, b) in thresholds(p, vref, vos, rt).items())}
RPRF {vcc} p1rf 4.7k
XPRF p1rf 0 P1LM4040 vr={vref:.6g}
RP1H1 {hp} p1hp {s('HP', 'r1'):.6g}
RP1H2 p1hp 0 {s('HP', 'r2'):.6g}
RP1HH p1t p1hp {s('HP', 'rh'):.6g}
CP1H p1hp 0 1n
RP1M1 {mp} p1mp {s('MP', 'r1'):.6g}
RP1M2 p1mp 0 {s('MP', 'r2'):.6g}
RP1MH p1t p1mp {s('MP', 'rh'):.6g}
CP1M p1mp 0 1n
RP1N1 p1rf p1hm {s('HM', 'r1'):.6g}
RP1N2 p1hm {hm} {s('HM', 'r2'):.6g}
CP1N p1hm 0 1n
RP1Z1 p1t p1zh {s('HM', 'rz1'):.6g}
RP1Z2 p1zh 0 {s('HM', 'rz2'):.6g}
RP1K1 p1rf p1mm {s('MM', 'r1'):.6g}
RP1K2 p1mm {mn} {s('MM', 'r2'):.6g}
CP1K p1mm 0 1n
RP1Y1 p1t p1zm {s('MM', 'rz1'):.6g}
RP1Y2 p1zm 0 {s('MM', 'rz2'):.6g}
XCHP p1hp p1rf {vcc} {vee} p1t P1LM393 vos={vos:.6g}
XCMP p1mp p1rf {vcc} {vee} p1t P1LM393 vos={vos:.6g}
XCHM p1zh p1hm {vcc} {vee} p1t P1LM393 vos={vos:.6g}
XCMM p1zm p1mm {vcc} {vee} p1t P1LM393 vos={vos:.6g}
RPL p1t 0 22k
CPL p1t 0 1n
RPQ p1t p1qe 22k
QP1 {sink} 0 p1qe BC846B
"""
    if mute:
        t += f"""* QP2: the mute at once (the mains-sense path through QP1 dumps the timing node first: 38 ms from TRIP to the LED going out)
RPQ2 p1t p1qf 22k
QP2 p1qc 0 p1qf BC846B
DP2 {mute} p1qc D1N4148
"""
    if hold:
        t += f"""* QP3: the hold after an un-mute gives way, so the veto opens the switch with this mute
RPQ3 p1t p1qg 22k
QP3 {hold} 0 p1qg BC846B
"""
    if m8:
        t += f"""* the pin-8 line: VO617A-3 LED from ground through RP8 to TRIP; its transistor from ground to pin 8's node
DP8 0 p1lb TCETLED
VP8 p1lb p1la 0
RP8 p1la p1t 2.2k
BP8 0 p18b I=0.5/242.6*max(I(VP8),0)
QP8 0 p18b {m8} Q2N5551
RP8E p18b {m8} 10Meg
"""
    return t


def parts(p, hold=False, mute=False):
    """BOM rows (qty, maker, part, description, use); hold: QP3 and its RPQ3 fitted (netlist(hold=)); mute: QP2, DP2 and RPQ2 (netlist(mute=)).
    UH-20 has neither since 2026-12-27: QP1 starts the dump, and the dump mutes and opens (supply.protection())"""
    q3 = "; QP3: into the hold's QVI" if hold else ""
    rows = [(1, "Texas Instruments", "LM4050AIM3-2.5/NOPB", "2.5 V shunt reference, grade A, +/-11 mV over -40..85 C (LM4050-N, SNOS455 5.8), SOT-23", "P1's reference (XPRF), fed 4.7k from +15 V"),
            (2, "Texas Instruments", "LM393BIDR", "dual comparator, open collector, 2-36 V, VIO +/-4 mV over -40..85 C, SOIC-8 (SLCS005AH, April 2025)", "P1's four senses on +/-15 V, outputs wired on TRIP"),
            (1 + bool(mute) + bool(hold), "onsemi", "BC846BLT1G", "NPN, VCEO 65 V, VCBO 80 V, hFE 200-450 at 2 mA, ICBO 15 nA max at 25 C, SOT-23 (BC846ALT1/D rev. 21)", "QP1: the trip into the amp's mains-sense node" + ("; QP2: into the mute's drive" if mute else "") + q3),
            *([(1, "Vishay", "1N4148-TAP", "75 V, 300 mA, DO-35", "DP2: QP2's collector diode (the mute's drive kept above ground)")] if mute else []),
            (1, "Yageo", "MFR-25FBF52-4K7", "1 %, 1/4 W", "the reference's feed (RPRF)"),
            (2 + bool(mute) + bool(hold), "Yageo", "MFR-25FBF52-22K", "1 %, 1/4 W", "TRIP's pull-down (RPL), QP1's emitter (RPQ)" + (", QP2's (RPQ2)" if mute else "") + (", QP3's (RPQ3)" if hold else ""))]
    ref = {("HP", "r1"): "RP1H1", ("HP", "r2"): "RP1H2", ("HP", "rh"): "RP1HH", ("MP", "r1"): "RP1M1", ("MP", "r2"): "RP1M2", ("MP", "rh"): "RP1MH",
           ("HM", "r1"): "RP1N1", ("HM", "r2"): "RP1N2", ("HM", "rz1"): "RP1Z1", ("HM", "rz2"): "RP1Z2",
           ("MM", "r1"): "RP1K1", ("MM", "r2"): "RP1K2", ("MM", "rz1"): "RP1Y1", ("MM", "rz2"): "RP1Y2"}
    for k, nm in (("HP", "the + hold-up"), ("MP", "the + main reservoir"), ("HM", "the - hold-up"), ("MM", "the - main reservoir")):
        for x, v in p[k].items():
            rows.append((1, "TE Connectivity", f"YR1B{te_code(v)}CC", f"{v / 1e3:g}k, 0.1 %, 1/4 W (value not individually checked)",
                         f"P1, {nm}: {ref[(k, x)]}"))
    return rows


def te_code(v):
    """TE's value code as the repo's other YR1B rows write it: 15K4, 10K, 715K, 324R"""
    if v < 1e3: return f"{v:g}R"
    k = round(v / 1e3, 3); w, f = int(k), round((k - int(k)) * 10)
    return f"{w}K{f}" if f else f"{w}K"


if __name__ == "__main__":
    import sys
    a = dict(x.split("=") for x in sys.argv[1:]); p = design(**{k: float(v) for k, v in a.items()})
    for k, v in p.items(): print(k, {x: f"{y / 1e3:.4g}k" for x, y in v.items()})
    print("nominal (falling, rising):", {k: (round(f, 3), round(r, 3)) for k, (f, r) in thresholds(p).items()})
    print("corners (fall lo, fall hi, rise lo, rise hi):", {k: tuple(round(x, 3) for x in v) for k, v in corners(p).items()})
