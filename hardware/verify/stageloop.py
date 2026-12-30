"""stageloop.py [set k=v ...] [only=S1,S2] [part=NAME=VALUE ...] [add="C1 a b 10p; ..."]: every op-amp stage's own loop, read in the built netlist with the strays a board has: at every - input
the part's own input capacitance (its current data sheet, differential and common-mode) and 5 pF of copper, 20 pF more where a pot's or a switch's wires reach it (WIRED), its common-mode capacitance and 5 pF at the + input, and 100 pF at every output. The loop is broken
at the - input of one op-amp at a time and read between its two inputs, so what comes back to the + input counts too: T = -(V+ - V-) as the circuit returns it, over (V+ - V-) as the op-amp gets it. The phase margin at
every unity crossing; the least counts. FAIL under 45 degrees, and under 20 dB of loop at 10 kHz. The op-amps are uh20_opamps.lib's (typical gain-bandwidth, one second pole, the output's resistance), on fixed supplies; the LM3886 has lm3886_stability.py.
Adapted from Rickhouse's stageloop.py. SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys
import scratch
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "spice"))
import ngrun, rhythm
CIN = {"OPA2134": 14.0, "OPA197X": 8.0, "OPA2140X": 17.0, "OPA1655X": 11.0}      # pF: SBOS058C 8 + 6; SBOS737C 1.6 + 6.4; SBOS498F 10 + 7; SBOS901C 9.1 + 1.9
CMP = {"OPA2134": 6.0, "OPA197X": 6.4, "OPA2140X": 7.0, "OPA1655X": 1.9}      # pF, common-mode, the same sheets: at the + input
DEC = int(os.environ.get("STAGELOOP_DEC", 50))      # points per decade
BASE = dict(volume=5, treble=5, middle=5, bass=5, presence=5, master=5, jubilee=0, drive=0, sag=0, shift=0)
SETS = [dict(BASE, **k) for k in ({}, dict(presence=10, treble=10, bass=10, middle=10), dict(presence=0, treble=0, bass=0), dict(volume=10, master=10), dict(volume=0, master=0), dict(jubilee=5), dict(jubilee=10, drive=10), dict(drive=5), dict(sag=1), dict(sag=5), dict(sag=10, volume=10), dict(shift=5), dict(shift=10))]
# stages whose loop is open at rest, a diode blocking: read while they work, with a DC current that drives them there, and only then
ENGAGED = {"CLH": ("IENG 0 lvc 12m", "clamping"), "SNA": ("IENG 0 bra 100u", "a positive half-wave"), "SNA ": ("IENG bra 0 100u", "a negative half-wave"), "DTA": ("IENG 0 bdtn 100u", "a positive half-wave"), "DTA ": ("IENG bdtn 0 100u", "a negative half-wave"), "LTS": ("", "")}      # LTS: off at SAG 0, read at SAG 1 to 10
WIRED = {"SHB": "TIEFEN's boost element", "SHP": "PRÄSENZ's wiper, through CP"}      # stage: what is wired to its - input; every other - input has fixed resistors on the board only
CARD = re.compile(r"(?m)^X(\S+) (\S+) (\S+) (\S+) (\S+) (\S+) (OPA\w+)$")


def loops(kn, only, parts, add, tmp):
    t = rhythm.netlist(0.0, dict(kn, discrete=1, opx=1), tmp + "/o.txt"); t = t[:t.index("\n.control")] if "\n.control" in t else t; t = re.sub(r"(?mi)^\.(tran|end|save|print)\b[^\n]*\n?", "", t)
    for k, v in parts.items():
        t, n = re.subn(rf"(?m)^({re.escape(k)} \S+ \S+) \S+", rf"\g<1> {v}", t); assert n == 1, (k, n)
    st = CARD.findall(t); t = re.sub(r"(?mi)(\bAC) 1\b", r"\1 0", t); assert len(st) > 30
    for nm, p, n, o, vc, ve, part in st:
        t = t.replace(f"X{nm} {p} {n} {o} {vc} {ve} {part}\n", f"X{nm} {p} zz{nm} {o} {vc} {ve} {part}\nVZ{nm} zz{nm} {n} DC 0 AC 0\nCZN{nm} {n} 0 {CIN[part] + 5 + (20 if nm in WIRED else 0):g}p\nCZO{nm} {o} 0 100p\n" + (f"CZP{nm} {p} 0 {CMP[part] + 5:g}p\n" if p != "0" else ""), 1)
    todo = [s for s in st if not only or s[0] in only]; q = lambda x: "zz0" if x == "0" else x
    c = "\n".join(f"alter @vz{s[0].lower()}[acmag] = 1\nac dec {DEC} 1k 300meg\nwrdata {tmp}/{s[0]}.txt vr({q(s[1])}) vi({q(s[1])}) vr({q(s[2])}) vi({q(s[2])}) vr(zz{s[0]}) vi(zz{s[0]})\nalter @vz{s[0].lower()}[acmag] = 0" for s in todo)
    deck = lambda t, seed="": open(tmp + "/s.cir", "w").write(t.rstrip() + f"\nVZZ0 zz0 0 0\nRZZ0 zz0 0 1k\n{add.replace(';', chr(10))}\n.options rshunt=1e12\n{seed}.control\nset wr_singlescale\nop\n{c}\n.endc\n.end\n"); r = []
    try: deck(t); ngrun.run(tmp + "/s.cir", quiet=True)
    except ngrun.NgRunError:      # no resting point found from nothing (DRIVE up): every node is held at the DC of the same netlist with the simple op-amps (opx=0), each through a resistor of 1 ohm at rest and 1e12 for the test
        v = rhythm._op_one(dict(kn, discrete=1, opx=0), tmp + "/rest"); has = set(w for l in t.splitlines() if l[:1].isalpha() for w in l.split()[1:]); own = set(w.lower() for q_ in st for w in q_[2:4]); hold = [(k, x) for k, x in sorted(v.items()) if "." not in k and k in has and k != "0" and k.lower() not in own]      # an op-amp's output and - input stay free: held as well, its own feedback couldn't set it and it would sit at a rail
        h = "".join(f"RHLD{i} {k} hv{i} 1 ac=1e12\nVHLD{i} hv{i} 0 {x:.12g}\n" for i, (k, x) in enumerate(hold))
        seed = ""
        for k in range(3):      # first only the resting point, however it's found; then the same deck started from it, until it converges by itself (ngrun refuses any other)
            deck(t, seed + h); s_ = open(tmp + "/s.cir").read(); i, j = s_.index("\nop\n") + 4, s_.index("\n.endc")
            open(tmp + "/r.cir", "w").write(s_[:i] + f"set numdgt=10\nprint all > {tmp}/rest.txt" + s_[j:])
            try: ok = ngrun.run(tmp + "/r.cir", quiet=True).ngrun_op; print(f"    resting point, try {k + 1}: {ok}", flush=True); ok = ok not in ("fallback", "failed")
            except ngrun.NgRunError as e: ok = False; print(f"    resting point, try {k + 1}: {str(e)[-420:-200]}", flush=True)
            if ok: break
            rest = [l.split(" = ") for l in open(tmp + "/rest.txt") if " = " in l]; seed = "".join(f".nodeset v({k_.strip()})={float(x):.12g}\n" for k_, x in rest if "#" not in k_)
        deck(t, seed + h); s_ = open(tmp + "/s.cir").read()
        open(tmp + "/s.cir", "w").write(s_.replace("\nop\n", "\nop\nprint " + " ".join(f"i(vhld{i})" for i in range(len(hold))) + f" > {tmp}/held.txt\n")); ngrun.run(tmp + "/s.cir", quiet=True)
        I = [(abs(float(l.split("=")[1])), hold[int(re.search(r"vhld(\d+)", l)[1])][0]) for l in open(tmp + "/held.txt") if "vhld" in l and "=" in l]; print("    held at rest: " + " ".join(f"{k} {v:g}" for k, v in kn.items() if v != BASE[k]) + ": the largest currents the holding takes: " + ", ".join(f"{n} {i * 1e6:.3g} uA" for i, n in sorted(I, reverse=True)[:6]), flush=True)
    for nm, p, n, o, _, _, part in todo:
        d = np.loadtxt(f"{tmp}/{nm}.txt"); f = d[:, 0]; p_, n_, z_ = (d[:, k] + 1j * d[:, k + 1] for k in (1, 3, 5)); T = -(p_ - n_) / (p_ - z_); m = 20 * np.log10(abs(T)); ph = np.degrees(np.unwrap(np.angle(T)))
        k = np.flatnonzero((m[:-1] > 0) & (m[1:] <= 0))
        if not len(k): r.append((nm, part, n, o, float("nan"), 0., m.max())); continue
        pm, fc = min(((360 + ph[i] + (ph[i + 1] - ph[i]) * m[i] / (m[i] - m[i + 1])) % 360 - 180, f[i]) for i in k); r.append((nm, part, n, o, pm, fc, float(np.interp(1e4, f, m))))
    return r


def main(a):
    only = next((x[5:].split(",") for x in a if x.startswith("only=")), None); add = next((x[4:] for x in a if x.startswith("add=")), ""); parts = dict(x[5:].split("=") for x in a if x.startswith("part=")); own = dict((x.split("=")[0], float(x.split("=")[1])) for x in a if not re.match("only=|add=|part=", x))
    worst = {}; tmp = scratch.folder("stageloop_")
    for kn in ([dict(BASE, **own)] if own else SETS):
        for nm, part, n, o, pm, fc, lg in loops(kn, only, parts, add, tmp):
            if nm in ENGAGED and not lg >= 20: continue      # at rest: its own run below, or a setting where it works
            if nm not in worst or not pm >= worst[nm][0]: worst[nm] = (pm, fc, lg, " ".join(f"{k} {v:g}" for k, v in kn.items() if v != BASE[k]) or "all at 5", part, n, o)
    for k, (src, what) in ENGAGED.items():
        if not src or only and k.strip() not in only: continue
        for nm, part, n, o, pm, fc, lg in loops(dict(BASE, **own), [k.strip()], parts, ";".join(x for x in (add, src) if x), tmp):
            if nm not in worst or not pm >= worst[nm][0]: worst[nm] = (pm, fc, lg, what, part, n, o)
    lost = [k for k in ENGAGED if k.strip() not in worst and (not only or k.strip() in only)]
    for k in lost: print(f"  FAIL  {k.strip()}: never read while it works")
    for nm, (pm, fc, lg, at, part, n, o) in sorted(worst.items(), key=lambda z: z[1][0]): print(f"  {'PASS' if pm >= 45 and lg >= 20 else 'FAIL'}  {nm:6s} {part:9s} ({n} -> {o}): {pm:5.1f} degrees at {fc / 1e6:6.3f} MHz, {lg:.0f} dB of loop at 10 kHz ({at})")
    bad = sum(not (w[0] >= 45 and w[2] >= 20) for w in worst.values()) + len(lost); print(f"stageloop: {bad} FAIL of {len(worst)} stages, limits 45 degrees and 20 dB at 10 kHz" + (" (some stages only)" if only else "") + (" (changed parts)" if parts or add else "")); return bad > 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
