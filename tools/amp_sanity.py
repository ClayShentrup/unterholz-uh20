#!/usr/bin/env python3
"""amp_sanity: standard sanity checks for a guitar amp plugin, run through its offline command-line renderer.

Usage:  amp_sanity.py <spec.json> [--cli PATH] [--quick] [--only TEST,...] [--json out.json]

The spec names the renderer's calling convention, its knobs, a base setting and which knobs add gain. Every test signal is
synthetic (plucked strings with a realistic pickup noise floor, sines), so the suite runs anywhere, CI included, with no
recordings. Each check prints PASS or FAIL with its numbers; the exit status is the number of failed checks.

What each check catches (all were real bugs in these amps):
  stability    silence in -> silence out at every corner and random settings: self-oscillation, NaN/Inf, DC, ringing tails
  sweep        each gain knob 0..10: blocking (dropouts as the knob rises), level collapse, compression running backwards,
               hiss and hum brought up into the playing
  touch        sines at soft and hard picking levels through the hot corners and presets: the amp must clean up when you
               play softly (a fuzz that ignores touch failed this), and soft-picking distortion must stay under the spec's
               ceiling for what the amp is meant to be
  aliasing     the top notes of a guitar (880, 1318 Hz) through the hot corners: energy off the harmonic series
  continuity   every knob in half steps: sudden level jumps (switch thresholds, taper bugs)
  alive        every knob 0 vs 10 changes the sound (dead or miswired knobs)
  rates        44.1 / 48 / 96 kHz give the same level and spectrum (sample-rate-dependent filters or solvers)
  channels     each output channel measured on its own, at the hot corners with every effect (fx_knobs) at several
               levels: no channel may drop out against the same setting without effects, and the two channels may not
               differ by more than 20 dB while playing (a one-channel collapse hides in a mono sum); an effect may lag the dry by one 10 ms frame, since a delayed
               wet-only channel's note onsets land in the next frame. Effects listed in
               fx_dynamic (a volume swell) change the level on purpose and are only covered by the stability check
  pump         a held note and a held chord whose input envelope only decays, at every setting of the spec's pump_grid,
               speaker signal with the cab off (a cab turns the distortion spectrum's drift into level changes that are
               not gain): the 100 ms loudness may never rise more than 1 dB above its lowest point so far, after the
               first 150 ms and while the input still sounds. A supply or compressor that pulls the level down and lets
               it swell back fails it
  range        each "character" knob in the spec's range_knobs makes a large, measurable difference across its travel in the
               context where it works (a Clip that went inert at high gain, a Sag that only turned the level down, both
               passed every other check). Optional: an amp whose spec has no range_knobs skips it.

Spec fields (all optional unless marked):
  name, cli, io ("f32" raw mono or "wav"), fixed, cab_on, cab_off, base     the renderer and its knobs (required)
  knobs                     every knob, for continuity, alive and the random settings (required)
  gain_knobs                knobs that add gain: swept 0..10 in sweep, and the hot corners (required)
  hot_context               knobs set to 10 as extra sweep contexts
  presets                   [{name, knobs}] added to the hot corners
  level_free                gain knobs allowed to lower the level as they rise
  soft_thd_max_db           soft-picking distortion ceiling (dB re fundamental, default -6)
  alive_context             {knob: {other knobs}} where a knob only acts with another set (e.g. presence needs feedback)
  fx_knobs, fx_dynamic      effects levels for the channels check; effects that shape the level on purpose
  range_knobs               {knob: {...}} for the range check, one entry per character knob:
     measure "saturation"   (a clipper, drive or diode knob) at each of "contexts" (a list of knob dicts on top of base),
                            a 196 Hz sine, cab off: distortion = harmonics re the fundamental at "level" (default 0.1),
                            compression = the 20 dB input step "soft" -> 10 x soft (default 0.01 -> 0.1) minus the output's
                            rise. From the knob at 0 to 10, distortion must rise by "min_distortion_db" (default 2) and
                            compression by "min_compression_db" (default 4), and neither may fall by more than 1 dB from
                            one of the "steps" (default 0, 2.5, 5, 7.5, 10) to the next (a knob that runs backwards midway).
     measure "supply"       (a sag or supply-impedance knob) at each context, the knob at 0, 5 and 10: realistic sag, more
                            breakup when you dig in and some brown-out, never a swell. Soft-picking distortion (a 196 Hz
                            sine at "soft_level", default 0.03, cab off) must rise by "min_soft_distortion_db" (default 3)
                            from 0 to 10 and by "min_half_distortion_db" (default 2) already at 5; the loudness of steady
                            playing (the guitar DI's loud frames, median) may fall by at most "max_level_drop_db" (default
                            3) and must fall by at least "min_level_drop_db" (default 0.5); and a held chord's tail (cab off,
                            0.5-2.5 s) may not decay faster than at 0 (by more than 0.05 dB/s).
  pump_grid                 {knob: [values]} for the pump check, every combination (default: the hot corners)
"""

