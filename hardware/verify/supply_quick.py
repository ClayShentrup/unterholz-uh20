"""Every row of the power table through the supply alone, before any whole-amp run: about a minute for all of them. The supply is supply.py's own
(transformer, bridge, reservoirs, hold-ups, named corners); the amp is its rest currents and a square-wave speaker current. Run it whenever the supply,
a reservoir or a sense changes (DESIGN.md, "The hold-ups on their own rectifiers").

For each row, at its corner: how far every supply that P1 senses stands over that sense's level in steady play (a loud row: 1.5 V; with the level at its
high corner), and after a 40 ms loss (0.25 V); after a switch-off, which sense trips and when, and the time ratio (from the trip to 11 V on the
LM3886, over the trip to the open switch; 1.25), with the mute at the row's own speed.

What it takes from whole-amp runs: IP, the mean current that a note driven to the limit draws from each rail into 6.4 ohm (the reservoirs' fall in a
loss: 0.345 V/ms on 3760 uF, less the rest load); AFTER, what still loads them from the mute to 11 V (70 to
87 mA in the runs from 20 ms on, the rest the LM3886's last swing); OPEN, the time from the trip to the open
switch. Against the whole-amp runs on this supply (2026-12-25) it reads the trip at 53 ms for 54.4, the ride's room 1.90 V
for 1.89, and the least ratio 1.42 for 1.55: on the safe side.

usage: supply_quick.py [only=REGEX] [levels=1]   levels=1: the hold-up sense's three margins against its level"""
import os, re, sys, shutil, subprocess, tempfile
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "../spice"))
import supply, p1_block
A = dict(a.split("=", 1) for a in sys.argv[1:]); IP = 1.2; AFTER = (0.115, 0.115); MUTE = 2.6e-3
OPEN = {("cold", "veto-hi"): 91.2e-3, ("cold", "veto-lo"): 82.1e-3, ("cold", ""): 86.8e-3, ("hot", "veto-hi"): 89.0e-3, ("hot", "ctd-20"): 84.9e-3, ("hot", ""): 84.9e-3}
LOUD = "res-20,mains108,load-min,wind-hi"; LOW = LOUD + ",p1-low,cgx+10"
ROWS = [("P_steady", "loud", "hot", "res-mix,mains108,load-min,wind-hi,p1-high"), ("P_ride", "ride", "hot", LOUD + ",p1-high"),
        ("P_ch_hi", "off", "cold", LOW + ",veto-hi"), ("P_ch_lo", "off", "cold", LOW + ",veto-lo"), ("P_hh", "off", "hot", LOW + ",veto-hi"), ("P_hh_c", "off", "hot", LOW + ",ctd-20"),
        ("P_early_slow, P_early_fast, P_ledopen", "off", "hot", LOW), ("P_sil_*, P_soft_*, P_collapse", "quiet", "hot", "res-20,mains108,p1-low"),
        ("P_idle_*, P_quick_*", "quiet", "hot", ""), ("P_quick_108", "quiet", "hot", "mains108"), ("P_on132_*, P_quick_132", "quiet", "hot", "mains132"),
        ("P_on132_cold", "quiet", "hot", "res+20,mains132,wind-lo")]


def run(ip, k_reg, loss, T, tm=(1.05, 1.2)):
    """(t, + reservoir, - reservoir, + hold-up, - hold-up), all positive; loss = (start, length); the regulators at k_reg times their current"""
    mp, mn, hp, hn = supply.hold_load(); lm = supply.LM3886_IQ; q = {"max": 85e-3, "low": 42e-3}.get(lm, 50e-3) - 50e-3
    src = supply.transformer(); w = f"(1-min(max((time-{loss[0]:.9g})/10u,0),1)*min(max(({loss[0] + loss[1]:.9g}-time)/10u,0),1))"
    src, n = re.subn(r"(?m)^(BS[AB] ss[ab] 0 V=)(.*)$", lambda m: f"{m[1]}{w}*({m[2]})", src); assert n == 2
    bridge = re.search(r"(?m)^\.model DBR .*$", supply.MODELS)[0]; sq = "tanh(20*sin(2*pi*1000*time))"; e = supply.xfmr()[0] - 3
    d = tempfile.mkdtemp(prefix="supply_quick_")
    try:
        open(d + "/c.cir", "w").write(f"""* the supply alone
{bridge}
{src}RSP sbp rp 1m
RSN rn sbn 1m
{supply.holdup(hp * k_reg, hn * k_reg)}CRP rp 0 {supply.C_MAIN:.6g}
CRN 0 rn {supply.C_MAIN:.6g}
BLP rp 0 I=({2 * ip}*max({sq},0)+{mp + q:.6g})*min(max(V(rp)/10,0),1)
BLN 0 rn I=({2 * ip}*max(-{sq},0)+{mn + q:.6g})*min(max(-V(rn)/10,0),1)
.ic v(rp)={e:.4g} v(rn)={-e:.4g} v(rph)={e:.4g} v(rnh)={-e:.4g}
.options method=gear reltol=1e-4 abstol=1e-8
.save v(rp) v(rn) v(rph) v(rnh)
.tran 20u {T} 1.0 20u uic
.control
run
wrdata {d}/o.txt v(rp) v(rn) v(rph) v(rnh)
.endc
.end
""")
        r = subprocess.run(["ngspice", "-b", d + "/c.cir"], capture_output=True, text=True, timeout=600)
        if not os.path.exists(d + "/o.txt"): raise SystemExit("supply_quick: ngspice gave no result: " + r.stderr[-400:])
        z = np.loadtxt(d + "/o.txt"); assert z[-1, 0] > T - 1e-3, "the run stopped early"
        return z[:, 0], z[:, 1], -z[:, 3], z[:, 5], -z[:, 7]
    finally: shutil.rmtree(d, ignore_errors=True)


