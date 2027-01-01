// Unterholz UH-20: the circuit of the box, simulated from its parts. One amp, one voice, into a class AB power section.
//   PREAMP: J201 input stage; DRIVE: a cascaded J201 stage switched in ahead of the stack (0 = out); Mark III tone stack, Volume
//           (bright cap), two J201 gain stages; CLIP (v0.5): an op-amp drive stage into asymmetric red LEDs, with level makeup, at
//           the last stage's gate (0 = out); HALL (v0.6): an Accutronics 9EB3C1B three-spring reverb tank driven and recovered by
//           discrete op-amp stages and summed into SHQ ahead of Master (0 = out).
//   POWER:  Master into a J201 long-tailed pair, then an LM3886 (class AB) with global feedback to the pair's second gate,
//           Presence in that feedback network, the speaker load, rails from an unregulated supply, and Sag (v0.5): the pair's rails
//           given a source impedance, so they droop within milliseconds when the playing loads the amp and come back in tens of
//           milliseconds as it eases. REC: an active cab simulator on the speaker output (1/20 divider); AMP: the same divider
//           without it.
// Every J201 is the vendor model (hardware/spice/j201.lib) solved per sample with its real loading (source/dsp/JfetKit.h).
// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <cmath>
#include <limits>
#include <array>
#include <complex>
#ifndef UH20_REFCM
#define UH20_REFCM 1   // (pairdc round 4) the LM3886's reference is the drains' common mode (0: drain 1 through 10M / 1 uF)
#endif
#ifndef UH20_DIFF
#define UH20_DIFF 1   // (round 7b) the LM3886 as a difference amplifier between the pair's drains, DC-coupled (0: drain 2 through 1u / 47k)
#endif
#ifndef UH20_FB_DC
#define UH20_FB_DC 1.33e-6   // (L) refitted: 1.0u + 0.33u (KEMET R82 is E6)   // (round 7c) the DC block in the global feedback's ground leg, 22.6 Hz: a closed-loop subsonic (0: none)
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
#include <cstdio>
#include <algorithm>
#include <initializer_list>
#include <utility>
// (2026-12-16, candidates; build-time) the Drive stage's gate stopper and the Drive shaft's series gang (Rgf + Rgv dv), the makeup's supply and rest
#ifndef UH20_DRSTOP
#define UH20_DRSTOP 47e3
#endif
#ifndef UH20_DRGF
#define UH20_DRGF 0.0
#endif
#ifndef UH20_DRGV
#define UH20_DRGV 0.0
#endif
#ifndef UH20_LMLO
#define UH20_LMLO (-15.0)
#endif
#ifndef UH20_LMHI
#define UH20_LMHI 18.0
#endif
#ifndef UH20_LMREST
#define UH20_LMREST (18.0 * 18.2e3 / (100e3 + 18.2e3))
#endif
#include <string>
#include <vector>
#include "JfetKit.h"
#include "UH20Tank.h"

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


// (v0.5 final, the review's tone-jump clicks) a first-order section (n0 + n1 s) / (d0 + d1 s) as h_inf x + (h_0 - h_inf) LP(x), the
// low-pass a one-pole on its capacitor's voltage, lp += (1 - e^(-wc T)) (x - lp) (the bass shelf's corners sit at hundreds of Hz at
// the 384 kHz inner rate: within 0.001 dB of the bilinear section to 20 kHz). As a pot element goes to 0 (the bass shelf at the
// reference Bass, where it changes from its boost to its cut element) wc runs to infinity: in the transposed direct form the pole and
// the zero both ran to z = -1 and the section rang there whenever the knob crossed the reference (Bass 10 -> 0 at clean: an HF burst 68 dB
// under the note, 16 dB over either setting's own); here the low-pass simply follows its input
struct Shelf1 {
    double hinf = 1, dh = 0, k = 1, lp = 0;
    void set(double n0, double n1, double d0, double d1, double fs) {
        if (d1 <= 0) { hinf = n0 / d0; dh = 0; k = 1; return; }   // no reactance left (the element at 0): flat
        hinf = n1 / d1; dh = n0 / d0 - hinf; k = -std::expm1(-d0 / (d1 * fs));
    }
    void reset() { lp = 0; }
    inline double process(double x) { lp += k * (x - lp); return hinf * x + dh * lp; }
};

// the audio law (v0.5): smooth, 10% at half like the two-segment law it replaces, whose kink at half made a cliff mid-travel on
// every audio-taper knob (Volume 5 -> 6: +5 LU). The same resistance as v0.4.1 at 0, 5 and 10.
inline double audioLaw(double x) { return (std::pow(81.0, x) - 1) / 80; }
// the level law (v0.5) for LAUT, SUMME and ANTRIEB: a true exponential, 40 dB from bottom to top (4 dB per knob unit), 0.1 at half
// as before; below 1 on the knob it fades linearly to 0. The 81^x law's "- 1" bends it steeply near the bottom, which still read as a
// cliff against the knob's saturated top half.
// (round 5) the fade to zero only over the bottom 2% of the travel (it was 10%: at high gain 0.5 -> 1.5 jumped 5-8 LU)
// (v0.5 final, the review's knob moves) the fade is a cubic that meets the exponential with its value, slope and curvature at 0.02: the
// linear fade's slope was 10.9x the exponential's there, a kink every glide out of 0 crossed 2.5 ms in (SUMME 0 -> 7.8: an HF burst 54 dB
// under the note, where the move from 0.3 has none; with a slope-matched quadratic, 78 dB; C2, 92 dB, as the move from 0.3)
inline double levelLaw(double x) {
    constexpr double X0 = 0.02; const double k = 2 * std::log(10.0), L0 = std::pow(10.0, -2 * (1 - X0)), S0 = k * L0, C0 = k * k * L0;
    const double c = (C0 * X0 * X0 / 2 - S0 * X0 + L0) / (X0 * X0 * X0), b = (C0 - 6 * c * X0) / 2, a = S0 - 2 * b * X0 - 3 * c * X0 * X0;
    return x >= X0 ? std::pow(10.0, -2 * (1 - x)) : x * (a + x * (b + c * x));
}
// LAUT's taper (round 9c; until 2026-12-24 SUMME's too): the level law to 7.5, then its slope eases from 4 to 2.5 dB per unit over 7.5..8.5
// (smoothstep); 10 is 3 dB under the plain law
inline double volumeLaw(double x) {
    const double u = 10 * x; if (u <= 7.5) return levelLaw(x);
    const double a = std::min(u - 7.5, 1.0), lo = 4 * a - 1.5 * (a * a * a - a * a * a * a / 2);   // integral of 4 - 1.5 smoothstep(a)
    const double db = -10 + lo + (u > 8.5 ? 2.5 * (u - 8.5) : 0);
    return std::pow(10.0, db / 20);
}
// SUMME's taper (2026-12-24): LAUT's to 8.5, then its slope eases on from 2.5 to 1.2 dB per unit over 8.5..8.75 (smoothstep), so 10 is 4.79 dB
// under the plain law. At 2.5 to the top, Master 9.5..10 drove the power section until a chord's intermodulation spread past every
// reference amp's (the pristine rows' chord spread at Drive 7.9..10)
inline double masterLaw(double x) {
    const double u = 10 * x, v = volumeLaw(x); if (u <= 8.5) return v;
    const double b = std::min((u - 8.5) * 4, 1.0), less = 1.3 * (0.25 * (b * b * b - b * b * b * b / 2) + std::max(u - 8.75, 0.0));
    return v * std::pow(10.0, -less / 20);
}
#if UH20_TUNE
// (v0.5 final, the review's finding 9: tune builds only) a catalogue taper for LAUT, SUMME or ANTRIEB in place of the firmware law, to
// test whether a mechanical pot passes the knob rules: env VOL_LAW / MAS_LAW / DRV_LAW = A10, A15 or A25 (the Alps chart, as
// handoffs round12/alps_tapers.py digitised it: rotation % -> output %, PCHIP between the points)
inline double catLaw(const char* kind, double u) {
    struct T { std::vector<double> x, y, d; };
    static const auto mk = [](std::initializer_list<double> pts) {
        T t; bool xo = true; for (double v : pts) { (xo ? t.x : t.y).push_back(v / 100); xo = !xo; }
        const size_t n = t.x.size(); std::vector<double> h(n - 1), m(n - 1); t.d.assign(n, 0);
        for (size_t k = 0; k + 1 < n; ++k) { h[k] = t.x[k + 1] - t.x[k]; m[k] = (t.y[k + 1] - t.y[k]) / h[k]; }
        for (size_t k = 1; k + 1 < n; ++k) if (m[k - 1] * m[k] > 0) { const double w1 = 2 * h[k] + h[k - 1], w2 = h[k] + 2 * h[k - 1]; t.d[k] = (w1 + w2) / (w1 / m[k - 1] + w2 / m[k]); }
        auto edge = [](double h0, double h1, double m0, double m1) { double e = ((2 * h0 + h1) * m0 - h0 * m1) / (h0 + h1); if ((e > 0) != (m0 > 0) || e == 0) return 0.0; return ((m0 > 0) != (m1 > 0) && std::abs(e) > 3 * std::abs(m0)) ? 3 * m0 : e; };
        t.d[0] = edge(h[0], h[1], m[0], m[1]); t.d[n - 1] = edge(h[n - 2], h[n - 3], m[n - 2], m[n - 3]); return t; };
    static const T A15 = mk({0, 0, 4, 0.1, 8, 0.5, 12, 1.0, 14, 1.3, 16, 1.5, 18, 1.8, 20, 2.3, 22, 3.0, 24, 4.0, 26, 5.1, 28, 6.1, 32, 8.2, 34, 9.6, 36, 10.5, 40, 12.7, 46, 15.5, 48, 16.4, 50, 17.2, 52, 18.4, 54, 19.6, 56, 20.7, 58, 21.8, 62, 24.4, 64, 26.7, 66, 29.5, 68, 32.8, 70, 36.7, 72, 42.4, 74, 48.2, 76, 54.0, 78, 59.9, 82, 71.5, 84, 77.1, 86, 82.7, 88, 88.9, 92, 98.2, 94, 99.6, 96, 100.0, 100, 100.0});
    static const T A10 = mk({0, 0, 12, 0.1, 14, 0.2, 16, 0.4, 18, 0.5, 22, 1.0, 24, 1.6, 26, 2.1, 28, 2.6, 32, 3.6, 34, 4.1, 36, 4.6, 46, 7.2, 48, 7.7, 50, 8.9, 52, 10.4, 54, 13.0, 56, 15.5, 58, 18.0, 62, 26.2, 64, 31.3, 66, 36.2, 68, 41.0, 72, 50.3, 74, 55.2, 76, 60.2, 78, 65.2, 82, 75.3, 84, 80.1, 86, 85.1, 88, 89.9, 92, 98.2, 94, 99.6, 96, 100.0, 100, 100.0});
    static const T A25 = mk({0, 0, 4, 0.1, 8, 0.6, 12, 2.1, 14, 2.6, 16, 3.1, 18, 3.6, 22, 5.4, 24, 6.9, 26, 8.4, 28, 9.9, 32, 12.7, 34, 14.0, 36, 15.3, 52, 27.4, 54, 29.7, 56, 32.0, 58, 34.4, 62, 40.5, 64, 44.7, 66, 48.7, 68, 52.7, 72, 60.7, 74, 64.8, 76, 68.8, 78, 72.8, 82, 80.5, 84, 84.2, 86, 87.9, 88, 90.6, 92, 98.2, 94, 99.6, 96, 100.0, 100, 100.0});
    const T& t = std::string(kind) == "A10" ? A10 : std::string(kind) == "A25" ? A25 : A15;
    u = std::min(std::max(u, 0.0), 1.0); size_t k = 0; while (k + 2 < t.x.size() && u > t.x[k + 1]) ++k;
    const double hh = t.x[k + 1] - t.x[k], q = (u - t.x[k]) / hh, q2 = q * q, q3 = q2 * q;
    return (2 * q3 - 3 * q2 + 1) * t.y[k] + (q3 - 2 * q2 + q) * hh * t.d[k] + (-2 * q3 + 3 * q2) * t.y[k + 1] + (q3 - q2) * hh * t.d[k + 1];
}
#endif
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
    // (v0.5 final) linear plus exponential: TIEFEN's stack rheostat law (Engine::Pots: a 15k specific-taper module; about 17% at half). On (28^x - 1) / 27 the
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
// (v0.5 final, the review's knob moves) a level pot's position with its floor reached smoothly, sqrt(v^2 + 0.0005^2) (as a rheostat aimed at
// sqrt(R^2 + Rw^2) reaches its wiper): clamped at 0.0005, a glide out of 0 met the clamp's corner 0.2 ms in (SUMME 0 -> 7.8: an HF share
// 21 dB over the same move from 0.3)
// (v0.5 final, the review's walks) the firmware laws' corners made C1: a clamp at 1 eased over +/- w (capC1), a max(0, x) over +/- w
// (rampC1); each moves its law only within w of the corner. A glide through a corner is a step in the law's slope, which on a ringing
// chord is a 2 ms HF burst (a Drive move 7.5 -> 4.6 at 8 kHz through the blend's end: 30 dB over the playing's HF)
inline double capC1(double h, double w) { return h < 1 - w ? h : (h > 1 + w ? 1.0 : h - (h - (1 - w)) * (h - (1 - w)) / (4 * w)); }
inline double rampC1(double x, double w) { return x < -w ? 0.0 : (x > w ? x : (x + w) * (x + w) / (4 * w)); }
inline double potPos(double v) { return std::min(std::sqrt(v * v + 0.0005 * 0.0005), 0.9995); }

// (v0.5 final, knobs clearly audible) a knob law: the knob's rotation x (0..10) to the position on the pot's own law, a
// monotone cubic through fixed points (PCHIP: Fritsch-Carlson slopes with SciPy's end slopes, so hardware/spice/rhythm.py and the
// law searches in the handoff's round11 compute the same curve). HÖHEN's and MITTEN's specific-taper modules are made to these curves
// composed with their pot laws (Engine::Pots). inverse() is the knob for a position (bisection).
struct KnobTaper {
    double x[8] = {}, y[8] = {}, d[8] = {}; int n = 0;
    KnobTaper(std::initializer_list<double> xs, std::initializer_list<double> ys) {
        for (double v : xs) x[n++] = v; int j = 0; for (double v : ys) y[j++] = v;
        double h[8], m[8]; for (int k = 0; k + 1 < n; ++k) { h[k] = x[k + 1] - x[k]; m[k] = (y[k + 1] - y[k]) / h[k]; }
        for (int k = 1; k + 1 < n; ++k) {
            if (m[k - 1] * m[k] <= 0) { d[k] = 0; continue; }
            const double w1 = 2 * h[k] + h[k - 1], w2 = h[k] + 2 * h[k - 1]; d[k] = (w1 + w2) / (w1 / m[k - 1] + w2 / m[k]);
        }
        auto edge = [](double h0, double h1, double m0, double m1) {
            double e = ((2 * h0 + h1) * m0 - h0 * m1) / (h0 + h1);
            if ((e > 0) != (m0 > 0) || e == 0) e = 0; else if ((m0 > 0) != (m1 > 0) && std::fabs(e) > 3 * std::fabs(m0)) e = 3 * m0;
            return e;
        };
        d[0] = edge(h[0], h[1], m[0], m[1]); d[n - 1] = edge(h[n - 2], h[n - 3], m[n - 2], m[n - 3]);
    }
    double operator()(double v) const {
        v = clampd(v, x[0], x[n - 1]); int k = 0; while (k + 2 < n && v > x[k + 1]) ++k;
        const double h = x[k + 1] - x[k], t = (v - x[k]) / h, t2 = t * t, t3 = t2 * t;
        return (2 * t3 - 3 * t2 + 1) * y[k] + (t3 - 2 * t2 + t) * h * d[k] + (-2 * t3 + 3 * t2) * y[k + 1] + (t3 - t2) * h * d[k + 1];
    }
    double inverse(double t) const {
        double lo = x[0], hi = x[n - 1]; for (int it = 0; it < 80; ++it) { const double m = 0.5 * (lo + hi); if ((*this)(m) < t) lo = m; else hi = m; }
        return 0.5 * (lo + hi);
    }
};

// (v0.5, the suite's low-rate rule) A linear-phase FIR half-band for the outermost factor of two at host rates under 32 kHz, as Rindu
// 2.2.0's (the same code). The IIR half-bands are flat in level to 0.4535 fs but not in delay: their group delay climbs toward the
// band edge, which at 44.1 kHz sits over 20 kHz, where a guitar has nothing; at 8-16 kHz it sits over the guitar's own 4-7 kHz
// harmonics, and delaying those against the rest reshapes every waveform the amp then clips (the UH-20 fix tree's dry rows read
// 2.1-2.6 dB off 48 kHz at 8 kHz, and 4.3 dB at random 1). Linear phase delays every harmonic alike. A Kaiser-windowed sinc:
// passband to 0.4535 fs, stopband from 0.5465 fs at the cascade's attenuation (100 dB): 153 taps, half of them zero. Its delay is a
// whole 38 host samples each way, reported to the host as latency.
struct FirHalfband {
    std::vector<double> h1, hu, hd;   // h1: the odd taps (k = 0 .. 2M-1); the centre tap is 1/2, every other even tap 0
    std::vector<double> xu, v0, v1; int M = 0, iu = 0, id = 0, jd = 0;
    // the taps for M (4M + 1 in all), DC exact: each output phase of the interpolator at unit gain
    void taps(int m, double beta) {
        M = m; const int c = 2 * M; const double pi = 3.14159265358979323846;
        auto bessel0 = [](double x) { double s = 1, t = 1; for (int k = 1; k < 80; ++k) { t *= (x / (2 * k)) * (x / (2 * k)); s += t; } return s; };
        h1.assign((size_t)(2 * M), 0.0); double sum = 0;
        for (int k = 0; k < 2 * M; ++k) {
            const int i = 2 * k + 1; const double t = 0.5 * (i - c), r = (double)(i - c) / c;
            h1[(size_t)k] = 0.5 * std::sin(pi * t) / (pi * t) * bessel0(beta * std::sqrt(std::max(0.0, 1 - r * r))) / bessel0(beta); sum += h1[(size_t)k];
        }
        for (auto& v : h1) v *= 0.5 / sum;
    }
    // the interpolator's worst level from 0.5465 fs to fs (fs: the host rate), in dB
    double stopbandDb() const {
        double worst = -400;
        for (int i = 0; i <= 1000; ++i) {
            const double w = 3.14159265358979323846 * (0.5465 + (1 - 0.5465) * i / 1000.0);   // radians per 2x-rate sample
            double re = 0.5 * std::cos(w * 2 * M), im = -0.5 * std::sin(w * 2 * M);
            for (int k = 0; k < 2 * M; ++k) { re += h1[(size_t)k] * std::cos(w * (2 * k + 1)); im -= h1[(size_t)k] * std::sin(w * (2 * k + 1)); }
            worst = std::max(worst, 20 * std::log10(std::max(1e-30, std::hypot(re, im))));
        }
        return worst;
    }
    // Kaiser's estimate of the length, then longer until the stopband meets the attenuation (at prepare: it allocates)
    void design(double attenDb) {
        const double df = (0.5465 - 0.4535) / 2, beta = 0.1102 * (attenDb - 8.7);
        int m = ((int)std::ceil((attenDb - 8) / (2.285 * 2 * 3.14159265358979323846 * df)) + 3) / 4;
        for (taps(m, beta); stopbandDb() > -attenDb && m < 256; taps(++m, beta)) {}
        hu.assign(h1.rbegin(), h1.rend()); hd = hu;   // reversed for a forward dot product over the history
        xu.assign((size_t)(4 * M), 0.0); v0.assign((size_t)(4 * M), 0.0); v1.assign((size_t)(M + 1), 0.0); reset();
    }
    void reset() { std::fill(xu.begin(), xu.end(), 0.0); std::fill(v0.begin(), v0.end(), 0.0); std::fill(v1.begin(), v1.end(), 0.0); iu = id = jd = 0; }
    // a core at another rate on the same design takes this one's history (no allocation: the audio thread)
    void takeState(const FirHalfband& o) {
        if (o.M != M) return;
        std::copy(o.xu.begin(), o.xu.end(), xu.begin()); std::copy(o.v0.begin(), o.v0.end(), v0.begin()); std::copy(o.v1.begin(), o.v1.end(), v1.begin());
        iu = o.iu; id = o.id; jd = o.jd;
    }
    int delay() const { return M; }   // host samples, each way
    // x[n] in, the 2x stream's w[2n] = x[n - M] and w[2n+1] = sum 2 h[2k+1] x[n-k] out
    inline void up(double x, double& a, double& b) {
        const int N = 2 * M; xu[(size_t)iu] = xu[(size_t)(iu + N)] = x;
        const double* q = &xu[(size_t)(iu + 1)];   // x[n-N+1] .. x[n], oldest first
        double s = 0; for (int k = 0; k < N; ++k) s += hu[(size_t)k] * q[k];
        a = q[N - 1 - M]; b = 2 * s; iu = iu + 1 == N ? 0 : iu + 1;
    }
    // the 2x stream's pair (v[2n], v[2n+1]) in, y[n] = sum h[m] v[2n - m] out: the centre tap's v[2n - 2M] = the even stream
    // M back, and the odd taps' v[2n - 2k - 1] = the odd stream's v[2(n-1-k) + 1], k = 0 .. 2M-1
    inline double down(double e, double o) {
        const int N = 2 * M; const double* q = &v0[(size_t)id];   // the odd stream's last N, oldest first (before this one)
        double s = 0; for (int k = 0; k < N; ++k) s += hd[(size_t)k] * q[k];
        v0[(size_t)id] = v0[(size_t)(id + N)] = o; id = id + 1 == N ? 0 : id + 1;
        v1[(size_t)jd] = e; jd = jd + 1 == M + 1 ? 0 : jd + 1; const double ed = v1[(size_t)jd];   // the even stream M back
        return s + 0.5 * ed;
    }
};

struct Params {
    // the reference clean tone (v0.4.1's 5 / 3 / 7 / 5 / 6 / 6.5) as KNOB positions: setParams maps the tapered knobs (Treble, Middle,
    // Drive) to their circuit positions. (v0.5 final, the review) on the plug-in's 0.1 grid, so the engine's defaults are the values the
    // plug-in and the web player show: Treble 4.4 (the circuit's 5.13 on HÖHEN's knob law), Middle 8.2, Bass 5.1, Master 7.8 (they
    // were 4.385631 / 8.2334 / 5.1239 / 7.841, the exact v0.4.1 positions, which the plug-in showed rounded)
    double volume = 5, treble = 4.4, middle = 8.2, bass = 5.1, presence = 5, clip = 0, sag = 0, reverb = 0, master = 7.8;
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
        // (v0.5) the oversampling: Rootstock's polyphase IIR half-band cascades (Kahles, Esqueda & Valimaki, JAES 2019), 104 dB
        // rejection of everything folding onto 0-20 kHz and flat to 20 kHz (v0.4.1's 8th-order Butterworths drooped 10.4 dB at
        // 20 kHz and let the images through at 60 dB). Past Rootstock's 16x (the 32x convergence build) a second cascade runs inside.
        // (v0.5) under 32 kHz the outermost factor of two is the linear-phase FIR (FirHalfband), the cascades the rest at twice the host rate
        firOn = srate < kFirBelow && OS >= 2; if (firOn) fir.design(100);
        const int rest = firOn ? OS / 2 : OS; OS1 = std::min(rest, 16); OS2 = rest / OS1;
        mainUp.prepare(OS1); mainDn.prepare(OS1);
        if (OS2 > 1) { const auto d = rootstock::dsp::designHalfbandCascade(srate * (firOn ? 2 : 1) * OS1, 20000, 104); inUp.prepare(OS2, d); inDn.prepare(OS2, d); }
        springRev.prepare(FSI);
        guard.prepare(srate, 4 * VPK * KREC, 64, 0.02);
#if UH20_POWER_OS > 1
        {   // the power section's resamplers only need to keep the audio band: a wide transition, so a short half-band
            const auto d = rootstock::dsp::designHalfbandCascade(FSI, 20000, 100);
            prUp.prepare(PR, d); prDn.prepare(PR, d);
        }
#endif
        gs = srate < 32000 ? 1 : GS;   // (at 192 kHz a scaled 32 left a 6 kHz zipper after big Presence jumps: kept at 8 there)
        built = false; brightPos = tgt.bright ? 1.0 : 0.0; shiftPos = tgt.shift ? 1.0 : 0.0; gm1 = tgt.master; gv1 = tgt.volume; g1 = tgt; update(tgt, true); reset(); gliding = false;
    }
    void reset() {
        mainUp.reset(); mainDn.reset(); inUp.reset(); inDn.reset(); if (firOn) fir.reset(); ig3 = igL = 0; vt2 = vt3 = 0;
        springRev.reset(); springRev.updatePot(p.reverb);
#if UH20_POWER_OS > 1
        prUp.reset(); prDn.reset();
#endif
        for (auto* b : {&chp, &cp1, &cp2, &clp1, &clp2, &cdrv, &cmk, &ccin, &cxc, &psh, &rsh}) b->reset(); bsh.reset(); bsg.reset(); pbk = 0;
        ledU1 = 0; ledH1 = ledTable().Hv(0); ledFresh = true; biasFresh = true; led.reset();
        // (v0.5 final, NaN poisoning) the supply and Sag first: the pair settles on its rails (a poisoned droop left them NaN through the
        // settle, and every sample after a reset diverged again)
        vout = 0; ofade = 0; vposR = railRestP(); vnegR = railRestN(); ichP = ichN = 0; ph = 0; psin = 0; pcos = 1; isense = 0; dsag = 0; dsagF = 0; ltp.iinj = 0;
        // DC operating point of every stage, then each network charged to it
        settleStages(); limReset();
        c3m = q3.vd0; c3vC2 = 0; c3i2 = 0; rN0.initDC(0); rN1.initDC(q1.vd0); bref = q3.vd0; rN2.initDC(q2.vd0); rN3.initDC(q3.vd0); rN4.initDC(0); dN.initDC(LM_REST + limDC()); dL.initDC(qd.vd0);
        rf1 = q1.vd0; rfd = qd.vd0;
        cpl.initDC(ltp.d20); fb.initDC(0); spk.initDC(0); vtap = 0; sks1 = sks2 = 0; lmx = lmx1 = lmx2 = 0; lmc = lmn = lmi = 0;
#if UH20_REFCM
        dref.initDC(ltp.d1, ltp.d20);
#else
        dref.initDC(ltp.d1);
#endif
        // (v0.5 final, NaN poisoning) the controller's glided settings and the input / output gains back at their targets (the guard's
        // reset: a poisoned glide state would otherwise survive it)
        cbias = cbiasT; gDrv = gDrvT; gMk = gMkT; gProd = gDrvT * gMkT; postG = postGT; ivs = ivs1 = p.inputVolts; gcur = gcur1 = gout;
    }
    // A new setting glides there (v0.5): the continuous knobs move toward it with a 10 ms time constant, the circuit rebuilt every
    // 8 samples, as a turned pot moves through its travel rather than jumping (an instant jump of Master or Clip clicked); the
    // switches (Bright, Shift, Output) change at once. Before prepare(), and for a setting that does not change, nothing glides.
    // (v0.5 final, knobs clearly audible) ANTRIEB's pot law: the knob's rotation x (0..10) sets the circuit's position d = driveTaper(x).
    // Over d 0..5 the digital pot blends the Drive stage in and the sound changes steadily; past 5 the stage and the ones after it are
    // already saturated and the limiter holds the stage's input, so d 5..10 mostly lowers the breakup onset (how soft a pick breaks
    // up) while the apparent distortion PDL barely moves. The law is set on the suite's gain measure, PDL + onset summed per quarter
    // (round11 lawsearch3.py on 0.25-step grids of d in all 8 contexts): knob 5 is d 3.49, so neither half carries more than 58% of
    // that measure in any context (the crunch's onset moves late, the Master 9.5 contexts' PDL early: a knob-5 d of 3.36..3.61 passes
    // both), every quarter moves PDL or onset >= 1.9 dB, and no knob unit jumps in small-signal gain (amp-sanity cliffs). Smooth:
    // 0.50 x + B (e^(0.28 x) - 1), B set so that x = 10 is d = 10. The lead that was Drive 8 (d 8) is knob 8.88, d 9 is 9.47, d 5 is
    // 6.57, d 3 is 4.42. (The 0.45 x + B (e^(0.45 x) - 1) law before it put knob 5 at d 2.77: on the onset alone 94% in one half.)
#if UH20_TUNE
    static inline const double DT_A = std::getenv("DTA") ? std::atof(std::getenv("DTA")) : 0.50, DT_C = std::getenv("DTC") ? std::atof(std::getenv("DTC")) : 0.28;
#else
    static constexpr double DT_A = 0.50, DT_C = 0.28;
#endif
    static double driveTaper(double x) {
        x = clampd(x, 0, 10); if (DT_A >= 1) return x;
        const double B = (10 - 10 * DT_A) / std::expm1(10 * DT_C); return DT_A * x + B * std::expm1(DT_C * x);
    }
    static double driveKnobFor(double d) {   // the inverse: the knob position for the circuit's position d (monotonic: bisection)
        double x = clampd(d, 0, 10);   // Newton on the taper (convex, rising)
        if (DT_A < 1) { const double B = (10 - 10 * DT_A) / std::expm1(10 * DT_C);
            for (int it = 0; it < 12; ++it) { const double e = std::expm1(DT_C * x), s = (DT_A * x + B * e - d) / (DT_A + B * DT_C * (e + 1)); x = clampd(x - s, 0, 10); if (std::abs(s) < 1e-9) break; } }
        return x;
    }
    // (v0.5 final, the half rule) HÖHEN's and MITTEN's knob laws (the specific-taper modules' curves: Pots below), from the law search on the level-matched in-band shape (round11
    // tonelaw*.py, middle_pick.py): the knob to the position on the stack pot's own law (trebleLaw / middleLaw), so that neither half
    // of either knob carries more than 60% of its shape change in any context. HÖHEN: (2.5, 5, 7.5) -> (3.00, 5.75, 8.05): worst
    // half 56% (it was 62% at the crunch); the reference Treble 5.1139 is knob 4.385631. MITTEN: (2.5, 5, 7.5, 8.2334) -> (1.70, 3.05,
    // 6.90, 8.2334): worst half 58% (it was 73% at the lead, Master 9.5), slope 0.41-1.98 (no stretch of the travel a cliff), and the
    // reference Middle 8.2334 a fixed point. (2026-12-13) Knob 5 -> 3.35 (was 3.05): on ad923ae6's quarters the clean context at Master
    // 9.5 read 60% in its upper half (a FAIL at the 60% limit); at 3.35 the worst half over every context is 56% (clean and crunch),
    // the lower half's slope 0.66-0.68 (nearly straight), the upper 1.42-1.82
    // DURCHHANG's share of its 100k track below the wiper against the knob (v0.5 final): the quarters' search (law2.py in the Sag notes)
    // at the 8.47 V droop
    static const KnobTaper& sagT() {
#if UH20_TUNE
        static const KnobTaper t = [] { double a = 0.35, b = 0.65, c = 0.85;
            if (auto e = std::getenv("SAG_TAB")) std::sscanf(e, "%lf,%lf,%lf", &a, &b, &c);
            return KnobTaper({0, 2.5, 5, 7.5, 10}, {0, a, b, c, 1}); }();
#else
        static const KnobTaper t({0, 2.5, 5, 7.5, 10}, {0, 0.35, 0.65, 0.85, 1});
#endif
        return t;
    }
    static const KnobTaper& trebleT() { static const KnobTaper t({0, 2.5, 5, 7.5, 10}, {0, 3.00, 5.75, 8.05, 10}); return t; }
#if UH20_TUNE
    static const KnobTaper& middleT() { static const KnobTaper t({0, 2.5, 5, 7.5, 8.2334, 10}, {0, std::getenv("MID25") ? std::atof(std::getenv("MID25")) : 1.70, std::getenv("MID5") ? std::atof(std::getenv("MID5")) : 3.35, std::getenv("MID75") ? std::atof(std::getenv("MID75")) : 6.90, 8.2334, 10}); return t; }
#else
    static const KnobTaper& middleT() { static const KnobTaper t({0, 2.5, 5, 7.5, 8.2334, 10}, {0, 1.70, 3.35, 6.90, 8.2334, 10}); return t; }
#endif
#if UH20_STOCK_TAPERS
    static constexpr bool tapersOff() { return true; }   // the stock stack's pots: the reference for the per-amp tone floors
#elif UH20_TUNE
    static bool tapersOff() { static const bool off = std::getenv("TAPER_OFF") != nullptr; return off; }   // tune: Treble/Middle knobs = pot-law positions
#else
    static constexpr bool tapersOff() { return false; }