import json, os, subprocess, sys, tempfile, time, argparse
import numpy as np
from concurrent.futures import ThreadPoolExecutor

SR = 48000
LIMITS = {
    "silence_dbfs": -80.0,      # rms with zero input after 1 s of settling
    "tail_dbfs": -70.0,         # rms of the last 0.5 s, 2.5 s after the playing stops (effects off)
    "dc_dbfs": -40.0,
    "level_dip_db": 1.5,        # loud-frame level may not fall by more than this as a gain knob rises
    "dropout_frac": 0.005,      # loud 10 ms frames more than 6 dB under the previous step's envelope
    "dropout_event_ms": 40,
    "crest_rise_db": 1.0,       # crest factor may not rise by more than this from step 4 of a gain knob upward
    "noise_db": -30.0,          # between-note noise vs loud playing, at every step
    "touch_db": 3.0,            # distortion must fall by at least this much from hard (-14 dBFS) to soft (-30 dBFS) picking
    "alias_db": -50.0,          # energy off the harmonic series (beyond +/-250 Hz of each harmonic), share of total, cab on
    "jump_db": 3.0,             # loudness change between adjacent half steps of any knob
    "jump_gain_db": 6.0,        # the same for gain/volume-type knobs (steep tapers are normal there)
    "alive_db": 1.0,            # a knob 0 vs 10 must move some third-octave band by this much
    "rate_level_db": 0.75,
    "rate_band_db": 2.0,        # max third-octave difference 60 Hz - 8 kHz between rates
}

# ---------------------------------------------------------------- test signals
def pluck(f, dur, amp, rng, bright=0.5, mute=False):
    """Karplus-Strong string, picked noise burst, decays naturally; mute shortens the decay (palm mute)."""
    n = int(dur * SR); N = max(2, int(round(SR / f)))
    buf = rng.uniform(-1, 1, N); buf = np.convolve(buf, [bright, 1 - bright], "same")
    out = np.empty(n); idx = 0; loss = 0.990 if mute else 0.9996
    for i in range(n):
        v = buf[idx]; nxt = buf[(idx + 1) % N]; buf[idx] = loss * 0.5 * (v + nxt); out[i] = v; idx = (idx + 1) % N
    out *= np.minimum(1, np.arange(n) / (0.002 * SR))
    return amp * out / (np.abs(out).max() + 1e-12)

def guitar_di(seed=1):
    """About 20 s of guitar-like DI at realistic levels (peaks -6 dBFS hard, -24 soft), with gaps, a long decay to silence and
    a pickup noise floor (white hiss -78 dBFS rms, 60 Hz hum and harmonics -82 dBFS)."""
    rng = np.random.default_rng(seed)
    E2 = 82.41; st = lambda k: E2 * 2 ** (k / 12)
    parts = []
    def add(sig, gap=0.0): parts.append(sig); parts.append(np.zeros(int(gap * SR)))
    for k, a in [(0, .5), (7, .5), (12, .5), (19, .4), (24, .4), (31, .35), (36, .3)]:      # single notes, E2..E5
        add(pluck(st(k), 0.55, a, rng), 0.05)
    add(np.zeros(int(0.8 * SR)))
    for root in [0, 5, 7, 3]:                                                                   # power chords, hard
        add(sum(pluck(st(root + d), 0.9, .45, rng) for d in (0, 7, 12)), 0.05)
    add(np.zeros(int(0.8 * SR)))
    for k in range(8):                                                                          # palm-muted chugs
        add(sum(pluck(st(d), 0.18, .5, rng, mute=True) for d in (0, 7)), 0.04)
    add(np.zeros(int(0.8 * SR)))
    for chord in [(0, 7, 12, 16, 19, 24), (5, 12, 17, 21, 24, 29)]:                             # strummed open chords
        s = np.zeros(int(1.6 * SR))
        for j, d in enumerate(chord):
            p = pluck(st(d), 1.6 - j * 0.012, .3, rng); s[int(j * 0.012 * SR):][:len(p)] += p
        add(s, 0.05)
    for k, a in [(12, .06), (19, .06), (24, .05)]:                                              # soft picking
        add(pluck(st(k), 0.6, a, rng), 0.05)
    add(pluck(st(19), 4.0, .5, rng))                                                            # long note into silence
    add(np.zeros(int(1.5 * SR)))
    x = np.concatenate(parts)
    t = np.arange(len(x)) / SR
    noise = rng.normal(0, 10 ** (-78 / 20), len(x)) + 10 ** (-82 / 20) * np.sqrt(2) * sum(
        np.sin(2 * np.pi * 60 * h * t) / h for h in (1, 2, 3, 5))
    return x + noise

