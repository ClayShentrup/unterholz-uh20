# Circuit-simulation checks against ngspice

`source/dsp/JfetKit.h` is the circuit kit the UH-20 engine is built on: the vendor J201 model (the same `.model` as
`../spice/j201.lib`), linear networks in state-space form with exact DC start-up and port loading, and the J201 blocks (common-source
stage with its source network, source follower, a gain stage DC-coupled into a follower solved jointly, gate conduction).

- `amp_transient.cpp AMP CLIP DRIVE [BURST TSTART [SAG]]` runs the whole engine (8x, 384 kHz) on a 220 Hz sine and prints the nodes that
  `../spice/rhythm.py` writes; `compare.py AMP CLIP DRIVE [BURST TSTART [SAG]]` runs both and prints the residual per node (BURST: the first 0.1 s at BURST times
  the level, which makes a gate conduct and charge its coupling capacitor; TSTART: where the compared window starts) and the first
  node's mean just after TSTART and at the end (build `amp_transient` first:
  `clang++ -std=c++20 -O2 -I../../extern/rootstock/include amp_transient.cpp -o amp_transient`).
- `power_thump.py LABEL [k=v knobs] [toff= tend= drop=T:D fault=T:V sig=A:F:T0 vto=V before=1]` (power05) runs the whole netlist on its
  real supply from a discharged start with the speaker protection (`supply.protection()`): power-on, power-off at `toff`, a mains
  dropout (`drop`), a failed LM3886 (`fault`), playing through it (`sig`), the J177s' pinch-off spread (`vto`), or the circuit before
  power05 (`before=1`). It prints, per phase, the speaker's and the LM3886 output's peaks and DC, the AMP and REC jacks' peaks, and when
  the speaker switch, the mute and the reference's fast start act (`hardware/DESIGN.md`, "Power-up, mains loss and speaker DC").
  `prot=cold|hot` and `vz=lo|hi` put the protection at its temperature and zener corners; `chord=A:T0[:T1]` plays strummed chords.