#endif
    static double trebleTaper(double x) { return tapersOff() ? clampd(x, 0, 10) : trebleT()(x); }
    static double middleTaper(double x) { return tapersOff() ? clampd(x, 0, 10) : middleT()(x); }
    static double trebleKnobFor(double t) { return tapersOff() ? t : trebleT().inverse(t); }
    static double middleKnobFor(double m) { return tapersOff() ? m : middleT().inverse(m); }
    // knob positions -> the circuit's positions (what setParams holds) and back. (2026-12-13, the tone pots as built) HÖHEN and MITTEN
    // are held as the knob's rotation, as TIEFEN and DURCHHANG always were: their modules are made to the whole law (Pots), so the
    // shaft's rotation is what glides; trebleTaper / middleTaper give the old positions where a law is tabulated on them (clipSevDb)
    static Params toCircuit(const Params& k) { Params c = k; c.drive = driveTaper(k.drive); return c; }
    static Params toKnobs(const Params& c) { Params k = c; k.drive = driveKnobFor(c.drive); return k; }
    // (2026-12-13, the design rule 2026-12-09: no MCU and no digital pots ship) THE TONE AND SAG POTS AS BUILT: plain P11-class pot modules
    // on each knob's own shaft, specific-taper parts made to these laws (hardware/DESIGN.md, "The tone pots as built", has their tables,
    // tolerances and the stock networks that were rejected). Each is one pure function of the knob k (0..10: the shaft's rotation in
    // tenths of its electrical travel) returning what its network sets; hardware/spice/pots.py is the same laws, read by the netlist
    // (rhythm.py) and hardware/verify/tone_pots.py. As built each module's track has its end resistance (P11: 2 ohm typical) at each
    // end; a shelf element's conductive land reads the same. No wipers and no codes: the plug-in is the continuous pot.
    //   HÖHEN     one module, a 25k divider: its lower share trebleT = (6^p - 1) / 5, p on trebleT()'s PCHIP
    //   MITTEN    one module, a 2.5k rheostat: 2.5k (4.5^p - 1) / 3.5, p on middleT()'s PCHIP
    //   TIEFEN    three modules: the stack's 15k rheostat on bassLaw; the shelf's boost element (21.5k, a land below Bass 5.1) and cut
    //             element (50k, a land above it)
    //   DURCHHANG one module, a 100k divider on sagT() (v0.5 final: a specific taper, continuous to its CCW end; no switch)
    struct Pots {
#if UH20_STOCK_TAPERS
        static constexpr double RE = 0;   // the stock stack's reference build: the old clamps, no end resistance
#else
        static constexpr double RE = 2.0;
#endif
        static double trebleT(double k) { return trebleLaw(trebleTaper(k) / 10); }   // HÖHEN: the share of its 25k track below the wiper
        static double trebleUp(double k) {   // ohms, the top lug to the wiper
#if UH20_STOCK_TAPERS
            return 25e3 * (1 - clampd(trebleT(k), 0.0004, 0.9996));
#else
            return RE + 25e3 * (1 - trebleT(k));
#endif
        }
        static double trebleLo(double k) {   // ohms, the wiper to the bottom lug
#if UH20_STOCK_TAPERS
            return 25e3 * clampd(trebleT(k), 0.0004, 0.9996);
#else
            return RE + 25e3 * trebleT(k);
#endif
        }
        static double middleR(double k) {   // MITTEN, ohms
#if UH20_STOCK_TAPERS
            return 2.5e3 * std::max(middleLaw(middleTaper(k) / 10), 0.004);
#else
            return RE + 2.5e3 * middleLaw(middleTaper(k) / 10);
#endif
        }
        static double bassR(double k) {   // TIEFEN's stack rheostat, ohms
#if UH20_STOCK_TAPERS
            return 25e3 * std::max(bassLaw(clampd(k, 0, 10) / 10), 0.0004);
#else
            return RE + 25e3 * bassLaw(clampd(k, 0, 10) / 10);
#endif
        }
        static double shelfRb(double k) {   // TIEFEN's shelf, the boost element (ohms): BS_BMAX u^BS_BP above BS_REF, its land below
            const double u = clampd((k - BS_REF) / (10 - BS_REF), 0, 1); return RE + (u > 0 ? BS_BMAX * std::pow(u, BS_BP) : 0.0);
        }
        static double shelfRc(double k) {   // the cut element (ohms): BS_CMAX (a v + (1 - a) v^BS_CP) below BS_REF (a = bsCA()), its land above
            const double v = clampd((BS_REF - k) / BS_REF, 0, 1); return RE + (v > 0 ? BS_CMAX * (bsCA() * v + (1 - bsCA()) * std::pow(v, BS_CP)) : 0.0);
        }
        // LAUT and SUMME (2026-12-14): one specific-taper module each, a divider made to its law (volumeLaw, masterLaw): a fixed resistor from the source
        // to its top lug, the module's track to ground; the track's share below the wiper is law / law(1), so the divider's
        // ratio is the law and its legs are 100k together. At the CCW stop the wiper sits on its end: 2 ohm to ground
        static double masterShare(double k) { return masterLaw(clampd(k, 0, 10) / 10) / masterLaw(1.0); }
        // SUMME's divider: SUM_RT (RMS, 42.2k) ahead of its 57.5k module's (SUM_RM) top lug, SUM_R4 (R4, 4.7k) ahead of that; 29.4k and 71.3k
        // until its top was eased (2026-12-24, masterLaw): the legs' total stays 100k, so nothing below 8.5 moves (0.005 dB).
        // (2026-12-15) Master (b) (SUM_RT 0, SUM_R4 1k: 82931a7) is withdrawn: it drove the power section 4.4 dB harder at the same
        // Master number; the top of Master is the design's own (DESIGN, "SUMME's range")
        static constexpr double SUM_RT = 42.2e3, SUM_RM = 57.5e3, SUM_R4 = 4.7e3;
        static double levelTop(double s) { return SUM_RT + RE + SUM_RM * (1 - s); }   // ohms: SUMME's source to the wiper (SUM_RT, the module's upper part)
        static double levelBottom(double s) { return RE + SUM_RM * s; }                // ohms: the wiper to ground
        // (2026-12-15, topology B) LAUT's level module drives its mute module (MUTE_RV on its land) and the bass trim directly, no follower:
        // its wiper's load is the mute's track in parallel with the trim's 100k, where the follower before it showed it 100k. LAUT's
        // module (LAUT_RM, its own table, volumeLaw) has its fixed resistor refit: LAUT_RT (21.3k since R164; 28.7k, 0.1 %, E192, by this fit) ahead of the top
        // lug, fitted minimax to (A)'s gain (the module into 100k behind 29.4k) on the design model (a 10k source): worst 0.053 dB over
        // knob 0.05..10, at 0.05. (laut0) LAUT_RSER (was 1.30k, wiper to the mute's CW lug: the fit to 0.023 dB) is 0: its noise into
        // Q2's gate was LAUT's hiss excess against v0.4.1
        static constexpr double LAUT_RT = 21.3e3, LAUT_RSER = 0.0, LAUT_RM = 71.3e3;
        static double lautShare(double k) { return volumeLaw(clampd(k, 0, 10) / 10) / volumeLaw(1.0); }
        static double lautTop(double s) { return LAUT_RT + RE + LAUT_RM * (1 - s); }
        static double lautBottom(double s) { return RE + LAUT_RM * s; }
        // each shaft's mute (2026-12-14): a second module, a divider whose wiper rests on a conductive land joined to its top lug from
        // knob MUTE_KM up (ratio 1, 2 ohm in series) and runs down its track to the ground lug below it, 1 - (1 - k / MUTE_KM)^3 (meeting
        // the land with zero slope and curvature), 0 at 0: LAUT's (MUTE_RV) between its level wiper and the trim, SUMME's (MUTE_RM) the
        // makeup stage's input bias. At the CCW stop both of a shaft's wipers sit on their ends: the knob's own end is the mute
#if UH20_TUNE
        static double envStrict(const char* n, double d) {   // (probe) a whole number or the default; a partial parse aborts
            const char* v = std::getenv(n); if (!v) return d;
            char* e = nullptr; const double x = std::strtod(v, &e);
            if (e == v || *e != 0) { std::fprintf(stderr, "UH20_TUNE: %s=\"%s\" is not a number\n", n, v); std::abort(); }
            std::fprintf(stderr, "UH20_TUNE applied: %s=%.9g\n", n, x); return x;
        }
        static inline const double MUTE_KM = envStrict("MUTE_KM", 0.2);   // (probe) the land's start, knob units (0.4 / 0.6: a 4 % / 6 % rise)
        static constexpr double MUTE_RV = 2.2e6, MUTE_RM = 100e3;
#else
        static constexpr double MUTE_KM = 0.2, MUTE_RV = 2.2e6, MUTE_RM = 100e3;   // (2026-12-15, topology B) LAUT's mute 2.2M (P11S's largest): on its level wiper, no DC block
#endif
        static double muteShare(double k) { if (k >= MUTE_KM) return 1.0; const double u = 1 - std::max(k, 0.0) / MUTE_KM; return 1 - u * u * u; }
        static double muteTop(double k, double r) { return RE + r * (1 - muteShare(k)); }
        static double muteBottom(double k, double r) { return RE + r * muteShare(k); }
        // the share b (ohms, the wiper to ground) of a divider of total T (both ends' RE in it) into a load Z that gives the ratio g:
        // g b^2 + (Z - g T) b - g T Z = 0 (the same equation as lautShare's, with no source resistance)
        static double legFor(double g, double T, double Z) { const double q = Z - g * T; return g > 0 ? 2 * g * T * Z / (q + std::sqrt(q * q + 4 * g * g * T * Z)) : 0.0; }
        // (2026-12-15, topology B) LAUT's mute module refit with it: below its land its loaded ratio (into the trim's 100k, MUTE_ZB) is
        // what the 10k module (MUTE_RVA) gave into the trim's 10k (MUTE_ZA) behind the follower, each against its own land, so the fade
        // below knob 0.2 is (A)'s (its track's; the 2 ohm ends left out, so the 2.2M track still reaches its end at 0: -121 dB, not -74). The plain cubic share on a 1M track into 100k would have faded 5.4 dB more at 0.1 and 9 dB at 0.05
        static constexpr double MUTE_RVA = 10e3, MUTE_ZA = 10e3, MUTE_ZB = 100e3;
        static double lautMuteShare(double k) {
            if (k >= MUTE_KM) return 1.0;
            auto ratio = [](double t, double b, double z) { const double p = b * z / (b + z); return p / (t + p); };
            const double sh = muteShare(k), gA = ratio(MUTE_RVA * (1 - sh), MUTE_RVA * sh, MUTE_ZA) / ratio(0, MUTE_RVA, MUTE_ZA);   // (A)'s track without its ends: 0 at 0, so the 2.2M track still reaches its end
            const double g = gA * ratio(LAUT_RSER + RE, RE + MUTE_RV, MUTE_ZB);   // LAUT_RSER ahead of its CW lug is part of the divider
            return clampd((legFor(g, LAUT_RSER + MUTE_RV + 2 * RE, MUTE_ZB) - RE) / MUTE_RV, 0, 1);
        }
        static double lautMuteTop(double k) { return RE + MUTE_RV * (1 - lautMuteShare(k)); }
        static double lautMuteBottom(double k) { return RE + MUTE_RV * lautMuteShare(k); }
        // DURCHHANG: the 100k divider's ratio (into an op-amp: unloaded). No switch (v0.5 final, the travel yardstick): the track runs
        // to its CCW end, where the wiper's 2 ohm leaves 2e-5 of the droop; the engine takes exactly 0 as none (the difference: DESIGN,
        // "Sag 0"). law > 0 (UH20_TUNE probes only): (Sag / 10)^law in place of the table
        static double sagFrac(double k, double law = 0) {
            if (k <= 0) return 0.0;
            const double s = law > 0 ? std::pow(clampd(k / 10, 0, 1), law) : sagT()(k);
            return (RE + 100e3 * s) / (100e3 + 2 * RE);
        }
    };
    // (2026-12-16, the design rule 2026-12-09: no MCU and no digital pots ship) ANTRIEB AS BUILT: plain P11-class modules on the Drive
    // knob's shaft, each a specific taper made to the law the firmware ran (hardware/DESIGN.md, "ANTRIEB on plain pots": the tables,
    // tolerances, the matched set and its incoming test; hardware/spice/pots.py is the same laws, read by the netlist):
    //   DRV-P  the Drive pot, a 100k divider (P11S cermet, +/-5 %): the shelf to its CW lug, the wiper through the 47k stopper to the gate,
    //          its CCW lug through RBOT (82k) to the bias; its share below the wiper is levelLaw(d / 10) (the AD5292's floors gone)
    //   DRV-B  the blend's pan, a 10k divider: its CCW lug at BN1 (the clean branch), its CW lug at BN2 (the Drive inverter), the wiper
    //          into BN3; a land joined to the CW lug where the pan's law reaches 1 (knob 6.70 up)
    //   DRV-O  the Drive output pad: the inverter's summing node takes RRFD (1M) from the stage, Rf1 from its output and Rf2 from the
    //          wiper of a 10k divider across its output (CW lug) and the reference (CCW lug); a land joined to the CCW lug below knob
    //          7.13 (+1.25 dB there)
    //   DRV-T  the limiter's threshold: the threshold amp (its + input at Vp) sums Rg to ground, Rf from its output and Rx from the
    //          wiper of a 10k divider across the 9 V reference (its reference lug) and ground: vth = Rf (Vp / Rg + (Vp - Vx) / (Rx + Rth)),
    //          ratiometric to the 18 V supply as the old stage was. It replaces the third gang (AD5292 + 330k) and the MCU's raise /
    //          hold (the AD5292 in the feedback) in one track
    //   BT-AN  the bass trim's module (bassTrimRD, a 1M rheostat), unchanged
    //   PAD-D  the Q2 -> Q3 pad's leg (padLegR): a 2.2M rheostat in series with LAUT's PAD-V (2.2M) and its fixed 3.57k, PAD_R0 across
    // Each module's share is its law read back through its own network, so the nominal amp is the law; at the knob's stops every
    // wiper sits on its termination (or its land). The Drive switch at knob 0.05 and its 85 ms fade are gone (they were controller
    // behaviour): at the knob's 0 the pan's wiper is on its CCW end, 2 ohm of 10k, the Drive branch 74 dB under the clean path.
    struct LogTab {   // a module's resistance at points of its rotation: PCHIP (SciPy's, as KnobTaper) through log(ohms)
        std::vector<double> x, y, d;
        LogTab(std::initializer_list<double> xs, std::initializer_list<double> rs) : x(xs) {
            for (double r : rs) y.push_back(std::log(r));
            const size_t n = x.size(); d.assign(n, 0.0); std::vector<double> h(n - 1), m(n - 1);
            for (size_t k = 0; k + 1 < n; ++k) { h[k] = x[k + 1] - x[k]; m[k] = (y[k + 1] - y[k]) / h[k]; }
            for (size_t k = 1; k + 1 < n; ++k) {
                if (m[k - 1] * m[k] <= 0) continue;
                const double w1 = 2 * h[k] + h[k - 1], w2 = h[k] + 2 * h[k - 1]; d[k] = (w1 + w2) / (w1 / m[k - 1] + w2 / m[k]);
            }
            auto edge = [](double h0, double h1, double m0, double m1) {
                double e = ((2 * h0 + h1) * m0 - h0 * m1) / (h0 + h1);
                if ((e > 0) != (m0 > 0) || e == 0) e = 0; else if ((m0 > 0) != (m1 > 0) && std::fabs(e) > 3 * std::fabs(m0)) e = 3 * m0;
                return e;
            };
            d[0] = edge(h[0], h[1], m[0], m[1]); d[n - 1] = edge(h[n - 2], h[n - 3], m[n - 2], m[n - 3]);
        }
        double operator()(double v) const {
            v = clampd(v, x.front(), x.back()); size_t k = 0; while (k + 2 < x.size() && v > x[k + 1]) ++k;
            const double h = x[k + 1] - x[k], t = (v - x[k]) / h, t2 = t * t, t3 = t2 * t;
            return std::exp((2 * t3 - 3 * t2 + 1) * y[k] + (t3 - 2 * t2 + t) * h * d[k] + (-2 * t3 + 3 * t2) * y[k + 1] + (t3 - t2) * h * d[k + 1]);
        }
    };
    struct AntPots {
        static constexpr double RP = 100e3, RB = 10e3, RB_TOP = 11.3e3, RO = 10e3, RT = 10e3;
        static constexpr double O_RIN = 1e6 + 80.6e3, O_K = 1e6 / O_RIN, O_RF1 = 1.15e6 + 4.78e3, O_RF2 = 1e6 + 866e3 + 13.0e3;   // 0.1 %: 1.879M for Rbot=36.5k, DOP_K=0.5
        static constexpr double T_RF = 100e3, T_RX = 249e3 + 1.24e3, T_RG = 1.21e6 + 143e3;     // 0.1 %, E96 pairs: the ends within 1e-4 dB
        static double tVp() { return VPRE * 15.4e3 / 25.4e3; }   // Vp: 10k / 15.4k from the 18 V supply
        static double tVl() { return LREF; }                    // the reference: the 18 V supply's mid-rail
        // a divider of total R, share s from lug A, RE at each end: the wiper's ratio from lug A and its Thevenin resistance
        static void thev(double s, double R, double& w, double& rth) { const double a = Pots::RE + R * s, b = Pots::RE + R * (1 - s); w = a / (a + b); rth = a * b / (a + b); }
        static double blendRatio(double s, bool land, double R = RB) { const double tot = R + 2 * Pots::RE + RB_TOP; return land ? (R + 2 * Pots::RE) / tot : (Pots::RE + R * s) / tot; }   // RPNM (11.3k) caps DRV-B's CW lug at 0.4696 (BN3's input: no load)
        static double dopGain(double s, bool land, double R = RO) {   // the inverter's gain magnitude; the land: the reference lug through 2 ohm
            double w = 0, rth = Pots::RE; if (!land) thev(s, R, w, rth);
            return 1 / (O_RIN * (1 / O_RF1 + w / (O_RF2 + rth)));
        }
        static double thrV(double s, double R = RT) {   // s: the share from the reference lug to the wiper (Drive 0: s = 1, the wiper at the ground lug)
            double w, rth; thev(1 - s, R, w, rth); return T_RF * (tVp() / T_RG + (tVp() - tVl() * w) / (T_RX + rth));
        }
        // the share s in [0, 1] for which f(s) = t (f monotone: up = increasing)
        template <class F> static double invert(F f, double t, bool up) {
            double a = 0, b = 1, fa = f(a) - t, fb = f(b) - t, x = 0;   // the secant (these networks' ratios are nearly straight)
            for (int it = 0; it < 12 && fb != fa; ++it) { x = clampd(b - fb * (b - a) / (fb - fa), 0, 1); if (std::abs(x - b) < 1e-9) break; a = b; fa = fb; b = x; fb = f(x) - t; }
            return x;
        }
        // PAD-V (LAUT, Volume = rotation) and PAD-D (ANTRIEB, the knob's rotation), tables at 2.5 % of rotation fitted minimax to the pad
        // law padDbLaw (worst 0.451 dB over Volume 5..10 x Drive 0..10, at Volume 6.875 / knob 3.25; the depth read with CLIP-H's 10.004k
        // track across the leg as conv-clip builds it; 0.013 dB at Volume <= 5 through the 4.4M; DESIGN
        // "The pad's V / D leg"). padV: PAD-V's wiper-to-lug resistance (its 2 ohm end in it) plus PAD_RSV, the fixed 3.57k
        // in series with it, PCHIP through the log of that sum: the module ends on its termination at Volume 10 (2 ohm), and is on a land
        // joined to its far lug at Volume <= 5 (the whole track). padD: PAD-D's wiper-to-lug resistance, PCHIP through log ohms: the whole
        // track at the knob's 0, on a land at its near lug from knob 7.5 (2 ohm)
        static constexpr double PAD_RT = 2.2e6, PAD_RSV = 3.57e3, PAD_R0 = 21.3e3 + 52.3, PAD_RH = 10.0e3;   // the modules (P11S), PAD-V's series 3.57k and R0 (0.1 %; its small part 52.3 for C3's fixed 10.0k, was 34.8 for CLIP-H's 10.004k), R3H across (the tables were fitted with CLIP-H's track as the fit read it)
        static const LogTab& padV() {
            static const LogTab t({0, 2.5, 5, 5.25, 5.5, 5.75, 6, 6.25, 6.5, 6.75, 7, 7.25, 7.5, 7.75, 8, 8.25, 8.5, 8.75, 9, 9.25, 9.5, 9.75, 10},
                                  {2.20357e+06, 2.20357e+06, 2.20357e+06, 656770, 168664, 81393.5, 50725.2, 35723.5, 26951.6, 21247, 17267.8,
                                   14350.6, 12131.1, 10393.2, 9001.07, 7865.12, 6924, 6132.06, 5574.37, 5133.02, 4450.7, 3901.7, 3572});
            return t;
        }
        static const LogTab& padD() {
            static const LogTab t({0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3, 3.25, 3.5, 3.75, 4, 4.25, 4.5, 4.75, 5, 5.25, 5.5, 5.75, 6, 6.25, 6.5, 6.75, 7, 7.25, 7.5, 8.75, 10},
                                  {2.2e+06, 236197, 185256, 118220, 83728.3, 63195.8, 49714.8, 40230.1, 33219.5, 27842.1, 23596.5, 20166.2, 17341.3,
                                   14978.1, 12974.3, 11255.7, 9767, 8466.28, 7321.19, 6306.43, 5401.98, 4591.99, 3863.72, 3206.48, 2611.77, 2068.87,
                                   1437.21, 1245.8, 583.413, 583.407, 2, 2, 2});
            return t;
        }
        static double padLegR(double rv, double rd) { return 1 / (1 / PAD_R0 + 1 / (rv + rd)); }   // R3VD: R0 || (3.57k + PAD-V + PAD-D)
    };
    void setParams(const Params& in) {
        Params np = toCircuit(in);
        if (np == tgt) return;
        tgt = np;
        if (!built || snap) { brightPos = np.bright ? 1.0 : 0.0; shiftPos = np.shift ? 1.0 : 0.0; gm1 = np.master; gv1 = np.volume; g1 = np; gliding = false; update(np, false); return; }
        if (!gliding) { gliding = true; gcount = gs; }
    }
    // (v0.5, amp-sanity's knob_lag gate) a test hook: every parameter smoother bypassed (the knob glides, TIEF's and HELL's contact
    // glides, the Drive switch's and the output switch's fades, Clip's gain-gang ramps and the jacks' makeup), so a move lands in the
    // circuit at once; the circuit's own parts (the threshold's and Clip bias's 10k / 1u) stay. The CLI's smooth=0
    void setSnapSmoothing(bool s) { snap = s; }
    // TEST ONLY (the offline renderer's led_sym=1|2; the plug-in never calls it): a symmetric LED string, the counterfactual the sanity
    // suite compares Clip's even-order share against. Everything else (the bias, the laws) stays as built
    void setLedSymmetricForTest(int n) { ledSym = (n == 1 || n == 2) ? n : 0; }
    // TEST ONLY (clip_sym=1): a point-symmetric clipper, the counterfactual ruled: one LED each way (kept through c0) AND the bias DAC at 0 V
    // (the laws, holds and makeups stay as built)
    void setClipSymmetricForTest(bool on) { ledSym = on ? 1 : 0; biasZeroTest = on; }
    // (TEST ONLY, the suite's clip_ceiling, 2026-12-06) the LEDs' drive offset at Clip 10 over the drive law, in dB, in place of the shipped
    // LED_OFF_DB (NaN: the shipped one). Never a plug-in parameter
    void setClipCapForTest(double db) { clipCapTestDb = db; }
    // (TEST ONLY, the suite's strings-idle gate, 2026-12-13) clip_strings=0: Clip's diode strings lifted out (no current through Rs), so
    // the suite can tell what the strings do from what the rails and the gangs do. Never a plug-in parameter
    void setClipStringsForTest(bool on) { stringsOffTest = !on; }
    bool stringsOffTest = false;
    double clipCapTestDb = std::numeric_limits<double>::quiet_NaN();
    // (v0.5, the option A) the shipped constant offset of the LEDs' drive over the drive law (dB; set from the constant-drive grid)
    static constexpr double LED_OFF_DB = 0.0;
    int ledSym = 0; bool biasZeroTest = false;
    // (2026-12-03, amp-sanity's guard report) how often the guards acted since prepare(): inputs sanitized (non-finite or past 1e3)
    // and divergence resets; the CLI prints it, and the suite FAILs any trip outside its NaN-recovery check
    int guardTrips() const { return sanTrips + guard.resets(); }
    // (2026-12-24) solves that ran out of steps since the engine was made: none, ever. The CLI ends a run that has any with an error; the
    // plug-in plays on (the pair holds its last sample, a bracketed solve its last iterate, inside the bracket)
    int unsolved() const { return missed + ltp.unsolved + led.unsolved + q1.unsolved + qd.unsolved + q2.unsolved + q3.unsolved + gc1.unsolved + gcD.unsolved + gc2.unsolved + gc3.unsolved + gcL.unsolved; }
    int missed = 0;   // the LM3886 copy's and the limiter's
    // (memory_check.py) the Drive limiter's gain reduction now against its rest (dB), and the share of the signal that comes through it (the blend's dw)
    double limiterReductionDb() const {
        auto g = [&](double vc) { double gm, gds; jk::J201::idd(0.5 * vc, 1e-3, gm, gds); return 1 / lp.Ra + 1 / lp.Rb + gds + 0.5 * gm; };
        return 20 * std::log10(g(lVc) / g(clampd(lp.K * (0 - lVthS) - lp.Voff, lp.VcMin, lp.VcMax)));
    }
    double limiterShare() const { return dw; }
    int sanTrips = 0;
    bool snap = false;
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
        { const double in0 = in; in = rootstock::dsp::sanitize(in, 1e3); if (!(in == in0)) ++sanTrips; }   // (round 5) a NaN or Inf from the host would poison every filter state: silence instead
        // the input calibration and the output trim follow their settings per sample (10 ms), so a jump does not step or zipper
        ivs1 += (p.inputVolts - ivs1) * kgain; gcur1 += (gout - gcur1) * kgain; ivs += (ivs1 - ivs) * kgain; gcur += (gcur1 - gcur) * kgain;   // two poles (no corner at the start)
        const double xin = in * ivs;
        UH20_LAP(0);
        double ydec;
        if (!firOn) ydec = inner(xin);
        else { double a, b; fir.up(xin, a, b); const double e = inner(a), o = inner(b); ydec = fir.down(e, o); }   // (v0.5) under 32 kHz
        UH20_LAP(13);
        // should anything inside ever diverge (non-finite, or past any voltage the circuit can make for 64 samples), start again from rest
        // (v0.5 final, NaN poisoning) the output gain's own state is checked too: a NaN there would pass the guard and reach the host
        return guard.check(jk::fin(gcur) && springRev.finite() ? ydec : jk::kNaN, [this] { reset(); }) * gcur;
    }
    // one sample at the cascades' input rate (the host rate, or twice it behind the FIR stage) through the circuit at the inner rate
    inline double inner(double x) {
        double hi[rootstock::dsp::kMaxOversampling]; mainUp.process(x, hi);
        UH20_LAP(1);
        if (OS2 == 1) ampRun(hi, OS1);
        else for (int k = 0; k < OS1; ++k) { double h2[rootstock::dsp::kMaxOversampling]; inUp.process(hi[k], h2); ampRun(h2, OS2); hi[k] = inDn.process(h2); }
        UH20_LAP(12);
        return mainDn.process(hi);
    }
    // (v0.5) the latency the engine reports to the host: the FIR stage's whole 38 host samples each way under 32 kHz (the IIR
    // half-bands' own fraction of a millisecond is not reported, as in every version)
    static constexpr double kFirBelow = 32000;
    int latencySamples() const { return firOn ? 2 * fir.delay() : 0; }
    FirHalfband fir; bool firOn = false;
    rev::SpringReverb springRev;
    double ivs = 1.6, gcur = 1, kgain = 1, ivs1 = 1.6, gcur1 = 1;
    double gm1 = 7.8, gv1 = 5;   // the two-pole glides' first stage (SUMME, LAUT)
    bool masterFine = false; static constexpr double MASTER_FINE = 1.0;

    // (v0.5 final, amp-sanity's walks at low host rates) under 32 kHz the circuit is rebuilt every sample while a knob glides: at 16 kHz
    // 8 samples stepped the glide every 0.5 ms, a 2 kHz zipper whose harmonics landed in the 4-8 kHz band (+12 / +17 dB of HF share
    // after Presence and Master jumps); from 32 kHz up every GS samples, as before
    int gs = 8;
#ifndef UH20_GS
#define UH20_GS 1
#endif
    // glide: host samples between rebuilds. (v0.5 final, the review's tone-jump clicks) every host sample: rebuilt every 8, a glide was a
    // staircase at the host rate / 8 (6 kHz at 48 kHz), whose steps put images of the playing at 6 and 12 kHz (Presence 10 -> 0 at clean:
    // an HF burst 51 dB under the note, 80 at every sample); the rebuilds cost under 1% of the engine's time while a knob moves
    static constexpr int GS = UH20_GS;
    static constexpr double GLIDE_TAU = 0.010;  // glide: time constant (s)
    static constexpr double GLIDE_EPS = 1e-6;   // (v0.5 final) a glide snaps to its target within this (knob units; it was 1e-3)
#if UH20_TUNE
    static inline const double DRIVE_TAU = std::getenv("DTAU") ? std::atof(std::getenv("DTAU")) : 0.010;
#else
    static constexpr double DRIVE_TAU = 0.010;
#endif
    static constexpr double BRIGHT_TAU = 0.040; // the bright switch's contact: a slower glide (a 10 ms one left an HF burst 44 dB under the note)
    Params tgt = toCircuit(Params{}), g1 = toCircuit(Params{}); bool gliding = false; int gcount = 0;   // g1: the two-pole glides' first stage
    double brightPos = 0;   // the bright switch's contact, 0 open .. 1 closed (glided)
    double shiftPos = 0;    // TIEF's contact on the depth network, 0 shorted .. 1 open (glided like Bright's)
    double BRIGHT_C = 390e-12, BRIGHT_R = 33e3;   // HELL: 390 pF in series with 33k (v0.4.1: 1 nF alone, +7 dB of level at low Volume)
    int ofade = 0, OFADE = 1;   // the output switch's crossfade (samples left, length)
    void glideStep() {
        const double a = 1 - std::exp(-gs / (GLIDE_TAU * srate));
        Params c = tgt;   // the switches and calibrations at once
        // (v0.5 final, the review's walks) the first stage snaps to its target within GLIDE_EPS; the second stage follows the first and
        // snaps only once the first has arrived: snapping to the first stage within 1e-3 (as before) collapsed the two poles into one
        // (the second stage never trailed the first by 1e-3), so every glide started with a corner after all, and a 0.01 move at Volume
        // 0.05, where the law's relative slope is steep, put an HF spike 15 dB over the playing's (44.1 kHz walk 2)
        auto mv = [&](double cur, double t) { const double v = cur + (t - cur) * a; return std::abs(t - v) < GLIDE_EPS ? t : v; };
        auto mv2 = [&](double cur, double s1, double t) { const double v = cur + (s1 - cur) * a; return s1 == t && std::abs(t - v) < GLIDE_EPS ? t : v; };
        // (v0.5 final, the review's tone-jump clicks) every continuous knob glides through two poles (critically damped), as SUMME and
        // LAUT did already: a one-pole glide starts at its full slope, and that corner in the level and the tone, on a ringing chord, is a
        // click (Middle 10 -> 0 at clean: an HF burst 51 dB under the note; the output trim's 6 dB step alone: 70 dB under it)
        g1.treble = mv(g1.treble, tgt.treble); g1.middle = mv(g1.middle, tgt.middle); g1.bass = mv(g1.bass, tgt.bass);
        g1.presence = mv(g1.presence, tgt.presence); g1.clip = mv(g1.clip, tgt.clip); g1.sag = mv(g1.sag, tgt.sag); g1.reverb = mv(g1.reverb, tgt.reverb);
        c.treble = mv2(p.treble, g1.treble, tgt.treble); c.middle = mv2(p.middle, g1.middle, tgt.middle); c.bass = mv2(p.bass, g1.bass, tgt.bass);
        c.presence = mv2(p.presence, g1.presence, tgt.presence); c.clip = mv2(p.clip, g1.clip, tgt.clip); c.sag = mv2(p.sag, g1.sag, tgt.sag); c.reverb = mv2(p.reverb, g1.reverb, tgt.reverb);
        // (v0.5 final, amp-sanity's walk HF share) SUMME and LAUT glide through two poles (critically damped: no initial velocity). Their
        // level law is 0 at 0, so a one-pole glide out of 0 crossed the law's steep start (0 to -40 dB) in a quarter of a millisecond: from
        // Master 0 the level came up within about 1 ms, where from 0.3 it glided over about 11 ms (+43 dB of HF share, 44.1 kHz walk 2)
        if (!masterFine) { gm1 = mv(gm1, tgt.master); c.master = mv2(p.master, gm1, tgt.master); } else c.master = p.master;
        gv1 = mv(gv1, tgt.volume); c.volume = mv2(p.volume, gv1, tgt.volume);
        // (v0.5 final, the review) Drive always glides, across its switch too (it switches in at the first step, with almost none of the
        // blend), and slower than the other knobs (DRIVE_TAU): jumping across the switch
        // to Drive 10 at once started the stage from its reset at full gain, and the burst got through the fade (crunch, Drive 0 -> 10:
        // -30 dBFS above 3 kHz, 8.5x the note's largest step)
        { const double ad = 1 - std::exp(-gs / (DRIVE_TAU * srate));
          auto md = [&](double cur, double t) { const double v = cur + (t - cur) * ad; return std::abs(t - v) < GLIDE_EPS ? t : v; };
          auto md2 = [&](double cur, double s1, double t) { const double v = cur + (s1 - cur) * ad; return s1 == t && std::abs(t - v) < GLIDE_EPS ? t : v; };
          g1.drive = md(g1.drive, tgt.drive); c.drive = md2(p.drive, g1.drive, tgt.drive); }
        { const double ab = 1 - std::exp(-gs / (BRIGHT_TAU * srate)), bt = tgt.bright ? 1.0 : 0.0, nb = brightPos + (bt - brightPos) * ab; brightPos = std::abs(bt - nb) < GLIDE_EPS ? bt : nb; }
        { const double ab = 1 - std::exp(-gs / (BRIGHT_TAU * srate)), st = tgt.shift ? 1.0 : 0.0, ns = shiftPos + (st - shiftPos) * ab; shiftPos = std::abs(st - ns) < GLIDE_EPS ? st : ns; }
        update(c, false);
        if (c == tgt && gm1 == tgt.master && gv1 == tgt.volume && g1.treble == tgt.treble && g1.middle == tgt.middle && g1.bass == tgt.bass && g1.presence == tgt.presence
            && g1.clip == tgt.clip && g1.sag == tgt.sag && g1.reverb == tgt.reverb && g1.drive == tgt.drive && brightPos == (tgt.bright ? 1.0 : 0.0) && shiftPos == (tgt.shift ? 1.0 : 0.0)) gliding = false;
    }

    // (v0.5) a digital pot's rheostat as built (Presence gang A, the AD5293s): the MCU aims at sqrt(R^2 + Rw^2), Rw its wiper. The tone
    // and Sag pots are plain pot modules since 2026-12-13 (Pots)
#if UH20_STOCK_TAPERS
    static constexpr double toneWiper(double) { return 1e-3; }   // the stock stack's mechanical pots: no wiper resistance (a milliohm: the node stays)
    static double rheoAsBuilt(double r, double) { return std::max(r, 1.0); }
#else
    static constexpr double toneWiper(double rw) { return rw; }
    static double rheoAsBuilt(double r, double rw) { return std::sqrt(r * r + rw * rw); }
#endif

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
    // (power05) the reference's fast start (hardware/DESIGN.md "Power-up, mains loss and speaker DC"): a J177 from drain 2's buffer
    // (through 1k) to ref holds ref at drain 2 until the protection's timing node lifts its gate, about 1.1 s after power-up. At rest it
    // is off (gate 20.038 V, ref 9.44 V: 10.598 V of reverse bias), and what stays in the circuit is its gate-source junction, ref to the
    // gate, which the 10M to the timing node holds at AC ground at the reference's own frequencies: SW_CGS, the MMBFJ177's card
    // (rhythm.py / supply.py: 17.4 pF at 0 V, M 0.4, PB 0.6) at that bias, in parallel with the 1 uF. (Its gate-drain junction sits on
    // the buffer's output, and the gate's own swing through it reaches ref at 0.3-1.2 uV rms, -114 to -122 dB re the speaker, at the
    // hottest settings: ngspice, the netlist with and without the switch, DESIGN.md; its leakage moves ref +54 uV, the speaker -1 uV.)
    // The power-up sequence itself (the fast start, the LM3886's mute, the speaker switch) is not in the engine, which starts at the
    // circuit's steady state; nor is the closed speaker switch (two IRLB4030s, 7.1 mOhm typical, 13.3 mOhm max hot, after the jacks' tap
    // and outside the feedback, in series with the speaker's 6.4 ohm: -0.010 to -0.018 dB).
    static constexpr double SW_CGS = 17.4e-12 / 3.224051;   // 17.4 pF / (1 + 10.598 / 0.6)^0.4 = 5.397 pF (gate 20.038 V, ref 9.440 V; power05 follow-up, the switch's LED driver; 20.015 V with the G9EB's)
    static constexpr double DIFF_R1 = 5.6e3, DIFF_R2 = 7.87e3, REF_R = 10e6, REF_C = 1e-6 + SW_CGS;
#if UH20_REFCM
    // (pairdc round 4) the reference is the drains' common mode: 2.2M from each drain into 0.1 uF (0.11 s), buffered as before, so it
    // follows the pair's common mode (supply, Sag's regulators, warm-up) instead of lagging drain 1 by 10 s, and the fast start (its
    // J177, SW_CGS) is gone. Trapezoidal, as jk::Network: ref = rS + rD (d1 + d2) this sample, exact in the LM3886's error term; each
    // drain's 2.2M load takes the other drain at its last sample (a cross-conductance of rD / R, 3e-12 S, left a sample behind).
    struct RefCM {
        static constexpr double R = 2.2e6, C = 0.1e-6;
        double gc = 0, hist = 0, v = 0;
        void build(double fs) { gc = 2 * C * fs; }
        void initDC(double d1, double d2) { v = 0.5 * (d1 + d2); hist = gc * v; }
        double rD() const { return (1 / R) / (2 / R + gc); }
        double rS() const { return hist / (2 / R + gc); }
        void process(double d1, double d2) { v = rS() + rD() * (d1 + d2); hist = 2 * gc * v - hist; }
    } dref;
#else
    jk::Network<1> dref;   // drain 1 -> 10M -> ref (1 uF, and the fast start's J177 off)
