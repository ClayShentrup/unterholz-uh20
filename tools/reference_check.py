#!/usr/bin/env python3
"""reference_check: the engine against the committed reference set (tests/reference/), rendered once by the reference
engine. (2026-11-28, round 3) The reference engine is the same source built at 32x oversampling (Hanwell -DHW_OS=32, UH-20
-DUH20_OS=32, Rindu -DRND_OS=32; a CMake target <amp>_cli_ref32 next to <amp>_cli_ref): the converged ground truth. An 8x
reference only proved an optimization matched the 8x engine, whose own error (Rindu Glass 10: +2.9 dB at 18 kHz against 32x;
Hanwell Feedback 10 +0.65 dB) it could never see. Re-render the set with --write --cli build/<amp>_cli_ref32.

Like comparing an MP3 with its WAV: a faster engine may differ from the reference in the waveform, but not audibly. A
change passes when, for every signal and setting:
  tone       each third-octave band from 50 Hz to 20 kHz is within 0.5 dB of the reference, in each channel (to 20 kHz:
             a cab moved to the base rate passed to 8 kHz but was up to 1 dB bright at 16-20 kHz, and was heard)
  loudness   integrated loudness is within 0.2 LU
  aliasing   (2026-11-29, merged from the suite) each DI's render against the reference engine's (--ref-cli): the error's worst
             200 ms over the 32x render's own masking threshold in any critical band (perceptual.music_alias_nmr, amp_sanity's
             alias_music measure, calibrated on the blind verdict) at most music_nmr_db (0 dB). The tone rows (880-2637 Hz at
             0.3 through the hot corners, perceptual.alias_audibility) are diagnostics (WARN), as alias_masked is
  difference (round 3) PEAQ (ITU-R BS.1387 basic version, peaq.py) of each DI's render against the reference engine's
             (--ref-cli, each channel): Total NMR at most nmr_db (-10 dB: the noise-to-mask margin audio coding treats as
             transparent; Valimaki, Pekonen & Nam 2012 use the same -10 dB) and the share of frames with a band over its
             mask by 1.5 dB (RelDistFrames) at most rdf (1 %). The ODG is reported, not gated: for near-identical signals the
             basic network is unstable (a -90 dB difference moves AvgModDiff2 from 0 to 5.6, since its modulation
             differences are relative to the reference's own, near zero in held notes; engine A/Bs at Total NMR -56 dB read
             ODG drops of 0.1-2.3). PEAQ's ear model barely weights the top octave (the 1 dB 16-20 kHz boost heard reads
             NMR -36 dB): the third-octave rule to 20 kHz stays the gate for that
  behaviour  amp_sanity's touch and sweep checks: 0 FAIL
Waveform residuals against the reference engine (--ref-cli) are reported for information; they are not a gate. PEAQ needs --ref-cli.

Usage:
  reference_check.py --cli build/uh20_cli [--ref-cli build/uh20_cli_ref32] [--quick] [--json out.json]
  reference_check.py --cli build/uh20_cli_ref32 --tight   the reference engine reproduces its own set (CI)
  reference_check.py --write --cli build/uh20_cli_ref32   render the set again (only when the reference is meant to change)
Needs numpy, scipy, soundfile, pyloudnorm. Exit status: the number of failed checks.
SPDX-License-Identifier: AGPL-3.0-or-later
"""
import argparse, json, os, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf, pyloudnorm as pyln

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import amp_sanity  # noqa: E402

REF = os.path.join(ROOT, "tests", "reference")
SR = 48000
import perceptual  # noqa: E402  (vendored next to amp_sanity)
import peaq  # noqa: E402
TOL = {"band_db": 0.5, "lufs": 0.2, "alias_audible_db": amp_sanity.LIMITS.get("alias_audible_db", 0.0), "nmr_db": -10.0, "rdf": 0.01, "music_nmr_db": amp_sanity.LIMITS.get("alias_music_db", 0.0)}
TIGHT = {"band_db": 0.01, "lufs": 0.01, "alias_audible_db": amp_sanity.LIMITS.get("alias_audible_db", 0.0), "nmr_db": -30.0, "rdf": 0.0, "music_nmr_db": amp_sanity.LIMITS.get("alias_music_db", 0.0)}
ALIAS_NOTES = (880, 1318, 1760, 2637)
BANDS = 1000 * 2.0 ** (np.arange(-13, 14) / 3)   # third-octave centres, 50 Hz .. 20 kHz