- `mains_side.py`: the fuses, the transformer and the bridge: switched on, running, overloaded, shorted.
- `offset_trim.py`: the output's standing DC and its build trimmer TR-OUT: range, set point, drift over the chip's temperature, response and noise.
- `offstate_uh20.py` (the family's `offstate.py` on this amp): with every sheet-maximum leakage at 70 C present, each protection transistor
  that must be off stays off; three DC states built by `../spice/power.py` (`dcstate=`).
- `protection_timing.py [cases= corners=]`: the protection's sequences (power-on, mains loss, ride-through, DC fault) on the supply, the
  protection and the switch alone, over temperature, gain, leakage, zener and mains corners; seconds a run.
- `mute_tail.py EVENT NOTE f= after=` (R040 on the whole trace): what the speaker gets from the moment the drive stops, a mute against the
  ordinary end of the same note, in three bands at the cone; the alignment rule is in its docstring and is the same for every amp.
- `caps_held.py [quick]`: every capacitor and inductor of the netlist, each with the place in the engine that holds it or, left out, its measured effect; then the
  rest voltages stage by stage. A part in neither list is a FAIL. Run it after any change to a part, before the null. (2026-12-26: 59 held, 40 left out; small signal at most 0.020 dB
  alone, 0.033 dB together; hard plucks with all 40 out at most 0.004 dB in any third; rest voltages within 0.05 mV.)
- `hiss.py OUT.json [sets= base= panels= pickup=1]` (with `hiss_noise.py`, its noise models; R051, R052): the output noise of the whole netlist per setting, A-weighted, 1 to 10 kHz
  and by third octave, with the largest contributors; `hiss.py compare NEW REF [limit=0.5] [bands=audible]` holds two amps against each other at the same gain:
  every band against the tree before, the audible ones against the released version (R165); `hiss.py selftest REF` plants a rise in each kind.
- `macro_supply.py [--selftest]` (R121): every op-amp, comparator and power-chip macro against its sheet with a rail dead, half up, crossed and nominal, and its supply current against the sheet's figure (`iq_vs_supply.txt`).
- `rulings_check.py [list=1]`: every ruling marked IN in `../RULINGS.md`, against the file and value that shows it.
- `clip_land.py` (R087): what leaving Clip's land at 0 adds while a note sounds, against the same step in mid-travel and the click bars.
- `c3_g0.py` (R122): the gain of Q3 that Clip's law rests on, measured on the netlist and held against the figure the netlist and the engine use (1 %).
- `bom_check.py [list=1]`: the whole amp's netlist and the parts list against each other, both ways and by value (order codes decoded), and the op-amp halves per rail.
- `part_check.py [deck= table=]` (R073): the stand-in models the power-off and protection rows rest on (regulators, LM3886, LM393B, reference, optocouplers, switch driver) against
  their data sheets, one line a figure with its page; it ends with the count of parts not validated.
- `ratings.py [limit=0.8 whole=0]`: the voltage across every capacitor and diode at 132 V mains against its part's rating.
- `spk_switch_check.py [rail= iled= zamp= re= le= motional= tamb= out=]` (power05 follow-up) checks the speaker switch block,
  `../spice/spk_switch.py`, on testbenches built from the block alone. Any amp can run it with its own rail (the reservoir at +10 %
  mains, no load), LED current, speaker and output impedance:
  1. VDSS against twice the rail, and the TVS clamp against VDSS.
  2. RDS(on) worst case over ambient (the driver's minimum VOC on Fig. 4's slope, RDS(on) max times Fig. 4 at TJ), the simulated
     switch at +/-5 A, and the damping factor.
  3. Distortion at full power, through the switch against a 1 uOhm link.
  4. The inductive break of a DC fault, both polarities: the clamp, the MOSFETs' Vds and energy, and the TVS against its Fig. 1 rating
     over every pulse width.
  5. Turn-on and turn-off times (and a "slow off": the LED ramped down over 2 ms and left at 0.1 uA, as an off driver leaves it,
     against the VOM1271 data sheet's toff, 65 us typ), the gate charge's thump at the speaker, and the open switch's leakage.
  Each runs at a typical corner and a worst one (the VOM1271 at its minimum at `tamb`, RDS(on) max). To reuse the block in another
  amp, copy `spk_switch.py` and this script unchanged, include `spk_switch.models()` and `spk_switch.subckt(rail)` in the netlist,
  wire `XSW la lk a b SPKSW` (the LED in place of the relay coil; a the amp side, after the Zobel and output coil; b the speaker),
  and keep the global feedback at the amp side.
- `lead_transient.cpp AMP` (the kit's first check, on the v0.2 lead netlist, which v0.3 dropped) runs `../spice/jfet800.cir` (the LEAD preamp in J201s, Drive at 0.7) block by block at 500 kHz and prints
  the same nodes ngspice writes (`v(s4) v(tw) v(d2) v(d1)`), for a 220 Hz sine of AMP volts.
- `lead_response.cpp` measures the small-signal response at the stack output and the cold clipper.

Results (2026-11-27), C++ against ngspice:

| | |
|---|---|
| DC operating point | every node within 3 mV |
| small-signal response, stack output, 100 Hz - 20 kHz | within 0.23 dB (junction capacitances included as Miller input capacitance) |
| small-signal response, cold-clipper drain | within 0.16 dB |
| 220 Hz transient, input stage | -57 dB residual at every level |
| 220 Hz transient, cold clipper / stack output | -40 to -51 dB at 20-100 mV, -25 to -38 dB at 0.4-0.8 V (after a few microseconds of lag from the junction capacitances); harmonics within 0.1-0.5 dB, except the follower's second harmonic while its gate conducts hard |

The amp itself, v0.3 (2026-11-27), `compare.py` against ngspice, panel at the studio-clean settings, 220 Hz:

| AMP V, Clip, Drive | first or Drive stage | Q3 drain | speaker |
|---|---|---|---|
| 0.1, 0, 0 (Drive out) | -58.4 dB | -49.7 dB | -49.3 dB |
| 0.1, 0, 3 | -52.8 dB | -47.7 dB | -48.8 dB |
| 0.3, 5, 3 | -58.4 dB | -52.5 dB | -56.2 dB |
| 0.1, 5, 8 | -49.4 dB | -45.4 dB | -49.8 dB |
| 0.3, 0, 8 (Drive stage's gate conducting) | -38.3 dB | -36.6 dB | -38.8 dB |

Levels agree within 0.04 dB at every node.

v0.3.1 (2026-11-27), the revised Drive stage and the Sag transconductor (`hardware/DESIGN.md`, v0.3.1):

| AMP V, Clip, Drive | first or Drive stage | Q3 drain | speaker |
|---|---|---|---|
| 0.1, 0, 0 (Drive out) | -58.4 dB | -49.7 dB | -49.3 dB |
| 0.1, 0, 3 | -60.8 dB | -51.4 dB | -50.9 dB |
| 0.3, 5, 3 | -52.7 dB | -50.8 dB | -51.5 dB |
| 0.1, 5, 8 | -46.4 dB | -45.0 dB | -45.3 dB |
| 0.3, 0, 8 (gate conducting) | -45.4 dB | -40.8 dB | -43.7 dB |
| 0.3, 0, 10 (gate conducting) | -44.8 dB | -41.5 dB | -44.3 dB |
| 0.1, 0, 10, `BURST 10 TSTART 0.1` (blocking test) | -45.5 dB | -42.6 dB | -42.3 dB |
| 0.3, 0, 0, Sag 10, from 0.1 s | -58.5 dB | -49.9 dB | -51.6 dB |
| 0.1, 0, 8, Sag 10, from 0.1 s | -46.6 dB | -44.4 dB | -42.8 dB |

Levels agree within 0.03 dB at every node. In the blocking test the Drive stage's mean is 9.05 V in ngspice and 9.06 V in the plug-in
just after the strum, 8.25 V in both at the end; the v0.3.0 stage, run the same way in ngspice, is cut off (drain at 18 V) from 0.10 to
0.15 s.

v0.5 (2026-11-28, branch `ranges`), the Clip drive stage at Q3's gate and the Sag source impedance on the pair's rails
(`hardware/DESIGN.md`, v0.5); `compare.py AMP CLIP DRIVE [BURST TSTART [SAG]]`:

| AMP V, Clip, Drive (Sag) | first or Drive stage | Q3 drain | speaker |
|---|---|---|---|
| 0.1, 5, 0 | -58.4 dB | -49.4 dB | -49.0 dB |
| 0.1, 10, 0 | -58.4 dB | -49.1 dB | -48.8 dB |
| 0.3, 10, 0 | -58.5 dB | -54.6 dB | -54.1 dB |
| 0.1, 5, 8 | -46.6 dB | -45.5 dB | -43.8 dB |
| 0.1, 10, 3 | -60.8 dB | -51.8 dB | -51.7 dB |
| 0.3, 0, 0, Sag 10, `BURST 1 TSTART 0.1` | -58.5 dB | -49.9 dB | -54.2 dB |
| 0.1, 0, 8, Sag 10, `BURST 1 TSTART 0.1` | -46.6 dB | -44.4 dB | -42.0 dB |
| 0.1, 0, 8, Sag 10, `BURST 3 TSTART 0.1` | -46.6 dB | -44.4 dB | -42.0 dB |
| 0.1, 10, 3, Sag 5, `BURST 1 TSTART 0.1` | -60.8 dB | -55.1 dB | -59.6 dB |

Levels agree within 0.03 dB at every node. At 0.1 V, Drive 8, Sag 10 takes 5.91 dB off the speaker in both (24.28 -> 18.37 dBV).
The v0.3.1-v0.4.1 Sag transconductor stays in the netlist as `sag1=S`.

Presence (v0.5, both ways from 5), `compare.py 0.02 0 0 1 0.3 0 PRESENCE 3000` (a 3 kHz tone): speaker -2.64 / -2.12 / 3.44 / 7.58 dBV
in ngspice at Presence 0 / 2.5 / 5 / 10, the engine within 0.04 dB (-42.5 / -43.7 / -46.6 / -49.1 dB residual). `compare.py` takes
PRESENCE and FREQ as its 7th and 8th arguments.

v0.5 round 5 (2026-11-28): the Clip at Q1's follower, the Drive inverter and blend (Drive pot 270k/10k with 1 nF), the delay-free power
section (pair, coupling, LM3886 and feedback solved together each sample), the speaker load on the supply, TIEF's depth network.
`run_v05r4.sh` (`compare.py AMP CLIP DRIVE [BURST TSTART [SAG [PRESENCE [FREQ [SHIFT]]]]]`):

| AMP V, Clip, Drive (other) | first or Drive stage | Q3 drain | pair out | speaker |
|---|---|---|---|---|
| 0.02, 0, 0, Presence 2, 3 kHz | -55.3 dB | -41.2 dB | -43.2 dB | -43.2 dB |
| 0.1, 10, 0 | -58.4 dB | -49.5 dB | -48.4 dB | -48.5 dB |
| 0.3, 10, 0 | -58.5 dB | -51.3 dB | -50.0 dB | -50.0 dB |
| 0.1, 5, 3 | -61.2 dB | -50.8 dB | -49.4 dB | -49.5 dB |
| 0.1, 10, 8 | -46.0 dB | -46.6 dB | -44.3 dB | -44.3 dB |
| 0.1, 0, 1.5 (Drive blending in) | -60.7 dB | -51.2 dB | -49.8 dB | -49.9 dB |
| 0.1, 0, 8 | -49.8 dB | -49.1 dB | -47.5 dB | -47.5 dB |
| 0.1, 0, 0, TIEF, 100 Hz | -58.2 dB | -49.6 dB | -48.2 dB | -48.3 dB |
| 0.1, 0, 8, TIEF, 100 Hz | -56.6 dB | -49.4 dB | -48.5 dB | -48.5 dB |
| 0.1, 0, 8, Sag 10, from 0.1 s | -49.8 dB | -49.1 dB | -49.5 dB | -49.5 dB |
| 0.3, 0, 0, Sag 10, from 0.1 s | -58.5 dB | -49.7 dB | -49.8 dB | -49.8 dB |

Levels agree within 0.03 dB at every node.

v0.5 round 6 (2026-11-29): the smooth-cutoff J201 (`../spice/j201_ps.lib`, `J201X`) in the netlist and the engine, and the gates'
conduction currents back in their networks (`hardware/DESIGN.md`, round 6). `compare.py` takes `VOLUME` / `MASTER` from the
environment for the hot settings, and `BANDS=1` adds each node's 20-190 kHz content in both. The engine has no J201 junction
capacitances yet (the netlist does). They don't affect the aliasing, but they do affect the response in band behind high-impedance gates (DESIGN.md,
round 6, "Open").

Clip's LED drive law (v0.5, 2026-12-07: the LEDs' drive at Clip 10 was LED_S x G_total + LED_K dB; since c0, 2026-12-11, it is a fixed +6.4731 dB and G_total is no longer in it, `hardware/DESIGN.md`).
`gain_total.py [--json PATH] [--jobs N]` checks the engine's G_total, the amp's small-signal gain at Clip 0 from the input jack to the
speaker, from the netlist's small-signal model: the reference the analog realisation is fitted to (no controller computes it: Clay's ruling
2026-12-08, option A; `clip_ctl` prints `g_total_db`, the per-band `h_db` and
`led10_db`). It compares it with ngspice's `.ac` analysis of `../spice/rhythm.py`'s netlist per octave band (125 Hz - 4 kHz) and for the
weighted total. It runs at every clip_noise context and at 24 seeded random settings (every knob, Bright, Shift, ANTRIEB across its
switch). Build `build.sh` first.

| | gate | result (54 settings) |
|---|---|---|
| each band | 0.15 dB | worst 0.116 dB |
| the weighted total (what the law reads) | 0.08 dB | worst 0.044 dB |

fid05 (2026-12-09): every J201 now has the card's Rd = Rs = 1 ohm (`j201_ps.lib`'s J201MX: the channel and the gate diodes at the
intrinsic nodes) and its junctions run at ngspice's 27 C (VT 0.0258649; they ran at 0.025852). Before, the stages ran 0.02-0.09 %
over ngspice's `.ac` (q1 0.02 %, Q2 0.09 %, Q3 0.09 %, the pair's first half 0.04 %), 0.25 % (0.02 dB) at the speaker; now within
0.015 % per stage and 0.04 % at the speaker. The device against ngspice's `.op` (Vgs -0.55..0 V, Vds 0.2..15 V): Id 0.24 % -> 2e-5 %,
gm 0.48 % -> 6e-4 %, gds 0.33 % -> 0.024 %; the gate diode 0.6-1.3 % -> 0.002 %. `compare.py` (engine before -> after):

