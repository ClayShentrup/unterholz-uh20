// Unterholz UH-20: the circuit of the box, simulated from its parts. One amp, one voice, into a class AB power section.
//   PREAMP: J201 input stage; DRIVE: a cascaded J201 stage switched in ahead of the stack (0 = out); Mark III tone stack, Volume
//           (bright cap), two J201 gain stages; CLIP (v0.5): an op-amp drive stage into asymmetric red LEDs, with level makeup, at
//           the last stage's gate (0 = out).
//   POWER:  Master into a J201 long-tailed pair, then an LM3886 (class AB) with global feedback to the pair's second gate,
//           Presence in that feedback network, the speaker load, rails from an unregulated supply, and Sag (v0.5): the pair's rails
//           given a source impedance, so they droop within milliseconds when the playing loads the amp and come back in tens of
//           milliseconds as it eases. REC: an active cab simulator on the speaker output (1/20 divider); AMP: the same divider
//           without it.
// Every J201 is the vendor model (hardware/spice/j201.lib) solved per sample with its real loading (source/dsp/JfetKit.h).
// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <cmath>
#include <complex>
#ifndef UH20_DIFF
#define UH20_DIFF 1   // (round 7b) the LM3886 as a difference amplifier between the pair's drains, DC-coupled (0: drain 2 through 1u / 47k)
#endif
#ifndef UH20_FB_DC
#define UH20_FB_DC 1.5e-6   // (round 7c) the DC block in the global feedback's ground leg, 22.6 Hz: a closed-loop subsonic (0: none)
#endif
#ifndef UH20_LM_MACRO
#define UH20_LM_MACRO 1   // (round 7) the LM3886 as the netlist's op-amp macro (gain-bandwidth, slew, rails); 0 = ideal (its output saturating smoothly)
#endif
#ifndef UH20_INV_AFTER
#define UH20_INV_AFTER 1   // (round 9) the Drive path's unity inverter after the Drive stage (0: before it, as rounds 4-8), so the Drive stage's
                           // even harmonics add to Q2's and Q3's instead of cancelling them (Drive 3-5 was cleaner than Drive 0)
#endif
#ifndef UH20_POWER_OS
#define UH20_POWER_OS 1   // the power section's oversampling inside the 8x loop: 1, 2 or 4 (see PR below)
#endif
#include <rootstock/dsp.h>   // Rootstock v0.1.0: the half-band resamplers, ADAA, the guards
#include <cstdlib>
#include <algorithm>
#include <initializer_list>
#include "JfetKit.h"

// UH20_PROFILE=1 (tools/uh20_prof): time each stage with the ARM virtual counter (a lap per stage boundary); compiles to
// nothing otherwise
#if UH20_PROFILE
#include <cstdint>
namespace uh20prof {
inline uint64_t now() { uint64_t v; asm volatile("isb\n mrs %0, cntvct_el0" : "=r"(v)); return v; }
inline uint64_t acc[24] = {}, cnt[24] = {}, last = 0;
inline void lap(int k) { const uint64_t t = now(); acc[k] += t - last; ++cnt[k]; last = t; }
}
#define UH20_LAP(k) uh20prof::lap(k)
#else
#define UH20_LAP(k) ((void)0)
#endif

#ifndef UH20_G0
#define UH20_G0 0.2
#endif
namespace uh20 {

constexpr double kPi = 3.14159265358979323846;

struct Biquad {
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
    void set(double nb0, double nb1, double nb2, double na1, double na2) { b0 = nb0; b1 = nb1; b2 = nb2; a1 = na1; a2 = na2; }
    void reset() { z1 = z2 = 0; }
    inline double process(double x) {
        const double y = b0 * x + z1;
        z1 = b1 * x - a1 * y + z2;
        z2 = b2 * x - a2 * y;
        return y;
    }
    // analog (n0 + n1 s)/(d0 + d1 s), bilinear with constant K
    void firstOrder(double n0, double n1, double d0, double d1, double K) {
        const double n = d0 + d1 * K;
        set((n0 + n1 * K) / n, (n0 - n1 * K) / n, 0, (d0 - d1 * K) / n, 0);
    }
    // analog (n0 + n1 s + n2 s^2)/(d0 + d1 s + d2 s^2)
    void secondOrder(double n0, double n1, double n2, double d0, double d1, double d2, double K) {
        const double n = d0 + d1 * K + d2 * K * K;
        set((n0 + n1 * K + n2 * K * K) / n, (2 * n0 - 2 * n2 * K * K) / n, (n0 - n1 * K + n2 * K * K) / n,
            (2 * d0 - 2 * d2 * K * K) / n, (d0 - d1 * K + d2 * K * K) / n);
    }
    static double prewarp(double f, double fs) { const double w = 2 * kPi * f; return w / std::tan(w / (2 * fs)); }
    void hp2(double f, double Q, double fs) { const double w = 2 * kPi * f; secondOrder(0, 0, 1, w * w, w / Q, 1, prewarp(f, fs)); }
    void lp2(double f, double Q, double fs) { const double w = 2 * kPi * f; secondOrder(w * w, 0, 0, w * w, w / Q, 1, prewarp(f, fs)); }
    void bp2(double f, double Q, double fs) { const double w = 2 * kPi * f; secondOrder(0, w / Q, 0, w * w, w / Q, 1, prewarp(f, fs)); }
    void peak(double f0, double gdb, double q, double fs) {
        const double A = std::pow(10.0, gdb / 40), w = 2 * kPi * f0 / fs, al = std::sin(w) / (2 * q), a0 = 1 + al / A;
        set((1 + al * A) / a0, -2 * std::cos(w) / a0, (1 - al * A) / a0, -2 * std::cos(w) / a0, (1 - al / A) / a0);
    }
};


// the audio law (v0.5): smooth, 10% at half like the two-segment law it replaces, whose kink at half made a cliff mid-travel on
// every audio-taper knob (Volume 5 -> 6: +5 LU). The same resistance as v0.4.1 at 0, 5 and 10.
inline double audioLaw(double x) { return (std::pow(81.0, x) - 1) / 80; }
// the level law (v0.5) for LAUT, SUMME and ANTRIEB: a true exponential, 40 dB from bottom to top (4 dB per knob unit), 0.1 at half
// as before; below 1 on the knob it fades linearly to 0. The 81^x law's "- 1" bends it steeply near the bottom, which still read as a
// cliff against the knob's saturated top half.
// (round 5) the fade to zero only over the bottom 2% of the travel (it was 10%: at high gain 0.5 -> 1.5 jumped 5-8 LU)
inline double levelLaw(double x) { return x >= 0.02 ? std::pow(10.0, -2 * (1 - x)) : std::pow(10.0, -1.96) * x / 0.02; }
// (round 9c) SUMME's taper: the level law to 7.5, then its slope eases from 4 to 2.5 dB per unit over 7.5..8.5 (smoothstep), so the
// long-tailed pair's onset at the top of the knob is spread over more travel (a 4 dB per unit top stepped the lead's tone 8 -> 9);
// Master 10 is 3 dB under the plain law. (MASTER_TOP_DB: the dB at 10 relative to the level law's 0)
inline double masterLaw(double x) {
    const double u = 10 * x; if (u <= 7.5) return levelLaw(x);
    const double a = std::min(u - 7.5, 1.0), lo = 4 * a - 1.5 * (a * a * a - a * a * a * a / 2);   // integral of 4 - 1.5 smoothstep(a)
    const double db = -10 + lo + (u > 8.5 ? 2.5 * (u - 8.5) : 0);
    return std::pow(10.0, db / 20);
}
// BASS (v0.5 round 5): a 15k audio pot (about 13% at half), 0.6 (28^x - 1) / 27 as a fraction of the stack's 25k. On the stock stack
// (ngspice, hardware/spice/stack_bass.py) the bass at 63 Hz spans 9.4 dB and is complete by about 60% of a 25k pot, at 100 Hz 6.4 dB
// by 29%; this taper gives each quarter of the knob a share of both. v0.4.1's Bass 5 (2.5k) is Bass 5.12 here.
inline double bassLaw(double x) {
#if UH20_STOCK_TAPERS
    return x <= 0.5 ? 0.2 * x : 0.1 + 1.8 * (x - 0.5);   // the stock stack's pots (25k audio bass, linear treble, 2.5k linear mid): the reference for the per-amp tone floors
#else
#if UH20_TUNE
    if (std::getenv("BLAW_LIN")) return x;   // tune: the knob is the pot's fraction directly (0..1 of the 25k)
#endif
    // (v0.5 final) linear plus exponential: the same 15k pot (about 17% at half) with a taper-shaping resistor. On (28^x - 1) / 27 the
    // top quarter moved the audible shape 0.7 dB at clean Master 3 (dead) and the bottom 0.97 at clean Master 9.5; now each quarter
    // moves 1.2-2.0 dB at every clean context (the stack's bass is complete by 60% of the 25k, so the top stays at 0.6)
    return 0.1752 * x + 0.4248 * (std::pow(2000.0, x) - 1) / 1999;
#endif
}
// TREBLE (v0.5 round 4): a 25k audio pot (30% at half), (6^x - 1) / 5, the taper on which the stack's 4 kHz-over-500 Hz response
// (stock values, ngspice) moves in four equal steps (on the linear pot half of its 12 dB came in the first 30%, and the top quarter
// went quiet at gain). v0.4.1's Treble 3 is Treble 5.11 here.
inline double trebleLaw(double x) {
#if UH20_STOCK_TAPERS
    return x;   // the stock stack's pots (25k audio bass, linear treble, 2.5k linear mid): the reference for the per-amp tone floors
#else
    return (std::pow(6.0, x) - 1) / 5;
#endif
}
// MIDDLE (v0.5 round 5): the stock 2.5k mid pot (scaled) on an audio taper, (9^x - 1) / 8 (a little more of its 14.3 dB, ngspice, in the top half than
// equal steps, which the clipping stages after the stack even out at lead). v0.4.1's Middle 7 is Middle 8.23 here ((4.5^x - 1) / 3.5; 8.16 on round 10b's (4^x - 1) / 3, 8.59 on round 5's (9^x - 1) / 8).
#if UH20_TUNE
inline const double MID_B = std::getenv("MIDB") ? std::atof(std::getenv("MIDB")) : 4.5;
#else
constexpr double MID_B = 4.5;   // (v0.5 final) (4.5^x - 1) / 3.5. Round 10b's (4^x - 1) / 3 left the top quarter dead at clean Master 3 (shape 0.99 dB) and lead Master 9.5 (THD 1.97 dB); 4.5 gives 1.03 / 2.07, and the lead's THD 8 -> 9 stays 1.97 dB (cliff limit 2.0; 4.75 crosses it; the 9^x taper of round 5 jumped 2.4 dB there)
#endif
inline double middleLaw(double x) {
#if UH20_STOCK_TAPERS
    return x;   // the stock stack's pots (25k audio bass, linear treble, 2.5k linear mid): the reference for the per-amp tone floors
#else
    return (std::pow(MID_B, x) - 1) / (MID_B - 1);
#endif
}
inline double clampd(double x, double lo, double hi) { return x < lo ? lo : (x > hi ? hi : x); }

struct Params {
    double volume = 5, treble = 5.1139, middle = 8.2334, bass = 5.1239, presence = 5, clip = 0, sag = 0, master = 7.841;   // the reference clean tone (v0.4.1's 5 / 3 / 7 / 5 / 6 / 6.5)
    bool bright = false, shift = false;
    int output = 0;          // 0 = REC (analog cab sim), 1 = AMP (no cab)
    double inputVolts = 1.6; // volts at 0 dBFS
    double trimDb = 0;
    double drive = 0;        // DRIVE (Antrieb): 0 = the cascaded stage switched out
    bool operator==(const Params&) const = default;
};

class Engine {
public:
    void prepare(double sampleRate) {
        srate = sampleRate; OS = osFor(srate); FSI = srate * OS;
        XF = kRef ? 32768 : (int)std::lround(32768 * FSI / 384000);
        // (v0.5) the oversampling: Rootstock's polyphase IIR half-band cascades (Kahles, Esqueda & Valimaki, JAES 2019), 104 dB
        // rejection of everything folding onto 0-20 kHz and flat to 20 kHz (v0.4.1's 8th-order Butterworths drooped 10.4 dB at
        // 20 kHz and let the images through at 60 dB). Past Rootstock's 16x (the 32x convergence build) a second cascade runs inside.
        OS1 = std::min(OS, 16); OS2 = OS / OS1;
        mainUp.prepare(OS1); mainDn.prepare(OS1);
        if (OS2 > 1) { const auto d = rootstock::dsp::designHalfbandCascade(srate * OS1, 20000, 104); inUp.prepare(OS2, d); inDn.prepare(OS2, d); }
        guard.prepare(srate, 4 * VPK * KREC, 64, 0.02);
#if UH20_POWER_OS > 1
        {   // the power section's resamplers only need to keep the audio band: a wide transition, so a short half-band
            const auto d = rootstock::dsp::designHalfbandCascade(FSI, 20000, 100);
            prUp.prepare(PR, d); prDn.prepare(PR, d);
        }
#endif
        gs = srate < 32000 ? 1 : GS;   // (at 192 kHz a scaled 32 left a 6 kHz zipper after big Presence jumps: kept at 8 there)
        built = false; brightPos = tgt.bright ? 1.0 : 0.0; shiftPos = tgt.shift ? 1.0 : 0.0; gm1 = tgt.master; gv1 = tgt.volume; update(tgt, true); reset(); gliding = false;
    }
    void reset() {
        mainUp.reset(); mainDn.reset(); inUp.reset(); inDn.reset(); ig3 = igL = 0;
#if UH20_POWER_OS > 1
        prUp.reset(); prDn.reset();
#endif
        for (auto* b : {&chp, &cp1, &cp2, &clp1, &clp2, &cdrv, &cmk, &ccin, &cref, &psh, &rsh, &bsh}) b->reset();
        ledU1 = 0; ledH1 = ledTable().Hv(0); ledFresh = true; biasFresh = true;
        // DC operating point of every stage, then each network charged to it
        q1.settle(); qd.settle(); q2.settle(); q3.settle(); ltp.settle(); limReset();
        rN1.initDC(q1.vd0); rN1b.initDC(0); rN2.initDC(q2.vd0); rN3.initDC(q3.vd0); dN.initDC(LREF); dL.initDC(qd.vd0);
        cpl.initDC(ltp.d20); fb.initDC(0); spk.initDC(0); dref.initDC(ltp.d1);
        vout = 0; ofade = 0; vposR = vnegR = railRest(); ph = 0; psin = 0; pcos = 1; xf = 0; isense = 0; dsag = 0; ltp.iinj = 0; ltp.Vp = LTP_V; ltp.Vn = -LTP_V;
    }
    // A new setting glides there (v0.5): the continuous knobs move toward it with a 10 ms time constant, the circuit rebuilt every
    // 8 samples, as a turned pot moves through its travel rather than jumping (an instant jump of Master or Clip clicked); the
    // switches (Bright, Shift, Output) change at once. Before prepare(), and for a setting that does not change, nothing glides.
    // (v0.5 final, knobs clearly audible) ANTRIEB's pot law: the knob's rotation x (0..10) sets the circuit's position d = driveTaper(x).
    // Over d 0..5 the digital pot blends the Drive stage in and the sound changes steadily; past 5 the stage and the ones after it are
    // already saturated and the limiter holds the stage's input, so d 5..10 adds little (PDL +1.1 dB, against 5.3 over 0..5). The law
    // spreads d 0..5.1 over the first three quarters and puts d 5.1..10 in the last, so every quarter moves PDL >= 1 dB (or soft THD
    // >= 2) in every context and neither half carries more than 56%; and no knob unit jumps in small-signal gain (amp-sanity cliffs:
    // the steeper 0.55 x + B (e^x - 1) put d 6.6..10 in the last unit, 3.2 dB at the crunch against 0.75 before it). Smooth:
    // 0.45 x + B (e^(0.45 x) - 1), B set so that x = 10 is d = 10. The lead that was Drive 8 (d 8) is now 9.22
#if UH20_TUNE
    static inline const double DT_A = std::getenv("DTA") ? std::atof(std::getenv("DTA")) : 0.45, DT_C = std::getenv("DTC") ? std::atof(std::getenv("DTC")) : 0.45;
#else
    static constexpr double DT_A = 0.45, DT_C = 0.45;
#endif
    static double driveTaper(double x) {
        x = clampd(x, 0, 10); if (DT_A >= 1) return x;
        const double B = (10 - 10 * DT_A) / std::expm1(10 * DT_C); return DT_A * x + B * std::expm1(DT_C * x);
    }
    static double driveKnobFor(double d) {   // the inverse: the knob position for the circuit's position d (monotonic: bisection)
        double lo = 0, hi = 10; for (int it = 0; it < 60; ++it) { const double m = 0.5 * (lo + hi); if (driveTaper(m) < d) lo = m; else hi = m; } return 0.5 * (lo + hi);
    }
    void setParams(const Params& in) {
        Params np = in; np.drive = driveTaper(in.drive);
        if (np == tgt) return;
        tgt = np;
        if (!built) { brightPos = np.bright ? 1.0 : 0.0; shiftPos = np.shift ? 1.0 : 0.0; gm1 = np.master; gv1 = np.volume; update(np, false); return; }
        if (!gliding) { gliding = true; gcount = gs; }
    }
    void process(float* buf, int n) { for (int i = 0; i < n; ++i) buf[i] = (float)tick(buf[i]); }
    double tick(double in) {
        // (v0.5 final) SUMME near 0 glides sample by sample (its network alone rebuilt each sample): there its level law's relative slope
        // is steep, so the 8-sample rebuilds stepped the level by up to 2x per step and their 6 kHz zipper showed as HF (from Master 0,
        // -26 dB of HF share in the first 2 ms). Elsewhere every knob steps at gs as before
        masterFine = gliding && p.master != tgt.master && std::min(p.master, gm1) < MASTER_FINE;
        if (masterFine) {
            const double a1 = 1 - std::exp(-1 / (GLIDE_TAU * srate));
            gm1 += (tgt.master - gm1) * a1; if (std::abs(tgt.master - gm1) < 1e-6) gm1 = tgt.master;
            p.master += (gm1 - p.master) * a1; if (std::abs(gm1 - p.master) < 1e-6 && gm1 == tgt.master) p.master = tgt.master;
            masterNet(p.master, FSI);
        }
        if (gliding && ++gcount >= gs) { gcount = 0; glideStep(); }
        in = rootstock::dsp::sanitize(in, 1e3);   // (round 5) a NaN or Inf from the host would poison every filter state: silence instead
        // the input calibration and the output trim follow their settings per sample (10 ms), so a jump does not step or zipper
        ivs += (p.inputVolts - ivs) * kgain; gcur += (gout - gcur) * kgain;
        const double xin = in * ivs;
        UH20_LAP(0);
        double hi[rootstock::dsp::kMaxOversampling]; mainUp.process(xin, hi);
        UH20_LAP(1);
        if (OS2 == 1) for (int k = 0; k < OS1; ++k) hi[k] = amp(hi[k]);
        else for (int k = 0; k < OS1; ++k) { double h2[rootstock::dsp::kMaxOversampling]; inUp.process(hi[k], h2); for (int r = 0; r < OS2; ++r) h2[r] = amp(h2[r]); hi[k] = inDn.process(h2); }
        UH20_LAP(12);
        const double ydec = mainDn.process(hi);
        UH20_LAP(13);
        // should anything inside ever diverge (non-finite, or past any voltage the circuit can make for 64 samples), start again from rest
        return guard.check(ydec, [this] { reset(); }) * gcur;
    }
    double ivs = 1.6, gcur = 1, kgain = 1;
    double gm1 = 7.841, gv1 = 5;   // the two-pole glides' first stage (SUMME, LAUT)
    bool masterFine = false; static constexpr double MASTER_FINE = 1.0;

