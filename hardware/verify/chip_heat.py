#!/usr/bin/env python3
"""The LM3886's heat (2026-12-24), 132 V, 8 ohm, 40 C in the room, the insulator included. Two limits:
  the die at most 140 C (150 rated, shutdown at 165) with the worst sine without a pause;
  the output devices, each by itself, at least 20 % under the sheet's typical pulse-power curve (SNAS091C, Fig. 11: where the chip's own peak-temperature protection acts) over 1 and 10 ms of the
  worst playing, at the case temperature that playing gives when it never pauses, and at the hottest case any playing gives. Fig. 11 names no voltage. Fig. 4 (the safe
  area, 25 C) has curves for 1 and 10 ms against the voltage: over 36 V (1 ms) and 54 V (10 ms) they allow less than Fig. 11. There the limit is Fig. 11's times Fig. 4's share of it at the voltage
  across the device in that window; no bonus below.
usage: chip_heat.py
The heatsink: Alutronic PR 380, 200 mm (250 x 80.5 mm, 10.5 mm base), a length its maker measured (Katalog DE 2018, p. 61: natural convection, fins upright, one source in the middle). The die has to stay
under its limit on the measured 100 mm too, a heatsink mounted badly. Between the measured powers a straight line in log power against log C/W; other lengths in log length.
The powers are the engine's own worst ones, each searched for by itself over every knob, Sag, 82 Hz to 5 kHz and -30 to +12 dBFS (DESIGN, "132 V dissipation"), the chip at its largest quiescent current.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import sys, numpy as np
P = (10, 70, 120, 180, 230); R = {100: (.69, .44, .40, .36, .34), 200: (.53, .32, .30, .26, .24)}
JC, ROOM, LIMIT = 1.0, 40, 140   # the bare-tab T, junction to case (SNAS091C)
CS, CSMAX = 0.15, 0.20   # the washer: aluminum nitride, 1 mm at 140 W/mK, and two coats of compound of 50 um at 2.8 W/mK (DOWSIL TC-5121C LV's sheet; the thickness is assumed) on 3.0 cm2: 0.024 + 2 x 0.06; the most allowed: checked in every amp, tab to heatsink at most 6 C at 31 W (DESIGN, Calibration, step 6)
MM = 200   # the heatsink's length
SINE, PLAY = 48.9, 44.7   # W, the worst into 8 ohm at 132 V: a sine without end; the four recordings at +12 dB, 8 to 20 s
PULSE = {1: (87.8, 28.3, 34.9), 10: (42.5, 30.0, 36.6)}   # ms: (one device's largest mean over it, W; the voltage across it then, weighted by the power, V; the chip's mean there, W): the recordings at 0 / +6 / +12 dB and both polarities, searched over every knob
OPEN = {1: (85.6, 27.6, 33.8), 10: (41.7, 29.4, 35.5)}   # the same with one of the three resistors in a secondary open (supply.R_SECS; 0.624 ohm taken in both): the 24 worst cases of that search and its two refined ones again
FIG11 = {1: (142, 105, 81), 10: (90, 71, 51)}   # W at a case of 25 / 75 / 125 C, read off the curve
FIG4 = {1: ((36, 42, 48, 52, 56, 60, 64, 68), (142, 136, 135, 132, 128, 125, 121, 118)), 10: ((50, 54, 58, 62, 66, 68), (96, 90, 83, 76, 68, 65))}   # V; W (the curve's current times the voltage) at a case of 25 C
def sink(w, mm):
    a, b = (np.exp(np.interp(np.log(w), np.log(P), np.log(R[k]))) for k in (100, 200)); return float(a * (b / a) ** (np.log(mm / 100) / np.log(2)))
def case(w, mm, cs=CS): return ROOM + w * (cs + sink(w, mm))
def die(w, mm, cs=CS): return case(w, mm, cs) + w * JC
def hottest(): return die(SINE, 100, CSMAX)   # C: the worst sine, the poorest washer allowed, the heatsink only as good as the measured 100 mm; offset_trim.py's hot end
def limit(ms, c, v):
    v4, w4 = FIG4[ms]; return float(np.interp(c, (25, 75, 125), FIG11[ms]) * min(1.0, np.interp(v, v4, w4) / FIG11[ms][0]))
def main():
    bad = 0
    for nm, w in (("the worst sine, no pause", SINE), ("the worst playing at +12 dB", PLAY)):
        for mm in (MM, 100):
            t = die(w, mm); ok = t <= LIMIT; bad += not ok
            print(f"  {'PASS' if ok else 'FAIL'}  {nm}, {w} W, PR 380 at {mm} mm: {sink(w, mm):.2f} C/W, the heatsink at {ROOM + w * sink(w, mm):.0f} C, the die at {t:.1f} C ({LIMIT})")
    t = hottest(); ok = t <= LIMIT; bad += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  the hottest of all: that sine, the poorest washer allowed ({CSMAX} C/W), the heatsink as the measured 100 mm: the die at {t:.1f} C ({LIMIT}); offset_trim.py takes this")
    for of, ms, (pk, v, w) in [("", *q) for q in PULSE.items()] + [(", one of R_SEC open", *q) for q in OPEN.items()]:
        for nm, ww in (("at that playing's own case" + of, w), ("at the hottest case" + of, PLAY)):
            for cs in (CS, CSMAX):
                c = case(ww, MM, cs); lim = limit(ms, c, v); room = 1 - pk / lim; ok = room >= .2; bad += not ok
                print(f"  {'PASS' if ok else 'FAIL'}  one output device over {ms} ms {nm}, washer and compound {cs} C/W: {pk} W of {lim:.0f} at {c:.0f} C and {v:g} V, {room:.0%} of room (20 %)")
    print(f"  the most the chip may turn into heat for ever at {MM} mm: {next(w / 10 for w in range(400, 1200) if die(w / 10, MM) > LIMIT):.0f} W for {LIMIT} C, {next(w / 10 for w in range(400, 1200) if die(w / 10, MM) > 150):.0f} W for 150 C")
    print(f"chip_heat: {bad} FAIL"); return bad
if __name__ == "__main__": sys.exit(bool(main()))