# the plug-in's defaults (source/PluginProcessor.cpp, uh20::Params); every render names every knob
DEFAULTS = {"volume": 5, "treble": 4.4, "middle": 8.2, "bass": 5.1, "presence": 5, "master": 7.8, "sag": 0, "reverb": 0, "clip": 0, "drive": 0,
            "bright": 0, "shift": 0, "output": 0, "trim": 0, "involts": 1.6}
BASE = {}   # (v0.5) the sanity spec's base is the plug-in's defaults, the reference clean tone
HAND_SETTINGS = {
    "default": {},
    "clean, presence 6": {"presence": 6},
    "clean, AMP output": {"output": 1},
    "edge (drive 4)": dict(BASE, drive=4),
    "crunch (volume 7, master 7.5)": dict(BASE, volume=7, master=7.5),
    "crunch, AMP output": dict(BASE, volume=7, master=7.5, output=1),
    "drive 2": dict(BASE, drive=2),
    "drive 6": dict(BASE, drive=6),
    "drive 8": dict(BASE, drive=8),
    "drive 8, AMP output": dict(BASE, drive=8, output=1),
    "drive 8, master 9": {"drive": 8, "master": 9},
    "drive 10": dict(BASE, drive=10),
    "clip 5": dict(BASE, clip=5),
    "drive 6, clip 5": dict(BASE, drive=6, clip=5),
    "volume 8, clip 10": dict(BASE, volume=8, clip=10),
    "tief, crunch": dict(BASE, volume=7, master=7.5, shift=1),
    "sag 7 (volume 8, master 8)": dict(BASE, volume=8, master=8, sag=7),
    "master 10": dict(BASE, master=10),
    "master 10, volume 8, sag 10": dict(BASE, master=10, volume=8, sag=10),
    "lead, sag 10 (drive 6, clip 3, master 8)": {"drive": 6, "clip": 3, "treble": 5, "middle": 6, "bass": 4, "presence": 6, "master": 8, "sag": 10},
    "bright and shift": dict(BASE, bright=1, shift=1),
    "bright and shift, AMP output": dict(BASE, bright=1, shift=1, output=1),
    "dark clean (shift)": {"volume": 4, "treble": 2, "middle": 5, "bass": 6, "presence": 3, "shift": 1},
    "bright clean (bright)": {"volume": 4, "treble": 7, "middle": 3, "bass": 5, "presence": 7, "bright": 1},
    "drive 10, clip 8, sag 8": dict(BASE, drive=10, clip=8, sag=8),
}
SPEC = os.path.join(ROOT, "tests", "sanity", "uh20.json")
# (round 3, merged 2026-11-30) coverage from the knob list: amp_sanity.coverage_settings on the sanity spec (every knob at both
# ends; the spec's loop_knobs at their extremes, combined and at the hot corners; the hot and alias corners), on top of the
# hand-picked settings above. Each is rendered on top of DEFAULTS, as these are.
def _coverage():
    spec = json.load(open(SPEC)); amp = amp_sanity.Amp(spec)
    return {f"cover: {n}": dict(k) for n, k in amp_sanity.coverage_settings(amp) if n != "base"}
SETTINGS = dict(HAND_SETTINGS, **_coverage())
DIS = ["the-puzzle-remains-lead", "shape-of-the-almost-rhythm", "shape-of-the-almost-chorus-lead", "red-rocks-riff"]