    // (v0.5 final, amp-sanity's walks at low host rates) under 32 kHz the circuit is rebuilt every sample while a knob glides: at 16 kHz
    // 8 samples stepped the glide every 0.5 ms, a 2 kHz zipper whose harmonics landed in the 4-8 kHz band (+12 / +17 dB of HF share
    // after Presence and Master jumps); from 32 kHz up every GS samples, as before
    int gs = 8;
    static constexpr int GS = 8;               // glide: samples between rebuilds (v0.5 final: 32 -> 8; a Drive 10 -> 2.3 move stepped 6.8x the playing's largest step at Master 0 / Clip 10, where the playing is smooth; 1.4x now)
    static constexpr double GLIDE_TAU = 0.010;  // glide: time constant (s)
#if UH20_TUNE
    static inline const double DRIVE_TAU = std::getenv("DTAU") ? std::atof(std::getenv("DTAU")) : 0.010;
#else
    static constexpr double DRIVE_TAU = 0.010;
#endif
    static constexpr double BRIGHT_TAU = 0.040; // the bright switch's contact: a slower glide (a 10 ms one left an HF burst 44 dB under the note)
    Params tgt; bool gliding = false; int gcount = 0;
    double brightPos = 0;   // the bright switch's contact, 0 open .. 1 closed (glided)
    double shiftPos = 0;    // TIEF's contact on the depth network, 0 shorted .. 1 open (glided like Bright's)
    double BRIGHT_C = 390e-12, BRIGHT_R = 33e3;   // HELL: 390 pF in series with 33k (v0.4.1: 1 nF alone, +7 dB of level at low Volume)
    int ofade = 0, OFADE = 1;   // the output switch's crossfade (samples left, length)
    void glideStep() {
        const double a = 1 - std::exp(-gs / (GLIDE_TAU * srate));
        Params c = tgt;   // the switches and calibrations at once
        auto mv = [&](double cur, double t) { const double v = cur + (t - cur) * a; return std::abs(t - v) < 1e-3 ? t : v; };
        c.volume = mv(p.volume, tgt.volume); c.treble = mv(p.treble, tgt.treble); c.middle = mv(p.middle, tgt.middle); c.bass = mv(p.bass, tgt.bass);
        c.presence = mv(p.presence, tgt.presence); c.clip = mv(p.clip, tgt.clip); c.sag = mv(p.sag, tgt.sag);
        // (v0.5 final, amp-sanity's walk HF share) SUMME and LAUT glide through two poles (critically damped: no initial velocity). Their
        // level law is 0 at 0, so a one-pole glide out of 0 crossed the law's steep start (0 to -40 dB) in a quarter of a millisecond: from
        // Master 0 the level came up within about 1 ms, where from 0.3 it glided over about 11 ms (+43 dB of HF share, 44.1 kHz walk 2)
        if (!masterFine) { gm1 = mv(gm1, tgt.master); c.master = mv(p.master, gm1); } else c.master = p.master;
        gv1 = mv(gv1, tgt.volume); c.volume = mv(p.volume, gv1);
        // (v0.5 final, the review) Drive always glides, across its switch too (it switches in at the first step, with almost none of the
        // blend), and slower than the other knobs (DRIVE_TAU), slower than its limiter's 50 ms averaging detector: jumping across the switch
        // to Drive 10 at once started the stage from its reset at full gain, and the burst got through the fade (crunch, Drive 0 -> 10:
        // -30 dBFS above 3 kHz, 8.5x the note's largest step)
        { const double ad = 1 - std::exp(-gs / (DRIVE_TAU * srate)), v = p.drive + (tgt.drive - p.drive) * ad; c.drive = std::abs(tgt.drive - v) < 1e-3 ? tgt.drive : v; }
        { const double ab = 1 - std::exp(-gs / (BRIGHT_TAU * srate)), bt = tgt.bright ? 1.0 : 0.0, nb = brightPos + (bt - brightPos) * ab; brightPos = std::abs(bt - nb) < 1e-3 ? bt : nb; }
        { const double ab = 1 - std::exp(-gs / (BRIGHT_TAU * srate)), st = tgt.shift ? 1.0 : 0.0, ns = shiftPos + (st - shiftPos) * ab; shiftPos = std::abs(st - ns) < 1e-3 ? st : ns; }
        update(c, false);
        if (c == tgt && gm1 == tgt.master && gv1 == tgt.volume && brightPos == (tgt.bright ? 1.0 : 0.0) && shiftPos == (tgt.shift ? 1.0 : 0.0)) gliding = false;
    }

