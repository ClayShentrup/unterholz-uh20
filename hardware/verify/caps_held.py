"""Every capacitor and inductor of the netlist, and where the engine holds it.

A capacitor the engine leaves out by oversight shows up late, as a tilt at 40 Hz or a stage that lets go too soon after a hard pick. This
list closes that: every C and L in the netlist, over all settings in SETS, is either
  HELD   its value and the engine's own source text that carries it; the value must be the netlist's, the text must stand in the engine
  OUT    left out on purpose; its effect is measured here, in the netlist: alone in the small signal (the largest change of any frequency
         from 25 Hz to 16 kHz), and all of them together with hard plucks (level per third octave and the residual)
Anything in neither list, or listed and not in the netlist, is a FAIL. Then the rest voltages, stage by stage: the netlist's operating
point against the engine's.
  caps_held.py [quick]     quick: no plucks (the small signal and the rest voltages only)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [T + "/tools", T + "/hardware/spice"]
os.chdir(T)
import json                     # noqa: E402

import numpy as np              # noqa: E402

import amp_sanity as A          # noqa: E402
import spice_null as SN         # noqa: E402

LIM_AC, LIM_SUM, LIM_BAND, LIM_REST = 0.03, 0.05, 0.05, 0.005      # dB each, dB together, dB with plucks (the null asks for 0.1), V
SETS = {"clean": {}, "lead": dict(volume=10, drive=10, master=10), "clip": dict(volume=10, drive=5, clip=10, sag=10, master=10),
        "low": dict(volume=2, drive=0, bass=0, middle=0, treble=0, presence=0, clip=5), "high": dict(bass=10, middle=10, treble=10, presence=10, sag=5)}
ENG = open("source/dsp/UH20Engine.h").read()
HELD = {
    "CIN": (47e-9, "CIN0 = 47e-9"), "CS1": (0.68e-6, "s.C(1, -1, 0.68e-6)"), "CS1T": (22e-6, "s.C(1, 2, 22e-6)"),
    "CT": (2.5e-9, "n.C(1, 2, 2.5e-9)"), "CB": (1e-6, "n.C(5, 4, 1e-6)"), "CM": (0.47e-6, "n.C(5, 6, 0.47e-6)"),
    "C2A": (15e-9, "BT_CA = 15e-9"), "C2B": (205e-9, "BT_CB = 205e-9"), "C2D": (68e-9, "BT_CD = 68e-9"),
    "CTQ2": (10e-6, "TQ2_C = 10e-6"), "CTQ3": (100e-6, "TQ3_C = 100e-6"),
    "CS2": (22e-6, 's.R(0, -1, 2200); s.C(0, -1, tuneV("Q23CS", 22e-6))'), "CS3": (22e-6, 's.C(0, 1, tuneV("Q23CS", 22e-6)); s.R(1, -1, 2200)'),
    "C3": (22e-9, "n.C(0, 1, 22e-9); n.R(1, 2, 100e3)"), "C4": (1e-6, "n.rs = 4700; n.inj = -1; n.C(0, 1, 1e-6)"),
    "CDDF1": (220e-6, "kdd = 1 / (DD_R * 220e-6 * fs)"), "CDDF2": (220e-6, "dp2 += kdd"), "CDDF3": (220e-6, "dp3 += kdd"),
    "CVPF": (220e-6, "dpp += kdd"), "CVNF": (220e-6, "dpn += kdd"),
    "CDB": (1e-6, "Cc = 5.6e-9 + 0.68e-9, Rsh = 140e3 + 2.0e3, Cblk = 1e-6"), "CDR": (5.6e-9, "Cc = 5.6e-9 + 0.68e-9"), "CDR2": (0.68e-9, "Cc = 5.6e-9 + 0.68e-9"),
    "CDQ": (1e-9, "Rd = 68e3, Cd = 1e-9"), "CCIN": (0.62e-6, "CLIP_CIN = 0.62e-6"), "CBRC": (1e-6, "ctl.rthB) * 1e-6 * fs"), "CCX": (100e-6, "CX = 100e-6"),
    "CRF1": (0.33e-6, "krf = 1 - std::exp(-1 / (1e6 * 0.33e-6 * fs))"), "CRFD": (0.33e-6, "krf = 1 - std::exp(-1 / (1e6 * 0.33e-6 * fs))"),
    "CLIB": (1e-6, "Rsh = 82.5e3, Cblk = 1e-6"), "CLIN": (13.3e-9, "Cin = 13.3e-9"), "CLMC": (1e-6, "LM_CC = 1e-6"), "CLMG": (47e-6, "Cgain = 47e-6"), "CLA": (1e-6, "Rrel = 100e3, Ca = 1e-6"),
    "CK3I": (220e-6, "C3_CINV = 220e-6"), "CK3S2": (68e-6, "C3_C2 = 68e-6"),
    "CTBB": (15e-9, "BS_CB = 15e-9, BS_CC = 22e-9"), "CTBC": (22e-9, "BS_CB = 15e-9, BS_CC = 22e-9"), "CTBG": (4.7e-6, "BS_CTBG = 4.7e-6"), "CTBR": (4.7e-6, "BS_CTBR = 4.7e-6"),
    "CPBK": (22e-6, "PBK_C = 22e-6"), "CP": (1.2e-9, "B_C = 1.2e-9"), "CPR": (0.1e-6, "n.C(1, 2, 0.1e-6)"),
    "CRFA": (0.1e-6, "R = 2.2e6, C = 0.1e-6"), "CCMP": (220e-12, "CCOMP = 220e-12"), "C6": (1e-6, "n.C(0, 1, 1e-6); n.R(1, -1, 47e3)"),
    "CK1": (0.33e-6, "A_SKC = 0.33e-6"), "CK2": (0.33e-6, "A_SKC = 0.33e-6"), "CLG": (100e-6, "A_CLG = 100e-6"), "CNC": (8.2e-9, "A_CNC = 8.2e-9"), "CFB": (1.33e-6, "UH20_FB_DC 1.33e-6"),
    "CRS": (1e-6, "Rr = 100e3, C = 1e-6"), "LSPK": (0.6e-3, "SPK_LE = 0.6e-3"), "LCES": (19.9e-3, "SPK_LCES = 19.9e-3"), "CMES": (176e-6, "SPK_CMES = 176e-6"),
    "CSF": (1e-6, "SAG_TS = 2e-3"), "COUT": (1e-9, "LMP_GBW = 8e6, LMP_SR = 19e6"), "CBLMK": (1e-9, "RAILK, OPA_CSR, OPA_A, 1 / lp.G, OPA_G)"), "CMK": (1e-9, "RAILK, OPA_CSR, OPA_A, 1 / MK_K, OPA_G)"),
}
# left out on purpose: name -> (what the engine has instead, as a factor on the value: 0 taken out, large a node that holds still, small an
# op-amp without its lag; why). An op-amp's macro capacitor (Cxxx from its x node) is found by itself: MACRO
OUT = {
    "CJK": (0, "the jack's 22 pF: the source is ideal, the pickup's load is the guitar's own"),
    "CTQ1": (1e4, "Q1's trimmer node, behind the input's 2.2M: nothing that conducts reaches it"),
    "CBSD": (1e4, "a divider of the 18 V rail, holds still"), "CCSD": (1e4, "a divider of the 18 V rail, holds still"),
    "CLRD": (1e4, "the limiter's reference, holds still"), "CLMR": (1e4, "the makeup's rest, holds still"), "CTHA": (1e4, "the threshold from the knob, holds still while no knob moves"),
    "CB3G": (0, "the soft mute's gates, at rest while the amp plays"), "CB3X": (0, "the soft mute's gates, at rest while the amp plays"),
    "CK3C": (0, "the wiper's follower loop, 220 kHz"),
}
MACRO = (0.1, "an op-amp's own lag")
MARGIN = (0, "a margin capacitor, pF")

SPEC = json.load(open("tests/sanity/uh20.json"))
FAILS = []


def fail(s):
    FAILS.append(s)
    print("FAIL", s)


def value(s):
    m = re.match(r"([-+0-9.eE]+?)(meg|[pnumkf])?f?$", s.strip().lower())
    return float(m[1]) * {None: 1, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "f": 1e-15, "meg": 1e6}[m[2]]


def full(k):
    return {**SPEC.get("fixed", {}), **SPEC["base"], **k}


def parts(net):
    """name -> (node, node, value) of the top level's C and L; a sub-circuit's own as SUB.name"""
    r, sub, net = {}, "", re.sub(r"\n\+", " ", net)
    used = {w for ln in net.splitlines() if ln[:1] in "Xx" and ln[:1] for w in ln.split()[1:]}
    for ln in net.splitlines():
        w = ln.split()
        if not w:
            continue
        if w[0].lower() == ".subckt":
            sub = w[1] + "."
        elif w[0].lower() == ".ends":
            sub = ""
        elif w[0][0] in "CLcl" and len(w) > 3 and (not sub or sub[:-1] in used):
            r[sub + w[0]] = (w[1], w[2], value(w[3]))
    return r


def change(net, how):
    """the netlist with each named part taken out (factor 0) or scaled"""
    for n, f in how.items():
        net, k = re.subn(rf"(?m)^({n} \S+ \S+) (\S+)(.*)$", (lambda m: f"* {m[1]} left out") if not f else (lambda m, f=f: f"{m[1]} {value(m[2]) * f:.6g}{m[3]}"), net)
        assert k == 1, (n, k)
    return net


def spice(net, tail):
    """the netlist as text with its transient replaced; returns the rows it wrote"""
    d = tempfile.mkdtemp(prefix="caps_held_")
    try:
        out = d + "/o.txt"
        n = re.sub(r"(?ms)^\.control.*?^\.endc.*?$", "", net)
        n = re.sub(r"(?m)^\.(tran|end|print|plot|save|four)\b.*$", "", n)
        n = re.sub(r"(?m)^(VIN|BIN) in 0 .*$", "VIN in 0 DC 0 AC 1", n, count=1)
        n = re.sub(r'(?m)^(\.(?:include|lib)) "?([^/"\s][^"\s]*)"?', lambda m: f'{m[1]} "{T}/hardware/spice/{m[2]}"', n)
        open(d + "/c.cir", "w").write(n + "\n.control\n" + tail.replace("OUT", out) + "\nquit\n.endc\n.end\n")
        p = subprocess.run(["ngspice", "-b", "c.cir"], cwd=d, capture_output=True, text=True)
        return (np.loadtxt(out) if os.path.exists(out) else None), p.stdout + p.stderr
    finally:
        shutil.rmtree(d, ignore_errors=True)


def ac(net):
    z, log = spice(net, "ac dec 12 25 16000\nwrdata OUT v(out)")
    if z is None:
        sys.exit("the small signal did not run:\n" + log[-1500:])
    return z[:, 0], 20 * np.log10(np.hypot(z[:, 1], z[:, 2]))


def plucks(fs=48000):
    """four hard chords, .1 s each, at -6 dBFS"""
    t, r = np.arange(int(0.1 * fs)) / fs, [np.zeros(int(A.SPICE_PREROLL_S * fs))]
    for i, f0 in enumerate((82.4, 110.0, 146.8, 246.9)):
        rng = np.random.default_rng(i)
        s = sum(np.sin(2 * np.pi * f0 * m * k * t + rng.uniform(0, 6.28)) * np.exp(-t * (4 + 3 * k)) / k ** 1.3 for m in (1, 1.498, 2) for k in range(1, 13)) * (1 - np.exp(-t / 5e-4))
        s[-240:] *= np.linspace(1, 0, 240)
        r += [0.5 * s / abs(s).max(), np.zeros(480)]
    return np.concatenate(r)


def loud(knobs, how, x):
    g, W = SN._ngspice, tempfile.mkdtemp(prefix="caps_held_")
    tempfile.tempdir = W
    SN._ngspice = lambda net, d, to: g(change(net, how), d, to)
    try:
        return SN.render("uh20", ".", full(knobs), x, 48000, SPEC["spice_null"].get("dt_us", 1.3))
    finally:
        SN._ngspice, tempfile.tempdir = g, None
        shutil.rmtree(W, ignore_errors=True)


REST_CPP = r'''
#define private public
#include "dsp/UH20Engine.h"
#undef private
#include <cstdio>
#include <cstdlib>
int main(int c, char** a) { using namespace uh20; Params p; p.output = 1; p.volume = atof(a[1]); p.drive = atof(a[2]); p.master = atof(a[3]); p.clip = atof(a[4]); p.sag = atof(a[5]);
  static Engine e; e.setParams(p); e.prepare(48000); for (int i = 0; i < 40000; ++i) e.amp(0.0);
  printf("ddf1 %.6f\nddf2 %.6f\nddf3 %.6f\nvpf %.6f\nvnf %.6f\nd1 %.6f\ndq %.6f\nd2 %.6f\nd3 %.6f\npa %.6f\npb %.6f\ntail %.6f\nout %.6f\n",
    e.q1.Vdd, e.q2.Vdd, e.q3.Vdd, e.ltp.Vp, e.ltp.Vn, e.q1.vd, e.qd.vd, e.q2.vd, e.q3.vd, e.ltp.d1, e.ltp.d2, e.ltp.vt, e.vout); }
'''


def rest():
    d = tempfile.mkdtemp(prefix="caps_held_")
    try:
        open(d + "/r.cpp", "w").write(REST_CPP)
        subprocess.run(["c++", "-std=c++20", "-O1", "-Isource", "-Iextern/rootstock", "-Iextern/rootstock/include", d + "/r.cpp", "-o", d + "/r"], check=True)
        for nm in ("clean", "lead", "clip"):
            k = full(SETS[nm])
            e = dict(ln.split() for ln in subprocess.run([d + "/r"] + [str(k.get(q, 0)) for q in ("volume", "drive", "master", "clip", "sag")], capture_output=True, text=True, check=True).stdout.splitlines())
            z, log = spice(NETS[nm], "op\n" + "\n".join(f"print v({n})" for n in e))
            s = {m[1]: float(m[2]) for m in re.finditer(r"(?m)^v\((\w+)\) = (\S+)", log)}
            print(f"\nrest voltages, {nm}: node, netlist, engine, difference (limit {LIM_REST * 1e3:.0f} mV)")
            for n in e:
                if n not in s:
                    fail(f"{nm}: no operating point for {n}")
                    continue
                v = float(e[n])
                print(f"  {n:5s} {s[n]:9.4f} {v:9.4f} {1e3 * (v - s[n]):+7.2f} mV")
                if abs(v - s[n]) > LIM_REST:
                    fail(f"{nm}: {n} rests {1e3 * (v - s[n]):+.1f} mV from the netlist")
    finally:
        shutil.rmtree(d, ignore_errors=True)


NETS = {}
if __name__ == "__main__":
    allp, seen = {}, {}
    for nm, k in SETS.items():
        n = SN.netlist("uh20", ".", full(k), np.zeros(480), 48000, 1.3)
        NETS[nm] = re.sub(r"\n\+", " ", n)
        for c, v in parts(n).items():
            allp.setdefault(c, v)
            seen.setdefault(c, []).append(nm)
    out = {}
    print(f"{len(allp)} capacitors and inductors in the netlist, {len(SETS)} settings")
    for c in sorted(allp):
        a, b, v = allp[c]
        if c in HELD:
            w, txt = HELD[c]
            print(f"  held  {c:7s} {v:9.3g}  {txt}")
            if abs(v / w - 1) > 1e-3:
                fail(f"{c}: {v:.4g} in the netlist, {w:.4g} in this list")
            if txt not in ENG:
                fail(f"{c}: the engine has no '{txt}'")
        elif c in OUT or c.startswith("CMG") or a == "x" + c[1:]:
            out[c] = OUT.get(c) or (MARGIN if c.startswith("CMG") else MACRO)
        else:
            fail(f"{c} ({a} {b} {v:.4g}) is in neither list")
    for c in [*HELD, *OUT]:
        if c not in allp:
            fail(f"{c} is listed and not in the netlist")
    base = {nm: ac(NETS[nm]) for nm in ("clean", "lead", "clip")}
    print(f"\nleft out: the largest change of the small signal, 25 Hz to 16 kHz (limit {LIM_AC} dB)")
    for c, (fac, why) in out.items():
        r = []
        for nm, (f, h) in base.items():
            if nm in seen[c]:
                f2, h2 = ac(change(NETS[nm], {c: fac}))
                e = h2 - h
                i = int(abs(e).argmax())
                r.append((e[i], f[i], nm))
        e, f, nm = max(r, key=lambda q: abs(q[0]))
        print(f"  out   {c:7s} {allp[c][2]:9.3g}  {e:+.4f} dB at {f:6.0f} Hz, {nm:5s}  {why}")
        if abs(e) > LIM_AC:
            fail(f"{c} left out: {e:+.3f} dB at {f:.0f} Hz, {nm}")
    for nm, (f, h) in base.items():
        e = ac(change(NETS[nm], {c: q for c, (q, _) in out.items() if nm in seen[c]}))[1] - h
        i = int(abs(e).argmax())
        print(f"  all of them together, {nm:5s} {e[i]:+.4f} dB at {f[i]:.0f} Hz (limit {LIM_SUM} dB)")
        if abs(e[i]) > LIM_SUM:
            fail(f"all left out together, {nm}: {e[i]:+.3f} dB at {f[i]:.0f} Hz")
    rest()
    if "quick" not in sys.argv[1:]:
        x = plucks()
        for nm in ("lead", "clip"):
            how = {c: f for c, (f, _) in out.items() if nm in seen[c]}
            a, b = loud(SETS[nm], {}, x), loud(SETS[nm], how, x)
            cs, lv, nl, bl, e_, dlt, g = A.spice_bands(a, b, 48000)
            live = np.isfinite(nl) & (bl > bl.max() - A.SPICE_LIVE_DB) & (cs <= A.SPICE_TOP_HZ)
            i = int(abs(np.where(live, lv, 0)).argmax())
            print(f"\nhard plucks, {nm}, all {len(how)} of them out together: level at most {lv[i]:+.4f} dB, at {cs[i]:.0f} Hz ({live.sum()} thirds, limit {LIM_BAND}), residual {10 * np.log10(e_):.1f} dB")
            if abs(lv[i]) > LIM_BAND:
                fail(f"hard plucks, {nm}: {lv[i]:+.3f} dB at {cs[i]:.0f} Hz with the left-out parts gone")
    print(f"\ncaps_held: {len(FAILS)} FAIL, {len(allp) - len(out)} held or unlisted, {len(out)} left out and measured" + (", no plucks" if "quick" in sys.argv[1:] else ""))
    sys.exit(bool(FAILS))