def plucks(seconds=2.0, peak=0.5):
    """tests/uh20_tests.cpp's plucks(): Karplus-Strong on E2 A3 E4 B4 E5, the same generator, sample for sample."""
    n = int(seconds * SR); y = np.zeros(n); r = 12345
    for k, f in enumerate([82.41, 220.0, 329.63, 493.88, 659.26]):
        start, ln = int(k * 0.06 * SR), int(round(SR / f)); buf = np.empty(ln)
        for i in range(ln):
            r = (r * 1664525 + 1013904223) & 0xFFFFFFFF; buf[i] = (r >> 8) / 16777216.0 - 0.5
        p = 0
        for i in range(start, n):
            q = (p + 1) % ln; v = buf[p]; buf[p] = 0.4985 * (buf[p] + buf[q]); p = q; y[i] += v
    return (y / np.abs(y).max() * peak).astype(np.float32)


def signals():
    s = {f"DI {d}": sf.read(os.path.join(REF, "signals", d + ".flac"), dtype="float32")[0] for d in DIS}
    s["synthetic plucks"] = plucks()
    s["synthetic guitar (amp_sanity)"] = amp_sanity.guitar_di().astype(np.float32)
    return s


class Renderer:
    def __init__(self, cli):
        self.cli = os.path.abspath(os.path.expanduser(cli)); self.tmp = tempfile.mkdtemp(prefix="refcheck_"); self.n = 0
        try: from check_fresh import assert_fresh   # (UH-20, 2026-12-02; by content since 2026-12-03) never measure a binary not built from this checkout
        except ImportError: assert_fresh = None
        if assert_fresh: assert_fresh(self.cli)
    def __call__(self, x, knobs):
        k = dict(DEFAULTS); k.update(knobs); self.n += 1
        i = os.path.join(self.tmp, f"{self.n}_{np.random.randint(1 << 30)}")
        np.concatenate([x, np.zeros(SR, np.float32)]).astype(np.float32).tofile(i + ".in")
        subprocess.run([self.cli, i + ".in", i + ".out", str(SR)] + [f"{a}={b}" for a, b in k.items()], check=True, capture_output=True)
        y = np.fromfile(i + ".out", np.float32).astype(float); os.remove(i + ".in"); os.remove(i + ".out")
        return y[:, None]   # one channel (the amp is mono): the input plus a 1 s tail


_KW = {}
def ungated_db(b):
    """(2026-11-30) the ungated K-weighted level (dB) from absolute third-octave bands [channel][band]: each band weighted by the
    BS.1770 K filter at its centre, powers summed over bands and channels"""
    if "w" not in _KW:
        from scipy.signal import freqz, sosfreqz, butter
        A = 10 ** (3.99984 / 40); w0 = 2 * np.pi * 1681.97 / SR; al = np.sin(w0) / (2 * 0.7071752); c = np.cos(w0)
        bb = [A * ((A + 1) + (A - 1) * c + 2 * np.sqrt(A) * al), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - 2 * np.sqrt(A) * al)]
        aa = [(A + 1) - (A - 1) * c + 2 * np.sqrt(A) * al, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - 2 * np.sqrt(A) * al]
        _, h1 = freqz(bb, aa, worN=np.array(BANDS, float), fs=SR); _, h2 = sosfreqz(butter(2, 38.13547, "hp", fs=SR, output="sos"), worN=np.array(BANDS, float), fs=SR)
        _KW["w"] = np.abs(h1 * h2) ** 2
    b = np.atleast_2d(np.asarray(b, float)); return -0.691 + 10 * np.log10(np.sum(10 ** (b / 10) * _KW["w"][None, :]) + 1e-30)

def bands(y):
    """third-octave band levels (dB, absolute), per channel"""
    w = np.hanning(len(y))[:, None]; Y = np.abs(np.fft.rfft(y * w, axis=0)) ** 2; fr = np.fft.rfftfreq(len(y), 1 / SR)
    out = []
    for c in BANDS:
        m = (fr >= c / 2 ** (1 / 6)) & (fr < c * 2 ** (1 / 6)); out.append(10 * np.log10(Y[m].sum(0) / len(y) ** 2 + 1e-30))
    return np.array(out).T   # [channel][band]