    // ---------------------------------------------------------------- circuit
    static constexpr double VPRE = 18;        // preamp supply
    static constexpr double RL = 8;            // speaker load, ohms (nominal)
    // (round 5) the speaker's own impedance for the current the supply delivers (and Sag senses): a 12-inch guitar driver, Re 6.4 ohm
    // and Le 0.6 mH in series with its motional resonance (85 Hz, Qms 5, Qes 0.6: Res 53 ohm, Lces 19.9 mH, Cmes 176 uF in parallel).
    // The LM3886 holds the voltage whatever the load; the current is what changes (an 8 ohm resistor overstated it at resonance).
    jk::Network<3> spk;
    inline double spkI(double v) { const double v0 = spk.process(v); return (v - v0) * (1 / SPK_RE); }
    static constexpr double SPK_RE = 6.4, SPK_LE = 0.6e-3, SPK_RES = 53.0, SPK_LCES = 19.9e-3, SPK_CMES = 176e-6;
    static constexpr double GLM = 1 + 22e3 / 5.6e3;   // LM3886 non-inverting gain (v0.5 round 6 and before)
    // (round 7b) the LM3886 as a difference amplifier, gain R2 / R1 = 1 + 22k / 5.6k (R2 = 22k + 5.6k), on (drain 2 - ref), both
    // buffered (an OPA2134: drain 2 and ref); ref is drain 1 through 10M / 1 uF (0.016 Hz). At DC that is the pair's two drains, so the
    // speaker's DC is servoed by the global loop (unity gain at DC); in band it is drain 2 alone, as v0.5 round 6's 1u / 47k coupling
    // gave (which stays on drain 2 as its load). Nothing AC-couples the loop.
    static constexpr double DIFF_R1 = 5.6e3, DIFF_R2 = 27.6e3, REF_R = 10e6, REF_C = 1e-6;
    jk::Network<1> dref;   // drain 1 -> 1M -> ref (1 uF)
    static constexpr double KREC = 1.0 / 20;   // speaker output to the cab simulator's input (19.1k/1k divider)
    // The output's calibration, not a part of the circuit: the plug-in reads the REC or AMP jack as an interface would, 2.4 V peak
    // = 0 dBFS (the output's counterpart of the input's 1.6 V, Params::inputVolts). The REC jack's ceiling, the LM3886 clipping
    // through the divider and the cab simulator, is about 2.3 V, so the hottest settings peak just under 0 dBFS and the studio clean
    // about 7.5 dB under it (hardware/DESIGN.md, v0.4.1). Applied at the very end, with the output trim.
    static constexpr double VFS = 2.4;
#ifndef UH20_DEEP_R
#define UH20_DEEP_R 68e3
#endif
#ifndef UH20_DEEP_C
#define UH20_DEEP_C 10e-9
#endif
    static constexpr double DEEP_R = UH20_DEEP_R, DEEP_C = UH20_DEEP_C;
#ifndef UH20_TIEF_C
#define UH20_TIEF_C 1.5e-6
#endif
    static constexpr double TIEF_C = UH20_TIEF_C;   // TIEF's depth network in the global feedback
    double CCOMP = 220e-12;                    // compensation capacitor on the pair's output drain
    // UH20_REFERENCE=1 builds the reference engine (uh20_cli_ref): 8x oversampling and the original general solvers, the engine
    // tests/reference was rendered with. The default build solves the same circuit with the analytic Newtons in JfetKit.h.
#if UH20_REFERENCE
    static constexpr bool kRef = true;
#undef UH20_OS
#define UH20_OS 8
#else
    static constexpr bool kRef = false;
#endif
#ifndef UH20_OS
#define UH20_OS 8
#endif
    // the oversampling factor: UH20_OS (8) at 44.1/48 kHz; at higher host rates the same internal rate (about 384 kHz), which is
    // what the solvers and the aliasing budget were set at: 4x at 88.2/96 kHz, 2x at 176.4/192 kHz (the reference: 8x at any rate)
    // the Clip LEDs: the exact per-sample diode-string solve in every build (v0.5 final). The first-order ADAA (UH20_LED_EXACT=0, kept
    // for comparison) ran on the nonlinear residual only, half a sample late against the undelayed linear part; at high drive their sum
    // leaked about 0.5 (u[n] - u[n-1]) through the clipper: 8x against 32x, 0.52 dB in the 20 kHz band at Volume 8 / Clip 10 and 0.52 dB
    // at 79 Hz at Volume 10 / Master 10 / Clip 10 / Presence 10 (reference_check's 0.5 dB tone rule); the music NMR there -5.7 dB against
    // -28.6 with the exact solve, which also leaves only the 0.29 dB discretisation baseline at 20 kHz. Cost: +15-30% CPU
#ifndef UH20_LED_EXACT
#define UH20_LED_EXACT 1
#endif
    static constexpr bool kLedExact = UH20_LED_EXACT;
    static int osFor(double sr) { return kRef || sr < 80000 ? UH20_OS : std::max(1, sr < 160000 ? UH20_OS / 2 : UH20_OS / 4); }
    int OS = UH20_OS;
    double ig3 = 0, igL = 0;   // Q3's and the pair's first gate's currents (junction and capacitances), injected back into their gate networks
    // Q1's gate: the input through 1k, with a 1M leak to ground (the netlist's RIN / RLK): its Thevenin
    static constexpr double KQ1 = 1e6 / (1e6 + 1e3), RQ1 = 1e3 * 1e6 / (1e6 + 1e3);
    jk::GateClamp gc1, gcD, gc2, gc3, gcL;   // the gates' clamps (early-out biases from jk::gateOff, per knob move)
    jk::DiodeStringSolver led;
    Params p;
    double srate = 48000, FSI = 384000;
    // POWER_OS: the power section's oversampling inside the 8x loop (1, 2 or 4), one compile-time constant; above 1 it needs
    // Rootstock's half-band Upsampler/Downsampler (the factor is chosen against the suite's masked-audibility aliasing criterion)
    static constexpr int PR = UH20_POWER_OS;
    static_assert(PR == 1 || PR == 2 || PR == 4, "POWER_OS is 1, 2 or 4");
#if UH20_POWER_OS > 1
    rootstock::dsp::Upsampler prUp; rootstock::dsp::Downsampler prDn;
#endif
    rootstock::dsp::Upsampler mainUp, inUp; rootstock::dsp::Downsampler mainDn, inDn;
    int OS1 = 8, OS2 = 1;
    rootstock::dsp::DivergenceGuard guard;
    jk::JStage q1, qd, q2, q3;     // input stage, Drive stage, the two gain stages
    jk::LongTailPair ltp;
    jk::Network<11> rN1;  // Q1 drain -> 4.7k -> A -> Mark III stack -> Volume (bright) -> 22n -> Q2 gate (1M); A -> 0.47u -> LEDs
    jk::Network<3> rN1b;  // (v0.5 final) the follower at the Volume wiper -> the bass trim scaled 1/10 -> Q2's gate (10k)
    jk::Network<3> rN2;
    // (round 8, 2026-11-29) the MCU sets a digital pot from LAUT and ANTRIEB (the Volume pot's and the Drive pot's second gangs, read by
    // its ADC): the Q2 -> Q3 pad's bottom leg, 1k plus a 100k digital pot, resting at 5.8k (6.8k: the pad as before, so the clean
    // defaults and the puzzle are untouched at ANTRIEB <= 5). ANTRIEB's term eases in over the first half unit past 5 (quadratic: C1),
    // rises linearly to the lead at ANTRIEB 8, then eases into a falling slope that offsets most of the Drive pot's own 4 dB per unit.
    // With the Drive stage in, Volume above 5 takes the pad below its rest by PAD_STACK dB per unit (fading in over ANTRIEB 0..PAD_DF):
    // stacked, the Drive stage's gain and the Volume pot's would otherwise multiply (Drive 10 + Volume 10: between-note hiss 5.5 dB under
    // the playing; now about -24, as v0.4.1's -23). (round 8d, Clay's redirect: the crunch reference is the Studio Pre itself, TONEX
    // 'Full 20s', which the circuit meets at Volume 7.5 / Master 7.5 with the pad at rest (THD within 2 dB at -36..-6 dBFS, compression
    // within 0.7 dB), so Volume has no pad term of its own any more: round 8's Volume term was for a JTM45 crunch, now withdrawn)
    // (v0.5 final, every pot <= 100k) the trim's 1M equivalent is two 100k digital pots (MCP41HV51, rheostat mode, 75 ohm wiper) on one
    // code: BT_RMIN is 10x that wiper resistance, BT_RMAX 10x the pot (see rN1 and rN1b)
    static constexpr double BT_CA = 15e-9, BT_CB = 205e-9, BT_RMIN = 750, BT_RMAX = 1e6;
#if UH20_TUNE
    static inline bool BT_DBFADE = !std::getenv("BTOHM"), BT_SS = std::getenv("BTSS") != nullptr; static inline double BT_FREF = std::getenv("BTF") ? std::atof(std::getenv("BTF")) : 100.0, BT_D1 = std::getenv("BTD1") ? std::atof(std::getenv("BTD1")) : 8.5, BT_Q = std::getenv("BTQ") ? std::atof(std::getenv("BTQ")) : 1.0;
    static inline double DW_K = std::getenv("DWK") ? std::atof(std::getenv("DWK")) : 2.5;
#else
    static constexpr bool BT_DBFADE = true, BT_SS = false; static constexpr double BT_FREF = 100.0, BT_D1 = 8.5, BT_Q = 1.0, DW_K = 2.5;
#endif   // the crunch's bass trim (see rN1)
    // (v0.5 final, knobs clearly audible) the BASS SHELF: an op-amp half with a dual 100k digital pot ganged to TIEFEN, a non-inverting
    // stage of gain G0 = 1 + Rf / Rg (then 1 / G0 again) whose feedback legs each have a pot element bypassed by a capacitor: the boost pot
    // (Rb, with Cb) in series with Rf, the cut pot (Rc, with Cc) in series with Rg. At the reference Bass both are 0 and the stage is flat;
    // above it Rb lifts the lows (up to (Rg + Rf + Rb) / (Rg + Rf)), below it Rc lowers them (down to about Rg / (Rg + Rf)). BS_POS: where
    // it sits, 1 = (a) the Volume wiper's follower (ahead of Q2), 2 = (c) after Q3's follower (ahead of Master), 0 = none
#if UH20_TUNE
#define UH20_ENVB(n, d) (std::getenv(n) ? std::atof(std::getenv(n)) : (d))
    static inline const int BS_POS = (int)UH20_ENVB("BSPOS", 2);
    static inline const double BS_RF = UH20_ENVB("BSRF", 15e3), BS_RG = UH20_ENVB("BSRG", 10e3), BS_CB = UH20_ENVB("BSCB", 15e-9), BS_CC = UH20_ENVB("BSCC", 22e-9),
        BS_BMAX = UH20_ENVB("BSBMAX", 21.5e3), BS_CMAX = UH20_ENVB("BSCMAX", 50e3), BS_BP = UH20_ENVB("BSBP", 1.0), BS_CP = UH20_ENVB("BSCP", 2.0), BS_REF = UH20_ENVB("BSREF", 5.1239);
#undef UH20_ENVB
#else
    static constexpr int BS_POS = 2;   // (coordinator's ruling: both placements measured; (c) chosen, see DESIGN "Bass")
    static constexpr double BS_RF = 15e3, BS_RG = 10e3, BS_CB = 15e-9, BS_CC = 22e-9, BS_BMAX = 21.5e3, BS_CMAX = 50e3, BS_BP = 1.0, BS_CP = 2.0, BS_REF = 5.1239;
#endif
    void bassShelfSet(Biquad& f, double bass, double K) const {   // the shelf's H = G / G0 for this Bass (one pot element is 0)
        const double Rs = BS_RG + BS_RF;
        if (bass >= BS_REF) {
            const double u = clampd((bass - BS_REF) / (10 - BS_REF), 0, 1), Rb = BS_BMAX * std::pow(u, BS_BP), tb = Rb * BS_CB;
            f.firstOrder(Rs + Rb, Rs * tb, Rs, Rs * tb, K);
        } else {
            const double v = clampd((BS_REF - bass) / BS_REF, 0, 1), Rc = BS_CMAX * std::pow(v, BS_CP), tc = Rc * BS_CC;
            f.firstOrder(BS_RG * (Rs + Rc), BS_RG * Rs * tc, Rs * (BS_RG + Rc), Rs * BS_RG * tc, K);
        }
    }
    // (a) the op-amp works at G0 and a divider after it returns 1 / G0 (its input is the Volume wiper: no divider may load it); (c) a
    // 1 / G0 divider ahead of its input (Rf over Rg, from the follower through 10 uF), so the op-amp's output is the shelved signal itself.
    // An OPA2134 half on +/-15 V: within its rails (saturating smoothly)
    inline double bassShelf(double v) {
        const double g0 = (BS_RG + BS_RF) / BS_RG;
        return BS_POS == 1 ? softRail(g0 * bsh.process(v), -13.5, 13.5, 0.5) / g0 : softRail(bsh.process(v), -13.5, 13.5, 0.5);
    }
    static double bassTrimR(double volume, double drive) {   // cubic over Volume 5..8: the shelf (set mostly by 3k-300k) grows evenly;
        // (round 9c) and it fades out as ANTRIEB comes in (0..4: the lead has its own trims ahead of the Drive stage), so Volume at the lead does not step its tone
        const double t = clampd((volume - 5) / 3, 0, 1), d = clampd(drive / (BT_DBFADE ? BT_D1 : 4.0), 0, 1), rv = BT_RMIN + BT_RMAX * t * t * t;
        if (d <= 0 || !BT_DBFADE) return d <= 0 ? rv : BT_RMIN + BT_RMAX * t * t * t * (1 - d * d * (3 - 2 * d));
        // (round 10) the fade in dB: the MCU sets the pot so the shelf's loss at BT_FREF falls evenly with ANTRIEB (a smoothstep in dB), not
        // in ohms (the shelf acts mostly over 3k-300k, so a fade in ohms came all at once near its end: +2.8 dB at 196 Hz from Drive 3 to 4)
        const double target = btLossDb(rv) * (1 - (BT_SS ? d * d * (3 - 2 * d) : std::pow(d, BT_Q)));
        double lo = std::log(BT_RMIN), hi = std::log(rv); for (int it = 0; it < 40; ++it) { const double m = 0.5 * (lo + hi); if (btLossDb(std::exp(m)) < target) hi = m; else lo = m; }
        return std::exp(0.5 * (lo + hi)); }
    static double btLossDb(double r) {   // |H| at BT_FREF of (BT_CA || (BT_CB + r)) into 100k, dB re the shelf with r = 0 (<= 0)
        const double w = 2 * kPi * BT_FREF; auto H = [&](double rr) { const std::complex<double> zA(0, -1 / (w * BT_CA)), zB = std::complex<double>(rr, -1 / (w * BT_CB)), z = zA * zB / (zA + zB); return std::abs(100e3 / (100e3 + z)); };
        return 20 * std::log10(H(r) / H(BT_RMIN)); }
#if UH20_TUNE
    static inline double DOP_K = std::getenv("DOPK") ? std::atof(std::getenv("DOPK")) : 0.5;
    static inline double DOP_LEAD = std::getenv("DOPX") ? std::atof(std::getenv("DOPX")) : -3.4, DOP_BASE = std::getenv("DOPB") ? std::atof(std::getenv("DOPB")) : 1.25, DOP_LO = std::getenv("DOPLO") ? std::atof(std::getenv("DOPLO")) : 6.0, DOP_HI = std::getenv("DOPHI") ? std::atof(std::getenv("DOPHI")) : 10.0;
    static inline double PAD_LEAD = std::getenv("PADX") ? std::atof(std::getenv("PADX")) : 0.0, PAD_A = std::getenv("PADA") ? std::atof(std::getenv("PADA")) : 5.0, PAD_B = std::getenv("PADB") ? std::atof(std::getenv("PADB")) : 8.0;
    static constexpr double PAD_EASE = 0.5;
#else
    static constexpr double DOP_K = 0.5;   // (round 10b) the Drive output pad as a gang of the Drive pot: half its gain into the stage above Drive 6 (the knee rule: THD over small-signal gain <= 6 dB per dB along Drive)
    static constexpr double DOP_LEAD = -3.4, DOP_BASE = 1.25, DOP_LO = 6.0, DOP_HI = 10.0;   // (round 9c) -3.4 dB by Drive 10, quadratic from 6
    static constexpr double PAD_LEAD = 0.0, PAD_EASE = 0.5, PAD_A = 5.0, PAD_B = 8.0;
#endif
#if UH20_TUNE
    static inline double PAD_STACK = std::getenv("PSTK") ? std::atof(std::getenv("PSTK")) : 1.8;
    static constexpr double PAD_DF = 6.0;
#else
    static constexpr double PAD_STACK = 1.8, PAD_DF = 6.0;   // (round 9) 2.4 -> 1.8: with the limiter the stacked lead no longer gets louder with Volume, so Drive at Volume 10 fell 1.8 dB
#endif
    static double padEase(double x) { return x <= 0 ? 0 : (x < PAD_EASE ? x * x / (2 * PAD_EASE) : x - PAD_EASE / 2); }
    static double padDb(const Params& q) {
        const double f = std::min(std::max(q.drive / PAD_DF, 0.0), 1.0);
        // (round 9) with the limiter holding the Drive stage's peaks, the lead's level into Q3 and the power section is set by the pad alone:
        // ANTRIEB takes it PAD_LEAD dB below its rest, easing in from 5 to 8 (smoothstep), so the LM3886 has the headroom of the crunch at
        // Master 9.5 (it clipped there by 4-5 dB before)
        const double t = clampd((q.drive - PAD_A) / (PAD_B - PAD_A), 0, 1);
        return PAD_LEAD * t * t * (3 - 2 * t) - PAD_STACK * f * padEase(q.volume - 5);
    }
    static double padR(const Params& q) {   // the pad's bottom leg (1k + the digital pot): 6.8k at rest
        const double db = padDb(q);
        if (db == 0) return 6800;
        const double r = 6.8 / 106.8 * std::pow(10.0, db / 20);
        return std::min(std::max(100e3 * r / (1 - r), 1e3), 101e3);
    }
    // Q2 drain -> 22n -> 100k -> Q3 gate (padR)
    jk::Network<6> rN3;   // Q3 follower -> 4.7k -> 1u -> 4.7k -> Master (100k, the level law) -> 1u -> LTP gate (100k)
    // DRIVE stage parts (v0.3.1): coupling cap, the resistors above and below the 100k pot, gate stopper, drain resistor and the
    // capacitor across it, source resistor and its (partial) bypass
    // (round 9, the pristine lead) the stage degenerated (its source bypass gone: Rs 6.2k unbypassed, so it saturates softly and odd, the
    // glassy bite, and only on the peaks the limiter lets through), Rtop 150k / Rbot 33k (a gentler pot law: the limiter, not raw gain,
    // carries the top of the knob), Cc 4.7n into the pot (a 120 Hz bass trim after the limiter, so the low strings drive the stage less)
    // (round 10) the pot's bottom (Rbot) returns to +0.7 V (Vb: the 18 V supply through a 2.2M / 91k divider, 10 uF to ground) instead of
    // ground, so the degenerated stage idles at 0.16 mA, its drain at 7.5 V (it idled at 13.6 V, 65 uA: a hard pick drove it into cutoff
    // on one side, its drain mean fell 3.3 V, and that rectified step through the stack's coupling settled the lead 0.8 dB after the pick:
    // the Red Rocks 18.85 s duck, 3.2 dB at Drive 10 / Master 3 and 2.6 at Drive 5)
    // (round 10) the bass trims ahead of the stage are SHELVES (Cc with Rsh across it, behind a 1 uF DC block), not high-passes: the two
    // high-passes (3.3n into the pot, 3.3n into the limiter's divider: 139 and 124 Hz) turned the Drive branch's lows about 100 degrees
    // against the clean branch, so the blend passed through an H2 null and a 1.5 dB dip of the low strings' fundamental as Drive came in;
    // a shelf to about -5 dB below 100 Hz leads at most about 25 degrees, and through the blend the two branches stay in step
    struct DriveParts { double Cc = 3.3e-9, Rsh = 270e3, Cblk = 1e-6, Rtop = 165e3, Rbot = 82e3, Rstop = 47e3, Rd = 68e3, Cd = 1e-9, Rs = 6200, Cs = 0, Vb = 0.7;
#if UH20_TUNE
        DriveParts() { auto e = [](const char* k, double& v) { if (auto x = std::getenv(k)) v = std::atof(x); }; e("DCC", Cc); e("DSH", Rsh); e("DRSTOP", Rstop); e("DVB", Vb); e("DRD", Rd); e("DRT", Rtop); e("DRB", Rbot); e("DRS", Rs); e("DCS", Cs); }
#endif
    } dp;
    // (round 9) the DRIVE LIMITER: a discrete JFET-VCR limiter (the 1176's form) between Q1's follower and the inverting buffer that feeds
    // the Drive pot, so the Drive stage is driven past its knee only as far as the pristine lead allows, and the Drive knob raises the
    // gain into it (more sustain and compression) rather than how far the peaks overdrive the stage. The audio path: 1 uF -> (3.3n || 330k)
    // -> Ra 390k -> node v (Rb 10k to the reference, and a J201's drain: its source on the reference) -> an op-amp at x G (1 + 80.6k / (1k +
    // 47u)) -> the Drive pot.
    // The J201's gate: 1M from the control voltage and 1M from its own drain (the half-drain feedback that cancels the channel's even
    // order). The detector: a precision full-wave rectifier on the makeup amp's output -> an averaging RC (Ratt into Ca) -> a buffer ->
    // the control amp, Vc = K (env - Vth) - Voff, held between VcMin and 0 V (diodes) so the gate
    // never conducts; Vth = Thr (Rtop + 100k + Rbot) / (100k dv + Rbot): the threshold amp's input resistor is the Drive pot's third gang
    // (its lower section, a rheostat, with Rbot in series), so the threshold referred to the Drive stage's gate is Thr at any setting.
#if UH20_TUNE
    static inline double PW_STOP = std::getenv("PWSTOP") ? std::atof(std::getenv("PWSTOP")) : 0.0, PW_FBR = std::getenv("PWFBR") ? std::atof(std::getenv("PWFBR")) : 100e3, PW_RT = std::getenv("PWRT") ? std::atof(std::getenv("PWRT")) : 30e3;
#else
    static constexpr double PW_STOP = 0.0, PW_FBR = 100e3, PW_RT = 30e3;
#endif
#if UH20_TUNE
    static inline double LIM_HI_DB = std::getenv("LHI") ? std::atof(std::getenv("LHI")) : -1.5, LIM_HA = std::getenv("LHA") ? std::atof(std::getenv("LHA")) : 7.5, LIM_HB = std::getenv("LHB") ? std::atof(std::getenv("LHB")) : 10.0;
    static inline double LIM_LO_DB = std::getenv("LLO") ? std::atof(std::getenv("LLO")) : 8.0, LIM_DA = std::getenv("LDA") ? std::atof(std::getenv("LDA")) : -3.0, LIM_DB = std::getenv("LDB") ? std::atof(std::getenv("LDB")) : 8.0;
#else
    static constexpr double LIM_HI_DB = -1.5, LIM_HA = 7.5, LIM_HB = 10.0;   // (round 10b) the hold eased 1.5 dB over Drive 7.5..10 (smoothstep: the MCU's digital pot in the threshold amp): the ganged pad lets the top of the knob 0.7 dB hotter into the power section, and this keeps Drive 10's chord as clear at Master 9.5
    static constexpr double LIM_LO_DB = 8.0, LIM_DA = -3.0, LIM_DB = 8.0;   // (round 9c) the threshold raised (7.1 dB at the switch, a smoothstep from -3 to 8 of the knob), easing to the gang's law by Drive 8: the limiter rides the lead, not the blend
#endif
#if UH20_TUNE
    static inline bool LIM_SHARED = std::getenv("LSH") != nullptr, LIM_AVG = !std::getenv("LPEAK");
    static inline double LIM_AV2 = std::getenv("LAV2") ? std::atof(std::getenv("LAV2")) : 0.0;
    static inline double LIM_PK = std::getenv("LPK") ? std::atof(std::getenv("LPK")) : 0.0, LIM_PKR = std::getenv("LPKR") ? std::atof(std::getenv("LPKR")) : 15e3;
#else
    static constexpr bool LIM_SHARED = false, LIM_AVG = true;
    static constexpr double LIM_AV2 = 0.0;
    static constexpr double LIM_PK = 0.0, LIM_PKR = 15e3;
#endif
    static constexpr double LREF = VPRE / 2;
    // (round 10) VcMin -6 -> -2.5 V (the control amp's lower clamp diode to -2.5 V): at K 0.7 the control amp sat in its linear range at
    // rest, so the averager's ripple at twice the note reached node v through the gate's 2 x 1M as an H2 of its own (Drive 3 had fewer
    // harmonics than Drive 1); clamped, the gate rests at -1.25 V, 0.65 V past pinch-off, and limiting is unchanged. With the shelving
    // trims (less level at 200-400 Hz into the stage) the makeup G 69 -> 81.6 and Thr 0.85 -> 1.35 restore the lead's saturation and sustain.
    struct LimParts { double Cin = 3.3e-9, Rsh = 330e3, Cblk = 1e-6, Ra = 390e3, Rb = 10e3, G = 81.6, Rg = 1e6, Ratt = 50e3, Rrel = 100e3, Ca = 1e-6, Rsm = 100, Csm = 1e-6,
                      K = 0.7, Voff = 1.6, Thr = 1.35, VcMin = -2.5, VcMax = 0, Rgain = 1e3, Cgain = 47e-6, RbotT = 330e3;

#if UH20_TUNE
        LimParts() { auto e = [](const char* k, double& v) { if (auto x = std::getenv(k)) v = std::atof(x); };
            e("LCIN", Cin); e("LSHR", Rsh); e("LRA", Ra); e("LRB", Rb); e("LG", G); e("LTA", Ratt); e("LTR", Rrel); e("LRSM", Rsm); e("LK", K); e("LVOFF", Voff); e("LVCMIN", VcMin); e("LTHR", Thr); e("LRBT", RbotT); }
#endif
    } lp;
    jk::Network<4> lN;   // Q1 follower -> Cin -> Ra -> v (Rb): the limiter's divider
    jk::JCap lgs, lgd;   // the VCR J201's junction capacitances
    double lv = 0, lvg = 0, lenv = 0, lsm = 0, lVc = -6, lVth = 1, lVthS = 1, lT = 1 / 384000.0, lvP = 0, lhv = 0, lhpA = 0, lhpB = 1, lClean = 0, lpk = 0;
    void limReset() { lN.initDC(q1.vd0); lVthS = lVth; lv = lvg = lenv = lsm = lvP = lhv = lpk = 0; lVc = lp.VcMin; lgs.rest(lVc / 2); lgd.rest(lVc / 2); }
    // one sample of the limiter: returns the makeup amp's output about the reference (LREF, the 18 V supply's mid-rail: a divider and a buffer)
    inline double limiter(double b1) {
        const double vth = lN.injV(b1), rth = lN.Zi, Rg = lp.Rg;
        lgs.predict(); lgd.predict();
        double v = lv, vg = lvg, iout = 0;
        for (int pass = 0; pass < 6; ++pass) {
            const double gS = lgs.g, hS = lgs.h, gD = lgd.g, hD = lgd.h, den = 2 / Rg + gS + gD;
            const double A = (lVc / Rg - hS - hD) / den, B = (1 / Rg + gD) / den;
            for (int it = 0; it < 30; ++it) {
                double gm, gds; vg = A + B * v; const double id = jk::J201::idd(vg, v, gm, gds);
                const double f = (vth - v) / rth + gD * (vg - v) + hD - id - (v - vg) / Rg;
                const double fp = -1 / rth + gD * (B - 1) - gm * B - gds - (1 - B) / Rg, dv = -f / fp;
                v += dv; if (std::abs(dv) < 1e-10) break;
            }
            vg = A + B * v; iout = jk::J201::id(vg, v) + (v - vg) / Rg - (gD * (vg - v) + hD);
            if (lgs.near(vg) && lgd.near(vg - v)) break;
            lgs.at(vg); lgd.at(vg - v);
        }
        lgs.commit(vg); lgd.commit(vg - v); lv = v; lvg = vg;
        lN.process(b1, -iout);
        // the makeup amp: x G in band, x 1 at DC (its 1k gain leg returns through Cg): the control voltage's DC through the half-drain
        // feedback resistor (Vc / 2M into the divider, tens of mV at v) must not reach the detector
        const double hv = lhpB * (v - lvP) + lhpA * lhv; lvP = v; lhv = hv;
        const double m = softRail(v + (lp.G - 1) * hv, 0.02 - LREF, VPRE - 0.02 - LREF, RAILK);   // the makeup amp's swing about the mid-rail reference
        lClean = softRail(v + ((lp.Ra + lp.Rb) / lp.Rb - 1) * hv, 0.02 - LREF, VPRE - 0.02 - LREF, RAILK);   // the clean branch's tap: the divider undone, x (Ra + Rb) / Rb
        // the detector (backward Euler): the peak detector's ideal diode conducts while the rectified signal is above its capacitor
        const double a = std::abs(m), kT = lT / lp.Ca;
        double e;
        if (LIM_AVG) e = (lenv + kT * a / lp.Ratt) / (1 + kT / lp.Ratt);   // an averaging detector: the rectifier into Ratt and Ca, no diode
        else {
            e = (lenv + kT * a / lp.Ratt) / (1 + kT * (1 / lp.Ratt + 1 / lp.Rrel));
            if (e > a) e = lenv / (1 + kT / lp.Rrel);
        }
        lenv = e;
        if (LIM_PK > 0) {   // (probe) a parallel fast peak detector (3.3k / 1u, release LIM_PKR), its output scaled LIM_PK: env = max
            double q = (lpk + kT * a / 3.3e3) / (1 + kT * (1 / 3.3e3 + 1 / LIM_PKR)); if (q > a) q = lpk / (1 + kT / LIM_PKR); lpk = q; e = std::max(e, LIM_PK * q);
        }
        if (LIM_AVG) { if (LIM_AV2 > 0) { const double k2 = lT / (LIM_AV2 * lp.Ca); lsm = (lsm + k2 * e) / (1 + k2); } else lsm = e; }   // (round 9b) the averager drives the control amp through a buffer (LIM_AV2: a second buffered RC)
        else { const double ks = lT / (lp.Rsm * lp.Csm); lsm = (lsm + ks * e) / (1 + ks); }
        // (v0.5 final, amp-sanity's walks) the threshold reaches the control amp through 10k / 1u (10 ms), as Clip's bias reaches its
        // references: a fast Drive move (10 -> 8.26) swung the threshold within milliseconds and the VCR's gain with it, +9 dB of HF share
        { const double kth = lT / 10e-3; lVthS = (lVthS + kth * lVth) / (1 + kth); }
        lVc = clampd(lp.K * (lsm - lVthS) - lp.Voff, lp.VcMin, lp.VcMax);
        return m;
    }
    jk::Network<6> dN;    // Drive: Q1 follower -> 1k -> 47n -> 39k -> 100k log pot (3.3k below it) -> 47k gate stopper -> Drive stage gate
    jk::Network<1> dL;    // Drive stage drain: 1 nF across its 68k drain resistor
    double dw = 1;        // the Drive blend gang: 0 = Q1's follower, 1 = the Drive stage
    double dop = 1;       // (round 9) the Drive stage's output pad (the MCU's digital pot from ANTRIEB): DOP_LEAD dB, easing in over 5..8
#if UH20_TUNE
    static inline double DBLEND = std::getenv("DBL") ? std::atof(std::getenv("DBL")) : 0.5;
#else
    static constexpr double DBLEND = 0.5;   // (round 10) the blend over the first half (round 9: 60%; with the trims as shelves the branches stay in step, and the lead's grid starts at 5.5)
#endif
    jk::Network<2> cpl;   // LTP drain 2 -> 1u -> LM3886 + input (47k)
    jk::Network<5> fb;    // speaker -> 100k -> LTP gate 2 (4.7k; Presence: 0.1u + 5k)
    Biquad chp, cp1, cp2, clp1, clp2;
    double a1 = 0, a2 = 0, csc = 4.12 / 14.12, gout = 1;
    bool con = false, don = false, built = false; int xf = 0, XF = 32768;   // Drive switch fade: ~85 ms
    // (v0.5 final, amp-sanity's walks) the fade is a smoothstep of min(1, XF_SPEED t): the linear one's kink where it ended (43 ms after a
    // Drive 0 -> 8 move) read +6.3 dB of HF share on a ringing chord
    static double xfShape(double u) { u = clampd(u, 0, 1); return u * u * (3 - 2 * u); }
    static double xfShapeInv(double w) { double lo = 0, hi = 1; for (int i = 0; i < 40; ++i) { const double m = 0.5 * (lo + hi); if (xfShape(m) < w) lo = m; else hi = m; } return 0.5 * (lo + hi); }
#if UH20_TUNE
    static inline const double XF_SPEED = std::getenv("XFS") ? std::atof(std::getenv("XFS")) : 2.0;
#else
    static constexpr double XF_SPEED = 2.0;   // (v0.5 final) the Drive switch's fade over half its 85 ms (was an eighth: a Drive 0 -> 7.8 move clicked 3.9x in the knob walks)
#endif
    double rsup = 0.3, vout = 0, vposR = 30, vnegR = 30, ph = 0;
    // CLIP (v0.5, a character knob: Clay, 2026-11-28, "hold the amount of apparent distortion fixed while changing the mix of how
    // you get it"). The LEDs sit at Q1's follower, ahead of the Drive stage and the tone stack (where the Jubilee's diodes sit: the
    // stack shapes their edge), and every JFET stage after them is what squashes at Clip 0. The circuit: Q1's follower -> 2.2 uF ->
    // a 1/4 divider -> channel 1 of a PGA2311 (a dual digitally set gain, 0.5 dB steps, on +/-5 V) -> an OPA2134 at x4 on +/-15 V:
    // together the drive G -> Rs 4.7k -> the LEDs (two red LEDs in series on the positive swing, one on the negative) -> buffer ->
    // 1/4 -> channel 2 of the PGA2311 at 1 / G (times the makeup MK) -> x4 -> a buffer referenced to the follower's resting voltage
    // (the follower's output through 1M / 10 uF, buffered) -> the Drive stage and the stack, as the follower drives them at Clip 0.
    // The two channels are the Clip pot's two gangs, set by the head's MCU (see clipGain and hardware/DESIGN.md): G = G0^(1 - c)
    // (VK / (KAPPA ONSET))^c, c = (Clip / 10)^CPOW, where ONSET is the amplitude at this node where the stages after it begin to
    // squash (measured from this circuit at Clip 0 over ANTRIEB, LAUT and SUMME by tools/uh20_onset, the table below, which the MCU
    // holds). At 10 the LEDs' knee, referred back through 1 / G, sits KAPPA times the onset, so the LEDs take the peaks that the
    // stages used to squash and the stages are driven only KAPPA past their onset; at 0 (G0) the knee is above anything the follower
    // swings but its hardest picks. The return channel's makeup is 1 where the LEDs take nothing over and a fraction of a dB where
    // they take over most. Where nothing after the node squashes (a clean setting) G stays near G0 and Clip does little, as the
    // spec says: there is little distortion to convert.
#if UH20_TUNE
    struct ClipParts { double Rs = std::getenv("CRS") ? std::atof(std::getenv("CRS")) : 4.7e3, Vsat = 13.5, VK = std::getenv("CVK") ? std::atof(std::getenv("CVK")) : 1.45, G0 = UH20_G0, Gmax = 101; } cp;
#else
    struct ClipParts { double Rs = 4.7e3, Vsat = 13.5, VK = 1.45, G0 = UH20_G0, Gmax = 101; } cp;
#endif
#if UH20_TUNE
    static constexpr double CLIP_CIN = 2.2e-6, CLIP_GMIN = 0.035;
    static inline const double CLIP_EASE = std::getenv("CEASE") ? std::atof(std::getenv("CEASE")) : 0.5;
#else
    static constexpr double CLIP_CIN = 2.2e-6, CLIP_GMIN = 0.035, CLIP_EASE = 0.5;
#endif   // (round 9) CLIP_GMIN: the PGA2311's -29 dB with the x1/4 and x4 (the return at +29 dB)
    static constexpr double ONSET_MIN = 1e-3;
#include "UH20Onset.inc"
    static double onsetAt(double drive, double volume, double master) {   // trilinear in the log of the table
        const double x[3] = {clampd(drive, 0, 10), clampd(volume, 0, 10), clampd(master, 0, 10)};
        int i[3]; double f[3];
        for (int k = 0; k < 3; ++k) { i[k] = std::min((int)x[k], 9); f[k] = x[k] - i[k]; }
        double l = 0;
        for (int c = 0; c < 8; ++c) {
            const int a = c & 1, b = (c >> 1) & 1, d = (c >> 2) & 1;
            const double w = (a ? f[0] : 1 - f[0]) * (b ? f[1] : 1 - f[1]) * (d ? f[2] : 1 - f[2]);
            if (w > 0) l += w * std::log(std::max(ONSET[i[0] + a][i[1] + b][i[2] + d], ONSET_MIN));
        }
        return std::exp(l);
    }
    // KAPPA by SUMME: where the power section after the LEDs squashes too (high SUMME) the knee sits closer to the onset, where
    // nothing after the preamp hides the LEDs' edge (low SUMME) further past it, so the amount of distortion holds at both
    double kappaAt(double master) const {
        const double m = clampd(master, 0, 10), t = clampd((m - KM_LO) / (KM_HI - KM_LO), 0, 1);
        return std::exp(std::log(KAPPA_LO) + (std::log(KAPPA_HI) - std::log(KAPPA_LO)) * t);
    }
#if UH20_TUNE
    double KAPPA_LO = std::getenv("K_LO") ? std::atof(std::getenv("K_LO")) : 3.9, KAPPA_HI = std::getenv("K_HI") ? std::atof(std::getenv("K_HI")) : 1.0;
    double KM_LO = std::getenv("KM_LO") ? std::atof(std::getenv("KM_LO")) : 3.0, KM_HI = std::getenv("KM_HI") ? std::atof(std::getenv("KM_HI")) : 9.5;
    double CPOW = std::getenv("CPOW") ? std::atof(std::getenv("CPOW")) : 0.35;
    double G0T = std::getenv("G0") ? std::atof(std::getenv("G0")) : UH20_G0;
    double ONSET_CLEAN = std::getenv("OCLEAN") ? std::atof(std::getenv("OCLEAN")) : 1.05, MKB = std::getenv("MKB") ? std::atof(std::getenv("MKB")) : 0.09;
    double ONSET_HOT = std::getenv("OHI") ? std::atof(std::getenv("OHI")) : 0.55, HOT_POW = std::getenv("OG") ? std::atof(std::getenv("OG")) : 1.0;
    double MKH = std::getenv("MKH") ? std::atof(std::getenv("MKH")) : 0.09, MK_ON = std::getenv("MKON") ? std::atof(std::getenv("MKON")) : 0.5;
#else
    static constexpr double G0T = UH20_G0, ONSET_CLEAN = 1.05, MKB = 0.09, ONSET_HOT = 0.55, HOT_POW = 1.0;   // (round 7) retuned with the new ONSET table; (v0.5 final, touch) the knee rises in proportion below an onset of 0.55 (was 0.2^0.3): at Volume 10 / Master 10, Clip 10 left soft picks 2.3 dB cleaner than hard (touch floor 3), now 5.4. Every clip_character context has an onset of 0.59 or more
    // (alias_music, 2026-11-29) MKH 0.09 -> 0: the high-gain makeup ((G / G0)^(0.09 ln(0.5 / onset)), up to +11 dB at all gain 10) drove the
    // stages after the LEDs hard enough that they aliased into the band below 200 Hz (8x against 32x: -74 dBFS on the Red Rocks riff's
    // empty low band; -97 without it, as at b7ed1cc's -96); Clip's loudness at high gain is retuned with the onset table (clip_tune)
    static constexpr double MKH = 0.0, MK_ON = 0.5;
    static constexpr double KAPPA_LO = 3.9, KAPPA_HI = 1.0, KM_LO = 3.0, KM_HI = 9.5, CPOW = 0.35;
#endif
    double clipGain(const Params& q) const {
        const double on = onsetAt(q.drive, q.volume, q.master), c = std::pow(clampd(q.clip / 10, 0, 1), CPOW);
        // (round 5) where the stages only begin to squash on the hardest picks (an onset above ONSET_CLEAN at the node), the knee moves
        // out with the onset, so a clean setting keeps its few squashed peaks as they were (Clip is subtle there, as the spec says)
        double g10 = cp.VK / (kappaAt(q.master) * std::max(1.0, on / ONSET_CLEAN) * std::pow(std::max(1.0, ONSET_HOT / on), HOT_POW) * on);
        // the PGA2311 steps its gain in 0.5 dB steps at zero crossings; the plug-in moves it continuously (the steps ticked)
        const double g = clampd(std::pow(G0T, 1 - c) * std::pow(std::max(g10, G0T), c), G0T, cp.Gmax);
        // (round 9) over the first CLIP_EASE of the knob the drive eases up from CLIP_GMIN (the LEDs' knee far past anything the follower
        // swings), so the LEDs come in gradually from the switch: at G0 a crunch's chord peaks already reached the knee, and switching
        // the stage in stepped its distortion (an HF burst 43 dB under the note)
        const double t = clampd(q.clip / CLIP_EASE, 0, 1), w = t * t * (3 - 2 * t);
        return std::exp(std::log(CLIP_GMIN) + (std::log(g) - std::log(CLIP_GMIN)) * w);
    }
    // the makeup on the return channel, (G / G0)^MKB: 1 (exactly) where the LEDs have nothing to take over, a fraction of a dB where they
    // take over most of the squashing, which holds the loudness there
    // (round 7) where the stages after the LEDs squash early (an onset under MK_ON: the high-gain settings) the LEDs take over more of
    // the squashing, so the makeup's exponent grows there: MKB + MKH ln(MK_ON / onset)
    double clipMakeup(const Params& q) const {
        const double on = onsetAt(q.drive, q.volume, q.master);
        return std::pow(std::max(clipGain(q), G0T) / G0T, MKB + MKH * std::max(0.0, std::log(MK_ON / std::max(on, ONSET_MIN))));
    }
    // (round 10) the makeup clipPostDb restores the loudness the hold takes, after every distorting stage: the Clip controller's third gang
    // is the REC and AMP jacks' dividers' lower legs (a digital pot), so it adds no distortion of its own (made up ahead of the power
    // section, each dB of it drove the pair that much harder, and the hold had to grow with it); the speaker itself plays the held level.
    // Scaled as t^POST_POW (t = Clip / 10)
    static double hld(double on, double a, double b, double c) { const double x = std::log(std::max(1e-3, on)); return a + b * x + c * x * x; }
    // (round 10, the calibrated Clip) the hold: at Clip 10 the LEDs' drive and the return are lowered together by clipTrimDb, so the mix
    // (the LEDs' knee against the stages' onset, KAPPA) stays and the whole squash is held back until Clip 10 rates as Clip 0's apparent
    // distortion on the calibrated metric (pdl(Clip 10) - pdl(Clip 0) = -0.17 dB on the puzzle phrase: Clay's Hanwell anchor). Solved per
    // clip_character context, it is a smooth law in the log of the onset and in SUMME (both the MCU has): TR_A + TR_B ln(onset) +
    // TR_M (SUMME - 7.84), never above 0 dB (where saturation flattens the metric it continues that trend), scaled along the knob as
    // TR_POW of Clip / 10
    double clipTrimDb(const Params& q) const {
        if (q.clip < 0.05) return 0.0;
        const double on = onsetAt(q.drive, q.volume, q.master), t = clampd(q.clip / 10, 0, 1);
#if UH20_TUNE
        if (std::getenv("TRFIX")) return std::atof(std::getenv("TRFIX")) * std::pow(t, TR_POW) + biasHoldDb(q);
#endif
        return baseHoldLaw(q) * std::pow(t, TR_POW) + biasHoldDb(q);
    }
    // the base hold at Clip 10 (dB). TR_H (v0.5 final): above SUMME 7.84 the power section squashes too, and the hold eases. TR_G (v0.5
    // final): where the drive G at Clip 10 is over 5 dB (the hottest settings; every clip_character context of the calibration is at
    // 3.95 dB or less) the law had run out at 0, and Clip read 0.3-0.4 LU louder and up to 1 dB more distorted there
    double hotExcessDb(const Params& q) const { Params r = q; r.clip = 10; return std::max(0.0, 20 * std::log10(clipGain(r)) - 5.0); }
    double baseHoldLaw(const Params& q) const {
        const double on = onsetAt(q.drive, q.volume, q.master); Params r = q; r.clip = 10;
        return std::min(0.0, TR_A + TR_B * std::log(std::max(on, ONSET_MIN)) + TR_M * (clampd(q.master, 3, 10) - 7.84) + TR_H * std::max(0.0, clampd(q.master, 0, 10) - 7.84) + TR_D * clampd(q.drive, 0, 10) / 10)
               + TR_G * hotExcessDb(r);
    }
    // the base hold at Clip 10 (without the bias's own): with clipGain at Clip 10, how hard the LEDs are driven there
    double baseLedDriveDb(const Params& q) const {
        Params r = q; r.clip = 10;
        return 20 * std::log10(clipGain(r)) + baseHoldLaw(q);
    }
    // the bias's own hold (dB), in step with the bias's share squared: the lopsided LEDs clip more at the same drive
    double biasHoldDb(const Params& q) const {
        if (q.clip < 0.05 || CBIAS == 0) return 0.0;   // (CBIAS: the bias at SUMME 7.84; biasVolts scales it with SUMME)
        const double on = onsetAt(q.drive, q.volume, q.master);
        double xb = std::min(0.0, XB_A + XB_B * std::log(std::max(on, ONSET_MIN)) + XB_M * (clampd(q.master, 3, 9.5) - 7.84) + XB_D * clampd(q.drive, 0, 10) / 10);   // SUMME held to the calibrated 3..9.5
#if UH20_TUNE
        if (std::getenv("XBF")) xb = std::atof(std::getenv("XBF"));
#endif
        return xb * biasFade(q) * std::pow(biasFrac(q), XB_P);   // the hold fades with the bias
    }
    // below every knee Clip is a pure gain: the held drive times the return (the makeup at the held drive) and the jacks' makeup
    double clipSmallSignalGain(const Params& q) const {
        if (q.clip < 0.05) return 1.0;
        const double G = clipGain(q), tr = std::pow(10.0, clipTrimDb(q) / 20), on = onsetAt(q.drive, q.volume, q.master);
        const double mk = std::pow(std::max(G * std::pow(tr, TR_LED), G0T) / G0T, MKB + MKH * std::max(0.0, std::log(MK_ON / std::max(on, ONSET_MIN))));
        return tr * mk * std::pow(10.0, clipPostDb(q) / 20);
    }
    double clipPostDb(const Params& q) const {
        if (q.clip < 0.05) return 0.0;
        const double on = onsetAt(q.drive, q.volume, q.master), t = clampd(q.clip / 10, 0, 1);
#if UH20_TUNE
        if (std::getenv("PXFIX")) return std::atof(std::getenv("PXFIX")) * std::pow(t, POST_POW);
#endif
        const double lo = std::log(std::max(on, ONSET_MIN)), qp = clampd(POST_POW + PX_Q1 * lo, 0.3, 4.0);
        return std::max(0.0, hld(on, PX_A, PX_B, PX_C) + PX_M * (clampd(q.master, 3, 10) - 7.84) + PX_H * std::max(0.0, clampd(q.master, 0, 10) - 7.84) + PX_D * clampd(q.drive, 0, 10) / 10) * std::pow(t, qp)
               - PB_K * biasHoldDb(q) + (CBIAS == 0 ? 0.0 : (PB_0 + PB_B * lo + PB_M * (clampd(q.master, 3, 9.5) - 7.84) + PB_D * clampd(q.drive, 0, 10) / 10) * biasFade(q) * std::pow(biasFrac(q), XB_P))   // the bias's makeup: its hold given back after the power section, and a small law for the loudness the lopsided edge itself moves
               + PX_G * hotExcessDb(q) * std::pow(t, CPOW);   // (v0.5 final) where G at Clip 10 is over 5 dB, the LEDs clip ahead of the downstream squash from Clip 2.5 on and the playing read 0.3-0.4 LU louder: given back in step with the drive law
    }
#if UH20_TUNE
    static inline double TR_A = std::getenv("TRA") ? std::atof(std::getenv("TRA")) : -5.23, TR_B = std::getenv("TRB") ? std::atof(std::getenv("TRB")) : -5.04, TR_M = std::getenv("TRM") ? std::atof(std::getenv("TRM")) : 0.393, TR_D = std::getenv("TRD") ? std::atof(std::getenv("TRD")) : 0.0, TR_H = std::getenv("TRH") ? std::atof(std::getenv("TRH")) : 0.452, TR_G = std::getenv("TRG") ? std::atof(std::getenv("TRG")) : -0.15, TR_LED = std::getenv("TRL") ? std::atof(std::getenv("TRL")) : 1.0, TR_POW = std::getenv("TRP") ? std::atof(std::getenv("TRP")) : 1.0;
    static inline double PX_A = std::getenv("PXA") ? std::atof(std::getenv("PXA")) : 4.057, PX_B = std::getenv("PXB") ? std::atof(std::getenv("PXB")) : 6.712, PX_C = std::getenv("PXC") ? std::atof(std::getenv("PXC")) : 0.0, PX_M = std::getenv("PXM") ? std::atof(std::getenv("PXM")) : -0.687, PX_D = std::getenv("PXD") ? std::atof(std::getenv("PXD")) : -0.752, POST_POW = std::getenv("PXP") ? std::atof(std::getenv("PXP")) : 1.312, PX_Q1 = std::getenv("PXQ1") ? std::atof(std::getenv("PXQ1")) : -0.323, PX_H = std::getenv("PXH") ? std::atof(std::getenv("PXH")) : -0.625, PX_G = std::getenv("PXG") ? std::atof(std::getenv("PXG")) : -0.11;
#else
    static constexpr double TR_A = -5.23, TR_B = -5.04, TR_M = 0.393, TR_D = 0.0, TR_H = 0.452, TR_G = -0.15, TR_LED = 1.0, TR_POW = 1.0;
    static constexpr double PX_A = 4.057, PX_B = 6.712, PX_C = 0.0, PX_M = -0.687, PX_D = -0.752, POST_POW = 1.312, PX_Q1 = -0.323, PX_H = -0.625, PX_G = -0.11;
#endif
    double postG = 1, postGT = 1, gDrv = 1, gDrvT = 1, gMk = 1, gMkT = 1, gProd = 1;   // the Clip controller's three gangs, gliding to their settings (gDrvT ...)
#if UH20_PROBE
    double pr[10] = {};   // probe: Q2 drain, G3, Q3 gate in, Q3 drain, pair gate, pair out, speaker, first-stage out, Drive stage out, limiter out
#endif
    double ledV = 0;   // the drive stage's output, the LEDs' open-circuit drive (tests read its peaks)
    Biquad cdrv, cmk, ccin, cref, psh, rsh, bsh; bool pshelf = false;   // cref: (round 9) the return's reference, complementary to ccin
    // LEDs: a red LED one way, two in series the other (1.8 V at 10 mA each)
    static constexpr double NVT2 = 4.0 * jk::VT;
#if UH20_TUNE
    static inline const double DN_V = std::getenv("DNV") ? std::atof(std::getenv("DNV")) : 1.8, DN_N = std::getenv("DNN") ? std::atof(std::getenv("DNN")) : 2.0;
    static inline const double NVT1 = DN_N * jk::VT;
#else
    static constexpr double DN_V = 1.8, NVT1 = 2.0 * jk::VT;
#endif
    const double ISLED = 0.01 / std::exp(DN_V / NVT1), ISLED2 = 0.01 / std::exp(3.6 / NVT2);
    // supply: 22 V AC secondary (31 V peak), bridge, 4700 uF per rail, LM3886 quiescent 50 mA
    static constexpr double VPK = 31.1 - 0.9, IQ = 0.05, DROP = 3.0;
    double CRES = 4700e-6;
    double railRest() const { return VPK - IQ * rsup * 3; }
    // SAG (v0.5): the power section's supply given a source impedance. The speaker current (0.1 ohm in the speaker's return, precision
    // full-wave rectifier, 1 V/A, 2k / 1u: 2 ms) times the Sag pot's R_eff (0 to Reff ohms) is the droop that much source resistance
    // would put on the supply, limited at Dmax by the servo's range; a reservoir model follows it: an ideal diode (op-amp) charges C through Ra when the droop must grow (the
    // reservoir giving way under the load, a few ms) and Rr brings it back (the recharge, tens of ms). The pair's +/-15 V regulators
    // take kL of that droop off their reference: the pair's rails, and with them its tail current and swing (the power section's
    // ceiling), come down while the playing loads the amp and come back as it eases. Sag 0: the pot's switch grounds the droop.
    static constexpr double SAG_TS = 2e-3, LTP_V = 15.0;
    struct SagParts { double law = 0.75, Reff = 50.0, Ra = 33e3, Rr = 100e3, C = 1e-6, kL = 0.5, kP = 22e3 / (2 * 30e3), Dmax = 17.0;
#if UH20_TUNE
        SagParts() { if (auto e = std::getenv("SAG_LAW")) law = std::atof(e); if (auto e = std::getenv("SAG_REFF")) Reff = std::atof(e); if (auto e = std::getenv("SAG_DMAX")) Dmax = std::atof(e);
                     if (auto e = std::getenv("SAG_RA")) Ra = std::atof(e); if (auto e = std::getenv("SAG_RR")) Rr = std::atof(e); }
#endif
    } sp;
    double ksag = 0, xsag = 0, isense = 0, dsag = 0; bool son = false;
    double psin = 0, pcos = 1, rsin = 0, rcos = 1, grsup = 1, kres = 0, ksense = 0, kat = 0, krt = 0;   // the default build's phasor and reciprocals