#endif
    // (L) (2026-12-16, scratch) the loop closed at op-amp level: the difference amplifier is an OPA2197 half on the +18 / -15 V pair,
    // gain DIFF_R2 / DIFF_R1 = 7.87k / 5.6k, so its output (the tap) is s = 0.2851 of the old speaker voltage; the feedback network is
    // refitted to that level (RNF 28.0k, TIEF 20.5k || 33n, RFB 5.23k, CFB 1.33u, CFBT 1.568u, RPRS 49.9; CPR and the module as built).
    // After it: RKA 1.00k / RKB 34.8k into the Sallen-Key (unity gain, the other half: CK1, CK2 0.33 uF film, RK1 16.5k to its output,
    // RK2 34.0k to ground; the divider's 972 ohm Thevenin in its input leg), then the LM3886 at 1 + RLF 2.74k / RLG 1.24k = 3.21 (RLG
    // through CLG 100 uF). Overall from the old speaker voltage -1.331 dB.
    static constexpr double L_RFB = 5.23e3, L_RPRS = 49.9;
    // (2026-12-16, R1) the LM3886 at 1 + RLF 2.74k / RLG 1.24k = 3.21 through the band, so the divider is RKA 1.00k / RKB 34.8k (ratio x
    // gain within 0.002 dB of the 4.02k / 1.27k at 13 it replaces; its Thevenin 972 ohm, the Sallen-Key's 20.1 Hz unchanged), and its
    // noise gain rises above the band through Rc 820 + Cc 5.6n between its inputs (rhythm.py's l_chain; TI SNOA486B, input lead-lag).
    // (2026-12-26) RLP (2.7k in series with the + input, the sheet's RB) and Rc 634 / Cc 8.2n between the inputs are modelled: the chip's finite
    // loop gain leaves a voltage across them, and without them the engine was 0.12 dB under the netlist at 16 kHz (0.04 at 10 kHz), more when it clips
    static constexpr double A_RKA = 1.00e3, A_RKB = 34.8e3, A_RLF = 2.74e3, A_RLG = 1.24e3, A_SKC = 0.33e-6, A_SKR1 = 16.5e3, A_SKR2 = 34.0e3, A_CLG = 100e-6, A_RLP = 2.7e3, A_RNC = 634, A_CNC = 8.2e-9;
    static constexpr double A_DIV = A_RKB / (A_RKA + A_RKB), A_RTH = A_RKA * A_RKB / (A_RKA + A_RKB), A_NG = 1 + A_RLF / A_RLG;
    static constexpr double OPL_GBW = 10e6, OPL_SR = 20e6, OPL_LO = -14.98, OPL_HI = 17.98, OPL_K = 0.25;   // the OPA2197 (rhythm.OPA), its +18 / -15 V limits
    static constexpr double LMP_GBW = 8e6, LMP_SR = 19e6, LMP_W = 1e9;
    // (2026-12-17, the ngrun singular audit) each macro's open-loop DC gain, the netlist's (hardware/spice/aol.py: the sheet's typical
    // at RL 2k): OPA2197 134 dB (TI SBOS737C p. 7), LM3886 115 dB (TI SNAS091C p. 4); the integrators leak at 2 pi GBW / a0
    static constexpr double A0_OPA2197 = 5011872.336272722, A0_LM3886 = 562341.3251903491;
    double vtap = 0, skb0 = 1, skb1 = 0, skb2 = 0, ska1 = 0, ska2 = 0, sks1 = 0, sks2 = 0, lmx = 0, lmc = 0, lmx1 = 0, lmx2 = 0, lmn = 0, lmi = 0;   // (lmx1, lmx2: the integrator's last samples, for the start; lmn, lmi: Cc's voltage and current)
    // the Sallen-Key from the divider's Thevenin (A_DIV v, A_RTH): s^2 C1 C2 R1 R2 / (s^2 C1 C2 R1 (R2 + Rth) + s (C1 R1 + C2 R1 + C1 Rth) + 1)
    static void skPoly(double b[3], double a[3]) {
        const double C = A_SKC; b[0] = C * C * A_SKR1 * A_SKR2; b[1] = b[2] = 0; a[0] = C * C * A_SKR1 * (A_SKR2 + A_RTH); a[1] = C * A_SKR1 + C * A_SKR1 + C * A_RTH; a[2] = 1;
    }
    inline double lmPost(double u) {
        if (!(jk::fin(u) && jk::fin(lmx) && jk::fin(lmc) && jk::fin(lmn))) { lmx = lmx1 = lmx2 = lmc = lmn = jk::kNaN; return jk::kNaN; }   // (2026-12-23) as opRail
        const double lo = -(vnegR - DROP), hi = vposR - DROP, k = LMK;
        auto rail = [&](double v, double& d) {
            if (v > hi - k) { const double e = std::exp(-(v - (hi - k)) / k); d = e; return hi - k * e; }
            if (v < lo + k) { const double e = std::exp((v - (lo + k)) / k); d = e; return lo + k * e; }
            d = 1; return v;
        };
        double d;
        const double T = ltp.lm.T, ac = T / (A_CLG * (A_RLF + A_RLG)), ic = 1 / (1 + ac), kg = A_RLG / (A_RLF + A_RLG), kc = A_RLF / (A_RLF + A_RLG);
        const double bm = kg + kc * ac * ic, cm = kc * lmc * ic;
        if (!UH20_LM_MACRO) { const double vo = rail((u - cm) / bm, d); lmc = (lmc + ac * vo) * ic; return vo; }
        // between the inputs: w = u less the feedback network's open-circuit voltage; Rc + Cc draw i = (w - vE) gn through RLP and the network's own
        // resistance bm RLF, and the chip sees w - i (RLP + bm RLF). Cc by the trapezoidal rule, vE its voltage less this sample's current
        const double hn = 0.5 * T / A_CNC, rn = A_RLP + bm * A_RLF, gn = 1 / (rn + A_RNC + hn), an = rn * gn, vE = lmn + hn * lmi, un = (u - cm) * (1 - an) + an * vE, bn = bm * (1 - an);
        const double ta = 2 * kPi * LMP_GBW / LMP_SR, tS = T * LMP_SR, tW = T * LMP_W, tL = T * 2 * kPi * LMP_GBW / A0_LM3886;
        double xl = lo - 2, xh = hi + 2, x = std::clamp(3 * (lmx - lmx1) + lmx2, xl, xh);   // (2026-12-24, speed) from the quadratic extrapolation
        for (int it = 0; it < 80; ++it) {
            const double vo = rail(x, d), th = jk::LongTailPair::tanhExact(ta * (un - bn * vo));
            const double F = x - lmx - tS * th + tW * (x - vo) + tL * x, dF = 1 + tS * ta * (1 - th * th) * d * bn + tW * (1 - d) + tL;
            if (F > 0) xh = x; else xl = x;
            double xn = x - F / dF;
            // (2026-12-24, speed) the error left after a Newton step s is |F''| s^2 / (2 F') to first order: off the knees F'' is the tanh's,
            // under 2 tS (ta bn)^2 (|th| + ta bn |s|), and a step it puts within 1e-10 V of the root is final (at an edge of the bracket too).
            // On a knee, as before
            const double sn = std::abs(xn - x), q = ta * bn;
            const bool lin = d == 1 && xn <= hi - k && xn >= lo + k && tS * q * q * (std::abs(th) + q * sn) * sn * sn < 1e-10 * dF;
            if (!lin && !(xn > xl && xn < xh)) xn = 0.5 * (xl + xh);
            const double st = std::abs(xn - x);
            const bool done = lin || st < 1e-11 || xh - xl < 1e-11; x = xn;
            if (done) break;
            if (it == 79) ++missed;
        }
        lmx2 = lmx1; lmx1 = lmx; lmx = x; const double vo = rail(x, d), in = (u - cm - bm * vo - vE) * gn; lmn = vE + hn * in; lmi = in; lmc = (lmc + ac * (vo + in * A_RLF)) * ic; return vo;
    }
    static constexpr double KREC = 1.0 / 20;   // speaker output to the cab simulator's input (19.1k/1k divider)
    // The output's calibration, not a part of the circuit: the plug-in reads the REC or AMP jack as an interface would, 2.4 V peak
    // = 0 dBFS (the output's counterpart of the input's 1.6 V, Params::inputVolts). The REC jack's ceiling, the LM3886 clipping
    // through the divider and the cab simulator, is about 2.3 V, so the hottest settings peak just under 0 dBFS and the studio clean
    // about 7.5 dB under it (hardware/DESIGN.md, v0.4.1). Applied at the very end, with the output trim.
    static constexpr double VFS = 2.4;
#ifndef UH20_DEEP_R
#define UH20_DEEP_R 20.5e3   // (L) refitted at the tap's level (s = 0.2851)
#endif
#ifndef UH20_DEEP_C
#define UH20_DEEP_C 33e-9   // (L) refitted
#endif
    static constexpr double DEEP_R = UH20_DEEP_R, DEEP_C = UH20_DEEP_C;
#ifndef UH20_TIEF_C
#define UH20_TIEF_C 1.568e-6   // (L) refitted: 1.5u + 68n (KEMET R82 is E6)
#endif
    static constexpr double TIEF_BLEED = 100e3;   // (v0.5) the bleed across TIEF's contact in the 22u's ground leg at Q1's source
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
    // (0.5.0) Q2's and Q3's gates return to their calibration trimmers' nodes, not to ground: 2.49k beside 57.6k and the trimmer's 25k, with
    // 10 uF at Q2 and 100 uF at Q3. A gate that conducts charges that capacitor too, and it takes 24 ms and 0.24 s to come back. vt2, vt3:
    // the two nodes' voltages about their rest (1 / R3's bottom leg is gPad); integrated with this sample's gate voltage
    static constexpr double TQ_R = 1 / (1 / 2490.0 + 1 / 82600.0), TQ2_C = 10e-6, TQ3_C = 100e-6, Q2_RG = 100e3;
    double vt2 = 0, vt3 = 0, gPad = 0, kt2 = 0, kt3 = 0;
    // (0.5.0) every preamp stage and both of the pair's rails run through 100 ohm into 220 uF (22 ms): Q1 with the Drive stage and the
    // limiter's rest divider, Q2, Q3, the pair's plus and minus. dp1 .. dpn: what each 100 ohm drops, at rest and as the current moves
    static constexpr double DD_R = 100, RLMR = 118.2e3;
    double dp1 = 0, dp2 = 0, dp3 = 0, dpp = 0, dpn = 0, kdd = 0;
    double iDd1() const { return (q1.Vdd - q1.vd) / q1.Rd + (qd.Vdd - qd.vd) / qd.Rd + q1.Vdd / RLMR; }
    void settleStages() {   // the operating point with its supply filters: each supply at what its own current leaves it
        dp1 = dp2 = dp3 = dpp = dpn = 0;
        for (int it = 0; it < 12; ++it) {
            q1.Vdd = qd.Vdd = VPRE - dp1; q2.Vdd = VPRE - dp2; q3.Vdd = VPRE - dp3; ltp.Vp = LTP_V - dpp; ltp.Vn = -LTP_V + dpn;
            q1.settle(); qd.settle(); q2.settle(); q3.settle(); ltp.settle();
            dp1 = DD_R * iDd1(); dp2 = DD_R * (q2.Vdd - q2.vd) / q2.Rd; dp3 = DD_R * (q3.Vdd - q3.vd) / q3.Rd;
            dpp = DD_R * (2 * ltp.Vp - ltp.d1 - ltp.d2) / ltp.Rd; dpn = DD_R * (ltp.vt - ltp.Vn) / ltp.Rt;
        }
    }
    double ig3 = 0, igL = 0;   // Q3's and the pair's first gate's currents (junction and capacitances), injected back into their gate networks
    // (v0.5, the onset fold) the input: the jack's 1.8M bleeder (RJK, netlist and BOM only: an ideal source holds the node), a 47 nF
    // film capacitor (CIN0) into the input follower's 2.2M (1.5 Hz, -0.03 dB at 20 Hz; the hardware's input is AC-coupled, so a DC
    // offset on the input stops at the capacitor, where nothing conducts), the follower (an OPA1655 on +/-15 V), then Q1's gate through
    // the 100R stopper, DC-coupled. Until v0.5 the 100 nF fed the gate itself through the 1k with a 1M leak there, and a gate driven into
    // conduction charged it (the onset fold; see amp()). The plug-in reads input 1 (the left channel of a stereo input), as Hanwell
    // and Rindu do
    static constexpr double CIN0 = 47e-9, IN_R = 2.2e6, IN_STOP = 100;   // (v0.5) the jack's film capacitor; Q1's gate stopper from the input follower (100R, not
    // 1k: driven from an op-amp it only limits the gate's conduction current, 0.56 mA at +12 dB over the Red Rocks riff's hardest pick, and its 4 nV/rtHz at 1k
    // was as much hiss as the op-amp's; the hot pick reads within 0.02 dB of 1k in ngspice)
    jk::Network<3> rN0;   // input -> 47n -> the input follower's 2.2M
    jk::GateClamp gc1, gcD, gc2, gc3, gcL;   // the gates' clamps (early-out biases from jk::gateOff, per knob move)
    jk::DiodeStringSolver led;
    Params p = toCircuit(Params{});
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
    // (2026-12-17) C3: CLIP AT Q3 AS SERIES FEEDBACK (hardware/DESIGN "Clip at Q3: series feedback (C3)", form B; rhythm.py c3_stage).
    // Q3's drain, AC-coupled (CK3I 220u into RK3I 9.98k), through an inverter at -RK3F / RK3I = -1.47k / 9.98k (w); Clip's 10k module
    // straight across w, its wiper (2.2k, 330 pF: a pole above 100 kHz, not modelled) through a follower to CS3's bottom, so the source
    // sees v_cm = -beta (v_d - m), beta = GI (RE + RMOD p) / (2 RE + RMOD), and Q3's gain falls by F = 1 + G0 beta (solved with the stage,
    // delay-free: JStage::fbK / fbC). The summer gives it back exactly: k3sumo = -RF (w / R1 + i2), i2 the current of v_cm through R2 +
    // C2 (the replica of CS3's network), s = RF GI / R1 = 1/2; MK gives the x2 back (R108). The hold is F (no pad hold, no makeup)
    static constexpr double C3_RINV = 9.98e3, C3_RINF = 1.47e3, C3_CINV = 220e-6, C3_R1 = 1.47e3, C3_RF = 4.99e3, C3_R2 = 258.0,
        C3_C2 = 68e-6, C3_G0 = 38.45, C3_RMOD = 10e3, C3_RE = 2.0, C3_RS = 0.1;   // C3_RS: the follower's closed-loop output (an ideal source but for the solve)
    static constexpr double C3_GI = C3_RINF / C3_RINV;
    double c3Beta = 0, c3m = 0, c3kInv = 0, c3vC2 = 0, c3i2 = 0, c3g2 = 1;   // beta; the inverter's coupling (its input's DC); its rate; the summer's R2 / C2 state
    jk::LongTailPair ltp;
    jk::Network<13> rN1;  // Q1 drain's follower -> 6.8k -> 470 -> A -> Mark III stack -> LAUT (bright) -> its mute -> the bass trim -> Q2's gate (100k)
    jk::Network<3> rN2;
    // (round 8, 2026-11-29) the MCU sets a digital pot from LAUT and ANTRIEB (the Volume pot's and the Drive pot's second gangs, read by
    // its ADC): the Q2 -> Q3 pad's bottom leg, 1k plus a 100k digital pot, resting at 5.8k (6.8k: the pad as before, so the clean
    // defaults and the puzzle are untouched at ANTRIEB <= 5). ANTRIEB's term eases in over the first half unit past 5 (quadratic: C1),
    // rises linearly to the lead at ANTRIEB 8, then eases into a falling slope that offsets most of the Drive pot's own 4 dB per unit.
    // With the Drive stage in, Volume above 5 takes the pad below its rest by PAD_STACK dB per unit (fading in over ANTRIEB 0..PAD_DF):
    // stacked, the Drive stage's gain and the Volume pot's would otherwise multiply (Drive 10 + Volume 10: between-note hiss 5.5 dB under
    // the playing; now about -24, as v0.4.1's -23). (round 8d: the crunch reference is the Studio Pre itself, TONEX
    // 'Full 20s', which the circuit meets at Volume 7.5 / Master 7.5 with the pad at rest (THD within 2 dB at -36..-6 dBFS, compression
    // within 0.7 dB), so Volume has no pad term of its own any more: round 8's Volume term was for a JTM45 crunch, now withdrawn)
    // (2026-12-15, topology B: no controller, no digital pots, no follower) the trim's r is two specific-taper 1M rheostat modules (see
    // bassTrimRV, bassTrimRD), unscaled, into Q2's 100k gate leak; since 2026-12-26 each module behind its own capacitor: 15n || (205n + rv) || (68n + rd)
    static constexpr double BT_CA = 15e-9, BT_CB = 205e-9, BT_CD = 68e-9;
#if UH20_TUNE
    static inline double DW_K = std::getenv("DWK") ? std::atof(std::getenv("DWK")) : 2.5;
#else
    static constexpr double DW_K = 2.5;
#endif   // the crunch's bass trim (see rN1)
    // (v0.5 final, knobs clearly audible) the BASS SHELF: an op-amp half with two pot elements on TIEFEN's shaft (2026-12-13: two
    // specific-taper modules, each with a conductive land over its idle half: Pots::shelfRb / shelfRc), a non-inverting
    // stage of gain G0 = 1 + Rf / Rg (then 1 / G0 again) whose feedback legs each have a pot element bypassed by a capacitor: the boost pot
    // (Rb, with Cb) in series with Rf, the cut pot (Rc, with Cc) in series with Rg. At the reference Bass both are on their lands and the stage is flat;
    // above it Rb lifts the lows (up to (Rg + Rf + Rb) / (Rg + Rf)), below it Rc lowers them (down to about Rg / (Rg + Rf)). BS_POS: where
    // it sits, 1 = (a) the Volume wiper's follower (ahead of Q2; 2026-12-15: gone with the follower), 2 = (c) after Q3's follower (ahead of Master), 0 = none
#if UH20_TUNE
#define UH20_ENVB(n, d) (std::getenv(n) ? std::atof(std::getenv(n)) : (d))
    static inline const int BS_POS = [] { const int v = (int)UH20_ENVB("BSPOS", 2);   // (2026-12-15) position (a) needs the Volume wiper's follower, gone in topology B
        if (v == 1) { std::fprintf(stderr, "UH20_TUNE: BSPOS=1 needs the trim follower, which topology B removed\n"); std::abort(); } return v; }();
    static inline const double BS_RF = UH20_ENVB("BSRF", 15e3), BS_RG = UH20_ENVB("BSRG", 10e3), BS_CB = UH20_ENVB("BSCB", 15e-9), BS_CC = UH20_ENVB("BSCC", 22e-9),
        BS_BMAX = UH20_ENVB("BSBMAX", 21.5e3), BS_CMAX = UH20_ENVB("BSCMAX", 50e3), BS_BP = UH20_ENVB("BSBP", 1.5), BS_CP = UH20_ENVB("BSCP", 2.0), BS_REF = UH20_ENVB("BSREF", 5.1);
#undef UH20_ENVB
#else
    static constexpr int BS_POS = 2;   // (both placements measured; (c) chosen, see DESIGN "Bass")
    static constexpr double BS_RF = 15e3, BS_RG = 10e3, BS_CB = 15e-9, BS_CC = 22e-9, BS_BMAX = 21.5e3, BS_CMAX = 50e3, BS_BP = 1.5, BS_CP = 2.0, BS_REF = 5.1;   // (v0.5 final) flat at the default Bass, 5.1; (2026-12-13) the boost u^1.5 (was u): the loudness cliff at clean, Master 3, Bass 4.5-5.5
#endif
    // (v0.5 final, the review's tone-jump clicks) with a linear boost law the cut element's law starts with a linear term, bsCA(): near the reference
    // both elements are small and the shelf is a plain gain there (its corner far above the band), 1 + Rb / (Rg + Rf) on the boost side
    // and 1 - Rc Rf / ((Rg + Rf) Rg) on the cut side; on Rc = CMAX v^2 alone its slope along the knob fell from 0.176 per unit to 0 at
    // the reference, and a glide across it put that kink into the level (Bass 7 -> 3 at clean: an HF burst 73 dB under the note, 11 dB
    // over either setting's own). bsCA() matches the two slopes there (C1 at the reference)
    static double bsCA() { return BS_BP != 1.0 ? 0.0 : (BS_BMAX / (BS_RG + BS_RF) / (10 - BS_REF)) / (BS_RF / ((BS_RG + BS_RF) * BS_RG) * BS_CMAX / BS_REF); }   // (a boost law with zero slope at the reference: the cut's linear term off too, C1 at 0)
    // (2026-12-13) the boost law u^1.5 (BS_BP): with Rb = BMAX u (and the cut's linear term matched to it, bsCA()) both elements left
    // the reference at their full slope, and the level at clean, Master 3 moved most per unit there (amp-sanity cliffs, Bass 4.5-5.5);
    // on u^1.5 both leave their lands with zero slope (bsCA() is 0: the cut is CMAX v^2) and the level is still C1 through the reference
    static void bassShelfCoef(double bass, double* c) {   // the shelf's H = G / G0 = (c0 + c1 s) / (c2 + c3 s) for this Bass
        // as built (Pots): the active element and, in the other leg, the idle one on its land (its end resistance RE: its capacitor
        // bypasses it only above 3 MHz, so it is a plain resistance in series with Rf or Rg). With RE = 0 this is the ideal shelf
        const double G0n = BS_RG + BS_RF, rb = Pots::shelfRb(bass), rc = Pots::shelfRc(bass);
        if (bass >= BS_REF) {
            const double rgp = BS_RG + rc, rsp = rgp + BS_RF, tb = rb * BS_CB;
            c[0] = BS_RG * (rsp + rb); c[1] = BS_RG * rsp * tb; c[2] = G0n * rgp; c[3] = G0n * rgp * tb;
        } else {
            const double rfp = BS_RF + rb, tc = rc * BS_CC;
            c[0] = BS_RG * (BS_RG + rfp + rc); c[1] = BS_RG * (BS_RG + rfp) * tc; c[2] = G0n * (BS_RG + rc); c[3] = G0n * BS_RG * tc;
        }
    }
    // (2026-12-15, the leakage ruling: the G form) the shelf's input coupling CTBR 4.7 uF polypropylene into RTBR's 1M (BS_CTBR, was 10 uF
    // PET), and CTBG (4.7 uF polypropylene) in series with Rg in the gain leg: the stage's DC gain is 1, so CTBR's leakage into the 1M is
    // not multiplied onto TIEFEN's and PRÄSENZ's elements. With CTBG the stage is second order: G = (Zg' + Zf) / Zg', Zg' = Zg + 1 / (s Cg).
    // bassShelfFull: H = G / G0 = (n0 + n1 s + n2 s^2) / (d0 + d1 s + d2 s^2), the elements as built (the idle one on its land, as above)
    static constexpr double BS_CTBR = 4.7e-6, BS_CTBG = 4.7e-6, BS_RTBR = 1e6;
    // CTBR's high-pass: its far side sees RTBR in parallel with the 1 / G0 divider (Rf over Rg) into the op-amp's input, 24.4k (until
    // 2026-12-15 the engine took 1M alone, 10 s with 10 uF where the circuit's was 0.244 s: 0.9 degrees at 41 Hz)
    static double ctbrTau() { return BS_CTBR / (1 / BS_RTBR + 1 / (BS_RF + BS_RG)); }
    static void bassShelfFull(double bass, double* n, double* d) {
        const double G0 = (BS_RG + BS_RF) / BS_RG, rb = Pots::shelfRb(bass), rc = Pots::shelfRc(bass), cg = BS_CTBG;
        if (bass >= BS_REF) {   // Zg = Rg + rc (resistive), Zf = Rf + rb || Cb: the gain leg's pole 1 / (Cg rgp) and the boost's 1 / tb
            const double rgp = BS_RG + rc, tb = rb * BS_CB;
            n[0] = 1; n[1] = tb + cg * (rgp + BS_RF + rb); n[2] = cg * tb * (rgp + BS_RF);
            d[0] = G0; d[1] = G0 * (cg * rgp + tb); d[2] = G0 * cg * rgp * tb;
        } else {                // Zf = Rf + rb (resistive), Zg = Rg + rc || Cc
            const double rfp = BS_RF + rb, tc = rc * BS_CC;
            n[0] = 1; n[1] = tc + cg * (BS_RG + rc + rfp); n[2] = cg * tc * (BS_RG + rfp);
            d[0] = G0; d[1] = G0 * (tc + cg * (BS_RG + rc)); d[2] = G0 * cg * tc * BS_RG;
        }
    }
    // a quadratic 1 + b s + c s^2 with real roots (an RC network's) as (1 + a1 s)(1 + a2 s), a1 >= a2 (c = 0: a2 = 0)
    static void rcFactor(double b, double c, double& a1, double& a2) {
        if (c <= 0) { a1 = b; a2 = 0; return; }
        const double r = std::sqrt(std::max(0.0, b * b - 4 * c)); a1 = 0.5 * (b + r); a2 = c / a1;
    }
    // the shelf as two first-order sections: the gain leg's (CTBG's corner, a few Hz) and the shelf's own
    void bassShelfSet(Shelf1& f, Shelf1& g, double bass, double fs) const {
        double n[3], d[3]; bassShelfFull(bass, n, d);
        double z1, z2, p1, p2; rcFactor(n[1] / n[0], n[2] / n[0], z1, z2); rcFactor(d[1] / d[0], d[2] / d[0], p1, p2);
        g.set(1, z1, 1, p1, fs); f.set(n[0] / d[0], n[0] / d[0] * z2, 1, p2, fs);
    }
    // (a) the op-amp works at G0 and a divider after it returns 1 / G0 (its input is the Volume wiper: no divider may load it); (c) a
    // 1 / G0 divider ahead of its input (Rf over Rg, from the follower through 10 uF), so the op-amp's output is the shelved signal itself.
    // An OPA2134 half on +/-15 V: within its rails (saturating smoothly)
    inline double bassShelf(double v) {
        const double g0 = (BS_RG + BS_RF) / BS_RG;
        // (2026-12-16, the op-amp headroom check) an OPA2197 half on +18 / -15 V (was an OPA2134 on +/-15 V)
        return BS_POS == 1 ? softRail(g0 * bsh.process(bsg.process(v)), -14.98, 17.98, 0.25) / g0 : softRail(bsh.process(bsg.process(v)), -14.98, 17.98, 0.25);
    }
    // (2026-12-15, topology B) the crunch's bass trim r = rv || rd, two 1M specific-taper rheostat modules wired wiper to terminal 1:
    // LAUT's (a third module on its shaft) rv = 2 + 1M LA(Volume / 10), and ANTRIEB's rd0 = 251 + 1M AN(knob / 10) (249 ohm in series,
    // its 2 ohm end) with 1.74M across that pair. LA and AN are the modules' tables, 21 points at 5 % of rotation, linear between them:
    // LAUT's track stays at its end below 50 % (the clean keeps its 220n) and rises to 1M by about 80 %; ANTRIEB's is 1M at 0 and falls
    // as the Drive comes in, so the trim fades out at the lead. Replaces round 10's firmware law (cubic in Volume, a dB-even fade
    // with ANTRIEB) and its two MCP41HV51s.
    static constexpr double BT_LA[21] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.007035, 0.03134, 0.1647, 0.4012, 0.8646, 0.9907, 0.9965, 0.9968, 0.998, 1};
    static constexpr double BT_AN[21] = {1, 0.998596, 0.511397, 0.161671, 0.11516, 0.0986938, 0.0904124, 0.078173, 0.0721353, 0.0563227, 0.0492109,
                                         0.0479941, 0.0337243, 0.0330923, 0.0263062, 0.0207825, 0.0105302, 0.00377889, 0.00374677, 0.00297744, 0};
    static constexpr double BT_RT = 1e6, BT_RS = 249, BT_RQ = 1.74e6;   // the modules' track, ANTRIEB's series resistor and the one across
    static double btTab(const double* T, double x) { x = clampd(x, 0, 1) * 20; const int i = std::min(19, (int)x); return T[i] + (T[i + 1] - T[i]) * (x - i); }
    // (2026-12-26) each module has its own capacitor: 15n || (205n + rv) || (68n + rd). With one capacitor behind both, Volume 10 and Drive 10 put
    // 220n on Q2's gate, whose 100k took a loud passage's grid charge back in 22 ms and left the next note weak; now 83n
    static double bassTrimRV(double volume) { return Pots::RE + BT_RT * btTab(BT_LA, volume / 10); }
    static double bassTrimRD(double drive) {   // drive: the circuit position (p.drive); the module sits on ANTRIEB's shaft
        const double rd0 = BT_RS + Pots::RE + BT_RT * btTab(BT_AN, driveKnobFor(drive) / 10);
        return rd0 * BT_RQ / (rd0 + BT_RQ);
    }
    // the same, kept while its knob stays (a tone knob rebuilds the stack without them)
    double bassTrimV(double volume) const { if (volume != btV) { btRV = bassTrimRV(volume); btV = volume; } return btRV; }
    double bassTrimD(double drive) const { if (drive != btD) { btRD = bassTrimRD(drive); btD = drive; } return btRD; }
    mutable double btV = -1, btD = -1, btRV = 0, btRD = 0;
#if UH20_TUNE
    static inline double DOP_K = std::getenv("DOPK") ? std::atof(std::getenv("DOPK")) : 0.5;
    static inline double DOP_LEAD = std::getenv("DOPX") ? std::atof(std::getenv("DOPX")) : -3.4, DOP_BASE = std::getenv("DOPB") ? std::atof(std::getenv("DOPB")) : 1.25, DOP_LO = std::getenv("DOPLO") ? std::atof(std::getenv("DOPLO")) : 6.0, DOP_HI = std::getenv("DOPHI") ? std::atof(std::getenv("DOPHI")) : 10.0;
    static inline double PAD_LEAD = std::getenv("PADX") ? std::atof(std::getenv("PADX")) : 0.0, PAD_A = std::getenv("PADA") ? std::atof(std::getenv("PADA")) : 5.0, PAD_B = std::getenv("PADB") ? std::atof(std::getenv("PADB")) : 8.0;
    static constexpr double PAD_EASE = 0.5;
#else
    static constexpr double DOP_K = 0.5;   // (2026-12-29, 4 V Drive stage) with Rbot=36.5k and O_RF2=2.33675M, holds dop(10)=0.7153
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
    // (2026-12-16) the pad's depth as built: R3VD = R0 || (PAD-V + PAD-D) (AntPots), read with R3H (C3's fixed 10.0k) across it, as
    // rhythm.py builds the leg (pad_leg_parts), against the pad's 6.8k rest. Within 0.451 dB of padDbLaw over Volume 5..10 (DESIGN, "The
    // pad's V / D leg"); under 0.013 dB at Volume <= 5
    static double padDb(const Params& q) {
#if UH20_TUNE
        if (std::getenv("ANT_PADLAW")) return padDbLaw(q);   // (probe) the law the tables are fitted to
        const double rv = AntPots::PAD_RSV + (AntPots::padV()(antKnob(q.volume, 5)) - AntPots::PAD_RSV) * antR(5), rd = AntPots::padD()(antKnob(driveKnobFor(q.drive), 4)) * antR(4);
#else
        const double rv = AntPots::padV()(q.volume), rd = AntPots::padD()(driveKnobFor(q.drive));
#endif
        const double r3 = AntPots::padLegR(rv, rd), rn = r3 * AntPots::PAD_RH / (r3 + AntPots::PAD_RH);
        const double db = 20 * std::log10(rn / (100e3 + rn) * 106.8 / 6.8);
        return std::fabs(db) < 1e-9 ? 0.0 : db;
    }
    // the pad law (round 9): PAD-V's and PAD-D's tables are fitted to it
    static double padDbLaw(const Params& q) {
        const double f = std::min(std::max(q.drive / PAD_DF, 0.0), 1.0);
        // (round 9) with the limiter holding the Drive stage's peaks, the lead's level into Q3 and the power section is set by the pad alone:
        // ANTRIEB takes it PAD_LEAD dB below its rest, easing in from 5 to 8 (smoothstep), so the LM3886 has the headroom of the crunch at
        // Master 9.5 (it clipped there by 4-5 dB before)
        const double t = clampd((q.drive - PAD_A) / (PAD_B - PAD_A), 0, 1);
        return PAD_LEAD * t * t * (3 - 2 * t) - PAD_STACK * f * padEase(q.volume - 5);
    }
    // the pad's bottom leg: 100 ohm + two AD5293-20 in parallel on one code (10k in 9.8 ohm steps, 30 ohm of wipers): 6.8k at rest.
    // (v0.5, the Clip noise ruling) it also carries Clip's hold (holdDb, clipTrimDb): held here, after Q2, the stages ahead of it keep
    // their level, so their noise is not made up by the makeup (held at Clip's return, ahead of Q2, Clip 10 raised the idle hiss at the
    // speaker by 6.5-9.3 dB A; here by under 3: hardware/verify/clip_noise.py). One step is at most 0.18 dB at the deepest hold
    static double padR(const Params& q, double holdDb = 0) {
#if !UH20_TUNE && !UH20_QUANT
        // (2026-12-24, speed) no hold asked: the leg itself (the decibels below are its own ratio's, there and back)
        if (holdDb == 0) { const double r3 = AntPots::padLegR(AntPots::padV()(q.volume), AntPots::padD()(driveKnobFor(q.drive))); return clampd(r3 * AntPots::PAD_RH / (r3 + AntPots::PAD_RH), padRMin(), PAD_RMAX); }
#endif
        const double db = padDb(q) + holdDb;
        if (db == 0) return 6800;
        const double r = 6.8 / 106.8 * std::pow(10.0, db / 20);
        const double rb = std::min(std::max(100e3 * r / (1 - r), padRMin()), PAD_RMAX);
#if UH20_QUANT
        // (TEST ONLY: UH20_QUANT) the hardware's codes: 100 ohm + 30 ohm of wipers + k x 9.766 ohm (two AD5293-20 in parallel, k 0..1023)
        return PAD_RMIN + std::round((rb - PAD_RMIN) / (20e3 / 1024 / 2)) * (20e3 / 1024 / 2);
#else
        return rb;   // (the plug-in: continuous, as every digital pot here; the hardware's steps are checked by a UH20_QUANT build)
#endif
    }
    static constexpr double PAD_RMIN = 130, PAD_RMAX = 100 + 30 + 10e3;
    // the hold the pad actually reaches for a requested one (dB, <= 0): at its floor (PAD_RMIN) it stops short of a deeper request
    static double padHoldReached(const Params& q, double holdDb) {
        const double db = padDb(q) + holdDb;
        if (db == 0) return holdDb;
        const double r = 6.8 / 106.8 * std::pow(10.0, db / 20), rb = std::min(std::max(100e3 * r / (1 - r), padRMin()), PAD_RMAX), rr = rb / (100e3 + rb);
        return 20 * std::log10(rr * 106.8 / 6.8) - padDb(q);
    }
#if UH20_TUNE
    static double padRMin() { static const double v = std::getenv("PADMIN") ? std::atof(std::getenv("PADMIN")) : PAD_RMIN; return v; }   // (probe) the pad's depth unclamped
#else
    static constexpr double padRMin() { return PAD_RMIN; }
#endif
    // Q2 drain -> 22n -> 100k -> Q3 gate (padR)
    jk::Network<5> rN3;   // Q3 follower -> 4.7k -> 1u -> 4.7k -> Master (100k, the level law) -> the makeup stage (100k)
    // (v0.5 final, the review's finding 3) CLIP'S MAKEUP, AHEAD OF THE POWER AMP: an OPA2134 half on +/-15 V, non-inverting, its gain set
    // by an AD5293 in its feedback leg (the Clip controller's third gang: unity at Clip 0), between the Master network and the pair: its
    // input is the node the pair's gate was (1u, then 100k to ground: the Master pot keeps its load), its output drives the pair's gate
    // through a second 1u with 100k to ground (rN4; the pair's gate current charges it, as it charged the first). In round 10 the makeup
    // sat in the REC / AMP jacks' dividers, after the power amp, so the speaker never got it (crunch, Clip 10: 9.1 dB quieter at the
    // speaker than at the jacks); now the speaker, the jacks and the cab all play the made-up level, and the power amp is driven by it
    jk::Network<3> rN4;   // the makeup stage's output -> the pair's gate through its stopper (R042)
    // (2026-12-23, R153) no DC servo: since the tap and the Sallen-Key high-pass (L) the pair's DC does not reach the speaker (DESIGN.md "No servo")
    // (2026-12-23, R042) the pair's gate 1, DC-coupled from MK through a stopper: the gate's conduction current returns to the op-amp and charges
    // nothing (C5B held up to -1.23 V after a clipped note). RL1B (84.5k to ground) is the gate's load; MK's gain (5.90k / 4.99k) makes up the divider
    static constexpr double G1_STP = 7.5e3, G1_RL = 84.5e3, MK_K = 1 + 5.90 / 4.99;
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
    // (v0.5, 2026-12-16, the makeup's headroom) Rtop 165k -> 0: the makeup ran x 2.04 from Q1's follower into a chain that passed 0.5245
    // of it at Drive 10, and on the 18 V supply about its 9 V reference it clipped on the front of hard picks (0.2-0.6 % of the riff at
    // Drive 5-10, real vs ideal rails -28..-54 dB at the speaker). The makeup is now x 1.07 in band (G 22 -> 11.54) and the chain passes
    // 182 / 182 of it instead of 182 / 347, the same ratio at every wiper position, so the Drive law is unchanged; the shelf is rescaled
    // to its new load (270k -> 142k as 140k + 2.00k, 3.3n -> 6.28n as 5.6n + 680p C0G), its zero +0.1 % and depth -0.01 dB
    // (2026-12-16) Vb 0.7 V stays, on the lead grid's P2 reading, the saturation point and the voice (DESIGN, "The Drive stage's bias stays").
    // Round 10's premise (a rectified-step duck through the stack's coupling) no longer holds on this circuit: each coupling or memory
    // element is worth 0.15 dB or less; the onset row's dip is the static stage on the DI's plateau.
    struct DriveParts { double Cc = 5.6e-9 + 0.68e-9, Rsh = 140e3 + 2.0e3, Cblk = 1e-6, Rtop = 0, Rbot = 36.5e3, Rstop = UH20_DRSTOP, Rgf = UH20_DRGF, Rgv = UH20_DRGV, Rd = 100e3, Cd = 1e-9, Rs = 6200, Cs = 0, Vb = 0.5955;
#if UH20_TUNE
        DriveParts() { auto e = [](const char* k, double& v) { if (auto x = std::getenv(k)) v = std::atof(x); }; e("DCC", Cc); e("DSH", Rsh); e("DRSTOP", Rstop); e("DVB", Vb); e("DRD", Rd); e("DRT", Rtop); e("DRB", Rbot); e("DRS", Rs); e("DCS", Cs); e("DCBLK", Cblk); }
#endif
    } dp;
    // (round 9) the DRIVE LIMITER: a discrete JFET-VCR limiter (the 1176's form) between Q1's follower and the inverting buffer that feeds
    // the Drive pot, so the Drive stage is driven past its knee only as far as the pristine lead allows, and the Drive knob raises the
    // gain into it (more sustain and compression) rather than how far the peaks overdrive the stage. The audio path: 1 uF -> (12.2n || 88.7k)
    // -> Ra 97.6k -> node v (Rb 10k to the reference, and a J201's drain: its source on the reference) -> an op-amp at x G (1 + 21.0k / (1k +
    // 47u)) -> the Drive pot.
    // The J201's gate: 1M from the control voltage and 1M from its own drain (the half-drain feedback that cancels the channel's even
    // order). The detector: a precision full-wave rectifier on the makeup amp's output -> an averaging RC (Ratt into Ca) -> a buffer ->
    // the control amp, Vc = K (env - Vth) - Voff, held between VcMin and 0 V (diodes) so the gate
    // never conducts; Vth = Thr (Rtop + 100k + Rbot) / (100k dv + Rbot): the threshold amp's input resistor is the Drive pot's third gang
    // (its lower section, a rheostat, with Rbot in series), so the threshold referred to the Drive stage's gate is Thr at any setting.
