# Unterholz UH-20

![The UH-20 panel](docs/screenshot.png)

**A JFET guitar amp, published as an open circuit and as a plugin that simulates that circuit.**

**[Play it in your browser](https://clayshentrup.github.io/unterholz-uh20/#play)** · **[Listen to samples](https://clayshentrup.github.io/unterholz-uh20/#samples)** · **[Download for Mac or Windows](https://github.com/ClayShentrup/unterholz-uh20/releases/latest)**: `Unterholz-UH-20.pkg` (Mac) or `Unterholz-UH-20-Setup.exe` (Windows). VST3, AU, CLAP and a standalone app.

The UH-20 is one amp with one character. At its reference settings it is a studio-preamp-style clean tone: glassy, with a sweet second harmonic that grows smoothly as you dig in. One knob, **ANTRIEB** (drive), switches in another J201 gain stage ahead of the tone stack, behind a JFET limiter, and takes the same amp from edge of breakup through crunch to a sustaining, singing lead that stays clear: more ANTRIEB means more sustain, not more fizz.

The preamp feeds a class AB power section: a J201 long-tailed pair driving an LM3886, with global feedback (Presence lives in that feedback network) and Sag, which gives the pair's supply a source impedance, so its rails droop as you dig in and recover as you ease off. The output is either an analog cab simulation (REC) or the bare amp (AMP).

The goal is a real, buildable amp made of ordinary parts: JFETs, an LM3886, op-amps for the cab simulator, LEDs, resistors, capacitors and pots. The plugin is a simulation of exactly that circuit, so you can hear and play the design before building it.

## Download

Get the latest build from **[Releases](https://github.com/ClayShentrup/unterholz-uh20/releases/latest)**:

| Platform | Formats |
|---|---|
| macOS (Apple Silicon + Intel) | `Unterholz-UH-20.pkg` installer (VST3, AU, CLAP, standalone app), or the same in `Unterholz-UH-20-macOS.zip` |
| Windows (64-bit) | `Unterholz-UH-20-Setup.exe` installer (VST3, CLAP, standalone app), or the same in `Unterholz-UH-20-Windows.zip` |

On macOS you can also install with Homebrew:

```bash
brew tap clayshentrup/tap
brew trust clayshentrup/tap
brew install --cask unterholz-uh20
```

The installer package asks for your Mac password.

The macOS builds are not notarized yet; `INSTALL.txt` in the download explains the one-time step.

[`jsfx/Unterholz UH-20.jsfx`](jsfx/) is the earlier v0.1 model for REAPER (two channels, behavioural gain stages and power stage, with the exact LED solve). The plugin is the circuit simulation and the reference.

## Play it in your browser

**[clayshentrup.github.io/unterholz-uh20/#play](https://clayshentrup.github.io/unterholz-uh20/#play)**, on the main page: the amp itself, not a recording of it. The engine ([`source/dsp`](source/dsp)) is compiled to WebAssembly unchanged and runs in an AudioWorklet, so the panel's knobs and switches (names, ranges and defaults as in the plugin) change the sound live. The input is a dry guitar recording from the picker or your own guitar through an audio interface (headphones, please). The knob settings live in the address, so a sound can be shared as a link.

- **Build.** `tools/build_web.sh` compiles [`web/uh20_web.cpp`](web/uh20_web.cpp) (the C API: `amp_create(sampleRate)`, `amp_set_param(amp, id, value)`, `amp_process(amp, in, outL, outR, n)`, plus `amp_snapshot` / `amp_restore` for buffered playback) with Emscripten at -O3, no fast-math, into `docs/play/uh20.wasm`, and records a hash of the sources in `docs/play/build.json`; CI checks it.
- **Parity.** `node tools/web_parity.mjs --in guitar.wav` renders seven settings ([`web/parity.json`](web/parity.json)) through the WebAssembly engine and through `uh20_cli`. Against the same source built with `-ffp-contract=off` (`--limit -140`) they agree to the float output's rounding, about -146 dB relative to the peak or better. Against the shipping arm64 build the limit is -100 dB: there the compiler fuses multiply-adds, which WebAssembly can't, and with every knob at 10 the circuit's gain carries those last-bit differences to about -103 dB. CI runs both.
- **The audio thread and buffered playback.** `node tools/worklet_test.mjs` runs the player's AudioWorklet in Node with a simulated clock: knob changes reach the engine within 100 ms at up to 95% load, and buffered playback (for devices too slow for real time: the engine renders ahead in a Web Worker and a knob change re-renders from the playhead) matches real time sample for sample. CI runs it.
- **Level.** The player uses the plugin's own output level (trim 0 dB): since v0.4.1 the output is calibrated so the defaults peak about 7.5 dB under full scale and the hottest settings stay under 0 dBFS, which a browser needs (it clips above it).
- **The panel.** The player in [`docs/play/player/`](docs/play/player) is shared with the other amps; this amp's parameters, labels and the panel details it doesn't draw (English names under the German ones, the REC / AMP pair, the orange pointers) are in [`docs/play/amp.js`](docs/play/amp.js), and the plugin's flat light look is [`docs/play/uh20.css`](docs/play/uh20.css). The old `/play/` address redirects to the main page with its settings.

## Samples

**[Listen to them in your browser](https://clayshentrup.github.io/unterholz-uh20/#samples)**, one player per sample, or open any file below. Each file is level-matched to -18 LUFS with only a peak limiter (no compression), except the two SAG series (17-20, 21-23): each shares the gain of its Sag 0 file, so Sag's squeeze is audible. The intended offsets are in [`docs/samples/levels.json`](docs/samples/levels.json).

One guitar part, the lead from Broken Ladder's *the puzzle remains* (a Gretsch Duo Jet, recorded straight in), through the UH-20 at 26 settings, with the REC (analog cab) output. No compression after the amp: only the level matching and peak limiter above. Each file is named by its knobs (v0.5's numbers) and by what it measures (distortion of a medium pick: under 5% Clean, 5-15% Edge of breakup, 15-30% Crunch, over that Heavy crunch, or Lead with ANTRIEB on). The first is the setting on the record (the plug-in's defaults); 05-10 sweep ANTRIEB from 0 to 10 with Clip off, and 11-16 repeat the sweep at Clip 10.

| | Settings |
|---|---|
| 01 | [Clean - volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8 (the reference clean tone, as on the puzzle remains)](docs/samples/01%20Clean%20-%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8%20%28the%20reference%20clean%20tone%2C%20as%20on%20the%20puzzle%20remains%29.opus) |
| 02 | [Clean - volume 4, treble 6, middle 6.3, bass 4.9, presence 5, master 7.8, bright](docs/samples/02%20Clean%20-%20volume%204%2C%20treble%206%2C%20middle%206.3%2C%20bass%204.9%2C%20presence%205%2C%20master%207.8%2C%20bright.opus) |
| 03 | [Edge of breakup - volume 8, treble 5, middle 7.5, bass 4.9, presence 5, master 8.7](docs/samples/03%20Edge%20of%20breakup%20-%20volume%208%2C%20treble%205%2C%20middle%207.5%2C%20bass%204.9%2C%20presence%205%2C%20master%208.7.opus) |
| 04 | [Heavy crunch - sag 7, volume 9, treble 5, middle 7.5, bass 4.9, presence 5, master 9](docs/samples/04%20Heavy%20crunch%20-%20sag%207%2C%20volume%209%2C%20treble%205%2C%20middle%207.5%2C%20bass%204.9%2C%20presence%205%2C%20master%209.opus) |
| 05 | [Clean - drive 0, clip 0, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/05%20Clean%20-%20drive%200%2C%20clip%200%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 06 | [Clean - drive 2, clip 0, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/06%20Clean%20-%20drive%202%2C%20clip%200%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 07 | [Clean - drive 4, clip 0, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/07%20Clean%20-%20drive%204%2C%20clip%200%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 08 | [Clean - drive 6, clip 0, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/08%20Clean%20-%20drive%206%2C%20clip%200%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 09 | [Edge of breakup - drive 8, clip 0, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/09%20Edge%20of%20breakup%20-%20drive%208%2C%20clip%200%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 10 | [Crunch - drive 10, clip 0, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/10%20Crunch%20-%20drive%2010%2C%20clip%200%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 11 | [Clean - drive 0, clip 10, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/11%20Clean%20-%20drive%200%2C%20clip%2010%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 12 | [Clean - drive 2, clip 10, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/12%20Clean%20-%20drive%202%2C%20clip%2010%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 13 | [Clean - drive 4, clip 10, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/13%20Clean%20-%20drive%204%2C%20clip%2010%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 14 | [Clean - drive 6, clip 10, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/14%20Clean%20-%20drive%206%2C%20clip%2010%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 15 | [Crunch - drive 8, clip 10, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/15%20Crunch%20-%20drive%208%2C%20clip%2010%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 16 | [Lead - drive 10, clip 10, volume 5, treble 5.1, middle 8.2, bass 5.1, presence 5, master 7.8](docs/samples/16%20Lead%20-%20drive%2010%2C%20clip%2010%2C%20volume%205%2C%20treble%205.1%2C%20middle%208.2%2C%20bass%205.1%2C%20presence%205%2C%20master%207.8.opus) |
| 17 | [Crunch, sag 0 - volume 8.3, treble 5, middle 7.5, bass 4.9, presence 5, master 9.6](docs/samples/17%20Crunch%2C%20sag%200%20-%20volume%208.3%2C%20treble%205%2C%20middle%207.5%2C%20bass%204.9%2C%20presence%205%2C%20master%209.6.opus) |
| 18 | [Crunch, sag 3 - volume 8.3, treble 5, middle 7.5, bass 4.9, presence 5, master 9.6](docs/samples/18%20Crunch%2C%20sag%203%20-%20volume%208.3%2C%20treble%205%2C%20middle%207.5%2C%20bass%204.9%2C%20presence%205%2C%20master%209.6.opus) |
| 19 | [Heavy crunch, sag 6 - volume 8.3, treble 5, middle 7.5, bass 4.9, presence 5, master 9.6](docs/samples/19%20Heavy%20crunch%2C%20sag%206%20-%20volume%208.3%2C%20treble%205%2C%20middle%207.5%2C%20bass%204.9%2C%20presence%205%2C%20master%209.6.opus) |
| 20 | [Heavy crunch, sag 10 - volume 8.3, treble 5, middle 7.5, bass 4.9, presence 5, master 9.6](docs/samples/20%20Heavy%20crunch%2C%20sag%2010%20-%20volume%208.3%2C%20treble%205%2C%20middle%207.5%2C%20bass%204.9%2C%20presence%205%2C%20master%209.6.opus) |
| 21 | [Edge of breakup, sag 0 - drive 9.64, clip 3, volume 5, treble 6, middle 6.3, bass 4.1, presence 5, master 9](docs/samples/21%20Edge%20of%20breakup%2C%20sag%200%20-%20drive%209.64%2C%20clip%203%2C%20volume%205%2C%20treble%206%2C%20middle%206.3%2C%20bass%204.1%2C%20presence%205%2C%20master%209.opus) |
| 22 | [Crunch, sag 5 - drive 9.64, clip 3, volume 5, treble 6, middle 6.3, bass 4.1, presence 5, master 9](docs/samples/22%20Crunch%2C%20sag%205%20-%20drive%209.64%2C%20clip%203%2C%20volume%205%2C%20treble%206%2C%20middle%206.3%2C%20bass%204.1%2C%20presence%205%2C%20master%209.opus) |
| 23 | [Lead, sag 10 - drive 9.64, clip 3, volume 5, treble 6, middle 6.3, bass 4.1, presence 5, master 9](docs/samples/23%20Lead%2C%20sag%2010%20-%20drive%209.64%2C%20clip%203%2C%20volume%205%2C%20treble%206%2C%20middle%206.3%2C%20bass%204.1%2C%20presence%205%2C%20master%209.opus) |
| 24 | [Clean - volume 4.5, treble 3, middle 5.2, bass 7.7, presence 2, master 7.8, shift](docs/samples/24%20Clean%20-%20volume%204.5%2C%20treble%203%2C%20middle%205.2%2C%20bass%207.7%2C%20presence%202%2C%20master%207.8%2C%20shift.opus) |
| 25 | [Clean - volume 4.5, treble 8, middle 4.1, bass 4.9, presence 7, master 7.8, bright](docs/samples/25%20Clean%20-%20volume%204.5%2C%20treble%208%2C%20middle%204.1%2C%20bass%204.9%2C%20presence%207%2C%20master%207.8%2C%20bright.opus) |
| 26 | [Crunch - drive 9.64, sag 4, volume 5, treble 4, middle 10, bass 3.4, presence 5, master 8.5](docs/samples/26%20Crunch%20-%20drive%209.64%2C%20sag%204%2C%20volume%205%2C%20treble%204%2C%20middle%2010%2C%20bass%203.4%2C%20presence%205%2C%20master%208.5.opus) |

## The knobs

Point at any control in the plugin and the strip at the bottom explains it.

| Knob | What it does to the sound | What it is in the circuit |
|---|---|---|
| **LAUT** (volume) | Preamp gain: clean up to about 5, edge of breakup at 6-7, crunch above; past 5 it also tightens the low end ahead of the gain stages, as the Studio Preamp's crunch does. | 100k log pot after the tone stack, feeding the second J201 gain stage through 15 nF in parallel with 205 nF and a 0-1M resistance (two 100k digital pots behind an op-amp follower; 0 at Volume 5 and below, all of it by 8, set by the head's MCU from the Volume pot's gang). |
| **ANTRIEB** (drive) | 0 = the clean amp; up to about 7.5 the Drive stage blends in, its low end in step with the clean's, so the tone fills out rather than thinning as it comes in; so just past 0 the amp is the clean amp; then the lead: a limiter ahead of the Drive stage holds how hard your picking drives it, so turning ANTRIEB up gives more sustain and compression, not more fizz. Drive 9.2 is a singing lead that still cleans up as a note decays; 10 sustains longest. (v0.5's pot law spreads the change evenly over the travel: v0.5 test builds' Drive 8 is 9.2 here.) | A JFET-VCR limiter (the 1176's form: a J201 as the shunt of a 390k / 10k divider, its gate fed half from its own drain, a x81.6 makeup amp, an averaging detector (50 ms) driving a control amp clamped between -2.5 and 0 V; its threshold set by the Drive pot's third gang) feeds a 100k log pot between 165k and 82k and a 47k gate stopper into a degenerated J201 stage (68k ‖ 1 nF drain, 6.2k source, its gate returned to +0.7 V so it idles near mid-supply); the bass trims ahead of it are shelves (3.3 nF with 270k and 330k across them, behind 1 µF), so the Drive path's lows stay in step with the clean path's; an inverter after it keeps the clean path's polarity. Digital pots, set by the head's MCU from the Drive pot, pan from Q1's follower to the Drive path over the first 7.4 of its rotation and ease the lead's level down over 8.1-10 (the pot's law: its circuit position is 0.45 x + B (e^(0.45 x) - 1) of the rotation x, so each quarter moves the sound about as much as the next); at 0 a switch takes the stage out. |
| **HÖHEN** (treble) | Top end; since the stack sits before the gain stages, more treble also drives them harder. Each quarter of the travel does about a quarter of its range; it does less once the stages after the stack clip, as on any amp built this way. | 25k audio pot (30% at half) and 2.5 nF of the Mark III-style tone stack. |
| **MITTEN** (middle) | Midrange body: low = scooped, high = fuller and pushier, spread evenly over the travel; since the mid pot is the stack's leg to ground, it also sets how hard the stack drives the stages after it. | The stock 2.5k mid pot at the foot of the stack, on an audio taper. |
| **TIEFEN** (bass) | Low end, spread over the whole travel (about 15 dB at 100 Hz); a bass shelf after the gain stages keeps it working at high gain; with high LAUT or ANTRIEB keep it in the lower half, or the lows get loose. As on any amp whose stack sits ahead of the gain, it does less once the stages after it clip. | 15k audio pot (about 15% at half) with the stack's 1 µF and 0.47 µF; ganged to it, a bass shelf between the last gain stage's follower and Master: an OPA2134 half behind a 15k / 10k divider, its feedback legs 15k and 10k each with an element of a dual 100k digital pot across 15 nF and 22 nF (both 0, flat, at the reference Bass; up to +5.3 and -5.9 dB at 100 Hz, rising or falling at every frequency from 63 to 500 Hz as the knob turns). |
| **PRÄSENZ** (presence) | Treble character, both ways from 5 (flat; v0.4.1's Presence 6): up toward 10 brighter and more cutting, down toward 0 smoother and darker, at every gain, since part of it works after the clipping. | A triple-gang pot (or three digital pots): gang A, the classic feedback presence (0.1 µF and the gang, 10k at 0 to 47 Ω at 10, across the 4.7k leg of the global feedback); gang B, an active treble shelf of up to ±6 dB around 2 kHz between the last gain stage and the Master (OPA2134 on ±15 V); gang C, the same shelf (±5 dB around 2.5 kHz, as a level-neutral tilt) in the REC output's cab simulator, so the line out follows Presence even where the power section clips. Flat at 5. |
| **CLIP** (LED clip) | A character knob: it changes how the amp distorts, not how much, and not how loud. Gain (LAUT, ANTRIEB, SUMME) sets how much distortion there is; at 0 it is all the JFET stages' soft squash, and turning Clip up hands the same amount over to asymmetric red-LED clipping, with the stages after the LEDs driven less hard to make up for it: a tighter, more square, more aggressive edge at the same level of dirt. It works in two steps you can hear: by about 5 the LEDs have taken over, and from there to 10 their edge turns lopsided (harder on one side of the wave, with more even harmonics), still at the same amount and level. At clean settings there is little distortion to hand over, so Clip does little there. It is the diode-clipping idea Marshall introduced in the JCM800 2205/2210 split-channel heads (1982) and carried into the Silver Jubilee 2555 (1987), which used LEDs. | At Q1's follower, ahead of the Drive stage and the tone stack: the two channels of a PGA2311 digitally set gain (0.5 dB steps) are the knob's two gangs, set by the head's microcontroller. One raises the signal into the LEDs (through 4.7k: two red LEDs in series one way, one the other), the other takes it back down. At 10 both are held back together by a few dB (set from Clay's own blind A/B, so Clip 10 sounds as distorted as Clip 0), and a third gang, a digital pot in the REC and AMP jacks' dividers, makes up the level after the power section, so Clip holds the loudness within a fraction of a dB on real playing. The controller sets them from the Clip knob and a table of where the stages after the LEDs begin to squash at each LAUT, ANTRIEB and SUMME (measured from the circuit), so at 10 the LEDs' knee sits just past that point. From Clip 2.5 a DAC also shifts both op-amps' reference by up to -0.8 V at 10 (more at low SUMME, less at high SUMME, none at clean settings), so the single LED conducts sooner than the pair: the lopsided second step. Its own hold and makeup keep the amount and level. 0 switches the stage out. |
| **DURCHHANG** (sag) | The supply gives way when you dig in, as a real one does: it droops within a few tens of milliseconds, stays down while you play hard and comes back within about 100 ms as you ease off. Earlier breakup, a harder pick against a softer body, and a longer tail, most where the power section works (high SUMME); 10 is a brown-out of about 6 dB; it never swells back; 0 = off. | A source impedance for the long-tailed pair's ±15 V rails: the speaker current (0.1 Ω sense, rectified, 2 ms) through a soft limiter (17 V tanh(50 Ω × i / 17 V)), scaled by the Sag pot (100k, x^0.75), is the droop; an ideal diode charges 1 µF through 33k when it must grow and 100k brings it back; the pair's regulators raise its tail rail by half the droop and lower its drain rail by 0.37 of that, so the pair's output stays at its resting voltage. |
| **SUMME** (master) | Level into the power section: 7.8 is the reference clean tone (v0.4.1's 6.5: v0.5 gives it a smooth law, 4 dB per step); higher adds power-amp crunch and compression. | 100k log pot between the last gain stage's follower and the J201 long-tailed pair that drives the LM3886. |

| Switch / setting | What it does to the sound | What it is in the circuit |
|---|---|---|
| **HELL** (bright) | Sparkle at low LAUT settings; it fades out as LAUT goes up. | 390 pF in series with 33k from the Volume pot's top to its wiper. |
| **TIEF** (bass shift) | Deeper, looser lows: about +4 dB at 60-120 Hz at clean, shelving off below the guitar's range. Strongest at clean and edge-of-breakup, subtle when the power section is saturated: like a Mesa-style Deep switch it works partly through the power amp's feedback, which fades once that section clips. | 22 µF added across the first J201's 1.5k source resistor, and a depth network (68k ‖ 10 nF) in series with the power section's 100k feedback resistor, so the power amp gets less feedback below about 230 Hz; a second contact puts 1.5 µF in series with the feedback's DC block, so the lift shelves off below about 40 Hz and the loop keeps its subsonic. |
| **REC / AMP** (output) | REC: an analog cabinet simulation, for recording straight in. AMP: no cabinet, for a real cabinet or your own impulse response. | The speaker voltage through a 1/20 divider; REC adds the active cab-sim filters (Sallen-Key high-pass, two band-passes, two Sallen-Key low-passes). |
| **EINGANG** (input) | How many volts a full-scale input means (default 1.6 V = 0 dBFS); raise it for a hot interface, lower it for a quiet one. | The plug-in's calibration of the input jack, not a part of the circuit. |
| **TRIM** (output trim) | Output level after the amp, ±24 dB. At 0 dB the REC and AMP jacks are read at 2.4 V = 0 dBFS: the defaults peak near -8 dBFS, the hottest settings just under 0. | The plug-in's output gain, not a part of the circuit. |

Marshall, JCM800 and Silver Jubilee are trademarks of Marshall Amplification plc, and Mark III is a Mesa/Boogie model. Unterholz is not affiliated with or endorsed by either company; the names only describe where circuit ideas come from.

## How it is made

The plugin simulates the circuit part by part, in volts ([`source/dsp/JfetKit.h`](source/dsp/JfetKit.h), [`source/dsp/UH20Engine.h`](source/dsp/UH20Engine.h)):

- every J201 is the vendor SPICE model, solved each sample together with its real source network, its drain load and gate conduction (Newton with the model's analytic slope; see [`hardware/DESIGN.md`](hardware/DESIGN.md) for how the solvers are held to the original general ones);
- tone stacks, volume and master pots, coupling and feedback networks are linear networks solved exactly;
- the LED clipper is solved exactly (Newton on its exact equation, checked against Lambert W): per sample in the 32x reference, and tabulated with its integral for the engine's anti-aliasing; its bias (the second half of Clip) shifts both op-amps' reference, as a DAC and level shifter do;
- the power section is a J201 long-tailed pair into an LM3886 (class AB) limited by its rails, with global feedback compensated by 220 pF on the pair's output (measured gain margin at least 10 dB at every setting), rails from a 60 Hz rectifier and reservoir capacitors, and the Sag circuit's source impedance on the pair's rails;
- it runs at 8x oversampling at 44.1/48 kHz (4x at 88.2/96 kHz, 2x at 176.4/192 kHz: the same internal rate) through polyphase IIR half-band filters ([Rootstock](https://github.com/ClayShentrup/rootstock); Kahles, Esqueda & Välimäki, JAES 2019): flat to 20 kHz, with 104 dB rejection of everything that would fold back onto 0-20 kHz. The Clip stage's op-amp rails and LEDs run with first-order antiderivative anti-aliasing over an exact table of their curve.

It is checked against ngspice on the same netlists ([`hardware/verify/`](hardware/verify/), [`hardware/spice/rhythm.py`](hardware/spice/rhythm.py)):

| | |
|---|---|
| preamp + power section, Drive 0, 220 Hz at 20 mV-0.3 V, Clip 0 (and 6, the v0.2-v0.4.1 Clip) | every node within 0.04 dB of ngspice, waveforms -47 to -62 dB residual |
| with the Drive stage (v0.3.1), Drive 3, 8 and 10, Clip 0 and 5, 220 Hz at 0.1-0.3 V, and a 10x strum into Drive 10 (the blocking test) | every node within 0.03 dB, waveforms -41 to -61 dB residual |
| Sag (v0.3.1-v0.4.1, the transconductor), Sag 5 and 10, Drive 0 and 8 | every node within 0.03 dB, waveforms -43 to -59 dB residual |
| Clip (v0.5, the drive stage with level hold), Clip 5 and 10, Drive 0, 3 and 8, 220 Hz at 0.1-0.3 V | every node within 0.03 dB, waveforms -43 to -61 dB residual |
| v0.5 final: Clip's bias (DAC and level shifter on both op-amps' reference), Volume 8 / Master 3 at Clip 10 (-1.11 V) and Volume 8 at Clip 7.5, 220 Hz at 0.1 V | first stage -73.7 dB residual, speaker -51.6 / -51.7 dB, levels within 0.02 dB |
| Presence (v0.5, both ways from 5), 0 / 2.5 / 5 / 10, a 3 kHz tone | speaker within 0.04 dB (-2.6 to +7.6 dBV), waveforms -42 to -49 dB residual |
| Sag (v0.5, the source impedance), Sag 5 and 10, Drive 0, 3 and 8, also after a 3x burst | every node within 0.03 dB, waveforms -42 to -60 dB residual; Sag 10 takes 5.91 dB off the speaker in both |
| v0.5 round 9: the Drive limiter (its J201 on the vendor card), Drive 8 and 10, 220 Hz at 0.3 V | the Drive stage's drain -65 dB residual, speaker -40 dB, levels within 0.07 dB |
| v0.5 round 7: the J201 junction capacitances, the LM3886 macro, the DC-coupled servoed power stage; Drive 0 and 5, Clip 5 / Drive 8, TIEF, Sag 10, Volume 10 / Master 10 at 1 kHz | speaker -49.6 to -64.5 dB residual, every node within 0.03 dB |
| small-signal phase and level at the speaker, 2-16 kHz, Drive 0 and 5 (round 7) | within 0.07 degrees and 0.09 dB (round 6, without the junction capacitances: up to 8.5 degrees and 0.7 dB) |
| the power section's loop (round 7, Middlebrook injection) | one crossover, 501 Hz, 147 degrees of margin (TIEF: 251 Hz, 159 degrees); no LF peaking; unity DC gain |
| small-signal response, 50 Hz - 16 kHz | within 0.35 dB |
| v0.3's active rheostat against a 0-2.7 Ω power rheostat (not built since v0.3.1, kept as the record), Sag 0/3/7/10 ([`sag.py`](hardware/spice/sag.py)) | rails within 4 mV (43 mV at Sag 0, the bypass relay's contacts), speaker -82 to -117 dB residual |
| v0.5 final: the circuit to circuit comparison (amp-sanity spice_null: the engine at 384 kHz with no converters, fed the samples ngspice integrates), base, Volume 8, Drive 7.41, Bass 0 and 10 (the bass shelf), the puzzle DI and a multitone | worst judged third octave -64.7 dB on the DI, -43.2 dB on the multitone (limit -24.5) |

Drive values in the rows before v0.5 final are the circuit's positions; on v0.5's ANTRIEB pot law the knob reads 3 → 5.31, 5 → 7.41, 8 → 9.22, 10 → 10.

The REC cab simulator (active filters) is fitted through this circuit to a measured studio preamp's clean tone: 1.39 dB rms from 60 Hz to 12.5 kHz at v0.4.1's Volume 5, Treble 3, Middle 7, Bass 5, Presence 5, Master 6.5 (its knob laws).

The design history is in [`hardware/`](hardware/): SPICE netlists of the classic tube stages from published schematic values ([`REFERENCE_CIRCUITS.md`](hardware/REFERENCE_CIRCUITS.md)), and each stage's JFET translation, chosen so its transfer curve matches the tube stage's shape. [`hardware/DESIGN.md`](hardware/DESIGN.md) tracks the design and its status.

## Building from source

```bash
git clone --recursive https://github.com/ClayShentrup/unterholz-uh20
cd unterholz-uh20
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --target UnterholzUH20_All UnterholzUH20_CLAP
```

You need CMake 3.22+ and a C++20 compiler. JUCE and the CLAP extensions come in as git submodules. Every push is built on GitHub Actions, and every `v*` tag publishes a release.

**Tests.** `ctest --test-dir build -C Release` runs [`tests/uh20_tests.cpp`](tests/uh20_tests.cpp) on every CI build: golden input/output pairs (short plucked-string signals whose output must match [`tests/golden`](tests/golden) to -100 dB, so any change to the sound fails; the ones recorded by v0.2.0 and v0.3.0 at Sag 0 and Clip 0 are frozen, which proves Drive 0 is still exactly the v0.2 amp), a check that every solver converges (a 1 ppm input change must move the output by no more than -95 dB), hard high notes that must stay free of subharmonics and inside an aliasing budget, the Clip LED solve against its exact equation, the power amp's feedback loop settling at every Presence and Master setting, Sag browning out a hard note by 2-7 dB and leaving very soft playing alone, its droop (under 20 ms) and recovery (30-150 ms) and the pair's resting output staying put, Clip adding distortion from the clean tone to Drive 10, no dropout after a 0 dBFS strum at Drive 6-10 (the v0.3.0 blocking), knob moves and the Drive switch that must not click, Drive adding harmonics steadily from 0 to 10, and extreme settings that must stay finite and fall silent. The frozen goldens are matched to rounding (-152 dB, the float32 floor of the files), no longer bit for bit, since the engine's solvers became analytic; since v0.4.1 they are compared with the output calibration's fixed gain applied (they keep the level they were recorded at). `uh20_tests_reference` runs the same tests on the reference engine. When the sound is meant to change, `uh20_tests --update` rewrites the Drive goldens in the same commit (never the frozen ones).

**Reference set.** [`tools/reference_check.py`](tools/reference_check.py) holds the engine to renders of the reference engine: the same source at 32x oversampling (`-DUH20_OS=32`, the target `uh20_cli_ref32`), with the LEDs solved exactly every sample. (`uh20_cli_ref`, `-DUH20_REFERENCE=1`, is a test build: 8x with the original general solvers, which must render the goldens exactly.) [`tests/reference`](tests/reference) holds 20 s excerpts of four guitar DIs and the measured features of 63 settings on them and on two synthetic signals: 25 picked by hand and 38 covering every knob at both ends, Presence's extremes at the hot corners, and the hot and aliasing corners themselves. The engine must stay within 0.5 dB in every third-octave band from 50 Hz to 8 kHz and within 0.2 LU in loudness. Its aliasing is judged on the four DIs: the engine's error against the 32x render must stay under that render's own masking threshold (amp_sanity's alias_music measure; the tone rows are reported), PEAQ's Total NMR at most -10 dB, and amp_sanity's touch and sweep checks must pass. CI runs `reference_check.py --cli build/uh20_cli_ref32 --tight --no-sanity` (the reference still reproduces its set) and `reference_check.py --cli build/uh20_cli --ref-cli build/uh20_cli_ref32 --quick`. `tools/uh20_bench` measures CPU. `tools/render_samples.py` rebuilds the listening samples (Opus, 128 kbps VBR, from the float renders).

**Sample files.** [`tools/check_samples.py`](tools/check_samples.py) checks every published sample on each CI build: Opus at 48 kHz in two channels (neither silent or flipped), within 1 LU of -18 LUFS, true peak at or below -1 dBTP, no quiet holes, and lengths that match. Run it on the live page too: `python3 tools/check_samples.py https://clayshentrup.github.io/unterholz-uh20/`.

**Sanity suite.** [`tools/amp_sanity.py`](tools/amp_sanity.py) runs the offline renderer through checks for the faults that make an amp sound broken rather than different: blocking (dropouts as a gain knob rises), level collapse, compression running backwards, hiss brought up into the playing, an amp that no longer cleans up when you pick softly, aliasing on the top notes, self-oscillation, DC and ringing tails at extreme settings, level jumps between knob steps, dead knobs, and 44.1 / 48 / 96 kHz disagreeing. Every signal is synthetic, so CI runs it on each build: `python3 tools/amp_sanity.py tests/sanity/uh20.json --cli build/uh20_cli` (add `--quick` for the short version). Limits are at the top of the file; WARN lines are reported but don't fail the build.

**Testing.** CI runs the suite's smoke tier (`amp_sanity.py tests/sanity/uh20.json --cli build/uh20_cli --tier ci --ci`): stability, NaN recovery, fuzz at 16 random settings, every sample rate and block size, knob-move clicks, switches, presets, mono and speaker DC, which is to say breakage, not tuning. The tuning gates (`--tier quick`, `full` and `deep`, the last with the ngspice comparison) run locally before every release, with all four DIs present; v0.5.0 passed the deep tier before it shipped.

## License

[AGPL-3.0-or-later](LICENSE). The plugin is built with [JUCE](https://juce.com) under its AGPLv3 option, with [clap-juce-extensions](https://github.com/free-audio/clap-juce-extensions) for CLAP.
