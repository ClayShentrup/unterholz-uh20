"""dropouts.py (2026-12-25): whatever the mains does, the amp plays again by itself. The switch's control circuit alone, cut out of a whole-amp run's own deck, with one or two losses of the mains
(1 ms to 6 s, the second 0.1 to 4.5 s after the first), brownouts, and trips of the rail detector with the mains there, idle and playing. A whole-amp row shows one length of loss; a latch that
holds itself shows up at another.

The rails, the hold-up, the AC sense and the detector's trip line are rebuilt from the whole-amp runs' figures (the names in capitals below: put your own amp's there). While the amp plays the + reservoir falls at
FALL V/s until the detector trips, then at REST; with the amp muted nothing loads it (the run is repeated until that agrees with the circuit's own mute); it is back in 20 ms.

(2026-12-25) And no opening is late. If a chip rail falls under LOW (what the chip needs for normal playing, plus 2 V) before the switch opens, it has to be open LATE after the mute's drive, or IN_HOLD where the
amp had un-muted less than HOLD before (the hold keeps the veto off then); and in every case LOUD_LATE after the rail detector's trip with the mains away (a fifth of the time to 11 V on the chip's rails in hand). If the
rails stand (a loss so short that the mains is back when the mute comes) the switch may wait for the hold to end, but it opens before the un-mute or stays closed until after it, with the mute's drive on throughout; the mutes it stays closed in are printed on a line of their own. Those waits are tried first: with another
loss, quiet or loud, 0 to 1 s into them and, where the switch stays closed all through the mute, as the un-mute begins and halfway through it, with a mains that comes back at 60, 75 or 85 % of 120 V for 3 s, and with 3 V of DC at the output in the middle, which has to open the switch as fast as in a playing amp.
A loss that comes while the amp is still muted opens the switch once more if it has closed by then: the rails have to stand over LOW at that moment (printed). An opening in a running mute with no loss of its own since the last one, or
only one too short for the mains sense and the rail detector, FAILS; two CONTROLS plant it, a driver's LED that goes dark by itself, alone and with a loss of 10 ms.
In a corner where the amp plays loudly it does so again after each un-mute. CONTROLS: the hot deck has to fail without CURE, the resistor across the driver's LED, and with a loud second loss without HOLD_OFF, the transistor
that ends the hold at a trip. If one doesn't, the tool does.

A case passes when the amp was playing in the 40 ms before the event (the mute off, the switch's VGS over 6 V) and, 10 s after the mains is back for good, the mute is off, the switch closed and the timing node up, every opening has its closing, and no un-mute came with the switch open or moving. A run that
ends still muted FAILS: it has shown nothing. The longest wait is printed.

The switch's LED is never dark without the mute being on or coming on, and the mute never lets go and comes back, for longer than a shunt of -0.5 V needs to let the note through (release()). A third CONTROL is
the veto's reference taken from the mute's own drive, as it was until 2026-12-25: the switch then opened at the un-mute after some losses of 0.15 s. edge: that spot closely, losses of 0.10 to 0.40 s in steps
of 10 ms at 0.1 to 3 s after an un-mute, hot and cold, and with the parts at the ends that bring it nearer.

A dark LED mutes at once (RB3H), starts one whole opening (CDK) and fills the mute's hold in milliseconds (RHH1), so the mute leads the switch and outlasts it, whatever darkened the LED: four more CONTROLS take
that away. meet: wherever two times of the block meet (the veto's end and the trip's end, the hold's end and a
new loss, a loss and the closing) a narrow fault can hide between two cases of the grid, so there one length or start is scanned every 2 ms, the ORDER of the block's events compared, and every place where it
changes run again every 0.5 ms; the places are printed. It also puts the switch's driver out by itself for 0.5 to 20.5 ms in a playing amp, and lets the LED's
light fade out over 5 ms to 1 s and come back at once after 5 to 30 ms: its driver weak, a bad joint in its lead, or the mains sagging.

(2026-12-26) A sag isn't a loss: the mains is there, only lower. No rectifier can pull a reservoir down, so in a sag the rails fall only as fast as their loads empty them, and no further than the mains still holds
them. Every sag, and every complete loss of 0.3 s and more once again in this way, runs at both ends of each range: the amp playing (the corner's FALL, or nothing played), muted (REST or IDLE; under the detector's trip at
most LOWREST), the hold-ups' tolerance where the sag lasts long enough to reach the 18 V supply, and the mains' return with a refill faster and one slower than any of the whole-amp rows it was held against. From the trip to
11 V on the rail has to take at least RATIO times as long as from the trip to the switch's opening; a rail that never gets to 11 V passes if the switch opened. The figures are tied to the whole-amp rows: in every row
that gets to 11 V the time from the trip to there is no shorter than the shortest here, and the latest opening here comes no more than 2 ms before the amp's own. Two more CONTROLS: a rail that follows the mains down in 20 ms
(so this was until now), and a muted amp that draws from a low rail what an idling one draws from a full one. sags: only the sags, the long ones among them.

(2026-12-27) A mute may end without the sequence only if the mains really came back. The rectifiers' next pulse can be half a period away (PULSE_GAP), and until it comes the rail goes on falling: so the mains counts as back
also where it returned up to that long before the detector tripped, and the same case with the mains left down has to run one full sequence. The detector trips LAG after its level, as measured. Two CONTROLS: a detector that
trips 2 ms late, and one that lets go 13 ms after its trip with the mains still down.

usage: dropouts.py HOT.cir COLD.cir [quick] [waits | losses | sags] [edge | signs | meet] [only=REGEX]     the decks of two power_thump.py runs, one at each temperature (their CTD, RVD are replaced per corner); quick: one case in twelve; waits, losses, sags, edge, signs, meet: only those
DROPOUTS_KEEP=FOLDER saves every run (about 20 kB) and never simulates the same one twice: after a change of the judge alone, the whole set is judged again from there, the controls too. The last line names what was simulated and what judged it, apart.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import builtins, functools, hashlib, math, os, re, subprocess, sys, shutil, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "../spice")]
import ngrun
from cut_cycle import elements, nodes, models
CORNERS = [("hot, loud", 0, 27.1, 1.0, 240, 5, 1.0), ("hot, loud, low", 0, 24.0, 0.8, 240, 60, .92), ("hot, idle, high", 0, 41.0, 1.2, 21, 60, 1.08), ("hot, middling", 0, 28.0, 1.2, 100, 5, 1.08),
           ("cold, loud", 1, 27.1, 1.0, 240, 5, 1.0), ("cold, loud, low", 1, 24.0, 0.8, 240, 60, .92), ("cold, idle, high", 1, 41.0, 1.2, 21, 60, 1.08), ("cold, middling", 1, 28.0, 1.2, 100, 5, 1.08)]
#          name, deck, + reservoir (V) before it, CTD x, FALL (V/s), the detector lets go (ms after the mains), RVD x
START = "prq1b"; BOUND = set("0 rp rph rnh rn vcc15 vee15 dd p1t pracn prdt prfq prfb prfc gb3 gb3x out spk".split()); GIVEN = ("rp", "dd", "p1t", "pracn", "out", "rph"); QUIET = ("prdt", "prfq"); DETECTOR = set("prdt prfq prfb prfc".split())   # QUIET: the DC detector, not tripped. The cut stops at the speaker, a resistor here
REST, UNPLAYED, IDLE = 12.7, 17.0, 21.0; LOWREST = 15.0; TRIP, FREE = 14.3, 18.4; LIGHT = 31.0; REFILL, SHARED = .0115, 1.1; HOLDUP, HELD, HFREE, HFALL, HLOAD, HLOAD4, CHARGE, LETS = 31.4, 25.9, 27.9, 12.4, 2.3, 3.6, .0175, .003      # V/s (muted; the slower rail with the amp on and nothing played, 17.8 in P_sagx_hq; the faster one; LOWREST: the most a muted amp takes from a rail under TRIP once the note's last ring, counted apart, has gone: whole-amp rows 13.1 to 13.9 hot, 13.7 to 14.7 cold, where the chip draws more, SNAS091C Figure 12); V; the reservoir muted at 108 V; the hold-up at 108 V, its sense, where that lets go, how fast its load empties it (V/s), what loud playing takes from it with 8 ohm and with 4 (2.0 and 2.9 in the whole amp, 3.2 at 400 Hz on the amp's own supply; more lets the detector go sooner); a rail charges with CHARGE (s), and the note stops pulling LETS after the mute's drive (whole-amp rows P_sag_hh, P_sag3_hh)
SUPPLY = ((0, 1.2, 1.5, 2, 2.5, 3, 4, 6), (18, 18, 17.3, 12.6, 7.8, 4.1, 1.5, .5)); TAIL, H = 10.0, 5e-4      # the 18 V supply after the mains has gone (s, V)
LATE = 0.15; RAILS = (0.143, 0.132); LOUD_LATE = tuple(min(LATE, t / 1.25) for t in RAILS)      # s; RAILS: from the detector's trip to 11 V on the chip's rails, hot and cold (the shortest of the whole-amp rows)
VETO = 267e3      # ohm: RVD, the veto's delay
TIMING = ("\nRTD rph prt ", "\nRTD rp prt ")      # the timing node's supply, and the planted fault: from the + reservoir a sag under hard playing sinks it, and the mute lets go early
CURE = "RLDK"; LOW = 13.0      # V: 11 for the chip, plus 2
CYCLES = ("\nRLDK ", "\nBCYC prlb prc I=V(prlb,prc)*u(time-3.55)*u(3.85-time)\nRLDK ")      # planted: the driver's LED shorted by 1 ohm for 0.3 s, 3.5 s after the loss, the amp still muted
FLICK = lambda t, ms, at=.5: t.replace("\nRLDK ", f"\nBFLK prq1b 0 I=V(prq1b)/100*u(time-{at + .05:.6f})*u({at + .05 + ms / 1e3:.6f}-time)\nRLDK ")      # the switch's driver held off for ms, half a second into a playing amp or at another moment
BEFORE = lambda t: re.sub(r"(?m)^CHH prh 0 \S+", "CHH prh 0 6.8u", t).replace("\nRQBF prdm ", "\nRQBF prt ").replace("\nCDK prb3a ", "\nCDK prla ").replace("\nRVIB prdm ", "\nRVIB prh ").replace("\nDP2 prb3c prdm D1N4148\n", """
DP2 prb3c p1qc D1N4148\nRPQ2 p1t p1qf 22k\nQP2 p1qc 0 p1qf BC846B\nRPQ3 p1t p1qg 22k\nQP3 prvib 0 p1qg BC846B
QLE prlsb prleb 0 BC846B\nRLE dd prleb 220k\nQLI prleb prlib 0 BC846B\nRLI prb3a prlib 1Meg\nRLIE prlib 0 100k
DZM prmg prt BZX79C12\nRMZ prmg prmzb 150k\nRMZE prmzb 0 47k\nQMZ prb3m prmzb 0 BC846B\nRB3M dd prb3m 220k\nQB3M prb3c prb3m 0 BC846B
""")      # planted, whole: the block as it was until 2026-12-27, whose veto could be left half on at the end of its hold
HALFWAY = lambda t: t.replace("\nRQBF prdm ", "\nRQBF prt ").replace("\nCDK prb3a ", "\nCDK prla ").replace("\nDP2 ", "\nQLE prlsb prleb 0 BC846B\nRLE dd prleb 220k\nQLI prleb prlib 0 BC846B\nRLI prb3a prlib 1Meg\nRLIE prlib 0 100k\nDP2 ")      # planted: a step on the way from there, whose mute went on and off within 0.2 ms
DARK = lambda t: "\n".join(l for l in t.replace("\nRB3E prb3b 0 64.9k", "\nRB3E prb3b 0 82k").splitlines() if (l.split() or [""])[0].split("LK_")[-1] not in ("RB3H", "CDK", "RDK", "DDK")) + "\n"      # planted: a dark LED neither mutes nor starts the dump
SLOW = lambda t: t.replace("\nRHH1 prla prha 2.2k", "\nRHH1 prla prha 100k")      # planted: the hold fills in 0.7 s, not in 30 ms
FADES = [(f, g) for f in (5, 20, 100, 300, 1000) for g in (5, 8, 12, 20, 30)]      # ms: the switch's LED fading out over f, dark for g, back at once
MOVED = []
UNSETTLED = []; CAUSE = []      # CAUSE: s: moments at which a planted LED fault may open the switch in a running mute (led())
PRINTED = []


def print(*a, **k):      # every FAIL or STOP line that is printed counts in the exit code, whatever the sums say
    line = " ".join(map(str, a)); line.strip().startswith(("FAIL", "STOP")) and PRINTED.append(line); builtins.print(*a, **k)


STEP, FINE = 2, .5      # ms: the scans of the meeting points: the order of the block's events compared every STEP; where it changes, two of them meet, and the place is run every FINE
LETGO = []       # sags in which the rail detector let go inside the mute with the mains still low
FIRST = []       # from the mute's drive to the switch opening, s, the corner, the case
AGAIN = []       # the switch opening once more in a running mute, for another loss: the + rail then, s after that loss, the corner, the case
LAST = {}      # case()'s last solution
OPENED = 0.15      # s: the shunts let the note through this long after their drive has let go
THROUGH = 0.25      # V: a shunt of -0.5 V VGS(off), the PN4393's least, is half way to its cutoff here: twice its resistance, so 6 dB more of the note comes through
LIT = 5e-3; LED = "prla"      # A, node: the switch driver's LED is dark under LIT (14 mA when the switch is commanded closed; its anode, fed from the + reservoir through RLED)
SENSE = 0.047; LEAK = 1.0      # s; V, hot decks only: the sense's two diodes' reverse current at 70 C (1N4007, 50 uA each) into its 10k: in a quiet amp the mute comes about 20 ms sooner
MUTE, GATE = "prb3a", ("xspk.g", "xspk.s")

ONE = [[(0, l / 1e3)] for l in (50, 70, 90, 110, 130, 150, 170, 200, 250, 300, 400, 600, 1000, 1300, 1500, 1800, 2000, 2300, 2600, 3000, 4000, 6000)]
TWO = [[(0, a), (a + g, b)] for a in (.06, .13, .25, 1.) for g in (.1, .2, .3, .5, 1, 1.5, 2, 3, 4.5) for b in (.05, .15, .4)] + [[(0, a), (a + g, b)] for a in (1.5, 2.3) for g in (.2, 1, 2.5) for b in (.1, .25)]
SAG = [[(0, l, k)] for k in (.9, .82, .7, .5, .3, .1) for l in (.03, .1, .3, 1.)] + [[(0, (f + g) / 1e3, k, f / 1e3)] for f, g in FADES if g in (5, 30) for k in (.8, .65, .5, .35, .2)] + [[(0, l, k, .02)] for k in (.6, .4, .2) for l in (.3, 1., 3., 10.)] + [[(0, l, 0., 1e-3)] for l in (.3, .6, .8, 1., 1.4, 2., 3., 10.)]      # the last: the mains gone altogether, for as long as the 18 V supply needs to fall and longer
RATE = [None, None]; EMPTY = [HFALL]; MAINS = 60.; PULSE_GAP = .5 / MAINS; QUICK_BACK, SLOW_BACK = (.45, 0., 1.02), (2.2, PULSE_GAP, .95); BACK = [(1., 0., 1.)]; PULLED = [False]; FLAT = [False]; HASTY = [0]; ROUNDS = [30]; LAG = [7.1e-5]; EARLY = [np.inf]      # a sag's rail, V/s while the amp plays and while it is muted: case() runs both ends of each range (None: the corner's own, and the detector's); EMPTY: how fast its load empties the hold-up, both ends of its tolerance in a sag long enough to reach the 18 V supply; BACK: how the rail comes back when the mains does. It climbs in half-cycle steps, their size by where in its cycle the mains returns, so every sag runs with a refill faster and one slower than any of them (times the refill's time constant, s late, times the mains' level); HASTY: the tool's own planted faults, main() says which; PULLED, FLAT: the circuit's,  a rail that follows the mains down in 20 ms, and a muted amp that goes on taking IDLE under TRIP. MAINS: the decks', Hz (levels() holds it against them); PULSE_GAP: the longest wait for the rectifiers' next pulse once the mains is back, half a period, s. LAG: from the rail's passing TRIP to the detector's line, s: 53 to 71 us in the seven whole-amp sags, read in their full traces (20 us steps at most); 2 ms until 2026-12-27, which fitted a TRIP of 14.5 V and with the real level counted the same lag twice, and let a rail dip for up to 2 ms unseen. EARLY: a planted detector that lets go so long after its trip, the mains still down, s
sagged = lambda ev: any(isinstance(e[2], float) for e in ev if len(e) > 2)
EDGE = [(g, l / 1e3) for g in (-.15, -.1, -.05, 0., .1, .4, 1.) for l in range(100, 401, 10)]      # s from an un-mute, a quiet loss of s
NEAR = dict(RTD=1.01, CHH=.9, RHH2=.99, CVD=1.05, RVA=1.01, RVB=.99)      # parts at the ends that bring an opening at the un-mute nearer: the timing node slow, the hold short, the veto strong
EDGES = [CORNERS[0], CORNERS[4], ("hot, loud, parts", 0, 27.1, 1.2, 240, 5, .99, NEAR), ("cold, loud, parts", 1, 27.1, 1.2, 240, 5, .99, NEAR)]
SIGNS = [(f"{n}, CTD{'-+'[a > 1]} CHH{'-+'[b > 1]} CVD{'-+'[d > 1]}", k, 27.1, a, 240, 5, .99, {**NEAR, "CHH": b, "CVD": d}) for k, n in enumerate(("hot", "cold")) for a in (.8, 1.2) for b in (.9, 1.1) for d in (.95, 1.05)]      # every pairing of the three capacitors' ends
LATEST = [(f"{c[0]}, veto late", *c[1:6], 1.06, dict(RVB=1.03)) for c in (CORNERS[0], CORNERS[4])]      # the sags also with the veto's parts at the ends that open the switch last (supply.py's veto-hi), in the corners whose rails fall fastest
PULSE = [[(0, l, "trip")] for l in (.001, .005, .02, .05, .1, .3, 1.)] + [[(0, .02, "trip"), (g, .02, "trip")] for g in (.1, .3, 1., 2.5)]


took = lambda rp0, fall: 0 if fall <= 50 else HLOAD4 if rp0 < 25 else HLOAD      # what the playing takes from the hold-up, and muting gives back: nothing in an idle amp, the most where a 4 ohm speaker has the reservoir down at 24 V


SENSED = [1.5, 20., .2, 30., 0.]      # level()'s answer for the case in hand: (V, prt, dV/d(-prt), rp0, dV/drp)
def wave(ev, rp0, fall, rel, quiet, leak, plays=()):      # plays: when the amp plays again after an earlier loss, as loudly as before
    end = max([ev[-1][0] + ev[-1][1], *CAUSE]); DC = next((e for e in ev if e[2:] == ("dc",)), None); hush = [e[0] for e in ev if e[2:] == ("quiet",)]; loud = [e[0] for e in ev if e[2:] == ("loud",)]; ev = [e[:2] if e[2:] in (("quiet",), ("loud",)) else e for e in ev if e is not DC]
    gone = [e for e in ev if len(e) == 2]; sag = [e for e in ev if len(e) > 2 and e[2] != "trip"]; pul = [e for e in ev if len(e) > 2 and e[2] == "trip"]; inside = lambda x, L: [e for e in L if e[0] <= x < e[0] + e[1]]
    n = 5 if sagged(ev) else 1; G = H / n; u = np.arange(-.05, end + TAIL, G); h = hn = since = None; under = 0.; drop = .6 if fall > 50 else 1.7; v, p = rp0, rp0 - drop; trip = mute = dead = False; hit = None; back = -9.; out = np.empty((len(u), 5)); hh = max(rp0, HOLDUP) - took(rp0, fall)
    for i, x in enumerate(u):
        if any(a <= x < a + G for a in plays): mute = trip = False
        soft = any(x >= a - 1 for a in hush); dd = 18.; off = inside(x, gone); low = inside(x, sag)
        if any((a < x - 1e-9 if sag else a <= x) and x < b for a, b in quiet): mute = True      # in a sag from the step after the trip: the detector trips in the step it is read in, the load still on
        if inside(x, pul): trip = mute = True; back = x
        if off:
            v = max(v - (REST if trip else fall if off[0][0] in loud else IDLE if mute or soft else fall) * G, 0); p = max(p * np.exp(-G / SENSE) - leak * np.tanh(p / .5) * G / SENSE, 0); back = None; dd = np.interp(x - off[0][0], *SUPPLY)
            if v < TRIP: trip = mute = True
            if p < SENSED[0]: mute = True
        else:
            if back is None: back = x
            top = max(rp0, LIGHT) if mute or soft else rp0
            if sag and not PULLED[0] and (low or h is not None):      # a sag, and the way back: no rectifier can pull a reservoir down. The rail and the hold-up fall as fast as their loads empty them, and no further than the mains still holds them
                low = low or [e for e in sag if 0 <= x - e[0] - e[1] < BACK[0][1]]; k = 1 - (1 - low[0][2]) * (min((x - low[0][0]) / low[0][3], 1.) if len(low[0]) > 3 else 1.) if low else 1.; k *= BACK[0][2] if h is not None and (k < .97 or not low) else 1.; still = mute or soft
                if h is None: h = hn = max(rp0, HOLDUP) - (0 if still else took(rp0, fall)); since = 9. if still else None
                since = since + G if still and since is not None else 0. if still else None; slow = RATE[1] or (REST if trip else IDLE); slow = (slow if v > TRIP or FLAT[0] else min(slow, LOWREST)) * min(v / 10, 1.) ** 4.5; f_ = slow + (RATE[0] or fall) * (since < LETS) + 25 * np.exp(-since / .025) if still else RATE[0] or fall      # the note pulls until the shunts close, its last ring a little longer
                top = k * (max(rp0, HOLDUP) + EMPTY[0] * .03) - (0 if still else took(rp0, fall)); tau = BACK[0][0] * REFILL * (1 + SHARED * np.clip((top - h) / max(k * max(rp0, LIGHT) - v, .1), 0, 1)) if still or v < k * rp0 - 1 else CHARGE; open_ = max(rp0, LIGHT) + IDLE * tau if still else rp0 + fall * CHARGE; v = max(v + (max(k * open_ - v, 0) / tau - f_) * G, 0)      # the winding at rest charges the reservoir through its own and the rectifier's resistance, the slower the more the hold-ups on the same winding take; the load empties it
                h, hn = (max(z + (max(top - z, 0) / .03 - f) * G, 0) for z, f in ((h, EMPTY[0]), (hn, .83 * EMPTY[0]))); dd = np.clip(h - 2, 0, 18)      # the two hold-ups; the 18 V supply stands 2 V under the + one, the trip line reaches as far down as the - one lets it
                q_ = max(k * (open_ - (2.2 if still else fall * CHARGE + drop)), 0.); p = p + (q_ - p) * (1 - np.exp(-G / .002)) if q_ >= p else max(p * np.exp(-G / SENSE) - leak * np.tanh(p / .5) * G / SENSE, q_)
                under = under + G if v < TRIP or h < HELD else 0.
                if under > LAG[0] and not dead: trip = mute = True; hit = x if hit is None else hit
                if hit is not None and x - hit > EARLY[0]: trip = False; dead = True      # the planted fault
                if p < SENSED[0]: mute = True
                if v < FREE or h < HFREE: back = x
            else:
                if low:      # PULLED, the planted fault: as this was until 2026-12-26
                    k = 1 - (1 - low[0][2]) * (min((x - low[0][0]) / low[0][3], 1.) if len(low[0]) > 3 else 1.); top *= k; back = x; dd = max(min(18., HOLDUP * k - 2.5), np.interp(x - low[0][0], *SUPPLY))
                    if max(rp0, HOLDUP) * k < HELD and x - low[0][0] > .08 or top < TRIP: trip = mute = True
                v += (top - v) * (1 - np.exp(-G / .02)); p += (v - (1.7 if mute else drop) - p) * (1 - np.exp(-G / .002))
            if trip and v > FREE and x - back > (rel if rel > 20 or not sag else 0) / 1e3: trip = False
        if off or h is not None or (low and PULLED[0]): hh = h if h is not None else max(hh - EMPTY[0] * G, 0)      # the hold-up: its own way in a sag; else it falls at its load's rate while the mains is gone, and is refilled by it
        else: hh += (max(rp0, HOLDUP) - (0 if mute or soft else took(rp0, fall)) - hh) * (1 - np.exp(-G / .03))
        out[i] = v, dd, -(14.96 if hn is None else np.clip(hn - 3, 0, 14.96)) if trip else .0205 * v, p, hh
    if n > 1: k = np.zeros(len(u), bool); k[::n] = True; e = np.flatnonzero(np.diff(out[:, 2] < -7)); k[np.clip((e[:, None] + np.arange(-2 * n, 2 * n + 1)).ravel(), 0, len(u) - 1)] = True; u, out = u[k], out[k]      # a sag in steps of 0.1 ms, a tenth of a volt being 0.4 ms of a loud note; kept: every fifth, and all of them around a trip
    return u, dict(rp=out[:, 0], dd=out[:, 1], p1t=out[:, 2], pracn=out[:, 3], rph=out[:, 4], out=0 * u if DC is None else np.where(u >= DC[0], DC[1], 0.))


def held(c):      # a slide of 1 s to where this corner's load just trips the hold-up's sense, and the mains left there for 4 s: muting gives the load back, and the detector may let go by itself. The level is the wave's own, found by halves; the cases are it and .3 % under it, each divided by what case() plays a sag at
    global TAIL
    if not took(c[2], c[4]): return []
    a, b, was = .8, 1., (RATE[:], EMPTY[0], BACK[0], TAIL); RATE[:] = c[4], REST; EMPTY[0] = HFALL; BACK[0] = (1., 0., 1.); TAIL = 0.
    try:
        while b - a > 4e-4: k = (a + b) / 2; t = (wave([(0, 2.5, k, 1.)], c[2], c[4], 0, [], 0)[1]["p1t"] < -7).any(); a, b = (k, b) if t else (a, k)
    finally: RATE[:], EMPTY[0], BACK[0], TAIL = was
    print(f"  {c[0]}: muting gives {took(c[2], c[4]):g} V back to the hold-up (in the whole amp {'2.9 V, a 4 ohm speaker and a clipped 1 kHz' if c[2] < 25 else '2.0 V, 6.4 ohm and a clipped 1 kHz'}: rows P_hold4_ch, P_hold8_ch); a mains held at {a * 108:.1f} V just trips it, and lets the muted one stand at {a * HOLDUP:.1f} V (it lets go at {HFREE:g})", flush=True)
    return [[(0, 5., k / z[2], 1.)] for k in (a, .997 * a) for z in (QUICK_BACK, SLOW_BACK)]


def scaled(text, parts):      # parts: name: factor
    L = text.splitlines(); left = set(parts)
    for i, l in enumerate(L):
        w = l.split()
        if len(w) > 3 and w[0] in left:
            m = re.fullmatch(r"([0-9.eE+-]+?)([a-zA-Z]*)", w[3]); left.discard(w[0]); L[i] = " ".join([*w[:3], f"{float(m[1]) * parts[w[0]]:.6g}{m[2]}", *w[4:]])
    if left: raise SystemExit(f"dropouts: {sorted(left)} not in this deck: NO RESULT")
    return "\n".join(L)


def release(text):      # how long the shunts' gates stay within THROUGH of 0 V after their drive has let go: RB3G and CB3G from -15 V, a fifth less for what else pulls
    v = {}
    for l in text.splitlines():
        w = l.split()
        if len(w) > 3 and w[0] in ("RB3G", "CB3G"): m = re.fullmatch(r"([0-9.]+)([a-zA-Z]*)", w[3]); v[w[0]] = float(m[1]) * {"": 1, "meg": 1e6, "k": 1e3, "u": 1e-6, "n": 1e-9}[m[2].lower()]
    if len(v) != 2: raise SystemExit("dropouts: RB3G or CB3G is not in this deck: NO RESULT")
    return .8 * THROUGH * v["RB3G"] * v["CB3G"] / 15


def cut(text, dc):      # the block's elements: what hangs on the timing node, up to the nodes the amp drives; with DC at the output the detector too, else it stands as not tripped
    bound = BOUND - DETECTOR if dc else BOUND; E = elements(text); seen = {START}; keep = []; more = True
    while more:
        more = False
        for l in E:
            if l not in keep and nodes(l) & (seen - bound): keep.append(l); seen |= nodes(l); more = True
    return keep


def block_hash(text):      # what these runs hold for: the block's elements and the models and subcircuits they use. The same hash in a later deck means the same block
    part = {}; name = last = None
    for l in models(text):
        w = l.split()
        if not w: continue
        if w[0].lower() == ".subckt": name = w[1].lower(); part[name] = []
        elif name is None and w[0].lower() == ".model": last = w[1].lower(); part[last] = []
        elif name is None and not (l.startswith("+") and last): continue
        part[name or last].append(" ".join(w))
        if w[0].lower() == ".ends": name = None
    out = [" ".join(l.split()) for l in cut(text, True)]; todo = {w.lower() for l in out for w in l.split()}; used = set()
    while todo:
        n = todo.pop()
        if n in part and n not in used: used.add(n); todo |= {w.lower() for l in part[n] for w in l.replace("(", " ").split()}
    return hashlib.sha256("\n".join(sorted(out) + [l for n in sorted(used) for l in part[n]]).encode()).hexdigest()[:9]


OPTIONS = ".options method=gear reltol=1e-3 abstol=1e-11"; STEPS = (("100u", ""), ("50u", " gminsteps=200"), ("50u", ""), ("70u", ""), ("20u", ""), ("100u", " cshunt=1e-12"), ("50u", " cshunt=1e-12"), ("30u", " cshunt=1e-12 itl4=200"), ("50u", " gminsteps=0 srcsteps=200"), ("10u", " cshunt=1e-12 reltol=5e-4"))
KEEP = os.environ.get("DROPOUTS_KEEP", ""); RAN = {}      # a folder: every run is saved in it under a hash of all that was simulated (the block's deck, the rails' waves, the solver, its version, options and steps) and never simulated again. A changed judge reads the same runs
UNIT = (1e-8, 1e-4)      # s, V: a run is kept at the solver's own points, in steps of 10 ns and 0.1 mV, and judged from that form the first time too


@functools.lru_cache(None)
def solver(text): return subprocess.run(["ngspice", "-v"], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.split("Creation")[0] + "".join(hashlib.sha256(open(f, "rb").read()).hexdigest() for f in (ngrun.__file__, *sorted(re.findall(r"(?m)^\.include (\S+)", text))))      # ngspice, ngrun's rules for a run that counts, the op-amp and JFET files


def unpack(b, n): return tuple(np.unpackbits(x)[:n].astype(bool) if x.dtype == np.uint8 else np.cumsum(x) * UNIT[k > 0] for k, x in enumerate(b))


def store(key, a, err=""):
    n = 0 if a is None else len(a[0]); b = [np.packbits(x) if x.dtype == bool else np.diff(np.round(x / UNIT[k > 0]).astype(np.int64), prepend=0) for k, x in enumerate(a or ())]; RAN[key] = "new"
    b = [x if x.dtype == np.uint8 or abs(x).max() > 2e9 else x.astype(np.int32) for x in b]
    if KEEP: os.makedirs(KEEP, exist_ok=True); f = f"{KEEP}/{key}.{os.getpid()}.npz"; np.savez_compressed(f, n=n, err=err, **{f"a{k}": x for k, x in enumerate(b)}); os.replace(f, f"{KEEP}/{key}.npz")
    return unpack(b, n)


def kept(key):
    if not KEEP or not os.path.exists(f"{KEEP}/{key}.npz"): return None
    z = np.load(f"{KEEP}/{key}.npz"); RAN.setdefault(key, "saved"); err = str(z["err"])
    if err: raise Stopped(err)
    return unpack([z[f"a{k}"] for k in range(len(z.files) - 2)], int(z["n"]))


def started(a): b = (a[0] > -.04) & (a[0] < -.001); return not b.any() or not a[2][b].any() and a[3][b].min() > 6      # the latch has two resting points, and the solver may find the muted one: every case starts in a playing amp, so such a run is made again with the next options


def solve(text, u, q, ctd, rvd, also=()):
    dc = bool(q["out"].any()); quiet = () if dc else QUIET; keep = cut(text, dc)
    keep = [l for l in keep if l.split()[0] != "RLD" and ("spk" not in l.split()[1:3] or l.startswith("XSPK"))]; L = []; hit = 0
    for l in keep:
        w = l.split()
        if w[0] == "CTD": l = " ".join(w[:3]) + f" {22 * ctd:g}u"; hit += 1
        if w[0] == "RVD": l = " ".join(w[:3]) + f" {VETO * rvd:.6g}"; hit += 1
        L.append(l)
    if hit != 2: raise SystemExit("dropouts: CTD or RVD is not in this deck: NO RESULT")
    save = ["prt", MUTE, *GATE, *also]; err = None; seed = f".nodeset v(prt)={min(19.35, .665 * q['rph'][0]):.4g} v(prmvb)=0 v(prc)=0.8 v({MUTE})=0 v({START})=1.2\n"
    head = "* the switch's control\n" + "\n".join(models(text) + L) + "\n" + "".join(f"VQ{n} {n} 0 0\n" for n in quiet) + ("VQ15 vcc15 0 15\nVQE15 vee15 0 -15\n" if dc else "") + "RLD spk 0 6.4\n"
    key = hashlib.sha256("\n".join([*(l for l in (head + seed).splitlines() if not l.startswith(".include")), repr((OPTIONS, STEPS)), " ".join(save), solver(text)]).encode() + b"".join(np.asarray(x, float).tobytes() for x in (u, *(q[n] for n in GIVEN)))).hexdigest()[:24]
    old = kept(key)
    if old is not None and started(old): return old
    muted = None
    for step, more in STEPS:      # the solver now and then stops at a switching edge; another step passes it, or 1 pF at every node
        d = tempfile.mkdtemp(prefix="dropouts_")
        try:
            for n in GIVEN: np.savetxt(f"{d}/{n}.txt", np.c_[u - u[0], q[n]], fmt="%.9g")
            feed = "".join(f'A{n} %v([{n}]) fs_{n}\n.model fs_{n} filesource (file="{d}/{n}.txt" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)\n' for n in GIVEN)
            open(d + "/s.cir", "w").write(head + feed + seed + f"{OPTIONS}{more}\n.tran {step} {u[-1] - u[0] - 1e-4:.7g} 0 {step}\n.control\nsave " + " ".join(f"v({n})" for n in save) + f"\nrun\nset wr_singlescale\nwrdata {d}/o.txt " + " ".join(f"v({n})" for n in save) + "\n.endc\n.end\n")
            ngrun.run(d + "/s.cir", nice=10, quiet=True); r = np.loadtxt(d + "/o.txt"); a = r[:, 0] + u[0], r[:, 1], r[:, 2] > 8, r[:, 3] - r[:, 4], *r[:, 5:].T
            b_op = (a[0] > -.04) & (a[0] < -.001)
            if started(a) and (not b_op.any() or r[:, 2][b_op].min() >= -1.0): return store(key, a)
            muted = a
        except ngrun.NgRunError as e: err = e
        finally: shutil.rmtree(d, ignore_errors=True)
    if muted: return store(key, muted)      # judge() calls it NOT PLAYING
    store(key, None, str(err)); raise Stopped(str(err))


class Stopped(Exception): pass
stopped = lambda e: "NO RESULT: " + str(e) if "do not settle" in str(e) else f"THE SOLVER STOPPED: NO RESULT ({str(e)[-160:]})"


SAGS = []; RATIO = 1.25      # in a sag as in a loss: from the detector's trip to 11 V on the rail, the chip's least, at least this many times as long as from the trip to the switch's opening (a rail that never gets there passes), and the 18 V supply, which works the block, over 15 V at the opening


def case(text, corner, ev, full=False):      # (passed, None where the solver stopped: no result)
    try:
        if not sagged(ev): s = judge(text, corner, ev, full); return bool(s[0]), *s[1:]      # a plain bool: the counts ask whether it is False, or None
        first = None
        for RATE[0], RATE[1], EMPTY[0], BACK[0] in list(dict.fromkeys((a, b, c, z) for a in (corner[4], UNPLAYED) for b in (REST, IDLE) for c in (HFALL, HFALL / 1.5)[:1 + (ev[-1][0] + ev[-1][1] >= .6)] for z in (QUICK_BACK, SLOW_BACK)))[:1 if HASTY[0] == 2 else None]:      # a sag: the rail at both ends of what the load can take from it, playing and muted
            s = judge(text, corner, ev, full)
            s = (bool(s[0]), s[1], s[2] if isinstance(s[2], list) else f"{s[2]} (the rail falls at {RATE[0]:g} V/s playing, {RATE[1]:g} muted, the hold-up at {EMPTY[0]:.1f}, back {'fast' if BACK[0] == QUICK_BACK else 'slowly'})"); first = first or s
            if not s[0]: return s
        return first
    except Stopped as e: LAST.clear(); return None, None, stopped(e)


def tries(make, near=(0., .3, .6, .9)):      # make(ms) -> case()'s answer, the case moved by that much: past a stop of the solver, by a slightly different start
    for d in near:
        s = make(d)
        if s[0] is not None: break
    MOVED.append(d) if d and s[0] is not None else None
    return s


JOIN = [1.01]      # steps of the wave: a mute that begins this little before a trip of the rail detector is that trip's own, and begins with it; one that begins earlier had another cause (the mains sense) and keeps its own beginning
def mutes(T, e, edge): return [(max([T[b]] + [z for z in edge if 0 < z - T[b] <= JOIN[0] * H]), T[c]) for b, c in e]


LEVELS = {}
def level(text, corner):      # the mains sense's level, read from the deck itself in this corner: its rails standing, the sense falls with its own time constant, and the mute comes on. (V, the timing node then, what a volt less on that node adds: RQBF against RQB1, rp0, what a volt more on +rail adds: RQA -> QB collector current)
    key = hashlib.sha256((repr(corner) + text).encode()).hexdigest()
    if key not in LEVELS:
        _, deck, rp0, ctd, fall, _, rvd = corner[:7]; u = np.arange(-.05, .45, H); p = np.full(len(u), rp0 - (.6 if fall > 50 else 1.7)); one = np.ones(len(u)); leak = 0 if deck else LEAK
        for i in range(1, len(u)): p[i] = p[i - 1] if u[i] <= 0 else max(p[i - 1] * np.exp(-H / SENSE) - leak * np.tanh(p[i - 1] / .5) * H / SENSE, 0)
        v = {w[0]: float(w[3].lower().replace("meg", "e6").replace("k", "e3")) for w in (l.split() for l in text.splitlines()) if w[:1] in (["RQB1"], ["RQBF"])}
        s_prt = v["RQB1"] / v["RQBF"]
        def at_rp(rv):
            t, prt, mute, *_ = solve(text, u, dict(rp=rv * one, dd=18. * one, p1t=.0205 * rp0 * one, pracn=p, out=0 * u, rph=max(rp0, HOLDUP) * one), ctd, rvd); k = np.flatnonzero(mute & (t > 0))
            if not len(k) or mute[(t > -.04) & (t < 0)].any(): raise Stopped("the mains sense never mutes this deck: no level")
            return float(np.interp(t[k[0]], u, p)), float(prt[k[0]])
        p0, prt0 = at_rp(rp0); p1, prt1 = at_rp(rp0 + 6.0)
        LEVELS[key] = p0, prt0, s_prt, rp0, ((p1 - p0) - s_prt * (prt0 - prt1)) / 6.0
    return LEVELS[key]


def judge(text, corner, ev, full):
    _, deck, rp0, ctd, fall, rel, rvd = corner[:7]; text = scaled(text, corner[7]) if len(corner) > 7 else text; RELEASE = release(text); led = float(re.search(r"\nRLED \S+ \S+ ([0-9.]+)k", text)[1]) * 1e3; quiet = []; plays = []; SENSED[:] = level(text, corner); last = max([e[0] + e[1] for e in ev if e[2:] != ("dc",)] + list(CAUSE)); x = np.flatnonzero
    past = []
    for _ in range(6 if HASTY[0] == 2 else ROUNDS[0]):      # a mute that ends and comes back, over and over, takes two passes a round
        u, q = wave(ev, rp0, fall, rel, quiet, 0 if deck else LEAK, plays); t, prt, mute, g, an = solve(text, u, q, ctd, rvd, (LED,)); LAST.update(t=t, prt=prt, mute=mute, g=g, lit=np.interp(t, u, q["rp"]) - an > LIT * led, u=u, q=q); a = t > 0; dd = np.interp(t, u, q["dd"])
        s = np.where(g > 4.5, 1, np.where(g < 1, -1, 0)); i = x(s != 0); f = s[i]; turn = [(t[i[k]], f[k]) for k in range(1, len(f)) if f[k] != f[k - 1] and t[i[k]] > 0]; opens = [w for w, d in turn if d < 0]; early = 0; blip = 0.
        for k in x(mute[:-1] & ~mute[1:] & a[1:] & (dd[1:] > 15)):       # the mute's drive lets go: RELEASE later, and until it is back, the switch is all closed or all open and stays so
            on = x(mute[k + 2:]); j = np.searchsorted(t, t[k] + RELEASE); e = k + 2 + on[0] if len(on) else len(t); early += j < e and bool(len(set(s[j:e])) > 1 or s[j] == 0)
            if j < e < len(t) and not any(t[k] - .3 < z[0] < t[e] + H for z in ev) and not any(t[k] - .3 < z < t[e] + H for z in CAUSE): blip = max(blip, t[e] - t[k])       # it comes back with nothing new from the mains (an event's edge stands up to one step H early in the wave)
        bad = np.r_[False, (np.interp(t, u, q["rp"]) - an < LIT * led) & ~mute & a & (dd > 15), False]; z = x(np.diff(bad.astype(int))).reshape(-1, 2); dark = max((t[min(c, len(t) - 1)] - t[b] for b, c in z), default=0.)      # the LED dark, the mute not on
        b = (t > -.04) & (t < -.001); live = b.any() and not mute[b].any() and g[b].min() > 6       # playing before the event: an amp still muted then proves nothing
        ok = live and not mute[-1] and g[-1] > 4.5 and prt[-1] > 14 and len(turn) == 2 * len(opens) and not early and not blip and dark <= RELEASE
        e = np.flatnonzero(np.diff(np.r_[0, mute.astype(int), 0])).reshape(-1, 2); T = np.r_[t, t[-1] + 1]; edge = u[1:][(q["p1t"][1:] < -7) & (q["p1t"][:-1] > -7)]; new = mutes(T, e, edge if sagged(ev) and not HASTY[0] else ()); again = [c + OPENED for _, c in new if 0 < c + OPENED < ev[-1][0] + (ev[-1][1] if sagged(ev[-1:]) else 0)]
        if len(again) != len(plays) or any(abs(b - c) > .02 for b, c in zip(again, plays)): plays = again; quiet = new; continue      # it has played again before the last event: the next pass has it do so
        if ok and not sagged(ev) or len(new) == len(quiet) and all(abs(b[0] - c[0]) < (H / 4 if sagged(ev) else .02) for b, c in zip(new, quiet)): break      # in a sag always with the circuit's own mute, 1 ms of a loud note being a quarter of a volt
        now = [round(z, 4) for w in new for z in w]
        if HASTY[0] < 2 and now in past: UNSETTLED.append((corner[0], ev)); raise Stopped("the mains' wave and the circuit's mute do not settle")      # it goes in a circle
        past.append(now); quiet = new      # a mute begins at the trip that made it, never a step before: a load taken off that early keeps the detector from tripping at all, and the next pass has no mute
    else:
        if HASTY[0] < 2: UNSETTLED.append((corner[0], ev)); raise Stopped("the mains' wave and the circuit's mute do not settle")      # each pass gives the wave the circuit's own mutes; without a pair that agrees nothing is shown (until 2026-12-26 the last pass counted, and could say 'rides through')
    if not live: return False, None, f"NOT PLAYING before the event (the switch's VGS {g[b].min():.1f} V): NO RESULT"
    R = np.array(opens); wait = []
    if ok:
        rp = q["rp"]; tr = u[1:][(q["p1t"][1:] < -7) & (q["p1t"][:-1] > -7)]; gone = [(z[0], z[0] + z[1]) for z in ev if len(z) == 2 or z[2] in ("quiet", "loud")]; late = []
        for k, (b, c) in enumerate(new):
            if b <= 0 or np.interp(b, t, g) < 4.5: continue      # already open: a long outage takes the 18 V supply, and the mute's drive with it, for a while
            o = R[(R > b) & (R < c)]; o = o[0] if len(o) else c; low = rp[(u >= b - H) & (u <= o + H)].min(); wait.append((b, o, low))
            if o >= c: late.append(f"A MUTE WITHOUT A SEQUENCE, {(c - b) * 1e3:.0f} ms long: the switch never opens in it, the rail down to {low:.1f} V"); continue      # (2026-12-27) every mute is one whole sequence, whatever caused it: no short one, none with the switch closed throughout
            FIRST.append((o - b, corner[0], ev)); sagged(ev) and any(b <= w < min(c, ev[-1][0] + ev[-1][1]) for w in u[1:][(q["p1t"][1:] > -7) & (q["p1t"][:-1] < -7)]) and LETGO.append((corner[0], ev))
            if sagged(ev) and o < c: at, w = float(np.interp(o, u, rp)), max((w for w in tr if w <= o), default=b); e = x((u > w) & (rp < 11)); ra = (u[e[0]] - w) / (o - w) if len(e) else 99.; SAGS.append((ra, at, float(np.interp(o, u, q["dd"])), corner[0], ev)); (ra < RATIO or SAGS[-1][2] < 15) and late.append(f"{(o - w) * 1e3:.0f} ms after the trip, the time to 11 V only {ra:.2f} times that (limit {RATIO}), {at:.1f} V on the rail and {SAGS[-1][2]:.1f} V on the 18 V supply")
            if low < LOW and o - b > LATE: late.append(f"{(o - b) * 1e3:.0f} ms after the mute's drive (limit {LATE * 1e3:.0f}), the rail down to {low:.1f} V")
            r = R[(R > b) & (R < c)]; pr = q["pracn"]
            for y, o2 in zip(r, r[1:]):       # the switch closes again while the mute holds, and opens once more: only for a loss that came since, that lasted long enough for the mains sense or the rail detector, and before the rails run out
                def fell(a):      # the mains sense's own level reached since the loss at a, before the timing node turned: from there on the dump itself moves the level; includes QB's +rail shift (RQA -> rp)
                    k = np.flatnonzero((u >= a) & (u <= o2)); n = np.interp(u[k], t, prt); k = k[:np.flatnonzero(n > n.max() - .2)[-1] + 2]; return (pr[k] < SENSED[0] + SENSED[2] * (SENSED[1] - np.interp(u[k], t, prt)) + SENSED[4] * (rp[k] - SENSED[3])).any()
                own = [z for z in ev if y - H < z[0] < o2 and z[2:] != ("dc",) and (fell(z[0]) or any(z[0] < w <= o2 for w in tr))] or [(z,) for z in CAUSE if y < z < o2]
                if not own: late.append(f"IT OPENS AGAIN BY ITSELF, {o2 - y:.2f} s after it opened, in one mute"); continue
                v = float(np.interp(o2, u, rp)); AGAIN.append((v, o2 - own[0][0], corner[0], ev))
                if v < LOW: late.append(f"again {(o2 - own[0][0]) * 1e3:.0f} ms after another loss in the same mute, the rail down to {v:.1f} V")
            for z in gone:      # and a loss in a running mute that takes the rails has to open it
                if b < z[0] < c and np.interp(z[0], t, g) > 4.5: n = r[r > z[0]]; v = rp[(u >= z[0]) & (u <= (n[0] if len(n) else max(min(c, z[1] + 1.), z[0] + 2 * H)))].min(); v < LOW and not len(n) and late.append(f"never, in a mute that was on when another loss came, the rail down to {v:.1f} V")
            late += [f"{(o - w) * 1e3:.0f} ms after the rail detector's trip (limit {LOUD_LATE[deck] * 1e3:.0f})" for w in tr if b - .02 < w < o and o - w > LOUD_LATE[deck] and any(y <= w < z for y, z in gone)]
        if late: return False, None, ("" if late[0].startswith(("IT", "A MUTE")) else "THE SWITCH OPENS LATE: ") + late[0]
    if full: return ok, wait, opens
    m = x(mute & a); back = float(t[m[-1]] - last) if len(m) and not mute[-1] else None
    return ok, back, f"mutes at {t[m[0]] * 1e3:.0f} ms, opens {len(opens)} x, " + (f"plays {back:.2f} s after the mains is back" if back is not None else "STILL MUTED at the end") + (", UN-MUTED WITH THE SWITCH MOVING" if early else "") + (f", THE MUTE LETS GO FOR {blip * 1e3:.0f} ms and comes back" if blip else "") + (f", THE SWITCH'S LED DARK FOR {dark * 1e3:.1f} ms WITHOUT THE MUTE" if dark > RELEASE else "") if len(m) else "rides through"


def phases(text, c, first=(0, .3)):      # the moments of one whole sequence after its cause, s: the switch open, its LED lit again, closed, the mute let go
    case(text, c, [first]); at = {}
    for a, n in order()[2]: at[n] = a
    if not {"mute-", "closed+", "lit+", "open+"} <= set(at): raise SystemExit(f"dropouts: no whole sequence in {c[0]} to put a second event into: NO RESULT")
    return at["open+"], at["lit+"], at["closed+"], at["mute-"]


def phase(text, c):      # a second loss, and a second trip of the rail detector, at every moment of a sequence: from the first trip until 1 s after the un-mute, every 100 ms, and every 20 ms within 0.2 s of the four moments at which something changes
    P = phases(text, c); X = sorted({round(float(x), 3) for x in np.concatenate([np.arange(.31, P[3] + 1., .1)] + [np.arange(p - .2, p + .2001, .02) for p in P]) if x > .305})
    for x in X: yield from ([(0, .3), (x, .15)], [(0, .3), (x, .4)], [(0, .3), (x, .02, "trip")])


LENGTH = [[(0, l / 1e3, *k)] for l in range(5, 601, 5) for k in ((), ("trip",))]      # one loss, one trip, of every length: the mains or the rails back just as the dump, the veto or the switch is on its way


def spots(P): return sorted({round(float(x), 3) for x in (.02, .05, .08, .15, .5, 1.2, P[1] - .05, P[1] + .02, P[2] + .05, (P[2] + P[3]) / 2, P[3] - .1, P[3] - .02, P[3] + .02, P[3] + .06, P[3] + .12, P[3] + .5)})


def dcs(text, c):      # 3 V of DC of either sign at the output, at every stage of a sequence: the switch opens as fast as in a playing amp, or is open and stays so
    return [[(0, .02, "trip"), (x, v, "dc")] for x in spots(phases(text, c, (0, .02, "trip"))) for v in (3., -3.)]


def leds(text, c):      # the switch's driver off by itself for 1, 5 and 20 ms at every stage of a sequence. (deck, events, name)
    return [(FLICK(text, l, x), [(0, .3)], x, f"the driver off for {l} ms at {x:.2f} s") for x in spots(phases(text, c)) for l in (1, 5, 20)]


def chance(i):      # case i of the scan that knows nothing of the block: two or three losses, 5 ms to 3 s long (every length on a logarithmic scale as likely), 0 to 12 s apart, any corner, the mains anywhere from 108 to 132 V. (corner, mains, events)
    r = np.random.default_rng(20261227 * 1000 + i); c = CORNERS[r.integers(8)]; f = r.uniform(1, 132 / 108); ev = []; t = 0.
    for _ in range(int(r.integers(2, 4))): l = round(float(np.exp(r.uniform(np.log(.005), np.log(3.)))), 4); ev.append((round(t, 4), l)); t += l + float(r.uniform(0, 12.))
    return c, f, ev


def luck(text, i):
    global LIGHT, HOLDUP
    c, f, ev = chance(i); was = LIGHT, HOLDUP; LIGHT, HOLDUP = LIGHT * f, HOLDUP * f
    try: return (*case(text[c[1]], (c[0], c[1], c[2] * f, *c[3:]), ev)[:3], f"#{i} {c[0]}, {108 * f:.1f} V: " + ", ".join(f"{l * 1e3:.0f} ms at {a:.2f} s" for a, l in ev))
    finally: LIGHT, HOLDUP = was


def order():      # the order of the block's events in case()'s last solution, and how long the switch had been closed when the mute's drive let go for the last time
    if not LAST: return [], None, []      # the solver stopped
    t, u, q = LAST["t"], LAST["u"], LAST["q"]; E = []
    for n, x, y in (("mute", t, LAST["mute"]), ("closed", t, LAST["g"] > 4.5), ("open", t, LAST["g"] < 1), ("lit", t, LAST["lit"]), ("14.5 V", t, LAST["prt"] > 14.5), ("19.4 V", t, LAST["prt"] > 19.4), ("trip", u, q["p1t"] < -7), ("mains", u, q["pracn"] > SENSED[0])):
        E += [(x[k + 1], n + "-+"[int(y[k + 1])]) for k in np.flatnonzero(y[1:] != y[:-1]) if x[k + 1] > -.001]
    E.sort(); c = [a for a, n in E if n == "closed+"]; m = [a for a, n in E if n == "mute-"]
    return [n for _, n in E], (m[-1] - c[-1] if c and m else None), E


def ahead(first, unit=""):
    a, w = min(first, default=(np.inf, "")); return f"; the mute on at least {a * 1e3:.1f} ms before the switch begins to open (at {w}{unit})" if a < np.inf else ""


def lead(E):      # how long the mute's drive had been on when the switch began to open (VGS under 4.5 V), the least of a case, s; under 0 where it was not on
    on = None; least = np.inf
    for a, n in E:
        on = a if n == "mute+" else None if n == "mute-" else on
        if n == "closed-": least = min(least, a - on if on is not None else -1.)
    return least


def meets(text, c):      # (name, first, last, x -> (deck, events)): one length or start each, in ms
    w = case(text, c, [(0, .3)])[1]; E = order()[2]; at = {n: a * 1e3 for a, n in E}; un, cl, lit, op = .3 + w, at["closed+"], at["lit+"], at["closed-"]
    yield "a trip of the rail detector alone, its length", 40, 120, lambda x: (text, [(0, x / 1e3, "trip")])
    yield "a loss, its length", 40, 120, lambda x: (text, [(0, x / 1e3)])
    yield "the mains at 80 %, its length", 80, 150, lambda x: (text, [(0, x / 1e3, .8)])
    yield "a quiet loss 0.4 s after an un-mute, its length", 40, 220, lambda x: (text, [(0, .3), (un + .4, x / 1e3, "quiet")])
    yield "a loss of 60 ms around the moment the switch opens, its start against it", -40, 60, lambda x: (text, [(0, .02, "trip"), ((op + x) / 1e3, .06)])
    for n, z in (("the switch's driver lights again", lit), ("the switch has closed", cl), ("the mute lets go", un * 1e3)):
        yield f"a loss of 60 ms around the moment {n}, its start against it", -60, 60, lambda x, z=z: (text, [(0, .3), ((z + x) / 1e3, .06)])
        yield f"a trip of 20 ms around the moment {n}, its start against it", -60, 60, lambda x, z=z: (text, [(0, .3), ((z + x) / 1e3, .02, "trip")])
    yield "the switch's driver off by itself, for how long", .5, 20.5, lambda x: (FLICK(text, x), [(0, .0005)])


def meet(text, c):      # every scan: coarse, then fine wherever the order of events changes from one coarse point to the next
    total = failed = stops = 0
    for name, a, b, make in meets(text, c):
        seen = {}; bad = []; room = []; stop = []; first = []
        def run(x):
            ok, _, say = tries(lambda d: case(*(lambda z: (z[0], c, z[1]))(make(x + d / 2)))); o, r, E = order()
            if ok is None: stop.append(x); print(f"  STOP  {c[0]}: {name} {x:g} ms: {say}", flush=True); return
            seen[x] = o; r is not None and room.append((r, x)); first.append((lead(E), x))
            if not ok: bad.append(x); print(f"  FAIL  {c[0]}: {name} {x:g} ms: {say}", flush=True)
        X = [float(x) for x in np.arange(a, b + 1e-9, STEP)]; any(run(x) for x in X); found = []; X = [x for x in X if x in seen]
        for x, y in zip(X, X[1:]):
            if seen[x] != seen[y]:
                any(run(float(z)) for z in np.arange(x + FINE, y - 1e-9, FINE)); Z = sorted(z for z in seen if x <= z <= y)
                for p, q in zip(Z, Z[1:]):
                    if seen[p] != seen[q]: found.append((q, swap(seen[p], seen[q])))
        n = len(seen); total += n + len(stop); failed += len(bad); stops += len(stop); r = min(room, default=(np.inf, 0))
        print(f"  {'FAIL' if bad else 'STOP' if stop else 'PASS'}  {c[0]:18s} {name}, {a:g} to {b:g} ms: {n + len(stop)} cases, {len(bad)} FAIL, {len(stop)} without a result; the switch closed at least {r[0] * 1e3:.0f} ms before the mute lets go (at {r[1]:g} ms){ahead(first, ' ms')}", flush=True)
        for x, w in found: print(f"          they meet at {x:g} ms: {w}", flush=True)
    return total, failed, stops


def fade(text, f, g, wire):      # the LED's light goes over f ms, stays away g ms and is back at once, half a second into a playing amp. wire: a bad joint in its lead, the driver still on; else the driver itself weakens, its base robbed
    a = .55; b = a + f / 1e3; c = b + g / 1e3; lim = lambda top: f"pwl(time,0,40m,{a - 1e-4:.6f},40m,{a:.6f},{top},{b:.6f},0,{c:.6f},0,{c + 1e-4:.6f},40m,100,40m)"
    if wire: return text.replace("\nXSPK prlb prc ", "\nXSPK prlb prcx ").replace("\nRLDK prlb prc ", f"\nBFD prcx prc I=min(V(prcx,prc)*10,{lim('20m')})\nRLDK prlb prcx ")
    return text.replace("\nRLDK ", f"\nBFD prq1b 0 I=min(0.05*max((V(rp)-V(prla))/2k-{lim('20m')},0)+(time>{b:.6f})*(time<{c:.6f})*V(prq1b)/100,max(V(prq1b),0)/100)\nRLDK ")


def fades(text, c):      # the three ways an LED goes out slowly: its driver, its lead, and the mains sagging with it (to 0.8, 0.65, 0.5, 0.35 and 0.2 of itself)
    total = failed = stops = 0
    for name, cases in (("the LED's driver weakens", [(lambda d, f=f, g=g: fade(text, f, g + d, False), lambda d: [(0, .0005)], f"{f} ms, dark {g} ms") for f, g in FADES]), ("a bad joint in the LED's lead", [(lambda d, f=f, g=g: fade(text, f, g + d, True), lambda d: [(0, .0005)], f"{f} ms, dark {g} ms") for f, g in FADES]),
                        ("the mains sags", [(lambda d: text, lambda d, f=f, g=g, k=k: [(0, (f + g + d) / 1e3, k, f / 1e3)], f"to {k} in {f} ms, {g} ms there") for f, g in FADES if g in (5, 30) for k in (.8, .65, .5, .35, .2)])):
        bad = stop = 0; room = []; first = []
        for deck, ev, w in cases:
            if deck(0) == text and not isinstance(ev(0)[0][2:3] and ev(0)[0][2], float): raise SystemExit("dropouts: a fade that changes nothing: NO RESULT")
            ok, _, say = tries(lambda d: case(deck(d), c, ev(d))); _, r, E = order(); r is not None and room.append((r, w)); first.append((lead(E), w)); bad += ok is False; stop += ok is None
            if not ok: print(f"  {'STOP' if ok is None else 'FAIL'}  {c[0]}: {name}: {w}: {say}", flush=True)
        r = min(room, default=(np.inf, "")); total += len(cases); failed += bad; stops += stop
        print(f"  {'FAIL' if bad else 'STOP' if stop else 'PASS'}  {c[0]:18s} {name}: {len(cases)} cases, {bad} FAIL, {stop} without a result; the switch closed at least {r[0] * 1e3:.0f} ms before the mute lets go ({r[1]}){ahead(first)}", flush=True)
    return total, failed, stops


def swap(a, b):      # what changes between two orders
    k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b))); return f"after '{a[k - 1] if k else 'the start'}' comes '{b[k] if k < len(b) else 'nothing'}', not '{a[k] if k < len(a) else 'nothing'}'"


def dc(text, c, ev):
    try: s = dc_(text, c, ev); return bool(s[0]), *s[1:]
    except Stopped as e: return None, None, stopped(e)


def dc_(text, c, ev):      # 3 V of DC at the output: from the step to the opening, against the same in a playing amp. Where the switch is open as it comes, or closes on it before the detector has seen it, the last moment at which it isn't open counts
    def at(E):
        u, q = wave(E, c[2], c[4], c[5], [], 0 if c[1] else LEAK, []); t, _, mute, g, *_ = solve(text, u, q, c[3], c[6]); a = E[-1][0]; k = np.flatnonzero((t > a) & (g >= 1)); end = t[-1] - .5
        return (0. if not len(k) else np.inf if t[k[-1]] > end else t[k[-1]] - a), float(np.interp(a, t, g))
    SENSED[:] = level(text, c); n, g0 = at([(0., math.copysign(3., ev[-1][1]), "dc")]); w, g1 = at(ev); ok = g0 > 6 and n < 1 and w <= 1.1 * n
    return ok, None, f"{ev[-1][1]:+g} V of DC: the switch open for good {w * 1e3:.0f} ms after it came, in a playing amp {n * 1e3:.0f} (VGS before it {g1:.1f} and {g0:.1f} V)"


def levels(text, name):      # what the tool puts in by hand, against the deck's own parts: the detector's four senses falling and rising, the mains sense, the hold-ups' falls and what the supplies stand under them. More than 0.15 V or 10 % off stops the tool
    P = {w[0]: w for w in (l.split() for l in text.splitlines()) if len(w) > 3}; N = {"": 1, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6}
    def v(n): m = re.fullmatch(r"([0-9.eE+-]+?)(meg|[pnumk]?)", P[n][3].lower()); return float(m[1]) * N[m[2]]
    amp = lambda n: float(re.search(rf"(?m)^{n} \S+ \S+ I=([0-9.eE+-]+)", text)[1]); ref = float(re.search(r"(?m)^XPRF.*vr=(\S+)", text)[1]); off = lambda n: abs(float(re.search(rf"(?m)^B\w+ {n} 0 V=.*V\(r[pn]h\)([+-][0-9.]+)", text)[1]))
    up = lambda a, b, h, o: v(a) * (ref * (1 / v(a) + 1 / v(b) + 1 / v(h)) - o / v(h)); down = lambda a, b, h, z, o: (lambda n: n - (ref - n) * v(b) / v(a))(o * v(z) / (v(h) + v(z))); LOW_, HIGH = -14.96, .6      # the comparators' line, tripped and not
    H_, M_ = ("RP1H1", "RP1H2", "RP1HH"), ("RP1M1", "RP1M2", "RP1MH"); rows = [("+ hold-up trips, V", HELD, up(*H_, HIGH), .15), ("+ hold-up lets go, V", HFREE, up(*H_, LOW_), .15), ("+ rail trips, V", TRIP, up(*M_, HIGH), .15), ("+ rail lets go, V", FREE, up(*M_, LOW_), .15),
        ("mains sense, ms", SENSE * 1e3, v("CAC") * v("RAC") * 1e3, 4.7), ("+ hold-up falls, V/s", HFALL, amp("BIPH") / v("CHUP"), 1.24), ("- hold-up falls, V/s", .83 * HFALL, amp("BINH") / v("CHUN"), 1.03), ("18 V supply under the + hold-up, V", 2., off("dd"), .01), ("-15 V supply under the - hold-up, V", 3., off("vee15"), .01)]
    K_, Z_ = ("RP1N1", "RP1N2", "RP1Z1", "RP1Z2"), ("RP1K1", "RP1K2", "RP1Y1", "RP1Y2"); print(f"dropouts: the {name} deck's levels (tool / deck): " + "; ".join(f"{a} {b:.4g} / {c:.4g}" for a, b, c, _ in rows) + "; not in the tool, which lets go no later without them: - hold-up {:.1f} and {:.1f}, - rail {:.1f} and {:.1f} V".format(down(*K_, HIGH), down(*K_, LOW_), down(*Z_, HIGH), down(*Z_, LOW_)))
    hz = set(re.findall(r"sin\(2\*pi\*([0-9.]+)\*time\)", "\n".join(l for l in text.splitlines() if l.startswith(("BSA ", "BSB "))))); wrong = [a for a, b, c, d in rows if abs(b - c) > d] + (["the mains' frequency"] if {float(z) for z in hz} != {MAINS} else [])
    if wrong: raise SystemExit(f"dropouts: not the {name} deck's levels: {', '.join(wrong)}: NO RESULT")


def tree():
    r = lambda *a: subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(__file__)), *a], capture_output=True, text=True).stdout.strip()
    return (r("rev-parse", "--short=9", "HEAD") or "unknown") + (" with changes" if r("status", "--porcelain", "-uno") else "")


def main(decks, args):
    only = next((a[5:] for a in args if a.startswith("only=")), ""); E = (ONE + TWO + SAG + PULSE)[::12 if "quick" in args else 1]; text = [open(d).read() for d in decks]; bad = n = stops = 0; longest = 0.
    c = CORNERS[0]
    print(f"dropouts: the block's elements and models, hot deck {block_hash(text[0])}, cold deck {block_hash(text[1])}; tool {hashlib.sha256(open(os.path.abspath(__file__), 'rb').read()).hexdigest()[:9]}")
    print(f"dropouts: a shunt of -0.5 V lets the note through {release(text[0]) * 1e3:.1f} ms after its drive has let go (gate at -{THROUGH} V): the limit for the mute's gaps and the switch's LED")
    for t, name in zip(text, ("hot", "cold")):      # the tool sets RVD itself and carries the timing node's supply as a wave: a deck built otherwise isn't the circuit it judges
        v = float(re.search(r"(?m)^RVD \S+ \S+ (\S+)", t)[1]) / VETO; assert min(abs(v - z) for z in (.94, 1., 1.06)) < 1e-3 and TIMING[0] in t, f"the {name} deck: RVD {v * VETO:.6g} ohm, the tool's {VETO:g}; or the timing node isn't on the hold-up"
        levels(t, name)
    drop = lambda n: lambda t: "\n".join(l for l in t.splitlines() if l.split()[:1] != [n]) + "\n"; put = lambda *z: lambda t: t.replace(*z); high = CORNERS[6]; mid = CORNERS[7]
    for name, broken, k, ev, sign in (("without " + CURE + ", the hold filled slowly", lambda t: SLOW(drop(CURE)(t)), CORNERS[1], [(0, 3.)], "LATE"),      # the planted faults
                                      ("as the block was until 2026-12-27, a second loss as its hold runs out", BEFORE, mid, lambda w: [(0, .3), (.3 + w + 1., .15)], "STILL MUTED"),
                                      ("with the hysteresis from the timing node, CDK on the LED's anode and the latch locked out until the amp is muted, the mains fading slowly over the sense's level", HALFWAY, (mid[0].replace("cold", "hot"), 0, 31.4, *mid[3:]), [(0, .5)], "SEQUENCE"),
                                      ("with CDK on the LED's anode, a bad joint in the LED's lead", lambda t: fade(put("\nCDK prb3a ", "\nCDK prla ")(t), 100, 5, True), high, [(0, .0005)], "WITHOUT A SEQUENCE"),
                                      ("whose veto isn't held off outside a dump", put("\nRVIB prdm prvib 1Meg", "\nRVIB prdm prvib 100Meg"), CORNERS[4], [(0, .13)], "STILL MUTED"),
                                      ("whose LED goes dark by itself", put(*CYCLES), c, [(0, .13)], "BY ITSELF"), ("whose LED goes dark by itself", put(*CYCLES), c, [(0, .13), (3.45, .01)], "BY ITSELF"),
                                      ("without RB3H and CDK, the driver off for 4 ms", lambda t: FLICK(DARK(t), 4), CORNERS[5], [(0, .0005)], "WITHOUT THE MUTE")):
        t = text[k[1]]
        if callable(ev):      # an event set by the un-mute: the broken deck's own
            case(broken(t), k, [(0, .3)]); m = LAST and np.flatnonzero(LAST["mute"] & (LAST["t"] > 0)); ev = ev(float(LAST["t"][m[-1]]) - .3) if LAST else [(0, .3)]
        s = tries(lambda d: case(broken(t), k, ev[:-1] + [(ev[-1][0] + d / 1e3, *ev[-1][1:])])); caught = sign in s[2] and broken(t) != t; bad += not caught
        print(f"  {'PASS' if caught else 'FAIL'}  control, the {'cold' if k[1] else 'hot'} deck {name}: {s[2]}", flush=True)
    for k in (c, CORNERS[4]):      # a real loss just too short for the mains sense, as the driver's LED goes dark by itself: it didn't open the switch, and must not count as the cause. 3 ms longer than it takes, it does
        L = level(text[k[1]], k); p0 = k[2] - (.6 if k[4] > 50 else 1.7); lost = SENSE * math.log(LIGHT / (L[0] + SENSED[2] * (L[1] - 17.))); s = case(put(*CYCLES)(text[k[1]]), k, [(0, .13), (3.53 - lost + .03, lost - .012, "quiet")]); caught = "BY ITSELF" in s[2]; bad += not caught
        print(f"  {'PASS' if caught else 'FAIL'}  control, the {'cold' if k[1] else 'hot'} deck whose LED goes dark by itself just after a loss of {(lost - .012) * 1e3:.0f} ms, too short for its mains sense (level {L[0]:.2f} V at {L[1]:.1f} V on the timing node): {s[2]}", flush=True)
    for k in (CORNERS[1],):      # hot, loud, low with muted +rail recharged (+5 V over rp0): a loss too short even at the recharged rail's level must still fail as BY ITSELF
        L = level(text[k[1]], k); lost = SENSE * math.log(LIGHT / (L[0] + L[2] * (L[1] - 20.) + L[4] * 5.)); s = case(put(*CYCLES)(text[k[1]]), k, [(0, .13), (3.53 - lost + .03, lost - .015, "quiet")]); caught = "BY ITSELF" in s[2]; bad += not caught
        print(f"  {'PASS' if caught else 'FAIL'}  control, hot loud low (recharged +rail) whose LED goes dark by itself just after a loss of {(lost - .015) * 1e3:.0f} ms, too short for its mains sense: {s[2]}", flush=True)
    late = phases(text[1], mid)[3] - .2      # and an event late in a mute, 0.2 s before it would end: a real loss opens the switch once more, and is the cause; the driver going dark just after a loss of 20 ms, which opens nothing, is not
    for t, l, want, say in ((text[1], .4, True, "one more opening for a loss of its own, the mains away for 400 ms late in a running mute"), (FLICK(text[1], 60, late + .03), .02, False, "a loss of 20 ms late in a running mute, and the driver dark by itself just after it")):
        s = tries(lambda d: case(t, mid, [(0, .3), (late + d / 1e3, l)])); caught = s[0] is want and ("opens 2 x" if want else "BY ITSELF") in s[2]; bad += not caught
        print(f"  {'PASS' if caught else 'FAIL'}  control, the cold deck, {say}: {s[2]}", flush=True)
    PULLED[0] = True; s = case(text[0], CORNERS[3], [(0, .105, .2, .1)]); PULLED[0] = False; caught = "OPENS LATE" in s[2]; bad += not caught
    print(f"  {'PASS' if caught else 'FAIL'}  control, a sag whose rail follows the mains down in 20 ms, which no load can do: {s[2]}", flush=True)
    FLAT[0] = True; s = case(text[0], CORNERS[0], [(0, 3., .2, .02)]); FLAT[0] = False; caught = "OPENS LATE" in s[2]; bad += not caught
    print(f"  {'PASS' if caught else 'FAIL'}  control, a muted amp that goes on taking {IDLE:g} V/s from a rail under {TRIP:g} V: {s[2]}", flush=True)
    LAG[0], was = .002, LAG[0]; s = case(text[1], CORNERS[4], [(0, .3, .3, 1e-3)]); LAG[0] = was; caught = "OPENS LATE" in s[2]; bad += not caught
    print(f"  {'PASS' if caught else 'FAIL'}  control, a rail detector that trips 2 ms late: {s[2]}", flush=True)
    EARLY[0] = .013; s = case(text[1], CORNERS[4], [(0, .075, .35, 1e-3)]); EARLY[0] = np.inf; caught = s[0] is True and "opens 1 x" in s[2]; bad += not caught
    print(f"  {'PASS' if caught else 'FAIL'}  one whole sequence all the same (2026-12-27), a detector that lets go 13 ms after its trip, the mains still down: {s[2]}", flush=True)
    global HFREE; was, HFREE = HFREE, HELD + .5; s = case(text[1], CORNERS[4], [(0, 1.005, .8, 1.)]); HFREE = was; caught = s[0] is True and "opens 1 x" in s[2]; bad += not caught
    print(f"  {'PASS' if caught else 'FAIL'}  one whole sequence all the same (2026-12-27), a detector that lets go 0.5 V over its trip: muting takes {HLOAD:g} V of load off the hold-up: {s[2]}", flush=True)
    now = held(CORNERS[4])[0]      # a mute read a step before its trip never settles: that has to be no result. The third line shows what the tool said to it until 2026-12-26
    for HASTY[0], want, name in ((1, None, "a mute read a step before its trip"), (2, True, "the same with the last pass believed, as until 2026-12-26: it must seem to pass, or this control shows nothing")):
        s = case(text[1], CORNERS[4], now); caught = s[0] is want and (want is None and "do not settle" in s[2] or want and "rides through" in s[2]); bad += not caught
        print(f"  {'PASS' if caught else 'FAIL'}  control, {name}: {s[2]}", flush=True)
    T_ = np.arange(0, .1, 5e-5); m_ = (T_ >= .01) & (T_ < .03) | (T_ >= .031) & (T_ < .08); e_ = np.flatnonzero(np.diff(np.r_[0, m_.astype(int), 0])).reshape(-1, 2)      # two mutes 1 ms apart, and the rail detector's trip 1 ms after each begins, both its cause and neither
    for JOIN[0], want, name in ((JOIN[0], True, "two mutes 1 ms apart, a trip of the rail 1 ms after each began, are two and keep their beginnings"), (4., False, "the same with the 2 ms window of before 2026-12-27: it must move them, or this control shows nothing")):
        z = mutes(T_, e_, (.011, .032)); same = len(z) == 2 and all(abs(a - b) < 1e-4 for a, b in zip([x for w in z for x in w], (.01, .03, .031, .08))); caught = same is want; bad += not caught
        print(f"  {'PASS' if caught else 'FAIL'}  control, {name}: " + ", ".join(f"{1e3 * a:.1f} to {1e3 * b:.1f} ms" for a, b in z), flush=True)
    JOIN[0] = 1.01
    HASTY[0] = 0; LETGO.clear(); SAGS.clear(); MOVED.clear(); FIRST.clear(); AGAIN.clear(); UNSETTLED.clear()      # what the planted faults did isn't the block's
    seeds = next(([int(z) for z in a[7:].split(":")] for a in args if a.startswith("random=")), None)
    for c in [] if seeds else SIGNS if "signs" in args else EDGES if "edge" in args else CORNERS + LATEST if "sags" in args else CORNERS:
        if not re.search(only, c[0]): continue
        if "meet" in args: M = [w(text[c[1]], c) for w in (meet, fades)]; n += sum(m[0] for m in M); bad += sum(m[1] for m in M); stops += sum(m[2] for m in M); continue
        T = text[c[1]]; w = case(T, c, [(0, .3)])[1]; near = [[(0, .3), (.3 + w + g, b)] for g in (0, .2, .5, 1., 1.5, 2.) for b in (.05, .15, .4, 3.)][::8 if "quick" in args else 1] if w else []      # w: the mute's drive lets go
        print(f"  {c[0]}: the mains sense's level, read from the deck: {level(T, c)[0]:.2f} V with the timing node at {level(T, c)[1]:.1f} V, {level(T, c)[2]:.3f} V more for every volt less there", flush=True)
        some = lambda name: name in args or not {"losses", "sags", "edge", "signs", "phase", "length", "dc", "led"} & set(args) and name in ("losses", "sags", "phase", "length", "dc", "led"); thin = slice(None, None, 12 if "quick" in args else 1)
        for name, cases in (("losses", near + E if some("losses") else []), ("sags", SAG + held(c) if "sags" in args else []), ("the edge", [[(0, .3), (.3 + w + g, l, "quiet")] for g, l in EDGE if "edge" in args or l * 50 % 1 < 1e-6 or l * 50 % 1 > 1 - 1e-6] if w and {"edge", "signs"} & set(args) else []),
                            ("a second event at every moment", list(phase(T, c))[thin] if some("phase") else []), ("every length", LENGTH[thin] if some("length") else []), ("DC at every stage", dcs(T, c)[thin] if some("dc") else []), ("a dark LED at every stage", leds(T, c)[thin] if some("led") else [])):
            far = 0.; failed = m = stop = 0
            for ev in cases:
                deck, what = T, ""; CAUSE.clear()
                if isinstance(ev, tuple): deck, ev, z, what = ev; CAUSE.append(z)
                seen = len(AGAIN); ok, wait, say = tries(lambda d: (dc if ev[-1][2:] == ("dc",) else case)(deck, c, ev[:-1] + [(ev[-1][0] + d / 1e3, *ev[-1][1:])])); n += 1; m += 1; failed += ok is False; stop += ok is None; far = max(far, wait or 0)
                if not ok or ev[-1][2:] == ("dc",): print(f"  {'PASS' if ok else 'STOP' if ok is None else 'FAIL'}  {c[0]}: " + " then ".join(f"{e[1] * 1e3:.0f} ms at {e[0]:.2f} s" + ("" if len(e) == 2 else f" ({'mains x ' if isinstance(e[2], float) else ''}{e[2] if isinstance(e[2], str) else round(e[2], 2)})") if e[2:] != ("dc",) else f"DC at {e[0]:.2f} s" for e in ev) + (f", {what}" if what else "") + ": " + say, flush=True)
                if name == "losses":
                    for v, d, *_ in AGAIN[seen:]: print(f"        {c[0]}: {ev}: opens once more in the running mute, {d * 1e3:.0f} ms after the loss, the + rail {v:.1f} V: {'PASS' if ok else 'FAIL'}", flush=True)
            CAUSE.clear()
            if name == "sags" and m and took(c[2], c[4]) and "quick" not in args:      # muting has to have let the detector go with the mains still low, or the latch's work was not on trial at this load
                L_ = [z for z in LETGO if z[0] == c[0] and abs(z[1][0][1] - 5) < .01]; n += 1; bad += not L_; print(f"  {'PASS' if L_ else 'FAIL'}  {c[0]}: with the mains held at the trip level the detector let go by itself in {len(L_)} runs" + ("; each went through the full sequence" if L_ else ": NOT ON TRIAL"), flush=True)
            if m: print(f"  {'FAIL' if failed else 'STOP' if stop else 'PASS'}  {c[0]:18s} {name}: {m} cases, {failed} FAIL, {stop} without a result; plays again at most {far:.2f} s after the mains is back", flush=True)
            bad += failed; stops += stop; longest = max(longest, far)
    if seeds:
        failed = stop = 0; far = 0.
        for i in range(*seeds):
            ok, wait, say, what = luck(text, i); n += 1; failed += ok is False; stop += ok is None; far = max(far, wait or 0)
            if not ok: print(f"  {'STOP' if ok is None else 'FAIL'}  {what}: {say}", flush=True)
        print(f"  {'FAIL' if failed else 'STOP' if stop else 'PASS'}  losses at random, seeds {seeds[0]} to {seeds[1] - 1}: {seeds[1] - seeds[0]} cases, {failed} FAIL, {stop} without a result; plays again at most {far:.2f} s after the mains is back", flush=True); bad += failed; stops += stop; longest = max(longest, far)
    if FIRST: a, b = min(FIRST), max(FIRST); print(f"  from the mute's drive to the switch open {a[0] * 1e3:.1f} ms ({a[1]}: {a[2]}) to {b[0] * 1e3:.1f} ms ({b[1]}: {b[2]}), in {len(FIRST)} mutes")
    if AGAIN: v, d, w, ev = min(AGAIN, key=lambda z: z[0]); print(f"  the switch opened once more in a running mute {len(AGAIN)} times, each for a loss of its own: {min(z[1] for z in AGAIN) * 1e3:.0f} to {max(z[1] for z in AGAIN) * 1e3:.0f} ms after it, the + rail at least {v:.1f} V then (limit {LOW:.0f}; {w}: {ev})")
    if SAGS: ra, v, _, w, ev = min(SAGS, key=lambda z: z[0]); print(f"  in a sag the switch opened {len(SAGS)} times; from the trip to 11 V on the rail " + (f"at least {ra:.2f} times as long as from the trip to the opening (limit {RATIO}; {v:.1f} V then; {w}: {ev})" if ra < 99 else "never came to pass") + f"; at the openings the + rail at least {min(z[1] for z in SAGS):.1f} V, the 18 V supply at least {min(z[2] for z in SAGS):.1f} V (limit 15)")
    if UNSETTLED: print(f"  {len(UNSETTLED)} runs in which the mains' wave and the circuit's mute did not settle: no result, played again a little later ({UNSETTLED[0][0]}: {UNSETTLED[0][1]})")
    print(f"dropouts: {bad} FAIL of {n} cases, {stops} without a result (the solver stopped), {len(MOVED)} moved by under 1 ms to get past a stop; " + (f"plays again at most {longest:.2f} s after the mains is back" if longest else "the longest wait until it plays again is not measured in this mode") + (" (a part of the grid)" if only or "quick" in args or seeds or {"losses", "sags", "edge", "signs", "meet", "phase", "length", "dc", "led"} & set(args) else ""))
    print(f"dropouts: simulated {hashlib.sha256(' '.join(sorted(RAN)).encode()).hexdigest()[:9]}: {len(RAN)} runs, {sum(v == 'new' for v in RAN.values())} new, {sum(v == 'saved' for v in RAN.values())} read from the saved ones; judged by {hashlib.sha256(open(os.path.abspath(__file__), 'rb').read()).hexdigest()[:9]}, commit {tree()}"); return bool(bad or stops or PRINTED) or not n


if __name__ == "__main__":
    A = [a for a in sys.argv[1:] if a.endswith(".cir")]; K = [a for a in sys.argv[1:] if not a.endswith(".cir")]
    if len(A) != 2 or [k for k in K if k not in ("quick", "losses", "sags", "edge", "signs", "meet", "phase", "length", "dc", "led") and not k.startswith(("only=", "random="))]: raise SystemExit(__doc__)
    sys.exit(int(main(A, K)))