| AMP V, Clip, Drive (other) | Q3 drain | speaker | speaker level |
|---|---|---|---|
| 0.02, 0, 0, Presence 2, 3 kHz | -53.1 -> -58.7 dB | -48.7 -> -50.9 dB | +0.020 -> -0.003 dB |
| 0.1, 10, 0 | -53.7 -> -79.7 dB | -51.9 -> -77.1 dB | +0.022 -> -0.001 dB |
| 0.3, 10, 0 | -53.7 -> -79.6 dB | -52.0 -> -74.0 dB | +0.021 -> -0.001 dB |
| 0.1, 5, 3 | -54.4 -> -66.8 dB | -52.6 -> -66.1 dB | +0.020 -> -0.003 dB |
| 0.1, 10, 8 | -53.5 -> -64.4 dB | -51.8 -> -63.3 dB | +0.020 -> -0.003 dB |
| 0.1, 0, 1.5 | -53.9 -> -64.0 dB | -52.3 -> -63.8 dB | +0.020 -> -0.003 dB |
| 0.3, 0, 8 | -54.2 -> -65.5 dB | -52.6 -> -59.6 dB | +0.018 -> -0.001 dB |
| 0.1, 0, 0, TIEF, 100 Hz | -53.6 -> -82.8 dB | -51.6 -> -75.0 dB | +0.023 -> -0.001 dB |
| 0.1, 0, 8, Sag 10, from 0.1 s | -53.1 -> -65.7 dB | -51.8 -> -65.2 dB | +0.021 -> -0.001 dB |
| 0.3, 0, 0, Sag 10, from 0.1 s | -53.8 -> -79.8 dB | -52.4 -> -71.0 dB | +0.021 -> -0.001 dB |
| 0.1, 0, 10, `BURST 10 TSTART 0.1` | -45.5 -> -47.6 dB | -44.7 -> -46.7 dB | +0.036 -> +0.014 dB |
| 0.3, 0, 0, Volume 7, Master 9.5 | -54.2 -> -79.7 dB | -58.3 -> -69.7 dB | +0.006 -> +0.001 dB |
| 0.3, 0, 9, Volume 7, Master 9.5 | -55.4 -> -65.1 dB | -57.5 -> -61.6 dB | +0.004 -> +0.002 dB |