#if UH20_TUNE
    static inline double PW_STOP = std::getenv("PWSTOP") ? std::atof(std::getenv("PWSTOP")) : 0.0, PW_FBR = std::getenv("PWFBR") ? std::atof(std::getenv("PWFBR")) : 28.0e3, PW_RT = std::getenv("PWRT") ? std::atof(std::getenv("PWRT")) : 30e3;
#else
    static constexpr double PW_STOP = 0.0, PW_FBR = 28.0e3, PW_RT = 30e3;   // (L) RNF 28.0k from the tap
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
    // (v0.5, 2026-12-16) the makeup amp's supply and its output's rest (V): LM_LO / LM_HI its rails, LM_REST where it sits (with
    // LM_REST != LREF its input is AC-coupled to v and biased there); the detector rectifies about LM_REST, x DetG (the makeup's gain
    // came down by 0.5245 with the Drive chain's Rtop, so the detector sees what it saw)
    // (2026-12-16) the makeup on the +18 / -15 V pair (an OPA2197 half, as the ten already there), its output resting at 2.77 V (100k / 18.2k; 4.09 V, 100k / 29.4k, until R164
    // from the 18 V supply, filtered and buffered; the detector's rectifier reads about the same node): on real playing (the +12 dB DIs,
    // a held chord, a pick after silence) its demand about the rest is -14.0 / +8.6 V, inside the band -13.85 / +16.73 V the regulators'
    // guaranteed minimums leave (14.40 / 17.28 V, less 0.3 V of swing at its load hot and the 0.25 V knee) by 3.8 / 4.2 V there
    static constexpr double LMLO0 = UH20_LMLO, LMHI0 = UH20_LMHI, LMREST0 = UH20_LMREST, LM_RB = 1e6, LM_CC = 1e-6;
#if UH20_TUNE
    static inline double LM_LO = std::getenv("LMLO") ? std::atof(std::getenv("LMLO")) : LMLO0, LM_HI = std::getenv("LMHI") ? std::atof(std::getenv("LMHI")) : LMHI0,
                         LM_REST = std::getenv("LMREST") ? std::atof(std::getenv("LMREST")) : LMREST0;
#else
    static constexpr double LM_LO = LMLO0, LM_HI = LMHI0, LM_REST = LMREST0;
#endif
    // (round 10) VcMin -6 -> -2.5 V (the control amp's lower clamp diode to -2.5 V): at K 0.7 the control amp sat in its linear range at
    // rest, so the averager's ripple at twice the note reached node v through the gate's 2 x 1M as an H2 of its own (Drive 3 had fewer
    // harmonics than Drive 1); clamped, the gate rests at -1.25 V, 0.65 V past pinch-off, and limiting is unchanged. With the shelving
    // trims (less level at 200-400 Hz into the stage) the makeup G 69 -> 81.6 and Thr 0.85 -> 1.35 restore the lead's saturation and sustain.
    // (v0.5, the attack squash at its cause, 2026-12-15) Ratt 50k -> 150k (the averager 150 ms: the gain reduction no longer arrives inside
    // the note's first 50 ms and swells back; the first 70 to 110 ms of a note reach the Drive stage up to 4 dB hotter and the note then
    // settles), and the divider's ratio / 4 (Ra 390k -> 97.6k, the shelf 3.3n || 330k -> 12.2n (10n + 2.2n C0G) || 88.7k, the same zero (-0.6 %) and depth with Rb
    // 10k unchanged, the makeup x 81.6 -> x 22.0 from 21.0k / 1k): the divider's own noise at Drive 10 -2.5 dB at the speaker; small signal
    // within 0.015 dB of before, the held level +0.10..+0.19 dB at Drive 10 (the VCR sees four times the signal). The VCR J201 is selected
    // and its gate's rest trimmed per unit (DESIGN, "Calibration"): Voff and VcMin move together (VcMin = -(Voff + 0.9)); the engine models
    // the typical part (the card), trimmed to Voff 1.6.
    struct LimParts { double Cin = 13.3e-9, Rsh = 82.5e3, Cblk = 1e-6, Ra = 88.7e3, Rb = 10e3, G = 1 + 13.7e3 / 1.30e3, Rg = 1e6, Ratt = 150e3, Rrel = 100e3, Ca = 1e-6, Rsm = 100, Csm = 1e-6,
                      K = 0.7, Voff = 1.6, Thr = 1.35, VcMin = -2.5, VcMax = 0, Rgain = 1.30e3, Cgain = 47e-6, RbotT = 330e3, RtopT = 165e3, DetG = 38.3 / 20.0;

#if UH20_TUNE
        LimParts() { auto e = [](const char* k, double& v) { if (auto x = std::getenv(k)) v = std::atof(x); };
            e("LCIN", Cin); e("LSHR", Rsh); e("LRA", Ra); e("LRB", Rb); e("LG", G); e("LTA", Ratt); e("LTR", Rrel); e("LRSM", Rsm); e("LK", K); e("LVOFF", Voff); e("LVCMIN", VcMin); e("LTHR", Thr); e("LRBT", RbotT); e("LCG", Cgain); e("LRG", Rgain); e("LDETG", DetG); e("LRTT", RtopT); }
#endif
    } lp;
    jk::Network<4> lN;   // Q1 follower -> Cin -> Ra -> v (Rb): the limiter's divider
    jk::JCap lgs, lgd;   // the VCR J201's junction capacitances
#if UH20_TUNE
    static inline double DETHP = std::getenv("DETHP") ? std::atof(std::getenv("DETHP")) : 0.0;
    double ldhp = 0;
