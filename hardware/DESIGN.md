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

## v0.5 final: knobs clearly audible (Drive's pot law, the Bass shelf) (2026-12-01)

The per-knob table (every knob, every quarter, in CLEAN, CRUNCH (Volume 7, Master 7.5), LEAD and HOT (the lead at Master 9.5)) found
two knobs that broke Clay's rule (every quarter at least 1 dB on some perceptual measure; no half carrying more than about 60%).

### ANTRIEB: the pot's law

On a fine grid of the circuit's own position d:
- The sound changes almost linearly over d 0..5, where the digital pot blends the Drive stage in (clean PDL -4.9 to +0.4).
- Over d 5..10 it changes only +1.1 dB PDL, +2.5 THD soft and +2.2 THD hard. The stage, Q2, Q3 and the pair already read about
  -10 dB THD at -6 dBFS, and the limiter holds the stage's input.
- Removing the threshold's tracking altogether (the third gang) changed 5 -> 7.5 by under 0.1 dB.
- The quarter 5 -> 7.5 moved PDL 0.3-0.4 dB in every context, and 0 -> 5 carried 83% of clean PDL.

So the knob gets a pot law: d = 0.45 x + B (e^(0.45 x) - 1), B set so that x = 10 is d = 10 (smooth, no kink). Knob 2.5 / 5 / 7.5
is d 1.25 / 2.77 / 5.12.
- The engine applies it in setParams, so every internal law (the blend, the limiter's gangs, DOP, the trims, the Clip calibration,
  the ONSET table) stays in d and keeps its calibration.
- rhythm.py applies it in netlist(). uh20_onset builds the table on the d grid (driveKnobFor), and the tests name d.
- The switch stays at the knob's 0.05.

