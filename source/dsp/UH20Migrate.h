// SPDX-License-Identifier: AGPL-3.0-or-later
// Saved-state migration (v0.5): one mechanism for every knob whose meaning changed under a saved number.
//
// The plug-in writes kStateVersion into its state on save (PluginProcessor::getStateInformation). A state without the attribute
// was saved by v0.4.x or earlier and reads as kLegacyVersion. On load, every registered map whose `below` is above the state's
// version is applied to its parameter's stored value (PluginProcessor::setStateInformation). Each map is a data table and a pure
// function of the old knob value, checked by its tool against its declared limit (the tool named beside each entry).
//
// A state without a version cannot tell v0.3.1 / 0.4.x (the transconductor Sag) from v0.1-0.3.0 (other Sags): the maps read it
// as 0.3.1 / 0.4.x, the releases the rulings name.
//
// Registered:
//   sag  (DURCHHANG): v0.4.x's Sag k -> v0.5's k', matched by Sag's own effect (each engine against its own Sag 0, same context);
//        declared uniform limit |delta effect| <= 0.5 dB at every old setting and context; checked by tools/sag_migration.py. The best map there is misses it
//        from old Sag 5 up, by 0.70 dB at most (old 7.35, Volume 5, Master 8; the tool's own three settings: 0.68): v0.5's Sag takes more from a clean setting and less from a driven one than v0.4.x's did,
//        and one knob cannot follow both. Accepted and printed as FAIL (2026-12-24).
//   Volume, Treble, Middle, Bass, Presence, Master, Output trim (panelFrom04): the settings that sound like v0.4.1's, by circuit response
//        (tools/session_migration.py): Volume and Master by the level at 1 kHz after them, Middle and Bass by the least residual of the tone stack's
//        response, Treble and Presence jointly by the speaker's (at most 0.41 dB RMS over 40 Hz-16 kHz), smoothed over the plane; between equal
//        matches the one with less Presence, which hisses less. The power chip's gain is lower since v0.5, so the same drive is quieter at the
//        speaker: the Output trim takes that up, after the circuit, which costs neither headroom nor signal-to-noise. Declared limit: loudness
//        within 0.3 LU (the mean over the four reference DIs) at the defaults and at Treble 4 / Presence 6. Volume over 5 plays with tighter lows
//        than v0.4.1 did (the pad ahead of Q2), and Drive and Clip are other circuits: those sessions load at the same number, not the same sound.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstring>