#endif
    double lv1 = 0, lv2 = 0, lid = 0;   // (2026-12-24, speed) the node's voltage two and three samples back and the VCR's current, for the solve's start
    double lv = 0, lvg = 0, lenv = 0, lsm = 0, lVc = -6, lVth = 1, lVthS = 1, lT = 1 / 384000.0, lvP = 0, lhv = 0, lhpA = 0, lhpB = 1, lClean = 0, lpk = 0, lcc = 0;
    void limReset() {   // the limiter at its DC operating point (no signal: the detector empty, the control amp at its clamp)
#if UH20_TUNE
        ldhp = 0;
#endif
        lVthS = lVth; lenv = lsm = lhv = lpk = 0; lVc = clampd(lp.K * (0 - lVthS) - lp.Voff, lp.VcMin, lp.VcMax);
        // node v at DC: Rb to the reference, the VCR's channel and the gate's 1M / 1M from Vc (the 1 uF block leaves no DC path from the
        // input), so the gate network's current (Vc / 2M, about -1.25 uA) sets v about -12 mV, not 0: reset to 0, the makeup's high-pass
        // stepped the Drive pot's input by G x 12 mV (1 V) at every start and switch-in
        double v = 0, vg = 0, iout = 0;
        for (int it = 0; it < 100; ++it) { vg = 0.5 * (lVc + v); iout = jk::J201::id(vg, v) + (v - vg) / lp.Rg; const double vn = -iout * lp.Rb; if (std::abs(vn - v) < 1e-15) { v = vn; break; } v = vn; }
        lv = lv1 = lv2 = v; lid = jk::J201::id(vg, v); lcc = v; lvP = LM_REST != LREF ? 0.0 : v; lvg = vg; lgs.rest(vg); lgd.rest(vg - v); lN.initDC(q1.vd0, -iout);
    }
    double limDC() const { return opRail(LM_REST == LREF ? lv : 0.0, LM_LO + 0.02 - LM_REST, LM_HI - 0.02 - LM_REST, RAILK, OPA_CSR, OPA_A, 1, OPA_G); }   // the makeup amp's output at rest (x 1 at DC)
    // one sample of the limiter: returns the makeup amp's output about the reference (LREF, the 18 V supply's mid-rail: a divider and a buffer)
    inline double limiter(double b1) {
        const double vth = lN.injV(b1), rth = lN.Zi, Rg = lp.Rg;
        // (2026-12-16) the makeup's input network loads v: LM_CC into LM_RB to the rest's buffer (AC ground), so v also sources
        // (v - lcc) / LM_RB, lcc the coupling capacitor's charge (one sample behind; it moves at 0.16 Hz). Left out, v stood 0.08 dB
        // above the netlist's at every Drive above 0 (1M against v's 9.1k Thevenin, Ra || Rb); 3bd90e8 brought it with the makeup's rest
        const double gL = LM_REST != LREF ? 1 / LM_RB : 0.0, iL0 = gL * lcc;
        jk::predict2(lgs, lgd);
        // (2026-12-24, speed) from the quadratic extrapolation; the VCR's terminal current by one Newton step from the last iterate's
        // (idd's own step, its start nearer), and a step whose leftover error, under the channel's curvature (|d2I| <= 2.7 Beta in each
        // of the three) times its square over twice the slope, is under 1e-12 V is final
        double v = 3 * (lv - lv1) + lv2, vg = lvg, iout = 0, id = lid;
        for (int pass = 0; pass < 6; ++pass) {
            const double gS = lgs.g, hS = lgs.h, gD = lgd.g, hD = lgd.h, iden = 1 / (2 / Rg + gS + gD);
            const double A = (lVc / Rg - hS - hD) * iden, B = (1 / Rg + gD) * iden, c2 = 1.35 * jk::J201::Beta * (1 + B) * (1 + B);
            for (int it = 0; it < 30; ++it) {
                double gm, gds; vg = A + B * v; id = jk::J201::iddFrom(vg, v, id, gm, gds);
                const double f = (vth - v) / rth + gD * (vg - v) + hD - id - (v - vg) / Rg - (gL * v - iL0);
                const double fp = -1 / rth + gD * (B - 1) - gm * B - gds - (1 - B) / Rg - gL, dv = -f / fp;
                v += dv; id += (gm * B + gds) * dv; if (std::abs(dv) < 1e-10 || c2 * dv * dv < -1e-12 * fp) break;
                if (it == 29) ++missed;
            }
            vg = A + B * v; iout = id + (v - vg) / Rg - (gD * (vg - v) + hD) + (gL * v - iL0);
            if (lgs.near(vg) && lgd.near(vg - v)) break;
            if (pass == 5) ++missed;
            jk::at2(lgs, lgd, vg, vg - v);
        }
        lgs.commit(vg); lgd.commit(vg - v); lv2 = lv1; lv1 = lv; lv = v; lvg = vg; lid = id;
        lN.process(b1, -iout);
        // the makeup amp: x G in band, x 1 at DC (its 1k gain leg returns through Cg): the control voltage's DC through the half-drain
        // feedback resistor (Vc / 2M into the divider, tens of mV at v) must not reach the detector
        // (2026-12-16) with the makeup resting off LREF, its + input is v through LM_CC, biased at the rest by LM_RB: vp = v less its own
        // slow mean (LM_RB LM_CC)
        double vp = v;
        if (LM_REST != LREF) { lcc += lT / (LM_RB * LM_CC) * (v - lcc); vp = v - lcc; }
        const double hv = lhpB * (vp - lvP) + lhpA * lhv; lvP = vp; lhv = hv;
        // the makeup amp's swing about the mid-rail reference: the netlist's BLMK macro (its feedback fraction 1 / G in band, where it saturates)
#if UH20_TUNE
        // (probe LCLAMP=Vk) a back-to-back clamp across the makeup's feedback resistor (Rf = (G - 1) Rgain): I = Is e^((|V| - Vk) / LCLS),
        // Is 1 mA; the loop stays closed, so the feedback voltage solves Vf + Rf I(Vf) = (G - 1) hv (the linear one)
        static const double LCLAMP = std::getenv("LCLAMP") ? std::atof(std::getenv("LCLAMP")) : 0, LCLS = std::getenv("LCLS") ? std::atof(std::getenv("LCLS")) : 0.1;
        double vfb = (lp.G - 1) * hv;
        if (LCLAMP > 0) {
            const double tgt = vfb, rf = (lp.G - 1) * lp.Rgain, sg = tgt < 0 ? -1.0 : 1.0, at = std::abs(tgt);
            double lo = 0, hi = at;
            for (int it = 0; it < 60; ++it) { const double md = 0.5 * (lo + hi); if (md + rf * 1e-3 * std::exp((md - LCLAMP) / LCLS) < at) lo = md; else hi = md; }
            vfb = sg * 0.5 * (lo + hi);
        }
        const double mi = vp + vfb, m = opRail(mi, LM_LO + 0.02 - LM_REST, LM_HI - 0.02 - LM_REST, RAILK, OPA_CSR, OPA_A, 1 / lp.G, OPA_G);
#else
        const double mi = vp + (lp.G - 1) * hv, m = opRail(mi, LM_LO + 0.02 - LM_REST, LM_HI - 0.02 - LM_REST, RAILK, OPA_CSR, OPA_A, 1 / lp.G, OPA_G);
#endif
#if UH20_TUNE
        if (std::getenv("LMSTAT")) {   // (probe) the makeup's demand: its range about the rest and its share past the knee, at exit
            struct St { long n = 0, k = 0; double mx = -1e9, mn = 1e9; ~St() { if (n) std::fprintf(stderr, "LMK n %ld pastknee %.4f%% demand %+.3f..%+.3f V about the rest; rails %+.2f/%+.2f about it\n", n, 100.0 * k / n, mn, mx, LM_LO - LM_REST, LM_HI - LM_REST); } };
            static St st; ++st.n; st.mx = std::max(st.mx, mi); st.mn = std::min(st.mn, mi); if (mi > LM_HI - 0.02 - LM_REST - RAILK || mi < LM_LO + 0.02 - LM_REST + RAILK) ++st.k;
        }
#endif
        // (fid05) while it saturates its inverting input is no longer at v: the gain leg's capacitor charges from lmc + (m - lmc) / G, not
        // from v (hv = v - lmc), so its state takes the difference, (m - mi) / G through Rgain Cgain. Without it the capacitor's charge after
        // a hard pick was the linear amp's, and the Drive stage's bias after a 10x burst sat 60-100 mV off ngspice's (now within 1 mV)
        lhv -= lT / (lp.Rgain * lp.Cgain) * (m - mi) / lp.G;
        lClean = softRail(v + ((lp.Ra + lp.Rb) / lp.Rb - 1) * hv, 0.02 - LREF, VPRE - 0.02 - LREF, RAILK);   // the clean branch's tap: the divider undone, x (Ra + Rb) / Rb
        // the detector (backward Euler): the peak detector's ideal diode conducts while the rectified signal is above its capacitor
#if UH20_TUNE
        // (probe, 2026-12-16) the rectifier AC-coupled from the makeup (DETHP = its time constant, s) instead of referenced to the rest node
        double md = m; if (DETHP > 0) { const double k = lT / DETHP; ldhp = (ldhp + k * m) / (1 + k); md = m - ldhp; }
        const double a = lp.DetG * std::abs(md), kT = lT / lp.Ca;
#else
        const double a = lp.DetG * std::abs(m), kT = lT / lp.Ca;
#endif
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
    static constexpr double DBLEND = 0.5;   // (2026-12-29, 4 V Drive stage) round-10 pan over first half of circuit travel, capped at 0.470 by RPNM
#endif
    jk::Network<2> cpl;   // LTP drain 2 -> 1u -> LM3886 + input (47k)
    jk::Network<5> fb;    // speaker -> 100k -> LTP gate 2 (4.7k; Presence: 0.1u + 5k)
    Biquad chp, cp1, cp2, clp1, clp2;
    double a1 = 0, a2 = 0, csc = 4.12 / 14.12, gout = 1;
    bool con = false, built = false;
    double rf1 = 0, rfd = 0, krf1 = 0, krfd = 0;   // the blend summer's references (1M / 0.33u clean CRF1, 1.0806M / 10n Drive CRFD)
    double rsup = 0.3, vout = 0, vposR = 30, vnegR = 30, ph = 0;
    // CLIP (v0.5, a character knob, 2026-11-28, "hold the amount of apparent distortion fixed while changing the mix of how
    // you get it"). The LEDs sit at Q1's follower, ahead of the Drive stage and the tone stack (where the Jubilee's diodes sit: the
    // stack shapes their edge), and every JFET stage after them is what squashes at Clip 0. The circuit: Q1's follower -> 2.2 uF ->
    // a 1/4 divider -> channel 1 of a PGA2311 (a dual digitally set gain, 0.5 dB steps, on +/-5 V) -> an OPA2134 at x4 on +/-15 V:
    // together the drive G -> Rs 4.7k -> the LEDs (an LED and two 1N4148s on the positive swing, two LEDs on the negative) -> buffer ->
    // 1/4 -> channel 2 of the PGA2311 at 1 / G (times the makeup MK) -> x4 -> a buffer referenced to the follower's resting voltage
    // (the follower's output through 1M / 10 uF, buffered) -> the Drive stage and the stack, as the follower drives them at Clip 0.
    // The two channels are the Clip pot's two gangs, set by the head's MCU (see clipGain and hardware/DESIGN.md): G = G0^(1 - c) G10^c,
    // c = (Clip / 10)^CPOW, where G10 (ledDrive10Db; c0, the decision 2026-12-11) is one fixed drive, +6.4731 dB, at every setting of
    // the other knobs (2026-12-07 .. 12-11 it was a share of the amp's gain, LED_S G_total + LED_K dB). The return channel's makeup is
    // (G / G0)^MKB. At 0 (G0) the knee is above anything the follower swings but its hardest picks.
#if UH20_TUNE
    struct ClipParts { double Rs = std::getenv("CRS") ? std::atof(std::getenv("CRS")) : 4.7e3, Vsat = 13.5, VK = std::getenv("CVK") ? std::atof(std::getenv("CVK")) : 2.61, G0 = UH20_G0, Gmax = 37.58; } cp;   // (v0.5) Gmax: the PGA2311PA's +31.5 dB (its range -95.5..+31.5 dB in 0.5 dB steps; the 1/4 and x4 around it cancel); the model moves it continuously, which is the limit of the controller ramping it in 0.5 dB steps at zero crossings (no zipper)
#else
    struct ClipParts { double Rs = 4.7e3, Vsat = 13.5, VK = 2.61, G0 = UH20_G0, Gmax = 37.58; } cp;   // (v0.5) Gmax: the PGA2311PA's +31.5 dB (its range -95.5..+31.5 dB in 0.5 dB steps; the 1/4 and x4 around it cancel); the model moves it continuously, which is the limit of the controller ramping it in 0.5 dB steps at zero crossings (no zipper)
#endif
#if UH20_TUNE
    static constexpr double CLIP_CIN = 0.62e-6, CLIP_GMIN = 0.035;
    static inline const double CLIP_EASE = std::getenv("CEASE") ? std::atof(std::getenv("CEASE")) : 0.5;
#else
    static constexpr double CLIP_CIN = 0.62e-6, CLIP_GMIN = 0.035, CLIP_EASE = 0.5;
#endif   // (round 9) CLIP_GMIN: the PGA2311's -29 dB with the x1/4 and x4 (the return at +29 dB)
    // (v0.5, the held-out check, 2026-12-03) CLIP'S ESTIMATE OF THE DISTORTION: a playing table. The controller used to read a table of
    // the 196 Hz sine's -35 dB THD onset; that misses the Drive branch's limiter and every stage that stays clean on a sine until late
    // and then distorts real playing hard (a Drive 9.9 / Master 4 setting read cleaner than the crunch on it and was dirtier than the
    // lead). PLAYHD (tools/uh20_playtable) is the harmonic distortion, compression removed, of a reference guitar phrase (the puzzle
    // lead DI's first 4 s) at four levels, over ANTRIEB, LAUT and SUMME 0..10 at the reference tone: the MCU holds it (4 x 1331 numbers)
    // and interpolates it C1 and monotone (PCHIP in each knob and in level; LAUT 0 / SUMME 0, silent, extrapolated from 1 and 2, each LAUT line
    // made non-decreasing: its monotone envelope, at most 0.7 dB from the measurement). The tone stack moves the level into the stages after it: the
    // level read is (SV_B0 + SV_B1 ANTRIEB) times the stack's band gain re the reference tone (stackFx: the netlist's stack at the guitar's octave
    // bands, from the pots' own values)
    static constexpr int NPT = 4;
    static constexpr double PT_LEVELS[NPT] = {-12, -6, 0, 6};
#include "UH20Play.inc"
    static int cellOf(double x, int n) { return std::isfinite(x) ? std::min(std::max((int)x, 0), n) : 0; }   // (a NaN: cell 0; it reaches the result through the fraction)
    // (v0.5) monotone cubic Hermite (PCHIP: each node's slope the harmonic mean of its two secants, 0 where they differ in sign), from
    // the four nodes around the interval: C1, and monotone wherever the table is (Catmull-Rom overshot: every LAUT sweep dipped near 1)
    static double pchip4(const double* p, double t) {
        auto sl = [](double a, double b) { return a * b > 0 ? 2 / (1 / a + 1 / b) : 0.0; };
        const double d0 = p[1] - p[0], d1 = p[2] - p[1], d2 = p[3] - p[2], m1 = sl(d0, d1), m2 = sl(d1, d2), t2 = t * t, t3 = t2 * t;
        return (2 * t3 - 3 * t2 + 1) * p[1] + (t3 - 2 * t2 + t) * m1 + (-2 * t3 + 3 * t2) * p[2] + (t3 - t2) * m2;
    }
    // a law's coefficients past the constant are all zero (the shipped HC, HX and HP): it is its constant, and its features (the severity's
    // table and the stack's response, about a dozen times each at every rebuild) are not worked out. The same value, bit for bit
    static constexpr bool constLaw(const std::array<double, 12>& a) { for (size_t i = 1; i < a.size(); ++i) if (a[i] != 0) return false; return true; }
    static double playHdAt(double drive, double volume, double master, double levelDb) {   // dB; C1 and monotone in all four (PCHIP, tensor product)
        const double x[4] = {clampd(drive, 0, 10), clampd(volume, 0, 10), clampd(master, 0, 10), (clampd(levelDb, PT_LEVELS[0], PT_LEVELS[NPT - 1]) - PT_LEVELS[0]) / (PT_LEVELS[1] - PT_LEVELS[0])};
        const int top[4] = {10, 10, 10, NPT - 1}; int i[4]; double f[4];
        for (int k = 0; k < 4; ++k) { i[k] = cellOf(x[k], top[k] - 1); f[k] = x[k] - i[k]; }
        auto at = [&](int k, int o) { return std::min(std::max(i[k] - 1 + o, 0), top[k]); };
        double pl[4];
        for (int l = 0; l < 4; ++l) { double pd[4];
            for (int a = 0; a < 4; ++a) { double pv[4];
                for (int b = 0; b < 4; ++b) { double pm[4]; for (int c = 0; c < 4; ++c) pm[c] = PLAYHD[at(3, l)][at(0, a)][at(1, b)][at(2, c)]; pv[b] = pchip4(pm, f[2]); }
                pd[a] = pchip4(pv, f[1]); }
            pl[l] = pchip4(pd, f[0]); }
        return pchip4(pl, f[3]);
    }
    // the severity the laws use (dB): the table at this ANTRIEB, LAUT, SUMME, read at the level (SV_B0 + SV_B1 D) x the stack's band gain
    // (dB re the reference tone), plus a linear law in what else the controller reads (the stack's tilt, PRÄSENZ, HELL, TIEF, DURCHHANG,
    // the tone knobs' circuit positions): fitted to the reference phrase's distortion measured on the circuit at 160 random settings
    // (fitted at 160 random settings and 45 tone settings: rms 1.1 dB where the amp distorts, max 3.2; DESIGN: the playing table)
    // the tone table (UH20Tone.inc): the phrase's distortion over the stack's circuit positions in three regimes (clean, crunch, lead),
    // PCHIP; read as its change from the reference tone, the regimes weighted by ANTRIEB (the lead) and by how hard the reference tone
    // distorts here (h); the tone acts very differently by regime (Middle 0: -7.4 dB at the crunch, -0.8 at the clean, +1 at the lead)
#include "UH20Tone.inc"
    static double toneAt(int r, double t, double m, double b) {
        const double x[3] = {clampd(t, 0, 10) / 2.5, clampd(m, 0, 10) / 2.5, clampd(b, 0, 10) / 2.5}; int i[3]; double f[3];
        for (int k = 0; k < 3; ++k) { i[k] = cellOf(x[k], 3); f[k] = x[k] - i[k]; }
        auto at = [&](int k, int o) { return std::min(std::max(i[k] - 1 + o, 0), 4); };
        double pt[4];
        for (int a = 0; a < 4; ++a) { double pm[4]; for (int c = 0; c < 4; ++c) { double pb[4]; for (int d = 0; d < 4; ++d) pb[d] = TONEHD[r][at(0, a)][at(1, c)][at(2, d)]; pm[c] = pchip4(pb, f[2]); } pt[a] = pchip4(pm, f[1]); }
        return pchip4(pt, f[0]);
    }
    double clipSevDb(const Params& q) const {
        const double d = clampd(q.drive, 0, 10) / 10, sg = clampd(q.sag, 0, 10) / 10, s0 = playHdAt(q.drive, q.volume, q.master, 0), h = (s0 + 19) / 10;
        auto ss = [](double u) { u = clampd(u, 0, 1); return u * u * (3 - 2 * u); };
        const double wl = ss(d / 0.5), wc = ss(h / 0.7), w[3] = {(1 - wl) * (1 - wc), (1 - wl) * wc, wl};
        static const Params ref = toCircuit(Params{});
        // (2026-12-13) the table and the linear terms are on the stack pots' old positions (HÖHEN's and MITTEN's knob laws): q holds knobs
        const double qt = trebleTaper(q.treble), qm = middleTaper(q.middle); static const double rt = trebleTaper(ref.treble), rm = middleTaper(ref.middle);
        double dtone = 0; for (int r = 0; r < 3; ++r) dtone += w[r] * (toneAt(r, qt, qm, q.bass) - toneAt(r, rt, rm, ref.bass));
        const double dm = (qm - 8.19) / 5, db = (q.bass - 5.1) / 5, dt = (qt - 5.13) / 5;
        const double f[14] = {dtone, (clampd(q.presence, 0, 10) - 5) / 5, q.bright ? 1.0 : 0.0, q.shift ? 1.0 : 0.0, sg, sg * (clampd(q.master, 0, 10) - 5) / 5,
                              dm * h, dm * d, dm * dm * h, db * h, db * d, dt * h, dt * d, stackFx(q).tiltDb};
        double r = playHdAt(q.drive, q.volume, q.master, (SV_B0 + SV_B1 * d) * 20 * std::log10(stackFx(q).g)) + SV[14];
        for (int i = 0; i < 14; ++i) r += SV[(size_t)i] * f[i];
        return r;
    }
#define LAW_SVB0 0.0725
#define LAW_SVB1 -3.0146
#define LAW_SV 0.375073, 1.452644, 0.385431, -0.187234, 0.678825, 1.215301, 3.604394, -3.191181, 0.828435, 0.673457, -0.858408, -0.144040, 0.553726, 0.156742, 0.082285
// (v0.5, the frontier) the drive taper's law HC over gFeat (below); zero: CPOW 0.35
#define LAW_HC -10, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
#if UH20_TUNE
#define UH20_ENVQ(n, d) (std::getenv(n) ? std::atof(std::getenv(n)) : (d))
    double CPOW = UH20_ENVQ("CPOW", 0.35), G0T = UH20_ENVQ("G0", UH20_G0), MKB = UH20_ENVQ("MKB", 0.09);
    static std::array<double, 12> envList12(const char* n, std::array<double, 12> d) { if (const char* e = std::getenv(n)) { int i = 0; for (const char* c = e; *c && i < 12; ++i) { d[(size_t)i] = std::atof(c); while (*c && *c != ',') ++c; if (*c) ++c; } } return d; }
    static inline const std::array<double, 12> HC = envList12("HC", {LAW_HC});
    static inline const double SV_B0 = UH20_ENVQ("SVB0", LAW_SVB0), SV_B1 = UH20_ENVQ("SVB1", LAW_SVB1);
#undef UH20_ENVQ
    static std::array<double, 15> envList15(const char* n, std::array<double, 15> d) { if (const char* e = std::getenv(n)) { int i = 0; for (const char* c = e; *c && i < 15; ++i) { d[(size_t)i] = std::atof(c); while (*c && *c != ',') ++c; if (*c) ++c; } } return d; }
    static inline const std::array<double, 15> SV = envList15("SV", {LAW_SV});
#else
    static constexpr std::array<double, 15> SV = {LAW_SV};
    static constexpr std::array<double, 12> HC = {LAW_HC};
    static constexpr double G0T = UH20_G0, MKB = 0.09, CPOW = 0.35;
    static constexpr double SV_B0 = LAW_SVB0, SV_B1 = LAW_SVB1;
#endif
    // (v0.5 final, the review's finding 1) THE TONE STACK IN CLIP'S LAWS. The LEDs sit at Q1's follower, ahead of the stack, and the stages
    // that squash at Clip 0 sit after it: the onset table (measured at the reference tone) gives the amplitude at the LEDs' node where they
    // begin to squash, and the stack scales how hard the LEDs' output drives them. The Clip controller reads the three tone knobs as it
    // reads the others and computes the stack's small-signal transfer (the netlist's stack: Q1's follower through 6.8k and 470 ohm, the
    // treble divider, the slope 10k, 1u and 0.47u, the bass and mid rheostats, into the Volume pot's 100k), at the octave
    // bands 125 Hz .. 4 kHz: stackGain() is its power gain over a guitar's spectrum (the octave-band weights STACK_W: the mean of the four
    // DIs), re the reference tone's (a ratio: 1 at the defaults); stackTilt() the change in dB of its 2 kHz-over-250 Hz response re the
    // reference's. The playing table is read at the level (SV_B0 + SV_B1 ANTRIEB) x stackGain() (in dB): clipSevDb; firmware, from the pots' own values
    static constexpr int NSTK = 6;
    static constexpr double STACK_F[NSTK] = {125, 250, 500, 1000, 2000, 4000};
    static constexpr double STACK_W[NSTK] = {0.0490, 0.3580, 0.3922, 0.1658, 0.0311, 0.0039};   // the four DIs' mean share of their power per octave
    static void stackResp(double treble, double middle, double bass, std::complex<double>* H) {   // the knobs (as p holds them)
        const double r1 = Pots::trebleUp(treble), r2 = Pots::trebleLo(treble), rb = Pots::bassR(bass), rm = Pots::middleR(middle);
        for (int k = 0; k < NSTK; ++k) {   // nodes: 0 source side (6.8k from the follower), 1 A, 2 treble top, 3 treble wiper (Volume top), 4 treble bottom, 5 slope, 6 mid
            using C = std::complex<double>; const C s(0, 2 * kPi * STACK_F[k]); C Y[7][8] = {};
            auto g = [&](int a, int bb, C y) { Y[a][a] += y; if (bb >= 0) { Y[bb][bb] += y; Y[a][bb] -= y; Y[bb][a] -= y; } };
            g(0, -1, 1 / 6800.0); Y[0][7] = 1 / 6800.0; g(0, 1, 1 / 470.0); g(1, 2, s * 2.5e-9); g(2, 3, 1 / r1); g(3, 4, 1 / r2);
            g(1, 5, 1 / 10e3); g(5, 4, s * 1e-6); g(4, 6, 1 / rb); g(5, 6, s * 0.47e-6); g(6, -1, 1 / rm); g(3, -1, 1 / 100e3);
            for (int c = 0; c < 7; ++c) {   // Gaussian elimination, partial pivoting
                int pv = c; for (int r = c + 1; r < 7; ++r) if (std::abs(Y[r][c]) > std::abs(Y[pv][c])) pv = r;
                if (pv != c) for (int j = 0; j < 8; ++j) std::swap(Y[c][j], Y[pv][j]);
                for (int r = c + 1; r < 7; ++r) { const C f = Y[r][c] / Y[c][c]; for (int j = c; j < 8; ++j) Y[r][j] -= f * Y[c][j]; }
            }
            C V[7]; for (int r = 6; r >= 0; --r) { C a = Y[r][7]; for (int j = r + 1; j < 7; ++j) a -= Y[r][j] * V[j]; V[r] = a / Y[r][r]; }
            H[k] = V[3];
        }
    }
    struct StackFx { double g = 1, tiltDb = 0; };
    static StackFx stackFxAbs(double treble, double middle, double bass) {
        std::complex<double> H[NSTK]; stackResp(treble, middle, bass, H);
        double num = 0, den = 0; for (int k = 0; k < NSTK; ++k) { num += STACK_W[k] * std::norm(H[k]); den += STACK_W[k]; }
        return {std::sqrt(num / den), 20 * std::log10(std::abs(H[4]) / std::abs(H[1]))};
    }
    static const StackFx& stackRef() { static const StackFx r = [] { const Params c = toCircuit(Params{}); return stackFxAbs(c.treble, c.middle, c.bass); }(); return r; }
    StackFx stackFx(const Params& q) const {   // re the reference tone (cached: it changes only with the tone knobs)
        if (q.treble != skT || q.middle != skM || q.bass != skB) { skT = q.treble; skM = q.middle; skB = q.bass; const StackFx a = stackFxAbs(q.treble, q.middle, q.bass); skFx = {a.g / stackRef().g, a.tiltDb - stackRef().tiltDb}; }
        return skFx;
    }
    mutable double skT = -1, skM = -1, skB = -1; mutable StackFx skFx;
    // (v0.5, the frontier) what the LEDs' drive offset and the drive taper read (MCU firmware): 1, the severity / 10, SUMME' = clamp(SUMME,
    // 3, 10) - 7.84, max(0, SUMME - 7.84), D = ANTRIEB / 10, the stack's tilt (dB), (PRÄSENZ - 5) / 5, D SUMME', D severity, severity^2,
    // DURCHHANG / 10 and DURCHHANG / 10 x SUMME' (Sag swamps the LEDs' texture at some settings; the laws see it)
    void gFeat(const Params& q, double* f) const {
        const double sv = clipSevDb(q) / 10, mp = clampd(q.master, 3, 10) - 7.84, d = clampd(q.drive, 0, 10) / 10, sg = clampd(q.sag, 0, 10) / 10;
        f[0] = 1; f[1] = sv; f[2] = mp; f[3] = std::max(0.0, clampd(q.master, 0, 10) - 7.84); f[4] = d; f[5] = stackFx(q).tiltDb;
        f[6] = (clampd(q.presence, 0, 10) - 5) / 5; f[7] = d * mp; f[8] = d * sv; f[9] = sv * sv; f[10] = sg; f[11] = sg * mp;
    }
    // (v0.5, the frontier; the ruling 2026-12-04) the drive taper c = (Clip / 10)^cpow, the hold's and the makeup's too (tied): CPOW
    // 0.35 (the LEDs' share of the hold under 1 with this early taper brings the 0-5 half in), the law HC free to move it (zero)
    double cpowOf(const Params& q) const {
#if UH20_TUNE
        if (const char* e = std::getenv("CPOWFIX")) return std::atof(e);
#endif
        double z = HC[0];
        if (!constLaw(HC)) { double gf[12]; gFeat(q, gf); z = 0; for (int i = 0; i < 12; ++i) z += HC[(size_t)i] * gf[i]; }
        const double t = clampd(z, 0, 1); return CPOW + (1.0 - CPOW) * t * t * (3 - 2 * t);
    }
    // (v0.5, the decision 2026-12-07) THE LEDs' DRIVE IS A FIXED SHARE OF THE AMP'S GAIN: at Clip 10 the drive gang sits at
    // LED_S G_total + LED_K dB, G_total the amp's small-signal gain at Clip 0 (gainTotalDb: the input jack to the speaker, the netlist's
    // small-signal model at the pots' settings), one law for every setting; below 10 the taper takes the drive from G0 (clipGain). LED_S and
    // LED_K: picked by ear from the per-context passing drives under rule c (1.16 and -13 dB on the gain measured through the plug-in, -17.37
    // dB on ngspice's jack-to-jack .ac gain; the jack-to-speaker gain here is that plus 26.05 dB): confirmed on real renders at each context's
    // law drive, the hold re-solved under rule c (speaker loudness included): 50 pass / 1 hold miss (fitrand 05, t 1.21) / 22 inert of 73. gainTotalAt is the REFERENCE model the analog realisation (pot gangs summed in dB, the ruling 2026-12-08: no controller between knobs) is fitted to; it stands in until that realisation is certified
    static constexpr double LED_S = 1.16, LED_K = -47.587;   // -13 - 1.16 (3.77 + 26.047): the plug-in's measured gain -> ngspice's jack -> this
    // (c0, the decision 2026-12-11; it supersedes the share law above) the LEDs' drive at Clip 10 is ONE FIXED SETTING, the same at every setting of the
    // other knobs: G10 +6.4731 dB, with the hold X -16.2854 dB at the Q2 -> Q3 pad (the LEDs take TR_LED 0.625 of it) and the makeup
    // P +16.0546 dB (baseHoldLaw / baseMakeupLaw). No knob module but the Clip pot's own: the share law above needed gangs on Volume,
    // Master, the tone knobs and ANTRIEB. Solved on the balanced strings over the 105 clip_character contexts (DESIGN: c0). LED_S and
    // LED_K stay for gainTotalAt's users (hardware/verify/gain_total.py)
    static constexpr double CLIP10_G = 6.4731, CLIP10_X = -16.2854, CLIP10_P = 16.0546;
    double ledDrive10Db(const Params& q, bool shipped = false) const {   // shipped: without the test-only cap (the pot networks are built to it)
#if UH20_TUNE
        if (const char* e = std::getenv("G10FIX")) return std::atof(e);   // (calibration) the LEDs' drive at Clip 10 fixed
        const double goff = std::getenv("G10OFF") ? std::atof(std::getenv("G10OFF")) : 0.0;   // (calibration) offset on the law
#else
        constexpr double goff = 0;
#endif
        const double off = (shipped || std::isnan(clipCapTestDb)) ? LED_OFF_DB : clipCapTestDb;
        (void)q; return CLIP10_G + goff + off;
    }
    double clipGain(const Params& q, bool shipped = false) const {
        double c = taperFn(clampd(q.clip / 10, 0, 1), cpowOf(q));
#if UH20_TUNE
        {   // (probe, 2026-12-08, the lead: per-step drive on the stepped Clip switch's decks) DSTEP = the drive's share c of the way from G0 to
            // the Clip 10 drive (dB) at Clip 1..9 (9 values)
            static const std::vector<double> ds = stepEnv("DSTEP");
            if (ds.size() == 9) c = stepAt(ds, clampd(q.clip / 10, 0, 1));
        }
#endif
        const double g10 = std::pow(10.0, ledDrive10Db(q, shipped) / 20);
        // the PGA2311 steps its gain in 0.5 dB steps at zero crossings; the plug-in moves it continuously (the steps ticked)
        const double g = clampd(std::pow(G0T, 1 - c) * std::pow(std::max(g10, G0T), c), G0T, cp.Gmax);
        // (round 9) over the first CLIP_EASE of the knob the drive eases up from CLIP_GMIN (the LEDs' knee far past anything the follower
        // swings), so the LEDs come in gradually from the switch: at G0 a crunch's chord peaks already reached the knee, and switching
        // the stage in stepped its distortion (an HF burst 43 dB under the note)
        const double t = clampd(q.clip / CLIP_EASE, 0, 1), w = t * t * (3 - 2 * t);
        return std::exp(std::log(CLIP_GMIN) + (std::log(g) - std::log(CLIP_GMIN)) * w);
    }
    // the makeup on the return channel, (G / G0)^MKB: 1 (exactly) where the LEDs have nothing to take over, a fraction of a dB where they
    // take over most of the squashing
    double clipMakeup(const Params& q) const { return std::pow(std::max(clipGain(q), G0T) / G0T, MKB); }
    // (v0.5) the makeup clipPostDb restores the loudness the hold takes: a stage between SUMME's network and the pair (-4.5..+30 dB), so the
    // speaker plays the held level too (round 10 had it in the jacks only: the speaker lost it). The hold: at Clip 10 the LEDs' drive
    // and the Q2 -> Q3 pad (padR: after Q2, so the stages ahead of the pad keep their level and their noise is not made up) are lowered
    // by clipTrimDb, and the squash after the pad is held back until Clip 10 rates as Clip 0's apparent distortion (the suite's rules: the mean pdl change over the four DIs,
    // two held notes and a chord within max(one gain unit's move, 0.2 dB), each within max(its move, 0.4 dB)). Both scaled along the
    // knob as (Clip / 10)^cpow, the LEDs' own drive taper (tied); the laws at Clip 10 are baseHoldLaw / baseMakeupLaw below
    // the hold's (and the makeup's) shape along the knob: t^p; (probe, TUNE: HBA, HBC, HBW) less a smooth bump that lets the hold dip back
    // mid-travel (a non-monotone hold: amplitude HBA of the Clip 10 hold, centre HBC, width HBW in t, zero at both ends)
    // (v0.5, the ruling 2026-12-04) Clip's taper t^p with a finite slope at 0 (t^0.35 alone put 20 % of the hold on at Clip 0.1).
    // (2026-12-12, the onset fix under the per-half ruling: redistribute where Clip's effect lands, the c0 circuit and the
    // Clip 10 setting unchanged) below TAPER_T1 (Clip 5) a cubic a t + b t^2 + c t^3 with initial slope TAPER_A1 that meets t^p with its
    // value and slope at TAPER_T1 (C1). Until now a quadratic below Clip 0.5 put 11 % of the hold (-1.7 dB) on at Clip 0.1 and 45 % by
    // Clip 1: the medium-picking THD fell 7.4 (crunch) in the first unit and 0.9 in the next (the cliffs' 0 -> 1 FAILs, the 0 -> 0.1
    // THD drop of -1.9..-3.1 dB, the HF bursts at the switch). Clip 5 and everything above it are unchanged, so the Clip 0-5 / 5-10
    // halves and the accepted envelope at Clip 10 are as they were. The drive, the hold and the makeup share it (tied)
    static constexpr double TAPER_T1 = 0.5, TAPER_A1 = 1.0;
    static double taperFn(double t, double p) {
#if UH20_TUNE
        static const double T1 = std::getenv("TT0") ? std::atof(std::getenv("TT0")) : TAPER_T1, A1 = std::getenv("TA0") ? std::atof(std::getenv("TA0")) : TAPER_A1;
#else
        constexpr double T1 = TAPER_T1, A1 = TAPER_A1;
#endif
        if (t >= T1) return std::pow(t, p);
        // h(T1) = T1^p and h'(T1) = p T1^(p-1): b T1^2 + c T1^3 = r0, 2 b T1 + 3 c T1^2 = r1
        const double h0 = std::pow(T1, p), s0 = p * h0 / T1, r0 = h0 - A1 * T1, r1 = s0 - A1;
        const double b = (3 * r0 - T1 * r1) / (T1 * T1), c = (T1 * r1 - 2 * r0) / (T1 * T1 * T1);
        return std::max(0.0, t * (A1 + t * (b + t * c)));
    }
#if UH20_TUNE
    // (probe, 2026-12-08) a per-step table from the environment: 9 comma-separated values for Clip 1..9 (empty without the variable),
    // read at t = Clip / 10 with 0 at Clip 0, 1 at Clip 10 and linear between the steps (a stepped switch's positions)
    static std::vector<double> stepEnv(const char* e) {
        std::vector<double> v; if (const char* s_ = std::getenv(e)) { std::string str(s_); size_t i = 0;
            while (i < str.size()) { size_t j = str.find(',', i); if (j == std::string::npos) j = str.size(); v.push_back(std::atof(str.substr(i, j - i).c_str())); i = j + 1; } }
        return v;
    }
    static double stepAt(const std::vector<double>& tb, double t) {
        const double x = clampd(t, 0, 1) * 10; const int i = std::min(9, (int)std::floor(x)); const double fr = x - i;
        auto at = [&](int k) { return k <= 0 ? 0.0 : k >= 10 ? 1.0 : tb[(size_t)k - 1]; }; return at(i) + (at(i + 1) - at(i)) * fr;
    }
#endif
    static double holdShape(double t, double p, bool mk = false) {
        double h = taperFn(t, p);
#if UH20_TUNE
        {   // (probe, 2026-12-08: the hold's profile over a stepped Clip switch) HSTEP / MSTEP = the hold's / the makeup's
            // fraction of its Clip 10 value at Clip 1..9 (9 values; 0 at Clip 0, 1 at 10, linear between the steps); MSTEP defaults to HSTEP
            static const std::vector<double> hs = stepEnv("HSTEP"), ms = stepEnv("MSTEP");
            const std::vector<double>& tb = (mk && ms.size() == 9) ? ms : hs;
            if (tb.size() == 9) return stepAt(tb, t);
        }
        static const double A = std::getenv("HBA") ? std::atof(std::getenv("HBA")) : 0.0, c = std::getenv("HBC") ? std::atof(std::getenv("HBC")) : 0.7,
                            w = std::getenv("HBW") ? std::atof(std::getenv("HBW")) : 0.15;
        if (A != 0) { const double b = std::exp(-0.5 * ((t - c) / w) * ((t - c) / w)), e0 = std::exp(-0.5 * (c / w) * (c / w)), e1 = std::exp(-0.5 * ((1 - c) / w) * ((1 - c) / w));
            h -= A * (b - e0 * (1 - t) - e1 * t); }   // the bump less its values at the ends (linear in t), so t = 0 and 1 are untouched
#endif
        return h;
    }
    double clipTrimDb(const Params& q) const {
        if (q.clip < 0.05) return 0.0;
        const double t = clampd(q.clip / 10, 0, 1);
#if UH20_TUNE
        if (std::getenv("TRFIX")) return std::atof(std::getenv("TRFIX")) * holdShape(t, holdTaper(q));
#endif
        return baseHoldLaw(q) * holdShape(t, holdTaper(q)) * holdEase(q);
    }
    // (2026-12-12, the onset fix) the hold and the makeup ease in with the LEDs' drive: the same smoothstep over the first CLIP_EASE of
    // the knob (clipGain), so the pad never holds the stages after it back before the LEDs take anything over (the 0 -> 0.1 switch: an HF
    // burst -40..-43 dB re the note and the THD drop; now under -85 dB, -0.1 dB). TUNE: HEASE=0 turns it off
    double holdEase(const Params& q) const {
#if UH20_TUNE
        static const bool he = !(std::getenv("HEASE") && std::atof(std::getenv("HEASE")) == 0);
        if (!he) return 1.0;
#endif
        const double t = clampd(q.clip / CLIP_EASE, 0, 1); return t * t * (3 - 2 * t);
    }
    // (v0.5, the joint calibration, 2026-12-03) the base hold X and the base makeup P at Clip 10 (dB), MCU firmware: smooth laws of what
    // the controller reads, f = (1, ln onset, SUMME' = clamp(SUMME, 3, 10) - 7.84, max(0, SUMME - 7.84), D = ANTRIEB (circuit) / 10, the
    // stack's tilt (dB), (PRÄSENZ - 5) / 5, D SUMME', D ln onset, ln^2 onset), onset the table's over the stack's small-signal gain. X = HX . f; P = -X + HP . f (the makeup gives back
    // the hold, less what the LEDs' and the power section's own squash take), within the makeup stage's -4.5..+30 dB. Fitted in outcome
    // space over 31 contexts (the spec's clip_character contexts, crunch and lead with each tone knob at its ends, SUMME 3, ANTRIEB 5
    // and 6.57, lead2): each context's linear model (pdl and loudness against X and P, from the joint solve) at the law's X and P,
    // the worst context's ratio minimised (DESIGN: v0.5, the joint calibration)
    static constexpr int NLF = 12, NLP = 11;
    void lawFeat(const Params& q, double* f) const {
        const double sv = clipSevDb(q) / 10, gl = ledDrive10Db(q) / 10, mp = clampd(q.master, 3, 10) - 7.84, d = clampd(q.drive, 0, 10) / 10;
        f[0] = 1; f[1] = sv; f[2] = mp; f[3] = std::max(0.0, clampd(q.master, 0, 10) - 7.84); f[4] = d; f[5] = stackFx(q).tiltDb;
        f[6] = (clampd(q.presence, 0, 10) - 5) / 5; f[7] = d * mp; f[8] = d * sv; f[9] = gl; f[10] = gl * gl; f[11] = sv * sv;
    }
    // (c0, the decision 2026-12-11) X and P are the fixed Clip 10 setting: HX = (CLIP10_X, 0, ..), HP = (CLIP10_P + CLIP10_X, 0, ..)
    double baseHoldLaw(const Params& q) const { if (constLaw(HX)) return HX[0]; double f[NLF]; lawFeat(q, f); double x = 0; for (int i = 0; i < NLF; ++i) x += HX[i] * f[i]; return x; }
    double baseMakeupLaw(const Params& q) const { double f[NLF] = {1}; if (!constLaw(HP)) lawFeat(q, f); double p = -baseHoldLaw(q); for (int i = 0; i < NLP; ++i) p += HP[i] * f[i];
        // within the makeup stage's MK_LO..MK_HI dB, eased into its ends over about 0.5 dB (C1: a firmware law has no corners)
        auto sp = [](double x) { return x > 30 ? x : std::log1p(std::exp(x)); }; const double k = 0.5;
        p = MK_LO + k * sp((p - MK_LO) / k); return MK_HI - k * sp((MK_HI - p) / k); }
    // (v0.5) the makeup stage's range: 1 + R / 324 ohm, R an AD5293-20 rheostat (60 ohm wiper .. 20k), after
    // a 1/2 divider; (2026-12-04) Rg 324 ohm: x0.59..x31.4, -4.5..+30 dB (the LEDs' share of the hold under 1 needs
    // the deeper hold made up; the OPA2134 keeps 6.3 dB of swing at the hottest measured setting, 127 kHz closed-loop)
    static constexpr double MK_LO = -4.5, MK_HI = 30.0;
    // the base hold at Clip 10 (without the bias's own): with clipGain at Clip 10, how hard the LEDs are driven there
    double baseLedDriveDb(const Params& q) const {
        Params r = q; r.clip = 10;
        return 20 * std::log10(clipGain(r)) + baseHoldLaw(q);
    }
    // (v0.5, the frontier) the LEDs' share of the hold: how much of the hold X also lowers the LEDs' drive (both PGA2311 gangs, the
    // return giving the level back) besides the Q2 -> Q3 pad; 1 keeps the LEDs' knee in its place against the stages' onset (round 10).
    // Firmware: a law over the knob (TUNE: TRL constant, or TRLA at Clip 0 -> TRLB at Clip 10, linear in Clip)
    double ledShare(const Params& q) const {
#if UH20_TUNE
        if (std::getenv("TRLA") && std::getenv("TRLB")) { const double a = std::atof(std::getenv("TRLA")), b = std::atof(std::getenv("TRLB")), t = clampd(q.clip / 10, 0, 1); return a + (b - a) * t; }
#endif
        return TR_LED;
    }
    // (probe, TUNE only) a share UPSH of the hold moved upstream: UPAT 0 = between the Clip stage's return and the Drive stage / blend
    // (ahead of the Drive stage), 1 = at Q2's gate; the pad keeps the rest. Release builds: none
#if UH20_TUNE
    static double upShare() { static const double v = std::getenv("UPSH") ? std::atof(std::getenv("UPSH")) : 0.0; return v; }
    static int upAt() { static const int v = std::getenv("UPAT") ? std::atoi(std::getenv("UPAT")) : 0; return v; }
#else
    static constexpr double upShare() { return 0.0; }
    static constexpr int upAt() { return 0; }
#endif
    double upA = 1.0;   // the upstream hold's gain (probe)
    // CLIP on plain pots (conv-clip 743f0f3, option b): the drive CLIP-D, the return CLIP-R and the pan CLIP-X over Clip 0..0.5, on one shaft
    // with the hold (C3: Q3's feedback) and the bias. The laws are the engine's; each module's wiper is what its track must give.
    // hardware/spice/rhythm.py reads these (hardware/verify/clip_ctl) to write the netlist, so the two never drift apart
    //   CLIP-D   the drive: Q1's follower -> 2.2 uF (100k) -> a follower (CLA) across the module; the tap sums CLA through DA, the
    //            wiper's follower (CLW) through DW, DG to ground; the node drives the strings itself, its Thevenin resistance
    //            (DA || DW || DG = 821.2 ohm, fixed: CLA and CLW are stiff) part of Rs (RCS 3.88k E192 added: 4701.2 ohm). Its land
    //            (Clip 0..0.5) 0.21424 (the law's Clip 0.5, 0.214709: -0.009 dB), its CW end 0.65354 (the law 0.65273: +0.011 dB)
    //   CLIP-R   the return: a non-inverting stage (CLR) on the LED node, the module across its output, the wiper's follower (CRW); its
    //            inverting input sums the output through RF, CRW through RW, RG to ground: x4.668 on its land .. x1.700 (made to the
    //            realised drive: drive x return x CLX is mk, +0.0004 dB on the lands, +0.0014 dB at Clip 10)
    //   CLIP-X   the pan: its CW lug on CLR's output, its CCW lug on CLA's output through CX (100 uF bipolar), its wiper into CLX (x(1 +
    //            XF / XN) = mk(0.5)), which feeds the output stage. CX is the DC fix (the ruling's condition 3): the clean lug floats at
    //            CLR's DC through the track, so the track carries no DC and the wiper's DC never moves with the pan; at small signal the two
    //            lugs carry the same signal, so CX's corner (0.16 Hz with the track) cancels. Smoothstep over Clip 0..0.5, then a land at
    //            the CW termination
    //   CLIP-B   the bias's Clip half: a 1k divider (a land below Clip 2.5) after SUMME-B's follower
    //   SUMME-B  the bias's SUMME half (a module on SUMME's shaft): -2.048 V (an LM4040) through SS (12.1k + a 5k trimmer, set to 14.375k)
    //            into a 10k module's wiper, its CCW lug grounded and its CW lug grounded through SU 2.61k: the network's output is a bump
    //            in the wiper's place (its peak at 63 % of the track, 0.700 of the peak at the CW end), so a monotone track gives the law's
    //            bump in SUMME (a land below 3, the peak at 4.96, 0.706 of it from 9.5 on: a flat from 95 %); buffered; then CLIP-B, 10k /
    //            1 uF and a follower: the strings' return
    // (R164) the block runs at CK of the follower's level, its op-amps (OPA2197 on +/-15 V: 14.5 V each way at their loads, SBOS737C) about
    // ground; CO (CKR) makes it up to 0.925, Volume's fixed resistor the rest (rhythm.py CK_A .. CK_F)
    static constexpr double CK = 15.4e3 / (6.65e3 + 15.4e3), CKR = (1 + 16.5e3 / 10.0e3) / 2, CL_LO = -14.5, CL_HI = 14.5;
    struct ClipPots {
        static constexpr double RE = 2.0;
        static constexpr double DR = 10e3, DA = 2.67e3, DW = 1.30e3, DG = 13.2e3;   // CLIP-D (over Clip 0.5..10)
        static constexpr double RR = 10e3, RF = 2.94e3, RW = 1.67e3, RG = 5.90e3;   // CLIP-R (over Clip 0.5..10)
        static constexpr double XR = 10e3, CX = 100e-6, XF = 107, XN = 16.7e3;     // CLIP-X, its clean lug's capacitor, CLX's gain
        static constexpr double XEND = 0.5;                                          // the pan's span in Clip (5 % of the travel)
        static constexpr double clxGain() { return 1 + XF / XN; }
        static constexpr double HR = 10e3, BR = 1e3;                                // CLIP-H (C3: Q3's feedback module), CLIP-B
        static constexpr double SR = 10e3, SU = 2610, SS = 14375, VREF = 2.048;   // SUMME-B (SS: 12.1k + the 5k trimmer's setting, set per unit)
        static double divK(double R, double u) { return (RE + R * u) / (R + 2 * RE); }   // a divider's ratio, u from its grounded lug
        static double divU(double R, double k) { return clampd((k * (R + 2 * RE) - RE) / R, 0, 1); }
        static double divRth(double R, double u) { const double a = RE + R * u, b = RE + R * (1 - u); return a * b / (a + b); }
        // a summing node: (a node through RA, the buffered wiper w through RW, RG to ground (0: none)); and the w for a value
        static double sumK(double ra, double rw, double rg, double w) { const double ga = 1 / ra, gw = 1 / rw, gg = rg > 0 ? 1 / rg : 0; return (ga + gw * w) / (ga + gw + gg); }
        static double sumW(double ra, double rw, double rg, double k) { const double ga = 1 / ra, gw = 1 / rw, gg = rg > 0 ? 1 / rg : 0; return (k * (ga + gw + gg) - ga) / gw; }
        static double driveK(double u) { return sumK(DA, DW, DG, divK(DR, u)); }
        static double driveU(double k) { return divU(DR, sumW(DA, DW, DG, k)); }
        static double retG(double u) { return 1 / sumK(RF, RW, RG, divK(RR, u)); }
        static double retU(double g) { return divU(RR, sumW(RF, RW, RG, 1 / g)); }
        static double summeZ(double x) { const double a = RE + SR * x, b = RE + SR * (1 - x) + SU; return a * b / (a + b); }
        static double summeV(double x) { const double z = summeZ(x); return VREF * z / (SS + z); }   // the magnitude (the network gives -V)
        static double summeX(double v, bool rising) {   // the wiper for a magnitude v, on the bump's rising or falling side
            const double f = clampd(v / VREF, 0, 0.999), z = f * SS / (1 - f), T = 2 * RE + SR + SU, d = std::max(T * T - 4 * z * T, 0.0);
            return clampd(((rising ? T - std::sqrt(d) : T + std::sqrt(d)) / 2 - RE) / SR, 0, 1); }
    };
    // the pot networks' outputs for a setting: the drive gang (into the LEDs) and the return gang (gains), the hold's ratio (C3: 1 / (1 + beta) at Q3),
    // the bias (volts; the strings return to -biasV), the bias divider's source resistance (its RC), and each
    // module's wiper. hardware/spice/rhythm.py reads these (hardware/verify/clip_ctl) to write the netlist's resistors
    // uX: CLIP-X's wiper from its clean lug; kX: the pan's ratio toward the clipped lug (the clean path's weight is 1 - kX)
    struct ClipCtl { double gDrv = 1, gMk = 1, hold = 1, biasV = 0, rthB = 0, uD = 0, uR = 0, uH = 1, uB = 0, xS = 0, uX = 1, kX = 1; };
    ClipCtl clipController(const Params& q) const {
        ClipCtl c; const double G = clipGain(q, true), tl = std::pow(10.0, ledShare(q) * clipTrimDb(q) / 20);   // the LEDs' share of the hold
        const double mk = std::pow(std::max(G * tl, G0T) / G0T, MKB);   // the small-signal product: the makeup at the held drive
        // (option b) below Clip 0.5 CLIP-D and CLIP-R are on their lands (their Clip 0.5 values) and CLIP-X pans; from 0.5 up CLIP-X is
        // on its land at the clipped lug and the two gangs follow c0's laws, the return made to the realised drive and CLX's gain
        const double s = clampd(q.clip / ClipPots::XEND, 0, 1);
        c.uX = s * s * (3 - 2 * s); c.kX = ClipPots::divK(ClipPots::XR, c.uX);
        // each gang's law is mapped onto its network's span between its two terminations (the land at Clip 0.5, the CW end at Clip 10),
        // so both ends sit on a termination (the module's total and conformity cancel there) and the E192 parts' residue (drive +0.011 dB
        // at the top, the product +0.0004 / +0.0014 dB) is spread along the travel instead of moving the top off the track's end
        static const auto ends = [this] { Params a; a.clip = ClipPots::XEND; Params b; b.clip = 10;
            auto gl = [this](const Params& r) { return clipGain(r, true) * std::pow(10.0, ledShare(r) * clipTrimDb(r) / 20); };
            auto mkl = [&](const Params& r) { return std::pow(std::max(gl(r), G0T) / G0T, MKB); };
            return std::array<double, 4>{ gl(a), gl(b), mkl(a), mkl(b) }; }();
        if (q.clip < ClipPots::XEND) { c.uD = 0; c.uR = 0; }
        else {
            const double d0 = ClipPots::driveK(0), d1 = ClipPots::driveK(1), fd = (G * tl - ends[0]) / (ends[1] - ends[0]);
            c.uD = ClipPots::driveU(d0 + (d1 - d0) * fd);
            const double kd = ClipPots::driveK(c.uD), r0 = ClipPots::clxGain() * d0 / ends[2], r1 = ClipPots::clxGain() * d1 / ends[3];
            const double k0 = 1 / ClipPots::retG(0), k1 = 1 / ClipPots::retG(1), need = ClipPots::clxGain() * kd / mk;
            c.uR = ClipPots::retU(1 / (k0 + (k1 - k0) * (need - r0) / (r1 - r0)));
        }
        c.gDrv = ClipPots::driveK(c.uD); c.gMk = ClipPots::retG(c.uR);
        if (!std::isnan(clipCapTestDb)) {   // TEST ONLY (the suite's clip_ceiling, uh20_cli clip_cap): the networks stay the shipped ones
            // above; a cap stands for a drive network built to the capped law instead: the drive scaled by the capped law over the shipped
            // one and the return made to the capped makeup, as the PGA2311 law did (below Clip 0.5 the scale follows the law, not the land:
            // test only). Exactly 1 at Clip 0 (the ease puts both laws at CLIP_GMIN) and at the shipped cap; never set in the plug-in
            const double gs = G * tl, gc = clipGain(q) * tl;
            const double f = gc / gs, m = std::pow(std::max(gc, G0T) / std::max(gs, G0T), MKB);
            c.gDrv *= f; c.gMk *= m / f;
        }
        c.uH = ClipPots::divU(ClipPots::HR, holdLaw(q)); c.hold = ClipPots::divK(ClipPots::HR, c.uH);
        c.uB = biasFrac(q); c.xS = summeLaw(q); c.biasV = ClipPots::summeV(c.xS) * ClipPots::divK(ClipPots::BR, c.uB); c.rthB = ClipPots::divRth(ClipPots::BR, c.uB);
        return c;
    }
    // the hold module's law: the hold (clipTrimDb, less any upstream probe's share) as c0's pad realised it at LAUT / ANTRIEB rest. There
    // Q2's drain (47k || the J201's rd, HOLD_RQ) fed the 100k and the old leg, so the old pad's ratio fell 0.14 dB deeper than the law at
    // Clip 10, and the makeup P was solved on renders that had it. The module is made to that, so c0's renders hold at rest (within 0.09
    // dB of the old pad wherever LAUT / ANTRIEB deepen it)
    static constexpr double HOLD_RQ = 47e3 * 500e3 / 547e3;
    double holdLaw(const Params& q) const {
        const double h = std::pow(10.0, clipTrimDb(q) * (1 - upShare()) / 20), r = 6.8 / 106.8 * h, rb = 100e3 * r / (1 - r);
        return h * (100e3 + rb) / (HOLD_RQ + 100e3 + rb) * (HOLD_RQ + 106.8e3) / 106.8e3;
    }
    // SUMME-B's law: its wiper for the bias at Clip 10 (biasVolts, which reads SUMME alone in a release build), on the bump's rising side
    // below the law's peak and its falling side above it
    double summeLaw(const Params& q) const {
        static const double mPeak = [] { double lo = 3, hi = 7; auto f = [](double m) { Params r; r.master = m; return biasVoltsOf(r); };
            for (int it = 0; it < 100; ++it) { const double a = hi - 0.618034 * (hi - lo), b = lo + 0.618034 * (hi - lo); if (f(a) > f(b)) hi = b; else lo = a; }
            return 0.5 * (lo + hi); }();
        return ClipPots::summeX(biasVolts(q) / ClipPots::divK(ClipPots::BR, 1), q.master <= mPeak);
    }
    // below every knee Clip is a pure gain: the pan of the clean path and drive x return (in band: CX's corner is 0.16 Hz), and CLX.
    // (C3) the hold (Q3's feedback) is made up exactly by the summer and x2
    double clipSmallSignalGain(const Params& q) const {
        const ClipCtl c = clipController(q); return ClipPots::clxGain() * (c.gDrv * c.gMk * c.kX + (1 - c.kX));
    }
    double clipPostDb(const Params& q) const {
        if (q.clip < 0.05) return 0.0;
        const double t = clampd(q.clip / 10, 0, 1), qp = makeupTaper(q);
        double base = baseMakeupLaw(q) * holdShape(t, qp, true) * holdEase(q);
#if UH20_TUNE
        if (std::getenv("PXFIX")) base = std::atof(std::getenv("PXFIX")) * holdShape(t, qp, true);   // (calibration) the base makeup at Clip 10, fixed; the bias's terms and the hot term stay
#endif
        // (2026-12-05: "the makeup never leads the hold") the makeup gives back only the hold the pad reached: where a
        // request goes past the pad's floor the pad stops there, and the makeup's taper kept rising (the net gain dipped mid-travel by up to
        // 5.6 dB: session 11's soft-pick finding)
        const double xp = clipTrimDb(q) * (1 - upShare());
        base -= padHoldReached(q, xp) - xp;
        return base;
    }
#define LAW_HX CLIP10_X, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0   // (c0) the fixed Clip 10 setting
#define LAW_HP (CLIP10_P + CLIP10_X), 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
#if UH20_TUNE
    static inline double TR_LED = std::getenv("TRL") ? std::atof(std::getenv("TRL")) : 0.625;
    // (calibration) TRP / PXP untie the hold's and the makeup's tapers from the LEDs' drive taper
    double holdTaper(const Params& q) const { return std::getenv("TRP") ? std::atof(std::getenv("TRP")) : cpowOf(q); }
    double makeupTaper(const Params& q) const { return std::getenv("PXP") ? std::atof(std::getenv("PXP")) : cpowOf(q); }
    static inline double PX_Q1 = std::getenv("PXQ1") ? std::atof(std::getenv("PXQ1")) : 0.0;
    static std::array<double, 12> envList(const char* n, std::array<double, 12> d) { if (const char* e = std::getenv(n)) { int i = 0; for (const char* c = e; *c && i < 12; ++i) { d[(size_t)i] = std::atof(c); while (*c && *c != ',') ++c; if (*c) ++c; } } return d; }
    static inline const std::array<double, 12> HX = envList("HX", {LAW_HX}), HP = envList("HP", {LAW_HP});
#else
    static constexpr double TR_LED = 0.625, PX_Q1 = 0.0;   // (c0) the LEDs' share of the hold, as solved
    // (v0.5, the ruling 2026-12-03) the hold and the makeup follow the LEDs' drive taper along the knob (tied: the apparent
    // distortion stays held at every Clip step, not only at 10; untied, the hold lagged the LEDs by up to 1.8 windows mid-travel)
    double holdTaper(const Params& q) const { return cpowOf(q); }
    double makeupTaper(const Params& q) const { return cpowOf(q); }
    static constexpr std::array<double, 12> HX = {LAW_HX}, HP = {LAW_HP};
#endif
#undef LAW_HX
#undef LAW_HP
    double postG = 1, postGT = 1, gDrv = 1, gDrvT = 1, gMk = 1, gMkT = 1, gProd = 1, kX = 1, kXT = 1;   // the Clip controller's three gangs, gliding to their settings (gDrvT ...)
#if UH20_PROBE
    double pr[10] = {};   // probe: Q2 drain, G3, Q3 gate in, Q3 drain, pair gate, pair out, speaker, first-stage out, Drive stage out, limiter out
#endif
    double ledV = 0;   // the drive stage's output, the LEDs' open-circuit drive (tests read its peaks)
    Biquad cdrv, cmk, ccin, cxc, psh, rsh; Shelf1 bsh, bsg; bool pshelf = false; double bref = 0, kbref = 0, pbk = 0, kpbk = 0;   // bref: the shelves' coupling capacitor's far side (CTBR / RTBR); pbk: (2026-12-15) the Presence stage's DC block CPBK's low-pass state (its input less pbk is the stage's input)   // cxc: CLIP-X's clean lug (CX)
    // LEDs: (v0.5, the review's finding 4) the lower-knee string conducts on the positive swing and the LED pair on the negative: the stages after the LEDs are square-law J201s with even-order products of their
    // own, and with the string the other way round (as built until then) the LEDs' even-order products arrived in antiphase to theirs
    // and cancelled (the held C#3 note's even-order share fell 2.4 dB at crunch from Clip 0 to 10; ngspice on the netlist, crunch
    // Middle 0: -1.4 dB -> -9.5 dB); this way round they add. The bias is positive to match (the positive string comes in sooner)
    // (c0, the decision 2026-12-11) THE BALANCED STRINGS: the positive side is a TLHR5400 and two 1N4148s in series, the negative
    // side two TLHR5400s, so the knees at Rs 4.7k sit at +2.20 / -2.61 V (1.18:1, the Silver Jubilee's LED pair 1.22:1); until then a
    // single LED up and two down, +1.27 / -2.61 V (2.06:1). Exponential junctions in series carry one current, so the string is one
    // junction (above a few hundred nA, where each part's +1 in ln(I / IS + 1) is negligible; 13 uV at most against 4.7k; at 27 C): N the sum (2 + 2 x 1.906 = 5.812), ln IS the N-weighted mean of the parts' ln IS, RS the sum (12 + 2 x 0.6458).
    // The 1N4148 is NXP's (blocks.py's D1N4148: IS 4.352n, N 1.906, RS 0.6458 ohm)
    static constexpr double NVT2 = 4.0 * jk::VT;
    static constexpr double UP_N = 2.0 + 2 * 1.906, UP_IS = 1.4029237797507034e-11, UP_RS = 12.0 + 2 * 0.6458;
#if UH20_TUNE
    static inline const double DN_V = std::getenv("DNV") ? std::atof(std::getenv("DNV")) : 1.8, DN_N = std::getenv("DNN") ? std::atof(std::getenv("DNN")) : UP_N;
    static inline const double NVT1 = DN_N * jk::VT;
#else
    static constexpr double DN_V = 1.8, NVT1 = UP_N * jk::VT;   // NVT1: the positive string's N VT (DN_N / DNN in TUNE builds; DN_V unused)
#endif
    // (2026-12-10, the LED audit) the red LEDs are Vishay TLHR5400 (GaAsP on GaP), fitted to the datasheet's Fig. 5 as
    // N 2, IS 2.5e-16 A, RS 12 ohm (within 0.03 V from 1 to 50 mA). Until then IS was anchored at 1.8 V at 10 mA with no RS, which put
    // the knee about 0.17 V high per LED from 10 uA to 1 mA. The pair is the same junction twice: IS, 2 N, 2 RS
    static constexpr double LED_IS = 2.5e-16, LED_RS = 12.0;
#if UH20_TUNE
    const double ISLED = std::getenv("UPIS") ? std::atof(std::getenv("UPIS")) : UP_IS, ISLED2 = LED_IS;
    const double RSLED = std::getenv("UPRS") ? std::atof(std::getenv("UPRS")) : UP_RS, RSLED2 = 2 * LED_RS;
#else
    const double ISLED = UP_IS, ISLED2 = LED_IS, RSLED = UP_RS, RSLED2 = 2 * LED_RS;
#endif
    // supply: the transformer (supply.py's XFMR, a named part from its maker's sheet), bridge, 6800 uF per rail (4700 until 2026-12-25), LM3886 quiescent 50 mA.
    // VPK: the guard's scale, a fixed level (until 2026-12-16 the idealised secondary's 31.1 V peak less a diode; kept, so the guard
    // does not move with the transformer)
    static constexpr double VPK = 31.1 - 0.9, DROP = 3.0;
    // (fid05) the reservoirs' rest load: the LM3886's 50 mA and every regulator the amp runs from them (18 V, +/-15 V, the pair's
    // +/-15 V, the 5 V logic and the PGA2311's +/-5 V, the mutes' -30 V inverters), typical data-sheet currents; the budget is
    // hardware/spice/supply.py's REST_LOAD. Until fid05 the LM3886's 50 mA alone on each rail. (power05) + the speaker protection's
    // draw from the + reservoir at rest, 17.155 mA (the speaker switch's VOM1271 LED through its 1.6k 16.998, Q_A's pull-up 0.0625, the
    // timing node 0.094; supply.py; 87.86 mA with the G9EB relay, 16.92 mA with the G2RL-1-E), and on the - reservoir the LM3886's mute
    // pin through 33k (0.817 mA; 22k and 1.2 mA until power05)
    // (2026-12-16) supply.py's rest_load(): the mutes' 8 mA gone (2026-12-14), the shelves and the detector on the +18 / -15 V pair
    // (2026-12-16, ANTRIEB on plain pots) the L7805 and the ATmega4809 gone (13.30 mA: its Iq 4.3, the MCU 9.0); Clip's +5 V loads
    // (2.63 mA) counted from +15 V until conv-clip's merge restates them
    // (2026-12-23) and supply.py's 8.0 mA a rail less since R108 (the OPA2140 follower gone, MK on an OPA2197 half): supply.py rest_load()
    // (2026-12-23) supply.py computes it from the parts list now: 0.2028715 / 0.171081
    // (2026-12-25) the hold-ups have rectifiers of their own now, so the reservoirs carry only 0.066 / 0.051 of it; it stays whole here: rendered both ways,
    // Sag 0 to 10, Drive and Master up to 10, the difference is -194 dB or lower (the pair's regulators and the level stage don't see the reservoirs' ripple)
    static constexpr double IQP = 0.2028715, IQN = 0.171081, CMAIN = 6800e-6;
#if UH20_TUNE
    double CRES = std::getenv("CRES") ? std::atof(std::getenv("CRES")) : CMAIN;
#else
    double CRES = CMAIN;
#endif
    // (fid05) the bridge's diodes as supply.py's DBR (Is 2 nA, N 1.7, Rs 8 mOhm, at 27 C) in series with the winding's rsup: the charging
    // current for a secondary-over-reservoir voltage d (zero below 0.2 V, where it is under 0.2 uA). Until fid05 a fixed 0.9 V drop
    // (2026-12-16) the transformer (supply.py XFMR): Antek AN-2225, 2 x 25 V 200 VA, its test sheet's 26.1 V at no load at 120 V (36.911 V
    // peak) and its load test's slope (0.169 ohm for the paralleled windings, split equally: each secondary 0.169 ohm, the primary 0.0845
    // ohm referred to a half), the primary carrying both rails' charging currents at once (the + and - reservoirs charge on the same
    // half-cycle). In each secondary, after its fuse, 1.2, 1.2 and 1.3 ohm in parallel, 0.41 ohm (supply.py R_SEC, 2026-12-24).
    // Until 2026-12-16: 31.1 V peak (the 1182N22's full-load rating taken as the EMF) behind 0.3 ohm. The 1182N22 itself
    // (Hammond drawing: 23.85 V at 117 V; 0.200 ohm, 5.10 ohm per primary) is UH20_XF="34.5938,0.200,0.10596" under TUNE.
#if UH20_TUNE
    // (TUNE) another part: UH20_XF="vpk_at_120V,rsec,rpri_referred" (supply.py's xfmr(part, 1.0)), and the mains as a fraction of 120 V
    static double xfArg(int k, double d) { const char* e = std::getenv("UH20_XF"); if (!e) return d; double v[3]; if (std::sscanf(e, "%lf,%lf,%lf", &v[0], &v[1], &v[2]) != 3) return d; return v[k]; }
    static inline const double XF_VPK = xfArg(0, 26.1 * 1.4142135623730951), XF_RSEC = xfArg(1, 0.169 + 0.41), XF_RPRI = xfArg(2, 0.0845);
    static inline const double VSEC = XF_VPK * (std::getenv("UH20_MAINS") ? std::atof(std::getenv("UH20_MAINS")) : 1.0);
    static inline const double RCH = XF_RSEC + XF_RPRI;
#else
    static constexpr double XF_VPK = 26.1 * 1.4142135623730951, XF_RSEC = 0.169 + 0.41, XF_RPRI = 0.0845;
    static constexpr double VSEC = XF_VPK;
    static constexpr double RCH = XF_RSEC + XF_RPRI;
#endif   // one rail's charging path: its secondary and the primary (the other rail's share in the source)
    static constexpr double DBR_IS = 2e-9, DBR_NVT = 1.7 * jk::VT, DBR_RS = 8e-3;
    static double chargeIExact(double d, double r) {
        if (!(d > 0.2)) return 0;
        const double R = r + DBR_RS; double lo = 0, hi = d / R, i = std::max((d - 0.85) / R, 1e-6);
        for (int it = 0; it < 60; ++it) {
            const double g = R * i + DBR_NVT * std::log1p(i / DBR_IS) - d, dg = R + DBR_NVT / (DBR_IS + i);
            if (g > 0) hi = i; else lo = i;
            double n = i - g / dg; if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
            const bool done = std::abs(n - i) < 1e-12; i = n; if (done) break;
        }
        return i;
    }
    // the same for the charging path's RCH from a table (cubic Hermite on exact values and slopes, every 1/128 V over 0.2..4.2 V: within
    // 1e-10 A, and 1.9e-7 A at the 0.2 V threshold's own step; past 4.2 V, at power-up only, the exact solve): solved per sample it cost 27 % of the engine
    struct ChargeTable {
        static constexpr double D0 = 0.2, H = 1.0 / 128; static constexpr int N = 512;
        double c[N][4];
        ChargeTable() {
            auto f = [](double d, double& s) { const double i = chargeIExact(d, RCH); s = 1 / (RCH + DBR_RS + DBR_NVT / (DBR_IS + i)); return i; };
            for (int k = 0; k < N; ++k) {
                double s0, s1; const double y0 = f(D0 + k * H, s0), y1 = f(D0 + (k + 1) * H, s1);
                c[k][0] = y0; c[k][1] = s0 * H; c[k][2] = 3 * (y1 - y0) - (2 * s0 + s1) * H; c[k][3] = 2 * (y0 - y1) + (s0 + s1) * H;
            }
        }
    };
    static double chargeI(double d) {
        if (!(d > 0.2)) return 0;
        static const ChargeTable T;
        const double t = (d - ChargeTable::D0) * (1 / ChargeTable::H);
        if (t >= ChargeTable::N) return chargeIExact(d, RCH);
        const int k = (int)t; const double f = t - k; const double* c = T.c[k];
        return c[0] + f * (c[1] + f * (c[2] + f * c[3]));
    }
    // (fid05) the reservoirs at rest: the periodic steady state at the secondary's zero crossing (where the engine's phase starts), found
    // once by running the same reservoir model for 2 s at 192 kHz from the constant-voltage balance (where the charging current averaged
    // over a half-cycle is the rest load). + 29.482 V mean (ripple 29.321-29.642), - 29.581 V; ngspice's real supply (supply.py, the same
    // loads) 29.4819 / 29.5808 V mean, ripple 29.321-29.642 / 29.448-29.713. Until fid05 both rails started at VPK - 3 IQ rsup = 30.155 V
    // with IQ = 50 mA (rhythm.py's ideal supply copied it) and the engine's reservoir fell 0.2 V in its first 50 ms to 29.93 V mean (the
    // fixed 0.9 V diode, 50 mA); ngspice's real supply settled at 29.9775 V with 50 mA. (power05) With the speaker protection's 17.155 mA
    // on the + rail (the speaker switch's LED) and the mute pin's 33k: + 29.4376 V, - 29.5805 V here; ngspice 29.4374 / 29.5819 V (the
    // whole netlist with the protection as parts, power_thump.py 3.8-4 s). With the G9EB's 87.86 mA: + 29.2742 V here, 29.2778 ngspice
    // (2026-12-16) both rails together, through the shared primary: chargePair() (below), from each rail's constant-voltage balance
    // with the primary counted twice (the two rails' currents nearly equal), then 2 s of the coupled model
    static double restBal(double iq) {
        double lo = 20, hi = VSEC;
        for (int it = 0; it < 60; ++it) {
            const double m = 0.5 * (lo + hi); double acc = 0; constexpr int K = 4000;
            for (int k = 0; k < K; ++k) acc += chargeIExact(VSEC * std::sin(kPi * (k + 0.5) / K) - m, XF_RSEC + 2 * XF_RPRI);
            if (acc / K > iq) lo = m; else hi = m;
        }
        return 0.5 * (lo + hi);
    }
    static void chargePair(double vsec, double vp, double vn, double& ip, double& in) {
        // Gauss-Seidel on the shared primary's drop, from the last sample's currents: each rail's current through RCH from the
        // secondary less the primary's drop of the other rail's current
        ip = chargeI(vsec - XF_RPRI * in - vp); in = chargeI(vsec - XF_RPRI * ip - vn); ip = chargeI(vsec - XF_RPRI * in - vp);
    }
    static std::pair<double, double> restAt0() {
        double vp = restBal(IQP), vn = restBal(IQN), ip = 0, in = 0; constexpr int FS = 192000; const double k = 1 / (CMAIN * FS);
        for (int n = 0; n < 2 * FS; ++n) {
            chargePair(VSEC * std::abs(std::sin(2 * kPi * 60.0 * n / FS)), vp, vn, ip, in);
            vp += (ip - IQP) * k; vn += (in - IQN) * k;
        }
        return {vp, vn};
    }
    double railRestP() const { static const double v = restAt0().first; return v; }
    double railRestN() const { static const double v = restAt0().second; return v; }
    // SAG (v0.5): the power section's supply given a source impedance. The speaker current (0.1 ohm in the speaker's return, precision
    // full-wave rectifier, 1 V/A, 2k / 1u: 2 ms) times the Sag pot's R_eff (0 to Reff ohms) is the droop that much source resistance
    // would put on the supply, limited at Dmax by the servo's range; a reservoir model follows it: an ideal diode (op-amp) charges C through Ra when the droop must grow (the
    // reservoir giving way under the load, a few ms) and Rr brings it back (the recharge, tens of ms). The pair's +/-15 V regulators
    // take kL of that droop off their reference: the pair's rails, and with them its tail current and swing (the power section's
    // ceiling), come down while the playing loads the amp and come back as it eases. Sag 0: the pot's CCW end (2e-5 of the droop: the engine takes it as none).
    // The regulators feed the pair through 100 ohm and 220 uF on each rail (RVPF / CVPF, RVNF / CVNF; the family's rule R053), so the droop
    // reaches the pair 22 ms late, both rails alike (dsagF).
    static constexpr double SAG_TS = 2e-3, LTP_V = 15.0, RAILF_T = 100.0 * 220e-6;
    struct SagParts { double law = 0, Reff = 42.35, Ra = 33e3, Rr = 100e3, C = 1e-6, kL = 1.0, kP = 22e3 / (2 * 30e3), Dmax = 8.47;   // (v0.5 final, the rulings of 2026-12-16: Sag 10 a brown-out of up to 6 dB where it buys the quarters' margin) the limiter's node at 8.47 V full scale (29.4k), the injection at 1.0 x; its knee Dmax / Reff = 0.2 A as before
#if UH20_TUNE
        SagParts() { if (auto e = std::getenv("SAG_LAW")) law = std::atof(e); if (auto e = std::getenv("SAG_REFF")) Reff = std::atof(e); if (auto e = std::getenv("SAG_DMAX")) Dmax = std::atof(e);
                     if (auto e = std::getenv("SAG_RA")) Ra = std::atof(e); if (auto e = std::getenv("SAG_RR")) Rr = std::atof(e);
                     if (auto e = std::getenv("SAG_KL")) kL = std::atof(e); }
#endif
    } sp;
    double ksag = 0, xsag = 0, isense = 0, dsag = 0, dsagF = 0, ichP = 0, ichN = 0; bool son = false;
    double psin = 0, pcos = 1, rsin = 0, rcos = 1, kres = 0, ksense = 0, kat = 0, krt = 0, krail = 0;   // the default build's phasor and reciprocals

    // PRESENCE (v0.5): one knob, three gangs, flat at 5 (where v0.4.1's Presence 6 was: the same circuit there, to rounding).
    //   gang A, the feedback presence: 0.1 uF + the gang across the global feedback's 4.7k leg (less feedback for the highs,
    //     brighter): 2.0k at 5 (v0.4.1's Presence 6), 60 ohm at 10, 10k at 0. It works as far as the power section's loop
    //     gain reaches, so it fades once the stages clip;
    //   gang B, an active treble shelf (OPA2134 on the +/-15 V rails) between the bass shelf and the Master network, about
    //     2 kHz: flat at 5, a shelf of up to +/-6 dB above and below it (as Mesa's no-feedback presence cuts ahead of the power
    //     section). Ahead of the power section, it shapes the tone at every gain, and its corner sits below the cab simulator's
    //     low-pass, where it is heard;
    //   gang C, the same kind of shelf in the REC jack's active cab simulator, after the power section, as a level-neutral tilt
    //     (+/-5 dB about 2.5 kHz): the line out follows Presence even where the power section clips everything ahead of it flat.
    // (2026-12-13, the rule of 2026-12-09: no controller ships, no digital pots) PRÄSENZ is one shaft of four P11-class modules
    // (Vishay P11 class, conductive plastic), each modelled as its track with PresPots::REND (2 ohm) at each end, no wiper
    // resistance and no steps. The ten digital pots (gang A's two AD5293-20, gang B's four and gang C's five MCP41HV51-103) are gone:
    //   gang A: a 10k specific-taper module as a rheostat (wiper to its CW end) behind 57.6 ohm. Its track is the v0.5 final law,
    //     a monotone cubic (PCHIP, as HÖHEN's) through the round-3 law's points (10.047k at 0, 6.047k at 2.5, 2.047k at 5, 1.366k at
    //     7.5, 0 at 10) taken as sqrt(R^2 + 60^2) (60 ohm at 10, where the digital pots' wipers left it), less the 57.6 ohm and the
    //     module's end: the part spec's table (hardware/BOM.md) is that curve at 5 % rotation. (The round-3 law, 47 + 2000
    //     ((10 - q) / 5)^0.6 above 5, had an infinite slope at 10: a jump 10 -> 0 at clean made an HF burst 34 dB under the note.)
    //   gang B: a 4.7k linear module (Vishay taper A) in a Baxandall treble stage (one OPA2134 half, inverting): 47.5k in and
    //     47.5k back (unity in the lows), the module from the stage's input to its output, its wiper through 47.5k and 1.2 nF to the
    //     inverting input; the other half a unity inverter (two 10.0k). Exactly first order: the wiper's Thevenin (its weights on the
    //     two ends, its source resistance) gives (1 + s tn) / (1 + s td), flat at 5 (the wiper mid-track), +/-6.0 dB at the ends.
    //     Fitted to v0.5 final's shelf (+/-6 dB about 2 kHz, the dB linear in the knob): within 0.12 dB at every frequency over
    //     the travel (the linear track's dB law and the middle's slight drift with the wiper's resistance)
    //   gang C: two 4.7k linear modules in a tilt stage (one OPA2134 half, inverting; the other half a unity inverter): 46.4k in and
    //     46.4k back; module 1 from the stage's input to its output, its wiper through 59.0k and 820 pF to the inverting input (the
    //     highs); module 2 the other way round, its wiper through 137k to the inverting input (the lows). Within 0.04 dB of v0.5
    //     final's tilt (its level 1 / sqrt(A) .. sqrt(A) included) at every frequency over the travel; the summer's level rheostat
    //     is gone (its feedback the Presence 5 value, fixed)
    struct PresPots {
        static constexpr double REND = 2.0;                                                       // each module's end resistance
        static constexpr double A_RS = 57.6, A_RM = 10e3, A_RW = 60;                              // gang A: series E96, module, the law's floor
        static constexpr double B_RA = 47.5e3, B_R3 = 47.5e3, B_P = 4.7e3, B_C = 1.2e-9;          // gang B
        // (2026-12-15, the leakage ruling) CPBK (22 uF film) from the bass shelf's output into gang B's input, RPBK (22k) to ground behind it:
        // a high-pass into the stage's input resistance in the lows, RPA1 to the virtual ground in parallel with the module from input to
        // output (the output -1 times the input there: half the module's ends-to-ends resistance), with RPBK across (0.0447 s, 3.56 Hz)
        static constexpr double PBK_C = 22e-6, PBK_R = 22e3;
        static constexpr double pbkTau() { return PBK_C / (1 / PBK_R + 1 / B_RA + 2 / (2 * REND + B_P)); }
        static constexpr double C_RA = 46.4e3, C_R1 = 59.0e3, C_C = 820e-12, C_R2 = 137e3, C_P = 4.7e3;   // gang C
        static double wiper(double q) { return clampd(1 - clampd(q, 0, 10) / 10, 0, 1); }       // the linear modules' wiper, from the input end
        // a module from end e1 to end e2 driven at both ends: the wiper's weights on e1 and e2 and its source resistance
        static void thev(double a, double P, double& w1, double& w2, double& rth) {
            const double r1 = REND + a * P, r2 = REND + (1 - a) * P, t = r1 + r2; w1 = r2 / t; w2 = r1 / t; rth = r1 * r2 / t;
        }
        static const KnobTaper& lawA() { static const KnobTaper t({0, 2.5, 5, 7.5, 10}, {10047, 6047, 2047, 47 + 2000 * 0.659753955, 0}); return t; }
        // gang A's track: the module's share (0..1) of its 10k at knob q
        static double trackA(double q) { return std::max(0.0, (std::hypot(lawA()(clampd(q, 0, 10)), A_RW) - A_RS - REND) / A_RM); }
        static double rheoA(double q) { return A_RS + REND + A_RM * trackA(q); }
        // gang B (after its inverter): (c0 + c1 s) / (c2 + c3 s)
        static void shelfB(double q, double c[4]) {
            double w1, w2, rth; thev(wiper(q), B_P, w1, w2, rth);
            c[0] = 1; c[1] = B_C * (B_R3 + rth + w1 * B_RA); c[2] = 1; c[3] = B_C * (B_R3 + rth + w2 * B_RA);
        }
        // gang C (after its inverter): (c0 + c1 s) / (c2 + c3 s); module 2 is wired the other way round (its e1 at the output)
        static void tiltC(double q, double c[4]) {
            const double a = wiper(q); double w1i, w1o, r1, w2o, w2i, r2; thev(a, C_P, w1i, w1o, r1); thev(a, C_P, w2o, w2i, r2);
            const double g = 1 / C_RA, y2 = 1 / (C_R2 + r2), gi = g + w2i * y2, go = g + w2o * y2, t1 = C_C * (C_R1 + r1);
            c[0] = gi; c[1] = gi * t1 + w1i * C_C; c[2] = go; c[3] = go * t1 + w1o * C_C;
        }
    };
    static double presenceR(double presence) { return PresPots::rheoA(presence) - PresPots::A_RS + L_RPRS; }   // (L) RPRS 49.9 (the module as built)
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
        LedTable(double Rs, double Vsat, double isUp, double nvtUp, double isDn, double nvtDn, double rsUp, double rsDn) : h(N), H(N) {
            for (int i = 0; i < N; ++i) { const double u = -U0 + i * D, v = softRail(u, -Vsat, Vsat, 0.5); h[i] = v - jk::diodeString(v, Rs, isUp, nvtUp, isDn, nvtDn, rsUp, rsDn) * Rs; }
            H[0] = 0; for (int i = 1; i < N; ++i) H[i] = H[i - 1] + 0.5 * D * (h[i - 1] + h[i]);   // exact for the piecewise-linear h
        }
        double hv(double u) const { if (!std::isfinite(u)) return jk::kNaN; const double x = (std::min(std::max(u, -U0), U0) + U0) / D; const int i = std::min((int)x, N - 2); const double t = x - i; return h[i] + (h[i + 1] - h[i]) * t; }
        double Hv(double u) const {
            if (!std::isfinite(u)) return jk::kNaN;
            if (u <= -U0) return H[0] + h[0] * (u + U0);
            if (u >= U0) return H[N - 1] + h[N - 1] * (u - U0);
            const double x = (u + U0) / D; const int i = std::min((int)x, N - 2); const double t = (x - i) * D;
            return H[i] + h[i] * t + (h[i + 1] - h[i]) * t * t / (2 * D);
        }
    };
    const LedTable& ledTable() const { static const LedTable T(cp.Rs, cp.Vsat, ISLED, NVT1, ISLED2, NVT2, RSLED, RSLED2); return T; }
    double ledU1 = 0, ledH1 = 0; bool ledFresh = true;
