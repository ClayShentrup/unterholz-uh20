#!/usr/bin/env python3
"""lm3886_stability.py [old=1]: the LM3886 stage's stability in ngspice, on rhythm.L_PARTS (old=1: the values before 2026-12-24).
The chip: a dominant pole (115 dB, 8 or 2 MHz) and its excess phase read three ways (one pole at 2.73 MHz with 43.5 ns; two at 3.3 MHz and
one at 21 MHz; the same x 2/3), an output resistance of 0.2 / 1 / 3 ohm (not on SNAS091C), 5 or 20 pF between its inputs. The loop is
opened at the chip's own controlled source, so what comes back is the whole return ratio. The parts: typical, and four stacks of 1.45 %
resistors (1 % and 100 ppm/K to 70 C) and 1.3 % CNC at the signs that hurt. The loads, behind the coil and beside the Zobel: open, 4 / 8 / 16 ohm, the
speaker model at 4 / 8 / 16 ohm, each cabinet on 10 m and 30 m of cable, 8 ohm || 100 nF. FAIL: under 45 degrees of phase margin at the
typical parts, 40 stacked, more than one crossing, or a small step's overshoot over 40 % (what 40 degrees alone gives is 25 %; the rest is the load's).
SPDX-License-Identifier: AGPL-3.0-or-later"""
import itertools, os, sys
import scratch
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "spice"))
import ngrun, rhythm
P = dict(rhythm.L_PARTS)
if "old=1" in sys.argv[1:]: P.update(rlf=4.42e3, rlg=2.0e3, rc=750, cc=7.5e-9)
EX = {"1 pole + delay": 1, "3 poles": 2, "3 poles x 2/3": 3}
SP = lambda k, n, m: f"RS{m} {n} {m}1 {6.4 * k:g}\nLS{m} {m}1 {m}2 {0.6e-3 * k:g}\nRE{m} {m}2 0 {53 * k:g}\nLC{m} {m}2 0 {19.9e-3 * k:g}\nCM{m} {m}2 0 {176e-6 / k:g}\n"
CAB = lambda k, m: f"RW1 spk w1 {0.013 * m:g}\nLW1 w1 cab {0.6e-6 * m:g}\nCW1 cab 0 {50e-12 * m:g}\n" + SP(k, "cab", "q")
LOADS = {"open": "", "4 ohm": "RL spk 0 4\n", "8 ohm": "RL spk 0 8\n", "16 ohm": "RL spk 0 16\n", "8 ohm || 100 nF": "RL spk 0 8\nCLX spk 0 100n\n", "8 ohm || 1 nF": "RL spk 0 8\nCLX spk 0 1n\n",
         **{f"{int(8 * k)} ohm cabinet": SP(k, "spk", "q") for k in (.5, 1, 2)}, **{f"{int(8 * k)} ohm cabinet, {m} m": CAB(k, m) for k in (.5, 1, 2) for m in (10, 30)}}
TOL = {"typical": (1, 1, 1, 1, 1), "stack 1": (.9855, .9855, .9855, .9855, .987), "stack 2": (1.0145, .9855, .9855, .9855, .987), "stack 3": (.9855, 1.0145, 1.0145, .9855, .987), "stack 4": (.9855, 1.0145, 1.0145, 1.0145, 1.013)}


def chip(ex, closed):
    src = "V(kb)-V(lfm)" if closed else "V(tst)"; p = {1: "43.5n", 2: (3.3e6, 21e6), 3: (2.2e6, 14e6)}[ex]
    t = f"BA0 0 a0 I=562341*1e-6*({src})\nRA0 a0 0 1Meg\nCA0 a0 0 {{562341/(2*3.14159265*1Meg*GBW)}}\nEA1 b0 0 a0 0 1\n"
    if ex == 1: return t + "RP1 b0 b1 1k\nCP1 b1 0 58.298p\nEP1 b1d 0 b1 0 1\nTD1 b1d 0 b2 0 Z0=50 TD=43.5n\nRTD b2 0 50\nEO oi 0 b2 0 1\n".replace("EP1 b1d 0 b1 0 1", "EP1 b1s 0 b1 0 2\nRTS b1s b1d 50")
    c = lambda f: 1 / (2 * np.pi * 1e3 * f)
    return t + f"RP1 b0 b1 1k\nCP1 b1 0 {c(p[0]):.6g}\nEP1 c1 0 b1 0 1\nRP2 c1 c2 1k\nCP2 c2 0 {c(p[0]):.6g}\nEP2 d1 0 c2 0 1\nRP3 d1 d2 1k\nCP3 d2 0 {c(p[1]):.6g}\nEO oi 0 d2 0 1\n"


def net(ex, load, closed):
    v = "VIN ko 0 PULSE(-0.03 0.03 5u 100n 100n 100u 200u)" if closed else "VIN ko 0 0\nVT tst 0 AC 1"
    return (f"* the LM3886 stage, {'closed, a small step' if closed else 'the loop open at the chip'}\n.param GBW=8Meg\n{v}\nRLP ko kb {P['rb']:g}\nRNC kb nca {P['rc']:g}\nCNC nca lfm {P['cc']:g}\nCIN kb lfm 20p\n"
            f"RLF out lfm {P['rlf']:g}\nRLG lfm lfc {P['rlg']:g}\nCLG lfc 0 {P['clg']:g}\n" + chip(ex, closed) + "RO oi out 1\n"
            f"RZB out zb 2.7\nCZB zb 0 100n\nLOC out spk 0.7u\nRLOC out spk 10\nRLD spk 0 470\n" + LOADS[load])


