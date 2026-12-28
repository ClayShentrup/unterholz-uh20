### What the owner notices (for the build guide)

- **From switching on to sound:** 5.7 s as a rule, 7.1 s at worst in a hot amp at 108 V. The speaker switch closes first, and only then does the mute let go.
- **On a low mains:** under about 103 V the amp may go silent for some seconds while you play loudly, and come back, or stay silent until the mains is back. If the mains stays at about 100 V and you go on playing loudly into a 4 ohm speaker, the amp comes back for a fraction of a second about every 7 seconds until the mains recovers. Lower than that, and with an 8 ohm speaker, it stays silent. That is protection: nothing is damaged. It is the voltage at the wall outlet that needs looking at, not the amp. From 108 V up it doesn't happen.
- **After a mains dip:** the amp mutes for a few seconds and comes back by itself. A dip shorter than @@DIPS@@ is not heard at all.

One broken part in this block is never dangerous: in every case the amp plays on, falls silent, or makes a noise that harms no speaker. DC at the output still opens the switch in 0.55 s (0.65 s for a few parts of the switch's own drive), except where the table says so.

| one part broken | what you notice | dangerous? |
|---|---|---|
| Most parts of the timing, the latch and the two LEDs (for example QR1, QVI, RTD, RQAC, RLED, RB3E or DB3 open; CDK, CTD or RLED shorted) | The amp stays silent after switching on. | No. |
| RZR, DZR or RDMP open | The amp plays, and stays silent after the first mains dip or the next switching off and on. | No. |
| Parts of the hold: CHH, DHH, RHH1, RB3B or QB3 open; CHH, DHH, RHH2 or RB3E shorted | The amp plays. When the sound comes back after switching on or after a mains dip, the switch is still closing for about 0.1 s: a click, or the start of a note cut short. | No. |
| Parts of the veto: QMV, QVI (C-E), QVD, DVD, RVB, CVD, RVA, RVE, RMV2 | Nothing in normal use. After a short mains dip the amp may mute and come back without the switch having opened. | No. |
| The mute's own drive: RB3Q or QB3D open, RB3L or RB3P shorted | The amp plays. Switching off, or a mains dip, is heard: the note stops with a click, or you hear the amp's supplies die. | No. |
| QA open, RQA open, QB shorted (the mains sense) | Nothing while playing. After switching off, a quiet thump some seconds later (2.5 V for a quarter of a second at most). | No. |
| QR1 or QR2 shorted (the switch's driver stuck on) | Nothing while playing. After switching off the switch stays closed until the supplies are gone. | No. DC still opens it: that way doesn't go through the driver. |
| RB3H open | Nothing in normal use. If the switch's LED driver ever drops out by itself, the switch opens without the mute: a click, and one more as it closes. | No. |
| A part of the DC detector (CDTL, RDTL, RDC1, RDC2, CDDC, RDP1, RDP2, RDRP, XDRP) | Nothing: the amp plays as before, or the switch opens and the amp is silent. | Not by itself. With some of these broken the detector no longer sees DC, so a second fault that puts DC on the output would reach the speaker. |
| CHH down to half its value, DDK or RDK open | Nothing. | No. |
