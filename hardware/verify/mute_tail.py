"""mute_tail.py (2026-12-23, ruling R040 on the whole trace): what the speaker gets after a mute, against the ordinary end of the same note.

EVENT is a run in which the amp mutes while playing (a mains loss, a fault); NOTE the same amp and note with the note itself ending abruptly,
no mute, the mains on. A mute may do whatever the end of the note does: at every instant after the drive stops, in each of three bands at the
cone, EVENT's envelope must stay under NOTE's raised by 0.5 dB plus the band's bar (8.67 mV at the terminal, the silent power event's, as a sine
at the band's worst frequency).

The switch's own cut: from 6 ms on, what is above 500 Hz at the terminal stays under the idle-click bar or 55 dB under the playing peak, whichever is larger (R151): while a full-power
note is still in the room its own scale is the right one, and after a soft note or none the bar is. Until 6 ms that band follows the note's end like the others.

Alignment, the same for every amp: t = 0 is THE DRIVE STOPPING, read from each run by one rule at one node, the first one after the mute's
element (UH-20: mw): that node high-passed at half the note's frequency, its trailing one-cycle maximum, falls 20 dB under its playing level (its largest from 50 ms before the event on: with the mains lost just after an un-mute the note
only comes up during the event) and stays there. (The high-pass leaves out what the coupling capacitors do there afterwards, which is part of what is judged.)
Time: NOTE's envelope is looked up within half a period of the band's lower edge either way (25 ms, 6.3 ms, 1 ms): which of two swings in one
band comes first inside that time cannot be told apart by ear.
Leak-through: after a mains loss the guitar goes on playing, and the mute holds it down until the switch opens. That is judged by the during-playing rule
(R024: at least 40 dB under the speaker's peak while playing), read as the note's harmonics up to 20 kHz fitted to the power amp's output (column out, node after the
mute) from 6 ms after the drive stops to its end. The bands judge a run without it: the same output less the fitted leak, through the switch's own parts out of the event's
deck (deck=), gates as recorded; the tool prints how closely that replay gives the event's trace with the leak left in, and fails over 2 mV or 5 % of the cut. leak=0: the bands as recorded.
Point of the cycle: a note cut at another point of its cycle ends with another burst, so NOTE must stop where EVENT does. The distance is printed, in cycles of f
(the note's own phase: t = 0 times f in each run; both runs' notes start at the same time), and over MATCH the row is VOID, neither passed nor failed. A steady note cut at every
hundredth of its cycle: 0.01 apart changes the burst from 80 to 500 Hz by at most 0.27 dB, 0.02 by 0.53 dB, 0.07 by 1.7 dB; 0.5 dB is the whole allowance. The change of the note's end that matches is printed.
Level: after a mains loss the rails have sagged and the note is quieter than NOTE's, so NOTE's envelope is scaled by the ratio of the two
speaker levels (RMS over the 20 ms before t = 0), never up.
Cone: the terminal voltage into Re 6.4, Le 0.6 mH, Res 53 || Lces 19.9 mH || Cmes 176 uF; the cone's acceleration. Bands 20-80, 80-500 and
500-20000 Hz, causal 2nd-order Butterworth each way; envelope: |x|'s trailing maximum over half a period of the band's lower edge.
Floor: the larger envelope of the two runs over the last 20 ms of the window, where both amps are silent: the solver's noise. (The earlier form
took the runs' difference while playing, which is the difference between two notes, not a noise, and left the top band unresolved.)

usage: mute_tail.py EVENT NOTE f=1000 after=T deck=EVENT.cir [cols=NAMES ncols=NAMES] [nafter=T] [node=mw] [t1=0.25] [out=ENVELOPES.npz]
EVENT, NOTE: ngspice wrdata with wr_singlescale (time, then the columns named; spk and the node must be there, and out, g, s for the replay); after: the event's own start in
EVENT (the mains loss), and NOTE's end is looked for from the same instant on, or from nafter. SPDX-License-Identifier: AGPL-3.0-or-later"""
import io, os, re, shutil, subprocess, sys
import scratch
import numpy as np
from scipy import signal
from scipy.ndimage import maximum_filter1d