    // PRESENCE (v0.5): one knob, two gangs, flat at 5 (where v0.4.1's Presence 6 was: the same circuit there, to rounding).
    //   gang A, the feedback presence: 0.1 uF + the gang + 47 ohm across the global feedback's 4.7k leg (less feedback for the
    //     highs, brighter): 2.0k at 5 (v0.4.1's Presence 6), 47 ohm at 10, 10k at 0. It works as far as the power section's loop
    //     gain reaches, so it fades once the stages clip;
    //   gang B, an active treble shelf (OPA2134 on the +/-15 V rails) between Q3's follower and the Master network, around
    //     PRES_FC: flat at 5, a shelf of up to +/- PRES_DB above and below it (a boost stage above 5, the same network upside
    //     down below, as Mesa's no-feedback presence cuts ahead of the power section). Ahead of the power section, it shapes the
    //     tone at every gain, and its corner sits below the cab simulator's low-pass, where it is heard.
    static double presenceR(double presence) {
        const double q = clampd(presence, 0, 10);
        return q >= 5 ? 47 + 2000 * std::pow((10 - q) / 5, 0.6) : 2047 + 8000 * (5 - q) / 5;
    }
    //   gang C, the same shelf (PRES_REC_DB, around PRES_REC_FC) in the REC jack's active cab simulator, after the power section:
    //     the line out follows Presence even where the power section clips everything ahead of it flat.
    static constexpr double PRES_FC = 2000, PRES_DB = 6, PRES_REC_FC = 2500, PRES_REC_DB = 5;
    // rail-to-rail op-amp follower on the 18 V preamp supply (e.g. OPA2197): unity gain, limited at its rails
    // its output saturates smoothly within RAILK of its rails (exactly v below that), as an op-amp's output stage does: a hard
    // clamp at the internal rate aliased (v0.4.1: -39 dB at Volume 10 / Master 10, 1318 Hz at hard picking)
#if UH20_TUNE
    static inline double RAILK = std::getenv("RAILK") ? std::atof(std::getenv("RAILK")) : 0.25, LMK = std::getenv("LMK") ? std::atof(std::getenv("LMK")) : 1.0;
#else
    static constexpr double RAILK = 0.25, LMK = 1.0;
#endif
    // the Clip stage's memoryless part, h(u) = the voltage after Rs for the drive u (the op-amp's rails, then the LED string through Rs),
    // tabulated with its antiderivative on a 1 mV grid over the rails' span (+/-15 V; outside it h is constant), for ledAdaa
    struct LedTable {
        static constexpr double U0 = 15.0, D = 1e-3; static constexpr int N = 30001;
        std::vector<double> h, H;
        LedTable(double Rs, double Vsat, double isUp, double nvtUp, double isDn, double nvtDn) : h(N), H(N) {
            for (int i = 0; i < N; ++i) { const double u = -U0 + i * D, v = softRail(u, -Vsat, Vsat, 0.5); h[i] = v - jk::diodeString(v, Rs, isUp, nvtUp, isDn, nvtDn) * Rs; }
            H[0] = 0; for (int i = 1; i < N; ++i) H[i] = H[i - 1] + 0.5 * D * (h[i - 1] + h[i]);   // exact for the piecewise-linear h
        }
        double hv(double u) const { const double x = (std::min(std::max(u, -U0), U0) + U0) / D; const int i = std::min((int)x, N - 2); const double t = x - i; return h[i] + (h[i + 1] - h[i]) * t; }
        double Hv(double u) const {
            if (u <= -U0) return H[0] + h[0] * (u + U0);
            if (u >= U0) return H[N - 1] + h[N - 1] * (u - U0);
            const double x = (u + U0) / D; const int i = std::min((int)x, N - 2); const double t = (x - i) * D;
            return H[i] + h[i] * t + (h[i + 1] - h[i]) * t * t / (2 * D);
        }
    };
    const LedTable& ledTable() const { static const LedTable T(cp.Rs, cp.Vsat, ISLED2, NVT2, ISLED, NVT1); return T; }
    double ledU1 = 0, ledH1 = 0; bool ledFresh = true;
    double cbias = 0, cbiasH = 0, cbiasT = 0, kbias = 1, kclip = 1; bool biasFresh = true, clipSnap = true, biasSnapPost = true;   // cbiasT: the DAC's setting; cbias: the reference after its 10k / 1u RC
    static double biasFracOf(double clip, double lo, double pw) { return std::pow(clampd((clip - lo) / (10 - lo), 0, 1), pw); }   // the LEDs' bias (tune prototype): the drive's reference offset and the string's output there
#if UH20_TUNE
#define UH20_ENVD(n, d) (std::getenv(n) ? std::atof(std::getenv(n)) : (d))
    static inline const double CBIAS = UH20_ENVD("CBIAS", -0.8), CB_LO = UH20_ENVD("CBLO", 2.5), CB_P = UH20_ENVD("CBP", 1.0), CB_M = UH20_ENVD("CBM", -0.08), CB_ON0 = UH20_ENVD("CBON0", 0.95), CB_ON1 = UH20_ENVD("CBON1", 1.1), CB_LD0 = UH20_ENVD("CBLD0", 2.0), CB_LD1 = UH20_ENVD("CBLD1", 7.0);
    static inline const double XB_A = UH20_ENVD("XBA", -5.64), XB_B = UH20_ENVD("XBB", -4.614), XB_M = UH20_ENVD("XBM", 1.116), XB_D = UH20_ENVD("XBD", 4.552), XB_P = UH20_ENVD("XBP", 2.0);
    static inline const double PB_K = UH20_ENVD("PBK", 1.0), PB_0 = UH20_ENVD("PB0", 0.1224), PB_B = UH20_ENVD("PBB", 0.0926), PB_M = UH20_ENVD("PBM", -0.1217), PB_D = UH20_ENVD("PBD", 1.0309);
#undef UH20_ENVD
#else
    // (v0.5 final) the LEDs' bias, set by the Clip controller (a DAC on the drive op-amp's and the return buffer's reference): -0.8 V at
    // Clip 10 and SUMME 7.84, shared in from Clip 2.5, scaled 1 - 0.08 (SUMME - 7.84); its hold XB x share^2 and makeup (DESIGN: v0.5 final)
    static constexpr double CBIAS = -0.8, CB_LO = 2.5, CB_P = 1.0, CB_M = -0.08, CB_ON0 = 0.95, CB_ON1 = 1.1, CB_LD0 = 2.0, CB_LD1 = 7.0;
    static constexpr double XB_A = -5.64, XB_B = -4.614, XB_M = 1.116, XB_D = 4.552, XB_P = 2.0;
    static constexpr double PB_K = 1.0, PB_0 = 0.1224, PB_B = 0.0926, PB_M = -0.1217, PB_D = 1.0309;
#endif
    static double biasFrac(const Params& q) { return biasFracOf(q.clip, CB_LO, CB_P); }
    // the bias at Clip 10, set by the controller from SUMME: more where the power section is clean (low SUMME: the LEDs alone make the
    // texture), less where it squashes too (high SUMME: the lopsided edge there changed loudness differently from one DI to another)
    // and faded out where the stages after the LEDs barely squash (an onset over CB_ON0 at the node: clean settings, where the bias
    // only clipped the hardest picks lopsidedly and the playing lost 0.5 LU that a makeup could only give back to the soft notes too)
    double biasFade(const Params& q) const {
        const double on = onsetAt(q.drive, q.volume, q.master);
        const double x = clampd((on - CB_ON0) / (CB_ON1 - CB_ON0), 0, 1);
        // (touch, 2026-11-30) and where the LEDs are driven hard (the hottest settings, where the holds have run out): there the lopsided
        // edge reached soft picks, and Clip 10 made them as dirty as hard ones (Drive 10 / Master 9.5 -0.6 dB of clean-up, Volume 10 /
        // Master 10 -3.5). The calibrated contexts drive the LEDs at +0.3 dB or less; the fade runs over CB_LD0..CB_LD1 dB
        const double y = clampd((baseLedDriveDb(q) - CB_LD0) / (CB_LD1 - CB_LD0), 0, 1);
        return (1 - x * x * (3 - 2 * x)) * (1 - y * y * (3 - 2 * y));
    }
    double biasVolts(const Params& q) { return CBIAS * clampd(1 + CB_M * (clampd(q.master, 3, 9.5) - 7.84), 0.5, 1.5) * biasFade(q); }
    // (v0.5 final) only the nonlinear part is anti-aliased: the string's output is u + r(u), and the ADAA of h = u + r averages the linear
    // part u over two samples too, (1 + z^-1) / 2: -0.14 dB at 20 kHz at 44.1 kHz against the exact 32x, and a half-sample step whenever
    // the stage switched in or out (a click 4x its neighbours' at 192 kHz in the knob walks). ADAA(h) + (u - u1) / 2 = u + ADAA(r) exactly
    double ledAdaa(double u) {
        const LedTable& T = ledTable(); const double Hu = T.Hv(u), du = u - ledU1;
        const double y = (std::abs(du) > 1e-6 ? (Hu - ledH1) / du : T.hv(0.5 * (u + ledU1))) + 0.5 * du;
        ledU1 = u; ledH1 = Hu; return y;
    }
    static double softRail(double v, double lo, double hi, double k) {
        if (v > hi - k) return hi - k * std::exp(-(v - (hi - k)) / k);
        if (v < lo + k) return lo + k * std::exp((v - (lo + k)) / k);
        return v;
    }
    static double buf(double v) {
        constexpr double lo = 0.02, hi = VPRE - 0.02;
        if (v > hi - RAILK) return hi - RAILK * std::exp(-(v - (hi - RAILK)) / RAILK);
        if (v < lo + RAILK) return lo + RAILK * std::exp((v - (lo + RAILK)) / RAILK);
        return v;
    }