def sine(f, amp, dur=2.0, sr=SR):
    t = np.arange(int(dur * sr)) / sr
    return amp * np.sin(2 * np.pi * f * t) * np.minimum(1, t / 0.02)

# ---------------------------------------------------------------- running the renderer
class Amp:
    def __init__(self, spec, cli=None):
        self.s = spec; self.cli = os.path.expanduser(cli or spec["cli"]); self.tmp = tempfile.mkdtemp(prefix="ampsan_")
        self.n = 0
    def args(self, knobs, cab=True):
        k = dict(self.s.get("fixed", {})); k.update(self.s["base"]); k.update(knobs)
        k.update(self.s["cab_on"] if cab else self.s["cab_off"])
        return [f"{a}={b}" for a, b in k.items()]
    def render(self, x, knobs, cab=True, sr=SR, tail=0.0, keep_channels=False):
        x = np.concatenate([x, np.zeros(int(tail * sr))]).astype(np.float32)
        self.n += 1; i = f"{self.tmp}/{os.getpid()}_{self.n}_{np.random.randint(1e9)}"
        if self.s["io"] == "f32":
            x.tofile(i + ".in"); subprocess.run([self.cli, i + ".in", i + ".out", str(sr)] + self.args(knobs, cab), check=True,
                                                capture_output=True)
            y = np.fromfile(i + ".out", np.float32).astype(float)
        else:
            import soundfile as sf
            sf.write(i + ".in.wav", x, sr, subtype="FLOAT")
            subprocess.run([self.cli, i + ".in.wav", i + ".out.wav"] + self.args(knobs, cab), check=True, capture_output=True)
            y, _ = sf.read(i + ".out.wav")
            if y.ndim == 2 and keep_channels: y = y
            else: y = y if y.ndim == 1 else y.mean(1)
        for f in os.listdir(self.tmp):
            if f.startswith(os.path.basename(i)): os.remove(os.path.join(self.tmp, f))
        if y.ndim == 1 and keep_channels: y = np.stack([y, y], 1)
        if len(y) >= len(x): return y[:len(x)]
        return np.concatenate([y, np.zeros((len(x) - len(y),) + y.shape[1:])])

# ---------------------------------------------------------------- measurements
FL = 480
def env_db(y): return 20 * np.log10(np.sqrt(np.convolve(y ** 2, np.ones(FL) / FL, "same"))[::FL] + 1e-12)
def db(v): return 10 * np.log10(v + 1e-30)
def third_octaves(y, sr=SR):
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2; fr = np.fft.rfftfreq(len(y), 1 / sr)
    cs = 1000 * 2 ** (np.arange(-14, 10) / 3)
    return cs, np.array([db(Y[(fr >= c / 2 ** (1 / 6)) & (fr < c * 2 ** (1 / 6))].sum() / Y.sum()) for c in cs])
def harmonic_shares(y, f, sr=SR):
    y = y[int(0.6 * sr):int(1.6 * sr)]; y = y - y.mean()
    Y = np.abs(np.fft.rfft(y * np.blackman(len(y)))) ** 2; fr = np.fft.rfftfreq(len(y), 1 / sr)
    H = np.array([Y[np.abs(fr - k * f) < 5].sum() for k in range(1, int(sr / 2 / f) + 1)])
    harm = fr < 300                  # wide mask: supply-ripple sidebands are real hardware, not aliasing
    for k in range(1, int(sr / 2 / f) + 1): harm |= np.abs(fr - k * f) < 250
    return db(H[1:].sum() / H[0]), db(Y[~harm].sum() / Y[fr >= 15].sum())