BAR, CUT, TCUT = 8.67e-3, -55.0, 6e-3   # the idle-click bar at the speaker; the cut re the playing peak; the cut is judged from here on
H = 2e-6; FS = 1 / H; G = 10 ** (0.5 / 20)
RE, LE, RES, LC, CM = 6.4, 0.6e-3, 53.0, 19.9e-3, 176e-6
MATCH = 0.01   # the note's end and the mute at most this far apart in the note's cycle
BANDS = ((20.0, 80.0), (80.0, 500.0), (500.0, 20e3))
COLS = "rp,rn,rph,rnh,vcc15,vee15,dd,vp,vn,prt,lmm,gb3,out,prh,p1t,spk,g,s,prqbb,pracn,prvib,prmvb,prlb,mw"


def sos(b): return np.vstack([signal.butter(2, b[0], "highpass", fs=FS, output="sos"), signal.butter(2, b[1], "lowpass", fs=FS, output="sos")])


def trail(x, n): n = max(1, int(round(n))); return maximum_filter1d(x, size=n, origin=(n - 1) // 2)


def cone_tf():   # acceleration / terminal voltage, as a digital filter (bilinear at 500 kHz)
    # Z = Re + s Le + 1 / (1/Res + 1/(s Lc) + s Cm); vm = v Zm / Z; a = s vm
    nm, dm = np.array([LC, 0.0]), np.array([LC * CM, LC / RES, 1.0])
    den = np.polyadd(np.polymul([LE, RE], dm), nm); return signal.bilinear(np.polymul(nm, [1.0, 0.0]), den, FS)


def leakage(t, z, out, f):
    """the leak-through of the note at the power amp's output: a slow polynomial (the swing) plus the harmonics of f, least squares from 6 ms after the
    drive stops to 60 ms. The leak falls as the shunts finish closing (UH-20: the last one 20 to 75 ms after the first), so each harmonic's size runs
    in straight lines between points 10 ms apart: far slower than a click, which stays in. Returns the harmonics' part there and its peak"""
    k = (t > z + 6e-3) & (t < min(z + 60e-3, t[-1])); x = (t - z) / 0.06; w = 2 * np.pi * f; n = int(20e3 // f)
    kn = np.arange(6e-3, t[k][-1] - z + 10e-3, 10e-3); hat = [np.interp(np.clip(t - z, kn[0], kn[-1]), kn, np.eye(len(kn))[i]) for i in range(len(kn))]
    H = [g(w * h * t) for h in range(1, n + 1) for g in (np.sin, np.cos)]; B = np.array([x ** p for p in range(9)] + [a * b for a in H for b in hat], dtype=np.float32).T
    with np.errstate(all="ignore"): c = np.linalg.lstsq(B[k][::5].astype(float), out[k][::5], rcond=1e-9)[0]; lk = B[:, 9:] @ c[9:]   # (Accelerate raises false flags)
    return np.where(t > z + 2 / f, lk, 0.0), np.abs(lk[k]).max()


def replay(deck, t, out, vgs, t0):
    """the speaker's voltage with out played through the switch's own parts, taken from the event's deck (its MOSFETs, its clamp, its load, its temperature), the gates as recorded.
    A run, because no factor will do: at a few mA these MOSFETs leave their ohmic region as they open, so what they pass of the leak depends on the swing beside it. From t0, the event's start, on"""
    j = np.searchsorted(t, t0); pre, (t, out, vgs) = out[:j], (t[j:], out[j:], vgs[j:])
    n = open(deck).read(); d = scratch.folder(prefix="replay_"); st = 5
    for f, y in (("a", out), ("g", vgs)): np.savetxt(f"{d}/{f}.txt", np.c_[t[::st] - t[0], y[::st]], fmt="%.9g")
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../spice")); import ngrun, power
    open(d + "/r.cir", "w").write(power.switch_replay(n, f"{d}/a.txt", f"{d}/g.txt")
        + f".control\nsave v(spk)\ntran 5u {t[-1] - t[0] - 1e-5:.6g} 0 5u\nset wr_singlescale\nwrdata {d}/r.txt v(spk)\n.endc\n.end\n")
    ngrun.run(d + "/r.cir", nice=10, quiet=True); r = np.loadtxt(d + "/r.txt"); os.environ.get("KEEP_TMP") or shutil.rmtree(d, ignore_errors=True)      # here, not at exit: a worker of a pool never runs its exit handlers
    return np.r_[pre, np.interp(t - t[0], r[:, 0], r[:, 1])]


def bars():
    f = np.logspace(np.log10(5), np.log10(40e3), 20000); s = 2j * np.pi * f
    zm = 1 / (1 / RES + 1 / (s * LC) + s * CM); a = np.abs(s * zm / (RE + s * LE + zm)); out = []
    for b in BANDS: out.append(BAR * (a * np.abs(signal.sosfreqz(sos(b), worN=f, fs=FS)[1])).max())
    return out


def table(p):
    """a run's text dump, packed (p.zst) or not; a missing one stops the script"""
    if os.path.exists(p) or not os.path.exists(p + ".zst"): return np.loadtxt(p)
    r = subprocess.run(["zstd", "-dc", p + ".zst"], capture_output=True, check=True); return np.loadtxt(io.BytesIO(r.stdout))


def load(f, cols, node, a, b):
    n = cols.split(","); c = [n.index(x) + 1 if x in n else 0 for x in ("spk", node, "out", "g", "s")]; d = table(f); t = d[:, 0]
    u = np.arange(max(a, t[0]), min(b, t[-1]), H); return u, *(np.interp(u, t, d[:, i]) for i in c)


def stop(t, x, f, after):
    y = trail(np.abs(signal.sosfilt(signal.butter(2, f / 2, "highpass", fs=FS, output="sos"), x - x[0])), 1 / f / H)
    lv = max(np.median(y[(t > after - 0.05) & (t < after)]), y[t > after - 0.05].max()); k = np.flatnonzero((t >= after) & (y > 0.1 * lv))
    return float(t[k[-1]]) - 1 / f   # the trailing maximum holds a cycle


if __name__ == "__main__":
    fe, fn = sys.argv[1:3]; A = dict(a.split("=", 1) for a in sys.argv[3:]); f = float(A["f"]); af = float(A["after"]); node = A.get("node", "mw"); T1 = float(A.get("t1", 0.25))
    R = []; lkbad = False
    for p, c in ((fe, A.get("cols", COLS)), (fn, A.get("ncols", A.get("cols", COLS)))):
        if p == fn: af = float(A.get("nafter", af))
        t, v, x, o, vg, vs = load(p, c, node, af - 0.4, af + 0.1 + T1); z = stop(t, x, f, af); b_, a_ = cone_tf()
        if p == fe and int(A.get("leak", 1)):
            lk, pk = leakage(t, z, o, f); top = np.abs(v[(t > z - 0.05) & (t < z)]).max(); q = 20 * np.log10(pk / top); lkbad = q > -40
            hp = signal.butter(2, 500, "highpass", fs=FS, output="sos"); k = (t > z + 6e-3) & (t < z + 0.12); er = np.abs(signal.sosfiltfilt(hp, replay(A["deck"], t, o, vg - vs, af) - v))[k].max(); er_ok = max(2e-3, 0.05 * np.abs(signal.sosfiltfilt(hp, replay(A["deck"], t, o - lk, vg - vs, af)))[k].max()); bad = er > er_ok; lkbad |= bad
            print(f"mute_tail: leak-through while the note is still played: {pk * 1e3:.0f} mV peak at the output, {q:.1f} dB re the {top:.2f} V playing peak (R024: -40): {'FAIL' if q > -40 else 'PASS'}. "
                  f"Below, the switch is replayed without it; replayed with it, it gives the event's own trace within {er * 1e3:.2f} mV above 500 Hz (limit {er_ok * 1e3:.1f}, 2 mV or 5 % of the cut): {'FAIL' if bad else 'PASS'}")
            v = np.where(t > z + 1e-3, replay(A["deck"], t, o - lk, vg - vs, af), v)
        acc = signal.lfilter(b_, a_, v)
        k = (t > z - 0.02) & (t < z); R.append(dict(t=t - z, z=z, v=v, acc=acc, lv=np.sqrt((v[k] ** 2).mean())))
    e, n = R; sc = min(1.0, e["lv"] / n["lv"]); u = np.arange(0, min(T1, e["t"][-1], n["t"][-1]), H); fails = int(lkbad); keep = {"t": u}
    print(f"mute_tail: the drive stops at {e['z']:.6f} s (event) / {n['z']:.6f} s (note); speaker level before it {e['lv']:.2f} / {n['lv']:.2f} V RMS, the note's envelope x {sc:.3f}")
    dph = ((e["z"] - n["z"]) * f + 0.5) % 1 - 0.5; void = abs(dph) > MATCH
    print(f"mute_tail: the mute and the note's end are {abs(dph):.4f} of a cycle apart (limit {MATCH}): " + (f"VOID, this row judges nothing; end the note {dph / f * 1e3:+.4f} ms from where it did" if void else "matched"))
    for ms in (1, 2, 5, 10, 15, 20, 30, 50, 80):
        i = [np.abs(r["v"][(r["t"] >= ms / 1e3) & (r["t"] < ms / 1e3 + 1 / f)]).max() for r in R]; print(f"  +{ms} ms: speaker peak {i[0]:8.3f} V (event) {i[1] * sc:8.3f} V (note, scaled)")
    for b, bar in zip(BANDS, bars()):
        E = [np.interp(u, r["t"], trail(np.abs(signal.sosfilt(sos(b), r["acc"])), 0.5 / b[0] / H)) for r in R]; ee, en = E[0], maximum_filter1d(E[1], size=int(1 / b[0] / H) + 1) * sc
        fl = max(ee[u > u[-1] - 0.02].max(), en[u > u[-1] - 0.02].max()); x = ee - (G * en + bar)
        if b[0] == 500.0: x = np.where(u < TCUT, x, -1e9)   # after that the band above 500 Hz is the cut's
        j = int(np.argmax(x)); ov = np.flatnonzero(ee > bar)
        y = np.where(x > -1e8, 20 * np.log10(np.maximum(ee, 1e-12) / (G * en + bar)), -99); m = y > 0; i = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0])); iv = [(i[q], i[q + 1] - 1) for q in range(0, len(i), 2)]
        r = "PASS" if x[j] <= 0 else ("FAIL" if x[j] > fl else "UNRESOLVED"); fails += r != "PASS"; keep[f"e{b[0]:g}"], keep[f"n{b[0]:g}"] = ee, en
        print(f"  {b[0]:g}-{b[1]:g} Hz{', to 6 ms' if b[0] == 500.0 else ''}: worst excess {x[j] / bar:+.1f} bars ({20 * np.log10(ee[j] / (G * en[j] + bar)):+.1f} dB) at +{u[j] * 1e3:.1f} ms, event {ee[j]:.4g} note {en[j]:.4g} bar {bar:.3g} floor {fl:.2g}; "
              f"event under the bar for good from +{(u[ov[-1]] if len(ov) else 0) * 1e3:.0f} ms: {r}" + (f"; over in {len(iv)} stretches, the worst {y.max():+.1f} dB at +{u[y.argmax()] * 1e3:.1f} ms: " + ", ".join(f"{u[a] * 1e3:.1f}-{u[z_] * 1e3:.1f} ms {y[a:z_ + 1].max():+.1f} dB" for a, z_ in iv[:6]) if iv else ""))
    h = np.abs(signal.sosfiltfilt(signal.butter(2, 500, "highpass", fs=FS, output="sos"), e["v"])); k = (e["t"] > TCUT) & (e["t"] < 0.12); top = np.abs(e["v"][(e["t"] > -0.05) & (e["t"] < 0)]).max()
    lim = max(BAR, top * 10 ** (CUT / 20)); pk = h[k].max(); fails += pk > lim   # the switch's own cut
    print(f"  the cut: above 500 Hz at most {pk * 1e3:.1f} mV at the speaker from {TCUT * 1e3:g} ms on (at +{e['t'][k][h[k].argmax()] * 1e3:.1f} ms), {20 * np.log10(pk / top):.1f} dB re the {top:.2f} V playing peak; "
          f"limit {lim * 1e3:.1f} mV (the larger of {BAR * 1e3:.2f} mV and {CUT:g} dB): {'PASS' if pk <= lim else 'FAIL'}")
    if A.get("out"): np.savez(A["out"], **keep)
    print(f"mute_tail: VOID (the note's end is not matched)" if void else f"mute_tail: {fails} FAIL"); sys.exit(2 if void else 1 if fails else 0)
