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