def residuals(y, r):
    """the waveform residual (dB re the reference), raw and after the best constant delay (to a hundredth of a sample:
    a filter whose phase leads or lags uniformly shows up here as a residual it does not really have)"""
    raw = float(10 * np.log10(((y - r) ** 2).sum() / ((r ** 2).sum() + 1e-30) + 1e-30))
    n = 1 << int(np.ceil(np.log2(len(y)))); Y = np.fft.rfft(y, n, axis=0); R = np.fft.rfft(r, n, axis=0); w = np.fft.rfftfreq(n) * 2 * np.pi
    xc = np.fft.irfft((Y * np.conj(R)).sum(1), n); lags = np.r_[0:17, -16:0]; k = lags[np.argmax(xc[lags])]
    # |Y e^{iwd} - R|^2 summed over bins (Parseval, rfft weights): only the cross spectrum depends on d
    wt = np.full(len(w), 2.0); wt[0] = 1; wt[-1] = 1
    C = (Y * np.conj(R)).sum(1) * wt; P = ((np.abs(Y) ** 2 + np.abs(R) ** 2).sum(1) * wt).sum(); Er = (r ** 2).sum()
    E = lambda d: (P - 2 * np.real((C * np.exp(1j * w * d)).sum())) / n
    best = raw
    for d in k + np.arange(-1, 1.0001, 0.01): best = min(best, float(10 * np.log10(max(E(d), 0) / (Er + 1e-30) + 1e-30)))
    return raw, best


def alias_exact(y, f):
    """share of a steady tone's output that is not at a harmonic of f: a 1 s rectangular window on an integer-Hz tone puts
    every harmonic and every alias exactly on a bin, so nothing leaks and nothing hides"""
    seg = y[SR:2 * SR].sum(1) if y.ndim > 1 else y[SR:2 * SR]
    Y = np.abs(np.fft.rfft(seg)) ** 2; k = np.arange(len(Y)); use = k >= 15
    return float(10 * np.log10(Y[use & (k % f != 0)].sum() / Y[use].sum() + 1e-30))


def alias_cases(spec):
    base = dict(spec["fixed"]); base.update(spec["base"])
    return {n: dict(base, **k) for n, k in amp_sanity.hot_corners(amp_sanity.Amp(spec))}


