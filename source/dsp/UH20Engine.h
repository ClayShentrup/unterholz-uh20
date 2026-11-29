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

// 8th-order Butterworth low-pass (oversampling filters)
struct Butter8 {
    Biquad s[4];
    void set(double f, double fs) { s[0].lp2(f, 0.5098, fs); s[1].lp2(f, 0.6013, fs); s[2].lp2(f, 0.9000, fs); s[3].lp2(f, 2.5629, fs); }
    void reset() { for (auto& b : s) b.reset(); }
    inline double process(double x) { return s[3].process(s[2].process(s[1].process(s[0].process(x)))); }
};

inline double taperA(double x) { return x <= 0.5 ? 0.2 * x : 0.1 + 1.8 * (x - 0.5); }   // v0.4.1's two-segment audio law (kept for the record)
// the audio law (v0.5): smooth, 10% at half like the two-segment law it replaces, whose kink at half made a cliff mid-travel on
// every audio-taper knob (Volume 5 -> 6: +5 LU). The same resistance as v0.4.1 at 0, 5 and 10.
inline double audioLaw(double x) { return (std::pow(81.0, x) - 1) / 80; }
// the level law (v0.5) for LAUT, SUMME and ANTRIEB: a true exponential, 40 dB from bottom to top (4 dB per knob unit), 0.1 at half
// as before; below 1 on the knob it fades linearly to 0. The 81^x law's "- 1" bends it steeply near the bottom, which still read as a
// cliff against the knob's saturated top half.
inline double levelLaw(double x) { return x >= 0.1 ? std::pow(10.0, -2 * (1 - x)) : std::pow(10.0, -1.8) * x / 0.1; }
// BASS (v0.5): v0.4.1's 25k audio law up to half (2.5k), then exponentially to 15k at 10 (the stack's bass is complete by about 14k,
// so v0.4.1's top quarter did nothing audible), as a fraction of the stack's 25k: identical arithmetic up to half
inline double bassLaw(double x) { return (std::pow(25.0, x) - 1) / 40; }   // smooth: 0.1 (2.5k) at half as v0.4.1, 0.6 (15k) at 10
// MIDDLE (v0.5): v0.4.1's 2.5k linear pot up to 7, then on to 5k at 10 (its top quarter did little), as a fraction of 2.5k
inline double middleLaw(double x) { return x <= 0.7 ? x : 0.7 + 1.3 * (x - 0.7) / 0.3; }
inline double clampd(double x, double lo, double hi) { return x < lo ? lo : (x > hi ? hi : x); }