    // the power section for one of its own samples: the pair and its loop (delay-free), the LM3886, the supply and Sag
    inline double power(double g1raw, double g1rout) {
        UH20_LAP(8);
        // power section: long-tailed pair (gate 2 = the feedback network's output, from last sample's speaker voltage)
        // (round 5) delay-free: the pair, the coupling into the LM3886, the LM3886 (smooth at its rails) and the feedback network are
        // solved together for this sample (LongTailPair::tickZdf); gate 1's clamp is evaluated at the tail voltage being solved for
        const double fbS = fb.outV(0), fbD = fb.outV(1) - fbS, cS = cpl.outV(0), cD = cpl.outV(1) - cS;
        double vnew = 0;
        // (round 7) with the pair's four junction capacitances: gate 1's current (junction and capacitances) goes back into its network,
        // gate 2's into the feedback network
#if UH20_DIFF
        (void)cS; (void)cD;   // (round 7b) the LM3886 as a difference amplifier between drain 2 and drain 1's reference (DC-coupled)
        const double rS = dref.outV(0), rD = dref.outV(1) - rS, k2 = DIFF_R2 / (DIFF_R1 + DIFF_R2);
        const double dp = ltp.tickZdfCap(g1raw, g1rout, gcL, cpl.portG(), cpl.portJ(), fbD, fbS, fb.Zi, dref.portG(), dref.portJ(), k2, -k2 * rD, -k2 * rS,
                                         DIFF_R1 / (DIFF_R1 + DIFF_R2), -(vnegR - DROP), vposR - DROP, LMK, vnew);
        dref.process(ltp.d1);
#else
        const double dp = ltp.tickZdfCap(g1raw, g1rout, gcL, cpl.portG(), cpl.portJ(), fbD, fbS, fb.Zi, 0.0, 0.0, cD, 0.0, cS, 1 / GLM, -(vnegR - DROP), vposR - DROP, LMK, vnew);
#endif
        igL += ltp.igate1;
#if UH20_PROBE
        pr[4] = ltp.vt;
#endif
        UH20_LAP(9);
        const double vp = cpl.process(dp);
        // LM3886 into the speaker, limited by its rails (a few volts of dropout)
        // (v0.5) its output saturates smoothly within LMK of the limit, as a power amp's output stage does (a hard clamp aliased)
        vout = vnew; (void)vp;   // the solve's speaker voltage (ideal: softRail(GLM vp); UH20_LM_MACRO: the LM3886 macro's output)
        fb.process(vout, -ltp.igate2);
#if UH20_PROBE
        pr[5] = vp; pr[6] = vout;
#endif
        // rails: full-wave rectified 60 Hz secondary through the supply resistance (winding + Sag) into the reservoirs
        double vsec;
        if constexpr (kRef) {
            ph += 60.0 / (FSI * PR); if (ph >= 1) ph -= 1;
            vsec = VPK * std::abs(std::sin(2 * kPi * ph)) + 0.9 - 0.9;
        } else {   // the same sine from a rotating phasor, re-anchored to the exact phase every cycle
            ph += 60.0 / (FSI * PR);
            if (ph >= 1) { ph -= 1; psin = std::sin(2 * kPi * ph); pcos = std::cos(2 * kPi * ph); }
            else { const double sn = psin * rcos + pcos * rsin; pcos = pcos * rcos - psin * rsin; psin = sn; }
            vsec = VPK * std::abs(psin);
        }
        if constexpr (kRef) {
            const double il = spkI(vout), ip = (il > 0 ? il : 0) + IQ, in = (il < 0 ? -il : 0) + IQ;
            vposR += ((vsec > vposR ? (vsec - vposR) / rsup : 0) - ip) / (CRES * FSI * PR);
            vnegR += ((vsec > vnegR ? (vsec - vnegR) / rsup : 0) - in) / (CRES * FSI * PR);
            // Sag: the speaker current, full-wave rectified and smoothed, sets the current the transconductor pulls from the regulator's
            // adjust node (limited); the rail falls by that current times R2, through R2 || Cadj
            if (son) {
                isense += (std::abs(il) - isense) / (SAG_TS * FSI * PR);
                const double tg = xsag * sp.Dmax * std::tanh(sp.Reff * isense / sp.Dmax);
                dsag += (tg - dsag) * (1 / (sp.Rr * sp.C) + (tg > dsag ? 1 / (sp.Ra * sp.C) : 0)) / (FSI * PR);
                ltp.Vn = -LTP_V + sp.kL * dsag; ltp.Vp = LTP_V - sp.kP * sp.kL * dsag;
            }
        } else {   // the same with the divisions as precomputed reciprocals
            const double il = spkI(vout), ip = (il > 0 ? il : 0) + IQ, in = (il < 0 ? -il : 0) + IQ;
            vposR += ((vsec > vposR ? (vsec - vposR) * grsup : 0) - ip) * kres;
            vnegR += ((vsec > vnegR ? (vsec - vnegR) * grsup : 0) - in) * kres;
            if (son) {
                isense += (std::abs(il) - isense) * ksense;
                const double tg = xsag * sp.Dmax * std::tanh(sp.Reff * isense / sp.Dmax);
                dsag += (tg - dsag) * (tg > dsag ? kat : krt);
                ltp.Vn = -LTP_V + sp.kL * dsag; ltp.Vp = LTP_V - sp.kP * sp.kL * dsag;
            }
        }
        UH20_LAP(10);
        return vout;
    }

