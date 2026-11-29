"""Write and run the UH-20 preamp (with the DRIVE stage when drive > 0, the CLIP stage when clip > 0) + power section as an ngspice
netlist (J201 vendor model, LEDs, Mark III stack, J201 long-tailed pair, LM3886 as a gain block limited at fixed rails, or at the live
rails of the real supply with supply=rheo|active sag=S (the v0.3 rheostat experiments), feedback with Presence, and (ideal supply,
sag=S > 0) the v0.5 Sag: an emulated source impedance on the pair's rails (v0.3.1-v0.4.1: a transconductor on its tail, sag1=S).
Usage: rhythm.py AMP CLIP [k=v...]"""
import sys, subprocess, os, math
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import supply
def taperA(x): return 0.2 * x if x <= 0.5 else 0.1 + 1.8 * (x - 0.5)
def audioLaw(x): return (81.0 ** x - 1) / 80   # the smooth audio law (v0.5)
def levelLaw(x): return 10 ** (-2 * (1 - x)) if x >= 0.1 else 10 ** -1.8 * x / 0.1   # LAUT, SUMME, ANTRIEB (v0.5)
def bassLaw(x): return (25.0 ** x - 1) / 40   # 2.5k at half, 15k at 10, as a fraction of 25k
def middleLaw(x): return x if x <= 0.7 else 0.7 + 1.3 * (x - 0.7) / 0.3   # to 5k at 10, as a fraction of 2.5k
def presenceR(p10):
    q = min(max(10 * p10, 5), 10); return 47 + 2000 * ((10 - q) / 4) ** 0.2 if q >= 6 else 2047 + 8000 * (6 - q)
def power(pres, rail, kn):
    """Long-tailed pair, LM3886 and feedback with Presence, from the pair's first gate lg1. Rails: fixed at +/-rail by default
    (an ideal supply); supply=rheo or supply=active with sag=S builds the real supply (supply.py) and limits the LM3886 at its live rails."""
    t = """* long-tailed pair, compensation, coupling into the LM3886 (gain 1 + 22k/5.6k, limited at the rails)
JA pa lg1 tail J201
JB pb lg2 tail J201
RDA vp pa 22k
RDB vp pb 22k
RTL tail vn 30k
CCMP pb 0 220p
C6 pb pin 1u
RPIN pin 0 47k
"""
    kind = kn.get("supply", "ideal")
    if kind == "ideal":
        t += f"BOUT out 0 V=max(min({1+22/5.6}*V(pin),{rail}),-{rail})\nRLOAD out 0 8\n"
        g = min(max(kn.get("sag1", 0) / 10, 0), 1)
        if g > 0: t += f"""* SAG (v0.3.1 to v0.4.1, sag1=S): speaker current (0.1 ohm sense in the speaker's return, precision full-wave rectifier, 1 V/A) -> 2k / 1u (2 ms)
*   -> Sag pot (100k lin, fraction {g:g}) -> x4.8 on a 5 V rail (limits at 5 V) -> 100k / 0.68u (68 ms) -> buffer
*   -> 30k V-to-I -> PNP mirror sourcing that current into the pair's tail
BSNS sn 0 V=abs(V(out))/8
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
*   full-wave rectifier, 1 V/A) -> 2k / 1u (2 ms) -> Sag pot (100k, square law: fraction {frac:.5f})
*   -> x{S['reff']:g} (V per A: the droop {S['reff']:g} ohm of source resistance would give, limited at {S['dmax']:g} V) -> reservoir model: an ideal diode (op-amp)
*   charges {S['c']:.3g} through {S['ra']:.3g} when the droop must grow, {S['rr']:.3g} returns it -> the pair's regulators: the tail rail rises by
*   {S['kl']:g} x the droop, the drain rail falls by {S['kp']:.4f} x that (Rd / 2 Rt: the pair's output stays at its resting voltage)
BSNS sn 0 V=abs(V(out))/8
RSF sn sf 2k
CSF sf 0 1u
BTG tg 0 V=min({S['reff'] * frac:.9g}*V(sf),{S['dmax']:g})
RRS tg dsg {S['rr']:.6g}
BAS 0 dsg I=max(V(tg)-V(dsg),0)/{S['ra']:.6g}
CRS dsg 0 {S['c']:.6g}
"""
    else:   # the v0.3 Sag rheostat experiments on the real supply (kept for the record; here sag sets that rheostat, no transconductor)
        t += supply.MODELS + supply.supply(kind, kn.get("sag", 0), kn.get("soft", 0) > 0) + supply.lm3886(1 + 22 / 5.6)
    return t + f"""* feedback: 100k to the pair's second gate, 4.7k down; Presence: 0.1u + 5k pot
RNF out lg2 100k
RFB lg2 0 4.7k
CPR lg2 pn 0.1u
RPR pn 0 {presenceR(pres):.9g}
"""
# DRIVE stage parts (v0.3.1): kn may override them (dcc, drtop, drbot, drstop, drs, dcs, dcd) to try alternatives
DRIVE = dict(dcc=47e-9, drtop=100e3, drbot=5.6e3, drstop=47e3, drs=1.5e3, dcs=0.68e-6, dcd=470e-12)
# SAG parts (v0.5), as SagParts in the engine
SAG = dict(law=2.0, reff=20.0, ra=33e3, rr=100e3, c=1e-6, kl=0.5, kp=22e3 / (2 * 30e3), dmax=9.0)
# CLIP parts (v0.5), as ClipParts in the engine; the drive and level-hold digital pots follow the engine's law, from its G3 table
CLIP = dict(rf=100e3, cf=2.2e-9, rs=4.7e3, rout=6.2e3, vsat=13.5, vl=1.8, x10=2.5, m10lo=1.5, m10hi=4.0, llo=0.05, lhi=0.4, gmax=214)
def g3_table():
    import re
    src = open(os.path.join(H, "../../source/dsp/UH20Engine.h")).read()
    body = src[src.index("G3L[11][11] = {"):]; body = body[:body.index("};")]
    return [[float(x) for x in re.findall(r"[0-9.]+", row)] for row in re.findall(r"\{([^{}]*)\}", body)]
