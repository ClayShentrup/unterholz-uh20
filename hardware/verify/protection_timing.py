"""protection_timing.py (2026-12-23): the protection's sequences at its corners, on the builder's supply + protection + speaker switch alone
(spice/power.py deck(block=1)): power-on and un-mute, the mains lost at rest / at full power / just after the un-mute, a 40 ms loss that must
be ridden through, and a DC fault. The LM3886's output is a 1 kHz sine clipped at its live rails (full power) or a stuck voltage (fault).
Whole-amp rows (what the speaker gets) are power_thump.py's; this gives each sequence's order and margins, seconds a run.

Events are read from the nodes: TRIP v(p1t) < -7 V; muted gb3 > -3 V (un-muted under -8); the switch closed from VGS 4.5 V, open under 1.0 V;
a rail lost when |reservoir| < 11 V (the LM3886's least supply plus 1 V).
Bars:
  on       the switch closes, the amp un-mutes, in that order, with at least 0.3 s between; nothing re-opens afterwards
  loss*    muted before the switch's VGS leaves 4.5 V; rail lost at least 1.25 x the switch's opening after TRIP (or never in the run)
  ride*    a 40 ms loss: no mute, no opening
  level*   the DC detector ignores 1.93 V and opens the switch on 2.08 V
  fault*   the switch open; the time from the fault to it is printed (compare it before and after a change)
usage: protection_timing.py [cases=on,loss-full,...] [corners=typ,cold-lo,...] [tree=DIR] [out=DIR]
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys
import scratch
import numpy as np
A = dict(a.split("=", 1) for a in sys.argv[1:]); H = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.expanduser(A.get("tree", os.path.join(H, "../.."))), "hardware/spice"); sys.path.insert(0, S); os.chdir(S)
import ngrun, power
LOW = dict(corner="res-20,mains108,load-min,p1-low,cgx+10", lm3886q="max"); LOWR = dict(LOW, corner=LOW["corner"].replace("p1-low", "p1-high").replace("cgx+10", "cgx-10"))
HIGH = dict(corner="res+20,mains132,p1-high,cgx+10", lm3886q="low")
CORNERS = {"typ": ({}, {}), "cold-lo": (LOW, dict(prot="cold", vz="lo")), "cold-hi": (LOW, dict(prot="cold", vz="hi")), "hot-lo": (LOW, dict(prot="hot", vz="lo")),
           "hot-hi": (LOW, dict(prot="hot", vz="hi")), "cold-hi132": (HIGH, dict(prot="cold", vz="hi")), "hot-lo132": (HIGH, dict(prot="hot", vz="lo"))}
CASES = A.get("cases", "on,loss-idle,loss-full,loss-early,ride-idle,ride-full,fault+,fault-,level+,level-").split(",")
OUT = os.path.expanduser(A.get("out", scratch.folder(prefix="ptim_"))); os.makedirs(OUT, exist_ok=True)
COLS = "rp rn prt prh p1t gb3 xspk.g xspk.s spk prqbb prc prdt prb3a out".split()
LEVELS = (1.93, 2.08)   # around the design's 2.004 V: +/-3.7 % holds the grade B references, 0.1 % dividers and the comparators' offset
PH = 0.003417   # the loss at the phase of the cycle the whole-amp rows use


def run(tag, cn, kw, tend, **ev):
    kn = dict(volume=5, treble=4.4, middle=8.2, bass=5.1, presence=5, jubilee=0, master=7.8, drive=0, sag=0); kn.update(cn)
    f = os.path.join(OUT, tag + ".txt"); c = os.path.join(OUT, tag + ".cir")
    n = power.deck(kn, f, rest_v=1.0, block=True, **kw, **ev)
    n = re.sub(r"\.tran [^\n]*", f".tran 50u {tend:g} 0 50u uic", n, count=1); v = " ".join(f"v({x})" for x in COLS)
    n = re.sub(r"\.control\n.*?\.endc", lambda m: f".control\nsave {v}\nrun\nset wr_singlescale\nwrdata {f} {v}\n.endc", n, count=1, flags=re.S)
    open(c, "w").write(n); r = ngrun.run(c, nice=10, quiet=True)
    d = np.loadtxt(f); os.unlink(f); return dict(t=d[:, 0], **{k: d[:, i + 1] for i, k in enumerate(COLS)}, stamp=r.ngrun_stamp)


def first(t, x, a):
    k = np.nonzero((t >= a) & x)[0]; return float(t[k[0]]) if len(k) else None


def ms(x, a): return "never" if x is None else f"{(x - a) * 1e3:.1f} ms"


fails = 0
def row(tag, ok, txt):
    global fails; fails += not ok; print(f"  {'PASS' if ok else 'FAIL'} {tag}: {txt}", flush=True)


for cname in A.get("corners", ",".join(CORNERS)).split(","):
    cn, kw = CORNERS[cname]; un = None; stamp = None
    for case in CASES:
        tag = f"{cname} {case}"; nm = f"{cname}_{case}".replace("+", "p").replace("-", "m")
        T0 = max(7.0, np.ceil(((un or 0) + 0.8) * 60) / 60)   # settled playing: at least 0.8 s after the un-mute, a whole mains cycle
        full = dict(hold=(60.0, 1000.0, T0 - 0.5)) if case.endswith("full") else {}
        if case == "on" or (case == "loss-early" and un is None):
            d = run(nm, cn, kw, 8.0); t = d["t"]; vgs = d["xspk.g"] - d["xspk.s"]
            cl = first(t, vgs > 4.5, 0.0); un = first(t, d["gb3"] < -3, cl or 0.0)
            reop = first(t, vgs < 4.5, (cl or 0) + 0.01) if cl else None; remu = first(t, d["gb3"] > -3, (un or 0) + 0.01) if un else None
            pre = bool(np.any((d["gb3"] < -8) & (t > 0.2) & (t < (cl or 0))))   # let go before the switch had closed
            k = t > 7.8
            row(f"{cname} on", bool(cl and un and un - cl > 0.3 and reop is None and remu is None and not pre),
                f"switch closed {cl if cl is None else round(cl, 3)} s, un-mute {un if un is None else round(un, 3)} s; at 7.9 s prt {np.mean(d['prt'][k]):.2f} V, VGS {np.mean(vgs[k]):.2f} V, rails "
                f"{np.mean(d['rp'][k]):.1f} / {np.mean(d['rn'][k]):.1f} V" + ("; the mute let go with the switch open" if pre else "") + (f"; re-opens {reop:.3f}" if reop else "") + (f"; mutes again {remu:.3f}" if remu else ""))
            stamp = d["stamp"]
            if case == "on": continue
        if case.startswith("loss"):
            a = (un + 0.01 if un else T0) if case == "loss-early" else T0 + PH
            d = run(nm, cn, kw, a + 0.6, toff=a, **(dict(hold=(60.0, 1000.0, 0.5)) if case == "loss-early" else full)); t = d["t"]; vgs = d["xspk.g"] - d["xspk.s"]
            tr = first(t, d["p1t"] < -7, a); mu = first(t, d["gb3"] > -3, a); lv = first(t, vgs < 4.5, a); op = first(t, vgs < 1.0, a)
            rl = first(t, (d["rp"] < 11) | (d["rn"] > -11), a); ref = tr if tr is not None else a
            ratio = (rl - ref) / (op - ref) if rl and op and op > ref else float("inf")
            ok = bool(mu and op and lv and mu < lv and ratio >= 1.25)
            row(tag, ok, f"from the loss: trip {ms(tr, a)}, muted {ms(mu, a)}, switch under 4.5 V {ms(lv, a)}, open {ms(op, a)}, rail at 11 V {ms(rl, a)}: ratio {ratio:.2f} (bar 1.25); prt at the end {d['prt'][-1]:.2f} V")
        elif case.startswith("ride"):
            a = T0 + PH; d = run(nm, cn, kw, a + 0.35, drop=(a, 0.04), **full); t = d["t"]; vgs = d["xspk.g"] - d["xspk.s"]; k = t > a
            tr = first(t, d["p1t"] < -7, a)
            row(tag, bool(tr is None and d["gb3"][k].max() < -8 and vgs[k].min() > 4.5), f"trip {ms(tr, a)}; gb3 max {d['gb3'][k].max():.2f} V, VGS min {vgs[k].min():.2f} V, prt min {d['prt'][k].min():.2f} V, rails min "
                f"{d['rp'][k].min():.2f} / {d['rn'][k].max():.2f} V")
        elif case.startswith("level"):   # the DC detector's trip level: a DC just under it is ignored for 3 s, one just over it opens the switch
            sg = 1.0 if case.endswith("+") else -1.0; got = []
            for v in LEVELS:
                a = T0; d = run(f"{nm}_{v:g}", cn, kw, a + 3.0, fault=(a, sg * v)); t = d["t"]; vgs = d["xspk.g"] - d["xspk.s"]; got.append((v, first(t, vgs < 1.0, a)))
            row(tag, got[0][1] is None and got[1][1] is not None, "; ".join(f"{sg * v:+.2f} V: switch open {ms(op, a)}" for v, op in got))
        elif case.startswith("fault"):
            v = 28.0 if case.endswith("+") else -28.0; a = T0; d = run(nm, cn, kw, a + 0.5, fault=(a, v)); t = d["t"]; vgs = d["xspk.g"] - d["xspk.s"]
            de = first(t, d["prdt"] < -7, a); op = first(t, vgs < 1.0, a); stay = bool(op and vgs[t > op + 0.005].max() < 1.0)
            row(tag, stay, f"{v:+g} V: detector {ms(de, a)}, switch open {ms(op, a)}" + ("" if stay else " (or closes again)"))
        stamp = d["stamp"]
    print(f"  {stamp}", flush=True)
print(f"protection_timing: {fails} FAIL")
sys.exit(1 if fails else 0)