`gain_total.py`: worst band 0.087 dB, worst total 0.017 dB (54 settings, PASS).

fid05 (2026-12-09), the op-amps at their rails. The netlist's op-amp macro (`rhythm.opamp`) holds its integrator within C SR / Gaw of
the output past the knee (the anti-windup), so its output tops out about 0.65 k under the rail with a C1 corner (17.82 V for the
OPA2197 followers), where the engine's softRail approached the rail itself (17.98 V). The engine's followers (BUF1, BUFD, BUF3) and the
limiter's makeup (BLMK) now take the macro's equilibrium (`opRail`), and the makeup's gain-leg capacitor charges from its real
inverting input while it saturates. The LM3886 already ran the macro (`LongTailPair::tickZdfCap`): with its rails moved to +/-6 V in
both (the amp never reaches its rails, +26.48 / -26.58 V since fid05 (+/-27.155 before): the pair limits the speaker near 19 V), the fundamental's compression agrees within 0.001 dB
over its first 2.2 dB and H3 within 0.1 dB. `compare.py` (engine before -> after), where something saturates:

| AMP V, Clip, Drive (other) | first or Drive stage | Q3 drain | speaker |
|---|---|---|---|
| 0.6, 0, 0 | -89.4 -> -89.4 dB | -45.3 -> -79.2 dB | -44.2 -> -62.1 dB |
| 1.0, 0, 0 | -89.3 -> -89.3 dB | -45.2 -> -79.5 dB | -44.5 -> -56.9 dB |
| 0.6, 0, 8 | -43.1 -> -66.6 dB | -45.7 -> -65.3 dB | -43.3 -> -58.6 dB |
| 1.0, 0, 3 | -41.4 -> -65.0 dB | -45.9 -> -61.9 dB | -44.6 -> -56.4 dB |
| 1.0, 0, 8 | -43.1 -> -65.3 dB | -44.7 -> -64.2 dB | -43.2 -> -55.4 dB |
| 1.0, 0, 10 | -41.8 -> -64.8 dB | -43.2 -> -63.8 dB | -41.9 -> -54.1 dB |
| 1.0, 10, 8 | -46.4 -> -63.9 dB | -46.8 -> -62.7 dB | -46.0 -> -53.3 dB |
| 1.0, 0, 9, Volume 7, Master 9.5 | -42.7 -> -65.2 dB | -44.2 -> -63.6 dB | -38.3 -> -53.8 dB |
| 0.1, 0, 10, `BURST 10 TSTART 0.1` | -41.6 -> -67.2 dB | -47.6 -> -65.7 dB | -46.7 -> -60.0 dB |

In the blocking test the Drive stage's mean is 7.09 V in ngspice just after the burst and 7.66 V at the end; the engine 7.03 / 7.71 V
before, 7.09 / 7.66 V now. Every unsaturated row of the table above (fid05, Rd and Rs) is unchanged. `playtable_check.py`: circuit
against ngspice within 0.03 dB of hd() at the four points, speaker residual -44.7 to -57.4 dB.
