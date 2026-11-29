// JfetKit: the J201 (v0.5: Rootstock's smooth-cutoff Parker-Skellern J201, the same channel ngspice runs from
// hardware/spice/j201_ps.lib, with the vendor card's gate junction) and the circuit blocks the UH-20 is built from, each solved
// from that model. Signals are in volts. SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <cmath>
#include <vector>
#include <algorithm>
#include <rootstock/dsp/jfet.h>

namespace jk {

// UH20_PROFILE=1: solver call and iteration counts (tools/uh20_prof prints them); nothing otherwise
#if UH20_PROFILE
inline long count[16] = {};
#define JK_COUNT(k) (++jk::count[k])
#else
#define JK_COUNT(k) ((void)0)
#endif

// ---------------------------------------------------------------- linear networks (state-space, solved once per knob move)
template <int N>
struct Network {
    // Solved once per rebuild into state-space form: the state is the trapezoidal history current of each C and L,
    // s' = A s + B vs and out = C s + D vs, so a sample costs K^2 + 2K multiplies (K reactive parts) instead of a full nodal solve.
    // The state survives a rebuild (a pot moving), matched part by part, so turning a knob does not discharge the capacitors.
    struct El { int a, b, type; double val, g = 0, s = 0; };   // type 0 R, 1 C, 2 L; s: history current
    static constexpr int KMAX = 6;
    std::vector<El> el, old;
    double rs = 1;
    int out = N - 1, K = 0, ri[KMAX] = {};
    double A[KMAX * KMAX] = {}, Bv[KMAX] = {}, Cv[KMAX] = {}, D = 0, st[KMAX] = {};
    double P0[KMAX] = {}, PD = 0, rOut = 0;   // node-0 voltage = PD vs + P0.st (for the current drawn); Thevenin resistance at out
    // current injection at node 'inj' (into the node): its effect on the state, the output, node 0 and the node itself
    int inj = -1; double Ei[KMAX] = {}, Yi = 0, Pi = 0, Zi = 0, Vi_vs = 0, Qi[KMAX] = {};
    void clear() { for (int k = 0; k < K; ++k) el[(size_t)ri[k]].s = st[k]; old = el; el.clear(); }
    void R(int a, int b, double r) { el.push_back({a, b, 0, r}); }
    void C(int a, int b, double c) { el.push_back({a, b, 1, c}); }
    void L(int a, int b, double l) { el.push_back({a, b, 2, l}); }
    void build(double fs) {
        double M[N * N] = {}, MI[N * N];
        auto stamp = [&](int a, int b, double g) {
            if (a >= 0) M[a * N + a] += g;
            if (b >= 0) M[b * N + b] += g;
            if (a >= 0 && b >= 0) { M[a * N + b] -= g; M[b * N + a] -= g; }
        };
        if (rs > 0) stamp(0, -1, 1 / rs);
        K = 0;
        std::vector<bool> used(old.size(), false);
        for (size_t n = 0; n < el.size(); ++n) {
            auto& e = el[n];
            e.g = e.type == 0 ? 1 / e.val : (e.type == 1 ? 2 * e.val * fs : 1 / (2 * e.val * fs));
            stamp(e.a, e.b, e.g);
            if (e.type == 0) continue;
            ri[K++] = (int)n; e.s = 0;
            bool got = false;
            for (size_t o = 0; o < old.size(); ++o)
                if (!used[o] && old[o].type == e.type && old[o].a == e.a && old[o].b == e.b && old[o].val == e.val) { e.s = old[o].s; used[o] = true; got = true; break; }
            // a part whose value changed (a switched capacitor, e.g. Shift's 22 uF joining the 0.68 uF): it keeps its voltage (a
            // capacitor) or current (an inductor), whose history term is g times it, so the switch does not pop
            if (!got) for (size_t o = 0; o < old.size(); ++o)
                if (!used[o] && old[o].type == e.type && old[o].a == e.a && old[o].b == e.b) {
                    e.s = e.type == 1 ? old[o].s * e.val / old[o].val : old[o].s; used[o] = true; break;
                }
        }
        old.clear();
        double Ag[N * 2 * N];
        for (int i = 0; i < N; ++i) for (int j = 0; j < N; ++j) { Ag[i * 2 * N + j] = M[i * N + j]; Ag[i * 2 * N + N + j] = (i == j); }
        for (int k = 0; k < N; ++k) {
            int pr = k; for (int i = k + 1; i < N; ++i) if (std::abs(Ag[i * 2 * N + k]) > std::abs(Ag[pr * 2 * N + k])) pr = i;
            if (pr != k) for (int j = 0; j < 2 * N; ++j) std::swap(Ag[k * 2 * N + j], Ag[pr * 2 * N + j]);
            const double piv = Ag[k * 2 * N + k];
            for (int j = 0; j < 2 * N; ++j) Ag[k * 2 * N + j] /= piv;
            for (int i = 0; i < N; ++i) if (i != k) { const double f = Ag[i * 2 * N + k]; if (f != 0) for (int j = 0; j < 2 * N; ++j) Ag[i * 2 * N + j] -= f * Ag[k * 2 * N + j]; }
        }
        for (int i = 0; i < N; ++i) for (int j = 0; j < N; ++j) MI[i * N + j] = Ag[i * 2 * N + N + j];
        // node voltages for a unit source or a unit history current, then each part's next history current
        auto nodes = [&](double vs, int kUnit, double* V) {
            double rhs[N] = {}; if (rs > 0) rhs[0] = vs / rs;
            if (kUnit == -2) { rhs[inj] += 1; }
            else if (kUnit >= 0) { const auto& e = el[(size_t)ri[kUnit]]; if (e.a >= 0) rhs[e.a] -= 1; if (e.b >= 0) rhs[e.b] += 1; }
            for (int i = 0; i < N; ++i) { double t = 0; for (int j = 0; j < N; ++j) t += MI[i * N + j] * rhs[j]; V[i] = t; }
        };
        auto next = [&](const double* V, int j, double sj) {
            const auto& e = el[(size_t)ri[j]];
            const double v = (e.a >= 0 ? V[e.a] : 0) - (e.b >= 0 ? V[e.b] : 0);
            return e.type == 1 ? -(2 * e.g * v + sj) : 2 * e.g * v + sj;
        };
        double V[N];
        nodes(1, -1, V); D = V[out]; PD = V[0];
        { double rhs[N] = {}; rhs[out] = 1; double Vi[N]; for (int i = 0; i < N; ++i) { double t = 0; for (int j = 0; j < N; ++j) t += MI[i * N + j] * rhs[j]; Vi[i] = t; } rOut = Vi[out]; }
        for (int j = 0; j < K; ++j) Bv[j] = next(V, j, 0);
        if (inj >= 0) Vi_vs = V[inj];
        for (int k = 0; k < K; ++k) {
            nodes(0, k, V); Cv[k] = V[out]; P0[k] = V[0]; if (inj >= 0) Qi[k] = V[inj];
            for (int j = 0; j < K; ++j) A[j * KMAX + k] = next(V, j, j == k ? 1 : 0);
        }
        if (inj >= 0) { nodes(0, -2, V); Yi = V[out]; Pi = V[0]; Zi = V[inj]; for (int j = 0; j < K; ++j) Ei[j] = next(V, j, 0); }
        for (int k = 0; k < K; ++k) st[k] = el[(size_t)ri[k]].s;
    }
    void reset() { for (auto& e : el) e.s = 0; for (auto& x : st) x = 0; }
    // start at the DC operating point for a source held at vsDC: capacitors charged (open), inductors carrying their current
    // (short); a capacitor's history current is then -g v, an inductor's +i
    void initDC(double vsDC, double iInjDC = 0) {
        double M[N * N] = {}, rhs[N] = {};
        auto stamp = [&](int a, int b, double g) {
            if (a >= 0) M[a * N + a] += g;
            if (b >= 0) M[b * N + b] += g;
            if (a >= 0 && b >= 0) { M[a * N + b] -= g; M[b * N + a] -= g; }
        };
        if (rs > 0) { stamp(0, -1, 1 / rs); rhs[0] = vsDC / rs; }
        for (int i = 0; i < N; ++i) M[i * N + i] += 1e-12;
        for (auto& e : el) { if (e.type == 0) stamp(e.a, e.b, 1 / e.val); else if (e.type == 2) stamp(e.a, e.b, 1e6); }
        if (inj >= 0) rhs[inj] += iInjDC;
        for (int k = 0; k < N; ++k) {   // Gaussian elimination with partial pivoting
            int pr = k; for (int i = k + 1; i < N; ++i) if (std::abs(M[i * N + k]) > std::abs(M[pr * N + k])) pr = i;
            if (pr != k) { for (int j = 0; j < N; ++j) std::swap(M[k * N + j], M[pr * N + j]); std::swap(rhs[k], rhs[pr]); }
            for (int i = k + 1; i < N; ++i) { const double f = M[i * N + k] / M[k * N + k]; for (int j = k; j < N; ++j) M[i * N + j] -= f * M[k * N + j]; rhs[i] -= f * rhs[k]; }
        }
        double V[N]; for (int i = N - 1; i >= 0; --i) { double t = rhs[i]; for (int j = i + 1; j < N; ++j) t -= M[i * N + j] * V[j]; V[i] = t / M[i * N + i]; }
        for (int k = 0; k < K; ++k) {
            const auto& e = el[(size_t)ri[k]]; const double v = (e.a >= 0 ? V[e.a] : 0) - (e.b >= 0 ? V[e.b] : 0);
            st[k] = e.type == 1 ? -e.g * v : v * 1e6;   // inductor: its DC current through the short
        }
    }
    // current drawn from the source vs (through rs) this sample, before process(): i = (vs - V0)/rs, linear in vs
    inline double portG() const { return (1 - PD) / rs; }                      // d i / d vs
    inline double portJ() const { double v = 0; for (int k = 0; k < K; ++k) v += P0[k] * st[k]; return v / rs; }   // i = portG vs - portJ
    // with an injection node: its voltage before this sample's injection, its resistance, and the step with injection i
    inline double injV(double vs) const { double v = Vi_vs * vs; for (int k = 0; k < K; ++k) v += Qi[k] * st[k]; return v; }
    inline double portJi(double i) const { return portJ() + Pi * i / rs; }   // port current with injection: G vs - portJi(i)
    inline double outV(double vs, double i = 0) const { double y = D * vs + Yi * i; for (int k = 0; k < K; ++k) y += Cv[k] * st[k]; return y; }
    inline double process(double vs, double i) {
        double y = D * vs + Yi * i, ns[KMAX];
        for (int k = 0; k < K; ++k) y += Cv[k] * st[k];
        for (int j = 0; j < K; ++j) { double t = Bv[j] * vs + Ei[j] * i; for (int k = 0; k < K; ++k) t += A[j * KMAX + k] * st[k]; ns[j] = t; }
        for (int j = 0; j < K; ++j) st[j] = ns[j];
        return y;
    }
    inline double process(double vs) {
        double y = D * vs, ns[KMAX];
        for (int k = 0; k < K; ++k) y += Cv[k] * st[k];
        for (int j = 0; j < K; ++j) { double t = Bv[j] * vs; for (int k = 0; k < K; ++k) t += A[j * KMAX + k] * st[k]; ns[j] = t; }
        for (int j = 0; j < K; ++j) st[j] = ns[j];
        return y;
    }
};


constexpr double VT = 0.025852;   // kT/q at 27 C

// JK_LEVEL1=1: the vendor card's level-1 channel (Shichman-Hodges, v0.1-v0.4.1) with its closed forms, for A/B. Default: the
// smooth-cutoff J201 (Rootstock's ParkerSkellern = ngspice NJF level 2 in hardware/spice/j201_ps.lib, card below): level
// 1's Beta, Vto and Lambda, so it is level 1 to 0.11% from a quarter of IDSS up, but with no curvature jump at Vto (it conducts on
// below threshold at 60 mV/decade, as a real JFET does) and a knee rounded by Z = 0.01. Level 1's corner at Vto sprayed harmonics
// falling only as 1/k^3 that folded back from far above any oversampled rate. Only the channel changed: the gate junction (ig, igd,
// cj) is the vendor card's, as J201X in the netlist.
#ifndef JK_LEVEL1
#define JK_LEVEL1 0
#endif
// the card (v0.5 round 6): j201::Measured, the triode knee fitted to the Vishay datasheet's measured output curves (Z = 8: at Vds = Vgt
// the current is 92% of saturated, where level 1's sharp knee gives 100%); bias and small-signal gain are kSmooth's to 1e-6.
// JK_KNEE_SMOOTH=1: j201::Smooth (Z = 0.01, level 1's knee)
#if JK_KNEE_SMOOTH
#define JK_CARD rootstock::dsp::j201::Smooth
#define JK_CARD_EXACT rootstock::dsp::j201::kSmooth
#else
#define JK_CARD rootstock::dsp::j201::Measured
#define JK_CARD_EXACT rootstock::dsp::j201::kMeasured
#endif
struct J201 {
    static constexpr bool SquareLaw = JK_LEVEL1;   // the solvers may use the square law's closed forms (level 1 only)
    static constexpr double Beta = 1.304e-3, Vto = -0.5961, Lambda = 2.8e-3, Is = 114.5e-15, N = 1, Isr = 1.091e-12, Nr = 2, M = 0.3876, Pb = 0.5;
#if JK_LEVEL1
    // drain current for vds >= 0 (the stages here never reverse it)
    static double id(double vgs, double vds) {
        const double vov = vgs - Vto;
        if (vov <= 0 || vds <= 0) return 0;
        const double cl = 1 + Lambda * vds;
        return vds >= vov ? Beta * vov * vov * cl : Beta * vds * (2 * vov - vds) * cl;
    }
    // the same current with its partial derivatives (gm = d id / d vgs, gds = d id / d vds), for the analytic Newtons
    static inline double idd(double vgs, double vds, double& gm, double& gds) {
        const double vov = vgs - Vto;
        if (vov <= 0 || vds <= 0) { gm = gds = 0; return 0; }
        const double cl = 1 + Lambda * vds;
        if (vds >= vov) { const double q = Beta * vov * vov; gm = 2 * Beta * vov * cl; gds = q * Lambda; return q * cl; }
        const double t = vds * (2 * vov - vds); gm = 2 * Beta * vds * cl; gds = Beta * (2 * (vov - vds) * cl + t * Lambda); return Beta * t * cl;
    }
    // (the smooth model's early-exit constants: unused here, where tickLin takes the square law's own)
    static constexpr bool FastSat = false;
    static double kneeEnd() { return 1e300; }
    static constexpr double VstLn2 = 0, CurvSat = 2 * Beta;
#else
    // Rootstock's fast path (v0.3.0): the same device from two tables built exactly at start-up (about 60 kB, one instance), within
    // 4.5e-7 of the exact model's current; gm and gds are the exact slopes of what it computes, so the Newtons see a consistent
    // Jacobian. JK_EXACT_JFET=1 evaluates the exact model (ParkerSkellern, ngspice's level 2) instead.
#if JK_EXACT_JFET
    static inline const rootstock::dsp::ParkerSkellern ps{JK_CARD_EXACT};
#else
    static inline const rootstock::dsp::FastParkerSkellern<JK_CARD> ps{};
#endif
    // for tickLin's early exit: the saturated region of the fast path (exactly S^2 (1 + Lambda Vds) from a = Vds/Vsat = kneeEnd on)
#if JK_EXACT_JFET
    static constexpr bool FastSat = false;
    static double kneeEnd() { return 1e300; }
#else
    static constexpr bool FastSat = true;
    static inline const double kKneeEnd = ps.kneeEnd();   // after ps: inline statics of one class initialise in order
    static double kneeEnd() { return kKneeEnd; }
#endif
    static constexpr double VstLn2 = JK_CARD::vst * 0.69314718055994531;
    static constexpr double CurvSat = 2 * Beta * rootstock::dsp::ParkerSkellern::kCurvatureFactor;
    // drain current (any vds: reverse mode as SPICE), with no shortcuts: cutoff is no longer exactly zero
    static inline double id(double vgs, double vds) { return ps.id(vgs, vds); }
    // the same current with its partial derivatives (gm = d id / d vgs, gds = d id / d vds), for the analytic Newtons
    static inline double idd(double vgs, double vds, double& gm, double& gds) { const auto e = ps.eval(vgs, vds); gm = e.gm; gds = e.gds; return e.id; }
#endif
    static constexpr double Cgd0 = 4.06e-12, Cgs0 = 3.002e-12, Fc = 0.5;
    // junction depletion capacitance at reverse bias v (SPICE form, linear above Fc*Pb)
    static double cj(double c0, double v) {
        if (v < Fc * Pb) return c0 / std::pow(1 - v / Pb, M);
        const double f2 = std::pow(1 - Fc, 1 + M), f3 = 1 - Fc * (1 + M);
        return c0 / f2 * (f3 + M * v / Pb);
    }
    // gate-junction current (gate to source), diffusion + recombination terms as in SPICE
    static double ig(double v) {
        const double diff = Is * (std::exp(std::min(v / (N * VT), 80.0)) - 1);
        const double fac = std::pow((1 - std::min(v, 0.99 * Pb) / Pb) * (1 - std::min(v, 0.99 * Pb) / Pb) + 0.005, M / 2);
        return diff + Isr * (std::exp(std::min(v / (Nr * VT), 80.0)) - 1) * fac;
    }
    // the same current and its slope from one exponential (N = 1, Nr = 2: the diffusion term's exponential is the square of the
    // recombination term's) and one power
    static inline double igd(double v, double& slope) {
        const double e2 = std::exp(std::min(v / (Nr * VT), 40.0)), e1 = e2 * e2, u = 1 - std::min(v, 0.99 * Pb) / Pb, b = u * u + 0.005;
        const double fac = std::pow(b, M / 2), dfac = v < 0.99 * Pb ? -M * fac / b * u / Pb : 0.0;
        slope = Is * e1 / (N * VT) + Isr * (e2 / (Nr * VT) * fac + (e2 - 1) * dfac);
        return Is * (e1 - 1) + Isr * (e2 - 1) * fac;
    }
};

// ---------------------------------------------------------------- junction capacitances (v0.5 round 7)
// The J201's two gate junctions carry the vendor card's depletion charge, as the netlist's J201MX does with its diodes Dgs and Dgd
// (hardware/spice/j201_ps.lib: Cjo 3.002 pF gate-source and 4.06 pF gate-drain, M 0.3876, Vj 0.5 V, Fc 0.5): SPICE's diode charge,
//   q(v) = Cjo Vj (1 - (1 - v/Vj)^(1-M)) / (1 - M)                          v <  Fc Vj   (C = Cjo (1 - v/Vj)^-M)
//   q(v) = q(Fc Vj) + Cjo (F3 (v - Fc Vj) + M (v^2 - (Fc Vj)^2) / (2 Vj)) / F2   v >= Fc Vj   (C = Cjo (F3 + M v/Vj) / F2)
// with F2 = (1 - Fc)^(1+M), F3 = 1 - Fc (1 + M). Per unit Cjo here; c returns dq/dv.
struct Junction {
    static constexpr double M = J201::M, Vj = J201::Pb, Fc = J201::Fc, VF = Fc * Vj;
    static inline const double F2 = std::pow(1 - Fc, 1 + M), F3 = 1 - Fc * (1 + M), QF = Vj * (1 - std::pow(1 - Fc, 1 - M)) / (1 - M);
    static inline double exact(double v, double& c) noexcept {
        if (v < VF) { const double u = 1 - v / Vj, p = std::pow(u, -M); c = p; return Vj * (1 - u * p) / (1 - M); }
        c = (F3 + M * v / Vj) / F2;
        return QF + (F3 * (v - VF) + M / (2 * Vj) * (v * v - VF * VF)) / F2;
    }
    // the same charge between V0 and Fc Vj from a table (cubic Hermite on the exact charge and capacitance at its knots: 1/16 V apart
    // below V1, 1/128 V above, about 18 kB), its capacitance the interpolant's own derivative (so the solves' Jacobian is consistent
    // with the charge they integrate); within 1e-9 Cjo V of the exact charge (tests/uh20_tests.cpp). Outside, the exact form.
    static constexpr double V0 = -40, V1 = -4, H1 = 1.0 / 16, H2 = 1.0 / 128;
    static constexpr int N1 = (int)((V1 - V0) / H1 + 0.5), N2 = (int)((VF - V1) / H2 + 0.5), N = N1 + N2;
    struct Table { double q[N + 1], c[N + 1]; Table() { for (int i = 0; i <= N; ++i) { const double v = i <= N1 ? V0 + i * H1 : V1 + (i - N1) * H2; q[i] = exact(v, c[i]); } } };
    static inline const Table tab{};
    static inline double q(double v, double& c) noexcept {
        if (!(v > V0 && v < VF)) return exact(v, c);
        double x, h, ih; int i;
        if (v < V1) { x = (v - V0) * (1 / H1); i = std::min((int)x, N1 - 1); x -= i; h = H1; ih = 1 / H1; }
        else { x = (v - V1) * (1 / H2); i = std::min((int)x, N2 - 1); x -= i; i += N1; h = H2; ih = 1 / H2; }
        const double t = x, q0 = tab.q[i], q1 = tab.q[i + 1], m0 = tab.c[i] * h, m1 = tab.c[i + 1] * h, dq = q1 - q0;
        const double a2 = 3 * dq - 2 * m0 - m1, a3 = m0 + m1 - 2 * dq;
        c = (m0 + t * (2 * a2 + 3 * t * a3)) * ih;
        return q0 + t * (m0 + t * (a2 + t * a3));
    }
};
// One junction capacitance in the per-sample solves, integrated by BDF2 (Gear's second-order method, ngspice's method=gear): the
// charge's derivative is (3 q_n - 4 q_n-1 + q_n-2) / (2 T). Like backward Euler it is L-stable, so a junction behind a stiff source
// (Q1's Cgs behind 1k: 3 ns against a 2.6 us sample) settles in a sample instead of ringing at Nyquist as the trapezoidal rule's
// companion would; unlike backward Euler it is second-order accurate in band (backward Euler's damping error, theta / 2 of the
// reactance, would be about 0.2 dB at 16 kHz on the Drive stage's gate). The solves linearize the charge about a predicted voltage,
// q(v) ~ q(vp) + C(vp) (v - vp), so the capacitor is a conductance g and a current h this sample (i = g v + h), and re-linearize
// about the solution until it moves less than TOL_V from where the charge was linearized: Newton on the charge, so the charge law
// holds exactly at every sample (the linearization's error is C' (v - vp)^2 / 2 < 1e-18 C at TOL_V).
#ifndef JK_NO_JCAP
#define JK_NO_JCAP 0
#endif
struct JCap {
    static constexpr double TOL_V = 1e-3;
    double c0 = 0, k = 0;                       // Cjo, the solver's rate (1 / T)
    double qa = 0, qb = 0, va = 0, vb = 0, vc = 0;   // charge at n-1, n-2; voltage at n-1, n-2, n-3
    double g = 0, h = 0, vp = 0, qp = 0, cp = 0;   // this sample's companion; where it was linearized, the charge and capacitance there
    void prepare(double cjo, double fs) { c0 = JK_NO_JCAP ? 0 : cjo; k = fs; }   // JK_NO_JCAP=1: the junctions without charge (for A/B)
    void rest(double v) { double c; qa = qb = c0 * Junction::q(v, c); va = vb = vc = v; }
    inline void at(double v) { double c; const double q = c0 * Junction::q(v, c); c *= c0; vp = v; qp = q; cp = c; g = 1.5 * c * k; h = (1.5 * (q - c * v) - 2 * qa + 0.5 * qb) * k; }
    inline void predict() { at(3 * va - 3 * vb + vc); }   // quadratic extrapolation of the junction voltage
    inline double i(double v) const { return g * v + h; }
    inline bool near(double v) const { return std::abs(v - vp) < TOL_V; }
    // the charge kept is the linearized charge the solve's current moved (within C' TOL_V^2 / 2 of the law's), so the charge the
    // network delivered and the charge on the junction agree exactly
    inline void commit(double v) { qb = qa; qa = qp + cp * (v - vp); vc = vb; vb = va; va = v; }
};

// drain voltage of a common-source stage (drain resistor Rd to Vdd) for a given gate-source voltage and source voltage
inline double drainVoltage(double vgs, double vs, double vdd, double rd) {
    double lo = vs, hi = vdd;
    for (int it = 0; it < 60; ++it) { const double m = 0.5 * (lo + hi); if (vdd - rd * J201::id(vgs, m - vs) > m) lo = m; else hi = m; }
    return 0.5 * (lo + hi);
}
// source voltage of a stage whose source resistor Rs is NOT bypassed (or of a source follower, rd = 0): vs = Rs * Id
inline void unbypassed(double vg, double vdd, double rd, double rs, double& vd, double& vs) {
    double lo = 0, hi = std::max(vg + 1.0, 0.0) + 1.0;   // vs is between 0 and just above the gate
    hi = std::max(hi, 1.0);
    for (int it = 0; it < 70; ++it) {
        const double m = 0.5 * (lo + hi), d = rd > 0 ? drainVoltage(vg - m, m, vdd, rd) : vdd;
        if (rs * J201::id(vg - m, d - m) > m) lo = m; else hi = m;
    }
    vs = 0.5 * (lo + hi); vd = rd > 0 ? drainVoltage(vg - vs, vs, vdd, rd) : vdd;
}

// ---------------------------------------------------------------- solvers
inline long& unconverged() { static long n = 0; return n; }   // solves that ran out of iterations (tests check this stays 0)
inline long* unconvergedBy() { static long n[4] = {}; return n; }   // 0 stage, 1 pair, 2 gate clamp, 3 other

// Newton for n <= 4 unknowns with a numeric Jacobian and limited voltage steps; returns the final residual norm
template <int n, class F> double newton(F&& f, double* x, const double* scale, int maxIt = 40, double tol = 1e-11, bool count = true) {
    double r[n], r2[n], Jm[n * n], nrm = 0;
    for (int it = 0; it < maxIt; ++it) {
        f(x, r); nrm = 0; for (int i = 0; i < n; ++i) nrm = std::max(nrm, std::abs(r[i]));
        if (nrm < tol) return nrm;
        for (int j = 0; j < n; ++j) { double y[n]; for (int k = 0; k < n; ++k) y[k] = x[k]; const double h = 1e-7 * scale[j]; y[j] += h; f(y, r2); for (int i = 0; i < n; ++i) Jm[i * n + j] = (r2[i] - r[i]) / h; }
        double a[n * (n + 1)];   // Gaussian elimination on [J | -r]
        for (int i = 0; i < n; ++i) { for (int j = 0; j < n; ++j) a[i * (n + 1) + j] = Jm[i * n + j]; a[i * (n + 1) + n] = -r[i]; }
        for (int k = 0; k < n; ++k) {
            int p = k; for (int i = k + 1; i < n; ++i) if (std::abs(a[i * (n + 1) + k]) > std::abs(a[p * (n + 1) + k])) p = i;
            if (p != k) for (int j = 0; j <= n; ++j) std::swap(a[k * (n + 1) + j], a[p * (n + 1) + j]);
            if (a[k * (n + 1) + k] == 0) return nrm;
            for (int i = k + 1; i < n; ++i) { const double q = a[i * (n + 1) + k] / a[k * (n + 1) + k]; for (int j = k; j <= n; ++j) a[i * (n + 1) + j] -= q * a[k * (n + 1) + j]; }
        }
        double dx[n]; for (int i = n - 1; i >= 0; --i) { double t = a[i * (n + 1) + n]; for (int j = i + 1; j < n; ++j) t -= a[i * (n + 1) + j] * dx[j]; dx[i] = t / a[i * (n + 1) + i]; }
        double lim = 1; for (int i = 0; i < n; ++i) { const double m = std::abs(dx[i]) / (2 * scale[i]); if (m > lim) lim = m; }
        for (int i = 0; i < n; ++i) x[i] += dx[i] / lim;
    }
    if (count) ++unconverged();
    f(x, r); nrm = 0; for (int i = 0; i < n; ++i) nrm = std::max(nrm, std::abs(r[i]));
    return nrm;
}

// bracketed Newton for a strictly monotone residual f on [lo, hi] (f(lo), f(hi) of opposite signs); x is the start
template <class F> inline double solve1(F&& f, double lo, double hi, double x, double tol, double h) {
    double flo = f(lo); const bool inc = flo < 0;   // increasing if f(lo) < 0
    x = std::clamp(x, lo, hi);
    for (int it = 0; it < 80; ++it) {
        const double fx = f(x);
        if (std::abs(fx) < 1e-16) return x;
        if ((fx < 0) == inc) lo = x; else hi = x;
        if (hi - lo < tol) return 0.5 * (lo + hi);
        const double d = (f(x + h) - fx) / h;
        double n = d != 0 ? x - fx / d : 0.5 * (lo + hi);
        if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
        if (std::abs(n - x) < tol) return n;
        x = n;
    }
    ++unconverged(); ++unconvergedBy()[3];
    return x;
}

// a string of diodes/LEDs (saturation current is, emission voltage nvt) in series with rt, from a source voc: the exact current
// (Lambert's W: x = voc + k - nvt W(z), k = rt is, ln z = ln(k/nvt) + (voc + k)/nvt). Asymmetric strings take (isUp, nvtUp) for
// positive voc and (isDn, nvtDn) for negative.
inline double lambertW(double lnz) {
    double w;
    if (lnz < -2) { const double z = std::exp(lnz); w = z * (1 - z); }
    else if (lnz < 1.5) w = 0.567 * std::exp(0.6 * lnz);
    else w = lnz - std::log(lnz);
    for (int it = 0; it < 5; ++it) w = std::max(w * (1 + lnz - std::log(w)) / (1 + w), 1e-300);
    return w;
}
inline double diodeString(double voc, double rt, double isUp, double nvtUp, double isDn, double nvtDn) {
    const bool up = voc >= 0; const double is = up ? isUp : isDn, nvt = up ? nvtUp : nvtDn, av = std::abs(voc), k = rt * is;
    const double x = std::min(av + k - nvt * lambertW(std::log(k / nvt) + (av + k) / nvt), av);
    const double i = x / nvt < 30 ? is * std::expm1(x / nvt) : (av - x) / rt;
    return up ? i : -i;
}

// the same string solved by Newton on the drop across the diodes, x + rt is expm1(x/nvt) = |voc| (convex, rising), from last
// sample's drop, bracketed in [0, |voc|]; stops after a step under 1e-13 V; one exponential a step instead of Lambert's W's logs
struct DiodeStringSolver {
    double xUp = 0, xDn = 0;
    inline double solve(double voc, double rt, double isUp, double nvtUp, double isDn, double nvtDn) {
        const bool up = voc >= 0; const double is = up ? isUp : isDn, nvt = up ? nvtUp : nvtDn, av = std::abs(voc), k = rt * is, inv = 1 / nvt;
        double& xl = up ? xUp : xDn;
        double lo = 0, hi = av, x = std::clamp(xl, lo, hi);
        bool ok = false;
        JK_COUNT(8);
        for (int it = 0; it < 60; ++it) {
            JK_COUNT(9);
            const double e = std::exp(x * inv), h = x + k * (e - 1) - av;
            if (h > 0) hi = x; else lo = x;
            double n = x - h / (1 + k * inv * e); if (!(n >= lo && n <= hi)) n = 0.5 * (lo + hi);
            const bool done = std::abs(n - x) < 1e-13; x = n; if (done) { ok = true; break; }
        }
        if (!ok) return diodeString(voc, rt, isUp, nvtUp, isDn, nvtDn);
        xl = x;
        const double i = x * inv < 30 ? is * std::expm1(x * inv) : (av - x) / rt;
        return up ? i : -i;
    }
};

// ---------------------------------------------------------------- gate conduction
// a gate fed from a Thevenin source (vth, rth): the J201 gate junction conducts once forward-biased against the source.
// Solve (vth - vg)/rth = Ig(vg - vs) by bracketed Newton (monotone; always converges).
inline double gateClamp(double vth, double rth, double vs) {
    if (J201::ig(vth - vs) * rth < 1e-9) return vth;
    // (vth - g)/rth - Ig(g - vs) falls as g rises
    return solve1([&](double g) { return (vth - g) / rth - J201::ig(g - vs); }, std::min(vth, vs) - 1, vth, std::min(vth, vs + 0.5), 1e-10, 1e-7);
}
// the same clamp with an exact early-out: below a forward bias vOff (gateOff(rth), worked out once per knob move) the gate surely
// draws under 1e-9 V / rth, which is the test gateClamp makes with the junction's two exponentials and a power, so the answer is
// the same without evaluating them
inline double gateOff(double rth) {   // the largest bias at which Ig rth is still under 1e-9 (bisection; Ig rises with the bias)
    double lo = -1, hi = 1;
    for (int it = 0; it < 80; ++it) { const double m = 0.5 * (lo + hi); if (J201::ig(m) * rth < 1e-9) lo = m; else hi = m; }
    return lo - 1e-6;   // a margin: between it and the threshold gateClamp's own test decides
}
inline double gateClamp(double vth, double rth, double vs, double vOff) { if (vth - vs < vOff) return vth; JK_COUNT(10); return gateClamp(vth, rth, vs); }
// a gate's clamp with the exact early-out and, when it conducts, Newton with the junction's analytic slope from the last
// conducting sample's gate voltage, bracketed as gateClamp's; stops after a step under 1e-10 V (gateClamp's tolerance)
struct GateClamp {
    double vOff = 0, g = 0, dvs = 0; bool was = false;   // dvs: the clamped gate's slope against the source voltage (0 while it doesn't conduct)
    inline double operator()(double vth, double rth, double vs) {
        dvs = 0;
        if (vth - vs < vOff) { was = false; return vth; }
        if (J201::ig(vth - vs) * rth < 1e-9) { was = false; return vth; }
        JK_COUNT(10);
        double lo = std::min(vth, vs) - 1, hi = vth, x = was ? std::clamp(g, lo, hi) : std::min(vth, vs + 0.5);
        const double ir = 1 / rth;
        for (int it = 0; it < 60; ++it) {
            JK_COUNT(11);
            double sl; const double h = (vth - x) * ir - J201::igd(x - vs, sl);
            if (h > 0) lo = x; else hi = x;
            double n = x + h / (ir + sl); if (!(n >= lo && n <= hi)) n = 0.5 * (lo + hi);
            if (std::abs(n - x) < 1e-10 || hi - lo < 1e-10) { g = n; was = true; dvs = sl / (ir + sl); return n; }
            x = n;
        }
        was = false; const double v = gateClamp(vth, rth, vs); { double sl; J201::igd(v - vs, sl); dvs = sl / (ir + sl); } return v;
    }
};

// ---------------------------------------------------------------- circuit blocks, solved exactly every sample
// Common-source J201 stage. Drain: Rd to Vdd, loaded by a linear network (its port current i = G vd - J). Source: Rs1 in series
// with (Rs2 || Cs) to ground (Cs = 0: Rs1 + Rs2 unbypassed). Both node voltages are linear in the drain current, so the
// stage reduces to one equation in Id, solved by bracketed Newton every sample.
struct CSStage {
    double Vdd = 18, Rd = 47e3, Rs1 = 0, Rs2 = 2200, Cs = 22e-6;
    double gc = 0, jc = 0, vc = 0;      // bypass capacitor companion (trapezoidal), its voltage
    double id = 0, vd = 0, vs = 0, vd0 = 0;
    void prepare(double fs) { gc = Cs > 0 ? 2 * Cs * fs : 0; settle(); }
    // small-signal input capacitance at the operating point (Miller): Cgs bootstrapped by an unbypassed source resistor,
    // Cgd multiplied by (1 + gain to the drain); rload: the AC load on the drain besides Rd (0 = none)
    double inputCapacitance(double rload = 0) const {
        double gm, gds; J201::idd(-vs, vd - vs, gm, gds); const double rdl = rload > 0 ? Rd * rload / (Rd + rload) : Rd;
        const double rsu = Cs > 0 ? Rs1 : Rs1 + Rs2, a = gm * rdl / (1 + gm * rsu), as = gm * rsu / (1 + gm * rsu);
        return J201::cj(J201::Cgs0, -vs) * (1 - as) + J201::cj(J201::Cgd0, -vd) * (1 + a);
    }
    void settle() {   // DC operating point (capacitor open, no load current)
        double lo = 0, hi = Vdd / Rd;
        for (int it = 0; it < 80; ++it) { const double m = 0.5 * (lo + hi), s = m * (Rs1 + Rs2), d = Vdd - Rd * m;
            if (J201::id(-s, d - s) > m) lo = m; else hi = m; }
        id = 0.5 * (lo + hi); vs = id * (Rs1 + Rs2); vd = Vdd - Rd * id; vd0 = vd; vc = id * Rs2; jc = -gc * vc - 0; jc = gc * vc + (id - vc / Rs2) * 0;
        jc = gc * vc;   // capacitor at rest: i_c = gc*v - jc = 0
    }
    // vg: gate voltage; G, J: the drain load's port (i = G vd - J). Returns the drain voltage.
    inline double tick(double vg, double G, double J) {
        const double gr = 1 / Rs2, reff = Rs1 + 1 / (gr + gc), voff = jc / (gr + gc);
        const double gd = 1 / Rd + G, vdk = (Vdd / Rd + J) / gd;   // vd = vdk - Id/gd
        auto f = [&](double I) { const double s = reff * I + voff, d = vdk - I / gd; return J201::id(vg - s, d - s) - I; };
        double lo = 0, hi = std::max(Vdd / Rd + J, 1e-9) + 1e-6, I = std::clamp(id, lo, hi);
        for (int it = 0; it < 60; ++it) {
            const double fv = f(I); if (fv > 0) lo = I; else hi = I;
            const double h = 1e-9 + 1e-6 * I, df = (f(I + h) - fv) / h;
            double n = df != 0 ? I - fv / df : 0.5 * (lo + hi); if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
            if (std::abs(n - I) < 1e-13) { I = n; break; }
            I = n;
        }
        id = I; vs = reff * I + voff; vd = vdk - I / gd;
        // bypass node: vc = (I + jc)/(gr + gc); then advance the companion
        vc = (I + jc) / (gr + gc);
        const double ic = gc * vc - jc; jc = gc * vc + ic;
        return vd;
    }
};

// Source follower: drain at Vdd, Rs to ground, loaded by a network port. One equation in vs.
struct SourceFollower {
    double Vdd = 18, Rs = 10e3, vs = 0, vs0 = 0;
    void settle(double vgDC) { double lo = 0, hi = Vdd; for (int it = 0; it < 80; ++it) { const double m = 0.5 * (lo + hi); if (J201::id(vgDC - m, Vdd - m) > m / Rs) lo = m; else hi = m; } vs = vs0 = 0.5 * (lo + hi); }
    inline double tick(double vg, double G, double J) {
        auto f = [&](double s) { return J201::id(vg - s, Vdd - s) - s / Rs - (G * s - J); };
        double lo = -1, hi = Vdd, s = std::clamp(vs, lo, hi);
        for (int it = 0; it < 60; ++it) {
            const double fv = f(s); if (fv > 0) lo = s; else hi = s;
            const double h = 1e-7, df = (f(s + h) - fv) / h;
            double n = df != 0 ? s - fv / df : 0.5 * (lo + hi); if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
            if (std::abs(n - s) < 1e-11) { s = n; break; }
            s = n;
        }
        vs = s; return s;
    }
};

// A gain stage DC-coupled into a source follower (the cathode-follower pair): the follower's gate IS the gain stage's drain,
// and that gate conducts once it rises above the follower's source, loading the drain. Unknowns: gain-stage current I,
// drain voltage vd, follower source vs; solved together by damped Newton (numeric Jacobian) every sample.
struct GainFollower {
    CSStage a;                     // the gain stage (its Rd, source network, Vdd)
    double Rf = 10e3;              // follower source resistor
    double vf = 0, vf0 = 0;        // follower source voltage
    void prepare(double fs) {
        a.prepare(fs);
        // DC: follower gate current is tiny at rest but solve the pair anyway
        double x[3] = {a.id, a.vd, 0}; { double lo = 0, hi = a.Vdd; for (int it = 0; it < 80; ++it) { const double m = 0.5 * (lo + hi); if (J201::id(a.vd - m, a.Vdd - m) > m / Rf) lo = m; else hi = m; } x[2] = 0.5 * (lo + hi); }
        vf = vf0 = x[2];
    }
    inline double tick(double vg, double G, double J) {
        const double gr = 1 / a.Rs2, reff = a.Rs1 + 1 / (gr + a.gc), voff = a.jc / (gr + a.gc);
        double I = a.id, vd = a.vd, sf = vf;
        auto F = [&](const double* x, double* f) {
            const double vs = reff * x[0] + voff, ig = J201::ig(x[1] - x[2]);
            f[0] = (J201::id(vg - vs, x[1] - vs) - x[0]) * 1e4;
            f[1] = ((a.Vdd - x[1]) / a.Rd - x[0] - ig) * 1e4;
            f[2] = (J201::id(x[1] - x[2], a.Vdd - x[2]) + ig - x[2] / Rf - (G * x[2] - J)) * 1e4;
        };
        double x[3] = {I, vd, sf}; const double sc[3] = {1e-4, 1.0, 1.0};
        if (!(newton<3>(F, x, sc, 12, 1e-11, false) < 1e-11 && x[0] >= 0)) {
            // robust path: for a drain voltage, J3's current and the follower's source are each a monotone 1-D solve; the drain
            // node's KCL then falls as the drain voltage rises
            double iL = I, sL = sf;
            auto Iof = [&](double v) { iL = solve1([&](double i) { const double vs = reff * i + voff; return J201::id(vg - vs, v - vs) - i; }, 0.0, 4e-3, iL, 1e-14, 1e-11); return iL; };
            auto Sof = [&](double v) { sL = solve1([&](double t) { return J201::id(v - t, a.Vdd - t) + J201::ig(v - t) - t / Rf - (G * t - J); }, -5.0, a.Vdd + 5, sL, 1e-10, 1e-6); return sL; };
            x[1] = solve1([&](double v) { return (a.Vdd - v) / a.Rd - Iof(v) - J201::ig(v - Sof(v)); }, -5.0, a.Vdd + 5, vd, 1e-10, 1e-6);
            x[0] = Iof(x[1]); x[2] = Sof(x[1]);
        }
        a.id = std::max(x[0], 0.0); a.vd = x[1]; vf = x[2]; a.vs = reff * a.id + voff;
        a.vc = (a.id + a.jc) / (gr + a.gc); const double ic = a.gc * a.vc - a.jc; a.jc = a.gc * a.vc + ic;
        return vf;
    }
};

// A J201 common-source stage with any source network (driven by the source current, Network with rs = 0, inj = 0) and any
// drain load given as a current function load(vd). Unknowns: drain current I, drain voltage vd; solved by Newton every sample.
struct JStage {
    double Vdd = 18, Rd = 47e3, id = 0, vd = 0, vs = 0, vd0 = 0, idPrev = 0, idPrev2 = 0, gLast = -1, igdC = 0;
    static constexpr double IMAX = 4 * J201::Beta * J201::Vto * J201::Vto * 4 + 1e-3;   // the bracket's top (any stage here: 18 V / Rd is less)
    static constexpr double TOL_I = 1e-10;   // tickLin's last step (A): quadratic convergence leaves the root within ~1e-16 A
    Network<3> src;
    JCap cgs, cgd;            // (round 7) the junction capacitances, gate-source and gate-drain
    double igate = 0, igj = 0;   // this sample's current from the gate's network into the gate (junction + both capacitances), the junction's part
    long passes = 0, extra = 0;  // tickCap's solves and its re-linearizations (statistics)
    void build(double fs) { src.rs = 0; src.inj = 0; src.out = 0; src.build(fs); cgs.prepare(J201::Cgs0, fs); cgd.prepare(J201::Cgd0, fs); }
    double vsFor(double I) const { return src.injV(0) + src.Zi * I; }
    void settle() {   // DC: capacitors open, no drain load current, the gate at 0 V (every gate here returns to ground through its network)
        double lo = 0, hi = Vdd / Rd;
        for (int it = 0; it < 70; ++it) { const double m = 0.5 * (lo + hi); src.initDC(0, m); const double sv = vsFor(m), d = Vdd - Rd * m;
            if (J201::id(-sv, d - sv) > m) lo = m; else hi = m; }
        id = idPrev = idPrev2 = 0.5 * (lo + hi); src.initDC(0, id); vs = vsFor(id); vd = vd0 = Vdd - Rd * id;
        cgs.rest(-vs); cgd.rest(-vd); igate = igj = 0;
    }
    // (round 7) the stage with its junction capacitances and its gate's network, delay-free: the gate's source is its network's Thevenin
    // (vth, rth); the source node is src (vs = s0 + z i, i the current into it: the channel's, the junction's and Cgs's); the drain is Rd
    // to Vdd loaded by i = G vd - J, and Cgd's current joins it. With each capacitance a conductance and a current this sample (JCap),
    // the gate, source and drain voltages are linear in the channel current I and the junction's current Ig, so the stage is one
    // equation in I while the gate does not conduct (vgs = a0 + aI I, vds = b0 + bI I: tickLin's Newton with these slopes), and, while
    // it does, the same equation with the junction's current solved for each trial I (the gate clamp against the Thevenin a0 + aI I,
    // -aG: Ig = (a0 + aI I - vgs) / -aG). Then the charges are re-linearized about the solution until it stays put (JCap::TOL_V).
    // Returns the drain voltage; igate is the current to inject back into the gate's network (process(.., -igate)).
    inline double tickCap(double vth, double rth, double G, double J, GateClamp& gc) {
        if (G != gLast) { gLast = G; igdC = 1 / (1 / Rd + G); }
        const double s0 = src.injV(0), z = src.Zi, igd = igdC, vdk = (Vdd / Rd + J) * igd;
        cgs.predict(); cgd.predict(); ++passes; JK_COUNT(0);
        double I = std::clamp(3 * (id - idPrev) + idPrev2, 0.0, IMAX), Ig = 0, vgN = 0, vsN = 0, vdN = 0;
        for (int pass = 0; pass < 8; ++pass) {
            // rows (vg, vs, vd): gate  vg + rth (iS + iD) = vth - rth Ig;  source  vs - z iS = s0 + z (I + Ig);  drain  vd - igd iD = vdk - igd I
            // M = [[a, b, c], [d, e, 0], [f, 0, g]]: its inverse is the adjugate over det, one reciprocal
            const double gS = cgs.g, hS = cgs.h, gD = cgd.g, hD = cgd.h;
            const double ma = 1 + rth * (gS + gD), mb = -rth * gS, mc = -rth * gD, md = -z * gS, me = 1 + z * gS, mf = -igd * gD, mg = 1 + igd * gD;
            const double idet = 1 / (ma * me * mg - mb * md * mg - mc * me * mf);
            // rows of the inverse for vg, vs, vd
            const double Gg = me * mg * idet, Gs = -mb * mg * idet, Gd = -mc * me * idet;
            const double Sg = -md * mg * idet, Ss = (ma * mg - mc * mf) * idet, Sd = mc * md * idet;
            const double Dg = -me * mf * idet, Ds = mb * mf * idet, Dd = (ma * me - mb * md) * idet;
            const double rg = vth - rth * (hS + hD), rs_ = s0 + z * hS, rd_ = vdk + igd * hD;
            const double g0 = Gg * rg + Gs * rs_ + Gd * rd_, sv0 = Sg * rg + Ss * rs_ + Sd * rd_, d0 = Dg * rg + Ds * rs_ + Dd * rd_;
            const double gI = Gs * z - Gd * igd, sI = Ss * z - Sd * igd, dI = Ds * z - Dd * igd;     // the RHS for I: (0, z, -igd)
            const double gG = -Gg * rth + Gs * z, sG = -Sg * rth + Ss * z, dG = -Dg * rth + Ds * z;  // for Ig: (-rth, z, 0)
            const double a0 = g0 - sv0, aI = gI - sI, aG = gG - sG, b0 = d0 - sv0, bI = dI - sI, bG = dG - sG, rG = -aG;
            bool on = gc.was;   // the gate conducted at the last sample: start with its path
            for (int path = 0; path < 2; ++path) {
                double lo = 0, hi = IMAX; Ig = 0;
                if (!on) {
                    const double zE = -aI, dE = -bI;   // tickLin's z and dvds: the source's and the drain's slopes against I
                    for (int it = 0; it < 40; ++it) {
                        JK_COUNT(1);
                        double gm, gds; const double vgs = a0 + aI * I, vds = b0 + bI * I, f = J201::idd(vgs, vds, gm, gds) - I;
                        if (f > 0) lo = I; else hi = I;
                        const double df = gm * aI + gds * bI - 1;
                        double n = I - f / df; if (!(n >= lo && n <= hi)) n = 0.5 * (lo + hi);
                        const double step = std::abs(n - I), vov = vgs - J201::Vto;
                        bool sat; double curv;   // tickLin's provably safe exit (see there), with these slopes
                        if constexpr (J201::SquareLaw) {
                            sat = vov > 2 * zE * step && vds - vov > 2 * dE * step;
                            curv = 2 * J201::Beta * (zE * zE * (1 + J201::Lambda * vds) + 2 * zE * vov * J201::Lambda * dE);
                        } else {
                            sat = J201::FastSat && vds - 2 * dE * step >= J201::kneeEnd() * (std::max(vov + 2 * zE * step, 0.0) + J201::VstLn2);
                            const double gmB = gm / (1 + J201::Lambda * vds) + 2 * J201::CurvSat * 2 * zE * step;
                            curv = J201::CurvSat * zE * zE * (1 + J201::Lambda * (vds + 2 * dE * step)) + 2 * zE * dE * J201::Lambda * gmB;
                        }
                        I = n;
                        if (step < TOL_I || hi - lo < TOL_I || (sat && curv * step * step < -2e-17 * df)) break;
                    }
                    // does the gate conduct at this solution? (the clamp's own test, on the open-circuit bias against -aG)
                    const double vb = a0 + aI * I;
                    if (vb < gc.vOff || J201::ig(vb) * rG < 1e-9) { gc.was = false; gc.dvs = 0; break; }
                    on = true; continue;
                }
                for (int it = 0; it < 60; ++it) {
                    JK_COUNT(1);
                    const double vb = a0 + aI * I, x = gc(vb, rG, 0), k = gc.dvs;
                    Ig = (vb - x) / rG;
                    double gm, gds; const double vds = b0 + bI * I + bG * Ig, f = J201::idd(x, vds, gm, gds) - I;
                    if (f > 0) lo = I; else hi = I;
                    const double df = gm * aI * (1 - k) + gds * (bI + bG * aI * k / rG) - 1;
                    double n = I - f / df; if (!(n >= lo && n <= hi)) n = 0.5 * (lo + hi);
                    const bool done = std::abs(n - I) < TOL_I || hi - lo < TOL_I; I = n;
                    if (done) { const double vb2 = a0 + aI * I, x2 = gc(vb2, rG, 0); Ig = (vb2 - x2) / rG; break; }
                }
                break;
            }
            vgN = g0 + gI * I + gG * Ig; vsN = sv0 + sI * I + sG * Ig; vdN = d0 + dI * I + dG * Ig;
            const double vgs = vgN - vsN, vgd = vgN - vdN;
            if (cgs.near(vgs) && cgd.near(vgd)) break;
            cgs.at(vgs); cgd.at(vgd); ++extra; JK_COUNT(2);
        }
        const double vgs = vgN - vsN, vgd = vgN - vdN, iS = cgs.i(vgs), iD = cgd.i(vgd);
        cgs.commit(vgs); cgd.commit(vgd);
        igj = Ig; igate = Ig + iS + iD;
        idPrev2 = idPrev; idPrev = id; id = I; vd = vdN; vs = vsN; src.process(0, I + Ig + iS);
        return vd;
    }
    // the drain load is linear (i = G vd - J), so the drain voltage follows from the current and the stage is one equation in the
    // current: Newton with the model's own slope, from last sample's current, inside a bracket (the residual falls as the current
    // rises). It stops after a step under 1e-14 A (quadratic convergence: the root is then exact to rounding); the general
    // solver below is the fallback.
    // (round 5) the same stage with its gate clamp solved in the same step: the gate's Thevenin source vth through rth, the gate
    // voltage the clamp's for this sample's source voltage (v0.3-v0.5 round 4 used the last sample's). Only called while the gate
    // conducts; Newton in the current with the clamp's slope (dvg/dvs = g' / (1/rth + g'), g' the junction's conductance), bracketed.
    inline double tickLinGate(double vth, double rth, double G, double J) {
        if (G != gLast) { gLast = G; igdC = 1 / (1 / Rd + G); }
        const double s0 = src.injV(0), z = src.Zi, igd = igdC, vdk = (Vdd / Rd + J) * igd, dvds = igd + z;
        double lo = 0, hi = IMAX, I = std::clamp(id, lo, hi);
        for (int it = 0; it < 60; ++it) {
            const double sv = s0 + z * I, vg = gateClamp(vth, rth, sv);
            double sl; J201::igd(vg - sv, sl); const double kg = sl / (1 / rth + sl);
            double gm, gds; const double vgs = vg - sv, vds = vdk - I * igd - sv, f = J201::idd(vgs, vds, gm, gds) - I;
            if (f > 0) lo = I; else hi = I;
            const double df = -gm * z * (1 - kg) - gds * dvds - 1;
            double n = I - f / df; if (!(n >= lo && n <= hi)) n = 0.5 * (lo + hi);
            if (std::abs(n - I) < TOL_I || hi - lo < TOL_I) { I = n; break; }
            I = n;
        }
        idPrev2 = idPrev; idPrev = id; id = I; vd = vdk - I * igd; vs = s0 + z * I; src.process(0, id); return vd;
    }
    inline double tickLin(double vg, double G, double J) {
        if (G != gLast) { gLast = G; igdC = 1 / (1 / Rd + G); }   // the load's conductance changes only when a knob moves
        const double s0 = src.injV(0), z = src.Zi, igd = igdC, vdk = (Vdd / Rd + J) * igd;
        // start: the current extrapolated (quadratic) from the last three samples, inside the bracket
        double lo = 0, hi = IMAX, I = std::clamp(3 * (id - idPrev) + idPrev2, lo, hi);
        const double dvds = igd + z;
        JK_COUNT(0);
        for (int it = 0; it < 40; ++it) {
            JK_COUNT(1);
            double gm, gds; const double sv = s0 + z * I, vgs = vg - sv, vds = vdk - I * igd - sv, f = J201::idd(vgs, vds, gm, gds) - I;
            if (f > 0) lo = I; else hi = I;
            const double df = -gm * z - gds * dvds - 1;
            double n = I - f / df;
            if (!(n >= lo && n <= hi)) n = 0.5 * (lo + hi);
            const double step = std::abs(n - I), vov = vgs - J201::Vto;
            // in saturation the residual's curvature is known: the error left after this step is about |f''| step^2 / (2 |f'|);
            // when that is under 1e-17 A the step is final (the bypassed stages are nearly linear in the current: one step). It
            // holds only if the step cannot leave saturation: the margins to cut-off and to triode must exceed twice the step's
            // effect on them.
            bool sat; double curv;
            if constexpr (J201::SquareLaw) {
                sat = vov > 2 * z * step && vds - vov > 2 * igd * step;
                curv = 2 * J201::Beta * (z * z * (1 + J201::Lambda * vds) + 2 * z * vov * J201::Lambda * dvds);
            } else {
                // (smooth J201, fast path) past the knee's end (Vds >= kneeEnd Vsat) the model is exactly S(Vgs)^2 (1 + Lambda Vds), whose
                // Vgs curvature is at most 2.09 Beta (1 + Lambda Vds) (saturationCurvatureBound): the same exit, held to the step staying
                // there (Vsat <= Vgt <= max(Vov, 0) + Vst ln 2, with the step's effect on Vgs and Vds taken twice)
                sat = J201::FastSat && vds - 2 * dvds * step >= J201::kneeEnd() * (std::max(vov + 2 * z * step, 0.0) + J201::VstLn2);
                const double gmB = gm / (1 + J201::Lambda * vds) + 2 * J201::CurvSat * 2 * z * step;
                curv = J201::CurvSat * z * z * (1 + J201::Lambda * (vds + 2 * dvds * step)) + 2 * z * dvds * J201::Lambda * gmB;
            }
            if (step < TOL_I || (sat && curv * step * step < -2e-17 * df)) { idPrev2 = idPrev; idPrev = id; id = n; vd = vdk - n * igd; vs = s0 + z * n; src.process(0, id); return vd; }
            I = n;
        }
        JK_COUNT(2); idPrev2 = idPrev; idPrev = id;
        return tick(vg, [&](double v) { return G * v - J; });
    }
    template <class L> inline double tick(double vg, L&& load) {
        {   // fast path: Newton on (I, vd) from last sample's solution
            double x[2] = {id, vd}; const double sc[2] = {1e-4, 1.0};
            auto F = [&](const double* y, double* r) { const double sv = vsFor(y[0]); r[0] = (J201::id(vg - sv, y[1] - sv) - y[0]) * 1e4; r[1] = ((Vdd - y[1]) / Rd - y[0] - load(y[1])) * 1e4; };
            if (newton<2>(F, x, sc, 12, 1e-11, false) < 1e-11 && x[0] >= 0) { id = x[0]; vd = x[1]; vs = vsFor(id); src.process(0, id); return vd; }
        }
        // robust path: drain node for a given current: (Vdd - vd)/Rd - I - load(vd) falls as vd rises
        double vdLast = vd;
        auto vdOf = [&](double I) {
            vdLast = solve1([&](double v) { return (Vdd - v) / Rd - I - load(v); }, -60.0, Vdd + 60, vdLast, 1e-10, 1e-6);
            return vdLast;
        };
        // stage law: id(vg - vs(I), vd(I) - vs(I)) - I falls as I rises
        const double imax = std::max(4 * J201::Beta * J201::Vto * J201::Vto, Vdd / Rd) * 4 + 1e-3;
        const double I = solve1([&](double i) { const double sv = vsFor(i), d = vdOf(i); return J201::id(vg - sv, d - sv) - i; }, 0.0, imax, id, 1e-14, 1e-11);
        id = std::max(I, 0.0); vd = vdOf(id); vs = vsFor(id); src.process(0, id);
        return vd;
    }
};

// J201 long-tailed pair: both sources on a tail resistor to Vn, drains on Rd from Vp; drain 2 carries a load (port G, J).
// Unknowns: tail voltage, the two drain currents. Output: drain 2 (non-inverting from gate 1, inverting from gate 2).
struct LongTailPair {
    double Vp = 15, Vn = -15, Rd = 22e3, Rt = 30e3, vt = 0, i1 = 0, i2 = 0, d2 = 0, d20 = 0, vtPrev = 0, vtPrev2 = 0;
    static constexpr double TOL_T = 1e-7;   // tickFast's last step (V): quadratic convergence leaves the tail voltage within ~1e-13 V
    long zN = 0, zIt = 0, zFail = 0;   // tickZdf's statistics (calls, iterations, unconverged)
    double iinj = 0;   // current injected into the tail node from outside (the UH-20's Sag transconductor): the pair carries less
    void settle() {
        double x[3] = {-0.2, 2.5e-4, 2.5e-4}; const double sc[3] = {1.0, 1e-4, 1e-4};
        auto F = [&](const double* y, double* r) { const double d1 = Vp - Rd * y[1], dd = Vp - Rd * y[2];
            r[0] = (J201::id(-y[0], d1 - y[0]) - y[1]) * 1e4; r[1] = (J201::id(-y[0], dd - y[0]) - y[2]) * 1e4; r[2] = (y[1] + y[2] - (y[0] - Vn) / Rt) * 1e4; };
        newton<3>(F, x, sc, 200); vt = vtPrev = vtPrev2 = x[0]; i1 = x[1]; i2 = x[2]; d2 = d20 = Vp - Rd * i2; d1 = Vp - Rd * i1;
        // (round 7) the junction capacitances at rest (both gates at 0 V: gate 1 returns through 100k, gate 2 through the feedback's 4.7k)
        c1s.rest(-vt); c1d.rest(-d1); c2s.rest(-vt); c2d.rest(-d2); igate1 = igate2 = igj1 = 0; lm.xa = lm.xb = lm.xc = 0;
    }
    // (round 7) the junction capacitances: side 1's gate to the tail and to its drain, side 2's the same
    JCap c1s, c1d, c2s, c2d;
    double d1 = 0, igate1 = 0, igate2 = 0, igj1 = 0;   // drain 1; the currents from gate 1's and gate 2's networks into the gates; gate 1's junction's part
    long cExtra = 0;
    void prepareCaps(double fs) { c1s.prepare(J201::Cgs0, fs); c1d.prepare(J201::Cgd0, fs); c2s.prepare(J201::Cgs0, fs); c2d.prepare(J201::Cgd0, fs); }
    // (round 7) tickZdf with the four junction capacitances, delay-free. Gate 1 is fed by its network's Thevenin (vth1, r1) and clamped
    // by its junction (gc1); gate 2 by the feedback network (its output fbD vo + fbS for this sample's speaker voltage vo, plus Zf times
    // the current injected there); drain 1 is Rd to Vp, drain 2 Rd to Vp loaded by the coupling network (i = G d2 - J). Each capacitance
    // is a conductance and a current this sample (JCap). Unknowns: the tail voltage t, the two channel currents and drain 2's voltage y.
    // Given (t, i1), gate 1 and drain 1 follow from their linear equations and the clamp (an equivalent Thevenin, veq / req); given
    // (t, y), gate 2 follows from the loop (the LM3886's smooth rail) and its linear equation. Residuals: the two channels, the tail's KCL
    // (both channels, gate 1's junction, both Cgs), and drain 2's KCL (with Cgd2); the Jacobian's sparsity gives the step in closed
    // form. Then the charges are re-linearized about the solution until it stays put. Returns d2; vo is the speaker voltage.
    // LM: the power amp after the pair, the LM3886 as the netlist's op-amp macro (rhythm.py opamp()): an integrator
    // x' = SR tanh(2 pi GBW e / SR) - W (x - rail(x)), vo = rail(x), its gain-bandwidth and slew rate, the output stage saturating
    // smoothly at the rails (softRail, knee kr) with the integrator held there (W = 1/ns: no wind-up); backward Euler in the pair's
    // Newton (the closed loop's pole is stiff at the sample rate: Euler's L-stability, and its in-band error is under 0.01 dB).
    // Its differential input e = kY d2 + kD1 d1 + c0 - kO vo (round 7b: a difference amplifier between drain 2 and a reference that
    // follows drain 1 below a fraction of a hertz, so the coupling is DC; see the engine); drain 1 carries a linear load i = G1 d1 - J1.
    // lm.macro false: the ideal stage, vo = rail((kY d2 + c0) / kO) (only where kD1 = 0).
    struct LmMacro { bool macro = false; double T = 0, SR = 19e6, GBW = 8e6, W = 1e9, xa = 0, xb = 0, xc = 0; };
    LmMacro lm;
    // tanh, by its Taylor series (to u^15) where |u| < 1/8 (the remainder is under 1e-18 there: exact to rounding), else std::tanh
    static inline double tanhExact(double u) {
        if (std::abs(u) >= 0.125) return std::tanh(u);
        const double w = u * u;
        return u * (1 + w * (-1.0 / 3 + w * (2.0 / 15 + w * (-17.0 / 315 + w * (62.0 / 2835 + w * (-1382.0 / 155925 + w * (21844.0 / 6081075 + w * (-929569.0 / 638512875))))))));
    }
    // (round 7) the pair with its four junction capacitances and the power amp, delay-free. Gate 1 is fed by its network's Thevenin
    // (vth1, r1) and clamped by its junction (gc1); gate 2 by the feedback network (fbD vo + fbS, plus Zf times the current injected
    // there); drain 1 is Rd to Vp (and gL1 to vo), drain 2 Rd to Vp loaded by i = G d2 - J. Each capacitance is a conductance and a
    // current this sample (JCap). Unknowns: the tail voltage t, the two channel currents, drain 2's voltage y and the power amp's
    // integrator x. Given (t, i1, x), gate 1 and drain 1 follow from their linear equations and the clamp (an equivalent Thevenin,
    // veq / req); given (t, y, x), gate 2 from its own. Residuals: the two channels (R1, R2), the tail's KCL (R3: both channels, gate
    // 1's junction, both Cgs), drain 2's KCL (R4, with Cgd2) and the integrator (R5). R1 and R2 give di1 and di2 in closed form, the
    // rest is 3x3 (Cramer). Then the charges are re-linearized about the solution until it stays put. Returns d2; vo is the output.
    template <class GC>
    inline double tickZdfCap(double vth1, double r1, GC& gc1, double G, double J, double fbD, double fbS, double Zf,
                             double G1, double J1, double kY, double kD1, double c0, double kO, double lo, double hi, double kr, double& vo) {
        const double gd = 1 / Rd + G, A2 = (Vp / Rd + J) / gd, B2 = 1 / gd, irt = 1 / Rt;
        auto rail = [&](double v, double& d) {   // softRail and its slope
            if (v > hi - kr) { const double e = std::exp(-(v - (hi - kr)) / kr); d = e; return hi - kr * e; }
            if (v < lo + kr) { const double e = std::exp((v - (lo + kr)) / kr); d = e; return lo + kr * e; }
            d = 1; return v;
        };
        const bool mac = lm.macro; const double ta = 2 * 3.14159265358979323846 * lm.GBW / lm.SR, tS = lm.T * lm.SR, tW = lm.T * lm.W;
        c1s.predict(); c1d.predict(); c2s.predict(); c2d.predict();
        double t = std::clamp(3 * (vt - vtPrev) + vtPrev2, Vn, Vp), x1 = std::clamp(i1, 0.0, 4e-3), x2 = std::clamp(i2, 0.0, 4e-3), y = A2 - B2 * x2;
        double xo = 3 * (lm.xa - lm.xb) + lm.xc;   // the integrator, extrapolated (quadratic)
        double g1 = 0, dd1 = 0, g2 = 0, ig1 = 0;
        bool conv = false;
        JK_COUNT(3);
        for (int pass = 0; pass < 8; ++pass) {
            const double gS1 = c1s.g, hS1 = c1s.h, gD1 = c1d.g, hD1 = c1d.h, gS2 = c2s.g, hS2 = c2s.h, gD2 = c2d.g, hD2 = c2d.h;
            // drain 1 = al + be g1, al = (Vp / Rd + J1 + hD1 - i1) / Y1; gate 1's equivalent Thevenin veq / req
            const double iY1 = 1 / (1 / Rd + G1 + gD1), be = gD1 * iY1, geq = 1 / r1 + gS1 + gD1 * (1 - be), req = 1 / geq, E2 = 1 / (1 + Zf * (gS2 + gD2));
            const double dalI = -iY1, dveqI = gD1 * dalI * req, dveqT = gS1 * req, dg2T = Zf * gS2 * E2;
            // the nodes for (t, x1, y, xo); k = the clamp's slope against t at its equivalent Thevenin; sl = the output stage's slope
            auto nodes = [&](double tt, double xx1, double yy, double xx, double& k, double& sl) {
                vo = mac ? rail(xx, sl) : rail((kY * yy + c0) / kO, sl);
                const double al = (Vp / Rd + J1 + hD1 - xx1) * iY1, veq = (vth1 / r1 + gS1 * tt - hS1 + gD1 * al - hD1) * req;
                g1 = gc1(veq, req, tt); k = gc1.dvs; ig1 = (veq - g1) * geq; dd1 = al + be * g1;
                g2 = (fbD * vo + fbS + Zf * (gS2 * tt + gD2 * yy - hS2 - hD2)) * E2;
            };
            conv = false;
            for (int it = 0; it < 24; ++it) {
                JK_COUNT(4);
                double k, sl; nodes(t, x1, y, xo, k, sl);
                // vo's slopes: against x (macro) or y (ideal)
                const double voX = mac ? sl : 0, voY = mac ? 0 : sl * kY / kO;
                const double dalX = 0, dalY = 0;   // drain 1 does not see vo
                const double dg1T = (1 - k) * dveqT + k, dg1I = (1 - k) * dveqI, dg1X = (1 - k) * gD1 * dalX * req, dg1Y = (1 - k) * gD1 * dalY * req;
                const double dig1T = geq * (dveqT - dg1T), dig1I = geq * (dveqI - dg1I), dig1X = geq * (gD1 * dalX * req - dg1X), dig1Y = geq * (gD1 * dalY * req - dg1Y);
                const double dd1T = be * dg1T, dd1I = dalI + be * dg1I, dd1X = dalX + be * dg1X, dd1Y = dalY + be * dg1Y;
                const double dg2Y = (fbD * voY + Zf * gD2) * E2, dg2X = fbD * voX * E2;
                double gm1, gds1, gm2, gds2;
                const double R1 = J201::idd(g1 - t, dd1 - t, gm1, gds1) - x1, R2 = J201::idd(g2 - t, y - t, gm2, gds2) - x2;
                const double i1s = gS1 * (g1 - t) + hS1, i2s = gS2 * (g2 - t) + hS2, i2d = gD2 * (g2 - y) + hD2;
                const double R3 = x1 + x2 + ig1 + i1s + i2s - (t - Vn) * irt + iinj, R4 = y - A2 + B2 * x2 - B2 * i2d;
                const double R1t = gm1 * (dg1T - 1) + gds1 * (dd1T - 1), R1i = gm1 * dg1I + gds1 * dd1I - 1, R1x = gm1 * dg1X + gds1 * dd1X, R1y = gm1 * dg1Y + gds1 * dd1Y;
                const double R2t = gm2 * (dg2T - 1) - gds2, R2y = gm2 * dg2Y + gds2, R2x = gm2 * dg2X;
                const double R3t = dig1T + gS1 * (dg1T - 1) + gS2 * (dg2T - 1) - irt, R3i = 1 + dig1I + gS1 * dg1I;
                const double R3y = dig1Y + gS1 * dg1Y + gS2 * dg2Y, R3x = dig1X + gS1 * dg1X + gS2 * dg2X;
                const double R4t = -B2 * gD2 * dg2T, R4y = 1 - B2 * gD2 * (dg2Y - 1), R4x = -B2 * gD2 * dg2X;
                // R5 = x - xa - T SR tanh(a e) + T W (x - vo), e = kY y + kD1 d1 + c0 - kO vo
                double R5 = 0, R5t = 0, R5i = 0, R5y = 0, R5x = 1;
                if (mac) {
                    const double th = tanhExact(ta * (kY * y + kD1 * dd1 + c0 - kO * vo)), q = tS * ta * (1 - th * th);
                    R5 = xo - lm.xa - tS * th + tW * (xo - vo);
                    R5t = -q * kD1 * dd1T; R5i = -q * kD1 * dd1I; R5y = -q * (kY + kD1 * dd1Y); R5x = 1 - q * (kD1 * dd1X - kO * voX) + tW * (1 - voX);
                }
                // di1 = u0 + ut dt + uy dy + ux dx (R1); di2 = R2 + R2t dt + R2y dy + R2x dx (R2); then R3, R4, R5 in (dt, dy, dx)
                const double iR1 = -1 / R1i, u0 = R1 * iR1, ut = R1t * iR1, uy = R1y * iR1, ux = R1x * iR1;
                const double a11 = R3t + R3i * ut + R2t, a12 = R3y + R3i * uy + R2y, a13 = R3x + R3i * ux + R2x, b1 = -(R3 + R3i * u0 + R2);
                const double a21 = R4t + B2 * R2t, a22 = R4y + B2 * R2y, a23 = R4x + B2 * R2x, b2 = -(R4 + B2 * R2);
                const double a31 = R5t + R5i * ut, a32 = R5y + R5i * uy, a33 = R5x + R5i * ux, b3 = -(R5 + R5i * u0);
                const double c11 = a22 * a33 - a23 * a32, c12 = a23 * a31 - a21 * a33, c13 = a21 * a32 - a22 * a31, idt = 1 / (a11 * c11 + a12 * c12 + a13 * c13);
                double dt = (b1 * c11 + a12 * (a23 * b3 - b2 * a33) + a13 * (b2 * a32 - a22 * b3)) * idt;
                double dy = (a11 * (b2 * a33 - a23 * b3) + b1 * c12 + a13 * (a21 * b3 - b2 * a31)) * idt;
                double dx = (a11 * (a22 * b3 - b2 * a32) + a12 * (b2 * a31 - a21 * b3) + b1 * c13) * idt;
                if (!mac) dx = 0;
                double d1 = u0 + ut * dt + uy * dy + ux * dx, d2_ = R2 + R2t * dt + R2y * dy + R2x * dx;
                if (!std::isfinite(dt) || !std::isfinite(d1) || !std::isfinite(d2_) || !std::isfinite(dy) || !std::isfinite(dx)) { dt = d1 = d2_ = dy = dx = 0; }
                { const double lim = std::max(std::max(std::abs(dt) / 0.5, std::max(std::abs(dy), std::abs(dx)) / 2.0), std::max(std::abs(d1), std::abs(d2_)) / 5e-4); if (lim > 1) { dt /= lim; d1 /= lim; d2_ /= lim; dy /= lim; dx /= lim; } }   // a trust region
                const double tn = std::clamp(t + dt, Vn, Vp), x1n = std::clamp(x1 + d1, 0.0, 4e-3), x2n = std::clamp(x2 + d2_, 0.0, 4e-3), yn = y + dy, xn = xo + dx;
                const bool done = std::abs(tn - t) < 1e-7 && std::abs(x1n - x1) < 1e-10 && std::abs(x2n - x2) < 1e-10 && std::abs(yn - y) < 1e-7 && std::abs(xn - xo) < 1e-7;
                t = tn; x1 = x1n; x2 = x2n; y = yn; xo = xn;
                if (done) { zIt += it + 1; conv = true; break; }
            }
            if (!conv) { double k, sl; nodes(t, x1, y, xo, k, sl); }   // converged: the last iteration's nodes, within its last step (1e-7 V)
            if (c1s.near(g1 - t) && c1d.near(g1 - dd1) && c2s.near(g2 - t) && c2d.near(g2 - y)) break;
            c1s.at(g1 - t); c1d.at(g1 - dd1); c2s.at(g2 - t); c2d.at(g2 - y); ++cExtra; JK_COUNT(6);
        }
        ++zN; if (!conv) { ++zFail; JK_COUNT(5); }
        const double i1s = c1s.i(g1 - t), i1d = c1d.i(g1 - dd1), i2s = c2s.i(g2 - t), i2d = c2d.i(g2 - y);
        c1s.commit(g1 - t); c1d.commit(g1 - dd1); c2s.commit(g2 - t); c2d.commit(g2 - y);
        igj1 = ig1; igate1 = ig1 + i1s + i1d; igate2 = i2s + i2d;
        vtPrev2 = vtPrev; vtPrev = vt; vt = t; i1 = x1; i2 = x2; d2 = y; d1 = dd1; lm.xc = lm.xb; lm.xb = lm.xa; lm.xa = xo;
        return d2;
    }
    // one side's current for a tail voltage t, its drain at A - B i: closed form in saturation (the current is then linear in
    // the drain voltage), otherwise Newton with the model's slope; didt: its slope against the tail voltage (implicit function)
    // curv: an upper bound on |d2i/dt2| in saturation (2 Beta (1 + lambda (A - t)) / (1 + q lambda B), doubled for the terms
    // left out), or -1 when the side is in triode
    // marg: how far t may move before the side leaves saturation (to cut-off or to triode), to first order
    static inline double side(double g, double t, double A, double B, double i0, double& didt, double& curv, double& marg) { double dg; return side(g, t, A, B, i0, didt, curv, marg, dg); }
    // the same with didg, its slope against the gate voltage
    static inline double side(double g, double t, double A, double B, double i0, double& didt, double& curv, double& marg, double& didg) {
        double gm, gds;
        if constexpr (J201::SquareLaw) {
            const double vov = g - t - J201::Vto;
            if (vov <= 0) { didt = 0; curv = -1; marg = 0; didg = 0; return 0; }
            const double q = J201::Beta * vov * vov, c = 1 + J201::Lambda * (A - t), r = 1 / (1 + q * J201::Lambda * B), i = q * c * r, vds = A - B * i - t;
            if (vds >= vov) {
                gm = 2 * J201::Beta * vov * (1 + J201::Lambda * vds); didt = -(gm + q * J201::Lambda) * r;
                curv = 4 * J201::Beta * c * r; marg = std::min(vov, (vds - vov) / std::max(-B * didt, 1e-30)); didg = 2 * J201::Beta * vov * c * r * r; return i;
            }
        }
        curv = -1; marg = 0;
        double lo = 0, hi = std::max((A - t) / B, 0.0), x = std::clamp(i0, lo, hi);
        JK_COUNT(6);
        for (int it = 0; it < 60; ++it) {
            JK_COUNT(7);
            const double f = J201::idd(g - t, A - B * x - t, gm, gds) - x;
            if (f > 0) lo = x; else hi = x;
            double n = x - f / (-gds * B - 1); if (!(n >= lo && n <= hi)) n = 0.5 * (lo + hi);
            const bool done = std::abs(n - x) < 1e-15; x = n; if (done || hi - lo < 1e-16) break;
        }
        J201::idd(g - t, A - B * x - t, gm, gds); didt = -(gm + gds) / (gds * B + 1); didg = gm / (gds * B + 1);
        return x;
    }
    // the pair as one equation in the tail voltage (each side solved for it): Newton with the analytic slope from last sample's
    // tail voltage, bracketed; stops after a step under 1e-11 V (quadratic: exact to rounding); the general solver is the fallback
    inline double tickFast(double g1, double g2, double G, double J) {
        const double gd = 1 / Rd + G, A2 = (Vp / Rd + J) / gd, B2 = 1 / gd, irt = 1 / Rt;
        double lo = Vn, hi = Vp, t = std::clamp(3 * (vt - vtPrev) + vtPrev2, Vn, Vp);   // quadratic extrapolation
        JK_COUNT(3);
        for (int it = 0; it < 60; ++it) {
            JK_COUNT(4);
            double d1, d2s, c1, c2, m1, m2; const double a = side(g1, t, Vp, Rd, i1, d1, c1, m1), b = side(g2, t, A2, B2, i2, d2s, c2, m2);
            i1 = a; i2 = b;
            const double F = a + b - (t - Vn) * irt + iinj, dF = d1 + d2s - irt;
            if (F > 0) lo = t; else hi = t;
            double n = t - F / dF; if (!(n >= lo && n <= hi)) n = 0.5 * (lo + hi);
            const double step = std::abs(n - t);
            // final when the step is tiny, or (both sides in saturation, and the step too small to take either out of it, with a
            // factor 2 to spare) when the error it leaves, about |F''| step^2 / (2 |F'|), is under 1e-13 V; the currents then follow
            // the last step to first order (the error is second order)
            if (step < TOL_T || (c1 >= 0 && c2 >= 0 && 2 * step < std::min(m1, m2) && (c1 + c2) * step * step < -2e-13 * dF)) {
                vtPrev2 = vtPrev; vtPrev = vt; vt = n; i1 += d1 * (n - t); i2 += d2s * (n - t); d2 = (Vp / Rd + J - i2) / gd; return d2;
            }
            t = n;
        }
        JK_COUNT(5); vtPrev2 = vtPrev; vtPrev = vt;
        return tick(g1, g2, G, J);
    }
    // (round 5) the pair with its global feedback solved in the same step, delay-free: gate 2 is the feedback network's output for the
    // speaker voltage this very sample produces, g2 = fbD softRail(K (cD d2 + cS)) + fbS (the coupling network and the feedback network
    // are linear: their outputs for this sample's input are D x + their states' part), so the tail voltage t and side 2's current i2 are
    // solved together by a two-dimensional Newton; gate 1 is the gate clamp's for this t (g1of). Returns d2 and leaves the speaker voltage
    // in vo. (v0.3-v0.5 round 4 took gate 2 from the last sample's speaker voltage: a one-sample loop delay, +0.26 dB at 18 kHz.)
    template <class G1>
    inline double tickZdf(G1&& g1of, double G, double J, double fbD, double fbS, double cD, double cS, double K, double lo, double hi, double kr, double& vo,
                          double g1raw1 = 0, double rth1 = 0) {   // rth1 > 0: gate 1's Thevenin (g1raw1, rth1); its clamp's current (g1raw1 - g1)/rth1 flows into the tail
        const double gd = 1 / Rd + G, A2 = (Vp / Rd + J) / gd, B2 = 1 / gd, irt = 1 / Rt;
        double t = std::clamp(3 * (vt - vtPrev) + vtPrev2, Vn, Vp), x2 = i2;
        auto rail = [&](double v, double& d) {   // softRail and its slope
            if (v > hi - kr) { const double e = std::exp(-(v - (hi - kr)) / kr); d = e; return hi - kr * e; }
            if (v < lo + kr) { const double e = std::exp((v - (lo + kr)) / kr); d = e; return lo + kr * e; }
            d = 1; return v;
        };
        double a = i1, b = i2, g2 = 0, sv = 0; bool conv = false;
        JK_COUNT(3);
        if constexpr (!J201::SquareLaw) {
            // (smooth J201) one Newton in (t, i1, i2) together: each iteration evaluates each device once (the nested form below
            // re-solved each side's current to 1e-15 A for every trial t, three or four evaluations a side, which the square law's
            // closed form made free). Residuals: R1 = id1 - i1, R2 = id2 - i2 (gate 2 through the loop), R3 = the tail's KCL; the
            // Jacobian is block-sparse, so the step is eliminated in closed form.
            double x1 = std::clamp(i1, 0.0, 4e-3);
            for (int it = 0; it < 16; ++it) {
                JK_COUNT(4);
                const double d2v = A2 - B2 * x2, u = K * (cD * d2v + cS); double sl; sv = rail(u, sl);
                g2 = fbD * sv + fbS; const double dg2di = fbD * sl * K * cD * (-B2);
                double g1d; const double g1 = g1of(t, g1d);
                double gm1, gds1, gm2, gds2;
                const double R1 = J201::idd(g1 - t, Vp - Rd * x1 - t, gm1, gds1) - x1, R2 = J201::idd(g2 - t, d2v - t, gm2, gds2) - x2;
                // gate 1's conduction current (zero while its clamp is off: g1 is then the Thevenin voltage itself) joins the tail
                const double ig1 = rth1 > 0 ? (g1raw1 - g1) / rth1 : 0, dig1 = rth1 > 0 ? -g1d / rth1 : 0;
                const double R3 = x1 + x2 + ig1 - (t - Vn) * irt + iinj;
                const double a1 = gm1 * (g1d - 1) - gds1, b1 = -gds1 * Rd - 1, a2 = -gm2 - gds2, b2 = gm2 * dg2di - gds2 * B2 - 1;
                double dt = (R1 / b1 + R2 / b2 - R3) / (-irt + dig1 - a1 / b1 - a2 / b2);
                double d1 = -(R1 + a1 * dt) / b1, d2 = -(R2 + a2 * dt) / b2;
                if (!std::isfinite(dt) || !std::isfinite(d1) || !std::isfinite(d2)) { dt = d1 = d2 = 0; }
                { const double lim = std::max(std::abs(dt) / 0.5, std::max(std::abs(d1), std::abs(d2)) / 5e-4); if (lim > 1) { dt /= lim; d1 /= lim; d2 /= lim; } }   // a trust region
                const double tn = std::clamp(t + dt, Vn, Vp), x1n = std::clamp(x1 + d1, 0.0, 4e-3), x2n = std::clamp(x2 + d2, 0.0, 4e-3);
                // quadratic convergence: after steps under 1e-7 V and 1e-10 A the error left is of the order of their squares
                const bool done = std::abs(tn - t) < 1e-7 && std::abs(x1n - x1) < 1e-10 && std::abs(x2n - x2) < 1e-10;
                t = tn; x1 = x1n; x2 = x2n;
                if (done) { zIt += it + 1; conv = true; break; }
            }
            i1 = x1; (void)a; (void)b;
        } else
        for (int it = 0; it < 16; ++it) {
            JK_COUNT(4);
            const double d2v = A2 - B2 * x2, u = K * (cD * d2v + cS); double sl; sv = rail(u, sl);
            g2 = fbD * sv + fbS; const double dg2di = fbD * sl * K * cD * (-B2);
            double d1, dt2, c1, c2, m1, m2, dg1, dg2;
            double g1d; const double g1 = g1of(t, g1d);   // gate 1 follows t while its gate conducts (g1d: its slope)
            a = side(g1, t, Vp, Rd, i1, d1, c1, m1, dg1); b = side(g2, t, A2, B2, x2, dt2, c2, m2, dg2);
            const double F1 = a + x2 - (t - Vn) * irt + iinj, F2 = b - x2;
            const double J11 = d1 + dg1 * g1d - irt, J12 = 1, J21 = dt2, J22 = dg2 * dg2di - 1, det = J11 * J22 - J12 * J21;
            double dt = (-F1 * J22 + J12 * F2) / det, di = (-J11 * F2 + J21 * F1) / det;
            if (!std::isfinite(dt) || !std::isfinite(di)) { dt = 0; di = 0; }
            { const double lim = std::max(std::abs(dt) / 0.5, std::abs(di) / 5e-4); if (lim > 1) { dt /= lim; di /= lim; } }   // a trust region
            const double tn = std::clamp(t + dt, Vn, Vp), xn = std::clamp(x2 + di, 0.0, 4e-3);
            // Newton converges quadratically here: after a step under 1e-7 V and 1e-10 A the error left is of the order of the step
            // squared (under 1e-13 V); the first side's current follows the step to first order
            const bool done = std::abs(tn - t) < 1e-7 && std::abs(xn - x2) < 1e-10;
            i1 = a + (d1 + dg1 * g1d) * (tn - t); t = tn; x2 = xn;
            if (done) { zIt += it + 1; conv = true; break; }
        }
        ++zN;
        if (!conv) {   // the safeguarded fallback: side 2's current falls monotonically with i2 through the feedback, and the tail
                       // equation with t, so a bracketed Newton in i2 inside a bracketed Newton in t always converges
            ++zFail; JK_COUNT(5);
            auto solveI2 = [&](double tt, double& didt2) {
                double lo_ = 0, hi_ = 4e-3, x = std::clamp(x2, lo_, hi_);
                for (int k = 0; k < 80; ++k) {
                    const double d2v = A2 - B2 * x, u = K * (cD * d2v + cS); double sl; const double sv_ = rail(u, sl);
                    const double gg = fbD * sv_ + fbS, dgdi = fbD * sl * K * cD * (-B2);
                    double dt_, c_, m_, dg_; const double bb = side(gg, tt, A2, B2, x, dt_, c_, m_, dg_), h = bb - x, dh = dg_ * dgdi - 1;
                    if (h > 0) lo_ = x; else hi_ = x;
                    double xn = x - h / dh; if (!(xn >= lo_ && xn <= hi_)) xn = 0.5 * (lo_ + hi_);
                    const bool fin = std::abs(xn - x) < 1e-15 || hi_ - lo_ < 1e-15; x = xn; didt2 = dt_ / (1 - dg_ * dgdi);
                    if (fin) break;
                }
                return x;
            };
            double tlo = Vn, thi = Vp;
            for (int k = 0; k < 80; ++k) {
                double d1, c1, m1, dg1, dti, g1d; const double gg1 = g1of(t, g1d), xi = solveI2(t, dti), aa = side(gg1, t, Vp, Rd, i1, d1, c1, m1, dg1);
                const double F = aa + xi - (t - Vn) * irt + iinj, dF = d1 + dg1 * g1d + dti - irt;
                if (F > 0) tlo = t; else thi = t;
                double tn = t - F / dF; if (!(tn >= tlo && tn <= thi)) tn = 0.5 * (tlo + thi);
                const bool fin = std::abs(tn - t) < 1e-11 || thi - tlo < 1e-11; t = tn; x2 = xi; i1 = aa;
                if (fin) { double dti2; x2 = solveI2(t, dti2); double g1d2; i1 = side(g1of(t, g1d2), t, Vp, Rd, i1, d1, c1, m1, dg1); break; }
            }
        }
        vtPrev2 = vtPrev; vtPrev = vt; vt = t; i2 = x2; d2 = A2 - B2 * x2;
        { double sl; vo = rail(K * (cD * d2 + cS), sl); }
        return d2;
    }
    inline double tick(double g1, double g2, double G, double J) {
        const double gd = 1 / Rd + G, imax = 4e-3;
        {   // fast path
            double x[3] = {vt, i1, i2}; const double sc[3] = {1.0, 1e-4, 1e-4};
            auto F = [&](const double* y, double* r) { const double d1 = Vp - Rd * y[1], dd = (Vp / Rd + J - y[2]) / gd;
                r[0] = (J201::id(g1 - y[0], d1 - y[0]) - y[1]) * 1e4; r[1] = (J201::id(g2 - y[0], dd - y[0]) - y[2]) * 1e4; r[2] = (y[1] + y[2] - (y[0] - Vn) / Rt + iinj) * 1e4; };
            if (newton<3>(F, x, sc, 12, 1e-11, false) < 1e-11 && x[1] >= 0 && x[2] >= 0) { vt = x[0]; i1 = x[1]; i2 = x[2]; d2 = (Vp / Rd + J - i2) / gd; return d2; }
        }
        // each side's current for a given tail voltage (monotone in the current), then the tail (monotone in vt)
        auto I1 = [&](double t) { i1 = solve1([&](double i) { return J201::id(g1 - t, Vp - Rd * i - t) - i; }, 0.0, imax, i1, 1e-14, 1e-11); return i1; };
        auto I2 = [&](double t) { i2 = solve1([&](double i) { const double dd = (Vp / Rd + J - i) / gd; return J201::id(g2 - t, dd - t) - i; }, 0.0, imax, i2, 1e-14, 1e-11); return i2; };
        vt = solve1([&](double t) { return I1(t) + I2(t) - (t - Vn) / Rt + iinj; }, Vn, Vp, vt, 1e-10, 1e-6);
        I1(vt); I2(vt); d2 = (Vp / Rd + J - i2) / gd;
        return d2;
    }
};

} // namespace jk