    inline double amp(double vin) {
        // Q1: while its gate conducts, the clamp and the stage are solved together for this sample's source voltage (round 5)
        // (round 7) every J201 with its junction capacitances (JStage::tickCap), its gate's network and its gate's conduction solved together
        const double d1 = q1.tickCap(vin * KQ1, RQ1, 0, 0, gc1);   // drain drives an op-amp follower only
        double b1 = buf(d1);
#if UH20_PROBE
        pr[7] = b1;
#endif
        // (round 9) the Clip stage's 2.2 uF input coupling charges whether or not Clip is on (its op-amp's input is always connected), so
        // switching Clip in starts from a settled state (a stale state stepped at the switch: an HF burst 40-44 dB under the note)
        const double cinOut = ccin.process(b1 - q1.vd0), refOut = cref.process(b1 - q1.vd0);
        if (con) {   // CLIP: Q1's follower -> 2.2 uF -> drive stage (G) -> Rs -> the LEDs -> buffer -> 1 / G -> buffer, back at the follower's level
            // (the op-amp's output saturates smoothly within 0.5 V of its swing, as an output stage does: a hard clamp aliased)
            // the drive and the product drive x return glide; the return is their ratio, so the small-signal gain never leaves its setting mid-glide
            cbias += (cbiasT - cbias) * kbias; cbiasH = cbias; gDrv += (gDrvT - gDrv) * kclip; gProd += (gDrvT * gMkT - gProd) * kclip; gMk = gProd / gDrv;
            const double u = gDrv * cinOut + cbias, v = softRail(u, -cp.Vsat, cp.Vsat, 0.5); ledV = v;   // cbias: the drive op-amp's reference (0 unless CBIAS)
            if (ledFresh) { ledFresh = false; ledU1 = u; ledH1 = ledTable().Hv(u); }   // (the gangs are snapped at the switch-in: see update())   // switched in: the antiderivative starts at this sample
            // the LEDs: two in series conduct on the positive swing, one on the negative
            // (alias_music, 2026-11-29) the op-amp's rails and the LEDs are memoryless together (the voltage after Rs as a function
            // of the drive u), so they run with first-order antiderivative anti-aliasing over an exact table of that function and its
            // integral (ledTable: the diode string solved exactly): at Clip 10 and high gain the drive G is large and the LEDs' knee,
            // sampled at the inner rate, aliased into the band below 200 Hz (8x against 32x: -72 dBFS where the riff leaves it empty)
            // (v0.5 final: superseded. On today's engine the exact solve is the better of the two on real playing: alias_music passes at
            // every hot corner, worst -21.7 dB, and the music NMR at Volume 10 / Master 10 / Clip 10 is -38.2 dB against ADAA's -11.8)
            // (v0.5, CI 46393772771) the 8x reference build (UH20_REFERENCE: the general solvers, test-only) runs the same LED solve as the
            // engine, so it renders the goldens exactly. (v0.5 final) every build now solves the string exactly (see UH20_LED_EXACT)
            if constexpr (kLedExact) {
                const double il = jk::diodeString(v, cp.Rs, ISLED2, NVT2, ISLED, NVT1);
                b1 = q1.vd0 + refOut + gMk * (v - il * cp.Rs - cbiasH);
            } else {
                b1 = q1.vd0 + refOut + gMk * (ledAdaa(u) - cbiasH);
            }
        }
        UH20_LAP(2);
        if (don || xf > 0) {   // DRIVE: Q1's follower -> Drive pot -> the cascaded J201 -> its own follower, in place of Q1's
            // the gate conducts when driven hard: solve it against the network's Thevenin at the gate and put that current back
            // into the network, so the coupling capacitor charges (bias shift) as in the circuit
            // (v0.5 round 4) a unity inverting buffer about the follower's rest feeds the Drive pot, so the Drive stage's output has the
            // clean path's polarity (for the blend below) while every harmonic keeps its sign against the stages after it
#if UH20_INV_AFTER
            const double bi = LREF + limiter(b1);   // (round 9) the limiter's makeup feeds the Drive pot directly; the inverter follows the Drive stage
            const double bcl = LIM_SHARED ? lClean : b1 - q1.vd0;   // (round 9) the blend's clean branch: Q1's follower, or (shared) the limiter's node at unity
#else
            const double bi = buf(LREF - limiter(b1));   // (round 9) the limiter, then the unity inverting buffer, about the mid-rail reference
#endif
            const double bs = buf(qd.tickCap(dN.injV(bi) + dp.Vb, dN.Zi, dL.portG(), dL.portJ(), gcD));
#if UH20_PROBE
            pr[8] = bs; pr[9] = bi;
#endif
            dN.process(bi, -qd.igate);
            dL.process(qd.vd);
            // (v0.5 round 4) a digital pot the MCU sets from the Drive pot blends: over the first DBLEND of its travel it pans from Q1's follower to the
            // Drive stage (fed through the inverting buffer above, so it is at the clean path's polarity), so just past the switch the amp
            // is the clean amp and the Drive stage's gain and voicing come in gradually (switched in at once, its own voicing moved
            // the spectrum 4-6 dB in the first unit of the knob)
#if UH20_INV_AFTER
            double ac = (1 - dw) * bcl - dw * dop * (bs - qd.vd0);
#else
            double ac = (1 - dw) * (b1 - q1.vd0) + dw * (bs - qd.vd0);
#endif
            if (xf > 0) {   // the switch moving while playing: a short crossfade, so it neither clicks nor thumps
                const double t = 1.0 - (double)--xf / XF, wa = xfShape(XF_SPEED * t), on = don ? wa : 1 - wa;
                ac = (1 - on) * (b1 - q1.vd0) + on * ac;
            }
            b1 = q1.vd0 + ac;
        }
        UH20_LAP(3);
        // (v0.5 round 6) every gate's conduction current goes back into its network, as at the Drive stage since v0.3.1: a gate driven
        // past its source charges its coupling capacitor and the stage's bias shifts, as in the circuit (ngspice: the pair's first gate
        // sits about 1 V low at Volume 10 / Master 10). Before, Q2's, Q3's and the pair's clamps held the gate without the current
        // reaching the capacitors. Q2's drain load sees Q3's gate current from the sample before (it reaches Q2's drain only through 22 nF)
        // (v0.5 final) the Volume wiper's follower isolates the stack: Q2's gate current goes back into the scaled trim only
        double v7 = rN1.process(b1); if (BS_POS == 1) v7 = bassShelf(v7);
        const double w = rN1b.injV(v7), r2 = rN1b.Zi;
        UH20_LAP(5);
        const double d2 = q2.tickCap(w, r2, rN2.portG(), rN2.portJi(-ig3), gc2);
        rN1b.process(v7, -q2.igate);
        UH20_LAP(6);
        double g3 = rN2.injV(d2), r3 = rN2.Zi;
#if UH20_PROBE
        pr[0] = d2; pr[1] = g3;
#endif
        UH20_LAP(4);
        // (round 7) Q3 and its follower: the stage solved with its junction capacitances (v0.5 round 5's memoryless table of the stage, run
        // through ADAA, cannot carry their charge); its drain drives the op-amp follower only
        double b3 = buf(q3.tickCap(g3, r3, 0, 0, gc3)); ig3 = q3.igate;
        rN2.process(d2, -ig3);
#if UH20_PROBE
        pr[2] = g3; pr[3] = q3.vd;
#endif
        UH20_LAP(7);
        if (BS_POS == 2) b3 = q3.vd0 + bassShelf(b3 - q3.vd0);
        if (pshelf) b3 = q3.vd0 + softRail(psh.process(b3 - q3.vd0), -13.5, 13.5, 0.5);   // Presence gang B (flat at 5: bypassed), within its rails (saturating smoothly)
        const double g1raw = rN3.injV(b3), g1rout = rN3.Zi;
        igL = 0;
        // the power section, at PR times the inner rate (POWER_OS: 1, 2 or 4; above 1, through Rootstock's half-band resamplers)
        double vo;
        if constexpr (PR == 1) vo = power(g1raw, g1rout);
        else {
#if UH20_POWER_OS > 1
            double gu[4], vv[4]; prUp.process(g1raw, gu);
            for (int r = 0; r < PR; ++r) vv[r] = power(gu[r], g1rout);
            vo = prDn.process(vv);
#endif
        }
        rN3.process(b3, -igL / PR);   // the pair's first gate current (its mean over the power section's samples) charges the coupling network
        // outputs: REC = the speaker voltage through the 1/20 divider into the cab simulator; AMP = the same, uncabbed
        postG += (postGT - postG) * kbias;
        const double y = vo * KREC * postG;   // (round 10) Clip's makeup in the jacks' dividers (unity at Clip 0): after every distorting stage, the power section included
        // the cab simulator runs whichever jack is read, so switching to REC starts it settled, not from stale states
        double c = chp.process(y * csc);
        c = c + a1 * cp1.process(c) + a2 * cp2.process(c);
        c = clp2.process(clp1.process(c));
        if (pshelf) c = rsh.process(c);   // Presence gang C: the same shelf in the line out's cab simulator (flat at 5: bypassed)
        UH20_LAP(11);
        if (ofade > 0) {   // the REC / AMP switch moving while playing: a 10 ms crossfade (a plug-in need not click where a jack would)
            const double w = (double)--ofade / OFADE, rec = p.output == 1 ? w : 1 - w;
            return rec * c + (1 - rec) * y;
        }
        return p.output == 1 ? y : c;
    }