NAMES = ("MP", "MM", "HP", "HM"); WHAT = dict(MP="+ reservoir", MM="- reservoir", HP="+ hold-up", HM="- hold-up")


def row(name, kind, prot, corner):
    out = []; bad = []; loud = kind in ("loud", "ride", "off"); names = [c for c in corner.split(",") if c]
    with supply.corner(corner, "max"):
        which = supply.P1_CORNER; nom = p1_block.thresholds(supply.P1_PARAMS); lim = p1_block.corners(supply.P1_PARAMS)
        lev = {s: lim[s][0] if which == "low" else lim[s][1] if which == "high" else nom[s][0] for s in NAMES}
        worst = None
        for ph in ((0.1, 0.2, 0.3) if kind == "ride" else (0.41,)):      # the ride at the worst moments of the mains half-cycle (the rows' own: 0.41)
            T0 = 1.2 + ph / 120; t, *v = run(IP if loud else 0.0, 1.5 if "res-mix" in names else 1.0, (T0, 0.04 if kind == "ride" else 0.4), 1.3 if kind == "ride" else 1.62)
            v = dict(zip(NAMES, v)); k = (t > 1.05) & (t < T0); q = (t > T0) & (t < T0 + 0.055)
            r = {s: float(v[s][q].min() - lev[s]) for s in NAMES}
            if worst is None or min(r.values()) < min(worst.values()): worst = r
        room = {s: float(v[s][k].min() - lev[s]) for s in NAMES}; s0 = min(room, key=room.get); out.append(f"in play {room[s0]:.2f} V over the level ({WHAT[s0]})")
        if room[s0] < (1.5 if which == "high" or not which else 0.5): bad.append("in play")
        if kind == "ride":
            s1 = min(worst, key=worst.get); out.append(f"40 ms loss: {worst[s1]:.2f} V over it ({WHAT[s1]})")
            if worst[s1] < 0.25: bad.append("the ride")
        elif kind == "off":
            hit = {s: float(t[np.argmax((t > T0) & (v[s] < lev[s]))] - T0) for s in NAMES if ((t > T0) & (v[s] < lev[s])).any()}; s1 = min(hit, key=hit.get); tr = hit[s1]
            i = np.searchsorted(t, T0 + tr + MUTE); t11 = tr + MUTE + min((v[s][i] - 11) * supply.C_MAIN / a for s, a in zip(("MP", "MM"), AFTER))
            op = OPEN.get((prot, next((c for c in names if c.startswith(("veto", "ctd"))), "")), OPEN[(prot, "")]); q_ = (t11 - tr) / op
            out.append(f"off: trips at {tr * 1e3:.0f} ms ({WHAT[s1]}), 11 V {(t11 - tr) * 1e3:.0f} ms later, the switch open after {op * 1e3:.0f}: ratio {q_:.2f}")
            if q_ < 1.25: bad.append("the ratio")
    print(("  FAIL  " if bad else "  PASS  ") + f"{name}: " + "; ".join(out) + (f"  <- {', '.join(bad)}" if bad else ""), flush=True); return bool(bad)


def levels():
    """the + hold-up's sense: its three margins against its nominal level (its own corners are +/-0.31 V)"""
    with supply.corner("res-mix,mains108,load-min,wind-hi", "max"):
        S = R = 99.0; ih = supply.hold_load()[2] * 1.5; fall = ih / supply.C_HOLD
        for ph in (0.1, 0.2, 0.3):
            T0 = 1.2 + ph / 120; t, _, _, h, _ = run(IP, 1.5, (T0, 0.04), 1.3); S = min(S, h[(t > 1.05) & (t < T0)].min()); R = min(R, h[(t > T0) & (t < T0 + 0.055)].min())
    f0, _ = p1_block.thresholds(supply.P1_PARAMS)["HP"]; lo, hi = p1_block.corners(supply.P1_PARAMS)["HP"][:2]; F = np.arange(25.0, 27.6, 0.25)
    print(f"the + hold-up at its lowest: {S:.2f} V in steady loud play, {R:.2f} V at the end of a 40 ms loss; the level {f0:.2f} V ({lo:.2f} to {hi:.2f})")
    for n, g in (("steady play, V over the level (1.5)", lambda f: S - f - (hi - f0)), ("40 ms loss, V over the level (0.25)", lambda f: R - f - (hi - f0)),
                 ("the headroom regulator's in - out at the opening", lambda f: f - (f0 - lo) - fall * max(OPEN.values()) - 22.59)):
        print(f"  {n:50s} now {g(f0):5.2f} |" + "".join(f"{g(f):6.2f}" for f in F))
    print(f"  {'at a nominal level of':50s}           |" + "".join(f"{f:6.2f}" for f in F))


if __name__ == "__main__":
    rows = [r for r in ROWS if re.search(A.get("only", ""), r[0])]; n = sum(row(*r) for r in rows)
    if A.get("levels"): levels()
    print(f"supply_quick: {n} FAIL of {len(rows)}; reservoirs {supply.C_MAIN * 1e6:.0f} uF, hold-ups {supply.C_HOLD * 1e6:.0f} uF"); sys.exit(1 if n or not rows else 0)
