"""cut_cycle.py (2026-12-25): the speaker switch's cut at the WORST point of the note's cycle. A loss of the mains catches a note at any point of its cycle, and what the output chip still settles
through when the switch opens depends on that point; one run shows one point, and a low figure there can be a zero crossing. So the note is moved over one whole cycle and the worst decides.

What runs again is the power section alone, cut out of the row's own deck (every element reached from START without passing a node of BOUND), driven by the row's own rails and shunt gates and by its own
note, moved in N steps. Then the switch's own parts are replayed at each step (mute_tail.py) with the gate the row recorded, and the cut read as mute_tail reads it: above 500 Hz, from 6 ms after the
drive stops, against the playing peak. Step 0 is the row itself, and shows how good the replay is. The row
is void (2026-12-27) if step 0 misses the row's own output by more than 1 mV in the band and the time the cut is read in (above 500 Hz, from 6 ms after the drive stops): -85 dB of a 17 V peak, 30 dB
under the cut's limit; or by more than 1 mV at any frequency while the switch opens (its gate from 4.5 V to 1 V), because an opening switch turns a slow offset into an edge. The largest error at any
frequency from 12 ms after the trip is printed, not judged. (Until then: 10 mV at any frequency from 12 ms on. A clipped note leaves a slow offset of about 10 mV there, which no cut can hold.)
Only step 0 has a row to be compared with; the other steps are not proven to 1 mV. They count on a bound: even if all that
their slow parts differ by as the switch begins to open were error, and all of it went into the edge, the worst cut must stay under the limit. The bound is printed, and over the limit the row is void.
plants=1: the same with faults planted in the replay, which must come out void: the note 20 us late, and the shunts' gates PLANT_G late (20 us there change nothing: those gates take milliseconds).
Limit -55 dB, at the worst step.
The replay's solver runs at reltol 2e-4 (2026-12-27; 1e-3 left 1.07 mV of its own error while the switch opens, over the 1 mV allowed; the cut came out the same, -62.3 dB).

usage: cut_cycle.py RUN after=T [f=1000] [n=10] [plants=1]     RUN: a power_thump.py run folder (its deck in RUN/power_thump/, its probe file RUN/pr.txt or pr.txt.zst); after: when the mains goes
Another amp: change the node names below. SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, glob, shutil, subprocess, tempfile
import numpy as np
from scipy import signal
from scipy.signal import lfilter
from scipy.interpolate import Akima1DInterpolator
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "../spice")]
import ngrun, mute_tail as m
START = "mw"; BOUND = set("0 rp rn rph rnh vcc15 vee15 dd vp vn lmm gb3 gb3x b3s prdc jkd prfl prfq prfb prfc".split()); SKIP = ("XSPK", "RTH3")   # the switch and the source resistor are put back by hand
GIVEN = ("rp", "rn", "vcc15", "vee15", "dd", "vp", "vn", "lmm", "gb3", "gb3x"); CHIP = "lmm"; DRIVE, OUT, SPK, TRIP = "d3b", "out", "spk", "p1t"      # DRIVE sits behind RTH, and couples into START through CC
RTH, CC = 4700.0, 1e-6; LIMIT, SAME, PLANT_G = -55.0, 1e-3, 2e-3; H, LEAD, SPAN = 2.5e-6, 1.55, 0.13
PINS = dict(R=2, C=2, L=2, D=2, V=2, I=2, Q=3, J=3, M=4, E=4, G=4, F=2, H=2)


def elements(text):
    L, sub, last = [], 0, False
    for l in text.splitlines():
        lo = l.lower()
        if lo.startswith(".control"): break
        if lo.startswith(".subckt"): sub += 1
        if sub or not l.strip() or l[0] in "*.":
            if lo.startswith(".ends"): sub -= 1
            if l[:1] != "*": last = False
        elif l[0] == "+":
            if last: L[-1] += " " + l[1:]
        else: L.append(l); last = True
    return L if L[0][0].upper() in PINS else L[1:]   # the first line of a deck is its title


def nodes(l):
    w = l.split(); k = w[0][0].upper()
    if k == "B": return set(w[1:3]) | {x for g in re.findall(r"\bV\(([^)]*)\)", l, re.I) for x in re.split(r"\s*,\s*", g)}
    if k == "X": return set([x for x in w[1:] if "=" not in x and x.lower() != "params:"][:-1])
    return set(w[1:1 + PINS[k]])


def models(text):
    out, sub, use = [], 0, False
    for l in text.splitlines():
        lo = l.lower(); sub += lo.startswith(".subckt")
        if lo.startswith(".control"): break
        if sub or lo.startswith((".model", ".include", ".temp", ".options temp", ".param")): out.append(l); use = True
        elif l.startswith("+") and use: out.append(l)
        else: use = False
        sub -= lo.startswith(".ends")
    return out


def columns(run, text, names, a, b):
    w = next(l for l in text.splitlines() if l.startswith("wrdata") and "/pr.txt " in l).split()[2:]; alt = {"g": "v(xspk.g)", "s": "v(xspk.s)"}
    ix = [2 + w.index(alt.get(n, f"v({n})")) for n in names]; f = run + "/pr.txt"; cat = f"cat '{f}'" if os.path.exists(f) else f"zstd -dc '{f}.zst'"
    p = subprocess.Popen(["bash", "-c", f"set -o pipefail; {cat} | awk 'NF=={len(w) + 1} && $1>={a} && $1<={b} {{print $1," + ",".join(f"${i}" for i in ix) + "}'"], stdout=subprocess.PIPE, text=True)
    d = np.loadtxt(p.stdout)
    if p.wait() or not len(d): raise SystemExit(f"cut_cycle: {run} has no probe file that can be read: NO RESULT")
    return d[:, 0], {n: d[:, i + 1] for i, n in enumerate(names)}


def moved(run, T0, f, N, event, late=(0.0, 0.0)):
    """the power section with the note moved over one cycle in N steps: (deck, time, the event's time, the row's own traces, the output at each step). event(traces, time): the samples at which it has come.
    late: a planted fault, s: the note and the shunts' gates later than the row's"""
    run = run.rstrip("/"); deck = f"{run}/power_thump/{os.path.basename(run)}.cir"; text = open(deck).read()
    t, q = columns(run, text, list(GIVEN) + [DRIVE, START, OUT, TRIP, "g", "s"], T0 - LEAD, T0 + SPAN + .08)
    hit = np.flatnonzero(event(q) & (t > T0))
    if not len(hit): raise SystemExit(f"cut_cycle: {run}: the event never comes: NO RESULT")
    T = t[hit[0]]; u = np.arange(t[0], T + SPAN, H); tu, ku = np.unique(t, return_index=True)
    g = {n: Akima1DInterpolator(tu, x[ku])(u) if n in (DRIVE, START, OUT) else np.interp(u, t, x) for n, x in q.items()}   # straight lines between points 20 us apart are 0.2 % short on a 1 kHz sine
    # the source behind RTH: DRIVE plus RTH times the current through CC into START; past the trip it is the last whole cycle, repeated
    x = g[DRIVE] - g[START]; a = H / (RTH * CC); src = g[DRIVE] + x - lfilter([a], [1, a - 1], x, zi=[(1 - a) * float(np.mean(x[:400]))])[0]
    i0 = np.searchsorted(u, T - 1.5e-3); per = int(round(1 / f / H)); ext = np.r_[src[:i0], np.resize(src[i0 - per:i0], len(u) + 2 * per - i0)]
    m0 = float(np.mean(ext[:400])); n0 = int(.02 / H); ramp = np.r_[.5 - .5 * np.cos(np.pi * np.arange(n0) / n0), np.ones(len(u) - n0)]
    E = elements(text); seen = {START}; keep = []; more = True
    while more:
        more = False
        for l in E:
            if l not in keep and l.split()[0] not in SKIP and nodes(l) & (seen - BOUND): keep.append(l); seen |= nodes(l); more = True
    up = np.clip((u - u[0]) / .02, 0, 1)      # (2026-12-25) every supply comes up from 0 V, as in the amp, the chip off until they stand: at once, the solver finds no resting point. Step 0 shows what is left of the start
    for n in GIVEN: g[n] = g[n] * (up == 1 if n == CHIP else up)
    ext = np.r_[np.full(int(round(late[0] / H)), ext[0]), ext]; kg = int(round(late[1] / H))
    for n in ("gb3", "gb3x"): g[n] = np.r_[np.full(kg, g[n][0]), g[n]][:len(u)]
    need = [n for n in GIVEN if n in seen]; d = tempfile.mkdtemp(prefix="cut_cycle_"); outs = []
    try:
        for n in need: j = np.r_[0:len(u):8, len(u) - 1]; np.savetxt(f"{d}/{n}.txt", np.c_[u[j] - u[0], g[n][j]], fmt="%.9g")
        feed = "".join(f'A{n} %v([{n}]) fs_{n}\n.model fs_{n} filesource (file="{d}/{n}.txt" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)\n' for n in need + ["b3s"])
        open(d + "/s.cir", "w").write("* the power section\n" + "\n".join(models(text) + keep) + f"\nRTH3 b3s {DRIVE} {RTH:g}\nRSW {OUT} {SPK} 2m\n" + feed + f".options method=gear reltol=2e-4 abstol=1e-10\n.tran 10u {u[-1] - u[0] - 1e-5:.7g} 0 10u\n.control\n"
                                      f"save v({OUT})\nrun\nset wr_singlescale\nwrdata {d}/o.txt v({OUT})\n.endc\n.end\n")
        for s in range(N):
            np.savetxt(d + "/b3s.txt", np.c_[u - u[0], m0 + (ext[int(round(s * per / N)):][:len(u)] - m0) * ramp], fmt="%.9g")
            ngrun.run(d + "/s.cir", nice=10, quiet=True); r = np.loadtxt(d + "/o.txt"); outs.append(np.interp(u - u[0], r[:, 0], r[:, 1]))
    finally: shutil.rmtree(d, ignore_errors=True)
    return deck, u, T, g, outs


def quality(u, T, g, o):
    """how well a replayed output repeats the row's own, V: (above 500 Hz where the cut is read, at any frequency while the switch opens, at any frequency from 12 ms after the trip, when it begins to open)"""
    e = o - g[OUT]; hp = signal.sosfiltfilt(signal.butter(2, 500, "highpass", fs=1 / H, output="sos"), e); w = g["g"] - g["s"]; late = (u > T + .012) & (u < u[-1] - 1e-3)
    top = np.abs(g[OUT][u < T - .001]).max(); z = u[np.flatnonzero((np.abs(g[OUT]) > .2 * top) & (u < T + .02))[-1]]; k = (u > z + m.TCUT) & (u < u[-1] - 1e-3)
    a = np.flatnonzero(late & (w < 4.5)); b = np.flatnonzero(late & (w < 1))
    if not len(a) or not len(b): raise SystemExit("cut_cycle: the switch does not open in the window: NO RESULT")
    return np.abs(hp[k]).max(), np.abs(e[a[0]:b[0] + 1]).max(), np.abs(e[late]).max(), a[0]