#if UH20_TUNE
    static inline const double POST_T = std::getenv("KPOSTT") ? std::atof(std::getenv("KPOSTT")) : 0.5e-3;
#else
    static constexpr double POST_T = 0.5e-3;   // the makeup's smoothing of the glide's 8-sample steps (s): see kpost in update()
#endif
    double cbias = 0, cbiasH = 0, cbiasT = 0, kbias = 1, kclip = 1, kpost = 1; bool biasFresh = true, clipSnap = true, biasSnapPost = true;   // cbiasT: the DAC's setting; cbias: the reference after its 10k / 1u RC
    static double biasFracOf(double clip, double lo, double pw) { return std::pow(clampd((clip - lo) / (10 - lo), 0, 1), pw); }   // the LEDs' bias (tune prototype): the drive's reference offset and the string's output there
#if UH20_TUNE
#define UH20_ENVD(n, d) (std::getenv(n) ? std::atof(std::getenv(n)) : (d))
    static inline const double CBIAS = UH20_ENVD("CBIAS", 0.3), CB_LO = UH20_ENVD("CBLO", 2.5), CB_P = UH20_ENVD("CBP", 1.0), CB_M = UH20_ENVD("CBM", -0.08), CB_SV0 = UH20_ENVD("CBV0", -14.5), CB_SV1 = UH20_ENVD("CBV1", -17.0), CB_LD0 = UH20_ENVD("CBLD0", 2.0), CB_LD1 = UH20_ENVD("CBLD1", 7.0), CB_S0 = UH20_ENVD("CBS0", 3.0), CB_S1 = UH20_ENVD("CBS1", 5.0);
#undef UH20_ENVD
#else
    // (v0.5 final) the LEDs' bias, set by the Clip controller (a DAC on the drive op-amp's and the return buffer's reference), shared in
    // from Clip 2.5, scaled 1 - 0.08 (SUMME - 7.84); until c0 +0.8 V at Clip 10 and SUMME 7.84 with three fade terms (DESIGN: v0.5 final)
    // (c0, the decision 2026-12-11) +0.3 V at Clip 10, faded by Master alone (rule A: Master's own curve times the Clip deck; the
    // severity and LED-drive terms below are TUNE probes only now, as BFX / BFY)
    static constexpr double CBIAS = 0.3, CB_LO = 2.5, CB_P = 1.0, CB_M = -0.08, CB_SV0 = -14.5, CB_SV1 = -17.0, CB_LD0 = 2.0, CB_LD1 = 7.0, CB_S0 = 3.0, CB_S1 = 5.0;
#endif
    static double biasFrac(const Params& q) { return biasFracOf(q.clip, CB_LO, CB_P); }
    // the bias at Clip 10 follows SUMME: 1 - 0.08 (SUMME - 7.84) (biasVolts), faded in over SUMME 3..5 (z below). Until c0 it was also
    // faded out where the stages after the LEDs barely squash (x, the severity) and where the LEDs are driven hard (y); both are TUNE
    // probes now
    double biasFade(const Params& q) const {
        // (c0, the decision 2026-12-11) the shipped fade is Master's alone (z, last); the severity (x) and LED-drive (y) terms
        // below are TUNE probes (BFX=1, BFY=1), off in every build unless set
        // (v0.5, the joint calibration) Master: at low SUMME, over CB_S0..CB_S1: with the power section clean the bias's lopsided edge moved
        // the chord and the Red Rocks riff up against the single-note playing (Volume 8 / Master 3 at Clip 10: chord +1.02 LU, riff
        // +0.97, the notes -0.4..-0.85: no hold could put them all within 1 LU; bias off, -0.65..+0.04), and the string's own
        // asymmetry, now in phase with the J201s' (finding 4), carries the even-order step there by itself (E2 +3.3, C#3 +1.2 dB)
        const double z = clampd((q.master - CB_S0) / (CB_S1 - CB_S0), 0, 1);
#if UH20_TUNE
        const double x = clampd((CB_SV0 - clipSevDb(q)) / (CB_SV0 - CB_SV1), 0, 1);   // (v0.5) clean by the severity: 0 at CB_SV0 (-14.5 dB) and dirtier, 1 at CB_SV1 (-17 dB) and cleaner (near clean the bias alone moved a held E2 1.1 dB of pdl)
        // (touch, 2026-11-30) and where the LEDs are driven hard (the hottest settings, where the holds have run out): there the lopsided
        // edge reached soft picks, and Clip 10 made them as dirty as hard ones (Drive 10 / Master 9.5 -0.6 dB of clean-up, Volume 10 /
        // Master 10 -3.5). The calibrated contexts drive the LEDs at +0.3 dB or less; the fade runs over CB_LD0..CB_LD1 dB
        const double y = clampd((baseLedDriveDb(q) - CB_LD0) / (CB_LD1 - CB_LD0), 0, 1);
        {   // (probe, 2026-12-08, rule A: the bias's multi-knob fade terms) since c0 off by default: BFX=1 adds the severity term, BFY=1 the LEDs'-drive term
            static const bool fx = std::getenv("BFX") && std::atof(std::getenv("BFX")) != 0, fy = std::getenv("BFY") && std::atof(std::getenv("BFY")) != 0;   // (c0) off unless set
            return (fx ? 1 - x * x * (3 - 2 * x) : 1.0) * (fy ? 1 - y * y * (3 - 2 * y) : 1.0) * z * z * (3 - 2 * z);
        }
#endif
        return z * z * (3 - 2 * z);
    }
    double biasVolts(const Params& q) const { return CBIAS * clampd(1 + CB_M * (clampd(q.master, 3, 9.5) - 7.84), 0.5, 1.5) * biasFade(q); }
    static double biasVoltsOf(const Params& q) {   // the release law's SUMME curve alone (biasVolts without the TUNE probes' terms)
        const double z = clampd((q.master - CB_S0) / (CB_S1 - CB_S0), 0, 1); return CBIAS * clampd(1 + CB_M * (clampd(q.master, 3, 9.5) - 7.84), 0.5, 1.5) * z * z * (3 - 2 * z); }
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
    // (fid05) THE NETLIST'S OP-AMP MACRO AT ITS RAILS (rhythm.opamp: x' = SR tanh(2 pi GBW e / SR) - (Gaw / C) (x - srail(x)), output
    // srail(x)), at its own equilibrium (its time constant C / Gaw is 1 ns): v is the output the loop asks for, beta the feedback
    // fraction (e = beta (v - out)). Up to hi - k the output is v exactly; past it the anti-windup holds x - srail(x) at
    // C SR tanh(a e) / Gaw (Gaw = 1), so the output tops out about 0.65 k under the rail (17.82 V for the followers, k 0.25) with a C1
    // corner, where softRail approaches the rail itself (17.98 V): until fid05 the engine's followers and the limiter's makeup ran up to
    // 0.16 V past the netlist's whenever they saturated (a cut-off stage's drain; the makeup on every hard pick), a -45 dB residual at
    // Q3's drain at 0.6 V (now -79 dB). The LM3886 runs the macro itself (LongTailPair::tickZdfCap); the Clip drive and Clip makeup
    // are B-sources in the netlist (memoryless srail: softRail). The +/-13.5 V shelves (SHB, SHP, SHQ) keep softRail: they stay
    // over 6 V inside their knees at every level the tests reach
    // (2026-12-17, the ngrun singular audit) g = C WL / Gaw: the macro's leak (the part's a0, aol.py), so in the linear region the output
    // is v L / (1 + L), L = a0 beta (= csr a beta / g), and at the rail the balance gains - g x; g = 0 is the old infinite DC gain
    // (2026-12-24, speed) the linear region (every sample but a saturated one) in line, where the parts' constants fold; the rest apart
    static inline double opRail(double v, double lo, double hi, double k, double csr, double a, double beta, double g) {
        const double vl = g > 0 ? v * (csr * a * beta / g) / (1 + csr * a * beta / g) : v;
        if (vl >= lo + k && vl <= hi - k) return vl;
        return opRailSat(v, lo, hi, k, csr, a, beta, g);
    }
    static double opRailSat(double v, double lo, double hi, double k, double csr, double a, double beta, double g) {
        if (!jk::fin(v)) return jk::kNaN;   // (2026-12-23) a poisoned input passes on to the divergence guard: the bracketed Newton would turn it finite
        const double vl = g > 0 ? v * (csr * a * beta / g) / (1 + csr * a * beta / g) : v;
        double s = 1, w = v;
        if (vl < lo + k) { s = -1; w = -v; const double t = lo; lo = -hi; hi = -t; }
        if (s * vl <= hi - k) return vl;
        // h(u) = csr tanh(a beta (w - hi + k E)) - (u - k + k E) - g (hi - k + u), E = exp(-u / k), u = x - (hi - k): h falls with u
        if (csr * std::tanh(a * beta * (w - hi + k)) - g * (hi - k) <= 0) return s * (hi - k);
        double u = 0.5 * std::min(w - (hi - k), k), ulo = 0, uhi = w - (hi - k) + 1;
        for (int it = 0; it < 60; ++it) {
            const double E = std::exp(-u / k), th = std::tanh(a * beta * (w - hi + k * E)), h = csr * th - (u - k + k * E) - g * (hi - k + u);
            if (h > 0) ulo = u; else uhi = u;
            const double dh = -csr * (1 - th * th) * a * beta * E - (1 - E) - g;
            double n = u - h / dh; if (!(n > ulo && n < uhi)) n = 0.5 * (ulo + uhi);
            const bool done = std::abs(n - u) < 1e-13; u = n;
            if (done) break;
        }
        return s * (hi - k * std::exp(-u / k));
    }
    static constexpr double OPA_CSR = 1e-9 * 20e6, OPA_A = 2 * kPi * 10e6 / 20e6;   // OPA2197 (rhythm.OPA): C SR (V) and 2 pi GBW / SR (1/V)
    static constexpr double OPA_G = 1e-9 * 2 * kPi * 10e6 / A0_OPA2197;   // its leak C WL (Gaw 1): a0 134 dB
    // the followers (BUF1, BUFD, BUF3: unity feedback). (2026-12-16, the headroom rail) they run from the headroom rail (24 V, LM317 from
    // the + reservoir) to ground, and the JFETs' 18 V is regulated from that rail, so at the rail's guaranteed minimum (22.6 V) less the
    // OPA2197's swing at its load, hot (0.3 V), and the knee (0.25 V) they clear the 18 V's guaranteed maximum (19.3 V) by 2.7 V: no
    // drain can reach their knee at any level or setting, and they are ideal followers (they stopped 0.16-0.2 V short of a cut-off
    // drain on the 18 V supply, a -44 to -50 dB residual the engine had modelled since fid05)
    static double buf(double v) { return v; }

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
        const double k2 = DIFF_R2 / (DIFF_R1 + DIFF_R2);
#if UH20_REFCM
        const double rS = dref.rS(), rD = dref.rD(), gR = (1 - rD) / RefCM::R, d1p = ltp.d1, d2p = ltp.d2;
        const double dp = ltp.tickZdfCap(g1raw, g1rout, gcL, cpl.portG() + gR, cpl.portJ() + (rS + rD * d1p) / RefCM::R, fbD, fbS, fb.Zi, gR, (rS + rD * d2p) / RefCM::R,
                                         k2 * (1 - rD), -k2 * rD, -k2 * rS, DIFF_R1 / (DIFF_R1 + DIFF_R2), -(vnegR - DROP), vposR - DROP, LMK, vnew);
        dref.process(ltp.d1, dp);
#else
        const double rS = dref.outV(0), rD = dref.outV(1) - rS;
        const double dp = ltp.tickZdfCap(g1raw, g1rout, gcL, cpl.portG(), cpl.portJ(), fbD, fbS, fb.Zi, dref.portG(), dref.portJ(), k2, -k2 * rD, -k2 * rS,
                                         DIFF_R1 / (DIFF_R1 + DIFF_R2), OPL_LO, OPL_HI, OPL_K, vnew);   // (L) the OPA2197 on +18 / -15 V
        dref.process(ltp.d1);
#endif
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
#if UH20_DIFF
        vtap = vnew; (void)vp;   // (L) the tap feeds the loop; the speaker is the LM3886's copy of its divided, high-passed self
        { const double u = A_DIV * vtap, y = skb0 * u + sks1; sks1 = skb1 * u - ska1 * y + sks2; sks2 = skb2 * u - ska2 * y; vout = lmPost(y); }
        fb.process(vtap, -ltp.igate2);
#else
        vout = vnew; (void)vp;
        fb.process(vout, -ltp.igate2);
#endif
#if UH20_PROBE
        pr[5] = vp; pr[6] = vout;