class Report:
    def __init__(self): self.rows = []; self.fails = 0
    def check(self, test, name, ok, detail, warn_only=False):
        st = "PASS" if ok else ("WARN" if warn_only else "FAIL")
        self.rows.append({"test": test, "case": name, "status": st, "detail": detail}); self.fails += st == "FAIL"
        print(f"  {st}  {name}: {detail}", flush=True)

# ---------------------------------------------------------------- the checks
def t_stability(amp, R, pool, quick):
    print("stability: silence, tails, DC, NaN at corners and random settings")
    ks = amp.s["knobs"] + amp.s.get("fx_knobs", []); rng = np.random.default_rng(7)
    cases = [("all 0", {k: 0 for k in ks}), ("all 10", {k: 10 for k in ks}), ("all 5", {k: 5 for k in ks}),
             ("base", {})] + [(f"random {i}", {k: round(float(rng.uniform(0, 10)), 1) for k in ks}) for i in range(4 if quick else 12)]
    burst = np.concatenate([pluck(110, 1.0, .5, np.random.default_rng(3)), np.zeros(int(0.2 * SR))])
    def one(c):
        name, kn = c
        z = amp.render(np.zeros(int(2.0 * SR)), kn)
        y = amp.render(burst, kn, tail=3.0)
        return name, kn, z, y
    for name, kn, z, y in pool.map(one, cases):
        finite = np.all(np.isfinite(z)) and np.all(np.isfinite(y))
        sil = db(np.mean(z[SR:] ** 2)) if finite else 0; tail = db(np.mean(y[-SR // 2:] ** 2)) if finite else 0
        dc = 20 * np.log10(abs(y[int(0.2 * SR):].mean()) + 1e-12) if finite else 0
        fx_on = any(kn.get(f, amp.s.get("base", {}).get(f, 0)) >= 0.05 for f in amp.s.get("fx_knobs", []))   # echoes and reverbs ring on by design
        ok = finite and sil < LIMITS["silence_dbfs"] and (fx_on or tail < LIMITS["tail_dbfs"]) and dc < LIMITS["dc_dbfs"]
        R.check("stability", name, ok, f"finite {finite}, silence {sil:.0f} dBFS, tail {tail:.0f} dBFS, DC {dc:.0f} dBFS"
                + ("" if ok or name.startswith("all") or name == "base" else f"  [{kn}]"))

def t_sweep(amp, R, pool, quick, di):
    print("sweep: each gain knob 0..10 (blocking, level, compression, noise)")
    ex = env_db(di); quiet = ex < np.percentile(ex, 8)
    steps = [0, 2, 4, 6, 8, 10] if quick else list(range(11))
    for g in amp.s["gain_knobs"]:
        for ctxname, ctx in [("base", {})] + [(f"{h}=10", {h: 10}) for h in amp.s.get("hot_context", []) if h != g]:
            ys = list(pool.map(lambda v: amp.render(di, dict(ctx, **{g: v})), steps))
            es = [env_db(y) for y in ys]; prev = None; best = -1e9; msgs = []; ok = True; warns = []
            for v, y, e in zip(steps, ys, es):
                loud = e > e.max() - 15; lvl = np.mean(e[loud]); crest = 20 * np.log10(np.abs(y).max() / np.sqrt(np.mean(y ** 2)))
                noise = np.mean(e[quiet]) - lvl
                drop = ev = 0
                if prev is not None:
                    d = (e - prev)[loud] < -6; drop = d.mean()
                    runs = np.diff(np.flatnonzero(np.diff(np.concatenate([[0], d.astype(int), [0]]))))[::2] if d.any() else [0]
                    ev = max(runs) * FL / SR * 1000
                bad = []
                if g not in amp.s.get("level_free", []) and lvl < best - LIMITS["level_dip_db"]: bad.append(f"level fell {best - lvl:.1f} dB")
                if drop > LIMITS["dropout_frac"] or ev >= LIMITS["dropout_event_ms"]: bad.append(f"dropouts {drop * 100:.1f}% (longest {ev:.0f} ms)")
                if v >= 4 and prev is not None and crest > pcrest + LIMITS["crest_rise_db"] and pv >= 4: bad.append(f"crest rose {crest - pcrest:.1f} dB")
                if noise > LIMITS["noise_db"]: (bad if ctxname == "base" else warns).append(f"noise {noise:.0f} dB")
                if bad: ok = False; msgs.append(f"{g}={v}: " + ", ".join(bad))
                best = max(best, lvl); prev = e; pcrest = crest; pv = v
            if warns: R.check("sweep", f"{g} ({ctxname}) noise", False, "between-note hiss/hum close to the playing: " + ", ".join(warns), warn_only=True)
            R.check("sweep", f"{g} ({ctxname})", ok, "; ".join(msgs) if msgs else
                    f"level {np.mean(es[0][es[0] > es[0].max() - 15]):.1f} -> {np.mean(es[-1][es[-1] > es[-1].max() - 15]):.1f} dB, "
                    f"noise at 10 {np.mean(es[-1][quiet]) - np.mean(es[-1][es[-1] > es[-1].max() - 15]):.0f} dB")

def hot_corners(amp):
    c = [("base", {})] + [(f"{g}=10", {g: 10}) for g in amp.s["gain_knobs"]]
    c.append(("all gain 10", {g: 10 for g in amp.s["gain_knobs"]}))
    c += [(f"{p['name']}", p["knobs"]) for p in amp.s.get("presets", [])]
    return c

def t_touch(amp, R, pool, quick):
    print("touch: the amp cleans up with softer picking, and soft-picking distortion stays under the spec's ceiling")
    ceil = amp.s.get("soft_thd_max_db", -6.0)
    jobs = [(n, k, f, a) for n, k in hot_corners(amp) for f in (110, 196) for a in (0.03, 0.2)]
    res = dict(pool.map(lambda j: ((j[0], j[2], j[3]), harmonic_shares(amp.render(sine(j[2], j[3]), j[1]), j[2])[0]), jobs))
    for n, _ in hot_corners(amp):
        soft = max(res[(n, f, 0.03)] for f in (110, 196)); clean = min(res[(n, f, 0.2)] - res[(n, f, 0.03)] for f in (110, 196))
        maxed = n == "all gain 10"
        ok = clean >= LIMITS["touch_db"] and (maxed or soft <= ceil)
        R.check("touch", n, ok, f"soft-picking distortion {soft:.1f} dB re fundamental (ceiling {ceil}), cleans up by {clean:.1f} dB "
                f"from hard to soft (min {LIMITS['touch_db']})", warn_only=maxed)

def t_alias(amp, R, pool, quick):
    print("aliasing: energy off the harmonic series")
    jobs = [(n, k, f) for n, k in hot_corners(amp) for f in (880, 1318)]
    res = list(pool.map(lambda j: (j, harmonic_shares(amp.render(sine(j[2], 0.2), j[1]), j[2])[1]), jobs))
    for n, _ in hot_corners(amp):
        r = [(j[2], v) for j, v in res if j[0] == n]; worst = max(r, key=lambda t: t[1])
        R.check("aliasing", n, worst[1] < LIMITS["alias_db"], f"worst {worst[1]:.1f} dB at {worst[0]} Hz (limit {LIMITS['alias_db']})",
                warn_only=n == "all gain 10")

def loud_level(y):
    e = env_db(y); return np.mean(e[e > e.max() - 15])

def t_continuity(amp, R, pool, quick, di):
    print("continuity: every knob in half steps, no sudden level jumps")
    clip = di[:int(9 * SR)]
    vals = np.arange(0, 10.01, 1.0 if quick else 0.5)
    for k in amp.s["knobs"]:
        lv = list(pool.map(lambda v: loud_level(amp.render(clip, {k: float(v)})), vals))
        j = np.abs(np.diff(lv))
        if k in amp.s["gain_knobs"]: j[vals[:-1] < 1.0] = 0     # volume-type pots are steep near 0 by design
        i = int(np.argmax(j))
        lim = LIMITS["jump_gain_db"] if k in amp.s["gain_knobs"] else LIMITS["jump_db"]
        R.check("continuity", k, j[i] < lim, f"largest step {j[i]:.1f} dB between {vals[i]} and {vals[i + 1]}; range {min(lv):.1f}..{max(lv):.1f} dB")

def t_alive(amp, R, pool, quick, di):
    print("alive: every knob changes the sound")
    clip = di[:int(9 * SR)]
    for k in amp.s["knobs"]:
        ctx = amp.s.get("alive_context", {}).get(k, {})
        y0, y1 = pool.map(lambda v: amp.render(clip, dict(ctx, **{k: v})), (0, 10))
        _, b0 = third_octaves(y0); _, b1 = third_octaves(y1)
        dl = abs(loud_level(y1) - loud_level(y0)); dmax = max(np.max(np.abs(b1 - b0)), dl)
        R.check("alive", k, dmax >= LIMITS["alive_db"], f"largest change {dmax:.1f} dB")

def t_rates(amp, R, pool, quick, di):
    print("rates: 44.1 / 48 / 96 kHz agree")
    from scipy.signal import resample_poly
    clip = di[:int(9 * SR)]
    for n, kn in hot_corners(amp)[:3]:
        out = {}
        for sr, (u, d) in [(44100, (147, 160)), (48000, (1, 1)), (96000, (2, 1))]:
            x = resample_poly(clip, u, d) if sr != SR else clip
            y = amp.render(x, kn, sr=sr); finite = np.all(np.isfinite(y))
            e = env_db(resample_poly(y, d, u) if sr != SR else y)
            out[sr] = (finite, np.mean(e[e > e.max() - 15]), third_octaves(y, sr)[1])
        cs = third_octaves(clip)[0]; m = (cs >= 60) & (cs <= 8000)
        dl = max(abs(out[s][1] - out[48000][1]) for s in out); dbd = max(np.max(np.abs(out[s][2][m] - out[48000][2][m])) for s in out)
        ok = all(out[s][0] for s in out) and dl < LIMITS["rate_level_db"] and dbd < LIMITS["rate_band_db"]
        R.check("rates", n, ok, f"level spread {dl:.2f} dB, worst band {dbd:.1f} dB")

def t_channels(amp, R, pool, quick, di):
    print("channels: each output channel on its own, with the effects in and out (a collapse in one channel hides in a mono sum)")
    fx = [f for f in amp.s.get("fx_knobs", []) if f not in amp.s.get("fx_dynamic", [])]   # fx_dynamic (e.g. a swell) shape the level by design
    ex = env_db(di); act = ex > ex.max() - 30
    cases = [(n, k) for n, k in hot_corners(amp)]
    levels = [3, 6, 10] if not quick else [5, 10]
    jobs = [(n, dict(k), None, 0) for n, k in cases] + [(n, dict(k, **{f: v}), f, v) for n, k in cases for f in fx for v in levels]
    res = list(pool.map(lambda j: (j, amp.render(di, j[1], keep_channels=True)), jobs))
    ref = {j[0]: y for j, y in res if j[2] is None}
    for (n, kn, f, v), y in res:
        bad = []
        for c in range(y.shape[1]):
            e = env_db(y[:, c]); er = env_db(ref[n][:, c]); m = min(len(e), len(er), len(act)); e, er = e[:m], er[:m]
            loud = act[:m] & (er > er.max() - 30)
            erl = np.minimum(er, np.concatenate([er[:1], er[:-1]]))   # an effect may lag the dry by up to one 10 ms frame
            drop = (e - erl)[loud] < -12
            if drop.mean() > LIMITS["dropout_frac"]: bad.append(f"channel {c + 1} drops out on {drop.mean() * 100:.1f}% of the playing")
        if y.shape[1] == 2:
            el, er2 = env_db(y[:, 0]), env_db(y[:, 1]); m = min(len(el), len(act)); loud = act[:m]
            el, er2 = el[:m], er2[:m]; sh = lambda v: np.concatenate([v[:1], v[:-1]])
            gap = np.minimum.reduce([np.abs(el - er2), np.abs(sh(el) - er2), np.abs(el - sh(er2))])[loud]   # same one-frame lag
            if np.mean(gap > 20) > LIMITS["dropout_frac"]: bad.append(f"channels differ by over 20 dB on {np.mean(gap > 20) * 100:.1f}% of the playing")
        name = n + ("" if f is None else f", {f} {v}")
        R.check("channels", name, not bad, "; ".join(bad) if bad else "both channels follow the playing")

def fund_db(y, f, sr=SR):
    """the fundamental's level over 0.6-1.6 s (an exact-bin sum: 1 s holds a whole number of cycles of an integer f)"""
    y = y[int(0.6 * sr):int(1.6 * sr)]; t = np.arange(len(y)) / sr
    return 20 * np.log10(2 * np.hypot((y * np.cos(2 * np.pi * f * t)).mean(), (y * np.sin(2 * np.pi * f * t)).mean()) + 1e-15)

def held_chord():
    """an E5 power chord picked hard and held 2.5 s, then 0.5 s of silence: E2, its just fifth and its octave (string periods
    of 582, 388 and 291 samples, so the strings cannot beat and the input only decays)"""
    rng = np.random.default_rng(5)
    return np.concatenate([sum(pluck(SR / n, 2.5, .45, rng) for n in (582, 388, 291)), np.zeros(SR // 2)])

def loud_level_median(y):
    e = env_db(y); return float(np.median(e[e > e.max() - 20]))

def tail_slope(y):
    """dB per second of a held chord's 10 ms levels from 0.5 to 2.5 s"""
    e = env_db(y); t = np.arange(len(e)) * FL / SR; m = (t >= 0.5) & (t < 2.5); return float(np.polyfit(t[m], e[m], 1)[0])

def held_note():
    """the same chord's top string alone (E3), held"""
    rng = np.random.default_rng(6); return np.concatenate([pluck(SR / 291, 2.5, .5, rng), np.zeros(SR // 2)])

HELD_S = 2.5   # how long held_chord and held_note sound before their 0.5 s of silence

def rise_db(y, skip=0.15, until=HELD_S):
    """how far the 100 ms loudness climbs above its lowest point so far, after the first `skip` s (within 40 dB of its peak),
    over the windows that end by `until` s: while the held input still sounds. (The input then stops dead, and an amp's
    coupling capacitors settling in the silence that follows, 30-40 dB under the note, is not a swell: added for the UH-20,
    whose high-gain settings at Sag 0 measured 1.1-1.2 dB there, and nothing while the notes were held.)"""
    w = SR // 10; h = SR // 100; n = (len(y) - w) // h
    m = np.array([10 * np.log10(np.mean(y[i * h:i * h + w] ** 2) + 1e-20) for i in range(n)])
    lo, r = 1e9, 0.0
    for i, v in enumerate(m):
        if i * h / SR < skip or (until is not None and (i * h + w) / SR > until) or v < m.max() - 40: continue
        lo = min(lo, v); r = max(r, v - lo)
    return r

def t_pump(amp, R, pool, quick, di):
    print("pump: held notes never swell back (speaker signal, cab off)")
    grid = amp.s.get("pump_grid")
    if grid:
        import itertools
        ks = list(grid); cases = [(", ".join(f"{k} {v}" for k, v in zip(ks, vs)), dict(zip(ks, vs))) for vs in itertools.product(*(grid[k] for k in ks))]
    else: cases = hot_corners(amp)
    sigs = {"chord": held_chord(), "note": held_note()}
    for nm, x in sigs.items():
        r_in = rise_db(x); R.check("pump", f"input {nm}", r_in < 0.5, f"the test signal itself rises {r_in:.2f} dB (must be under 0.5)")
    res = list(pool.map(lambda j: (j, rise_db(amp.render(sigs[j[1]], j[0][1], cab=False))), [(c, s) for c in cases for s in sigs]))
    for c in cases:
        r = {s: v for (cc, s), v in res if cc[0] == c[0]}; worst = max(r.values())
        R.check("pump", c[0], worst <= 1.0, f"rises at most {worst:.2f} dB after 150 ms (chord {r['chord']:.2f}, note {r['note']:.2f}; limit 1.0)")

def t_range(amp, R, pool, quick, di):
    rk = amp.s.get("range_knobs", {})
    if not rk: return
    print("range: each character knob makes a large difference across its travel where it works")
    ctxname = lambda c: ", ".join(f"{k} {v}" for k, v in c.items()) or "base"
    for knob, sp in rk.items():
        meas = sp.get("measure", "saturation"); ctxs = sp.get("contexts", [{}])
        if meas == "saturation":
            steps = sp.get("steps", [0, 2.5, 5, 7.5, 10]); f = 196; lvl = sp.get("level", 0.1); soft = sp.get("soft", 0.01)
            jobs = [(i, v, a) for i in range(len(ctxs)) for v in steps for a in sorted({lvl, soft, 10 * soft})]
            res = dict(pool.map(lambda j: ((j[0], j[1], j[2]), amp.render(sine(f, j[2]), dict(ctxs[j[0]], **{knob: j[1]}), cab=False)), jobs))
            for i, c in enumerate(ctxs):
                dist = [harmonic_shares(res[(i, v, lvl)], f)[0] for v in steps]
                comp = [20 - (fund_db(res[(i, v, 10 * soft)], f) - fund_db(res[(i, v, soft)], f)) for v in steps]
                dd, dc = dist[-1] - dist[0], comp[-1] - comp[0]
                back = [f"{nm} falls {a - b:.1f} dB from {knob} {steps[k]} to {steps[k + 1]}" for nm, xs in (("distortion", dist), ("compression", comp))
                        for k, (a, b) in enumerate(zip(xs, xs[1:])) if b < a - 1.0]
                ok = dd >= sp.get("min_distortion_db", 2.0) and dc >= sp.get("min_compression_db", 4.0) and not back
                R.check("range", f"{knob} ({ctxname(c)})", ok, f"distortion {dist[0]:.1f} -> {dist[-1]:.1f} dB re fundamental ({dd:+.1f}, min "
                        f"{sp.get('min_distortion_db', 2.0):+.0f}), compression {comp[0]:.1f} -> {comp[-1]:.1f} dB ({dc:+.1f}, min "
                        f"{sp.get('min_compression_db', 4.0):+.0f})" + ("; " + "; ".join(back) if back else ""))
        elif meas == "supply":
            ch = held_chord(); sl = sp.get("soft_level", 0.03); steps = sp.get("steps", [0, 5, 10])
            jobs = [(i, v, w) for i in range(len(ctxs)) for v in steps for w in ("di", "chord", "soft")]
            def rend(j):
                i, v, w = j; k = dict(ctxs[i], **{knob: v})
                return j, (amp.render(di, k) if w == "di" else amp.render(ch, k, cab=False) if w == "chord" else amp.render(sine(196, sl), k, cab=False))
            res = dict(pool.map(rend, jobs))
            for i, c in enumerate(ctxs):
                d0, d5, d10 = (harmonic_shares(res[(i, v, "soft")], 196)[0] for v in steps)
                lv = [loud_level_median(res[(i, v, "di")]) for v in steps]
                tl = [tail_slope(res[(i, v, "chord")]) for v in steps]
                drop = lv[0] - lv[-1]; ok = (d10 - d0 >= sp.get("min_soft_distortion_db", 3.0) and d5 - d0 >= sp.get("min_half_distortion_db", 2.0)
                       and sp.get("min_level_drop_db", 0.5) <= drop <= sp.get("max_level_drop_db", 3.0) and tl[-1] >= tl[0] - 0.05)
                R.check("range", f"{knob} ({ctxname(c)})", ok, f"soft-picking distortion {d0:.1f} / {d5:.1f} / {d10:.1f} dB re fundamental at "
                        f"{knob} {steps[0]} / {steps[1]} / {steps[2]} (min +{sp.get('min_soft_distortion_db', 3.0):.0f} at 10, +{sp.get('min_half_distortion_db', 2.0):.0f} at 5); "
                        f"steady level {-drop:+.1f} dB (between -{sp.get('max_level_drop_db', 3.0)} and -{sp.get('min_level_drop_db', 0.5)}); "
                        f"held-chord tail {tl[0]:.2f} -> {tl[-1]:.2f} dB/s (may not decay faster)")
        else: R.check("range", knob, False, f"unknown measure {meas!r}")

TESTS = {"stability": t_stability, "sweep": t_sweep, "touch": t_touch, "aliasing": t_alias, "continuity": t_continuity,
         "alive": t_alive, "rates": t_rates, "channels": t_channels, "pump": t_pump, "range": t_range}
NEEDS_DI = {"sweep", "continuity", "alive", "rates", "channels", "pump", "range"}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("spec"); ap.add_argument("--cli"); ap.add_argument("--quick", action="store_true")
    ap.add_argument("--only"); ap.add_argument("--json"); ap.add_argument("--jobs", type=int, default=os.cpu_count())
    a = ap.parse_args()
    spec = json.load(open(a.spec)); amp = Amp(spec, a.cli); R = Report(); di = guitar_di()
    print(f"{spec['name']}: {amp.cli}"); t0 = time.time()
    with ThreadPoolExecutor(a.jobs) as pool:
        for name, fn in TESTS.items():
            if a.only and name not in a.only.split(","): continue
            fn(amp, R, pool, a.quick, di) if name in NEEDS_DI else fn(amp, R, pool, a.quick)
    print(f"\n{spec['name']}: {R.fails} failed of {len(R.rows)} checks, {time.time() - t0:.0f} s")
    if a.json: json.dump({"amp": spec["name"], "limits": LIMITS, "results": R.rows}, open(a.json, "w"), indent=1)
    sys.exit(min(R.fails, 100))

if __name__ == "__main__":
    main()