def main(run, T0, f=1000.0, N=10, plants=0):
    run = run.rstrip("/"); name = os.path.basename(run); trip = lambda q: q[TRIP] < -7
    say = lambda q: f"above 500 Hz, where the cut is read, within {q[0] * 1e3:.2f} mV; while the switch opens, at any frequency, within {q[1] * 1e3:.2f} mV (each at most {SAME * 1e3:g}); at any frequency from 12 ms on {q[2] * 1e3:.1f} mV"
    if plants:
        miss = 0
        for l, late in (("the note 20 us late", (20e-6, 0.0)), (f"the shunts' gates {PLANT_G * 1e3:g} ms late", (0.0, PLANT_G))):
            _, u, T, g, o = moved(run, T0, f, 1, trip, late); q = quality(u, T, g, o[0]); void = max(q[:2]) > SAME; miss += not void; print(f"  {'PASS' if void else 'FAIL'}  control, {l}: {'VOID' if void else 'taken for good'}; {say(q)}")
        print(f"cut_cycle: {name}: {miss} of 2 planted faults not caught"); return int(miss > 0)
    deck, u, T, g, outs = moved(run, T0, f, N, trip); q = quality(u, T, g, outs[0]); per = int(round(1 / f / H)); slow = [float(np.mean(o[q[3]:q[3] + per])) for o in outs]
    tt = np.arange(u[0] - T, u[-1] - T - 1e-4, 1 / m.FS); I = lambda y: np.interp(tt, u - T, y); rec = I(g[OUT]); gate = I(g["g"] - g["s"])
    top = np.abs(rec[tt < -.001]).max(); z = tt[np.flatnonzero((np.abs(rec) > .2 * top) & (tt < .02))[-1]]; hp = signal.butter(2, 500, "highpass", fs=m.FS, output="sos"); s = tt > -.01; k = (tt[s] > z + m.TCUT) & (tt[s] < z + .14); cut = []
    for o in outs:
        o = I(o); lk, _ = m.leakage(tt, z, o, f); h = np.abs(signal.sosfiltfilt(hp, m.replay(deck, tt[s], (o - lk)[s], gate[s], tt[s][0]))); cut.append(20 * np.log10(h[k].max() / top))
    fell = np.flatnonzero((tt > 0) & (gate < 1)); w = int(np.argmax(cut)); bad = max(cut) > LIMIT; void = max(q[:2]) > SAME; span = max(slow) - min(slow); bound = 20 * np.log10(10 ** (max(cut) / 20) + span / top); loose = bound > LIMIT
    print(f"{name}: the switch begins to open {(u[q[3]] - T) * 1e3:.1f} ms after the trip and is open at {tt[fell[0]] * 1e3:.1f} ms; step 0 repeats the row's own output: {say(q)}")
    print("  the output's slow part as the switch begins to open, mV, step by step: " + " ".join(f"{x * 1e3:.1f}" for x in slow) + f" (the row's own {float(np.mean(g[OUT][q[3]:q[3] + per])) * 1e3:.1f})")
    if N > 1: print(f"  only step 0 has a recorded row to repeat; the other {N - 1} are not proven to 1 mV. If all of the {span * 1e3:.1f} mV their slow parts differ by were error, and all of it went into the edge, the worst cut would be {bound:.1f} dB ({10 ** (bound / 20) * top * 1e3:.0f} mV on {top:.1f} V): {'over' if loose else 'under'} the limit")
    print("  cut above 500 Hz over the cycle, dB: " + " ".join(f"{c:.1f}" for c in cut))
    print(f"cut_cycle: {name}: worst {cut[w]:.1f} dB (step {w} of {N}), best {min(cut):.1f}, limit {LIMIT:.0f}: " + ("VOID, step 0 does not repeat the row" if void else "VOID, the bound for the other steps is over the limit" if loose and not bad else "FAIL" if bad else "PASS"))
    return int(void or bad or loose)


if __name__ == "__main__":
    K = dict(x.split("=", 1) for x in sys.argv[2:] if "=" in x)
    if len(sys.argv) < 3 or "after" not in K or set(K) - {"after", "f", "n", "plants"}: raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], float(K["after"]), float(K.get("f", 1000)), int(K.get("n", 10)), int(K.get("plants", 0))))
