#!/usr/bin/env python3
"""memory_check.py CLI [selftest] [freeze=...]: what a loud stretch leaves behind (the family's memory limit, 2026-12-23).
A sine note, a 0.5 s burst 12 dB louder, the same note again, against the same note without the burst. Eight settings, three pitches, three levels.
  clean notes (under 3 % THD by themselves): the departure from the amp's own settled note, all harmonics together, per 20 ms frame, at least 20 dB
      under the note in the first 20 ms (under 1 dB of level, right after a note 12 dB louder), 30 dB from 20 ms, 40 dB from 40 ms, 50 dB from 100 ms. The amp's own ringing is taken out first: the same sequence at -80 dBFS,
      where the amp is linear, scaled by the input and by one factor for the whole run (least squares, 0 to 1: a clipped burst comes out smaller than it
      went in), and subtracted.
  clipped notes: what a player hears afterward. The level in every third octave that can be heard: within 1 dB from 60 ms, 0.5 dB from
      150 ms; the overall level at most 0.1 dB over the settled one from 60 ms. Windows of whole cycles, about 36 ms. In brackets, that band's level under the loudest.
      Heard: over the masked threshold the note's other harmonics set (perceptual.tonal_mask_db, the aliasing gate's model; the note at 96 dB SPL)
      and the pickup's hiss sets (-78 dBFS, as it leaves the amp), in either render. A note whose burst takes more than 0.5 dB out of
      the Drive limiter, while the limiter carries some of the signal, is judged here too, whatever its THD.
selftest adds a gain memory (a 0.3 dip at 150 ms) to the render: both kinds must fail.
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, re, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perceptual

SR, LAT = 48000, 16
SETS = {"defaults": {}, "Volume 3": dict(volume=3), "Volume 10 Master 10": dict(volume=10, master=10), "Drive 5": dict(drive=5),
        "Drive 10 Volume 10": dict(drive=10, volume=10), "Clip 10": dict(jubilee=10), "Clip 10 Volume 10": dict(jubilee=10, volume=10),
        "Presence 10 Treble 10": dict(presence=10, treble=10)}
FREQS, LEVELS = (82.5, 196.0, 660.0), (-42, -30, -18)


def main():
    cli = os.path.abspath(os.path.expanduser(sys.argv[1])); bad = "selftest" in sys.argv[2:]
    t = np.arange(int(3.2 * SR)) / SR; n = int(.02 * SR); tmp = tempfile.mkdtemp(); lim = [0.0]

    HISS = np.random.default_rng(SR).normal(0, 10 ** (-78 / 20), len(t))

    def run(x, k):
        a, b = os.path.join(tmp, "i"), os.path.join(tmp, "o"); x.astype("<f4").tofile(a)
        def go(more=()): return subprocess.run([cli, a, b, str(SR)] + [f"{p}={q}" for p, q in k.items()] + list(more), capture_output=True, text=True)
        r = go(("limiter=1",)); m = re.search(r"limiter_gr_db=(\S+) limiter_share=(\S+)", r.stderr)   # (an older CLI has no such reading: exit 3)
        if r.returncode: r = go(); r.check_returncode()
        lim[0] = float(m.group(1)) if m and float(m.group(2)) > 0 else 0.0
        return np.fromfile(b, "<f4").astype(float).reshape(len(x), -1)[:, 0]

    def pair(k, f, lv):
        a, b = (int(round(np.ceil(q * f) / f * SR)) for q in (2, 2.5)); g = np.ones(len(t)); g[a:b] = 4
        x = 10 ** (lv / 20) * np.sin(2 * np.pi * f * t); y0 = run(x, k); y1 = run(x * g, k); b += LAT
        if bad: y1 = y1 * (1 - .3 * np.where(np.arange(len(t)) >= b, np.exp(-(np.arange(len(t)) - b) / SR / .15), 0))
        return y0, y1, b, x

    def harm(y, i, f):   # amplitudes of the harmonics to 12 kHz over about 36 ms of whole cycles from sample i
        c = max(1, round(.036 * f)); m = int(round(c * SR / f)); w = np.arange(m) / SR; z = y[i:i + m] * (1 - np.cos(2 * np.pi * (np.arange(m) + .5) / m))   # Hann: a part sample over the whole cycles does not leak
        return np.array([abs((z * np.exp(-2j * np.pi * h * f * w)).mean()) * 2 for h in range(1, int(12000 / f) + 1)])

    def bands(a, f):
        q = np.round(3 * np.log2(np.arange(1, len(a) + 1) * f / 1000)).astype(int); return {b: 10 * np.log10((a[q == b] ** 2).sum() + 1e-30) for b in sorted(set(q))}

    def heard(a, b, f, nz):   # per third octave: is either render's level there over the threshold from the note's harmonics in the other bands and the threshold in quiet?
        fr = np.arange(1, len(a) + 1) * f; q = np.round(3 * np.log2(fr / 1000)).astype(int); sc = 96 - 10 * np.log10((a ** 2).sum()); L = 20 * np.log10(a + 1e-15) + sc; out = {}
        for k in sorted(set(q)):
            i = q == k; f0 = fr[i][np.argmax(np.maximum(a[i], b[i]))]; M = max(float(perceptual.tq_iso389_7(f0)), 10 * np.log10(2 * nz[int(f0)] * perceptual.critical_bandwidth(f0) + 1e-300) + sc - perceptual.NOISE_MASK_DB)   # (x 2: a is peak amplitude)
            if (~i).any(): M = max(M, float(perceptual.tonal_mask_db(fr[~i], L[~i], np.array([f0]))[0]))
            out[k] = 10 * np.log10(max((a[i] ** 2).sum(), (b[i] ** 2).sum()) + 1e-30) + sc > M
        return out

    detail = "detail=1" in sys.argv; only = [a[5:] for a in sys.argv if a.startswith("only=")]   # per-band figures; one setting alone
    fails = {"clean": 0, "clipped": 0}; count = {"clean": 0, "clipped": 0}
    for nm, k in SETS.items():
        if only and nm not in only: continue
        for f in FREQS:
            l0, l1, b, _ = pair(k, f, -80) if not bad else (None,) * 4
            for lv in LEVELS:
                y0, y1, b, x = pair(k, f, lv); h = harm(y0, b, f); thd = np.sqrt((h[1:] ** 2).sum()) / h[0]; gr = lim[0]
                nz = perceptual.noise_density(perceptual.line_spectrum(run(x + HISS, k) - y0, SR), f, SR)   # the hiss at the output, per Hz (alias_masked's way)
                if thd < .03 and gr <= .5:
                    d = y1 - y0; fit = 0.0
                    if l0 is not None: u = 10 ** ((lv + 80) / 20) * (l1 - l0); w = slice(b, b + 33 * n); fit = float(np.clip((d[w] * u[w]).sum() / (u[w] * u[w]).sum(), 0, 1)); d = d - fit * u
                    ref = np.sqrt(np.mean(y0[b:b + 10 * n] ** 2))
                    e = [20 * np.log10(np.sqrt(np.mean(d[b + i * n:b + (i + 1) * n] ** 2)) / ref + 1e-12) for i in range(33)]
                    m = ((e[0], -20), (e[1], -30), (max(e[2:5]), -40), (max(e[5:]), -50)); ok = all(v <= l for v, l in m); kind = "clean"
                    txt = "departure dB: first 20 ms %.1f, from 20 ms %.1f, from 40 ms %.1f, from 100 ms %.1f; linear tail x %.2f" % (*(v for v, _ in m), fit)
                else:
                    kind = "clipped"; w1 = w2 = (0.0, 0, 0.0); over = -9.0; tab = {}
                    for ms in range(60, 600, 10):
                        i = b + int(ms * SR / 1000); ha, hb = harm(y0, i, f), harm(y1, i, f); A, B = bands(ha, f), bands(hb, f); top = max(A.values()); H = heard(ha, hb, f, nz)
                        for q in A:
                            if not H[q]: continue
                            v = (B[q] - A[q], q, A[q] - top); u = tab.setdefault(q, [0, 0, -999]); u[0] = max(u[0], abs(v[0])); u[1] = max(u[1], abs(v[0]) if ms >= 150 else 0); u[2] = max(u[2], v[2])
                            if abs(v[0]) > abs(w1[0]): w1 = v
                            if ms >= 150 and abs(v[0]) > abs(w2[0]): w2 = v
                        over = max(over, 10 * np.log10(sum(10 ** (v / 10) for v in B.values()) / sum(10 ** (v / 10) for v in A.values())))
                    ok = abs(w1[0]) <= 1 and abs(w2[0]) <= .5 and over <= .1
                    txt = f"third octaves: from 60 ms {w1[0]:+.2f} dB at {1000 * 2 ** (w1[1] / 3):.0f} Hz ({w1[2]:.0f} dB), from 150 ms {w2[0]:+.2f} dB at {1000 * 2 ** (w2[1] / 3):.0f} Hz ({w2[2]:.0f} dB); level at most {over:+.2f} dB over"
                    if detail: txt += "\n    heard bands, Hz (level) worst from 60 / 150 ms, dB: " + ", ".join(f"{1000 * 2 ** (q / 3):.0f} ({u[2]:.0f}) {u[0]:.2f}/{u[1]:.2f}" for q, u in sorted(tab.items()))
                count[kind] += 1; fails[kind] += not ok
                print(f"{'PASS' if ok else 'FAIL'} {nm:22s} {f:5g} Hz {lv} dBFS, THD {100 * thd:5.1f} %, limiter {gr:.1f} dB ({kind}): {txt}", flush=True)
    print(f"memory_check: {count['clean']} clean notes, {fails['clean']} FAIL; {count['clipped']} clipped notes, {fails['clipped']} FAIL")
    return int(sum(fails.values()) > 0)


if __name__ == "__main__": sys.exit(main())