def clip_law(clip, volume, drive):
    c = CLIP; t = g3_table(); v = min(max(volume, 0), 10); d = min(max(drive, 0), 10); i = min(int(d), 9); j = min(int(v), 9); a = d - i; b = v - j
    L = math.exp((1 - a) * ((1 - b) * math.log(t[i][j]) + b * math.log(t[i][j + 1])) + a * ((1 - b) * math.log(t[i + 1][j]) + b * math.log(t[i + 1][j + 1])))
    x = min(max(clip / 10, 0), 1); G = min(max(c["x10"] * x * c["vl"] / L, 1), c["gmax"])
    s = min(max(math.log(L / c["llo"]) / math.log(c["lhi"] / c["llo"]), 0), 1); m = 1 + (c["m10lo"] + (c["m10hi"] - c["m10lo"]) * s - 1) * x
    return G, m
def clip_stage(jub, volume, drive):
    c = CLIP; G, m = clip_law(jub, volume, drive); rg = c["rf"] / (G - 1) if G > 1 else 1e12
    return f"""* CLIP (v0.5): G3 -> OPA2134 drive stage, Rf {c['rf']:.3g} || Cf {c['cf']:.3g} over the gain digital pot ({rg:.6g}: G = {G:.4f} for a {c['x10'] * min(max(jub / 10, 0), 1):.3f} x
*   overdrive of a medium pick at this LAUT / ANTRIEB) -> Rs {c['rs']:.3g} -> two red LEDs in series (+) / one red LED (-) -> buffer
*   -> the same network upside down (Rf || Cf over the second digital pot: 1 / G(s)) -> x{m:.4f} -> Rout {c['rout']:.3g} -> Q3's gate
ECL oa 0 g3 cin 1e5
BCL co 0 V=max(min(V(oa),{c['vsat']:g}),-{c['vsat']:g})
RCF co cin {c['rf']:.6g}
CCF co cin {c['cf']:.6g}
RCG cin 0 {rg:.6g}
RCS co cl {c['rs']:.6g}
DC1 cl cl2 LED
DC2 cl2 0 LED
DC3 0 cl LED
BCB cb 0 V=V(cl)
RCI cb ci {c['rf']:.6g}
CCI cb ci {c['cf']:.6g}
RCJ ci 0 {rg:.6g}
BCO cq 0 V={m:.9g}*V(ci)
RCO cq g3c {c['rout']:.6g}"""
def presence_cut(pres):
    """Presence's lower half (v0.5): gang B (100k, audio law) is the pair's 100k gate resistor, 4.7 nF from the gate to its wiper"""
    tc = min(max((5 - 10 * pres) / 5, 0), 1)
    if tc <= 0: return "RL1 lg1 0 100k"
    lo = min(max(audioLaw(1 - tc), 0.0005), 0.9995)
    return f"* PRESENCE below 5: gang B wiper at {lo:.4f} of its track from ground\nRL1A lg1 pw {100e3*(1-lo):.6g}\nRL1B pw 0 {100e3*lo:.6g}\nCPW lg1 pw 4.7n"