A steeper first try (0.55 x + B (e^x - 1)) spread PDL as well, but put d 6.6..10 into the last knob unit. Its small-signal gain
there jumped 3.2 dB at the crunch, against 0.75 dB for the unit before: amp-sanity's cliffs rule. The gain over d 5..6 is nearly
flat (the blend's end, before DOP) and rises again past it. The law was chosen by a search over (A, c) on the measured curves
(round11/lawsearch.py) for:
- every quarter's PDL >= 1 dB, or soft THD >= 2 dB, in CLEAN, CRUNCH and HOT;
- the first half <= 60%;
- no step failing cliff_local (over 1 dB, 2.5x the median and 1.8x its neighbours).

The chosen law's largest unit steps are 2.40 dB (crunch, 9 -> 10; median 1.07) and 2.02 dB (clean).

Renumbering, the same circuit and so the same sound: the old Drive 2 / 3 / 5 / 6 / 8 / 9 / 10 is knob 3.82 / 5.31 / 7.41 / 8.13 /
9.22 / 9.64 / 10. The spec's contexts were renumbered to keep testing the same sounds.

Quarters, PDL / level-matched shape max:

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

With the suite settled on 2026-12-02 (the lead's merged-move ruling: where an odd block size merges moves, those windows are judged by HF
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

Two placements were built and measured (the coordinator's ruling):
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

**Monotonic in band (the coordinator's review of the table).** The first values, 33 nF across a 0-30k boost element (and 47 nF / 0-100k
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

**Clip by halves** (Clay's ruling: a character knob is judged by halves, 0-5 and 5-10; each must be audible, by the difference R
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
    toward the centre of the suite's real-DI window (the mean over Clay's four DIs), within the puzzle phrase's ±0.3 dB.
  - Fitted residual <= 0.08 dB. The square keeps Clip 5's amount: with share^1, Clip 5 read 1.6-2.1 dB less pdl than Clip 0.
  - The base hold gains TR_H = 0.452 dB per SUMME unit above 7.84: at Master 9.5, round 10c's law held 0.75 dB too much (puzzle
    delta -0.71), and the four-DI mean sat 0.04 dB inside its window.
  - The makeup, in the jacks' gang after the power section, is -1.0 x the bias's hold plus (0.122 + 0.093 ln(onset) - 0.122
    (SUMME - 7.84) + 1.031 ANTRIEB / 10) x fade x share^2, plus PX_H = -0.625 dB per SUMME unit above 7.84 on the base makeup.
    Minimax-fitted on Clay's four DIs: the mean within 0.23 LU at every step, each DI within 0.77 LU (0.77 of the limits).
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
    there is the suite's default R (descriptors over 0-10; the coordinator's ruling); the other nine pass R+desc too.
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
(about 17% at half) with a taper-shaping resistor, still 0.6 of the stack at 10, from a fine scan of shape against the pot's fraction.
Every quarter at every context now moves 0.9-2.0 dB (lead Master 9.5's 0.9 against its 0.5 floor). The reference clean tone keeps
its circuit position at Bass 5.124 (v0.4.1's Bass 5; the plug-in shows 5.1).

**The reference builds.**
- The 8x general-solver build (UH20_REFERENCE, test-only) kept the LEDs' per-sample solve after the engine moved to ADAA
  (6bac2b7), so it missed every Clip golden by 31.5 dB (CI's mystery). It now runs the same ADAA: a discretisation, not a solver.
- The 32x ground truth (UH20_OS=32: the suite's cli_32x and the reference set) runs the exact per-sample diode solve
  (UH20_LED_EXACT), as ruled. It had silently run the ADAA too.

## v0.5, round 10c: Clip calibrated on Clay's anchor (2026-11-30)

Clay's anchor (from the Hanwell, blind and loudness-matched): Clip 10 sounds like the same amount of distortion as Clip 0 when the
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
- **Result** (Clay's four DIs, 20 s each; the puzzle phrase for pdl): the mean loudness within 0.25 LU of Clip 0 at Clip 2.5, 5,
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

Clay's brief for the lead: the Studio Pre's glassy crunch at higher gain, keeping the clean's pristine, singing quality. The suite's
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
only by so much, however hard you play, and the Drive knob raises the gain into it. That is a limiter (the coordinator's ruling: a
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
limits move toward Full 20s itself at Master 10, the coordinator's ruling: Master is power-section drive); the tail against the
point's own sustain; Drive 8 between fresh_crunch and slo_punch54 in THD and sustain; Drive 10 / Master 9.5 within slo_punch54's
ceiling.

## v0.5, round 8: gain staging, the Studio Pre crunch, and the alias fix (2026-11-29)

- **Round 8 (Clay's gain-staging ruling).** The Q2 -> Q3 pad's bottom leg became 1k plus a 100k digital pot that the MCU sets from the
  Volume and Drive pots' second gangs (6.8k at rest, so the clean defaults stay as they were). The Drive stage's divider and bypass
  were retuned for a singing lead at ANTRIEB 8 (later superseded by round 9).
- **Round 8b/8c.** A smooth pad law (C1 ease past 5); with the Drive stage in, Volume above 5 takes the pad below its rest (the
  stacked-gain pad: Drive 10 + Volume 10 between-note hiss -5.5 -> -23.7 dB re the playing). Round 9 sets that term at 1.8 dB per unit.
- **Round 8d (Clay's redirect: the Studio Pre itself).** The crunch is the circuit at Volume 7.5 / Master 7.5 with the pad at rest:
  within 2 dB of TONEX 'UH Full 20s' THD at -36..-6 dBFS and 0.7 dB of its compression. Round 8's Volume pad term (for a withdrawn
  JTM45 crunch target) is gone.
- **alias_music.** Clay's DIs against the 32x build found the Clip stage's high-gain makeup ((G / G0)^(0.09 ln(0.5 / onset)), up to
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
together. Q3's memoryless table and its ADAA had to go (a stage with memory); Q3 is solved like the others. Q1's gate also gets the
netlist's 1M leak.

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
- ref is drain 1 through 1M / 1 uF (0.16 Hz; round 7c: 10M / 1 uF, 10 s, below); drain 2 and ref are each buffered by an OPA2197 follower on the 18 V supply (drain 2
  stays within 2.9-15 V, nowhere near their rails, so the engine treats them as ideal);
- in band that is drain 2 alone, as before (round 6's 1u / 47k stays on drain 2 as its load); at DC it is the pair's differential output;
- the feedback's 4.7k returns through 3.3 uF (round 7c: 1.5 uF, below): unity gain at DC, full feedback from 10.3 Hz up (the LM3886 datasheet's own kind of
  corner). At the speaker it is -0.02 dB at 82 Hz and -0.2 dB at 41 Hz, and it doubles as a subsonic filter (closed loop -6 dB at
  10 Hz, -15 dB at 2 Hz).

Nothing AC-couples the loop, so the speaker's held DC is the pair's mismatch alone. In ngspice the loop gain (voltage injection in the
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
  costs 41 Hz. **1.5 uF** (the coordinator's ruling): at the speaker -0.06 dB at 41 Hz against 3.3 uF, nothing above 60 Hz.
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
- **The Clip stage's input coupling 2.2 uF (0.72 Hz; it was 10 uF, 0.16 Hz).** With Clip 10 at high gain the 10 uF stored the LEDs'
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

Clay's Clip spec: "hold the amount of apparent distortion fixed while changing the mix of how you get it". Gain sets how much; Clip
sets what kind, from the JFET stages' soft squash at 0 to asymmetric LED clipping at 10. This replaces the round-3 Clip (a drive stage
at Q3's gate whose LED overdrive tracked the medium-pick level at every gain, so it added distortion even at clean settings: +9.6 dB
of perceived distortion at the defaults). Measured with the amp-sanity suite's new `clip_character` check, which judges "apparent
distortion" with a perceptual model (Rnonlin, Tan, Moore, Zacharov & Mattila 2004, as `pdl_db`; studio-tools/amp-sanity/perceptual.py).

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
went under the suite's floor in every quarter). Brown-out at Sag 10: -6.3 dB at Master 10, -3.7 dB at Master 6.5 (Clay accepted about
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
- **POWER_OS stays 1 (v0.5 final, the coordinator's ruling after the independent review).** On sustained high tones the power section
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
- **Level hold** (the second gang, added after the first cut's +9 dB at clean settings: Clay's knobs change character, not volume).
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
- **Power-up.** The empty reservoirs charge through the elements: without help the FET takes 190-260 W for a few milliseconds (1.2-1.8 J
  in all). A standard soft-start, 47 ohm (10 W) in series with the primary shorted by a relay after 0.5 s, cuts that to 31-54 W
  (`spice/sag.py startup`). Once the relay closes it is out of the circuit.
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

### Every potentiometer is 100k or less

So that production units can recall presets with MCP41HV51 digital pots (36 V, 100k max). Each network that had larger pots is the
original scaled by 1/10 in resistance and 10 in capacitance, driven by a DC-coupled rail-to-rail op-amp follower on the 18 V supply
(OPA2197 class) through the original source resistance / 10, so its transfer function is unchanged.

| network | original pots | now |
|---|---|---|
| rhythm stack + Volume + Clip LED branch | 250k / 250k / 25k, 1M, 470k | 25k / 25k / 2.5k, 100k, 47k |
| rhythm into Master | 1M | 100k |
| Drive (v0.3) | | 100k |
| Sag (v0.3) | 0-2.7 ohm power rheostat per rail, carrying the supply current | 100k linear, dual gang, setting an active rheostat per rail (above); it carries under a microamp and floats on the controller's isolated +/-12 V |
| Sag (v0.3.1) | | 100k linear, a divider on the rectified speaker-current signal (v0.3.1 section); the active rheostat is not built |
| Clip (v0.5) | 47k reverse-log + 100k gang (v0.2-v0.4.1) | 100k audio, in the drive stage's feedback |
| Sag (v0.5) | | 100k linear, a divider on the rectified speaker-current signal |
| crunch bass trim (round 9; v0.5 final) | 1M digital pot (an X9C105, which does not exist: the X9C family stops at 100k) | two 100k digital pots on one code, behind a follower and in a replica (below) |
| v0.2 lead Drive (removed) | 1M | 100k |
| v0.2 lead stack + Master (removed) | 220k / 1M / 22k, 1M | 22k / 100k / 2.2k, 100k |

**The crunch's bass trim (v0.5 final).** Its r runs from 0 to 1M into Q2's 100k gate leak. Scaling only the trim would load the Volume
wiper at a tenth of the impedance; scaling the whole stack with it would need a 250 ohm Middle pot. So an OPA2134 follower (on the
+/-15 V rails: the wiper sits at 0 V) takes the wiper to the trim scaled 1/10: 150 nF in parallel with 2.05 uF through a 100k digital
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
- Sag: the active rheostat against the power rheostat on the real supply (`spice/sag.py compare`): rails within 4 mV at Sag 3-10 (43 mV
  at Sag 0, the relay's contacts), speaker -82 to -117 dB residual (table above).

The JSFX in `jsfx/` is the earlier v0.1 model (two channels, behavioural gain stages, tanh power stage) with the exact LED solve. The plugin is the
reference.
