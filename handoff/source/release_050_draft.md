# Unterholz UH-20 0.5.0
(DRAFT of the GitHub release text. @…@ = a figure still to come. Lines under "Notes to us" stay out.)

This is the biggest change since the first release. The amp has the same clean tone at its default settings, but almost every knob behaves better, and the circuit behind it can now be built from ordinary parts.

## If you already use 0.4.1
- **The guitar now comes from input 1 (left) only.** On a stereo track 0.4.1 played the average of both inputs. A guitar on the right side only is now **silent**: move it to the left. One on the left side only hits the amp 6 dB harder: set EINGANG (input) to half its volts to get the old drive back. A mono track, or the same guitar on both sides, is unchanged.
- **Clean sessions and shared web links open sounding as they did.** Volume, Treble, Middle, Bass, Presence, Master, Sag and the output trim are converted when an old session loads, so the numbers on the knobs move. The loudness is within 0.3 LU on four guitar recordings at the default settings and at Treble 4 / Presence 6. DURCHHANG (sag) is matched by how much quieter it makes the playing: above an old setting of 5 that match is up to 0.7 dB off (a little more sag than before on clean sounds, a little less on driven ones).
- **Sessions that use ANTRIEB (drive) or CLIP (LED clipping) will sound different.** Both are new circuits; the knob opens at its old number. Set them again by ear. With LAUT (volume) above 5 the lows are tighter than before.
- To keep a finished mix exactly as it is, print the guitar before you update.

## What changed in the sound
- **ANTRIEB (drive)** goes from clean to lead without thinning the tone on the way. At the top a limiter ahead of the drive stage gives more sustain instead of more fizz, and the sound cleans up as a note dies away. Drive 10 is cleaner than in 0.4.1 on purpose — about 43% distortion across the four recordings against 72% in 0.4.1 — for a clearer singing lead.
- **CLIP** changes the kind of distortion, not the amount or the loudness: soft squash at 0, a tighter and squarer LED edge by 5, lopsided and richer in even harmonics at 10. At clean settings it does little.
- **DURCHHANG (sag)** behaves like a real power supply: it gives way when you dig in, stays down while you play hard and comes back as you ease off. It no longer swells back under a held note. It goes deeper at 10.
- **PRÄSENZ (presence)** works both ways from 5: brighter above, darker below, at every gain. **TIEFEN (bass)** works over its whole travel and at high gain. **TIEF (bass shift)** is a real deep switch now.
- **Every knob** changes the sound all the way round, and turning one while you play makes no clicks or steps. LAUT (volume) and SUMME (master) at 0 are silent.
- **SUMME (master) at 10 is less loud than 0.4.1's.** It ends about where 0.4.1's stood at 7.6, because the last stretch broke chords up into noise. An old session with Master above that loads at 10, and the output trim makes up the level as far as it can: such a session is 0.2 to 1.0 LU quieter on average and less distorted, hardly at an old 8, by 1 to 4 dB at 9 and by 2 to 7 dB at 10.
- With LAUT (volume) and SUMME (master) near 10 the amp recovers from a hard note faster, and held notes have a different color: less even-harmonic color with soft and medium picking, more when you pick hardest, most of all on low notes.
- Less aliasing on high notes, and the same sound at every sample rate.

## Known limits
- **Just after a much louder note**, a soft note takes a moment to settle. In the first 0.15 s it settles a little slower than in 0.4.1 at three settings: LAUT (volume) 3 (by 1 dB), ANTRIEB (drive) 5 (by 3 dB) and ANTRIEB 10 with LAUT 10 (by 2 dB). What is left at those settings is at least 33 dB under the note. After 0.15 s all three are better than 0.4.1. With LAUT and SUMME (master) both at 10 the worst note is 7 dB better than 0.4.1's, but some notes there settle more slowly (one of them is 5 dB worse after 0.15 s), and it is still the setting where you are most likely to notice it.
- **PRÄSENZ (presence) at 10 is hissier** than 0.4.1's: 4 dB more hiss under the same playing, which still sits 62 to 69 dB above it.
- It uses more of the computer: about 36% of one core at the default settings, against 9% for 0.4.1.
- The Mac build is not notarized; INSTALL.txt has the one-time step.

## For builders
- The whole amp is ordinary parts: JFETs, op-amps, an LM3886 and plain potentiometers. No microcontroller and no digital parts. About 650 parts, each with an order number, in hardware/BOM.md. Nobody has built one yet; every figure is simulated.
- Speaker: 8 or 16 ohm, 60 W or more, not 4 ohm: the power chip then runs at its limit and may switch itself off for a moment. In simulation, playing into a 4 ohm speaker plugged in by mistake does no damage, even for hours. A full-level test tone left running into one for an hour and a half or more can open the transformer's thermal cutoff: the amp goes dead until the cutoff is replaced.
- New speaker protection: it mutes and disconnects before a mains loss, a fault or switching off can reach the speaker, and it rides through a mains gap of 40 ms. After a longer gap it plays again by itself, at most about 7 seconds after the mains is back. If the mains sags so far that the amp mutes, and then stays under about 95 V, it can stay silent until the mains recovers.
- Most of the pots have their own tapers and are made to order; hardware/DESIGN.md has each track and how to check it. The one for LAUT has to be picked by its measured travel (267 to 273 degrees): buy three to get one. Clip's first module is picked too (263 to 277 degrees).
- **If you have built 0.4.1's schematic:** with parts at the edge of their tolerance its DC detector can trip in normal playing. Use the new one.

---
Notes to us (not published)
- Dropped from the older draft because they compare with our own test builds, not with 0.4.1: "the first 70 to 110 ms of a note up to 4 dB hotter" (0.4.1 has no limiter), "input loads the pickup as 1 Mohm again", the LM3886TF, the trims.
- @trims: count again; the pair's is gone with R153@ belongs in BOM / DESIGN.
- Even-harmonic line: measured on steady notes, V10/M10, REC, 0.4.1 against 3ff411e (study, plain sines at -24 / -12 / -6 dBFS): evens 110 Hz -13.5 / -25.0 / -33.9 against -20.1 / -25.1 / -19.2 dB; 220 Hz -20.7 / -24.2 / -40.0 against -28.0 / -33.1 / -38.0; 330 Hz -17.8 / -22.4 / -40.0 against -30.3 / -26.8 / -34.6.
- "same sound at every rate", "no clicks", "less aliasing", "every knob": only after the strict suite passes on the final build.