def measure(render, pool, ref_render=None, shard=None):
    sig = signals(); spec = json.load(open(SPEC))
    jobs = [(s, n) for s in sig for n in SETTINGS]
    if shard: jobs = [j for i, j in enumerate(jobs) if i % shard[1] == shard[0]]   # (CI, from Hanwell f2b6f35) this shard's rows: every N-th, deterministic
    meter = pyln.Meter(SR)
    def one(j):
        y = render(sig[j[0]], SETTINGS[j[1]])
        m = {"bands": np.round(bands(y), 4).tolist(), "lufs": round(float(meter.integrated_loudness(y)), 4)}
        if ref_render:   # the waveform against the reference engine's, for information; PEAQ on the DIs (the gate)
            r = ref_render(sig[j[0]], SETTINGS[j[1]]); m["residual"], m["aligned"] = residuals(y, r)
            if j[0].startswith("DI"):
                o = []
                for c in range(y.shape[1]):
                    oy, mv = peaq.basic(r[:, c], y[:, c]); orr, _ = peaq.basic(r[:, c], r[:, c]); o.append((oy - orr, mv["TotalNMRB"], mv["RelDistFramesB"]))
                m["odg_drop"] = float(-min(v[0] for v in o)); m["nmr"] = float(max(v[1] for v in o)); m["rdf"] = float(max(v[2] for v in o))
                # (2026-11-29, merged) amp_sanity's alias_music measure: the engine's error against the 32x render's own masking
                # threshold, worst 200 ms in any critical band (the aliasing gate)
                m["music_nmr"] = float(max(perceptual.music_alias_nmr(y[:, c], r[:, c], SR)["G"] for c in range(y.shape[1])))
        return j, m
    tone = {}
    for j, m in pool.map(one, jobs):
        tone.setdefault(j[0], {})[j[1]] = m
    al = {}
    ac = alias_cases(spec)
    def two(j):
        n, f = j; y = render(amp_sanity.sine(f, 0.3).astype(np.float32), ac[n]); seg = y[SR:2 * SR]
        mk = max(max(perceptual.alias_audibility(seg[:, c], f, SR)[b]["line"] for b in ("below f0", "f0-5 kHz", "5-20 kHz")) for c in range(y.shape[1]))
        return j, amp_sanity.harmonic_shares(y.mean(1), f)[1], alias_exact(y, f), mk
    aj = [(n, f) for n in ac for f in ALIAS_NOTES]
    if shard: aj = [j for i, j in enumerate(aj) if i % shard[1] == shard[0]]
    for (n, f), s_, e, mk in pool.map(two, aj):
        al.setdefault(n, {})[str(f)] = {"sanity": round(float(s_), 3), "exact": round(float(e), 3), "masked": round(float(mk), 2)}
    return tone, al


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--cli", required="--selftest" not in sys.argv and "--merge" not in sys.argv); ap.add_argument("--ref-cli")
    ap.add_argument("--write", action="store_true"); ap.add_argument("--tight", action="store_true")
    ap.add_argument("--quick", action="store_true", help="amp_sanity's quick sweep"); ap.add_argument("--no-sanity", action="store_true")
    ap.add_argument("--json"); ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    # (CI, from Hanwell f2b6f35) --shard K/N: only every N-th row from the K-th (tone, PEAQ and tone-aliasing rows alike); --shard
    # sanity: only amp_sanity's touch and sweep; --merge: the shards' --json files combined into one verdict
    ap.add_argument("--shard"); ap.add_argument("--merge", nargs="+"); ap.add_argument("--selftest", action="store_true", help="the audibility rules' self-test")
    a = ap.parse_args(); t0 = time.time()
    if a.selftest: f_ = audibility_selftest(); print(f"reference_check selftest: {f_} failed"); return min(f_, 100)
    if a.merge: return merge(a.merge)
    # (2026-12-02; merged from the suite 2026-12-03) before the first render: every CLI this run uses carries a build
    # stamp (amp_sanity.py --stamp) matching the checked-out engine sources the spec lists (engine_sources, mandatory):
    # amp_sanity.stale_binaries; else stop with a FAIL
    sp_ = json.load(open(SPEC)); st_ = amp_sanity.stale_binaries(amp_sanity.Amp(sp_, a.cli), [a.ref_cli] if a.ref_cli else [], os1=False)
    if st_:
        print("FAIL  binaries: " + "; ".join(f"{p_}: {m_}" for p_, m_ in st_) + " (stopped before any render)")
        if a.json: json.dump({"fails": 1, "rows": [{"binaries": "fresh", "ok": False, "detail": st_}], "shard": a.shard}, open(a.json, "w"), indent=1)
        return 1
    shard = None
    if a.shard and a.shard != "sanity":
        k, n = (int(v) for v in a.shard.split("/")); shard = (k, n)
    with ThreadPoolExecutor(a.jobs) as pool:
        tone, al = ({}, {}) if a.shard == "sanity" else measure(Renderer(a.cli), pool, Renderer(a.ref_cli) if a.ref_cli else None, shard)
        if a.write:
            json.dump({"reference_engine": "32x", "about": "Measured from the reference engine (the same source at 32x oversampling) by tools/reference_check.py --write. "
                       "bands: third-octave levels in dB, 50 Hz - 20 kHz (centres listed), per channel; lufs: integrated loudness; "
                       "alias: 880/1318/1760/2637 Hz tones at 0.3 at amp_sanity's hot corners: the masked margin (dB over the masked threshold), the exact off-harmonic share and amp_sanity's old measure.",
                       "band_centres": np.round(BANDS, 2).tolist(), "settings": SETTINGS, "defaults": DEFAULTS,
                       "tone": tone, "alias": al}, open(os.path.join(REF, "reference.json"), "w"), indent=0)
            print(f"wrote tests/reference/reference.json ({sum(len(v) for v in tone.values())} renders, {time.time() - t0:.0f} s)"); return 0
        ref = json.load(open(os.path.join(REF, "reference.json"))); tol = TIGHT if a.tight else TOL
        if ref["settings"] != SETTINGS or ref["defaults"] != DEFAULTS: print("FAIL the settings differ from the ones the reference was rendered at"); return 1
        if ref.get("reference_engine") != "32x": print("FAIL the reference set was rendered by an 8x engine: re-render it from the 32x build (--write --cli build/<amp>_cli_ref32)"); return 1
        res = {(s, n): (tone[s][n]["residual"], tone[s][n]["aligned"]) for s in tone for n in tone[s] if "residual" in tone[s][n]}
        sanity = None
        if not a.no_sanity and (a.shard is None or a.shard == "sanity"):
            spec = json.load(open(SPEC)); amp = amp_sanity.Amp(spec, a.cli); R = amp_sanity.Report()
            di = amp_sanity.guitar_di()
            amp_sanity.t_touch(amp, R, pool, a.quick); amp_sanity.t_sweep(amp, R, pool, a.quick, di); sanity = R
    fails = 0; rows = []
    print(f"\ntone and loudness (limits: bands {tol['band_db']} dB, loudness {tol['lufs']} LU)" + ("; waveform residual vs the reference engine, for information" if res else ""))
    worst_b = worst_l = 0
    for s in ref["tone"]:
        for n in ref["tone"][s]:
            if s not in tone or n not in tone[s]: continue   # another shard's row
            r = ref["tone"][s][n]; m = tone[s][n]
            mb, rb = np.array(m["bands"]), np.array(r["bands"])
            # Below -150 dBFS (under 24-bit silence) third-octave levels are float64/FMA rounding noise; floor both there so any real leak still FAILs
            db = np.abs(np.maximum(mb, -150.0) - np.maximum(rb, -150.0)); i = np.unravel_index(np.argmax(db), db.shape)
            # (2026-11-30, merged from the suite) under the -70 LUFS absolute gate gated loudness is -inf and the difference NaN:
            # compare the ungated K-weighted levels from the stored absolute third-octave bands instead; any other NaN still FAILs
            gated = np.isfinite(m["lufs"]) and np.isfinite(r["lufs"]) and m["lufs"] > -70 and r["lufs"] > -70
            dl_s = (m["lufs"] - r["lufs"]) if gated else (max(ungated_db(m["bands"]), -150.0) - max(ungated_db(r["bands"]), -150.0))
            dl = abs(dl_s); ok = db.max() <= tol["band_db"] and dl <= tol["lufs"]; fails += not ok   # (NaN: ok False)
            worst_b = max(worst_b, db.max()); worst_l = max(worst_l, dl)
            extra = f", residual {res[(s, n)][0]:.1f} dB ({res[(s, n)][1]:.1f} dB time-aligned)" if (s, n) in res else ""
            line = f"  {'PASS' if ok else 'FAIL'}  {s} / {n}: bands within {db.max():.3f} dB (worst {BANDS[i[1]]:.0f} Hz ch{i[0] + 1}), loudness {dl_s:+.3f} {'LU' if gated else 'dB ungated K-weighted level (under the -70 LUFS gate)'}{extra}"
            print(line); rows.append({"signal": s, "setting": n, "ok": bool(ok), "band_db": float(db.max()), "lufs": dl_s, "lufs_gated": bool(gated), "residual_db": res.get((s, n), (None, None))[0], "aligned_residual_db": res.get((s, n), (None, None))[1]})
    # (2026-11-29, merged) the tone rows are diagnostics (WARN), as amp_sanity's alias_masked; the gate is the DIs' music NMR below
    print(f"\naliasing on tones (diagnostic, WARN over {tol['alias_audible_db']:+.0f} dB; the gate is the DIs' music NMR below); exact share and amp_sanity's measure reported")
    for n in al:
        for f in al[n]:
            m = al[n][f]; r = ref["alias"].get(n, {}).get(f, {})
            ok = m["masked"] <= tol["alias_audible_db"]
            print(f"  {'PASS' if ok else 'WARN'}  {n}, {f} Hz: masked margin {m['masked']:+.1f} dB (32x {r.get('masked', float('nan')):+.1f}), exact {m['exact']:.1f} dB (32x {r.get('exact', float('nan')):.1f}), amp_sanity {m['sanity']:.1f} dB")
            rows.append({"alias": n, "f": f, "ok": bool(ok), "masked": m["masked"], "exact": m["exact"], "sanity": m["sanity"], "ref": r})
    pq = {(s_, n): (tone[s_][n]["odg_drop"], tone[s_][n]["nmr"], tone[s_][n]["rdf"]) for s_ in tone for n in tone[s_] if "odg_drop" in tone[s_][n]}
    if pq:
        print(f"\ndifference audibility (PEAQ basic, each DI against the reference engine's render: Total NMR at most {tol['nmr_db']} dB, "
              f"distorted frames at most {tol['rdf']:.0%}; the ODG drop is reported, not gated)")
        for (s_, n), (d, nmr, rdf) in pq.items():
            mn = tone[s_][n].get("music_nmr")
            ok = nmr <= tol["nmr_db"] and rdf <= tol["rdf"] and (mn is None or mn <= tol["music_nmr_db"]); fails += not ok
            print(f"  {'PASS' if ok else 'FAIL'}  {s_} / {n}: Total NMR {nmr:.1f} dB, distorted frames {rdf:.1%}, "
                  + (f"music NMR (aliasing gate) {mn:+.1f} dB (limit {tol['music_nmr_db']:+.0f}), " if mn is not None else "") + f"ODG drop {d:+.3f} (information)")
            rows.append({"peaq": s_, "setting": n, "ok": bool(ok), "odg_drop": d, "nmr": nmr, "rdf": rdf, "music_nmr": mn})
    else:
        bad_, msg_ = audibility_unmeasured(a.shard, bool(a.ref_cli), bool(a.tight)); print("\n" + msg_)
        if bad_: fails += 1; rows.append({"audibility": "not measured", "ok": False, "detail": msg_})
    if sanity is not None: fails += sanity.fails; print(f"\namp_sanity touch and sweep: {sanity.fails} FAIL")
    if res:
        v = np.array(list(res.values()))
        print(f"waveform residual vs the reference engine (information): median {np.median(v[:, 0]):.1f} dB, worst {v[:, 0].max():.1f} dB; "
              f"time-aligned median {np.median(v[:, 1]):.1f} dB, worst {v[:, 1].max():.1f} dB")
    print(f"\nworst band {worst_b:.3f} dB, worst loudness {worst_l:.3f} LU; {fails} failed; {time.time() - t0:.0f} s")
    if a.json: json.dump({"tolerances": tol, "fails": fails, "rows": rows, "shard": a.shard, "tight": bool(a.tight), "sanity_fails": sanity.fails if sanity is not None else None,
                          "worst_band_db": float(worst_b), "worst_lufs": float(worst_l)}, open(a.json, "w"), indent=1)
    return min(fails, 100)


