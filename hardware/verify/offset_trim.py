"""offset_trim.py (2026-12-24): the LM3886's standing DC at the speaker with its offset and bias at the sheet's maxima (SNAS091C; supply.LM_ERR), and the build
trimmer that takes it out (TR-OUT, rhythm.l_chain). Operating points of the builder's own power stage: rhythm.l_chain + supply.lm3886_live, the output on 6.4 ohm.
  range   either end takes the worst offset past zero by 0.25 to 0.6 of it, and still by 0.1 with +/-15 V 4 % low, ROI 1 % high
  sum     set to 0.5 mV, the chip idling (die about 35 C); then what may move it, all in one sign: a regulator by 2 %, the wiper by 0.5 % of its travel, the
          resistors by 100 ppm/K over 40 K, and the chip's own drift with its DIE, 15 C (a cold room) to the hottest chip_heat.py finds (hottest(): the worst 8 ohm sine at 132 V, the poorest washer allowed, the heatsink only as good as the measured 100 mm). The sheet
          gives no drift. A bipolar pair's follows its offset (offset / absolute temperature): a chip at the sheet's 10 mV would drift 3.4 mV by 140 C and
          fail, a usual one (1 mV) 0.3. So the build measures it: the DC just after a cold switch-on and with the heatsink at 55 C may differ by SHIFT, else
          the chip is changed; the sum takes that slope to both ends. Under 2.5 mV: the corners lm-trim+ / lm-trim-
          The feedback leg's electrolytic CLG leaks too: its millivolt or so is printed beside the sum, since the hot rows' corner has it already
  sound   the output's response and noise with the trimmer against without it: within 0.01 dB from 20 Hz to 20 kHz; 10 mV rms on +15 V, more than any
          regulator's noise, adds at most 0.1 dB to the idle hiss at the speaker (0.866 mV rms, DESIGN "Noise")
  wrong   untrimmed and set to the wrong end: the DC, its power, and the click when the speaker switch opens (DC / Qes, no more): harmless
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, "../spice"); sys.path.insert(0, S); sys.path.insert(0, H); os.chdir(S)
import atexit, shutil, ngrun, rhythm, supply, leak
try: import chip_heat; HOT = float(chip_heat.hottest()); assert 40 < HOT < 200
except Exception as e: print(f"  FAIL  chip_heat.py gives no hottest die ({e!r}): the sum has no hot end\noffset_trim: 1 FAIL"); sys.exit(1)
A, E = rhythm.L_PARTS, supply.LM_ERR; bad = 0; D = tempfile.mkdtemp(prefix="offset_trim_"); atexit.register(shutil.rmtree, D, True)
CLG = leak.cap_leak_r("UES", 100e-6, 50.0, "sheet70")      # ohms: the feedback leg's electrolytic, UES1H101MHM, at 70 C (0.03 CV x 3.5)
def dc(corner=None, w=None, v15=1.0, roi=1.0, clg=1e12):
    keep = rhythm.out_trim
    if w is not None: rhythm.out_trim = lambda dc=None: w
    try:
        with supply.corner(corner) as c:
            t = rhythm.l_chain({}) + supply.lm3886_live("kb", "lfm", mute=False)
    finally: rhythm.out_trim = keep
    t = re.sub(r"(?m)^ROI ofw lfc \S+", f"ROI ofw lfc {A['roi'] * roi:g}", t); f = os.path.join(D, "c.cir")
    open(f, "w").write("* offset_trim\n.include uh20_opamps.lib\n" + "\n".join(c) + "\n" + t + f"RLOAD out 0 6.4\nRLKG lfc 0 {clg:g}\nVLPO lpo 0 0\nVDDT dd 0 18\nV15P vcc15 0 {15 * v15:g}\nV15N vee15 0 {-15 * v15:g}\nVRPT rp 0 35\nVRNT rn 0 -35\n.end\n")
    return 1e3 * ngrun.op_ref(f, ["out"], cwd=S)["out"]
def check(ok, s):
    global bad; bad += not ok; print(f"  {'PASS' if ok else 'FAIL'}  {s}", flush=True)
SHIFT, SPAN = 0.6, 55 + (chip_heat.JC + chip_heat.CS) * 4 - 20; DIE = dict(set=35.0, cold=15.0, hot=HOT)   # mV; K: the die over the heatsink by junction to heatsink x 4 W at idle, from a 20 C room; C
print(f"  no offset, wiper in the middle: {dc():+.3f} mV")
for n, sg in (("lm-os+", 1), ("lm-os-", -1)):
    y = dc(n, 0.5); far = dc(n, 1.0 if sg > 0 else 0.0); wide = dc(n, 0.0 if sg > 0 else 1.0); low = dc(n, 1.0 if sg > 0 else 0.0, v15=0.96, roi=1.01); r = -far / y
    check(0.25 <= r <= 0.6, f"{n}: untrimmed {y:+.2f} mV, TR-OUT's far end {far:+.2f} mV: past zero by {r:.2f} of it (0.25 to 0.6); +/-15 V 4 % low, ROI 1 % high: {-low / y:.2f} (at least 0.1)" if -low / y >= 0.1 else f"{n}: {-low / y:.2f} past zero with +/-15 V 4 % low")
    keep = supply.LM_OS; supply.LM_OS = sg; w0 = rhythm.out_trim(0.0); supply.LM_OS = keep; z = dc(n, w0)
    check(abs(z) <= 0.05, f"{n}: set at the wiper {w0:.4f}: {z:+.3f} mV; one turn of 25 moves {abs(far - wide) / 25:.2f} mV")
    wip = abs(dc(n, w0 + 0.005) - z); reg = abs(dc(n, w0, v15=1.02) - z)
    for end in ("cold", "hot"):
        d = abs(DIE[end] - DIE["set"]); q = dict(set=0.5, regulator=reg, wiper=wip, resistors=abs(y) * 1e-4 * 40, chip=SHIFT / SPAN * d)
        check(sum(q.values()) <= 2.5, f"{n}, die at {DIE[end]:.0f} C, all in one sign: {sum(q.values()):.2f} mV (limit 2.5): " + ", ".join(f"{a} {v:.2f}" for a, v in q.items()))
    lk = abs(dc(n, w0, clg=CLG) - z); print(f"        CLG's leakage at 70 C ({CLG / 1e3:.0f}k across it) moves the null by {lk:.2f} mV; {max(abs(dc('lm-trim' + n[-1], clg=CLG)), 2.5 + lk):.2f} mV with the rest at its limit (10 for a trimmed amp). The whole amp's hot rows have it in their corner, beside the 2.5")
    tr = dc("lm-trim" + n[-1]); check(abs(tr - sg * 2.5) <= 0.05, f"the corner lm-trim{n[-1]} stands at {tr:+.3f} mV")
    check(abs(wide) <= 50, f"{n}, the trimmer at its wrong end: {abs(wide):.1f} mV stands at the speaker (limit 50; trimmed, 10, which the 2.5 above keep)")
    print(f"        wrong: untrimmed {abs(y):.1f} mV, at the wrong end {abs(wide):.1f} mV ({(wide * 1e-3) ** 2 / 6.4 * 1e6:.0f} uW): a click of at most {abs(y) / 0.245:.0f} / {abs(wide) / 0.245:.0f} mV when the switch opens, no more")
def ac(edit, src):   # V(out) in dB and the output's noise density, 20 Hz to 20 kHz
    t = edit(rhythm.l_chain({}) + supply.lm3886_live("kb", "lfm", mute=False)); f = os.path.join(D, "a.cir"); o = os.path.join(D, "a.txt"); g = lambda n: " AC 1" if n == src else ""
    open(f, "w").write("* offset_trim ac\n.include uh20_opamps.lib\n" + t + f"RLOAD out 0 6.4\nVLPO lpo 0 DC 0{g('lpo')}\nVDDT dd 0 18\nV15P vcc15 0 DC 15{g('vcc15')}\nV15N vee15 0 -15\nVRPT rp 0 35\nVRNT rn 0 -35\n"
                       f".control\nset wr_singlescale\nset wr_vecnames\nac dec 10 20 20k\nwrdata {o} vdb(out)\n" + (f"noise v(out) VLPO dec 10 20 20k\nsetplot noise1\nwrdata {o}.n onoise_spectrum\n" if src == "lpo" else "") + ".endc\n.end\n")
    ngrun.run(f, cwd=S); r = lambda q: [float(l.split()[1]) for l in open(q).read().splitlines()[1:] if l.strip()]
    return r(o), r(o + ".n") if src == "lpo" else None
off = lambda t: re.sub(r"(?m)^RO(TA|TB|I) .*\n", "", t); same = lambda t: t
import math
h1, n1 = ac(same, "lpo"); h0, n0 = ac(off, "lpo"); dh = max(abs(a - b) for a, b in zip(h1, h0)); dn = max(20 * math.log10(a / b) for a, b in zip(n1, n0)); hv = max(ac(same, "vcc15")[0])
hs = 10 * math.log10(1 + (10e-3 * 10 ** (hv / 20) / 0.866e-3) ** 2)
check(dh <= 0.01 and dn <= 0.01 and hs <= 0.1, f"sound: response moves by {dh:.5f} dB, the chip's stage's noise by {dn:+.5f} dB, 20 Hz to 20 kHz; from +15 V to the output {hv:.0f} dB at most: 10 mV there adds {hs:.6f} dB to the hiss")
v = SHIFT / SPAN * 308; print(f"  the build's reading: at most {SHIFT} mV from a cold switch-on to the heatsink at 55 C ({SPAN:.0f} K); by the pair's law that is a chip of up to {v:.1f} mV of offset (sheet: 1 typical, 10 at most)")
print("offset_trim:", f"{bad} FAIL" if bad else "0 FAIL"); sys.exit(bool(bad))