def main():
    d = scratch.folder(prefix="lm3886_stability_"); bad = 0; worst = {"typical": (999, ""), "stacked": (999, "")}; rows = {}; stamp = ""
    base = [P["rlf"], P["rlg"], P["rb"], P["rc"], P["cc"]]
    for (en, ex), load in itertools.product(EX.items(), LOADS):
        cs = list(itertools.product((8e6, 2e6), (.2, 1, 3), (5e-12, 20e-12), TOL)); c = [".control", "set wr_singlescale", "set wr_vecnames=0"]
        for i, (g, ro, cin, tol) in enumerate(cs):
            for nm, b, k in zip(("RLF", "RLG", "RLP", "RNC", "CNC"), base, TOL[tol]): c.append(f"alter {nm} = {b * k:.8g}")
            c += [f"alter CA0 = {562341 / (2 * np.pi * 1e6 * g):.8g}", f"alter RO = {ro:g}", f"alter CIN = {cin:g}", "ac dec 60 1k 50Meg", "let t=v(lfm)-v(kb)", f"wrdata r{i}.txt real(t) imag(t)"]
        open(d + "/x.cir", "w").write(net(ex, load, False).replace("{562341/(2*3.14159265*1Meg*GBW)}", "1n") + "\n".join(c + [".endc", ".end"]) + "\n")
        cwd = os.getcwd(); os.chdir(d); r = ngrun.run("x.cir", nice=10, quiet=True); os.chdir(cwd); stamp = r.ngrun_stamp
        for i, (g, ro, cin, tol) in enumerate(cs):
            D = np.loadtxt(f"{d}/r{i}.txt"); T = D[:, 1] + 1j * D[:, 2]; os.remove(f"{d}/r{i}.txt"); lm = np.log10(abs(T)); ph = np.degrees(np.unwrap(np.angle(T))); x = np.flatnonzero(lm[:-1] * lm[1:] <= 0)
            pm = min(180 + ph[j] + (ph[j + 1] - ph[j]) * lm[j] / (lm[j] - lm[j + 1]) for j in x); k = "typical" if tol == "typical" else "stacked"
            w = (pm, f"{load}, {en}, {g / 1e6:g} MHz, Ro {ro:g}, {cin * 1e12:g} pF, {tol}, crossing at {D[x[0], 0] / 1e3:.0f} kHz"); worst[k] = min(worst[k], w); rows[load, k] = min(rows.get((load, k), (999, "")), w)
            if len(x) != 1: bad += 1; print(f"FAIL {len(x)} crossings: {w[1]}")
    over = {}
    for load in LOADS:
        c = [".control", "set wr_singlescale", "set wr_vecnames=0"]; cs = list(itertools.product((8e6, 2e6), (.2, 3)))
        for i, (g, ro) in enumerate(cs): c += [f"alter CA0 = {562341 / (2 * np.pi * 1e6 * g):.8g}", f"alter RO = {ro:g}", "tran 20n 100u 0 20n", f"wrdata s{i}.txt v(out)"]
        open(d + "/y.cir", "w").write(net(3, load, True).replace("{562341/(2*3.14159265*1Meg*GBW)}", "1n") + "\n".join(c + [".endc", ".end"]) + "\n")
        cwd = os.getcwd(); os.chdir(d); ngrun.run("y.cir", nice=10, quiet=True); os.chdir(cwd)
        for i, (g, ro) in enumerate(cs):
            D = np.loadtxt(f"{d}/s{i}.txt"); t, y = D[:, 0], D[:, 1]; e = y[(t > 90e-6) & (t < 100e-6)].mean(); a = y[t < 4e-6].mean(); o = (y.max() - e) / (e - a); late = np.ptp(y[(t > 60e-6) & (t < 100e-6)]) / (e - a); over[load] = max(over.get(load, (0, 0, "")), (o, late, f"{g / 1e6:g} MHz, Ro {ro:g}"))
    print("STAMP " + stamp.replace("STAMP ", ""))
    for load in LOADS:
        a, b, o = rows[load, "typical"], rows[load, "stacked"], over[load]; ok = a[0] >= 45 and b[0] >= 40 and o[0] <= .4; bad += not ok
        print(f"{'PASS' if ok else 'FAIL'} {load:22s} phase margin {a[0]:.1f} deg typical, {b[0]:.1f} stacked; a small step overshoots {100 * o[0]:.0f} % ({o[2]}), {100 * o[1]:.2f} % p-p left after 55 us")
    for k, v in worst.items(): print(f"worst {k}: {v[0]:.1f} deg: {v[1]}")
    print(f"lm3886_stability: RLF {P['rlf']:g} RLG {P['rlg']:g} RLP {P['rb']:g} RNC {P['rc']:g} CNC {P['cc'] * 1e9:g} nF, {len(LOADS)} loads: {bad} FAIL"); return bad > 0


if __name__ == "__main__": sys.exit(main())