namespace uh20::migrate {

constexpr int kStateVersion = 5;    // written on save from v0.5 on
constexpr int kLegacyVersion = 4;   // a state without the attribute: v0.4.x (or earlier: see above)

// a monotone piecewise-cubic (Fritsch-Carlson) through n points (x ascending), clamped to the end values outside them
inline double pchip(const double* x, const double* y, int n, double v) {
    if (v <= x[0]) return y[0];
    if (v >= x[n - 1]) return y[n - 1];
    int i = 0; while (v > x[i + 1]) ++i;
    auto slope = [&](int k) { return (y[k + 1] - y[k]) / (x[k + 1] - x[k]); };
    auto tangent = [&](int k) {
        if (k == 0) return slope(0);
        if (k == n - 1) return slope(n - 2);
        const double a = slope(k - 1), b = slope(k);
        if (a * b <= 0) return 0.0;
        const double w1 = 2 * (x[k + 1] - x[k]) + (x[k] - x[k - 1]), w2 = (x[k + 1] - x[k]) + 2 * (x[k] - x[k - 1]);
        return (w1 + w2) / (w1 / a + w2 / b);
    };
    const double h = x[i + 1] - x[i], t = (v - x[i]) / h, t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * y[i] + (t3 - 2 * t2 + t) * h * tangent(i) + (-2 * t3 + 3 * t2) * y[i + 1] + (t3 - t2) * h * tangent(i + 1);
}

// Sag: v0.4.x knob -> v0.5 knob. The table is tools/sag_migration.py's fit: at each old setting the least worst miss over its six contexts.
inline constexpr double kSagOld[] = {0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.0, 7.5, 8.0, 9.0, 10.0};
inline constexpr double kSagNew[] = {0.0, 0.350, 0.690, 1.018, 1.323, 1.620, 1.915, 2.482, 2.990, 3.462, 3.885, 4.030, 4.117, 4.235, 4.315};
inline double sagFrom04(double k) {
    if (k < 0.05) return k;   // below the switch Sag is off in both (v0.4.x: Sag 0 is off); keep the number
    return pchip(kSagOld, kSagNew, (int)(sizeof(kSagOld) / sizeof(kSagOld[0])), k);
}

struct Map { const char* id; int below; double (*fn)(double); };
inline constexpr Map kMaps[] = {
    {"sag", 5, &sagFrom04},
};

// the value a parameter `id` saved at `version` loads as (the knobs that map alone)
inline double apply(const char* id, int version, double v) {
    for (const auto& m : kMaps)
        if (version < m.below && std::strcmp(m.id, id) == 0) v = m.fn(v);
    return v;
}

// ---- the tables: tools/session_migration.py's output
inline constexpr double kKnob[] = {0.1, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0, 9.5, 10.0};   // the old setting
inline constexpr double kVolume[] = {0.100, 0.291, 1.501, 3.010, 3.892, 4.514, 5.006, 7.274, 7.900, 8.561, 9.180, 9.699, 10.000, 10.000, 10.000, 10.000};
inline constexpr double kMaster[] = {0.100, 0.260, 1.501, 3.007, 3.888, 4.514, 4.999, 7.234, 7.856, 8.504, 9.665, 10.000, 10.000, 10.000, 10.000, 10.000};
inline constexpr double kMiddle[] = {0.301, 1.543, 2.953, 5.179, 6.170, 6.843, 7.403, 7.827, 8.029, 8.254, 8.492, 8.737, 8.996, 9.268, 9.590, 10.000};
inline constexpr double kBass[] = {0.143, 0.592, 1.149, 2.242, 3.289, 4.257, 5.106, 8.433, 9.050, 9.479, 9.810, 10.000, 10.000, 10.000, 10.000, 10.000};
inline constexpr double kMasterShort[] = {0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.96, 2.26, 3.54, 4.83, 6.16};   // dB the old setting is over the new one's top
inline constexpr double kTreble[11][11] = {   // [old Treble][old Presence]
    {1.08, 0.92, 0.76, 0.58, 0.38, 0.14, 0.00, 0.00, 0.00, 0.00, 0.00},
    {2.90, 2.77, 2.61, 2.41, 2.15, 1.87, 1.77, 1.95, 2.45, 3.23, 4.19},
    {4.16, 4.04, 3.89, 3.67, 3.41, 3.23, 3.32, 3.74, 4.46, 5.37, 6.30},
    {4.85, 4.70, 4.52, 4.32, 4.20, 4.39, 4.62, 5.20, 5.91, 6.54, 7.03},
    {4.90, 4.77, 4.66, 4.68, 4.85, 5.20, 5.70, 6.30, 6.85, 7.23, 7.53},
    {4.75, 4.86, 5.01, 5.26, 5.61, 6.07, 6.61, 7.14, 7.58, 7.87, 8.12},
    {5.16, 5.40, 5.68, 6.02, 6.43, 6.90, 7.41, 7.88, 8.26, 8.53, 8.77},
    {5.88, 6.16, 6.48, 6.84, 7.24, 7.69, 8.16, 8.59, 8.95, 9.20, 9.41},
    {6.66, 6.94, 7.26, 7.61, 8.00, 8.42, 8.86, 9.27, 9.58, 9.77, 9.91},
    {7.39, 7.67, 7.98, 8.33, 8.71, 9.11, 9.49, 9.80, 10.00, 10.00, 10.00},
    {8.06, 8.34, 8.66, 9.01, 9.40, 9.77, 10.00, 10.00, 10.00, 10.00, 10.00}};
inline constexpr double kPresence[11][11] = {   // [old Treble][old Presence]
    {3.32, 3.55, 3.79, 4.04, 4.33, 4.68, 5.10, 5.54, 6.14, 6.97, 7.94},
    {3.28, 3.50, 3.74, 4.02, 4.36, 4.77, 5.17, 5.42, 5.44, 5.35, 5.34},
    {3.35, 3.56, 3.79, 4.09, 4.45, 4.80, 5.01, 4.98, 4.79, 4.64, 4.69},
    {3.69, 3.91, 4.16, 4.43, 4.70, 4.99, 4.84, 4.70, 4.59, 4.66, 5.12},
    {4.38, 4.58, 4.79, 4.94, 4.99, 4.92, 4.78, 4.65, 4.66, 4.96, 5.71},
    {5.29, 5.31, 5.32, 5.26, 5.13, 4.95, 4.79, 4.71, 4.82, 5.25, 6.11},
    {5.71, 5.60, 5.46, 5.30, 5.12, 4.95, 4.82, 4.80, 4.96, 5.45, 6.33},
    {5.73, 5.57, 5.41, 5.25, 5.08, 4.94, 4.84, 4.86, 5.05, 5.57, 6.50},
    {5.64, 5.49, 5.34, 5.19, 5.04, 4.93, 4.87, 4.91, 5.15, 5.75, 6.76},
    {5.58, 5.44, 5.30, 5.15, 5.02, 4.93, 4.92, 5.06, 5.43, 6.23, 7.35},
    {5.54, 5.40, 5.27, 5.12, 4.99, 4.93, 5.05, 5.48, 6.08, 6.92, 7.91}};
inline constexpr double kToneDb[11][11] = {   // [old Treble][old Presence]
    {1.56, 1.53, 1.50, 1.48, 1.44, 1.41, 1.40, 1.42, 1.43, 1.42, 1.36},
    {1.56, 1.54, 1.51, 1.48, 1.43, 1.39, 1.39, 1.44, 1.52, 1.61, 1.68},
    {1.52, 1.51, 1.49, 1.45, 1.40, 1.38, 1.41, 1.49, 1.59, 1.69, 1.74},
    {1.42, 1.40, 1.37, 1.34, 1.33, 1.21, 1.43, 1.53, 1.62, 1.67, 1.65},
    {1.21, 1.20, 1.20, 1.23, 1.28, 1.35, 1.44, 1.53, 1.59, 1.60, 1.56},
    {1.03, 1.08, 1.13, 1.19, 1.27, 1.35, 1.44, 1.51, 1.55, 1.55, 1.51},
    {0.99, 1.05, 1.12, 1.19, 1.27, 1.35, 1.43, 1.49, 1.52, 1.52, 1.48},
    {1.00, 1.07, 1.14, 1.21, 1.28, 1.35, 1.42, 1.48, 1.51, 1.50, 1.46},
    {1.02, 1.09, 1.15, 1.22, 1.29, 1.35, 1.42, 1.47, 1.49, 1.48, 1.44},
    {1.04, 1.10, 1.16, 1.23, 1.29, 1.35, 1.41, 1.45, 1.46, 1.45, 1.39},
    {1.05, 1.11, 1.17, 1.23, 1.30, 1.35, 1.39, 1.41, 1.43, 1.41, 1.34}};
// the trim's part from the levels: 0.35 dB (the tone table is small-signal; the playing compresses a little less than it did), and what the old Volume or Master had over the new one's top, as far as the
// power section still follows it (all of it at Volume 1, a tenth from 7 on, where v0.4.1 was at its rails already)
inline double levelDb(double volume, double master) {
    constexpr int n = (int)(sizeof(kKnob) / sizeof(kKnob[0]));
    constexpr double x[] = {1.0, 3.0, 5.0, 6.0, 7.0}, y[] = {1.0, 0.85, 0.65, 0.35, 0.1};
    return -0.35 + pchip(x, y, 5, volume) * pchip(kKnob, kMasterShort, n, master);
}

// the tone and level knobs of a v0.4.x session, together: Treble and Presence trade against each other, so they are one map
struct Panel { double volume = 5, treble = 3, middle = 7, bass = 5, presence = 5, master = 6.5, trim = 0; };
inline double bilinear(const double* t, int nx, int ny, double sx, double sy, double x, double y) {   // t[ix * ny + iy] on uniform grids of steps sx, sy
    const double u = std::clamp(x / sx, 0.0, nx - 1.0), v = std::clamp(y / sy, 0.0, ny - 1.0); const int i = std::min((int)u, nx - 2), j = std::min((int)v, ny - 2);
    const double a = u - i, b = v - j; return (1 - a) * ((1 - b) * t[i * ny + j] + b * t[i * ny + j + 1]) + a * ((1 - b) * t[(i + 1) * ny + j] + b * t[(i + 1) * ny + j + 1]);
}
inline Panel panelFrom04(const Panel& o) {
    constexpr int n = (int)(sizeof(kKnob) / sizeof(kKnob[0])); Panel p;
    p.volume = pchip(kKnob, kVolume, n, o.volume); p.master = pchip(kKnob, kMaster, n, o.master); p.middle = pchip(kKnob, kMiddle, n, o.middle); p.bass = pchip(kKnob, kBass, n, o.bass);
    p.treble = bilinear(&kTreble[0][0], 11, 11, 1, 1, o.treble, o.presence); p.presence = bilinear(&kPresence[0][0], 11, 11, 1, 1, o.treble, o.presence);
    p.trim = std::clamp(o.trim + bilinear(&kToneDb[0][0], 11, 11, 1, 1, o.treble, o.presence) + levelDb(o.volume, o.master), -24.0, 24.0);
    return p;
}

}  // namespace uh20::migrate