def drive_stage(dv, kn):
    d = {k: kn.get(k, v) for k, v in DRIVE.items()}
    return f"""* DRIVE: Q1 follower -> 1k -> {d['dcc']:.3g} -> {d['drtop']:.3g} -> 100k log pot ({d['drbot']:.3g} below) -> {d['drstop']:.3g} gate stopper
*   -> cascaded J201 (68k || {d['dcd']:.3g}, {d['drs']:.3g} || {d['dcs']:.3g}) -> its follower
RDS b1 dn0 1k
CDR dn0 dtop {d['dcc']:.6g}
RTOP dtop dp {d['drtop']:.6g}
RP1 dp dw {100e3*(1-dv):.6g}
RP2 dw dbot {100e3*dv:.6g}
RBOT dbot 0 {d['drbot']:.6g}
RSTOP dw dg {d['drstop']:.6g}
JD dq dg sd J201
RDQ dd dq 68k
CDQ dd dq {d['dcd']:.6g}
RSQ sd 0 {d['drs']:.6g}
CSQ sd 0 {d['dcs']:.6g}
BBUFD bd 0 V=max(min(V(dq),17.98),0.02)
RTH1 bd d1b 6.8k"""
def netlist(amp, kn, out):
    t = min(max(kn["treble"] / 10, 0.0004), 0.9996); b = max(bassLaw(kn["bass"] / 10), 0.0004); m = max(middleLaw(kn["middle"] / 10), 0.004)
    vv = min(max(levelLaw(kn["volume"] / 10), 0.0005), 0.9995); ma = min(max(levelLaw(kn["master"] / 10), 0.0005), 0.9995)
    jub = kn["jubilee"]; con = jub >= 0.05
    dr = kn.get("drive", 0); don = dr >= 0.05; dv = min(max(levelLaw(dr / 10), 0.0005), 0.9995)
    pres = min(max(kn["presence"] / 10, 0), 1); rail = 31.1 - 0.9 - 0.05 * 0.3 * 3 - 3.0
    VT = 0.025852; isled = 0.01 / math.exp(1.8 / (2 * VT))
    return f"""* UH-20 RHYTHM + power section (generated by rhythm.py)
.include {H}/j201.lib
.model LED D(IS={isled:.6e} N=2)
VDD dd 0 DC 18
{"VP vp 0 DC 15" + chr(10) + "VN vn 0 DC -15" if kn.get("sag", 0) < 0.05 else f"BVP vp 0 V=15-{SAG['kp'] * SAG['kl']:.9g}*V(dsg)" + chr(10) + f"BVN vn 0 V=-15+{SAG['kl']:g}*V(dsg)"}
{"VIN in 0 SIN(0 " + str(amp) + " " + str(kn.get("freq", 220)) + ")" if kn.get("burst", 1) == 1 else f"BIN in 0 V={amp}*sin(2*pi*{kn.get('freq', 220)}*time)*(1+{kn['burst'] - 1}*(time<0.1))"}
* Q1: 1k stopper, 1M leak; source 3.3k then 1.5k || 0.68u
RIN in g1 1k
RLK g1 0 1Meg
J1 d1 g1 s1 J201
RD1 dd d1 68k
RS1 s1 m1 3.3k
RS1B m1 0 1.5k
CS1 m1 0 0.68u
* drain -> rail-to-rail follower -> 6.8k (68k/10) -> 470 -> A -> Mark III stack (every R /10, every C x10)
BBUF1 b1 0 V=max(min(V(d1),17.98),0.02)
{drive_stage(dv, kn) if don else "RTH1 b1 d1b 6.8k"}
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
C2 vw g2 220n
RG2 g2 0 100k
* Q2: 47k / 2.2k || 22u -> 22n -> 100k / 6.8k
J2 d2 g2 s2 J201
RD2 dd d2 47k
RS2 s2 0 2.2k
CS2 s2 0 22u
C3 d2 a3 22n
R3 a3 g3 100k
R3B g3 0 6.8k
{clip_stage(jub, kn["volume"], kn.get("drive", 0)) if con else ""}
* Q3: 47k / 2.2k || 22u -> 100n -> 47k -> Master 1M log -> 0.1u -> LTP gate (1M)
J3 d3 {"g3c" if con else "g3"} s3 J201
RD3 dd d3 47k
RS3 s3 0 2.2k
CS3 s3 0 22u
BBUF3 b3 0 V=max(min(V(d3),17.98),0.02)
RTH3 b3 d3b 4.7k
C4 d3b a4 1u
R4 a4 mw 4.7k
RM1 mw mv {100e3*(1-ma):.6g}
RM2 mv 0 {100e3*ma:.6g}
C5 mv lg1 1u
{presence_cut(pres)}
{power(pres, rail, kn)}.tran 2.6u 0.5 {kn.get("tstart", 0.3)} 2.6u
.control
run
wrdata {out} v({'dq' if don else 'd1'}) v(d3) v(pb) v(out)
.endc
.end
"""
if __name__ == "__main__":
    amp = float(sys.argv[1]); kn = dict(volume=5, treble=3, middle=7, bass=5, presence=5, jubilee=float(sys.argv[2]), master=6.5, drive=0)
    for a in sys.argv[3:]: k, v = a.split("="); kn[k] = v if k == "supply" else float(v)
    out = os.path.abspath(f"rhythm_{amp}_{kn['jubilee']}_d{kn['drive']}_b{kn.get('burst', 1)}_s{kn.get('sag', 0)}.txt"); cir = out[:-4] + ".cir"; open(cir, "w").write(netlist(amp, kn, out))
    subprocess.run(["ngspice", "-b", cir], capture_output=True); print(out)