def audibility_unmeasured(shard, ref_cli, tight):
    """(2026-12-03, the review item 4: a gate that does not measure is not a pass) a run with no PEAQ row: (FAIL?, line).
    The sanity shard and a row shard with --ref-cli that holds no DI row defer to the merge; --tight (the reference engine
    against its own stored set: no second engine to compare) is not applicable, the gate being the --ref-cli run; anything
    else without PEAQ rows FAILs"""
    if shard == "sanity": return False, "difference audibility: in the row shards (this is the sanity shard)"
    if tight: return False, "difference audibility: not applicable (--tight: the reference engine against its own stored set; the gate is the --ref-cli run)"
    if ref_cli and shard: return False, "difference audibility: no DI row fell to this shard (the merge FAILs if no shard measured any)"
    why = "no --ref-cli (the reference engine, which renders the waveforms PEAQ compares)" if not ref_cli else "no PEAQ row was measured"
    return True, f"  FAIL  difference audibility: not measured: {why}"

def merge_audibility(ds, rows):
    """(2026-12-03) the merge's audibility rule: tight files only (--tight runs, "tight" in their JSON) need no PEAQ row; tight
    and non-tight files in one merge FAIL (two different gates); otherwise some shard must hold a PEAQ row. Returns the fails"""
    t = [bool(d.get("tight")) for d in ds if d.get("shard") != "sanity"]
    if t and all(t): print("  difference audibility: not applicable (every file is a --tight run)"); return 0
    if any(t): print("  FAIL  tight and non-tight runs merged together: merge each set on its own"); return 1
    if not any("peaq" in r for r in rows):
        print("  FAIL  difference audibility: not measured in any shard (no PEAQ row: run the row shards with --ref-cli)"); return 1
    return 0