#endif
        // rails: full-wave rectified 60 Hz secondary through the supply resistance (winding + Sag) into the reservoirs
        double vsec;
        if constexpr (kRef) {
            ph += 60.0 / (FSI * PR); if (ph >= 1) ph -= 1;
            vsec = VSEC * std::abs(std::sin(2 * kPi * ph));
        } else {   // the same sine from a rotating phasor, re-anchored to the exact phase every cycle
            ph += 60.0 / (FSI * PR);
            if (ph >= 1) { ph -= 1; psin = std::sin(2 * kPi * ph); pcos = std::cos(2 * kPi * ph); }
            else { const double sn = psin * rcos + pcos * rsin; pcos = pcos * rcos - psin * rsin; psin = sn; }
            vsec = VSEC * std::abs(psin);
        }
        if constexpr (kRef) {
            const double il = spkI(vout), ip = (il > 0 ? il : 0) + IQP, in = (il < 0 ? -il : 0) + IQN;
            chargePair(vsec, vposR, vnegR, ichP, ichN);
            vposR += (ichP - ip) / (CRES * FSI * PR);
            vnegR += (ichN - in) / (CRES * FSI * PR);
            // Sag: the speaker current, full-wave rectified and smoothed, sets the current the transconductor pulls from the regulator's
            // adjust node (limited); the rail falls by that current times R2, through R2 || Cadj
            dpp += kdd * (DD_R * (2 * ltp.Vp - ltp.d1 - ltp.d2) / ltp.Rd - dpp); dpn += kdd * (DD_R * (ltp.vt - ltp.Vn) / ltp.Rt - dpn); ltp.Vp = LTP_V - dpp; ltp.Vn = -LTP_V + dpn;
            if (son) {
                isense += (std::abs(il) - isense) / (SAG_TS * FSI * PR);
                const double tg = xsag * sp.Dmax * std::tanh(sp.Reff * isense / sp.Dmax);
                dsag += (tg - dsag) * (1 / (sp.Rr * sp.C) + (tg > dsag ? 1 / (sp.Ra * sp.C) : 0)) / (FSI * PR);
                dsagF += (dsag - dsagF) / (RAILF_T * FSI * PR);
                ltp.Vn += sp.kL * dsagF; ltp.Vp -= sp.kP * sp.kL * dsagF;
            }
        } else {   // the same with the divisions as precomputed reciprocals
            const double il = spkI(vout), ip = (il > 0 ? il : 0) + IQP, in = (il < 0 ? -il : 0) + IQN;
            chargePair(vsec, vposR, vnegR, ichP, ichN);
            vposR += (ichP - ip) * kres;
            vnegR += (ichN - in) * kres;
            dpp += kdd * (DD_R * (2 * ltp.Vp - ltp.d1 - ltp.d2) / ltp.Rd - dpp); dpn += kdd * (DD_R * (ltp.vt - ltp.Vn) / ltp.Rt - dpn); ltp.Vp = LTP_V - dpp; ltp.Vn = -LTP_V + dpn;
            if (son) {
                isense += (std::abs(il) - isense) * ksense;
                const double tg = xsag * sp.Dmax * std::tanh(sp.Reff * isense / sp.Dmax);
                dsag += (tg - dsag) * (tg > dsag ? kat : krt);
                dsagF += (dsag - dsagF) * krail;
                ltp.Vn += sp.kL * dsagF; ltp.Vp -= sp.kP * sp.kL * dsagF;
            }
        }
        UH20_LAP(10);
        return vout;
    }

    // (2026-12-24, speed) one inner sample in six pieces, split at the four preamp JFETs' solves: ampF1..F3 up to the Drive blend (Q1, the
    // Drive stage), ampB1..B3 from the stack on (Q2, Q3, the power section). Nothing after the blend reaches back before it, so ampRun
    // takes the next sample's front beside this one's back, two solves at a time; amp() is the same pieces in the circuit's order
    struct Front { jk::JStage::In in; double vin, b1, bcl0; };
    struct Back { jk::JStage::In in; double b1; };
    inline double amp(double vin) {
        Front F; Back B;
        ampF1(F, vin); q1.tickCap(F.in.vth, F.in.rth, F.in.G, F.in.J, gc1);
        ampF2(F); qd.tickCap(F.in.vth, F.in.rth, F.in.G, F.in.J, gcD);
        ampB1(B, ampF3(F)); q2.tickCap(B.in.vth, B.in.rth, B.in.G, B.in.J, gc2);
        ampB2(B); q3.tickCap(B.in.vth, B.in.rth, B.in.G, B.in.J, gc3);
        return ampB3(B);
    }
    // n samples in place
    inline void ampRun(double* h, int n) {
#if UH20_PROBE || UH20_PROFILE
        for (int k = 0; k < n; ++k) h[k] = amp(h[k]);
#else
        Front F; Back B;
        ampF1(F, h[0]); q1.tickCap(F.in.vth, F.in.rth, F.in.G, F.in.J, gc1);
        ampF2(F); qd.tickCap(F.in.vth, F.in.rth, F.in.G, F.in.J, gcD);
        double b1 = ampF3(F);
        for (int k = 0; k + 1 < n; ++k) {
            ampB1(B, b1); ampF1(F, h[k + 1]); jk::JStage::tickCap2(q1, F.in, gc1, q2, B.in, gc2);
            ampB2(B); ampF2(F); jk::JStage::tickCap2(qd, F.in, gcD, q3, B.in, gc3);
            b1 = ampF3(F); h[k] = ampB3(B);
        }
        ampB1(B, b1); q2.tickCap(B.in.vth, B.in.rth, B.in.G, B.in.J, gc2);
        ampB2(B); q3.tickCap(B.in.vth, B.in.rth, B.in.G, B.in.J, gc3);
        h[n - 1] = ampB3(B);
#endif
    }
    inline void ampF1(Front& F, double vin) {
        // Q1: while its gate conducts, the clamp and the stage are solved together for this sample's source voltage (round 5)
        // (round 7) every J201 with its junction capacitances (JStage::tickCap), its gate's network and its gate's conduction solved together
        // (v0.5, the onset fold) the input follower (an OPA1655 on +/-15 V, within its swing) drives Q1's gate DC-coupled through the 100R
        // stopper: a hot pick's gate current comes from the op-amp and charges no capacitor. With the 100 nF at the gate (its 1M leak a
        // 0.1 s network) it did: every pick over about 1.5 V peak shifted Q1's bias for the next 0.1 s, and the output's level FELL as the
        // pick got harder (the onset fold: up to 6 dB lost from +5 to +12 dB over the Red Rocks riff's hardest pick, every cell)
        const double vbi = softRail(rN0.injV(vin), -13.5, 13.5, 0.5);
        F.vin = vin; F.in = {vbi, IN_STOP, 0, 0};   // drain drives an op-amp follower only
    }
    inline void ampF2(Front& F) {
        const double d1 = q1.vd;
        rN0.process(F.vin, 0.0);
        double b1 = buf(d1);
#if UH20_PROBE
        pr[7] = b1;
#endif
        // (round 9) the Clip stage's 2.2 uF input coupling charges whether or not Clip is on (its op-amp's input is always connected), so
        // switching Clip in starts from a settled state (a stale state stepped at the switch: an HF burst 40-44 dB under the note)
        const double cinOut = ccin.process(b1 - q1.vd0);
        if (con) {   // CLIP: Q1's follower -> 2.2 uF -> drive stage (G) -> Rs -> the LEDs -> buffer -> 1 / G -> buffer, back at the follower's level
            // (the op-amp's output saturates smoothly within 0.5 V of its swing, as an output stage does: a hard clamp aliased)
            // the drive and the product drive x return glide; the return is their ratio, so the small-signal gain never leaves its setting mid-glide
            cbias += (cbiasT - cbias) * kbias; cbiasH = cbias; gDrv += (gDrvT - gDrv) * kclip; gProd += (gDrvT * gMkT - gProd) * kclip; gMk = gProd / gDrv; kX += (kXT - kX) * kclip;
            // CLA (an OPA2197 follower) within its swing about the block's rest; CLIP-D's summing node is passive (its Thevenin in Rs), so
            // the drive is CLA's output times the gang; the strings return to -cbias (SUMME-B / CLIP-B's follower)
            const double cla = softRail(CK * cinOut, CL_LO, CL_HI, 0.5), vo = gDrv * cla, u = vo + cbias, v = u; ledV = v;   // v: the voltage across Rs and the strings
            double cro;
            if (ledFresh) { ledFresh = false; ledU1 = u; ledH1 = ledTable().Hv(u); }   // (the gangs are snapped at the switch-in: see update())   // switched in: the antiderivative starts at this sample
            // the strings: an LED and two 1N4148s conduct on the positive swing, two LEDs in series on the negative (v0.5 finding 4; c0)
            // (alias_music, 2026-11-29) the op-amp's rails and the LEDs are memoryless together (the voltage after Rs as a function
            // of the drive u), so they run with first-order antiderivative anti-aliasing over an exact table of that function and its
            // integral (ledTable: the diode string solved exactly): at Clip 10 and high gain the drive G is large and the LEDs' knee,
            // sampled at the inner rate, aliased into the band below 200 Hz (8x against 32x: -72 dBFS where the riff leaves it empty)
            // (v0.5 final: superseded. On today's engine the exact solve is the better of the two on real playing: alias_music passes at
            // every hot corner, worst -21.7 dB, and the music NMR at Volume 10 / Master 10 / Clip 10 is -38.2 dB against ADAA's -11.8)
            // (v0.5, CI 46393772771) the 8x reference build (UH20_REFERENCE: the general solvers, test-only) runs the same LED solve as the
            // engine, so it renders the goldens exactly. (v0.5 final) every build now solves the string exactly (see UH20_LED_EXACT)
            if constexpr (kLedExact) {
                // (v0.5, finding 4; c0) the positive string (LED + 2 x 1N4148) on the positive swing, the LED pair on the negative. ledSym
                // (TEST ONLY, never set by the plug-in: the sanity suite's counterfactual) makes the string symmetric: 1 = one LED each
                // way (kept through c0 for clip_wide's continuity, the suite's and the 2026-12-11 decision), 2 = the pair each way
                const double il = stringsOffTest ? 0.0 : ledSym == 0 ? led.solve(v, cp.Rs + RSLED, cp.Rs + RSLED2, ISLED, NVT1, ISLED2, NVT2)
                                : ledSym == 1 ? jk::diodeString(v, cp.Rs, LED_IS, 2 * jk::VT, LED_IS, 2 * jk::VT, LED_RS, LED_RS) : jk::diodeString(v, cp.Rs, ISLED2, NVT2, ISLED2, NVT2, RSLED2, RSLED2);
                cro = softRail(gMk * (vo - il * cp.Rs), CL_LO, CL_HI, 0.5);   // CLIP-R (CLR)
            } else {
                cro = gMk * (ledAdaa(u) - cbiasH);
            }
            // CLIP-X: the clean lug is CLA through CX into the track (CLA - CLR high-passed at CX (R + 2 RE)), the wiper kX of the way to
            // CLR's output; CLX, then the output stage CO about its own fixed rest (the reference follower is gone from the circuit, so the
            // input coupling's 0.72 Hz corner stays in the path)
            const double xc = cxc.process(cla - cro);
            b1 = q1.vd0 + CKR * softRail(ClipPots::clxGain() * (cro + (1 - kX) * xc), CL_LO, CL_HI, 0.5);
        }
        if (upShare() > 0 && upAt() == 0) b1 = q1.vd0 + upA * (b1 - q1.vd0);   // (probe) the upstream hold ahead of the Drive stage
        UH20_LAP(2);
        {   // DRIVE: Q1's follower -> Drive pot -> the cascaded J201 -> its own follower, in place of Q1's
            // (v0.5, the silence_moves gate) the branch runs at every setting, as in the hardware: the limiter and the stage are powered and
            // fed from Q1's follower whether or not the pot's switch routes them to the stack, so switched in they are at the operating
            // point the circuit holds. Started from a reset limiter and a computed drain voltage on each switch-in, the stage sat 1.3 V off
            // its rest, the blend read that offset in as the pan rose, and a Drive 0 -> 10 ramp in silence popped at -56 dBFS
            // the gate conducts when driven hard: solve it against the network's Thevenin at the gate and put that current back
            // into the network, so the coupling capacitor charges (bias shift) as in the circuit
            // (v0.5 round 4) a unity inverting buffer about the follower's rest feeds the Drive pot, so the Drive stage's output has the
            // clean path's polarity (for the blend below) while every harmonic keeps its sign against the stages after it
#if UH20_INV_AFTER
            const double bi = LM_REST + limiter(b1);   // (round 9) the limiter's makeup feeds the Drive pot directly; the inverter follows the Drive stage
            const double bcl0 = b1;
#else
            const double bi = buf(LREF - limiter(b1));   // (round 9) the limiter, then the unity inverting buffer, about the mid-rail reference
#endif
            F.b1 = bi; F.bcl0 = bcl0; F.in = {dN.injV(bi) + dp.Vb, dN.Zi, dL.portG(), dL.portJ()};
        }
    }
    inline double ampF3(Front& F) {
        double b1;
        {
            dp1 += kdd * (DD_R * iDd1() - dp1); q1.Vdd = qd.Vdd = VPRE - dp1;
            const double bi = F.b1, bcl0 = F.bcl0, bs = buf(qd.vd);
#if UH20_PROBE
            pr[8] = bs; pr[9] = bi;
#if UH20_PROBE_GATE
            pr[1] = dN.injV(bi) + dp.Vb - qd.igate * dN.Zi;   // (probe) the Drive J201's gate (its Thevenin less the gate current's drop)
#endif
#endif
            dN.process(bi, -qd.igate);
            dL.process(qd.vd);
            // (v0.5 round 4) a digital pot the MCU sets from the Drive pot blends: over the first DBLEND of its travel it pans from Q1's follower to the
            // Drive stage (fed through the inverting buffer above, so it is at the clean path's polarity), so just past the switch the amp
            // is the clean amp and the Drive stage's gain and voicing come in gradually (switched in at once, its own voicing moved
            // the spectrum 4-6 dB in the first unit of the knob)
            // the summer reads each branch about its own reference, the branch through 1M / 10u (rhythm.py's rf1 and rfd): the coupling the
            // circuit has, where the engine used the computed rest voltages (exact only at a settled operating point)
            rf1 += (bcl0 - rf1) * krf1; rfd += (bs - rfd) * krfd;
            {   // DRV-B's pan, at every setting (2026-12-16: the Drive switch and its fade are gone)
#if UH20_INV_AFTER
                const double bcl = LIM_SHARED ? lClean : bcl0 - rf1;   // (round 9) the blend's clean branch: Q1's follower, or (shared) the limiter's node at unity
                const double ac = (1 - dw) * bcl - dw * dop * (bs - rfd);
#else
                const double ac = (1 - dw) * (bcl0 - rf1) + dw * (bs - rfd);
#endif
                b1 = rf1 + ac;
            }
        }
        UH20_LAP(3);
        return b1;
    }
    inline void ampB1(Back& B, double b1) {
        // (v0.5 round 6) every gate's conduction current goes back into its network, as at the Drive stage since v0.3.1: a gate driven
        // past its source charges its coupling capacitor and the stage's bias shifts, as in the circuit (ngspice: the pair's first gate
        // sits about 1 V low at Volume 10 / Master 10). Before, Q2's, Q3's and the pair's clamps held the gate without the current
        // reaching the capacitors. Q2's drain load sees Q3's gate current from the sample before (it reaches Q2's drain only through 22 nF)
        // (2026-12-15, topology B) one network from the drain follower to Q2's gate: the gate current goes back into the stack, the trim and LAUT
        const double r2 = rN1.Zi, w = ((upShare() > 0 && upAt() == 1) ? rN1.injV(b1) * upA : rN1.injV(b1)) + r2 * vt2 / Q2_RG;   // (probe) the upstream hold at Q2's gate
        UH20_LAP(5);
        B.b1 = b1; B.in = {w, r2, rN2.portG(), rN2.portJi(vt3 * gPad - ig3)};
    }
    inline void ampB2(Back& B) {
        const double d2 = q2.vd; dp2 += kdd * (DD_R * (q2.Vdd - d2) / q2.Rd - dp2); q2.Vdd = VPRE - dp2;
        const double i2 = vt2 / Q2_RG - q2.igate, vg2 = rN1.injV(B.b1) + rN1.Zi * i2; rN1.process(B.b1, i2); vt2 += kt2 * ((vg2 - vt2) / Q2_RG - vt2 / TQ_R);
        UH20_LAP(6);
        double r3 = rN2.Zi, g3 = rN2.injV(d2) + r3 * vt3 * gPad;
#if UH20_PROBE
        pr[0] = d2; pr[1] = g3;
#endif
        UH20_LAP(4);
        // (round 7) Q3 and its follower: the stage solved with its junction capacitances (v0.5 round 5's memoryless table of the stage, run
        // through ADAA, cannot carry their charge); its drain drives the op-amp follower only
        q3.fbK = -c3Beta; q3.fbC = c3Beta * c3m;   // v_cm = -beta (v_d - m)
        B.in = {g3, r3, 0, 0};
    }
    inline double ampB3([[maybe_unused]] Back& B) {
        const double vd3 = q3.vd, d2 = q2.vd; ig3 = q3.igate; dp3 += kdd * (DD_R * (q3.Vdd - vd3) / q3.Rd - dp3); q3.Vdd = VPRE - dp3;
        double b3;
        {   // (C3) the inverter, the summer (its rails: an OPA2197 half on +18 / -15 V, about 0 V)
            const double w = -C3_GI * (vd3 - c3m), vcm = q3.fbC + q3.fbK * vd3;
            const double i2 = (vcm - c3vC2 - c3i2 / c3g2) / (C3_R2 + 1 / c3g2);
            c3vC2 += (i2 + c3i2) / c3g2; c3i2 = i2; c3m += c3kInv * (vd3 - c3m);
            b3 = q3.vd0 + softRail(-C3_RF * (w / C3_R1 + i2), -14.98, 17.98, 0.25);
        }
        { const double i3 = vt3 * gPad - ig3, vg3 = rN2.injV(d2) + rN2.Zi * i3; rN2.process(d2, i3); vt3 += kt3 * ((vg3 - vt3) * gPad - vt3 / TQ_R); }
#if UH20_PROBE
        pr[2] = B.in.vth; pr[3] = q3.vd;
#endif
        UH20_LAP(7);
        // (v0.5 final, the review) the shelves are AC-coupled (10 uF film into 1M to ground) and run on +/-15 V about 0 V: an op-amp at the
        // follower's 11.9 V rest could not swing up on those rails (the netlist's ideal stages had none). The coupling's high-pass (16 mHz)
        // is the same response the old 1M / 10 uF rest reference gave; the swing limits (+/-13.5 V) are now about the coupled signal
        if (BS_POS == 2) { bref += (b3 - bref) * kbref; b3 = q3.vd0 + bassShelf(b3 - bref); }
        { const double x = b3 - q3.vd0; pbk += (x - pbk) * kpbk; b3 = q3.vd0 + (x - pbk); }   // (2026-12-15) CPBK into the Presence stage's input (PresPots::pbkTau)
        // (2026-12-16) SHP and SHQ: OPA2197 halves on +18 / -15 V; the inverter takes the treble stage's output the other way round,
        // so the pair's common window is +/-14.98 V
        if (pshelf) b3 = q3.vd0 + softRail(psh.process(b3 - q3.vd0), -14.98, 14.98, 0.25);   // Presence gang B (flat at 5: bypassed), within its rails (saturating smoothly)
        // (v0.6, HALL) analog 3-spring reverb (9EB3C1B) tapped from SHP (pbx) and summed into SHQ's virtual ground (RMXR = 10k), ahead of
        // SUMME so both REC and AMP hear it; at HALL = 0 skipped completely (bit-for-bit dry parity, zero CPU overhead).
        if (p.reverb > 0 || tgt.reverb > 0) {
            const double dry = b3 - q3.vd0;
            b3 = q3.vd0 + softRail(dry + springRev.tick(dry), -14.98, 17.98, 0.25);
        }
        // (2026-12-17, R108) the Presence stage's output (half level) runs through SUMME and its mute; MK is the x2
        postG += (postGT - postG) * kpost;
        // the makeup stage (unity at Clip 0): (v0.5, the joint calibration) a follower, a 1/2 divider (10k / 10k, driven by the follower)
        // and a non-inverting stage at 1 + R / 324 ohm (R: an AD5293-20 rheostat), so the controller sets -4.5..+30 dB (some settings want
        // the level after the LEDs taken down); each op-amp within its swing
        const double vmk = opRail(MK_K * rN3.process(b3), -14.98, 17.98, RAILK, OPA_CSR, OPA_A, 1 / MK_K, OPA_G);   // (2026-12-17, R108) MK: C3's make-up, a non-inverting x2 (RMKF = RMKG), OPA2197 on +18 / -15 V: the netlist's macro at its rails (opRail, beta 1/2)
        const double g1raw = rN4.injV(vmk), g1rout = rN4.Zi;
#if UH20_PROBE
        pr[7] = vmk;   // (probe) the makeup stage's output
#endif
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
#if UH20_TUNE
        { static const bool noig = std::getenv("NOIGL") != nullptr; if (noig) igL = 0; }
#endif
        rN4.process(vmk, -igL / PR);   // the pair's first gate current (its mean over the power section's samples) charges the coupling network
        // outputs: REC = the speaker voltage through the 1/20 divider into the cab simulator; AMP = the same, uncabbed
        const double y = vo * KREC;
        // the cab simulator runs whichever jack is read, so switching to REC starts it settled, not from stale states
        double c = chp.process(y * csc);
        c = c + a1 * cp1.process(c) + a2 * cp2.process(c);
        c = clp2.process(clp1.process(c));
        if (pshelf) c = rsh.process(c);   // Presence gang C: the tilt stage after the cab simulator (flat at 5: bypassed)
        UH20_LAP(11);
        if (ofade > 0) {   // the REC / AMP switch moving while playing: a 10 ms crossfade (a plug-in need not click where a jack would)
            const double w = (double)--ofade / OFADE, rec = p.output == 1 ? w : 1 - w;
            return rec * c + (1 - rec) * y;
        }
        return p.output == 1 ? y : c;
    }

    // the Master pot's network (Q3's follower -> 4.7k -> 1u -> 4.7k -> Master -> 1u -> the pair's gate), rebuilt alone while SUMME glides
    // near 0 (see tick)
    // (2026-12-14, no digital pots) LAUT's and SUMME's level pots are plain modules (Pots::levelTop / levelBottom; DESIGN "LAUT and SUMME on
    // plain pots"). 0 is silent by the knob's own end: at the CCW stop the level module's wiper rests on its termination (-94 dB) and the
    // shaft's mute module (Pots::muteShare) on its own (LAUT -74, SUMME -94 dB more); the law runs continuously into both, so there is no
    // switch and no step to soften (the J113 mutes and their DAC are gone)
    // (v0.5, the proportional Clip law) each network's parts come from one builder, used by the time-domain network (jk::Network) and
    // by its small-signal twin (jk::AcNet, gainTotalDb): the two cannot drift apart
    // the level module's legs at knob k (TUNE: VOL_LAW / MAS_LAW put a catalogue 100k pot in its place)
    static void levelLegs(double k, const char* tuneKey, double& top, double& bot, bool laut = false) {   // laut: LAUT's own module (Pots::lautShare)
        if (laut) { const double sh = Pots::lautShare(k); top = Pots::lautTop(sh); bot = Pots::lautBottom(sh); }
        else { const double sh = Pots::masterShare(k); top = Pots::levelTop(sh); bot = Pots::levelBottom(sh); }
#if UH20_TUNE
        if (const char* c = std::getenv(tuneKey)) { const double v = catLaw(c, k / 10); top = Pots::RE + 100e3 * (1 - v); bot = Pots::RE + 100e3 * v; }
#else
        (void)tuneKey;
#endif
    }
    template <class Net> static void netMaster(Net& n, double master) {
        double top, bot; levelLegs(master, "MAS_LAW", top, bot);
        n.clear(); n.rs = 4700; n.inj = -1; n.C(0, 1, 1e-6); n.R(1, 2, Pots::SUM_R4); n.R(2, -1, 1e9);   // RTH3 4.7k (the source), C4, R4
        // SUMME: RMS (SUM_RT) into its module's top lug, the wiper (3) straight to the mute module's top lug (the makeup stage's
        // 100k bias), whose wiper (4) is the makeup stage's input
        n.R(2, 3, top); n.R(3, -1, bot); n.R(3, 4, Pots::muteTop(master, Pots::MUTE_RM)); n.R(4, -1, Pots::muteBottom(master, Pots::MUTE_RM)); n.out = 4;
    }
    void masterNet(double master, double fs) { if (bfMaster.moved(false, {master})) { netMaster(rN3, master); rN3.build(fs); } }

    // ---- the networks' builders (v0.5, the proportional Clip law): the time-domain networks (update) and their small-signal twins
    // (gainTotalDb) take their parts from these, so the two are the same netlist by construction
    // (v0.5, the onset fold) the jack's 100 nF into the input follower's 1M: the follower's input node (no current flows into it)
    template <class Net> static void netIn(Net& n) { n.clear(); n.rs = 1; n.inj = 1; n.C(0, 1, CIN0); n.R(1, -1, IN_R); n.out = 1; }
    template <class Net> static void netQ1Src(Net& s, double shiftPos) {
        s.clear(); s.R(0, 1, 3300); s.R(1, -1, 1500); s.C(1, -1, 0.68e-6); s.C(1, 2, 22e-6); s.R(2, -1, std::exp(std::log(TIEF_BLEED) * (1 - shiftPos)));
    }
    struct StackLegs { double vol = -1, tre = -1, bas = -1, mid = -1, bri = -1, vTop = 0, vBot = 0, mTop = 0, mBot = 0, tUp = 0, tLo = 0, rBas = 0, rMid = 0, rBri = 0; };
    mutable StackLegs legs;
    template <class Net> void netStack(Net& n, const Params& p, double brightPos) const {
            StackLegs& g = legs;   // each pot's resistances, worked out again only when its knob has moved
            if (g.vol != p.volume) { levelLegs(p.volume, "VOL_LAW", g.vTop, g.vBot, true); g.mTop = Pots::lautMuteTop(p.volume); g.mBot = Pots::lautMuteBottom(p.volume); g.vol = p.volume; }
            if (g.tre != p.treble) { g.tUp = Pots::trebleUp(p.treble); g.tLo = Pots::trebleLo(p.treble); g.tre = p.treble; }
            if (g.bas != p.bass) { g.rBas = Pots::bassR(p.bass); g.bas = p.bass; }
            if (g.mid != p.middle) { g.rMid = Pots::middleR(p.middle); g.mid = p.middle; }
            if (g.bri != brightPos) { g.rBri = std::exp(std::log(1e9) * (1 - brightPos) + std::log(1.0) * brightPos); g.bri = brightPos; }
            const double vTop = g.vTop, vBot = g.vBot;   // (round 9c) LAUT on the same gentler top as SUMME; (2026-12-14) its module
            // every pot <= 100k: the network is the original scaled by 1/10 (R) and 10 (C), driven by the drain's follower through
            // 6.8k (Q1's 68k drain resistance / 10), so its transfer is unchanged
            n.clear(); n.rs = 6800; n.inj = 11;   // out and inj: Q2's gate (11), whose current goes back into the network
            n.R(0, 1, 470);                           // 1 = A (stack input)
            n.C(1, 2, 2.5e-9);                        // 2 = treble top
            // (2026-12-13, the pots as built) HÖHEN, MITTEN and TIEFEN are plain pot modules made to their laws (Pots): HÖHEN's track from
            // its top lug to the wiper and on to its bottom lug, TIEFEN's and MITTEN's rheostats, each with its end resistance
            n.R(2, 3, g.tUp); n.R(3, 4, g.tLo);     // 3 = treble wiper (w), 4 = treble bottom
            n.R(1, 5, 10e3);                          // 5 = x (slope)
            n.C(5, 4, 1e-6); n.R(4, 6, g.rBas); n.C(5, 6, 0.47e-6); n.R(6, -1, g.rMid);   // 6 = mid
            n.R(3, 7, vTop); n.R(7, -1, vBot); {   // LAUT: LAUT_RT into its module's top lug, the wiper (7) to its mute module. HELL (bright): BRIGHT_C in series with BRIGHT_R from the Volume pot's top (3) to its wiper (7), via node 9; the switch's
                    // contact is a resistance the plug-in glides from open to closed over the glide time, so it neither clicks nor pops
                    const double rc = g.rBri;
                    n.C(3, 9, BRIGHT_C); n.R(9, 7, BRIGHT_R + rc);
                }    // 7 = volume wiper
            // (2026-12-15, topology B) LAUT's mute module (MUTE_RV), its CW lug on the level wiper (7), its wiper (8) driving the trim
            n.R(7, 8, Pots::LAUT_RSER + g.mTop); n.R(8, -1, g.mBot);   // LAUT_RSER (0) in series with its CW lug
            // (round 9) the crunch's bass trim, ahead of Q2 and Q3 (where the crunch's low E broke up as early as the high one: P3): Q2's
            // coupling is 15n alone in parallel with 205n through LAUT's trim module and 68n through ANTRIEB's, into Q2's 100k gate
            // leak: a shelf that takes about 4 dB off the low E against the high E; r at its 2 ohm end below Volume 5 (the clean keeps its 220n).
            // (2026-12-15, topology B) unscaled and unbuffered again, as round 9 built it: no follower, no replica
            n.C(8, 11, BT_CA); n.C(8, 10, BT_CB); n.R(10, 11, bassTrimV(p.volume)); n.C(8, 12, BT_CD); n.R(12, 11, bassTrimD(p.drive)); n.R(11, -1, 100e3);     // 11 = Q2 gate
            n.out = 11;
    }
    // (probe) a TUNE build's env override of a part value; the release build uses the value as written
    static double tuneV(const char* k, double v) {
#if UH20_TUNE
        if (auto x = std::getenv(k)) return std::atof(x);
#else
        (void)k;
#endif
        return v; }
    template <class Net> static void netQ23Src(Net& s) { s.clear(); s.R(0, -1, 2200); s.C(0, -1, tuneV("Q23CS", 22e-6)); }
    // (C3) Q3's source network: node 0 CS3's bottom (the follower, v_cm), node 1 the source (2.2k to ground, CS3 to node 0)
    template <class Net> static void netQ3SrcC3(Net& s) { s.clear(); s.C(0, 1, tuneV("Q23CS", 22e-6)); s.R(1, -1, 2200); }
    // (C3) beta for a setting: today's hold as the netlist delivered it at Q3 (conv-clip 743f0f3's holdLaw: the law's hold made 0.14 dB
    // deeper at Clip 10 by Q2's drain (47k || the J201's rd) feeding the old pad, which the makeup was solved with; on CLIP-H's 10k
    // module, RE at each end), as a feedback factor F = 1 / k, on C3's module law (pots.c3_share). rhythm.c3_F is the netlist's side
    static constexpr double C3_HR = ClipPots::HR;
    double c3BetaFor(const Params& q) const {
        const double kl = holdLaw(q);
        const double uh = clampd((kl * (C3_HR + 2 * C3_RE) - C3_RE) / C3_HR, 0, 1), F = (C3_HR + 2 * C3_RE) / (C3_RE + C3_HR * uh);
        const double pw = clampd(((F - 1) / C3_G0 / C3_GI * (2 * C3_RE + C3_RMOD) - C3_RE) / C3_RMOD, 0, 1);
        return C3_GI * (C3_RE + C3_RMOD * pw) / (2 * C3_RE + C3_RMOD);
    }
    template <class Net> static void netPad(Net& n, double padRes) { n.clear(); n.rs = 1; n.inj = 2; n.C(0, 1, 22e-9); n.R(1, 2, 100e3); n.R(2, -1, padRes); n.out = 2; }
    template <class Net> static void netPairIn(Net& n) { n.clear(); n.rs = 1; n.R(0, 1, G1_STP); n.R(1, -1, G1_RL); n.inj = 1; n.out = 1; }
    template <class Net> void netDriveSrc(Net& s) const { s.clear(); s.R(0, -1, dp.Rs); if (dp.Cs > 0) s.C(0, -1, dp.Cs); }
    template <class Net> void netDriveLoad(Net& n) const { n.clear(); n.rs = 1; n.C(0, -1, dp.Cd); n.out = 0; }
#if UH20_TUNE
    // (probe) ANTRIEB's modules off nominal, one module at a time or together (hardware/verify/antrieb_pots.py's corners): ANT_<m>_TAU (its
    // electrical travel, a fraction: the rotation stretched about the middle; the stops stay terminations), ANT_<m>_OFF (its rotation
    // offset, knob units), ANT_<m>_EPS (its share x (1 + eps) off its lands: conformity), ANT_<m>_TOT (its total x (1 + tot)); m: P, B, O,
    // T, D (PAD-D), V (PAD-V, on LAUT: Volume)
    struct AntErr { double tau = 0, off = 0, eps = 0, tot = 0; };
    static const AntErr& antErr(int m) {
        static const std::array<AntErr, 6> e = [] {
            std::array<AntErr, 6> a{}; const char* nm = "PBOTDV";
            for (int i = 0; i < 6; ++i) {
                auto g = [&](const char* f, double& v) { char k[32]; std::snprintf(k, sizeof k, "ANT_%c_%s", nm[i], f); if (const char* x = std::getenv(k)) { v = std::atof(x); std::fprintf(stderr, "UH20_TUNE applied: %s=%.9g\n", k, v); } };
                g("TAU", a[i].tau); g("OFF", a[i].off); g("EPS", a[i].eps); g("TOT", a[i].tot);
            }
            return a; }();
        return e[m];
    }
    static double antKnob(double x, int m) {   // the rotation module m sees for the knob x
        // P11 (51031): mechanical travel 300 +/- 5 degrees, electrical 270 +/- 10: the stops sit >= 12.5 degrees (0.46 of a number) past
        // the 0 and 10 marks, and past the track's end the wiper rests on the termination. So a long unit (tau > 0) does not reach its
        // ends at the marks (the player turns on past them), and a short one (tau < 0) sits on its termination before them (clamped)
        const AntErr& a = antErr(m); if (a.tau == 0 && a.off == 0) return clampd(x, 0, 10);
        return clampd(5 + (x - 5) / (1 + a.tau) + a.off, 0, 10);
    }
    static double antD(double d, int m) { const AntErr& a = antErr(m); return (a.tau == 0 && a.off == 0) ? d : driveTaper(antKnob(driveKnobFor(d), m)); }
    static double antS(double s, int m) { return clampd(s * (1 + antErr(m).eps), 0, 1); }
    static double antR(int m) { return 1 + antErr(m).tot; }
#else
    static double antKnob(double x, int) { return clampd(x, 0, 10); }
    static double antD(double d, int) { return d; }
    static double antS(double s, int) { return s; }
    static constexpr double antR(int) { return 1; }