struct Params {
    double volume = 5, treble = 3, middle = 7, bass = 5, presence = 5, clip = 0, sag = 0, master = 6.5;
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
        aaup.set(18000, FSI); aadn.set(18000, FSI);
        built = false; brightPos = tgt.bright ? 1.0 : 0.0; update(tgt, true); reset(); gliding = false;
    }
    void reset() {
        aaup.reset(); aadn.reset();
        for (auto* b : {&chp, &cp1, &cp2, &clp1, &clp2, &cdrv, &cmk, &psh, &rsh}) b->reset();
        // DC operating point of every stage, then each network charged to it
        q1.settle(); qd.settle(); q2.settle(); q3.settle(); ltp.settle();
        rN1.initDC(don ? qd.vd0 : q1.vd0); rN2.initDC(q2.vd0); rN3.initDC(q3.vd0); dN.initDC(q1.vd0); dL.initDC(qd.vd0);
        cpl.initDC(ltp.d20); fb.initDC(0);
        vout = 0; ofade = 0; vposR = vnegR = railRest(); ph = 0; psin = 0; pcos = 1; xf = 0; isense = 0; dsag = 0; ltp.iinj = 0; ltp.Vp = LTP_V; ltp.Vn = -LTP_V;
    }
    // A new setting glides there (v0.5): the continuous knobs move toward it with a 10 ms time constant, the circuit rebuilt every
    // 32 samples, as a turned pot moves through its travel rather than jumping (an instant jump of Master or Clip clicked); the
    // switches (Bright, Shift, Output) change at once. Before prepare(), and for a setting that does not change, nothing glides.
    void setParams(const Params& np) {
        if (np == tgt) return;
        tgt = np;
        if (!built) { brightPos = np.bright ? 1.0 : 0.0; update(np, false); return; }
        if (!gliding) { gliding = true; gcount = GS; }
    }
    void process(float* buf, int n) { for (int i = 0; i < n; ++i) buf[i] = (float)tick(buf[i]); }
    double tick(double in) {
        if (gliding && ++gcount >= GS) { gcount = 0; glideStep(); }
        const double xin = in * p.inputVolts;
        double ydec = 0;
        for (int k = 0; k < OS; ++k) {
            UH20_LAP(0);
            const double u = aaup.process(k == 0 ? xin * OS : 0.0);
            UH20_LAP(1);
            const double a = amp(u);
            UH20_LAP(12);
            const double z = aadn.process(a);
            UH20_LAP(13);
            if (k == 0) ydec = z;
        }
        return ydec * gout;
    }

    static constexpr int GS = 32;              // glide: samples between rebuilds
    static constexpr double GLIDE_TAU = 0.010;  // glide: time constant (s)
    Params tgt; bool gliding = false; int gcount = 0;
    double brightPos = 0;   // the bright switch's contact, 0 open .. 1 closed (glided)
    double BRIGHT_C = 390e-12, BRIGHT_R = 33e3;   // HELL: 390 pF in series with 33k (v0.4.1: 1 nF alone, +7 dB of level at low Volume)
    int ofade = 0, OFADE = 1;   // the output switch's crossfade (samples left, length)
    void glideStep() {
        const double a = 1 - std::exp(-GS / (GLIDE_TAU * srate));
        Params c = tgt;   // the switches and calibrations at once
        auto mv = [&](double cur, double t) { const double v = cur + (t - cur) * a; return std::abs(t - v) < 1e-3 ? t : v; };
        c.volume = mv(p.volume, tgt.volume); c.treble = mv(p.treble, tgt.treble); c.middle = mv(p.middle, tgt.middle); c.bass = mv(p.bass, tgt.bass);
        c.presence = mv(p.presence, tgt.presence); c.clip = mv(p.clip, tgt.clip); c.sag = mv(p.sag, tgt.sag); c.master = mv(p.master, tgt.master);
        // Drive glides within its travel; across its switch (0) it changes at once, as the switch's own crossfade covers that
        c.drive = (tgt.drive >= 0.05) == (p.drive >= 0.05) ? mv(p.drive, tgt.drive) : tgt.drive; c.trimDb = mv(p.trimDb, tgt.trimDb);
        { const double bt = tgt.bright ? 1.0 : 0.0, nb = brightPos + (bt - brightPos) * a; brightPos = std::abs(bt - nb) < 1e-3 ? bt : nb; }
        update(c, false);
        if (c == tgt && brightPos == (tgt.bright ? 1.0 : 0.0)) gliding = false;
    }

    // ---------------------------------------------------------------- circuit
    static constexpr double VPRE = 18;        // preamp supply
    static constexpr double RL = 8;            // speaker load, ohms
    static constexpr double GLM = 1 + 22e3 / 5.6e3;   // LM3886 non-inverting gain
    static constexpr double KREC = 1.0 / 20;   // speaker output to the cab simulator's input (19.1k/1k divider)
    // The output's calibration, not a part of the circuit: the plug-in reads the REC or AMP jack as an interface would, 2.4 V peak
    // = 0 dBFS (the output's counterpart of the input's 1.6 V, Params::inputVolts). The REC jack's ceiling, the LM3886 clipping
    // through the divider and the cab simulator, is about 2.3 V, so the hottest settings peak just under 0 dBFS and the studio clean
    // about 7.5 dB under it (hardware/DESIGN.md, v0.4.1). Applied at the very end, with the output trim.
    static constexpr double VFS = 2.4;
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
    static int osFor(double sr) { return kRef || sr < 80000 ? UH20_OS : std::max(1, sr < 160000 ? UH20_OS / 2 : UH20_OS / 4); }
    int OS = UH20_OS;
    jk::GateClamp gc1, gcD, gc2, gc3, gcL;   // the gates' clamps (early-out biases from jk::gateOff, per knob move)
    jk::DiodeStringSolver led;
    // the stage solves: the reference engine's general ones, or the analytic ones (the same roots, to rounding)
    static inline double gate(double vth, double rth, double vs, jk::GateClamp& c) { if constexpr (kRef) return jk::gateClamp(vth, rth, vs); else return c(vth, rth, vs); }
    static inline double stage(jk::JStage& q, double vg, double G, double J) {
        if constexpr (kRef) return q.tick(vg, [&](double v) { return G * v - J; }); else return q.tickLin(vg, G, J);
    }
    Params p;
    double srate = 48000, FSI = 384000;
    Butter8 aaup, aadn;
    jk::JStage q1, qd, q2, q3;     // input stage, Drive stage, the two gain stages
    jk::LongTailPair ltp;
    jk::Network<10> rN1;  // Q1 drain -> 4.7k -> A -> Mark III stack -> Volume (bright) -> 22n -> Q2 gate (1M); A -> 0.47u -> LEDs
    jk::Network<3> rN2;   // Q2 drain -> 22n -> 100k -> Q3 gate (6.8k)
    jk::Network<5> rN3;   // Q3 drain -> 100n -> 47k -> Master (1M log) -> 0.1u -> LTP gate (1M)
    // DRIVE stage parts (v0.3.1): coupling cap, the resistors above and below the 100k pot, gate stopper, drain resistor and the
    // capacitor across it, source resistor and its (partial) bypass
    struct DriveParts { double Cc = 47e-9, Rtop = 100e3, Rbot = 5600, Rstop = 47e3, Rd = 68e3, Cd = 470e-12, Rs = 1500, Cs = 0.68e-6; } dp;
    jk::Network<5> dN;    // Drive: Q1 follower -> 1k -> 47n -> 100k -> 100k log pot (3.3k below it) -> 47k gate stopper -> Drive stage gate
    jk::Network<1> dL;    // Drive stage drain: 470p across its 68k drain resistor
    jk::Network<2> cpl;   // LTP drain 2 -> 1u -> LM3886 + input (47k)
    jk::Network<2> fb;    // speaker -> 100k -> LTP gate 2 (4.7k; Presence: 0.1u + 5k)
    Biquad chp, cp1, cp2, clp1, clp2;
    double a1 = 0, a2 = 0, csc = 4.12 / 14.12, gout = 1;
    bool con = false, don = false, built = false; int xf = 0, XF = 32768;   // Drive switch fade: ~85 ms
    double rsup = 0.3, vout = 0, vposR = 30, vnegR = 30, ph = 0;
    // CLIP parts (v0.5). The clipper sits at Q3's gate; its drive gain is set so that a medium pick (196 Hz at 0.1 of full scale)
    // reaches the LEDs at the same overdrive whatever LAUT and ANTRIEB are: the overdrive at Clip c is X10 c / 10 times the one-LED
    // knee (VL), at 10 about the depth of a Jubilee's diode switch. The level G3 a medium pick produces was measured from this circuit
    // at Clip 0 (G3L, rows ANTRIEB 0..10, columns LAUT 0..10, the base tone settings), and the head's MCU sets the drive's gain
    // digital pot from it (log-bilinear between the grid points): G = X VL / G3L, from 1 to Gmax. The drive stage: Rf (100k) || Cf
    // (2.2 nF) over that digital pot, so G(s) = (G + s Rf Cf) / (1 + s Rf Cf), the added drive in the lows and mids. The level hold
    // is the same network upside down (a second digital pot, ganged by the MCU), m / G(s) at every frequency, then a gain of m set by
    // the Clip pot (1 at 0 to M10 at 10; M10 from 1.5 where the amp is clean to 4 where it saturates, from the same table), which keeps
    // the loudness about where Clip 0 has it. Rs into the LEDs (two red LEDs in
    // series on the positive swing, one on the negative); Rout from the last buffer to Q3's gate (G3's own source resistance).
    struct ClipParts { double Rf = 100e3, Cf = 2.2e-9, Rs = 4.7e3, Rout = 6.2e3, Vsat = 13.5, VL = 1.8, X10 = 2.5, M10lo = 1.5, M10hi = 4.0, Llo = 0.05, Lhi = 0.4, Gmax = 214; } cp;
    static constexpr double G3L[11][11] = {
        {0.0002, 0.0079, 0.0155, 0.0229, 0.0300, 0.0369, 0.0927, 0.1436, 0.1967, 0.2577, 0.3336},
        {0.0002, 0.0075, 0.0148, 0.0218, 0.0286, 0.0352, 0.0887, 0.1377, 0.1891, 0.2488, 0.3240},
        {0.0003, 0.0104, 0.0204, 0.0300, 0.0394, 0.0484, 0.1214, 0.1874, 0.2549, 0.3306, 0.4220},
        {0.0003, 0.0132, 0.0259, 0.0382, 0.0500, 0.0615, 0.1534, 0.2349, 0.3157, 0.4032, 0.5046},
        {0.0004, 0.0160, 0.0314, 0.0462, 0.0606, 0.0745, 0.1845, 0.2796, 0.3709, 0.4682, 0.5384},
        {0.0005, 0.0188, 0.0369, 0.0543, 0.0711, 0.0873, 0.2145, 0.3212, 0.4207, 0.5159, 0.5570},
        {0.0009, 0.0337, 0.0665, 0.0985, 0.1295, 0.1597, 0.3907, 0.5330, 0.5735, 0.5948, 0.6091},
        {0.0010, 0.0397, 0.0783, 0.1158, 0.1521, 0.1872, 0.4432, 0.5659, 0.5970, 0.6125, 0.6229},
        {0.0011, 0.0416, 0.0819, 0.1207, 0.1580, 0.1938, 0.4390, 0.5568, 0.6073, 0.6216, 0.6305},
        {0.0011, 0.0438, 0.0859, 0.1261, 0.1643, 0.2007, 0.4344, 0.5515, 0.6145, 0.6286, 0.6361},
        {0.0012, 0.0469, 0.0912, 0.1327, 0.1714, 0.2074, 0.4283, 0.5464, 0.6212, 0.6331, 0.6390}};
    static double g3Level(double volume, double drive) {
        const double v = clampd(volume, 0, 10), d = clampd(drive, 0, 10); const int i = std::min((int)d, 9), j = std::min((int)v, 9);
        const double a = d - i, b = v - j;
        const double l = (1 - a) * ((1 - b) * std::log(G3L[i][j]) + b * std::log(G3L[i][j + 1])) + a * ((1 - b) * std::log(G3L[i + 1][j]) + b * std::log(G3L[i + 1][j + 1]));
        return std::exp(l);
    }
    double ledV = 0;   // the drive stage's output, the LEDs' open-circuit drive (tests read its peaks)
    void clipLaw(const Params& q, double& G, double& m) const {
        const double c = clampd(q.clip / 10, 0, 1);
        const double L = g3Level(q.volume, q.drive);
        G = clampd(cp.X10 * c * cp.VL / L, 1, cp.Gmax);
        // the makeup's gain at Clip 10: M10lo where the amp is clean (G3 level up to Llo), rising (log) to M10hi where it saturates
        // (from Lhi): there the loudness is the saturation's, so the makeup adds compression and sustain rather than level
        const double s = clampd(std::log(L / cp.Llo) / std::log(cp.Lhi / cp.Llo), 0, 1);
        m = 1 + (cp.M10lo + (cp.M10hi - cp.M10lo) * s - 1) * c;
    }
    Biquad cdrv, cmk, psh, rsh; bool pshelf = false;
    // LEDs: a red LED one way, two in series the other (1.8 V at 10 mA each)
    static constexpr double NVT1 = 2.0 * jk::VT, NVT2 = 4.0 * jk::VT;
    const double ISLED = 0.01 / std::exp(1.8 / NVT1), ISLED2 = 0.01 / std::exp(3.6 / NVT2);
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
    struct SagParts { double law = 2.0, Reff = 20.0, Ra = 33e3, Rr = 100e3, C = 1e-6, kL = 0.5, kP = 22e3 / (2 * 30e3), Dmax = 9.0; } sp;
    double ksag = 0, isense = 0, dsag = 0; bool son = false;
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
    static constexpr double RAILK = 0.25, LMK = 1.0;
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

    inline double amp(double vin) {
        const double g1 = gate(vin, 1e3, q1.vs, gc1);
        const double d1 = stage(q1, g1, 0, 0);   // drain drives an op-amp follower only
        double b1 = buf(d1);
        UH20_LAP(2);
        if (don || xf > 0) {   // DRIVE: Q1's follower -> Drive pot -> the cascaded J201 -> its own follower, in place of Q1's
            // the gate conducts when driven hard: solve it against the network's Thevenin at the gate and put that current back
            // into the network, so the coupling capacitor charges (bias shift) as in the circuit
            const double voc = dN.injV(b1), gd = gate(voc, dN.Zi, qd.vs, gcD), ig = (voc - gd) / dN.Zi;
            dN.process(b1, -ig);
            const double bs = buf(stage(qd, gd, dL.portG(), dL.portJ()));
            dL.process(qd.vd);
            if (xf > 0) {   // the switch moving while playing: a short crossfade of the signal and a slower glide of the DC level,
                            // so it neither clicks nor thumps (the circuit's switch would pop; the plug-in does not need to)
                const double t = 1.0 - (double)--xf / XF, wa = std::min(1.0, 8 * t), wd = t * t * (3 - 2 * t);
                const double on = don ? wa : 1 - wa, dc = don ? wd : 1 - wd;
                b1 = (1 - on) * (b1 - q1.vd0) + on * (bs - qd.vd0) + q1.vd0 + dc * (qd.vd0 - q1.vd0);
            } else b1 = bs;
        }
        UH20_LAP(3);
        const double w = rN1.process(b1, 0.0);
        UH20_LAP(5);
        const double d2 = stage(q2, gate(w, rN1.rOut, q2.vs, gc2), rN2.portG(), rN2.portJ());
        UH20_LAP(6);
        double g3 = rN2.process(d2), r3 = rN2.rOut;
        if (con) {   // CLIP: node G3 -> drive stage (gain G) -> Rs -> the LEDs -> buffer -> makeup (k) -> buffer -> Rout -> Q3's gate
            const double v = std::clamp(cdrv.process(g3), -cp.Vsat, cp.Vsat); ledV = v;
            // the LEDs: two in series conduct on the positive swing, one on the negative
            double il; if constexpr (kRef) il = jk::diodeString(v, cp.Rs, ISLED2, NVT2, ISLED, NVT1); else il = led.solve(v, cp.Rs, ISLED2, NVT2, ISLED, NVT1);
            g3 = cmk.process(v - il * cp.Rs); r3 = cp.Rout;
        }
        UH20_LAP(4);
        const double d3 = stage(q3, gate(g3, r3, q3.vs, gc3), 0, 0);
        UH20_LAP(7);
        double b3 = buf(d3);
        if (pshelf) b3 = q3.vd0 + std::clamp(psh.process(b3 - q3.vd0), -13.5, 13.5);   // Presence gang B (flat at 5: bypassed), within its rails
        const double g1raw = rN3.process(b3), g1rout = rN3.rOut;
        UH20_LAP(8);
        // power section: long-tailed pair (gate 2 = the feedback network's output, from last sample's speaker voltage)
        const double gp = gate(g1raw, g1rout, ltp.vt, gcL);
        double dp; if constexpr (kRef) dp = ltp.tick(gp, fb.outV(vout), cpl.portG(), cpl.portJ()); else dp = ltp.tickFast(gp, fb.outV(vout), cpl.portG(), cpl.portJ());
        UH20_LAP(9);
        const double vp = cpl.process(dp);
        // LM3886 into the speaker, limited by its rails (a few volts of dropout)
        // (v0.5) its output saturates smoothly within LMK of the limit, as a power amp's output stage does (a hard clamp aliased)
        vout = softRail(GLM * vp, -(vnegR - DROP), vposR - DROP, LMK);
        fb.process(vout);
        // rails: full-wave rectified 60 Hz secondary through the supply resistance (winding + Sag) into the reservoirs
        double vsec;
        if constexpr (kRef) {
            ph += 60.0 / FSI; if (ph >= 1) ph -= 1;
            vsec = VPK * std::abs(std::sin(2 * kPi * ph)) + 0.9 - 0.9;
        } else {   // the same sine from a rotating phasor, re-anchored to the exact phase every cycle
            ph += 60.0 / FSI;
            if (ph >= 1) { ph -= 1; psin = std::sin(2 * kPi * ph); pcos = std::cos(2 * kPi * ph); }
            else { const double sn = psin * rcos + pcos * rsin; pcos = pcos * rcos - psin * rsin; psin = sn; }
            vsec = VPK * std::abs(psin);
        }
        if constexpr (kRef) {
            const double ip = (vout > 0 ? vout / RL : 0) + IQ, in = (vout < 0 ? -vout / RL : 0) + IQ;
            vposR += ((vsec > vposR ? (vsec - vposR) / rsup : 0) - ip) / (CRES * FSI);
            vnegR += ((vsec > vnegR ? (vsec - vnegR) / rsup : 0) - in) / (CRES * FSI);
            // Sag: the speaker current, full-wave rectified and smoothed, sets the current the transconductor pulls from the regulator's
            // adjust node (limited); the rail falls by that current times R2, through R2 || Cadj
            if (son) {
                isense += (std::abs(vout) / RL - isense) / (SAG_TS * FSI);
                const double tg = std::min(ksag * isense, sp.Dmax);
                dsag += (tg - dsag) * (1 / (sp.Rr * sp.C) + (tg > dsag ? 1 / (sp.Ra * sp.C) : 0)) / FSI;
                ltp.Vn = -LTP_V + sp.kL * dsag; ltp.Vp = LTP_V - sp.kP * sp.kL * dsag;
            }
        } else {   // the same with the divisions as precomputed reciprocals
            const double il = vout * (1 / RL), ip = (vout > 0 ? il : 0) + IQ, in = (vout < 0 ? -il : 0) + IQ;
            vposR += ((vsec > vposR ? (vsec - vposR) * grsup : 0) - ip) * kres;
            vnegR += ((vsec > vnegR ? (vsec - vnegR) * grsup : 0) - in) * kres;
            if (son) {
                isense += (std::abs(il) - isense) * ksense;
                const double tg = std::min(ksag * isense, sp.Dmax);
                dsag += (tg - dsag) * (tg > dsag ? kat : krt);
                ltp.Vn = -LTP_V + sp.kL * dsag; ltp.Vp = LTP_V - sp.kP * sp.kL * dsag;
            }
        }
        UH20_LAP(10);
        // outputs: REC = the speaker voltage through the 1/20 divider into the cab simulator; AMP = the same, uncabbed
        const double y = vout * KREC;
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
            const double t = clampd(p.treble / 10, 0.0004, 0.9996), b = std::max(bassLaw(p.bass / 10), 0.0004), m = std::max(middleLaw(p.middle / 10), 0.004);
            const double vv = clampd(levelLaw(p.volume / 10), 0.0005, 0.9995);
            // every pot <= 100k: the network is the original scaled by 1/10 (R) and 10 (C), driven by the drain's follower through
            // 6.8k (Q1's 68k drain resistance / 10), so its transfer is unchanged
            auto& n = rN1; n.clear(); n.rs = 6800; n.inj = 9;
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
            n.C(7, 8, 220e-9); n.R(8, -1, 100e3);     // 8 = Q2 gate
            n.out = 8; n.build(fs);
        }
        q2.Vdd = VPRE; q2.Rd = 47e3; q2.src.clear(); q2.src.R(0, -1, 2200); q2.src.C(0, -1, 22e-6); q2.build(fs);
        { auto& n = rN2; n.clear(); n.rs = 1; n.C(0, 1, 22e-9); n.R(1, 2, 100e3); n.R(2, -1, 6800); n.out = 2; n.build(fs); }
        q3.Vdd = VPRE; q3.Rd = 47e3; q3.src.clear(); q3.src.R(0, -1, 2200); q3.src.C(0, -1, 22e-6); q3.build(fs);
        // ---- CLIP (v0.5)
        con = p.clip >= 0.05;
        {
            double G, m; clipLaw(p, G, m);
            const double tau = cp.Rf * cp.Cf, K = 2 * fs;
            cdrv.firstOrder(G, tau, 1, tau, K);           // the drive: (G + s tau) / (1 + s tau)
            cmk.firstOrder(m, m * tau, G, tau, K);        // the level hold: m (1 + s tau) / (G + s tau)
        }
        const double ma = clampd(levelLaw(p.master / 10), 0.0005, 0.9995);
        { auto& n = rN3; n.clear(); n.rs = 4700; n.C(0, 1, 1e-6); n.R(1, 2, 4700); n.R(2, -1, 1e9);   // Q3 follower, 47k / 10
          n.R(2, 3, 100e3 * (1 - ma)); n.R(3, -1, 100e3 * ma); n.C(3, 4, 1e-6); n.R(4, -1, 100e3); n.out = 4; n.build(fs); }
        {   // Presence gang B: the treble shelf, (1 + s t A) / (1 + s t) above 5 (A = its gain at the top), the inverse below; t puts
            // the shelf's middle at PRES_FC
            const double db = PRES_DB * (clampd(p.presence, 0, 10) - 5) / 5, A = std::pow(10.0, std::abs(db) / 20), t = 1 / (2 * kPi * PRES_FC * std::sqrt(A)), K = 2 * fs;
            pshelf = db != 0; if (db > 0) psh.firstOrder(1, t * A, 1, t, K); else psh.firstOrder(1, t, 1, t * A, K);
            const double dr = PRES_REC_DB * (clampd(p.presence, 0, 10) - 5) / 5, Ar = std::pow(10.0, std::abs(dr) / 20), tr = 1 / (2 * kPi * PRES_REC_FC * std::sqrt(Ar));
            if (dr > 0) rsh.firstOrder(1, tr * Ar, 1, tr, K); else rsh.firstOrder(1, tr, 1, tr * Ar, K);
        }
        // ---- DRIVE: a cascaded J201 of the same family (Rd 68k || 470p, Rs 1.5k || 0.68u), fed through 47n and a 100k log pot with
        // 100k above it and 3.3k below it (so the stage's input runs from 1/60 of Q1's output just past the switch to 1/2 at 10: the low
        // end starts just above the clean tone's level, the top is the most gain the design allows), into the gate through a 47k stopper; at 0 a switch takes the
        // stage out (Q1 drives the stack, as v0.2). The stopper limits the gate current when the gate conducts and the small coupling
        // capacitor lets the bias recover in milliseconds, so a hard pick cannot block the stage; the partial bypass trims the lows
        // ahead of the clipping and the 470p the fizz after it.
        const bool donNew = p.drive >= 0.05;

        qd.Vdd = VPRE; qd.Rd = dp.Rd; qd.src.clear(); qd.src.R(0, -1, dp.Rs); qd.src.C(0, -1, dp.Cs); qd.build(fs);
        { auto& n = dL; n.clear(); n.rs = 1; n.C(0, -1, dp.Cd); n.out = 0; n.build(fs); }   // Vdd is AC ground: the cap sits across Rd
        if (donNew || first) {   // switched out, the stage keeps its last pot setting while it fades away
            const double dv = clampd(levelLaw(p.drive / 10), 0.0005, 0.9995);
            auto& n = dN; n.clear(); n.rs = 1000; n.inj = 4; n.C(0, 1, dp.Cc); n.R(1, 2, dp.Rtop); n.R(2, 3, 100e3 * (1 - dv)); n.R(3, -1, 100e3 * dv + dp.Rbot);
            n.R(3, 4, dp.Rstop); n.out = 4; n.build(fs);
        }
        if (donNew != don && !first) {
            if (donNew && xf == 0) { qd.settle(); dN.initDC(q1.vd0); dL.initDC(qd.vd0); }   // switching the stage in: it starts at its operating point
            xf = XF - xf;                                                  // a reversal mid-fade continues from where it is
        }
        don = donNew;
        // Miller input capacitance of each J201 at its operating point, at its gate node
        // ---- power: long-tailed pair (J201 x2, 22k drains, 30k tail, +/-15 V), coupling into the LM3886, feedback with Presence
        { auto& n = cpl; n.clear(); n.rs = 1; n.C(0, -1, CCOMP); n.C(0, 1, 1e-6); n.R(1, -1, 47e3); n.out = 1; n.build(fs); }   // CCOMP: dominant-pole compensation at the pair's output
        { auto& n = fb; n.clear(); n.rs = 100e3; n.R(0, -1, 4700); n.C(0, 1, 0.1e-6); n.R(1, -1, presenceR(p.presence)); n.out = 0; n.build(fs); }
        rsup = 0.3; grsup = 1 / rsup; kres = 1 / (CRES * fs); ksense = 1 / (SAG_TS * fs);
        krt = 1 / (sp.Rr * sp.C * fs); kat = krt + 1 / (sp.Ra * sp.C * fs);
        rsin = std::sin(2 * kPi * 60.0 / fs); rcos = std::cos(2 * kPi * 60.0 / fs);
        // rsup: the secondary's winding resistance (v0.3's Sag rheostat in the supply is gone: Sag acts on the pair, above)
        son = p.sag >= 0.05; { const double x = clampd(p.sag / 10, 0, 1); ksag = sp.Reff * std::pow(x, sp.law); }   // the Sag pot (law: x^law)
        if (!son) { isense = 0; dsag = 0; ltp.Vp = LTP_V; ltp.Vn = -LTP_V; }
        // cab simulator: Sallen-Key high-pass, two MFB band-passes summed in, two Sallen-Key low-passes (active filters on E96 values),
        // fitted through this circuit at Volume 5, Treble 3, Middle 7, Bass 5, Presence 5, Master 6.5 to the measured studio clean
        // tone: 1.39 dB rms, 60 Hz - 12.5 kHz
        chp.hp2(101.090, 1.2775, fs);
        cp1.bp2(276.845, 1.4134, fs); a1 = std::pow(10.0, 10.5098 / 20) - 1;
        cp2.bp2(2791.552, 2.7093, fs); a2 = std::pow(10.0, 9.8481 / 20) - 1;
        clp1.lp2(4855.70, 1.1474, fs); clp2.lp2(4855.70, 1.1474, fs);
        gout = std::pow(10.0, p.trimDb / 20) / VFS;   // REC and AMP read with the same calibration (v0.4.0: 0.5 V and 2 V)
        gc1.vOff = jk::gateOff(1e3); gcD.vOff = jk::gateOff(dN.Zi); gc2.vOff = jk::gateOff(rN1.rOut); gc3.vOff = jk::gateOff(con ? cp.Rout : rN2.rOut); gcL.vOff = jk::gateOff(rN3.rOut);
        if (!first && force) {}
        (void)force;
    }
};

} // namespace uh20