    // the Master pot's network (Q3's follower -> 4.7k -> 1u -> 4.7k -> Master -> 1u -> the pair's gate), rebuilt alone while SUMME glides
    // near 0 (see tick)
    void masterNet(double master, double fs) {
        const double ma = clampd(masterLaw(master / 10), 0.0005, 0.9995);
        { auto& n = rN3; n.clear(); n.rs = 4700; n.inj = 4; n.C(0, 1, 1e-6); n.R(1, 2, 4700); n.R(2, -1, 1e9);   // Q3 follower, 47k / 10
          n.R(2, 3, 100e3 * (1 - ma)); n.R(3, -1, 100e3 * ma); n.C(3, 4, 1e-6); n.R(4, -1, 100e3); if (PW_STOP > 0) { n.R(4, 5, PW_STOP); n.out = 5; n.inj = 5; } else n.out = 4; n.build(fs); }
    }
    void update(const Params& np, bool force) {
        const bool first = !built;
        if (!first && np.output != p.output) { OFADE = std::max(1, (int)(0.010 * FSI)); ofade = OFADE - ofade; }
        p = np; built = true;
        const double fs = FSI;
        // ---- rhythm Q1: J201, Rd 68k; source 3.3k then 1.5k || 0.68u (Shift: + 22u)
        q1.Vdd = VPRE; q1.Rd = 68e3; q1.src.clear();
        q1.src.R(0, 1, 3300); q1.src.R(0, 2, 1e9);
        q1.src.R(1, -1, 1500); q1.src.C(1, -1, 0.68e-6 + (p.shift ? 22e-6 : 0)); q1.build(fs);
        // Q1 drain -> 4.7k -> A; Mark III stack from A (250p, 250k treble, 100k slope, 0.1u, 0.047u, 250k bass, 25k mid); w -> Volume
        {
            const double t = clampd(trebleLaw(p.treble / 10), 0.0004, 0.9996), b = std::max(bassLaw(p.bass / 10), 0.0004), m = std::max(middleLaw(p.middle / 10), 0.004);
            const double vv = clampd(masterLaw(p.volume / 10), 0.0005, 0.9995);   // (round 9c) LAUT on the same gentler top as SUMME
            // every pot <= 100k: the network is the original scaled by 1/10 (R) and 10 (C), driven by the drain's follower through
            // 6.8k (Q1's 68k drain resistance / 10), so its transfer is unchanged
            auto& n = rN1; n.clear(); n.rs = 6800;   // out: the Volume wiper (7), into the trim's follower
            n.R(0, 1, 470);                           // 1 = A (stack input)
            n.C(1, 2, 2.5e-9);                        // 2 = treble top
            n.R(2, 3, 25e3 * (1 - t)); n.R(3, 4, 25e3 * t);     // 3 = treble wiper (w), 4 = treble bottom
            n.R(1, 5, 10e3);                          // 5 = x (slope)
            n.C(5, 4, 1e-6); n.R(4, 6, 25e3 * b); n.C(5, 6, 0.47e-6); n.R(6, -1, 2.5e3 * m);   // 6 = mid
            n.R(3, 7, 100e3 * (1 - vv)); n.R(7, -1, 100e3 * vv); {   // HELL (bright): BRIGHT_C in series with BRIGHT_R from the Volume pot's top (3) to its wiper (7), via node 9; the switch's
                    // contact is a resistance the plug-in glides from open to closed over the glide time, so it neither clicks nor pops
                    const double rc = std::exp(std::log(1e9) * (1 - brightPos) + std::log(1.0) * brightPos);
                    n.C(3, 9, BRIGHT_C); n.R(9, 7, BRIGHT_R + rc);
                }    // 7 = volume wiper
            // (round 9) the crunch's bass trim, ahead of Q2 and Q3 (where the crunch's low E broke up as early as the high one: P3): Q2's
            // coupling is 15n alone in parallel with 205n through a resistance r the MCU sets from LAUT's gang (BT_RMIN at Volume <= 5, so the
            // clean keeps its 220n; rising smoothly to BT_RMAX by Volume 8): a shelf that takes about 4 dB off the low E against the high E.
            // (v0.5 final, every pot <= 100k: r reaches 1M) an OPA2134 follower at the Volume wiper drives the trim scaled 1/10 (rN1b:
            // 150n || (2.05u + r/10, a 100k digital pot) into 10k), whose transfer is the original's. The wiper keeps the original's load
            // with a replica: 100k, then 15n || (205n + r), with r grounded there, so it is a second 100k digital pot on the same code
            // times 10: a resistance multiplier (the other OPA2134 half follows the node into a 100 / 900 ohm divider, 0.1%, and the pot
            // runs from the divider's 0.9 tap back to the node; the tap's 90 ohms make the replica's r 900 ohms more than the trim's,
            // which moves the wiper's load by under 0.01 dB)
            n.R(7, 8, 100e3); n.C(8, -1, BT_CA); n.C(8, 10, BT_CB); n.R(10, -1, bassTrimR(p.volume, p.drive) + 900);     // 8, 10: the replica
            n.out = 7; n.build(fs);
        }
        {   auto& n = rN1b; n.clear(); n.rs = 1; n.inj = 1;   // 0 = the follower's output, 1 = Q2's gate (its current goes back into this network)
            n.C(0, 1, 10 * BT_CA); n.C(0, 2, 10 * BT_CB); n.R(2, 1, 0.1 * bassTrimR(p.volume, p.drive)); n.R(1, -1, 10e3);
            n.out = 1; n.build(fs);
        }
        q2.Vdd = VPRE; q2.Rd = 47e3; q2.src.clear(); q2.src.R(0, -1, 2200); q2.src.C(0, -1, 22e-6); q2.build(fs);
        { auto& n = rN2; n.clear(); n.rs = 1; n.inj = 2; n.C(0, 1, 22e-9); n.R(1, 2, 100e3); n.R(2, -1, padR(p)); n.out = 2; n.build(fs); }
        q3.Vdd = VPRE; q3.Rd = 47e3; q3.src.clear(); q3.src.R(0, -1, 2200); q3.src.C(0, -1, 22e-6); q3.build(fs);
        // ---- CLIP (v0.5)
        // (v0.5 final, the review) the stage is never bypassed: at Clip 0 it runs at the PGA2311's minimum (-29 dB with the x1/4, x4: the
        // LEDs' knee about 41 V away at the follower) and the return at its inverse, so the path is unity. Bypassing it at Clip 0.05 while
        // its gangs were still gliding clicked (Clip 10 -> 0: -17 to -27 dBFS above 3 kHz, 10-23x the note's largest step)
        { const bool cn = true; if (cn && !con) ledFresh = true; con = cn; }
        {
            // the drive G and the return 1 / G (flat across the audio band: the op-amps' own bandwidth is far above it)
            const double G = clipGain(p), K = 2 * fs;
            // (clicks, 2026-11-30) the DAC reaches both references through 10k / 1u (10 ms): a knob move that changes the bias (a Drive move
            // shifts its fades) glides instead of stepping the clipped signal's mean (21x the largest step before it at Master 0)
            cbiasT = biasVolts(p) * biasFrac(p); kbias = 1 - std::exp(-1 / (10e3 * 1e-6 * fs));
            // (v0.5 final, amp-sanity's walks) the PGA2311 gangs ramp over 20 ms (the controller's ramp): at 10 ms a TIEF switch, a Master
            // drop 10 ms later and Clip 7.4 together read +6.1 dB of HF share (96 kHz walk, CI tier)
            kclip = 1 - std::exp(-1 / (20e-3 * fs));
            if (biasFresh) { biasFresh = false; cbias = cbiasT; clipSnap = true; biasSnapPost = true; } cbiasH = cbias;   // the return buffer is referenced to the same bias voltage (the string's leakage at rest, under 1 mV through Rs, passes as DC to the AC-coupled stages)
            { const double tr = std::pow(10.0, clipTrimDb(p) / 20), on = onsetAt(p.drive, p.volume, p.master);
              const double mk = std::pow(std::max(G * std::pow(tr, TR_LED), G0T) / G0T, MKB + MKH * std::max(0.0, std::log(MK_ON / std::max(on, ONSET_MIN))));   // the makeup at the held drive
              const double tl = std::pow(tr, TR_LED);   // the LEDs' share of the hold (1: the drive and the return together)
              // (clicks, 2026-11-30) the gangs glide (the PGA2311 steps at zero crossings, the controller ramps it and the jacks' pot): a
              // Drive move that changed the held drive by 6 dB in one block stepped the lopsided LEDs' mean (21x the largest step before it)
              gDrvT = G * tl; gMkT = mk * tr / (tl * G); postGT = std::pow(10.0, clipPostDb(p) / 20);
              if (clipSnap || !con) { clipSnap = false; gDrv = gDrvT; gMk = gMkT; gProd = gDrvT * gMkT; } if (biasSnapPost) { biasSnapPost = false; postG = postGT; } }
            ccin.firstOrder(0, CLIP_CIN * 100e3, 1, CLIP_CIN * 100e3, K); cref.firstOrder(1, 0, 1, CLIP_CIN * 100e3, K);   // (round 9) the return buffer's reference: the follower through 100k / 2.2u, the coupling's exact complement, so Clip switches in seamlessly   // (round 7) 2.2 uF into the op-amp's 100k bias resistor: 0.72 Hz (10 uF stored the LEDs' asymmetric mean for seconds after hard playing)
        }
        masterNet(p.master, fs);
        {   // Presence gang B: the treble shelf, (1 + s t A) / (1 + s t) above 5 (A = its gain at the top), the inverse below; t puts
            // the shelf's middle at PRES_FC
            const double db = PRES_DB * (clampd(p.presence, 0, 10) - 5) / 5, A = std::pow(10.0, std::abs(db) / 20), t = 1 / (2 * kPi * PRES_FC * std::sqrt(A)), K = 2 * fs;
            pshelf = db != 0; if (db > 0) psh.firstOrder(1, t * A, 1, t, K); else psh.firstOrder(1, t, 1, t * A, K);
            bassShelfSet(bsh, p.bass, K);
            const double dr = PRES_REC_DB * (clampd(p.presence, 0, 10) - 5) / 5, Ar = std::pow(10.0, std::abs(dr) / 20), tr = 1 / (2 * kPi * PRES_REC_FC * std::sqrt(Ar));
            // (round 4) as a tilt about its corner, level-neutral in the middle: the boost side lifts the highs and dips the lows by
            // half the shelf each, so Presence 10 does not lift the line out's peaks past full scale (+0.9 dBFS at the hottest settings)
            const double hr = 1 / std::sqrt(Ar);
            if (dr > 0) rsh.firstOrder(hr, hr * tr * Ar, 1, tr, K); else rsh.firstOrder(1 / hr, tr / hr, 1, tr * Ar, K);
        }

        // ---- DRIVE: a cascaded J201 of the same family (Rd 68k || 1n, Rs 1.5k || 0.68u), fed from an inverting buffer through 47n and
        // a 100k log pot with 270k above it and 10k below it (the stage's input runs from about 1/37 of the follower's swing just past
        // the switch to about 0.29 at 10), into the gate through a 47k stopper; at 0 a switch takes the stage out (Q1 drives the stack),
        // and a digital pot blends it in over the first half of the travel (DBLEND). The stopper limits the gate current when the gate conducts and
        // the small coupling capacitor lets the bias recover in milliseconds, so a hard pick cannot block the stage; the partial bypass
        // trims the lows ahead of the clipping and the 1 nF the fizz (and the hiss at the top of the knob) after it.
        const bool donNew = p.drive >= driveTaper(0.05);   // the switch at the knob's 0.05
        // the blend gang (linear pot, a pan); switched out, it keeps its last setting while the stage fades away
        if (donNew || first) { const double u = clampd(p.drive / 10 / DBLEND, 0, 1); dw = DW_K > 1 ? (std::pow(DW_K, u) - 1) / (DW_K - 1) : u; }
        if (donNew || first) {
            if (DOP_K > 0) {   // (round 10b) the output pad as a gang of the Drive pot: -DOP_K x the pot's own gain into the stage above DOP_LO
                auto gdb = [&](double d) { return 20 * std::log10(100e3 * clampd(levelLaw(d / 10), 0.0005, 0.9995) + dp.Rbot); };
                dop = std::pow(10.0, (DOP_BASE - DOP_K * std::max(0.0, gdb(p.drive) - gdb(DOP_LO))) / 20);
            } else { const double t = clampd((p.drive - DOP_LO) / (DOP_HI - DOP_LO), 0, 1); dop = std::pow(10.0, (DOP_BASE + DOP_LEAD * t * t) / 20); }
        }   // (round 9c) quadratic from DOP_LO: its slope stays under the Drive pot's own small-signal gain (the knee rule)

        qd.Vdd = VPRE; qd.Rd = dp.Rd; qd.vgBias = dp.Vb; qd.src.clear(); qd.src.R(0, -1, dp.Rs); if (dp.Cs > 0) qd.src.C(0, -1, dp.Cs); qd.build(fs);
        if (dp.Cs == 0) {   // the rest drain voltage at this bias (the blend reads the stage about it, as its coupling would), states untouched
            double lo = 0, hi = VPRE / dp.Rd; for (int it = 0; it < 60; ++it) { const double m = 0.5 * (lo + hi), sv = m * dp.Rs; if (jk::J201::id(dp.Vb - sv, VPRE - dp.Rd * m - sv) > m) lo = m; else hi = m; }
            qd.vd0 = VPRE - dp.Rd * 0.5 * (lo + hi);
        }
        { auto& n = dL; n.clear(); n.rs = 1; n.C(0, -1, dp.Cd); n.out = 0; n.build(fs); }   // Vdd is AC ground: the cap sits across Rd
        if (donNew || first) {   // switched out, the stage keeps its last pot setting while it fades away
            const double dv = clampd(levelLaw(p.drive / 10), 0.0005, 0.9995);
            auto& n = dN; n.clear(); n.rs = 1000; n.inj = 4; n.C(0, 5, dp.Cblk); n.C(5, 1, dp.Cc); n.R(5, 1, dp.Rsh); n.R(1, 2, dp.Rtop); n.R(2, 3, 100e3 * (1 - dv)); n.R(3, -1, 100e3 * dv + dp.Rbot);
            n.R(3, 4, dp.Rstop); n.out = 4; n.build(fs);
            { const double rbt = lp.RbotT > 0 ? lp.RbotT : dp.Rbot; lVth = lp.Thr * (dp.Rtop + 100e3 + rbt) / (100e3 * dv + rbt);   // the threshold amp's gain: the third gang
              // (round 9) and an MCU digital pot in its feedback: the threshold raised LIM_LO_DB below ANTRIEB LIM_DA, easing out by LIM_DB, so
              // the limiter only rides the lead: over the blend (0..6) the Drive path's hard picks are not squashed against the clean path's
              const double t = clampd((p.drive - LIM_DA) / (LIM_DB - LIM_DA), 0, 1); lVth *= std::pow(10.0, LIM_LO_DB * (1 - t * t * (3 - 2 * t)) / 20);
              const double u = clampd((p.drive - LIM_HA) / (LIM_HB - LIM_HA), 0, 1); lVth *= std::pow(10.0, LIM_HI_DB * u * u * (3 - 2 * u) / 20); }
        }
        { auto& n = lN; n.clear(); n.rs = 1; n.inj = 2; n.C(0, 3, lp.Cblk); n.C(3, 1, lp.Cin); n.R(3, 1, lp.Rsh); n.R(1, 2, lp.Ra); n.R(2, -1, lp.Rb); n.out = 2; n.build(fs); }
        lgs.prepare(jk::J201::Cgs0, fs); lgd.prepare(jk::J201::Cgd0, fs); lT = 1 / fs;
        { const double K = 2 * fs, tc = lp.Rgain * lp.Cgain; lhpB = K * tc / (1 + K * tc); lhpA = (K * tc - 1) / (K * tc + 1); }   // the gain leg's corner (bilinear high-pass)
        if (donNew != don && !first) {
            if (donNew && xf == 0) { qd.settle(); dN.initDC(LREF); dL.initDC(qd.vd0); limReset(); }   // switching the stage in: it starts at its operating point
            // a reversal mid-fade continues from the mix it has reached: the fade is shaped min(1, XF_SPEED t), so mapping the count
            // (xf = XF - xf, right only for a linear fade) jumped a finished fade-out straight back to fully on (a click 25x its neighbours'
            // in the deep tier's knob walks, Drive 0.42 -> 0.049 -> 7.1 in 32 ms)
            const double t0 = xf > 0 ? 1.0 - (double)xf / XF : 1.0, w0 = xfShape(XF_SPEED * t0), c = xf > 0 ? (don ? w0 : 1 - w0) : (don ? 1.0 : 0.0);
            const double tn = xfShapeInv(donNew ? c : 1 - c) / XF_SPEED;          // the new fade's start, where its mix equals c
            xf = std::max(1, (int)std::lround(XF * (1 - tn)));
        }
        don = donNew;
        // Miller input capacitance of each J201 at its operating point, at its gate node
        // ---- power: long-tailed pair (J201 x2, 22k drains, 30k tail, +/-15 V), coupling into the LM3886, feedback with Presence
        const double fsP = fs * PR;   // the power section's own rate
        ltp.Rt = PW_RT; ltp.prepareCaps(fsP); ltp.lm.macro = UH20_LM_MACRO; ltp.lm.T = 1 / fsP;
        if (first) { auto& n = spk; n.clear(); n.rs = SPK_RE; n.L(0, 1, SPK_LE); n.R(1, -1, SPK_RES); n.L(1, -1, SPK_LCES); n.C(1, -1, SPK_CMES); n.out = 0; n.build(fsP); }
#if UH20_DIFF
        { auto& n = cpl; n.clear(); n.rs = 1; n.C(0, -1, CCOMP); n.C(0, 1, 1e-6); n.R(1, -1, 47e3); n.out = 1; n.build(fsP); }   // drain 2's load: CCOMP and 1u / 47k
        { auto& n = dref; n.clear(); n.rs = REF_R; n.C(0, -1, REF_C); n.out = 0; n.build(fsP); }
#else
        { auto& n = cpl; n.clear(); n.rs = 1; n.C(0, -1, CCOMP); n.C(0, 1, 1e-6); n.R(1, -1, 47e3); n.out = 1; n.build(fsP); }   // CCOMP: dominant-pole compensation at the pair's output
#endif   // CCOMP: dominant-pole compensation at the pair's output
        // TIEF's second pole (v0.5 round 4): DEEP_R || DEEP_C in series with the feedback's 100k, so the power section gets less
        // feedback, and so more gain and looser lows, below about 1 / (2 pi DEEP_R DEEP_C) (a depth network, as in a Mark-style
        // power section); out, the switch shorts it (1 ohm) and the capacitor rests discharged
        { auto& n = fb; n.clear(); n.rs = PW_FBR; n.inj = 1; n.R(0, 1, std::exp(std::log(1.0) * (1 - shiftPos) + std::log(DEEP_R) * shiftPos)); n.C(0, 1, DEEP_C); if (UH20_FB_DC > 0) {   // 4.7k -> the DC block -> (round 7c) TIEF's second contact: shorted out, open in it puts TIEF_C in series
              n.R(1, 3, 4700); n.C(3, 4, UH20_FB_DC); n.R(4, -1, std::exp(std::log(1.0) * (1 - shiftPos) + std::log(1e9) * shiftPos)); n.C(4, -1, TIEF_C);
          } else n.R(1, -1, 4700); n.C(1, 2, 0.1e-6); n.R(2, -1, presenceR(p.presence)); n.out = 1; n.build(fsP); }
        rsup = 0.3; grsup = 1 / rsup; kres = 1 / (CRES * fsP); ksense = 1 / (SAG_TS * fsP);
        krt = 1 / (sp.Rr * sp.C * fsP); kat = krt + 1 / (sp.Ra * sp.C * fsP);
        rsin = std::sin(2 * kPi * 60.0 / fsP); rcos = std::cos(2 * kPi * 60.0 / fsP);
        // rsup: the secondary's winding resistance (v0.3's Sag rheostat in the supply is gone: Sag acts on the pair, above)
        // the Sag pot (linear) after the sense amplifier's soft limiter: the droop is x Dmax tanh(Reff i / Dmax), so every part of the
        // pot's travel scales it, at a moderate SUMME (where the limiter is linear: a source resistance of x Reff) and at a high one
        // (where it limits) alike
        // (v0.5 final, the review) switched off while still drooping, the circuit keeps running (its target at 0) until the droop has
        // recovered at its own rate: snapping the pair's rails back stepped the output (Sag 10 -> 0 on a note at lead2: -31 dBFS above 3 kHz)
        son = p.sag >= 0.05 || std::abs(dsag) > 1e-5; xsag = p.sag >= 0.05 ? std::pow(clampd(p.sag / 10, 0, 1), sp.law) : 0.0; ksag = sp.Reff * xsag;
        if (!son) { isense = 0; dsag = 0; ltp.Vp = LTP_V; ltp.Vn = -LTP_V; }
        // cab simulator: Sallen-Key high-pass, two MFB band-passes summed in, two Sallen-Key low-passes (active filters on E96 values),
        // fitted through this circuit at Volume 5, Treble 3, Middle 7, Bass 5, Presence 5, Master 6.5 to the measured studio clean
        // tone: 1.39 dB rms, 60 Hz - 12.5 kHz
        chp.hp2(101.090, 1.2775, fs);
        cp1.bp2(276.845, 1.4134, fs); a1 = std::pow(10.0, 10.5098 / 20) - 1;
        cp2.bp2(2791.552, 2.7093, fs); a2 = std::pow(10.0, 9.8481 / 20) - 1;
        clp1.lp2(4855.70, 1.1474, fs); clp2.lp2(4855.70, 1.1474, fs);
        gout = std::pow(10.0, p.trimDb / 20) / VFS;   // REC and AMP read with the same calibration (v0.4.0: 0.5 V and 2 V)
        kgain = 1 - std::exp(-1 / (GLIDE_TAU * srate)); if (first) { ivs = p.inputVolts; gcur = gout; }
        gc1.vOff = jk::gateOff(RQ1); gcD.vOff = jk::gateOff(dN.Zi); gc2.vOff = jk::gateOff(rN1b.rOut); gc3.vOff = jk::gateOff(rN2.rOut); gcL.vOff = jk::gateOff(rN3.rOut);
        if (!first && force) {}
        (void)force;
    }
};

} // namespace uh20