#endif
    // ---- ANTRIEB's laws (each module's table is made to one: the firmware's laws, unchanged) and the modules' shares (AntPots)
    // DRV-P: the share below the wiper. (The AD5292's floors, potPos, are gone: 2 ohm ends instead, 0.0005 dB at the knob's 0.)
    double drivePot(const Params& p) const {
        double s = levelLaw(clampd(antD(p.drive, 0), 0, 10) / 10);
#if UH20_TUNE
        if (const char* k = std::getenv("DRV_LAW")) s = catLaw(k, antKnob(driveKnobFor(p.drive), 0) / 10);
#endif
        return antS(s, 0);
    }
    template <class Net> void netDrive(Net& n, double s) const {   // s: DRV-P's share below its wiper
        const double R = AntPots::RP * antR(0), top = Pots::RE + R * (1 - s), bot = Pots::RE + R * s + dp.Rbot;
        n.clear(); n.rs = 1000; n.inj = 4; n.C(0, 5, dp.Cblk); n.C(5, 1, dp.Cc); n.R(5, 1, dp.Rsh); if (dp.Rtop > 0) n.R(1, 2, dp.Rtop); else n.R(2, -1, 1e15); n.R(dp.Rtop > 0 ? 2 : 1, 3, top); n.R(3, -1, bot);
        n.R(3, 4, dp.Rstop + dp.Rgf + dp.Rgv * s); n.out = 4;
    }
    template <class Net> void netLim(Net& n) const { n.clear(); n.rs = 1; n.inj = 2; n.C(0, 3, lp.Cblk); n.C(3, 1, lp.Cin); n.R(3, 1, lp.Rsh); n.R(1, 2, lp.Ra); n.R(2, -1, lp.Rb); n.out = 2; }
    template <class Net> void netCpl(Net& n) const { n.clear(); n.rs = 1; n.C(0, -1, CCOMP); n.C(0, 1, 1e-6); n.R(1, -1, 47e3); n.out = 1; }
    template <class Net> static void netRef(Net& n) { n.clear(); n.rs = REF_R; n.C(0, -1, REF_C); n.out = 0; }
    template <class Net> static void netFb(Net& n, double presence, double shiftPos) {
        n.clear(); n.rs = PW_FBR; n.inj = 1; n.R(0, 1, std::exp(std::log(1.0) * (1 - shiftPos) + std::log(DEEP_R) * shiftPos)); n.C(0, 1, DEEP_C); if (UH20_FB_DC > 0) {   // 4.7k -> the DC block -> (round 7c) TIEF's second contact: shorted out, open in it puts TIEF_C in series
              n.R(1, 3, L_RFB); n.C(3, 4, UH20_FB_DC); n.R(4, -1, std::exp(std::log(1.0) * (1 - shiftPos) + std::log(1e9) * shiftPos)); n.C(4, -1, TIEF_C);
          } else n.R(1, -1, L_RFB); n.C(1, 2, 0.1e-6); n.R(2, -1, presenceR(presence)); n.out = 1;
    }
    // the threshold's law (V): the round 9-10b firmware's, as DRV-T's table is made to it: the old third gang (Thr (Rtop + 100k + Rbot) /
    // (100k dv + Rbot), dv on the AD5292's law), the raise LIM_LO_DB below ANTRIEB LIM_DA easing out by LIM_DB (the limiter rides the
    // lead, not the blend), the hold LIM_HI_DB eased over LIM_HA..LIM_HB
    double limThresholdLaw(double d) const {
        double dv = potPos(levelLaw(d / 10));
#if UH20_TUNE
        if (const char* k = std::getenv("DRV_LAW")) dv = potPos(catLaw(k, driveKnobFor(d) / 10));
#endif
        const double rbt = lp.RbotT > 0 ? lp.RbotT : dp.Rbot; double v = lp.Thr * (lp.RtopT + 100e3 + rbt) / (100e3 * dv + rbt);
        const double t = clampd((d - LIM_DA) / (LIM_DB - LIM_DA), 0, 1); v *= std::pow(10.0, LIM_LO_DB * (1 - t * t * (3 - 2 * t)) / 20);
        const double u = clampd((d - LIM_HA) / (LIM_HB - LIM_HA), 0, 1); v *= std::pow(10.0, LIM_HI_DB * u * u * (3 - 2 * u) / 20);
        return v;
    }
    // DRV-T: the threshold (V) its network sets
    double limThreshold(const Params& p) const {
        const double s = antS(AntPots::invert([](double x) { return AntPots::thrV(x); }, limThresholdLaw(antD(p.drive, 3)), true), 3);
        return AntPots::thrV(s, AntPots::RT * antR(3));
    }
    // the pan's law (the round 10 firmware's, DRV-B's table): (DW_K^u - 1) / (DW_K - 1) over the first DBLEND of the circuit's travel, C1 into 1
    static double driveBlendLaw(double d) { const double u = clampd(d / 10 / DBLEND, 0, 1.2); return capC1(DW_K > 1 ? (std::pow(DW_K, u) - 1) / (DW_K - 1) : u, 0.05); }
    // DRV-B: the share of the way from the clean branch to the Drive branch at BN3 (capped at 0.4696 by RPNM = 11.3k)
    static double driveBlend(const Params& p) {
        const double raw = driveBlendLaw(antD(p.drive, 1)), R = AntPots::RB * antR(1);
        if (raw >= 1) return AntPots::blendRatio(1.0, true, R);   // the land
        const double tot = AntPots::RB + 2 * Pots::RE + AntPots::RB_TOP;
        const double tmax = (AntPots::RB + 2 * Pots::RE) / tot;
        const double t = tmax * raw;
#if UH20_TUNE
        if (std::getenv("ANT_B_IDEAL")) return clampd(t, 0, 1);   // (probe) the pan without its end resistance (0 at the knob's 0)
#endif
        return AntPots::blendRatio(antS(clampd((t * tot - Pots::RE) / AntPots::RB, 0, 1), 1), false, R);
    }
    // the output pad's law (round 10b, DRV-O's table): DOP_BASE dB, less DOP_K x the Drive pot's own gain into the stage above DOP_LO
    // (in the old pot's terms: its table carries it), C1 where it starts
    double drivePadLaw(double d) const {
        if (DOP_K > 0) {
            auto gdb = [&](double x) {
#if UH20_TUNE
                if (const char* k = std::getenv("DRV_LAW")) return 20 * std::log10(100e3 * potPos(catLaw(k, driveKnobFor(x) / 10)) + dp.Rbot);
#endif
                return 20 * std::log10(100e3 * potPos(levelLaw(x / 10)) + dp.Rbot); };
            return std::pow(10.0, (DOP_BASE - DOP_K * rampC1(gdb(d) - gdb(DOP_LO), 0.25)) / 20);
        }
        const double t = clampd((d - DOP_LO) / (DOP_HI - DOP_LO), 0, 1); return std::pow(10.0, (DOP_BASE + DOP_LEAD * t * t) / 20);
    }
    // DRV-O: the inverter's gain its network sets (on its land below knob 7.13: Rf1 / Rin)
    double drivePad(const Params& p) const {
        const double t = drivePadLaw(antD(p.drive, 2));
        if (t >= std::pow(10.0, DOP_BASE / 20) * (1 - 1e-12)) return AntPots::dopGain(0, true);   // (R164) the network's gain is the law's times O_K, the clean branch's level
        const double s = antS(AntPots::invert([](double x) { return AntPots::dopGain(x, false); }, t * AntPots::O_K, false), 2);
        return AntPots::dopGain(s, false, AntPots::RO * antR(2));
    }
    // ---- G_TOTAL (v0.5, the proportional Clip law, 2026-12-07): the amp's small-signal gain at Clip 0, the input jack to the speaker,
    // from the netlist's small-signal model at the pots' settings: every network from its builder (jk::AcNet: its complex nodal equations
    // at each band), every J201 by its transconductance and output conductance at its operating point (and its junction capacitances, a
    // Miller load at its gate), the op-amp followers and stages as the ideal gains the netlist's macros have in band, the Drive limiter at
    // rest (its VCR's conductance at the control amp's clamp), and the power section's loop (the pair, the LM3886 as its macro's
    // gain-bandwidth integrator, the global feedback with PRÄSENZ's gang A and TIEF's network) solved closed. The MCU runs the same
    // computation on a knob change (firmware: hardware/DESIGN.md). Per band H(f) at STACK_F; gainTotalDb weights |H|^2 by STACK_W (the four
    // DIs' power per octave). Checked against ngspice .ac on hardware/spice/rhythm.py (hardware/verify/gain_total.py)
    struct JOp { double gm = 0, gds = 0, cgs = 0, cgd = 0; };
    static JOp jop(double vgs, double vds) {   // a J201's small-signal parameters at an operating point
        JOp o; jk::J201::idd(vgs, vds, o.gm, o.gds); o.cgs = jk::J201::cj(jk::J201::Cgs0, vgs); o.cgd = jk::J201::cj(jk::J201::Cgd0, vgs - vds); return o;
    }
    static JOp csOp(double vg, double vdd, double rd, double rsDC) {   // a common-source stage's operating point (gate at vg, source rsDC to ground)
        double lo = 0, hi = vdd / rd;
        for (int it = 0; it < 80; ++it) { const double m = 0.5 * (lo + hi), sv = m * rsDC; if (jk::J201::id(vg - sv, vdd - rd * m - sv) > m) lo = m; else hi = m; }
        const double i = 0.5 * (lo + hi), sv = i * rsDC; return jop(vg - sv, vdd - rd * i - sv);
    }
    using Cx = std::complex<double>;
    // a common-source stage: drain current gm vgs + gds vds into the drain admittance yl, source impedance zs: the gain vd / vg, and
    // the stage's input admittance at its gate (Cgs across vg - vs, Cgd across vg - vd: the Miller load)
    static Cx csGain(const JOp& o, Cx zs, Cx yl, double w, Cx* yin) {
        const Cx den = 1.0 + o.gm * zs + o.gds / yl + o.gds * zs, av = -o.gm / yl / den, as = o.gm * zs / den;
        if (yin) *yin = Cx(0, w) * (o.cgs * (1.0 - as) + o.cgd * (1.0 - av));
        return av;
    }
    void acGain(const Params& q, Cx* H) const {   // q: circuit positions (as p holds them); H[k] = speaker / jack at STACK_F[k]
        static const JOp o1 = csOp(0, VPRE, 68e3, 4800), o23 = csOp(0, VPRE, 47e3, 2200);
        const JOp od = csOp(dp.Vb, VPRE, dp.Rd, dp.Rs);
        static const std::array<JOp, 2> pr = [] { jk::LongTailPair l; l.Vp = LTP_V; l.Vn = -LTP_V; l.Rt = PW_RT; l.settle(); return std::array<JOp, 2>{jop(-l.vt, l.d1 - l.vt), jop(-l.vt, l.d2 - l.vt)}; }();
        const JOp& p1 = pr[0]; const JOp& p2 = pr[1];
        // the limiter's VCR at rest: the control amp at its clamp for this threshold, node v and the gate (as limReset solves them)
        const double dv = drivePot(q), vc = clampd(lp.K * (0 - limThreshold(q)) - lp.Voff, lp.VcMin, lp.VcMax);
        double v = 0, vg = 0; for (int it = 0; it < 200; ++it) { vg = 0.5 * (vc + v); const double vn = -(jk::J201::id(vg, v) + (v - vg) / lp.Rg) * lp.Rb; if (std::abs(vn - v) < 1e-15) { v = vn; break; } v = vn; }
        double gmv, gdsv; jk::J201::idd(vg, v, gmv, gdsv);
        const double bw = driveBlend(q), bp = drivePad(q);
        const double bright = q.bright ? 1.0 : 0.0, shift = q.shift ? 1.0 : 0.0;
        jk::AcNet nIn, s1, nLim, nDrv, sD, nStk, s23, nPad, nPadZ, nMas, nPair, nCpl, nFb;
        netIn(nIn); netQ1Src(s1, shift); s1.rs = 0; netLim(nLim); netDrive(nDrv, dv); netDriveSrc(sD); sD.rs = 0; netStack(nStk, q, bright);
        netQ23Src(s23); s23.rs = 0; netPad(nPad, padR(q, 0)); nPadZ = nPad; nPadZ.rs = 0; netMaster(nMas, q.master); netPairIn(nPair); netCpl(nCpl); nCpl.rs = 0; netFb(nFb, q.presence, shift);
        double bn[3], bd[3]; bassShelfFull(q.bass, bn, bd);
        double pb[4]; PresPots::shelfB(q.presence, pb);   // Presence gang B
        const double k2 = DIFF_R2 / (DIFF_R1 + DIFF_R2), kO = DIFF_R1 / (DIFF_R1 + DIFF_R2);
        for (int k = 0; k < NSTK; ++k) {
            const double w = 2 * kPi * STACK_F[k]; const Cx s(0, w);
            // Q1 (its drain drives the follower only) and its gate's network
            Cx y1; const Cx a1 = csGain(o1, s1.zin(w, 0), 1 / 68e3, w, &y1);
            Cx x = nIn.transfer(w) / (1.0 + IN_STOP * y1) * a1 * (CK * CKR);   // (v0.5) the follower's output drives Q1's gate through the stopper   // Q1's follower; Clip at 0 is unity (its drive and return gangs complementary)
            {   // the Drive branch (at every setting: no switch): the limiter at rest, its makeup, the Drive pot, the stage; the blend pans the two
                const double B = 0.5;   // the VCR's gate sits midway on its 1M / 1M from the control amp
                const Cx yv(gdsv + gmv * B + (1 - B) / lp.Rg, 0);
                const double tg = lp.Rgain * lp.Cgain; const Cx mk = 1.0 + (lp.G - 1) * s * tg / (1.0 + s * tg);
                Cx yd; const Cx ad = csGain(od, sD.zin(w, 0), 1 / dp.Rd + s * dp.Cd, w, &yd);
                const Cx hd = nLim.transfer(w, {{2, yv}}) * mk * nDrv.transfer(w, {{4, yd}}) * ad;
                const double trd = AntPots::O_RIN * 10e-9; const Cx hcrfd = (s * trd) / (1.0 + s * trd);
#if UH20_INV_AFTER
                x = (1 - bw) * x - bw * bp * hd * hcrfd * x;
#else
                x = (1 - bw) * x + bw * hd * hcrfd * x;
#endif
            }
            const Cx hbs = (bn[0] + (bn[1] + bn[2] * s) * s) / (bd[0] + (bd[1] + bd[2] * s) * s) * (s * ctbrTau()) / (1.0 + s * ctbrTau());   // (2026-12-15) with CTBG, and CTBR's high-pass
            // Q2: its gate at the stack's end (LAUT, its mute, the trim), loaded by Q2's input; its drain into 47k and the pad (Q3's gate at its end)
            Cx y3; const Cx a3 = csGain(o23, s23.zin(w, 0), 1 / 47e3, w, &y3);
            const Cx zp = 1.0 + nPadZ.zin(w, 0, {{2, y3}});
            Cx y2; const Cx a2 = csGain(o23, s23.zin(w, 0), 1 / 47e3 + 1.0 / zp, w, &y2);
            x *= nStk.transfer(w, {{11, y2}}) * a2 * nPad.transfer(w, {{2, y3}}) * a3;   // Q3's follower
            if (BS_POS == 2) x *= hbs;
            x *= (s * PresPots::pbkTau()) / (1.0 + s * PresPots::pbkTau()) * (pb[0] + pb[1] * s) / (pb[2] + pb[3] * s);   // CPBK's high-pass, gang B
            x *= nMas.transfer(w) * nPair.transfer(w) * (MK_K / 2);   // SUMME, the makeup stage (unity at Clip 0), the pair's gate
            // the power section, closed: unknowns tail t, drains d1 d2, output vo; gate 2 = beta vo; LM3886: vo = (2 pi GBW / s) e,
            // e = k2 (d2 - ref) - kO vo, ref = d1 through REF_R / REF_C; drain 1 loaded by that network, drain 2 by the coupling
#if UH20_REFCM
            // (round 4) ref = (d1 + d2) yR / (2 yR + s C): each drain loaded by yR (1 - tref), and by -yR tref from the other
            const Cx beta = nFb.transfer(w), yR = 1.0 / RefCM::R, tref = yR / (2.0 * yR + s * RefCM::C), yref = yR * (1.0 - tref), x12 = yR * tref, ycpl = 1.0 / nCpl.zin(w, 0);
#else
            const Cx beta = nFb.transfer(w), yref = 1.0 / (REF_R + 1.0 / (s * REF_C)), tref = 1.0 / (1.0 + s * REF_R * REF_C), x12 = 0.0, ycpl = 1.0 / nCpl.zin(w, 0);
#endif
            const double gbwL = UH20_DIFF ? OPL_GBW : 8e6, a0L = UH20_DIFF ? A0_OPA2197 : A0_LM3886;
            const Cx alm = UH20_LM_MACRO ? Cx(2 * kPi * gbwL) / (s + 2 * kPi * gbwL / a0L) : Cx(1e9);   // (L) the OPA2197, its a0
            // rows: tail, d1, d2, LM (columns t, d1, d2, vo; the right side is gate 1 = x)
            Cx M[4][5] = {
                {-(p1.gm + p1.gds) - (p2.gm + p2.gds) - 1 / PW_RT, p1.gds, p2.gds, p2.gm * beta, -p1.gm * x},
                {(p1.gm + p1.gds), -(p1.gds + 1 / 22e3 + yref), x12, 0, p1.gm * x},
                {(p2.gm + p2.gds), x12, -(p2.gds + 1 / 22e3 + ycpl + (UH20_REFCM ? yref : Cx(0.0))), -p2.gm * beta, 0},
                {0, -k2 * tref * alm, k2 * ((UH20_REFCM ? 1.0 - tref : Cx(1.0))) * alm, -(1.0 + kO * alm), 0}};
            for (int c = 0; c < 4; ++c) {
                int pv = c; for (int r = c + 1; r < 4; ++r) if (std::abs(M[r][c]) > std::abs(M[pv][c])) pv = r;
                if (pv != c) for (int j = 0; j < 5; ++j) std::swap(M[c][j], M[pv][j]);
                for (int r = c + 1; r < 4; ++r) { const Cx f = M[r][c] / M[c][c]; for (int j = c; j < 5; ++j) M[r][j] -= f * M[c][j]; }
            }
            Cx X[4]; for (int r = 3; r >= 0; --r) { Cx a = M[r][4]; for (int j = r + 1; j < 4; ++j) a -= M[r][j] * X[j]; X[r] = a / M[r][r]; }
#if UH20_DIFF
            {   double b[3], a[3]; skPoly(b, a);
                const Cx hsk = b[0] * s * s / (a[0] * s * s + a[1] * s + a[2]);
                const Cx aL = UH20_LM_MACRO ? Cx(2 * kPi * LMP_GBW) / (s + 2 * kPi * LMP_GBW / A0_LM3886) : Cx(1e9), zg = A_RLG + 1.0 / (s * A_CLG), hl = aL / (1.0 + aL * zg / (A_RLF + zg));
                H[k] = X[3] * A_DIV * hsk * hl;
            }
#else
            H[k] = X[3];
#endif
        }
    }
    double gainTotalDb(const Params& q) const {   // dB; q in circuit positions
        Cx H[NSTK]; acGain(q, H); double num = 0, den = 0; for (int k = 0; k < NSTK; ++k) { num += STACK_W[k] * std::norm(H[k]); den += STACK_W[k]; }
        return 10 * std::log10(std::max(num / den, 1e-30));
    }
    // what G_total reads: the pots (Sag and Clip do not enter the small-signal gain)
    struct GtKey { double volume = -1, treble = -1, middle = -1, bass = -1, presence = -1, master = -1, drive = -1; bool bright = false, shift = false; bool operator==(const GtKey&) const = default; };
    static GtKey gtKeyOf(const Params& q) { return {q.volume, q.treble, q.middle, q.bass, q.presence, q.master, q.drive, q.bright, q.shift}; }
    // G_total at a setting, computed when asked (and kept for the next call). No law of the engine reads it since c0 (ledDrive10Db is one
    // fixed setting); until 2026-12-24 every rebuild of a moving knob still worked it out
    mutable GtKey gtKeyX; mutable double gtValX = std::numeric_limits<double>::quiet_NaN();
    double gainTotalAt(const Params& q) const {
        const GtKey k = gtKeyOf(q);
        if (!(k == gtKeyX && std::isfinite(gtValX))) { gtValX = gainTotalDb(q); gtKeyX = k; }
        return gtValX;
    }
    // (2026-12-24, speed) what each part of the circuit was last built from: a rebuild works out only the parts whose settings moved (a
    // network rebuilt from the same values is the same network with the same state, bit for bit, so skipping it changes nothing).
    // TUNE builds read their probes from the environment at every rebuild, so there everything is rebuilt
    template <int N> struct BuiltFrom {
        double v[N]; bool any = false;
        bool moved(bool fresh, const std::array<double, N>& a) {   // fresh: rebuild whatever the values say
            bool m = fresh || !any; for (int i = 0; i < N; ++i) m = m || !(v[i] == a[(size_t)i]);
            if (m) { for (int i = 0; i < N; ++i) v[i] = a[(size_t)i]; any = true; }
            return m;
        }
    };
    BuiltFrom<1> bfQ1, bfMaster, bfPres, bfBass, bfDrive, bfTrim; BuiltFrom<2> bfPad, bfFb; BuiltFrom<4> bfClip; BuiltFrom<6> bfStack;
    ClipCtl ctl;   // the Clip controller's settings, as last worked out
    jk::GateOff go2, go3, goD;
    // a network after its pots moved: only the moved resistors where the rest stands (jk::Network::retune), else built whole
    template <class Net, class F> static void rebuild(Net& n, double fs, bool fresh, F&& netlist) {
#if !UH20_TUNE
        if (!fresh && n.fsB == fs) { typename Net::Retune t(n); netlist(t); if (n.retune(t)) return; }
#else
        (void)fresh;
#endif
        netlist(n); n.build(fs);
    }
    void update(const Params& np, bool force) {
#if UH20_TUNE
        const bool first = !built, fresh = true; (void)force;
#else
        const bool first = !built, fresh = first || force;
#endif
        if (!first && np.output != p.output) { OFADE = std::max(1, (int)(0.010 * FSI)); ofade = snap ? 0 : OFADE - ofade; }
        p = np; built = true;
        const double fs = FSI;
        if (first) { netIn(rN0); rN0.build(fs); }
        // ---- rhythm Q1: J201, Rd 68k; source 3.3k then 1.5k || 0.68u (Shift: + 22u)
        q1.Vdd = VPRE - dp1; q1.Rd = 68e3;
        // (v0.5, the knob walks) TIEF's 22u joins through its contact, in its ground leg with a 100k bleed across the contact (so, open,
        // the capacitor sits charged to the source's DC), and the contact glides with TIEF's others (shiftPos): switched at once, the
        // 22u took the source's AC voltage in one sample (the engine kept the combined capacitor's voltage and scaled its current 33x)
        // and every toggle left an HF burst 50-60 dB under the note (+56 dB of HF share at 8 kHz, walk 23)
        if (bfQ1.moved(fresh, {shiftPos})) { netQ1Src(q1.src, shiftPos); q1.build(fs); }
        // Q1 drain -> 4.7k -> A; Mark III stack from A (250p, 250k treble, 100k slope, 0.1u, 0.047u, 250k bass, 25k mid); w -> Volume
        if (bfStack.moved(fresh, {p.volume, p.drive, p.treble, p.middle, p.bass, brightPos})) { rebuild(rN1, fs, fresh, [&](auto& n) { netStack(n, p, brightPos); }); gc2.vOff = go2.at(rN1.rOut); }
        if (fresh) { q2.Vdd = VPRE - dp2; q2.Rd = 47e3; netQ23Src(q2.src); q2.build(fs); }
        if (bfPad.moved(fresh, {p.volume, p.drive})) { const double r = padR(p, 0); rebuild(rN2, fs, fresh, [&](auto& n) { netPad(n, r); }); gPad = 1 / r; gc3.vOff = go3.at(rN2.rOut); }   // (C3) the pad holds nothing: Clip's hold is Q3's feedback
        if (fresh) { q3.Vdd = VPRE - dp3; q3.Rd = 47e3; netQ3SrcC3(q3.src); q3.srcRs = C3_RS; q3.srcNode = 1; q3.build(fs); }
        // Clip's settings: the knob, SUMME (the bias) and the test hooks (a NaN cap, the shipped one, reads as 1e9)
        const bool clipMoved = bfClip.moved(fresh, {p.clip, p.master, std::isnan(clipCapTestDb) ? 1e9 : clipCapTestDb, biasZeroTest ? 1.0 : 0.0});
        if (clipMoved) { ctl = clipController(p); c3Beta = c3BetaFor(p); }
        if (fresh) { c3kInv = -std::expm1(-1 / (C3_CINV * C3_RINV * fs)); c3g2 = 2 * C3_C2 * fs; }
        // ---- CLIP (v0.5)
        // (v0.5 final, the review) the stage is never bypassed: at Clip 0 it runs at the PGA2311's minimum (-29 dB with the x1/4, x4: the
        // LEDs' knee about 41 V away at the follower) and the return at its inverse, so the path is unity. Bypassing it at Clip 0.05 while
        // its gangs were still gliding clicked (Clip 10 -> 0: -17 to -27 dBFS above 3 kHz, 10-23x the note's largest step)
        { const bool cn = true; if (cn && !con) ledFresh = true; con = cn; }
        {
            // the drive G and the return 1 / G (flat across the audio band: the op-amps' own bandwidth is far above it)
            const double K = 2 * fs;
            // (clicks, 2026-11-30) the DAC reaches both references through 10k / 1u (10 ms): a knob move that changes the bias (a Drive move
            // shifts its fades) glides instead of stepping the clipped signal's mean (21x the largest step before it at Master 0)
            cbiasT = biasZeroTest ? 0.0 : ctl.biasV; if (clipMoved) kbias = 1 - std::exp(-1 / ((10e3 + ctl.rthB) * 1e-6 * fs));
            // (v0.5 final, amp-sanity's walks) the PGA2311 gangs ramp over 20 ms (the controller's ramp): at 10 ms a TIEF switch, a Master
            // drop 10 ms later and Clip 7.4 together read +6.1 dB of HF share (96 kHz walk, CI tier)
            // (2026-12-13, the Clip 10 -> 0 click) the makeup's rheostat is a gang of the hold's pad: it follows the knob with the pad (its
            // own 0.5 ms only smooths the glide's 8-sample steps). Behind the bias's 10 ms (as it was) it lagged the pad's release, the
            // level after it overshot by up to 5.8 dB 20-40 ms into a Clip 10 -> 0 move at clean, and the pair, driven past its swing,
            // burst (-57 dB re the note, 5.5 dB over its masked threshold)
            if (fresh) kpost = 1 - std::exp(-1 / (POST_T * fs));
#if UH20_TUNE
            { static const double tc = std::getenv("KCLIPT") ? std::atof(std::getenv("KCLIPT")) : POST_T, tb = std::getenv("KBIAST") ? std::atof(std::getenv("KBIAST")) : 10e-3;
              kclip = 1 - std::exp(-1 / (tc * fs)); kbias = 1 - std::exp(-1 / (tb * fs)); }
#else
            kclip = kpost;   // the drive, return and pan are gangs of the Clip shaft with the hold: they follow it the same way
#endif
            if (biasFresh) { biasFresh = false; cbias = cbiasT; clipSnap = true; biasSnapPost = true; } cbiasH = cbias;   // the return buffer is referenced to the same bias voltage (the string's leakage at rest, under 1 mV through Rs, passes as DC to the AC-coupled stages)
            {   // (clicks, 2026-11-30) the gangs glide (the PGA2311 steps at zero crossings, the controller ramps it and the makeup's pot): a
              // Drive move that changed the held drive by 6 dB in one block stepped the lopsided LEDs' mean (21x the largest step before it)
              gDrvT = ctl.gDrv; gMkT = ctl.gMk; kXT = ctl.kX; postGT = 1.0;   /* (C3) the summer and MK's x2 make the hold up */ upA = std::pow(10.0, upShare() * clipTrimDb(p) / 20);
              if (clipSnap || !con || snap) { clipSnap = false; gDrv = gDrvT; gMk = gMkT; gProd = gDrvT * gMkT; kX = kXT; } if (biasSnapPost || snap) { biasSnapPost = false; postG = postGT; } }
            if (fresh) { const double tx = ClipPots::CX * (ClipPots::XR + 2 * ClipPots::RE); cxc.firstOrder(0, tx, 1, tx, K); }   // CLIP-X's clean lug: CX into the track
            if (fresh) ccin.firstOrder(0, CLIP_CIN * 22.05e3, 1, CLIP_CIN * 22.05e3, K); // (R156, R164) 0.62 uF into the block's divider (6.65k + 15.4k): 11.6 Hz, over in 14 ms (1 uF until 2026-12-26; 2.2 uF into 100k kept a loud note's mean for 0.2 s, and with it the LEDs' bias)
        }
        if (fresh) bfMaster.any = false;
        masterNet(p.master, fs);
        if (first) { netPairIn(rN4); rN4.build(fs); }
        {   // Presence gangs B (the treble shelf) and C (the REC tilt): their stages' exact first-order responses (PresPots), flat at
            // 5 (bypassed there: the wipers mid-track)
            const double K = 2 * fs; double c[4];
            pshelf = clampd(p.presence, 0, 10) != 5;
            const bool presMoved = bfPres.moved(fresh, {p.presence});
            if (presMoved) { PresPots::shelfB(p.presence, c); psh.firstOrder(c[0], c[1], c[2], c[3], K); }
            if (bfBass.moved(fresh, {p.bass})) bassShelfSet(bsh, bsg, p.bass, fs);
            if (fresh) { kbref = -std::expm1(-1 / (ctbrTau() * fs)); kpbk = -std::expm1(-1 / (PresPots::pbkTau() * fs)); }
            // (round 4) gang C as a tilt about its corner, level-neutral in the middle: the boost side lifts the highs and dips the
            // lows by half the shelf each, so Presence 10 does not lift the line out's peaks past full scale (+0.9 dBFS at the hottest settings)
            if (presMoved) { PresPots::tiltC(p.presence, c); rsh.firstOrder(c[0], c[1], c[2], c[3], K); }
        }

        // ---- DRIVE: a cascaded J201 of the same family (Rd 68k || 1n, Rs 1.5k || 0.68u), fed from an inverting buffer through 47n and
        // a 100k log pot with 270k above it and 10k below it (the stage's input runs from about 1/37 of the follower's swing just past
        // the switch to about 0.29 at 10), into the gate through a 47k stopper; at 0 a switch takes the stage out (Q1 drives the stack),
        // and a digital pot blends it in over the first half of the travel (DBLEND). The stopper limits the gate current when the gate conducts and
        // the small coupling capacitor lets the bias recover in milliseconds, so a hard pick cannot block the stage; the partial bypass
        // trims the lows ahead of the clipping and the 1 nF the fizz (and the hiss at the top of the knob) after it.
        // DRV-B, the pan (2026-12-16: no switch: the branch runs and the pan follows the knob from 0, where its wiper is on the clean end)
        const bool driveMoved = bfDrive.moved(fresh, {p.drive});
        if (driveMoved) { dw = driveBlend(p); dop = drivePad(p); }   // DRV-O (round 10b's law: its slope stays under the Drive pot's own small-signal gain, the knee rule)

#if UH20_TUNE
        {   // (probe) the Drive J201's spread (JDVTO: its Vto moved, V; JKB: its Beta scaled), and DTRIM: the gate return trimmed so the drain
            // rests at DTRIM volts (a trimmer in the bias divider), as a builder would set it per unit
            static const double jdv = std::getenv("JDVTO") ? std::atof(std::getenv("JDVTO")) : 0.0, jkb = std::getenv("JKB") ? std::atof(std::getenv("JKB")) : 1.0,
                dtrim = std::getenv("DTRIM") ? std::atof(std::getenv("DTRIM")) : 0.0;
            qd.dVto = jdv; qd.kB = jkb;
            auto restVd = [&](double vb) { double lo = 0, hi = VPRE / dp.Rd; for (int it = 0; it < 60; ++it) { const double m = 0.5 * (lo + hi), sv = m * dp.Rs; if (qd.jxid(vb - sv, VPRE - dp.Rd * m - sv) > m) lo = m; else hi = m; } return VPRE - dp.Rd * 0.5 * (lo + hi); };
            static double vbT = 1e9;
            if (dtrim > 0 && vbT > 1e8) { double lo = -4, hi = 4; for (int it = 0; it < 60; ++it) { const double m = 0.5 * (lo + hi); if (restVd(m) > dtrim) lo = m; else hi = m; } vbT = 0.5 * (lo + hi); std::fprintf(stderr, "DTRIM: Vb %.4f V for the drain at %.3f V\n", vbT, dtrim); }
            if (dtrim > 0) dp.Vb = vbT;
            if (std::getenv("DSHOW")) std::fprintf(stderr, "Drive J201: Vb %.4f, rest drain %.4f V\n", dp.Vb, restVd(dp.Vb));
        }
#endif
        if (fresh) { qd.Vdd = VPRE - dp1; qd.Rd = dp.Rd; qd.vgBias = dp.Vb; netDriveSrc(qd.src); qd.build(fs); }
        if (fresh && dp.Cs == 0) {   // the rest drain voltage at this bias (the blend reads the stage about it, as its coupling would), states untouched
            double lo = 0, hi = VPRE / dp.Rd; for (int it = 0; it < 60; ++it) { const double m = 0.5 * (lo + hi), sv = m * dp.Rs; if (qd.jxid(dp.Vb - sv, VPRE - dp.Rd * m - sv) > m) lo = m; else hi = m; }
            qd.vd0 = VPRE - dp.Rd * 0.5 * (lo + hi);
        }
        if (fresh) { netDriveLoad(dL); dL.build(fs); }   // Vdd is AC ground: the cap sits across Rd
        if (driveMoved) {   // DRV-P and DRV-T follow the knob
            const double s = drivePot(p); rebuild(dN, fs, fresh, [&](auto& n) { netDrive(n, s); }); gcD.vOff = goD.at(dN.Zi);
            lVth = limThreshold(p);
        }
        if (fresh) { netLim(lN); lN.build(fs); lgs.prepare(jk::J201::Cgs0, fs); lgd.prepare(jk::J201::Cgd0, fs); lT = 1 / fs; }
        { const double K = 2 * fs, tc = lp.Rgain * lp.Cgain; lhpB = K * tc / (1 + K * tc); lhpA = (K * tc - 1) / (K * tc + 1); }   // the gain leg's corner (bilinear high-pass)
#if UH20_TUNE
        { static const double tr = std::getenv("RFT") ? std::atof(std::getenv("RFT")) : 0.33, trd = std::getenv("RFTD") ? std::atof(std::getenv("RFTD")) : AntPots::O_RIN * 10e-9; krf1 = 1 - std::exp(-1 / (tr * fs)); krfd = 1 - std::exp(-1 / (trd * fs)); }   // (probe RFT/RFTD) the references' time constants (s)
#else
        if (fresh) { krf1 = 1 - std::exp(-1 / (1e6 * 0.33e-6 * fs)); krfd = 1 - std::exp(-1 / (AntPots::O_RIN * 10e-9 * fs)); }   // the blend summer's references: 1M / 0.33u clean (CRF1, R172) and 1.0806M / 10n Drive (CRFD, 10.8 ms: clears 4.00 V Drive DC shift before pluck ducking)
#endif
        // Miller input capacitance of each J201 at its operating point, at its gate node
        // ---- power: long-tailed pair (J201 x2, 22k drains, 30k tail, +/-15 V), coupling into the LM3886, feedback with Presence
        const double fsP = fs * PR;   // the power section's own rate
        if (fresh) {   // (the power section's fixed parts)
        ltp.Rt = PW_RT; ltp.prepareCaps(fsP); ltp.lm.macro = UH20_LM_MACRO; ltp.lm.T = 1 / fsP;
#if UH20_DIFF
        ltp.lm.GBW = OPL_GBW; ltp.lm.SR = OPL_SR;   // (L) the loop's amplifier is the OPA2197
        ltp.lm.WL = 2 * kPi * OPL_GBW / A0_OPA2197;
#else
        ltp.lm.WL = 2 * kPi * ltp.lm.GBW / A0_LM3886;
#endif
#if UH20_DIFF
        {   // (L) the Sallen-Key from the divider, bilinear at the power rate
            double b[3], a[3]; skPoly(b, a); const double K = 2 * fsP;
            const double A0 = a[0] * K * K + a[1] * K + a[2], A1 = 2 * a[2] - 2 * a[0] * K * K, A2 = a[0] * K * K - a[1] * K + a[2];
            skb0 = b[0] * K * K / A0; skb1 = -2 * b[0] * K * K / A0; skb2 = b[0] * K * K / A0; ska1 = A1 / A0; ska2 = A2 / A0;
        }
#endif
        if (first) { auto& n = spk; n.clear(); n.rs = SPK_RE; n.L(0, 1, SPK_LE); n.R(1, -1, SPK_RES); n.L(1, -1, SPK_LCES); n.C(1, -1, SPK_CMES); n.out = 0; n.build(fsP); }
#if UH20_DIFF
        netCpl(cpl); cpl.build(fsP);   // drain 2's load: CCOMP and 1u / 47k
#if UH20_REFCM
        dref.build(fsP);
#else
        netRef(dref); dref.build(fsP);
#endif
#else
        netCpl(cpl); cpl.build(fsP);   // CCOMP: dominant-pole compensation at the pair's output
#endif   // CCOMP: dominant-pole compensation at the pair's output
        }
        // TIEF's second pole (v0.5 round 4): DEEP_R || DEEP_C in series with the feedback's 100k, so the power section gets less
        // feedback, and so more gain and looser lows, below about 1 / (2 pi DEEP_R DEEP_C) (a depth network, as in a Mark-style
        // power section); out, the switch shorts it (1 ohm) and the capacitor rests discharged
        if (bfFb.moved(fresh, {p.presence, shiftPos})) { netFb(fb, p.presence, shiftPos); fb.build(fsP); }
        if (fresh) {
        rsup = 0.3; kres = 1 / (CRES * fsP); ksense = 1 / (SAG_TS * fsP);
        krt = 1 / (sp.Rr * sp.C * fsP); kat = krt + 1 / (sp.Ra * sp.C * fsP); krail = 1 / (RAILF_T * fsP);
        rsin = std::sin(2 * kPi * 60.0 / fsP); rcos = std::cos(2 * kPi * 60.0 / fsP);
        }
        // rsup: the secondary's winding resistance (v0.3's Sag rheostat in the supply is gone: Sag acts on the pair, above)
        // the Sag pot (linear) after the sense amplifier's soft limiter: the droop is x Dmax tanh(Reff i / Dmax), so every part of the
        // pot's travel scales it, at a moderate SUMME (where the limiter is linear: a source resistance of x Reff) and at a high one
        // (where it limits) alike
        // (v0.5 final, the review) switched off while still drooping, the circuit keeps running (its target at 0) until the droop has
        // recovered at its own rate: snapping the pair's rails back stepped the output (Sag 10 -> 0 on a note at lead2: -31 dBFS above 3 kHz)
        son = p.sag > 0 || std::abs(dsag) > 1e-5 || std::abs(dsagF) > 1e-5; xsag = Pots::sagFrac(p.sag, sp.law); ksag = sp.Reff * xsag;
        if (!son) { isense = 0; dsag = 0; dsagF = 0; ltp.Vp = LTP_V - dpp; ltp.Vn = -LTP_V + dpn; }
        springRev.updatePot(p.reverb);
        if (p.reverb == 0 && tgt.reverb == 0) springRev.sleep();
        // cab simulator: Sallen-Key high-pass, two MFB band-passes summed in, two Sallen-Key low-passes (active filters on E96 values),
        // fitted through this circuit at Volume 5, Treble 3, Middle 7, Bass 5, Presence 5, Master 6.5 to the measured studio clean
        // tone: 1.39 dB rms, 60 Hz - 12.5 kHz
        if (fresh) {
        chp.hp2(101.090, 1.2775, fs);
        cp1.bp2(276.845, 1.4134, fs); a1 = std::pow(10.0, 10.5098 / 20) - 1;
        cp2.bp2(2791.552, 2.7093, fs); a2 = std::pow(10.0, 9.8481 / 20) - 1;
        clp1.lp2(4855.70, 1.1474, fs); clp2.lp2(4855.70, 1.1474, fs);
        kdd = 1 / (DD_R * 220e-6 * fs); kt2 = 1 / (TQ2_C * fs); kt3 = 1 / (TQ3_C * fs); kgain = 1 - std::exp(-1 / (GLIDE_TAU * srate)); gc1.vOff = jk::gateOff(IN_STOP); gcL.vOff = jk::gateOff(rN4.rOut);
        }
        if (bfTrim.moved(fresh, {p.trimDb})) gout = std::pow(10.0, p.trimDb / 20) / VFS;   // REC and AMP read with the same calibration (v0.4.0: 0.5 V and 2 V)
        if (first) { ivs = ivs1 = p.inputVolts; gcur = gcur1 = gout; }
    }
};

} // namespace uh20