def audibility_selftest(verbose=True):
    """(2026-12-03) the audibility rules: a tight shard without --ref-cli does not FAIL; a non-tight unsharded run without
    --ref-cli FAILs; a row shard with --ref-cli and no DI row defers; a merge of tight files only passes; a merge with a
    non-tight file and no PEAQ row FAILs; tight and non-tight merged FAILs; non-tight with a PEAQ row passes. Returns fails"""
    import io, contextlib
    fails = 0
    def chk(name, ok):
        nonlocal fails; fails += not ok
        if verbose: print(f"  {'PASS' if ok else 'FAIL'}  audibility: {name}")
    chk("a tight shard without --ref-cli does not FAIL", not audibility_unmeasured("3/12", False, True)[0])
    chk("a non-tight unsharded run without --ref-cli FAILs", audibility_unmeasured(None, False, False)[0])
    chk("a non-tight row shard without --ref-cli FAILs", audibility_unmeasured("3/12", False, False)[0])
    chk("a row shard with --ref-cli and no DI row defers to the merge", not audibility_unmeasured("3/12", True, False)[0])
    row = lambda: [{"signal": "s", "ok": True}]
    with contextlib.redirect_stdout(io.StringIO()):
        m1 = merge_audibility([{"shard": "0/2", "tight": True}, {"shard": "1/2", "tight": True}], row())
        m2 = merge_audibility([{"shard": "0/2", "tight": False}, {"shard": "1/2", "tight": False}], row())
        m3 = merge_audibility([{"shard": "0/2", "tight": True}, {"shard": "1/2", "tight": False}], row() + [{"peaq": "DI1", "ok": True}])
        m4 = merge_audibility([{"shard": "0/2"}, {"shard": "1/2"}, {"shard": "sanity"}], row() + [{"peaq": "DI1", "ok": True}])
    chk("a merge of tight files only passes", m1 == 0); chk("a non-tight merge with no PEAQ row FAILs", m2 == 1)
    chk("tight and non-tight merged FAILs", m3 == 1); chk("a non-tight merge with a PEAQ row passes", m4 == 0)
    return fails

