# UH-20 circuit design

The deliverable is a schematic of ordinary parts. The plugin (`source/dsp/UH20Engine.h`) is meant to be a simulation of exactly that circuit. Each block below is labelled **circuit** (modelled from components) or **behavioural** (modelled from measurements, to be replaced by its circuit).

## Signal path (v0.1)

1. **Input stage (circuit).** J201 at about 0.1 mA, Rd 68k, Rs 3.3k + 1.5k ‖ 0.68 µF (TIEF adds 22 µF).
2. **CLIP (called JUBILÄUM in v0.1; circuit).** A dual-gang 470k/100k reverse-log pot (47k/100k since v0.2) with click-off. One gang feeds an LED pair; the other bypasses part of Q1's source resistor so the stage drives the LEDs harder. To be updated to the 2555 arrangement (anti-parallel LEDs in series with 1N4007s, 2 vs 1, 1 nF across) documented in `REFERENCE_CIRCUITS.md`.
3. **RHYTHMUS (circuit).** A plate-driven tone stack (250k treble / 250k bass / 25k mid, 250 pF, 100k slope, 0.1 µF / 0.047 µF), solved as a 6-node nodal network. Then Volume 1M log with a 100 pF bright cap, two J201 gain stages (Rd 47k, Rs 2.2k ‖ 22 µF) and a 100k/6.8k interstage divider.
4. **LEAD (behavioural, being replaced).** Gain stages fitted to measured classic-amp compression and harmonics. Its circuit replacement is in `spice/jfet800.cir`: four J201s translating the 2203-style preamp stage by stage (input 27k/1.5k bypassed, cold clipper 56k/2.2k unbypassed, gain stage 56k/1.8k, source follower into a 470 pF / 33k / 22 nF / 22 nF stack). It matches the tube preamp's THD and odd-harmonic profile within about 1-2 dB at every level.
5. **Power stage (behavioural, being replaced).** A tanh characteristic with presence in the feedback leg (50k + 4.7k + 22 nF) and supply sag (an envelope-driven droop of up to 50%, 15 ms / 120 ms). Its circuit: a J201 (or matched-BJT) long-tailed pair, whose transfer is tanh-shaped, fed from an RC supply.
6. **REC (circuit).** An analog cab sim: Sallen-Key high-pass at 98 Hz, MFB band-passes at 259 Hz (+9.7 dB) and 3.0 kHz (+10.6 dB) summed, and two Sallen-Key low-passes at 4.94 kHz. All E96 values.

## Method

- `spice/tube_stage.py` computes a tube stage's DC transfer (Koren 12AX7 model, published values).
- `spice/match_stage.py` searches E12 resistor values for a J201 stage at 18 V with the same normalised curve.
- First results: cold clipper 0.3%, gain stage 0.7%, input stage 1.0% of swing.
- Interstage dividers are the tube divider × the next stage's input scale × the previous stage's output scale.
- (2026-12-10) No pot network is accepted on its response alone. Before acceptance, ngspice `.noise` runs on the complete
  network: every op-amp's voltage and current noise, the resistors' thermal noise, and every bootstrap, copy and follower.
  The hiss at the speaker (A-weighted) must be at or below today's at Volume 0, 5, 8 and 10 and at the crunch setting, with
  Volume 10 also reported as signal-to-noise. A bootstrapped bass trim that passed on response added about 28 dB of hiss
  through its adder into Q2's gate.
- (2026-12-15) **The merge gate.** No branch merges into fix05 until the amp's own checks have been run on the
  branch and on the head it merges into, with the rows that changed listed in the hand-back:
  - the pristine grids: lead at Master 7.5 / 9.5 / 10, crunch, and their odd, spread, fizz and lows rows;
  - the level ladder;
  - the voice R at the six settings.
  - (2026-12-16, the lead) no input outside its absolute maximum at power-off on the merged tree: the two-part run of "VHR's
    op-amps through power-on and power-off" on the merged netlist (BN1's bnc at -0.583 V on combo-ss is open against SBOS737C 6.1's
    (V-) - 0.5 V, held until ANTRIEB's blend is in);
  - (2026-12-16, the lead) every power-event and plug row that includes the speaker switch's opening inside the bar at CGX's nominal
    value (0.47 uF since 2026-12-23) and at its tolerance ends (power_thump.py corner=cgx-10 / cgx+10).
  This is the second time a change to one block has passed its own checks and broken the amp's. Master (b) (82931a7, merged as
  4cbf5d6) passed its law table, hiss, quarters, cliffs and sweep. But at Drive 10 / Master 9.5, P2 spread went from -15.52 to
  -12.28 and fizz at -12 dBFS from -21.0 to -12.3. None of those checks listens to a chord at Drive 10. Master (b)'s acceptance is
  withdrawn while the cause is found.
- (2026-12-15) **Hiss at matched sounds: matched where the hiss is heard.** The pot-noise rule's comparison is
  against the released v0.4.1 ("no worse than fix05" is the merge gate's question, not the release's). Each row matches level as
  before (Volume by the gain into V2's gate at 1 kHz, Master by G_total over 125 Hz - 4 kHz), then brings the response difference
  over the hiss band (1-10 kHz) to zero with the tone controls a player would use, Presence first, and prints the residual
  response difference at 1, 2, 4, 6.3, 10 and 16 kHz. If the 1-10 kHz residual cannot be brought under about 0.5 dB, the row reads
  "not matched" and gives the hiss difference with the response difference beside it, not a verdict. Readings at Presence 5 or at
  Presence mapped by RPR's resistance are diagnostics only. (The "-0.14 / -0.18 dB" once quoted for Master (b) was the
  RPR-mapped match on an older tree; at Presence 5 every committed tree from cdcebfc to c844ecc reads +0.49 / +0.44 at the
  defaults / Master 0. Neither reading was matched where the hiss is counted.)
- (2026-12-15) **P2 at the top of Master: limit under review, not a known FAIL of the amp.** The lead grid's
  Master 10 context (tests/sanity/uh20.json, pristine.lead.grid) reads P2 spread against full20s + 1 dB (-15.44). On the design's
  own drive (the mki chord equal to dc4c6e8's), Drive 7.022 passes from old Master 9.5 to 10 (-16.12 to -15.50, margin 0.06 at
  the top) and Drive 10 fails across it (-15.67 to -14.56, by 0.08 to 0.88 dB). But full20s is less compressed (comp_-6 -12.0,
  sustain x1.14) than every point of the lead grid (-14.3 at Drive 7 / Master 7.5 to -22.6 at Drive 10 / the design's Master 10,
  sustain x4.0), so the limit compares the amp's hottest point with a capture colder than its coldest. Nothing in the circuit is
  changed to chase it: no beat path, no change to Master's top on its account, K1 stays. The criterion is re-drawn from each
  reference's own curve (spread, odd, fizz against its compression over an input sweep) and ruled before the amp is read against
  it.
  **The criterion (the ruling, same day).** Spread, odd and fizz are judged at equal compression (comp_-6) against
  fresh_crunch's own input-sweep curve (TONEX "Fresh Crunch", a Soldano SLO-100), with the margins the grid already used for it:
  spread +2, fizz +3.9, odd +0.4. The rule covers every grid point, end stops included, from the compression where every capture's
  spread has become monotone; the suite derives that floor from the curves. full20s's curve (TONEX "Full 20s", Mesa 20/20 + Studio
  Pre) is printed beside each row as "the Studio Pre driven harder", for information. The reason: the brief is the Studio Pre's
  crunch at higher gain keeping the clean's pristine quality. The real Studio Pre driven harder does not keep it (full20s's spread
  goes from -16.4 to -8 as it compresses), so its curve is what the amp must beat, not the bound. The bound is the cleanest real
  amp we have at lead compression. The full20s + 1 dB point at Master 10 (2026-11-29) compared unequal drives and is withdrawn;
  nothing below it loosens. A build-to-build guard stands beside it: at the anchored points spread, odd and fizz may not worsen from
  the last accepted build by more than the measure's run-to-run spread. A red row is worked after the final Master law, the
  DC-coupled gate and the high-pass after the pair are in, since each moves the pair.

## The rules the rows are judged by

- **An event during playing** (a mute, a loss, a protection acting, or its immediate aftermath) passes under the quiet bar or
  40 dB under the speaker's peak of the 3 s before it, whichever is larger (R024; `power_thump.py`).
- **The end of the sound at a power-off** is judged on the whole trace against the end of the same note, in three bands at the speaker cone (R040, R151;
  `mute_tail.py`). The switch's own cut, above 500 Hz from 6 ms on, stays under the idle-click bar or 55 dB under the playing peak, whichever is larger.
- **Hiss:** on typical parts, within 0.5 dB of the released v0.4.1 in every audible band at matched sound, at the panels a session opens at; the noisiest chip
  is a stated tolerance beside it. Audible: from 10 dB under the threshold of hearing up (ISO 389-7), the louder version's hiss through the Eminence Legend V128 at 1 m in a silent room;
  the bands below that are printed, not judged. Every behavioral or ideal element in the signal path has its noise counted, or the run stops (R051, R052; `hiss.py`).
- **Unit spreads:** a percentile is taken only over spreads with a known distribution. An unknown is not drawn: the verdict must hold at each value it can
  take (the LM3886's speed at the sheet's 2 MHz minimum; each reading of its poles on its own). The chip-speed spread is judged to 16 kHz, with a
  typical-build row beside it (R056).
- **Sheet maximums bind by consequence** (R106). Where the corner would be a failure of function or protection (a mute stuck, a latch that arms, a switch that cannot close, a
  rating exceeded), the sheet's bound binds outright. Where it is graded and audible only by degree (hiss, a click's size), the design meets its bar at typical parts with margin, and
  the corner is run and reported. Every row runs at the corner worst for it: a loss that must be ridden through at the largest drain, a mute that must land at the slowest (R123).
- **Matched pot modules:** ANTRIEB's P, O and T are bought as a set within +/-1 % of travel of each other, with an incoming test (R067). The older draw that moved
  all three on one scale is withdrawn as evidence.
- **Headroom, two classes** (R100; `opamp_headroom.py`). A stage that carries audio keeps 1 V to its output and input limits at the worst supply and the
  hottest input. A stage that carries only a slow control quantity needs a positive margin at the guaranteed worst case and a stated consequence of crossing
  it: a small smooth shortfall passes, a step or audio through the stage takes the 1 V floor.
- **Op-amp input clamps:** at most 1 mA through any of them in any power event, a tenth of the sheets' allowance, with the path muted while it flows (R096).

## Decisions the design rests on

- **Switch-on to sound:** about 5.6 s with typical parts, up to 6.7 s at the slow corner (`protection_timing.py`). The longest element is the hold that keeps
  the amp muted after the speaker switch has closed (CHH 4.7 uF through RHH2 1M, R186), about 2.9 s of it (R032).
- **JFET feeds:** no JFET drain load or tail is fed straight from a regulator. VP and VN each run through 100 ohm + 220 uF, and Q1 to Q3 each have an RC of their
  own from the 18 V (R053), so a regulator's noise and ripple reach no gate or drain unfiltered.
- **The LM3886 sits outside the pair's loop,** at a gain of 3.21 with its own lead-lag, and the speaker switch is a pair of CSD19536KCS (R054, R094): the form with
  both the stability margin and a power-off that passes.
- **The limiter's clamps CLH and CLL** rest at a rail while the limiter does not limit (their diodes are off, so their loops are open). Their recovery when a
  clamp engages costs nothing audible: against clamps that recover a hundred times faster the output differs by -69 to -77 dB (R088, R129).
- **Mains gaps:** a complete loss of two 50 Hz cycles (40 ms) at 108 V must not mute the amp, at rest or at full power (R133; `protection_timing.py`).
- **Bought parts** are stated as what the design requires and the test that shows it, never as an order or a question to a maker (R080).

## Known faults (open)

Faults of today's design, recorded until each is cured; every one has a row in hardware/RULINGS.md.

None open. Cured: the mute's release during the power-up hold at 70 C (R119, by R146's transistors; QMZ, whose leakage it was, is gone since R186: `offstate_uh20.py`); the
mains-sense diodes' reverse voltage (R119: DAC1 / DAC2 see 80.6 V at 132 V mains; 1N4007 instead of the 75 V 1N4148 since 2026-12-23, whose 26 uA at 70 C moves
the sense node by 0.26 V of its 35 to 40 V).

**Ratings.** `ratings.py` holds every capacitor and diode against its part's voltage rating at 132 V mains, no load margin. The nearest: the AC sense's CAC at 79 % (39.3 V of 50 V) and
the hold-ups at 76 % (38.1 V of 50 V).

**Known single faults** (one part failed, the rest healthy), each harmless by what reaches the speaker: the make-up op-amp MK stuck at a rail (one thump of 15 to 16 V, below
normal full swing, no lasting DC: "Gate 1 is DC-coupled"); the mute's optocoupler LED open (the mute never comes, so when the mains goes during a full-power note the note
breaks off distorted as the switch opens 97 ms later, the chip's rails at 8 V; the speaker never sees more than the note itself, and 25 mV after it: no thump); QA, the transistor that empties the timing node, open, or what
drives it dead (QB shorted, RQA open): when the mains goes the amp neither mutes nor opens the switch (R186). A silent amp then ends in one thump of 2.5 V some 2.8 s later, over 0.1 V for 0.23 s; a loud
note clips on the sinking rails and is gone after 0.7 s, never over its own level. The DC detector keeps its own way to the switch: 3 V of DC still opens it in 0.55 s. With the mains back after 2.2 s: one peak of 3.1 V, no DC.
Ten parts of the DC detector itself (CDDC, CDTL, RDTL, RDC2, RDP1, RDRP shorted; RDC1, RDP2, XDRP, XDWA open) can fail so that it no longer sees +3 V at the output. Nothing is
heard, and harm needs a second fault.

## ANTRIEB on plain pots (v0.5, 2026-12-16)

the design rule (2026-12-09): no MCU, digital pot, DAC or firmware law ships. ANTRIEB was the last shaft with a controller behind it: the
Drive pot (an AD5292 on the firmware's law), the blend pan and the Drive output pad (two MCP41HV51s), and the limiter's threshold (an
AD5292 as the third gang, a second AD5292 for the MCU's raise / hold). Each law becomes a Vishay P11 module made to a specific taper,
read through a fixed network, all on the Drive knob's shaft. The engine models the modules (`UH20Engine.h` AntPots, its padV / padD
tables); `spice/pots.py` holds the same laws for the netlist, and `spice/blocks.py` builds the blend and the threshold amp from them.

Out of the BOM: the ATmega4809-PF, the four SN74HC138N, the nine PDB181 knob pots and their nine 100 nF caps, the L7805CV and its
10 uF, the Drive group's two MCP41HV51s (the pan and DOP) and the three AD5292s. The Drive switch at knob 0.05 and its 85 ms fade
were controller behaviour and are gone: at knob 0 the pan's wiper is on its CCW termination (2 ohm of 10k), the Drive branch 74 dB
under the clean path (Drive 0 against an ideal pan: -68.0 dB residual, +0.0027 dB level). The supply's rest load loses the L7805's
Iq (4.3 mA) and the MCU (9.0 mA); Clip's +5 V loads (2.63 mA) stay counted from +15 V until conv-clip's merge restates them
(`supply.py` REST_LOAD; the engine's IQP 0.2179095 -> 0.2046095 A).

### The modules

| module | part | network | the law it carries |
|---|---|---|---|
| DRV-P | 100k P11S cermet, total +/-5 % | divider: the shelf to its CW lug, the wiper through 47k to the gate, its CCW lug through RBOT 36.5k to TR-D's bypassed wiper (CDVB 22 uF bipolar) | its share below the wiper is levelLaw(d / 10) |
| DRV-B | 10k P11A | divider between the clean follower (CCW lug) and RPNM 11.3k 0.1 % (CW lug to the Drive inverter), wiper into the pan follower; a land at the CW lug from knob 6.70 (caps Drive share at 0.4696) | the pan dw |
| DRV-O | 10k P11A | the inverter sums Rin 1.0806M (1M + 80.6k behind CRFD 10 nF C0G, 10.8 ms high-pass clearing the 4.00 V Drive stage's asymmetric-clipping DC shift within 10 ms), Rf1 1.15M + 4.78k (from its output) and Rf2 1.879M (1M + 866k + 13.0k, from the wiper of the module across its output and the 9 V reference); a land at the reference lug below knob 7.13 | DOP, x1.069 (land) to x0.662 |
| DRV-T | 10k P11A | across the 9 V reference and ground; the threshold amp (+ input at Vp = 10.91 V) sums Rg 1.21M + 143k to ground, Rf 100k from its output, Rx 249k + 1.24k from the wiper: vth = Rf (Vp / Rg + (Vp - Vx) / (Rx + Rth)) | the round 9-10b threshold with its low-Drive raise and its hold, one track (ratiometric to the 18 V supply, as before) |
| BT-AN | 1M P11S | the bass trim's ANTRIEB rheostat (unchanged; "Made-to-order trims") | |
| PAD-D | 2.2M P11S | rheostat in the Q2 -> Q3 pad's leg, in series with PAD-V and 3.57k, R0 21.3k + 34.8 across | "The pad's V / D leg" below |

The 0.1 % pairs are E96 / E192 sums; the law ends come out within 1e-3 dB. ANTRIEB carries six modules (DRV-P, DRV-B, DRV-O,
DRV-T, BT-AN, PAD-D; seven allowed). PAD-V sits on LAUT, LAUT's fourth (level 71.3k, mute 2.2M, BT_LA 1M, PAD-V 2.2M); Volume = rotation / 10 for every LAUT module.

Shares at the knob (fraction of the track from the CCW lug; L: on its land):

| knob | DRV-P | DRV-B | DRV-O | DRV-T | PAD-D (ohm) | PAD-V + 3.57k (ohm, at Volume = knob) |
|---|---|---|---|---|---|---|
| 0 | 0.0000 | 0.0000 | L | 1.0000 | 2.20M | 2.204M |
| 1 | 0.0132 | 0.0779 | L | 0.9098 | 83.7k | 2.204M |
| 2 | 0.0177 | 0.1704 | L | 0.8153 | 33.2k | 2.204M |
| 3 | 0.0243 | 0.2821 | L | 0.7148 | 17.3k | 2.204M |
| 4 | 0.0342 | 0.4204 | L | 0.6103 | 9.77k | 2.204M |
| 5 | 0.0499 | 0.5969 | L | 0.5047 | 5.40k | 2.204M |
| 6 | 0.0763 | 0.8302 | L | 0.4014 | 2.61k | 50.7k |
| 6.70 | 0.1066 | 1.0000 (L from here) | L | 0.3330 | 1.30k | 22.2k |
| 7 | 0.1244 | L | L | 0.3052 | 583 | 17.3k |
| 7.5 | 0.1637 | L | 0.0104 | 0.2618 | L (2 ohm) | 12.1k |
| 8 | 0.2205 | L | 0.0936 | 0.2228 | L | 9.00k |
| 8.5 | 0.3054 | L | 0.2143 | 0.1895 | L | 6.92k |
| 9 | 0.4365 | L | 0.3866 | 0.1430 | L | 5.57k |
| 9.5 | 0.6470 | L | 0.6360 | 0.0669 | L | 4.45k |
| 10 | 1.0000 | L | 1.0000 | 0.0000 | L | 3.57k |

The full tables at 2.5 % of rotation are `hardware/verify/antrieb_pots.py spec`; the pad's are the engine's padV / padD.

Against the laws (nominal parts): the stage -0.0053 dB at knob 0, the pan +0.0029 below 0.05, DOP 0.0006 dB, vth 6e-5, the bass trim
0. In ngspice (`verify/blocks_check.py`): the threshold amp 0.00000 dB against DRV-T and 0.00006 dB against the law; the blend's worst
residual -19.0 dB at pan 1 / DOP 1.155, the same as 3ba10b5's own check (its test drive clips at 0.23 V: pre-existing).

**Tolerances.** Vishay P11 data sheet, document 51031 (revision 19-Jun-2026): electrical travel 270 +/- 10 degrees, 2 ohm ends;
the specific-taper modules to Vishay's custom sheet MS7640-2509. Every made-to-order module is specified at 266-280 degrees of
travel (the sheet's +/-10 alone is not cited). DRV-P is a cermet P11S at +/-5 % total. Everything else (+/-10 % totals, the taper
conformity) is ratio-only in these networks: a divider's share does not move with its total, and DRV-O / DRV-T see the module's
Thevenin resistance against 3.16M / 250k: +/-10 % on the total moves DOP by at most 0.0001 dB and the threshold by at most
0.0066 dB (2.8 mV).

### P, O and T: a matched set

The knee along Drive at clean Master 3 (the suite's THD-along-gain rule for an exempt knob, amp_sanity's cliffs) is the row with
least room: 5.27 dB/dB against 6 on 3ba10b5. It reads the Drive stage's gain (DRV-P) against the pad that follows it (DRV-O) and
the limiter's threshold (DRV-T), so a travel difference between those modules moves it, where a travel common to all does not.
The remedies, in order:

1. **One wiper through a fixed network.** No pair can share one. Each wiper is a node of a different circuit: DRV-P's carries the
   guitar signal at the Drive stage's gate, and its DC is the bias (both its ends sit at 0.7 V through the shelf's coupling and
   RBOT), so it holds no DC copy of the share; DRV-O's is in the inverter's feedback at the Drive branch's signal; DRV-T's is a DC
   ratio of the 9 V reference. Carrying one into another takes a voltage-controlled gain (the parts this shaft just shed). And DRV-O
   is flat on its land below knob 7.13 while DRV-P and DRV-T move there: no fixed linear network maps either onto it.
2. **Tracking sensitivity in the fit's objective.** For a fixed law L, a travel error delta gives L(theta (1 + delta)) whatever the
   taper, so a refit of the tapers cannot lower the sensitivity; only the laws could (below).
3. **A tracking requirement.** As follows.

The knee at clean Master 3 on the branch (nominal 5.29 dB/dB; limit 6), one travel off at a time (tau: the module's electrical
travel over nominal; + is longer, so it reaches each value later on the knob) and pairs moved opposite ways (P +d with O -d: a
2d travel difference):

| case | knee | | case | knee |
|---|---|---|---|---|
| nominal | 5.29 | | all four common +3.70 % | 5.20 |
| P +1 / +3 / +3.70 % | 5.42 / 5.80 / **6.04** | | all four common -1.48 % | 5.32 |
| P -1 / -1.48 % | 5.15 / 5.08 | | O +3.70 / -1.48 % | 4.76 / 5.57 |
| T +3.70 / -1.48 % | 5.29 / 5.28 | | P-T difference +1 / +2 / -1 / -2 % | 5.35 / 5.42 / 5.22 / 5.15 |
| P-O difference +1 / +2 / +2.5 / +3 % | 5.45 / 5.63 / 5.72 / 5.82 | | P-O difference -1 / -2 % | 5.14 / 5.00 |
| O-T difference +1 / +2 % | 5.20 / 5.12 | | O-T difference -1 / -2 % | 5.37 / 5.47 |

- **Common travel is harmless** (5.20 / 5.32 at the window's ends): what moves the knee is P against O, the Drive stage's gain
  running ahead of or behind the pad after it. T barely moves it here (the limiter is not working at clean Master 3).
- **Sensitivity:** about +0.17 dB/dB per % of P-O difference (P longer, or O shorter), +0.13 to +0.2 for P alone.
- **The largest passing difference** is P-O +3 % (5.82); P alone fails at +3.70 % (6.04) and passes at +3 % (5.80), so the knee
  holds to about 3.5 % of travel difference between P and O (9.5 degrees of 270).
- **Without a requirement it fails:** independent modules anywhere in 266-280 degrees put P-O up to 5.2 % apart.
- **The requirement:** P, O and T matched within +/-1 % of electrical travel (+/-2.7 degrees) about the set's own travel, so no
  two are more than 2 % apart. The worst pair at 2 % reads 5.63 (P-O); margin to the limit 0.37 dB/dB, and the set could be about
  1.75 times looser (3.5 % apart) before the knee fails. The set's common travel (266-280 degrees) moves it -0.09 / +0.03.
- **Incoming test** (per shaft, before assembly, at the shaft's own stops): each module's wiper ratio at 3 named angles, against
  the drawing's table at the same angle, and the travel each ratio implies: P at 25 / 50 / 75 % of travel (its table: 0.0207 /
  0.0499 / 0.1637 at 2.5 / 5 / 7.5), O at 80 / 90 / 100 % (0.0857 / 0.3664 / 1.0), T at 25 / 50 / 75 % (0.7657 / 0.5047 / 0.2618).
  Reject a set whose implied travels differ by more than 2 % (P against O, P against T, O against T), which keeps every pair
  inside +/-1 % of the set's mean.

### The pad's V / D leg

The Q2 -> Q3 pad's depth (padDbLaw: PAD_LEAD's smoothstep less 1.8 min(d / 6, 1) padEase(V - 5)) was a digital pot on two
knobs. As built it is a rheostat leg, R3VD = R0 || (PAD-V + 3.57k + PAD-D), read with CLIP-H's 10.004k track across it against the
pad's 6.8k rest: PAD-D (2.2M P11S) on ANTRIEB, PAD-V (2.2M P11S) on LAUT (Volume = rotation / 10, as every LAUT module), R0 = 21.3k
+ 34.8 ohm (0.1 % and 1 %), which makes the rest exact at Drive 0 and Volume <= 5: G0 = 1 / RREST - 1 / (2 (RT + RE) + RSV) with
RREST = 1 / (1 / 6800 - 1 / RH). PAD-V's land is joined to its far lug at Volume <= 5 (the whole track) and it ends on its 2 ohm
termination at Volume 10; the fixed 3.57k (0.1 %) in series is the leg's value there, so the module never has to reach a few ohms
inside its track. PAD-D's whole track is in at ANTRIEB 0 and a land at its near lug takes over from ANTRIEB 7.5.

**The interface with Clip.** The leg is the engine's (padDb) on this branch; it enters the netlist with conv-clip's merge, as R3VD
in place of R3B's two AD5293s, with CLIP-H's 10.004k track across it (the value the fit read). Until then rhythm.py's R3B stands,
and no_programmable's AD5293 FAIL with it.

The two tracks are a joint minimax fit to the law over the Volume x Drive plane (tables at 2.5 % of rotation; PAD-V PCHIP in the
log of RSV + module, PAD-D PCHIP in log ohms; the engine's AntPots::padV / padD and pots.py's PADV_R / PADD_R are the same
tables):

| | worst | where |
|---|---|---|
| the fit's residual against the law, 0.125 grid | 0.4511 dB | Volume 6.875, ANTRIEB 3.25 |
| the same, 0.01 grid | 0.4512 dB | Volume 6.87, ANTRIEB 3.20 |
| Volume <= 5 (every ANTRIEB) | -0.0125 dB | |
| Volume 10, ANTRIEB 10 | -8.881 dB (the law's depth) | |

The series value was swept: 3.48k 0.527 dB, 3.57k 0.4511 (chosen), 3.65k 0.4529. Without it (the module alone to its stop) the
module-log fit read 0.501 dB and stopped 3.52k short of the law at Volume 10. The 0.451 dB stands as built (the ruling,
2026-12-16: the +/-0.45 once quoted was the fit's own figure rounded, not a limit).

**PAD-V's travel** (made to order, 266-280 degrees, specified beside BT_LA's >= 266), scored under the gate rule at the lead
(Drive 8.876) and at Drive 6, Volume 5.5-10, alone and against LAUT's level module at the opposite end of the window (the level
module's travel moves LAUT's other modules with it):

| corner | worst, lead | worst, Drive 6 |
|---|---|---|
| PAD-V 280 degrees | 0.132 dB (Volume 9.5) | 0.129 (9.5) |
| PAD-V 266 | 0.065 (9.8) | 0.036 (9.5) |
| PAD-V 280, level module 266 | 0.256 (9.8) | 0.131 (9.5) |
| PAD-V 266, level module 280 | 0.226 (9.5) | 0.130 (9.5) |

Every row passes with half the limit spare, so PAD-V needs no tracking requirement against LAUT's level module. Volume 10 reads 0
in every corner: the knob reaches the termination past the mark.

### Readings

- **The merge gate against 3ba10b5** (pristine grids at lead Master 7.5 / 9.5 / 10 and crunch, the level ladder, the voice R; nominal
  parts): no row moved by 0.1 dB (largest: lows -0.038, fizz -0.036, spread -0.010, odd -0.009, sustain -0.008, compression
  +0.011); verdicts unchanged (M9.5 spread 1/11, M10 spread 8/11 failing on both); the ladders' floor lines identical (-0.124,
  -0.118, -0.029); voice R 1.00000 at all six settings on the four DIs, crest 0.00 dB, level -0.01 dB (the 13.3 mA lighter rest
  load and the 2 ohm ends).
- **Goldens:** against 3ba10b5's engine the change moves them by -62 to -71 dB (drive_edge -62.2, drive_lead -71.1; the six others
  -66.4 to -69.1). 3ba10b5 itself fails all eight (stale since cdcebfc); they are regenerated once, at the final merge.
- **Drive 0:** the Drive branch's leak through the pan's 2 ohm end, -68.0 dB residual and +0.0027 dB against an ideal pan.
- **Slow Drive sweep** 0 -> 0.2 -> 0 under a DI: HF over 4 kHz, moving against static, +0.21 dB at most (3ba10b5 +0.22); level
  0..+0.2812 dB (static Drive 0.2: +0.2793).
- **Hiss** (`input_noise_speaker.py`, A-weighted, against 3ba10b5): D0/M5 short and humbucker and Bass 10 +0.000 dB, D5/M6.5 -0.011,
  D10/M9.5 -0.010.
- **The solver** (JfetKit, its own commit 15ed38d): three defects that the ANTRIEB tables exposed at "all on 10" (-79.1 dB against
  the -95 limit; -126.1 after). On the stock engine it changes no render: 3ba10b5 with and without it is bit-identical at all on
  10, all on 10 at Drive 0, the pristine sweep at D10 / M10 and D9.70 / M10, D8 / Clip 10 at 220 Hz 0.1 V, and the P2 cells at
  Master 10 (D10 / M10 spread excess +0.24 either way).
- **Single modules under the gate rule** (`hardware/verify/antrieb_rows.py`, on the amp's renders: a knob position passes if,
  within +/-1/3 of a number, the unit gives the nominal sound at that position within 0.5 dB in every audible third-octave band and in level, p95 over the
  units; 12 units a module, each drawn on P11's tolerances with the made-to-order travel 266-280 degrees; the knob may go past a
  mark to its stop, 0.46 beyond): every row passes.

| module | context | Drive 1 | 3 | 5 | 6.5 | 7.5 | 8.5 | 9.25 | 10 |
|---|---|---|---|---|---|---|---|---|---|
| DRV-P | clean | 0.013 | 0.022 | 0.016 | | 0.022 | | 0.225 | 0.043 |
| DRV-B | clean | 0.006 | 0.005 | 0.006 | 0.012 | | | | |
| DRV-O | clean | | | | | 0.006 | 0.059 | 0.124 | 0.014 |
| DRV-T | crunch | | 0.003 | | | 0.010 | | 0.060 | |

  (dB, p95; worst unit: DRV-P 0.269 at 9.25.) Read at the mark itself, without the stop's extra turn, a 280-degree DRV-P misses
  Drive 10 by 0.68 dB (p95): the long unit has not reached its termination at the mark, and the player reaches it 0.18 past.
## The output's standing DC is trimmed at build: TR-OUT (2026-12-24, R162)

**The fault.** The LM3886 may have 10 mV of input offset, and that stands on the speaker: 11.0 mV with its bias currents and the resistors above. Nobody hears DC. But when the
speaker switch opens after the power goes, the cone springs back from where the DC held it and rings at its resonance, and the speaker itself then makes about DC / Qes at its
terminals: 17.5 mV in band in the whole amp, over the bar of 8.67 mV. Older rows had a chip without offset, or a resistor for a load, which cannot ring.

**The cure.** TR-OUT, 100k and 25 turns across +/-15 V, feeds the foot of the LM3886's feedback divider through ROI 2.67M. CLG shorts that foot for audio, so the response moves by 0.00001 dB
and the rails' noise does not reach the speaker; at DC the current runs through RLF and moves the output by +/-15.4 mV, 1.4 times the worst offset. `verify/offset_trim.py` has
the range, the set point and the drift: with the build's three readings (Calibration, step 6) at most 2.4 mV stands with the chip's die anywhere from 15 to 134 C. The corners
`lm-trim+` and `lm-trim-` are 2.5 mV. The sheet gives no drift; the 0.6 mV the build allows between cold and hot stands in for it, so it is also on the list for the first build.

**The speakers.** How hard the cone springs back depends on the motor (the electrical Q), not on how freely the cone rings. The silent rows run into three speakers: Qms 20 at 50 Hz and at
120 Hz with this amp's own motor (Qes 0.6), and an Electro-Voice EVM12L Classic (55 Hz, Qms 4.37, Qes 0.245), which gives 2.9 mV of click per mV of DC.

| the most in band at the speaker, limit 8.67 mV | EVM12L | 50 Hz | 120 Hz |
|---|---|---|---|
| power-off in silence | 8.19 mV | 8.19 mV | 8.19 mV |
| power-on | 7.73 mV | 5.52 mV | 5.51 mV |

**An amp nobody trimmed** stands at 11 mV, one trimmed to the wrong end at 26 mV: a click of up to 45 or 108 mV when it is switched off, 0.1 mW in the speaker, and nothing else.

**Not taken:** a slower opening of the switch (8 times as slow for the same cure, and it would eat the time the mute needs before the rails fall), a resistor across the speaker or
across the switch (13 to 17 mV left), a servo (it senses the speaker but cannot reach the chip).

## No DC servo (2026-12-23, R153)

**The fault.** The servo below sensed the speaker and corrected gate 1. "The LM3886 outside the global loop" (L) then put the tap amplifier and a Sallen-Key high-pass
between the two, so gate 1's DC no longer reaches the speaker: a 5 mV step at gate 1 leaves 0.00 mV there after 0.5 s. An integrator whose input it cannot move winds up on any
offset: with 10 mV at the LM3886's input, -6.9 V after 20 s and still running at 0.35 V/s, to its limit near -13 V, -0.88 V at gate 1. There, at Volume and
Master 10 (220 Hz), the level is 0.59 dB down and the second harmonic goes from -33.6 to -19.8 dB. No run had shown it, since every LM3886 in them was without offset.
While it acted it also fed low E back to the gate, 43 dB down, and let go for a second after a loud note.

**The cure** is to take it out. The high-pass blocks the pair's DC, so a mismatch only stands at the tap amplifier, which swings -14.98 to +17.98 V: 47 mV for a pair 50 mV apart.
Gone: the LT1012 integrator, its OPA197 and J201, the detector, 10 uF of film, the trimmer RVT with RTR, the jumper JPSV and the calibration's seventh step, and the hold with its two
optocouplers. RL1B goes from 100k (511k beside it) to 84.5k, to ground, so the level is what it was. The engine before and after, four recordings at four settings: R 1.000000, level
within 0.007 dB, every third octave within 0.012 dB; below 40 Hz up to +0.6 dB at 15 Hz, 63 dB under the band.

**A mismatched pair** (Vs1 0.05 V apart and beta 16 % apart at either end of the accepted range, both ways round; MK's offset and the mute shunts' 70 C leakage in; everything at 10; four recordings):

| | nominal pair | mismatched, 0 / 25 / 70 C |
|---|---|---|
| DC at the tap | 121 to 122 mV | 73 to 160 mV |
| peak at the tap (limits -14.98 / +17.98 V) | 4.90 V | 4.95 V |
| second harmonic, 220 Hz | -15.0 dB | -14.5 to -15.7 dB |
| the four recordings against the nominal pair | - | R 0.99975 or more, level within 0.06 dB |

(STUDY stamps: `level_pots_dc.py`'s deck with the leakage of the mute shunts added.)

## The Drive blend's rest has a follower (2026-12-24, R154)

The blend (BN1 to BN3) rested at +4 V (2.1 V since R164: 75.0k): 34.8k over 10.0k from the 18 V, 100 uF at the node (CBSD). DRV-O's 10k module runs from the Drive inverter's output (BN2) to that rest, and it hung on the
capacitor itself. At power-on the Drive stage's drain climbs to 17 V and BN2, an inverter behind 10 uF and 1M, stands at its lower rail for more than a second: the module pulled the rest to
-3.6 V, reverse voltage on an electrolytic, and since BN2 follows the rest, the two came back together slowly. The rest was at 2.9 V when the mute let go (6.0 s) and still moving at 9 s.
`ratings.py` found it once the whole amp was among its cases; the sweep before had left that case out, which now counts as a failure.

An OPA2197 half that was spare (BRB, on +18 / -15 V) stands between the capacitor and everything that uses the rest. The capacitor sees the divider and a high-impedance input only, so no output can
pull it. The engine always had a fixed rest there, so it does not change.

| from cold, 132 V mains, everything at 10 (Drive 10) | 0.1 s | 0.5 | 1.0 | 2.0 | 4.0 | 6.0 | 8.0 | 10.9 |
|---|---|---|---|---|---|---|---|---|
| the capacitor (vrbl), V | 0.17 | 1.68 | 2.79 | 3.68 | 3.99 | 4.02 | 4.02 | 4.02 |
| BN2's output, V | -0.53 | -8.47 | -8.97 | 0.57 | 2.67 | 3.02 | 3.21 | 3.41 |

The capacitor climbs from zero and never reverses; the follower's output equals it at every instant, through both rails' rise, so it does not latch (the OPA197's inputs take the whole supply between
them and its output does not flip: SBOS737). At the un-mute the rest is within 2 mV of where it ends; at Drive 5 it is the same to a millivolt. What still creeps is BN2's own output, as its
input's 10 uF finishes through 1M (10 s): 0.11 V/s at Drive 10 and 0.18 at Drive 5, so 4 mV at most behind Clip's 22 ms coupling. It stands 1.0 and 1.8 V under the rest at the un-mute; the largest swing
known there, 12.8 V down, still ends 4.4 V short of the -15 V rail. A half stuck at a rail cannot reach the capacitor either:
only an op-amp input hangs on it.

## Clip runs at a lower level, and Volume gives the rest back (2026-12-24, R164)

**The fault.** The first follower swings 17 V in all. A coupling capacitor takes the mean out, so a narrow pulse stands almost its whole height on one side: a 10 % train at the
recordings' peak needs 15.4 V down in one polarity and 11.9 V up in the other. Clip's block had 13.2 and 13.3 V about its rest at low supplies, and that rest (+3.0 V, R108) was
placed for real playing, which is one-sided (-12.2 / +7.2 V). With the pulse pointing up, Clip's input follower limited by 1.5 V, 28 to 46 dB under the signal where 50 is
the limit. No other rest cures it: both polarities together need 27.3 V of the 26.5 there are. The stages after the block (CO, the blend, the limiter's make-up) carry the
same swing on +18 / -15 V and had 0.4 to 0.7 V too little in one of them.

**The cure.**

| Where | Before | Now |
|---|---|---|
| Clip's input (CCIN, RCIA, RCIB) | 0.22 uF into 100k | 1 uF into 6.65k over 15.4k: x 0.698, still 7.2 Hz (R184: 0.62 uF, 11.6 Hz) |
| The block's rest | +3.0 V (49.9k, 10.0k, 100 uF, a follower) | ground; those parts are gone |
| The LEDs' drive (CLIP-D: RCTA, RCTW, RCTG) | 3.83k, 1.87k, 2.37k | 2.67k, 1.30k, 13.2k: the LEDs see the voltage they saw |
| The return (CLIP-R: RCRF, RCRW, RCRG) | 2.46k, 1.40k, 1.29k | 2.94k, 1.67k, 5.90k |
| Clip's output stage (CO) | x 1 (four 10k) | x 1.325 (16.5k; three 10.0k): to 0.925 of the follower |
| Volume's fixed resistor (RVS) | 28.7k | 21.3k: the last 0.67 dB |
| The limiter's input (RLA, RLSH, CLIN) | 97.6k, 88.7k, 12.2 nF | 88.7k, 82.5k, 13.3 nF: its threshold stays where it was |
| The Drive branch's inverter (RRFD) | 1M | 1.0806M: the two branches keep their balance |
| The rests of CO and the blend | 4.02 V (34.8k) | 2.12 V (75.0k; at CO 1.9 V, its divider loaded): centered on the pulses |
| The make-up amp's rest (BLMK), and the detector's offset resistor (RDTR) | 4.09 V (29.4k), 130k | 2.77 V (18.2k), 210k |

CO alone can't make up all of it: at Clip 0 a pulse train 12 dB over the recordings needs 31.3 V at full level and CO has 29.8. Volume's fixed resistor throws 2.9 dB away
anyway, so it is the place for the rest.

**Measured** (one tree, the circuit as built, minimum supply for the parts and nominal signal; every figure by simulation):

- Real playing, the recordings 12 dB louder than recorded, at four settings: every stage keeps 1 V or more. The least: Sag's gain stage 1.49 V, the make-up stage 1.85, the pair's tail 1.65.
- Pulse trains of 10 to 90 % at 0, +3, +6, +9 and +12 dB, everything at 10 and the same at Clip 0 / Sag 0: all 100 rows pass. Clip's input follower, the fault this began with, has 2.87 and 2.07 V in hand below and above.
  Sag's gain stage and the make-up stage are over their knee for the narrow pulses, by at most 1.55 and 0.94 V; what that adds between the pulses is at least 63 dB under the signal (50 asked).
- The engine against the netlist: worst third octave -80 dB at the defaults, -64 dB at Clip 10, -39 dB with Volume, Drive, Master and Sag at 10. Small signals: within 0.18 dB from 50 Hz to 16 kHz.
- The sound against the circuit before, 405 settings of Volume, Treble, Bass, Drive and Clip on two recordings: at most 0.3 dB in level and in any third octave, **except Volume 10 with Treble at 0 or 5:
  46 of the 810 rows are over, by up to +0.57 dB at 6.3 kHz (Treble 0), in bands 15 to 42 dB under the loudest one; their level is within 0.17 dB.** The defaults on four recordings: 0.06 dB in level, 0.08 dB in any
  third octave. The cause is Volume's fixed resistor: at 10 the pot is a short, so the tone stack sees the resistor and the mute alone. A second resistor behind the wiper (2k) halves the rows at 10 and
  moves the defaults by 0.28 dB; with 19.6k in place of 21.3k they come back and the rows at 10 grow to 0.73. More of the level made up in CO (0.949 in place of 0.925) would do it, and takes the pulse
  headroom back. So 21.3k alone stays, and those rows stay listed as FAIL.
- Volume's quarters change by 0.11 dB at most (the smallest is 1.7 dB, the largest 40 % of the travel). The limiter's threshold against the output moves by 0.12 dB at most.
- The LEDs' drive over 15 positions of Clip: within 0.020 dB of the circuit before (the resistors' rounding alone is 0.017).
- Hiss against the circuit before: +0.05 dB at worst in any third octave from 100 Hz to 16 kHz.

## C3's summer is an OPA140, for the low hiss (2026-12-24, R165)

A 0.4.1 session at Treble 4 / Presence 6 opened with 0.66 dB more hiss at 250 Hz and 0.56 at 315 Hz than 0.4.1 has, at equal loudness; 0.5 is the limit. Both bands lie 6 to 10 dB under the threshold of
hearing. The largest sources there are the pots and the JFETs, which both versions have; what 0.5.0 adds is C3's summer (K3SUM), 9 % of the hiss at 250 Hz. An OPA2197 half has 10.5 nV/rtHz at 100 Hz and 5.5 at
1 kHz, an OPA140 5.8 and 5.1 (TI SBOS498F). With an OPA140 there it is 0.46 and 0.40 dB. The op-amps on +18 / -15 V had one spare half, so the number of packages stays the same.
The OPA140's guaranteed swing at 2 kOhm is larger than the OPA2197's (0.35 against 0.6 V from each rail). Its supply limit is the same 36 V; the most here is 34.9.

## Two capacitors behind the bass trim, and 0.62 uF into Clip (2026-12-26, R184)

A soft note right after a loud passage came out up to 3.2 dB weak at Volume 10, Drive 10, Bass 10 (55 Hz, 50 ms after the stop; Clip 10). The loud
passage's slow swing charges the crunch's coupling at Q2's gate, C3's 22 nF passes it on, and Q3 runs nearly shut until the charge has gone, 22 ms at a time.
Two capacitors held it: C2B, 205 nF into the 100k gate leak, and Clip's 1 uF into 22.05k.

- **The bass trim has a capacitor for each knob's module.** C2A 15 nF || (C2B 205 nF + rv, LAUT's module) || (C2D 68 nF + rd, ANTRIEB's). Before, one
  205 nF fed both modules. At Volume 5 and below rv is near 0, so the clean voice keeps its 205 nF; at Volume 10 with Drive up only 15 + 68 nF are left, and
  the gate's charge goes 2.6 times as fast. One film capacitor more.
- **Clip's input coupling is 0.62 uF** (0.47 + 0.15 uF, film, 5 %) into the same 22.05k. 0.47 uF alone costs 0.24 dB at 80 Hz; 0.68 uF at +10 % is over the limit.

| | before (suite 360d4ea) | now (suite 7013e28) | limit |
|---|---|---|---|
| tones, 1536 readings: over the limit / at worst | 70 / -3.21 dB | 0 / -0.75 dB | 1 dB from 50 ms, 0.5 dB from 200 ms |
| recordings 6 dB up, 192 readings | 6 / -1.73 dB | 0 / +0.44 dB | the same |
| capacitors at their ends (Volume 10, Bass 10) | | 0.82 dB at worst | the same |
| the 26 presets' third octaves from 80 Hz up | | -0.12 to +0.13 dB | 0.15 dB |
| the 26 presets at 63 Hz | | -0.18 dB | 0.4 dB |
| the 26 presets' distortion | | 0.03 points | 0.2 points |
| hiss, per audible band | | +0.03 dB | 0.5 dB |

For information, not a pass: in the first 20 ms after the stop, which the suite does not read, the soft note is still up to 12.2 dB weak (18.7 dB before; Volume 10,
Bass 10, Drive 10, Treble 0, Clip 10, after a full-scale 55 Hz tone). From 50 ms on it is inside the limit.

## Every op-amp stage's phase margin (2026-12-26, R184)

`verify/stageloop.py` breaks each stage's loop at its - input, with the part's own input capacitance, 5 pF of board (20 pF more where wires go to a switch or a
pot) and 100 pF at the output, at the panel setting where the margin is least. The rule: 45 degrees or more, and 20 dB of loop at 10 kHz. 17 stages needed a
C0G capacitor (MARGIN_CAPS in `rhythm.py`). The inverter of the Drive blend, BN2, takes a pair, CMG1 across its feedback and CMG18 across RRFD, picked by
meter from ten to within 0.1 pF of each other: one alone unbalances the blend. The clean and the driven sound change by -73 dB at most, -68 dB with the pair at its worst mismatch
(limit -60 dB). "Ends" is the worse of all 18 at their lowest and all at their highest value.

| Stage | Part | Capacitor | Margin (deg) | At the ends | Crossover (MHz) | Loop at 10 kHz (dB) | Least at |
|---|---|---|---|---|---|---|---|
| DTA | OPA197 | CMG17 (4.7 pF) | 50.1 | 50.0 | 7.48 | 59 | a negative half-wave |
| LTS | OPA197 |  | 50.3 | 50.3 | 1.38 | 43 | sag 1 |
| CRW | OPA197 |  | 53.7 | 53.4 | 7.48 | 69 | jubilee 10 drive 10 |
| BUFI | OPA1655 |  | 53.9 | 53.9 | 17.43 | 66 | all at 5 |
| CLX | OPA197 |  | 54.2 | 54.2 | 8.73 | 60 | jubilee 10 drive 10 |
| CLL | OPA197 |  | 54.6 | 54.6 | 6.93 | 58 | jubilee 10 drive 10 |
| BLMR | OPA197 |  | 55.7 | 55.7 | 8.73 | 60 | jubilee 10 drive 10 |
| VRB | OPA197 |  | 55.9 | 55.9 | 8.73 | 60 | volume 10 sag 10 |
| BRB | OPA197 |  | 57.0 | 57.0 | 8.73 | 60 | all at 5 |
| BN1 | OPA197 |  | 57.1 | 57.1 | 8.73 | 60 | all at 5 |
| LREF | OPA197 |  | 57.2 | 57.2 | 8.73 | 60 | all at 5 |
| CLA | OPA197 |  | 57.2 | 57.2 | 8.73 | 60 | jubilee 10 drive 10 |
| CLH | OPA197 |  | 57.9 | 57.9 | 8.73 | 60 | clamping |
| BUFD | OPA197 |  | 58.1 | 58.0 | 8.73 | 60 | drive 5 |
| LSB | OPA197 |  | 58.2 | 58.2 | 8.73 | 60 | all at 5 |
| THB | OPA197 |  | 58.2 | 58.2 | 8.73 | 60 | jubilee 10 drive 10 |
| BN3 | OPA197 |  | 58.3 | 58.3 | 8.73 | 60 | treble 10 middle 10 bass 10 presence 10 |
| BUF3 | OPA197 |  | 58.3 | 58.3 | 8.73 | 76 | jubilee 10 drive 10 |
| TRB | OPA197 |  | 58.3 | 58.3 | 8.73 | 60 | all at 5 |
| SRV | OPA197 |  | 58.3 | 58.3 | 8.73 | 60 | all at 5 |
| BUF1 | OPA197 |  | 58.3 | 58.3 | 8.73 | 60 | jubilee 10 drive 10 |
| BD2 | OPA197 |  | 58.3 | 58.3 | 8.73 | 60 | treble 10 middle 10 bass 10 presence 10 |
| BRF | OPA197 |  | 58.4 | 58.4 | 8.73 | 60 | treble 10 middle 10 bass 10 presence 10 |
| CLW | OPA197 |  | 58.5 | 58.5 | 8.73 | 60 | jubilee 10 drive 10 |
| K3FOL | OPA197 |  | 59.6 | 59.6 | 8.08 | 58 | volume 0 master 0 |
| LTT | OPA197 |  | 60.5 | 60.5 | 8.08 | 60 | drive 5 |
| BSK | OPA197 |  | 61.1 | 61.1 | 8.73 | 59 | treble 0 bass 0 presence 0 |
| CLR | OPA197 | CMG16 (47 pF) | 62.2 | 61.6 | 5.94 | 58 | jubilee 10 drive 10 |
| SBV | OPA2134 |  | 62.5 | 62.5 | 7.48 | 58 | volume 0 master 0 |
| K3INV | OPA197 | CMG11 (47 pF) | 63.5 | 63.4 | 6.93 | 59 | volume 0 master 0 |
| SBF | OPA2134 |  | 64.4 | 64.4 | 6.93 | 58 | all at 5 |
| SNA | OPA197 |  | 65.1 | 65.1 | 5.50 | 55 | a negative half-wave |
| TRD | OPA197 | CMG7 (22 pF) | 69.2 | 68.9 | 5.94 | 54 | jubilee 10 drive 10 |
| SHQ | OPA197 | CMG8 (22 pF) | 70.9 | 70.6 | 5.94 | 54 | volume 0 master 0 |
| INN | OPA197 | CMG9 (22 pF) | 71.0 | 70.7 | 5.94 | 54 | all at 5 |
| SHP | OPA197 | CMG5 (10 pF) | 71.7 | 70.9 | 2.36 | 56 | treble 0 bass 0 presence 0 |
| SHB | OPA197 | CMG15 (10 pF) | 72.3 | 71.4 | 2.36 | 52 | treble 0 bass 0 presence 0 |
| BN2 | OPA197 | CMG1, CMG18 (1 pF each) | 73.9 | 71.4 | 0.64 | 54 | jubilee 10 drive 10 |
| INP | OPA197 | CMG4 (10 pF) | 73.1 | 72.9 | 4.04 | 57 | jubilee 10 drive 10 |
| LPO | OPA197 | CMG12 (22 pF) | 73.5 | 73.1 | 5.50 | 52 | treble 10 middle 10 bass 10 presence 10 |
| CT | OPA197 | CMG6 (10 pF) | 73.3 | 73.2 | 4.04 | 55 | all at 5 |
| MK | OPA197 | CMG13 (22 pF) | 73.8 | 73.5 | 5.50 | 53 | treble 10 middle 10 bass 10 presence 10 |
| CO | OPA197 | CMG10 (15 pF) | 74.4 | 74.0 | 5.09 | 52 | all at 5 |
| LTI | OPA197 | CMG2 (4.7 pF) | 76.6 | 76.4 | 2.55 | 58 | volume 10 sag 10 |
| TH | OPA197 | CMG3 (4.7 pF) | 76.6 | 76.4 | 2.55 | 57 | drive 5 |
| DTB | OPA197 | CMG14 (10 pF) | 82.1 | 81.6 | 4.04 | 46 | all at 5 |
| BLMK | OPA197 |  | 82.4 | 82.4 | 0.81 | 39 | jubilee 10 drive 10 |
| SNB | OPA197 |  | 85.1 | 85.1 | 0.51 | 35 | jubilee 10 drive 10 |
| K3SUM | OPA2140 |  | 88.2 | 88.2 | 0.43 | 33 | jubilee 10 drive 10 |
| SAS | OPA197 |  | 102.4 | 102.4 | 0.43 | 30 | drive 5 |

## Clip's input coupling is 0.22 uF (2026-12-24, R156)

(R164: 1 uF into the 22.05k of the block's divider, the same 22 ms. R184: 0.62 uF, 14 ms.)


CCIN into 100k (RCIB) was 2.2 uF, 0.22 s. It takes the mean of whatever the first follower plays, and a loud note's mean is not zero: after a burst 12 dB over the note, the LEDs' bias was still off by that
charge, and a 196 Hz note at Clip 10 stayed 0.2 dB low at 60 ms. With one group of states at a time carried over from the loud render into the quiet one, this capacitor alone made -27.3 of
the -27.6 dB of departure; the limiter made none. At 0.22 uF it is over in 22 ms. The cost is 0.03 dB at 82 Hz and 0.13 dB at 41 Hz.
Four recordings, 0.22 against 2.2 uF: R 0.9996 or better at Clip 3, 5 and 10 with Volume 5 and 10, 0.9977 with everything at 10; level within 0.013 dB. The DC at the block is
the same: the same 100k carries the same bias current. The 196 Hz note is at -46.3 dB from 40 ms and -58.1 from 100 (limits -40, -50).

**What is left of a loud note in the first 20 ms (`tools/memory_check.py`, R159).** The limits for clean notes are 20 dB under the note in the first 20 ms (under 1 dB of level, right after a note 12 dB louder),
30 from 20 ms, 40 from 40 ms and 50 from 100 ms. The first two were set with these results known. What stands there is no part's wrong charge: it is the ordinary tail of every coupling, each compressed by a
different amount in the loud stretch, while the check subtracts them all with one factor. With one group of states at a time carried over, no group holds more than -34.3 dB at Volume 10 / Master 10, 196 Hz,
-42 dBFS (all together -26.5); a factor per group, fourteen of them, 0 to 1, brings four such notes from -24.7..-28.0 to -32.2..-36.2 dB. Fourteen factors flatter a fit, so that stays a note, not the check.

**After a loud note at the top of the knobs: worse than v0.4.1 in places, accepted by ruling (R160).** The same check judges clipped notes per third octave, 1 dB from 60 ms and 0.5 dB from 150 ms. This circuit
fails 15 of 32 clipped notes (v0.4.1: 24 of 42) and one of 40 clean ones: Drive 10 / Volume 10, 660 Hz at -42 dBFS, -15.2 dB in the first 20 ms and -29.3 in the next (its distortion is 3.0 %, on the line between
the two rules). They stay printed as FAIL. The condition for a later version's list was "no worse than v0.4.1 in every audible band", by the change against the whole note. It is not met; it was set aside, for these reasons:
- The one round allowed found no cure without a cost. The slow part is bias: Q2's and Q3's 22 uF source capacitors store charge when a stage is driven hard, and the bass shelf's 4.7 uF input coupling passes it on (115 ms).
  With 10 uF and 1 uF, 13 of 33 clipped notes fail and no clean one, but 41 / 82 / 165 Hz fall by 1.4 / 0.4 / 0.1 dB. Winning those lows back in the shelf (75k with 0.33 uF across it, in series with its feedback
  resistor) brings the slow tail back: 15 of 31 fail, and 660 Hz is worse than now.
- From 150 ms the largest change in any audible band is smaller than v0.4.1's at all eight settings, by 7 dB at Volume 10 / Master 10.
- Against it: from 60 ms it is larger than v0.4.1's at Drive 5, Drive 10 / Volume 10 and Volume 3. These three are worse than the release there, all at least 33 dB under the note; at Volume 3 nothing fails.

| largest change in an audible band against the whole note, dB | from 60 ms, now | v0.4.1 | from 150 ms, now | v0.4.1 |
|---|---|---|---|---|
| defaults | -53.4 | -45.7 | -63.3 | -50.9 |
| Volume 3 | **-53.8** | -55.2 | -63.5 | -62.5 |
| Volume 10 / Master 10 | -28.3 | -20.9 | -32.7 | -25.4 |
| Drive 5 | **-35.4** | -38.5 | -47.7 | -40.7 |
| Drive 10 / Volume 10 | **-33.4** | -35.5 | -47.3 | -40.5 |
| Clip 10 | -54.2 | -17.0 | -63.3 | -26.3 |
| Clip 10 / Volume 10 | -28.9 | -28.1 | -38.1 | -31.5 |
| Presence 10 / Treble 10 | -53.3 | -45.0 | -63.4 | -53.8 |

For a later version, first item: take the cause away. A fixed source bias for Q2 and Q3 (an LED or a reference) needs no 22 uF, so no charge is stored; to be checked over the J201's spread.

## The pair's DC servo (2026-12-15; out since 2026-12-23, kept for the record: "No DC servo" above)

**The gap.** Since round 7b (2026-11-29) the LM3886 is DC-coupled as a difference stage on (drain 2 - ref) and the global loop has
unity gain at DC, so the speaker's held DC is the long-tailed pair's Vgs mismatch, nothing else (round 7b said so). Nothing in the
circuit held it: the only defence was "match XA / XB for Idss and Vgs(off)" in the BOM (2026-12-03), with no tolerance. With the
data sheet's spread (beta 0.92-1.66 mA/V^2, Vto -0.30 to -1.04 V on the smooth card; one side at an edge, the other the card) the
speaker sat at -374 / +357 / -245 / +228 mV; with the two sides at opposite edges, -733 mV and -604 mV (64 % of the DC detector's
+1.186 / -1.150 V trip), and with 20 K between the halves on top (the vendor level-1 card's tempcos, j201_level1.lib: Vto -2.5 mV/K,
beta -0.5 %/K; the smooth card has none) -757 mV. Power-on put -384 mV on the speaker when the switch closed, and power-off a 22 V
spike at the speaker as the switch broke the DC through the voice coil (`power_thump.py`, opposite edges). v0.4.1 never had this
gap: its pair reached the LM3886 through C6 1 uF / 47k (an ideal gain block in the netlist), so the speaker's DC was the LM3886's own
offset and the pair's mismatch stopped at the coupling capacitor; its DESIGN says nothing about matching because it did not matter.
The gap opened in v0.5 (round 7b), was found on 2026-12-15, and is closed here.

### Round 4 (2026-12-15): trimmed and matched pair, the 10x integrator, the common-mode reference

**Status: ruled (the lead, 2026-12-15): the common-mode reference, the trim, the 10x integrator, the matching window and the
frozen figure as standing DC are accepted; the power-off readings go to the combined pairdc + softsw tree.** The netlist and engine
default to the round-4 circuit (refcm=1); refcm=0 keeps drain 1's 10 s reference and its J177 fast start for comparison. The round-3 text after this
block is kept as history; where it disagrees, this block holds.

**The circuit** (`rhythm.servo()` / `_ref()`, BOM rows RVT, RTR, JPSV, DCB, DCS):
- the pair matched on `verify/j201_select.py`: Vs1 within 0.05 V and beta_meas within +/-8 %; a static balance trim (RVT, Bourns
  3296W 10k 25-turn, across +/-15 V, its wiper through RTR 68.1k into the servo's divider, now 14k / 1.02k: +/-0.2 V at gate 1,
  16 mV per turn), set at calibration (a seventh step: the jumper JPSV across CSVF, the meter on the speaker, null within 1 mV);
  the Vs1-window pairs need -180..+180 mV of it (ta 0.055-0.947, `r4/offs.py`);
- the servo senses the speaker alone from power-up: round 3's difference stage (DCD, RSDA-RSDD), RSVK and the hand-over (JSK,
  DZK, RKG, DSVK1 / DSVK2) are gone, since the trim leaves no muted-start imbalance to balance;
- F (RSVA1 10k, DSVC1 / DSVC2, CSVC 1.5 uF) buffered by an OPA197 (DCB), then RSVI 2.2k and the J201 switch XSW into an LT1012ACS8
  integrator (CSVF 10 uF WIMA MKP 4 in series with RSVZ 10k || CSVZ 4.7 uF WIMA MKS 2): the same loop speed as round 3, a tenth of
  the leakage terms; +/-0.87 V at gate 1 (LT1012 +/-13 V);
- the LM3886's reference: the drains' common mode, 2.2M from each drain into 0.1 uF (0.11 s), in place of drain 1 through
  10M / 1 uF with its J177 fast start (RSW, JRS, RRG gone). Sag's regulators hold the drains' common mode by design, so at rest
  the reference does not lag anything; in the audio band it is a fixed voltage as before.

**Power events** (`power_thump.py` via `pt2.py`, real supply and protection, band-passed 20 Hz-20 kHz against 8.67 mV; "hot" =
Volume / Master / Drive / Sag / Clip 10; "edge" = beta 0.92 / 1.66, Vs1 0.20 / 0.25, trimmed):
| pair, setting | power-on (switch closes 2.5 s) | DC at 2.6 / 4 s | power-off (6 s) | 300 ms dropout (4 s) |
|---|---|---|---|---|
| card, hot (round 3) | 10.1 mV FAIL | +10.9 / +3.2 mV | 9.8 mV FAIL | |
| opposite edges, hot (round 3) | 4.3 mV | +5.6 / +7.0 mV | 33 mV FAIL | 47 mV FAIL |
| card, hot | 4.41 mV (raw 5.24) | +4.57 / +0.47 mV | 0.08 mV | |
| edge, hot | 4.41 mV (raw 5.42) | +4.58 / +0.47 mV | 0.08 mV | 2.50 mV (raw 11.4) |
| edge, defaults | 0.33 mV | +0.37 / +0.04 mV | 0.01 mV | |
| card / edge, hot, the round-4 servo with drain 1's 10 s reference (refcm=0) | 2.66 / 2.68 mV | +3.55 / +3.66 mV (card at 4 s) | 15.7 / 15.4 mV FAIL | edge 23.0 mV FAIL |
The 10 s reference is the cause of the hot power-off failures: with everything else round 4, it leaves +3.6 mV standing at 4-6 s
(the servo following the drains' falling common mode through a 10 s lag) and fails power-off. The remaining hot power-on DC
(+16 mV at 1.5 s, 4.6 mV at 2.6 s, the same for every pair) is a step at the mute's release that the servo settles with 0.5 s; it
is not the pair and not the reference.

**The speaker switch multiplies standing DC at power-off** (this tree's abrupt switch, based on 2005b55; softsw's gate, b4795fd
and later, is not in it: its builder measures 1.17-1.55x). With the servo's switch stuck open and the trim set 10 mV off (+10 mV standing),
power-off reads 65 mV band-passed (raw 330 mV): 6.5x the standing DC. Every frozen-state figure below has to be read against that.

**Frozen** (the least favourable case: playing just loud enough to freeze the servo, about 0.8 V peak at the speaker, so the
playing rule's -40 dB is 8.0 mV and the bar is 8.67 mV; 5 min at 50 C). The held correction at 50 C, gate-referred, worst-case sum:
| term | mV | basis |
|---|---|---|
| calibration null | 1.0 | the step's resolution |
| trimmer setting | 4.0 | Bourns 3296 sheet: 1 % delta-VR after vibration / shock; taken as 1 % of the +/-0.2 V span (estimate, see below) |
| the pair's drift 25 -> 50 C (beta within +/-8 %) | 2.3 | **extrapolated**: simulated with the vendor level-1 card's tempcos (the J201 sheet gives none); 8.6-8.9 with beta unmatched |
| the LM3886's offset | 0.80 | sheet, 10 mV max |
| BRF's bias current | 0.44 | OPA2197 sheet, 5 nA over -40..125 C |
| +/-15 V asymmetry | 1.0 | **estimate**, 1 % on one rail (see below) |
| **held** | **9.5** | |
Then over 5 min: CSVF's insulation (the basis, WIMA MKP 4 30 000 s x 0.5 x 1/20 = 750 s): 33 % of the held = 3.2 mV;
the LT1012's bias current, 300 pA (sheet, AC grade over 0..70 C): 0.60 mV; XSW's leakage, J201 IGSS 100 pA at 25 C (sheet) x 5.7
at 50 C (**extrapolated**: the sheet gives no hot figure; the junction's doubling per 10 K): 1.14 mV. CSVF's 1/20 is the
PET/PP 85 C factor applied at 50 C (sheet-derived, conservative). **Frozen: 4.9 mV DC** (7.1 mV with beta unmatched). Readings: as standing DC, under 8.67 mV and
under 8.0 mV (-40 dB). As an event within the return time, a power-off multiplies it by 6.5: about 32 mV band-passed, over both.
**Open: that is a power-section matter** (the speaker switch opening on DC; a switch that ramps, or the mute ahead of the switch at
power-off); nothing the servo holds can be 1.3 mV frozen. (Ruled: re-read on the combined pairdc + softsw tree with softsw's
measured 1.17-1.55x, under the during-playing rule; if beta unmatched then fails, the matching window already covers it.)

The two estimates, and where a real number would come from. The trimmer's 1 % is Bourns' delta-VR for its vibration and shock
tests, stated as a change of the output ratio; reading it as 1 % of the span the trimmer covers here (its wiper's share of the
+/-0.2 V) is my assumption: a real figure would come from Bourns (setting stability as a fraction of the total ratio, not of a
sub-span), or from measuring the wiper's ratio on built units before and after a shaker run. The +/-15 V asymmetry is not a sheet
figure: the trimmer hangs across the general +/-15 V (LM317A / LM337), and a real number would come from those two regulators'
reference-voltage limits over temperature in their data sheets together with the 249 ohm / 2.74k set resistors' tempcos, or from
measuring both rails from 25 to 50 C on a built unit. Tying the trim to the 9 V reference instead (asked 2026-12-15) does not keep
its range in both directions with resistors alone: gate 1 sits at 0 V, so the trim must push current into the divider both ways,
and a trimmer between +9 V and ground only gives one sign; centring it with a resistor to -15 V brings the -15 V rail back in at
twice the present sensitivity (the 9 V span carries the whole +/-0.2 V, so the centring current is a larger share of it). It
needs a negative reference too (an LM4040 shunt from -15 V, its own resistor), which is more than resistors; left as it is.

**The reference and Sag (ruled: the common-mode reference).** The lagging reference was part of what hot playing at Sag 10 sounded like:
- engine, the round-4 engine with the common-mode reference against the same engine with drain 1's 10 s reference, on the four
  sanity-suite DIs (difference R, 20 s): Volume / Master / Drive 10 + Sag 10 R 0.9938 (0.9948, 0.9972, 0.9956, 0.9938); without
  Sag 0.9991; lead 0.9994; Clip 10, Sag 10 alone 1.0000; level -0.02..-0.05 dB everywhere (the 2.2M legs load the drains);
- ngspice, 82 Hz bursts at Volume / Master / Drive 10, 0.3 V: the speaker's sub-20 Hz mean during the burst +1094 vs +917 mV at
  Sag 10 (+19 %), +761 vs +661 mV at Sag 0 (+15 %); the in-band difference -21.9 dB under the signal at Sag 10, -32.7 dB at Sag 0;
  lead at Sag 10: -26.9 dB, sub-20 Hz +906 vs +800 mV during, -1342 vs -1174 mV after; clean Sag 10: -44 dB;
- the suite's Sag checks (pump, pump_fx: 222 checks) pass with either reference and differ by at most 0.08 dB.
In the ngspice figures the first number is the common-mode reference, the second the 10 s one. The common-mode reference keeps
the drains' common-mode movement under hard playing off the speaker; the 10 s reference passed it (below 1.5 Hz it is drain 2 less
a fixed voltage, so drain 2's share of the common-mode movement reaches the LM3886). Whether that raises or lowers the speaker's
low-frequency mean depends on the sign of the common-mode movement against the pair's own asymmetric mean: on the 82 Hz sine
at Volume / Master / Drive 10 without Clip it opposed it, so removing it leaves more mean (+19 %); on the held chord at
everything-10 with Clip it added to it, so removing it leaves less (below). The earlier sentence ("rejects ... which the 10 s
reference passed") holds; it does not say "less infrasonic content", and that is not always so.

What we will hear, everything-10 (Volume / Master / Drive / Sag / Clip 10), engine, speaker signal, the common-mode reference
minus the 10 s one (`r4/refdiff.py`):
| signal | the difference re the signal | where its energy is | sub-20 Hz at the output, CM / 10 s | level movement |
|---|---|---|---|---|
| held E5 chord (amp_sanity.held_chord) | -20.9 dB (-30 dB in the first 0.1 s, -21 dB held) | 2-24 kHz 68 %, 0.4-2 kHz 16 %, below 20 Hz 12 %, 20-400 Hz 4 % | rms 0.0084 / 0.0119 FS, mean while held -0.0035 / -0.0080 FS | none: a 50 ms gain fitted to the 10 s output removes 0.1 dB of the difference; median +0.1 dB |
| the puzzle lead DI, 20 s | -25.3 dB | 2-24 kHz 60 %, 0.4-2 kHz 25 %, below 20 Hz 9 % | rms 0.0116 / 0.0122 FS | none: median +0.007 dB, 5-95 % -0.06..+0.12 dB |
So it is neither ripple at twice the note (20-400 Hz holds 4-8 % of it) nor level movement: it is the clipped edges' upper
harmonics, moved by the slow shift in where the LM3886's input sits (a different subsonic offset moves the clip points of an
asymmetrically clipped wave), with a smaller infrasonic part: on the held chord the common-mode reference carries 3 dB less
sub-20 Hz content.
Its direction (`r4/thirdoct.py`, third-octave levels, the common-mode reference minus the 10 s one, same setting): held chord,
whole level +0.14 dB, 0.2-1.6 kHz +0.15 dB, 2-12.7 kHz +0.08..+0.25 dB (mean +0.18); lead DI, whole +0.03 dB, 0.2-1.6 kHz 0.00 dB,
2-12.7 kHz +0.01..+0.06 dB (mean +0.03). So neither brighter nor duller: the bands move together within 0.1 dB, and the -21 / -25
dB difference is a change of texture at equal level (where in each cycle the clipped edges fall), not of spectrum.

Sag's depth measures (`r4/refdiff.py`, AMP output, cab off; Sag 0 -> 10; squash: the held chord's first 30 ms over 100-400 ms;
sustain: the P4 pluck's decay rate; comp6: compression at -6 dBFS), for Sag's conversion:
| context | reference | squash | sustain | comp6 |
|---|---|---|---|---|
| defaults | 10 s | +1.59 -> +3.12 dB (+1.53) | -9.83 -> -9.52 dB/s (+0.31) | -4.60 -> -6.91 dB (-2.31) |
| defaults | common mode | +1.60 -> +3.13 dB (+1.53) | -9.83 -> -9.52 dB/s (+0.32) | -4.66 -> -7.01 dB (-2.34) |
| everything-10 | 10 s | +0.29 -> +2.38 dB (+2.09) | -0.40 -> -0.26 dB/s (+0.14) | -28.81 -> -29.06 dB (-0.24) |
| everything-10 | common mode | +0.29 -> +2.19 dB (+1.90) | -0.42 -> -0.46 dB/s (-0.04) | -28.80 -> -28.96 dB (-0.16) |
At the defaults Sag is the same with either; at everything-10 the common-mode reference takes 0.19 dB off Sag's squash and its
0.18 dB/s of added sustain.

**Faults** (single-fault states, recorded): stuck closed (the detector open): a linear 0.5 s servo, so it stores the playing's mean:
Volume / Master / Drive 10, 2.5 V: lobe 214 mV (nominal 95), < 5 mV at 1.74 s (0.47); Clip 10 for 4 s: +1.37 V (nominal +0.65 V),
< 5 mV at 2.71 s. Stuck open: the trim alone holds the pair, so the speaker carries the held terms above plus the integrator's
leakage drift (bounded by CSVF's insulation: tens of mV); at +10 mV standing, power-on 8.5 mV band-passed, power-off 65 mV.

**Response and engine.** .ac (servo quiet, switch on, against servo=0): +0.85 dB at 10 Hz, +0.22 dB at 20 Hz, +0.023 dB at 41 Hz,
nothing above 82 Hz; the common-mode reference against the 10 s one: -0.033 dB at 1 kHz. Engine against the pre-servo engine
(3072604): R 1.0000 at the defaults, crunch, Clip 10, Sag 10; 0.9994-0.9996 lead / hot / hot + Clip; 0.9938 hot + Sag 10, all
from the reference (above). Engine against ngspice (`compare.py`, 220 Hz, 0.1 V, after the merge with fix05), speaker residual:
defaults -67.4 dB, Drive 10 -63.6 dB, Clip 10 -70.1 dB, Sag 10 -67.6 dB, Volume / Master / Drive 10 + Sag 10 -64.1 dB, the same
with Clip 10 -67.4 dB; level +0.00 dB in each. At Sag >= 9 with the servo and the common-mode reference ngspice's operating point
does not converge on its own (gmin / source stepping, a .nodeset of the reference, itl1 1000 all fail; refcm=0 or servo=0
converge), so `rhythm.netlist_run` seeds it (.nodeset, every node) from Sag 0's operating point (`needs_cm_seed`): at rest Sag
carries no current and its regulators hold the drains' common mode, so that is the same rest state (fix05 at Sag 0 and 10: every
printed node equal), and ngspice still solves the point itself.

**The clip= recheck.** Round 1 / 2's "Volume / Master / Drive / Sag / Clip 10" SPICE rows (F_opp_hot, G_opp_hot) ran with Clip at 0
(the netlist's knob is "jubilee"; drive G 0.035): their power-on 2.1 mV, +1.9 mV DC, LM3886 69 mV / -56.9 dBFS, power-off 12 mV and
play-off 48 mV were Volume / Master / Drive / Sag 10 without Clip. Round 3's H_* rows and every burst named H1C had Clip 10; the
engine scripts' "clip" is the engine's own knob name. rhythm.py now refuses unknown knob names (6c0aa4d).

**Parts** (round 4): one OPA197 (DCB), one LT1012ACS8 (DCS); the J201 switch XSW; DSVC1 / DSVC2, DSVD1 / DSVD2 (1N4148);
RSVA1 10k, RSVI 2.2k, RSVZ 10k, RSVA 14k, RSVB 1.02k, RTR 68.1k, RSVD 10k, RSVH 1.33M, RSVG 1M, RSVGD 1M; CSVC 1.5 uF, CSVF 10 uF
(polypropylene), CSVZ 4.7 uF, CSVD 0.47 uF, CSVH 1 uF; RVT (10k 25-turn); the jumper JPSV (header + shunt); the reference's
RRFA / RRFB 2.2M and CRFA 0.1 uF. The servo: 25 parts (the jumper as two) against round 3's 30; the reference: RRFB
added, the fast start's RSW / JRS / RRG gone. Why each: the coupling memory table
below (why a servo and not coupling), the frozen state (why the switch freezes), and the matching / trim (why the held correction
is small enough to freeze).

**Tried (ngspice, `rhythm.py` with per-instance J201 parts, jbP / jvP).**
- A slow linear servo (an OPA2197 integrator on the speaker into gate 1's 100k through 14k / 1k): 0.000 mV in every case, but "anything
  that removes the mean is a memory": after a burst at Volume / Master / Drive 10 with Clip 10 (82 Hz, 4 s) the speaker sits at
  +187 mV 2.9 s later with a 10 s servo (+955 mV peak against today's +646), and a 1 s servo lengthens the release (to < 5 mV in
  2.0-2.8 s against 0.4-0.5 s) and grows its opposite lobe to 140 mV.
- The servo into gate 2 (the feedback node): with 1M behind a 15:1 divider it rails (-903 mV at opposite edges); 31k would load the
  feedback (+1.2 dB in band). Rejected.
- The servo as the LM3886's reference, or the LM3886 AC-coupled at DC gain one (v0.4.1's way): 0 mV at the speaker, but the pair is
  left unbalanced, one side cut off at opposite edges (drains 14.97 / 3.81 V): the voice moves with the parts. Rejected.
- Sensing the drain difference, so the servo would run fast when the loop is open: the pair's difference winds 2-4x faster than the
  speaker while it clips (Clip 10: -526 mV mean). Rejected.
- (2026-12-15, the alternative, rejected; do not propose it again) v0.4.1's coupling back (drain 2 -> C6 1 uF -> RPIN 47k ->
  the LM3886, non-inverting 22k / 5.6k with its 5.6k leg DC-blocked, 100 uF: DC gain 1) and a static balance trim on gate 1 (a 10k
  trimmer across the pair's +/-15 V, wiper -> 14k / 1k -> RL1B), set by nulling the drain difference. Round 7b took exactly this
  coupling out because a capacitor inside the loop makes a slow mode (+0.7 V for about a second after hard playing; a DC block in the
  feedback's ground leg only slowed it), and the trim does not touch that: it fails on memory. Balance at calibration is exact (trims
  +379 / -361 / +247 / -229 / +740 / +606 mV, the servo's own values), but it drifts: 20 K between the trimmed halves puts 683 mV
  between the drains (1257 mV with Vto's tempco alone) and moves H2 at Master 9.5 by +0.8 / -0.9 dB (+1.8 dB), level -0.1 dB; at
  opposite edges 485 mV, H2 +/-0.5 dB. Its speaker DC is the LM3886's own, 10 mV + 1 uA x 47k - 0.8 uA x 22k = 39 mV at the sheet's
  limits. Its power events are clean (power-on 2.3-2.6 mV band-passed, power-off 6.9-9.9 mV; the trim 10 % off changes nothing).
  The memory test (82 Hz bursts; the speaker's 100 ms mean after the burst ends, then the 1270 Hz probe's level):

  | burst | trimmed coupling | the servo |
  |---|---|---|
  | Clip 10 (Volume / Master / Drive 10), 1 s | +47 -> +295 mV at +0.15 s (rising after the burst), +103 at +1.6 s, +26 at +2.8 s | +201 at +0.06 s, +18 / +121 / +21 at +0.1 / 0.15 / 0.3 s, +2 at +0.5 s |
  | the same, 4 s | +278 mV at +0.15 s, +118 at +0.8 s, +36 at +2.0 s | +115 at +0.15 s, -3 at +0.5 s, -4 at +2.0 s |
  | lead (Drive 8.876, Master 9.5), 1 V | -350 at +0.06 s, -39 at +0.15 s, swells back to -60 at +0.5 s, -25 at +2.0 s | -426 at +0.06 s, < 5 mV from +0.47 s |
  | opposite edges, Volume / Master / Drive 10, 2.5 V | -301 at +0.06 s, +336 at +0.15 s, +59 at +2.0 s | -282 at +0.06 s, < 5 mV from +0.48 s |
  | the probe after Clip 10, 1 s | -2.43 dB at +0.1 s, swelling back to -2.15 dB over 2.5 s | -2.03 dB at +0.1 s, flat (-2.12) from +0.2 s |

**The circuit** (`rhythm.servo()`, BOM "RSV*", "CSV*", "DSV*", XSW, JSK, DZK, RKG, RSDA-RSDD; DCD / DCS: one OPA2197 on the +/-15 V supply).
Gate 1's 100k (RL1B) returns to the servo instead of ground. The speaker (10k) and the LM3886's input, drain 2's buffer less the
reference's (an OPA2197 difference stage, four 10k 0.1 %), through 24.9k, sum at F, clamped to +/-0.6 V by two 1N4148s and filtered
by 1.5 uF (8 ms). From F, 22k and a J201 switch (its source at the summing node, so when on it carries no signal swing and its
channel cannot rectify the playing) feed an OPA2197 integrator: 1 uF polypropylene (WIMA MKP 4, insulation 30 000 s) in series with
100k || 0.47 uF, a lead from 1.1 to 3.4 Hz that cancels the gate network's own 0.1 s pole (100k into C5B), so the servo settles
without ringing and has no proportional path in the audio band. Its output reaches RL1B through 14k / 1k: +/-1 V at the gate,
the pair's whole window (0.763 V at opposite edges + 20 K: 77 % of the swing). Quiet, it holds the speaker at 0 V DC with 0.6 s.
The switch's gate is a peak-to-peak detector on the speaker (10k, 0.47 uF, two 1N4148s, held on 1 uF || 1.33M) through 1M / 1M:
above about 1 V peak at the speaker (the J201's pinch-off times two plus the diodes) the switch is off and the servo keeps what
it had, so the mean of asymmetric clipping is never integrated; it resumes 1-3 s after the playing stops. The fast start now holds
the reference at drain 1 (RSW from drain 1, not drain 2's buffer): while the mute is on, the LM3886's input is the pair's own
imbalance, and the servo balances it through the difference stage before the mute lets go at 1.30 s. (2026-12-15, the hand-over)
From then on the servo nulls the speaker alone: RSVK reaches F through a J177 (JSK) whose gate a BZX79C12 lifts off ground (RKG 1M)
from the timing node, as the mute's own J177, so it lets go with the mute; RSVK's far side is clamped to +/-0.6 V (DSVK1 / DSVK2), so
the J177's channel stays within +/-0.6 V and its gate (8 V at rest) holds it off. The LM3886's offset and the difference stage's
common mode then never reach the speaker: with the LM3886 at its 10 mV limit the twelve cases read 0.000 mV (they read 4.47 mV with
the difference stage in the sum).

**Speaker DC** (ngspice .op, the twelve cases above): 0.000 mV in every one (gate 1 carries the mismatch, up to +763 mV; both drains
equal).

**Guaranteed-maximum speaker DC** (data-sheet limits, 0-50 C ambient, after calibration; the bar, `power_thump.py`: every
power event's speaker peak, band-passed 20 Hz-20 kHz, at most 20 dB over the idle hiss, -61.24 dBV(A): 8.67 mV. The speaker switch
opens with 7.5x the standing DC band-passed today (abrupt) and 1.55x with the soft switch being costed, so the standing DC must be
at most 1.16 mV abrupt or 5.6 mV soft.)

Quiet, the servo acting (it nulls the speaker itself: F carries no DC, so the speaker is the integrator's input error):
- the integrator's OPA2197 (SBOS737C): Vos 100 uV + 2.5 uV/K x 25 K = 0.163 mV; IB 5 nA (its -40..125 C limit; 20 pA at 25 C)
  through RSVI + RSVA1 (32k): 0.16 mV;
- the hand-over J177's leakage into F when off (IGSS 1 nA max at 25 C, MMBFJ177LT1/D; x 5.7 at 50 C, the junction's doubling per
  10 K, which the sheet does not give) through 10k: 0.057 mV;
- the LM3886 and the difference stage: nothing (outside the loop once the mute has let go).
**0.38 mV**: within both bars. Simulated, the 0.000 mV of every case above, with the LM3886's offset at +/-10 mV too.

Power-up, while the reference settles: the servo has to follow the drains' common mode through the reference's 10 s, an integrator
following a ramp, so it lags by the ramp times its 0.6 s. At the defaults that leaves +0.83 mV when the speaker switch closes (2.55 s),
0.28 at 4 s, 0.14 at 6 s (opposite edges); the LM3886 at its offset limit and the difference stage's common mode at their worst (the
hand-over's largest step, +8 / -13 mV at the LM3886 at 1.30 s, the speaker still off) leave +1.17 / +0.49 mV at the switch.
At Volume / Master / Sag / Clip 10 Sag's supply is still recovering and the drains' common mode falls 0.15 V/s for seconds, and the lag is larger: card pair +10.9 / +3.2 / +1.5 mV at 2.6 / 4 / 6 s (without
the servo, fix05: 19 / 14 / 10 mV), opposite edges +5.6 / +7.0 / +5.0 mV. The servo reduces it, it does not remove it: power-on there
is 10.1 mV band-passed (card; over the 8.67 mV bar by 1.3 dB), power-off at 6 s 9.8 mV (card) and 33 mV (opposite edges), a 300 ms
dropout at 4 s 47 mV (opposite edges). Open, with the frozen state below.

Frozen (the detector holds the servo while the amp plays and for 1-3 s after; a power event then sees what drifted meanwhile).
Five minutes of loud playing at 50 C, the pair at opposite edges + 20 K (the largest correction, 0.763 V at the gate):
- the integrator's capacitor discharging through its own insulation: WIMA MKP 4 >= 30 000 s at 20 C; MKP's insulation halves by
  35 C (TDK film capacitors, general technical information 10/25, 2.4.1: correction factor 2.00), x 4 at 50 C at the same rate,
  so >= 7 500 s: 0.763 V x (1 - exp(-300 / 7500)) = 30 mV;
- the switch's leakage into the summing node: J201 IGSS 100 pA max at 25 C (Linear Systems 2024 data book), x 5.7 at 50 C by the
  doubling rule: 0.57 mV/s at the integrator, 38 uV/s at the gate: 11 mV;
- the integrator's IB: 2.3 mV by the same rule from 20 pA; 100 mV if the -40..125 C limit (5 nA) is taken;
- the halves' temperature difference: a J201 dissipates 2.3 mW here and at most 2.5 mW (0.5 mA tail, 22k drains); the J201 is rated
  350 mW at 25 C with its junction at 150 C at most, so 357 K/W, and the largest difference playing can make between the halves is
  0.9 K: x 2.5 mV/K (the level-1 card's Vtotc) = 2.2 mV (the board's own gradient comes on top: mount the two J201s touching).
**About 46 mV** (145 mV with the IB limit); a matched pair holds no correction and drops the first term: 16 mV. Over both bars:
see "Open" below. The return is monotonic (simulated: the switch held 1.45 s while a current drains the integrator, so the
speaker reaches +46 mV, opposite edges): +43 mV while the detector's hold lets go, then +18.6, +8.9, +4.2, +2.0, +0.4, +0.1 mV at
+0.5, 1.0, 1.5, 2.0, 3.0, 4.0 s; no overshoot, no swell (the same with the sign reversed).

**Open (2026-12-15): the frozen state misses the bar.** The terms in proportion to the correction held (the capacitor's insulation)
fall with a closer pair; the leakage terms fall with a larger integrator capacitor (10 uF with 2.2k, 10k || 4.7 uF: a tenth of the
leakage at the same speed). Together, with a pair within 50 mV (a static trim on gate 1, or selection), the 50 C five-minute figure
is about 2 mV + 1.1 + 0.2 + 2.2 mV: inside the soft switch's 5.6 mV, not the abrupt switch's 1.16 mV. Not built yet.

**Faults and tolerances** (82 Hz bursts, the card pair unless noted; the hand-over circuit):
- the switch stuck closed (detector open): a linear 0.6 s servo, so it stores the playing's mean: after Clip 10 for 4 s +1.38 V
  (nominal +0.65 V) and +7.4 mV at +2.9 s; at Volume / Master / Drive 10 an opposite lobe of 197 mV and 1.9 s to < 5 mV (nominal 100 mV,
  0.5 s). DC and power events are the nominal ones. Bounded: the servo's +/-1 V at the gate.
- stuck open: the servo never acts, so the circuit is the one before the fix: at opposite edges -834 mV on the speaker after power-on
  (738 mV band-passed as the switch closes) and 29.9 V raw / 3.8 V band-passed as it opens at power-off; the DC detector (+1.186 /
  -1.150 V) does not trip, and cannot be lowered to see it, since hard Clip-10 playing itself holds a -0.7 V mean on the speaker. A
  plain-parts check would be a second detector that looks only while the amp is quiet: the speaker through 1M / 1 uF into a window
  comparator at +/-100 mV, held off by a JFET while the servo's peak detector says playing (an inverter from it), its output diode-ORed
  into the DC detector's trip: an LM339 quad, a J201, two diodes, about nine resistors and a capacitor, 14 parts. Not built: it is a
  known single-fault state, found at calibration (the speaker's DC reads under 1 mV with the servo working).
- the switch's Vgs(off) at the data sheet's ends (-0.3 / -1.5 V: the detector opens at about 0.9 / 2.1 V peak at the speaker): the same
  release as nominal (Volume / Master / Drive 10: -450 / -455 mV, < 5 mV at 0.48 / 0.41 s; Clip 10 for 4 s: +645 / +640 mV, -4.5 /
  -3.2 mV at +2.9 s).

**Power cycles** (`power_thump.py` with the bar, the real supply and protection; band-passed 20 Hz-20 kHz against 8.67 mV, raw beside):
| pair, setting | power-on | DC after the switch closes (2.55 s), at 4 / 6 s | power-off (6 s) | 300 ms dropout (4 s) | LM3886 at the mute's release |
|---|---|---|---|---|---|
| card, defaults | 0.86 mV (raw 1.09) | +0.96 mV, 0.27 / 0.12 | 0.79 mV (raw 3.5) | | 5.2 mV |
| opposite edges, defaults | 0.73 mV (raw 0.93) | +0.83 mV, 0.28 / 0.14 | 0.95 mV (raw 4.1) | 1.83 mV (raw 8.0) | 31 mV |
| the same, LM3886 +/-10 mV and the difference stage's worst common mode | 1.07 / 0.38 mV | +1.17 / +0.49 mV | 1.45 / 2.21 mV | | 18 / 80 mV |
| card, Volume / Master / Sag / Clip 10 | 10.1 mV (FAIL, raw 11.8) | +10.5 mV, 3.2 / 1.5 | 9.8 mV (FAIL, raw 43) | | 50 mV |
| opposite edges, Volume / Master / Sag / Clip 10 | 4.3 mV (raw 7.2) | +5.8 mV, 7.0 / 5.0 | 33 mV (FAIL, raw 149) | 47 mV (FAIL, raw 221) | 2.26 V |
| opposite edges, the switch stuck open | 738 mV (FAIL) | -834 mV | 3.8 V (FAIL, raw 29.9 V) | | |
The LM3886's column is at the AMP / REC jacks only (the speaker switch is open until 2.55 s). The servo is never railed after a
cycle. At Volume / Master / Sag / Clip 10 the failures are the reference's lag behind Sag's recovering supply (above), not the
hand-over.

**Hard asymmetric clipping** (82 Hz bursts of 1.1 s, the card pair; the speaker after the burst; before -> with the servo; the hand-over circuit reads the same to 0.1 mV):
| corner, level | post-burst peak | opposite lobe | to < 5 mV | 2.9 s after |
|---|---|---|---|---|
| Volume / Master / Drive 10, 0.3 V | -501 -> -500 mV | 85 -> 86 mV | 0.47 -> 0.52 s | +0.9 -> +2.8 mV |
| Volume / Master / Drive 10, 2.5 V | -450 -> -448 mV | 99 -> 100 mV | 0.46 -> 0.51 s | +0.6 -> +2.6 mV |
| lead (Drive 8.876, Master 9.5), 1 V | -428 -> -426 mV | 31 -> 32 mV | 0.40 -> 0.47 s | +1.2 -> +3.0 mV |
| Volume / Master / Drive 10, Clip 10, 1 V | +202 -> +201 mV | 3 -> 1 mV | 0.40 -> 0.44 s | -1.8 -> +0.3 mV |
| the same for 4 s | +648 -> +646 mV | 8 -> 6 mV | (2.84) -> 1.39 s | -5.3 -> -3.2 mV |
| opposite edges, 2.5 V / lead 1 V | -1121 / -1128 -> -282 / -336 mV (about -733 before) | 0 -> 182 / 78 mV | never -> 0.48 / 0.46 s | -733 -> -0.2 / +1.6 mV |
The release itself (round 7c's step, the pair's and Q3's coupling) is the circuit's as before; the servo adds no lobe and no swell:
it is frozen through the burst and the detector's hold, so the speaker rests where the circuit's own release leaves it, and then
it removes that rest monotonically. Volume / Master / Drive 10 at 2.5 V, followed for 7 s: +23.9 mV at +0.3 s, +2.5 mV from +0.7 s
(within 0.2 mV) until the detector lets go at +3.3 s, then +1.16, +0.38, +0.10, +0.01 mV at +3.9, +4.7, +5.5, +6.3 s; no swell.

**Response.** .ac at the operating point (the servo quiet, its switch on; the hand-over circuit), against servo=0: +0.031 dB / -0.20 deg at 41 Hz, +0.003 dB at 82 Hz, nothing above; below the guitar +0.72 dB at 10 Hz and +0.26 dB at 20 Hz (the closed loop's subsonic, round 7c, is -6 dB at 10 Hz). While the amp plays (switch off)
the servo holds a constant and the response is today's. Engine (the servo solved at the host rate in `UH20Engine.h`, PairServo)
against ngspice (`compare.py`, 0.1 V, 220 Hz), speaker: defaults -66.4 dB, Drive 10 -64.2 dB, Clip 10 -67.9 dB (the hand-over circuit; the engine has no power-up, so its servo senses the speaker alone, as the circuit's does once the mute has let go). Engine against the engine
before it on the four DIs of the sanity suite's loudness set (`perceptual.difference_R`, 20 s each): R 1.00000 on every DI at the
defaults, crunch, lead, Volume / Master / Drive 10, Clip 10 and all four 10, level within 0.0014 dB.

**Parts** (the finished servo; BOM): one OPA2197 (the difference stage DCD and the integrator DCS); two JFETs, the switch XSW
(J201) and the hand-over JSK (J177); diodes DSVC1 / DSVC2 (F's clamp), DSVK1 / DSVK2 (the hand-over's clamp), DSVD1 / DSVD2 (the
detector), 1N4148, and DZK (BZX79C12); resistors RSDA-RSDD (10k 0.1 %), RSVA1 10k, RSVK 24.9k, RKG 1M, RSVI 22k, RSVZ 100k,
RSVA 14k, RSVB 1k, RSVD 10k, RSVH 1.33M, RSVG 1M, RSVGD 1M; capacitors CSVC 1.5 uF, CSVF 1 uF (polypropylene), CSVZ 0.47 uF, CSVD
0.47 uF, CSVH 1 uF (polypropylene). 30 parts. Moved, not added: RL1B returns to the servo, RSW takes drain 1.

**Matching, from level and distortion alone.** With the servo a Vto difference is pure offset and leaves nothing: XA at Vto -1.04 or
-0.30 V against the card gives the card's level and harmonics to 0.001 dB. A beta difference changes the pair's gain: XA at
0.92 / 1.66 mA/V^2 against the card's 1.304: level -0.36 / +0.22 dB, H2 -1.0 / +0.7 dB at Master 9.5 (-0.3 / +0.3 dB clean), H3 unchanged. So no Vs1 window is needed: any two J201s inside the data sheet work (Vs1 on the
two-resistor test, `verify/j201_select.py`, 1.00k: 0.056-0.393 V over the spread). Vs1 cannot bound beta (Vto moves it over the whole spread), so
where level matters, select on the same test's beta_meas: within +/-8 % (1.200-1.408 mA/V^2 about the card; Vs1 0.196-0.212 V at
the card's Vto) keeps the level within +/-0.1 dB and H2 within 0.2 dB of a matched pair.

## The protection's transistors and its leakage at 70 C (2026-12-23, R146)

Every stage of the timing chain has to stay off for hours in a warm cabinet, on base resistors chosen for microamps. The MMBT5551 / MMBT5401
used until now are 160 V parts whose sheets allow 50 uA of collector-base leakage at 100 C, about 3 uA at 70 C: into a 1M base that is on.
The rule (family): with every listed part's sheet-maximum leakage at 70 C present at once, each transistor that must be off carries under 1 %
of its on-current and its base moves by at most 0.2 V, and no base is open.

| part | was | is | why |
|---|---|---|---|
| all 14 NPN, 4 PNP (with P1's three) | MMBT5551 / MMBT5401 | BC846B / BC856B | 65 V against the 39 V the + reservoir reaches; ICBO 15 nA max at 25 C, 0.12 uA at 70 C by the sheets' two points |
| RHE (QH's base to emitter) | none | 270k | an open base before; not 47k: that takes 14 uA of the 16 uA RHB carries, and the latch would let go at 16 V on prt instead of 7 |
| RLC, RLS | 1M | 100k | QL's leakage into QLS |
| RQ1B | 100k | 68k | DZR's and QH's leakage into the Darlington |

The check is `verify/offstate_uh20.py` (offstate.py, the family's checker) on the netlist's own DC states, and the sequences' order and
margins over cold / hot, both ends of the zeners and both ends of the mains are `verify/protection_timing.py`. The latch lets go at 7 V on prt instead of 6.3. The model cards are fitted to the onsemi sheets (`supply.PROTECT_MODELS`).

## Gate 1 is DC-coupled (2026-12-23, R042)

**The gap.** The pair's first gate was fed through 1 uF (C5B) and returned through 100k. On a clipped wave the gate conducts on the positive
peaks, so the capacitor charged: -1.23 V on a full-power note. That unbalanced the pair for as long as the note was held and for 0.1 s after it,
and when the drive stopped (a mute, a mains loss) it swung the speaker by up to -11 V.

**The circuit.** MK drives the gate through a 7.5k stopper (RSTP); the gate's current returns to the op-amp and nothing charges. RL1B
(84.5k to ground) is the gate's load. MK's gain is 1 + 5.90k / 4.99k, which makes up the stopper's 8 %.
The round-4 text below and above that names C5B, the divider or the lead describes the circuit before this one.

**What reaches gate 1 as DC.** Everything ahead of SUMME is behind C4 (C5, a second capacitor after it, is out since 2026-12-23: "The mute's edge").
What counts is MK's own input, 0.30 mV of offset at 70 C (100 uV and 4.5 uV/C) and its bias current (5 nA), and the leakage of JB3B and JB3D, in the
resistance of SUMME's network: 4.1 mV at the gate at most, at Master 10.
It stops at the Sallen-Key high-pass, so it never reaches the speaker ("No DC servo"). A fast Clip move
leaves no offset (0.000 mV in silence, under 0.01 mV after a note): Clip no longer sets the gain of the stage at this gate.

**A single fault ahead of the gate.** MK stuck at its negative rail (`power_thump.py mkstuck=`, whole amp, idle, 132 V) puts one thump on the
speaker, -15.1 V at first, under 0.2 V after 50 ms and nothing from 150 ms on (0.09 J into 6.4 ohm; full power swings 17 V). The high-pass after the
tap blocks the DC, so the DC detector has nothing to catch and the switch stays closed. MK's own headroom is 1.83 V at its worst row.

**What it does to the sound** (the engine, before against after):

| setting | held tone, after 0.6 s | DIs |
|---|---|---|
| to Volume 8 / Master 9, and Volume 10 / Master 8 | H1 within 0.01 dB, H2 within 0.1 dB | R at least 0.99998 (one DI above Master 7.8) |
| Volume 10 / Master 10, loud | level +0.12 to +0.16 dB, H2 10 to 15 dB lower | R 0.996 to 0.9999 |
| everything at 10 | level +0.1 to +0.8 dB, H2 5 to 15 dB lower | R 0.93 to 0.95 |

The even harmonics that go came from the stored charge, so they depended on what had been played before. Four reference captures do not ask for them:
over 0.2 to 0.6 in at 110, 220 and 440 Hz and Volume and Master at 10, the new H2 is nearer two of them (7.2 against 13.7 dB, 6.0 against 9.4 dB RMS) and
further from the other two (11.7 against 7.7, 10.1 against 7.6). A soft note after a loud one settles as before: within 0.05 dB from 150 ms on, everything at 10 included.

## The rail-level mute's level, once more (2026-12-23, R148)

A 40 ms mains loss at full power has to be ridden through, and a lasting one has to be muted in time, so P1's main-reservoir level sits in a
window. At 108 V, reservoirs -20 %, LM3886 maximum current, a clipped 1 kHz at Volume and Master 10:

| end | V on the reservoir | room at the level's corner |
|---|---|---|
| lowest in a 40 ms loss | + 15.32 / - 15.06 | 0.64 / 0.48 V over the high corner (14.68 / 14.58) |
| the mute (3.4 ms) lands three times over before 11 V | 13.75 | 0.59 / 0.47 V under the low corner (14.34 / 14.22) |

The level had been 14.8 V. The rest load, computed from the parts list since R145, is heavier than the typed one it replaced and took 0.18 V off
the - reservoir at 40 ms, which left 0.13 V. The new level needs RMUTE at 18k: at 22k the LM3886's own mute could let go at 13.6 V, above the
13.3 V where the JFET mute has landed.

## The switch waits for the LM3886 to settle: the veto's delay (2026-12-23, R150)

**What was wrong.** After a mains loss at full power the mute lands about 3 ms after the trip, but the power stage's own recovery is still
on the output: -4 V, then up to +1 V, gone some 33 ms after the trip. The switch used to start opening with the mute and cut that at 0.9 to
1.0 V: above 500 Hz 136 mV (hot) and 142 mV (cold) at the speaker, 42 dB under the 17 V it was playing, and 16 dB over the note's own end
(mute_tail.py). A slower gate does not cure it: CGX 1 uF is needed, and its safe-area margin on a stuck output is 2.0.

**The cure.** The veto acts 18 to 19 ms after the mute's LED lights (about 20.5 since RVD went from 226k to 249k, 2026-12-23: "The mute's edge"). CVD (0.1 uF film) charges through RVD (249k) toward the LED's drive prb3a; QVD
(BC856B) compares it with half of the 18 V supply (RVA / RVB 100k each; half of prb3a until 2026-12-25) and turns the veto QMV on. The delay is RVD x CVD x ln 2 plus the
two junctions' share. A capacitor at the veto's own base would do it with fewer parts, but times against one bare VBE: 8.8 to 20.5 ms over the sheet's
580-700 mV and 0-70 C, and its short end cuts 0.7 V. Against half the supply the junctions are 12 % of the threshold and the 18 V supply cancels: about +/-10 %.
DVD (1N4148) in series with QVD's emitter, with RVE (1M) across QVD's junction, keeps 9 V off a base-emitter junction rated 5 V: when the LED lights the
divider is at 9 V at once and CVD still at 0 (found by ratings.py).
The named corners veto-lo / veto-hi put every part at its earliest / latest end.

The latch QH still lets go by itself once the timing node is under 7 V: about 17 ms after the trip where the node falls fastest (70 C, largest hFE),
14 ms with CTD at -20 % (corner ctd-20). So the delay can only be cut short by it, never lengthened. With the LED dark the capacitor, the divider and
QVD's base are all at 0 V. A stuck output does not wait: the DC detector opens the switch through its own coupler (QF).

**What is judged** (mute_tail.py): the mute's tail against the end of the same note (R040), the note's envelope looked up within half a period of
each band's lower edge, since the ear cannot order two swings of one band inside that time. The guitar that goes on playing through a mains loss
leaks through the mute at -48 dB until the switch opens: that is judged by the during-playing rule (R024, 40 dB under the 3 s playing peak), and is
taken out by replaying the output without it through the switch's own parts, a run the tool checks against the whole-amp trace. The switch's cut, above
500 Hz from 6 ms after the drive stops, stays under the larger of the idle-click bar (8.67 mV) and 55 dB under the playing peak (R151).

## The mute and the dump are one thing (2026-12-27, R186)

**What was wrong.** The mute could come on by four ways and the timing node's dump by three, and they were tied together by parts that each cured one meeting of two times: a lock-out that kept the dump's
latch waiting until the amp was muted, a second path that muted when the node had sunk (a zener and two transistors), and two transistors on the rail detector that muted at once and gave the veto back. The
veto itself was held off by the hold, a capacitor that runs down slowly. A second loss of the mains just as it ran out found the veto half on: the switch opened, the latch stayed as it was, and the amp
remained silent, with the mains back, until it was switched off. The driver's LED going dark by itself for 1 to 4 ms had a like effect.

**The cure** is four wires moved and 15 parts fewer, none new:

- the mute's drive hangs on the collector of Q_A, the transistor that dumps the timing node (DP2 from prb3c to prdm): every dump mutes at once, whatever started it;
- the mute's drive starts the dump (CDK from prb3a): every mute empties the node, whatever started it;
- the veto is held off whenever no dump runs (RVIB from prdm), and acts whenever one does. The hold only orders the un-mute;
- the mains sense's hysteresis comes from the same collector (RQBF from prdm), so it snaps however slowly the mains fades.

QP2, QP3, QMZ, QB3M, QLE, QLI, DZM, RPQ2, RPQ3, RMZ, RMZE, RB3M, RLE, RLI and RLIE are gone. CHH is 4.7 uF (was 6.8): the hold no longer has to outlast the veto, and at 4.7 uF it is still 11 times the
slowest closing (`spk_switch_check.py` check 7). Every mute is now one whole sequence: the mute, the switch open 52 to 56 ms after it, closed again after 2.1 to 2.9 s, and the un-mute last, about 5.4 s after
the mains is back in a cold amp. The older sections that name the removed parts are the record of how the block was found.

**What it costs.** A loss of the mains in a silent amp mutes after 120 ms instead of 180 (cold; hot 126 instead of 192). A loss within some 20 ms of the un-mute opens the switch as early as 15 ms after the mute's
drive, the veto's own capacitor not yet empty.

**What works in the block**, each with its time:

| | what | its time | what it decides |
|---|---|---|---|
| 1 | timing node (CTD) | 2.2 s up, .16 s down | the order of closing and un-mute |
| 2 | hold (CHH) | 2.4 s | the un-mute comes only after the switch has closed |
| 3 | veto's wait (CVD) | 46 ms | the switch opens only when the mute is down |
| 4 | mains sense (CAC) | 47 ms | rides through short losses |
| 5 | dump latch (QL, QLS) | one bit | a sequence that has started is finished |
| 6 | closing latch (QH) | one bit | holds the switch until the veto opens it |
| 7 | CDK | .5 ms | starts the dump from the mute's drive |
| 8 | the shunts' gates (CB3G, CB3X) | 1.5 ms down, .2 s up | the mute without a click |
| 9 | the switch's gate (CGX) | 15 ms | the soft opening |
| 10 | the rail detector's hysteresis | four bits | trips and lets go at different levels |
| 11 | reservoirs, hold-ups, the 18 and 15 V supplies | | what all of it runs on |
| 12 | the DC detector (CDDC) | .5 s | opens the switch at DC, past everything else |
| 13 | the LM3886's own mute and its recovery | about 65 ms | |

**How it is judged.** `dropouts.py` takes no mute without a whole sequence, and no second opening in a mute without a loss of its own that lasted long enough for the mains sense or the rail detector to see it. The sense's
level is read from the deck itself in each corner (it lies between 1.5 and 3.1 V over temperature and gain). Second events are put at every moment of a sequence, single ones at every length, DC and a dark LED at every
stage, and one scan knows nothing of the block: two or three losses of random length at random moments, any mains from 108 to 132 V, any corner. The block as it was until this day is one of its planted faults.

## The timing node hangs on the hold-up (2026-12-26, R185)

**What was wrong.** The timing node prt charged from the + reservoir. That one sinks when a loud amp meets a low mains, and prt sank after it, to the
level where DZM engages the mute (15.2 V in a cold amp, 14.4 V in a hot one). The mute takes the load off, the reservoir rises, and the node was back over
the level at once: a mute of 0.18 to 0.25 s that let go without having opened the speaker switch or emptied the node. dropouts.py found it at the cold,
loud, low corner, in sags of 1 s to 0.9 and 0.82. (With the amp's own supply behind the block the rail detector trips first and the case does not arise;
the scan's rails are the stricter ones.)

**The cure.** RTD goes to the hold-up reservoir rph, which only the regulators load. Playing does not move it, so the node stays where it is until the
detector trips, and then the whole sequence runs: mute, dump, opening, and one normal un-mute. No part added. Two other cures were tried beside it: 10 nF from the mute's
drive to CDK's node starts the dump with any mute and passes the same cases, but leaves the cause and adds a part.

**What it costs.** The hold-up charges a little later than the reservoir, so the un-mute after switching on comes 20 to 80 ms later (block on the amp's own supply):

| | 108 V | 120 V | 132 V |
|---|---|---|---|
| cold | 5.90 s (5.83) | 5.48 s (5.45) | 5.33 s (5.31) |
| hot | 6.90 s (6.82) | 6.37 s (6.33) | 6.17 s (6.15) |

After a full loss of the mains the node now holds until the rails are gone; the mute lets go some 1.5 s later with the switch open and nothing on the rails, and
the mains' return starts a normal sequence (2 s off and on, hot and cold).

**A lasting brown-out.** The mains lowered slowly under full playing (Volume and Master 10), every part at its unkind end, until the amp first mutes:

| speaker | cold | hot |
|---|---|---|
| 8 ohm | 98.8 V | 98.5 V |
| 4 ohm, 400 Hz | 103.1 V | 102.8 V |
| 4 ohm, 85 Hz | 103.0 V | 102.8 V |

All under 108 V, the lowest mains the amp is made for, and the same as with RTD on the + reservoir. Under that voltage the detector mutes the amp as a protection.
At 99 V into 4 ohm a cold amp then tries again every 6.8 s, each round one opening and one un-mute, the tenth like the first; a hot one stays silent until the mains is
back. With the mains rising slowly, both un-mute by 101 V, 7 V under the 108 V at which the amp always has to come back by itself.
## The followers' negative return, the limiter's reference, the rest load (2026-12-23, R143-R145)

- **VRN (R102, built).** The drain followers BUF1, BUF3 and BUFD ran from the headroom rail to ground. Q3's drain comes down to 0.68 V on
  the hot chord, 0.13 V over the OPA2197's guaranteed swing: inside its limits and under the 1 V rule. Their negative pins are now on
  -2.5 V (an LM4040C25 from ground, 1.0k from -15 V, 100 uF), as are those of the Drive threshold's TH and THB, whose top was short by
  the same rule on the 18 V supply. The supply across the pins is 25.1 V at most. The signal path gains no part, no noise and no load.
- **The limiter's 9 V reference.** Its divider had no capacitor, so half of the 18 V regulator's noise reached the makeup at the limiter's
  full gain: the loudest hiss in the amp at every Drive above 0. CLRD, 47 uF across the lower leg (0.68 Hz), takes it out.
- **The rest load** (`supply.py` REST_LOAD) is computed from the parts list, so it cannot carry a part that has left the amp.

## The supply as named parts; the headroom rail; the reservoirs; the detector's form (v0.5, 2026-12-16)

**The transformer is a named part.** The old model took a full-load rating (22 V) as the winding's EMF and a lumped 0.3 ohm, and
read the rails about 3.4 V low at nominal mains. `spice/supply.py` now carries each candidate from its maker's sheet (`XFMRS`):
no-load voltage at a stated primary voltage, each secondary's DC resistance, and the primary's referred to a half (n^2 Rp) and
shared by both rails' charging currents, which flow on the same half-cycle. There is no leakage term: Antek's short-circuit test
gives an impedance equal to the resistance. The EMF scales with the mains: 108 / 120 / 132 V, IEC 62368-1's +/-10 % about the
120 V rating (ANSI C84.1 Range B tops out at 127 V). The engine carries the same model (`XF_VPK`, `XF_RSEC`, `XF_RPRI`, the
coupled `chargePair`), with rest rails within 3 mV of ngspice. Sag's drop at the five Sag contexts is unchanged to 0.01 dB.

The part is the **Antek AN-2225** (2 x 25 V, 200 VA): 26.1 V no-load at 120 V, 0.169 ohm paralleled. Its rails are in the table
below (`hardware/verify/supply_rails.py`; full load is a continuous 1 kHz sine into 8 ohm, its peak the loaded trough less 3 V;
restated 2026-12-16 with ANTRIEB's controller and its L7805 gone, 13.3 mA less rest load: +0.02-0.03 V everywhere).

| mains | + mean at rest | + trough at full | crest at rest (total) |
|---|---|---|---|
| 108 V | 31.58 V | 28.77 V | |
| 120 V | 35.24 V | 32.07 V | 70.84 V |
| 132 V | 38.90 V | 35.37 V | 78.18 V |

The BOM gives a substitution window in the model's own terms: no-load voltage 25.8-26.3 V at 120 V, and paralleled resistance
0.12-0.20 ohm. The 22 V and 24 V classes fail the power section's playing criterion at 108 V; the 2 x 25 V class passes with
the chip's local gain trimmed by about 1.1 dB, everywhere (being built as (A), below).

**The headroom rail (VHR) is 21.5 V** (an LM317AT, 249 / 4.02k), and the JFETs' 18 V sits beside it on the + reservoir, not
behind it. The LM317AT/NOPB is the A grade: TI SNVSAC2A gives its reference as 1.225-1.270 V over line, load and temperature
(the standard grade's 1.20-1.30 V was used before, wrongly). The LM337 stays standard grade, 1.213-1.287 V (SLVS047L). At worst
tolerance, with 1 % set resistors and the adjust current at 0-100 uA, `opamp_headroom.py --static` gives:

| check | figures | margin |
|---|---|---|
| the buffers on VHR clear the 18 V | VHR min 20.61 V - swing 0.3 - knee 0.25 against the 18 V's max 18.88 V | +1.18 V |
| VHR's input | max 22.59 V + 3 V (the sheet's regulation condition) against the 108 V full-power trough, 28.77 V | +3.17 V |
| the 18 V's input | 18.88 + 3 V against 28.77 V | +6.89 V |
| +15 V's input | 15.80 + 3 V against 28.77 V | +9.96 V |

Without the cascade, the order of VHR and the 18 V through power-on, power-off and dropouts is no longer fixed by construction.
It is shown by the power events (open, with the soft-switch work).

**The reservoirs are the Cornell Dubilier 381LQ472M063J032** (4700 uF, 63 V; 3.00 A at 120 Hz and 105 C). They were Nichicon
LGU1H472MELB (50 V, 2.58 A), which the new rails' ripple exceeds. `supply_rails.py` weights the + reservoir's current spectrum
by the 381LQ sheet's frequency multipliers (10-100 WV: 0.93 at 50 Hz, 1.00 at 120 Hz, 1.05 at 500 Hz, 1.08 at 1 kHz, 1.15 from
10 kHz). At 132 V with the continuous full-power sine the ripple is 3.27 A rms, or 3.17 A as a 120 Hz equivalent: 1.06 x the
105 C rating. At 120 V it is 2.97 A rms (2.88 A equivalent); at rest, 0.57 A (restated 2026-12-16, ANTRIEB).

The sheet's ambient multipliers (2.35 at 45 C, 2.20 at 60 C, 2.00 at 70 C) put the part at about half its allowed ripple in
the chassis air. Its life-against-ripple curve at 1.06 x gives the following, all for a continuous full-power sine, so program
material does better:

| local air | life |
|---|---|
| 45 C | about 250 kh |
| 55 C | about 120 kh |
| 65 C | about 58 kh |

**Chassis requirement: the LM3886's heatsink has its fins outside the chassis** (the rear panel). Then its 48 W (playing, at
132 V) leaves the box, and the inside air rises only by the transformer, rectifier and regulator losses (about 10-15 W): about
room + 5-8 K. Inside a chassis of about 0.5 m^2 (about 5.5 W/m^2 K), the 48 W would add about 20 K. The voltage margin is
40.6 V (the open-circuit bound at 132 V) against 63 V. The model's capacitors are ideal 4700 uF; the ESR (0.071 ohm max) is not
modelled.

**The limiter's detector stays rest-referenced (form (b)).** The rectifier was considered AC-coupled (form (a): 1 uF / 1M ahead
of it). On the time picture (`work/det/det_time.py`), the two forms are the same on the DIs at +12 dB, the held chord
and the pick after silence: the control voltage is within 7 mV, the speaker difference is -55 to -83 dB, and the envelopes are
identical. On asymmetric pulses (10 % and 90 % duty), (a)'s coupling capacitor charges to the signal's DC. Its control voltage
then departs by up to 119 mV, and its envelope dips 0.30 dB and recovers (Drive 7.5): a time-dependent action the limiter
otherwise does not have. (b) has no such time constant. Its static headroom passes (output -11.15 to +4.29 V against knees of
-13.89 / +16.68 V on +18 / -15 V).

**The Drive J201's gate network is the plain 47k stopper (c0), chosen.** The restage changed the gate's source impedance. The old
network's divider (165k + 82k around the Drive pot, with the 270k / 3.3 nF shelf) was replaced by the 142k / 6.28 nF shelf
against the pot. So at Drive 10 the gate sees a different impedance than the v0.4.1-era reference build did. That old impedance
was an accident of a divider, not a design choice. Three networks were weighed against the reference (fix05 4f5d464, makeup
rails ideal):
- c0: the plain 47k stopper;
- c1: a 133k stopper;
- c2: a tracking gang on the Drive shaft (12.7k + 65.67k x dv).

| row | c0 | c1 | c2 |
|---|---|---|---|
| small signal, 100 Hz-12 kHz, worst against the reference (Drive 10) | 0.120 dB | 0.123 dB | 0.025 dB |
| voice R against the reference, worst (Drive 10, Master 6.5) | 0.98916 | 0.99856 | 0.99828 |
| ladder, note train, attack squash, hiss | within 0.02 dB of each other | | |

Being nearer the reference is not by itself a reason to add a gang. The test is whether c0 can be told from c2 (ruled):
the suite's perceptual measures, c0 against c2, Drive 7.5 and 10 at Master 3, 6.5 and 9.5, on the four DIs
(`work/lmk/gatepair.py`):

| measure | worst, c0 against c2 | where it would be heard |
|---|---|---|
| difference R (Rnonlin, 20 s per DI) | 0.99511 (Drive 10, Master 9.5, the puzzle lead) | under 0.985 |
| pdl change | 0.04 dB | 1.0 dB |
| pristine spread_chord18 | 0.09 dB | 1.0 dB |
| pristine odd_chord18 | 0.04 dB | 0.4 dB (the P2 margin) |
| pristine fizz_-12 | 0.15 dB | 3.9 dB (the P2 margin) |

0 of 42 rows tell them apart; at Drive 7.5 R is 0.99997 or more. So the network is c0, with no gang, and the Drive shaft keeps its
module count. The 0.12 dB at 12 kHz at Drive 10 is this amp's response from now on; the reference build is not a release.

**Found: the LM3886 runs under its stable gain.** SNAS091C ("Layout, ground loops and stability") gives the part as stable at a
closed-loop gain of 10 or greater. The power stage's difference amplifier runs it at a noise gain of 5.93. This predates
v0.5; the trim's form (A) puts the chip at a noise gain of 11, and the choice of form is open (see the level work).

**The Drive stage's bias stays at round 10's 0.7 V, on its merits (2026-12-16).** Round 10 raised it to cure a duck from the old
fast limiter: a hard pick drove the stage into cutoff, its drain's mean fell 3.3 V, and that step settled the gain 0.8 dB through the
coupling. On today's circuit that premise no longer holds: each coupling or memory element is worth 0.15 dB or less. The onset row's
2 dB 'dip' at 31-51 ms is the static stage compressing the DI's plateau, not a duck. A freeze test (the limiter's state held from the
note's start) puts at most 0.38 dB of the held-note dip at 106-147 ms in stored state, and it is squash, with no swell at a held level
(the sag rule). So the onset row is not the argument either way. The bias was weighed on the amp's own rows, with makeup Rf to keep
the saturation point:

| Vb | makeup Rf | P2 reds (p2cells, 33 points + crunch), worst excess |
|---|---|---|
| 0.7 V (kept) | 13.7k | 2, +0.24 |
| 0.5 V | 14.7k | 3, +0.63 |
| 0.35 V | 15.0k | 3, +0.64 |
| 0.2 V | 15.4k | 3, +0.63 |

- The red comes from the makeup raise: Vb 0.7 with Rf 15.4k alone gives three reds.
- Vb 0.2 without the raise is greener on P2 but fails the saturation point (-35.79 dB, sustain 1.37).
- 0.2 V also moves the voice clearly (R 0.84-0.96 at the six settings).
- The knee rule passes either way.
- So 0.7 V stays.

The freeze test (a TUNE switch that holds the limiter's control state from a chosen instant; frozen past the note's end it matches the
free render exactly, frozen at 0 it matches the limiter off) gives the stored-state share of the line dip (free minus frozen, dB) on the
held lead notes at 70.72 / 67.69 s:

| setting | Vb 0.7 (kept) | Vb 0.2 |
|---|---|---|
| D10 / M3 | +0.32 / +0.17 | +0.38 / +0.07 |
| D10 / M6.5 | +0.11 / -0.03 | +0.06 / -0.21 |
| D10 / M10 | +0.06 / -0.07 | -0.47 / -0.45 |
| D8 / M6.5 | +0.16 / +0.16 | about 0 |
| D4.135 / M10 | about 0 | about 0 |

Red Rocks 18.85 s is static within +/-0.09 dB. On 70.72 s at D10 / M3 the limiter pulls the gain down steadily to -1.1 dB over 0-250 ms
while the input holds, and it recovers only as the note steps down and decays: squash and longer sustain, with no swell at a held level
(the sag rule). Onset is closed for UH-20. No onset row is read as a verdict until the suite's next cut fixes the measure's three
faults: the plateau reading, the alignment, and the worst dip moving 1.45-2.84 dB with the 1 ms frame's phase.

For the record (not acted on): Vb 0.2 V alone is greener on P2 and has a shallower static dip, but fails the saturation point.
Restoring the saturation point by means other than the makeup's gain was not tried. If the Drive 10 / Master 10 red cell is still there
after the power section lands, that is the first place to look.

**The Drive stage's +0.08 dB (engine against netlist), found and fixed (2026-12-16).** At every Drive above 0 (1.5, 3, 8; 220 Hz,
0.1 V) the engine's Drive stage stood 0.08 dB above ngspice's, and that level step alone made the whole -40.5 to -40.7 dB residual
there (20 log(10^(0.08/20) - 1)), -51.5 dB at the speaker. Bisected over 5f530e6..3bd90e8 by single compare.py renders on read-only
archives of each commit (Drive 1.5 at 220 Hz, 0.1 V): 5f530e6, cdcebfc, 4cbf5d6 and d61c469 read -64.1 dB at the Drive stage, level
+0.00; 3bd90e8 reads -40.5, level +0.08. The commits between d61c469 and 3bd90e8 touch neither engine nor netlist.

The cause is 3bd90e8's makeup amp off the limiter's reference (the makeup on +18 / -15 V, resting at 4.09 V): its + input is now
AC-coupled from node v through LM_CC 1 uF and biased at the rest by LM_RB 1M, and that 1M loads v (the divider's Thevenin there is
Ra || Rb, 9.1k). The netlist has the load (CLMC / RLMB); the engine's limiter() solved v without it, and 9.1k / 1M is the 0.08 dB.
Confirmed in the netlist alone: with lim_lm_rb at 100M the row reads -71.7 dB, level +0.00 on 3bd90e8's engine. Before 3bd90e8 the
makeup's input was DC-coupled to v (no load), so nothing was missing. The fix is in the engine, not the netlist: limiter() now adds
the load current (v - lcc) / LM_RB to v's node equation (Newton residual, its Jacobian and iout; lcc the coupling capacitor's charge,
one sample behind, moving at 0.16 Hz). After it: Drive 1.5 at 220 Hz, 0.1 V: -65.1 dB at the Drive stage, -64.9 dB at the speaker,
level +0.00; Drive 8 with Clip 10: -66.6 / -63.3 dB. The netlist was right; the accepted change that moved it (3bd90e8's makeup rest)
is unchanged.

## The Drive limiter's attack, fixed at its cause (v0.5, 2026-12-15)

The squash at a note's start was the limiter's own timing. Its averager (50k into 1 uF, 50 ms) brought the gain reduction in during
the note's first 50 ms, then the note's decay let it go again: a dip that swells back. On the attack-squash measure (the line-dip
against the note's own 150-300 ms sustain, limits from four TONEX captures plus 0.5 dB) the circuit was over at Drive 10 / Master 3
(+0.38), Drive 10 / Master 5 (+0.32) and Drive 7 / Master 3 (+0.05).

**The change.**
- The averager is now 150k into 1 uF (150 ms).
- The divider's ratio is divided by 4, which takes 2.5 dB off the hiss at Drive 10.
  - Ra 390k -> 97.6k.
  - The shelf 3.3n || 330k -> 12.2n (10n + 2.2n C0G) || 88.7k. That is the same zero (-0.6 %) and the same depth with Rb at 10k.
  - The makeup x 81.6 -> x 22.0 (21.0k / 1k).
- Small signal is within 0.015 dB of before, 41 Hz to 3 kHz.
- The held level is +0.10..+0.19 dB at Drive 10 and 0..-0.2 dB at Drive 5.5-8. That remainder is the VCR seeing four times the
  signal. (With Rsh and Cin only divided by 4, Rb unscaled, the shelf was 0.25 dB deeper at 41 Hz; the exact rescale removed it.)

**Release note (0.5.0):** the first 70 to 110 ms of a note reach the Drive stage up to 4 dB hotter and the note then settles instead of
dipping. To be judged by playing.

**Results.** Engine, 20 cells, against today. "Today" is the circuit before the change.

| measure | today | now |
|---|---|---|
| attack squash, worst margin (lim4) | +0.38 (3 cells over) | -0.27 (0 of 20 over; puzzle lead 55.59 s, D10/M3) |
| pump (suite rules, 72 cases): pluck / stiff note / sag adds | 0.26 / 0.10 / 0.13 | 0.29 / 0.10 / 0.14 (limit 1; 0 FAIL) |
| spiky pick (synthetic, a spike 4x the body over 1.5-8 ms against its twin) | up to 1.53 dB at bi | 0.43 dB |
| note train (8 loud, 12 soft), dip-and-swell at out | 0 | 0 |
| fold (D10/M3; D10/M9.5): slope / loss | -0.195 / 0.80; -0.115 / 0.72 | -0.064 / 0.40; -0.096 / 0.41 |
| voice R, worst, Drive 7-10 | 1 | 0.98576 (D10/M3 puzzle lead; 0.98314 before the shelf's exact rescale), crest <= 0.02 dB |
| hiss at the speaker, dBV(A), D0 / D5 / D10 (ngspice, input shorted) | -61.24 / -59.89 / -46.97 | -61.24 / -60.68 / -49.50 |

- Hiss at D10: the top sources are now Q1 (24.5 %), Q2 (17.6 %) and RCS (15.9 %); RLB was 35.4 % before.
- Low notes (41/82/196 Hz bursts, 0.1-3.4 V, Drive 5.5/8/10):
  - held THD and held ripple are equal or lower, by up to -1.9 dB and -1.2 dB;
  - the overshoot at Drive 10 / 41 Hz / 3.4 V is 2.0 dB higher, which is the slower attack.
- Engine against ngspice (compare.py):
  - Drive 8 at 0.1 V: speaker -67.5 dB residual;
  - Drive 10 at 0.3 V: speaker -58.5 dB, and -58.2 dB with blocks.py's parts (discrete=1).
  - Round 10 read -49.8 and -39.7 dB.

**The known latent motion.** The fall is complete at the output before the measure's sustain window opens: <= 0.08 dB still to come at
150 ms, over 24 onsets at D10/M3, D7/M3 and D5/M6.5. At the Drive stage's input (bi) it is not complete: up to 0.52 dB at D7/M3 and
0.63 dB at D5/M6.5 (3-4 of 24 onsets over 0.25 dB; puzzle lead 61.64 and 70.72 s). Today's is 0.11 dB. On these stimuli the Drive stage
hides it. It is recorded here because some other guitar or setting may not hide it.
- At 200 ms the attack-squash margin was larger (-0.42), but the bi fall was 1.56 dB. ruled for the smaller change.

**Rejected, each with the number that rejected it.**
- A fast peak branch beside the averager (3.3k-100k into 1 uF): the spiky pick costs the note 2.4-3.2 dB at bi (1.17 dB at the output on
  the synthetic pick), against <= 0.07 dB today.
- A body detector (the averager behind a 1.5-3 ms low-pass): the worst onset (puzzle lead 60.12 s) stays at 1.61-1.62 dB; one setting
  went to +0.76 over the limit.
- Feed-forward detection (the detector on the divider's input): not a level-holding loop. A -0.3 V / 1 mA J201 folds back from +9.55
  dBV at 2 V in to -20.5 dBV at 4 V.
- A J113 as the VCR (VGS(off) -0.5..-3 V, scaled divider and control): it holds 1.5 dB low, and THD at 41 Hz / 0.2 V is -18 dB against
  -25.
- Four J201s in parallel as the VCR (Rb 2.5k): the hiss at Drive 10 is -1.4 dB, against -2.5 dB for the ratio / 4, with four parts to
  select.
- A higher loop gain or an integrating control amp, to remove the held level's dependence on the device law (K 2.5 roughly halves the
  beta residual): it changes the attack and release just tuned, to remove a residual that selection already brings to +0.34 / -0.18 dB.
- A second trimmer on K, set with a second tone: it would fix the held level but not the knee distortion of a low-pinch-off,
  high-beta part (-15.6 dB at the knee against -25.3), so those parts must be turned away in any design.

## Calibration (per unit)

### The Drive limiter's VCR J201 (XL): selection, then the gate's rest trim (2026-12-15)

**What the spread does.** The limiter's VCR is a J201's channel. The data sheet (Linear Systems 2024 Data Book rev. A01, p. 62,
J/SST201) allows:
- VGS(off) -0.3 to -1.5 V (VDS 15 V, ID 10 nA);
- IDSS 0.2 to 1.0 mA (VDS 15 V, VGS 0);
- gfs >= 0.5 mS at VGS 0. Under the square law that means IDSS >= 0.25 mA/V x |VGS(off)|, so a -1.5 V part has at least 0.375 mA.

onsemi's MMBFJ201 sheet (rev. 1.4, January 2015) and Central's J201 (R3, 2021) give the same limits at VDS 20 V. The engine models the
vendor card (onsemi/Fairchild: VGS(off) -0.596 V, beta 1.304 mA/V², IDSS 0.463 mA).

Held level and knee THD against the card's part, at Drive 10, 196 Hz bursts 0.05-3.4 V peak (engine, a level-1 card per part).
VGS(off) is cancelled exactly by the trim below; beta is not:

| part (VGS(off), IDSS, beta) | held level, trimmed | THD at the knee (0.2 V), card's part -25.1 dB |
|---|---|---|
| on the card's beta, the whole range (-0.39 V / 0.2 mA to -0.88 V / 1.0 mA) | 0.00 dB | the same |
| beta 0.91 mA/V² (-30 %): -0.47 V / 0.2 mA, -1.05 V / 1.0 mA, -0.6 V / 0.33 mA | +0.31..+0.34 dB | -26.8..-27.2 dB |
| beta 1.67 mA/V² (+28 %): -0.35 V / 0.2 mA, -0.77 V / 1.0 mA, -0.6 V / 0.6 mA | -0.17..-0.18 dB | -23.4..-23.6 dB |
| box corner -0.3 V / 1.0 mA (beta 11.1 mA/V²) | -1.2 dB | -15.6 dB |
| box corner -1.5 V / 0.375 mA (beta 0.17 mA/V²) | +3.3 dB | |

Over 0 to 85 °C after a 25 °C trim (the card's Vtotc -2.5 mV/°C, Betatce -0.5 %/°C), the card's part holds:
- +0.49 dB near the threshold and +0.38 dB deep at 0 °C;
- -1.32 dB near the threshold and -0.81 dB deep at 85 °C.

The whole amp's J201s drift by the same physics. The comparison with the rest of the amp is still to come.

**Selection.** Accept a J201 for XL when its beta (the slope of root drain current against gate voltage, squared) is 0.91 to 1.67
mA/V². That keeps the held level within +0.35 / -0.19 dB of the card's part, and the knee's THD within 2 dB of it: the worst corner is
1.7 dB worse, so the distortion criterion does not narrow the window. Pinch-off only has to be inside the trim's range.

Measure beta like the fits below: two points high enough on the curve that the subthreshold tail does not bend them. A beta from IDSS
over a VGS(off) read at 10 nA mixes the square-law intercept with the tail and reads low.

With a 9 V battery, two 0.1 % resistors (1.00k and 10.0k, or 1 % ones measured with the meter) and a meter:
1. Drain to +9 V, gate to the battery's -, source to the battery's - through R. Read the voltage across R: Vs1 with 1.00k, Vs2 with
   10.0k. Then I1 = Vs1 / 1.00k and I2 = Vs2 / 10.0k.
   - The card's part reads Vs1 0.205 V (205 uA) and Vs2 0.420 V (42 uA).
2. beta = ((sqrt I1 - sqrt I2) / (Vs2 - Vs1))², and pinch-off |Vp| = Vs1 + sqrt(I1 / beta).
   - On the netlist's smooth card these read the true beta within 1 % across the window: within 5 % at its -0.35 V, high-beta corner,
     where they read low, so that corner is safe. They read Vp within 0.01 V (`hardware/verify/j201_select.py`, ngspice on J201MX).
3. Accept if 0.92 <= beta <= 1.66 mA/V² (1 % in from the window for the measurement) and 0.30 V <= |Vp| <= 1.15 V (the trim's range
   with the trimmer 10 % off).
   - In practice the J201's IDSS limit (<= 1.0 mA) keeps |Vp| under about 1.05 V at the window's beta.

The same two readings on any J201 give the data for the hardware-order question below.

**What backs the card, like with like (weak evidence).** Each figure below is a least-squares line through root drain current against
gate voltage, read from the maker's typical curves at VDS 10 V, 25 °C.

| source | part | beta (mA/V²) | intercept (V) |
|---|---|---|---|
| onsemi/Fairchild MMBFJ201/202 rev. 1.4, Fig. 3 (the process family) | "-2.6 V" | 1.45 | -2.78 |
| same | "-4.5 V" | 1.15 | -4.80 |
| Vishay Siliconix J/SST201 rev. G (2004), p. 3, output characteristics | "-0.7 V" | 0.95 | -0.58 |
| same | "-1.5 V" | 0.73 | -1.35 |
| Linear Systems 2024 Data Book rev. A01, p. 64 | "-1.1 V" | 0.75 | -1.03 |
| the card (onsemi/Fairchild) | | 1.30 | -0.60 |

- Siliconix's current axis is a uniform 0-400 uA grid with 320 misprinted as 360; read as uniform.
- In onsemi's and Siliconix's data, beta rises as pinch-off falls. onsemi's Fig. 1 has IDSS growing as |VGS(off)|^1.74, so IDSS / VGS(off)² rises
  toward low pinch-off.
- So the card's 1.30 at -0.60 V is in line with onsemi's process, and probably at or below its trend there. The card plausibly
  describes onsemi's parts. That is an extrapolation from the family's -2.6 and -4.5 V parts: onsemi publishes no J201-range curve.
- Siliconix's design sits at 0.95 for a -0.58 V part, just inside the window's bottom. Linear Systems' sits at
  0.75 for a -1.03 V part, below it. At the J201's low pinch-off (about 0.6 V) both would be somewhat higher by the same trend, but how
  much is not published.
- Expected yield into the window, from datasheets alone:
  - onsemi MMBFJ201: most parts, though perhaps above the top edge at the lowest pinch-offs;
  - Siliconix-design parts: about half;
  - Linear Systems: a minority.
  None of these is a measurement. The hardware-order question below makes it one.

**The trim (TR-LIM).** After the selection:
1. Set Drive 10 and Clip 0; the other knobs do not matter (each moves the reading by under 0.005 dB).
2. Feed a 1 kHz sine of 70.0 mV rms into the input jack from a signal generator, measured with the same meter.
3. Read the AC voltage at TP-LIM (the makeup amp's output, BLMK, against TP-REF, the 9 V reference). The waveform there is within 6 %
   THD, so any AC meter will do.
4. Turn TR-LIM until it reads 2.32 V rms (+7.29 dBV).
   - One turn moves it about 0.37 dB.
   - Voff 1.5 / 1.6 / 1.7 V reads +6.82 / +7.29 / +7.74 dBV.
   - The tone's level matters at 0.2 dB per dB.

What the trim does:
- TR-LIM is a 10k 25-turn trimmer between 12.1k and 73.2k from the 18 V supply, buffered. It sets the control amp's offset (Voff =
  16.64 V - Vq) and, through a unity difference amp (16.9k / 17.8k, 0.1 %), the lower clamp (VcMin = -(Voff + 0.9)).
- So the gate rests 0.65 V past the part's own pinch-off, and the knee sits where the card's part has it.
- The card's part wants Voff 1.6 V; the window's parts want 1.12 to 2.47 V. The range is 0.93-2.81 V, or 0.95-2.67 with the trimmer
  10 % low.
- The discrete control amp matches the macro's within 1.7 mV in its linear range and 5.6 mV at the clamps, at Voff 1.1, 1.6 and 2.5
  (blocks_check.py control).

### Every J201 position: one bin, then a trim (2026-12-15)

Every J201 in the amp is taken from XL's bin: the two-resistor test above, beta 0.92-1.66 mA/V² and |Vp| 0.30-1.15 V. Each
position then gets the trim that makes its part act like the card's, or none where none is needed.

How the positions were judged:
- Engine probe (UH20_TUNE hooks for each stage's Vto and Beta), on the puzzle and Red Rocks DIs, 12 s each, at Drive 0 and Drive 10.
- Level is the rms against the card's part. R is perceptual.difference_R against the card's part.
- The window was swept edge by edge: beta 0.92 / 1.29 / 1.66, each at |Vp| 0.30 up to the IDSS <= 1 mA limit. Four corners at one
  pinch-off had misled us for Q2 and Q3, so the edges are the measure here.
- The pair was run in ngspice (rhythm.py jbA / jvA, jbB / jvB).

| position | untrimmed over the window | trim | trimmed over the window |
|---|---|---|---|
| Q1 | -2.5 / +0.7 dB, R 0.954 (at |Vp| 0.30) | drain to the card's rest (12.89 V) | -0.40 / +0.24 dB, R >= 0.9979 |
| Drive stage | (rest drain 2.2-15 V across the window) | drain to 4.00 V (DTRIM, RDQ 100k) | +/-0.12 dB, R >= 0.9982 |
| Q2, Q3 | -6.2 / +2.3 dB, R 0.888 | gain: drain current set from the part's beta | +/-0.04 dB (Q3 -0.10 at D10), R >= 0.9982 |
| XL | as "The Drive limiter's VCR J201" above | TR-LIM | as above |
| XA / XB (the pair) | speaker DC to -733 mV (opposite edges) | the Sallen-Key high-pass blocks the DC (R153); beta matched for the voice | DC 0; level +/-0.1 dB, H2 0.2 dB |

**The Drive stage over the whole data-sheet box (IDSS 0.2-1.0 mA, |Vp| 0.3-1.5 V).** Even with its drain trimmed, the low-beta
edge fails: IDSS 0.2 mA at 1.5 V (beta 0.09) reads -1.5 dB, R 0.941. So the Drive stage needs the bin too.

**Q2 and Q3.**
- Their level is the stage's gm at its self-biased rest, and the window moves it -6.2 to +2.3 dB.
- A drain trim (the rest current fixed) leaves gm moving with the square root of beta: -1.33 to +0.87 dB, R 0.9875 at Drive 10.
  That is not good enough when the gain trim gets +/-0.04 dB from a DC measurement.
- The gain trim sets the rest current to the card's gm, Id = gm0² / (4 beta). Across the 47k drain resistor that is a drop of
  7.99 V / beta (beta in mA/V² from the selection test; within 0.04 V of the engine's own rest over the window). The drains then
  rest at 9.3 V (beta 0.92) to 13.2 V (1.66), against the card's 11.90 V.
- Below beta of about 0.9 no trim reaches the card's gm, because IDSS is too small. That is the bin's lower edge.
- Nothing downstream absorbs a Q2 or Q3 level error: they sit after TR-LIM, with only Master and the pair behind them.

**Each trim's circuit.** The engine and the netlist model the card's part, whose trims sit at 0 V, so neither changes.

| trimmer | where | range | note |
|---|---|---|---|
| TR-Q1 | the input follower's 2.2M bias (RINB) returns to the trim point instead of ground; Q1's gate follows the follower's DC | +/-0.62 V | 10 uF at the trim point; the follower is DC-coupled to Q1's gate |
| TR-D | the Drive stage's gate-return divider (VDVB: a trimmer between 48.7k to +15 V and 53.6k to -15 V, wiper bypassed to ground by CDVB 22 uF bipolar) | -0.68 to +1.99 V nominal, mid 0.65 V | sets its drain to 4.00 V (RDQ 100k, RBOT 36.5k). The J201 bin needs 0.352-0.952 V for that drain (nominal card 0.5955 V), centered in the trimmer's range; CDVB removes +/-15 V regulator noise and decouples RBOT from the wiper's Thevenin resistance (2026-12-29) |
| TR-Q2 | RG2's bottom (100k from Q2's gate) to the trim point | +/-0.62 V | 10 uF at the trim point |
| TR-Q3 | the bottom of all three of the pad's legs (R3VR, PAD-V / PAD-D's string, R3H), so the trim does not move with the knobs | +/-0.62 V | 100 uF at the trim point (0.7 Hz) |

TR-Q1, TR-Q2 and TR-Q3 are 100k 25-turn trimmers (Bourns 3296W) across the +/-15 V supply, each wiper through 57.6k onto 2.49k to
ground (`rhythm.jfet_trim`; built 2026-12-23: ruled in on 2026-12-15 and missing from the netlist until then). The bin needs -0.40 to
+0.55 V. Untrimmed, over the bin and 0 / 25 / 50 C, Q1's gm runs 282-871 uS and Q2's / Q3's 355-1183; trimmed at 25 C, 520-707 and
800-859. No J201 rests in triode or near cutoff at any of those points.

### The calibration, in order

**Before the build (per part).** Run the two-resistor test on every J201: Q1, the Drive stage, XL, Q2, Q3, XA and XB.
- Each must read 0.92 <= beta <= 1.66 mA/V² and 0.30 <= |Vp| <= 1.15 V.
- XA and XB must each read beta 1.20-1.41 mA/V² (the pair's voice), their Vs1 within 0.05 V of each other.
- Write each part's beta on the board's sheet: Q2's and Q3's set their trims.
- About 2 minutes a part. A sorted lot serves many amps.

**On the board.** Power on and wait 2 minutes. Each step is a DC or AC meter reading:
1. **TR-Q1:** Q1's drain to 12.89 V (against ground).
2. **TR-D:** the Drive stage's drain to 4.00 V.
3. **TR-Q2:** the drop across RD2 (47k, 0.1 %) to 7.99 / beta(Q2) V.
4. **TR-Q3:** the drop across RD3 (47k, 0.1 %) to 7.99 / beta(Q3) V.
5. **TR-LIM:** Drive 10, Clip 0, a 1 kHz sine of 70.0 mV rms into the input jack; TP-LIM to 2.32 V rms (steps above).
6. **TR-OUT, the output's standing DC.** A meter on its millivolt range across the speaker's terminals, the speaker connected, no signal, Master 0:
   - After 20 minutes on, set TR-OUT for 0 V, within 0.5 mV. One turn is about 1.2 mV.
   - Switch off, let the amp cool to the room (an hour), switch on and read within 20 s, as soon as the speaker switch has closed, in silence.
   - Then heat the LM3886's heatsink to 55 C. No guitar is needed: an 8 ohm, 50 W load resistor in place of the speaker, a 220 Hz sine into the input, Master up until the
     resistor has 15 V rms (28 W; the chip then turns the most into heat, about 31 W). A thermometer probe sits on the heatsink beside the chip. That alone reaches about
     38 C in a 25 C room, so wrap a folded towel round the fins; it takes about an hour (calculated). Take the towel off, pull the signal, and read the DC in silence within
     half a minute, still on the resistor.
   - TR-OUT stays where it is. The two readings may differ by 0.6 mV at most; a chip that moves more is changed, since its offset drifts too far with temperature. The data
     sheet gives no figure for that, so this is the check.
7. **The transformer's surface (the first build only).** The lid on, the 8 ohm, 50 W load resistor in place of the speaker, the knobs where playing draws the most: Volume 5, Treble 0, Middle, Bass, Presence and
   Master 10, Drive 7.5, Clip 0, Sag 0, Bright off, Shift on. The 220 Hz sine up until the resistor's voltage rises no more (about 16 V rms): that draws 2.63 A from each secondary, against the 2.70 A of
   the worst playing. Three hours. Then a probe on the outside of the winding, in the middle of its height, away from the airflow. The calculation says 26 C over a 25 C room at 120 V. **Over 30 C,
   stop: the figures in "The mains side" are redone before the amp is used further** (that would be 34 C at 132 V, 74 C in a 40 C room, 10 C under what the thermal cutoff holds).
   **And how much hotter the winding inside is, by two readings that put no strain on anything** (the winding's temperature is its copper's resistance):
   - Cold, after a night in the room: the amp unplugged, its mains switch on, 1.00 A of DC from a current-limited bench supply into the plug's two flat blades. Read the voltage across the blades
     with a second pair of leads: about 1.8 V. Write it down with the room's temperature. Always turn the supply down to zero before a lead comes off. A thermometer sits beside the thermal cutoff.
   - (a) The core: the amp plugged in and on, no signal, Master 0, four hours. Note the thermometer, switch off, **unplug**, switch on again, and read the voltage at 1.00 A as before at 30, 60, 90 and
     120 s. Draw the line back to the moment it was switched off. The core makes about 2 W.
   - (b) The copper: unplugged, the same two blades, now 2.4 A (about 4.3 V, 10 W), four hours. Voltage over current is the resistance, read while it runs; note the thermometer.
   - Each time the winding is at (234.5 + room) x hot / cold - 234.5, in C, hot and cold being resistances; one degree is about 7 mV at 1 A. The step is the winding less the thermometer; divide it by
     the watts. The calculation takes 1.1 C per watt for both.
   - The overload is then worked out, never run: 3.9 W x (a) + 38 W x (b), on top of 99 C. **If that is over 150 C, stop: "The mains side" is worked out again before the amp is left running
     unattended.** The 1.56 times there is worked out again in any case.

**The thermal cutoff is a one-time part.** It sits on the transformer and opens at about 94 C; the amp is then dead, with every fuse whole, until a new one is fitted. Playing never opens it, not even
into a 4 ohm speaker plugged in by mistake; a full-level test tone left on into 4 ohm may. The amp is for 8 or 16 ohm. Find what overheated the transformer first. Crimp the new one's leads: a soldering iron opens it.

**Interactions.**
- Steps 1-4 are DC rests behind coupling capacitors, so none moves another.
- Step 5 reads through Q1, so it comes after step 1. It is ahead of the Drive stage, Q2 and Q3, so steps 2-4 do not disturb it.
- Step 6 moves no other step, and no other step moves it: a high-pass stands between the board and the output chip.

**Time per amp.** About 10 minutes on the board and step 6's waiting, plus the selection: about 15 minutes for seven parts, or less from a sorted lot.

## Hardware-order questions

These questions gate nothing in software.

- **Which J201, decided by measurement (2026-12-15).** The model is onsemi's (Fairchild's) J201 card. Every J201 position is
  specified by a measured accept window centred on the card's part, any maker; "Calibration" has the limiter's (XL) window and its
  two-resistor test.
  - The datasheets suggest the card describes onsemi's process (beta about 1.15-1.45 mA/V² in its family's curves). Siliconix's design
    and Linear Systems' typical sit 25-45 % lower (0.73-0.95), at or below XL's window.
  - onsemi's through-hole J201 is obsolete; the MMBFJ201 (SOT-23) is active, with about a 52-week lead time. Central's sheet has
    limits only.
  - **Before any order of size,** buy about 25 parts of one date code from each candidate maker and run the two-resistor test on all of
    them: about 2 minutes a part with a battery, a 1.00k and a 10.0k resistor and a meter.
    - Forum lot data (weak) has VGS(off) / sqrt(IDSS) nearly constant within a lot, which makes beta mostly a lot property. So the
      sample's spread says whether a lot is usable as a whole, and its median says where that maker's lot sits.
    - 25 parts estimate a yield to about +/-0.2 (95 %). Ten are enough to see a lot's median beta to a few percent.
    - Test a second date code before relying on a maker for more than one batch.
  - **If the yield into the windows is poor:**
    1. **Buy and sort more,** or another maker's lot. The cost is parts and test time: at 50 % yield, two parts a position. It does not
       help if a maker's lots all sit below 0.91.
    2. **A second trim for low-beta parts:** a gain trimmer set with a second tone level. Below the window a part holds the level high
       (+0.34 dB at 0.91) and distorts less at the knee (-27 dB against -25), so only the level needs fixing. The cost is a trimmer, a
       second calibration step, and checking it over the whole range of the part.
    3. **Re-centre the circuit on the real typical:** the divider, Voff and K changed so a beta of about 0.8 sits mid-window, and the
       plugin's voice held by a re-fit of the card to measured parts. That is a version of its own: new card, engine, goldens, the full
       QA suite and a review.
  - Every J201 position now uses XL's bin ("Every J201 position: one bin, then a trim", above). Still open: the BOM's maker line.

## LAUT and SUMME on plain pots: two P11A modules a shaft (2026-12-14)

The rule of 2026-12-09: no controller ships, no digital pots. LAUT and SUMME were 100k dividers of AD5292 rheostats the MCU set on
the level law (six AD5292s), each with two J113 mutes whose gates an MCP4822 ramped through an OPA2134 level shifter ("The gain pots
as built" and "0 is silent", v0.5 final, below). Now each knob is two Vishay Sfernice P11A modules on its own shaft and one E96
resistor; the law is the shape of the track, and the mute is the knob's own end. Both knobs keep their law, which is the engine's
`masterLaw` (the 40 dB exponential level law to 7.5, its slope easing from 4 to 2.5 dB per unit over 7.5..8.5, -3 dB at 10; below 0.2
a C2 cubic fade to 0). (DESIGN's older text and README described LAUT on the plain level law; the engine has run LAUT on `masterLaw`
since v0.5 final, and that is the law built here.)

**Topology (B), 2026-12-15 (the choice; it supersedes the BUFT / CVMB / scaled-trim network described further down, which is
kept as (A), conv-level 69be41a).** LAUT returns to round 9's own trim: no follower, no DC block, no replica. The level wiper drives the
mute module directly, and the mute wiper drives the bass trim unscaled, C2A 15 nF || (C2B 205 nF + r) into Q2's gate, RG2 back to
100k. BUFT / BUFR (an OPA2197), CVMB, RRP, CRA, CRB, RMT, RMB and RPA are gone, and the trim's two MCP41HV51s with them: r is now two
P11S rheostat modules ("Made-to-order trims", below). The mute module is 2.2M (a P11S: the P11 data sheet, 51031, makes non-linear
tapers in P11A from 470 ohm to 250k only, in P11S / P11M cermet from 100 ohm to 2.2M), so the trim loads the mute at 100k and the
mute loads the level module at 95.65k. LAUT uses SUMME's level module (the same part and table) with its fixed resistors refit for
that load (below), and the mute's taper below its land is refit so the fade is (A)'s (below). The engine's netStack again ends at Q2's
gate (rN1, 6 capacitors: CT, CB, CM, CBR, C2A, C2B), with Q2's gate current injected there, as before cb90afb. Under (B):

| shaft | modules | module | role |
|---|---|---|---|
| LAUT | 3 | 1: 71.3k specific taper (RV1 / RV2), SUMME's part, behind RVS 21.3k (0.1 %, E192; 28.7k until R164) | the level divider: RVS from the stack's output to the top lug, the wiper to the mute's CW lug, the CCW lug to ground |
| | | 2: 2.2M P11S specific taper with a land (RVM1 / RVM2) | the mute: CW lug on the level wiper, CCW lug to ground, its wiper drives the bass trim (C2A, C2B) |
| | | 3: 1M P11S rheostat, the trim's LAUT part (RBT, table LA) | the trim's r, with ANTRIEB's module across it |

The 2.2M module's land (a conductive land on cermet) is a requirement, like the 10k / 100k ones': the resistance over the land, measured at incoming inspection, shows it; P11S non-linear is rated
0.5 W. **One level part, not two** (`level_pots.py spec`, LAUT_B; the fit's search in the commit's notes): with the mute module on its
land LAUT's level wiper sees RL = RE + (RE + Rmute) || 100k, where (A)'s saw 100k; SUMME's module (its share fixed) with LAUT's
resistors refit minimax against (A)'s gain over knob 0.05..10, on the design model (a 10k source):

| mute | resistors | worst (ideal values) | worst (E96) | worst (E192) |
|---|---|---|---|---|
| 1M | RT alone | 0.082 dB | | |
| 1M | RT + a series R from the wiper (best of RT + series / shunt / across the module) | 0.041 | 0.059 | 0.047 |
| 2.2M | RT alone | 0.037 | | |
| 2.2M | RT 27.63k + series 1.32k | 0.019 | 0.041 (27.4k, 1.37k) | 0.023 (27.7k, 1.30k) |
| 2.2M | RT alone (laut0) | 0.037 (28.89k) | 0.053 (28.7k) | 0.053 (28.7k) |

Built (laut0, 2026-12-15; RVS 21.3k since R164, for the signal's 0.67 dB): 2.2M, RVS 28.7k (0.1 %), no series resistor: against (A) +0.053 / +0.051 / +0.049 / +0.043 / +0.023 /
-0.013 / -0.003 dB at knob 0.05 / 0.2 / 1 / 2.5 / 5 / 7.5 / 10 (worst 0.053 at 0.05). The series resistor (RVSR, 1.30k, wiper to the
mute's CW lug) trimmed the fit to 0.023 dB and had no other job (764dbbe: the fit alone); its thermal noise went straight into Q2's gate
and was LAUT's whole hiss excess against v0.4.1 (+0.15 dB A at the clean defaults, matched where the hiss is heard; with it gone +0.01).
Either is under the parts' own: 1 % on RVS alone is 0.08 dB at the top, and the module's total (+/-10 %) 0.55 dB at p95
("Tolerances"). The two-part refit it replaces was exact on the model (a 71.9k module behind 28.0k; 9e83783).

The 2.2M mute's track below its land (% of 2.2M): 0.1: 70.66 | 0.25: 88.33 | 0.5: 95.00 | 0.75: 97.54 |
1: 98.84 | 1.25: 99.53 | 1.5: 99.86 | 1.75: 99.98 | 2-100: 100 (the land). Its ratio into the trim's 100k equals the 10k module's into
10k, so the fade below 0.2 is (A)'s; the plain cubic share on a 1M track would have faded 5.4 dB deeper at 0.1 and about 9 dB at 0.05.
At the CCW stop the mute's wiper sits on its 2 ohm end against 2.2M: -121 dB, with the level module's -94, -215 dB.

Under (A), for the record:

| shaft | modules | module | role |
|---|---|---|---|
| LAUT | 2 | 1: 71.3k specific taper (RV1 / RV2), behind RVS 29.4k (E96; 28.7k since 2026-12-15, topology B) | the level divider: RVS from the stack's output to the top lug, the wiper into the bass trim's follower (BUFT), the CCW lug to ground |
| | | 2: 10k specific taper with a land (RVM1 / RVM2) | the mute: from BUFT's output through CVMB (22 uF film, a DC block) to the CW lug, the CCW lug to ground, its wiper drives the bass trim |
| SUMME | 2 | 1: 71.3k specific taper (RM1 / RM2), behind RMS 29.4k | the level divider: from Q3's follower (4.7k, 1 uF, 4.7k) to the top lug, the wiper through C5 (1 uF) |
| | | 2: 100k specific taper with a land (RMM1 / RMM2) | the mute and the makeup stage's input bias (RL1's 100k, which it replaces): from C5 (the CW lug) to ground, its wiper the makeup stage's input (BMKF, an OPA2140 half) |

**SUMME's range (2026-12-15).** Master (b) (82931a7: RMS 0 so the module sat on R4 directly, R4 1k) was merged to bring
SUMME's top up to v0.4.1's Master 10 (+4.3 dB). It was a hotter law, not a wider range: at the same Master number it drove the power
section about 4.4 dB harder (mki +3.9 dB at Master 7.5, +4.4 at 9.5), which the merge gate caught (Drive 10 / Master 9.5: P2 spread
-15.52 -> -12.28, fizz -21.0 -> -12.3). It is withdrawn (sumtop c844ecc): RMS 29.4k and R4 4.7k are back, and the design's own
Master law (dc4c6e8's) is the reference the pristine grid is drawn on. The merge was gated against dc4c6e8: voice R 1.00000 at all six
settings, ladders identical, no pristine row moved. A shunt from mw to ground on (b)'s parts was tried and rejected: one fixed
attenuation cannot follow the module's load as the knob turns (-1.70 dB at knob 0.5-5, 0 at 10). The design's Master 10 is 1.34 dB
under v0.4.1's Master 10 at the defaults; matched by sound, it is v0.4.1's Master 8.436. Sessions move by sound and output trim
(the migration notes), not by a knob number.

Readings on the merged tree (c844ecc's circuit):
- `level_pots_dc.py --tran` on the leakage basis (0.5 x the dielectric's 25 -> 85 C factor), 85 C: SUMME's mute wiper 0.30 mV DC
  (0.001 mV at 25 C), its level wiper and track 0 (C4 and C5 block); Master 0 -> 0.2 pulses at the speaker 1.26 / 0.93 mV (5 / 20 ms,
  Clip 0) and 7.97 / 5.88 mV (Clip 10), Master 0.2 -> 10 in 300 ms 0.00; LAUT's tracks 0.81 / 0.80 mV, its wipers 0.80 mV at Volume 10;
  Volume moves at Master 10: 0 -> 0.2 in 20 / 5 ms 0.76 / 2.39 mV, 0.2 -> 10 in 300 ms 4.15 mV. (To be re-read after conv-clip's makeup.)
- SHQ (an OPA2134 half, the Presence stage's unity inverter) drives RPI2 10k in parallel with RTH3 4.7k + C4 + R4 4.7k + RMS 29.4k +
  SUMME: 80.4k at Master 10, 8.9k with RPI2. In ngspice at 1.6 V, 82.4 Hz / 1 kHz: Drive 0 / Clip 0 / the rest 10, -13.04..+12.67 V
  against the model's +/-13.06 V rail at 1.48 mA peak; everything 10, Clip 0, -13.04..+11.04 V. The sheet (SBOS058B) guarantees
  (V+) - 1.5 V / (V-) + 1.2 V into 2k (6.75 mA). Engine and ngspice agree at SHQ to 1 mV on chord18 (7.812 / 7.813 V at Drive 10 /
  Master 9.5); the 0.84 dB once reported was a harness driving ngspice 4.08 dB cold (a PWL scaled twice by 1.6 V).
- Master's knob rows (the suite's functions): cliffs PASS in all seven contexts (at most 3.9 LU, 9.1 dB THD, 1.3 dB shape a unit),
  sweep PASS (-122.6 -> -16.2 dB); quarters raise in perceptual.pdl_of at Master 0 (the render's only frame over its gate is the
  start-up's), on every tree since cdcebfc, pending the suite's fix. The G_total law's quarters: 2.5 -> 5 about 9.5 dB, 5 -> 7.5
  about 8.9, 7.5 -> 10 about 6.9.
- Hiss: see "Hiss at matched sounds" under Method. At the ruled match against v0.4.1 the defaults read +0.31 / +0.27 dB (shorted /
  humbucker), crunch +1.33 / +0.69, Master 10 (matched at v0.4.1's 8.436) +0.31 / +0.27; the excess is Clip's RCS (the PGA model's
  29 dB cut and make-up; conv-clip's analog Clip removes that path at Clip 0) and LAUT's RVSR (laut0). The "-0.14 / -0.18" once quoted
  here for (b) was a different match (Presence by RPR's resistance), not a different circuit: (b) and the design law read the same.

**The level module.** Its share below the wiper is s(x) = masterLaw(x) / masterLaw(1), x the rotation 0..1, so the divider's ratio
is exactly the law: 71.3k / (29.4k + 71.3k) = 0.7080 at 10 (the law's 0.70795, +0.001 dB), and the two legs total 100.7k at every
setting: the source sees the 100k it saw, the bass trim's replica and the follower see the same Thevenin, and HELL's 390 pF + 33k
(from the module's top lug to its wiper, as from the old pot's top) is the same network. The engine (`Engine::Pots::levelLegs`) and
rhythm.py (`pots.level_legs`) model it as the law plus the 2 ohm end at each lug: no wipers, codes or steps.

**The mute module.** Its wiper rests on a conductive land joined to its CW lug from 2 % of the travel (knob 0.2) up: ratio 1, 2 ohm in
series, nothing else in circuit. Below it the track runs down to the ground lug, 1 - (1 - k / 0.2)^3 (meeting the land with zero
slope and curvature), and 0 at the CCW stop. Knob 0.2 is where the law's own fade begins, so the mute only deepens a region that was
already fading to silence; its shape there is uncritical (any monotone rise works), and only where the land starts matters: a land
0.25 / 0.5 / 1 % of travel late leaves 0.012 / 0.070 / 0.33 dB off at knob 0.2 and nothing from 0.25 up. At the CCW stop both wipers
sit on their ends: -94 dB from the level module (2 ohm against 100.7k; the data sheet's bound 90 dB), and another 74 dB (LAUT, 2 ohm
against 10k) or 94 dB (SUMME) from the mute: -168 / -188 dB. There is no switch, no gate drive and nothing to ramp: the walk into and
out of 0 is the knob's own rotation through a continuous track, and the engine's two-pole knob glide is the only smoothing it needs.

**The 2 % rise is a requirement on the made-to-order track** (the resistance over the land's edge, measured at incoming inspection, shows it), and the design is for 2 %. If the rise can only be made wider, a
4 % rise (land from knob 0.4) is the accepted fallback (2026-12-14): its worst knob shift is about 0.10, inside the
level module's own Monte Carlo p95 (0.17). 6 % (land from knob 0.6) reaches about 0.17. The mute module's extra attenuation by knob
(hand-computed from the share 1 - (1 - k / k_land)^3 into the module's load, about +/-0.05 dB):

| knob | 0.05 | 0.1 | 0.15 | 0.2 | 0.25 | 0.3 | 0.35 | 0.4 | 0.5 |
|---|---|---|---|---|---|---|---|---|---|
| 2 % (as designed) | -4.76 | -1.16 | -0.14 | 0 | 0 | 0 | 0 | 0 | 0 |
| 4 % (fallback) | -9.63 | -4.76 | -2.43 | -1.16 | -0.47 | -0.14 | -0.02 | 0 | 0 |
| 6 % | -12.78 | -7.51 | -4.76 | -3.05 | -1.92 | -1.16 | -0.65 | -0.33 | -0.04 |

Rendered at each rise (a UH20_TUNE build reading MUTE_KM = 0.2 / 0.4 / 0.6, the land's start in knob units; every render's applied
settings, MUTE_KM included, asserted against the request): the walks through 0..0.3 (a glide 0 -> 0.3 -> 0, jumps 0 <-> 0.3 and 0.15
<-> 0.25 every 200 ms, four random walks; LAUT and SUMME, the other at 10, clean and hot, 48 and 44.1 kHz; the suite's walk metrics)
and the suite's knob_jumps (end to end both ways on six stimuli in seven contexts; tier full):

| rise | walks through 0..0.3 | worst step ratio (limit 3.0): LAUT clean / hot, SUMME clean / hot | knob_jumps |
|---|---|---|---|
| 2 % (as designed) | 56 / 56 PASS | 1.10 / 1.17, 1.00 / 1.11 | 84 jumps each, PASS ("The suite" below) |
| 4 % | 56 / 56 PASS | 1.13 / 1.22, - / 1.19 | 84 jumps each, PASS (volume, master, bright, shift) |
| 6 % | 56 / 56 PASS | 1.00 / 1.22, - / 1.21 | 84 jumps each, PASS |

(-: SUMME clean below 0.3 at 4 % and 6 % is under the click metric's level floor, so it has no step to rate. The 4 % and 6 % runs are
on the input stage before the OPA1655 follower; the input does not touch the mute path.)

**The first quarter by hand** (`hardware/verify/level_first_quarter.py`, the suite's own measures and walk metrics, every context of
tests/sanity/uh20.json, 2114 renders, every one's applied settings asserted; PASS). The suite's quarters cannot judge 0-2.5 (its PDL
reads knob 0, which is now silent: "[not covered]"), so this is its stand-in. Level (the suite's loud_level on its synthetic DI, dB)
at knob 0 / 0.2 (the land's edge) / 0.3 / 0.5 / 1 / 1.5 / 2.5, the other knob at the context's:

| knob (context) | 0 | 0.2 | 0.3 | 0.5 | 1 | 1.5 | 2.5 |
|---|---|---|---|---|---|---|---|
| LAUT (clean) | -122.6 | -32.5 | -32.1 | -31.4 | -29.4 | -27.5 | -23.9 |
| LAUT (hot) | -122.6 | -23.2 | -22.9 | -22.1 | -20.3 | -18.5 | -15.9 |
| LAUT (lead, master 9.5) | -122.6 | -22.8 | -22.4 | -21.7 | -19.8 | -18.2 | -15.7 |
| SUMME (clean) | -122.6 | -43.0 | -42.6 | -41.8 | -39.8 | -37.9 | -34.0 |
| SUMME (crunch; lead within 0.1) | -122.6 | -37.7 | -37.3 | -36.5 | -34.6 | -32.6 | -28.8 |
| SUMME (hot) | -122.6 | -38.1 | -37.8 | -37.0 | -35.0 | -33.0 | -29.2 |

(-122.6 is the measure's floor: silence.) The steps, in 0.05:
- From the land up (0.2-2.5) the law is 4 dB per unit: every 0.05 step is +0.194 to +0.198 dB small-signal in every context, +0.09 to
  +0.20 dB in loudness (the smaller where the stages after LAUT already squash, clean and lead at Master 9.5 and hot). The largest
  step against the four around it (the suite's cliff_ratio rule, 2.5) is 1.34x (LAUT, clean, Master 9.5, at 2.45-2.5); in most
  contexts 1.00. No step is a jump.
- Below the land is the fade to silence: the law's own C2 cubic (the engine's levelLaw below 0.2, the same before the conversion)
  times the mute module's share. Its steps grow toward 0 by design and are on the design's to 0.03 dB: small-signal 0.1-0.15 / 0.15-0.2
  +2.95 / +0.59 dB on LAUT (design +2.97 / +0.60, the mute into the trim's 10k) and +2.19 / +0.46 on SUMME (design +2.20 / +0.46); in
  loudness LAUT 0.05-0.1 +8.2 to +8.3 dB and SUMME +7.3; 0-0.05 is the knob leaving its silent end (+61 to +88 dB).
- The land's join, small-signal in 0.01 steps: LAUT 0.18-0.19 +0.0615, 0.19-0.2 +0.0427 | 0.2-0.21 +0.0395, 0.21-0.22 +0.0395 dB
  (design +0.0622, +0.0432 | +0.0400, +0.0400); SUMME +0.0540, +0.0416 | +0.0395, +0.0395 (design +0.0546, +0.0421 | +0.0400, +0.0400),
  the same in every context. The slope runs continuously into the law's 4 dB per unit: the mute's share meets the land with zero slope
  and curvature, so the land adds no kink (adjacent 0.01 steps over 0.10..0.30 differ by at most 1.62x on LAUT, 1.48x on SUMME, the
  design's own 1.61 / 1.48: the fade's curvature). Not a cliff.
- Shape (the suite's shape_of) moves at most 0.12 dB per 0.05.

The walks through 0..0.5, through the suite's click detector (walk_click_problems with its steady HF bound, the settle residual, the
peak; a glide 0 -> 0.5 -> 0, 1 s each way; jumps 0 <-> 0.5 and 0.15 <-> 0.25, across the land's edge, every 200 ms; four random walks;
every context, 48 and 44.1 kHz): LAUT 98 / 98 and SUMME 98 / 98 PASS. The step ratio (limit 3.0): LAUT at most 1.12; SUMME's first
quarter is under the step metric's absolute gate (a 20 ms window's largest sample step under 1e-3 counts as "no playing"), so the
ratio is also read on each render scaled to a 0.5 peak: at most 2.36 (LAUT) and 2.37 (SUMME), both lead, a random walk. No click at the
land. Whether a quarter that begins at a declared mute is judged by the suite is a question for the suite.

**Under (B)** (2026-12-15, the same run, 2114 renders, PASS): LAUT's levels at 0 / 0.2 / 0.3 / 0.5 / 1 / 1.5 / 2.5 are (A)'s within
0.1 dB (clean -122.6 / -32.5 / -32.1 / -31.3 / -29.4 / -27.5 / -23.9; hot -122.6 / -23.2 / -22.8 / -22.1 / -20.2 / -18.5 / -15.8;
lead, Master 9.5 -122.6 / -22.7 / -22.4 / -21.6 / -19.8 / -18.1 / -15.7); every 0.05 step from the land up +0.194..+0.197 dB
small-signal; the fade's 0.1-0.15 / 0.15-0.2 +2.94 / +0.59 dB (design +2.97 / +0.60); the land's join 0.18-0.19 +0.0614, 0.19-0.2
+0.0426 | 0.2-0.21 +0.0395, 0.21-0.22 +0.0395 dB (design +0.0622, +0.0432 | +0.0400, +0.0400), adjacent-step ratio at most 1.61 (the
design's 1.61); the largest step against its neighbours 1.34x (limit 2.5); shape at most 0.12 dB per 0.05. The walks through 0..0.5,
across the land both ways: LAUT 98 / 98, SUMME 98 / 98 PASS, worst step ratio 1.12 (2.37 scaled to a 0.5 peak). Knob 0 (`uh20_cli`,
the puzzle lead DI, the first 12 s, REC peak after the first second): hot LAUT 0 -188.7 dBFS (-187.2 with HELL), Volume 0 / Master 10
-195.1, clean Volume 0 -200.8 (playing: hot -4.0, clean -8.7). (A)'s figures above are on another DI; the mute's own depth is 47 dB
more (the 2.2M module's -121 dB at its stop against the 10k's -74). (These are with the 2.2M mute and SUMME's level module; the levels
and steps above are the run on 9e83783's two-part refit, within 0.02 dB of these.)

No switch module either way: a switch is what this design removed, and a slightly longer fade into 0 is the better trade.

**Hardware-order questions (Vishay; they gate nothing in software).**
1. The mute module's land: can the P11A mute module (10k for LAUT, 100k for SUMME) be made with a conductive land joined to the CW
   lug from 2 % of the electrical travel, its track rising 0 -> 100 % over 0-2 % (the table above)? If only a wider rise: 4 % is the
   accepted fallback (above). If no land at all: the fallback below.
2. The level module's specific taper (the table above), conformity +/-3 % of the local value, total +/-10 %.

The fallback if Vishay will make no land (`hardware/verify/level_pots.py mutefallback`): each mute module a stock P11A F taper
(the catalogue's antilog, 1 - L(1 - x)), 220k, with one E96 resistor, Rp 1.05k (1 %), from its wiper to its CW lug. Rp holds the
wiper's ratio near 1 over the travel (at the CW end the track's own lug), and the CCW stop still puts the wiper on its 2 ohm end:
54.4 dB from the mute (148.4 dB with the level module's 94; the land's 168 / 188 dB). The ratio is
now a smooth curve, not 1 from knob 0.2 up; its nominal is divided out by retapering the level module (made to order either way;
the retapered track stays monotone from 0.2 and under its total), which then differs per shaft (two level parts instead of one).
What the retaper cannot know is the law error:

| | divided out (nominal, dB) at 0.2 / 0.5 / 1 / 2.5 / 5 / 10 | the law error left (dB) at 0.2 / 0.5 / 1 / 2.5 / 5 / 10 | the DC block's corner |
|---|---|---|---|
| LAUT | -1.28 / -1.04 / -0.96 / -0.90 / -0.86 / 0 | +0.59 / +0.54 / +0.52 / +0.51 / +0.49 / 0 | CVMB into 7.6k at least: 0.95 Hz (land: 1.45 Hz) |
| SUMME | -0.84 / -0.33 / -0.15 / +0.03 / +0.33 / +1.01 | -0.40 / -0.17 / -0.10 / -0.07 / -0.11 / -0.22 | C5 into 19.8k at least: 8.0 Hz (land: 1.6 Hz) |

The error is the worst over the tolerances (total +/-20 %, the stock taper's share +/-10 % of its local value, its conformity not
being specified; Rp +/-1 %) and the load: LAUT's 82 Hz / 1 kHz / 5 kHz with the trim's RBT at 75 ohm and 100k; SUMME's 82 Hz and
1 kHz. LAUT's +0.5 dB is not the law but the trim: the mute's Thevenin (up to Rp, 1.05k, where the land's is 2 ohm) in series with
the trim's coupling lifts 82 Hz by 0.5 dB when RBT is at 100k (the trim's bass cut at its deepest), 0.01 dB at RBT 75 and at 1-5 kHz;
LAUT's tolerances alone are 0.15 dB at 0.2 and at most 0.06 from 0.5 up. SUMME's is its tolerances: the mute's input resistance
(19.8k at 0.2, 220k at 10, where the land's is 100k) is now the level module's load. Against the land: 0 dB from knob 0.2 up and
no tone interaction. If chosen, SUMME's C5 would go to 4.7 uF film to bring its corner back under 2 Hz, and the walks and
knob_jumps would be rerun on a build with the fallback's ratio (pots.mute_share).

Why a second module: the level module's end alone (no mute) leaves hot LAUT 0 at -65.6 dBFS peak on REC, 9 dB above the J113s'
-74.7 (Drive 9.47, Master 9.5: the gain after LAUT undoes most of 94 dB), so it would have lowered the floor. Rejected without
building: an RS switch module with an RC ramping the J113s (the J113's conductance changes mostly near pinch-off, so an RC gate
releases it abruptly while the knob's glide is already moving: v0.5's 5.5 dB of HF over the unit test's 3; and a fast release
injects about 10k x 2 pF x 12 V / tau through Cgd, 2.4 mV at 0.1 ms); a J113 across the bottom leg is redundant with a 2 ohm end; a
stock RSD switch module in series (open at the CCW stop, into a 1M bias) would be silent too, but it steps the signal that is left,
where the mute module has no step at all.

**Taper tables (the part specification),** resistance from the CCW (ground) lug to the wiper in % of the module's total against
rotation in % of the electrical travel; smooth and monotone between the points (PCHIP), conformity +/-3 % of the local value, total
+/-10 % (required). The same level module on both shafts:

| rotation % | 0 | 0.1 | 0.25 | 0.5 | 0.75 | 1 | 1.25 | 1.5 | 2 | 2.5 | 3.5 | 5 | 10 | 15 | 20 | 25 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| level (71.3k) | 0 | 0.208 | 0.4826 | 0.8495 | 1.117 | 1.303 | 1.422 | 1.491 | 1.549 | 1.585 | 1.660 | 1.778 | 2.239 | 2.818 | 3.548 | 4.467 |

| rotation % | 30 | 35 | 40 | 45 | 50 | 55 | 60 | 65 | 70 | 75 | 77.5 | 80 | 82.5 | 85 | 87.5 | 90 | 95 | 100 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| level (71.3k) | 5.623 | 7.079 | 8.913 | 11.22 | 14.13 | 17.78 | 22.39 | 28.18 | 35.48 | 44.67 | 50.00 | 55.33 | 60.29 | 64.94 | 69.78 | 74.99 | 86.60 | 100 |

| rotation % | 0 | 0.1 | 0.25 | 0.5 | 0.75 | 1 | 1.25 | 1.5 | 1.75 | 2-100 |
|---|---|---|---|---|---|---|---|---|---|---|
| mute (LAUT 10k, SUMME 100k) | 0 | 14.26 | 33.01 | 57.81 | 75.59 | 87.5 | 94.73 | 98.44 | 99.80 | 100 (the land, joined to the CW lug) |

PCHIP through the level table against the law: worst 0.22 % of the local value, 0.019 dB (`hardware/verify/level_pots.py spec`).

**Fit against today's,** the gain into each knob's load (LAUT: 10k from the stack into the trim's replica; SUMME: 9.4k into the
makeup stage's 100k), knob 0.05..10 in 0.05 steps, above the mute (from 0.2): worst 0.187 dB at 0.2, 0.139 at 0.5, 0.084 at 1, 0.015 at
2.5, 0.005 dB or less from 5; knob shift at most 0.047 (at 0.25). Both shafts the same to 0.001 dB. Against the law itself the module
is exact; the residue is today's AD5292 wipers (120 + 240 ohm, a floor of sqrt(v^2 + 0.0005^2)) that the module no longer has. In the
mute's region the change is the mute itself: -4.8 dB at 0.05, -1.2 at 0.1, -0.1 at 0.15 (a knob shift of 0.025 at most).

**Stock tapers first, rejected** (`level_pots.py stock`: every stock P11 taper, A, L = (81^x - 1) / 80, F = 1 - L(1 - x), one module
or two on the shaft (one as the bottom leg's rheostat, one as the top's), with up to three E96 resistors (ahead of the top lug, across
the track, at the wiper to ground), fitted minimax then snapped to stocked P11 values (470 ohm-220k) and E96; worst dB over 0.05..10 /
knob shift / the source resistance's change, LAUT; SUMME within 0.3 dB of these):

| network | worst dB | knob shift | source R |
|---|---|---|---|
| one A + resistors | 10.24 | 2.66 | +562 % |
| one L + resistors | 10.21 | 3.01 | -90 % |
| one F + 4.64k at the wiper (220k) | 5.52 | 1.80 | +263 % |
| two: A + A (220k, 220k, 12.7k) | 7.64 | 1.98 | +394 % |
| two: A + F (220k, 220k, 4.87k) | 5.13 | 1.69 | +163 % |
| two: F + F (50k, 220k, 5.23k) | 5.25 | 1.71 | +168 % |
| two: A + L, L + A, L + L, L + F, F + A, F + L | 8.76-9.68 | 2.11-3.25 | |
| best fitted, any values (A + F, 227.6k / 250k / 4.92k) | 4.26 | 1.67 | |

No stock track follows a 4 dB-per-unit exponential down to knob 0.05-1 (L(0.1) is -43 dB where the law is -36). A 100k level module
with 243k across its lugs would keep the 29.4k but raise the source impedance 39 % (and move HELL); a 100k module behind 41.2k loads
the stack with 141k. The 71.3k module behind 29.4k changes neither.

**Tolerances** (`level_pots.py mc`, 4000 units: conformity 3 % at each table point (2 sigma, clipped), the track's rotation 0.25 %
of travel (1 sigma), total +/-10 % (2 sigma), 29.4k +/-1 %): the worst |dB| over knob 0.5..10 against the nominal, median / 95th
percentile / worst: LAUT 0.33 / 0.55 / 0.91, SUMME 0.33 / 0.55 / 0.95 dB; as knob numbers over 0.05..10: LAUT 0.10 / 0.17 / 0.26, SUMME
0.10 / 0.17 / 0.31. Below 0.5 the track is under 1 % of its total and a quarter percent of rotation is a large share of it, so it is
judged in knob numbers there (included above). Order both modules at +/-10 % total.

**Engine against ngspice** (`hardware/verify/level_pots_ac.py`: the engine's small-signal model against ngspice .ac on rhythm.py's
netlist, input jack to speaker, octave bands 125 Hz-4 kHz, at each knob's 0 / 0.05 / 0.1 / 0.2 / 1 / 2.5 / 5 / 7.5 / 10 in the clean,
crunch and lead contexts, LAUT also with HELL): worst band 0.0154 dB (LAUT), 0.0146 (LAUT, HELL), 0.0144 (SUMME), limit 0.15; the
0.015 is the lead context's own (it is the same at every knob). At 0 both agree: the speaker's loudest band -106 dB (clean, LAUT 0;
G_total -113), -136 dB (clean, SUMME 0; G_total -143) re the input. Against the engine before (the AD5292 legs and J113s), worst band: 0.010-0.014 dB at 5 / 7.5 / 10, 0.025 at 2.5,
0.094 at 1, 0.197 at 0.2, then the mute's -2.3 / -7.3 dB (LAUT) and -1.4 / -5.4 dB (SUMME) at 0.1 / 0.05. Rerun with CVMB (22 uF), the
OPA2140 makeup and the OPA1655 input follower (fix05 124b9cf): 0.0155 / 0.0147 / 0.0145 dB, PASS at all 81 settings.

**Under (B)** (`level_pots_ac.py`, 2026-12-15): engine against ngspice, worst band 0.0167 dB (LAUT), 0.0159 (LAUT, HELL), 0.0162
(SUMME), limit 0.15, PASS at all 81 settings (rerun with SUMME's module on LAUT and the 2.2M mute; against the two-part refit,
9e83783: 0.015 dB or less at LAUT 0.05-5, 0.022 at 7.5, 0.046 at 10 (the 125 Hz band: RVSR added 1.3k to the trim's source, its corner
at LAUT 10 moved by about 1 %; RVSR is gone since laut0), 0.022 with Master moving; the figures below are 9e83783's run, the corners within 0.06 dB). Against (A)'s engine (BASE = 69be41a's clip_ctl), worst band: 0.053-0.081 dB at LAUT
0.05-5 (the +0.05 dB is (A)'s scaled trim, not the refit: at its r_min, 75 ohm, (A)'s trim dropped 65 ohm against its 10k gate leak,
-0.056 dB, where (B)'s r ends at 2 ohm; moving the model's source resistance 0-20k moves it 0.01 dB, and it is flat across the bands),
0.216 / 0.395 dB at LAUT 7.5 / 10 (the trim's new law: at LAUT 10 and ANTRIEB 0, r is 1M || (1M || 1.74M) = 388k, where (A)'s was 1M),
0.216 dB with Master moving (LAUT at its context's 7.5). LAUT 0: -147 dB at the speaker (crunch; (A) -107 there, the mute's 1M
against 10k). The trim's corner (ngspice .ac, Q2's gate over the level wiper): -3 dB at 7.94 Hz at LAUT 0.2 and 5 (-1.83 dB at 10 Hz,
-0.54 at 20, -0.14 at 40, -0.02 at 100), 141 Hz at LAUT 7.5 and 10 (the trim's bass cut; (A): 126 Hz). There is no DC block on LAUT any
more, so (A)'s CVMB share (-0.35 dB at 10 Hz) is gone. `tone_pots_ac.py` (225 settings): 0.017 dB worst against ngspice, PASS.
`compare.py` (220 Hz, 0.1 V; the defaults, Drive 8 / 10, Clip 10, Volume 0.1 / 0.2 / 5 / 6.5 / 7.5 / 8 / 10 against Masters 10-3,
Volume 7.5 / Drive 5): the speaker within -63.1 to -70.1 dB of ngspice, level +0.00 dB, the drain-follower's DC the same to 0.01 V.

**(A) only: the low corners.** CVMB (22 uF into LAUT's 10k mute module, with the trim behind it) sits below the trim's own corner (ngspice .ac
from BUFT's output to Q2's gate, `level_pots_ac.py`): -3 dB at 8.9 Hz with it, 7.9 Hz without (LAUT 0.2 and 5; at LAUT 10, where the
trim is at its 1M, 126 Hz either way); CVMB's own share is -0.35 dB at 10 Hz, -0.12 at 20 Hz, -0.03 at 40 Hz (-0.08 / -0.06 / -0.05 at
LAUT 10). SUMME's corner is C5 (1 uF) into its 100k mute module, 1.6 Hz, as RL1's was.

**(A) only, moot under (B) (no BUFT): BUFT's stability with the mute module on its output** (the script, buft_stability.py, is
removed with BUFT; 69be41a has it) (ngspice with TI's own OPAx197 PSpice
macro-model, SBOMA34D "Final 1.3", which models the open-loop gain and output impedance with their load effects; the model is TI's
and not in this repository: the script takes its path). The OPA2197's data sheet (SBOS737C) shows a unity follower stable into up to
1 nF directly and recommends 10-20 ohm of isolation beyond that. The model reproduces it: a follower into a capacitor to ground (10k
load, 1 mV step) overshoots 3.1 / 17.6 / 26.3 / 116 % at 0.1 / 1 / 2 nF / 150 nF, and 2.8 / 11.8 / 14.0 / 1.1 % with 25 ohm in series.
But C2A (150 nF) is not a capacitor to ground: with the mute wiper on its land, BUFT drives CVMB (22 uF) -> 2 ohm -> C2A || (C2B 2.05 uF
+ RBT) -> Q2's gate, and the gate's only path to ground is RG2 (10k) and the J201's own capacitance. At the loop's crossover BUFT
sees about 10k with the strays. Modelled with the strays at BUFT's output, the mute wiper and Q2's gate (100 pF each: panel wiring
to the shaft, the J201's Ciss with Miller, generous), the mute wiper on the land (0.2) and off it (0.15, 0.05), RBT at the trim's ends
(75 ohm, 100k), 0 / 25 / 85 C: the loop gain (broken at IN-) crosses at 4.6-6.5 MHz with a phase margin of 65.1 to 76.7 degrees and a
gain margin of at least 17.0 dB; a 1 mV step overshoots at most 2.5 %, without ringing (no crossing over 1 % after the first peak);
the closed loop has no peak (+0.00 dB). With 470 pF at each node (a stress case): phase margin at least 50.7 degrees, overshoot at most
20.0 %, one crossing over 1 % (no ringing beyond it), peak +1.80 dB. The model's open loop barely moves over 0-85 C (the same margins to 0.1 degree). So no isolation resistor:
LAUT's law and the speaker pulse are unchanged. BUFR, the other half, drives RMT / RMB (1k) and, through RPA, about 14 nF (CRB in
series with CRA) behind at least 100 ohm: phase margin at least 70.0 degrees, gain margin 15.7 dB, its own closed loop flat (no peak;
+0.60 dB with 470 pF strays), RPA 75 ohm-100k, 0-85 C.

**Knob 0 is silent** (`uh20_cli` on the guitar DI, REC peak after the first second, before -> now): hot LAUT 0 -74.7 -> -139.6 dBFS,
hot SUMME 0 -90.2 -> -175.0, Volume 0 / Master 10 -73.9 -> -138.8, Volume 10 / Master 0 -85.9 -> -170.8, clean LAUT 0 -79.7 -> -144.6,
clean SUMME 0 -90.8 -> -175.8, hot LAUT 0 with HELL -72.3 -> -137.2, Volume 0 with HELL / Master 10 -70.8 -> -135.7. Playing levels
unchanged (hot -2.6 dBFS / -13.2, clean -4.1 / -18.1, both).

**DC on the tracks** (`hardware/verify/level_pots_dc.py`: ngspice .op on rhythm.py's netlist with each op-amp's offset and bias
current at its data sheet's maxima, each source solved alone and summed in its worst sign, at 0 / 25 / 85 C; and a .tran of the knob
moving at 85 C with the modules' legs as resistors on a ramp, the speaker's DC pulse against the same move without the errors). A
wiper that carries DC turns the knob's move into a step at the speaker; the limit is 3 mV on any wiper and under about 10 mV at the
speaker for a control move with Master full. The data sheets' maxima: OPA2197 (TI SBOS737C) VOS 100 uV, 4.5 uV/C, IB 5 nA over
-40..125 C; OPA2140 (SBOS498F) VOS 220 uV and IB 3 nA over -40..125 C; OPA2134 (SBOS058B) VOS 3.5 mV, IB 5 nA over -40..85 C (its
drift has no maximum: 10 uV/C is assumed, five times its typical).

Three changes came out of it (2026-12-14; the first two were (A)'s and went with BUFT under (B)):
- BUFT and BUFR (the bass trim's follower and its replica's) are one OPA2197ID on +/-15 V, not an OPA2134: BUFT's output drives LAUT's
  mute module, and an OPA2134's 3.5 mV put up to 4.1 mV on that wiper at 85 C.
- CVMB, a 22 uF film DC block (KEMET R60DR5220AA30J, PET, 63 V, 27.5 mm pitch, 13 x 22 x 32 mm; KEMET F3103_R60 Table 1B), from BUFT's
  output to the mute module's CW lug. Even 0.5 mV of offset on that track stepped into the trim's coupling as the wiper crossed the
  land: 72 mV at the speaker for a 5 ms flick from 0 to 0.2, 25 mV in 20 ms. With CVMB no track carries BUFT's offset. Rejected: a
  gate leak returned through the mute wiper instead of C2A / C2B (8.0 / 4.0 mV at the J201's 6.4 nA gate current at 85 C, 12.4 / 6.2 at
  10 nA, against CVMB's 1.1 / 0.3). Its leakage: IR at least 1,250 MOhm.uF at 25 C (57 MOhm); the data sheet gives no figure at 85 C, so
  it is bounded by the series' own end-of-life criterion, IR under 0.005 of its initial value (0.28 MOhm, a 200x fall): the 0.5 mV it
  holds then drives 1.8 nA through the 10k module, 18 uV on the wiper, under 1 % of the 3 mV.
- Clip's makeup is an OPA2140AID, not an OPA2134: its follower's (BMKF's) bias current runs through SUMME's 100k mute module, and the
  OPA2140's 3 nA maximum at 85 C (against 5 nA) cuts the SUMME pulse by 40 %; it is also quieter (5.1 against 8 nV/rtHz).
  Considered and not taken: S50, the mute module at 50k with C5 at 2.2 uF, which halves the pulse again (about 4.0 mV at Clip 10, 5 ms)
  but moves SUMME's law by up to 1.6 dB at the top (0.5 dB at 4, 1.0 at 6: the level module is fitted into the makeup's 100k), so it
  would need its own retaper and a second level-module part; the limit already passes at the worst case without it.

At 85 C (0 C is within 0.01 mV of it), mV: the wipers LAUT level 0.13, LAUT mute 0 (behind CVMB), SUMME level 0 (behind C5), SUMME
mute 0.30 (BMKF's bias current in 100k); 25 C at most 0.001. The coupling caps hold at most 0.50 (CVMB), 0.30 (C5), 0.52 (C5B), 0
(C2A, C2B, C4). Without the errors every wiper and the speaker read 0, so the land itself steps nothing. The moves (speaker pulse, mV,
85 C, before -> now; every figure from `level_pots_dc.py --tran`: "now" as built; "before" for LAUT the same tool on the tree just
before CVMB (BUFT already an OPA2197), for SUMME this tree with `--opamp BMKF=OPA2134`):

| move | Clip 0 | Clip 10 (makeup +30 dB) |
|---|---|---|
| LAUT 0 -> 0.2 in 5 ms | 71.8 -> 1.09 | |
| LAUT 0 -> 0.2 in 20 ms | 24.8 -> 0.33 | |
| LAUT 0.2 -> 10 in 300 ms | 0.52 -> 0.51 | |
| SUMME 0 -> 0.2 in 5 ms | 2.09 -> 1.26 | 13.28 -> 7.97 |
| SUMME 0 -> 0.2 in 20 ms | 1.54 -> 0.93 | 9.80 -> 5.88 |
| SUMME 0.2 -> 10 in 300 ms | 0 -> 0 | 0 -> 0 |

**Under (B)** (2026-12-15, the same tool, `level_pots_dc.py --tran --no-leaks` for the table's basis): nothing on LAUT's network is
active any more, so no op-amp's offset or bias current reaches its tracks. The drain follower's 12.9 V is blocked upstream by the
stack's CT, CB and CM; Q2's gate side by C2A / C2B (the gate current returns through RG2, 100k, not through the modules). On that basis
every LAUT wiper reads 0 at 0 / 25 / 85 C (A: LAUT level 0.13 mV from BUFT's bias current) and the LAUT moves step 0 at the speaker
(A: 1.09 / 0.33 / 0.51 mV). SUMME is untouched: its mute wiper 0.30 mV, its moves as in the table.

What is left on LAUT is the capacitors' own leakage, which the tool now models (default on; `--no-leaks` leaves it out): each film
capacitor as a current source of its DC over its insulation resistance. CT, CB and CM carry the drain follower's 12.9 V, and their
leakage returns through the stack's tracks and LAUT's level module, in (A) and (B) alike (and in every tree before). The parts' data:
KEMET R82 (F3101_R82, 2026-10-29) IR at least 15,000 MOhm for C <= 0.33 uF and 5,000 MOhm.uF for 0.33-1 uF at 25 C, the series'
end-of-life criterion IR under 0.005 of that; TDK FG C0G (CT) 10,000 MOhm minimum (from the series' sibling data sheets: the exact
part's sheet to be confirmed). No data sheet gives IR at 85 C, so 85 C is bounded by the end-of-life criterion (as for CVMB above):
CT 516 nA, CB 516 nA, CM 242 nA. At that bound, (B) / (A) side by side (mV):

| at 85 C, the leak bound | (B) | (A), the same tool |
|---|---|---|
| LAUT level wiper, LAUT 0.2 / 5 / 10 | 0.087 / 0.78 / 5.51 | 0.091 / 0.82 / 5.62 |
| LAUT mute wiper, LAUT 10 | 5.51 | 0 (behind CVMB) |
| speaker, LAUT 0 -> 0.2 in 5 ms | 17.5 | 15.9 |
| speaker, LAUT 0 -> 0.2 in 20 ms | 5.24 | 4.80 |
| speaker, LAUT 0.2 -> 10 in 300 ms | 30.5 | 30.1 |

At 25 C, the data sheets' minima, the leaks are 200 times smaller (LAUT level wiper 0.027 mV at 10; the pulses scale with the leak:
about 0.09 mV for the 5 ms flick). So the leak pulse is the stack's, the same in (A) and (B) within 10 %, and it was not in (A)'s 1.09 mV.
It would go with a DC block between the drain follower and the stack (CT / CB / CM then hold no DC); not part of this change.

**Noise** (`hardware/verify/level_pots_noise.py --makeup PART`, ngspice .noise at the speaker, tone_pots_noise.py's model:
resistors' thermal noise and the op-amps' input noise, now with Clip's makeup stage's (at Clip 0: the follower's en, the 1/2 divider's
5k and the gain stage's en, referred to its input: 25.7 nV/rtHz with the OPA2134, 21.7 with the OPA2140); A-weighted dBV, G_total
and SNR(A) in dB; before (the AD5292s, J113s, OPA2134 followers and makeup) -> now (the modules, CVMB, OPA2197 followers, OPA2140
makeup):

| setting | hiss | G_total | SNR(A) |
|---|---|---|---|
| clean, Volume 0 | -59.08 -> -59.70 | (mute) | |
| clean, Volume 5 / 8 / 10 | -56.65 / -54.14 / -51.56 -> -57.87 / -54.76 / -51.90 | within 0.02 | 92.05 / 99.40 / 101.70 (+1.21 / +0.61 / +0.32) |
| clean, Master 0 | -80.36 -> -81.17 | (mute) | |
| clean, Master 5 / 8 / 10 | -66.48 / -56.02 / -50.89 -> -67.69 / -57.24 / -52.10 | within 0.01 | 91.85 / 92.06 / 92.07 (+1.21 each) |
| crunch, Volume 0 | -60.11 -> -60.74 | (mute) | |
| crunch, Volume 5 / 7.5 / 8 / 10 | -57.69 / -55.79 / -55.18 / -52.61 -> -58.90 / -56.51 / -55.80 / -52.94 | within 0.02 | 92.05 / 98.40 / 99.39 / 101.70 (+1.21 / +0.71 / +0.60 / +0.33) |
| crunch, Master 0 | -80.36 -> -81.17 | (mute) | |
| lead, Volume 0 | -54.71 -> -55.34 | (mute) | |
| lead, Volume 5 / 8 / 10 | -48.11 / -44.17 / -42.80 -> -48.55 / -44.24 / -42.83 | within 0.01 | 101.37 / 102.52 / 102.64 (+0.43 / +0.05 / +0.01) |
| lead, Master 0 | -80.36 -> -81.17 | (mute) | |

The hiss is at or below before at every setting (the 10k mute resistors, the J113s' channels and the OPA2134's 8 nV are gone). At
a knob's 0 what is left is the stages after the mute; at Master 0 that is the makeup (-80.36 with an OPA2134 makeup on this tree,
-81.17 with the OPA2140) and the power amp. The OPA2140 makeup's share elsewhere is at most 0.04 dB of SNR at Clip 0.

**Under (B)** (2026-12-15, the same tool, Clip 0, OPA2140 makeup), SNR(A) dB, before / (A) / (B):

| setting | before | (A) | (B) |
|---|---|---|---|
| clean, Volume 5 / 8 / 10 | 90.84 / 98.79 / 101.38 | 92.05 / 99.40 / 101.70 | 92.39 / 99.50 / 101.77 |
| clean, Master 5 / 8 / 10 | 90.64 / 90.85 / 90.86 | 91.85 / 92.06 / 92.07 | 92.18 / 92.40 / 92.41 |
| crunch, Volume 5 / 7.5 / 8 / 10 | 90.84 / 97.69 / 98.79 / 101.37 | 92.05 / 98.40 / 99.39 / 101.70 | 92.38 / 98.52 / 99.49 / 101.77 |
| lead, Volume 5 / 8 / 10 | 100.94 / 102.47 / 102.63 | 101.37 / 102.52 / 102.64 | 101.49 / 102.56 / 102.67 |

(B) is 0.03 to 0.34 dB over (A) everywhere and gives none of (A)'s gain back. Hiss at a knob's 0: clean Volume 0 -59.71 (A -59.70),
crunch -60.75, lead -55.35, Master 0 -81.17 (unchanged). Where (A)'s +1.21 dB came from (clean Volume 5, by rerunning (A) with BUFT /
BUFR's noise set to the OPA2134's 8 nV/rtHz and to zero): about +0.26 from the buffer's part change (OPA2134 to OPA2197), +0.95 from
the rest (the AD5292s, J113s and 10k mute resistors gone); the OPA2197 still cost (A) 0.29 dB, which (B) recovers with the buffer.
Against v0.4.1 (the same tool on a v0.4.1 tree): the hiss at the speaker is lower at every Volume setting (3.8 to 26 dB) and at Master
8 / 10 (3.7 dB), higher at Master 5 (0.6 dB) and Master 0 (3.6 dB, where v0.4.1 had no mute: G_total -20 dB); SNR is 1.4-1.5 dB under
v0.4.1's at clean Volume 5 and Master 5-10, but its knob laws differ (G_total 39.5 against 34.2 dB at clean Volume 5), and the gap is
already 3.0 dB at "before" (fix05): it predates the conversion and is the same in (A).

At Clip 10 (`--clip 10`; the makeup at +16.05 dB in the small-signal operating point, its noise at its input 21.9 nV/rtHz with the
OPA2140, 25.9 with the OPA2134), before -> now:

| setting, Clip 10 | hiss | G_total | SNR(A) |
|---|---|---|---|
| clean, Volume 0 | -49.30 -> -49.40 | (mute) | |
| clean, Volume 5 / 8 / 10 | -49.01 / -48.63 / -48.08 -> -49.22 / -48.80 / -48.19 | within 0.01 | 83.96 / 93.99 / 98.53 (+0.22 / +0.17 / +0.10) |
| clean, Master 0 | -66.43 -> -67.84 | (mute) | |
| clean, Master 5 / 8 / 10 | -58.13 / -48.39 / -43.32 -> -58.63 / -48.60 / -43.51 | within 0.01 | 83.33 / 83.97 / 84.03 (+0.50 / +0.21 / +0.19) |
| crunch, Volume 0 | -50.30 -> -50.42 | (mute) | |
| crunch, Volume 5 / 7.5 / 8 / 10 | -50.02 / -49.74 / -49.64 / -49.10 -> -50.24 / -49.93 / -49.82 / -49.21 | within 0.01 | 83.93 / 92.37 / 93.96 / 98.51 (+0.22 / +0.19 / +0.17 / +0.11) |
| crunch, Master 0 | -66.43 -> -67.84 | (mute) | |
| lead, Volume 0 | -44.99 -> -45.07 | (mute) | |
| lead, Volume 5 / 8 / 10 | -43.76 / -42.13 / -41.34 -> -43.90 / -42.14 / -41.33 | within 0.01 | 97.27 / 101.05 / 101.79 (+0.14 / +0.02 / -0.01) |
| lead, Master 0 | -66.43 -> -67.84 | (mute) | |

At Clip 10 Clip's own drive and return stages set the hiss (8-9 dB over Clip 0 at the same knob), so the level knobs' change is
smaller there. With an OPA2134 makeup on this tree the Clip 10 SNR is 0.01-0.03 dB lower and Master 0 hisses at -66.43 (the OPA2140
-67.84).

**The suite** (tier full, `--only quarters,cliffs,tone,knob_jumps,clicks,silence_moves,end_steps`, the spec limited to Volume and
Master; tests/sanity/uh20.json as of fix05 c13e7dc otherwise; jobs 3; on this tree with fix05's OPA1655 input; one run, every one of
its 2354 renders' applied settings asserted against the request; from a scratch copy of the suite whose only change is an
empty-frame guard in quarters: a render with no frame inside perceptual.rnonlin's gate, which knob 0 now is, gives PDL NaN, reported
as unknown and never compared). Its summary line: "Unterholz UH-20: 1 failed of 59 checks, tier full, 2839 s"; 44 PASS, 14 WARN
(all the "[not covered]" below), 1 FAIL.
- clicks: PASS, 220 knob moves, worst step 1.0x (limit 3.0).
- cliffs: 14 rows PASS (volume and master in seven contexts), at most 3.9 LU, 12.7 dB THD and 2.1 dB shape per unit.
- quarters: 13 PASS, 14 WARN "[not covered] PDL unknown" in 0-2.5 (both DIs, every context; those quarters rest on shape, THD,
  attack / decay and onset; "The first quarter by hand" above is their stand-in), and 1 FAIL: volume (clean, master 3) "onset not
  monotone" (-3.1 / -4.3 / -6.0 dB in 2.5-5 / 5-7.5 / 7.5-10 against its 0-10 move). That is the onset artefact patch_onset_silence
  removes: the 0-10 move is read against a knob-0 render that is now silent, so the onset there is numerical residue (the quarters
  from 2.5 up are the same as the base's). The final verdict on it waits for the new suite.
- tone: no rows for these two knobs.
- knob_jumps: PASS, volume, master, bright and shift 84 jumps each on six stimuli, click-free.
- silence_moves: PASS, loudest -169 dBFS (volume), -171 (master), -178 (bright), -161 (shift), limit -60.
- end_steps: PASS, largest first step 0.02 dB (0.18 / 0.19 at 0.01); the 0 ends skipped as muted (-103 dB re the base).
- walks through 0..0.3 (the rise table above): 56 / 56 PASS; through 0..0.5 ("The first quarter by hand"): 196 / 196 PASS.

**Unit tests.** All pass but the eight goldens, which move by the AD5292 wipers' floor (-50.9 to -57.0 dB against fix05's); they are
rewritten from this engine on fix05 c13e7dc (`uh20_tests --update`), and then all 86 pass. (B), 2026-12-15: 78 pass, the same eight
goldens fail at -33.9 to -42.9 dB (the trim's new law moves the crunch and drive renders most); they are regenerated once, after
the merges.

**Removed:** the six AD5292s (RV1, RV2, RM1, RM2), the four J113s (JMV1 / 2, JMM1 / 2), the two 10k mute resistors (RVMS, RMMS), RL1
(the mute module is the makeup stage's bias), and the mutes' gate drive (an MCP4822, an OPA2134, 2 x 49.9k, 2 x 10.2k). The
decoupling row is now computed per IC from the data sheets' supply pins (bom_parts.py SUPPLY_PINS, with the op-amp packages from the
list of halves, OPAMP_HALVES, and the other ICs, SUPPLIED_ICS): 88 with the input follower's single (an OPA1655DR, 2 pins), where
the row said 154 (152 before the input follower; it counted about 32 digital pots where 17 remained, 4 pins on the PGA2311,
which has 3, two caps on single-supply OPA2197s, which TI's data sheet says need one, and five OPA2197 halves the tone conversions had
removed; it missed three OPA2134 halves, SHB / SHP / SHQ). The Op-amps rows follow the same list: 17 OPA2197 (was 18) and 9 OPA2134
(was 8; BUFT / BUFR moved to an OPA2197), and Clip's makeup package is an OPA2140 (was an OPA2134). Added: CVMB (22 uF film). `hardware/verify/mute_noise.py` and `mute_offstate.py` went with the parts they measured. Not in
this change: the crunch's bass trim (RBT / RPA, two MCP41HV51s set from LAUT's position) is still digital; "Made-to-order trims" has
its P11S module, which would be LAUT's third. (2026-12-15, (B): removed as well: BUFT / BUFR (one OPA2197), CVMB, RRP, CRA, CRB, RMT,
RMB, RPA and both MCP41HV51s; the trim is two P11S modules (LAUT's third, and ANTRIEB's with 249 ohm and 1.74M), RG2 is 100k again.
BOM: resistors 101 -> 97, capacitors 45 -> 42, OPA2197 17 -> 16 packages, decoupling 88 -> 80.)

## The LM3886 outside the global loop (L, 2026-12-16)

**Pre-existing fault.** Until now the LM3886 was the global loop's difference amplifier, at a noise gain of 1 + 27.6k / 5.6k = 5.93.
SNAS091C (Layout section) states the part is stable at a closed-loop gain of 10 or more. With a real-phase model of the part, the
margins were:

- At 8 MHz, its total return ratio crossed at 0.73-0.97 MHz.
- At that crossover the chip's own gain was 6.1-10.
- Phase margin was 43-65 deg at 8 MHz and 33-57 deg with the whole response slowed to the 2 MHz minimum.
- Loads: the speaker, 6.8 ohm, 2 / 4 / 8 ohm, 8 ohm with 1 / 10 / 100 nF, and open.
- Ro 0.2-3 ohm.

The real-phase model is SNAS091C Fig. 49, read off the page: GBW 6.81 MHz, a second pole at 2.73 MHz, and 43.5 ns of delay.

**The form.** The global loop now closes at op-amp level.

- **The loop's amplifier.** The difference amplifier on the pair's buffered drains is an OPA2197 half on +18 / -15 V.
  - RDP / RDM 5.6k, RDG / RDF 7.87k.
  - Its output, the tap (`lpo`), sits at s = 0.2851 of the old speaker voltage.
- **The feedback network, refitted to the tap's level.**
  - RNF 28.0k.
  - TIEF 20.5k || 33 nF.
  - RFB 5.23k.
  - CFB 1.33 uF (1.0 + 0.33).
  - CFBT 1.568 uF (1.5 uF + 68 nF). KEMET R82 comes in E6 values only (F3101_R82 Table 1), so 1.2 uF and 82 nF are not made.
  - RPRS 49.9 ohm.
  - CPR and the 10k Presence module are as built.
- **After the tap** (now RLF 2.74k, RLG 1.24k, RLP 2.7k, RNC 634 ohm, CNC 8.2 nF 1 %: "The LM3886's offset" below; the values and margins
  in this list are R1's, the circuit before it. R1, the ruling 2026-12-16: the chip's signal gain low through the band, only its noise gain raised above it).
  - RKA 1.00k / RKB 34.8k: 0.972 of the tap (ratio x gain within 0.002 dB of the 4.02k / 1.27k at 13 it replaces).
  - A unity Sallen-Key high-pass on the OPA2197's other half: 0.33 uF film each, RK1 16.5k, RK2 34.0k. With the divider's 972 ohm
    it sits at 20.1 Hz, Q 0.707.
  - RLP 4.7k in series with the LM3886's + input (the sheet's RB, application note 5). The small-signal rails outlive the LM3886's at
    power-off. The soft switch's re-run on this stage (power_thump.py, 1 V at 196 Hz, Volume / Master / Drive 10, mains off,
    grafted onto combo-ss 59dd1ba's supply and P1): once a main rail is under 1.5 V, |ko| <= 2.97 V and |kb| <= 2.90 V. Every path
    from ko to the output (into the pin, or through RNC / CNC, lfm and RLF) passes RLP, so with the switch failed closed the bound is
    2.97 V / 4.7k x 8 ohm = 5.06 mV against the 8.67 mV bar (RLP 2.74k or more would do); the failed-closed run itself peaks 6.45 mV
    after +200 ms (combo-ss 7.23). (At 2.2k it was 7.1 mV; 1k gave 15.6 mV.) Healthy switch: on the terminal-envelope criterion the
    fade shows a 314 mV rise at +102.9 ms (combo-ss none): the output falls faster and P1 trips 19 ms later, so the switch opens while
    the cone still moves and the terminal reads its EMF; on the cone (velocity +1.6 %, acceleration bump -27.2 dB under the note,
    combo-ss -23.7) it is not worse. Which measure applies is with the lead.
  - The LM3886 at 1 + RLF 4.42k / RLG 2.00k = 3.21 through the band. RLG is returned through CLG, 100 uF bipolar: DC gain 1, 0.80 Hz.
  - **Input lead-lag** (TI SNOA486B, AN-1604 "Decompensated Operational Amplifiers", March 2007, rev. May 2013, sections 3 and 5;
    SBOA528, April 2022, circuit 1): RNC 820 ohm + CNC 5.6 nF C0G in series between the LM3886's inputs. CNC blocks DC, so the
    signal gain and the DC path are RLF / RLG's alone; above the band the noise gain is 1 / beta = (1 + RLF / RLG || (RNC + RLP))
    (RNC + RLP) / RNC = 27.0, with the 1 / beta zero at 1 / (2 pi CNC (RNC + RLP + RLF || RLG)) = 4.1 kHz and its pole at
    1 / (2 pi RNC CNC) = 34.7 kHz. 1 / beta at 1 / 4 / 10 / 20 / 50 / 100 kHz: 3.30 / 4.45 / 8.1 / 13.8 / 22.3 / 25.6. AN-1604's rule 2
    (the 1 / beta pole a decade under the crossover) is not met at the 2 MHz minimum chip; the hiss forbids meeting it, and the
    stacked stability below is the criterion instead. TI's Overture note (AN-1192, SNAA021B, Sept 2002, rev. April 2013) runs each
    IC at a gain of 11 with RB 3.32k and has no lead-lag treatment.
- **Overall.** -1.33 dB from the old speaker voltage. The playing level is -1.26 to -1.32 dB on the six cells x four DIs, through
  the cabinet as the merge gate takes it (`voiceR.py`, against 9264bca with the limiter fix): voice R 0.99816 or more, crest within
  0.51 dB (L at 13: R 0.99813, crest 0.27). R1 against L at 13 directly: R 0.99998, crest within 0.03 dB. Without the cabinet the
  crest rises up to +1.85 dB at Drive 10 / Master 9.5, the same in L at 13 and R1: an (L) difference, not R1's (below, "The crest
  at the top of Master").

**What is unchanged.** Nothing new sits on the reservoirs; one OPA2197 package is added.

**The loop against today** (ngspice .ac, defaults, 62 Hz-10 kHz):
- The tap's response against today's speaker, level removed, is within -0.041 / -0.001 dB at defaults (0.041 range; the
  limit 0.05).
- Every Presence quarter's range is within 0.109 dB with TIEF out and 0.116 dB with it in (the limit is 0.2 dB); the worst is
  Presence 10.
- At the speaker the Sallen-Key's 20 Hz corner adds its own -0.04 dB at 62 Hz: defaults 0.084 dB, worst 0.158 (TIEF in, Presence 10).
- The network's tolerance (resistors 1 %, capacitors 5 %, 1000 draws): +0.407 dB worst against the old network over 62 Hz-10 kHz,
  every Presence and TIEF setting (nominal +0.031).
- The laws to 20 kHz (`ac_rep20.py`, the speaker against today, level removed): R1 -0.111 / +0.118 dB in band, +0.148..+0.207 at
  16 kHz, +0.211..+0.271 at 20 kHz (L at 13: -0.110 / +0.053 in band, about +0.05 at 20 kHz). The rise above the band is the
  lead-lag's 1 / beta lag lifting the closed loop near the chip's crossover.

**Stability** (the same models; the OPA2197 from SBOS737C Fig. 10; the LM3886's Ro is not on its sheet, so it is swept 0.2-3 ohm).
- The global loop's phase margin is 147 deg and its gain margin 45.6 dB.
- The OPA2197 in the loop crosses at 4 MHz with a 78 deg margin.
- The LM3886 (R1), its total return ratio at its output, with the 10 m cable rows (6 uH, 0.13 ohm, 500 pF) beside the loads, Ro
  0.2 / 1 / 3 ohm, 10 pF between the inputs. Excess phase: SNAS091C Fig. 49 read three ways (one pole at 2.73 MHz + 43.5 ns; Hanwell's
  two poles at 3.3 MHz + one at 21 MHz; Hanwell's with every pole x 2/3, the pessimistic reading); the dominant pole gm-scaled to 8
  and 2 MHz:

  | worst phase margin (deg) | 8 MHz | 2 MHz |
  |---|---|---|
  | one pole + delay | 51.3 | 52.6 |
  | Hanwell's | 51.2 | 52.5 |
  | Hanwell's x 2/3 | 47.8 | 51.4 |

  One crossing everywhere; crossover 178 kHz (8 MHz) and 58-61 kHz (2 MHz); the chip's gain at crossover 44.7 and 32.9-34.2 (the
  noise gain there, over SNAS091C's 10); gain margin 27.6 dB or more. The lead-lag's cost is beta's phase at the crossover: -10.2 deg
  at 178 kHz, -27.0 deg at 58 kHz.
- **Stacked** (`stack.py`: every tolerance at once, Hanwell's fit and its x 2/3 reading, 8 and 2 MHz, every load, cable and Ro): CNC
  +-5 %, RNC / RLP / RLF / RLG 1 % at the worst signs, the input capacitance 5 and 20 pF (16 corner stacks), and 40 Monte Carlo draws
  (input capacitance uniform 5-20 pF). Worst 46.8 deg (Cin 20 pF, CNC -5 %, RNC / RLP -1 %, RLF / RLG -1 %; x 2/3, 8 MHz, Ro 3 ohm,
  8 ohm || 100 nF), no multiple crossing, the chip's gain at crossover 24 or more. So CNC stays a 5 % C0G. Square-wave stability
  into each load goes on the first-build list.
- **Recovery from clipping** (`clip_recov.py`, ngspice, Master 10, 220 Hz, a 0.1 s burst x10 and x30 over the steady tone, the
  first 8 cycles after it against the steady tone's): at Volume 5 and 10 the power section's own ceiling (the pair, about 21 V)
  stops the burst before the chip's rails, and R1 matches L at 13 within 0.1-0.2 dB in every cycle, above 20 kHz after the burst
  -65 to -75 dB in both. With the chip's rails lowered so that the chip itself clips:
  - 14 V (the steady tone clips too): the cycles match within 0.3 dB; above 20 kHz R1 -33 dB, L at 13 -40.6.
  - 20 V (the knee at 19 V: the steady tone's 18.1 V inside, the burst's 19.1 V past): the cycles match within 0.1 dB. While the
    burst clips, both read -23.5 dB above 20 kHz, and both are back to -83 dB 0.5 ms after it. About 40 ms later the release swell
    (the same in both) touches the knee for a few cycles. At each of those light clip edges R1 leaves a single 20 kHz-band
    transient at -45 dB against the steady peak (L at 13: -56), gone within 20 us (-61 dB; -113 by 160 us, L at 13 -120). It does
    not ring on. ngspice's step there is 2.6 us, so the edge's shape is only coarsely resolved; the bench check of clipping into
    each load (the first-build list) covers it.

**Output impedance.**
- The pin: Ro over the LM3886's own loop gain, 0.1 / 1.6 / 16 mOhm at 62 Hz / 1 kHz / 10 kHz (Ro 1 ohm; today's is 0.016 / 0.44 / 4.7).
- At the speaker terminal the output coil dominates: 0.37 / 6.0 / 60 mOhm (today 0.29 / 4.8 / 49).
- Master does not change it.
- The chip's GBW from 8 to 2 MHz (`bwspread.py`, Hanwell's fit and its x 2/3 reading, Ro 0.2-3 ohm, every load) moves the
  response into the speaker by up to +0.28 dB at 10 kHz (Ro 3 ohm, 8 ohm), about 0.2 dB into the speaker; +0.48..+0.68 dB at
  16 kHz and +0.69..+0.98 at 20 kHz; the 2 MHz chip always the louder. That is past the 1 % / 5 % spread of +-0.09 dB in shape
  (+-0.2 dB in level); L at 13 moved 0.023 dB. The ruling (b): re-screen the network for it (below).
- Sag still senses the speaker's current and acts at the pair, so its law is unchanged.

**The LM3886's offset** (2026-12-24, R155). SNAS091C's maxima: VOS 10 mV; IB 1 uA and IOS 0.2 uA, so its inputs take 1.1 and 0.9 uA at worst. The - input's current through
RLF raises the output, the + input's through RLP 2.7k lowers it 2.43 mV; CLG blocks the DC, so the gain is 1; the Sallen-Key's OPA2197 adds 0.42 mV (0.25 mV, and 5 nA in RK2 34k).

| | RLF / RLG | RNC, CNC | worst DC at the speaker | silent power-off (bar 8.67 mV) | power-on |
|---|---|---|---|---|---|
| before | 4.42k / 2.00k | 750, 7.5 nF | 10 + 4.86 - 2.43 + 0.42 = 12.9 mV | 9.43 mV, over | 6.53 mV |
| now | 2.74k / 1.24k | 634, 8.2 nF | 10 + 3.01 - 2.43 + 0.42 = 11.0 mV | 8.08 mV, either sign | 5.5 mV |

(The figure here was 19.4 mV until 2026-12-23: it added two currents that oppose each other.) Nothing nulls the offset, and during a mute the chip stays live, so the switch opens onto it: that
step is the largest part of the click. The rows are the whole amp, cold, every tolerance of the mute and the supply stacked, at the corners lm-os+ and lm-os-. What is left is the chip's own VOS. The gain is
the same 3.21. The DC is 100x under the detector's trips (+1.186 / -1.150 V). Phase margins (`lm3886_stability.py`: ngspice, 15 loads, parts at 70 C):

| | before | now |
|---|---|---|
| 8 ohm with 100 nF across it (the worst) | 45.9 deg typical, 45.7 stacked | 45.8, 45.6 |
| 4 / 8 / 16 ohm cabinets, on 10 or 30 m of cable or none | 47.5 typical, 47.3 stacked at the least | 47.7, 47.5 |
| 4 / 8 / 16 ohm resistors | 52.5, 52.3 at the least | 52.6, 52.4 |

(At the pessimistic reading of the chip's excess phase, 8 MHz, 3 ohm and 20 pF; a small step overshoots 28 % at most and has settled after 55 us.)

**Hiss** (ngspice .noise at the speaker, `hiss3.py`; L raised 1.30 dB to today's level, which also raises its chip's share, so L's
figures lean high). The LM3886's en is no longer suppressed by the loop. Its en: 16.9 nV typical (SNAS091C: 2.0 uV IHF-A with
600 ohm, the 600 ohm's own noise removed), 86 nV at the sheet's maximum (10 uV).

| dBV(A) at the speaker | defaults | Master 0 | Master 1 | Master 2 | Master 3 | Volume 0 |
|---|---|---|---|---|---|---|
| v0.4.1, typical | -58.03 | -84.28 | -79.66 | -75.15 | -72.10 | -59.52 |
| v0.4.1, maximum en | -58.03 | -83.38 | -79.33 | -75.03 | -72.04 | -59.52 |
| today, typical | -58.00 | -84.22 | -80.67 | -78.14 | -74.98 | -59.71 |
| today, maximum en | -57.99 | -82.99 | -80.09 | -77.80 | -74.81 | -59.71 |
| L, typical | -57.99 | -83.07 | -80.15 | -77.83 | -74.83 | -59.70 |
| L, maximum en | -57.93 | -75.94 | -75.19 | -74.31 | -72.72 | -59.62 |
| L R1 (as built now), typical | -57.97 | -83.92 | -80.52 | -78.04 | -74.92 | -59.69 |
| L R1, maximum en | -57.95 | -79.97 | -78.27 | -76.63 | -74.17 | -59.67 |

(The rows "L" are the first form, at a chip gain of 13; R1 is matched to today's level the same way, +1.297 dB.)

The budget at Master 0 (each source's A-weighted share at the speaker, L at today's level):
- today: the pair's two J201s -87.5 / -87.8, Presence's resistor -98.7, RFB -101.8, the LM3886's en -103.1 (in the loop);
- L: the J201s -87.5 / -87.8, the LM3886's en -90.9, Presence's resistor -98.7, the Sallen-Key's OPA2197 en -100.2 (then RLG -101.0,
  RLP 2.2k -99.8: 0.05 dB of the total).
At a noise gain of 13 the chip's share cannot be bought back by values after Master. R1 keeps the chip's in-band gain at 3.21 and
raises only its noise gain above the band: its en share at Master 0 is -96.2 (typical) on the same footing, under the two J201s
(-87.5 / -87.7), Presence's resistor (-98.6) and RFB (-102.2).

**As sound** (`audib.py`). The hiss in third octaves, through the reference speaker's response (Eminence Legend V128 sheet: 100.9 dB
average at 2.83 V / 1 m over 80 Hz-5 kHz; its curve read off the sheet at the third-octave centres, +-1 dB; peak 107.5 dB at 2 kHz),
against ISO 389-7:2005's free-field threshold (perceptual.py's table) and NC-15 / NC-20 (octave bands 63 Hz-8 kHz: 47 36 29 22 17 14
12 11 and 51 40 33 26 22 19 17 16 dB, the NC table as reproduced by Engineering ToolBox and Crystal Instruments):

| at 1 m | worst third octave over the threshold | worst octave against NC-15 |
|---|---|---|
| v0.4.1, Master 0 | +6.2 dB (3.15 kHz) | -9.0 dB |
| today, Master 0 | +6.2 dB | -9.0 dB |
| L, Master 0 | +7.2 dB | -8.3 dB |
| L, Master 0, maximum en | +14.0 dB | -2.3 dB |
| L, Master 1 / 2 / 3, maximum en | +14.8 / +15.7 / +17.4 dB | -1.5 / -0.5 / +1.4 dB |
| v0.4.1, Master 3 | +18.3 dB | +2.7 dB |

So the idle hiss is over the threshold of hearing at 1 m in every version, in the 2-4 kHz bands where the speaker peaks. Against
v0.4.1 in the bands over the threshold:
- L typical: Master 0 +1.2 dB (4 kHz); Master 1 -0.5; Master 2 and 3 -2.7; Volume 0 and the defaults within +0.14 (today the same).
- L at maximum en: Master 0 +7.6 dB, Master 1 +4.2, Master 2 +0.8, Master 3 -0.4.
- At maximum en, L stays under NC-15 up to Master 2. At Master 3 it is +1.4 dB over NC-15, which v0.4.1 itself exceeds by 2.7 dB.

**The hiss criterion (the reading of the design rule, 2026-12-16; we may veto).** On typical parts, at every setting and in
every audible band, the hiss is within 0.5 dB of the released v0.4.1: the family's figure for a difference that does not count, read
always against that fixed reference so it cannot creep. L at 13 (+1.2 dB at Master 0) failed it. R1, worst audible third octave
against v0.4.1 (matched level; `audcmp.py`):

| R1 against v0.4.1 | defaults | Master 0 | Master 1 | Master 2 | Master 3 | Volume 0 |
|---|---|---|---|---|---|---|
| typical | +0.16 | +0.18 (4 kHz) | -0.97 | -2.97 | -2.82 | -0.01 |
| maximum en, against v0.4.1's maximum en | +0.17 | +1.47 (4 kHz) | -0.19 | -2.43 | -2.42 | -0.01 |

R1 passes everywhere: worst +0.18 dB at Master 0, +0.16 at the defaults, below v0.4.1 from Master 1 up. Today (3bd90e8) already
carries +0.05 dB at Master 0 (4 kHz) and +0.12 at the defaults (6.35 kHz) over v0.4.1; that trace is below.

**Tolerance spread, the noisy chip.** A chip at the sheet's maximum noise (10 uV IHF-A, 86 nV) is about 4 dB hissier at Master 0 than
a typical one (-79.97 against -83.92 dBV(A)); from Master 1 up it is no hissier than v0.4.1's own noisy-chip figure (-0.19 dB at Master
1, -2.4 dB at Masters 2 and 3; +0.17 at the defaults, where Q2's and Q3's J201s and Volume's module (RV2) set the hiss). At 1 m through
the V128 it stays under NC-15 at every Master: -7.9 / -5.2 / -3.0 / -0.1 dB at Masters 0 / 1 / 2 / 3 in its worst octave (v0.4.1
with the same chip: -8.4 / -4.5 / -0.3 / +2.7). Typical R1: -8.9 / -5.7 / -3.3 / -0.3.

**Headroom** (supply criterion, the engine's real LM3886 against the linear chain on the tap; 108 V, Sag 0 / 10; hot, lead M9.5,
clean M9.5, everything 10):
- No sample is inside the LM3886's 1 V knee. The worst margin is +2.09 V (everything 10, Sag 0); at the CK +-5 % corners it is +1.78 V.
  (R1, the same rows: +2.14 V and +1.82 V; every context within 0.05 V of L at 13; the tap at least 8.2 V inside its limits.)
  These margins already carry (L)'s taller tops: the Sallen-Key's high-pass after the pair's clip tilts the clipped tops and lifts
  the peaks against the rms by up to 2 dB (below, "The crest at the top of Master"). That is the cause of the peaks the chip must
  pass here, and the margins hold with it.
- The tap stays at least 8.2 V inside the OPA2197's limits. The bound, worst tolerance at 132 V, is 11.69 V against 13.45 V
  (opamp_headroom.py --static): +1.76 V, the tightest op-amp margin in the amp, unchanged by R1.
- (R1) The Sallen-Key's output now carries 0.972 of the tap, not 0.240: its bound is the tap's 11.69 V x 0.972 x its own peak |H|
  0.972 (the divider's 972 ohm against RK2) = 11.05 V against 13.45 V, +2.40 V (was about +10.6 V), the second-tightest. Both bounds
  take the -15 V LM337 at its guaranteed minimum (14.30 V: 1.213 V reference, 1 % set resistors, TI SLVS047L) and the OPA2197's
  guaranteed swing at the 2k class, hot (SBOS737C: 500 mV at 2k, 25 C, + 0.1 V), less the 0.25 V knee. The Sallen-Key's real load
  is 16.5k or more in band and about 4.1k above it (RLP + RNC 5.52k into the chip's - input, in parallel with RK1), so the 2k class
  is conservative.
- **Real against ideal, the kept measure.** Both are low-passed at 20 kHz (8th-order Butterworth, zero phase) and taken to 48 kHz.
  The ideal gets its best linear fit, 17 taps (+-167 us). Then the worst 100 ms window of what is left is read against 50 dB, with
  the plain figure printed beside it.
  - Fitted, in band: playing -88.1 dB or lower, pulses -86.9 or lower. PASS in every row. (R1: playing -99.6 dB or lower, pulses
    -98.3 or lower; plain -55.3 to -64.3 and -58.2 to -67.6.)
  - Plain: -44.2 to -52.4 and -46.9 to -56.5. That part is linear and above 20 kHz: the engine's discretised closed-loop pole
    against the bilinear one.

**132 V dissipation** (searched 2026-12-24, R166: "everything at 10" is not the worst setting). At most 140 C at the LM3886's die on the worst sine without end into 8 ohm, at 132 V and 40 C
ambient, the insulator included (150 C rated, thermal shutdown at 165).
- **Each quantity has its own worst setting**, so each was searched for by itself: every knob and switch, Sag, -30 to +12 dBFS, a sine from 82 Hz to 5 kHz or the four reference recordings at 0, +6 and
  +12 dB, on the engine with its own supply and speaker and the chip's largest quiescent current (85 mA): 1,270 sine settings and 418 of the recordings at 8 ohm, 842 at 4 ohm. All with Sag 0. The
  recordings' figures are means over 8 to 20 s of playing.

  | 8 ohm, 132 V | everything at 10, 110 Hz sine | worst sine, no pause | worst playing, +12 dB | worst playing, as recorded |
  |---|---|---|---|---|
  | chip heat | 20.7 W | 53.3 W | 48.2 W | 46.8 W |
  | power into the speaker | 10.5 W | 37.6 W | 30.4 W | 26.9 W |
  | a secondary's current, rms | 1.41 A | 3.00 A | 2.70 A | 2.58 A |

  Most heat, sine: Volume 5, Treble 5, Middle 10, Bass 7.5, Presence 10, Drive 7.5, Clip 0, Master 9, Bright and Shift on, 660 Hz at -12 dBFS. Most power: Volume 7, Treble 10, Middle 10, Bass 5,
  Presence 10, Drive 0, Clip 0, Master 10, Bright and Shift on, 440 Hz at -6 dBFS. Most current when playing: Volume 5, Treble 0, Middle, Bass and Presence 10, Drive 7.5, Clip 0, Master 10, Shift on.
- **On the netlist** (`power_thump.py`, the whole amp with its supply, 8 ohm speaker; m050@d8da6acb9, clean, overrides=none), those two sines, the engine's figures in brackets:

  | setting, mains | chip | speaker | a secondary |
  |---|---|---|---|
  | most heat, 132 V | 53.1 W (53.3) | 33.9 W (34.5) | 2.93 A (2.95) |
  | most heat, 120 V | 44.3 W (44.7) | 33.9 W | 2.87 A |
  | most power, 132 V | 51.6 W (51.7) | 36.9 W (37.6) | 2.97 A (3.00) |
  | most power, 120 V | 42.7 W (42.9) | 36.9 W (37.6) | 2.91 A (2.95) |

- **The heatsink: Alutronic PR 380, 150 mm** (2026-12-24, in place of the PR 163): 250 x 80.5 mm profile, 10.5 mm base, 3.2 kg, one-sided fins, upright. The maker's measured table (Alutronic
  "Katalog DE 2018", catalog p. 61; natural convection, one central source) has 100, 200 and 300 mm; 150 mm lies between: 0.39 C/W at 53 W. `hardware/verify/chip_heat.py`: "chip_heat: 0 FAIL".

  | 40 C ambient, 132 V, 8 ohm | chip | heatsink | die, 150 mm | die, if only as good as the measured 100 mm |
  |---|---|---|---|---|
  | worst sine, no pause | 53.3 W | 61 C | 135 C | 139.6 C |
  | worst playing, +12 dB | 48.2 W | 59 C | 127 C | 131 C |

  The PR 163 of the same length (0.65 C/W) had the die at 149 C on that sine: at its rating, not under it. The next candidate was the PR 392 at 150 mm (198 x 106 mm, 139.5 C). The chassis needs about
  150 x 250 mm of rear-panel fin face, fins outside. Two brackets or feet carry its weight, not the panel alone.
- **The package is the LM3886T, the bare-tab one (corrected 2026-12-24, R157; aluminum nitride washer, not mica, R167).** The parts list had the isolated LM3886TF on bare compound and gave it the data sheet's 1.0 C/W from junction to case. That
  figure is the bare-tab T's: TI's AN-1192 (SNAA021B, section 4.2) gives the TF about 2 C/W, and the Japanese sheet's note 7 (JAJS793) says 1.0 for the T and 2.0 for the TF. With 2.0 + 0.2 + 0.39 the
  TF's die would reach 178 C on that sine: over its shutdown.
- The T is 1.0 C/W plus 0.15 C/W for an aluminum nitride washer, not mica (R167, at most 0.20 C/W with compound on both faces; checked at build, tab to heatsink at most 6 C apart at 31 W, keeping at least 20 % peak-temperature margin under Fig. 11 and Fig. 4 at 132 V; mica at 0.4 C/W left less than 20 % on hard playing). Its tab is at the negative rail: an insulating bush for the screw, the heatsink bonded to the
  chassis and mains earth (its fins are outside), and an ohmmeter from tab to heatsink before the first power-up.
- **4 ohm.** The worst sine would turn 90 W into heat in the chip (132 V), and the chip with its mica takes 1.4 C/W of the 1.2 that 150 C would allow: no heatsink does it, and the chip's thermal
  shutdown (165 C) cuts the sound in and out. So the amp is for 8 or 16 ohm, not 4 (R158).
- **4 ohm plugged in by mistake is safe (R158; the engine's supply with the chip's shutdown at 165 C and return at 155 C added, at the worst settings of the 4 ohm search).** A wrong load is
  judged by whether anything gets dangerously hot, not by continuous ratings.
  - **Playing, at +12 dB and with no pause, recovers by itself**; a sine without end at the worst setting is a fault: the thermal cutoff may then open, and it has to be replaced (R158, R163).
  - On the worst sine at 132 V the chip shuts down and comes back about 125 times a second and plays 69 % of the time, its heatsink at 65 C; at 120 V 94 %; at 108 V it stays under 150 C and never
    shuts down. Nothing latches.
  - The DC detector's node stays under 0.05 V on those sines (0.15 V on the recordings and a struck chord, 0.25 V with the chip's thermal time constants 10 x shorter or longer) against its trip at
    1.15 V, and the rails over 26.2 V against P1's 14.4 V, so the protection does not chatter. (Assumed: the chip's output is at 0 V while it is shut down.)
  - On the worst sine, 108 V: sense resistor 2.3 W of 3; speaker MOSFETs 0.12 W each, 8 C of rise; output coil 0.4 W; the Zobel as at 8 ohm; bridge 2.5 A of the 3.9 A it may carry in free air at
    40 C (Vishay 88616); reservoir ripple 4.9 A of 6.0 at 70 C; mains fuse 2.1 A of 6.3, the secondaries' 4.81 of 5.
  - The transformer's secondaries carry 4.81 A rms against 4.0 rated on that sine and at most 4.37 A when playing, at 120 V (4.30 A at 108 V; 3.77 A at 132 V, where the chip shuts down more): 19 % more
    copper heat than rated when playing. Its sheet gives 12 W of copper loss at the rated current and 2 W of core loss, and says that it takes 20 % more than its rated power at 60 Hz "in most of the cases". It gives no
    temperature rise, no insulation class and no thermal fuse. Its surface is then at 81 C when playing, by "The mains side" below, and a thermal cutoff that holds 84 C guards it.
  - A chip failed to a rail as well (R161). A chip that keeps cycling on its thermal shutdown is the one most likely to fail, so the switch has to stand it. Whole amp, 132 V, the output held at the
    reservoir's 38.8 V from 4 s (`power_thump.py fault=4:V corner=mains132,spk-4`; m050@aafb9e92f, clean, overrides=none):

    | speaker, fault | detector trips | speaker current, under 10 % | MOSFETs: energy, least safe-area margin (2 asked) | highest voltage across the switch | TVS: energy, share of its pulse rating at 70 C |
    |---|---|---|---|---|---|
    | 4 ohm, +38.8 V | 26.5 ms | 12.1 A, 27.2 ms | 27.6 mJ, 3.21 | 55.8 V | 999 mJ, 45 % |
    | 4 ohm, -38.8 V | 26.6 ms | 12.1 A, 27.0 ms | 22.1 mJ, 3.07 | 57.0 V | 1004 mJ, 45 % |
    | 8 ohm, +38.8 V | 26.5 ms | 6.0 A, 27.1 ms | 8.0 mJ, 7.25 | 53.5 V | 495 mJ, 22 % |
    | 8 ohm, -38.8 V | 26.6 ms | 6.0 A, 27.0 ms | 6.8 mJ, 6.35 | 54.0 V | 496 mJ, 22 % |

    The TVS is an SMCJ43CA (1500 W) since 2026-12-24; the SMBJ43CA (600 W) would have been at 118 %. Its margin on the 4 ohm event is 2.2 (1.5 asked). At 11.7 A it clamps at 61.8 V at most (its sheet's limits:
    breakdown 52.8 V, 69.4 V at 21.6 A), about 64 V at 70 C, under the MOSFETs' 100 V. Leakage: 1 uA at 43 V and 25 C, as the smaller one; the sheet gives no hot figure, and at 25 uA (twice per 10 C) it would
    put 0.2 mV into an 8 ohm speaker, with the switch open. Its capacitance, about 1 nF for the pair (2 nF per junction at 0 V, Fig. 4; it was 0.4), is under the open MOSFETs' own.
  - A third fault on top, the coupler of the fast opening dead (`spk_switch_check.py re=3.2 le=0.3e-3 motional=26.5,9.95e-3,352e-6`): the soft opening breaks the 4 ohm speaker's current with a margin of 2.08, and of
    1.71 with the lowest gate threshold and the weakest driver, under the 2 asked. Closing into 4 ohm while the amp plays at full level, which the mute prevents, has 1.89. Both are printed as FAIL. The 2 is this
    amp's own margin, not the part's limit: at 1.71 and 1.89 the MOSFETs still stay inside their safe area at 80 C. Accepted uncured, since each needs a further fault.
- **Supply voltage at 132 V.** With signal the rails total at most 78.15 V, 5.85 V under SNAS091C's 84 V. With no load at all the
  bound is the EMF's peak, 2 x 26.1 x 1.1 x sqrt 2 = 81.2 V. That is 2.8 V under 84 V, and 12.8 V under the 94 V no-signal limit
  at switch-on.

**The crest at the top of Master** (the ruling 2026-12-16: option A, the 20 Hz corner stays). Without the cabinet, (L)'s
crest (peak over rms) is up to 2 dB above today's where the power section clips; through the cabinet it is within 0.51 dB.
- **The ceiling has not moved.** The power section's ceiling is the long-tailed pair's swing (tail current x drain resistor; v0.3.1,
  "a Sag that compresses"), in today's build and in (L) alike. The chip and its rails take no part: with the mains at 0.9 / 1.0 /
  1.1 the speaker's peak at Drive 10 / Master 9.5 (the rhythm DI) is the same to 0.01 V in both (today 20.34 V, L 21.78 V).
- **Mechanism.** Today the speaker is DC-coupled to that clip (since round 7 the chip is the difference amplifier on the drains).
  In (L) the Sallen-Key high-pass (0.33 uF x 2, RK1 16.5k, RK2 34.0k: 20.1 Hz, Q 0.72) sits between the clip (the tap) and the
  chip. Its phase at low frequencies tilts the clipped flat tops, which raises the peaks against the rms. In magnitude it is
  -0.04 dB at 62 Hz (in the laws above); above that it changes phase only. It was not designed for the sound: it is the chip
  stage's DC and subsonic block.
- **Proof** (`crest_probe.py`). Today's own output, through that high-pass and (L)'s gain (0.890), lands within -0.05..+0.24 dB of
  (L)'s crest in all 12 cases (four DIs x Master 9.5 / Drive 10, Master 10 / Drive 10, Master 9 / Drive 8); the gaps it closes
  are 0.6-1.8 dB (the rhythm DI at Master 9.5 / Drive 10: today 3.06 dB, today through the high-pass 4.70, L 4.91).
- **Extent** (`crest_grid.py`, no cabinet, four DIs, the first 0.5 s left out; L - today, dB):

  | | Drive 0 | Drive 5 | Drive 8 | Drive 10 |
  |---|---|---|---|---|
  | Master 5 | -0.24..+0.23 | +0.06..+0.59 | +0.43..+0.65 | +0.34..+0.55 |
  | Master 7.5 | +0.23..+0.56 | -0.03..+1.09 | +0.17..+1.32 | +0.18..+1.20 |
  | Master 9 | -0.22..+0.86 | +0.13..+1.60 | +0.29..+1.89 | +0.56..+1.71 |
  | Master 10 | -0.33..+1.15 | +0.39..+1.87 | +0.81..+2.02 | +0.79..+1.82 |

  It reaches wherever the pair clips, not only the top of Master; largest on the rhythm and chord DIs, smallest on red-rocks.
- **Against v0.4.1** (`crest_level.py`, v0.4.1's engine built from the tag; at equal speaker rms, since its Master law differs):
  Drive 0 and 8, Master 3-10, the puzzle-remains lead and the Shape rhythm DIs, no cabinet. (L) against v0.4.1 at equal rms:
  -1.22..+0.61 dB (at the top of each sweep -0.47..+0.53). (L) against today at equal rms: -0.50..+1.17 dB (the largest, +1.17,
  at the rhythm DI's Drive 8 / Master 10). At equal rms (L)'s crest is not systematically above the released amp's. Most of the
  equal-knob difference is (L)'s -1.3 dB level: at equal level (L) sits higher on Master and drives the pair harder.
- **Why the corner stays.** The voiced ceiling has not moved, the change is phase at low frequencies after the clip in a linear
  stage, and the infrasonic margin is a rule with a number that protects a real cone (round 7c: after hard playing at Volume 10 /
  Master 10 the stored mean moved the reference driver past half its Xmax). A lower corner (about 5 Hz cuts its phase at 82 Hz
  about 4x) would trade that margin away. The difference goes on the list of things to hear at the top of Master.

**Engine against netlist** (`compare.py`, 15 rows). On 14 rows the residual at the pair's output equals today's. On V10 / M10,
Drive 8, Clip 10 it is -46.6 dB against today's -48.9. The block alone (the pair from its first gate, the difference amp, the
network, the Sallen-Key and the chip, `block_cmp.py`) was driven in both from the netlist's own V(lg1) on that row:
- -89.2 dB at the pair's output, -84.1 dB at the speaker;
- 220 Hz at 0.1 V, Drive 8, Clip 10: -92.7 / -88.9;
- 5 kHz at 20 mV, Presence 10: -62.3 / -57.1. Here the netlist's own block against its full run reads -64.9, the sampled
  input's limit.

So the row's total is upstream residual carried through a different network.

## The rail filters: each JFET feed its own RC (2026-12-16)

**The parts.** The pair's rails and the 18 V to each JFET drain go through their own 100 Ω with 220 µF to ground (corner 7.2 Hz),
all in `rhythm.py` and `bom_parts.py`:
- RVPF / CVPF: the pair's + rail (RDA / RDB) from vp; RVNF / CVNF: its - rail (RTL) from vn (CVNF's + lead to ground);
- RDDF1 / CDDF1: Q1's drain (RD1), with the Drive stage's RDQ / CDQ and the makeup's rest divider RLMR1 on the same node;
- RDDF2 / CDDF2: Q2's drain (RD2); RDDF3 / CDDF3: Q3's drain (RD3).
The capacitors are the EEU-FR1H221 already used at the LM3886 (220 µF, 50 V, 105 °C). This is the family rule: each JFET feed
gets its own RC.

**Why.** Counted against v0.4.1 at the today-match (tree_S, Clip on its plain pots, the law at 743f0f3), Clip 0 failed the hiss
rows at Master 0 (+1.00 dB at 4 kHz, typical build; +1.30 noisy) and Master 1 (noisy +0.54). The pair's + rail's regulator noise
led (VP -81.2 dBV(A) at Master 0).

**Measured** (study results: hiss3.py's injection of the same parts on tree_S, before they were in the netlist; to be restated from
the netlist): with VP, VN and the three drain feeds filtered, every Clip 0 row passes, typical and noisy. Master 0 reads -81.47 dBV(A)
with its worst band -1.94 dB, Master 1 -79.07 / -1.68, and the noisy build's worst Master 0 -1.55 dB. The VDD term falls from
-75.5 dBV(A) (defaults, coherent across the three drains) to -106.7 or lower. Clip 5 and 10 still fail; that is the hold and makeup
structure (Q3 and MK's noise at about 28 dB of noise gain), not a rail.

**Per drain, not shared.** One shared 100 Ω / 220 µF branch for the three drains lifts the speaker's response below the band (5 Hz:
+0.33 dB at the defaults, +2.3 dB at Clip 10, through the drains' shared feed). Per-drain RCs move it by at most 0.07 dB from 1 Hz to
1 kHz.

**DC.** The pair's drains move 9.441 → 9.409 V; vpf / vnf sit at ±14.950 V; Q1's drain 12.891 → 12.884 V (12.854 V hot); Q2's
and Q3's 11.899 → 11.886 V. The capacitors' leakage (0.01 CV at most) moves a feed by at most 11 mV through its 100 Ω.

**Open.** The power section's loop stack with the five poles in, and then the statement that Clip 0 passes every hiss row as a
design figure.

## Clip's output stage and the Drive blend about a fixed +4 V rest (2026-12-16, the CO / BN ruling)

(R164: the rest is 2.12 V now, 75.0k over 10.0k, and CO's summer makes x 1.325. The figures below are those of 4.02 V.)

**The form.** CO (Clip's output stage, the gain-2 summer of CLX's output and its return) and the blend's three op-amps (BN1 the clean
follower, BN2 the Drive inverter, BN3 the pan follower) run on +18 / -15 V about a fixed rest of 2.1 V (4.02 until R164). Each rest is its own divider from
the 18 V supply, 75.0k over 10.0k (1 %; 34.8k until R164), with 100 uF at the node (Thevenin 8.82k, 0.18 Hz): vrco for CO's return, vrbl for the blend's
reference. No follower (nothing draws DC from either node) and no diodes. The reference follower VR and its 100k / 2.2 uF (RREF, CREF), the
input coupling's complement, are gone. `blocks.rest_parts()`, `blocks.blend()`, `rhythm.py`'s Clip block.

**Why not the headroom rail or ground.** Both stages are AC-coupled: the blend in (10 uF) and out (the stack's 2.5 nF, 1 uF, 0.47 uF), CO's
return about its own reference. They swing about their own rest, not a JFET drain's, so the headroom rail's rule does not apply to them:
it is for op-amps that pass a drain's full swing to ground by DC (BUF1, BUF3, BUFD), not for AC-coupled stages that swing about their own
rest. Their demand is lopsided, about -12.8 / +6.7 V about the rest at the hot settings (the 18 V at its 18.88 V maximum). On the headroom
rail about 9 V (3bd90e8 .. 2026-12-16, a misclassification of the blend as a drain-swing stage) BN1 had 0.16 V of room against +/-0.24 V
of divider tolerance and CO's top failed by 1.66 V; about ground, CO's bottom kept 0.62 V and BN1's 0.92 V at the 18 V's maximum, under the
1 V floor, and less at the -15 V rail's low corner. About +4 V both keep about 3.5 V or more on each side at every corner (the stamped
figures below).

**The rest's tolerance.** 18 V x 10 / 44.8 = 4.02 V nominal; the 18 V at 17.23 .. 18.88 V, the resistors 1 %, and the capacitor's leakage
at its rating (EEU-FR1E101: 25 uA at 25 V after 2 min, 0.01CV) through the 7.77k Thevenin: 3.58 .. 4.27 V. At 4 V the leakage is far
below the rating's figure; the stack takes the rating.

**Noise.** The divider's 7.77k (11.3 nV/rtHz) sits behind the 0.20 Hz pole, so in band it is far under the op-amps' own. The 18 V's noise
reaches the node x 0.223 and filtered by the same pole.

**What was lost: the complement.** VR made CO's return the exact complement of Clip's input coupling (0.723 Hz), so b1c equalled b1 at Clip
0 down to DC. With the fixed rest the stages after CO see a 0.723 Hz high-pass: -0.53 dB / 19.9 deg at 2 Hz, -0.090 dB at 5 Hz, -0.023 dB
at 10 Hz, -0.006 dB at 20 Hz. Everything after CO is AC-coupled, so no DC moves.

**Coupling capacitors' DC.** CRF1 about 0 V (b1c and the blend both at the rest), CRFD 3.5 V (bd 7.5 V), CLIB about -5 V, CCIN 12.9 V
(unchanged), the stack's CT / CB / CM 4 V. All film, 63 V. CRFD's leakage through 1M (KEMET R82, insulation >= 15,000 MOhm at 0.33 uF)
is under 1 nA.

**A Drive move after loud playing.** (2026-12-24, R172) CRF1 and CRFD were 10 uF (10 s time constant with 1M), so DC left by clipping sat on
the blend's input caps for seconds and a Drive move after loud playing popped. Reducing both to 0.33 uF (0.33 s) keeps a 1 ms Drive move
2 s after the loudest playing under -60 dBFS at any setting.

**Master's top, eased.** (2026-12-24, R171) SUMME uses its own track (`pots.master_frac`, `Engine::masterLaw`): Volume's law up to 8.5,
then easing from 2.5 to 1.2 dB per unit over 8.5..8.75 (Master 10 is 1.8 dB lower, RMS 42.2k and a 57.5k module in place of 29.4k and 71.3k),
keeping chord intermodulation at Master 9..10 at least 0.2 dB inside the references' limit at every Drive over the J201 spread while leaving
Master <= 6.5 within 0.1 dB.

**Power events.** The criterion, the same for every stage: at most 1 mA through any op-amp input clamp in any power event
(a tenth of TI SBOS737C's 10 mA allowance), with the path muted by the gate row while it flows. The blend alone on the recorded power
cycle (r1c, 2d3f943's method; `hpl/blend_g.py`, which now prints the verdict): at power-off the 100 uF holds vrbl while the 18 V falls,
and BN2's + input passes V+ by 0.546 V at 0.0145 mA: PASS. Nothing crosses at power-on. (The headroom-rail form's BN1 excursion, 0.583 V
under V- at 0.061 mA, would pass the same measure.)

**Parts.** -VR (half an OPA2197), -RREF, -CREF; +RCSA / RCSB / CCSD, +RBSA / RBSB / CBSD. The blend's three halves move from the headroom
rail's packages to the +18 / -15 V ones (`bom_parts.OPAMP_HALVES`).

**Sub-audio behavior** (`hpl/envcmp.py` / `envcmp_cmp.py`, the +4 V form against the headroom-rail form, all10 and the lead at Sag 10,
puzzle / redrocks / pick): tree_Sg (the same netlist) with the rest overridden to 4 V against its headroom-rail form, so a study, not a stamped row. The speaker's 10 ms envelope agrees within 0.06 .. 0.56 dB through puzzle and redrocks (mean 0.01 .. 0.11 dB); in the two pick runs 4 of 246 frames differ by more than 1 dB, all in the first pick's release 27 .. 38 dB under the peak (at most 2.78 dB, 33 dB down). The speaker's sub-20 Hz content (a 4th-order 20 Hz low-pass) differs by 3.8 .. 17.3 mV rms against 214 .. 341 mV rms of the content itself (22 .. 35 dB under it), at most 95 mV. Sag's reservoir: at most 61 mV in a 6.8 V swing (mean under 6 mV); Sag's sense: at most 0.20 V at one instant in a 1.45 V swing (mean under 20 mV); the limiter's control: at most 95 mV (mean under 22 mV, the lead); its threshold: identical. The recovery row (second pick down at 5 / 20 / 50 / 100 / 200 / 400 ms): all10 1.89 / 1.31 / 0.44 / -0.25 / -0.01 / 0.00 dB against 1.80 / 1.31 / 0.43 / -0.19 / -0.04 / 0.00, the lead within 0.03 dB at every point.

**Margins, WIDE** (ohr_cut WIDE=1 at the 18 V's nominal 18.00 V, contexts hot_c0s0 / all10 / lead / clean x the six clips at +12 dB, 24 runs, every one op direct and settled, STAMP tree_S const=f40d3f9e eng=ea5aaa24 meas=ohr_cut overrides=none; nets per context 8db2079b and five others; w11/wide_S4w.txt). **MARKED**: run on the macro before its integrator had a DC path (the ngrun singular audit, 2026-12-17); these decide nothing new until released under the rerun rules (an .op match at every node within 0.1 mV and every device current within 0.1 %, plus the shortest exercising transient nulled below the figure's tolerance, on the fixed tree). Margin = the demand's distance from the limit less the knee (V): CO -9.10 / +9.38 against -13.70 / +16.64, margins +4.35 / +7.00; BN1 -7.95 / +10.54, +5.80 / +6.15; BN2 and BN3 -4.88 / +9.11, +8.87 / +7.58; CLA -11.92 / +6.49, +1.28 / +6.85; CLX -11.99 / +6.54, +1.50 / +7.10; BUF1 bottom 0.98 V (+0.43), BUF3 bottom 0.68 V (+0.13, clean chord), BUFD bottom 1.59 V (+1.04), their tops about +2.08 against the headroom rail; MK -10.96 / +12.16, +1.44 / **+0.08** (all10 pick, the OPA2134 on +/-15 V: R108 makes MK an OPA2197 x2 on +18 / -15 V in treeS_c3). BUF1 / BUF3 / BUFD under the 1 V floor are bound by construction (the JFET drains' knees: Q1 1.14 V, Q3 0.77 V, Drive 1.44 V at 18 V minimum): their cure, a negative return, is not decided. The 18.88 V study was stopped for the macro fix and reruns on the fixed tree.

## The power section's latch after an 8x-hot burst: the engine's, not the circuit's (2026-12-13)

After the unit tests' 8x-hot pluck burst (peak 4.0 into the input) at Master 10 with the other knobs near 10, the engine's speaker
could sit at its + rail for good (AMP +0.458 DC, REC 0.014 rms of 120 Hz ripple, 30 s on): at Middle 9.5, Presence 9.5, Master
9.9, Bright off, and 21 of the 36 settings Master 8-10 x Volume 8-10 x Sag 0/10 x Bright on/off. The circuit does not do this.
Driving the netlist's power section (rhythm.py from Clip's makeup to the speaker, ideal rails) at the pair's coupling with the
engine's own makeup output, ngspice follows the burst (the engine, fixed, within -29 dB on the speaker over the 2.5 s run) and is
back to the servo's resting -13 mV half a second after the drive stops; drain 2 never leaves the pair's rails.

The cause was `LongTailPair::tickZdfCap`. At this level the makeup swings its full +/-13.5 V from one inner sample to the next,
so gate 1 jumps 15-25 V in a sample. Newton's start, a quadratic extrapolation, then lands up to three steps past the rails. Its
iterates sent the LM3886's integrator to the output's rail, and with the loop open there, drain 2 went hundreds of volts past the
supply. All 8 x 24 iterations ran out. A pass that ran out with the junction charges near their linearization also ended the
solve, unconverged, and that state was committed (the charges and the integrator). From it the next samples could not converge,
and drain 2 ran off to -1e17 V. The speaker's voltage is the rail-limited integrator, so the output looked like a DC latch and the
guard (on the output) never saw it. All-10 itself had passed the unit test by luck.

The fix is in the solver; the circuit is unchanged. The start is clamped into the range the circuit can reach (drain 2 within the
pair's rails, the integrator within the LM3886's). The iterates are kept within 1 V of that range. A pass ends the solve only once
it converged, or settled within 100x the tolerances: gate 1's clamp drops its sub-nanoamp current at its early-out, and Newton can
cycle a few microvolts wide across that step, as before. The budget is 32 passes of 24 iterations. The hardest burst samples now
take about 160 iterations; the reference signals (Red Rocks riff, puzzle lead) render bit-identical to before at the 14
contexts tried, from the clean default to all on 10. The burst now recovers at every one of the 36 settings, with Drive 0 and 10.
The unit tests carry the four settings above and one from the grid.

## PRÄSENZ on plain pots: one shaft of four P11A modules (2026-12-13)

The rule of 2026-12-09: no controller ships, no digital pots. PRÄSENZ had ten digital elements on three gangs: gang A two AD5293-20
on one code, gang B four MCP41HV51-103 (a boost stage and a buffered cut network), gang C five (one level, four shelf). Now one shaft
of four Vishay Sfernice P11A modules (conductive plastic, 2 ohm at each end of a track), each gang a network of ordinary parts whose
response matches v0.5 final's:

- **Gang A** (the feedback presence leg, 0.1 uF to ground through it): 57.6 ohm (RPRS) + a 10k specific-taper module as a rheostat
  (RPR, wiper to its CW end). Its track is v0.5 final's law exactly: the PCHIP through 10.047k / 6.047k / 2.047k / 1.366k / 0 at
  0 / 2.5 / 5 / 7.5 / 10 taken as sqrt(R^2 + 60^2), less the 57.6 ohm and the end. The part spec is BOM.md's table (5 % steps to 90 %,
  then 1 %: the law's last tenth curves into its 60 ohm floor, and a monotone cubic through 5 % points alone misses it by 0.94 dB at the
  top octave near knob 9.9; with the finer points 0.033 dB). No stock track reaches this law (below).
- **Gang B** (the preamp's treble shelf, between the bass shelf and the Master network): a Baxandall treble stage on one OPA2134 half,
  inverting: 47.5k in, 47.5k back (unity in the lows), a 4.7k linear module (taper A) from the stage's input to its output, its wiper
  through 47.5k and 1.2 nF to the inverting input; the other half a unity inverter (10.0k / 10.0k), so the signal keeps its polarity.
  With an ideal op-amp the stage is exactly first order: the wiper's Thevenin (its weights w1 and w2 on the two ends, its source
  resistance rth) gives (1 + s C (R3 + rth + w1 Ra)) / (1 + s C (R3 + rth + w2 Ra)): flat at 5 (the wiper mid-track), +6.02 / -6.02 dB
  at the ends. The engine runs exactly that (PresPots::shelfB).
- **Gang C** (the REC tilt after the cab simulator's low-passes): a tilt stage on one OPA2134 half, inverting, and a unity inverter:
  46.4k in and back; module 1 (4.7k linear) from the stage's input to its output, its wiper through 59.0k and 820 pF to the inverting
  input (the highs); module 2 (4.7k linear) the other way round, its wiper through 137k to the inverting input (the lows). Both
  wipers on one shaft move the lows and the highs opposite ways, so the level stays neutral in the middle, as v0.5 final's tilt
  (1 / sqrt(A) .. sqrt(A)) did; the summer's level rheostat is gone (its feedback now 16.9k + 340 ohm, the Presence 5 value). Exactly
  first order too (PresPots::tiltC).

**Fit.** Each network was fitted to v0.5 final's response over the whole travel (0.25 steps, 25 Hz - 16 kHz), with the parts then
snapped to E96 / E12 and the resistors refitted around the capacitor's value (fit scripts in the work tree, not the repo). Gang by gang,
the worst per-frequency error over the travel: A 0 (the track is the law), B 0.113 dB, C 0.031 dB; third octaves at 0 / 2.5 / 5 / 7.5 /
10: B 0.045 / 0.109 / 0 / 0.109 / 0.045, C 0.031 / 0.022 / 0 / 0.022 / 0.031 (`hardware/verify/pres_stages.py`). B's residue is the linear
track's dB law (2.92 dB at a quarter of the boost's travel where the target is 3.0) and the middle's slight drift with the wiper's
source resistance; a specific taper would take the first out, and is not needed. The whole amp (the CLI on the guitar DI, before
against after, third octaves 25 Hz - 16 kHz) at clean, master 3 / clean / crunch / lead / hot, Presence 0 / 2.5 / 5 / 7.5 / 10: worst
0.129 dB at the speaker and 0.120 dB through the cab simulator (REC), 0.000 at 5. The suite's tone, cliffs and quarters on Presence:
0 FAIL (shape 11.2 dB over the travel, quarters 3.2 / 3.0 / 2.4 / 2.8 at the base; worst half 57.7 % at lead).

Rejected, with their numbers (worst per-frequency error over the travel; gang A judged as the closed loop's 1 / beta):
- Gang A on a stock module, a rheostat with a series, a parallel and a wiper-to-far-end resistor (Hanwell's refit family): linear 10k
  2.73 dB, 22k 6.80, 47k 9.46; L 10k 7.44, 22k 5.44, 47k 2.88; F 10k 9.40, 22k 12.0, 47k 13.6. The law falls linearly over the lower
  half, levels off from 5 to 7.5 and falls again into its floor: no single stock track with resistors follows it. Two stock modules
  on the shaft as one rheostat (the tracks in series, each linear, L or F and either way round, with a series and a parallel
  resistor; 5 modules in all): the best, L then F, 0.84 dB (third octaves 0.56 / 0.75 / 0.84 / 0.74 / 0.48 at 0 / 2.5 / 5 / 7.5 /
  10) with its tracks at 11.2k and 1.33k, which are not stock values either; linear + F 2.05, L + L 2.13, the rest 4.6 to 17 dB.
- Gang B's alternatives (stock, inside the gate, not taken): the module larger against its resistors costs accuracy, as the wiper's
  source resistance moves the middle: fitted, 4.7k against 10k resistors 0.17 dB, 10k against 10k 0.30 dB, 10k against 22k 0.17 dB
  (0.22 / 0.53 / 0.44 dB once the capacitor is snapped to E12 without refitting).
- Gang C on one module as a lattice (input and output each to both ends, one through a resistor and one through a capacitor, the wiper
  to the inverting input): 0.21 dB with its resistors at a 1k floor (1k and 64 nF on both ends: a heavy load on both op-amps), and it
  only reaches the two-module figure with the end resistors at about 1 ohm and 45 uF (not buildable).

**Engine against ngspice.** gang B's stage as rhythm.py writes it (the op-amp macros) and gang C's stage, .ac at every 0.25: within
0.0027 dB and 0.71 degrees (the macros' 8 MHz GBW at 20 kHz) of the engine's PresPots; gang A's resistance identical
(`hardware/verify/pres_stages.py`).

**Tolerances** (`hardware/verify/pres_pots_mc.py`, 4000 units: modules +/-20 % total (gang A also +/-10 %, required), the linear
tracks +/-5 % of travel independent linearity each, gang A's taper a smooth 3 sigma 5 % error, resistors 1 %, capacitors 5 %), the worst
third octave over the travel against the nominal circuit, median / 95th percentile: gang A 0.68 / 1.35 dB at +/-20 % and 0.39 / 0.71 at
+/-10 % (order it at +/-10 %), gang B 0.29 / 0.58, gang C 0.26 / 0.52; AMP (A at +/-10 %, B) 0.47 / 0.95, REC (and C) 0.53 / 1.10. As knob
numbers where the gang moves: A 0.42 / 0.81, B 0.25 / 0.51, C 0.29 / 0.64. Gang A's total resistance is the largest term; B's and C's
come from the linear tracks' independent linearity (a 5 % mid-travel error leaves Presence 5 a quarter of a shelf off flat).

**Noise** (`hardware/verify/pres_noise.py`, ngspice .noise at the speaker, clip_noise.py's model): against v0.5 final as built (both of
its stages in circuit, the idle one's rheostats at zero scale), at the clean, crunch and lead contexts and Volume 0 / 8 / 10, Presence 0 /
2.5 / 5 / 7.5 / 10: the noise referred to the input (the signal-to-noise measure) within 0.01 dB everywhere; the A-weighted output noise
the same at Presence 5 (within 0.01 dB) and within -0.09 / +0.13 dB elsewhere, following the response (the preamp's own noise
dominates: the treble stage's 47.5k resistors and the inverter add nothing measurable).

## Power-up, mains loss and speaker DC (power05, 2026-12-10)

**The defect.** The LM3886's difference stage (round 7b) amplifies drain 2 less its reference, and the reference is drain 1 through
10M / 1 uF: 10 s. At power-up drain 2 reaches its 9.44 V within milliseconds while the reference is still near 0 V, so the LM3886 drives
its output toward the rail and the global loop can pull it back only as far as the pair can move. The circuit as it was (c5464bb; the
same netlist on the real supply, `power_thump.py before=1`):

| knobs | speaker peak | speaker DC at +100 ms | speaker DC at 2.9-3.0 s | power-off at 3 s: speaker peak |
|---|---|---|---|---|
| clean defaults, Clip 0 | 15.7 V (0.12 s) | +14.5 V | +0.49 V | 1.9 V |
| Volume / Master / Sag / Drive 10, Clip 10 | 23.6 V (0.60 s) | +14.4 V | +2.4 V | 5.3 V |

(The earlier check, on the pots05 branch, showed +15.8 V held for 3 s: it ran the real-supply LM3886 as it was then, 4.93 x V(pin)
without the reference, see below.)
That is a speaker-killing fault, not a thump. The fix is in the circuit, in three parts on one timing node, plus a speaker switch with
a DC detector. No controller, no logic: two J177s, BC846B / BC856B transistors (R146; the MMBT5551 / MMBT5401 named below are the circuit before 2026-12-23), two zeners, six diodes, resistors, four
capacitors, and the switch itself (two MOSFETs, a photovoltaic driver, its soft gate and a TVS) (BOM, "Protection").

**Release note (hardware builders, 2026-12-15): the DC detector as drawn here can trip in normal playing at worst-case parts.** Its
trip (RDDC 4.7k / CDDC 220 uF, one diode and a transistor per side) is about +/-0.89 V at the speaker at 50 C; at everything 10 the
puzzle DI's low-passed speaker voltage reaches -0.607 V with CDDC at its low limit (220 uF -20 % at purchase, -20 % more at end of
life: 141 uF), 1.47 x the trip, and a fast Volume move reaches -0.642 V (1.39 x). Both are under the 1.5 x this design requires. A
trip opens the speaker switch and latches it until power is cycled: no damage, but the amp goes silent mid-song. The replacement
(two TL431BC references, an LM393B window and a 10 uF film capacitor, 2.3 x or more at the same corners) is designed and in
verification; until it lands, a board built to this schematic carries that risk (no mitigation here is verified).

**The timing node.** prt: 100k from the hold-up reservoir into 22 uF (2.2 s; from the + reservoir until 2026-12-26, "The timing node hangs on the hold-up"); it settles at 20.04 V, held there by the switch driver's
BZX79C18 (softsw: 19.34 V, the switch's latch drawing 55 uA from it). Three thresholds on it act in order as it rises, and one
transistor (Q_A) dumps it. (softsw) The switch no longer opens on prt: it opens only through the mute ("The soft switch and the order
by construction", below).

1. **The reference's fast start (in the signal path).** A J177 P-JFET from drain 1 (drain 2's buffer until 2026-12-15, below), through
   1k, to the reference node; its gate from prt through 10M. While prt is low the J177 is on (Vgs about 0) and the reference *is* drain
   1, so it has no 10 s to settle on the power-up path, and the LM3886's input (muted until 1.30 s) is drain 2 - drain 1, the pair's own
   imbalance, which the pair's DC servo ("The pair's DC servo", 2026-12-15) reads and balances before the mute lets go. The 1 uF follows
   drain 1 within (1k + 300 ohm max rDS(on)) x 1 uF = 1.3 ms. When prt passes the reference plus the J177's pinch-off (prt 10.9 V,
   1.10 s) it lets go. (Until 2026-12-15 the J177 held the reference at drain 2, so the LM3886's input was drain 2 - drain 2 = 0, and the
   reference started from drain 2's value, within the pair's mismatch of drain 1's: 4.5 mV at the speaker when the switch closed with
   the card on both sides, but -384 mV at opposite data-sheet edges, the speaker's DC then being the mismatch itself.) At rest the gate
   sits at 20.04 V and the source at 9.44 V, 10.6 V past pinch-off (2.5 V at most); at drain 1's highest swing (15 V: a drain cannot pass the +15 V
   its 22k hangs from) still 5 V past it, and VGS / VDG stay within 11 V of the J177's 25 V ratings.
   Diodes across the 10M (the usual fast-charge trick) were ruled out: drain 1 swings several volts while playing and they would
   conduct on its peaks, the reference following the playing (round 7c's sustain finding is that effect at 1 s).
2. **The LM3886's mute.** TI's data sheet (SNAS091C, rev. March 2013): pin 8 open or at 0 V mutes the amp; more than 0.5 mA out of pin 8
   unmutes it; RM <= (|VEE| - 2.6 V) / I8. The resistor to -V (22k in the BOM until now) becomes 33k (18k since 2026-12-23, R140): 0.82 mA out of pin 8 at rest,
   0.73-0.91 mA over mains +/-10%. A second J177 shorts pin 8 to ground (no current out of it: muted, 115 dB typ / 80 dB min) until a
   BZX79C12 from prt lifts its gate off its 1M (prt 12.5 V, 1.30 s). Muted, the J177 carries at most 0.98 mA, under its 1.5 mA minimum
   IDSS: with 22k it would carry 1.35-1.48 mA, and a J177 at the low end of its spread (VGS(off) 0.8 V, IDSS 1.5 mA) let pin 8 source
   current and unmuted the amp 56 ms after power-up (`power_thump.py vto=0.8`, before the change). The data sheet's own circuit uses a
   switch and a 100 uF; here prt is the RC and the J177 the switch. In the netlist the mute is the data sheet's Figure 44 (attenuation
   against pin-8 current, digitised: supply.MUTE_DB) and pin 8 a 1.97 V source behind a diode (it sources current only when pulled
   2.6 V below ground). The LM3886's own under-voltage protection is not modelled: an extra hold the data sheet does not quantify.
3. **The speaker switch** (power05 follow-up; the family's shared block, `spice/spk_switch.py`, also in a private folder
   `amp-blocks/speaker_switch`). It replaces the relay. Two TI CSD19536KCS N-MOSFETs (softsw; SLPS485C, rev. May 2024: BVDSS 100 V
   min, RDS(on) 3.2 mOhm max at VGS 6 V and 2.7 at 10 V, VGS(th) 2.1-3.2 V, VGS +/-20 V, RthJA 62 C/W; Infineon IRLB4030PbFs until
   softsw) sit back to back, common source, in the speaker's hot lead between the LM3886's output (after the Zobel and output coil)
   and the speaker jack.
   A Vishay VOM1271 photovoltaic MOSFET driver (doc. 83469 rev. 1.9: VOC 7.8 V min / 8.4 typ at IF 10 mA, ISC 6 uA min / 15 typ, IF
   50 mA max, integrated fast turn-off, 3750 Vrms) floats their gates on the common source, as Vishay's Fig. 9 (bidirectional MOSFET
   driver), through the soft gate (softsw: RGX 30k from the driver's + output to the gates, CGX 1 uF film gate to source). A Vishay
   SMBJ36CA (doc. 88392: VWM 36 V, VBR 40.0-44.2 V, VC 58.1 V at 10.3 A, 600 W 10/1000 us) sits across the switch,
   drain to drain. The LED takes the relay coil's place: 1.6k (1 W) from the + reservoir, sunk by a Darlington of two MMBT5551s
   (10k / 100k from the BZX79C18 off prt, 47k on the output device's base): 17.0 mA at rest, 15.1-19.0 mA over +/-10% mains, 0.57 W in
   the 1.6k at +10%. It closes at prt 19.2 V, 2.51 s (the relay closed at 2.49 s). The REC and AMP jacks tap the output ahead of it.
   **Single-throw.** Open, the speaker floats: no contact to its cold end. **Feedback before the switch:** checked in the netlist, both
   loops are taken at `out` ahead of `XSPK out spk`: the LM3886's local feedback (`RDF pinm out`) and the global feedback (`RNF out lg2
   100k`, or `RNF out nfb` with TIEF); the DC detector's 4.7k is on `out` too. With the switch open both loops stay closed.
   **Checks** (2026-12-16: these rows are on the old supply model's 32.53 V; `spk_switch_check.py` now takes its rail from `supply.RAIL_HI`, the AN-2225's 39.04 V at 132 V, and the rows are being restated with the soft-switch work. `verify/spk_switch_check.py`, the block's verifier, on testbenches of the block alone; LED at its -10% minimum, 15.1 mA;
   the worst corner is the VOM1271 at its minimum VOC and ISC at 70 C ambient and RDS(on) max at 80 C. The figures in this list are power05's, with the IRLB4030 and no soft gate; softsw's are in "The soft switch and the order by construction"; the soft gate at 39.04 V is restated in "P1's hold-up"):
   - *Vds:* VDSS 100 V against twice the rail at +10% mains, 2 x 32.53 = 65.1 V (Rickhouse 30 V: 60 V; Hanwell 38 V: 76 V); the TVS's
     VC max 58.1 V, 41.9 V under VDSS.
   - *On-resistance:* gate drive 5.25 V at the worst (100 C ambient) and 11.49 V at the most (-40 C), inside 4.5..16 V; the pair's
     data-sheet maximum 5.6 / 9.3 / 11.2 / 13.3 mOhm at -40 / 25 / 70 / 100 C ambient (RDS(on) max at 4.5 V x Fig. 4 at TJ, 5.1 A rms in one FET,
     no heatsink); simulated 7.08 / 11.12 mOhm (typical / worst corner, both directions at 5 A). The limit is 50 mOhm (Hanwell's
     constraint: about 0.011 dB per 10 mOhm). Damping factor at Re with the amp's 10 mOhm: 640 -> 274; level -0.018 dB at most.
     The engine leaves it out (as it left out the relay's contacts).
   - *Distortion, closed, full power* (29.5 V peak into the speaker model, the speaker current against a 1 uOhm link): the difference
     residual -166 dB at 40 Hz and -133 to -137 dB at 1 kHz re the signal, the level -0.005 to -0.013 dB. The body diodes stay off: the channel
     carries 4.6 A peak both ways at 0.05 V across the pair at most, against the body diode's 0.49 V at 0.1 A (Fig. 7).
   - *The inductive break* (the rail, +/-32.53 V, into the speaker, about 5.0 A, L/R 0.09 ms, plus the cone's motional energy): the
     clamp peaks at 50.2-51.1 V (the MOSFETs see 49.8-50.8 V, VDSS 100 V); the TVS takes 334-360 mJ, most of it the cone swinging back, and its
     worst window is 40-42 % of its Fig. 1 rating derated to 70 C; the MOSFETs take 0.07-0.27 mJ (EAS 305 mJ). The speaker swings to
     -17.7 to -18.6 V after opening, on its own.
   - *Switching:* LED on to VGS 4.5 V in 5.6 / 17.7 ms (typical / worst), to 90% of the final VGS in 10.0 / 23.3 ms; LED off to VGS 1.0 V in
     85 us (the VOM1271's turn-off switch); the gate charge puts under 1 uV on the speaker with the output at rest; open, a 20 V peak
     1 kHz at the output reaches the speaker at -83.7 dB.
   **Every transistor in the protection** is an MMBT5551 (onsemi MMBT5551/D rev. 3: VCEO 160 V, VCBO 180 V, hFE 80 min at 1 and
   10 mA; the Fairchild card from its data sheet), Hanwell's >= 80 V rule. Against the + reservoir at +10% mains (32.5 V):
   | part | what it sees at most | rating |
   |---|---|---|
   | Q_A (dump) | VCE = prt, 20.5 V | 160 V |
   | Q_B (mains sense) | VCE = Q_A's VBE, 0.7 V | 160 V |
   | QR1 / QR2 (LED Darlington) | VCE up to the + reservoir less the LED, 32.5 V, when off | 160 V |
   | QD1 / QD2 (DC detector) | collectors on Q_B's base (0.7 V); the series 1N4148s (100 V) take a 28 V fault's reverse voltage | 160 V |
   | CSD19536KCS (softsw) | Vds up to 47.2 V at the rail's break (check 4); VGS 11.55 V max | 100 V / 20 V |
   | QMV (veto, softsw) | VCE = the Darlington's base, 1.3 V; VEB at most 0.5 V reverse | 160 V |
   | QH (latch, MMBT5401, softsw) | VCE = prt, 19.3 V; VEB behind DH | -150 V / -5 V |
   | J177s | as before, within 11 V of 25 V | 25 V |
   The TVS clamp sits across the isolated switch only: the protection's transistors never see it (the VOM1271's barrier, 3750 Vrms).
   **Why this switch, and not a relay.** The worst DC it may have to break is a reservoir at +10% mains into the speaker: supply.py's
   secondary at 34.2 V peak rests the reservoirs at 32.5 V (no fault load), so at most 32.5 V and 32.5 / 6.4 = 5.1 A, L/R 0.09 ms. The
   G2RL-1-E's DC rating stops at 30 V. The G9EB-1-B (25 A at 250 VDC) covers it, at the price of a 2 W coil (85 mA from the + reservoir)
   and a chassis-mounted part; it stays as the fallback. The Omron G5PZ-1A-X (G5PZ-X data sheet: SPST-NO PCB relay, rated 20 A at
   200 VDC and 16 A at 250 VDC resistive, contacts without polarity; 24 V coil 1087 ohm, 22.1 mA, about 530 mW, must-operate 75%,
   maximum 110% = 26.4 V, so it would need a series resistor on this rail; a diode + zener across the coil for its endurance figure;
   29.5 x 15.2 x 26.4 mm, -40..85 C) is out on its Characteristics table's contact resistance, 100 mOhm max (5 VDC, 1 A), twice the
   family's 50 mOhm limit. The MOSFET switch has no contacts to wear or arc, draws 17 mA, and is the family's default.
4. **Mains loss.** Two 1N4148s from the secondary's ends into 4.7 uF || 10k (47 ms): while the mains is there Q_B (MMBT5551, 1M from
   that node, 100k pull-down) holds Q_A's base (470k from the + reservoir) low. Q_B's base current follows the AC sense's ripple,
   23-27 uA: 30 times what Q_A's 62 uA needs at the MMBT5551's minimum gain (hFE 80 min at 1 mA; until the switch these were 2N3904s,
   hFE 40 min at 0.1 mA, onsemi 2N3903/D rev. 9: 15 times).
   With a 47k pull-up (0.63 mA, the first version) the trough's forced gain was 62, about the part's minimum there: no margin, and a
   low-gain part would let Q_A nibble at prt every half-cycle. A 4.7M from prt to Q_B's base is the hysteresis: 4.1 uA, less than the
   6.1 uA the 100k takes at Q_B's VBE, so it can never hold Q_B on by itself, but once Q_A starts pulling prt down Q_B loses that share
   too and the dump completes instead of stopping halfway. (Without it, and with 1 uF / 10 ms, a DC fault near the threshold chattered:
   at -2 V the relay opened, closed and opened again within 7 ms.) When the mains goes, Q_B lets go and Q_A dumps prt through 47 ohm:
   in one step the switch opens (110 ms after the mains goes), the amp mutes (18 ms later) and the reference snaps back to drain 2
   (22 ms), while the reservoirs still hold the rails up. (softsw: the amp mutes 123 ms after the mains goes and the switch's gates
   pass 4.5 V 20 ms later and 1.0 V 66 ms later, muted all the way.) A 100 ms dropout is ridden through: the switch stays closed and
   the speaker
   moves 3-6 mV. After a longer loss the whole sequence runs again from the start when the mains returns.
5. **Speaker DC.** The LM3886's output through 4.7k into a 220 uF bipolar electrolytic (1.03 s); Q_D1 (base through 1k and a series
   1N4148, 22k pull-down) for + DC, Q_D2 (common base, emitter through a series 1N4148 and 1k) for - DC. Their collectors steal Q_B's
   base current (23-27 uA through its 1M), so Q_A dumps prt exactly as on a mains loss and holds it down while the DC stays; once
   the filter has let go the sequence runs again from the start. The series diodes keep reverse voltage off each base-emitter
   junction without clamping the node for the other (a first version with shunt diodes clamped the filter at 0.6 V and never tripped
   at 2 V). The two sides are symmetric (power05 follow-up): Q_D2 draws its emitter current, Q_B's 23-27 uA, from the filter, so
   Q_D1's 22k pull-down draws the same (27 uA at its VBE) on the other side, and the filter's 4.7k drops only 0.13 V of it. With the
   earlier 22k / 47 uF (and 4.7k / 220k at the bases) the negative side was the slow one (-1.5 V: 2.01 s, against +1.5 V's 0.99 s).
   **Thresholds** (`thresh.py`: the output held at a DC level after the switch has closed and everything settled, bisected to 5-6 mV;
   trip = the switch's VGS under 1.0 V within 10 s): + DC trips from +1.186 V (holds at +1.180 V), - DC from -1.150 V (holds at
   -1.145 V), the same with the 2N5551 card's beta (242.6) and with beta 100 and 300; at the threshold itself the trip takes 4.9-5.6 s.
   **Trip times** (`power_thump.py fault=3:V`: the output held at V from 3 s, the switch closed and everything settled before; 13 s
   observed for |V| <= 1.5, 3.5 s otherwise; the time is from the fault to VGS under 1.0 V):

   | level at the output, V | beta 242.6 (card): switch opens after | beta 100: switch opens after | beta 300: switch opens after |
   |---|---|---|---|
   | +1 | holds (13 s) | holds (13 s) | holds (13 s) |
   | -1 | holds (13 s) | holds (13 s) | holds (13 s) |
   | +1.25 | 2.58 s | 2.59 s | 2.58 s |
   | -1.25 | 2.08 s | 2.09 s | 2.08 s |
   | +1.5 | 1.40 s | 1.41 s | 1.40 s |
   | -1.5 | 1.29 s | 1.29 s | 1.29 s |
   | +2 | 815 ms | 819 ms | 814 ms |
   | -2 | 784 ms | 788 ms | 784 ms |
   | +5 | 251 ms | 255 ms | 251 ms |
   | -5 | 249 ms | 252 ms | 249 ms |
   | +28 | 44 ms | 48 ms | 44 ms |
   | -28 | 44 ms | 47 ms | 43 ms |

   Every trip is one clean opening: the switch, the mute and the fast start each change state once, with no chatter, at every level
   and beta; the amp mutes 12-50 ms after the switch opens. +/-1 V is under the threshold and holds, as it should. The TVS sits across
   the switch, so on opening the speaker sees the output less the clamp: 38-41 V peak at +/-1.25 to +/-5 V faults (a few hundred mA
   of the speaker's own current into the SMBJ36CA, whose breakdown is 40.0-44.2 V), and at +/-28 V no more than the fault's 28 V
   (28 - 42 V on the far side). The full break at the rail (5.0 A) is the block's check 4: clamp 50.2-51.1 V, 334-360 mJ in the TVS,
   40-42 % of its rating at 70 C.
   Guitar signal reaches the detector's node 54 dB down at 82 Hz (the filter's 0.154 Hz corner), and the detector never moved while
   playing at the hottest settings (40 Hz near clipping, 82 Hz notes and chords at Volume / Master / Sag / Drive 10 with Clip 10 and at
   Volume / Master / Sag 10, Sag 0 too: the detector's node stayed within -0.08..+0.57 V, prt within 19.89-20.01 V, the switch never
   changed state, and the fast start's Vgs never came within 6.57 V of turning it on).

The order is set by the parts' spreads, not by tuning: with the J177's VGS(off) 0.8-2.5 V (onsemi MMBFJ177LT1/D rev. 9) and the
BZX79's 5% (onsemi BZX79C2V4/D rev. 5: C12 11.4-12.7 V, C18 16.8-19.1 V), the fast start lets go at prt 10.2-11.9 V, the mute at
about 12-15 V and the switch at 18-20.3 V; `vto=0.8` and `vto=2.5` (each with the weakest channel the data sheet allows there) keep the
order: the fast start lets go at 1.02 / 1.10 / 1.22 s (prt 10.2 / 10.9 / 11.9 V) for VGS(off) 0.8 / 1.5 /
2.5 V, the mute at 1.23 / 1.30 / 1.40 s, the switch at 2.51 s in all three. At the zeners' far ends the fast start and the mute can swap
(prt 11.4-11.9 V); that is harmless, since either alone holds the output at zero, and both have let go a second before the switch closes.

### The soft switch and the order by construction (softsw, 2026-12-15)

**What was wrong.** (1) The switch broke the speaker's standing DC abruptly: its own inductance turned a few millivolts of DC into a
band-passed (20 Hz-20 kHz, 2nd-order Butterworth each side) step about 7.5 times that DC on opening (0.9 times on closing). A soft
gate (RGX from the VOM1271's + output to the gates, CGX gate to source) makes the break gentle, but then a stuck output (a failed
LM3886) is broken in the MOSFETs' linear region: at a 32.5 V fault about 62 W at 29 V / 2.1 A for about 2 ms, which the IRLB4030's SOA
(its Fig. 8, about 3 A at Tc 25 C at best) does not cover. (2) The switch opened about 18 ms *before* the mute at every power-off (the
BZX79C18 is crossed before the BZX79C12 on a falling prt), and with a soft gate a 7-cycle dropout opened and reclosed it unmuted. On
one falling node the higher threshold always acts first, so no pair of thresholds on prt can make the mute lead both ways.

**The MOSFET (task: a part rated for the linear break, at the VOM1271's least gate drive).** The gate drive is the VOM1271's VOC: 5.25
V at its minimum at 100 C ambient, 11.49 V at its most at -40 C (IF 15.1 mA, the -10 % mains minimum; doc. 83469 rev. 1.9, Electrical
Characteristics and Fig. 4). The worst break is the stuck output at the rail; the SOA is derated to the case temperature an
unheatsinked TO-220 reaches at 70 C ambient (5.1 A rms through one FET: 0.13 W x 62 C/W, Tc about 78 C: 80 C used) by TI SLUAAO2
(March 2023) eq. 1, I(Tc) = I(25 C) (TJmax - Tc) / (TJmax - 25 C).

| part (data sheet) | VGS(th) / VGS max | RDS(on) at the VOM1271's least drive, the pair hot | SOA at the worst break | verdict |
|---|---|---|---|---|
| Infineon IRLB4030PbF (rev. 2.1, 2026-08-12) | 1.0-2.5 V / +/-16 V | 13.3 mOhm (100 C), -0.018 dB | Fig. 8: about 3 A at 26.7 V, 1.7 ms, Tc 25 C; 1.9 A at Tc 80 C against 2.25 A | fails the SOA |
| Infineon ISC035N10NM5LF2, OptiMOS 5 Linear FET 2 (rev. 2.3, 2025-11-07) | 2.8-3.5 V / +/-20 V | not specified under VGS 7 V; Diagram 8 about 10 A at VGS 5 V, Diagram 9 steep below 7 V: at 5.25 V it would carry the 5 A peak near saturation | Diagram 4: ample | fails the gate drive |
| Littelfuse IXTP64N10L2, L2 linear (DS100557A, from the maker's listing; the PDF could not be fetched) | 2.5-4.5 V | 32 mOhm max at 10 V (64 for the pair, before the low drive) | linear-rated | fails the gate drive and RDS(on) |
| Infineon IRL2910PbF, planar logic (PD-94993) | 1.0-2.0 V / +/-16 V | 30 mOhm max at 5 V: 60 for the pair at 25 C, about 100 hot, -0.13 dB | planar | fails the 50 mOhm / 0.1 dB limit |
| Infineon IRL540NPbF, planar logic | 1.0-2.0 V / +/-16 V | 53 mOhm max at 5 V | planar | fails worse |
| Nexperia PSMN7R8-100PSE (improved SOA) | | | | end of life; the data sheet could not be fetched (403): not assessed |
| **TI CSD19536KCS** (SLPS485C, Jan 2014, rev. May 2024) | 2.1-3.2 V / +/-20 V | **9.9 mOhm** max (100 C ambient, VGS 5.25 V, VGS(th) at its maximum moved along Fig. 4-6), **-0.013 dB** | Fig. 4-10 at 26.7 V, Tc 25 C: 30 A (1 ms), 10.8 A (10 ms), 5.5 A (DC); at the break, Tc 80 C: margin **3.1** or more | **chosen** |

The CSD19536KCS is a large-die trench part, not a linear-rated one; TI draws its SOA lines from measured thermal-runaway failures,
derated 30-40 % (TI SSZTCR5, May 2015), which is why it holds where the IRLB4030 does not. Its RDS(on) is specified at VGS 6 V (3.2
mOhm max, 25 C; Fig. 4-7 flat from about 5 V); below 6 V the fitted card carries it down (spk_switch.rds_max: the 6 V maximum x Fig.
4-8 at TJ x the card's rise from the 6 V overdrive to the actual one, VGS(th) at its 3.2 V maximum): the pair is 4.7 / 6.6 / 8.3 / 9.9
mOhm at -40 / 25 / 70 / 100 C ambient, damping factor at Re 640 -> 322, level -0.013 dB at most. It becomes audible nowhere near this:
the family's limit, 50 mOhm, is -0.07 dB, and 0.1 dB is 74 mOhm. VGS stays inside +/-20 V (11.49 V at most at 15.1 mA, 11.55 V at 17
mA) and the overdrive over VGS(th) max is 2.1 V or more at the worst corner. No vendor SPICE card is used: a VDMOS card is fitted to
Fig. 4-3 (transfer), Fig. 4-5 (capacitances), Fig. 4-7 and Fig. 4-9 (spk_switch.models() lists the fit's points), with VGS(th) 2.1 /
2.5 / 3.2 V corners.

**The soft gate: RGX 30k, CGX 1 uF (film).** On the block's testbench (spk_switch_check.py check 6; the speaker model, the amp's 10
mOhm, LED 15.1 mA; corners: typical, and VGS(th) 2.1 / 3.2 V with the VOM1271 at its minimum at 70 C):

| | 15k / 1 uF (typical) | **30k / 1 uF** | 47k / 1 uF (typical, VGS(th) 2.1 / 3.2 V) | 100k / 0.33 uF | 300k / 0.1 uF |
|---|---|---|---|---|---|
| opening step, x the standing DC (10 / 31 mV) | 1.51-1.61 | **1.17-1.45** | 0.95-1.32 | 1.10-1.40 | 1.09-1.39 |
| closing step, x the standing DC | 0.32-0.43 | **0.11-0.40** | | 0.37-0.68 | 0.61-0.78 |
| stuck at 32.5 V: least SOA margin (every point held for the whole event), Tc 80 C | 6.7 | **3.1** | 2.5 | 2.6 | 2.2 |
| stuck at 20 V: the same | 21 | **10.0** | | 8.5 | 7.3 |
| closing while playing: the channel's power above 10 % of its peak for, least margin | | **18-59 ms, 4.7** (29.5 V peak) | | 5-19 ms, 18.6 (20 V peak) | 3-8 ms, 27 (20 V peak) |

30k / 1 uF is the softest closing (the power-on step) and the best SOA of the candidates that also bring the opening step under 1.5 x;
15k keeps more SOA margin but steps 1.5-1.6 x on opening. With 1 uF the closing is slow (LED on -> VGS 4.5 V in 203 ms typical, 643 ms
at the VOM1271's least ISC; 140 ms from VGS 1.0 V in the whole amp): it can only happen at the end of the power-up sequence, after the
mute has let go, and if the guitar is being played then the switch fades the speaker in over 18-59 ms of channel power at 4.7 times
inside the SOA. CGX must be film: an X7R's 1 uF loses much of its value at the 8-11 V of gate bias.

**The order by construction.** The switch's own path keeps closing it at the BZX79C18's threshold (prt 19.2 V, 2.51 s), with the amp
still muted: since the mirror half (below) the mute lets go only once the switch has closed. Opening is taken off prt altogether: - **The veto QMV** (MMBT5551) shorts the Darlington's base whenever the
LM3886 is muted, read at the mute's own output, pin 8. Unmuted, pin 8 sources its current and sits 2.6 V below ground (SNAS091C: RM <=
(|VEE| - 2.6 V) / I8): through RMV2 (100k) that holds QMV's base at -0.5 V. Muted, pin 8 carries nothing and the J177 holds it within
0.3 V of ground: RMV1 (866k from the 18 V supply) turns QMV on (base 11 uA, 0.9 mA at hFE 80 against the 0.2 mA it sinks). It turns on
only once pin 8 has risen about 1.1 V above its sourcing level, i.e. once pin 8's current, and with it the LM3886's gain, is gone; it
stays off with pin 8 as high as -1.5 V while sourcing. Its divider adds 21 uA through pin 8: 0.80 mA at rest, 0.71 mA at -10 % mains
(0.5 mA unmutes). DMV / CMV (1N4148, 10 uF) hold its supply up: at a power-off at full power the reservoirs fall under the 18 V
regulator within 30 ms and the J177 mutes 110 ms later, with the 18 V supply down to 7 V, too little to turn QMV on through the
divider (without the hold-up the switch opened 110 ms after the mute instead of 20 ms; still muted). - **The latch QH** (MMBT5401, BF
50 card: its data sheet's minimum gain): once the switch has closed (the Darlington's collector low), QH feeds the Darlington's base
from prt through 330k past the BZX79C18, so the falling prt cannot open the switch at the zener's threshold; only the veto does.
Without the veto it lets go at prt 6.3 V (measured: `noveto=1`), far under the mute's (-60 dB at prt 12.4 V): every opening is with
the amp muted, the backstop's too. The backstop is the one part still ordered by thresholds: it lags the mute by prt's dump from 12.4
to 6.3 V, 20 ms (and by 110 ms in a power-off at full power), and the J177 must answer faster than that. That is also why the mute
cannot be slowed (a 47 nF from the J177's gate to ground, tried: the latch then let go 20 ms before the mute, and the mute itself
stayed as steep, 0.5 ms from half gain to -60 dB, since Fig. 44's attenuation covers 60 dB within one decade of pin-8 current). DH
(1N4148) keeps the open switch's collector, the + reservoir, off QH's base-emitter junction (VEBO 5 V). With the latch's 55 uA prt
rests at 19.34 V (20.04 V before). - Every opening cause passes through the mute: mains loss and a DC fault dump prt (Q_A), the J177
mutes, the veto opens the switch. While the mirror half's hold keeps the veto off (from the switch's command to close until about
0.6 s after the un-mute) the latch's backstop orders an opening alone, by the same two thresholds on one node. A dead pin-8 circuit
leaves the latch's backstop at prt 6.3 V.

**Whole amp, b4795fd** (before the mirror half and the dropout recovery below; their own tables are there). (`power_thump.py` on the
real supply, every part above in the netlist; `power_order.py` reads the runs). Playing: a 1.5
V, 220 Hz sine at Volume / Master 10 from 3 s (19.7 V peak, 18.6 V rms at the speaker, the most this amp makes: 43 W as V^2 / 8), and the strummed chord
(chord=3:3). Times in s; "mute" is the LM3886's gain under 0.5 / under -60 dB; "VGS" the switch's gates through 4.5 V / 1.0 V; the
gain when VGS passes 2.0 V (under VGS(th) min) is the mute's at the opening:

| run | mute half gain | mute -60 dB | VGS < 4.5 V | VGS < 1.0 V | 4.5 -> 1.0 V, ms | gain at VGS 2.0 V | mute lets go again | VGS > 4.5 V again | mute changes |
|---|---|---|---|---|---|---|---|---|---|
| power-on, then power-off at 6 s (defaults, idle) | 6.123 | 6.123 | 6.144 | 6.190 | 46 | 1.8e-06 | - | - | 1 |
| the same, Volume / Master / Sag / Clip 10 (idle) | 6.123 | 6.124 | 6.144 | 6.190 | 46 | 1.8e-06 | - | - | 1 |
| power-off at 6 s, playing (sine) | 6.093 | 6.152 | 6.172 | 6.218 | 46 | 1.8e-06 | - | - | 1 |
| power-off at 6 s, playing (chord) | 6.106 | 6.149 | 6.168 | 6.215 | 46 | 1.8e-06 | - | - | 1 |
| dropout 5 cycles at 6 s, playing | - | - | - | - | - | - | - | - | 0 |
| dropout 7 cycles, playing | 6.093 | - | - | - | - | - | 6.118 | - | 2 |
| dropout 10 cycles, playing | 6.093 | 6.152 | 6.172 | 6.218 | 46 | 1.8e-06 | 6.294 | - | 9 |
| dropout 25 cycles, playing | 6.093 | 6.152 | 6.172 | 6.218 | 46 | 1.8e-06 | 7.634 | - | 7 |
| dropout 5 cycles at 6 s, idle | - | - | - | - | - | - | - | - | 0 |
| dropout 7 cycles, idle | - | - | - | - | - | - | - | - | 0 |
| dropout 10 cycles, idle | 6.123 | 6.123 | 6.144 | 6.190 | 46 | 1.8e-06 | 7.369 | 8.755 | 2 |
| dropout 25 cycles, idle | 6.123 | 6.123 | 6.144 | 6.190 | 46 | 1.8e-06 | 7.634 | 9.020 | 2 |
| dropout 10 cycles at 4 s, idle, hot knobs | 4.123 | 4.124 | 4.144 | 4.190 | 46 | 1.8e-06 | 5.367 | 6.753 | 2 |
| dropout 1 s at 4 s, idle, hot knobs | 4.123 | 4.124 | 4.144 | 4.190 | 46 | 1.8e-06 | 6.216 | 7.602 | 2 |
| mains off 2 s at 4 s, then on | 4.123 | 4.124 | 4.144 | 4.190 | 46 | 1.8e-06 | 7.215 | 8.601 | 2 |
| mains off 5 s, then on | 4.123 | 4.124 | 4.144 | 4.190 | 46 | 1.8e-06 | 10.219 | 11.605 | 2 |
| mains off 10 s, then on | 4.123 | 4.124 | 4.144 | 4.190 | 46 | 1.8e-06 | 15.220 | 16.606 | 2 |
| output stuck at +20 V at 4 s | 4.075 | 4.075 | 4.095 | 4.141 | 46 | 1.8e-06 | - | - | 1 |
| output stuck at +32.5 V at 4 s | 4.055 | 4.055 | 4.075 | 4.121 | 46 | 1.8e-06 | - | - | 1 |
| power-off, J177 VGS(off) 0.8 V | 6.125 | 6.125 | 6.145 | 6.191 | 46 | 1.8e-06 | - | - | 1 |
| power-off, J177 VGS(off) 2.5 V | 6.121 | 6.121 | 6.141 | 6.187 | 46 | 1.8e-06 | - | - | 1 |
| power-off, MMBT5551 hFE 80 | 6.145 | 6.146 | 6.166 | 6.212 | 46 | 1.8e-06 | - | - | 1 |
| power-off, the veto removed (latch backstop) | 6.123 | 6.123 | 6.164 | 6.210 | 46 | 1.8e-06 | - | - | 1 |
| power-off playing, the veto removed | 6.093 | 6.152 | 6.264 | 6.310 | 46 | 1.8e-06 | - | - | 1 |

**The bar** (every power event: the band-passed speaker peak no more than 20 dB over the amp's idle hiss at the speaker, A-weighted,
at the defaults: -61.24 dBV(A), 0.867 mV, at Drive 0 (the table at the head of this file), + 20 dB: 8.67 mV; the own figure for
power_thump.py was not on fix05 when this ran. Idle runs only: playing runs carry the note itself):

| run | window | band-passed speaker peak, mV | at, s | against the bar, dB |
|---|---|---|---|---|
| power-on, then power-off at 6 s (defaults, idle) | power-on | 1.585 | 2.604 | -14.8 |
| power-on, then power-off at 6 s (defaults, idle) | event and after | 2.231 | 6.124 | -11.8 |
| the same, Volume / Master / Sag / Clip 10 (idle) | power-on | 7.859 | 2.610 | -0.9 |
| the same, Volume / Master / Sag / Clip 10 (idle) | event and after | 9.473 | 6.124 | +0.8 |
| dropout 5 cycles at 6 s, idle | event and after | 0.000 | 6.092 | -112.1 |
| dropout 7 cycles, idle | event and after | 0.008 | 6.125 | -60.5 |
| dropout 10 cycles, idle | event and after | 2.231 | 6.124 | -11.8 |
| dropout 25 cycles, idle | event and after | 2.231 | 6.124 | -11.8 |
| dropout 10 cycles at 4 s, idle, hot knobs | event and after | 13.972 | 4.124 | +4.1 |
| dropout 1 s at 4 s, idle, hot knobs | event and after | 13.972 | 4.124 | +4.1 |
| mains off 2 s at 4 s, then on | event and after | 3.283 | 4.124 | -8.4 |
| mains off 5 s, then on | event and after | 3.283 | 4.124 | -8.4 |
| mains off 10 s, then on | event and after | 3.283 | 4.124 | -8.4 |
| power-off, J177 VGS(off) 0.8 V | event and after | 1.288 | 6.125 | -16.6 |
| power-off, J177 VGS(off) 2.5 V | event and after | 2.539 | 6.121 | -10.7 |
| power-off, MMBT5551 hFE 80 | event and after | 2.132 | 6.146 | -12.2 |
| power-off, the veto removed (latch backstop) | event and after | 2.231 | 6.124 | -11.8 |

**What the bar asks of the standing DC.** The model's muted LM3886 has exactly 0 V at its output, so with the switch opening only
after the mute the opening step does not exist in the model; the event the speaker sees at a power-off is the mute itself, its 2 ms
fall taking the standing DC away (0.97 x it, band-passed). A real muted LM3886's output DC is not specified (SNAS091C). Per event, the
standing DC each tolerates under the bar: the mute at power-off / dropout / DC trip 8.9 mV (0.97 x); the closing at power-on 21 mV
(0.40 x at most); an opening with DC left on a muted output 6.0 mV (1.45 x at most). Over 0-50 C ambient the factors move inside the
corners above (the VOM1271 at 70 C and both VGS(th) ends).

**The early event at the hottest knobs (b4795fd: over the bar; now passes).** b4795fd's mute let go 1.3 s after power-up, with the
reference still settling (the model's standing DC 19 mV at 2.6 s, 14 mV at 4 s), and the mute took it away at 0.97 x: +0.8 / +4.1 dB
over the bar. With the mirror half the fast start tracks drain 2 until 0.9 s before the un-mute (4.9 s) and the model's standing DC
at the un-mute is 0.004 mV: every event at Volume / Master / Sag / Clip 10 now passes by 45 dB or more (the table below). The pair's
own standing DC on real parts (pairdc 98e7ad5: +10.9 / +3.2 / +1.5 mV at the early events) is the figure; the speaker meets it
at the un-mute (4.9 s, through the mute's 8 ms ramp) rather than at 2.6 s.

**A standing DC that survives the mute** (a forced output DC, fault=0.5:V, V / M / D / Sag / Clip 10, power-off at 6 s): the switch
then breaks it as it opens. +10 mV: 13.45 mV band-passed (1.35 x; raw 10.7 mV), FAIL +3.8 dB; +31 mV: 43.7 mV (1.41 x; raw 35.0
mV), FAIL +14.1 dB; at the closing 0.39-0.43 x (+31 mV: 13.3 mV, FAIL +3.7 dB). So a DC left on a muted output must stay under 6.2 mV
at an opening and 20 mV at a closing; a DC from the pair, which the mute removes first, under 8.9 mV. The order held in both runs
(gain 1.8e-6 when VGS passes 2 V).

#### The mirror half (softsw follow-up, 2026-12-15)

*(combo-ss, merging softsw 82d26a9: the four sections from here to "Voice-coil heat" were measured on softsw's tree, drain 1's 10 s
reference with its fast start. On the combined pairdc + softsw tree the common-mode reference has no fast start, so QFS is gone and
RHH2 is 1M (tau 1.87 s, the hold 4.0-5.6x the slowest closing); and since "The loop-closed mute" below, the mute is B3 and the
LM3886's pin 8 no longer sequences anything, so JMU, JMH / QMG and the veto's reading of pin 8 are gone too. Where these sections and
that one disagree, that one holds; these are kept as the record of how the order was built.)*

The rule has a mirror: the mute never begins to release unless the switch has closed. b4795fd's order rested on two time constants
(the mute let go at the BZX79C12's threshold, 1.2 s before the switch's own); a closing slowed to 643 ms (the VOM1271's least ISC)
or a dropout that restarted prt could put the un-mute before the switch was closed. Now both halves are by construction:

- **The hold** (supply.protection(): CHH 6.8 uF film, 10 %) charges through RHH1 100k and DHH from the VOM1271 LED's anode, which sits
  at the + reservoir whenever the switch is commanded open and at about 2 V once the LED conducts (nothing passes through the LED
  itself: the VOM1271's turn-off circuit needs it at zero). Once the switch is commanded closed it runs down (tau 1.68 s) through
  RHH2 2.2M and four MMBT5551 base dividers, which let go in this order on the one falling node: QFS (1M / 62k) the reference's fast
  start, which tracks drain 2 until then; QB3 (1M / 82k) the pair's input shunts (B3, below); QMG (1M / 150k) a second J177 on pin 8
  (JMH, gate 1M with CMH 1 uF: an 8 ms un-mute); QVI (1M / 220k) the veto, held off so that the switch can close with the amp muted.
  While QVI holds the veto off (until about 0.6 s after the un-mute) the latch's backstop orders any opening (prt 6.3 V against the
  mute's 12.4 V on one node): a fault 0.18 s after the un-mute opens 20 ms behind the mute (the fault table below), a dropout there
  with the gain 1.8e-6 when VGS passes 2 V.
- **Its margin.** spk_switch_check.py check 7 (the hold on the amp's own drive and the block's switch): the slowest closing, LED on ->
  VGS 4.5 V, 568 ms at the worst corner (VGS(th) 2.1 or 3.2 V, the VOM1271 least at 70 C; 180 ms typical); the un-mute begins
  2026-2810 ms after LED on over CHH +/-10 %, mains +/-10 % and MMBT5551 hFE 80: 3.6-4.9 x the slowest closing. In every corner the
  fast start lets go, then the J113s are off, then the un-mute begins and completes, then the veto is armed (170 ms or more after the
  un-mute completes at the J177's worst VGS(off) 2.5 V). Whole amp: 1.84 s from VGS 4.5 V to the un-mute at the worst switch
  corner, 2.23 s typical.

#### Dropout recovery (softsw follow-up)

The rule: after any interruption long enough to mute, the amp comes back by the power-on sequence and no other way, once,
with nothing cycling; the fast start may act only from a known state.

- **(A) the dump latch** (accepted in principle): QL (MMBT5401) reads Q_A's current on RQAC (now 470 ohm) and through RLC 1M turns
  on QLS (MMBT5551), which takes Q_B's base current as the DC detector does, so the dump completes, regenerative, down to prt about 2
  V. QLE (MMBT5551, emitter on pin 8) holds QLS off while pin 8 sources: only a dump that has muted the amp can latch, and a dip the
  amp rides through cannot. Its own states: latched at power-on (QLS's base forced high, `latchf=on`): the switch never closes and
  the amp never un-mutes (speaker 0.001 mV: safe); a 5-cycle dip: not latched, ridden through with the switch closed (idle 2.8e-5
  mV); a 7-cycle dip: not latched (the LM3886 self-mutes 27 ms at full power; the switch stays closed). Stuck off (QLS open) is
  b4795fd's behaviour, the cycling below.
- **(B) the fast start from a known state.** Three options, each with (A) in, 10 / 25 / 50-cycle dropouts at full power (1.5 V 220 Hz
  at Volume / Master 10, stopping 3 s after the mains returns) and idle:

| option | idle 10 / 25 / 50 | playing 10 / 25 / 50 | hiss / THD in normal use | parts |
|---|---|---|---|---|
| B1: the fast start on drain 2's average (RSW 100k) | pass (-48.5 / -17.4 / -11.9 dB) | the mute cycles: re-engaged at 7.61 / 7.94 / 8.35 s, FAIL | unchanged | none (a resistor value) |
| B1 with RSW 1M | 25 cycles +21.6 dB, FAIL | the DC detector trips in normal play at 3.36 s, FAIL | | |
| B2: the pair's loop held defined while muted (the fast start let go after the mute) | pass (power-off 3.83 mV) | the detector trips in normal play at 3.58 s; dropout events 0.79-0.83 V, FAIL | | a zener |
| **B3: J113 shunts at d3b and mw, gated from the hold** | **pass (-46.0 / -44.7 / -45.9 dB)** | **pass, one mute and one release each (-20.3 / -23.0 / -22.8 dB after the note stops)** | **hiss -57.982 dBV(A) with and without (0.000 dB); gain within 0.0001 dB; THD below** | **J113 x2, TCET1100, MMBT5401, MMBT5551, 1M x3, 82k, 100k, 220k, 2.2k, 220 nF** |

  Only B3 passes, so it wins although it adds to the signal path (its off state costs nothing measurable). Depth with both on: -66.6
  to -66.9 dB (125 Hz-4 kHz; 100 ohm J113s against the 4.7k each side). Its engage comes after an opening, with the amp muted; its
  release 0.9 s before the un-mute, with the fast start already let go: what the music left on C4 / C5 while the shunts were on
  settles in the pair under the mute (a 10-cycle dropout at full power: drain 2 kicked 30 mV, back within 1 mV in 0.8 s). The hold
  without B3 (`nob3=1`): the un-mute after a playing 10-cycle dropout 14.1 mV, FAIL +4.2 dB.
  B3's off-state cost (b3cost.py: the netlist with and without JB3A / JB3B / RB3G / CB3G, ideal supply): hiss at the clean
  defaults -57.982 dBV(A) both, at Drive 10 (Master 9.5) -50.150 both; THD at 220 Hz, 0.05 / 0.5 V in: -40.90 / -19.07 dB both
  (clean), -31.79 / -9.76 dB both (Drive 10); the difference residual -92 to -95 dB re the signal.

**Both halves in one table** (`power_thump.py` on the real supply, the circuit of this commit; "playing" stops 3 s after the mains
returns, or plays to the end; "worst switch" is VGS(th) 3.2 V with the VOM1271 at its least, `swc=worst`). Opening: the mute at
-60 dB, VGS through 4.5 V, the gain when VGS passes 2.0 V. Closing: LED on, VGS through 4.5 V, the un-mute's start (gain over -60
dB) and its lead over the closing. The band-passed speaker peak (idle runs: from the event; playing: after the note stops) against
the bar, 8.67 mV:

| run | mute -60 dB | VGS < 4.5 V | gain at VGS 2.0 V | LED on (close) | VGS > 4.5 V | un-mute begins | un-mute - VGS 4.5 V, ms | mutes / releases after T0 | band-passed peak, mV (dB re bar) |
|---|---|---|---|---|---|---|---|---|---|
| power-on, idle, defaults | - | - | - | 2.4910 | 2.6913 | 4.9220 | 2231 | 1 / 1 | 0.043 (-46.0) |
| power-on, worst switch corner | - | - | - | 2.4910 | 3.0817 | 4.9220 | 1840 | 1 / 1 | 0.043 (-46.0) |
| power-on, hot knobs | - | - | - | 2.4908 | 2.6912 | 4.9218 | 2231 | 1 / 1 | 0.044 (-45.8) |
| power-on, MMBT5551 hFE 80 | - | - | - | 2.4941 | 2.6991 | 4.8887 | 2190 | 1 / 1 | 0.041 (-46.5) |
| power-off at 6 s, idle | 6.1235 | 6.1436 | 1.8e-06 | - | - | - | - | 1 / 0 | 0.024 (-51.2) |
| power-off, hot knobs | 6.1235 | 6.1436 | 1.8e-06 | - | - | - | - | 1 / 0 | 0.024 (-51.2) |
| dropout 5 cycles, idle | - | - | - | - | - | - | - | 0 / 0 | 0.000 (-109.9) |
| dropout 5 cycles, playing | - | - | - | - | - | - | - | 0 / 0 | playing to the end |
| dropout 7 cycles, idle | - | - | - | - | - | - | - | 0 / 0 | 0.008 (-60.5) |
| dropout 7 cycles, playing | - | - | - | - | - | - | - | 1 / 1 | playing to the end |
| dropout 10 cycles, idle | 6.1235 | 6.1436 | 1.8e-06 | 8.5307 | 8.7311 | 10.9629 | 2232 | 1 / 1 | 0.043 (-46.0) |
| dropout 10, idle, worst switch | 6.1235 | 6.1342 | 1.8e-06 | 8.5307 | 9.1214 | 10.9629 | 1841 | 1 / 1 | 0.043 (-46.0) |
| dropout 10 cycles, playing | 6.1514 | 6.1714 | 1.8e-06 | 8.4914 | 8.6917 | 10.9222 | 2230 | 1 / 1 | 0.840 (-20.3) |
| dropout 10, playing, worst switch | 6.1514 | 6.1622 | 1.8e-06 | 8.4914 | 9.0820 | 10.9222 | 1840 | 1 / 1 | 0.839 (-20.3) |
| dropout 10, playing throughout | 6.1514 | 6.1714 | 1.8e-06 | 8.4914 | 8.6917 | 10.9222 | 2230 | 1 / 1 | playing to the end |
| dropout 10, playing, 0.18 s after the un-mute (veto held off) | 5.2525 | 5.3018 | 1.8e-06 | 7.5917 | 7.7920 | 10.0231 | 2231 | 1 / 1 | 0.836 (-20.3) |
| dropout 25 cycles, idle | 6.1235 | 6.1436 | 1.8e-06 | 8.8246 | 9.0249 | 11.2593 | 2234 | 1 / 1 | 0.050 (-44.7) |
| dropout 25 cycles, playing | 6.1514 | 6.1714 | 1.8e-06 | 8.8256 | 9.0258 | 11.2584 | 2233 | 1 / 1 | 0.613 (-23.0) |
| dropout 50 cycles, idle | 6.1235 | 6.1436 | 1.8e-06 | 9.2446 | 9.4447 | 11.6788 | 2234 | 1 / 1 | 0.044 (-45.9) |
| dropout 50, idle, worst switch | 6.1235 | 6.1342 | 1.8e-06 | 9.2446 | 9.8350 | 11.6788 | 1844 | 1 / 1 | 0.044 (-45.9) |
| dropout 50 cycles, playing | 6.1514 | 6.1714 | 1.8e-06 | 9.2427 | 9.4430 | 11.6753 | 2232 | 1 / 1 | 0.627 (-22.8) |
| dropout 10, playing, without B3 | 6.0390 | 6.0815 | 1.8e-06 | 8.5713 | 8.7718 | 11.8212 | 3049 | 1 / 1 | 14.079 (+4.2) |
| latch stuck on, power-on | - | - | - | - | - | - | - | 0 / 0 | 0.001 (-83.1) |

Every interruption that mutes ends in one opening (muted), one closing and one un-mute; nothing cycles, playing or idle.

#### The SOA basis and the bench check (softsw follow-up)

The CSD19536KCS carries the stuck output's linear break on its published SOA, not on a linear rating. TI's basis for that SOA: its lines
are drawn from measured thermal-runaway failures at each pulse width, then derated 30-40 % (TI SSZTCR5, "Understanding MOSFET data sheets,
part 2: safe operating area (SOA) graph", May 2015), and TI's own method for judging a non-square event against them is an equivalent
square pulse of the event's energy at its peak power, with the SOA derated to the case temperature by eq. 1 (TI SLUAAO2, "Using
MOSFET Safe Operating Area for Hot-Swap and Load-Switch Applications", March 2023, sections 2 and 7). Both checks, on the whole amp at
a 32.5 V stuck output with the veto armed (the TVS's share taken out of the switch's current; Fig. 4-10 derated to Tc 80 C):

| event | FETs' energy, mJ | peak, W | every point held for the event's width: least margin | SLUAAO2 sec. 7 equivalent square: width, margin | TVS: worst window against Fig. 1 at 70 C |
|---|---|---|---|---|---|
| stuck at +32.5 V, veto armed (whole amp) | 155 | 62.6 | 3.9 | 2.48 ms, 5.2 | 68 W over 3.6 ms, 33 % |
| stuck at +32.5 V, 0.18 s after the un-mute (veto held off, the latch's backstop) | 158 | 62.6 | 3.9 | 2.52 ms, 5.1 | 33 % |
| stuck at +32.5 V, block, worst corner (VGS(th) 3.2 V, VOM1271 least at 70 C; blk.py) | 151 | 61.5 | 4.2 | 2.46 ms, 5.4 | 255 mJ |
| stuck at +20 V, block, worst corner | 62 | 23.0 | 13.3 | 2.68 ms, 17.2 | 0.9 mJ |
| stuck at +32.5 V, the fault-only fast opening (not adopted) | 13 | 198 | 9.7 | 0.07 ms, 9.7 | 87 W over 3.6 ms, 42 % |

The block's own corners (spk_switch_check.py check 6: VGS(th) 2.1 / 3.2 V, the VOM1271 at its least at 70 C) give 3.1 or more by the
stricter method. A model of the SOA is still a model: before the switch is built into an amp, a single-shot stuck-fault opening on
sample parts at the worst rail.

**Bench check (each amp, before its first build; parts from the production lot).**
1. Fixture: the switch block as built (both CSD19536KCS unheatsinked in free air, as mounted, the soft gate RGX / CGX, the VOM1271 at
   its LED resistor, the SMBJ across the pair), a heated plate or oven holding the cases at 80 C (a thermocouple on one tab).
2. Source: a bench supply at the amp's rail at +10 % mains with no load (UH-20 32.5 V; the family's worst, Hanwell, 38 V) with 10 mF
   or more across it, so it holds the rail through the event; then the amp's own speaker (or a dummy with its Re and Le, 6.4 ohm / 0.6
   mH for UH-20) in series with the switch.
3. Shot: close the switch (LED on), wait 2 s, then step the LED off. Capture VDS across the pair and the switch current (a current
   probe or 10 mOhm shunt), 2 MS/s or faster, 50 ms. Compute the energy, the peak power and the width above 10 % of the peak, and
   compare them with the simulated event above (within 30 %).
4. Five or more parts, three shots each, 60 s apart (the case back at 80 C).
5. Before and after, per part: IDSS at VDS 80 V (data sheet limit 1 uA at 25 C), RDS(on) at VGS 6 V and 10 A (3.2 mOhm max at 25 C),
   VGS(th) at 250 uA (2.1-3.2 V). Pass: every shot survives and no parameter moves by more than 10 % (IDSS: stays under its limit).
6. Margin shot: the same with a 4 ohm resistive load instead of the speaker (about 1.6 times the current), one shot per part: it
   must survive too; it measures the margin the model claims, not a use case.
7. (2026-12-16, P1) The controlled opening's time: LED off -> switch current under 10 % into the speaker at the amp's rail,
   at 25 C and with the cases at 80 C; the simulation gives 21.2 ms typical, 23.3 ms at CGX + 10 % (the slowest corner, the figure
   P1's main thresholds are placed on: 1.25 x it to the LM3886's 10 V a side, 2.0 x at the low corner). Pass: under 23.3 ms; over it,
   re-place MP / MM from the 4a table (DESIGN "P1, the rail-level mute").

#### Voice-coil heat at a DC fault (softsw follow-up: to be ruled)

The criterion (lead): the coil's steady temperature at full continuous power into the lightest intended speaker, plus the fault's rise,
against the coil's rated limit, 25 K or more of margin.

- **What this amp makes.** Rated power 24 W at the onset of clipping (19.7 V pk sine into 8 ohm); up to 43 W fully driven (18.6 V
  rms clipped, Volume / Master 10, a 220 Hz sine; 36.4 W in the model's Re; at the setting searched for in "132 V dissipation" 37.6 W); speaker 60 W or more. A coil heats with the fully driven
  figure: for its coil this is a 43 W amp, not a 24 W one.
- **What a meter reads (2026-12-24; the engine with its supply, 120 V, Sag 0, a plain 8 ohm resistor).** Volume 7, Master 10, Treble 0, Middle 7, Bass 5, Presence 5, Drive and Clip 0, the cleanest of
  135 settings and frequencies tried: 1 % distortion at 3.1 / 2.6 / 2.8 W, 3 % at 12 / 11 / 12 W, 10 % at 18 / 18 / 19 W (110 / 440 / 1000 Hz). There is no sharp onset: the long-tailed pair bends early.
  The most it gives: 34.3 W into the resistor (660 Hz) and 37.6 W into the speaker (440 Hz), at the settings of "132 V dissipation".
- **Coil limits.** Makers who state a coil temperature: Selenium 6W4P (32 mm copper on
  polyimide) 250 C maximum operating, its thermal figure 2.50 C/W defined as maximum temperature over maximum power (AES 100 W);
  Selenium 8W4P 200 C; Selenium 10PW3 (46 mm, Kapton) 275 C, 1.83 C/W; Selenium 15SW14A 170 C. Insulation classes B / F / H 150 /
  185 / 220 C (R. Elliott, ESP, "Power handling vs efficiency"). Published measurements of coil thermal resistance: Klippel, "Nonlinear
  modeling of the heat transfer in loudspeakers", JAES 52(1/2), 2004, Table 1: coil 4.6-7.5 K/W per watt in Re, Table 2 (driver A):
  coil 5.9 K/W plus magnet 4.1 K/W, the coil's capacity 3.6 Ws/K, which is its copper's mass times copper's specific heat (9.7 g),
  so a fault of tens of ms heats the copper adiabatically (its time constant about 21 s).
- **Steady temperature.** Taking a speaker's rating as the power that brings its coil to its limit (Selenium's definition):
  T = Tamb + (Tmax - Tamb) x Pamp / Prated. At this amp's 43 W a 25 W speaker would sit at 328 C (Tmax 200) and a 35 W one at 241 C,
  with no fault at all.
- **The fault's rise.** The whole-amp runs' speaker voltage into the coil model (vc2.py: the coil's copper, Re rising 0.393 %/K), at
  32.5 V, for two coil sizes: a 1-inch coil (1.39 g of copper, 0.534 J/K) and a 32 mm one (2.94 g), the copper of two 10-inch guitar
  speakers' published coils (the masses only; neither speaker is a suggestion, both are rated under this amp's power):

  | event (32.5 V stuck at the output) | 1-inch coil rise from 20 / 175 / 225 C, K | 32 mm coil, K | least rating, Tmax 200 C | least rating, Tmax 250 C |
  |---|---|---|---|---|
  | no fault | - | - | 50.5 W | 48.7 W |
  | fix05's abrupt switch (opens 39 ms after the fault) | 11.0 / 7.1 / 6.3 | 5.8 / 3.7 / 3.3 | 53.0 W | 50.5 W |
  | soft, veto armed (current under 10 % at 88 ms) | 23.1 / 14.8 / 13.3 | 12.3 / 7.8 / 7.0 | 56.1 W | 52.6 W |
  | soft, veto held off (107 ms) | 28.3 / 18.2 / 16.4 | 15.1 / 9.6 / 8.6 | 57.5 W | 53.6 W |
  | fault-only fast opening (37 ms) | 10.5 / 6.7 / 6.0 | 5.5 / 3.5 / 3.1 | 52.9 W | 50.4 W |

  "Least rating" is the smallest Prated that keeps 25 K: Prated >= Pamp / (1 - (25 + rise) / (Tmax - Tamb)), Tamb 25 C, the rise the
  1-inch coil's from 175 C. The opening's speed moves it by 3-7 W; the amp's own power sets it: about 50 W with any protection.
- **Ruling (lead, 2026-12-15): the speaker is rated 60 W or more.** Power, in this order wherever it is given (README, BOM, panel):
  rated power 24 W at the onset of clipping (19.7 V pk sine into 8 ohm); up to 43 W fully driven (18.6 V rms clipped); speaker 60 W
  or more. The fully driven figure is what heats a coil, so it sets the minimum: the table's worst row needs 57.5 W at Tmax 200 C
  (53.6 W at 250 C), and 60 W keeps the 25 K with every protection here. The figures: Volume / Master 10 with a 1.5 V 220 Hz sine at
  the input puts 18.6 V rms on the speaker (clipped, 19.7 V peak), 43 W as a rating counts it (V^2 / 8; 36.4 W in the model's Re); a
  sine just at clipping, at that 19.7 V peak, is 13.9 V rms, 24 W into 8 ohm. The panel legend beside the speaker jack (R158, 2026-12-24):
  SPEAKER 8 OR 16 OHM, NOT 4. 24 W RATED, 43 W FULLY DRIVEN INTO 8 OHM; USE A SPEAKER RATED 60 W OR MORE. The rails are unchanged.

**The speaker output with no speaker (2026-12-15).** With the switch open and no speaker, the switch's speaker side was loaded only
by the jacks' 19.1k / 1k divider, and the open switch's capacitance coupled the LM3886's start-up swing into it: the AMP jack read
-39.6 dBFS at power-on (bar: idle hiss + 20 dB, about -75 dBFS). A J113 shunting the divider's 1k leg with B3 (tried, not adopted)
gave -60.3 / -51.2 dBFS (power-on / 2 s dropout). RLD, 470 ohm 2 W (Vishay PR02, doc. 28729: 2 W at 70 C, 500 V), is now fitted
permanently across the output after the switch (lead's ruling): a defined load with no speaker, an open cable or coil, or a worn
shunt contact, 0.74 W at full output, no effect beside 8 ohm. Alone it does not meet the jacks' bar at a dropout: the rows, and the
J113 that does, are in "The loop-closed mute" below.

**Owed: the internal reactive speaker load** on the 12A jack's shunt (the designer's intent, 2026-11-27: with no cabinet plugged, the
power stage and the line-out sound stay the same). Not yet designed; its power rating comes from the 43 W fully driven, with margin.
RLD stays as the backstop. The no-speaker jack rows are to be re-read with the reactive load once it exists.

**The fault-only fast opening** (first costed here as not adopted; it is in the netlist since 0456d9f, supply.py's
`spk_switch.subckt(RAIL_HI, fast=True)`, and every fault row under R3 below is with it). A VO617A-3 (a TCET1100 until 2026-12-23) across CGX, its LED lit from the DC detector's own trip, discharges
the gates directly, bypassing the veto: QD1F / QD2F (MMBT5551, beside QD1 / QD2, emitters and bases shared) sink 47k from QF's base
(MMBT5401, 100k base-emitter), which lights the coupler through 2.7k from the + reservoir (about 10 mA). On a DC fault only: the
detector is the trigger, and the opening comes 15-18 ms before the mute (a stuck output, where the order does not matter).

| ms after the fault (32.5 V) | detector trips | mute -60 dB | LED off | VGS < 4.5 V | current < 10 % | VGS < 1.0 V |
|---|---|---|---|---|---|---|
| soft, veto armed | 34.1 | 55.0 | 55.1 (veto) | 75.1 | 87.7 | 121.2 |
| soft, veto held off (0.18 s after the un-mute) | 34.1 | 55.0 | 74.4 (latch) | 94.4 | 107.0 | 140.5 |
| fault-only fast opening | 34.1 | 52.6 | 33.9 (coupler) | 36.7 | 37.2 | 37.8 |
| fix05's abrupt switch | 34.0 | 54.4 | | 39.0 | about 39 | 39.0 |
| at 20 V, soft, veto armed | 56.2 | 75.2 | 75.3 | 95.4 | 105.3 | 141.5 |

The 121-141 ms is: detection 34 ms (the 4.7k / 220 uF filter to the trip), the mute's landing 21 ms (prt's dump from the trip to the
BZX79C12's threshold), the veto at once or the latch 20 ms later, then the soft gate: 20 ms to the plateau (30k / 1 uF from 8.7 V),
12.6 ms across it to where the current is under 10 %, and 33 ms of tail to VGS 1.0 V with no current left. The coil sees the
current up to 88 / 107 ms.

- Never trips in a non-fault event (the coupler's LED stays under 10 nA in every run): power-up settling (defaults and hot knobs),
  the 10-cycle dropout recovery while playing (with the latch and B3 in), and 20 Hz at full power for 6 s into the speaker and into
  4 ohm + 20 mH, where the detector's node peaks at +0.62 V against its trip at +1.05 V (1.7 x); the fast path adds no trip of its own,
  it acts on the detector's.
- Failure modes: the coupler stuck on (its phototransistor shorted) holds the gates at the source: the switch never closes (safe, no
  sound); stuck off (LED open, QF open): the soft opening's 121 ms, as now.
- Parts: VO617A-3, BC846B x2, BC856B (R146; first drawn with MMBT5551 / MMBT5401), 100k, 47k, 2.7k 0.5 W.
- Its cost against its gain: it brings the fault's rise to the old abrupt switch's (6.7 against 7.1 K from 175 C) and the least
  rating down by 3-5 W; the MOSFETs take 13 mJ instead of 155, the TVS 352 mJ instead of 265 (42 % of its rating instead of 33 %).

**The referenced DC detector (accepted 2026-12-15; in the netlist, supply.protection(), combo-ss 0456d9f).** Replaces RDDC / CDDC and the
one-diode trips, whose threshold rides on a junction (1.39-1.47 x at the worst corner, release note above):

- Filter: out -> RDC1 150k (0.1 %) -> prdc, RDC2 75k (0.1 %) and CDDC 10 uF PET film (KEMET R60, +/-5 %, at 70 C its
  insulation, 2.5M at worst, lifts the thresholds by 2 %) to ground: k = 1/3, 50k, 0.5 s.
- References: two LM4040-2.5 grade B (below; designed on two TL431BC, TI SLVS543S, May 2024, 6.11: Vref 2483-2507 mV, VI(dev)
  16 mV max over 0-70 C, Iref 4 uA max), XDRP from vcc15 through RDRP 1.5k, XDRN with its cathode at 0 and its anode through RDRN
  1.5k to vee15; each divided 27.4k / 10k (0.1 %) to +/-0.668 V, 100 nF on the taps.
- Window: LM393B (TI SLCS005AH, April 2025, 5.5: VIO +/-4 mV over -40..85 C, IB -50 nA over temperature, VCM to (V+) - 2 V; 5.7:
  1 us at 5 mV overdrive) on +/-15 V (XDWA, XDWB), outputs wired on prdt (RDTL 22k and CDTL 1 nF to ground); QDT1 / QDT2 (MMBT5551,
  base at 0, 22k emitters) take Q_B's base and the fast opening's QF.
- Trip +/-2.004 V at the speaker. (**With Master (b), provisional:** the knob-move figures here were measured with level2's Master (b),
  82931a7 / fix05 4cbf5d6, which is under investigation, lead 2026-12-15; they are re-read once its cause is known.) Knob move (l2, raw) and the DIs at everything 10, at the corners (references and dividers at their
  limits, comparator offset and bias, CDDC -5 %, 50 C): 2.31-2.36 x worst. Faults at the slowest corner (CDDC +5 %, the far
  reference limit): 32.5 V 34.4 ms, 20 V 57.0 ms to the comparators' switching (SPICE, vendor cards; analytic 35.3 / 58.7 ms),
  against today's 41.0 / 67.4 ms. Parts 21 against 11; +17 mA on +/-15 V.
- **Model edits** (on TI's cards as downloaded; the repo carries no vendor files, so the edit is the line below, made on the card,
  the original kept beside it in the working copy):
  - TL431 (TI PSpice card, SLVM071B): `E_E27 VREF 0 VALUE { IF(V(11,0)<2.495,V(11,0),2.495) }` became
    `E_E27 VREF 0 VALUE { IF(V(11,6)<2.495,V(11,6),2.495) }`. The vendor line reads REF against global ground, so the card is right
    only with its anode grounded; the sheet defines Vref between REF and the anode (SLVS543S Figure 7-1, the symbol and test
    circuits). With the anode at vee15 + 1.5k the vendor card put the negative reference at -1.97 V; the edit gives -2.495 V.
  - LM2903B (TI PSpice card, slcj016, the LM393B's model): in HPA_COMPHYS `C1 OUT_OUT 0 1e-12` became `1e-9`. The hysteresis
    loop's 1 ohm x 1 pF through a discontinuous IF() stalls ngspice (timestep 1e-17 s) at the edge; 1 ns is 0.1 % of the sheet's
    1 us response (SLCS005AH 5.7).
- **The LM4040-2.5, grade B, in place of both TL431BC: adopted (lead, 2026-12-15); in the netlist, results below** (LM4040BIM3-2.5/NOPB, BOM). The detector uses the TL431 only as a
  fixed 2.5 V reference; a two-terminal shunt does that with no reference pin and no loop of its own (TI SNOS633N, LM4040-N, rev.
  August 2025: "Tolerates capacitive loads", stable with any; SLOS456Q 7.3: "Floating shunt design is useful for both positive and
  negative regulation applications"; SNOS633N Figure 8-6, a +/-4.096 V pair). Same feeds (1.5k, 8.3 mA), same dividers.
  - Tolerance, 2.5 V over -40..85 C at 100 uA (SNOS633N 5.8 / 5.9): A +/-19 mV (0.76 %), B +/-21 mV (0.84 %), C +/-29 mV (1.16 %);
    plus the change with current up to 8.3 mA, 1 mV (IRMIN..1 mA) + 8 mV (1..15 mA) over temperature: 0.36 %. Grade B: +/-1.20 %,
    inside the +/-1.4 % the corners assumed, so their margins stand (the knob-move margin at the low limit 2.31 x at -1.4 %, with (b), provisional); C at
    8.3 mA is 1.52 %, over. (Corrected 2026-12-15: an earlier draft took A / B from the 2.048 V table, 5.5: +/-15 / +/-17 mV.)
  - Minimum current: IRMIN 65 uA max over temperature (grade B / C); with the divider's 67 uA it regulates down to a rail of
    2.5 V + 1.5k x 132 uA = 2.70 V. The TL431BC needs 1 mA (Imin max) + 67 uA + 4 uA: down to 4.1 V only. Below 2.70 V each
    reference follows its rail (0.96 x), so the window narrows with the rails. Either way it's safe: a trip at collapse only does
    what the mute's dump latch already does (the sequence restarts), and below the rails' 2.7 V the LM3886 cannot hold a dangerous
    DC. The supply-collapse transient (both orders) is still owed.
  - Capacitive load: nothing sits across either reference but the 37.4k divider (its 100 nF is behind 27.4k); the 10 uF film is on
    prdc. Today's TL431 layout also sits clear of its stability region (no capacitance at the cathode).
  - The TL431 has no advantage here that I found.
  - Model: TI's LM4040_NC2P5 PSpice transient card (SNOM541, unencrypted; the LM4040C25 cards SLOM256 / SLOM290 are encrypted and
    unusable in ngspice), transistor-level. One edit, backed by the "floating shunt" statement above: its start-up source
    `E_Estart N30465 V- VALUE { max(0.4*(1-V(VB_Q2, VB_Q3)/.05), 0)+V(Q20B) }` read Q20B against global ground, so with its anode
    off ground (the negative reference) the card never started (anode at -14.8 V through 1.5k); it now reads `V(Q20B, V-)`.
    Against the sheet: VZ 2.49702 V at 100 uA, 2.49746 V at 1 mA, 2.49828 V at 8.3 mA (0.44 mV and 0.82 mV changes against 0.8 mV
    typ / 6 mV max), still 2.49694 V at 60 uA; dynamic impedance about 0.11 ohm (0.8 max). The negative one gives -2.49829 V.
- **Solver status (12 fault corners: +/-20, +/-32.5 V, CDDC x 0.92 / 1.0 / 1.08; detector harness, vendor cards):**

  | references | named set (gear, reltol 1e-3, 20 us) | stricter (reltol 1e-4, 1 us) |
  |---|---|---|
  | TL431 (E_E27 edit) | 5 of 12 complete (no +20 V) | 0 of 12 |
  | LM4040 (E_Estart edit), at tnom 27 C | 8 of 12 complete (+20 V x 1.0 and x 1.08) | 3 of 12 |

  The LM4040 card is run at its own nominal temperature (ngspice tnom 27 C, PSpice's default, which TI's card was made at; at
  tnom 25 C it read 2.4813 V, -0.75 %, because the card's bandgap fit moves with the thermal voltage, and its decisions came
  0.4 ms early). At tnom 27 C it reads 2.4983 V and its 24 runs agree with the 24 TL431 runs to 0.1 ms, completed or not:
  20 V 48.6 / 52.8-52.9 / 57.0-57.1 ms, 32.5 V 29.3 / 31.8-31.9 / 34.4 ms.

  **Is the edge a circuit effect?** Not through anything in this harness. In a completed run (LM4040, tnom 27 C, +20 V, x 1.0)
  refp (2.498279 V), refn (-2.498283 V), thp and thn move by less than 1 uV from 100 us before the comparators' edge to 200 us
  after it: the outputs have no hysteresis path back to the taps, and the 1.5k feeds see no step. The harness's rails are ideal,
  though, so a kick through a shared supply is only answered by the full-netlist port on real rails (owed, below); on paper it is
  small: the LM4040's 0.8 ohm max (SNOS633N) against its 1.5k feed passes 1/1900 of a rail step to the reference, and the 100n on
  each tap filters what is left. The one thing that does move is vee15's current: a 241 mA spike for about 60 ns, the LM2903B
  card's open-collector output discharging CDT (1 nF) through 60 ohm with no current limit. The sheet gives IOL 6 mA min, 21 mA typ
  at VOL 1.5 V (SLCS005AH), so the real part slews dt at about 21 V/us (0.7 us), not in 60 ns. That card edge, and the
  discontinuities inside the reference cards (TL431: v_v18 / e_e25; LM4040: e_estart, the max() in its start-up source), are where
  ngspice stalls; a stricter set makes it worse (TL431 0 of 12, LM4040 1 of 12 at tnom 25 C and 3 of 12 at 27 C), so it is not a
  tolerance artefact. No design change is made for it: nothing in the circuit moves. Diagnostic edits that helped some corners
  and are **not** adopted: TL431 DCLAMP tt=0 or n=0.05, a 1 ns edge on the LM2903B's level shifter.

- **In the netlist (combo-ss, 2026-12-15), on sheet-fitted models.** The repo carries no vendor cards, so supply.PROTECT_MODELS has
  two of its own, each number from the sheet:
  - LM4040X25 (SNOS633N 5.8): 2.5 V, 45 uA bias above 1.5 V (IRMIN typ), ZR 0.3 ohm (typ) with a 50 uV soft knee, a forward diode.
    It reads 2.49994 V at 100 uA, 2.50027 V at 1 mA, 2.50246 V at 8.3 mA, 2.50447 V at 15 mA (sheet: 0.3 mV typ IRMIN..1 mA, 2.5 mV
    typ 1..15 mA).
  - LM393BX (SLCS005AH 5.5 / 5.7): a supply gate at 2 V; inputs valid from (V-) - 0.1 V to (V+) - 2 V, one input in range enough
    (5.5 note 1, 7.2.2.1 cases 1-3); a 0.2 mV decision, then 1k / 0.3 nF (300 ns); IOL 21 mA x tanh(VOL / 0.57 V), so 21 mA at
    1.5 V and VOL 0.11 V at 4 mA; IB 3.5 nA; IQ 275 uA per half. Both inputs out of range is not specified by the sheet:
    `und=0` leaves the output off there, `und=1` makes it sink. TI's application note SNOAA35F (December 2024) 6.8 and table 3-1
    give the die: the LM393B as now made (post-PCN, TiB die, VCM clamp) goes low with both inputs above the range, `und=1`; the
    earlier LM393B die (Ji3, pre-PCN) goes high, `und=0`. Old stock can be either, so both are run. (Its 6.10: below the 2 V minimum
    supply the output can move; the B die's output wakes at about 0.7 V and its input stage at 1.2 V.)
  - Against TI's cards in the detector harness (tnom 27 C): thresholds +/-0.6691 V (cards 0.6680), trips at +2.006 / -2.008 V, and
    every one of the 24 fault corners completes in both solver sets, with the cards' times.
- **The monotone check** (hardware/verify/macro_monotone.py, Rickhouse's self-check after its OPAMPX finding: the supplies swept from
  0 to full, symmetric and each rail alone, the input held across its range at each span; any fall of the output, or the
  comparator's sink current, as the input rises is a FAIL):

  | block | result |
  |---|---|
  | OPAMPX OPA2134 / OPA2140X / OPA197X (Rickhouse's 14:28 copy, own-side hold) | monotone at every span |
  | supply.py OPA (the supply's error amps) | monotone at every span: its DHI / DLO clamps do not fight below 0.1 V of span |
  | rhythm.opamp (the integrator DCS and the other fixed-rail stages) | monotone; its rails are constants, so the span sweep does not reach it |
  | supply.lm3886_live | monotone at every span |
  | LM4040X25 | monotone at every span |
  | LM393BX und=1 | monotone at every span |
  | **LM393BX und=0** | **FAIL**: symmetric 4 V span (+/-2 V), sink falls 10.5 uA at input +0.7 mV |
  | **TI LM2903B card** (edited and as downloaded) | **FAIL**: + rail alone at 2 V, the output current jumps by 1 A at the card's supply gate |
  | **TI LM4040-N card** (edited and as downloaded) | **FAIL**: rising, the current falls 23.6 -> 22.6 uA over 1.99-2.28 V across it (its start-up, e_estart) |

  The und=0 fall is the older die's documented behaviour: at +/-2 V the grounded input sits on the range's upper edge (V+ - 2 V),
  and as the other input rises past it both are out of range and the output lets go (SNOAA35F 6.8). Nothing feeds prdt back to the
  window's inputs (the taps hang off the references, prdc off the LM3886's output through 150k), so the fall closes no loop; the
  full-netlist runs with und=0 complete. The two card FAILs are why the cards are not used: they are not what stalled the 15 V
  corners (those sit at the LM2903B's IF() hysteresis edge and the LM4040's start-up max()). Rickhouse's first OPAMPX copy (crossing
  limits) is what stalled the first full-netlist queue here; the 14:28 copy passes.

The rest-load figures (supply.REST_LOAD, the engine's IQP) and rhythm.PRT_REST are left at power05's values: the protection now draws
the veto's 0.019 mA, the hold's dividers (about 0.1 mA while the switch is open) and B3's LED (7.6 mA from the 18 V supply, only
while the hold is up, i.e. muted); prt rests at 19.337 V. They move nothing measurable in normal play.

#### The loop-closed mute and the held servo (the servo and its hold are out since R153) (2026-12-15; accepted as the mute's design; in supply.py / rhythm.py since combo-ss 0456d9f)

*(Correction, 2026-12-15: the runs below did **not** have B3's 10k series resistor RB3S in; their netlists lack it. They are re-run on
the final tree, with RB3S, in "The power events on the final tree" below.) Measured on a working copy of this tree with the mute,
RMUTE 33k, the hold and RLD in, and with
power_thump's rail15 (the small-signal +/-15 V following the reservoirs through their LM317 / LM337, now the default). The fix05
merge (Master (b), R4 1k) and the level stage's DC-coupled gate are not in it yet; B3's depth and the muted hiss are re-read on
that tree.*

**The mute is B3.** The two J113s (JB3A at d3b, JB3B at mw) hold the pair's input at ground while the amp comes up; the LM3886's own
mute (pin 8, RMUTE 33k: SNAS091C gives un-mute at I8 > 0.5 mA and no minimum, 33k from the - rail gives it at every rail the
sequence sees) only keeps the part quiet while its rails are low. The loop (pair, LM3886, servo) stays closed through the mute.

**Why the servo is held.** Two reasons:
- SNAS091C says nothing about the LM3886's muted output DC, or about its mute at any rail level other than the un-mute current
  (note 5: its under-voltage protection is defined only above -9 V). So nothing guarantees what the servo integrates while the
  rails come up or collapse.
- With the servo free, it winds up during a mains dropout: RM 33k alone (ideal rails) wound the integrator to +6.6 V; at mains
  return the LM3886's output slammed to +21 V, and the open switch's Coss and TVS with the speaker's Le rang at about 140 kHz,
  1.5-2 V raw at the speaker (2 s dropout 196 / 198 mV band-passed: FAIL).

**The hold.** The servo's switch XSW is held open (its gate svg pulled to vee15 through DSH and RSH 1M) while either rail is below
its follow level: per rail a BZX79C18 + 4.7k into a VO617A-3's LED with 2.2k across it (threshold 20.2-22.6 V over the zener's
16.8-19.1 V, BZX79C2V4/D rev. 5, and the LED's VF), the two phototransistors in series from ground to psh. The power-on order is
then by construction: rails valid -> the LM3886 un-muted with B3 shunting its input -> the servo released, settling on the amp side
of the open switch -> the switch closes -> B3 lets go.

**Power events, rail15** (speaker: band-passed 20 Hz-20 kHz peak, bar 8.67 mV; AMP jack: bar the idle hiss + 20 dB, about -75
dBFS; "hot" = Volume / Master / Drive / Sag 10, Clip 10; +/-10 mV = the LM3886's offset at its sheet limit, both ways; pair at
the selection window's card or edge corner):

| event | RM 33k alone | RM 33k + hold |
|---|---|---|
| power-on, hot, +10 mV | 0.612 mV, jack -108.0 dBFS | 0.453 mV, jack -87.2 dBFS |
| power-off, hot, +10 mV | 5.24 mV, jack -78.8 dBFS | 5.24 mV, jack -79.0 dBFS |
| power-on / off, hot, -10 mV | - | 0.321 / 5.25 mV, jack -89.1 / -79.0 dBFS |
| power-on / off, defaults, 0 mV | 0.617 / 0.427 mV, jack -108.7 / -98.3 dBFS | 0.322 / 0.427 mV, jack -103.8 / -100.8 dBFS |
| 1 s dropout and return, hot, 0 mV (edge pair) | - | 5.04 mV, jack -79.1 dBFS |
| 2 s dropout and return, hot, +10 mV (edge pair) | **25.9 mV FAIL** (58.5 mV raw), LM3886 out 16.45 V | 5.05 mV (5.4 mV raw), jack -79.1 dBFS, LM3886 out 12.03 V |
| 2 s dropout and return, hot, -10 mV (edge pair) | - | 5.04 mV, jack -78.9 dBFS |

What changed with real rails: RM 33k alone fails the 2 s dropout by 9.5 dB (ideal rails: 196 mV, +27 dB); with the hold every row
passes. At mains return the LM3886 still swings to 12 V on its own start, but the switch is open and the integrator was held, so the
speaker sees 5.4 mV raw: the ringing is bounded, not gone.

**The integrator through the events** (svx, the LT1012's output, hot, +10 mV): 0 to -13.6 mV over power-on to the close (2.68 s),
-14.4 mV at B3's release, -14.8 mV held through the rails' collapse at a 2 s dropout; at mains return, released as the order says,
it corrects the LM3886's start to -0.65 V (8.05 s) and is back to -41 mV when the switch closes (10.5 s), -15.1 mV by 13 s. RM 33k
alone (ideal rails): +6.6 V at the same point. (The integrator's macro does not yet see its own supply pins: the OPAMPX re-read is
owed.)

**Time to sound.** From mains on, at the defaults and at everything 10 alike (no knob enters the timing): rails valid 0.045 s
(reservoirs 90 % at 0.17 s), the reference's fast start lets go at 1.10 s (prt 10.9 V), prt reaches the switch's BZX79C18 at
2.45 s, the switch closes (VGS 4.5 V) at 2.68 s, and the mirror half's hold runs down 2.4 s later: B3 starts to let go at 5.00 s and
is off (gates under -3 V) at 5.06 s. **About 5.1 s** (5.6 s since the hold's dividers of 2026-12-23: `protection_timing.py cases=on`). After a dropout long enough to mute, the same chain from the mains' return
(2 s dropout: switch 10.5 s, B3 off 13.0 s, 5.0 s after the return). The two long elements are prt's 2.2 s time constant (it waits
for the reference's fast start and the servo's settling before the switch may close) and the mirror half's 2.4 s (RHH2 1M, tau 1.87
s: 4.0-5.6 x the slowest closing, the VOM1271 at its least short-circuit current). Shortening either trades the order's margin
(the servo settled before the close; the switch closed before the mute releases) for time; the order rules are not traded.

**No speaker** (see "The speaker output with no speaker" above): the AMP jack, rail15, hot, the hold in:

| no speaker | power-on | power-off | 2 s dropout and return |
|---|---|---|---|
| the divider alone (19.1k / 1k) | **-39.6 dBFS FAIL** | **-73.0 FAIL** | **-30.6 FAIL** |
| RLD 470 ohm | **-72.6 FAIL** | -79.0 | **-59.2 FAIL** |
| RLD 220 ohm (1.6 W fully driven) | -79.1 | -79.1 | **-65.6 FAIL** |
| J113 on the divider's 1k leg, gated with B3, no RLD | **-60.3 FAIL** | -78.8 | **-51.2 FAIL** |
| **RLD 470 ohm + the J113** | -93.0 | -78.8 | -78.9 |
| with a speaker, RLD 470 + the J113 | -110.2 (speaker 0.35 mV) | -78.8 (speaker 5.24 mV) | - |
| with a speaker, RLD 470 alone | -89.7 (speaker 0.35 mV) | -79.1 (speaker 5.24 mV) | - |

RLD alone does not meet the jacks' bar: at mains return after a dropout the open switch still couples the LM3886's start (12 V)
into whatever loads the speaker side, 53 mV across 470 ohm, and a load low enough to fix that alone would take watts at full output.
The J113 (the same part and card as B3's, its gate on B3's gate node gb3, 100 ohm max on against the 1k leg) silences the jacks
whenever B3 is engaged, which covers every event; RLD keeps the speaker side defined. **Adopted (lead, 2026-12-15): RLD 470 ohm
+ the J113 (JJK).** With a speaker, neither moves the speaker figures (0.35 / 5.24 mV against 0.45 / 5.24 without them). These rows
are to be re-read with the internal reactive load once it exists.

The J113 when off (gate at -15 V, B3 released), so in all playing:
- Sound: the four DIs' speaker voltage (engine, 96 kHz, the loudest 4 s of each) into the divider with and without it, at the
  defaults and at everything 10: null -96.7 to -108.5 dB, every third octave 20 Hz-20 kHz within 2.1e-4 dB. 1 kHz at full output
  (26 V peak at the speaker): THD at the jack -132.6 dB with it (-138.9 dB without: the solver's floor), null -104.6 dB, response
  within 1e-7 dB and 0.007 degrees 20 Hz-20 kHz (its 5 pF + 5 pF against 1k).
- Leakage: IGSS 1 nA max at VGS -15 V, 25 C (InterFET IF35064.R00, June 2019). The sheet gives no figure above 25 C, so the
  usual junction rule (doubling per 10 K) is used: 64 nA at 85 C, 64 uV DC at the jack, far under any bar.
- Noise: the divider's own, 0.561 uV rms 20 Hz-20 kHz at the jack with and without it (ngspice .noise; the off channel adds none).
- B3's timing with the second gate on gb3: unchanged, engage 2.80 ms from the first rise of gb3 to -3 V, release (gb3 past -3 V)
  5.063 s, the same to 0.1 ms without it. The jacks come back with B3, about 5.06 s from mains on, never before the speaker: the
  J113 and B3's pair share one gate node, and until B3 lets go there is no signal at the speaker for the jacks to carry.

#### Muted means silent: the mute's depth (2026-12-15; JB3C, JB3D, RB3X, CB3X in rhythm.py, combo-ss)

**The rule (lead, 2026-12-15).** While B3 is engaged the speaker stays under the power-event bar (8.67 mV band-passed 20 Hz-20 kHz)
for the whole muted interval, with the hot DIs at +12 dB (amp=4), Volume and Master 10, Drive / Treble / Presence 10, Bright on,
Clip and Sag at the worse setting, every J113 at its hot maximum on-resistance, and the jacks meeting the jacks' bar. Measured on
the level stage's sumtop values (RMS 29.4k, R4 4.7k, branch sumtop c844ecc), which decide it; the R4 1k rows of the earlier
investigation are superseded.

**Hot on-resistance: 153 ohm.** InterFET's J113 sheet (IF35064.R00, June 2019) gives rDS(on) 100 ohm max at 25 C and no temperature
curve. Vishay's J/SST111 series sheet (Document 70232, S-04028 Rev. E, 04-Jun-01, the typical-characteristics graph "On-Resistance
vs. Temperature") states "rDS changes x 0.7 %/C". At 100 C, the top ambient used elsewhere in this file (the CSD19536 table):
100 x (1 + 0.007 x 75) = 152.5 ohm; every run uses 153 ohm. (At 70 C: 131.5 ohm.)

**Before: the mute was not silent.** With JB3A (d3b) and JB3B (mw) alone the front end keeps running while muted: Q2 rails, b3s
swings about 13 V, and the two shunts (about -66 dB together at sumtop, AC) are not enough. Red rocks, hot, 153 ohm: **412.5 mV
FAIL (+33.5 dB)**.

**The circuit: two more J113s on a slowed copy of B3's gate** (all of the mute's shunts are PN4393s since 2026-12-23, "The mute's edge").
- JB3C from g2 (Q2's gate, RG2 100k to ground) to ground: the front end no longer rails while muted (b3s about +/-1.2 V instead of
  13 V).
- JB3D from mki (the makeup stage's input, SUMME's mute wiper) to ground.
- Their gate node gb3x is gb3 through RB3X 1M (3.3M since 2026-12-23) with CB3X 47n to ground (47 ms, now 155). Gated straight from gb3, their gate charge clicked
  (power-off 18-35 mV, 2 s dropout 34.5 mV: FAIL); through the RC every row passes (below). No DC load: gb3x sits at gb3's level
  (-15 V playing, about -0.16 V muted), so RB3S and B3's own timing are unchanged.
- Neither alone is enough: JB3C alone at the worst gate (below), red rocks: **85.4 mV FAIL (+19.9 dB)**.
- JB3D was first at mkd, the makeup's 10k / 10k divider node: it met the rule (worst gate 3.68 mV) but raised the defaults' power-off
  from 0.963 to 5.63 mV. Cause, probed: at power-off, as vcc15 falls through about 3.5 V (7.553 s, mains off at 7.0 s) the makeup's
  OPA2140 inputs at 0 V are above their common-mode range ((V+) - 3.5 V, SBOS498F 6.7) and both outputs go to + rail (mkf +3.25 V,
  mko +3.07 V, lg1 +2.5 V through C5B); at 7.606 s the macro's supply gate on that range term (8 V across, a convergence gate, not a
  sheet figure) lets them go. With mkd held, XMK's output fell faster (2.04 -> 0.39 V in 4 ms against 2.04 -> 0.58 V) and the sharper
  edge passed the open switch's capacitance (speaker raw 7.8 against 2.7 mV). It was not the shunt's gate (gb3x -0.12 V
  throughout, the J113 fully on) and not its timing (CB3X 220n: 5.56 mV). At mki both halves follow alike: 1.01 mV. The excursion
  itself is a separate item (the makeup's range through the power events, below).

**Muted DIs** (transient, B3 held, 2.4 s of each DI's loudest part, hot as above, sumtop, 153 ohm), speaker band-passed:

| DI | nominal gate, Sag 10 | nominal, Clip 10 + Sag 10 | worst gate, Sag 10 | worst gate, Clip 10 + Sag 10 |
|---|---|---|---|---|
| the puzzle remains lead | 0.140 mV | 0.135 | 0.694 (-21.9 dB) | 0.635 |
| red rocks riff | 0.212 mV | 0.202 | **1.10 (-18.0 dB)** | 0.966 |
| shape of the almost rhythm | 0.090 mV | 0.093 | 0.429 | 0.429 |
| shape of the almost chorus lead | 0.094 mV | 0.097 | 0.449 | 0.452 |

Nominal gate: the J113X card (VGS(off) -3 V), gate at 0 V. Worst gate: each J113 at VGS(off) -0.5 V (the sheet's least) with 153
ohm at VGS 0, and the gate at the muted -0.16 V (about 225 ohm on). Sag 0 reads as Sag 10 (checked with JB3D at mkd). The largest,
1.10 mV, is 17.9 dB under the bar. (JB3D at mkd: 3.68 mV.)

**Jacks.** The jack carries the speaker node /20 (19.1k / 1k), so the worst muted speaker figure, 1.10 mV, is about -107 dBFS at
the AMP jack against the bar of about -75 dBFS; JJK (on gb3 with B3) takes it about 20 dB lower still.

**Muted hiss** (AC noise at the speaker, A-weighted, sumtop, 153 ohm): defaults playing -58.06 dBV(A) unchanged; muted -79.96 before,
**-81.22** now. Hot: playing -29.58 unchanged; muted -76.64 before, **-77.94** now. (JB3D at mkd: -83.35 / -80.28; at mki the
makeup's own two op amps are no longer behind a shunt.) AC depth with B3 on, hot: -140 dB or more at the speaker, 20 Hz-20 kHz.

**The shunts when off (the off-state null)**, on the committed netlist (gate RC in), playing, with and without JB3C / JB3D, the
loudest 1 s of each DI, sumtop. The bar is the earlier off-state work's (LAUT and SUMME's mutes, "0 is silent" below; JJK above):
the speaker's response unchanged to 0.01 dB in every third octave 20 Hz-20 kHz.

| DI | null, dB rms | largest difference | largest third-octave change | difference / signal, 1 / 4 / 16 kHz |
|---|---|---|---|---|
| hot, red rocks | -64.1 | 214 mV of 24.5 V pk | 0.0005 dB | -70.8 / -59.5 / -47.3 dB |
| hot, the puzzle remains | -64.1 | 205 mV | 0.0006 dB | -71.9 / -59.8 / -47.6 dB |
| hot, SotA rhythm | -67.2 | 187 mV | 0.0004 dB | -71.6 / -59.8 / -47.6 dB |
| hot, SotA chorus | -66.1 | 146 mV | 0.0001 dB | -71.5 / -59.9 / -47.8 dB |
| defaults, red rocks | -76.9 | 5 mV of 18 V pk | 0.0041 dB | -74.2 / -63.0 / -49.9 dB |

**PASS**: the largest change is 0.0041 dB (defaults, 16 kHz), under the 0.01 dB bar. It is linear: the difference against the
signal rises 6 dB per octave (fitted 3.8-6.0 dB/octave over 100 Hz-5 kHz, the hot runs' low end lifted by the chain's own
distortion products), a first-order pole near 4 MHz; and with the J113s replaced by fixed capacitors (hot red rocks) the J113s'
difference is a scaled copy of the fixed capacitors' (0.72 x 1.36 pF, about 1 pF effective) with the remainder at -81.4 dB re the
signal, -17.3 dB under the difference itself. So it is the off capacitance (Cgd at VGD -15 V), not its voltage dependence. (JB3D at
mkd: -67.5 to -70.9 dB hot, -81.9 to -87.2 dB defaults; mki's source is the SUMME mute wiper, up to 25k against mkd's 5k.) Solver
control (1 Tohm dummies, earlier run): -126 dB.

**Power events with the new parts** (power_thump, rail15, sumtop, rheo; speaker band-passed, bar 8.67 mV):

| event | before (no JB3C / JB3D) | now (JB3D at mki) | JB3D at mkd |
|---|---|---|---|
| power-on / off, defaults | 0.425 / 1.01 mV | 0.428 / 1.01 mV | 0.351 / 5.63 |
| power-on / off, hot, +10 mV | - / 4.67 mV | 0.972 / 4.69 mV | 0.686 / 4.69 |
| power-on / off, hot, -10 mV | - | 1.05 / 4.69 mV | 0.778 / 4.69 |
| 2 s dropout and return, hot, +10 / -10 mV, edge pair (power-on) | - | 4.61 / 4.61 mV (1.87 / 2.03) | 4.6 / 4.6 (1.38 / 1.53) |

All pass. Against before: the defaults unchanged within 0.003 mV, the hot power-off within 0.02 mV. Against JB3D at mkd: the hot power-on rows rose
(0.69-1.53 -> 0.97-2.03 mV), all at least 12.6 dB under the bar.

#### P1's hold-up: the small-signal regulators on their own reservoirs (2026-12-16; a revertable commit)

(Superseded in part, 2026-12-16: CGX 0.68 uF makes the opening 23.3 ms at its slowest corner, and the hold-ups are 15000 uF:
"The soft gate's CGX" and "P1, the rail-level mute" below. The rows here are the record of the 10000 uF choice.)

**Why.** The rail-level mute (P1) must open the speaker switch through the block's own controlled opening before any regulator
leaves regulation, and may not rest on the LM3886's mute time (SNAS091C gives none). The controlled opening takes 30.8 ms from its
LED going out to the switch current under 10 % at its slowest corner, 66.3 ms to VGS under 1.0 V (holdup_check.py section 1: typical
30.8 / 66.3; VGS(th) 2.1 V with the worst VOM1271 at 70 C 30.1 / 56.9; VGS(th) 3.2 V 18.5 / 56.9). On the AN-2225 without a
hold-up, the + reservoir at full power falls from any threshold under its 108 V trough (28.75 V) to VHR's highest regulation input
(22.59 + 3 = 25.59 V) in about 5 ms: no threshold works.

**The circuit.** Each side's small-signal regulators (+: VHR, the 18 V, +15 V and the pair's +15; -: -15 V and the pair's -15) draw
from their own reservoir (rph / rnh) behind a diode from the main reservoir; the LM3886, the protection and pin 8's resistor stay on
the main reservoirs. The hold-up's fall after the mains goes is then set by its C and the regulators' load alone, not by the music.
Parts: onsemi 1N5401G (1N5400/D rev. 12: VRRM 100 V, IO 3 A, IFSM 200 A one 60 Hz half-cycle, VF 1.0 V max at 3 A; the card puts VF
at that maximum, the low side for the hold-up) and CDE 381LQ103M050J052 (10000 uF +/-20 %, 50 Vdc / 63 V surge, 4.00 A rms at 120 Hz
and 105 C). supply.py HOLDUP / C_HOLD / hold_load() / holdup(); power_thump.py points the regulators' inputs at rph / rnh.

**The timing by simulation** (hardware/verify/holdup_check.py: the transformer as its part, every capacitor at -20 %, the regulators at
1.5 x their rest load (OPA197 IQ 1.5 mA max over temperature against 1 typical, SBOS737C 6.5; OPA2134 5 against 4, SBOS058B), the
mains lost at each of 12 phases; "T needed": the level the sensed node must still have when the sense fires, so that 1.8 x the
opening's 30.8 ms (55.4 ms) passes before the first regulator's limit, at the worst phase; full load as supply_rails.py's):

| hold-up (each) | mains | load | main + trough | hold-up + min | T needed, + hold-up | T needed, - hold-up (abs) | main +: T needed for 10 V a side |
|---|---|---|---|---|---|---|---|
| 4700 uF | 108 V | full | 28.45 | 29.01 | 28.92 | 20.74 | 26.04 |
| 4700 uF | 132 V | full | 34.99 | 36.00 | 28.92 | 20.74 | 29.87 |
| 6800 uF | 108 V | full | 28.43 | 29.12 | 27.89 | 20.03 | 26.03 |
| 10000 uF | 108 V | rest | 31.19 | 30.44 | 26.97 | - | - |
| 10000 uF | 108 V | full | 28.42 | 29.19 | 27.16 | 19.52 | 26.03 |
| 10000 uF | 132 V | full | 34.96 | 36.19 | 27.16 | - | 29.83 |

("-": the limit not reached within 0.6 s.) With 10000 uF the + hold-up's sense needs 27.16 V at its low end, against the hold-up's
lowest normal level of 29.19 V (108 V full load): 2.03 V for the sense's tolerance, hysteresis and the false-trip margin. With
4700 uF it is 0.09 V. Sensing the main reservoir instead (S2) needs about 27.75 + 0.78 V there at rest (the two fall together, one
diode apart), against the main's 28.42 V trough at 108 V full load: about 0.7 V gross.

**The LM3886's own minimum** (20 V total, SNAS091C: 10 V a side) cannot be held by a main-rail sense with 1.8 x the opening: at
132 V full load the main reservoir needs to be at 29.83 V when the sense fires, above its 108 V trough (28.42). With 1.0 x the
opening it needs 18.86 V (108 V) / 20.94 V (132 V), 7.5 V under the 108 V trough. For the ruling.

**The regulators' inputs at 108 V full load** (every C at -20 %, 1.5 x load): the + hold-up's minimum 29.19 V against VHR's 25.59
(+3.60 V), the 18 V's 21.88 (+7.31), +15 V's 18.24 (+10.95); the - hold-up's 29.35 against the LM337s' 18.44 (+10.91).

**The main rails, the transformer and the inrush** (supply_rails.py, AN-2225, nominal parts, with and without the hold-ups): the
main reservoirs' rows move by at most 0.07 V (108 V full trough 28.746 -> 28.761 V; 132 V rest crest 39.041 -> 38.974); the
charging peak running 7.58 -> 7.43 A (108 V full), the main + reservoir's ripple 2.68 -> 2.57 A rms; the hold-up's capacitor 0.26-0.51 A
rms (4.00 A rated); its crest 38.97 V at 132 V rest, open-circuit bound 40.6 V (the EMF's peak) against 50 V. The inrush is in "The hold-ups at 15000 uF" below.
The fuses: "The mains side" below.

**On lmk15's reservoirs (abd4046, merged): the rows hold.** The main reservoirs are now CDE 381LQ472M063J032 (4700 uF, 63 V); the
model's capacitors are ideal, so the rows above are unchanged, and holdup_check.py re-run on the merge shows it (10000 uF hold-ups,
every C at -20 %, 1.5 x load): 108 V rest 31.19 / 30.44 / 26.97; 108 V full 28.42 / 29.20 (was 29.19) / 27.16, - 19.52, main 26.03;
132 V full 34.96 / 36.19 / 27.16, main 29.83 (main + trough / hold-up + min / T needed): identical to 0.01 V.

#### The soft gate's CGX 1 uF -> 0.68 uF: the stuck +39 V break (2026-12-16: no point exception)

(Superseded 2026-12-23: 0.47 uF, "The speaker switch against a mains loss" below. The rows here are the record of the 0.68 uF choice.)

**The fail.** spk_switch_check.py on the AN-2225's 39.04 V rail (supply.RAIL_HI) failed check 6: the stuck +39.0 V output broken by
the soft gate at VGS(th) 2.1 V with the worst VOM1271 (70 C) reached an SOA margin of 2.0 (NO against >= 2): 315 mJ, 97.7 W peak,
5.18 ms wide, least at 51.4 V / 1.81 A (the speaker's own EMF adds to the rail as the current is cut). The same at the LED's real range
(12.6 and 19.4 mA, RLED 2.0k from 108 V full load to 132 V rest): 2.0 at both (the break is the gate's RC, not the LED's current).

**The fix, by rows.** The plateau's length scales with RGX x CGX, and the opening's step on a standing DC grows as it shortens, so
the two margins were weighed on the same check at the 39.04 V rail (spk_switch_check.py; CGX's film at its +/-10 %):

| CGX | stuck +39 V, least SOA margin (2.1 V corner; typical; 3.2 V) | opening step / standing DC, worst (bar < 2) | LED off -> VGS < 1 V, typical |
|---|---|---|---|
| 1 uF (was) | 2.0 (fail); 2.5; 2.7 | 1.45 | 66.3 ms |
| 0.748 uF (0.68 + 10 %) | 2.49; 3.12; 3.30 | 1.54 | 49.5 ms |
| 0.68 uF | 2.68; 3.34; 3.53 | 1.56 | 45.1 ms |
| 0.612 uF (0.68 - 10 %) | 2.90; 3.59; 3.79 | 1.59 | 41.3 ms |
| 0.47 uF | 3.49; 4.23; 4.43 | 1.63 | 31.6 ms |

0.68 uF (WIMA MKS2, 63 V, +/-10 %) balances them: at its slow end the SOA margin is 2.49 (1.25 x the bar), at its fast end the step
is 1.59 x the standing DC (1.26 x under the bar of 2). The closing steps stay 0.12-0.59 x (bar 1 x). The whole check at 0.68 uF, LED
12.6 mA, PASS on every check at the three amps' rails (the speaker the UH-20's: each amp re-runs with its own speaker):

| rail | stuck at the rail: least SOA margin (typ / 2.1 V / 3.2 V) | closing while playing (worst) | mirror: hold / slowest closing (worst) |
|---|---|---|---|
| 39.04 V (UH-20, 132 V) | 3.34 / 2.68 / 3.53 | 3.08 | 6.24 |
| 38 V (Hanwell) | 3.57 / 2.86 / 3.76 | 3.28 | (as 39.04) |
| 30 V (Rickhouse; SMBJ33CA) | 6.46 / 5.18 / 6.82 | 6.21 | (as 39.04) |

The opening is faster: LED off -> switch current under 10 % 21.2 ms typical, 23.3 ms at CGX + 10 % (the slowest corner, was 30.8 ms);
-> VGS under 1 V 45.6 / 50.0 ms (was 66.3). The switch's own gain falls from 90 % to 10 % in 1.7-1.8 ms of that (the channel's let-go;
holdup_check.py section 4b). spk_switch.py RGX / CGX, its parts(), bom_parts' CGX row.

**The rows with an opening, at CGX's tolerance ends** (the R3, 2026-12-16: 0.68 uF accepted on the condition that every
power-event and plug row that includes an opening is inside the bar at 0.68 uF and at 0.612 / 0.748 uF; power_thump.py with
UH20_CGX, P1 in, the hold-ups 15000 uF). With music playing the band-passed bar cannot apply while the note is still sounding; the
criterion there is the: the speaker's envelope (running max |V| over 12.4 ms, 1.05 periods of the speaker model's 85 Hz resonance) never rises
from the mute onward (no step added to the fade), and after the switch is open (VGS < 1 V) the band-passed speaker falls under the
8.67 mV bar and stays there.

- Power-off while playing loud (1 V at 196 Hz from 7.5 s, Volume / Master / Drive 10: 19.9 V peak at the speaker, clipped; mains off
  at 8 s, 120 V; envan.py / offan.py on the runs' probes):

| CGX | mute and LED off | VGS < 4.5 / < 1 V | envelope at VGS < 1 V | envelope rise | band-passed under 8.67 mV for good | across the switch, max |
|---|---|---|---|---|---|---|
| 0.612 uF | +59.8 ms | +71.9 / +100.5 ms | 2.43 V | none | 86.6 ms after VGS < 1 V | 7.0 V |
| 0.68 uF | +59.8 ms | +73.2 / +104.9 ms | 1.97 V | none | 79.1 ms after | 5.7 V |
| 0.748 uF | +59.8 ms | +74.6 / +109.2 ms | 1.11 V | none | 76.0 ms after | 4.6 V |

  P1 trips at +59.8 ms and the mute and the LED go together (QP2); the fade is monotone at all three, and what remains after VGS
  < 1 V is the cone's own ring-down at its resonance (the driver undamped with the switch open), under the bar 76-87 ms later and
  0.01 mV from +200 ms. The voltage across the switch stays at 4.6-7.0 V: the break is the soft gate's, with the mute already pulling
  the output down; the SMBJ43CA (VBR 47.8 V min, doc. 88392) never conducts. Inside the bar by the terminal envelope at all
  three. **By the cone (the ruling of 2026-12-16) this row is open, on combo-ss and on R1's stage:** see "Power-off while
  playing, at the cone" below.
  **The cone, for the reading** (motan.py: the netlist's speaker model driven by the simulated terminal voltage, giving the
  motional voltage Bl x velocity and its slope, the cone's acceleration, which the pressure follows). Once the switch opens the
  terminal voltage is the cone's own EMF, so the terminal envelope stops measuring the sound. By the cone the fade is not monotone at
  any CGX: the 196 Hz note's forced motion ends within the mute's fade, and the cone's free 85 Hz resonance, excited by that end and
  undamped as the switch opens, peaks 20-28 ms after the mute. Acceleration envelope (12.4 ms): 28.2 V/ms while playing; the dip and
  the bump after it 1.44 -> 2.27 V/ms at 0.612 uF (the bump -21.9 dB under the note), 1.30 -> 1.84 (-23.7 dB) at 0.68, 0.79 -> 1.48
  (-25.6 dB) at 0.748; by +40 ms after VGS < 1 V it is 0.06-0.13 V/ms (-47 to -53 dB), by +80 ms -68 to -72 dB. It is the note's own
  end on an undamped cone, slower CGX is less of it. The lead has since set the criterion on the cone (below); by it the row is open.
- The dips (108 V, at rest, 9 s after power-on; the 3-cycle dip opens nothing):

| dip | CGX | P1 | VGS < 1 V / > 4.5 V again | least + hold-up / main + | speaker band-passed (bar 8.67 mV) |
|---|---|---|---|---|---|
| 10 cycles | 0.612 / 0.68 / 0.748 uF | no trip (the AC sense mutes) | +160.7 / +165.1 / +169.5 ms; recloses +2.414 / +2.428 / +2.442 s | 29.02 / 29.16 | 0.752 / 0.751 / 0.752 mV, PASS |
| 30 cycles | 0.612 / 0.68 / 0.748 uF | trips +397 ms, back +529 ms | +160.7 / +165.1 / +169.5 ms; recloses +2.787 / +2.801 / +2.815 s | 25.67 / 25.43 | 0.752 / 0.751 / 0.752 mV, PASS |

  At rest the opening carries only the standing DC (under a mV), so CGX moves the times by +/-4.5 ms and nothing else.
- The DC fault (ruling 4's fault and coil rows, on the AN-2225 and P1; power_thump.py fault=T:V at 132 V, the output held by an ideal
  source at the + / - reservoir's rest level, 38.8 V, beyond what a failed LM3886 can hold as the rail sags under 6 A, so conservative;
  flt2.py). The detector's trip lights the fault-only fast opening's coupler (QF, the VO617A-3 across CGX), so the gates are emptied
  through the coupler and CGX sets only its last millivolts:

| fault | CGX | detector | VGS < 1 V | current < 10 % | FETs: energy, peak, least SOA margin (Fig. 4-10 at Tc 80 C, >= 2) | TVS: energy, worst window against Fig. 1 at 70 C | 1-inch / 32 mm coil rise from 175 C |
|---|---|---|---|---|---|---|---|
| +38.8 V | 0.748 uF | +26.5 ms | +28.7 ms | +28.1 ms | 15.8 mJ, 275 W, 6.46 | 484 mJ, 128 W over 3.2 ms = 58 % | 7.2 / 3.8 K |
| -38.8 V | 0.748 uF | +26.6 | +28.2 | +27.7 | 13.1 mJ, 272 W, 6.52 | 486 mJ, 58 % | 7.1 / 3.7 K |
| +38.8 V | 0.68 uF | +26.5 | +28.5 | +28.0 | 15.1 mJ, 279 W, 6.37 | 485 mJ, 58 % | 7.2 / 3.7 K |
| -38.8 V | 0.68 uF | +26.6 | +28.1 | +27.6 | 12.5 mJ, 264 W, 6.70 | 487 mJ, 58 % | 7.1 / 3.7 K |
| +38.8 V | 0.612 uF | +26.5 | +28.3 | +27.8 | 14.3 mJ, 275 W, 6.56 | 486 mJ, 58 % | 7.2 / 3.7 K |
| -38.8 V | 0.612 uF | +26.6 | +27.9 | +27.6 | 11.8 mJ, 270 W, 6.56 | 488 mJ, 58 % | 7.1 / 3.7 K |
| +20 V | 0.748 uF | +52.8 | +54.6 | +54.1 | 5.9 mJ, 125 W, 14.3 | 0.0 mJ (under VBR) | 4.0 / 2.0 K |
| -20 V | 0.748 uF | +52.9 | +54.5 | +54.0 | 5.8 mJ, 128 W, 13.9 | 0.1 mJ | 4.0 / 2.0 K |
| +38.8 V at 9 s (the hold window over, B3 released) | 0.748 uF | +26.5 | +28.7 | +28.1 | 15.7 mJ, 271 W, 6.66 | 484 mJ, 58 % | 7.2 / 3.8 K |
| -38.8 V at 9 s | 0.748 uF | +26.6 | +28.2 | +27.7 | 13.2 mJ, 277 W, 6.51 | 487 mJ, 58 % | 7.1 / 3.7 K |

  The rows at 4 s fall in the power-up hold (B3 still muted, the veto held off), where the fast opening acts the same; the 9 s rows
  are the amp in play. The TVS (SMBJ43CA, 600 W at 10/1000 us; Fig. 1's curve, Fig. 2's derating to 70 C, doc. 88392; an SMCJ43CA since 2026-12-24, 22 %) takes the
  speaker's stored energy once the FETs are off, 5.2 ms above 10 % of its 158 W peak. The coil: with the rise from 175 C of 7.2 K the
  least rating that keeps 25 K is 43 W / (1 - 32.2 / 175) = 52.7 W at Tmax 200 C (50.2 W at 250 C): the 60 W speaker minimum holds.
- Plugging under signal (power_thump.py plug=8:in|out, the contact over 1 ms, Volume / Master / Drive 10, 1 V at 196 Hz from
  7.5 s, 19.9 V at the speaker): no opening either way. The DC detector's node stays within -0.02..+0.22 V (it trips at +1.186 /
  -1.150 V held), Q_B's base at 0.646 V (dumps under 0.45 V), VGS 8.65-8.68 V throughout; pulled out, the speaker's stored current
  (3.2 A) returns through the closed switch into the amp: |Vds| at most 15 mV, the TVS idle. No row here includes an opening, so CGX
  does not enter them.
- No speaker, after the power-up hold (power_thump.py nospk=1, events at 9 s; the AMP jack against its bar, idle hiss + 20 dB,
  about -75 dBFS; with no speaker the "speaker" node is the open jack, loaded by RLD 470 ohm and the jacks' divider, so its
  millivolt figure is not a speaker's and the jack is the row's measure):

| no speaker, 9 s | CGX | power-off | 2 s dropout and return |
|---|---|---|---|
| RLD 470 ohm + the J113 | 0.612 uF | -96.5 dBFS | -90.8 dBFS |
| RLD 470 ohm + the J113 | 0.68 uF | -96.5 dBFS | owed |
| RLD 470 ohm + the J113 | 0.748 uF | owed | owed |

#### The speaker switch against a mains loss (2026-12-23, R141)

**What was wrong.** Two things kept the switch closed too long. After an un-mute the veto is held off (QVI, 1.7 s), so that the switch
can close muted; a mains loss inside that time could not open it either, until the timing node had fallen to the latch's own level:
182.8 ms after the loss, against 11 V on a rail at 75.2 ms. And with the hold over, CGX 0.68 uF opened it at 87.4 ms against 91.4.

**The cure** (QP3 gone again since 2026-12-27: "The mute and the dump are one thing")**.** QP3 (BC846B, 22k from TRIP, p1_block.py `hold=`) takes QVI's base when P1 trips: a real loss overrides the hold, an
ordinary un-mute, or a mains loss that leaves the rails up, keeps it. CGX is 0.47 uF (RGX 30k, 14.1 ms). The switch check at 0.47 uF
on the 39.04 V rail passes on every line (least SOA margin 3.49 against 2, opening step at most 1.63 x the standing DC against 2). P1's
and CGX's tolerance ends are corners by name (p1-low, p1-high, cgx-10, cgx+10).

**The mute's edge.** RB3S 10k -> 6.81k: the mute is engaged about 3.0 ms after a trip instead of 4.1, for the family's shared block.

**The mute's edge from both ends (2026-12-23, the second part).** Three changes, found with the mains lost just after an un-mute and with
the shunts at both ends of their data sheet:
- **C5 is out.** It sat between SUMME's wiper and its mute module, after C4 had already blocked the DC, and it held a charge at the node JB3D
  shorts. With the mains lost within about 0.3 s of an un-mute, JB3D closed 20 ms after JB3A / JB3B while the switch was still shut, and
  put C5's 0.12 V through the amp: 2.7 V at the speaker. No later shunt may short a node that holds a charge. The sound is the same: the
  four DIs correlate at 0.99998 or better at three settings, no third octave moves by more than 0.07 dB, and the hiss by 0.003 dB above 40 Hz.
- **RB3G feeds the gates ahead of RB3S**, so that they rest at 0 V while muted, not 0.1 V below it.
- **The shunts are PN4393s, not J113s, and RB3X is 3.3M.** The click of the mute in silence comes from the gates' capacitance, the time it takes on a
  loud note from the least VGS(off): a shunt of -0.5 V stays open to a loud note until its gate is at 0 V, and while it does the note empties
  the reservoirs the switch needs to open. With J113s no RB3S met both (whole amp, cold, 108 V, reservoirs -20 %):

| RB3S, RB3X, shunts | idle click, most capacitance (limit 8.67 mV) | loud loss, least VGS(off): rail time over opening time (at least 1.25) |
|---|---|---|
| 13.7k, 1M, J113 | 13.1 mV | - |
| 30.1k, 1M, J113 | 3.2 mV | 0.28 |
| 10k, 3.3M, J113 | 6.9 mV | 0.67 |
| 6.81k, 3.3M, PN4393 | 8.19 mV | 1.291 |

  Half the click was JB3C's gate charge, which goes through the whole front end: RB3X 3.3M starts it more slowly, and stops drawing the
  15 uA through RB3S that held gb3 up to 0.45 V low. The PN4393 (InterFET, IF35060.R00) has 60 % of the J113's gate-drain capacitance,
  5 mA of IDSS at least, a 40 V gate and less leakage; its VGS(off) range and its on-resistance are the J113's.
- **The parts** (maker's sheets, limits; status from the makers' own pages, 2026-12-23):

| | Central PN4393, TO-92 | InterFET PN4393, TO-92 | Central CMPF4393, SOT-23 | onsemi MMBF4393L, SOT-23 | InterFET J113 (before) |
|---|---|---|---|---|---|
| status | active, in stock | in the catalog, no status given | active | active | - |
| VGS(off), V | -0.5..-3 | -0.5..-3 | -0.5..-3 | -0.5..-3 | -0.5..-3 |
| on-resistance, ohm | 100 | 100 | 100 | 100 | 100 |
| IDSS, mA | 5..30 | 5..30 | 5..30 | 5..30 | 2 at least |
| gate-drain capacitance, pF | 4.0 at -5 V | 3.5 at -5 V | 4.0 at -5 V | 3.5 at -12 V | 5 at -10 V |
| the same at 0 V by the card's law | 9.8 | 8.6 | 9.8 | 11.8 | 14 (28 with the gate-source side) |
| gate leakage, nA | 0.1; 200 at 100 C | 0.1; 200 at 150 C | 0.5; 200 at 100 C | 1; 200 at 100 C | 1 |
| gate breakdown, V | 40 | 40 | 40 | 30 | 35 |

  The two TO-92s have the gate on the same leg and drain and source the other way round, so either side of the JFET may be the audio's: the
  nominal card has 12 pF on both (Ciss 14 pF max less the gate-drain part), more than any of the four, and every row covers every maker.
  The onsemi part is not on the parts list: up to 26 V stands across a gate rated 30.
- **JB3D is at SUMME's level wiper (mv), not at its mute wiper (mki).** At mki the shunt's leakage met the mute module's resistance as Master left 0,
  25k at its most: 36 mV at the speaker for a move from 0 to 0.2 in 5 ms at 85 C with J113s. At mv it is 2.9 mV at 70 C and 2.8 at 85 C, with the leakage of the leakiest part above. From Master 0.2 up the module is 2 ohm
  and the two places are one node.
- **The veto acts 1.9 ms later** (RVD 226k -> 249k). With the slowest shunt, the earliest veto (CVD -5 %, RVD -1 %, the divider and QVD's VBE) sets the cut and the
  latest the rails' ratio. The runs (limits -55 dB and 1.25):

| RVD | earliest: the cut | latest: the ratio | in hand, ms of delay |
|---|---|---|---|
| 226k | -55.4 dB | 1.349 | 0.1 / 4 |
| 243k | -60.5 dB | 1.338 | 0.9 / 3.8 |
| 255k | -67.5 dB | 1.281 | 2.0 / 1.4 |
| 249k, the final set | -62.9 dB | 1.291 | |


#### P1, the rail-level mute: four senses as parts (2026-12-16)

**What it is** (spice/p1_block.py, the shared block; supply.protection() adds it with the hold-ups, UH20_P1=0 leaves it out). Four
LM393B comparators (two SOIC-8 LM393BIDR, SLCS005AH: VIO +/-4 mV over -40..85 C) on +/-15 V against one LM4040BIM3-2.5 (SNOS633N
5.8: +/-21 mV over -40..85 C, note 3), fed 4.7k from +15 V. They watch the + hold-up (HP), the - hold-up (HM), the + main reservoir
(MP) and the - main reservoir (MM) through 0.1 % dividers (TE YR1B). Their open collectors are wired together on TRIP (p1t), pulled
to ground by 22k; any sense under its level pulls TRIP to -15 V. Hysteresis: from TRIP back to the + senses' taps (RxH), and through
a divider (RZx1 / RZx2) onto the - senses' + inputs. TRIP drives:
- QP1 (BC846B, common base, 22k emitter), which sinks the protection's mains-sense node (prqbb): the same path as a mains loss
  (Q_A dumps prt; the dump latch; recovery through the power-on sequence);
- QP2 (until 2026-12-27; since then QP1's dump mutes by itself, "The mute and the dump are one thing"; the same, its collector through a 1N4148 on QB3D's base prb3c, where QB3 / QB3M pull): B3, the mute, engages at once, the
  veto QMV reads it and takes the Darlington's base, and the controlled opening starts with the mute: the order by construction kept.
  Through QP1 alone the LED went out 38.2 ms after TRIP (prt's dump down to the latch's threshold), longer than the opening itself;
  with QP2 it goes out 1 us after TRIP (power_thump.py on a brown-out 120 -> 84 V, 7 s after power-on: TRIP at the + hold-up's
  26.74 V, VGS under 4.5 V 13.4 ms later, under 1 V 45.0 ms later). Inside the hold's window (B3 released at 5.1 s, the veto held
  off by QVI until 7.3 s, power_thump.py's power-on), QP2 still mutes at once and the switch waits for the latch (LED off 38.9 ms
  after TRIP): with Drive, Volume and Master 10 and a 1 V 196 Hz sine (19.9 V at the speaker), TRIP at 6.07 s, the speaker 19.8 V
  peak at +10 ms, 4.35 V at +20 ms, 0.61 V at +40 ms, 7 mV at +80 ms (B3's fade), the main rails never under 22.4 V: the mute stops
  the drain, so the LM3886's 10 V a side is never approached there.
- **No pin-8 line.** An optocoupler from TRIP shunting pin 8 was tried: it holds the LM3886 muted through power-up (the rails are under
  P1's levels) and lets go at once when the last sense rises, a 0.95 V step at the LM3886's output 0.3 us long, through the open
  switch's capacitances 50.8 mV band-passed at the speaker against the 8.67 mV bar (0.15 mV without it). The loop-closed mute keeps
  the LM3886 unmuted for sequencing; pin 8 stays RMUTE alone (18k: its own release at |V-| 11.6 V at the latest; 33k and 19.1 V when this was written). Its effect on the drain is the
  note below.

**Its levels** (falling / rising, V; the corners: reference +/-21 mV, offset +/-4 mV, both dividers +/-0.1 %, together +/-1.2 %):

| sense | parts | falling, nominal (low .. high corner) | rising, nominal |
|---|---|---|---|
| + hold-up (HP) | 97.6k / 10.2k, 715k from TRIP | 26.76 (26.45 .. 27.08) | 28.79 |
| - hold-up (HM) | 10k / 88.7k, 715k / 10k on + | 22.17 (21.91 .. 22.45) | 24.20 |
| + main (MP) | 69.8k / 10k, 261k from TRIP | 20.62 (20.38 .. 20.86) | 24.59 |
| - main (MM) | 10k / 82.5k, 332k / 10k on + | 20.62 (20.37 .. 20.88) | 24.64 |

HP is set by hand (E96 over 10k steps 0.57 V there, more than its window); the rest from p1_block.design().

**HP: the hold-up's level and the false trip; why 15000 uF** (holdup_check.py sections 2 and 6; every C at -20 %, the regulators
x 1.5, LM3886 IQ 85 mA max; the opening 23.3 ms at its slowest corner x 1.8 = 41.9 ms before VHR's 25.59 V input):

| hold-ups | HP needed at its low end | the music's least + hold-up at 108 V (section 6) | HP's high end | false-trip margin (floor 1.5 V) |
|---|---|---|---|---|
| 10000 uF (381LQ103M050J052) | 26.77 | 28.91 (chord, Sag 0) | 27.56 | +1.36: **fails** |
| 15000 uF (381LQ153M050K452) | 26.38 | 29.00 (chord, Sag 0) | 27.08 | **+1.92** |
| 22000 uF | 26.13 | - | - | - |

With 15000 uF the low end (26.45) is 0.07 V over the need: about 3.7 ms at the hold-up's fall after the loss, for P1's own delay to
the LED (comparator, QP1, the existing chain), still to be measured in the whole amp. The - hold-up never reaches its LM337s' limit
within 0.6 s at 15000 uF (needed 19.52 at 10000); HM is set 2.4 V under the music's - hold-up minimum less its tolerance window.
CDE 381LQ153M050K452: 15000 uF +/-20 %, 50 Vdc (63 V surge), ESR 0.028 ohm max, 4.80 A rms at 120 Hz / 105 C, 30 x 45 mm.

**The hold-ups at 15000 uF, against their parts** (the R2, 2026-12-16; supply_rails.py on the AN-2225 and holdup_check.py
section 3, nominal parts):
- Inrush, at rest (secondary amps, a half; holdup_check.py section 3):

| mains | event | primary pk, no hold-up | with the hold-ups | hold-up diode pk |
|---|---|---|---|---|
| 108 V | power-on | 36.64 | 64.45 | 49.02 |
| 108 V | mains back after 30 / 3 cycles | 28.94 / 6.30 | 14.53 / 3.56 | 10.99 / 2.12 |
| 120 V | power-on | 40.78 | 71.97 | 54.75 |
| 120 V | mains back after 30 / 3 cycles | 30.02 / 6.46 | 14.71 / 3.66 | 11.12 / 2.17 |
| 132 V | power-on | 44.93 | 79.50 | 60.48 |
| 132 V | mains back after 30 / 3 cycles | 30.96 / 6.60 | 14.88 / 3.76 | 11.22 / 2.21 |

- The diodes (onsemi 1N5401G, 1N5400/D rev. 12, Aug 2021): IFSM 200 A, one cycle (8 ms single half-sine-wave, the
  Maximum Ratings row; its I2t 200^2 x 8 ms / 2 = 160 A2s), IO 3.0 A average (resistive, TL 105 C), RthJA 53 C/W. Surge (the diode's current per half-cycle at
  power-on, holdup_check.py only=surge): at 132 V, 60.5 / 35.3 / 23.3 / 16.6 / 12.5 A in the first five
  half-cycles, the whole charge 18.4 A2s; the first peak is 30 % of IFSM and the whole event 12 % of the one-cycle I2t (108 V: 49.0 A,
  12.1 A2s).
  Repetitive: the sheet has no repetitive peak forward rating; running, the diode carries the regulators' 0.151 A average (+ side;
  0.104 A -) in peaks of 3.14 A at 132 V full load (2.77 A at 108 V), a peak / average of 21, at 5 % of IO; at the sheet's 1.0 V
  max forward drop that is 0.15 W, about 8 C over ambient at 53 C/W. The peak sits inside Figure 1's characterised range.
- The capacitors (CDE 381LQ153M050K452: 4.80 A rms at 120 Hz and 105 C; multipliers, 381LQ sheet: 45 / 60 / 70 / 85 / 105 C 2.35 /
  2.20 / 2.00 / 1.70 / 1.00; 50 Hz 0.93, 60 Hz 0.95, 120 Hz 1.00, 500 Hz 1.05, 1 kHz 1.08, 10 kHz up 1.15, 10-100 WV): their ripple
  is the regulators' charging at 120 Hz and its harmonics, 0.27-0.28 A rms at rest and 0.48 / 0.50 / 0.51 A rms at full load (108 /
  120 / 132 V). Against the 105 C rating with no multiplier credit (every component of it is 120 Hz or above, where the frequency
  multipliers are 1.00 or more): 0.51 / 4.80 = 11 %; at a 70 C ambient (x 2.00) 5 %. Voltage: under the main reservoir's crest, 38.98 V at 132 V
  rest (one diode down), open-circuit bound 40.6 V (the EMF's peak), against 50 V (63 V surge).

**The false trip, section 6** (108 V, every C -20 %, regulators x 1.5, IQ 85 mA, the thresholds at their high corner): the four
DIs at +12 dB (their loudest 4 s) and the held chord (opamp_headroom.py's stress set), as the engine's speaker voltage (Volume and
Master 10, Drive 0 / 10, Sag 0 / 10: 18.0-20.3 V peak, the pair's ceiling), clamped 1.6 V inside the reservoirs, into 8 ohm; and
the continuous 1 kHz sine at 32.4 V peak. 21 rows; the least margin is HP's on every row:

| signal (worst of its four settings) | + main trough | - main trough | + hold-up min | - hold-up min | least margin, V |
|---|---|---|---|---|---|
| chord (Drive 0, Sag 0) | 27.31 | 27.50 | 29.00 | 29.17 | +1.92 (HP) |
| puzzle lead | 27.60 | 27.85 | 29.05 | 29.22 | +1.97 (HP) |
| Red Rocks riff | 27.59 | 27.93 | 29.02 | 29.19 | +1.94 (HP) |
| Shape chorus lead | 27.53 | 27.89 | 29.03 | 29.20 | +1.95 (HP) |
| Shape rhythm | 27.34 | 27.62 | 29.04 | 29.20 | +1.96 (HP) |
| 1 kHz, 32.4 V peak | 27.90 | 27.96 | 29.06 | 29.20 | +1.98 (HP) |

(The music outworks the clipped sine on the main reservoirs: their least trough is 27.30 V against the sine's 27.88.) Sag 10
raises every row by 0.25-0.8 V.

**The LM3886's own minimum: the main senses** (the criterion: when the switch current falls under 10 %, each main rail at 10 V
or more, in the worst corner; threshold to 10 V at least 1.25 x the opening). holdup_check.py section 4a, the switch held closed (the
drain runs on: worst mains phase of 12, the clipped sine at 32.4 V, IQ 85 mA, dropout 1.6 V, C -20 %), ms from the main threshold
T to 10 V a side, the same at 108 and 132 V:

| T (V) | 13 | 14 | 15 | 16 | 17 | 18 | 20 | 22 | 24 | 26 | 27 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ms | 17.0 | 22.0 | 26.3 | 31.0 | 35.1 | 39.0 | 46.3 | 53.2 | 60.0 | 66.1 | 69.1 |

1.25 x 23.3 ms = 29.1 ms needs T >= 15.6 V at the low corner; the false-trip floor puts the high corner at or under 27.30 - 1.5 =
25.80 V. Placed between them: MP / MM 20.62 V nominal, low corner 20.37 (+4.77 V over 15.6; 47 ms to 10 V, 2.0 x the opening), high
corner 20.88 (+4.92 V under 25.80; 6.4 V under the music's least trough). The two margins balance.

Section 4b, the event itself (P1's main sense at 20.75 V, the switch at its corners; earlier main thresholds, the same rows within the
4a table): the trip comes 22-28 ms after the loss at 108 V, 38-48 ms at 132 V; the switch current falls under 10 % 22.7-23.7 ms later,
with the main rails at +15.07..15.41 / -15.45..-15.73 V (5 V over the 10 V); the note's current envelope at the trip +0/5/10/15/20/25
ms is 0.97 / 0.90 / 0.84 / 0.78 / 0.72 / 0.02 (no rise: the switch's own cut from 90 % to 10 % takes 1.7-1.8 ms at its end, the rest is
the rails' sag on the clipped note), and the band-passed speaker falls under the 8.67 mV bar for good 30.5-35.6 ms after (what is
left after < 10 % is the note's tail at 0.5-0.9 V band-passed, falling, no transient). With no signal, the sense trips 116 ms after the
loss at 108 V (no trip in 250 ms at 132 V; the rails hold 30.6 V): the switch carries nothing either way.
S1 alone (the hold-up's sense, no main sense): no trip within 250 ms of the loss, the main rails reach 10 V at 91-97 ms with the
switch closed and fall to about 2.8 V. **S1 alone fails the chip row**; the main senses are what pass it.

SNAS091C: under-voltage protection below |VEE| + |VCC| = 12 V, and "the output of the LM3886 is brought to ground before the power
supplies such that no transients occur at power-down". 10 V a side is therefore a sufficient condition, not the requirement; the
requirement is the speaker inside the power-event bar through the whole event: the 4b rows above (band-passed speaker under 8.67 mV
within 35.6 ms of the cut, no rise of the envelope).

**Pin 8 from the same sense (a note; not built, see above).** Driven from TRIP (in 4b, the amp muted 0.1 ms after the trip), the
switch's current is under 10 % 1.2 ms after the trip, with the main rails at 20.7 V: the pin would stop the drain at once. Its timing
has no figure in SNAS091C, and it costs the power-on row, so it is left out.

**The slow brown-out: the README's mute-below figure** (section 7: the mains falling linearly 120 -> 75 V over 10 s; every C -20 %,
regulators x 1.5; P1 at its nominal / low / high corner; every trip is on HP):

| playing | trip at mains, nominal (low .. high corner), V rms | main rails at the trip |
|---|---|---|
| the clipped sine, 32.4 V peak | 99.5 (98.5 .. 100.7) | +26.42 / -26.44 |
| nothing | 95.8 (94.7 .. 96.8) | +27.44 / -27.62 |

README: "On mains below about 100 V (95 V when idle) the amp mutes and opens its speaker switch; it recovers when the mains return."
(Nominal capacitors and loads: brownout_nomc row, below.)
The conditions beside the figure (the acceptance, 2026-12-16): "about 100 V" is the amp held at full power, the LM3886
clipping continuously on its rails (a 1 kHz sine at 32.4 V peak into 8 ohm, about 65 W): louder than any knob setting drives it
(the engine's loudest DI and chord renders give 18.0-20.3 V peak at Volume / Master 10, Drive 0 / 10, Sag 0 / 10: the pair's
ceiling), so it is the highest the trip goes at any Sag and any loudness. "95 V when idle" is no signal, at any Sag (Sag's element acts
only on signal). Between them, playing at any level and any Sag, the trip falls between the two (every trip is on HP, the hold-up
behind the regulators, which the playing loads only through the main reservoir's trough).

**Dips and recovery, the whole amp** (power_thump.py drop=9:D at 108 V, at rest, 9 s after power-on; P1 in, the hold-ups 15000 uF):

| dip | P1 | the AC sense | least + hold-up / main + | switch | speaker band-passed (bar 8.67 mV) |
|---|---|---|---|---|---|
| 3 cycles (50 ms) | no trip | rides through (prt 19.5 V) | 30.20 / 30.67 | stays closed | 3.7e-6 mV, PASS |
| 10 cycles (167 ms) | no trip | mutes at +120 ms, opens +165 ms | 29.02 / 29.16 | recloses 2.43 s after | 0.75 mV, PASS |
| 30 cycles (500 ms) | trips at +397 ms, TRIP back up at +529 ms (the rising levels, 29 ms after the mains returns) | mutes +120 ms, opens +165 ms | 25.67 / 25.43 | recloses 2.80 s after | 0.75 mV, PASS |

Every interruption long enough to mute ends in one power-on sequence; P1's trip inside the 30-cycle dip comes after the AC sense has
already muted and opened, and its release (the rising levels, 28.79 V + hold-up nominal) adds no second sequence. The + hold-up's
least, 25.67 V, is 0.08 V over VHR's 25.59 V input (at rest: the AC sense's mute has already stopped the music's drain).

**Power-off while playing, the RB question** (SNAS091C application note 5: RB keeps current out of the + input "upon power-down of the
system due to the low input impedance of the circuitry when the under-voltage circuitry is off", below 1.5 V supplies). power_thump.py,
120 V, Drive / Volume / Master 10, 1 V at 196 Hz (19.9 V at the speaker), mains off at 8 s: P1 trips +59.8 ms (B3 lit at once), VGS
under 1 V +104.9 ms; a main rail falls under 1.5 V at +2.69 s, when the hold-ups are still at +6.8 / -14.7 V and the small-signal
+/-15 V at +4.8 / -12.7 V: the op-amps outlive the LM3886's supplies, as the note's case. The LM3886's + input node (combo-ss's pin,
the level stage's kb behind RLP) is under 1.97 V from then on (B3 muted, the SK high-pass after it), so through RLP 1k the
current is at most (1.97 - 0.5) V / 1k = 1.5 mA, 1.97 mA with no junction drop. The macro does not model the note's low-impedance
path to the output, so the speaker and RLD (470 ohm at the speaker side) read 0 V there; with the switch failed closed (a 6.6 mOhm
short across it) the same rows: |V(pin)| under 1.97 V, the rails under 1.5 V at +2.57 s. Bound, not simulated: if the + input passed
straight to the output at those 1.97 V, through 1k into the 8 ohm speaker (switch failed closed) 15.6 mV raw, over the 8.67 mV bar;
the movement is slow (the rails' collapse, seconds) and the bar is band-passed from 20 Hz, but the model gives no figure for that, so
so RLP was raised to 2.2k in tree_L (2026-12-16): the raw bound 1.97 V / 2.2k x 8 ohm = 7.1 mV, under the 8.67 mV
bar, and 0.9 mA at most into the pin; its cost there: Master 0 hiss +0.05 dB, worst speaker DC +1.2 mV (36.5 mV), the LM3886's worst
phase margin 51 -> 47 degrees with an assumed 10 pF at its input. The row closes on 2.2k when tree_L is merged. (power_thump.py runs the other op-amps on ideal rails,
so the 1.97 V is an upper bound for the op-amps' outputs at that time; the level stage's tree_L, with its own SK at ko, is where the
row belongs once merged.)

**Not yet run (ruled):** the mid-note opening in the whole amp (4b covers it on the supply model; with QP2 the mute also
engages at the trip, so 4b's unmuted drain is the worse case); the fault, coil and jack rows; the full power table and l91.

#### The mains side (2026-12-24, R163): one fuse, two fuses, one thermal cutoff, no soft start

**There is no soft start.** Until 2026-12-24 the model put 47 ohm in the primary for the first 0.5 s, shorted by a relay. Neither was in the parts list: a leftover of the Sag element that was
never built. It is gone from the model, not added to the amp: a relay that fails open would leave the resistor carrying the amp's whole current, and the parts stand the switch-on without it.
`bom_check.py` now fails on any source of the netlist that nothing declares, and on any that acts by the clock; it had looked at parts only, and the 47 ohm sat inside the transformer's expression.

**The parts** (`hardware/verify/mains_side.py`: the AN-2225 from its maker's load test, 1.786 ohm of primary, 0.169 ohm each secondary; "mains_side: 0 FAIL"):

| what | part | what it is for |
|---|---|---|
| F1, live lead | T6.3A, melting I2t 198.5 A2s | a short on the mains side or in a winding |
| F2, F3, one lead of each secondary, ahead of the bridge | T5A, 111 A2s | a shorted reservoir, diode or chip |
| TCO, clamped to the transformer, in the primary | SEFUSE SF94R0, opens at 94 C (92 to 96), may sit at 84 C | an overload that no fuse opens for |

**Switch-on.** The transformer's sheet gives no inrush, so the core's share is a bound: one half-cycle at the mains' peak over the primary's resistance alone (45.5 A2s at 132 V; the winding's own
inductance makes the real one smaller). How often a fuse stands a pulse is its maker's table (nominal melting I2t: 29 % 10,000 times, 38 % 1,000 times).

| mains, worst phase | F1, with the core's bound | F2, F3 | bridge's peak, of 200 A |
|---|---|---|---|
| 108 V | 18 %: 100,000 or more | 21 %: 100,000 or more | 89 A |
| 120 V | 22 %: 100,000 | 26 %: 30,000 | 99 A |
| 132 V | 26 %: 20,000 | 31 %: 5,000 | 110 A |

The least a fuse must stand is 3,000 of the worst ones: once a day for eight years, when almost none falls on that phase at 132 V.

**Running.** A full-power sine without end into 8 ohm at 132 V: 1.35 A in F1 (21 %), 3.10 A in F2 and F3 (62 %; the worst one found by search
draws 3.00 A). A 4 ohm speaker by mistake, the worst sine without end, 108 V: 2.09 A (33 %) and 4.81 A (96 %; at 132 V the chip's shutdown keeps it under that).

**A short.** A shorted reservoir or bridge diode puts 59 to 90 A rms through the worse secondary: its fuse opens in 14 to 32 ms, 0.3 s at the longest its sheet allows, the winding by then at most
13 C hotter.

**An overload that no fuse opens for.** A time-lag fuse may hold 1.5 times its rating for ever: F1 alone 9.4 A, 319 W in the copper. With F2 and F3 it is 7.5 A in each secondary, 38 W against
the 11 W at its rated current. That is the cutoff's. The transformer's sheet names no insulation class, so class A is taken: a winding at most 100 C in the worst normal use and at most 150 C when the
cutoff opens ([COSEL's table](https://www.cosel.com/en/contact/product/faq/a0066.html) for IEC 62368-1: a manufacturer's summary, not the standard itself). The cutoff is open by 99 C at the surface.
The winding is hotter than the surface by the heat that has to get out: 10 C at the 8.9 W of the worst normal use (assumed), so 47 C at this overload's 42 W, core included: 146 C.
It would reach 150 C at 1.56 times the fuses' rating. Between 1.5 times (an hour at least) and 2.1 times (120 s at most) the fuse's sheet promises nothing, so
from 1.56 times to where the fuse surely opens no part here is certain to hold the winding under 150 C. That takes a fault that draws a steady 8 to 10 A from each secondary: a part that half fails,
neither a short (its fuse opens in milliseconds) nor any speaker (the 4 ohm mistake draws 4.8 A at most). No part of this amp is known to fail so. The cutoff may sit at 84 C for a week at its rated current (its maker's test). The surface, by free convection and radiation from the top and the side, nothing through the foot, 40 C outside and 8 C more in the box:

| case, no pause | core, by the maker's test | copper | surface | winding |
|---|---|---|---|---|
| 8 ohm, the worst playing (+12 dB), 132 V | 3.9 W | 4.9 W | 69 C | 79 C |
| 8 ohm, the worst sine, 132 V | 3.9 W | 6.1 W | 72 C | 83 C |
| 4 ohm by mistake, the worst playing, 120 V | 2.0 W | 12.9 W | 81 C | 98 C |
| the same, 108 V | 0.9 W | 12.5 W | 79 C | 94 C |
| the same, 132 V | 3.9 W | 9.6 W | 79 C | 94 C |
| 4 ohm by mistake, the worst sine, 108 V: a fault | 0.9 W | 15.6 W | 84 C: the cutoff may open | 118 C when it is open at 99 C |

The cutoff was the SF90R0 (holds 79 C) until the search: it left 9.5 C of room at the worst playing, where 10 is asked. The SF94R0 leaves 14.5 C, and 2.7 C at the worst playing into 4 ohm.
These are ESTIMATES (the 10 C from surface to winding at 8.9 W is assumed): **measure the surface and that step on the first build** (Calibration, step 7). A full-level test tone left on into 4 ohm,
or hours of the 4 ohm mistake in a badly aired case, may open the cutoff. It does not reset: find the overload first, then replace it.

**Why the resistors.** (2026-12-24, R168) Each secondary carries 0.41 ohm after its fuse (two 1.2 ohm and one 1.3 ohm 10 W cemented
wirewounds in parallel, `supply.py` `R_SECS = (1.2, 1.2, 1.3)`, Vishay AC10 `AC10000001208JAB00` and `AC10000001308JAC00`) to hold down
reservoir charging pulses, keeping the transformer winding at or under 100 C when playing at +12 dB into a 4 ohm speaker by mistake at
108, 120, and 132 V while moving the sound by under 0.001 LU (0.1 LU limit at Master <= 5, 0.5 dB at Master 10).

**A resistor that opens.** (2026-12-24, R170) A single fault passes if the amp plays on, goes silent without DC, or is muted by the detector,
with no other part over its rating. With any one of the three secondary resistors open the remaining two stay within their 10 W rating even
into 4 ohm by mistake (`verify/mains_side.py`), and with all of one side open the amp ends safely.

#### VHR's op-amps through power-on and power-off, in two parts (2026-12-16)

**Why two parts.** With the blend in parts (discrete=1: BN1-3 as OPAMPX on VHR) the whole-amp run stalls: 0.03 s in 5 s, then from
0.0295 s (VHR passing 3.0 V at power-up, BN2's output 2.5 V, half a volt under it) about 0.009 s of circuit time per wall-clock
minute (600 s reach 0.083 s). Tried on the same netlist, 600 s each: gear maxord=2 reached 0.081 s (no gain); abstol 1e-9 / chgtol
1e-12 and the pan pot's 1 mOhm end floor (blocks.blend's lo; the P11's own end resistance is 2 ohm, pots.RE) were queued and not
finished inside the hour. So, as decided: (a) the whole amp with the Drive buffers (BUF1 / BUF3 / BUFD on VHR) in full and the blend as
its macro; (b) the blend alone in parts (blocks.blend as discrete=1 builds it, BN1-3 OPA197X = OPAMPX on VHR, 6.8k load), its
inputs b1c / bd / lref and VHR as sources replaying (a)'s nodes (XSPICE filesource, every point where one moved 0.2 mV).

**The rows** (power_thump.py, pair card, 108 V, Drive / Volume / Master 10, P1 and 15000 uF hold-ups; power-on, then the mains off at
4.0 s, to 7.5 s: VHR from 21.5 V down to 0.35 V; SBOS737C 6.1: signal input pins (V-) - 0.5 .. (V+) + 0.5 V, +/-10 mA):

| op-amp (part) | inputs above VHR, most | below 0, most | largest steering-diode current |
|---|---|---|---|
| BUF1 (a) | 0.000 V | 0.000 V | < 0.05 uA |
| BUF3 (a) | 0.000 V | 0.000 V | < 0.05 uA |
| BUFD (a) | 0.000 V | 0.000 V | < 0.05 uA |
| BN1 (b) | 0.000 V | **0.583 V** (bnc, at 6.31 s) | 0.061 mA |
| BN2 (b) | 0.000 V | 0.000 V | < 0.05 uA |
| BN3 (b) | 0.000 V | 0.000 V | < 0.05 uA |

VHR never falls under the 18 V supply (min +0.000 V). Speaker: power-on 0.072 mV, power-off 0.286 mV band-passed (bar 8.67).
**BN1's input fails the voltage line by 0.083 V**: at power-off b1c falls faster than the 9 V reference, and CRF1 (10 uF) takes bnc
under ground until the pin's own diode holds it at -0.58 V. The current (0.061 mA) is far inside +/-10 mA, but SBOS737C's table gives
the voltage and the current as separate limits, with no "if current-limited" note, so the row fails as the sheet reads. A fix in
parts: a Schottky from ground to bnc (BAT54: about 0.25 V at 0.06 mA) holds the pin above -0.3 V; not applied here (the blend's
parts are blocks.blend's, still on the MCP41HV51 values; to be ruled). The paper bound beside it: 0.37 mA at most into any
of these pins (SBOS737C 6.1: +/-10 mA), unchanged.
**Held until ANTRIEB's blend is in** (the lead, 2026-12-16): the row is re-run on the merged tree with ANTRIEB's blend parts, and it
is on the merge gate (below) as "no input outside its absolute maximum at power-off on the merged tree".

#### The op-amps on their supply pins, and the all-stage range check (2026-12-15)

**Every power-event row in this file is provisional** (2026-12-15) until it is re-run, once, on the corrected
supply model (the transformer as a named part with its maker's EMF and winding resistances; today's model reads about 3 V low at
nominal mains). Until this port the front end's op-amps ran on constant rails through every power event.

**The port.** rhythm.OPX_STAGES maps each op-amp stage to its part and supply nodes; in the power-event netlists (opx) opamp() puts
a listed stage on opampx.lib's OPAMPX with its pins on those nodes (input range, steering diodes, load-dependent swing, current
limit, live supply). A part or supply change is a table entry. Today's parts:

| stage | part (sheet) | supply | input range | output (10k) | supply min |
|---|---|---|---|---|---|
| BUFI | OPA1655 (SBOS901C 6.6 / 7.4) | vcc15 / vee15 | (V-) .. (V+) - 2.25 | 0.25 V from either rail (at 2k) | 4.5 V |
| BUF1, BUF3, BUFD; the blend's BN1-3 | OPA2197 halves (SBOS737C) | VHR (21.5 V) / 0 | (V-) - 0.1 .. (V+) + 0.1 | 125 mV | 4.5 V |
| BD2, BRF | OPA2197 halves (SBOS737C) | dd (18 V) / 0 | as above | 125 mV | 4.5 V |
| SHB, SHP, SHQ; BLMK | OPA2197 halves (SBOS737C) | dd (+18 V) / vee15 | as above | 125 mV | 4.5 V |
| BMKF, BMK | OPA2140 (SBOS498F 6.7 / 6.3) | vcc15 / vee15 | (V-) - 0.1 .. (V+) - 3.5 | 0.2 V | 4.5 V |
| DCB | OPA197 (SBOS737C) | vcc15 / vee15 | as the OPA2197 | 125 mV | 4.5 V |
| DCS | LT1012 (LTC sn1012 1012afbs, rev. B; read from a mirror of the LTC file) | vcc15 / vee15 | +/-13.5 V at +/-15 V: (V-) + 1.5 .. (V+) - 1.5 | +/-13 V: 2.0 V from either rail | +/-1.3 V (0..70 C, Note 3) |

(2026-12-16) The parts and supplies follow lmk15 (3bd90e8: the shelves and the makeup BLMK on OPA2197s at +18 / -15 V, the followers
and the blend on the headroom rail VHR). The LT1012 (opampx.lib LT1012X): its back-to-back input diodes are in (the sheet's
Applications Information; Note 2), its short-circuit current is the 25 C typical of TPC19 (+14 / -12 mA, no minimum given), its
bandwidth TPC16 / 17's (about 0.8 MHz, 70 degrees). Analog Devices' own server does not answer from here, Mouser's neither; the sheet
read is the Linear Technology file 1012afbs as mirrored (xdevs.com), not a distributor's copy.

Not ported, each an ideal source with no supply pins and no input range, marked in the power-event netlists by a line naming its
part (rhythm.UNPORTED): EBS (the LEDs' bias level shifter, an OPA2134 half), BCL (Clip's drive, PGA2311PA + an OPA2134 half), BREF
(Clip's return, PGA2311PA + OPA2134 halves), BVR (the return reference's buffer, an OPA2197 half), BREC (the limiter's precision
rectifier, two OPA2197 halves on +18 / -15 V) and lmk15's BLMR (the makeup's rest follower, an OPA2197 half). Open.

**The all-stage check** (power_thump with the port, minimum mains -10 %, the speaker switch at its slowest release: worst corner,
VGS(th) 2.1 V at 25 C; a 1.5 V 220 Hz sine at Volume / Master 10, full power; mains event at 7.5 s; "live" = the LM3886 unmuted by
its pin-8 current, lmm > 0.5):

- Power-off while playing: dd leaves regulation at +17 ms, vcc15 at +31 ms; the LM3886 mutes at +90 ms, the switch opens at +191 ms.
  No op-amp leaves its input range or its supply minimum while the switch is closed and the LM3886 live. Between the mute and the
  switch's opening SHB (from +100 ms), SHP / SHQ (+168 ms), BRF (+103 ms) and BD2 (+144 ms) leave their input ranges, behind the
  muted LM3886 (80 dB min, SNAS091C). The makeup (BMKF / BMK) leaves its range at +234 ms, BUFI at +224 ms, both after the switch.
- 7-cycle dropout (ridden through, the switch closed throughout; the LM3886 muted +90..+118 ms): SHB, BRF, BD2 leave their windows
  only while the LM3886 is muted; everything else stays inside. The speaker reaches 22.47 V peak after the return (20.03 V before).
- In both: BUF1 and BUF3 are at their output swing limit (within 125 mV of 18 V or 0 V) for 37-38 % of the time in normal playing at
  this setting, before any event: the J201 drains they follow swing to the rails. Their inputs stay in range.
- The LM3886 itself is under its 20 V minimum supply (|V+| + |V-|, SNAS091C operating ratings) from +82 ms, 8 ms before its pin-8
  mute (lmm 0.67 there).

This is on today's supply model; the rail-level mute (P1, approved in form) is designed so that the answer does not depend on the race
between the reservoirs and the mains-loss detection.

### In the netlist and in the engine
- (2026-12-16) The solver, not the circuit: Clip's attribution runs on this tree stopped with "timestep too small ... j177-instance
  jrs" (hot Clip 0 at 0.238 s, lead Clip 10 at 44 ns) with the fast start fully off (drain 2 at 10.8-14.8 V, so Vgs 5.2 V or
  more against a 2.5 V worst cutoff). The J177's gate sits at picoamp currents behind RRG's 10M, and ngspice's default absolute current tolerance
  (abstol 1 pA) drives its step control to 3e-18 s. `rhythm.SOLVER` (gear, reltol 1e-3, abstol 1e-11: combo-ss 974b295's set,
  emitted ahead of every netlist's .tran) cures it: both decks then ran past the abort point (lead Clip 10 to 20 ms, hot Clip 0 to
  0.26 s), and abstol 1e-11 alone does as well. The circuit's smallest current that matters is mA. The part and its BOM rows are
  unchanged: tree_S's LM3886 reference is still the 10 s servo (10M / 1 uF), which needs the fast start (combo-ss's common-mode
  reference does not, so it dropped it).
- `rhythm.py`: the fast start (RSW, JRS, RRG) is in the signal path. On the ideal supply prt is a source at its rest (VPRT, 20.038 V,
  the real supply's settled value). On the real supply (`supply=rheo|active`) `supply.protection()` builds every part above,
  `supply.lm3886_live()` the LM3886 on its live rails with pin 8, and `supply.speaker()` the speaker behind the speaker switch, all of it
  as parts (`spk_switch.py`: Vishay's own VOM1271 model, ported to ngspice; a VDMOS card for the CSD19536KCS fitted to its data
  sheet (softsw; the IRLB4030's until then), no vendor card used; the TVS from its table). Its LED's series resistance is 0.1 ohm,
  not the vendor card's 1 uOhm, which
  stalls ngspice's timestep in the whole netlist (1.7 mV more VF at 17 mA, inside the data sheet's 1.2-1.6 V). And its fast turn-off's
  sense switch (W1, a CSW) holds at 9 uA instead of Vishay's 10 uA (It 10 uA, so on above 19 uA and off below 1 uA): with It = Ih the
  off threshold is exactly 0 A, an off Darlington's pA of leakage kept the turn-off disengaged, and the gates bled down over seconds,
  so no negative DC fault opened the switch (-28 V included: VGS still 2.0 V 17 s after the fault). Checked against the data sheet (doc. 83469 rev. 1.9, p. 2,
  Switching Characteristics: toff 65 us typ at IF 20 mA, CL 200 pF; p. 3, Fig. 5: about 60-70 us over IF 10-50 mA): the patched
  model takes VGS from the LED's 1 uA to 1.0 V in 65 us on the block's testbench (the LED ramped down over 2 ms, 0.1 uA left) and in
  58 us in the whole amp at a -28 V fault; the original never turned off. The turn-off switch itself (S1, 1 ohm) is Vishay's. `power_thump.py` calls
  the switch closed above VGS 4.5 V and open below 1.0 V (under the CSD19536KCS's VGS(th) minimum up to 150 C). `protect=0` leaves
  them out (sag.py's
  tests, whose signal falls inside the power-up sequence).
- **The real supply's node names** (the bp / bn collision): supply.py's internal nodes now carry an s prefix (ssa / ssb, sta /
  stb, sbq / sbm, sbp / sbn; sxp / sxn in the active element), and rhythm.py's Clip bias node is lbn. bn had collided with the Clip
  bias node and tb with the treble pot's bottom, so the real-supply modes ran a wrong circuit; they run as written now, and the LM3886
  on them is the difference stage (until now the real-supply LM3886 was 4.93 x V(pin), the reference ignored).
- **`sag.py`** (the v0.3 element experiments on the real supply) runs again; it had failed since round 6 (it included the level-1 J201
  card while the power stage uses J201MX), and it now runs the element alone (esag; protect=0). Rheostat against the active element:
  the speaker within -103 to -122 dB, the rails within 3.2-3.9 mV (27-30 mV at Sag 0: the active element's relay contacts), from Sag 0
  to 10, step and pluck; `startup`: the FET's peak 192-259 W without the soft-start, 31-54 W with it, as v0.3 recorded (190-260 /
  31-54 W). Its rails rest lower than v0.3's table (29.44 against 29.95 V at Sag 0): the rest load is now the whole amp's (fid05).
- **The rest load:** the switch's LED through its 1.6k (16.998 mA, measured), Q_A's pull-up (0.0625 mA) and prt's 100k (0.094 mA)
  draw 17.155 mA from the + reservoir, and the mute pin 0.82 mA (not 1.2) from the - one (supply.py's REST_LOAD; the engine's IQP
  0.211735 -> 0.2288895 A, IQN 0.172995 -> 0.172612 A; with the G9EB relay the + draw was 87.86 mA, IQP 0.299591, and with the
  G2RL-1-E 16.92 mA). The rails rest at + 29.4374 / - 29.5819 V in ngspice, the whole netlist (+ 29.4376 / - 29.5805 V in the
  engine), 44 mV / 1 mV below fid05's; rhythm.py's ideal rails follow.
- **In the engine** is the fast start's off state, which is all of it that remains in the circuit once it has started: the J177's
  gate-source capacitance at its 10.598 V of reverse bias (the card's 17.4 pF, M 0.4, PB 0.6: 5.397 pF) in parallel with the reference's
  1 uF (REF_C). Its gate-drain capacitance couples drain 2's buffer to the gate node, which the 10M ties to prt (22 uF: AC ground); in
  ngspice the netlist with and without the J177 differs at the reference by 0.3-1.2 uV rms (-114 to -122 dB re the speaker) at
  the defaults and the hottest settings (Volume / Master / Sag / Drive 10 with Clip 0 and 10, at 220 Hz and 82 Hz). At the speaker the
  difference is under ngspice's own floor there: a do-nothing 1e15 ohm in the J177's place moves the hot speaker -69 dB, the J177
  -80 to -93 dB. The J177's leakage moves the reference +54 uV and the speaker -1 uV in ngspice; at the data sheet's IGSS limit (1 nA
  at 20 V, 25 C) it would be 10 mV at the reference, under 1 mV at the speaker (the global loop takes the reference's DC). The power-up sequence (the fast start, the
  mute, the speaker switch) and the closed switch (softsw: 4.7 mOhm typical, 9.8 mOhm max hot, in series with the speaker's 6.4 ohm,
  after the jacks' tap: -0.007 to -0.013 dB) are not in the engine: it starts at the circuit's steady state, where they are settled.
- **Engine against ngspice** (`compare.py`), as before to 0.1 dB at the speaker: the defaults -65.5 dB, Drive 9 -59.0, Presence 0 / 10
  -66.9 / -64.4, Volume / Master 1 -67.7, Volume 0.3 / Master 3 -67.8; at Volume / Master 10 and 1 V, Sag 10: Drive 10 -57.3 (was
  -57.2), Clip 10 and Drive 10 -48.4 (-48.4), Drive 0 -49.8 (-49.7); Clip 10, Drive 10, Sag 0 at the panel's Volume / Master -52.7
  (-52.7). Renders against c5464bb's CLI (the puzzle lead and the onset stimulus, the defaults and five hot settings, REC and AMP):
  -135.4 dB residual at worst (with the switch folded in). The goldens match to -149.5 dB or better (not regenerated).

### Verified: `hardware/verify/power_thump.py`
The whole netlist on the real supply (rheostat element at 0; run with the 47 ohm soft start that the model carried until 2026-12-24 and the amp never had), every capacitor
discharged at t = 0, no input signal, the speaker switch as parts (`spk_switch.py`). (This table and its notes are power05's, before
softsw: the abrupt IRLB4030 switch on prt's threshold. softsw's runs are in "The soft switch and the order by construction".)
Power-on at 0, power-off at 6 s (`toff`); dropouts
at 4 s for 100 ms and 1 s and back (`drop`). "Speaker" is the speaker's terminals after the switch; "out" the LM3886's output (what the
AMP and REC jacks see). DC is the mean over 20 ms at +100 ms, and over 100 ms from 50 ms after the switch closes (or the phase's last
100 ms when it does not close). The switch counts as closed above VGS 4.5 V and open below 1.0 V. The speaker peaks of up to 0.175 V
at the instant it opens are the speaker's own inductance letting go of its few-milliamp standing current into the opening switch,
not a signal from the amp.

| knobs | event | speaker peak, V | speaker DC +100 ms, mV | speaker DC after the switch closes, mV | out peak, V (s) | AMP / REC peak, dBFS | switch, s | out in the 1 ms after opening, V |
|---|---|---|---|---|---|---|---|---|
| clean defaults, Clip 0 | power-on | 0.00458 | 0.00 | +4.49 | 0.00485 (1.990) | -79.9 / -94.7 | closes 2.508 | 0 |
|  | power-off (6 s) | 0.0687 | +2.28 | (open) | 0.00233 (6.000) | -86.3 / -92.5 | opens 6.11 | 0.00229 |
|  | dropout at 4 s, 100 ms, back | 0.00344 | +3.37 | +1.56 (stays closed) | 0.00344 (4.000) | -82.9 / -175.6 | stays closed | 0 |
|  | dropout at 4 s, 1000 ms, back | 0.101 | +2.31 | +2.05 | 0.0469 (6.211) | -60.2 / -79.2 | opens 4.11, closes 7.428 | 0.00338 |
| clean defaults, Clip 10 | power-on | 0.00753 | 0.00 | +7.38 | 0.0108 (1.289) | -73.0 / -87.8 | closes 2.508 | 0 |
|  | power-off (6 s) | 0.114 | +3.76 | (open) | 0.00383 (6.000) | -82.0 / -88.2 | opens 6.11 | 0.00376 |
|  | dropout at 4 s, 100 ms, back | 0.00565 | +5.54 | +2.57 (stays closed) | 0.00566 (4.000) | -78.6 / -175.7 | stays closed | 0 |
|  | dropout at 4 s, 1000 ms, back | 0.175 | +5.55 | +3.34 | 0.0807 (6.211) | -55.5 / -74.5 | opens 4.11, closes 7.428 | 0.00555 |
| Drive 10, Clip 0 | power-on | 0.00457 | 0.00 | +4.49 | 0.00485 (1.989) | -79.9 / -94.6 | closes 2.508 | 0 |
|  | power-off (6 s) | 0.0685 | +2.28 | (open) | 0.00233 (6.000) | -86.3 / -92.5 | opens 6.11 | 0.00229 |
|  | dropout at 4 s, 100 ms, back | 0.00344 | +3.37 | +1.56 (stays closed) | 0.00344 (4.000) | -82.9 / -174.5 | stays closed | 0 |
|  | dropout at 4 s, 1000 ms, back | 0.103 | +3.37 | +2.05 | 0.0468 (6.211) | -60.2 / -79.2 | opens 4.11, closes 7.428 | 0.00338 |
| Drive 10, Clip 10 | power-on | 0.00752 | 0.00 | +7.38 | 0.0108 (1.289) | -73.0 / -87.8 | closes 2.508 | 0 |
|  | power-off (6 s) | 0.114 | +3.75 | (open) | 0.00383 (6.000) | -82.0 / -88.2 | opens 6.11 | 0.00376 |
|  | dropout at 4 s, 100 ms, back | 0.00565 | +5.54 | +2.56 (stays closed) | 0.00566 (4.000) | -78.6 / -174.5 | stays closed | 0 |
|  | dropout at 4 s, 1000 ms, back | 0.174 | +5.54 | +3.35 | 0.0805 (6.211) | -55.5 / -74.5 | opens 4.11, closes 7.428 | 0.00555 |
| Volume / Master / Sag 10, Clip 0 | power-on | 0.00445 | 0.00 | +4.39 | 0.0538 (1.290) | -59.0 / -74.7 | closes 2.508 | 0 |
|  | power-off (6 s) | 0.0678 | +2.26 | (open) | 0.0023 (6.000) | -86.4 / -92.6 | opens 6.11 | 0.00227 |
|  | dropout at 4 s, 100 ms, back | 0.0034 | +3.33 | +1.54 (stays closed) | 0.0034 (4.000) | -83.0 / -176.0 | stays closed | 0 |
|  | dropout at 4 s, 1000 ms, back | 0.0998 | +3.33 | +0.12 | 0.114 (6.211) | -52.5 / -71.6 | opens 4.11, closes 7.428 | 0.00334 |
| Volume / Master / Sag 10, Clip 10 | power-on | 0.00715 | 0.00 | +7.05 | 0.0966 (1.290) | -53.9 / -69.6 | closes 2.508 | 0 |
|  | power-off (6 s) | 0.11 | +3.63 | (open) | 0.0037 (6.000) | -82.2 / -88.5 | opens 6.11 | 0.00364 |
|  | dropout at 4 s, 100 ms, back | 0.00546 | +5.36 | +2.48 (stays closed) | 0.00547 (4.000) | -78.9 / -175.6 | stays closed | 0 |
|  | dropout at 4 s, 1000 ms, back | 0.168 | +5.36 | +0.31 | 0.19 (6.211) | -48.0 / -67.1 | opens 4.11, closes 7.428 | 0.00536 |
| Volume / Master / Sag / Drive 10, Clip 0 | power-on | 0.00447 | 0.00 | +4.40 | 0.0532 (1.290) | -59.1 / -74.8 | closes 2.508 | 0 |
|  | power-off (6 s) | 0.0686 | +2.24 | (open) | 0.00231 (6.000) | -86.3 / -92.5 | opens 6.11 | 0.00227 |
|  | dropout at 4 s, 100 ms, back | 0.00341 | +3.34 | +1.55 (stays closed) | 0.00341 (4.000) | -83.0 / -166.7 | stays closed | 0 |
|  | dropout at 4 s, 1000 ms, back | 0.101 | +3.35 | +0.18 | 0.113 (6.211) | -52.6 / -71.7 | opens 4.11, closes 7.428 | 0.00335 |
| Volume / Master / Sag / Drive 10, Clip 10 | power-on | 0.00719 | 0.00 | +7.09 | 0.0957 (1.290) | -54.0 / -69.7 | closes 2.508 | 0 |
|  | power-off (6 s) | 0.11 | +3.65 | (open) | 0.00372 (6.000) | -82.2 / -88.4 | opens 6.11 | 0.00365 |
|  | dropout at 4 s, 100 ms, back | 0.00549 | +5.39 | +2.49 (stays closed) | 0.0055 (4.000) | -78.8 / -166.3 | stays closed | 0 |
|  | dropout at 4 s, 1000 ms, back | 0.169 | +5.39 | +0.23 | 0.192 (6.211) | -48.0 / -67.0 | opens 4.11, closes 7.428 | 0.00539 |

- **Power-on:** nothing reaches the speaker until the switch closes at 2.51 s, and then 4-7 mV of DC, the reference's last settling
  (4.5 mV at the defaults; 0.07 mV at 24 s). The largest output movement before it is the mute letting go at 1.29 s (5-97 mV at the
  output, -53.9 / -69.6 dBFS at the AMP / REC jacks at worst; the speaker is still off). `settle.py` (the preamp's settling on the
  same runs): the LM3886's input is still for good from 1.5 s, a second before the switch closes, and once the switch has closed
  the output peaks at 7.5 mV at most (its final value 2.4-4.0 mV). (2026-12-15: these runs are with XA and XB both the card, a
  matched pair; with the pair's servo, and the parts anywhere in the data sheet, see "The pair's DC servo": 0.5-1.2 mV after the
  switch closes at the defaults; at Volume / Master / Sag / Clip 10 the reference's lag behind Sag's supply still leaves 5-11 mV,
  open.)
- **Power-off and dropouts:** the switch opens 110 ms after the mains goes and the output has moved by at most 4 mV by then (the
  "1 ms after" column covers the switch's turn-off: VGS under 1 V within 0.1 ms of its LED going out). A 100 ms dropout does not open
  it: the reservoirs carry the amp, and the speaker moves 3-6 mV. After 1 s the sequence restarts when the mains returns and the
  switch closes 2.43 s later (7.43 s); the 1 s dropout's largest output movement, 0.19 V when the mute lets go at 6.21 s, happens with
  the switch open.
- **Power-off while playing** (1 V at 82 Hz for 3 s from 3 s, Volume / Master / Sag / Drive 10 with Clip 10, and Volume / Master /
  Sag 10 with Clip 0): the switch breaks the speaker's current mid-note (17.8 / 17.6 V peak while playing). The speaker's own
  inductance kicks to 45.2 / 40.8 V, into the SMBJ36CA across the switch (its clamp, 58.1 V max; the energy is the speaker's own,
  about 2.3 mJ at 2.8 A, against the 334-360 mJ the block's check 4 puts through it on a rail-voltage break). The output itself has
  no step; the amp mutes 22-25 ms later.
- **Playing, near clipping and hot chords** (from 3 s, the switch closed): a 40 Hz note near clipping (Volume / Master / Sag 10 and
  Sag 0; Volume / Master / Sag / Drive 10 with Clip 10) and a strummed chord (Volume / Master 10 with Sag 0; everything 10 with Clip
  10), speaker peaks 17.3-19.7 V. The switch's VGS stays at 8.64-8.70 V and it never changes state; the DC detector's node stays
  within -0.08..+0.57 V (it trips at +1.186 / -1.150 V held for seconds); prt within 19.89-20.01 V; the fast start's Vgs never comes
  within 6.57 V of turning it on.
- The REC and AMP jacks tap the output ahead of the switch: they see the mute letting go (at most -53.9 / -69.6 dBFS) and the 1 s
  dropout's restart (at most -48.0 / -67.0 dBFS), both well below playing level, and no step at power-off.
- **Spread:** with the J177 at VGS(off) 0.8 and 2.5 V the speaker sees at most 2.5 / 5.2 mV of DC after the switch closes and
  0.04 / 0.08 V at power-off. At power-off while playing the fast start toggles 22-28 ms after the switch has opened: the speaker is
  already off.

## Clip at Q3: series feedback (C3) (2026-12-16; the C3 rulings)

Clip's hold at Q3 is no longer a divider ahead of Q3's gate. Q3 gets local series feedback into its source instead, and the level is
made up by a sensing summer. This supersedes CLIP-H, CLIP-M and MKV wherever the sections below name them. The knob's job is that Q3 squashes less: a cut ahead of the stage gives it less signal, and every noise
source between the cut and the make-up rides the lever; local feedback gives it more headroom, and the stage's input-referred noise
barely moves. `rhythm.py` (pad_hold, c3_stage, c3_x2, makeup), `pots.py` (c3_share, c3_legs, hold_r4) and `bom_parts.py` carry it.

**The form and its values** (all op-amps OPA2197 halves on +18 / -15 V: two OPA2197ID; net +3 halves with MKV, CLIP-M and H×M out):
- The pad's node is Q3's gate. CLIP-H's divider is gone; R3H, a fixed 10.0k, is its load (the track's Clip 0 value).
- (Form B, the ruling 2026-12-17: the module's total designed out of β at no part cost.) K3INV, the attenuating
  inverter: BUF3's output b3 through CK3I (220 µF polar, + at b3's 11.9 V) and RK3I 9.98k, RK3F 1.47k: w = -GI v_d, GI = 0.1473 (2.2 s).
- Clip's module (RK3HA / RK3HB, a 10k P11A on the Clip shaft with a land at its CCW stop) straight across w: CW lug on w, CCW lug to
  ground (RK3T, form A's 58.3k top, is gone). From the wiper RK3WS 2.2k, then CK3C 330 pF (C0G) to ground: the loop's dominant pole
  at every position (2.2k plus the module's Thevenin, at most 2.5k). K3FOL follows it and drives CS3's bottom (k3cm). Q3's source
  sees v_cm = -β v_d, β = GI (RE + 10k p) / (2 RE + 10k), so its gain falls by F = 1 + G0 β, G0 = gm RD3 (38.53 on this tree's
  J201 card; the law uses 38.45, and `c3_g0.py` holds the two within 1 %). RK3WS's own noise rides v_cm, so it lands on Q3's source and is cancelled in the summer, as K3FOL's is.
- K3SUM, the summer (inverting): w through RK3S1 1.47k (s = 4.99k × 0.1473 / 1.47k = 0.5000), k3cm through CK3S2 68 µF and RK3S2 258 Ω, RK3SF 4.99k:
  out = s (v_d - G0' H v_cm), s = 1/2, G0' = 4.99k / (0.5 × 258) = 38.68, H the replica of the source node's high-pass
  (258 × 68 µF = 17.5 ms against CS3 (RS3 || 1/gm) = 17.3 ms). It feeds CTBR (the shelves) in BUF3's place.
- The make-up (R108): the summer's ½ runs through the shelves, the Presence stage, SUMME and its mute, and MK, the stage ahead of the
  power amp, gives the ×2 back (RMKF against RMKG, on +18 / -15 V, with the pair's stopper divider made up in the same gain). Until
  2026-12-17 a ×2 stage of its own (K3X2) sat after the Presence stage and MK was a unity follower. The b3s cut D is gone, both halves:
  the ½ ahead of CTBR is the cut, so SHB, SHP and SHQ keep D's headroom. RTB2 is Rg (10k) again. The margins of every stage on
  the halved stretch are `opamp_headroom.py`'s rows.
- The wiper law until the refit: F = 1 / k, k today's hold as tree_S's netlist delivered it at Q3 (CLIP-H's ratio at u_h through
  clip_ctl; the loaded .ac of g3 / d2 against Clip 0 agrees within 0.002 dB: -6.9376 / -12.9050 / -16.4259 dB at Clip 2.5 / 5 / 10
  against the ratio's -6.9394 / -12.9068 / -16.4277), p = (β / GI (2 RE + 10k) - RE) / 10k. At Clip 0 the wiper is on its land
  (2 Ω to ground): β 2.9e-5, F 1.0011, Q3's drain 0.010 dB below the divider form's and the summer's output exact. At Clip 10,
  F = 6.628 (16.43 dB), p = 99.39 % of the track. The engine computes the same F (Engine::c3BetaFor ports conv-clip 743f0f3's
  holdLaw, the Q2-drain loading of the old pad included): identical to six decimals at Clip 2.5, 5 and 10 (clip_ctl's c3_beta).

Table CLIP (C3): the module's wiper (rotation = Clip / 10), from the engine's law at 743f0f3; R4 (hold_r4) is the refit's start.

| Clip | F | hold dB | wiper, % of track |
|---|---|---|---|
| 0 | 1.0002 | 0.00 | 0 (land) |
| 1 | 1.298 | 2.27 | 5.24 |
| 2 | 1.844 | 5.32 | 14.89 |
| 3 | 2.667 | 8.52 | 29.43 |
| 4 | 3.655 | 11.26 | 46.88 |
| 5 | 4.419 | 12.91 | 60.37 |
| 6 | 4.871 | 13.75 | 68.36 |
| 7 | 5.315 | 14.51 | 76.20 |
| 8 | 5.755 | 15.20 | 83.97 |
| 9 | 6.192 | 15.84 | 91.69 |
| 10 | 6.628 | 16.43 | 99.39 |

**Q3's margin.** Q3's cutoff margin may fall 0.5 to 1.1 dB below the divider form's at Clip 2.5 to 10 (Clip 0 identical): the
feedback removes the square law's compression of the falling side.

**Stability.** TI's OPA2197 PSpice model (OPAx197, run in ngspice from a copy whose line-416 `{TEMP}` drift term is fixed at its
27 °C value; nothing else in the model changed) shows no peaking at Clip 0, 2.5, 5 or 10 with the 330 pF at the wiper; without it
the loop peaks +5.7 dB at 6.3 MHz (form A). Form B in the tree, TI's model in K3INV / K3FOL / K3SUM and the ×2 (`struct/c3b/acc3.py`
C3MODEL=ti; on ±15 V: with this model the full deck's operating point fails on +18 / -15, and the loop does not depend on the
rails), v(k3sumo) / v(g3): Clip 0 peak +25.696 dB at 1.9 kHz, 100 kHz +25.42, 1 MHz +16.32; Clip 10 peak +25.721 dB at 1.9 kHz,
100 kHz +25.50, 1 MHz +20.03; Clip 2.5 / 5 / 7.5 the same picture: the peak is the midband, no peaking anywhere.
STAMP tree=scratch:work/treeS_c3 net=4e058c4c const=f40d3f9e eng=a8736850 overrides=2 (C3MODEL=ti; rerun on the final
net 2026-12-17: peaks +25.696 / +25.712 / +25.719 / +25.720 / +25.721 dB at Clip 0 / 2.5 / 5 / 7.5 / 10, all midband)   STUDY RESULT The follower's output impedance at CS3's bottom: 1.0 mΩ at 20 Hz, 35 mΩ at 1 kHz, 0.69 Ω at
20 kHz, against 785 Ω at Q3's source.

**In the tree** (.ac, v(k3sumo) / v(g3), VIN AC 1, no deck edit):
STAMP tree=scratch:work/treeS_c3 net=4e058c4c const=f40d3f9e eng=a8736850 overrides=none (form B)

| Clip | 1 Hz | 20 Hz | 40 Hz | 1 kHz | 20 kHz | 1 MHz | peak |
|---|---|---|---|---|---|---|---|
| 0 | +17.068 | +24.973 | +25.499 | +25.695 | +25.686 | +16.90 | +25.696 at 1.9 kHz |
| 10 | +17.386 | +25.023 | +25.532 | +25.721 | +25.713 | +20.03 | +25.721 at 2.0 kHz, no peaking |

Clip 10 sits +0.026 dB over Clip 0 at 1 kHz: G0' 38.68 against G0 38.54. End to end (v(out) / VIN, the defaults) the amp reads
+34.941 dB at 1 kHz at Clip 0, the same as tree_S's +34.941, and +35.836 at Clip 10, which is 0.40 dB over tree_S's +35.437. That
step is the law's, not the circuit's: C3 makes up the hold exactly (F), and the engine's c0 law had CLIP-M's 16.05 dB against the
hold's 16.43 dB. The law refit restates it.

**The Clip 0 null, form B** (2026-12-17; attribT, red-rocks-riff at 2.37 s, 0.4 s, lead: Drive 8.876; both under the SOLVER
options; treeS_c3 net=4e058c4c eng=a8736850 against tree_S net=8db2079b eng=ea5aaa24, overrides=none on both): s3 0.2947 / 0.2947 V,
d3 11.9862 / 11.9854 V; the bias-shift trace within 0.1 mV of s3's 13 mV and 3.0 mV max (1.1 mV rms) of d3's 483 mV; null d3 -46.9
dB, b3s -44.4, out -42.4. mki is not comparable: C3 halves the signal before MK (peaks 1.208 / 2.416 V). The hot setting's tree_S run
still does not converge under SOLVER (the J177, timestep too small at 26 ns), so there is no hot row.

**The Clip 0 null, form A** (superseded; against tree_S net=87ab12b4, overrides none on
both; treeS_c3 at net=8e7c49bf, before the D replacement): Q3's operating point the same (s3 0.2947 V, d3 11.9857 / 11.9855 V);
the bias-shift trace within 2.5 mV of a 483 mV excursion; null d3 -52.3 dB, mki -49.9, out -48.4. The residual is level, -0.025 dB:
the pad leg's modules at this setting (21130 ohm against the law's 21232: -0.0125 dB) and the land's 2 ohm (F 1.0011: -0.010 dB).
The hot setting's tree_S run does not converge (timestep too small at 0.238 s, the speaker protection's J177), so there is no hot
row yet.

**The engine null, form B** (2026-12-17; compare.py, net=4e058c4c eng=a8736850, overrides=none; the engine's C3 in `source/dsp`),
speaker residual / level: at 0.1, Drive 0, Clip 0 -44.9 dB / -0.05 dB, Clip 5 -64.4 / +0.01, Clip 10 -64.9 / +0.00; at 0.3, Drive
8.876, Clip 0 -49.3 / +0.03, Clip 5 -46.9 / +0.04, Clip 10 -47.0 / +0.03; at the hot amplitude, Drive 8.876, Clip 0 -33.8 / +0.04,
Clip 5 -47.5 / +0.03, Clip 10 -47.5 / +0.03 (Drive 0, Clip 0: -33.8 / +0.10, Q3's drain -34.7: the weakest row, as on tree_S).

**The engine null at Clip 0, form A** (superseded; compare.py, amp_transient fresh): at 0.1, Drive 0, Q3's drain -45.8 dB residual (tree_S -44.4),
speaker -44.9 (-45.0); at 0.3, Drive 8.876, Q3's drain -48.3 (-54.5), speaker -48.9 (-51.7), level +0.03 dB (+0.01): the same
0.02 dB of pad-leg fit and land.

**Hiss** (struct/c3b/hissC3.py: hiss3 and hiss_noise, the four C3 op-amps counted at 5.5 nV; hcmp2 against v0.4.1 counted the same
way): every row at Clip 0, 5 and 10 (defaults, Master 0-3, Volume 0) passes, the worst audible band +0.02 dB (defaults Clip 10;
net=03400d26, after the D replacement). Master 0 reads -83.47 dBV(A) at every Clip (v0.4.1 -79.07). tree_S, the same tool: Clip 5
fails by 4.7 to 7.5 dB, Clip 10 by 7.8 to 10.8. The figures carry the hiss tool's own deck edits (its noise sources), so their stamp
reads "deck edited": STUDY RESULT until those count as measurement.

**Hiss, form B** (2026-12-17; hissC3.py with the additive GENZ injections, registered as measurement: STAMP net=4e058c4c
eng=a8736850 meas=hiss_noise(66) overrides=none; hcmp2 against v0.4.1 at the same level match, +1.253 dB): every row at Clip 0, 5 and
10 (defaults, Master 0-3, Volume 0) passes, the worst audible band +0.02 dB (defaults Clip 5 and 10, at 250 Hz). Master 0 reads -83.47
dBV(A) matched at every Clip (-84.72 unmatched; 1-10 kHz -86.53 unmatched, -85.28 matched), v0.4.1 -79.07. Along the bottom (R086):
defaults -58.02 to -57.99 dBV(A), crunch -57.70 to -57.62 over Clip 0.1 to 2.5, monotone; worst against v0.4.1 +0.00 dB (defaults Clip
2.5). The same figures as form A to 0.01 dB. RK3WS (the 2.2k at the wiper) reads -109.4 dBV(A) at the defaults (Clip 0), -122.3 at
Clip 5 and -125.9 at Clip 10, 50 to 67 dB under the total; it tracks K3FOL's own en (the same node) to the 0.8 dB their densities
differ by, so it is carried on the source. Its gain to the speaker is about +14 dB at Clip 0 (-109.4 against its own -123.9 dBV(A)
at its terminals), -1 dB at Clip 5 and -2 at Clip 10. A direct transfer from Q3's gate, for the cancellation figure itself, was not
run.

**Hiss along the bottom of the travel, form A** (superseded; R086; the same tool): defaults -58.06 to -58.02 dBV(A) and crunch (Volume 7, Master 7.5)
-57.72 to -57.64 over Clip 0, 0.1, 0.25, 0.5, 1 and 2.5, monotone, no step; the worst point against v0.4.1 +0.00 dB (defaults Clip
2.5). v0.4.1's crunch row from tree_041 with the same tool (its defaults row reproduces -57.86); its gain there is +52.3 dB against
this tree's +41.0 (the levels have moved since).

**Land crossing.** D×R on the engine (conv-clip 9823efa's build): every move across Clip 0..1 in five contexts at most 1.00x the
quiet steps, against the limit 3.0. C3's own module, a PWL wiper in the netlist (c3net on tree_S, lead; STUDY RESULT: a scratch
form): off its land to Clip 0.5 in 5 ms, out 0.58x, d3 0.53x; Clip 0 to 10 in 100 ms, out 0.58x, d3 0.46x.

**Temperature** (carried, no cure). The hold moves with gm by 1 - 1/F, 0.85 of gm's drift at Clip 10. From 25 °C it opens
+0.068 dB at 40 °C and +0.124 dB at 50 °C (Clip 10).

**The low end: criterion (ii).** CS3's high-pass and its replica in the summer (CK3S2, RK3S2) must agree, by part tolerance only (no
trim, no selection, no matched pairs). At the worst case of both capacitors' tolerance, gm after its trim (±0.46 %) and RK3S2 (±1 %
taken; it is 0.1 %), every Clip position must sit within 0.5 dB of Clip 0 (the level rows' limit) in every third-octave from 40 Hz
up, and nothing below 40 Hz more than 1 dB above Clip 0. Paper, `struct/c3b/lowend.py` (band means; RK3S2 258 Ω, CK3S2 68 µF,
G0 38.54), the worst case CS3 low with CK3S2 high at Clip 10:

| CS3 and CK3S2 | 40 Hz | 50 Hz | 63 Hz | below 40 Hz, peak | verdict |
|---|---|---|---|---|---|
| ±20 % | +0.323 | +0.257 | +0.213 | +2.78 dB at 3.5 Hz | fails below 40 Hz |
| ±10 % | +0.225 | +0.193 | +0.172 | +1.48 dB at 3.4 Hz | fails below 40 Hz |
| ±5 % | +0.180 | +0.164 | +0.154 | +0.84 dB at 3.0 Hz | passes: 0.16 dB margin below 40 Hz, 0.32 dB from 40 Hz up |

Nominal: +0.03 dB in the bands, +0.38 dB at 0.5 Hz (the inverter's 2.2 s coupling). ±5 % is the loosest that passes with margin,
so CS3 changes type at the same value (22 µF film, ±5 %; it was a ±20 % bipolar electrolytic) and CK3S2 is a 68 µF ±5 % film.
SPICE spot-check at the ±5 % extremes (STUDY RESULT: CS3 and CK3S2 changed in the deck), Clip 10 against Clip 0: CS3 -5 % with
CK3S2 +5 % +0.075 dB at 40 Hz, +0.20 at 20 Hz, +0.47 at 10 Hz, +0.75 at 5 Hz; the opposite corner -0.010 at 40 Hz, -0.10 at 20 Hz.
STAMP tree=scratch:work/treeS_c3 net=8e7c49bf const=f40d3f9e eng=ea5aaa24 overrides=3 (CS3, CK3S2)   STUDY RESULT

**Direct sensing (weighed, not taken; 2026-12-17).** The candidate: the summer senses Q3's source itself (a FET-input follower) in
place of the R2 / C2 replica, so CS3 could stay a ±20 % electrolytic. It fails the Clip 0 null: v_d - G0 v_s is -G0 v_g, flat to DC,
while today's Q3 stage carries CS3's shelf, which the replica form keeps because it takes away only the part of v_s that w drives
(H v_cm). Against today at Clip 0 (acc3, ideal buffer from s3, 1 F block; STUDY RESULT): +0.20 dB at 40 Hz, +0.72 at 20 Hz, +2.2 at
10 Hz, +8.6 at 1 Hz. Its noise also does not cancel: the buffer (OPA2140, SBOS498F 5.1 nV/√Hz) and its 2.2k reach the summer's
output at s G0' = 19.3, about 150 nV/√Hz, against R2's 40. The ±5 % films stand.

**In the engine** (2026-12-17, `source/dsp`): JStage solves series feedback into the source delay-free (CS3's bottom driven at
fbC + fbK v_d, the vd term carried in the stage's 3 × 3 system; with both zero it is the plain stage bit for bit). Q3's source network
is CS3 from the follower's node to the source with 2.2k to ground; the inverter's 2.2 s coupling, the summer (R1, RF, R2 + C2 by
trapezoid, on +18 / -15 V rails) and MK's ×2 are the circuit's. The pad holds nothing,
the controller's postDb is 0 and clipSmallSignalGain is the return's makeup alone. F is the netlist's (Engine::c3BetaFor). Against
tree_S's engine (red-rocks-riff, 4 s, the defaults): Clip 0 the same (null -73.6 dB), Clip 2.5 / 5 / 10 +0.18 / +0.27 / +0.33 dB
(the exact make-up against CLIP-M's law: the engine follows the circuit). The wiper's 2.2k / 330 pF pole (above 100 kHz) is not
modelled.

**No bootstrap** (R062). A bootstrap on Clip's chain was weighed and not taken. It buys a few dB on a noise term that is no longer
the problem (Clip 0 is a unity path, and C3 leaves Q3's input-referred noise where it was), at the price of a new loop, a tracking
resistor and re-solved laws. The question is closed.

**R4, the hold's profile** (R063). Conv-clip 9823efa's candidate profile f81 (minimax over Masters 1.5-10), HOLD_R4 = .023 .053 .097
.160 .250 .383 .683 .858 .950 at Clip 1..9, read as the engine's stepAt (PCHIP over 0, the nine and 1, each end extended linearly);
`pots.hold_r4`. The netlist does not read it yet: the law refit starts from it, with the strings decision restated for C3's share.

**Hiss along the bottom of the travel** (R086). Hiss must rise smoothly with no audible step over Clip 0, 0.1, 0.25, 0.5, 1 and 2.5
at the defaults and the crunch rows, the worst point judged against v0.4.1. Those rows are run with the counted hiss tool.

**Power and mutes (the gate rows).** The follower is a new path into Q3's source at a gain of 38. The mutes must close before any
op-amp in the path (K3INV, K3FOL, K3SUM) drops below its minimum supply, and CK3I charges to b3's 11.9 V at power-up through the
inverter's input. The soft switch's rows for this are run at the merge.

**Unit spread: form B** (the ruling 2026-12-17: a sensitivity designed out at no part cost is built, not parked).
Paper (`struct/c3b/holdspread.py`; module total ±10 %, conformity ±3 % of the local value, gm ±0.46 %, all 2 σ): with form A's
RK3T 58.3k in series with the module the hold's error at Clip 10 was 0.62 dB p95 (0.89 max), 0.57 at Clip 5, because β rode the
module's total against the fixed top. Form B puts the module straight across the attenuating inverter's output, so its total
cancels: 0.21 dB p95 at Clip 10. 0.124 dB of temperature sits on top. The wiper's 2.2k (RK3WS) keeps the loop's dominant pole at
CK3C at every position now that the module's Thevenin no longer includes the 58.3k.

## Clip (c0): balanced strings and one fixed Clip 10 setting (v0.5, 2026-12-11)

the decision, option (c0): balanced LED strings, the existing Clip pot only, one fixed Clip 10 setting, and no knob modules added
to any other shaft. It supersedes the share law in the next section (whose G10 needed gangs on Volume, Master, the tone knobs and
ANTRIEB), and the placeholder hold and makeup laws (X -5, P +4.5 dB).

**The strings.** On the positive swing a Vishay TLHR5400 and two 1N4148 in series (DC3, DB1, DB2); on the negative two TLHR5400 in
series (DC1, DC2), unchanged. Until now the positive side was the single TLHR5400.

| | positive | negative | ratio |
|---|---|---|---|
| knee at Rs 4.7k, until c0 | +1.27 V | -2.61 V | 2.06:1 |
| knee at Rs 4.7k, (c0) | +2.20 V | -2.61 V | 1.18:1 |
| Silver Jubilee's LED pair (jubilee_ref lead/tlhr5400, its own Rs) | +1.75 V | -1.43 V | 1.22:1 |
| string at 1 mA / 10 mA, (c0) | 2.73 / 3.20 V | 3.03 / 3.48 V | |

- Exponential junctions in series carry one current, so above a few hundred nA (where each part's +1 in ln(I / IS + 1) is negligible) and at ngspice's 27 C the positive string is one junction (within 13 uV against 4.7k). N is the sum,
  2 + 2 x 1.906 = 5.812. ln IS is the N-weighted mean of the parts' ln IS, giving 1.40292e-11 A. RS is the sum, 12 + 2 x 0.6458 =
  13.29 ohm. The engine solves it as one junction (UP_N, UP_IS, UP_RS).
- The netlist keeps the three parts (DC3, DB1, DB2). The diodes use NXP's 1N4148 model (blocks.py), as every 1N4148 in the amp
  does. The BOM lists Vishay's 1N4148-TAP: Nexperia's own 1N4148 (DO-35) is obsolete, and its production is licensed to Tak Cheong.
- The positive side still conducts first, so the even-order products stay in phase with the J201s' (finding 4), and the bias stays
  positive.
- Clip 0 is unchanged: 0.000 LU and 0.000 dB of pdl over 420 DI x context renders. The stage runs at Clip 0 at the PGA2311's
  minimum, and the strings do not conduct there.

**The fixed setting at Clip 10.** These values do not depend on any other knob.

| | value | where |
|---|---|---|
| G10, the LEDs' drive gang | +6.4731 dB | ledDrive10Db, CLIP10_G |
| X, the hold at the Q2 -> Q3 pad | -16.2854 dB | baseHoldLaw, CLIP10_X |
| the LEDs' share of the hold | 0.625 | TR_LED |
| P, the makeup | +16.0546 dB | baseMakeupLaw, CLIP10_P |
| the bias | +0.3 V x (1 - 0.08 (SUMME - 7.84)) x Master's fade over 3..5 | biasVolts / biasFade |

- The bias follows Master alone (rule A: Master's own curve times the Clip deck). Its severity and LED-drive fade terms are TUNE
  probes only now (BFX, BFY).
- Below 10 the drive runs c = (Clip / 10)^0.35 from G0, and the hold and the makeup are tied to the same taper. Below Clip 5 that
  taper was reshaped on 2026-12-12 (next paragraph).
- The release build reproduces the TUNE renders the decision was made on (bal_cli with G10FIX / TRFIX / PXFIX / TRL / CBIAS / BFX /
  BFY / UPIS / UPRS / DNN) within -186 to -198 dB on the puzzle DI. That holds at Clip 10, 7.5, 5 and 2, at the hot corner, at low
  Volume, at low Master and at the tone extremes.
- Engine against ngspice (compare.py, 220 Hz): at Clip 10 the speaker residual is -53.2 dB at Volume 8 / Master 3, -54.1 dB at
  Volume 7 / Master 7.5, and -57.1 dB with everything on 10. At Clip 0 it is -55.3 dB (Volume 7 / Master 7.5). At Clip 5 and 0.3 V
  it is -76.4 dB.

**What it measures** (the 105 clip_character contexts, the four DIs, rule c):
- 36 contexts are over 0.9. The worst is fresh 26, at Volume 2.07, Drive 0, with +4.4 dB of pdl and a window at the 0.2 floor; it
  reaches 22.2. The next worst is 2.8.
- 6 contexts are inaudible at Clip 10.
- Clip 10 against Clip 0, median pdl change by kind: lead +0.4 dB, edge +0.4, crunch +1.0, clean +1.4. These accepted misses
  knowing them.
- The Jubilee stage cap at G10 / C10 is 11.28-11.33 dB on the balanced strings, so G10 sits 4.8 dB under it. On the DIs it sits at
  the bottom of the Jubilee's range (about its Gain 1-1.5).
- Rindu: no DI is at or below -2 LU against the puzzle lead (worst -1.87).

**Consequences checked:**
- **The pad's linear change** (data; the ruling 2026-12-11). The 22 nF coupling into the pad is driven from Q2's drain (47k
  in parallel with the J201's rd, about 43k), then 100k, then R3B. At the deeper hold R3B falls from 6.8k to about 1k. Two things
  follow, both linear and both in the renders heard:
  - The high-pass corner moves from 48.3 to 50.3 Hz: -0.20 dB at 41 Hz, -0.09 dB at 82 Hz, -0.02 dB at 196 Hz.
  - With Q2's drain resistance in series, the pad's ratio is 0.14 dB deeper than the hold law (padR, which assumes an ideal source)
    asks for. The fixed makeup was solved on the renders, so it already includes this.

  uh20_tests' "Clip 10 is gain-neutral for a soft note" now passes Clip 0's output through this change before comparing:
  -60.2 to -61.8 dB against the -40 dB limit. The test prints the change itself as data. Without the correction it read -33.3 dB.
- **Noise** (clip_noise.py, 30 contexts, 151 .noise runs): the gate passes. The idle floor's rise from Clip 0 to 10 reaches +7.1 dB A
  at the clean defaults; that is Q3's J201 made up by the 16 dB makeup (no limit, 2026-12-03). The new string itself
  (DC1-DC3, DB1, DB2) contributes -150.6 dBV A at the hot corner and less elsewhere, under 1e-9 % of the floor's power.

**The taper below Clip 5** (2026-12-12: per-half audibility stands at the shipped setting, and failures are fixed by
redistributing where Clip's effect lands, without changing the (c0) circuit or the Clip 10 setting). The full suite on ef99958
found the bottom of the knob too abrupt:
- c = t^0.35 below Clip 0.5 was a quadratic, so 11 % of the -16.3 dB hold (-1.7 dB) was on at Clip 0.1 and 45 % at Clip 1, while
  the LEDs' drive was still easing in from the PGA2311's floor.
- The switch 0 -> 0.1 made an HF burst of -40 to -43 dB re the note (limit -45). The medium-picking THD fell 1.9 to 3.1 dB at Clip 0.1
  (limit -1.0) and jumped 4.6 to 7.4 from Clip 0 to 1 against 0.5 to 1.0 in the next unit (the cliffs).

The fix keeps t^0.35 from Clip 5 up and replaces it below with a cubic a t + b t^2 + c t^3 (TAPER_T1 0.5, initial slope TAPER_A1 1.0)
that meets t^0.35 with its value and slope at Clip 5. The drive, the hold and the makeup share it, as before. The hold and the
makeup also ease in with the LEDs' drive over the first 0.5 of the knob (the same smoothstep as clipGain, holdEase).

| Clip | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| c, until now | 0.447 | 0.569 | 0.656 | 0.726 | 0.785 |
| c, now | 0.137 | 0.322 | 0.517 | 0.684 | 0.785 |

- Clip 5 and everything above it render bit-identical to aadb240 (-600 dB). So do Clip 0, the halves' audibility (0-5 and 5-10) and
  the accepted envelope at Clip 10. Clip 2.5 differs by -32.9 dB and Clip 0.1 by -38.8 dB.
- The 0 <-> 0.1 switch's HF burst is now -91 to -95 dB re the note. The THD at Clip 0.1 moves -0.03 to -0.07 dB.
- The THD steps per unit are even: clean 1.8 2.1 2.2 2.1 1.9 1.5 ..., crunch 3.0 3.6 3.7 2.5 0.4 1.3 1.6 ... (THD falls with the
  hold, then rises with the LEDs). No cliff and no step over 4.5 at any of the seven contexts. Measured with
  the work folder onset.py, the suite's own measures.
- The netlist and the BOM do not change: the taper is the controller's (clipController), and rhythm.py reads its numbers.

## Clip's accepted envelope: the regression guard (2026-12-11)

(c0) was chosen knowing its misses: about 1 dB grittier on crunch, 1-3 LU louder at times, grit on clean settings, clearly audible
grit at Volume 2 / Drive 0, and Clip inaudible at 6 of 105 contexts. Rule c's per-context windows would fail settings he accepted.
So Clip's character is held to one uniform band, the same across the whole knob space, set at (c0)'s measured envelope. It is a
regression guard at the envelope accepted (2026-12-11, option c0): it stops the amp drifting worse than what he approved.
There are no point exceptions.

The spec is clip_character.accepted_envelope, with the 105 contexts and their knobs. All measurements compare Clip 10 with Clip 0 on
the four loudness DIs (first 8 s each):

| measure | band | measured extreme |
|---|---|---|
| the DIs' mean pdl change at the cab (dB) | -3.6 .. +4.5 | -3.50 / +4.44 |
| each DI's loudness change, cab and speaker (LU) | <= 3.0 | 2.93 |
| the DIs' mean loudness change, cab and speaker (LU) | <= 1.9 | 1.76 |
| the soft pick (the first DI 12 dB down), both positions (LU) | <= 1.5 | 1.43 |
| difference R of the first DI | <= 0.990 | 0.9883 |

Each band is the measured extreme plus at least 0.05, rounded outward to 0.1. R is rounded up to 0.990.

**Audibility.** Five contexts are inaudible, meaning R is over the line 1 - 0.015 w, where w is the clean weight measured at
each context. These five are the accepted envelope:
- crunch bass 10
- high Master (Volume 6, Master 9.5)
- fitrand 09
- fresh 15
- fresh 31

Each sits at R 0.986-0.988 against its line. Any other context that turns inaudible fails, and so does any growth of the envelope.

The first count was six. It took w = 1 at the 32 fresh contexts, where the clean weight had not been measured. Measured, the weight
puts fresh 25 on the audible side, so the lead dropped it from the allow-list (2026-12-11).

The distribution over the 105 contexts:

| percentile | 0 | 5 | 25 | 50 | 75 | 95 | 100 |
|---|---|---|---|---|---|---|---|
| mean pdl change (dB) | -3.50 | -0.01 | +0.35 | +0.66 | +1.09 | +1.85 | +4.44 |
| each DI, largest (LU) | 0.19 | 0.24 | 0.33 | 0.43 | 0.53 | 1.64 | 2.93 |
| mean loudness (LU) | 0.01 | 0.10 | 0.16 | 0.24 | 0.36 | 0.97 | 1.76 |
| soft pick (LU) | 0.06 | 0.33 | 0.44 | 0.52 | 0.55 | 0.70 | 1.43 |
| R | 0.824 | 0.900 | 0.956 | 0.973 | 0.979 | 0.986 | 0.988 |

The suite reads it as clip_envelope, in the suite's version after 2444b3dd. That reader reproduced this distribution within 1e-6 on
98b0e9b's release build.

## Made-to-order trims: LAUT and ANTRIEB (specific-taper P11S modules, 2026-12-10 / 12-11)

**(B), 2026-12-15: the trim as built, unscaled.** (R184, 2026-12-26: each module now has its own capacitor, 205 nF for rv and 68 nF for rd; the modules and their tables stand.) r = rv || rd at Q2's coupling (C2A 15 nF || (C2B 205 nF + r), RG2 100k), with
rv = 2 + 1M x LA(LAUT) and rd = (251 + 1M x AN(ANTRIEB)) || 1.74M. LAUT's module is a 1M P11S specific-taper rheostat; ANTRIEB's is a
1M P11S specific-taper rheostat with 249 ohm (MFR-25FBF52-249R) in series and 1.74M (MFR-25FBF52-1M74) across the pair; both wired
wiper to terminal 1. LA and AN are 21 points at 5 % steps of rotation (fractions of 1M, linear between points; the engine's BT_LA /
BT_AN, rhythm.py's bass_trim_r):

| rotation % | 0 | 5 | 10 | 15 | 20 | 25 | 30 | 35 | 40 | 45 | 50 | 55 | 60 | 65 | 70 | 75 | 80 | 85 | 90 | 95 | 100 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LA | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.007035 | 0.03134 | 0.1647 | 0.4012 | 0.8646 | 0.9907 | 0.9965 | 0.9968 | 0.998 | 1 |
| AN | 1 | 0.9986 | 0.5114 | 0.1617 | 0.1152 | 0.09869 | 0.09041 | 0.07817 | 0.07214 | 0.05632 | 0.04921 | 0.04799 | 0.03372 | 0.03309 | 0.02631 | 0.02078 | 0.01053 | 0.003779 | 0.003747 | 0.002977 | 0 |

(ANTRIEB's rotation is its knob through driveKnobFor.) These replace the two MCP41HV51s (RBT / RPA). The 100k modules below were (A)'s
scaled trim and are superseded.

These are approved and buildable (P11 datasheet: "Specific taper"; stacks of up to 7 modules). They are not gated on Vishay's
answers. They realise the bass trim (option (i)) on a future P11S build; the engine's bass-trim law is unchanged. Each is a 100 kOhm
P11S module used as a rheostat (wiper to terminal 1), with rotation in % of electrical travel from full CCW and the law linear
between points (a segmented track is fine). With the LAUT module, LAUT stays at 7 modules (six pot modules plus RSD) (2026-12-14: LAUT's shaft now carries two modules, the level divider and the mute, "LAUT and SUMME on plain pots"; with this trim module, three). The
ANTRIEB module takes the place of the trim's 47 kOhm 25 % module, so ANTRIEB's count is unchanged.

LAUT, as % of total:

| rotation | 0-50 % | 55 % | 60 % | 65 % | 70 % | 75 % | 80 % | 85 % | 90 % | 95 % | 100 % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| % of total | <= 0.1 | 0.29 | 2.32 | 16.7 | 35.2 | 98.65 | 98.72 | 98.98 | 99.17 | 99.44 | 100 |

ANTRIEB, ohms:

| rotation | 0 % | 10 % | 20 % | 30 % | 40 % | 50 % | 60 % | 70 % | 80 % | 90 % | 100 % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ohms | 100 000 | 13 170 | 7 180 | 4 850 | 4 120 | 2 780 | 2 200 | 980 | 727 | 275 | 0 |

**Tolerances that keep the bass response in budget:**
- The nominal error is 0.574 dB against a 0.69 dB budget.
- LAUT's rising section must sit within -0.15 % / +0.5 % of travel (about -0.4 / +1.2 degrees) of its place, from the stack's
  full-CCW reference.
- LAUT's points, each as a % of its value:

  | point | allowed |
  |---|---|
  | 55 % | 0 to 2x |
  | 60 % | -9 / +37 % |
  | 65 % | -9 / +5 % |
  | 70 % | -8 / +41 % |
  | 75 % | -39 / +23 % (never above the total) |
  | 80-95 % | -17 % (never above the total) |

- LAUT's 0-50 % section: at most 100 ohm.
- LAUT's static wiper resistance adds to a 576 ohm fixed part. At 50 / 100 / 200 ohm the error is 0.587 / 0.600 / 0.628 dB.
- Monte Carlo, 99th percentile (1500 draws, other parts at J145 + SOT), by position / per-point value tolerance:

  | position | value | error |
  |---|---|---|
  | +/-0.25 % | +/-2 % | 0.79 dB |
  | +/-0.5 % | +/-10 % | 1.10 dB |
  | +/-1 % | +/-10 % | 1.40 dB |

  The accepted bootstrap trim reached 1.62 dB on the same tolerances. Position dominates.

## Clip's LED drive: a fixed share of the amp's gain (v0.5, 2026-12-07; superseded by (c0) above)

the decision. At Clip 10 the LEDs' drive gang (the PGA2311's first channel) sits at a fixed share of the amp's own gain, one law
for every setting:

    G10 = LED_S x G_total + LED_K  (dB),   LED_S = 1.16,  LED_K = -47.59 dB

Below 10 the certified taper is unchanged: c = (Clip / 10)^0.35 between the PGA2311's minimum (G0, unity overall) and G10. The hold
and the makeup follow as before.

- **G_total** is the amp's small-signal gain at Clip 0, from the input jack to the speaker. It is the power average over the octave
  bands 125 Hz - 4 kHz, weighted by the four reference DIs' power per octave (0.049 / 0.358 / 0.392 / 0.166 / 0.031 / 0.004).
  - The LEDs sit at Q1's follower, ahead of every gain stage, so G_total is how hard everything after them is driven.
  - Sag and Clip do not enter it.
- **The constant** is the same law expressed against three gain references:
  - -13 dB on the gain measured through the plug-in (cab off), where it was picked by ear;
  - -17.37 dB on ngspice's jack-to-jack .ac gain (+3.77 dB over the plug-in's, sd 0.32 over the 73 contexts);
  - -47.59 dB on the jack-to-speaker gain of the reference model (the .ac gain + 26.05 dB, sd 0.003).
- **The reference model, not a controller.** the ruling (2026-12-08, option A): a digital pot may follow one knob's own curve only;
  a law of two or more knobs is built from plain parts (pot gangs, stepped-switch decks with 1% resistors, shaping resistors, diode
  breaks). G_total depends on every gain and tone knob, so no MCU computes it. The engine's `acGain` / `gainTotalDb` (the netlist's
  small-signal model at the pots' settings) is the reference the analog realisation is fitted to and scored against; the realisation
  (a few extra pot gangs summed in the dB domain, see the v0.5 step-4 refit) replaces it in the engine once it is certified. The
  reference model:
  - every passive network is built by the same builder the time-domain engine uses (`jk::AcNet`: complex nodal equations per band), so
    the two cannot drift apart;
  - every J201 is its gm and gds at its operating point, with Cgs/Cgd as the Miller load at its gate;
  - the op-amp stages are their in-band gains;
  - the Drive limiter is at rest (its VCR's conductance at the control amp's clamp);
  - the power section's loop (the pair, the LM3886 as its macro's 8 MHz gain-bandwidth integrator, and the global feedback with
    PRÄSENZ and TIEF) is solved closed, as a 4x4 complex system.
- **Verified against ngspice.** `hardware/verify/gain_total.py` compares the model with ngspice's .ac on `spice/rhythm.py`'s netlist at
  54 settings (every clip_noise context, plus 24 seeded random settings over every knob, Bright, Shift and ANTRIEB across its switch).
  - Every band agrees within 0.116 dB and every weighted total within 0.044 dB (gates: 0.15 / 0.08 dB).
  - CI runs it in the clip_noise job.
- **The law as built reproduces the law as scored.** The engine with the law built in gives the same renders as the scoring build
  with each context's drive offset set by hand: residual -74 to -186 dB, level within 0.001 dB, Clip 5 and 10.
- **Scored (rule c: the four DIs' mean pdl change within the mean window, each DI's and the soft pick's loudness change within
  1 LU, cab and speaker).** Real renders at every Clip step 1-10, at each context's law drive, with the hold and the makeup re-solved
  per context (makeup at most +30 dB, the stage's range).
  - The 73 contexts: 50 pass, 1 hold miss, 22 inert.
  - The miss is fitrand 05 at t 1.21, the mean pdl +0.66 dB dirtier at Clip 10, with the makeup at its +30 dB limit. It misses at
    every drive tried.
  - Inert means that at the ceiling Clip 0 -> 10 is not audible on the puzzle DI. These are clean or low-gain settings, where there is
    little distortion to hand over. The suite reports them as WARN [inert at the ceiling], and the README's near-inert list is
    generated from those rows.

## The TBD blocks in parts (v0.5, 2026-12-03)

The netlist's last behavioural blocks, designed in orderable parts (`spice/blocks.py`; `spice/rhythm.py discrete=1` swaps them in,
with the 0.1 ohm sense in the speaker's return and ngspice's KLU solver; off, every netlist is unchanged bit for bit). Op-amps are the
OPA2197 macro at their supplies' rails; diodes, BJTs and the J201 are vendor cards (NXP 1N4148, onsemi 2N3904, the SSM2212 data sheet's
gain and rbb' on the 2N3904's junction). `verify/blocks_check.py` checks each block against its macro over the range the amp drives it
with, then the whole amp. Parts and counts: `BOM.md`.

**1. The Drive blend (BBLD).** The macro's references (1M into 10 uF: V(b1c) - V(rf1) is a 10 s C-R high-pass of b1c) are the same
parts turned round: the 10 uF in series and the 1M back to the 9 V reference. The clean one feeds an OPA2197 follower; the Drive one is
the input network of an OPA2197 inverter whose summing node sits at the reference, its gain DOP set by the DOP pot (MCP41HV51-104) as a
divider in the feedback ahead of 820k: dop = (820k + 75 + a (1 - a) 100k) / (a x 1M), x0.846-1.155 at a = 0.973-0.727 (8-bit: 0.05 dB a
step). The pan pot (ANTRIEB's second gang) runs between the two outputs and its wiper goes to a third follower. The macro's output
swings 2.3-19 V about its 12.9 V rest at the lead and hot settings, beyond an 18 V op-amp, so the blend rests at 9 V on +18 / -15 V;
the stack is DC-blocked, and the rest does not move with ANTRIEB (both pot ends sit at 9 V). Against the macro, at the amp's largest
swings (b1c +/-3.6 V, bd -7.0 / +9.4 V about its mean), pan 0.02-1, DOP x0.846-1.155: AC residual -71.4 to -77.4 dB, levels within
0.0001 dB.

**2. The limiter's control amp (BLVC).** Vc = lref + 0.7 (lsm - vth) - Voff as a difference amplifier (0.1%: 28.0k in, 19.6k
feedback; the + side's return 19.6k from the gate-rest trim's follower, Vq = 16.64 V - Voff), whose - input follows the threshold's
10k / 1 uF glide through an OPA2197 follower (its 28k would load the glide by 1.1 V). Its output reaches the gate network through 1k,
held by precision clamps: two OPA2197 ideal diodes (1N4148 inside the loop) at the reference (Vc 0) and at Vq - 0.9494 x 9 V from a
unity difference amp (16.9k / 17.8k, 0.1 %), Vc -(Voff + 0.905). (2026-12-15) Voff is trimmed per unit to the VCR J201's pinch-off
(TR-LIM, "Calibration" above); 1.6 V for the card's part, the clamp then at -2.5 V. The macro's clamp is hard; at Voff 1.1, 1.6 and 2.5
these come within 5.6 mV of it (0.2 s ramps of the detector 0-8 V at thresholds 1.5-5.25 V, loaded by 2M as the gate network loads
it; 5 mV of it the clamp's own offset), 1.7 mV in the linear range. A fast triangle (0.8 V/ms, four times the detector's fastest)
shows 16 mV for about 20 us while the upper clamp's op-amp leaves its rail. In the amp the control voltage runs -2.34 to -1.23 V while
playing at the lead and hot settings (round 10's values): the upper clamp is never reached there, and the lower one holds the rest,
where the J201 is pinched off (the card's Vto -0.6 V; its gate rests at -1.25 V).

**3. The threshold amp (VTHA).** An inverting stage on the 18 V supply whose + input is Vp = 10.913 V (10.0k / 15.4k from the 18 V
supply, 0.1%, 1 uF); its input resistor, summing node to ground, is ANTRIEB's third gang (an AD5292BRUZ-100 rheostat on the Drive
pot's code) in series with 330k, so the threshold is Vp Rf / (100k dv + 330k), the engine's Thr (Rtop + 100k + Rbot) / (100k dv +
Rbot) with Vp Rf0 = 1.35 x 595k; the feedback is 60.4k plus a second AD5292BRUZ-100 rheostat the MCU sets to Rf0 x raise x hold
(Rf0 73.6k; the rheostat 1.5k-95.5k over the low-Drive raise, +6.5 dB, and the hold's -1.5 dB). Its output is Vp + vth (12.5-16.1 V),
which the control amp's Vq removes, both from the 18 V supply. Over ANTRIEB 0.05-10 its operating point equals the macro's (to 1e-5 dB);
the rheostat's 10-bit tap rounds the threshold by at most 0.006 dB.

**4. Sag's sense (BSNS).** The 0.1 ohm (MR3FTR100) in the speaker's return into a precision full-wave rectifier on +/-15 V: an
inverting half-wave stage (1k / 1k, two 1N4148) and a summer (the sense through 2k, the half-wave through 1k, 20k feedback): 10 |0.1 i|
= 1 V/A; 0.1% resistors. Low values keep the diodes' leakage (the NXP card's 4.4 nA) at 0.09 mA of sense.

**5. Sag's soft limiter (BTG).** frac x 8.47 V tanh(5 i) (v0.5 final, 2026-12-16; 10 V before: "Sag, the deeper brown-out"), by a matched NPN long-tailed pair (SSM2212RZ), an exact tanh transconductor:
Ic1 - Ic2 = alpha It tanh(Vd / 2 VT). Vd = 0.2539 V(sf) (an inverting stage, 115k / 453k, its 453k also the sense filter's load:
10 VT at 20 C after that loading). The tail It = frac x 2.5 V / 29.4k: an LM4040C25 on the -15 V rail, DURCHHANG's pot as a
divider (a 100k specific-taper P11A module made to pots.sag_frac's table, continuous to its CCW end with no switch: "The tone pots as
built" and "Sag, the deeper brown-out"; until 2026-12-13 an MCP41HV51-104 in firmware), and a 2N3904 Darlington sink held by an op-amp, driving the base through 49.9k with 10k to -15 V and 100k across the second base-emitter (v0.5 final: the op-amp's headroom above -15 V and the second transistor's leakage; "Sag's electrical margins") (a single 2N3904 lost 2-4 % of the tail to its
base current at 2-100 uA). Both collectors go to one op-amp: 100k feedback from its output to one, 100k from Vr to the other (0.1%,
100 pF across each), so both collectors sit at one voltage and the Early effect cancels; out = Vr + 100k (Ic1 - Ic2). Vr = 6.0 V (18 V
/ 3, buffered) keeps the collectors 1-6 V above the bases; the reservoir and both injections are referenced to it. Against the macro
(5 mA-5 A held, both polarities, frac 0.019-1): at 20 C within 0.22 % of frac x Dmax, slope 1.000 x, the half-cycles within 0.012 %;
a 220 Hz current stepped 0.05-2 A, within 0.38 %. The tanh scales with VT: over 0-40 C ambient the slope (Reff) runs 1.074-0.930 x
(53.7-46.5 ohm) and the worst error is 3.0 % of full scale, at the knee; saturation (Dmax) does not move (0.15-0.24 %). That is the
tolerance claimed: 50 ohm +7.4 / -7.0 % over 0-40 C, Dmax 10 V within about 1 % (LM4040C25 0.5 %, 0.1% resistors, the pair's alpha). A tempco
resistor in the input stage's feedback would cancel it; Panasonic's +3300 ppm/K ERA-S33J is obsolete, so none is fitted. The SSM2212's
VOS (200 uV max) is at most 33 mV of droop at rest.

**6. The reservoir and the regulators' injection (BAS, BVP, BVN).** BAS is an op-amp ideal diode (OPA2197 on +18 / -15 V, a 1N4148 in
its loop) through 33k; RRS 100k; CRS 1 uF returns to Vr; a follower buffers the reservoir. Two 0.1% difference amplifiers on
(reservoir - Vr) drive the foot of the pair's regulators' 2.74k set resistors (249 ohm above them), so the rails move by exactly that:
x1.0 (10.0k / 10.0k) for the LM337, x-11/30 (102k / 37.4k: kP kL exactly) for the LM317 (v0.5 final; x0.5 and x-11/60 before). The regulators' adjust bypass returns to that
foot, not ground. In the netlist they are ideal regulators with their reference set to 1.2496 V, so the rails rest at the macro's 15.000
V (the LM317A's 1.25 V +/-1% is +/-0.15 V). Against the macro, a stepped and rippled droop 0-10 V: the reservoir within 0.41 mV, the
rails' moves within 0.08 / 0.20 mV.

**The whole amp** (`blocks_check.py amp`): discrete=1 against the macro netlist, both at 20 C, 220 Hz, speaker residual after
alignment / level (on 9bd9c31's makeup stage): clean -126.1 dB / 0.0000 dB and crunch (Volume 7, Master 7.5) -124.2 dB (the blocks are not in circuit there: Drive
0, Sag 0); lead (Drive 8.876) -85.1 dB / +0.0001 dB at 0.1 V in, -69.2 dB / -0.003 dB at 0.3 V; Sag 10 hot (Drive 9.47, Master 9.5,
Sag 10) -60.3 dB / -0.008 dB, -59.4 dB at 0.3 V, -60.3 dB after a 3x burst. The macro netlist at 20 C against 27 C: -99 dB; KLU against
SPARSE: -130 dB or better. The engine against ngspice (`compare.py`, RHYTHM_KN="discrete=1 temp=20"), speaker: clean -51.9 dB, crunch
-52.1 dB, lead -51.7 dB, all +0.02 dB, as with the macros; Sag 10 hot -54.7 dB / +0.01 dB (the macros: -58.0 dB; the limiter's full
scale is 0.22 % high in parts).

TIEF with Sag on (shift=1, Sag >= 0.05): ngspice finds no operating point for discrete=1 there (the macros converge). With TIEF the
feedback's ground leg is open at DC, so the output's rest was held only by the servo (out since R153), and Sag's sense, limiter and reservoir sit on that
loop; each of them alone, or with the macros for the rest of Sag, converges, but all three together do not, and which combinations do
changes with the solver. Tried, at clean / crunch / hot with TIEF and Sag 10: gmin and source stepping (gminsteps / srcsteps up to
500, gmin 1e-10, itl1 / itl6 1000; SPARSE and KLU), and .nodeset of every node from the macros' operating point (SPARSE; KLU refuses
.nodeset on some nodes): none converges. ngspice's own ramped-supply start (its transient-op) fails with "timestep too small" or
ends unsettled (the Drive stage blocked, the output at a rail). What works is a transient start with uic from a constructed
operating point (`spice/rhythm.py tief_seed()`): discrete=1's own without TIEF (which converges) plus what TIEF moves in the
macros' (macros with TIEF minus macros without), every node, as .ic. Checked where ngspice does converge with TIEF (lead, no Sag):
the seeded run against ngspice's own, speaker -107.4 dB. Discrete=1 against the macros from that start, speaker residual / level:
clean, TIEF, Sag 10 -68.2 dB / +0.003 dB; crunch, TIEF, Sag 10 -71.5 dB / -0.002 dB; Sag 10 hot with TIEF -60.0 dB / -0.008 dB (without
TIEF -60.3 dB). rhythm.py starts every discrete=1 run at TIEF + Sag from it (netlist_run(); the macros need no seed: their own
operating point converges there), so compare.py covers the corner. The engine against ngspice at TIEF + Sag 10, 220 Hz at 0.1 V,
Clip 0, residual / level per node (first stage, Q3 drain, pair out, speaker), macros -> discrete=1 at 20 C:
clean -73.2 / -53.6 / -52.1 / -52.1 dB -> -73.2 / -53.6 / -53.6 / -53.6 dB; crunch (Volume 7, Master 7.5) -73.2 / -53.7 / -52.3 /
-52.3 dB -> -73.2 / -53.7 / -51.4 / -51.4 dB; Sag 10 hot (Drive 9.47, Master 9.5) -65.7 / -53.4 / -59.0 / -58.9 dB -> -65.8 / -53.4 /
-55.1 / -55.1 dB; levels +0.00 / +0.02 / +0.02 / +0.02 dB (hot's pair out and speaker +0.00 -> +0.01 dB), as at the other settings.
The blocks' op-amps carry 1G across their integrators
(156 dB of open-loop gain) and .nodeset rests; with SPARSE the operating point fails whenever the blend and Sag are both in, so
discrete=1 selects KLU.

## v0.5 final: the independent review of 5c96f5c (2026-12-03)

The rulings on the review, item by item. Numbers are from work/s9 (scripts named in brackets).

**Tone-jump clicks (finding 5).** A held chord at clean, a knob jumped end to end, the HF (> 3 kHz, 1 ms RMS) peak in the 300 ms
after, re the note (clicks3.py; v0.4.1 -82..-86):

| jump | 5c96f5c | now | the louder static setting |
|---|---|---|---|
| Presence 10 -> 0 | -34.1 | -79.5 | -79.3 |
| Bass 0 -> 10 | -46.6 | -71.2 | -71.2 |
| Middle 10 -> 0 | -50.6 | -84.3 | -83.0 |
| Clip 0 -> 10 | -52.4 | -82.5 | -83.3 |

Every tone, Clip, Sag and Master jump now lands at or below the louder of its two static settings. Four causes, each fixed where it was:
- a one-pole glide starts at its full slope, a corner in level and tone (the output trim's 6 dB step alone read -70): every knob
  now glides through two poles, as SUMME and LAUT did;
- rebuilds every 8 host samples were a staircase at the host rate / 8 (6 kHz at 48 kHz): the circuit is rebuilt every host sample
  while a knob moves (under 1% of the engine's time);
- PRÄSENZ gang A's law, 47 + 2000 ((10 - q) / 5)^0.6 ohm, had an infinite slope at 10: the gang is now two AD5293-20 in parallel (a
  10k rheostat in 9.8 ohm steps, 60 ohm of wiper at zero scale) on a firmware law, a PCHIP through the old law's points (10.047k,
  6.047k, 2.047k, 1.366k at 0 / 2.5 / 5 / 7.5) to 0 at 10, aimed at sqrt(R^2 + 60^2): 60 ohm at 10 (47 before: under 0.2 dB in the
  top octave), 2047.9 ohm at 5 (2026-12-13: the same law on a specific-taper P11A module behind 57.6 ohm; see "PRÄSENZ on plain pots");
- the bass shelf's cut element went as v^2 from the reference (slope 0), where the boost's goes 0.176 per unit: a kink in level as a
  glide crossed it. The cut law is CMAX (a v + (1 - a) v^2) with a = 0.301 (bsCA(), C1 at the reference). The shelf runs as
  h_inf x + (h_0 - h_inf) LP(x), a one-pole on its capacitor's voltage, so an element going to 0 leaves no mode at Nyquist.

**Input (finding 11; v0.5, the onset fold).** The jack is AC-coupled: 1.8M bleeder, 47 nF film into the input follower's 2.2M
(1.5 Hz; -0.03 dB at 20 Hz): 0.99M to the pickup, as v0.4's 1M (R084). (Until 2026-12-23 2.2M and 1M, 0.69M together, took 1.8 dB off a
humbucker's resonant peak.) The follower (an OPA1655, a FET-input single, on +/-15 V) drives Q1's gate DC-coupled through a
100R stopper; Q1's gate has no capacitor and no leak of its own. Until v0.5 the 100 nF fed Q1's gate itself (1k, then 1M to ground at the
gate), and that was the onset fold:

- *What it did.* Q1 rests at 75 uA with its source at +0.36 V (3.3k + 1.5k), its gate at 0 V, so its gate starts to conduct at about
  1.5 V peak at the jack, 5 dB over the Red Rocks riff's hardest pick (0.80-0.85 V peak; 1.6 V at 0 dBFS). A conducting gate charged
  the 100 nF, and through the 1M that charge took 0.1 s to leave: Q1's bias shifted for the next 0.1 s after every pick over 1.5 V, and
  the stages after it, each clipping, turned the reshaped note into LESS output the harder the pick (the onset ladder: up to 6 dB lost
  from +5 to +12 dB over the natural pick, slopes to -3.3 dB per dB, at every Drive / Master cell).
- *How it was found.* Scaling a fixed natural-level waveform at successive points of the chain (makeup out, Q3's gate, Q2's gate, the
  Volume follower) never folds: everything from Q2 on, the pair and the power loop included, is innocent; an ideal monotone pair folds
  exactly as the J201s do; Q1's gate clamp disabled, nothing folds anywhere. The candidates, on Red Rocks 18.85 (loss from the curve's
  maximum to +12 dB / steepest slope): today 4.61 / -2.00 at D0/M10, 6.08 / -3.31 at D10/M9.5; 1 uF 2.00 / -1.13, 2.34 / -0.76 (slower,
  not cured); 10 uF passes the dip window only because the shift per pick is 100 times smaller, and holds it 10 s (repeated picks stack);
  a 10k stopper is worse than 1k (5.03 / -2.05); 68k fails at D10/M9.5 (0.75 dB) and costs hiss at the one place it costs most. The
  buffered gate cures it: no capacitor to charge, so the gate's clamp on the very hardest hits is memoryless. A -5 dB pad behind the
  buffer and a re-biased Q1 (6.8k unbypassed) were screened too and dropped: the pad made the attack squash 0.2-0.3 dB worse and costs
  SNR at the first stage; the re-bias gained under 0.1 dB.
- *Rated input: 2.5 V peak at the jack.* A hot bridge humbucker played hard: measured 0.80-0.85 V peak with a normal pick and light
  strings (Samick / Duncan-designed humbucker; the author expects 6 dB or more played hard, about 1.7 V), 0.74 V on a firmly strummed
  open chord (a vintage-style humbucker); plus 3.4 dB of margin. Sources: ESP, "Guitar Output Voltage" (sound-au.com/articles/
  guitar-voltage.htm); tomsguitarprojects.blogspot.com (2014-12-31, electric guitar output voltage levels). Inside it nothing charges
  (Q1's gate conducts from about 1.5 V, memorylessly); the follower swings +/-13.5 V, so above it too (a boost in front) Q1's junction
  is the soft limiter and the op-amp never clips first. The onset criterion's ladder runs to +12 dB over the Red Rocks riff's hardest pick (3.4 V).
- *What it costs.* Jack to REC within +0.007..+0.013 dB and 0.14 degrees of v0.4 from 41 Hz to 20 kHz (the gate's 1M leak gone, the
  stopper smaller; D0/M5, D5/M6.5, D10/M9.5). Normal playing unchanged: difference R 1.00000 against v0.4 on the four DIs at seven
  cells (D0/M5 to D10/M9.5), crest within 0.00 dB. +/-1 V of DC stepped onto the jack: the same transient as v0.4 through the 100 nF
  (0.24 FS peak at D5/M6.5, gone after 2 s), and no DC reaches the follower's output.
- *Hiss: at or below v0.4's, both ways* (the design rule, judged as SNR, no tolerance). A follower adds its own noise in series, so the
  op-amp and the stopper were chosen together (A-weighted 20 Hz-20 kHz at Q1's gate; v0.4: -119.50 dBV with the input shorted, the
  guitar's volume at zero, and -109.23 with a humbucker, 8.2k / 4.4 H / 470 pF; op-amp en(f) fitted to each datasheet's points, in at
  1 kHz against the node's impedance). dB against v0.4, shorted / humbucker:

  | op-amp (en at 1 kHz) | 1k | 470R | 220R | 100R |
  |---|---|---|---|---|
  | OPA197 (5.5 nV) | +1.17 / +0.12 | +0.83 / +0.09 | +0.67 / +0.07 | +0.58 / +0.06 |
  | OPA140, OPA1641 (5.1) | +1.09 / +0.12 | +0.75 / +0.08 | +0.58 / +0.06 | +0.49 / +0.05 |
  | OPA828 (4.0; 7.5 at 10 Hz) | +0.77 / +0.08 | +0.40 / +0.04 | +0.21 / +0.02 | +0.12 / +0.01 |
  | OPA827 (4.0; 3.8 at 10 kHz) | +0.66 / +0.07 | +0.28 / +0.03 | +0.09 / +0.01 | -0.01 / -0.00 |
  | ADA4625-1 (3.3) | +0.50 / +0.05 | +0.10 / +0.01 | -0.10 / -0.01 | -0.20 / -0.02 |
  | **OPA1655 (4.3; 2.9 at 10 kHz)** | +0.46 / +0.05 | +0.06 / +0.01 | -0.14 / -0.01 | **-0.24 / -0.02** |

  The 1k stopper alone was 4.1 nV/rtHz, as much as the op-amp: it was sized when the guitar drove the gate. From an op-amp it only
  limits the gate's conduction current and, with the gate's capacitance (a J201's few pF plus Miller, tens of pF), sets a corner in the
  MHz. ngspice on the hot pick (Red Rocks 18.85 at the 2.5 V rating and at +12 dB, D5/M6.5 and D10/M9.5): the speaker reads within 0.02
  dB from 1k down to 47R, and the gate current the op-amp supplies peaks at 0.30 mA at the rating and 0.56 mA at +12 with 100R (0.44
  mA with 1k: the source network, not the stopper, sets it), against the OPA1655's 100 mA short-circuit current. The OPA1655 (TI
  SBOS901C) has the quietest A-weighted floor of the parts tabulated (its 1/f noise, 11.8 nV at 100 Hz, is where the
  A-weighting is down 19 dB), 6 fA/rtHz, 1.9 pF common-mode, a 100 pF capacitive-load rating with 100R isolating the gate, and TI's own
  application section recommends it for guitar inputs. The ADA4625-1 is close (ADI data sheet Rev. 0, table 2: 5.5 / 3.6 / 3.3 nV at
  10 / 100 / 1k Hz, 4.5 fA; unity-gain stable, 1000 pF loads) and at the speaker the two are indistinguishable (below); the OPA827 reaches v0.4 only at 100R and below, with no margin. Bipolar inputs are out: their current
  noise against a pickup's impedance at resonance (about 0.5 M with the 1M) is far worse.
- *Hiss where it is heard.* At the speaker (REC), every source in (ngspice .noise on rhythm.py: each resistor, the J201s with their
  flicker cards, every other op-amp's en; the follower's en(f) and in added from its datasheet through the jack-to-speaker gain;
  hardware/verify/input_noise_speaker.py), against v0.4, third octaves 40 Hz-20 kHz, at D0/M5, D5/M6.5, D10/M9.5 and D0/M5 Bass 10:
  with the input shorted, OPA1655, OPA827 and ADA4625-1 all read within 0.01 dB of v0.4 in every band and in the A-weighted total
  (v0.4: -66.60, -59.89, -46.96, -66.01 dBV(A)). The input stage is 25 to 37 dB under the stages after it at the speaker (the follower's
  share -31.8 dB(A) at D0/M5, -25.3 at D10/M9.5; at 100 Hz, where the OPA1655's 1/f noise is, -37 to -28 dB; v0.4's 1k stopper alone
  was -29 to -24 dB(A)), so the OPA1655's 9 dB more at 100 Hz at the gate never reaches the speaker. With a humbucker the A-weighted
  total is +0.01 to +0.02 dB for all three parts alike, and one band moves, 4 kHz, +0.15 to +0.39 dB: not hiss but the pickup's own
  resonance, which v0.4 loaded with Q1's input capacitance (about 25 pF with its Miller share, through the 1k) and the follower does not
  (1.9 pF): the resonance moves from 3396 to 3476 Hz and the signal in that band rises 0.85 dB, more than the noise does. The engine's
  source is ideal (a DI), so the plug-in does not change; on the hardware a 22 pF C0G at the jack (CJK) puts the v0.4 loading back:
  with it the resonance is at 3396 Hz again and every band, every setting, reads within +0.02 dB of v0.4 with the humbucker (input
  shorted, within 0.01). CJK is also RF's path to ground ahead of a CMOS input that otherwise has almost nothing in front of it (v0.4's
  1k and Q1's capacitance did that by accident): the OPA1655's EMIRR IN+ is 36 dB at 400 MHz, 42 at 900 MHz, 52 at 1.8 GHz, 64 at
  2.4 GHz and 77 at 5 GHz (TI SBOS901C table 7-1), and CJK against the cable's impedance (about 100-150 ohm at RF, a pole near 50 MHz)
  and RPI into the op-amp's input and the clamps' capacitance (about 6 pF, a pole near 120 MHz) add some 25 dB more at 400 MHz. A
  ferrite bead would act mostly above 100 MHz, where that rejection is already 60 dB or more, so there is none; below 400 MHz the
  datasheet gives no EMIRR, and the follower is linear there (it passes, it does not detect).
- *What the jack survives (the guarded clamp).* The 100R stopper sits after the op-amp and protects nothing at its input; the 100 nF
  passes a fast edge straight to it. So a BAV199 (Nexperia low-leakage series pair: 160 mA continuous, 500 mA repetitive, 4 A for
  1 us) sits with its two diodes antiparallel between the follower's input node (bin, its common pin) and a guard node (GRD, pins 1
  and 2), and GRD is fed from the follower's own output through RGD, 1k, and clamped to the small-signal +/-15 V by a BAV99 (onsemi
  BAV99LT1: 215 mA, 450 mA repetitive, 2 A for 1 us). Playing, GRD is the input copied by the follower, so the BAV199 sees only the
  op-amp's offset (at most 1 mV at 25 C and 2 uV/C, 1.12 mV at 85 C: TI SBOS901C) and carries nothing: at 2.5 V and 10 V peak (82 Hz
  and 1 kHz) under 0.01 nA in ngspice, and the gate within 0.1 uV of the input with no clamp at all (with the clamps to the rails, as
  first built, 36 to 150 uV and 1 to 46 nA, their junction capacitance charging). The jack-to-gate response with the humbucker, the
  humbucker on a 1 nF cable and an open jack is the unclamped circuit's to 0.001 dB from 10 Hz to 100 MHz (resonance at 3388 Hz in
  ngspice's 200-per-decade grid, the 3396 Hz of the input noise grid; no new peak anywhere: the guard bootstraps the diodes' 2 pF away
  rather than adding a path), and a 10 mV step at the follower is as clean as without clamps. RPI, 330R, sits between bin and the
  op-amp's + input, sized by a rule: the smallest standard value that keeps the op-amp's input at or under half its 10 mA absolute
  maximum in every steady fault (270R: 5.9 mA at 18 V; 220R, the first value: 7.1 mA). A fault runs bin -> BAV199 -> GRD -> BAV99 -> rail, every part inside its own surge rating, and RGD keeps the
  op-amp's output current to a few mA (ngspice, input section with the OPA1655's own input diodes; peak currents, the clamp charge, the
  op-amp's input and output, and the gate back within 10 mV after the fault ends):

  | fault | BAV199 | BAV99 | op-amp input | op-amp output | recovery |
  |---|---|---|---|---|---|
  | charged cable, 1 kV on 600 pF via 50 ohm (0.58 uC) | 19 A for ns | 19 A for ns | 120 mA for 22 ns, 4.8 nC | 44 mA for ns | 0.6 s |
  | IEC 61000-4-2 contact, 8 kV, 150 pF / 330 ohm (1.2 uC) | 25 A for ns | 24 A for ns | 152 mA for 36 ns, 9.3 nC | 52 mA for ns | 0.6 s |
  | 18 V switched in for 0.3 s (10 ohm) | 82 mA | 79 mA | 4.9 mA | 3.5 mA | 0.72 s |
  | line, +24 dBu (17.4 V peak, 1 kHz, 100 ohm) | 2.2 mA | 0 | 1.8 mA | 3.5 mA | 0.53 s |
  | 100 W / 8 ohm speaker (40 V peak, 1 kHz) | 22 mA | 19 mA | 3.8 mA | 3.5 mA | 0.72 s |

  The two discharges move their whole charge through the clamps in nanoseconds, under the 1 us surge ratings in charge (4 A x 1 us,
  2 A x 1 us); the op-amp's input sees at most 9.3 nC, inside the 2 kV human-body-model qualification it is rated for (1.3 A peak,
  0.2 uC). The steady faults hold the op-amp's input at or under half its 10 mA absolute maximum (4.9 mA at 18 V: the guard puts a second
  diode drop in the path, which is why RPI rose from 220R). Recovery is the 100 nF's charge leaving through the 1M (0.1 s), as with the
  clamps to the rails (within 30 ms of them in every case). Loud, not harmful.
- *The clamps' noise.* RPI's 330R is in series with the input (with the stopper, 430R in all). Hiss is judged where it is heard, at the
  speaker, shorted and with the humbucker, at or below v0.4's: 0.00 dB(A) at all four settings, worst third octave +0.03. For the
  record, the gate node (a diagnostic): about +0.03 dB shorted and 0.00 with the humbucker against v0.4, between input_hiss.py's 330R
  and 470R columns (the op-amp's own noise adds to the resistor's). A diode adds noise current at its input node however it is biased; the guard removes its DC leakage
  and its capacitance, not that. Biased in reverse (the clamps to the rails, as first built) a diode's noise is the shot noise of its
  leakage, 2qI_R; at zero bias (guarded) it is the thermal noise of its zero-bias conductance G0, 4kT G0, and the BAV199 datasheet
  gives no G0, so it is bounded from what it does give. Its leakage has two parts. Diffusion current saturates (it does not grow with
  the reverse voltage) and grows with temperature as n_i^2 (about T^3 exp(-1.12 eV / kT)), so the 80 nA maximum at 150 C bounds it
  there, and scaled to 85 C by n_i^2 it is at most 0.18 nA; at zero bias it gives 4qI_S (G0 = I_S / V_T). Generation current grows
  with the depletion width, which at zero bias is sqrt(0.7 / 75.7) of what it is at the datasheet's 75 V test voltage, so the 85 C
  bound below (19 nA) gives at most 1.8 nA of it near zero bias, and 2qI_g there (G0 = I_g / 2V_T). Together, per diode, the shot
  noise of 2.2 nA. At the speaker with the humbucker, both diodes, over D0/M5, D5/M6.5, D10/M9.5 and D0/M5 Bass 10:

  | clamp, leakage | 85 C, dB(A) | worst third octave | 150 C, dB(A) |
  |---|---|---|---|
  | typical part (about 80 pA at 85 C), either arrangement | 0.00 | +0.01 to +0.03 | |
  | to the rails, the maximum (19 nA per diode at 85 C, interpolated) | +0.09 to +0.43 | +0.4 to +0.9 | +0.4 to +1.6 |
  | guarded, the maximum (the zero-bias bound above) | +0.01 to +0.05 | +0.05 to +0.12 | +0.8 to +2.8 |

  The 85 C maximum is the datasheet's 5 nA (25 C) and 80 nA (150 C) maxima interpolated on a log scale, not a datasheet figure; the
  150 C column is only for completeness: nothing at the input jack of a working amp is at 150 C (the electrolytics around it are rated
  for 105 C), and at 150 C the diffusion current dominates, where a diode at zero bias has twice the shot noise of a reverse-biased
  one. The op-amp's offset puts 1.1 mV across the BAV199 at 85 C, at most 44 pA of DC through it (G0 x 1.1 mV), 44 uV across the 1M.
  The BAV99's leakage lands on GRD, a 1k node: no hiss. Looked for and not used: onsemi FJH1100 (picoamp maximums; obsolete), a
  2N4117A as a diode (InterFET / Linear Systems: 1 pA at 25 C, 2.5 nA guaranteed at 150 C, 50 mA forward, but no surge rating for its
  gate junction, so neither discharge can be shown survivable), the PAD series (10 mA forward, under the speaker-output case).
- *Engine against ngspice* on the hot pick (Red Rocks 18.85, speaker RMS 30-60 / 60-100 ms after the pick, dB re 1 V): D5/M6.5
  natural 17.80 / 17.89 ngspice, 17.80 / 17.90 engine; +8 dB 20.02 / 19.32, 20.03 / 19.32 (v0.4 ngspice: 17.45, the fold); D10/M9.5
  natural 23.61 / 22.51, 23.61 / 22.52; +8 dB 24.42 / 22.89, 24.41 / 22.86 (the 100R stopper; with 1k the same within 0.01 dB).

Against the DC-coupled input the puzzle DI nulls at -44..-47 dB. The plug-in reads input 1 (the
left channel of a stereo input), as Hanwell and Rindu do. The engine's defaults are the plug-in's (Treble 4.4, Middle 8.2, Bass 5.1,
Master 7.8: the v0.4.1 positions rounded to the knobs' 0.1 grid); the bass shelf is flat at 5.1.

**The attack squash and its references (2026-12-14).** The onset check's line dip (the gain against the
setting's own 40 dB-down twin, 15-150 ms after the pick, below the line from the pick to the sustain) is judged per onset against
the largest reading of FOUR TONEX captures (full20s, fresh_crunch, john, slo_punch54), each swept through its own limit, plus 0.5 dB,
and the amp at its worst cell over Drive 3-10 x Master 3-10. A capture read at one input level sits wherever its recording put it
relative to its own power section; swept, it is the reference's equivalent of our Master scan. Renders: jfet-pre/tonex_offline.py,
one capture per process, the suite's onset stimulus at -12 to +12 dB in 3 dB steps, each with its twin 40 dB below (at 0 dB the
readings reproduce the spec's renders: fresh_crunch, Red Rocks 18.85, 0.92). Worst line dip over the 24 onsets (dB), and the onset:

| capture | -12 | -9 | -6 | -3 | 0 | +3 | +6 | +9 | +12 |
|---|---|---|---|---|---|---|---|---|---|
| full20s | 0.14 | 0.13 | 0.34 | 0.62 | 1.03 | 1.43 | 1.44 | 1.27 | 1.23 |
| fresh_crunch | 0.87 | 0.99 | 1.00 | 1.20 | 1.45 | 1.38 | 1.41 | 1.39 | 1.79 |
| john | 0.16 | 0.17 | 0.25 | 0.81 | 1.89 | 2.48 | 3.02 | 3.34 | 3.42 |
| slo_punch54 | 3.94 | 4.00 | 3.55 | 3.05 | 2.73 | 2.34 | 1.94 | 1.83 | 1.81 |

slo_punch54 has no linear twin: its -40 dB render is only 8 dB below its 0 dB one (-38.3 against -30.2 dBFS), and lower than about
-70 dB it sits on its own output floor (-54 dBFS) before it is linear (at -60 dB it still moves 1.1 dB per 3 dB). A twin that
compresses too cancels part of the squash, so its readings are lower bounds and a limit built from them is strict, not lenient; with
its file now reproducing from its chain (the reason it was diagnostic), it is a limit like the others. The power section's squash
(the pair entering its limit on the attack and not yet on the sustain, largest at Master 6.25-6.6, doubled at REC because the cab
removes the harmonics the clipping made: Red Rocks 18.85 at D5/M6.5 reads 2.22, against 3.83) is what the references do at their
own limit. Still over at the 0.5.0 base: the puzzle lead's 60.12 s onset at Drive 10 / Master 3 and 5 (1.63 and 1.58 against
1.25), made by the Drive limiter's 50 ms detector, which lets the pick through and then takes 3.7-5.9 dB off in the 30-150 ms
window (the limiter item, with the hiss).

**The shelves on real rails (the BOM review).** The bass and Presence shelves sat in the netlist as ideal op-amps referenced to Q3's
11.9 V rest, which no op-amp on +/-15 V can swing about. They are AC-coupled now (10 uF film, 1M to ground: the same 16 mHz high-pass
the rest reference gave) and run about 0 V on +/-15 V, their outputs within +/-13.5 V (srail, knee 0.5) in the netlist as in the
engine.

**Leakage: the G form (2026-12-15).** The basis: a film capacitor's leakage is bounded by its data sheet's
guaranteed insulation-resistance minimum at 25 C, times the guaranteed fraction left after endurance (0.5, KEMET R82), times the
guaranteed 25 -> 85 C factor for its dielectric: PET 1/25 (Dearborn's metalized polyester, 430P / 431P / 442P), polypropylene 1/20
(Dearborn's metalized polypropylene, 720P: 300,000 -> 15,000 MOhm.uF; 731P: 200,000 -> 10,000), C0G 1/10 (Vishay's GA C0G at 125 C).
So PET 0.02, PP 0.025, C0G 0.05 of the 25 C minimum (`hardware/verify/leak_audit.py`, its docstring the sources; it was R82's
failure criterion, 0.005, before). On that basis the shelf's input coupling (CTBR, 10 uF PET with 11.9 V across it, into RTBR's 1M,
then the shelf's DC gain) left 230 mV across PRÄSENZ's module, 99 mV across TIEFEN's boost element and 38 mV across its cut element.
Same-value polypropylene alone (CTBR, CDB, C3) left 7.7 / 3.3 mV on the first two; a DC block at the stack's source does not reach
CTBR (and leaks 51 uA itself as a 100 uF R60). The change, in the ruling's order:
- **CTBR 4.7 uF polypropylene** (WIMA MKP4D044706D00, 100 V), **CDB 1 uF** and **C3 22 nF polypropylene** (MKP 4, the same values:
  no AC change).
- **CTBG, 4.7 uF polypropylene, in series with RTBG** in the shelf's gain leg: the stage's DC gain is 1 (it was G0 at any TIEFEN), so
  CTBR's leakage on RTBR's 1M is not multiplied onto the shelf's elements.
- **CPBK, a 22 uF film DC block (KEMET R60DR52205040J) with RPBK 22k to ground**, into the Presence stage (RPA1 and the module's
  input end now on its far side): CTBG settles over tens of ms after power-up, and without the block that step reached the line jack at
  the LM3886's un-mute (-65.8 dBFS with CTBG alone, -54.5 with a 47 uF CTBG; 68 uF in CPBK: -75.9, against -78.5 before). With 22 uF
  the AMP jack reads -80.2 dBFS at power-on, the speaker 0.47 mV (4.55 before), and power-off 9.9 mV (100 before).

At the bound every pot element now carries at most 2.28 mV (TIEFEN's stack element RB, Clip 10, Bass 10; from CB's 12.9 V; limit 3),
PRÄSENZ's and the shelf's elements 0.000; the knob moves' speaker pulses from the leaks are at most 5.87 mV (Volume 10 -> 0 in
the hot context). CPBK, a film part with about 1 mV across it (the shelf's output at DC), leaks under 5 nA at the bound into the stage's
2.0k input. The response: 41 Hz -0.064 dB at the worst grid point (20 Hz -0.27), all of it in the engine: the shelf with CTBG is second
order (bassShelfFull, two first-order sections: CTBG's corner near 3.4 Hz and the shelf's own), CPBK a high-pass into the stage's
input resistance in the lows (RPBK || RPA1 || half the module, 2.03k: 44.7 ms), and CTBR's high-pass now on what its far side
really sees, RTBR in parallel with the shelf's 1 / G0 divider (24.4k; the engine had 1M alone, 10 s where the circuit's was 0.244 s).
compare.py at 41 Hz: -78.0 dB residual at the speaker (-38.9 before, that time constant); 20 Hz -84.7 (-30.5); the round-4 settings
-65.2 to -68.0 dB, as before. Open (2026-12-15): amp-sanity's knob_lag, Volume 10 -> 0 at clean / Master 9.5, trails 1.24 dB at
150 ms (limit 0.5; 0.08 before). It is the infrasonic bump of Q3's signal-dependent mean (the chord's rectified DC, which Volume's
move steps) through the three corners now near 1.4-3.6 Hz (CTBR, CTBG, CPBK), at its zero crossing about 40 dB under the playing,
where the glide's timing against the ideal moves swings the frame level; the slow 10 s CTBR the engine had passed the step as a
near-constant offset. Every other knob is within 0.008 dB. The three readings (the even-order part, (y(x) + y(-x)) / 2, so
the playing's own low end cancels; low-passed at 20 Hz, 4th order; speaker volts = the AMP output x VFS / KREC):
- **SPICE at large signal** (the held chord, Volume 10 -> 0 in 20 ms at 0.5 s, every element Volume moves on a PWL): Q3's drain mean
  steps +1.45 V (10.45 V playing, 11.90 V at rest), the same at cdcebfc. At the speaker the G form's bump peaks -5.26 V at 54 ms, then
  swings +1.11 V at 100 ms (cdcebfc: -4.49 V at 61 ms, no swing back past -0.36 V); coil current 0.79 A peak (0.68). The engine:
  -5.16 V at 55 ms, +1.11 V at 100 ms; engine against SPICE -23.9 dB rms over the 600 ms (cdcebfc's engine -16.7 dB).
- **Ordinary hard playing** (the four real DIs, 20 s each; the peak over each, picks and stops included), G form against cdcebfc:
  clean 34-342 mV (cdcebfc 39-276), clean / Master 9.5 70-594 (55-488), crunch 138-639 (123-484), lead / Master 9.5 1.21-1.57 V
  (1.03-1.37), hot 1.20-1.50 V (1.09-1.30); 25.5 dB or more under the playing's peak at lead and hot (36 dB or more clean), +0.5 to
  +2.5 dB on cdcebfc; coil current 246 mA peak (214).
- **knob_lag band-passed** (the same renders, 20 Hz - 20 kHz, 4th order, the suite's measure): every Volume context within 0.028 dB;
  clean / Master 9.5, 10 -> 0: 0.000 (cdcebfc 0.000; raw 1.238 against 0.083).

**Clip's makeup ahead of the power amp (finding 3).** The makeup sat in the REC / AMP jacks' dividers, after the power amp, so the
speaker never got it (crunch, Clip 10: 9.1 dB quieter at the speaker than at the jacks). It is now an OPA2134 half on +/-15 V,
non-inverting, its gain set by an AD5293 in its feedback leg (the Clip controller's third gang, unity at Clip 0), between the Master
network (its input is the node the pair's gate was: 1 uF, 100k) and the pair's gate (a second 1 uF with 100k, which the gate's current
charges as it charged the first). Speaker, jacks and cab all play the made-up level, and the power amp is driven by it, so the hold
is fitted with it (below).

**Sag (finding 6).** Measured on the engine (sagprobe.py, sagrec.py), a 110 Hz pluck at 0.3, Sag 0 / 5 / 10:
- lead (Drive 9.47, Master 9.5): attack over body 1.3 / 3.3 / 5.9 dB (the pick lands on the full rail, the body is squashed), decay
  9.2 / 7.2 / 5.0 dB/s (longer sustain); hot (Volume 10 / Master 10) +2.3 / +4.6 dB and 6.0 -> 2.9 dB/s; crunch +0.7 / +1.7 dB and
  2.4 dB/s slower, with more breakup (NCR +2.0 / +3.5 dB); clean NCR +3.2 / +6.0 dB;
- no pumping: the 400 ms level of a held, decaying note never rises more than 0.25 dB (limit 1);
- recovery, a hard note, a gap, a hard pick, its attack against a fresh one: at the lead, Sag 10, 5.5 / 5.0 / 3.9 / 2.2 / 0.75 / 0.11 dB
  down after 5 / 20 / 50 / 100 / 200 / 400 ms: a time constant of about 100 ms, back within 0.1 dB by 400 ms. Playing that stays
  under the lowered ceiling (soft notes) is not touched by the droop at all, which is why the review's soft-note level recovered in
  2-13 ms;
- the brown-out, the design rule (2-3 dB) (superseded 2026-12-16 by the 4.5-5.5 dB: "Sag, the deeper brown-out", below): the sense amplifier's soft limiter is 10 V (it was 17 V: Sag 10 took 5.7-5.8 LU off at the lead
  and hot). Sag 10, loudness change on the puzzle and Red Rocks DIs: clean -1.4, crunch -2.0, Drive 8.9 -2.4, lead -2.8, hot -2.8 LU (sagdmax.py).

**Sag, the deeper brown-out (v0.5 final, 2026-12-16).** DURCHHANG's quarters were dead at all four supply contexts (Master 10 /
Volume 6 and 7, Master 7.8, Drive 8.876) and its switch_dead 0.1 -> 2.6 failed there. The cause is the brown-out itself: every
measure the suite reads for Sag (squash, comp6, sustain, soft THD, PDL) is a level change of a clipped body, bounded by how far the
ceiling comes down, and that is the brown-out. Across every change tried on the limiter and the reservoir (Reff 8-50 ohm, Dmax
10-22 V, Ra 10-68k, Rr 30-100k, knees 0.12-0.34 A) the effect per LU of brown-out stayed at about 0.8-1.1: no plain-part change gives
dead-free quarters at 2-3 dB. The ruling: Sag 10 goes to a 4.5-5.5 dB brown-out, today's 2-3 dB stays lower on the knob, and
saved sessions map by effect (below). A second ruling the same day lets Sag 10 go to 6.0 dB where it buys real margin on
the quarters (the knob rule is the binding one; the 4.5-5.5 dB window was the own): the 8.47 V droop below.
- **The depth: the pair's droop 8.47 V at Sag 10** (was 5.0 V: Dmax 10 V x kL 0.5). The limiter's node cannot simply be scaled up:
  it sits at Vr + Dmax on op-amps whose top is 17.98 V (+18 / -15 V), so Dmax 17 V would need a 23 V node. Instead the node's full
  scale comes down and the injection doubles: the tail's emitter resistor 24.9k -> 29.4k (full scale 2.5 V x 100k / 29.4k x alpha =
  8.47 V; the node peaks at 14.5 V), the LM337's difference amplifier x0.5 -> x1.0 (10.0k / 10.0k), the LM317's x-11/60 -> x-11/30
  (102k / 37.4k). The knee Dmax / Reff stays 0.2 A, so the input stage (115k / 453k) is unchanged; Reff is 42.35 ohm.
- **The law: a specific taper, no switch.** No power law reaches more than about 1.05 x the quarters' floors at this depth (p 0.55-0.75,
  the 8.0 V screens). The module is made to order anyway, so its law is the table that maximizes the worst quarter over the four
  contexts (a max-min search over PCHIPs through Sag 2.5 / 5 / 7.5): 0 / 0.35 / 0.65 / 0.85 / 1 at Sag 0 / 2.5 / 5 / 7.5 / 10
  (equivalent powers 0.76 / 0.62 / 0.56; searched on the 8.5 V screen with the worst half held to 57 %). The RS switch module is gone (the travel yardstick: the switch at 0.05 against a track
  whose start lies before it left 5.8 % of the droop at the first contact against 3.2 % nominal at Sag 0.1). The track runs to its CCW
  end, where the wiper's 2 ohm leaves RE / (R + 2 RE) = 2e-5 of the droop; the engine takes Sag 0 exactly as none.
- Knee screens at 8.0 V (best worst-case margin over the quarters and switch_dead, the searched law): 0.12 A 1.040, 0.20 A 1.055,
  0.34 A 1.031. At 8.5 V the margins reach 1.16 and hot is -5.90 LU, inside the second ruling's 6.0 dB: the depth chosen (study
  results: TUNE screens with Sag overrides).
- Depth on the puzzle and Red Rocks DIs (first 10 s, sagdmax's measure, Sag 10 against 0, at 8.0 V; study results): lead -5.27, hot
  -5.37, Drive 8.9 -4.64, crunch -3.79, clean -2.70 LU.
- **Quarters (the suite's own quarters and switch_in rows, Sag only, on a UH20_TUNE build of this tree with no overrides set:
  STAMP tree=conv-sag2@ec9ce52f8 dirty eng=ea12eca5 const=f40d3f9e overrides=none; 2026-12-16): 0 FAIL.** Each quarter's best
  measure over its floor (THD medium over 2, the others over 1), Q1 / Q2 / Q3 / Q4: Master 10 / Volume 6 1.7 / 3.0 / 1.7 / 1.2
  (THD, then comp6 at Q4); Master 10 / Volume 7 1.65 / 1.4 / 1.6 / 2.2 (THD, squash and comp6, soft THD); Master 7.8 1.2 / 1.5 /
  1.3 / 1.2 (comp6); Drive 8.876 1.5 / 1.4 / 1.2 / 1.1 (THD, squash, squash and attack, soft THD, squash and attack). Worst 1.1 at
  Drive 8.876's top quarter (as the suite prints it, to 0.1; the table search's study figure there is 1.15). Worst half 55.4 % (Master 10 /
  Volume 7, 44.6 / 55.4; the suite's limit 60 %, the target 57 %); the others 53 / 47, 50 / 50, 47 / 53. Sag 0.1 -> 2.6: worst
  Master 7.8, loudness 1.2 LU (floor 1); the others 1.5-1.8 x their floors. Sag 0 -> 0.1: at most -0.05 LU and 0.04 dB of shape
  in seven contexts. The suite agrees with the table search (1.154 / 55.5 %) to within 0.05 at every quarter.
- **Unit-to-unit spread (parked).** With nominal parts, the table's worst quarter margin over the suite's floors is 1.154 and its
  worst half is 55.5 %. Built units spread wider. The P11 sheet states conformity as the wiper's error over the whole applied
  voltage, measured over the centered 90 % of travel; it gives ±5 % for a linear track and no figure for a specific taper, so ±5 % is
  used here. With that form, 20 % relative error outside the tested span, and rotation and travel tolerances, the 5th-percentile
  worst margin over 100 drawn units is 0.64 to 0.73 and the 95th-percentile half is 60.5 to 61.1 %. Two things cause it. First,
  droop in dB rises steeply with the share near full scale, so the top quarter sits on only 15 % of the track and an absolute error
  there is a large part of its span; with error-free ends the 5th percentile is still 0.76 to 0.80. Second, on 280° units knob 10
  falls at about 98 % of the track, outside the span the sheet's test covers. If unit-to-unit work is taken up, the directions to
  try are a stage that makes droop in dB closer to linear in the share, so the law moves toward equal quarter spans, and a knob
  range that stays inside the tested span. The plug-in simulates the nominal circuit, so this does not affect the release.

**Sag's electrical margins at the 8.47 V droop (v0.5 final, 2026-12-16).** Worst-case arithmetic on the tree's constants (blocks.py)
and opamp_headroom.py's limits (OPA2197 guaranteed swing into 10k, hot; knee 0.25 V; supplies at worst tolerance), STAMP
tree=conv-sag2@ec9ce52f8 dirty net=a9ed53b5 const=f40d3f9e eng=ea12eca5 overrides=none: 0 FAIL. "Hot" here is 70 C, the
electrical margins' temperature; the 0-40 C in "Sag's soft limiter" is only the range over which the tanh's sound is stated. Vr is 5.668-6.378 V (the 18 V at
the LM317AT's worst tolerance, the 20k / 10k divider at 1 %, the follower's 250 uV); the full-scale droop is at most 8.758 V against
8.47 V nominal (the LM4040C25's +/-0.5 % and 100 ppm/C over 0-70 C, 29.4k and 100k at 1 %, the sink's offset, alpha <= 1).

| stage | worst case | against | margin |
|---|---|---|---|
| SNA, the sense's half-wave stage, at 11.5 A (the LM3886's current limit, typical: SNAS091C gives 7 A min, no maximum) | -1.82 V | its low knee -13.75 V | +11.93 V |
| SNB, the sense's summer, at 11.5 A | 11.55 V | 13.89 V | +2.34 V (past it nothing moves: from 1 A the limiter is at 99.991 % of full scale; at the LM3886's 7 A minimum limit, 100.0000 %) |
| LTI, the limiter's input stage | -2.94 V | -13.75 V | +10.81 V |
| LTT, the limiter node | Vr 6.378 + 8.758 = 15.14 V | its knee 16.68 V (the 18 V at its 17.23 V minimum less swing and knee) | +1.55 V |
| LTT, the other excursion | -3.09 V | -13.75 V | +10.66 V |
| SAS, the ideal diode charging | 15.14 + the 1N4148 at 0.27 mA, cold, 0.60 V = 15.74 V | 16.68 V | +0.95 V |
| SRV, the reservoir's buffer | 15.14 V | 16.68 V | +1.55 V |
| INN, the LM337's injection | +8.78 V | 13.89 V | +5.11 V |
| INP, the LM317's injection | -3.22 V | -13.75 V | +10.53 V |
| LTS, the tail sink at Sag 0 (1.7 nA), low corner | 2.16 / 1.72 / 0.93 V above its V- at 0 / 25 / 70 C | swing + knee 0.55 V | +0.37 V at 70 C |
| LTS at Sag 0.1 (1.25 uA), low corner | 4.04 / 3.69 / 3.04 V above V- | 0.55 V | +2.49 V at 70 C |
| LTS at Sag 10 (83.4 uA), low corner | 21.60 / 20.95 / 19.75 V above V- | 0.55 V | +19.20 V at 70 C |
| LTS, the top side: Sag 10, cold, high corner | +8.96 V (absolute, V- at its least negative -14.30 V) | its high knee +13.89 V | +4.93 V |
| the pair's LM317 at 108 V mains, Sag 0 | 15.80 + 3 V | the + reservoir's full-power trough, 28.75 V | +9.94 V (Sag lowers its output by up to 3.22 V: +13.16 V at Sag 10) |
| the pair's LM337 | Sag moves V- toward ground by up to 8.78 V (to 5.52 V at worst tolerance) | | its dropout margin only grows |

The tail sink (cure D + 100k, 2026-12-16; the ratio raised from 30.1k to 49.9k the same day: at least 0.3 V over the
knee hot on the stated spread). The op-amp drives the Darlington's base through 49.9k with 10k from the base to -15 V, so its output
sits at 5.99 x the base's height above the rail (plus 49.9k x the first transistor's base current), and 100k across the
second transistor's base-emitter carries the whole tail while it is under about 5 uA: at the bottom of the knob the second transistor
is off and the base sits one junction above the tail's top. The rows are Gummel-Poon DC arithmetic with the 2N3904 card's numbers,
checked against the tree's own ngspice deck at nominal parts within 5 mV (Sag 0: 2.36 / 1.89 / 1.14 V at 0 / 27 / 70 C; Sag 0.1:
4.29 / 3.91 / 3.31 V; Sag 10: 22.42 / 21.74 / 20.63 V). The low corner takes the card's Is x 3 (about 30 mV less per junction: the
2N3904 sheet gives no VBE at these currents, so this is a stated spread, not a sheet bound), the divider at 1 % corners (gain 5.891),
the reference and RE at their tolerances; the high corner Is / 3 and gain 6.091. The tightest, Sag 0 at 70 C, is +0.37 V (it was +0.07 V
at 30.1k); there the target tail is 1.7 nA, so even an output held at the swing limit would leave the tail at essentially nothing.
The top side keeps +4.93 V. Its load is
40.1k to the rail, so the 10k swing figure is conservative. The 100k costs 2.2 % of the pair's tail at Sag 0.1 (0.14 % at
Sag 10; leak_law at nominal parts), a level shift (0.19 dB of share, under the travel row's 0.5 dB).

Loop stability (AC, the tree's op-amp macro and 2N3904 card, series injection at the feedback node; scratch lts_loop_D.py, STAMP
tree=conv-sag2@ec9ce52f8 dirty net=5fdbaddb const=f40d3f9e eng=ea12eca5 overrides=none; at 49.9k / 10k):

| Sag | DC loop gain | crossover | phase margin (0 / 27 / 70 C) |
|---|---|---|---|
| 0 | 30.8 / 30.0 / 28.8 dB | 188 / 188 / 178 kHz | 144 / 145 / 146 deg |
| 0.1 | 70.4 / 70.3 / 70.1 dB | 501 / 501 / 473 kHz | 116 / 116 / 116 deg |
| 10 | 84.3 dB | 1.59 MHz | 79 / 78 / 77 deg |

Leakage (the corner leak:sheet70, leak.py: each 2N3904's sheet-maximum ICEX, 50 nA at 25 C doubled per 10 C, 1.13 uA at 70 C). The
two leakages reach the tail whatever the op-amp does, so the tail cannot go below their sum, 2.26 uA (the tail of Sag 0.178); below
that setting the op-amp saturates low and the law is flat, above it the leakage adds 1.13 uA (continuous, non-decreasing; leak_law,
STAMP tree=conv-sag2@ec9ce52f8 dirty net=f42f029d const=f40d3f9e eng=ea12eca5
corner=leak:sheet70 overrides=none). With nominal parts nothing is measurable. A graded consequence under the corner rule:
it is judged by the corner rows against the ceiling (every position Sag 0-0.5 within 0.5 LU and 0.5 dB of nominal parts, the law
non-decreasing), not here. (hardware/verify/sag_margins.py prints every row above but the loop table.)

**Sag's stages are control class (the rule, 2026-12-16).** Audio stages take the 1 V floor. A stage is control class
when no program signal passes through it and its output reaches the audio path only through a control quantity filtered by a stated
time constant, checked as built by tracing the stage's output to the audio path, not by its name or purpose; a control-class stage
needs a positive guaranteed-worst-case margin, its knee included, and a stated consequence past it. Traced in blocks.py (sag_sense,
sag_tanh, sag_reservoir): the speaker current is sensed in the speaker's return, outside the program path, and every Sag stage's
output reaches the audio path only as the pair's rails, which follow the reservoir, CRS 1 uF to Vr, charged through 33k || 100k
(24.8 ms) and returned through 100k (100 ms). Per stage, the time constant between it and the audio path:

| stage | its output goes to | time constant to the audio path | margin (table above) | past its knee |
|---|---|---|---|---|
| SNA, SNB (sense rectifier) | the 2k / 1 uF sense filter, the limiter's input | 2 ms, then the reservoir's 24.8 / 100 ms | +11.93 / +2.34 V | nothing moves: from 1 A the limiter is saturated |
| LTI (limiter input) | the pair's bases | the reservoir's 24.8 / 100 ms | +10.81 V | the droop's shape at currents far past the knee only |
| LTT (limiter node) | SAS, the reservoir | 24.8 / 100 ms | +1.55 V | the deepest droop at Sag 10 falls slightly short, smoothly |
| SAS (ideal diode) | the reservoir through 33k | 24.8 / 100 ms | +0.95 V | the same: the deepest droop falls slightly short, smoothly |
| SRV (reservoir buffer) | INN, INP | the reservoir (named below), upstream: at least 28 dB at 164.8 Hz | +1.55 V | the same |
| LTS (tail sink) | the pair's tail current (the knob's depth, DC) | through the pair and the reservoir: 24.8 / 100 ms | +0.37 V at Sag 0, 70 C | at Sag 0 the target tail is 1.7 nA: an output at its swing limit leaves essentially nothing either way |
| INN, INP (injections) | the foot of the pair's regulators' set resistors | the reservoir (named below), upstream: at least 28 dB at 164.8 Hz | +5.11 / +10.53 V | the rails' deepest moves fall short, smoothly |

SRV, INN and INP add no filter of their own, and nothing after them filters: the regulators' adjust bypass returns to the injection's
foot, so the pair's rails (its own +/-15 V LM317 / LM337, not the LM3886's unregulated +/-30 V) follow the foot at audio rate. Traced:
what a knee in one of them would clip is the reservoir's voltage, and the filter ahead of them is the reservoir itself, CRS 1 uF to Vr:
charged from the limiter node through RAS 33k || RRS 100k (24.8 ms, a 6.4 Hz pole) and returned through RRS 100k (100 ms, 1.6 Hz). The
sense is full-wave, so the limiter node's audio-rate content starts at twice the lowest note, 164.8 Hz for the low E, and reaches the
reservoir at least 28 dB down (6.42 / 164.8 Hz; the arithmetic of the first-order pole, not a run). So a knee in SRV, INN or INP would
cut the deepest droop's slow level, with its audio-rate part at least 28 dB under the limiter node's: control class, with the
reservoir as the named filter. Their own noise reaches the rails unfiltered: that is the hiss check's business ((d), the injection
network included), not the class rule's. The leakage corner, reported
under the corner rule: with nominal parts nothing is measurable; at the sheet maximum hot (leak:sheet70) the tail floors at 2.26 uA,
the tail of Sag 0.178, and its cost in sound is measured by the corner rows (pending).

**The tone and level knobs of an old session (2026-12-23, R149).** `UH20Migrate.h panelFrom04()`, fitted by `tools/session_migration.py` from both
amps' own netlists: Volume and Master by the 1 kHz level after them, Middle and Bass by the least residual of the tone stack's shape, Treble and
Presence jointly by the speaker's response over an 11 x 11 grid (at most 0.41 dB RMS, one third octave at most 0.84 dB, 40 Hz-16 kHz); between equal matches the
one with less Presence, which hisses less. The old defaults (Treble 3, Presence 5) load as Treble 4.4 / Presence 5, Treble 4 / Presence 6 as 5.7 / 4.8.
The power chip's gain is lower since R054, so the same playing comes out about 1.3 LU quieter; an old session takes that up in the Output trim, after
the circuit, where it costs neither headroom nor signal-to-noise. The new defaults themselves are that much quieter by design. `--check` holds the loudness within
0.3 LU (the mean over the four DIs) at the old defaults and at Treble 4 / Presence 6. Not mapped: Drive and Clip, which are other circuits
now, and the tighter low end above Volume 5 (the pad ahead of Q2).

**Saved-state migration (v0.5).** The plug-in now writes stateVersion (5) into its state; a state without it is v0.4.x and loads
through the registered per-parameter maps (source/dsp/UH20Migrate.h: one data table and one pure function per map). DURCHHANG is the
first: v0.4.x's Sag k -> v0.5's k', matched by effect (the four DIs' loudness drop, each engine against its own Sag 0, at the
contexts), declared uniform limit |delta effect| <= 0.5 dB at every old setting and context. Master's v0.4.1 convention above ("by
sound and output trim") is to be revisited under this mechanism; it has no map yet.

**The gain pots as built (finding 9).** (2026-12-14: LAUT and SUMME are plain pot modules now, "LAUT and SUMME on plain pots"; the AD5292s below remain for ANTRIEB only.) LAUT, SUMME and ANTRIEB were 100k pots on laws no catalogue taper has. The Alps A15
taper (the chart digitised in handoffs round12/alps_tapers.py) in their place, knob = rotation, on the suite's cliffs (quick tier):
LAUT failed at every context (shape jumps 2 -> 3 of 2.8x / 2.8x / 3.2x the median at clean / crunch / lead: A15's 12-30 % segment
climbs about 9 dB per knob unit against the law's 4); SUMME and ANTRIEB passed cliffs where it ran, but a catalogue law moves every
setting (A15 at SUMME 7.8 is 62 % against the law's 36 %, +4.7 dB into the power section): the reference tone, every context, the
gain map, the onset table and Clip's laws would be re-voiced. So (ruled) all three are digital pots on their laws:
- LAUT and SUMME: the top leg an AD5292-100 rheostat, the bottom leg an AD5292-100 and an AD5292-20 in series (97.7 and 19.5 ohm a
  code), each aimed at sqrt(R^2 + Rw^2) with 120 ohm per wiper. One tap of the fine part moves the level at most 0.163 dB within 40 dB
  of the top (knob 0.13; 0.105 dB at 1, 0.015 at 5: hardware/verify gainpot_steps.py). The bottom leg's two wipers floor the ratio at
  -52 dB.
- ANTRIEB: one AD5292-100 as a potentiometer: it spans 6.9 dB of the Drive stage's input (82k under it), one tap 0.010 dB at most.
- Ratings (digital_pot_ratings.py, worst case over 1980 settings): LAUT 7.0 V, 0.10 mA; SUMME 13.5 V (the shelves' swing), 0.30 mA;
  ANTRIEB 5.4 V, 0.03 mA; all on +/-15 V supplies.

**0 is silent.** (2026-12-14: superseded; the J113s, their gate drive and the 10k resistors are gone, and each knob's own second module is its mute: "LAUT and SUMME on plain pots".) On the wipers' floor a knob at 0 was not: at the hot setting (Drive 9.47, Master 9.5) LAUT 0 played at -52.3 LUFS
(peak -39.6 dBFS), the gain after the pot undoing most of the floor. LAUT and SUMME each have a mute (ruled): two J113s
(rDS(on) 100 ohm max, Vgs(off) -0.5..-3 V), one across the pot's bottom leg and one to ground behind 10k in series with the pot's output,
ahead of the next stage's high-impedance input. Their gates sit at -20 V (the -30 V rail through a 20 V zener; the MCU's pin through an
RC over 20 ms and a level shifter): open, the gate-drain junction stays at least 5.4 V past the worst pinch-off for any signal the nodes
carry (LAUT +/-7 V, SUMME +/-9.6 V) and 1.5 V inside V(BR)GSS at the largest positive swing; at exactly 0 the MCU ramps them shut.
- Knob 0 now (REC, peak): hot LAUT 0 -76.7 dBFS, hot SUMME 0 -92.5, Volume 0 / Master 10 -82.3, Volume 10 / Master 0 -89.0, clean
  LAUT 0 -88.1, clean SUMME 0 -98.2; every one -inf LUFS (gated). The hot LAUT residue is at the level the hardware's own hiss would be
  there (Q1's noise through the Drive branch and the stages after it).
- The engine leaves the open devices out (their junction capacitances, a few pF at nodes of 25k or less, and 1 nA of leakage). ngspice
  with the full device (rhythm.py's J113X: a card on the data sheet's worst case, Vto -3 V) against none (hardware/verify/mute_offstate.py):
  at the defaults the speaker residual is -81.9 dB, at Volume 10 / Master 10 1 kHz -52.0 dB (the solver's own floor there -63.6), at the
  chaotic hot corners (2637 Hz, Presence 10 at 6 kHz) at the solver's floor (-37.6 / -23.5 against -38.5 / -23.7 for a 1 TOhm resistor
  added instead), the harmonics within 0.01 dB where the waveform is not chaotic.
- The 10k's thermal noise beside the pot's Thevenin and the follower's 8 nV/rtHz (hardware/verify/mute_noise.py): +4.5 dB at the pot's
  output at LAUT 1, +2.5 dB at 5, +1.5 dB at 10 (OPA2134 class at the next input). Behind it Q2's 10k gate leak (13 nV/rtHz) and its own
  noise, and from the Drive branch up Q1's noise amplified, dominate, so at the output it is about +2 dB at Volume 1 and under 1 dB from 5 up.

**NaN poisoning (the audit after Rindu).** A NaN handed to a bracketed solver (the J201 stages, the pair, the gate
clamps, the LED string) closed its bracket on the lower end and returned a finite answer, so a poisoned stage played on finite and
silent and the divergence guard never acted. Each solver now poisons its own state and returns NaN on a non-finite input or state;
table lookups cast safely (cellOf, the LED table) and pass the NaN on; the guard also sees the output gain; reset() settles the pair
on its rails before anything else and puts the controller's glides, the input and the output gains back at their targets. Output for
finite inputs is bit-identical. A NaN poked into any of 65 states mid-note reaches the guard (one trip) and the engine is back within
-57 dB of the unpoked render a second later (nanpoke.cpp; uh20_tests checks 12 of them).

## v0.5 final: knobs clearly audible (Drive's pot law, the Bass shelf) (2026-12-01)

The per-knob table (every knob, every quarter, in CLEAN, CRUNCH (Volume 7, Master 7.5), LEAD and HOT (the lead at Master 9.5)) found
two knobs that broke the design rule (every quarter at least 1 dB on some perceptual measure; no half carrying more than about 60%).

### ANTRIEB: the pot's law

On a fine grid of the circuit's own position d:
- The sound changes almost linearly over d 0..5, where the digital pot blends the Drive stage in (clean PDL -4.9 to +0.4).
- Over d 5..10 it changes only +1.1 dB PDL, +2.5 THD soft and +2.2 THD hard. The stage, Q2, Q3 and the pair already read about
  -10 dB THD at -6 dBFS, and the limiter holds the stage's input.
- Removing the threshold's tracking altogether (the third gang) changed 5 -> 7.5 by under 0.1 dB.
- The quarter 5 -> 7.5 moved PDL 0.3-0.4 dB in every context, and 0 -> 5 carried 83% of clean PDL.

So the knob gets a pot law: d = 0.50 x + B (e^(0.28 x) - 1), B set so that x = 10 is d = 10 (smooth, no kink). Knob 2.5 / 5 / 7.5
is d 1.58 / 3.49 / 6.07.
- The engine applies it in setParams, so every internal law (the blend, the limiter's gangs, DOP, the trims, the Clip calibration,
  the ONSET table) stays in d and keeps its calibration.
- rhythm.py applies it in netlist(). uh20_onset builds the table on the d grid (driveKnobFor), and the tests name d.
- The switch stays at the knob's 0.05.

How it was chosen (2026-12-02, the settled quarters rule): the suite judges a gain knob by the composite PDL + onset, the
per-quarter moves of the apparent distortion (PDL, on the puzzle lead's DI) and of the breakup onset (how soft a pick breaks up,
THD -30 dB) summed, and no half of the travel may carry more than 60% of it. Over d 0..5 PDL moves; over 5..10 PDL barely moves
but the onset falls 3-5 dB. The two pull knob 5 in opposite directions by context: the crunch (its onset moves late) needs knob 5
at d >= 3.36, the Master 9.5 contexts (their PDL moves early) need d <= 3.61. A search over (A, C) and over PCHIP tapers on 0.25-step
grids of d in all 8 contexts (round11 onsetgrid.py, pdlgrid.py, lawsearch3.py) found 136 smooth laws in that window; this one
balances the two at 58% each, moves PDL or onset >= 1.9 dB every quarter, and has no step failing cliff_local (over 1 dB, 2.5x the
median and 1.8x its neighbours). On the onset alone no law passes (64% at best), and the first law (0.45 x + B (e^(0.45 x) - 1),
knob 5 at d 2.77) read 94% there; a steeper 0.55 x + B (e^x - 1) had put d 6.6..10 into the last knob unit, a 3.2 dB gain jump.

Renumbering, the same circuit and so the same sound: d 2 / 3 / 5 / 6 / 8 / 9 / 10 is knob 3.10 / 4.42 / 6.57 / 7.44 / 8.88 /
9.47 / 10. The spec's contexts were renumbered to keep testing the same sounds.

HÖHEN and MITTEN laws (2026-12-02, the same rule on the level-matched in-band shape): each knob's law is a monotone cubic (PCHIP)
through fixed points, mapping the rotation to the position on the stack pot's own law (trebleLaw / middleLaw). Since 2026-12-13 each
is one specific-taper pot module made to the whole law (see "The tone pots as built" below; until then digital pots the MCU set).
- HÖHEN: rotation 2.5 / 5 / 7.5 -> 3.00 / 5.75 / 8.05. The crunch had 62% of its shape change in 5-10; now the worst half is 56%
  (clean, Master 3). The reference clean tone's Treble (v0.4.1's 3, the position 5.1139) is knob 4.3856.
- MITTEN: rotation 2.5 / 5 / 7.5 / 8.2334 -> 1.70 / 3.35 / 6.90 / 8.2334, the reference Middle 8.2334 a fixed point. 0-5 had carried
  62-73% of the shape; on 3.05 the worst half was 52% in the suite (57.7% on the search grid), the slope within 0.41-1.98 so no
  stretch of the travel is a cliff. (2026-12-13) Knob 5 moved from 3.05 to 3.35: the clean context at Master 9.5 read 60% in its
  upper half (a FAIL at the 60% limit); at 3.35 the worst half over every context is 56%.
- TIEFEN needed nothing: judged on its core band (the third octaves within 3 dB of its peak change) it is monotone everywhere, and
  its halves are at most 54%.

The first law's quarters (0.45 x + B (e^(0.45 x) - 1); superseded: the final law's rows are in the per-knob table and amp-sanity's quarters), PDL / level-matched shape max:

| context | 0-2.5 | 2.5-5 | 5-7.5 | 7.5-10 | first half's share of PDL |
|---|---|---|---|---|---|
| CLEAN | +1.7 / 4.4 | +1.7 / 3.0 | +1.9 / 5.4 | +1.0 / 1.3 (THD soft +2.5) | 53% |
| CRUNCH | +1.2 / 2.5 | +1.3 / 2.5 | +1.5 / 3.0 | +1.0 / 1.5 (THD soft +5.0) | 51% |
| HOT | +1.7 / 3.3 | +1.7 / 3.6 | +2.0 / 4.1 | +0.9 / 0.9 (THD soft +2.8) | 55% |

### Knob moves: the suite's walk detectors (2026-12-02)

amp-sanity's refined walk metric (HF share over the sides) and its low host rates found four real problems, all in how knobs move.

1. **Master out of 0.** The level law is 0 at 0, so a one-pole glide crossed its steep start (0 to -40 dB) within a quarter of a
   millisecond. The 8-sample rebuilds stepped the level by up to 2x per step, a 6 kHz zipper: from Master 0 the level came up within
   1 ms (+43 dB of HF share), where from 0.3 it glided over 11 ms.
   - Fix: SUMME and LAUT glide through two poles (no initial velocity). Below 1, SUMME glides sample by sample, with only its own
     network rebuilt (masterNet).
   - Unit test: the HF share after a jump from 0 is within 3 dB of the same jump from 0.3. It reads 0.3 dB.
2. **Low host rates.** At 16 kHz, 8-sample rebuilds stepped every 0.5 ms, a 2 kHz zipper whose harmonics land in the 4-8 kHz band
   (+12 / +17 dB after Presence and Master jumps). Under 32 kHz the circuit now rebuilds every sample while a knob glides. From
   32 kHz up it rebuilds every 8 samples, as before; a step scaled with the rate (32 at 192 kHz) left a 6 kHz zipper.
3. **The limiter's threshold.** A fast Drive 10 -> 8.26 (the circuit's d 10 -> 6) swung the threshold within milliseconds, and the
   VCR's gain with it: +9 dB of HF share 6 ms later. The threshold now reaches the control amp through 10k / 1u (10 ms), as Clip's
   bias reaches its references. These are two parts (RTHA / CTHA in rhythm.py and BOM.md), and they change nothing at a fixed setting.
4. **The Drive switch's fade** (the controller's pan of the blend's digital pot when the switch moves: controller behaviour, not a part).
   The fade is now a smoothstep. The linear fade's kink where it ended (43 ms after Drive 0 -> 8)
   read +6.3 dB.
5. **Clip's gain gangs.** The PGA2311 gangs ramp over 20 ms: the controller steps the PGA2311's gain in 0.5 dB steps at its zero
   crossings over that time, which is controller behaviour, not a part. The bias's 10k / 1u stays 10 ms. At 10 ms, a
   TIEF switch, a Master drop 10 ms later and Clip 7.4 together read +6.1 dB (a 96 kHz CI-tier walk).

With the suite settled on 2026-12-02 (the merged-move ruling: where an odd block size merges moves, those windows are judged by HF
share on the odd-block render), walks, clicks, switches and the low host rates pass at the full tier: 0 of 100 failed, 48 walks,
1158 merged-move windows judged by HF share. The CI tier: 0 of 133 failed.

### SAG: judged on its own measures

The table's static measures (shape, PDL, THD, decay) barely see Sag; its quarters are judged on sustain, comp6, attack squash and
soft THD (round11/sagq.py). Every quarter moves one of them by at least 1 dB in every context:
- CLEAN: comp6 1.30 / 1.18 / 1.33 / 1.56;
- CRUNCH: comp6 1.42 / 1.26 / 1.38 / 1.57, attack 1.15 / 1.02 / 1.08 / 1.13;
- LEAD: sustain 1.53 / 1.46 / 1.65 / 1.80 dB over 2 s, attack 1.18 / 1.05 / 1.14 / 1.23;
- HOT: attack 1.24 / 1.09 / 1.17 / 1.26, comp6 1.18 / 1.00 / 1.05 / 1.15, soft THD +1.9 / +3.2 / +4.5 / +4.8.

The first half carries 46-50% (HOT's sustain 60%). Unchanged.

### TIEFEN: a ganged bass shelf

Small-signal at the clean defaults (-40 dBFS, REC, 100 Hz re 1 kHz), Bass spanned 6.9 dB (63 Hz 9.4). Its top quarter moved
0.8 dB, and at gain the quarters fell to 0.4-0.8 dB of level-matched shape.

A nodal model of the stack (uh20-helpers/round11/stackvar.py) shows that the 100 Hz range is set by the Middle pot's resistance
under the bass pot: 7.0 dB at the reference Middle. Bass cap 0.22-2.2 uF, slope resistor 2.2k-10k and bass pot 15k-100k all stay at
6.4-7.0 dB. Only Middle 5 reaches 12.7 dB, which would move the reference tone. So it needed a stage.

**The circuit.** An OPA2134 half on +/-15 V:
- gain G0 = 1 + Rf / Rg = 2.5 (Rf 15k, Rg 10k);
- a dual 100k digital pot ganged to TIEFEN:
  - the boost element Rb (0-21.5k), across 15 nF, in series with Rf;
  - the cut element Rc (0-50k), across 22 nF, in series with Rg.

Both elements are 0 at the reference Bass 5.12, where the stage is exactly flat. Above it Rb = 21.5k u (u = 0..1 over 5.12..10).
Below it Rc = 50k v^2 (v = 0..1 over 5.12..0). Each element is one first-order shelf, and they are exact inverses at equal settings.
(2026-12-13) The boost law is now Rb = 21.5k u^1.5 (the linear one, with the cut's linear term bsCA() matched to it, made a loudness
cliff at clean, Master 3, Bass 4.5-5.5: amp-sanity cliffs), the cut Rc = 50k v^2; the reference is Bass 5.1. The elements are two
specific-taper pot modules on TIEFEN's shaft, each with a conductive land over its idle half ("The tone pots as built").

Two placements were built and measured (ruled):
- **(a) pre-gain:** the stage in the Volume wiper's follower, at gain G0 with a 1 / G0 divider after it (no divider may load the
  wiper).
- **(c) post-gain:** between Q3's follower and Master, behind a 1 / G0 divider (15k over 10k, from the follower through 10 uF), so
  the op-amp's output is the shelved signal itself.

Small-signal, the two are identical:
- 100 Hz re 1 kHz across Bass 0 / 2.5 / 5 / 7.5 / 10: -12.2 / -8.2 / -2.2 / +2.5 / +5.5 dB;
- range 17.7 dB (target 12);
- top quarter 3.0 dB (target 1.5);
- the shelf's share at 100 Hz: -5.4 / +5.4 dB.

Quarters, level-matched shape over 63-315 Hz, Bass 0-2.5 / 2.5-5 / 5-7.5 / 7.5-10:

| context | (a) | (c) |
|---|---|---|
| CLEAN | 1.9 / 4.1 / 3.8 / 3.0 | 2.4 / 4.1 / 3.7 / 3.5 |
| CRUNCH | 1.6 / 3.6 / 3.0 / **1.01** | 1.8 / 3.7 / 3.2 / 1.5 |
| LEAD | 2.5 / 3.4 / 3.0 / 3.8 | 2.5 / 3.6 / 3.1 / 4.0 |
| HOT | 2.1 / 3.4 / 2.2 / 3.0 | 2.0 / 3.4 / 2.3 / 3.1 |

The mud check at Bass 10 against the reference: PDL on the puzzle DI, and two-tone IMD (82 + 123 Hz, 0.15 each: the products that
are not harmonics, re the total):

| | (a) | (c) | no shelf |
|---|---|---|---|
| LEAD: PDL / IMD | +0.44 / +7.5 dB | +0.47 / +7.3 dB | -0.17 / +3.6 dB |
| HOT: PDL / IMD | +0.36 / +6.3 dB | +0.39 / +6.2 dB | -0.23 / +4.3 dB |

**(c) is built.** Both reach the small-signal targets. (a) meets CRUNCH's top quarter by 0.008 dB (1.008). A steeper boost law
(Rb = 30k u^1.4) left it at 1.0, because ahead of Q2 and Q3 the gain stages compress the top of the boost. (c) holds 1.5 there.
Their PDL differs by 0.03 dB, inside the measure's repeatability, and (c)'s IMD is 0.1-0.2 dB lower. The soft-note THD at Bass
10 tells them apart more clearly: in LEAD it is -33.2 dB with (a) and -39.6 with (c). Boosting the lows ahead of the gain stages
drives them harder, the flub the mud check looks for.

**Monotonic in band (the review of the table).** The first values, 33 nF across a 0-30k boost element (and 47 nF / 0-100k
for the cut), measured above. Their top quarter lifted 63-80 Hz by about 3 dB but lowered 200-400 Hz by 0.5-0.8 dB (level-matched,
the DI, cab on). At CRUNCH it lowered 80-100 Hz by 0.8 / 1.5 dB too: turning Bass up sounded like less bass there.

The shelf's corner moves down as the element grows. A rheostat across C rises at f only while (2 pi f Rb Cb)^2 < 1 + Rb / (Rf + Rg):
at 30k and 33 nF, below 238 Hz. A model of the shelf alone (round11/shelfmono.py) gives:
- **Boost:** 15 nF with a 0-21.5k element keeps every third octave 63-500 Hz monotonic over the travel.
- **Cut:** 22 nF with 0-50k does the same.
- **At 100 Hz:** -5.9 / +5.3 dB.

On the engine, every quarter now raises 63-315 Hz in CLEAN, CRUNCH, LEAD and HOT. The top quarter's level-matched change there is
+0.0 to +2.5 (CLEAN), +0.1 to +1.8 (CRUNCH), +0.2 to +2.9 (LEAD) and +0.3 to +2.1 dB (HOT).

Final small-signal (clean, -40 dBFS, REC), 100 Hz re 1 kHz across Bass 0 / 2.5 / 5.12 / 7.5 / 10: -10.9 / -5.9 / -2.1 / +0.6 / +3.7 dB.
That is a range of 14.7 dB (target 12) with a top quarter of 3.2 dB (target 1.5), and every band from 63 to 250 Hz rises with every step.

The swell sweep at Bass 7.5 and 10 over the hot corner (108 points) gives pump at most +0.19 dB (limit 1.0) and a pluck late rise
of at most +0.92 dB.

rhythm.py has the stage (bass_shelf(), about the follower's rest as the Presence shelf is), and spice_null compares it at Bass 0
and 10 (circuit to circuit at 384 kHz: 0 of 11 failed, worst DI band -64.7 dB, worst multitone -43.2 dB). The bill of materials,
hardware/BOM.md, is generated from rhythm.py's netlist by hardware/spice/bom.py. Parts: one OPA2134 (its other half is free), a dual 100k digital pot, 15k, 10k (feedback), 15k, 10k (divider), 15 nF,
22 nF, 10 uF.

## v0.5 final: Clip in two audible steps (the LEDs' bias), Middle's taper, the reference build (2026-11-30)

**Clip by halves** (a character knob is judged by halves, 0-5 and 5-10; each must be audible, by the difference R
under 0.985 and a texture descriptor past its JND, at every distorted context; the suite's `half_rule` "R+desc").
- **Why a second mechanism.** With the amount held (round 10c), turning the LEDs up only does one thing once they conduct at all.
  At Volume 8 / Master 3, R(Clip 0 -> 10) was 0.938-0.947 for every variant tried: the stock LED, a 1N4148 or a Schottky on the
  single side, Rs 1k-4.7k, KAPPA down to 1.3 (the LEDs taking over completely), the Clip law's CPOW 0.35-1, hold exponent 0.5-2 and
  switch-in ease 0.5-6. R falls with the square of the difference, so a straight morph splits 0.947 into two halves of about 0.987,
  neither audible. Across 15 variants the second half's R tracked only Clip 5's pdl excursion (+2.0 dB needed for 0.985, which is
  the pdl window there).
- **The bias.** A second texture dimension at the same amount: a DC bias on the LEDs.
  - An MCP4822 DAC channel feeds an OPA2134 inverting level shifter, giving vbias = 2.048 V - V(dac).
  - vbias is the reference of the drive op-amp (after the PGA2311's first channel) and of the return buffer, so the string sees
    G x signal + VB and the return takes VB back off. No DC leaves the stage.
  - A negative VB brings the single LED in sooner and the pair later: the 2:1 asymmetry turns lopsided, with more even harmonics.
    A positive bias, toward symmetric, made Clip 10 sound like Clip 0.
  - The controller sets VB = -0.8 V x share x (1 - 0.08 (SUMME - 7.84)) x fade, with share = (Clip - 2.5) / 7.5. That gives
    -1.11 V at SUMME 3 (the LEDs alone make the texture there) and at most -0.69 V at 9.5: there the lopsided edge changed loudness
    differently from one DI to another, and the onset fade below removes it altogether at Volume 6.
  - fade = 1 - smoothstep((onset - 0.95) / 0.15) removes it where the stages after the LEDs barely squash (clean, and high SUMME,
    where the power section squashes instead). At clean the bias only clipped the hardest picks, and the makeup for the loudness they
    lost lifted soft notes: Clip 10 was 0.2 dB off gain-neutral, failing the unit test's -40 dB. Where the fade is partial, the hold the
    bias needs is threshold-like in the volts actually applied, and no smooth law fitted it. With the bias gone there, those two
    contexts still pass both halves on the LEDs alone (their texture thresholds are weighted down: 0.9967, 0.9996).
- **Its hold and makeup.** The bias's own hold is XB x fade x share^2, on both PGA2311 channels as round 10c's hold, with
  XB = -5.64 - 4.614 ln(onset) + 1.116 (SUMME - 7.84) + 4.552 ANTRIEB / 10 dB.
  - XB is solved per context for pdl(10) - pdl(0) = -0.17 on the puzzle phrase. At mid gain and Volume 8 / Master 3 it is nudged
    toward the centre of the suite's real-DI window (the mean over the four DIs), within the puzzle phrase's ±0.3 dB.
  - Fitted residual <= 0.08 dB. The square keeps Clip 5's amount: with share^1, Clip 5 read 1.6-2.1 dB less pdl than Clip 0.
  - The base hold gains TR_H = 0.452 dB per SUMME unit above 7.84: at Master 9.5, round 10c's law held 0.75 dB too much (puzzle
    delta -0.71), and the four-DI mean sat 0.04 dB inside its window.
  - The makeup, in the jacks' gang after the power section, is -1.0 x the bias's hold plus (0.122 + 0.093 ln(onset) - 0.122
    (SUMME - 7.84) + 1.031 ANTRIEB / 10) x fade x share^2, plus PX_H = -0.625 dB per SUMME unit above 7.84 on the base makeup.
    Minimax-fitted on the four DIs: the mean within 0.23 LU at every step, each DI within 0.77 LU (0.77 of the limits).
- **Result** (suite quick tier, clip_character / quarters / cliffs / switch_in / switches: 0 FAIL of 206). R 0->5 / 5->10 on the
  synthetic DI, with every half moving at least one descriptor past its JND:
  - low gain 0.969 / 0.963; mid gain 0.964 / 0.952; crunch 0.969 / 0.957; Drive 8 0.973 / 0.968; Volume 8 / Master 3 0.977 / 0.971
  - without the bias: high Master 0.980 / 0.987 (under 0.9967 at weight 0.22); clean 0.985 / 0.994 (under 0.9996, weight 0.03)
  - The pdl window on the four DIs (mean, every step): low gain -0.6, mid +0.5 (window 1.0), crunch -0.3, Drive 8 -0.5 (1.0),
    Volume 8 / Master 3 -1.5 (2.0), high Master -0.6 (1.4), clean -1.0 (3.0).
  - On the puzzle phrase, Clip 10 against Clip 0: -0.21, -0.36, -0.12, -0.17, +0.04, -0.17 (the anchor -0.17); clean +0.36
    (round 10c's base law, weight 0.03).
- **Touch at Clip 10 at high gain** (Hanwell's release blocker, checked here too). Clip 10 made soft picks as dirty as hard ones:
  clean-up -0.6 dB at Drive 10 / Master 9.5; +1.0 / -3.5 at Volume 10 / Master 10 (Clip 7.5 / 10; floor 3). Two causes:
  - The bias ran at full strength where the holds had run out (their laws clamp at 0). The bias now also fades with how hard the
    LEDs are driven at Clip 10 (G times the base hold) over +2..+7 dB. The calibrated contexts sit at +0.4 dB or less.
  - The knee did not rise with gain. It now rises in proportion below an onset of 0.55 (ONSET_HOT 0.2 -> 0.55, HOT_POW 0.3 -> 1.0).
    The calibrated onsets are 0.59 or more.
  - After: Clip 7.5 / 10 clean-up of 17-27 dB at Drive 8, Drive 10, Drive 10 / Master 9.5, high Master and Drive 8 / Master 9.5,
    and 7.1 / 5.4 at Volume 10 / Master 10. The spec holds 12 touch_contexts there.
- **The hottest settings in clip_character** (Drive 10, Drive 10 / Master 9.5, Volume 10 / Master 10).
  - There G at Clip 10 is over 5 dB; the calibration's contexts are at 3.95 dB or less.
  - Clip read 0.3-0.4 LU louder from 2.5 up (the LEDs clip ahead of the downstream squash), and up to +1.03 dB of pdl on the four DIs.
  - Fix: TR_G -0.15 dB of hold and PX_G -0.14 dB of makeup (in step with the drive law, (Clip / 10)^0.35) per dB of G over 5 dB.
  - After: loudness mean within ±0.28 LU, each DI within 0.5. Halves: R 0.962 / 0.971, 0.944 / 0.982, 0.936 / 0.975.
  - Volume 10 / Master 10's first half moves no single descriptor past its JND although its R is the clearest of the ten. The rule
    there is the suite's default R (descriptors over 0-10); the other nine pass R+desc too.
- **Knob moves** (the deep tier's clicks check). A Drive 10 -> 2.3 move at Volume 4 / Master 0 / Clip 10 stepped 21x the playing's
  largest step. The Drive move's own transient predates this round; there the Clip laws, extrapolated to Master 0, held 16 dB, and the
  playing was smooth enough to unmask it.
  - The glide rebuilds the circuit every 8 samples (was 32).
  - The Clip controller's three gangs and the bias's DAC glide over 10 ms (the DAC through 10k / 1u, in rhythm.py too).
  - SUMME is held to the calibrated range in the Clip laws (3..9.5 for the bias's, 3 and above for the base hold and makeup).
  - Result: 1.4x.
- **The deep tier's last findings** (none in the quick or full tier):
  - **Knob walks** (100 random automation walks, 44.1-192 kHz, odd block sizes): 3 clicked, all fixed.
    - A Drive reversal mid-fade mapped the fade's count as if the fade were linear, so a finished fade-out jumped straight back to
      fully on (25x the typical step). It now starts from the mix it has reached.
    - The Drive switch's fade now runs over half its 85 ms (was an eighth): a Drive 0 -> 7.8 move clicked 3.9x.
    - Clip's gangs glide as G and the product G x return (the return derived from them), so the small-signal gain holds mid-glide;
      separately, the product had left 1 crossing Clip's 0.05 switch.
  - **Convergence against the 32x at 44.1 kHz** (-0.52 dB at 20.16 kHz at Clip 10; limit 0.5). The LEDs' first-order ADAA averaged
    the linear part over two samples too (-0.14 dB at 20 kHz). Only the nonlinear part is anti-aliased now:
    ADAA(h) + (u - u1) / 2 = u + ADAA(h - u). The residual runs half an inner sample behind the linear part (about 1.3 µs at 8x),
    which is negligible. (Superseded below, "The Clip LEDs solved exactly": it was not negligible.)
- **Netlist.** rhythm.py has the DAC, the level shifter (10k / 10k, + input at 1.024 V) and both references. compare.py at
  Volume 8 / Master 3 / Clip 10 (VB -1.11 V): the speaker within -51.6 dB of ngspice, the first stage -73.7 dB.

**Middle's taper (4.5^x - 1) / 3.5.** Round 10b's (4^x - 1) / 3 left Middle 7.5-10 dead at clean Master 3 (shape 0.99 dB) and lead
Master 9.5 (THD 1.97 dB). Bases 4.75, 5 and 6 fix those but cross the lead's cliff (THD 8 -> 9: 2.0 / 2.0 / 2.2 dB, limit 2.0). At
4.5: clean M3 top quarter 1.034 dB of shape, lead M9.5 2.068 dB of THD, and the lead's THD 8 -> 9 1.967 dB. That step is 1.89-1.98
at any base 4-4.6, set by the stages after the stack. The reference clean's Middle is 8.23 (the same resistance; the plug-in's 8.2).

**Bass's taper** (the masking-aware shape measure, 2026-11-30). On 0.6 (28^x - 1) / 27, Bass's top quarter moved the audible shape
0.7 dB at clean Master 3 and its bottom quarter 0.97 at clean Master 9.5 (floor 1). The stock stack itself reads 0.20-0.33 in its top
quarter there (its bass is complete by 60% of the 25k). The law is now b = 0.1752 x + 0.4248 (2000^x - 1) / 1999: the same 15k pot
(about 17% at half; a specific-taper module since 2026-12-13, "The tone pots as built"), still 0.6 of the stack at 10, from a fine scan of shape against the pot's fraction.
Every quarter at every context now moves 0.9-2.0 dB (lead Master 9.5's 0.9 against its 0.5 floor). The reference clean tone keeps
its circuit position at Bass 5.124 (v0.4.1's Bass 5; the plug-in shows 5.1).

**The reference builds.**
- The 8x general-solver build (UH20_REFERENCE, test-only) kept the LEDs' per-sample solve after the engine moved to ADAA
  (6bac2b7), so it missed every Clip golden by 31.5 dB (CI's mystery). It now runs the same ADAA: a discretisation, not a solver.
- The 32x ground truth (UH20_OS=32: the suite's cli_32x and the reference set) runs the exact per-sample diode solve
  (UH20_LED_EXACT), as decided. It had silently run the ADAA too.

## v0.5, round 10c: Clip calibrated on the anchor (2026-11-30)

the anchor (from the Hanwell, blind and loudness-matched): Clip 10 sounds like the same amount of distortion as Clip 0 when the
calibrated metric (clip_character's pdl, Rnonlin of the output against its linear-level copy) reads 0.17 dB less for it on the puzzle
phrase. On the round 10 circuit (its onset table regenerated) Clip 10 read 0.75 to 5.8 dB MORE than Clip 0: the LEDs' knee, KAPPA
times the onset, sat well into the playing.

- **The hold.** Lowering only the return (the stages after the LEDs driven less) could not get there: with the return 18 dB down,
  the LEDs' own clipping still read 1-5.6 dB over Clip 0. Lowering only the LEDs' drive ends at Clip 0 itself. So the hold lowers
  both PGA2311 channels together, the LEDs' drive and the return, by X dB at Clip 10: the LEDs' knee keeps its place against the
  stages' onset (the mix of how the distortion is made), and the whole squash is held back. Solved at each clip_character context,
  X is -2.9 to -6.8 dB; the MCU's law is X = -5.23 - 5.04 ln(onset) + 0.393 (SUMME - 7.84) dB, never above 0 (where saturation
  flattens the metric it continues that trend), times Clip / 10.
- **The loudness.** The held squash is quieter, so the Clip controller's third gang is a digital pot in the lower legs of the REC
  and AMP jacks' dividers: after every distorting stage, the power section included, so it adds no distortion of its own (ahead of
  the power section, each dB of makeup drove the pair that much harder at Master 7.8 and the hold had to grow with it, without a
  fixed point). The speaker itself plays the held level. The makeup is P = 4.057 + 6.712 ln(onset) - 0.687 (SUMME - 7.84) - 0.752
  ANTRIEB / 10 dB at Clip 10 (0.8-5.4 dB at the contexts), times (Clip / 10)^(1.312 - 0.323 ln(onset)).
- **Result** (the four DIs, 20 s each; the puzzle phrase for pdl): the mean loudness within 0.25 LU of Clip 0 at Clip 2.5, 5,
  7.5 and 10 in all seven contexts, each DI within 0.62 LU; pdl(Clip 10) - pdl(Clip 0) -0.71 to +0.36 dB (the target -0.17).

## v0.5, round 10b: the knobs' laws, for even travel (2026-11-30)

The suite's cliffs and knee rules, on round 10:
- **The blend in even dB steps.** The pan from Q1's follower to the Drive path is (2.5^u - 1) / 1.5 over the first half of the knob
  (u = Drive / 5), not linear: the Drive branch is about 2.5 times the clean branch in band, so a linear pan put most of the
  change in the first unit (the level-matched spectrum moved 1.9 dB from Drive 0 to 1, against a median of 0.5 per unit).
- **The crunch's bass trim fades in dB.** Its digital pot (15n || (205n + pot) at Q2's coupling, set from LAUT) fades out as ANTRIEB
  comes in, now over 0..8.5 and evenly in dB at 100 Hz: the MCU solves the pot for that loss. Faded in ohms over 0..4, it came all at
  once near the end (the shelf acts over 3k-300k): +2.8 dB at 196 Hz from Drive 3 to 4 at the crunch.
- **The Drive output pad is a gang of the Drive pot.** -0.5 x the pot's own gain into the stage above Drive 6 (+1.25 dB in the
  summer, as before), in place of -3.4 dB on a quadratic: the quadratic's slope near 10 cancelled most of the pot's small-signal gain,
  so at Master 3 THD rose 7.2 dB per dB of it from 8 to 9 (the knee rule: 6). Now at most 5.5 dB per dB.
- **The hold eased at the top.** The ganged pad lets Drive 10 into the power section 0.7 dB hotter; the threshold amp's digital pot
  eases the hold 1.5 dB over Drive 7.5..10 (a smoothstep), so Drive 10's chord stays as clear at Master 9.5.
- **Middle's taper.** (4^x - 1) / 3 of the stock 2.5k mid pot (round 5: (9^x - 1) / 8), so each unit moves the mids about the same
  number of dB (0.7-0.9); the old taper put most of the change in the top third, and at the lead THD jumped 2.4 dB from 8 to 9. The
  reference clean's Middle (v0.4.1's 7) is now 8.16 (8.59 before): the same resistance.
- rhythm.py mirrors every law (compare.py: the Drive node within -54.7 dB of ngspice at Drive 8 / 0.1 V; Volume 7.5 / Master 7.5
  with Drive 3, -54.8; Drive 10 at 0.3 V, the speaker -40.5 dB).

## v0.5, round 10: the blend in step, the Drive stage biased up, the limiter's rest clamp (2026-11-29)

Three faults, each traced to a part.

### Drive thinned the tone as it came in
Through the blend (the Drive pot's second gang panning from Q1's follower to the Drive stage), the Drive branch carried two
high-passes the clean branch did not: 3.3 nF into the limiter's 400k divider (124 Hz) and 3.3 nF into the Drive pot (139 Hz). At
110 Hz they turned the Drive branch about 100 degrees ahead of the clean one, so the pan summed two out-of-step copies: the low
strings' fundamental dipped 1.5 dB at Drive 0.5-1, and the second harmonic passed through a null (Q1's and Q2's second harmonics
nearly cancel in the clean; the shifted copy moved the balance through zero). At 147 Hz / -24 dBFS the harmonic share fell from
-35.1 at Drive 1 to -38.4 at Drive 3. Both trims are now shelves: a 1 uF DC block, then 3.3 nF with 270k across it into the pot, and
3.3 nF with 330k across it into the limiter's divider (each about -5.5 dB below 100 Hz, leading at most about 25 degrees). The blend
spans the first half of the knob (60% in round 9). Through Drive 0-6, at 110 and 147 Hz and at -30 and -24 dBFS, the fundamental and
the harmonic share now rise at every half step, and at 82 and 110 Hz they keep rising to Drive 10 at the output.

(Tried and rejected: a phase-matching all-pass on the clean route, which re-voiced the clean and the crunch, the crunch's low E
breaking up 7.5 dB more; a shared Drive-keyed trim ahead of both branches, whose phase moved Q1's second harmonic against Q2's and
made nulls of its own; the trim keyed in after the blend, which left the lead's lows untrimmed at Drive 5.5 and dropped the
fundamental 6 dB as it landed; deeper shelves, whose phase brought the dips back.)

### The duck after a hard pick
The degenerated Drive stage idled at 65 uA, its drain at 13.6 V of 18: a hard pick drove it into cutoff on one side only, its drain's
mean fell about 3.3 V, and that rectified step, through the stack's coupling, settled the lead's gain about 0.8 dB in the 40 ms after
the pick. On the Red Rocks riff's 18.85 s pick (a 350 + 700 Hz note) that read as a 3.2 dB dip at Drive 10 / Master 3 and 2.6 dB at
Drive 5. Gate stoppers (Drive, Q2, Q3), coupling and source capacitors, a faster detector and a drain resistor change did not move it.
The Drive pot's bottom resistor now returns to +0.7 V (the 18 V supply through 2.2M / 91k, 10 uF to ground) instead of ground: the
stage idles at 0.16 mA with its drain at 7.5 V, the rectified step is gone (a steady 350 + 700 Hz burst holds its gain to 0.1 dB
with the limiter off), and the pick reads 1.8 dB at Drive 10 / Master 3 (limit 2; the suite's multi-tone static measure, full grid).

### The limiter's control amp at rest
At K 0.7 the control amp sat in its linear range at rest (Vc about -3.2 V, inside the -6 V clamp), so the averager's ripple at twice
the note reached node v through the gate's 2 x 1M as a second harmonic of its own: Drive 3 had fewer harmonics than Drive 1. The lower
clamp diode now goes to -2.5 V: at rest the control amp sits on it, the gate at -1.25 V (0.65 V past pinch-off), and nothing reaches v;
limiting, which starts near Vc -1.2 V, is unchanged.

### The lead's level and saturation
The shelves pass less of 200-400 Hz into the stage than the high-passes did, so the makeup is x81.6 (1 + 80.6k / (1k + 47 uF); x69
before) and the threshold 1.35 V (0.85 before).

### Verified
rhythm.py carries the shelves, the bias source and the new values; compare.py at Drive 8 (0.1 V): the Drive stage's drain within
-54.5 dB of ngspice, the speaker -49.8 dB; Drive 10 at 0.3 V, the speaker -39.7 dB; the first node's mean 7.5 V in both.

## v0.5, round 9: the pristine lead, a JFET limiter ahead of the Drive stage (2026-11-29)

the brief for the lead: the Studio Pre's glassy crunch at higher gain, keeping the clean's pristine, singing quality. The suite's
`pristine` check measures it against TONEX captures (fresh_crunch, an SLO crunch: the clarity bound; slo_punch54, the SLO overdrive:
the "too far" bound) on one stimulus (tools/pristine.py): fizz (H8-H15 against H2-H5), odd intermodulation and its spread on a G
major triad, the low E against the high E, a decaying pluck's sustain and tail, and the compression at -6 dBFS.

### Why a limiter and not more gain
No static saturating curve passes. Swept through pristine.py, every shape tried (tanh, algebraic, atan, asinh, square law, asymmetric
tanh, and tanh between a pre-emphasis and its de-emphasis of up to 14 dB) gives the same conflict:
- the triad's spread at -18 dBFS per tone (<= -17) needs the knee at or above about -17 dBFS;
- Drive 10's compression at -6 dBFS (at least fresh_crunch's -15.1 dB) and a sustain of at least x1.4 need it at or below about -23.

The J201 Drive stage itself behaves the same way: degenerated and biased in every way tried, Drive 10 failed spread, the lows and,
at Master 9.5, fizz. What the measures want is level-dependent gain ahead of the saturating stage: the stage is driven past its knee
only by so much, however hard you play, and the Drive knob raises the gain into it. That is a limiter (a
discrete JFET-VCR limiter, as the 1176 builds one, so every part is in ngspice's own J201 card).

### The circuit
- **Audio path.** Q1's follower -> 3.3 nF -> 390k -> node v (10k to the 18 V supply's mid-rail reference, and a J201's channel: drain
  at v, source on the reference) -> an op-amp at x69 (1 + 68k / (1k + 47 uF): unity at DC, so the control voltage's DC that the
  half-drain feedback puts into v, Vc / 2M, never reaches the detector) -> the Drive pot. The J201's gate takes 1M from the control
  voltage and 1M from its own drain: the half-drain feedback that cancels the channel's even-order term, so the VCR stays a resistor.
  The signal across it is the limited signal at 1/40 (tens of mV), where that holds.
- **Detector.** A precision full-wave rectifier on the makeup amp's output, averaged by 50k into 1 uF (50 ms), buffered, into the
  control amp, Vc = 0.7 (env - Vth) - 1.6 V (a low loop gain: at K 4 the loop rang on hard picks at Drive 10 and the onset_duck check read the ripple as ducks), held between -6 and 0 V by diodes, so the gate never conducts. (The first version was a
  peak detector, 3.3k into 1 uF with 100k across it and a 10 ms RC after it: on a hard pick its capacitor charged to the transient
  before the gain reduction arrived, Vc pinned at full reduction until the 100 ms release let it go, and the note's first 70 ms sat
  about 10 dB under its own sustain, a dip that swells back. Averaging, a pick cannot charge it past the note.)
- **Threshold.** The threshold amp's input resistor is the Drive pot's third gang (its lower section with 330k in series, a rheostat):
  Vth = 0.85 V (165k + 100k + 330k) / (100k dv + 330k). Referred to the Drive stage's gate the hold level (as a sine's peak) rises with
  Drive (about 0.70 V at 5.5, 0.84 V at 8, 1.08 V at 10): Drive 8 holds a long, sustaining note, Drive 10 a hotter one whose tail still cleans up.
- **The Drive stage** is degenerated (Rs 6.2k, no source bypass) and its pot is gentler (165k above the 100k log pot, 82k below: Drive 8
  to 10 is 3.5 dB): the limiter, not raw gain, carries the top of the knob. Its 3.3 nF coupling capacitor is a bass trim after the
  limiter, so the low strings drive the stage less. The blend from Q1's follower to the Drive path now spans the first 60% of the knob
  (30% before): the trimmed, limited path fades in without the low strings dropping 6 dB between steps, and the distortion of a soft
  note rises steadily from Drive 0. With Drive in, Volume above 5 takes the Q2 -> Q3 pad 1.8 dB per unit below its rest (2.4 before).
- **The inverter** that keeps the Drive path's polarity moved from ahead of the Drive stage to after it. Ahead of it, the Drive
  stage's second harmonic arrived at Q2 in antiphase to Q2's own and cancelled it: Drive 3-5 read cleaner than Drive 0.
- **The lead's level.** The blend summer gives the Drive branch +2 dB (an op-amp summer), and an MCU digital pot on the Drive stage's
  output eases in -5 dB by ANTRIEB 10 (a smoothstep spanning 4 to 12, so it never cancels the Drive pot's own small-signal gain). The LM3886 never comes within 4.5 V of its clip at any setting; at Master 9.5 the
  long-tailed pair's own swing limit saturates (for the clean as well), and this keeps the lead's pair drive in check there while the
  sweep's loudness stays within 1.5 dB across Drive.

### Clip switches in seamlessly
The Clip stage's 2.2 uF input coupling now charges whether Clip is on or not, and the return buffer's reference is the follower
through 100k / 2.2 uF, the coupling's exact complement: below the LEDs' knee the stage returns exactly what it took, so switching
Clip in or out no longer steps (an HF burst 40-44 dB under the note, at HEAD too).

### The crunch's bass trim
At the crunch (Volume 7.5, Master 7.5) the low E broke up as early as the high E (lows -1.0 dB against Full 20s's -10.3), and that
distortion was in Q2 and Q3, not the power section: it read the same at Master 5.5. Q2's coupling capacitor is now 15 nF in
parallel with 205 nF through a 100k digital pot that the MCU sets from LAUT's gang: 0 at Volume 5 and below (the clean keeps its
220 nF), rising as the cube of the travel to the top by Volume 8 (the shelf is set mostly by 3k-300k, so it grows evenly). That is a
shelf of about 4 dB on the low E against the high E ahead of both stages. (v0.5 final: the 1M it needs is built from 100k pots, below.)

### Verified against ngspice
rhythm.py carries every part (LIM, BT, PAD_LEAD; the J201 VCR is the J201MX card; the rectifier, ideal diode and control amp are
ideal op-amp B-sources, as elsewhere in the netlist). compare.py at Drive 8 and 10, 0.3 V: the Drive stage's drain within -65 dB of
ngspice, the speaker within -40 dB.

### The checks (suite pristine, quick)
0 FAIL of 16: the crunch against Full 20s; the lead on the Drive grid 5.5-10 at Master 7.5 and 9.5 (above Master 7.5 the clarity
limits move toward Full 20s itself at Master 10: Master is power-section drive); the tail against the
point's own sustain; Drive 8 between fresh_crunch and slo_punch54 in THD and sustain; Drive 10 / Master 9.5 within slo_punch54's
ceiling.

## v0.5, round 8: gain staging, the Studio Pre crunch, and the alias fix (2026-11-29)

- **Round 8 (the gain-staging ruling).** The Q2 -> Q3 pad's bottom leg became 1k plus a 100k digital pot that the MCU sets from the
  Volume and Drive pots' second gangs (6.8k at rest, so the clean defaults stay as they were). The Drive stage's divider and bypass
  were retuned for a singing lead at ANTRIEB 8 (later superseded by round 9).
- **Round 8b/8c.** A smooth pad law (C1 ease past 5); with the Drive stage in, Volume above 5 takes the pad below its rest (the
  stacked-gain pad: Drive 10 + Volume 10 between-note hiss -5.5 -> -23.7 dB re the playing). Round 9 sets that term at 1.8 dB per unit.
- **Round 8d (the redirect: the Studio Pre itself).** The crunch is the circuit at Volume 7.5 / Master 7.5 with the pad at rest:
  within 2 dB of TONEX 'UH Full 20s' THD at -36..-6 dBFS and 0.7 dB of its compression. Round 8's Volume pad term (for a withdrawn
  JTM45 crunch target) is gone.
- **alias_music.** the DIs against the 32x build found the Clip stage's high-gain makeup ((G / G0)^(0.09 ln(0.5 / onset)), up to
  +11 dB at all gain 10) driving the stages after the LEDs into aliasing below 200 Hz. The makeup's high-gain term is off (MKH 0), and
  the Clip stage's rails and LEDs run with first-order ADAA in the 8x path (the 32x build keeps the exact diode solve).

## v0.5, round 7: the J201 junction capacitances, the LM3886 macro, and a DC-coupled power stage (2026-11-29)

### The junction capacitances, in the engine as in the netlist
Round 6 left the J201's gate junctions out of the engine as a "verified simplification". That was wrong: behind a high-impedance gate
they shape the response in band. In ngspice (J201MX with and without them, Drive 5, the Drive stage's 47k stopper) they move the
speaker by -3.5 degrees and -0.27 dB at 2 kHz and by -7 to -8.4 degrees and -0.7 dB at 12.7-16 kHz, which was all of the engine's
remaining in-band disagreement with its netlist. Every J201 in the engine (Q1, the Drive stage, Q2, Q3, both sides of the pair) now
carries the J201MX card's two depletion charges (SPICE's diode law: Cjo 3.002 pF gate-source and 4.06 pF gate-drain, M 0.3876, Vj
0.5 V, Fc 0.5; `jk::Junction`, a Hermite table within 1e-9 Cjo V of the exact charge). They are integrated by BDF2 (Gear-2): L-stable
like backward Euler, so a junction behind a stiff source (Q1's Cgs behind 1k: 3 ns against a 2.6 us sample) settles in a sample instead
of ringing at Nyquist as the trapezoidal companion would, and second-order accurate in band, where backward Euler's damping error
would be about 0.2 dB at 16 kHz on the Drive stage's gate. Each solve linearizes the charge about a predicted voltage and
re-linearizes about its solution until it moves less than 1 mV (Newton on the charge, `jk::JCap`), and each junction's current goes
back into its gate's network. With both junctions as companions, a stage's gate, source and drain voltages are linear in its channel
current and its gate junction's current, so `JStage::tickCap` is still one equation in the current (the gate clamp nested while the
gate conducts). `LongTailPair::tickZdfCap` solves the pair with its four junctions, its tail, drain 2, the global loop and the LM3886
together. Q3's memoryless table and its ADAA had to go (a stage with memory); Q3 is solved like the others. (Q1's gate also got the
netlist's 1M leak; v0.5 removed it with the input follower: see "Input".)

Measured against ngspice (small signal at the speaker, `scratchpad` ph_engine.py):

| | 2 kHz | 8 kHz | 12.7 kHz | 16 kHz |
|---|---|---|---|---|
| Drive 5, round 6 (no junctions) | +3.58 deg, +0.31 dB | +5.30 deg, +0.69 dB | +7.07 deg, +0.69 dB | +8.47 deg, +0.66 dB |
| Drive 5, round 7 | +0.04 deg, +0.03 dB | +0.07 deg, +0.01 dB | +0.05 deg, -0.04 dB | -0.01 deg, -0.09 dB |
| Drive 0, round 7 | +0.03 deg, +0.03 dB | +0.06 deg, +0.01 dB | +0.03 deg, -0.01 dB | -0.04 deg, -0.04 dB |

A unit test holds `tickCap` to a general Newton on every node with the exact charge law (8.8e-8 V). Masked aliasing is unchanged or a
little lower (alias_probe: Volume 10 +36.0 vs +39.1, Drive 10 +20.1 vs +22.4; the other corners within 0.4 dB): the junctions don't set it.
The cost: the engine takes about 60% more CPU (puzzle DI, defaults 2583 -> 4146 ns per output sample; Drive 8 / Master 9 3771 -> 5542),
nearly all of it the solves' extra structure (a junction lookup is 2.6 ns).

### The LM3886 as its macro
The netlist's LM3886 is an op-amp macro (8 MHz gain-bandwidth, 19 V/us slew, its output stage saturating smoothly at its rails, held
from wind-up). The engine now has the same: an integrator solved by backward Euler as a fifth unknown in the pair's Newton (its
closed-loop pole, about 1.4 MHz, is stiff at the sample rate, where Euler is L-stable and its in-band error is under 0.01 dB). It took
the last +0.3 degrees of phase lead at 16 kHz out of the comparison above, and costs 4.3% of the CPU at defaults, 1.9% at Drive 8 /
Master 9 (UH20_LM_MACRO=0: the ideal stage). The rail-to-rail followers stay ideal: at 384 kHz an 18 V step in one sample is 7 V/us,
under their 20 V/us, and their 10 MHz is -0.00002 dB at 20 kHz.

### Speaker DC: the LM3886 DC-coupled as a servoed difference stage
Round 6 AC-coupled the pair's drain 2 into the LM3886 (1u / 47k) inside the global feedback loop. A coupling capacitor inside a loop
makes a slow mode (its 47 ms times the loop gain): after hard playing at Volume 8 / Master 10 the speaker carried +0.7 V of DC for about a
second, and in ngspice the pair's operating point drifted the same way. LM3886 designs keep speaker DC to tens of millivolts. A DC block
in the feedback's ground leg alone didn't cure it: with the coupling still in the loop, the slow mode only got slower (the pair's bias
still 30 mV off after 12 s). So the coupling moved out of the loop:
- the LM3886 is a difference amplifier, gain R2 / R1 = 1 + 22k / 5.6k (R2 = 22k + 5.6k, so the same gain as before), on (drain 2 - ref);
- ref is drain 1 through 1M / 1 uF (0.16 Hz; round 7c: 10M / 1 uF, 10 s, below; power05: a fast start at power-up, "Power-up, mains loss and speaker DC"); drain 2 and ref are each buffered by an OPA2197 follower on the 18 V supply (drain 2
  stays within 2.9-15 V, nowhere near their rails, so the engine treats them as ideal);
- in band that is drain 2 alone, as before (round 6's 1u / 47k stays on drain 2 as its load); at DC it is the pair's differential output;
- the feedback's 4.7k returns through 3.3 uF (round 7c: 1.5 uF, below): unity gain at DC, full feedback from 10.3 Hz up (the LM3886 datasheet's own kind of
  corner). At the speaker it is -0.02 dB at 82 Hz and -0.2 dB at 41 Hz, and it doubles as a subsonic filter (closed loop -6 dB at
  10 Hz, -15 dB at 2 Hz).

Nothing AC-couples the loop, so the speaker's held DC is the pair's mismatch alone (2026-12-15: that left the speaker's DC resting on
matching XA / XB, up to -733 mV at opposite data-sheet edges; the gap and its fix: "The pair's DC servo"). In ngspice the loop gain (voltage injection in the
feedback, Middlebrook) has one crossover, at 501 Hz with 147 degrees of margin, 28 dB at 1 Hz and 42 dB at 0.01 Hz; the closed loop has no
LF peaking, and a step settles with no zero crossing at unity DC gain (the same at Volume 8 / Master 10). Smaller DC blocks gave longer
transients after hard playing: 47 uF (0.72 Hz) left +1.3 V for over a second. Engine against the new netlist: clean -51.4 dB at the
speaker, Drive 5 -49.6, Sag 10 -52.9, Volume 10 / Master 10 at 1 kHz -64.5 (it was -44.3).

### Round 7c: the speaker's cone after hard playing; a closed-loop subsonic, and TIEF shelved off below the guitar
After hard playing at Volume 10 / Master 10 an LF step is left when the playing stops: the preamp's asymmetric clipping (Q3's follower
rests at 11.9 V on the 18 V rail) and the pair's gate-1 conduction both store a mean on the coupling capacitors while playing, released
when the amp is linear again. It is the circuit's own behaviour (the engine matches the netlist; round 6 had it too), but on the
reference 12-inch driver (the suite's speaker_dc: Eminence V128, open back, 0.1 ohm, the speaker's current-sense resistor) it moved the cone
past half its Xmax, further than the playing itself did. Tried and measured (cone after the playing, Volume 10 / Master 10, the bright
corner, all gain 10):
- a Sallen-Key subsonic ahead of the power section (2nd order at 18 Hz, 4th order at 30 Hz) and a 330k stopper on the pair's gate 1:
  the cone passes, but any filter with LF phase shift ahead of the clipping power section changes the clipped bass (the puzzle remains:
  +2.8 dB at 79 Hz, null -14.6 dB against v0.4.1; at a -20 dB input it changed nothing), and the stopper with gate 1's 14 pF cost
  -0.43 dB at 16 kHz. Rejected.
- the feedback's DC block made a closed-loop subsonic: the release step comes when the amp is linear again, which is when the loop's LF
  response rules; while the pair clips the loop is open, so the clipped sound moves far less. 3.3 uF (10.3 Hz): 1.14 / 1.11 / 1.44 mm;
  1.5 uF (22.6 Hz): 0.52 / 0.60 / 0.56 mm (the playing: 0.89 / 1.25 / 0.84 mm); 1 uF (34 Hz): passes, but rings at one random setting and
  costs 41 Hz. **1.5 uF** (ruled): at the speaker -0.06 dB at 41 Hz against 3.3 uF, nothing above 60 Hz.
- TIEF (the depth network) took feedback off at low frequencies, so with it on the release edge reached the cone (two of 60 random
  settings). Its second contact now puts 1.5 uF in series with the DC block when it is in: TIEF's lift stays where it is heard (clean:
  +4.0 to +4.3 dB at 60-120 Hz, +3.2 at 160 Hz) and shelves off below the guitar (+3.8 at 30 Hz, where the subsonic takes over).
  At gain TIEF moves the fundamental only 0.1-0.2 dB at 80-120 Hz (a sine at Volume 8 / Master 9), as before: the feedback it acts on fades when the
  power section clips.

speaker_dc (full tier, 60 random settings and every corner): 0 FAIL. ngspice: one loop-gain crossover at 501 Hz (147 degrees), with TIEF
at 251 Hz (159 degrees); no LF peaking; a monotone step. Engine against the netlist: clean -51.4 dB, Drive 5 -49.6, TIEF -51.0, TIEF with
Drive 8 and Sag 10 -60.1, Volume 10 / Master 10 at 1 kHz -64.5.

Two more round-7 regressions the full suite caught, fixed in the circuit:
- **The servoed stage's reference at 10M / 1 uF (10 s).** At 1 s it partly tracked the drains' common-mode shift while Sag droops and
  recovers, so Sag 10 shortened a held chord's sustain at Master 10 / Volume 7 (tail -0.29 -> -0.36 dB/s); v0.5's Sag lengthens it. At
  10 s: -0.29 -> -0.26 dB/s. The loop is unchanged (147 / 159 degrees, no LF peaking).
- **The Clip stage's input coupling 2.2 uF (0.72 Hz; it was 10 uF, 0.16 Hz; 0.22 uF since 2026-12-24, R156).** With Clip 10 at high gain the 10 uF stored the LEDs'
  asymmetric mean for seconds after hard playing, a third post-playing lobe (speaker_dc random 20: 152 / 19 / 108 mV, the damping rule);
  at 2.2 uF: 107 / 1.0 mV. Clip 0 is unaffected.
- **The Clip law retuned on the new ONSET table** (tools/uh20_onset on this circuit; it moved -0.37 to +0.18 dB): ONSET_CLEAN 1.05,
  CPOW 0.35, and the makeup's exponent MKB 0.09 + 0.09 ln(0.5 / onset) where the onset is under 0.5 V (high gain), so Clip holds
  loudness on a real DI at Drive 8 (-0.6 LU; it was -1.8, and -2.3 at round 6).

The puzzle remains against v0.4.1 now carries a circuit-change budget (tools/puzzle_check.py): null -38.0 dB (limit -36), bands 50 Hz-6.3 kHz
within 0.49 dB (limit 0.6): +0.14 dB at 62 Hz, +0.39 at 79, +0.40 at 100, +0.49 at 125, +0.34 at 160, +0.33 at 200, +0.09 at 250, within
0.1 dB from 315 Hz to 5 kHz, -0.14 at 6.3 kHz; loudness +0.03 dB.

## v0.5, round 6: the smooth-cutoff J201, gate currents, verified simplifications (2026-11-29)

### The J201's channel: Parker-Skellern (ngspice NJF level 2)
The vendor level-1 card stops dead at Vto: the current and its slope reach zero, but the curvature jumps from 2 Beta to 0, a corner a
real JFET doesn't have (it conducts on below threshold at about 60 mV/decade). Both the netlist and the engine now use the smooth J201
from Rootstock (`docs/techniques/smooth-jfet-cutoff.md`): level 1's Beta, Vto and Lambda, Vst = 2 kT/q, and the triode knee fitted to
the Vishay datasheet's measured output curves (`j201::Measured`, Z = 8: at Vds = Vgt the current is 92% of saturated, where level 1's
sharp knee gives 100%). The netlist includes `spice/j201_ps.lib` and uses its `J201MX` subcircuit, which keeps the vendor card's gate
junctions and capacitances. The engine uses Rootstock's `FastParkerSkellern<j201::Measured>` (tables within 4.5e-7 of the exact model;
`JK_EXACT_JFET=1` for the exact model, `JK_KNEE_SMOOTH=1` for level 1's knee, `JK_LEVEL1=1` for the old card). `spice/stage_curves.py`
shows the voicing kept: against level 1, every stage's rest drain is within 6 mV, its gain at rest within 0.03 dB, and its fast and
static transfer curves within 0.26% rms of the swing; the differences sit at the cutoff edge and the triode end. The puzzle remains'
settings never reach the knee (the record's DI against v0.4.1 is the same with either knee to 0.01 dB).

### Gate currents reach the circuit
A gate driven past its source conducts and charges its coupling capacitor, so the stage's bias shifts. The Drive stage has modelled
this since v0.3.1. Q2's, Q3's and the pair's clamps held their gates but never put the current back into the gate networks, and the
pair's first-gate current was missing from the tail's KCL. A check at Volume 10 / Master 10 showed it: in ngspice the pair's first gate
sat about 1 V low, and engine against netlist was only -10 dB at the pair. Now each clamp's current is injected into its network (Q3's
from a gate-current curve tabulated with its stage), and the pair's joins the tail inside the delay-free Newton. The same check
(1 kHz, 0.1 V) gives -44.6 dB.

### Op-amp macros in the netlist
`rhythm.py`'s rail-to-rail followers (OPA2197: 10 MHz, 20 V/us) and LM3886 (8 MHz, 19 V/us, in its 22k / 5.6k loop) are op-amp
macros: a tanh-slewed integrator (a differential input stage) into an output stage that saturates smoothly at its rails, as the
engine's `buf()` (0.25 V knee) and `softRail()` (1 V) do, held from wind-up. `ideal=1` gives the round-5 ideal stages. The engine's
followers stay ideal: at its 384 kHz an 18 V step in one sample is 7 V/us, under the slew rate, and the 10 MHz bandwidth is -0.00002 dB at 20 kHz.
The Clip's PGA2311 and x4 op-amp have more than 1 MHz of bandwidth. Engine against the macro netlist: clean -48.5 dB at the speaker, Volume 10
/ Master 10 (1 kHz, 0.1 V) -44.3 dB, the hottest drive (0.8 V at 2637 Hz, Volume 10 / Master 10) -25.1 dB (-27.6 against the ideal
netlist: the LM3886's slew on full-swing edges).

### The LM3886's noise-gain network, in the engine (2026-12-26)

RLP (2.7k) and RNC + CNC (634 ohm, 8.2 nF) between the chip's inputs raise its noise gain above the band. The engine left them out, on the ground that they carry
no current while the chip holds its inputs together. Its loop gain is finite, so they do carry some, and the real circuit is a little brighter for it. Small signal, engine
against the netlist's .ac, dB relative to 1 kHz:

| | 5 kHz | 10 kHz | 16 kHz | 20 kHz |
|---|---|---|---|---|
| without, the released panel's defaults | -0.00 | -0.04 | -0.12 | -0.18 |
| with, 384 kHz | +0.01 | +0.01 | -0.00 | -0.02 |
| with, Volume and Drive 10 | +0.00 | -0.02 | -0.06 | -0.10 |

At 768 kHz the last row is within 0.007 dB, so what is left there is the step's.

### The slow parts behind the stages, in the engine (2026-12-26)

With every gain knob at 10 the engine read up to 0.19 dB above its own circuit below 60 Hz (0.10 dB at 50 Hz, 0.19 at 25), and 0.12 dB at Sag 0, whatever the step and
whatever the reservoirs. Stage by stage it was right up to the Drive stage's drain and wrong from Q3's drain on. Two groups of parts were in the netlist and not in the engine:

- The calibration trimmers' nodes. Q2's and Q3's gates return through their leaks to a trimmer's divider (2.49k beside 57.6k and the trimmer's 25k, so 2.42k) with 10 uF at Q2 and
  100 uF at Q3, not to ground. A gate that conducts charges that capacitor as well as its coupling capacitor, and Q3's takes 0.24 s to come back.
- The supply filters. Q1 with the Drive stage, Q2, Q3 and both of the pair's rails each run through 100 ohm into 220 uF. They cost 25 to 40 mV at rest and move with the stage's
  own current below about 7 Hz.

Both are in the engine now, one state per capacitor. Four of the hardest recorded picks, Volume, Drive and Master 10, engine against netlist, level per third in dB:

| at the speaker | 25 Hz | 31.5 | 40 | 50 | 63 | 80 | 100 |
|---|---|---|---|---|---|---|---|
| before | +0.153 | +0.140 | +0.094 | +0.106 | +0.018 | +0.035 | +0.033 |
| with the trimmers' nodes | +0.065 | +0.032 | +0.050 | +0.058 | +0.026 | +0.034 | +0.029 |
| with the supply filters too | +0.001 | +0.001 | +0.002 | +0.002 | +0.002 | +0.003 | +0.000 |

The rest points agree as well: the Drive stage's drain 7.4981 V in both (the engine had 7.5361), Q3's 11.8621 (11.8749), the pair's 9.3658 against 9.3656 (9.3977).

### Open: the J201 junction capacitances (in the netlist, not yet in the engine; round 7 put them in)
The netlist's `J201MX` carries the vendor card's depletion capacitances (Cgs0 3.0 pF, Cgd0 4.06 pF, M 0.3876); the engine does not
yet. They don't set the hot-corner aliasing: at the masked-aliasing probe's hardest condition (0.8 V at 2637 Hz, Volume 10) each node's
20-190 kHz content is the same with and without them, and in ngspice the 146th harmonic of that note (the line that folds to 1002 Hz
at 384 kHz) changes by under 3.5 dB with them zeroed. That aliasing is the engine's own discrete-time cascade aliasing: its 1002 Hz
line is about 30 dB above the circuit's true 146th harmonic. But they do shape the response in band where a gate is fed from a high
impedance: at Drive 5 (the Drive stage's 47k gate stopper), in ngspice they move the speaker by -3.5 degrees and -0.27 dB at 2 kHz and by -7
to -8.4 degrees and -0.7 dB at 12.7-16 kHz. That is what the deep `spice_null` check's remaining band misses are. They go into the engine next
(nonlinear depletion charge, as in the netlist).

## v0.5, round 4: Clip as a character knob, and every knob across its travel (2026-11-28)

the Clip spec: "hold the amount of apparent distortion fixed while changing the mix of how you get it". Gain sets how much; Clip
sets what kind, from the JFET stages' soft squash at 0 to asymmetric LED clipping at 10. This replaces the round-3 Clip (a drive stage
at Q3's gate whose LED overdrive tracked the medium-pick level at every gain, so it added distortion even at clean settings: +9.6 dB
of perceived distortion at the defaults). Measured with the amp-sanity suite's new `clip_character` check, which judges "apparent
distortion" with a perceptual model (Rnonlin, Tan, Moore, Zacharov & Mattila 2004, as `pdl_db`; (private)/amp-sanity/perceptual.py).

### Clip

- **Where.** At Q1's follower, ahead of the Drive stage and the tone stack (where a Jubilee's diodes sit: the stack then shapes the
  LEDs' edge). Every stage after it (Drive, Q2, Q3, the pair) is what squashes at Clip 0. At Q3's gate the LEDs could only replace
  Q3's share, and at Volume 8 the pair after Q3 did most of the squashing (its gate swings ±1.5 V there).
- **Circuit.** Q1's follower -> 10 µF (round 7: 2.2 µF) -> a 1/4 divider -> channel 1 of a PGA2311 (dual digitally set gain, 0.5 dB steps, ±5 V) -> an
  OPA2134 at ×4 on ±15 V: together the drive G -> 4.7k -> the LEDs (two red LEDs in series on the positive swing, one on the
  negative) -> buffer -> 1/4 -> channel 2 at MK / G -> ×4 -> a buffer referenced to the follower's resting voltage (1M / 10 µF from
  the follower, buffered). The two channels are the knob's two gangs; the small-signal gain is MK, the makeup, at every setting.
- **Law (the head's MCU).** G = G0^(1 - c) (VK / (KAPPA ONSET))^c with c = (Clip / 10)^0.4; G0 = 0.2 (the LEDs' knee, 1.45 V,
  sits at 7.3 V on the follower: only the very hardest picks reach it); VK = 1.45 V. ONSET is the follower amplitude where the stages
  after it reach -35 dB THD (196 Hz, Clip 0, the reference clean tone), measured from this circuit over ANTRIEB, LAUT and SUMME 0-10
  (`tools/uh20_onset`, `source/dsp/UH20Onset.inc`, 1331 values the MCU holds; trilinear in the log). KAPPA, how far past the onset
  the LEDs' knee lands at Clip 10, runs from 3.9 at SUMME 3 to 1.0 at 9.5 (log-linear): where the power section after the LEDs
  squashes too (high SUMME) the knee must sit closer to the onset to be heard, and where nothing after the preamp hides the LEDs' edge
  (low SUMME) further past it, or the amount of distortion rises. It is also moved out by (ONSET / 1.1 V) where the onset is above
  1.1 V (a clean setting: only the hardest picks squash) and by (0.2 V / ONSET)^0.3 where it is under 0.2 V (high gain, where the
  LEDs would otherwise take the level down). The return channel adds MK = (G / G0)^0.07: exactly 1 where the LEDs have nothing to
  take over, up to about 1.5 dB at Drive 8 and Clip 10, which holds the loudness. Where VK / (KAPPA ONSET) is under G0, G stays G0
  and Clip does nothing.
- **Verified.** `clip_character` (cab on, the suite's guitar DI): see the suite results in the release notes for the numbers per
  context. ngspice (`spice/rhythm.py`, the same law from the same table) against the engine: see `verify/README.md`.

### Drive

- **Inverting feed and a blend.** A unity inverting buffer about the follower's rest feeds the Drive pot, and the pot's second gang
  pans from Q1's follower to the Drive stage over the first 30% of the travel (a 100k digital pot the head's MCU sets from the Drive pot, linearly). Switched in at once, the
  Drive stage's own voicing moved the spectrum 4-6 dB in the knob's first unit ("less than off" in the review); now 0.3 dB at 0.5,
  1.2 at 1. The inverter keeps every harmonic's sign against the stages after it (with the inversion after the stage instead, its
  second harmonic cancelled Q2's: 14-19 dB less low-level distortion).
- **Quieter top.** 270k above the pot and 10k below (was 100k / 5.6k: about the same minimum divider), 1 nF across the drain (was
  470 pF): hiss between notes at Drive 10 + Volume 10 -21.9 dB re the playing on the suite's synthetic DI (at the reference tone), whose pickup noise is
  -78 dBFS (was -16.9; the suite's limit at a hot setting -20). A real DI's gaps (the puzzle lead's sit at -65 dBFS) still come out
  only 2-3 dB under the playing with Volume, Drive and Master at 10, as in v0.4.1: at that much gain the room noise is part of the
  sound, as on any high-gain amp.

### Tone stack tapers (from the stock stack in ngspice)

`spice/stack_bass.py` (with `midlaw.py`, `trelaw.py`) runs the stock Mark III-style stack (250k treble, 250k bass, 25k mid, 250 pF,
100k slope, 0.1 µF, 0.047 µF; 68k source, 1M Volume) and finds the pot positions where its response moves in equal steps:
- Bass: at 63 Hz 9.4 dB, complete by about 60% of the 25k pot; at 100 Hz 6.4 dB, complete by 29%. Now a 15k audio pot,
  0.6 (28^x - 1) / 27 of 25k. The suite's small-signal floor for Bass is the stock stack's 9.4 dB at 63 Hz less a margin: 8.5 dB.
- Middle (500 Hz): 14.3 dB over the stock 2.5k pot (round 4's 5k top made Middle's top half a gain and boom control, the review
  found); now the stock 2.5k pot on an audio taper, (9^x - 1) / 8.
- Treble (4 kHz re 500 Hz): 11.9 dB; a linear pot did half of it in the first 30%. Now a 25k audio pot, (6^x - 1) / 5.
- At lead the stack fades, as on any amp whose stack sits ahead of the gain. The suite's per-quarter floors there come from the
  reference: the same engine with the stock pots (`UH20_STOCK_TAPERS`), whose Treble quarters sum to 3.1 / 3.0 dB at Drive 8 / Drive 8
  Master 9.5 and Bass's to 3.3 / 2.6 dB; the floor is 80% of an even split (tests/sanity/uh20.json `quarter_floors`). Middle's
  reference sums to 7.2-7.7 dB, so its floor stays the suite's.
- The reference clean tone (v0.4.1's Treble 3, Middle 7, Bass 5) is Treble 5.11, Middle 8.59, Bass 5.12 on these laws: the
  plug-in's defaults.

### TIEF

The 22 µF across Q1's 1.5k source resistor (v0.1) added 1.9 dB at 80 Hz. TIEF now also switches a depth network into the power
section's global feedback: 68k ‖ 10 nF in series with the 100k feedback resistor, so the power amp gets less feedback below about
230 Hz. Small signal, cab off: +4.3 dB at 80 Hz, +3.7 at 120, +2.0 at 250, the same at Drive 8 and at Volume 7 / Master 7.5; on the
guitar DI it moves the spectrum's shape 2.0-2.6 dB. Off, the switch shorts the network (its capacitor rests discharged).

### Sag

The pot now scales a soft-limited droop: x^0.75 × 17 V × tanh(50 Ω × i / 17 V) (was min(20 Ω × x² × i, 9 V)): the droop limit cut
Sag's top quarter to nothing (0.0 dB of any effect from 7.5 to 10) and the square law its first. The reservoir: 33k charge, 100k
recovery, 1 µF (90% of the droop in 56 ms; at 10 ms the droop fell mostly inside the pick's first 30 ms and Sag's level-matched effect
went under the suite's floor in every quarter). Brown-out at Sag 10: -6.3 dB at Master 10, -3.7 dB at Master 6.5 (accepted about
6 dB together with the level-matched effect rule).

### Round 5: the review's findings and the audit's

- **The power section's loop, delay-free.** The pair, the coupling into the LM3886, the LM3886 (smooth at its rails) and the global
  feedback are solved together each sample (`LongTailPair::tickZdf`: a two-dimensional Newton in the tail voltage and side 2's
  current, with a trust region and a bracketed nested fallback, about 1 call in 2500 at the hottest settings). v0.3-v0.5 round 4
  took gate 2 from the last sample's speaker voltage: a one-sample loop delay (+0.26 dB at 18 kHz at Presence 0). Gate 1's clamp is
  evaluated at the tail voltage being solved for. Against ngspice: levels within 0.03 dB at every node (Presence 0, 15 kHz: -0.01 dB).
- **The supply current is the speaker's.** A 12-inch driver's impedance (Re 6.4 Ω, Le 0.6 mH, motional resonance 85 Hz, Qms 5,
  Qes 0.6) instead of an 8 Ω resistor: the current the rails deliver and Sag senses, lower at resonance.
- **Robustness.** A NaN or Inf input sample is treated as silence (one used to poison the upsampling filter and silence the amp
  until reload), and the engine restarts from rest should its output ever diverge. The input calibration and the output trim follow
  their settings per sample (10 ms), TIEF's depth network glides like HELL's contact, and Presence gang B saturates smoothly.
- **Clip.** No makeup gain (the small-signal gain is exactly 1 at every setting now) and no 0.5 dB grid (the steps ticked when the
  knob turned; a PGA2311 steps at zero crossings, the plug-in moves continuously). Where the stages only begin to squash on the hardest
  picks (an onset above 0.7 V at the node), the knee moves out with the onset, so a clean setting keeps its few squashed peaks.
- **Aliasing at the hottest corners** (Volume and Master at 10, more so with Treble, Presence and Bright at 10): the energy that folds
  back comes from the power section. Probed at the 384 kHz internal rate, the pair's gate and output carry -31 and -38 dB of their
  energy above 100 kHz (Q3's drain -43 dB); at Master 5 with everything else at 10 the aliasing is -76 / -64 dB (0.3 / 0.5 of full
  scale), at Master 10 -40 / -38 dB. Gate conduction is not the cause (switching it off changes nothing); the pair's steering is. Its
  fix (anti-aliasing for an implicit solve inside a feedback loop) waits for the shared Rootstock framework.
- **Resampling (round 5, Rootstock v0.1.0).** The 8x loop runs through Rootstock's polyphase IIR half-band cascades (Kahles,
  Esqueda & Valimaki, JAES 2019; 104 dB rejection of everything folding onto 0-20 kHz). v0.4.1's 8th-order Butterworths drooped
  10.4 dB at 20 kHz and passed the images at about 60 dB. At the defaults the output is now flat to 20 kHz: small signal, AMP +1.6 dB
  at 16 kHz and +12.9 dB in the 20 kHz band, REC +1.0 / +10.5 dB (where the cab is far down); 12.5 kHz and below move under 0.06 dB,
  so the cab fit (60 Hz-12.5 kHz) stands. Against v0.4.1 on 30 s of the record's DI at the mapped knobs the waveform agrees to
  -54 dB at the best delay (1.35 samples), every third octave to 6.3 kHz within 0.04 dB.
- **Q3 and its follower, tabulated with ADAA (round 5).** The 22 uF source bypass has a companion impedance of a fraction of an
  ohm at 384 kHz, so within a sample Q3's source is its capacitor's voltage plus Zi id, and Q3, its gate clamp and the follower's rails
  are one memoryless curve of (gate Thevenin - source state), sliced by the source state (17 slices 0.1-0.9 V, 0.5 mV grid). It runs
  through first-order ADAA (Rootstock's TabulatedAdaa1); outside the table the direct solve. Against the direct solve: -71 dB at the
  defaults after ADAA's half-sample delay at 384 kHz, -54 dB at all gain 10 (AMP), with no added grit (-140 dB off-harmonic at
  -60 dBFS) and the same CPU.
- **The power section's own rate.** It runs as one region (the pair and its delay-free loop, the coupling, the LM3886, the feedback,
  the speaker and the supply) at UH20_POWER_OS times the inner rate, one compile-time constant (1, 2 or 4), through Rootstock's
  half-bands. The factor is chosen against amp-sanity's masked-audibility aliasing gate at 96 dB SPL.
- **POWER_OS stays 1 (v0.5 final, the ruling after the independent review).** On sustained high tones the power section
  aliases at the hottest settings: non-harmonic energy (harmonics and their +/-120 Hz sidebands excluded) at 8x against the 32x build:

  | setting | note, input | 8x, POWER_OS 1 | 32x |
  |---|---|---|---|
  | all gain 10 | 1318.5 Hz, 0.3 | -41.6 dBc | -78.5 dBc |
  | all gain 10 | 880 Hz, 0.5 | -42.8 dBc | -81.5 dBc |
  | Volume 10, Master 10, Clip 10 | 1318.5 Hz, 0.5 | -60.8 dBc | -88.8 dBc |
  | Drive 10, Master 9.5, Clip 10, Treble 10, Presence 10 | 1318.5 Hz, 0.5 | -66.5 dBc | -95.2 dBc |

  The crunch, lead and lead2 contexts are the same at 8x and 32x. The alternatives: POWER_OS 2 reads -69.5 dBc (all gain 10) and
  -78 dBc (Volume 10, Master 10, Clip 10) for about 22% more CPU; POWER_OS 4 matches the 32x build. The gate is alias_music (masked,
  on the four real DIs), which passes at POWER_OS 1; its hot corners include all gain 10 and Volume 10 / Master 10 / Clip 10 (the
  latter added to the spec's alias_corners for this ruling), so the tone rows stay diagnostics.

### Other

- Presence's REC-output shelf (gang C) is a level-neutral tilt: at Presence 10 the hottest settings peaked at +0.9 dBFS; -1.7 now.
- Bright's contact glides over 40 ms (10 ms left an HF burst 44 dB under the note).
- The default SUMME is 7.8: v0.4.1's 6.5 on the smooth level law.
- The puzzle remains (v0.4.1: Volume 5, Treble 3, Middle 7, Bass 5, Presence 6, Master 6.5) is Volume 5, Treble 5.11, Middle 8.59,
  Bass 5.12, Presence 5, Master 7.84 here, the defaults: on 30 s of the record's DI, the same loudness (0.00 LU), every third octave
  within 0.07 dB and a -47 dB waveform residual, which is the delay-free power-section loop's phase in the top octaves (before it,
  -61 dB).

## v0.5 (branch `ranges`, not released): a Clip that works at every gain, a Sag that behaves like a supply (2026-11-28)

Clip 0 and Sag 0 are untouched: at both, the plug-in and the reference engine are byte-identical to v0.4.1 (the puzzle-remains lead DI
at five settings, REC and AMP).

### What was wrong

Measured on v0.4.1 with a 196 Hz sine at medium picking (0.1 of full scale), the AMP output, and the puzzle-remains lead DI:

- **Clip** worked only at the top of its travel and only at low gain. At Volume 5 the distortion went -31.0 / -30.7 / -28.8 / -26.9 /
  -17.3 dB re the fundamental at Clip 0 / 2.5 / 5 / 7.5 / 10 with 0.9 dB of compression, and +5.7 dB of level (the gang that bypassed
  Q1's source). From Volume 8 or Drive 8 up it was inert or backward: at Drive 8 the distortion fell from -8.5 to -8.9 dB at Clip 5, the
  output fell 3.2 dB at Clip 10, and on the DI the crest factor rose from 2.3 to 4.9 dB (the LEDs at the stack input starved the stages
  after them, so the amp got weaker). At Drive 10, Volume 10, Master 10 it did nothing (-6.1 -> -6.2 dB).
- **Sag** was a transconductor stealing tail current from the pair, smoothed 68 ms both ways: no fast droop, no supply. It turned the
  level down with a 68 ms lag (puzzle DI: -0.8 LU clean, -2.8 to -3.4 LU at hot settings) and its tail-current step moved the pair's
  resting output, a sub-audio thump each time the droop recovered. It did not pump while notes were held (0.2-0.4 dB) and it did add
  breakup where the power section works (soft-picking distortion +5.9 / +8.6 dB at Master 10, Volume 7 / 6; hard-picking +3.9 dB at
  Master 8).

### Clip, v0.5: a drive stage into the LEDs, at Q3's gate

Hanwell's design (approved by ear there), adapted to this amp's node levels. The LEDs move from the stack input to **Q3's gate**, the
input of the main breakup stage, because that node's swing is bounded at every gain by Q3 itself: it cuts off at -0.31 V (source at
0.29 V, Vto -0.60 V) and its gate conducts from about +0.7 V. Anything clipped there reaches the rest of the amp at the level Q3
already saw.

- **Circuit.** G3 (the 100k / 6.8k divider after Q2) -> OPA2134 non-inverting drive stage on the +/-15 V rails: 1.5k + 33 uF to ground,
  7.5k + the 100k audio Clip pot in the feedback with 2.2 nF across it, so the gain is 6 (pot at 0) to 73.7 (at 10) in the lows and
  mids and falls toward 1 above about 670 Hz at full Clip -> 4.7k -> the LEDs (two red LEDs in series on the positive swing, one on the
  negative) -> buffer -> makeup divider: 10k + the pot's second gang (56k audio) over 2k, 4.7 nF across the 2k -> buffer -> 6.2k
  (about G3's own source resistance, 100k || 6.8k = 6.37k) -> Q3's gate. A switch on the pot joins G3 to the gate directly at 0, as in
  v0.4.1.
- **Why 1/6.** The makeup puts the LEDs' knees at +0.60 / -0.30 V on Q3's gate, just inside Q3's own window, so the LEDs and not Q3
  shape the clipping (with Hanwell's 1/2 the knees sat at +0.9 / -1.8 V, outside it, and Q3 did all the clipping). The drive stage's
  minimum gain of 6 then makes Clip just past 0 unity. Two LEDs on the positive side keep both knees inside the window, since Q3 cuts
  off first on the negative side.
- **Level hold** (the second gang, added after the first cut's +9 dB at clean settings: the knobs change character, not volume).
  The LEDs' output is already fixed by their knees, so what raised the level was the soft playing under the knees getting all of the
  drive. The second gang raises the makeup's top resistor with the drive, from 10k to 66k: the net gain for soft playing runs only
  from 1 to 2.5 while the knees come down from +0.60 / -0.30 V to +0.11 / -0.05 V at 10, so Clip turns more of the playing into LED
  clipping and sustain at about the same level. Puzzle-remains DI loudness (REC) against Clip 0, at Clip 2.5 / 5 / 7.5 / 10: Drive 0
  +1.5 / +2.3 / +3.4 / +2.6 LU, Drive 5 +0.7 / +1.0 / +1.2 / -0.2, Drive 10 +0.2 / +0.2 / +0.2 / -1.6, Volume 3 +1.8 / +2.7 / +4.4 /
  +3.9 (without the second gang: +8.5, +3.5, +0.6 and +11.6 at 10). A larger gang (68k-100k) holds the clean settings closer but
  drops the high-gain ones (100k: -5.2 at Drive 10) and leaves soft playing at clean settings too clean to compress.
- **Measured** (sanity suite range check, 196 Hz at medium picking, 0.1, AMP output), distortion re the fundamental from Clip 0 to
  10, and compression of a 20 dB input step (0.01 -> 0.1; at the clean settings 0.03 -> 0.3, soft to hard picking, since a level-held
  clipper leaves very soft playing clean): Volume 3 -32.7 -> -24.3 dB (+4.0 dB of compression), Volume 5 -31.0 -> -13.9 (+7.0), Drive 2
  -29.1 -> -11.8 (+8.1), Volume 8 -12.2 -> -6.6 (+8.6), Volume 10 -8.8 -> -5.7 (+7.6), Drive 5 -23.7 -> -8.8 (+5.8), Drive 8 -8.5 -> -5.4
  (+7.0), Drive 10 -7.9 -> -5.3 (+4.7); monotonic at every quarter of the travel. Only Drive 10 + Volume 10 + Master 10 stays as it was:
  the whole amp is already a square wave there.

### Sag, v0.5: the pair's rails given a source impedance

Real supply sag droops within milliseconds of the attack, stays down while the load stays up and recovers as the playing eases; you
hear earlier breakup, sponge and a longer tail with a dB or two less level, never a swell. In this amp the LM3886 never reaches its
rails (v0.3.1), so the supply that sets the power section's ceiling is the long-tailed pair's: Sag gives those rails a source impedance.

- **Circuit.** The speaker current (0.1 ohm in the speaker's return, precision full-wave rectifier, 1 V/A, 2k / 1 uF: 2 ms) -> the Sag
  pot (100k linear) -> a gain of 16 (16 ohms of source resistance at 10: the droop it would put on the supply, limited at 16 V by the
  servo's range) -> a reservoir model: an op-amp ideal diode charges 1 uF through 3.3k when the droop must grow (3.1 ms: the reservoir
  giving way under the load) and 68k brings it back (68 ms: the recharge) -> the pair's +/-15 V regulators take it off their
  references: the tail rail rises by half the droop and the drain rail falls by Rd / 2 Rt = 0.367 of that. That ratio keeps the pair's
  resting output (drain 2, which drives the LM3886 through 1 uF) where it is, so the droop cannot thump the power amp: with the rails
  4 V in, the resting output moves 22 mV (rail droop at full scale: tail rail -15 -> -7 V, drain rail 15 -> 12.1 V). At Sag 0 the pot's
  switch grounds the droop and the rails are the plain +/-15 V.
- **Target** (2026-11-28, after Hanwell's finding that a supply cannot give much more breakup without the level following it): Sag 5
  about v0.4.1's Sag 10 breakup, Sag 10 well past it with more hard-picking grit and a longer tail, a level drop up to about 6.5 dB,
  no pumping. (A first cut at 5 ohms kept the level drop near 2.5 dB but gave less breakup than v0.4.1.)
- **Measured** (sanity suite, Sag 0 / 5 / 10; v0.4.1's Sag 5 / 10 in brackets). Where the power section works, Master 10 with
  Volume 6 and 7, soft-picking distortion: -33.7 / -25.9 / -17.3 dB (-30.1 / -25.1) and -19.0 / -12.9 / -10.9 dB (-14.6 / -13.1);
  the guitar DI's steady level -3.6 / -6.0 and -3.7 / -6.1 dB (-2.1 / -3.1, -2.2 / -3.1); the held chord's tail -0.29 -> -0.13 and
  -0.16 -> -0.06 dB/s (longer). Hard picking at Master 8: -15.4 / -11.4 / -10.0 dB, 17 / 27 / 32% (-12.6 / -11.5, 23 / 27%), tail
  -1.80 -> -0.66 dB/s (v0.4.1 -1.05). On the defaults (clean): hard picking -22.3 -> -16.0 dB at 10, soft picking unchanged, steady
  level -4.1 dB. Puzzle-remains DI loudness at Sag 10: -1.9 LU clean, -6.0 LU at Volume 8 / Master 10, -6.3 LU at Drive 8 / Master 9
  and with everything at 10. The droop reaches 90% of its settled value 7.9 ms into a hard note and recovers with 68 ms. Pumping
  (100 ms loudness rising after 150 ms on a held chord and a held note, speaker signal): at most 0.37 dB at Sag 5 and 10 over Master
  3/6.5/8/10 x Drive 0/5/10 (limit 1 dB; the same grid at Sag 0: 0.48).
- Against v0.4.1's Sag: a fast droop, no thump, Sag 5 where its Sag 10 was, and Sag 10 well beyond it, at more level cost (6 dB
  instead of 3).

### Presence, v0.5: both ways from 5

The sanity suite's tone check found v0.4.1's Presence nearly inert: on the guitar DI with the cab, 0 -> 10 moved the spectrum's shape
2.0 dB (minimum 3; by quarter 0.3, 0.4, 0.6, 0.9). It is the classic feedback presence (0.1 uF and a 5k pot across the 4.7k leg of the
global feedback), whose reach is the power section's loop gain, and at the reference Master (6.5) the guitar drives the pair hard
enough that little is left: 5.8 dB of shape at Master 3, 3.0 at 6.5, 2.6 at 9. Even with the branch taken out entirely at 0 (a 25k
or 100k pot) it reached only 3.0-3.2 dB. (Mesa's Mark III schematic is not public; its presence is a feedback-shunt of the same
kind.) So the lower half now does what Mesa's own presence patent (US 7,412,064) does in its no-feedback mode: rolls the highs off
ahead of the power section.

- **Circuit.** One knob, a dual-gang pot with a balance (MN) law, each gang moving over its half of the travel. Presence 5-10, gang A
  (5k): the v0.4.1 feedback presence, unchanged, so the puzzle remains' Presence 6 (and every setting from 5 up) renders byte-identical
  to v0.4.1. Presence 0-5, gang B (100k, audio law): it is the pair's 100k gate resistor, with 4.7 nF from the gate to its wiper;
  at 5 the wiper sits at the gate end (the capacitor shorted), and turning down walks it to ground, so the capacitor shunts the
  highs at the pair's input. Gang A rests at its 5 position meanwhile. (In a production unit with digital pots, the two gangs are two
  MCP41HV51s, 5k and 100k.)
- **Measured.** Tone check: 7.8 dB of shape from 0 to 10, by quarter 3.8, 3.2, 0.6, 0.9 (v0.4.1: 2.0; 0.3, 0.4, 0.6, 0.9). Against
  ngspice, a 3 kHz tone of 20 mV at the studio-clean panel, speaker level -2.64 / -2.12 / 3.44 / 7.58 dBV at Presence 0 / 2.5 / 5 /
  10, engine within 0.04 dB, -42 to -49 dB waveform residual; 220 Hz at 0.1-0.3 V, Presence 0, 2.5 and 10, Drive 0 and 8: within 0.03 dB.

### Bass, v0.5: the travel used

The tone check warned of a dead stretch: Bass 7.5 -> 10 moved the shape under 0.5 dB (0.29). The stack's bass is complete by about
14k of the 25k pot (with a 50k pot the shape moves 0.2 dB from 25k to 50k), so the top quarter of a 25k audio pot did nothing. Now a
15k audio pot (about 17% at half): up to 5 the same resistance as before and the same arithmetic, so the default and every setting
up to 5 render byte-identical; above, it spreads the rest over the travel. Shape by quarter 1.7, 1.4, 2.8, 0.55 dB (was 1.7, 1.4,
3.2, 0.29), 6.0 dB in all (6.2).

### Knob moves glide

The suite's new click check (random knob jumps while a chord rings) found 6 of 200 jumps clicking, all large and instant (Master 0 ->
10, Clip 10 -> 5, Bass 7.2 -> 0): the engine took a new setting at the next sample. A new setting now glides: the continuous knobs
move toward it with a 10 ms time constant, the circuit rebuilt every 32 samples; Bright, Shift and Output change at once, and Drive
across its switch keeps its own crossfade. A setting that does not move never glides, so every fixed render is unchanged. 0 of 200
jumps click. The command-line renderer takes `knob@seconds=value` moves (64-sample blocks, like a host) and `--presets` (the plug-in
has no factory presets: it prints an empty list).

### Verified against ngspice

`spice/rhythm.py` writes both (the v0.3.1-v0.4.1 transconductor stays available as `sag1=S`); `verify/compare.py`, 220 Hz, studio-clean
panel; levels within 0.03 dB at every node:

| AMP V, Clip, Drive (Sag) | first or Drive stage | Q3 drain | speaker |
|---|---|---|---|
| 0.1, 5, 0 | -58.4 dB | -49.4 dB | -49.0 dB |
| 0.1, 10, 0 | -58.4 dB | -49.1 dB | -48.8 dB |
| 0.3, 10, 0 | -58.5 dB | -54.6 dB | -54.1 dB |
| 0.1, 5, 8 | -46.6 dB | -45.5 dB | -43.8 dB |
| 0.1, 10, 3 | -60.8 dB | -51.8 dB | -51.7 dB |
| 0.3, 0, 0, Sag 10, from 0.1 s | -58.5 dB | -49.9 dB | -54.2 dB |
| 0.1, 0, 8, Sag 10, from 0.1 s | -46.6 dB | -44.4 dB | -42.0 dB |
| 0.1, 0, 8, Sag 10, first 0.1 s at 3x | -46.6 dB | -44.4 dB | -42.0 dB |
| 0.1, 10, 3, Sag 5, from 0.1 s | -60.8 dB | -55.1 dB | -59.6 dB |

At 0.1 V, Drive 8, Sag 10 takes 5.91 dB off the speaker in ngspice and in the plug-in (24.28 -> 18.37 dBV).

### Pots

Clip: 100k audio, dual gang (the second 56k). Sag: 100k linear (a divider on the sense signal; it carries microamps). Presence: 5k +
100k dual gang, MN (balance) law. Bass: 15k audio. Every pot is still 100k or less.

## v0.4.1: the output, calibrated (2026-11-28)

The circuit is unchanged. What changed is how the plug-in reads its output jacks: one fixed gain at the very end of the chain, after
the circuit and with the output trim, like the input level of the interface the amp is recorded through. It is
`Engine::VFS` in `source/dsp/UH20Engine.h`: **2.4 V peak at the REC or AMP jack = 0 dBFS**, the output's counterpart of the input's
1.6 V (EINGANG). Up to v0.4.0 the two jacks were read differently, REC at 0.5 V = 0 dBFS and AMP at 2 V, which put the REC output
12 dB above its analog relationship to AMP and its peaks above full scale (a DAW's floating-point mix takes that; a browser or an
interface output clips it).

- **Why 2.4 V.** The REC jack has a ceiling: the LM3886 clipping at its rails, through the 1/20 divider and the cab simulator. The
  highest peak found over the four DIs (`tests/reference/signals`) and every corner of Treble, Middle, Bass, Presence, Bright and
  Shift at Drive, Volume and Master 10 (Sag and Clip 0, which only lower it) is 2.33 V. At 2.4 V = 0 dBFS that is -0.26 dBFS, so no
  setting clips with the trim at 0 dB, and the studio clean sits about 7.5 dB under full scale.
- **Levels on the puzzle-remains lead DI** (peak dBFS / integrated loudness of the mono output, LUFS; the plug-in writes it to both
  channels, which a stereo meter reads 3 LU higher):

  | setting | v0.4.0 REC | v0.4.1 REC | v0.4.0 AMP | v0.4.1 AMP |
  |---|---|---|---|---|
  | defaults | +5.9 / -8.3 | -7.7 / -22.0 | -6.5 / -17.5 | -8.1 / -19.1 |
  | Drive 8 | +11.9 / +0.9 | -1.8 / -12.7 | -4.2 / -8.2 | -5.7 / -9.8 |
  | Drive 10, Master 10 | +12.7 / +1.7 | -1.0 / -11.9 | -3.2 / -7.4 | -4.8 / -9.0 |

  REC changed by -13.62 dB (0.5 / 2.4) and AMP by -1.58 dB (2 / 2.4), exactly: every golden and reference render nulls against the
  v0.4.0 one times that gain to the float32 rounding of the files (-149 dB). The reference set's measurements moved by the same
  gain (third-octave bands to 0.0001 dB, loudness likewise except one quiet synthetic render, 0.03 LU, whose quietest blocks now fall
  under the loudness meter's absolute -70 LUFS gate).
- **Against the Hanwell.** Hanwell 1.2.0 at its defaults on the same DI: -7.2 dBFS peak, -18.0 LUFS (stereo). The UH-20's
  defaults on REC: -7.7 dBFS, -19.0 LUFS read the same way, 0.9 LU under it.
- **REC and AMP.** Both jacks now read with the same calibration, so their relationship is the circuit's: at the defaults the peaks
  are about equal (-7.7 and -8.1 dBFS) and AMP is 2.9 LU louder, the energy the cab simulator's high-pass and 4.9 kHz low-passes take
  out. A cabinet impulse response after AMP takes out about as much, so AMP into an IR lands near REC; AMP's hottest settings peak
  near -4.8 dBFS.
- **Not changed:** the JSFX (`jsfx/`), which keeps the v0.4.0 reading (REC 0.5 V, AMP 2 V = 0 dBFS); the published samples, which
  are loudness-matched, so a gain before the matching changes nothing in them.

## The engine, solved with fewer operations (2026-11-28)

The circuit is unchanged; the plug-in now solves it with about a third of the work. Every change is a different way of finding the
same root of the same equations, so the output moves only by rounding: against the reference engine the waveform residual is
-173 to -186 dB on the four DIs at 23 settings (`tools/reference_check.py --ref-cli`).

- **J201 stages.** The drain load is linear (a network port, i = G vd - J), so the drain voltage follows from the drain current and each
  stage is one equation in the current. It is solved by Newton with the model's own slope (`J201::idd`), from the current extrapolated
  over the last three samples, inside a bracket. The general two-unknown Newton with a numerical Jacobian is the fallback.
- **The long-tailed pair** is one equation in the tail voltage: each side's current is closed-form in saturation (the current is then
  linear in its drain voltage), and the slope follows by the implicit function theorem.
- **Stopping rules.** A step is final when the error it can leave, |f''| step^2 / 2|f'|, is below 1e-17 A (stages) or 1e-13 V (pair).
  That only applies when the step cannot leave saturation. Otherwise the step must fall under 1e-10 A or 1e-7 V. The bypassed stages
  are almost linear in their current, so they take one step.
- **Gate clamps.** Below a forward bias worked out once per knob move (`jk::gateOff`) a gate draws less than the original test's
  threshold, so the early-out returns the same answer without the junction's exponentials and power. A conducting gate is solved by
  Newton with the junction's analytic slope, starting from its last conducting sample.
- **Clip LEDs.** Newton on the diode drop, starting from the last sample's drop, instead of Lambert's W.
- **Supply.** The rectified 60 Hz comes from a rotating phasor that is re-anchored to the exact phase every cycle, and divisions became
  reciprocals.
- **Host rate.** The internal rate stays at about 384 kHz: 8x at 44.1/48 kHz, 4x at 88.2/96 kHz, 2x at 176.4/192 kHz.

`tests/uh20_tests.cpp` checks each analytic solver against the general one, sample after sample, over a hard noisy drive. The largest
differences are 5e-10 V (stage), 1e-11 V (pair), 1e-10 V (gate) and 8e-14 V (LEDs).

CPU, one Apple Silicon core, 20 s of the puzzle-remains lead DI at 48 kHz, 128-sample blocks: defaults 10.8% -> 3.4%, Drive 8 /
Master 9 21.1% -> 6.8%. In the browser engine (WebAssembly in Node): 18.3% -> 3.9% and 33.5% -> 8.1%.

**The reference engine.** `-DUH20_REFERENCE=1` (CMake targets `uh20_cli_ref`, `uh20_tests_reference`) builds the original general
solvers at 8x at every host rate. Its output is byte-identical to v0.3.1. It rendered `tests/reference/reference.json`, and every
faster engine is held to that set (`tools/reference_check.py`, in CI):
- third-octave bands from 50 Hz to 8 kHz within 0.5 dB
- loudness within 0.2 LU
- aliasing of 880/1318 Hz tones at the hot corners within amp_sanity's limit and no more than 3 dB above the reference's
- amp_sanity's touch and sweep checks at 0 FAIL

**Goldens.** Bit-identity is no longer the test for the frozen v0.2/v0.3.0 goldens (Drive 0, Sag 0). They still match at -152 dB,
which is the float32 floor of the stored files, and the -100 dB test is unchanged. "Identical to v0.2" now means identical to
rounding, plus the reference check. The reference build reproduces v0.3.1 byte for byte. Statements below that a setting is
"byte-identical to v0.3.0" were true when they were written. They now hold for the reference build, and to rounding for the plug-in.

**Lower oversampling did not pass.** Tone and loudness pass easily at 4x (worst band 0.16 dB). Aliasing does not pass at 4x or 6x,
and 7x is marginal:
- 4x: Drive 10 at 1318 Hz rises 17 dB, to -53.5 dB.
- 6x: Drive 10 rises 5-6 dB.
- 7x: passes at the two gate tones (+2.9 dB at the all-gain-10 corner). On more tones it rises 3.6-4.6 dB at Drive 10 (1046,
  1568 and 2093 Hz).

So 44.1/48 kHz stays at 8x.

## v0.3.1: a Drive that cannot block, a Sag that compresses (2026-11-27)

**What was wrong.** At Drive 10, v0.3.0 dropped out: on the puzzle-remains lead DI, 9% of the loud 10 ms frames (AMP output) fell more
than 6 dB under Drive 9, in 210 events up to 170 ms long, and the loud level fell 3.4 dB below Drive 9. The cause is the Drive stage's
gate. The full pot put all of Q1's swing (several volts) on a J201 whose gate conducts about 0.6 V above its source; each peak charged
the 1 uF coupling capacitor through the 1k feed, and it could only discharge through the ~100k pot, so the gate sat volts negative and
the stage was cut off for tens of milliseconds (blocking distortion). ngspice shows the same: after a 0.1 s strum at 10x the playing
level, the v0.3.0 Drive stage's drain sits at 18.00 V (off) from 0.10 to 0.15 s and the speaker falls from 17 V to 0.4 V rms. Q2 and Q3
never blocked. The rest of the knob had too much gain as well: the noise between notes was only 17.5 dB under the playing at Drive 10
(Hanwell at gain 10: 27.1 dB), and the stage had full bass gain ahead of three clipping stages.

**Drive stage, v0.3.1.** Q1's follower -> 1k -> **47 nF** -> **100k** -> Drive pot (100k log) -> **3.3k** to ground; wiper -> **47k
gate stopper** -> J201 (Rd 68k **|| 470 pF**, Rs 1.5k **|| 0.68 uF**, 18 V) -> rail-to-rail follower -> the stack's 6.8k feed.
- The 47k stopper limits the gate current when the gate conducts, and the 47 nF (instead of 1 uF) lets any bias shift recover in a few
  milliseconds, so a hard pick cannot cut the stage off. ngspice, same 10x strum: the drain's mean moves from 8.25 V to 9.05 V and back,
  and the stage never stops conducting.
- 100k above the pot and 3.3k below it set the range: the stage's input runs from 1/60 of Q1's output just past the switch to 1/2 at
  10, so Drive 10 is the most gain the design allows, and the low end of the knob starts just above the clean tone's level.
- 0.68 uF across the 1.5k source (Q1's own value) trims the lows ahead of the clipping, as the 0.68 uF cathode bypasses of the Marshall
  lead stages do; 470 pF across the 68k drain resistor rolls the stage off above about 5 kHz, taming the fizz after the clipping.
- Same J201, same 68k drain, same follower: the same voice getting hotter. Every pot is still 100k or less.
- Drive 0 is untouched (the stage is switched out): every Drive 0 render is byte-identical to v0.3.0 at Sag 0.

**Sag, v0.3.1.** v0.3's Sag was resistance in the supply (the 0-2.7 ohm rheostat, then the active rheostat below). Rails only matter
when the LM3886 is near clipping, so Sag changed the sound by 0.4 dB even at Master 10 / Volume 8; at Sag 10 and Master 10 it then
made the LM3886 clip hard on its rails (30% of the time on a hard 196 Hz note). Sag now works the way a valve amp's B+ sag does: the
power section's own ceiling comes down when the amp works hard.
- **Circuit.** A 0.1 ohm resistor in the speaker's return senses its current; a precision full-wave rectifier (OPA2197, gain 10) makes
  1 V per amp, smoothed by 2k / 1 uF (2 ms). The Sag pot (100k linear) takes Sag/10 of it into a gain of 4.8 on a 5 V rail (an OPA197:
  it limits at 5 V), then 100k / 0.68 uF (68 ms) and a buffer. A 30k V-to-I and a matched PNP mirror (BCM62B) source that control
  voltage / 30k, up to 0.17 mA, into the long-tailed pair's tail node. The pair then carries up to a third less current, and its swing,
  tail current x drain resistor, is the power section's ceiling: hard playing pulls it down by up to 3.5 dB and it swells back over
  about 70 ms as the playing eases. Soft playing draws little current, so Sag leaves it alone.
- **Sag 0** turns the transconductor off (the pot's wiper at 0 V): no current, and the plug-in at Sag 0 is byte-identical to v0.3.0.
- The supply is the plain unregulated one again (0.3 ohm of winding per half, 4700 uF per rail). The active rheostat is **not built**:
  with the pair setting the ceiling, the LM3886 no longer reaches even sagged rails (Sag 10, Master 10, Volume 10, Drive 10, 196 Hz at
  -6 dBFS: 12.9 V peak at the speaker with the rheostat's rails at 19 V; the speaker's peak, THD and high-harmonic share are the same with
  and without it), so it is redundant. Its section below, `spice/supply.py` and `spice/sag.py` are kept as the record.
- The LM3886 is kept off its rails by the gain staging: on the 196 Hz sine at -15 and -6 dBFS, at every Drive sample setting (Drive 0-10,
  Clip 0 and 5) and at Volume 10 / Master 10 with Drive 0 and 10, the speaker peaks at 11.9-20.3 V against a limit of 23.8-25.4 V and
  never touches it (v0.3.0 touched it at Drive 10).

**Measured, puzzle-remains lead DI** (42 s, Volume 5, Treble 4, Middle 7, Bass 5, Presence 6, Master 6.5, Clip 0; 10 ms frames;
loud = DI frames within 20 dB of the DI's 95th percentile; dropout = a loud frame more than 6 dB under the next-lower Drive step;
crest = median frame peak / rms over loud frames; noise = loud median minus the median of frames where the DI is 45 dB down):

| Drive | loud dB, AMP v0.3.0 -> v0.3.1 | dropouts | crest dB | loud - noise dB | loud dB, REC v0.3.0 -> v0.3.1 | loud - noise dB, REC |
|---|---|---|---|---|---|---|
| 0 | -17.2 -> -17.2 | 0 / 0 | 7.2 / 7.2 | 47.3 / 47.3 | -8.2 -> -8.2 | 47.5 / 47.5 |
| 2 | -10.3 -> -12.9 | 0 / 0 | 3.7 / 6.0 | 44.1 / 47.7 | -1.3 -> -4.4 | 44.8 / 47.6 |
| 4 | -8.6 -> -10.6 | 0 / 0 | 2.5 / 4.1 | 40.7 / 45.9 | 0.3 -> -2.0 | 41.2 / 46.2 |
| 6 | -7.6 -> -8.1 | 0 / 0 | 2.6 / 2.2 | 31.3 / 39.4 | 1.5 -> 0.6 | 32.3 / 40.0 |
| 8 | -7.2 -> -7.5 | 0 / 0 | 2.8 / 2.2 | 25.1 / 32.9 | 1.9 -> 1.3 | 25.7 / 34.0 |
| 10 | -10.8 -> -7.4 | **8.9%, 210 events, 170 ms** / 0 | **7.7** / 2.4 | **17.5** / 29.9 | -2.1 -> 1.6 | 18.4 / 30.6 |

Hanwell at gain 10 on the same DI: 27.1 dB (cab off), 29.9 dB (cab on). The full table, every step and Clip 5, is in the v0.3.1 release
notes.

Against ngspice (`verify/compare.py`, 220 Hz, panel at the studio-clean settings), every node within 0.03 dB in level:

| AMP V, Clip, Drive | Drive stage (Q1 at Drive 0) | Q3 drain | speaker |
|---|---|---|---|
| 0.1, 0, 0 (Drive out) | -58.4 dB | -49.7 dB | -49.3 dB |
| 0.1, 0, 3 | -60.8 dB | -51.4 dB | -50.9 dB |
| 0.3, 5, 3 | -52.7 dB | -50.8 dB | -51.5 dB |
| 0.1, 5, 8 | -46.4 dB | -45.0 dB | -45.3 dB |
| 0.3, 0, 8 (gate conducting) | -45.4 dB | -40.8 dB | -43.7 dB |
| 0.3, 0, 10 (gate conducting) | -44.8 dB | -41.5 dB | -44.3 dB |
| 0.1, 0, 10, first 0.1 s at 10x (the blocking test), from 0.1 s | -45.5 dB | -42.6 dB | -42.3 dB |
| 0.3, 0, 0, Sag 10, from 0.1 s | -58.5 dB | -49.9 dB | -51.6 dB |
| 0.1, 0, 8, Sag 10, from 0.1 s | -46.6 dB | -44.4 dB | -42.8 dB |

In the blocking test the Drive stage's mean is 9.05 V (SPICE) / 9.06 V (plug-in) at 0.10-0.12 s and 8.25 / 8.25 V at 0.4-0.5 s.

## v0.3: one amp, one character (2026-11-27)

The lead channel is gone. There is one signal path, the v0.2 rhythm channel below, and one more knob, **ANTRIEB (Drive)**, which
switches a second cascaded J201 stage of the same family in between Q1 and the Mark III stack. From the studio clean tone it climbs to
edge of breakup, then crunch, then a saturated, singing lead, all through the same stack, LEDs, gain stages and power section.

- **Drive stage** (v0.3.0; v0.3.1 above replaced its values). Q1's follower -> 1k -> 1 uF -> Drive pot (100k log; its bottom returns to ground through 1k) -> J201 gate
  (Rd 68k, Rs 1.5k || 22 uF, 18 V) -> rail-to-rail follower -> the stack's 6.8k feed, in place of Q1's follower. The 1k under the pot
  keeps the stage's input from ever reaching zero, so from about Drive 0.5 up the level stays near the clean tone's and the knob mostly
  adds gain and saturation (integrated loudness on a guitar part, Drive 0 -> 10: -8.0, -6.7 at 0.5, -4.2 at 1, -2.0 at 2, -1.0 at 3,
  0.0 at 5, +1.5 at 7, -1.1 LUFS at 10 as the stage saturates). The gate conducts when driven hard: the engine solves it against the
  network's Thevenin at the gate and injects that current back, so the coupling capacitor charges and the bias shifts as in the circuit.
- **Drive 0 is a switch.** At 0 (below 0.05) the pot's switch takes the stage out and Q1's follower drives the stack directly, exactly
  the v0.2 circuit: v0.3 at Drive 0 is bit-identical to v0.2's rhythm channel (`tests/`: the four v0.2 rhythm goldens are frozen and
  still match; the guitar DI through the v0.2 and v0.3 command-line renderers at seven settings compares byte for byte). The plug-in
  crossfades over about 85 ms when the switch moves while playing; the hardware switch would pop.
- **Harmonics.** 110 Hz at -30 dBFS, harmonics relative to the fundamental at the speaker: -43 dB at Drive 0, -38 at 1, -30 at 3,
  -26 at 5, -12 at 7, -10 dB at 10.
- **Clip** is the diode-clipping idea Marshall introduced in the JCM800 2205/2210 split-channel heads (1982) and carried into the
  Silver Jubilee 2555 (1987), which used LEDs. Here it is a red LED one way and two in series the other, behind a coupling capacitor at
  the stack input.

Against ngspice (`spice/rhythm.py ... drive=D` and `verify/compare.py`), 220 Hz, every node within 0.04 dB in level:

| AMP V, Clip, Drive | Drive stage | Q3 drain | speaker |
|---|---|---|---|
| 0.1, 0, 3 | -52.8 dB | -47.7 dB | -48.8 dB |
| 0.3, 5, 3 | -58.4 dB | -52.5 dB | -56.2 dB |
| 0.1, 5, 8 | -49.4 dB | -45.4 dB | -49.8 dB |
| 0.3, 0, 8 (gate conducting) | -38.3 dB | -36.6 dB | -38.8 dB |

### Sag is an active rheostat, set by a 100k pot (2026-11-27)

(Superseded in v0.3.1, above: Sag now acts on the long-tailed pair and the active rheostat is not built. Kept as the record.)

Sag was a 0-2.7 ohm power rheostat in each rail. It carries the supply current, so no digital pot could ever take its place. Each rail now
has an active rheostat instead: a MOSFET that an op-amp holds at 2.7 ohm x Sag/10 for any current, set by a 100k pot that carries less
than a microamp. It presents the rails with the same resistance, so the plug-in, which models the supply as 0.3 ohm of winding plus
2.7 ohm x Sag/10 ahead of the reservoirs, is unchanged (goldens byte-identical).

- **Circuit (+ rail; the - rail is its mirror with an N-channel IRF3205).** Bridge + -> 25 mOhm sense resistor (4-terminal, 3 W) ->
  IRF4905 P-channel MOSFET (source at the sense resistor, drain at the 4700 uF reservoir). A fixed divider across the whole element,
  100 ohm over 10.7k (0.1%), taps 1/108 of its voltage. The Sag pot, 100k linear (one gang per rail), sits across the sense resistor;
  its wiper, at g = Sag/10 from the bridge end, sits g x I x 25 mOhm below the bridge output. An OPA197 compares the two taps (1k into
  each input) and drives the gate through 47 ohm, forcing V/108 = g x I x 0.025 ohm: the element is 2.7 x g ohm. Because the divider
  spans the whole element, the FET's own resistance and the sense resistor's drop do not enter the result.
- **The controller floats on the bridge output.** Each op-amp runs from an isolated +/-12 V DC-DC (Murata NMA1512SC, from the 15 V
  supply) whose common is the bridge output, so its inputs sit within millivolts of mid-supply and the gate swings only by the FET's
  gate-source voltage (at most 12 V). The pot floats with it, inside that +/-12 V: a production MCP41HV51 fits there, with its digital
  lines through an isolator (ISO7741 class).
- **Sag 0 is the pot's switch.** It closes a relay (DPST, 10 mOhm contacts per pole) across both elements: a near-short, as the
  rheostat's end stop was. Between Sag 0 and about 0.15 the element bottoms out at its floor (25 mOhm + the FET's Rds(on), about 40 mOhm)
  instead of 2.7 x g.
- **One direction.** Current in each element only ever flows from the bridge into the reservoir (the bridge blocks the reverse), as in
  the rheostat; the FETs' body diodes point against it.
- **Dissipation** is the rheostat's: I^2 R of the charging pulses. With the LM3886 clipping hard into 8 ohm continuously, each element
  averages 6.3 W (+) / 7.3 W (-) at Sag 10, 5.2 / 5.7 W at Sag 7, 2.8 / 3.1 W at Sag 3, with peaks of 26 W inside a charging pulse
  (TO-220, on the amp's heatsink). The sense resistor takes about 1% of it.
- **VOID (2026-12-17, R120): every power-up figure in this section rests on an artifact.** These runs fed the op-amps from ideal
  floating +/-12 V sources (VF), live with the reservoirs at 0 V. With the controller fed, as built, from the +15 V downstream of the
  element it controls, the active rheostat cannot start itself up at Sag > 0: unpowered, the op-amp's output sits at mid-supply, so
  Vgs is 0 and the FET is off; the body diodes point against charging, so the only charging path is the 100 + 10.7k divider, about
  51 s of time constant into 4700 uF (conv-sag2 d1ac2a3, paper, not run). Sag 0 is unaffected (the relay shorts the element). The
  element is not built (superseded in v0.3.1). Void: the Power-up bullet below, the Stability and accuracy bullet's runs, the
  `sag.py compare` active rows at Sag 3 / 7 / 10, and the deck s10/pots05/rest/r_active_0.211735.cir.
- **Power-up (VOID, above).** The empty reservoirs charge through the elements: without help the FET takes 190-260 W for a few milliseconds (1.2-1.8 J
  in all). A standard soft-start, 47 ohm (10 W) in series with the primary shorted by a relay after 0.5 s, cuts that to 31-54 W
  (`spice/sag.py startup`, removed on 2026-12-24 with the soft start: no part of the amp).
- **Stability and accuracy.** Simulated at 50 ns steps through power-up and full clipping, the gate shows no ringing (its deviation from
  a 20 us running mean stays under 2 mV while conducting), and V/I across the element, whenever it carries more than 1 A, is
  2.700-2.704 ohm at Sag 10, 0.811-0.815 at Sag 3 and 0.136-0.141 at Sag 0.5 (targets 2.700, 0.810, 0.135).

`spice/supply.py` is the supply as netlist text (centre-tapped secondary, 0.3 ohm per half, bridge, the Sag element, 4700 uF per rail, the
LM3886 drawing its real rail currents); `spice/rhythm.py ... supply=rheo|active sag=S` runs the whole amp on it. The FETs are VDMOS fits
to their datasheets (threshold, Rds(on), gfs, capacitances) and the op-amp a 10 MHz, 20 V/us macro-model. `spice/sag.py compare` runs the
power section on its supply with each element, driven hard by a stepped 110 Hz tone (0.3, 1, 2, 4 V at the Master's output; the last two
clip the LM3886) and by four plucked low-E notes, and compares the active rheostat against the rheostat:

| Sag | + rail at rest -> lowest, rheostat / active (V) | rails, largest difference | speaker residual | speaker, largest difference |
|---|---|---|---|---|
| step 0 | 29.95 -> 26.82 / 29.94 -> 26.79 | 41.6 mV (relay contacts) | -117.0 dB | 2.8 mV |
| step 3 | 29.56 -> 24.04 / 29.55 -> 24.04 | 3.9 mV | -116.9 dB | 2.5 mV |
| step 7 | 29.15 -> 21.45 / 29.15 -> 21.44 | 3.5 mV | -88.7 dB | 17.7 mV |
| step 10 | 28.88 -> 20.06 / 28.88 -> 20.06 | 3.4 mV | -86.0 dB | 13.0 mV |
| pluck 0 | 29.95 -> 26.64 / 29.94 -> 26.61 | 43.4 mV (relay contacts) | -108.6 dB | 5.3 mV |
| pluck 3 | 29.56 -> 24.27 / 29.55 -> 24.27 | 3.9 mV | -107.4 dB | 5.2 mV |
| pluck 7 | 29.15 -> 22.03 / 29.15 -> 22.03 | 3.5 mV | -82.2 dB | 18.7 mV |
| pluck 10 | 28.88 -> 20.82 / 28.88 -> 20.81 | 3.4 mV | -82.7 dB | 40.2 mV |

The - rail matches the same way (Sag 10, step: -29.04 -> -19.38 V for both). The speaker swings about 25 V peak, so the largest
difference is 0.16% of it.

The v0.2 notes below are kept as the record; their LEAD parts describe the channel v0.3 removed.

## v0.2: the whole box is a circuit (2026-11-27)

Nothing in the shipped engine is behavioural any more. `source/dsp/UH20Engine.h` builds the box from parts (`source/dsp/JfetKit.h`).
Every J201 is the vendor SPICE model, solved each sample with its source network, drain load and gate conduction.

- **RHYTHM.** Q1 (J201, Rd 68k, source 3.3k + 1.5k || 0.68 uF, Clip gang A: 100k reverse-log + 10 uF across the 3.3k; Shift adds 22 uF)
  -> follower -> Mark III stack -> Volume (bright cap) -> Q2 (47k, 2.2k || 22 uF) -> 22n -> 100k/6.8k -> Q3 (47k, 2.2k || 22 uF)
  -> follower -> Master -> power section. The Clip LEDs (a red LED one way, two the other) hang off the stack input through a coupling
  capacitor and Clip gang B; Clip 0 switches the whole branch out.
- **LEAD.** `spice/jfet800.cir`: J1 (27k, 1.5k || 100 uF) behind a 47k/56k input pad -> follower -> Drive -> J2 cold clipper (56k / 2.2k)
  with the Clip LEDs behind its coupling capacitor -> 470k || 470p -> J3 (56k / 1.8k) DC-coupled to a J201 follower -> buffer ->
  Marshall stack -> 150k channel balance -> Master.
- **POWER (class AB).** J201 long-tailed pair (22k drains, 30k tail, +/-15 V) -> 1 uF -> LM3886 (gain 4.93) -> 8 ohm load. Global
  feedback: 100k from the speaker to the pair's second gate, 4.7k down; Presence = 0.1 uF + 5k across it. 220 pF on the pair's output
  compensates the loop: the gain margin is at least 10.3 dB at every Presence and Master setting (found by lowering the feedback resistor
  until the loop rings; the tests check it settles). Rails: 22 V AC secondary, bridge, 4700 uF per rail, through 0.3 ohm of winding plus
  the Sag resistance (0-2.7 ohm; since v0.3 an active rheostat set by a 100k pot, above), so the rails droop under load (7.4 V further at Sag 10 than at 0 when driven hard). The LM3886 clips 3 V
  inside its rails.
- **REC.** The speaker voltage through a 1/20 divider into the active cab simulator (Sallen-Key high-pass, two MFB band-passes, two
  Sallen-Key low-passes), refitted through this circuit to the measured studio clean tone: 1.39 dB rms, 60 Hz - 12.5 kHz.

### The Clip LEDs solved exactly (v0.5 final)

reference_check's tone rule (each third octave within 0.5 dB of the 32x build) failed twice on the synthetic guitar: 0.52 dB in the
20 kHz band at Volume 8 / Clip 10 (since 46ef041), and 0.52 dB at 79 Hz at Volume 10 / Master 10 / Clip 10 / Presence 10 (the coverage
row ruling A's alias corner added). The cause is the LEDs' first-order ADAA. Run on the nonlinear residual only, the residual is half an
inner sample behind the undelayed linear part. At high drive the two nearly cancel, so their sum leaks about 0.5 (u[n] - u[n-1])
through the clipper, and the stages after it turn that into level changes down to the low E.

The converters are not involved. Rootstock's standard cascade at 48 kHz is flat to 22 kHz (round trip 0.0000 dB, 12-22 kHz). The
8x-vs-32x baseline at the clean is a smooth linear droop from the inner networks' discretisation at 384 kHz: -0.11 dB at 12.7 kHz,
-0.18 at 16k and -0.29 at 20k.

Worst band against the 32x build, synthetic guitar:

| build | Volume 8, Clip 10 | V10 / M10 / Clip 10 / Presence 10 |
|---|---|---|
| 8x, ADAA (0.5.0 candidate) | 0.516 dB at 20.2 kHz (lows 0.198) | 0.518 dB at 79 Hz |
| 8x, exact solve (shipped) | 0.296 at 20.2 kHz (lows 0.001) | 0.292 at 20.2 kHz (lows 0.005) |
| 16x, ADAA | 0.166 | 0.251 at 62 Hz |
| 32x, ADAA | 0.050 | 0.111 at 62 Hz |
| 8x, ADAA, POWER_OS 2 | 0.501 | 0.521 at 79 Hz |

Every build now solves the diode string exactly per sample, as the 32x truth always did (UH20_LED_EXACT=1; =0 keeps the ADAA for
comparison). The ADAA was adopted in 6bac2b7 for alias_music, but on today's engine the exact solve is better on real playing too.
Music NMR on reference_check's DIs (worst of four, limit 0 dB):

| setting | ADAA | exact | ADAA with the linear part delayed too |
|---|---|---|---|
| V10 / M10 / Clip 10 / Presence 10 | -5.7 | -28.6 | -25.7 |
| V10 / M10 / Clip 10 | -11.8 | -38.2 | -34.7 |
| V10 / M10 / Clip 10 / Presence 0 | -15.6 | -43.6 | -39.3 |
| all gain 10 | -14.4 | -38.1 | -38.3 |

On the exact build:
- alias_music (tier full): passes at all 18 hot corners, worst -21.7 dB, and at 24 random settings.
- Convergence (tier full): 0 of 48 failed, worst -0.40 dB at 20.16 kHz (small signal, 44.1 kHz; limit 0.5).
- clip_character and touch (quick): 0 of 39 failed; the Clip calibration holds unchanged.

**CPU:** +15-30% (uh20_bench, 20 s of the puzzle DI, best of 5, Apple Silicon):
- the defaults: 24.9-26.7% of one core to 28.8-30.0%;
- Clip 10: 24.2% to 30.4-32.8%;
- Clip 10 / Volume 10 / Master 10: 29.0-29.8% to 35.6%.

Latency is unchanged.

### Knob moves in silence and the TIEF switch (v0.5, 2026-12-03)

- **The Drive branch always runs.** amp-sanity's silence_moves gate found a pop: Drive 0 -> 10 on a 50 ms ramp in silence (Master 9.5)
  peaked at -56.0 dBFS, 43 ms in. The engine skipped the limiter and the Drive stage while the switch had them out, reset them on
  switch-in, and read the blend about computed rest voltages. Two resets were wrong: the limiter's node v was set to 0 V where the gate
  network's current (Vc / 2M) holds it at -12.4 mV, so the x81.6 makeup's high-pass stepped the Drive pot's input by 1 V; and the
  Drive stage's junction capacitances rested as if its gate sat at 0 V (it is biased at +0.7 V), a 36 mV step. The stage then sat 1.3 V
  off its rest at switch-in, and the blend took that in as it panned. In the hardware the limiter and the stage are powered and fed
  from Q1's follower whatever the switch does, and the blend summer reads each branch through 1M / 10u (rhythm.py's rf1, rfd). The
  engine now does the same: the branch runs at every setting, the pot, blend and pad gangs follow the knob, the summer's references
  are those RCs, and both rests are solved (the limiter's DC with its gate current; the junctions at the gate's own bias). The move now
  peaks at -169 dBFS (the output's floor), jump, 50 and 500 ms ramps alike; the start at Drive 10 went from -12.3 to -108 dBFS; and
  compare.py against ngspice tightened at the Drive stage (-54.8 -> -65.0 dB at 0.1 V / Drive 8, -47.9 -> -65.9 at 0.3 V). CPU: Drive 0
  now costs what a Drive setting does (+27 % there; the worst case is unchanged). Released 0.4.1 thumped at -65.6 dBFS when Drive
  crossed 0 in silence at Master 9.5.
- **TIEF's 22 uF.** TIEF switched the 22 uF across Q1's 1.5k at once; the engine kept the combined capacitor's voltage and scaled its
  current 33x, and every toggle left an HF burst (0.4.1: -30 dB under the note, +69 dB of HF share at 44.1 kHz; the 0.5 builds -50
  to -60 dB). The capacitor now joins through TIEF's contact in its ground leg, with a 100k bleed across the contact (CS1T, RS1T):
  open, the capacitor sits at the source's DC, and the contact glides with TIEF's other contacts. No burst at any rate.
- **Fast Drive moves on a ringing chord** (the deep knob walks): a Drive rise from about 1 to 9.8 in 10 ms on a loud chord gives a
  burst of HF for about 6 ms, -30 dB under the note. It is the circuit: the knob crosses the stretch where the limiter is raised out
  of the way, then the averaging detector over-limits for a while. ngspice, with the pot, blend, pad and threshold driven by the same
  trajectory (hardware/verify/drive_sweep.py), makes the same burst within about 1 dB (-31.7 against -32.4 dB in its loudest frame).
  amp-sanity judges such bursts against the steady HF of the settings the move passes through (the ruling 6B).

### The tone pots as built (2026-12-13: pot modules made to the laws)

No controller and no digital pot ships (2026-12-09). HÖHEN, MITTEN, TIEFEN and DURCHHANG are plain pots: Vishay P11A conductive-plastic
modules on each knob's shaft (P11 data sheet: up to seven modules on a shaft; linear and non-linear tracks; "specific taper" made to
order; total tolerance +/-20 % standard, +/-10 % required here; end resistance 2 ohm typical). Each module's track is made to the knob's
law, which is unchanged: the laws that the MCU used to apply are now the shape of the resistive track. The engine (Engine::Pots) and
rhythm.py (hardware/spice/pots.py) model each module as its law plus the 2 ohm end resistance at each lug: there are no wipers, codes
or steps any more.

| shaft | modules | element | law (x = rotation 0..1) |
|---|---|---|---|
| HÖHEN | 1 | 25k divider: the top lug to the stack's treble cap, the wiper to the Volume pot, the bottom lug to the bass pot | the share below the wiper t = (6^p - 1) / 5, p = PCHIP through rotation 0 / 2.5 / 5 / 7.5 / 10 -> 0 / 3.00 / 5.75 / 8.05 / 10 (tenths) |
| MITTEN | 1 | 2.5k rheostat to ground | R = 2.5k (4.5^p - 1) / 3.5, p = PCHIP through 0 / 2.5 / 5 / 7.5 / 8.2334 / 10 -> 0 / 1.70 / 3.35 / 6.90 / 8.2334 / 10 |
| TIEFEN | 3 | the stack's 15k rheostat; the bass shelf's boost element Rb (21.5k) and cut element Rc (50k) | R = 25k (0.1752 x + 0.4248 (2000^x - 1) / 1999); Rb = 21.5k u^1.5 above Bass 5.1; Rc = 50k v^2 below it |
| DURCHHANG | 1 | 100k divider setting the soft limiter's tail (blocks.py RDHA / RDHB) | frac = PCHIP through Sag 0 / 2.5 / 5 / 7.5 / 10 -> 0 / 0.35 / 0.65 / 0.85 / 1 (v0.5 final); no switch: 2e-5 at its CCW end (the wiper's 2 ohm), the engine's exact 0 |

**The shelf elements on a land.** Rb is 0 over Bass 0..5.1 and Rc over 5.1..10. Each is a module whose track is a conductive land
(the end resistance, 2 ohm) over its idle half, then the law: a rheostat wired from the land's lug. The idle element's 2 ohm is in
series with its leg (its capacitor shunts it only above 3 MHz), so the reference Bass 5.1 is flat to 0.0004 dB. The 2026-12-13 boost
law, Rb = 21.5k u^1.5 (was 21.5k u, with the cut's linear term matched to it: bsCA() = 0 now), removes the loudness cliff that clean,
Master 3 had at Bass 4.5-5.5 (below).

**Taper tables (the part specification).** Resistance from the reference lug to the wiper, in % of the module's total, against
rotation in % of the electrical travel; "smooth and monotone between the points" (the vendor's interpolation, modelled as PCHIP),
conformity +/-3 % of the local value (about +/-0.25 dB) wherever the track is above 1 % of its total, total +/-10 %:

| rotation % | HÖHEN (25k, CCW lug to wiper) | MITTEN (2.5k, CCW lug to wiper) | TIEFEN stack (15k, CCW lug to wiper) | TIEFEN Rb (21.5k, CCW lug to wiper; land 0-51 %) | TIEFEN Rc (50k, wiper to CW lug; land 51-100 %) | DURCHHANG (100k, CCW lug to wiper) |
|---|---|---|---|---|---|---|
| 0 | 0.000 | 0.000 | 0.000 | 0.000 | 100.000 | 0.000 |
| 5 | 2.351 | 1.517 | 1.476 | 0.000 | 81.353 | 7.406 |
| 10 | 4.933 | 3.106 | 2.960 | 0.000 | 64.629 | 14.618 |
| 15 | 7.765 | 4.768 | 4.455 | 0.000 | 49.827 | 21.628 |
| 20 | 10.860 | 6.506 | 5.967 | 0.000 | 36.947 | 28.425 |
| 25 | 14.235 | 8.324 | 7.501 | 0.000 | 25.990 | 35.000 |
| 30 | 17.938 | 10.108 | 9.071 | 0.000 | 16.955 | 41.487 |
| 35 | 21.999 | 11.843 | 10.691 | 0.000 | 9.842 | 47.908 |
| 40 | 26.399 | 13.708 | 12.385 | 0.000 | 4.652 | 54.086 |
| 45 | 31.098 | 15.913 | 14.188 | 0.000 | 1.384 | 59.842 |
| 50 | 36.036 | 18.717 | 16.149 | 0.000 | 0.038 | 65.000 |
| 55 | 41.203 | 22.619 | 18.341 | 2.332 | 0.000 | 69.603 |
| 60 | 46.645 | 27.923 | 20.872 | 7.872 | 0.000 | 73.850 |
| 65 | 52.361 | 34.640 | 23.898 | 15.272 | 0.000 | 77.795 |
| 70 | 58.351 | 42.738 | 27.648 | 24.146 | 0.000 | 81.494 |
| 75 | 64.614 | 52.087 | 32.457 | 34.279 | 0.000 | 85.000 |
| 80 | 71.164 | 64.490 | 38.814 | 45.531 | 0.000 | 88.354 |
| 85 | 78.004 | 75.366 | 47.436 | 57.800 | 0.000 | 91.549 |
| 90 | 85.110 | 85.310 | 59.369 | 71.007 | 0.000 | 94.566 |
| 95 | 92.454 | 94.023 | 76.144 | 85.091 | 0.000 | 97.389 |
| 100 | 100.000 | 100.000 | 100.000 | 100.000 | 0.000 | 100.000 |

Extra points: HÖHEN: 1 % -> 0.452, 2.5 % -> 1.147; MITTEN: 1 % -> 0.298, 2.5 % -> 0.750; TIEFEN stack: 1 % -> 0.295, 2.5 % -> 0.737; TIEFEN boost Rb: 51 % -> 0.000, 52 % -> 0.292, 53 % -> 0.825, 54 % -> 1.515, 56 % -> 3.260, 57 % -> 4.285, 58 % -> 5.399, 59 % -> 6.597; TIEFEN cut Rc: 42.5 % -> 2.778, 46 % -> 0.961, 47 % -> 0.615, 48 % -> 0.346, 49 % -> 0.154, 51 % -> 0.000; DURCHHANG (v0.5 final, the table with no switch): 0.5 % -> 0.749, 0.75 % -> 1.123, 1 % -> 1.496, 1.5 % -> 2.242, 2 % -> 2.985, 3 % -> 4.466.

How well the tables pin the laws (PCHIP through the points against the law; hardware/verify/tone_pots.py spec):

| module | worst error of the interpolated track (where >= 1 % of total) | its effect on the response |
|---|---|---|
| HÖHEN | 0.091 % | 0.008 dB (the stack's response, five contexts, 31 Hz - 10 kHz) |
| MITTEN | 0.516 % | 0.040 dB |
| TIEFEN stack | 0.144 % | 0.006 dB |
| TIEFEN Rb / Rc | 0.337 % / 0.382 % | the shelf 0.004 dB |
| DURCHHANG | 0.034 % | the tail's fraction 0.003 dB (v0.5 final table; tone_pots.py spec, conv-sag2 overrides=none) |

**Stock tapers first, rejected.** Every stock P11 taper (A; L = (81^x - 1) / 80; F = 1 - L(1 - x), which is also L wired from its far end)
with up to two E96 shaping resistors (across, to the far lug, or both), fitted by least squares on the stack's response in five
contexts (the other two knobs at the reference, 0 and 10), then rounded to stocked P11 values and E96. The best of each family:

| shaft | taper | network | fitted: worst dB / knob shift (values) | as P11 + E96: worst dB / knob shift (values) |
|---|---|---|---|---|
| HÖHEN | A | alone | 5.95 / 1.16 (18.03k) | 6.35 / 1.18 (22k) |
| HÖHEN | L | + R across each leg | 2.81 / 0.68 (126.7k, 15.79k, 31.76k) | 4.56 / 0.82 (100k, 15.8k, 31.6k) |
| HÖHEN | F | + R across the lower leg | 11.10 / 1.74 (414k, 16.04k) | 10.54 / 1.70 (470k, 16.2k) |
| MITTEN | A | alone | 4.74 / 2.29 (1.417k) | 7.11 / 3.16 (1k) |
| MITTEN | L | + R across | 3.54 / 0.64 (6.196k, 4.112k) | 4.84 / 0.97 (5k, 4.12k) |
| MITTEN | F | alone | 10.62 / 3.62 (820.6) | 12.25 / 3.66 (1k) |
| TIEFEN stack | A | alone | 5.38 / 2.17 (5.471k) | 5.98 / 2.42 (5k) |
| TIEFEN stack | L | + R across | 3.67 / 1.48 (47.7k, 8.446k) | 3.69 / 1.48 (47k, 8.45k) |
| TIEFEN stack | F | alone | 9.74 / 4.21 (2.963k) | 12.03 / 5.37 (2.2k) |
| DURCHHANG | A | + R across each leg | 4.53 / 0.51 (0.7994 x 100k, 3.825 x 100k) | 4.57 / 0.51 (0.806 x 100k, 3.83 x 100k) |
| DURCHHANG | L | + R across each leg | 6.10 / 2.04 (0.0315 x 100k, 0.1311 x 100k) | 6.13 / 2.06 (0.0316 x 100k, 0.13 x 100k) |
| DURCHHANG | F | + R across the lower leg | 1.37 / 0.87 (0.2108 x 100k) | 1.37 / 0.86 (0.21 x 100k) |

(The values are the pot's total then the resistors; DURCHHANG's in units of its 100k track, its dB the ratio's over Sag 0.05-10.)

None comes within 1 dB or a third of a knob number of its law; the shelf elements need a land, which no stock taper has. So every
module is a specific taper.

**Monte Carlo over the modules' tolerances** (2000 draws per shaft: each table point off by its conformity, normal with 2 sigma = 3 %,
clipped at 3 %; the total, 2 sigma = 10 %; the track's rotation, sd 0.25 % of travel; the worst over the knob's travel and five
contexts of the stack's response against the nominal; the knob shift is how far a nominal knob must move to match the drawn module):

| shaft | worst dB: p50 / p95 / max | knob shift: p50 / p95 / max |
|---|---|---|
| HÖHEN | 0.80 / 1.62 / 2.67 | 0.15 / 0.20 / 0.26 |
| MITTEN | 0.51 / 1.05 / 2.00 | 0.31 / 0.74 / 1.31 |
| TIEFEN stack | 0.66 / 1.54 / 3.02 | 0.20 / 0.46 / 0.76 |
| TIEFEN shelf (Rb and Rc drawn together) | 0.19 / 0.43 / 0.79 | 0.2 / 0.3 / 0.6 (0.1 grid) |
| DURCHHANG (Sag 0.5-10; a divider, the total cancels) | 0.29 / 0.70 / 1.30 | 0.29 / 0.40 / 0.48 |

Below Sag 0.5 (the track's first 5 %, frac 0.011-0.10) a dB error is a ratio of tiny tails, so it is judged as the fraction's absolute error: p95 0.016, at most 0.027 (of 1).

Where the spread comes from (500 draws each): conformity and rotation alone give HÖHEN 1.49 dB / 0.20, MITTEN 0.52 / 0.26, the
TIEFEN stack 1.37 / 0.15 (p95 dB / knob shift); the total alone 0.96 / 0.00, 0.79 / 0.68, 0.80 / 0.39. The worst dB sits near each
knob's 0, where a quarter-percent rotation error is a large share of a few hundred ohms; the knob shift, which is what a player hears
as "this amp's 5 is my 5.3", stays at or under a third of a number except MITTEN, whose 2.5k rheostat carries the total's 10 % straight
into its level.

The digital pots before, by the same Monte Carlo (their data sheets' totals, perfectly linear tracks, 1000 draws): HÖHEN and MITTEN on
the MCP41HV51 (+/-20 %) 2.04 dB / 0.00 and 1.66 dB / 1.17 knob numbers, the shelf (two MCP41HV51-104) 0.76 dB / 0.6, so the modules
at +/-10 % are tighter there; the TIEFEN stack on the calibrated AD5293 (+/-1 %) 0.07 dB / 0.04 and DURCHHANG (a ratio, exact) 0.01 dB,
so those two are looser as modules (1.54 dB / 0.46 and 0.70 dB / 0.40) and within what any passive amp's pots give.

**As built against the digital pots.** Removing the wipers is the only change at the law's own resistances: MITTEN 0 is 2 ohm instead
of 37.5 (up to 0.72 dB in the stack's response there, back onto the law), TIEFEN 0 is 2 ohm instead of 120 (0.35 dB), HÖHEN 0.01 dB.
The engine against ngspice on rhythm.py's netlist (hardware/verify/tone_pots_ac.py, octave bands 125 Hz - 4 kHz):

Engine against ngspice: 225 settings (each knob at 0 / 2.5 / 5 / 7.5 / 10, the other two at the reference and at their ends, in the
clean (Volume 5, Master 7.8), crunch (7.5 / 7.5) and lead (Master 9.5, Drive 8.876) contexts), worst band 0.016 dB (limit 0.15) for
each of HÖHEN, MITTEN and TIEFEN. The change against the engine before (the digital pots), worst band by cause:

| cause | worst change | where |
|---|---|---|
| MITTEN 0: 2 ohm instead of the wipers' 37.5 | 2.67 dB | clean, Middle 0 with Bass 0 (the two at their bottoms, where 37.5 + 120 ohm was most of the leg) |
| TIEFEN 0: 2 ohm instead of the AD5293's 120 | 1.96 dB | lead, Bass 0 with Middle 2.5 (208 ohm) |
| the shelf's boost law u^1.5 (and the cut's linear term gone) | 0.79 dB at Bass 7.5, 0.47 dB at 2.5, 0.16 dB at 5, 0.02 dB at 10 | the designed change (the cliff fix) |
| everything else (HÖHEN's 37.5 ohm wiper; MITTEN's elsewhere) | 0.09 dB | |

The first two put the bottom of each law back where the law (and v0.4.1's passive stack) had it.

**Noise** (hardware/verify/tone_pots_noise.py: ngspice .noise, every resistor's thermal noise and each op-amp's input noise, against
the netlist before the change):

| setting | noise dBV / dBV(A), before -> after | G_total dB, before -> after | SNR change dB (A) |
|---|---|---|---|
| clean | -54.91 / -56.66 -> -54.91 / -56.66 | 34.19 -> 34.20 | +0.01 (+0.01) |
| clean, Treble 0 | -55.10 / -56.83 -> -55.10 / -56.83 | 33.82 -> 33.83 | +0.01 (+0.01) |
| clean, Treble 10 | -54.04 / -55.85 -> -54.04 / -55.85 | 36.81 -> 36.81 | +0.01 (+0.01) |
| clean, Middle 0 | -55.07 / -56.81 -> -55.07 / -56.82 | 25.86 -> 25.58 | -0.27 (-0.27) |
| clean, Middle 10 | -54.83 / -56.58 -> -54.83 / -56.58 | 36.18 -> 36.18 | +0.01 (+0.01) |
| clean, Bass 0 | -55.49 / -57.09 -> -55.49 / -57.09 | 31.12 -> 30.92 | -0.21 (-0.21) |
| clean, Bass 7.5 | -54.17 / -56.04 -> -54.29 / -56.06 | 36.31 -> 35.86 | -0.33 (-0.43) |
| clean, Bass 10 | -53.83 / -56.06 -> -53.83 / -56.06 | 36.91 -> 36.92 | +0.01 (+0.01) |
| crunch | -53.96 / -55.80 -> -53.96 / -55.80 | 41.90 -> 41.90 | +0.01 (+0.01) |
| crunch, Bass 10 | -53.16 / -55.31 -> -53.16 / -55.31 | 44.50 -> 44.51 | +0.01 (+0.01) |
| lead | -47.40 / -48.12 -> -47.39 / -48.12 | 52.82 -> 52.83 | +0.00 (+0.00) |
| lead, Bass 10 | -46.48 / -47.58 -> -46.48 / -47.58 | 55.25 -> 55.26 | +0.00 (+0.00) |
| lead, Middle 0 | -49.35 / -50.53 -> -49.39 / -50.58 | 44.15 -> 43.86 | -0.26 (-0.24) |

The hiss at the speaker is unchanged to 0.12 dB (the wipers were never a noise source of note). SNR (the small-signal gain over
125 Hz - 4 kHz less the hiss) moves only with the gain the laws set: at most -0.43 dB(A), at Bass 7.5 where the new boost law lifts
less.

**amp-sanity, the knobs** (quarters, cliffs, tone; tier full; 132 checks, 4 FAIL, all DURCHHANG's quarters):

| knob | tone: shape 0 -> 10, by quarter (strongest share), before -> after | cliffs (worst per-unit LU / shape) | quarters (halves, measured worst) |
|---|---|---|---|
| HÖHEN | 6.5 dB, 1.5 / 1.7 / 1.8 / 1.8 (28 %) -> the same | PASS (seven contexts); at most 1.0 LU, 1.0 dB shape per unit | PASS every context; worst half 56.9 % (clean, Master 3) |
| MITTEN | 7.4 dB, 1.7 / 1.6 / 2.5 / 1.6 (34 %) -> 7.9 dB, 2.1 / 1.6 / 2.5 / 1.6 (32 %) | PASS; at most 1.2 LU, 1.1 dB | PASS every context; worst half 56.5 % (lead, Master 9.5) |
| TIEFEN | 12.1 dB, 2.6 / 3.5 / 3.2 / 3.2 (29 %) -> 12.2 dB, 3.0 / 3.3 / 2.7 / 3.7 (31 %) | PASS; at most 0.7 LU (clean, Master 3), 1.6 dB | PASS every context; worst half 54.1 % (lead) |
| DURCHHANG | (not a tone knob) | PASS; at most 0.5 LU, 0.2 dB | FAIL: dead quarters at all four supply contexts (below) |

**The Bass cliff, fixed.** Clean, Master 3, Bass in half steps (the cliffs test's loudness, LU per knob unit): before, 0.62 / 1.16 /
0.88 at 4-5 / 4.5-5.5 / 5-6 against a median of 0.06 (19 x); after, 0.46 / 0.67 / 0.49 / 0.50 / 0.55 over 3.5-6.5, spread across the
knob's middle, and the cliffs test passes.

**DURCHHANG's quarters fail, as before.** At Master 10 / Volume 6 and 7, Master 7.8 and Drive 8.876 the quarters read dead (shape
0.1-0.4 dB, squash 0.4-0.6, comp6 0.4-0.8, sustain 0.1-0.5 per quarter). These rows are identical, digit for digit, to the run
of 2026-12-12 on the digital pot: the module reproduces the same (Sag / 10)^0.75 tail, so it neither causes nor fixes them. Sag's
strength is the supply's and the tail's range, not the pot's taper: open.

**History.** v0.5 (2026-12-03) made these controls digital pots that the MCU set on the same laws (2 x MCP41HV51-503 for HÖHEN,
2 x MCP41HV51-502 for MITTEN, an AD5293-20 for TIEFEN, two MCP41HV51-104 for the shelf, one for DURCHHANG), after a passive search on
the Alps catalogue tapers with one shaping resistor failed (uh20-helpers/round12: MITTEN on A2K failed its first quarter, TIEFEN on
A25K with 33k across failed the lead's THD 2.5 -> 3.5, no 25k HÖHEN network was even). The P11's specific taper is what that search
lacked: the track itself is made to the law.

### Every potentiometer is 100k or less

So that any pot can be an MCP41HV51 digital pot (36 V; 5k, 10k, 50k or 100k), for presets in a production unit. (2026-12-13:
no digital pots ship; the tone and Sag controls are plain pot modules, "The tone pots as built".) Each network that had larger pots is the
original scaled by 1/10 in resistance and 10 in capacitance, driven by a DC-coupled rail-to-rail op-amp follower on the 18 V supply
(OPA2197 class) through the original source resistance / 10, so its transfer function is unchanged.

| network | original pots | now |
|---|---|---|
| rhythm stack + Volume + Clip LED branch | 250k / 250k / 25k, 1M, 470k | 25k / 25k / 2.5k, 100k (2026-12-14: 29.4k into a 71.3k P11A module), 47k |
| rhythm into Master | 1M | 100k (2026-12-14: 29.4k into a 71.3k P11A module, 100.7k) |
| Drive (v0.3) | | 100k |
| Sag (v0.3) | 0-2.7 ohm power rheostat per rail, carrying the supply current | 100k linear, dual gang, setting an active rheostat per rail (above); it carries under a microamp and floats on the controller's isolated +/-12 V |
| Sag (v0.3.1) | | 100k linear, a divider on the rectified speaker-current signal (v0.3.1 section); the active rheostat is not built |
| Clip (v0.5) | 47k reverse-log + 100k gang (v0.2-v0.4.1) | 100k audio, in the drive stage's feedback |
| Sag (v0.5) | | 100k linear, a divider on the rectified speaker-current signal |
| crunch bass trim (round 9; v0.5 final) | 1M digital pot (an X9C105, which does not exist: the X9C family stops at 100k) | two 100k digital pots on one code, behind a follower and in a replica (below) |
| v0.2 lead Drive (removed) | 1M | 100k |
| v0.2 lead stack + Master (removed) | 220k / 1M / 22k, 1M | 22k / 100k / 2.2k, 100k |

**The crunch's bass trim (v0.5 final; 2026-12-15: superseded by (B), the unscaled trim on two P11S modules, "Made-to-order trims").** Its r runs from 0 to 1M into Q2's 100k gate leak. Scaling only the trim would load the Volume
wiper at a tenth of the impedance; scaling the whole stack with it would need a 250 ohm Middle pot. So an OPA2134 follower (2026-12-14: an OPA2197,
"LAUT and SUMME on plain pots"; on the +/-15 V rails: the wiper sits at 0 V) takes the wiper to the trim scaled 1/10: 150 nF in parallel with 2.05 uF through a 100k digital
pot (r/10) into a 10k gate leak. The follower's input is high impedance, so the wiper keeps the original's load with a replica: 100k,
then 15 nF in parallel with 205 nF and r to ground. The replica's r is grounded, so it can be a second 100k pot on the same code
multiplied by 10: the other OPA2134 half follows the node into a 100 / 900 ohm divider (0.1%), and the pot runs from the divider's tap
back to the node, 10 x (pot + 90 ohms). Both pots are MCP41HV51s in rheostat mode with a 75 ohm wiper, so r starts at 750 ohms (it
was 40), and the replica's r is 900 ohms more than the trim's. Parts: one OPA2134, two pots, four capacitors, four resistors, against
one 1M pot, two capacitors and a resistor. A fixed replica (100k with 220 nF) does not work: up to 4.8 dB at 40 Hz from Volume 7.

Against the 1M network (the engine before and after, `uh20-helpers/round11/trimcmp.py`): the trim's depth (82 Hz against 330 Hz,
-40 dBFS sines) within 0.035 dB at every Volume and Drive tried, 0.004 dB at the Full 20s crunch (Volume 7.5, Master 7.5); levels on
the four real DIs within 0.05 dB (the 750 ohm floor: -0.04 dB at the clean); waveform residuals -41 to -46 dB.

Checks:
- The v0.2 lead networks were identical in ngspice AC (0.0000 dB difference, 30 Hz - 20 kHz; the script left with the channel).
- Rhythm, scaled against unscaled: the same fit to the studio tone (1.39 dB rms); level and distortion curves within 0.1 dB and 1%;
  -53 dB waveform residual clean. At Clip 6 it is -36 dB, because the LEDs now carry ten times the current at the same voltage (about
  0.1 V of knee shift).
- The lead keeps its level and distortion curves within 0.4 dB and 1.5%.

### Verified against ngspice

`spice/rhythm.py` writes the rhythm channel and power section with the scaled networks, the followers, the LEDs, the long-tailed pair and
the LM3886 as a rail-limited gain block, and (v0.3) the Drive stage. `hardware/verify/` holds the harnesses.
- Rhythm, 220 Hz at 20 mV-0.3 V, Clip 0 and 6: every node within 0.03 dB of ngspice; waveforms -49 to -58 dB residual.
- Rhythm small-signal response, 50 Hz - 16 kHz: within 0.35 dB.
- Lead preamp: within 0.23 dB small-signal; -25 to -59 dB residual on waveforms.
- (VOID at Sag 3-10, 2026-12-17, R120: the active element's power-up ran on the ideal +/-12 V stand-in) Sag: the active rheostat against the power rheostat on the real supply (`spice/sag.py compare`): rails within 4 mV at Sag 3-10 (43 mV
  at Sag 0, the relay's contacts), speaker -82 to -117 dB residual (table above).

The JSFX in `jsfx/` is the earlier v0.1 model (two channels, behavioural gain stages, tanh power stage) with the exact LED solve. The plugin is the
reference.