def merge(files):
    """(CI, from Hanwell f2b6f35) the shards' --json files: every shard K/N of one N present (and the sanity shard if any file names
    it), the failed rows listed, the worst band, loudness and music NMR over all of them; 1 if anything failed or is missing"""
    ds = [json.load(open(f)) for f in files]; fails = 0
    ks = sorted(d["shard"] for d in ds if d.get("shard") and d["shard"] != "sanity")
    ns = {int(k.split("/")[1]) for k in ks}
    if len(ns) != 1 or sorted(int(k.split("/")[0]) for k in ks) != list(range(next(iter(ns)))):
        print(f"FAIL the shards are not complete: {ks}"); return 1
    rows = [r for d in ds for r in d["rows"]]
    for r in rows:
        if not r["ok"] and "alias" not in r: fails += 1; print("  FAIL ", {k: v for k, v in r.items() if k != "ref"})
    for d in ds:
        if d.get("sanity_fails"): fails += d["sanity_fails"]; print(f"  FAIL  amp_sanity touch and sweep: {d['sanity_fails']} FAIL")
    fails += merge_audibility(ds, rows)   # (2026-12-03, merged from the suite: the review item 4)
    mn = [r["music_nmr"] for r in rows if r.get("music_nmr") is not None]
    print(f"merged {len(ds)} files ({len(ks)} shards{', sanity' if any(d.get('shard') == 'sanity' for d in ds) else ''}), {len(rows)} rows: "
          f"worst band {max(d.get('worst_band_db', 0) for d in ds):.3f} dB, worst loudness {max(d.get('worst_lufs', 0) for d in ds):.3f} LU"
          + (f", worst music NMR {max(mn):+.1f} dB" if mn else "") + f"; {fails} failed")
    return min(fails, 100)


if __name__ == "__main__":
    sys.exit(main())
