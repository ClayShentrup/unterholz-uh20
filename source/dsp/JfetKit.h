// JfetKit: the J201 (v0.5: Rootstock's smooth-cutoff Parker-Skellern J201, the same channel ngspice runs from
// hardware/spice/j201_ps.lib, with the vendor card's gate junction) and the circuit blocks the UH-20 is built from, each solved
// from that model. Signals are in volts. SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <cmath>
#include <vector>
#include <cstdint>
#include <complex>
#include <initializer_list>
#include <algorithm>
#include <limits>
#include <rootstock/dsp/jfet.h>
#include <rootstock/dsp/junction.h>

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
    static constexpr int KMAX = 7;
    std::vector<El> el, old;
    double rs = 1;
    int out = N - 1, K = 0, ri[KMAX] = {};
    double A[KMAX * KMAX] = {} /* by columns */, Bv[KMAX] = {}, Cv[KMAX] = {}, D = 0, st[KMAX] = {};
    double P0[KMAX] = {}, PD = 0, rOut = 0;   // node-0 voltage = PD vs + P0.st (for the current drawn); Thevenin resistance at out
    // current injection at node 'inj' (into the node): its effect on the state, the output, node 0 and the node itself
    int inj = -1; double Ei[KMAX] = {}, Yi = 0, Pi = 0, Zi = 0, Vi_vs = 0, Qi[KMAX] = {};
    void clear() { for (int k = 0; k < K; ++k) el[(size_t)ri[k]].s = st[k]; old = el; el.clear(); }
    // (2026-12-24, speed) resistors that move while everything else stays: every coefficient below is a bilinear form of the nodal
    // impedance matrix at a few ports (node 0, inj, out, each reactive part, each moving resistor), and a resistor's change is a rank-1
    // step of that matrix. Sb holds the ports' matrix with each moving resistor at GB; every rebuild starts from Sb, so no error builds up
    static constexpr int VMAX = 6, PMAX = KMAX + 3 + VMAX; static constexpr double GB = 1e-5;
    double Sb[PMAX * PMAX] = {}, fsB = 0; int var[VMAX] = {}, nv = 0, idle = 0;
    // the netlist written again with new values (the builders write into it as into the network): which resistors changed; ok: nothing else did
    struct Retune {
        Network& n; int i = 0, m = 0, ch[VMAX] = {}; double nw[VMAX] = {}; bool ok; double rs; int inj, out;
        explicit Retune(Network& q) : n(q), ok(!q.el.empty() && q.rs > 0 && q.fsB > 0), rs(q.rs), inj(q.inj), out(q.out) {}
        void clear() {}
        void put(int a, int b, int type, double v) {
            if (!ok || i >= (int)n.el.size()) { ok = false; return; }
            const El& e = n.el[(size_t)i]; if (e.a != a || e.b != b || e.type != type) { ok = false; return; }
            if (e.val != v) { if (type != 0 || m == VMAX) { ok = false; return; } ch[m] = i; nw[m++] = v; }
            ++i;
        }
        void R(int a, int b, double r) { put(a, b, 0, r); }
        void C(int a, int b, double c) { put(a, b, 1, c); }
        void L(int a, int b, double l) { put(a, b, 2, l); }
    };
    // false: not a change of a few resistors (the caller builds the network whole)
    bool retune(const Retune& t) {
        if (!t.ok || t.i != (int)el.size() || t.rs != rs || t.inj != inj || t.out != out) return false;
        if (t.m == 0) return true;
        int add[VMAX], na = 0;
        for (int c = 0; c < t.m; ++c) { bool in = false; for (int v = 0; v < nv; ++v) in = in || var[v] == t.ch[c]; if (!in) add[na++] = t.ch[c]; }
        idle = t.m < nv ? idle + 1 : 0;
        if (nv + na > VMAX || idle > 256) { nv = 0; na = t.m; for (int c = 0; c < na; ++c) add[c] = t.ch[c]; idle = 0; }   // (others moved before: this move's alone from here)
        for (int c = 0; c < t.m; ++c) { El& e = el[(size_t)t.ch[c]]; e.val = t.nw[c]; e.g = 1 / e.val; }
        if (na) { for (int c = 0; c < na; ++c) var[nv++] = add[c]; base(); }
        const int P = K + 3 + nv; double S[PMAX * PMAX];
        for (int i = 0; i < P; ++i) for (int j = 0; j < P; ++j) S[i * PMAX + j] = Sb[i * PMAX + j];
        for (int v = nv - 1; v >= 0; --v) {
            const int q = K + 3 + v; const double* sq = &S[q * PMAX]; const double dg = el[(size_t)var[v]].g - GB, a = dg / (1 + dg * sq[q]);
            for (int i = 0; i < q; ++i) { const double l = a * sq[i]; double* __restrict si = &S[i * PMAX]; for (int j = 0; j < q; ++j) si[j] -= l * sq[j]; }
        }
        fromPorts(S); return true;
    }
    // ports: 0 node 0, 1 inj, 2 out, 3.. the K parts' voltages, then the moving resistors'
    void portEnds(int p, int& a, int& b) const {
        a = b = -1;
        if (p == 0) a = 0; else if (p == 1) a = inj; else if (p == 2) a = out;
        else if (p < 3 + K) { a = el[(size_t)ri[p - 3]].a; b = el[(size_t)ri[p - 3]].b; }
        else { a = el[(size_t)var[p - 3 - K]].a; b = el[(size_t)var[p - 3 - K]].b; }
    }
    void base() {
        double M[N * N] = {}, X[N * PMAX] = {}, id[N]; const int P = K + 3 + nv;
        M[0] = 1 / rs;
        for (size_t n = 0; n < el.size(); ++n) {
            const El& e = el[n]; double g = e.g; for (int v = 0; v < nv; ++v) if (var[v] == (int)n) g = GB;
            if (e.a >= 0) M[e.a * N + e.a] += g; if (e.b >= 0) M[e.b * N + e.b] += g;
            if (e.a >= 0 && e.b >= 0) { M[e.a * N + e.b] -= g; M[e.b * N + e.a] -= g; }
        }
        for (int p = 0; p < P; ++p) { int a, b; portEnds(p, a, b); if (a >= 0) X[a * PMAX + p] += 1; if (b >= 0) X[b * PMAX + p] -= 1; }
        for (int k = 0; k < N; ++k) {
            id[k] = 1 / M[k * N + k];
            for (int i = k + 1; i < N; ++i) if (const double m = M[i * N + k]; m != 0) {
                const double l = m * id[k];
                for (int j = k; j < N; ++j) M[i * N + j] -= l * M[k * N + j];
                for (int p = 0; p < P; ++p) X[i * PMAX + p] -= l * X[k * PMAX + p];
            }
        }
        for (int i = N - 1; i >= 0; --i) {
            for (int j = i + 1; j < N; ++j) if (const double m = M[i * N + j]; m != 0) for (int p = 0; p < P; ++p) X[i * PMAX + p] -= m * X[j * PMAX + p];
            for (int p = 0; p < P; ++p) X[i * PMAX + p] *= id[i];
        }
        for (int q = 0; q < P; ++q) { int a, b; portEnds(q, a, b); for (int p = 0; p < P; ++p) Sb[q * PMAX + p] = (a >= 0 ? X[a * PMAX + p] : 0) - (b >= 0 ? X[b * PMAX + p] : 0); }
    }
    void fromPorts(const double* S) {   // build()'s last part, from the ports' matrix
        const double ir = 1 / rs; const double *s0 = S, *sj = S + PMAX, *so = S + 2 * PMAX;
        D = so[0] * ir; PD = s0[0] * ir; rOut = so[2];
        for (int k = 0; k < K; ++k) { Cv[k] = -so[3 + k]; P0[k] = -s0[3 + k]; }
        if (inj >= 0) { Vi_vs = sj[0] * ir; Yi = so[1]; Pi = s0[1]; Zi = sj[1]; for (int k = 0; k < K; ++k) Qi[k] = -sj[3 + k]; }
        for (int j = 0; j < K; ++j) {
            const El& e = el[(size_t)ri[j]]; const double sg = e.type == 1 ? -1.0 : 1.0, g2 = sg * 2 * e.g; const double* s = S + (3 + j) * PMAX;
            Bv[j] = g2 * s[0] * ir; if (inj >= 0) Ei[j] = g2 * s[1];
            for (int k = 0; k < K; ++k) A[k * KMAX + j] = (j == k ? sg : 0.0) - g2 * s[3 + k];
        }
    }
    void R(int a, int b, double r) { el.push_back({a, b, 0, r}); }
    void C(int a, int b, double c) { el.push_back({a, b, 1, c}); }
    void L(int a, int b, double l) { el.push_back({a, b, 2, l}); }
    void build(double fs) {
        double M[N * N] = {};
        auto stamp = [&](int a, int b, double g) {
            if (a >= 0) M[a * N + a] += g;
            if (b >= 0) M[b * N + b] += g;
            if (a >= 0 && b >= 0) { M[a * N + b] -= g; M[b * N + a] -= g; }
        };
        if (rs > 0) stamp(0, -1, 1 / rs);
        K = 0;
        bool same = old.size() == el.size();   // so far every part was found in its old place (a pot moved: the same parts in the same order)
        uint64_t used = 0;   // the old parts already matched (a bit each: a network has under 64), no allocation on the audio thread
        for (size_t n = 0; n < el.size(); ++n) {
            auto& e = el[n];
            e.g = e.type == 0 ? 1 / e.val : (e.type == 1 ? 2 * e.val * fs : 1 / (2 * e.val * fs));
            stamp(e.a, e.b, e.g);
            if (e.type == 0) continue;
            ri[K++] = (int)n; e.s = 0;
            bool got = false;
            if (same && old[n].type == e.type && old[n].a == e.a && old[n].b == e.b && old[n].val == e.val) { e.s = old[n].s; used |= uint64_t(1) << n; continue; }
            same = false;
            for (size_t o = 0; o < old.size(); ++o)
                if (!(used >> o & 1) && old[o].type == e.type && old[o].a == e.a && old[o].b == e.b && old[o].val == e.val) { e.s = old[o].s; used |= uint64_t(1) << o; got = true; break; }
            // a part whose value changed (a switched capacitor, e.g. Shift's 22 uF joining the 0.68 uF): it keeps its voltage (a
            // capacitor) or current (an inductor), whose history term is g times it, so the switch does not pop
            if (!got) for (size_t o = 0; o < old.size(); ++o)
                if (!(used >> o & 1) && old[o].type == e.type && old[o].a == e.a && old[o].b == e.b) {
                    e.s = e.type == 1 ? old[o].s * e.val / old[o].val : old[o].s; used |= uint64_t(1) << o; break;
                }
        }
        old.clear(); fsB = fs; nv = idle = 0;
        // (2026-12-24, speed) the node voltages for a unit source, a unit current into inj and into out, and each part's unit history
        // current, solved together: a network of R, C and L companions is a symmetric positive definite conductance matrix, so it
        // factors as L D L^T without pivoting, skipping the nil entries (most of them), and the unknown columns run side by side
        constexpr int RW = KMAX + 4, nr = RW;   // columns: 0 source, 1 inj, 2 out, 3.. the parts
        double X[N * RW] = {}, id[N];
        if (rs > 0) X[0] = 1 / rs;
        if (inj >= 0) X[inj * RW + 1] = 1;
        X[out * RW + 2] = 1;
        for (int k = 0; k < K; ++k) { const auto& e = el[(size_t)ri[k]]; if (e.a >= 0) X[e.a * RW + 3 + k] -= 1; if (e.b >= 0) X[e.b * RW + 3 + k] += 1; }
        for (int k = 0; k < N; ++k) {
            const double* mk = &M[k * N]; const double* xk = &X[k * RW]; id[k] = 1 / mk[k];   // (row k, right of the diagonal, holds D L^T)
            for (int i = k + 1; i < N; ++i) if (mk[i] != 0) {
                const double l = mk[i] * id[k]; double *__restrict mi = &M[i * N], *__restrict xi = &X[i * RW];
                for (int j = i; j < N; ++j) mi[j] -= l * mk[j];
                for (int r = 0; r < nr; ++r) xi[r] -= l * xk[r];
            }
        }
        for (int i = N - 1; i >= 0; --i) {
            double t[RW]; const double* mi = &M[i * N];
            for (int r = 0; r < nr; ++r) t[r] = X[i * RW + r];
            for (int j = i + 1; j < N; ++j) if (const double m = mi[j]; m != 0) { const double* xj = &X[j * RW]; for (int r = 0; r < nr; ++r) t[r] -= m * xj[r]; }
            for (int r = 0; r < nr; ++r) X[i * RW + r] = t[r] * id[i];
        }
        // each part's next history current from its voltage v and its last one s: 2 g v + s, negated for a capacitor
        const double *x0 = &X[0], *xo = &X[out * RW], *xj = inj >= 0 ? &X[inj * RW] : nullptr;
        D = xo[0]; PD = x0[0]; rOut = xo[2];
        for (int k = 0; k < K; ++k) { Cv[k] = xo[3 + k]; P0[k] = x0[3 + k]; }
        if (xj) { Vi_vs = xj[0]; Yi = xo[1]; Pi = x0[1]; Zi = xj[1]; for (int k = 0; k < K; ++k) Qi[k] = xj[3 + k]; }
        for (int j = 0; j < K; ++j) {
            const auto& e = el[(size_t)ri[j]]; const double sg = e.type == 1 ? -1.0 : 1.0, g2 = sg * 2 * e.g; double v[RW];
            for (int r = 0; r < nr; ++r) v[r] = g2 * ((e.a >= 0 ? X[e.a * RW + r] : 0) - (e.b >= 0 ? X[e.b * RW + r] : 0));
            Bv[j] = v[0]; if (xj) Ei[j] = v[1];
            for (int k = 0; k < K; ++k) A[k * KMAX + j] = v[3 + k] + (j == k ? sg : 0.0);
        }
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
    inline double portJ() const { return dot(0, P0) / rs; }   // i = portG vs - portJ
    // with an injection node: its voltage before this sample's injection, its resistance, and the step with injection i
    inline double injV(double vs) const { return dot(Vi_vs * vs, Qi); }
    inline double portJi(double i) const { return portJ() + Pi * i / rs; }   // port current with injection: G vs - portJi(i)
    inline double outV(double vs, double i = 0) const { return dot(D * vs + Yi * i, Cv); }
    // v + c . st, in the states' order
    inline double dot(double v, const double* c) const {
        if (K > 0) v += c[0] * st[0]; if (K > 1) v += c[1] * st[1]; if (K > 2) v += c[2] * st[2];
        if (K > 3) v += c[3] * st[3]; if (K > 4) v += c[4] * st[4]; if (K > 5) v += c[5] * st[5];
        if (K > 6) v += c[6] * st[6]; static_assert(KMAX == 7, "dot() and run() name every state");
        return v;
    }
    // one sample. (2026-12-24, speed) K is fixed at compile time in each branch and the matrix runs down its columns, so the state's update
    // is a few vector multiply-adds; each entry's sum is taken in the same order as row by row, so the values are the same
    template <int KK, bool INJ> inline double step(double vs, double i) {
        double y = INJ ? D * vs + Yi * i : D * vs, ns[KK + (KK & 1)] = {};
        for (int k = 0; k < KK; ++k) y += Cv[k] * st[k];
        for (int j = 0; j < KK; ++j) ns[j] = INJ ? Bv[j] * vs + Ei[j] * i : Bv[j] * vs;
        for (int k = 0; k < KK; ++k) { const double sk = st[k], *a = &A[k * KMAX]; for (int j = 0; j < KK; ++j) ns[j] += a[j] * sk; }
        for (int j = 0; j < KK; ++j) st[j] = ns[j];
        return y;
    }
    template <bool INJ> inline double run(double vs, double i) {
        switch (K) {
            case 0: return INJ ? D * vs + Yi * i : D * vs;
            case 1: return step<1, INJ>(vs, i);
            case 2: return step<2, INJ>(vs, i);
            case 3: return step<3, INJ>(vs, i);
            case 4: return step<4, INJ>(vs, i);
            case 5: return step<5, INJ>(vs, i);
            case 6: return step<6, INJ>(vs, i);
            default: return step<7, INJ>(vs, i);
        }
    }
    inline double process(double vs, double i) { return run<true>(vs, i); }
    inline double process(double vs) { return run<false>(vs, 0); }
};

// ---------------------------------------------------------------- the same networks in the frequency domain (small signal)
// (v0.5, the proportional Clip law, 2026-12-07) AcNet takes the same parts as Network (R, C, L between nodes, a source through rs at
// node 0, rs 0: no source) and solves their complex nodal equations at an angular frequency w: the netlist's small-signal model of that
// network, exactly, with no time step. The engine builds both from one builder (see Engine::netStack etc.), so they cannot drift apart.
// yx adds admittances from nodes to ground (a stage's input or load at w); i injects a current into node iNode
struct AcNet {
    using Cx = std::complex<double>;
    struct El { int a, b, type; double val; };
    static constexpr int NMAX = 16;
    std::vector<El> el;
    double rs = 1;
    int out = 0, inj = -1;
    void clear() { el.clear(); }
    void R(int a, int b, double r) { el.push_back({a, b, 0, r}); }
    void C(int a, int b, double c) { el.push_back({a, b, 1, c}); }
    void L(int a, int b, double l) { el.push_back({a, b, 2, l}); }
    int nodes() const { int n = 1; for (const auto& e : el) n = std::max(n, std::max(e.a, e.b) + 1); return n; }
    struct Y { int node; Cx y; };
    // node voltages for a source vs (through rs at node 0) and a current i into node iNode
    void solve(double w, Cx vs, std::initializer_list<Y> yx, int iNode, Cx i, Cx* V) const {
        const int n = nodes(); Cx M[NMAX][NMAX + 1] = {};
        auto st = [&](int a, int b, Cx y) {
            if (a >= 0) M[a][a] += y;
            if (b >= 0) M[b][b] += y;
            if (a >= 0 && b >= 0) { M[a][b] -= y; M[b][a] -= y; }
        };
        if (rs > 0) { st(0, -1, 1 / rs); M[0][n] += vs / rs; }
        for (const auto& e : el) st(e.a, e.b, e.type == 0 ? Cx(1 / e.val) : e.type == 1 ? Cx(0, w * e.val) : 1.0 / Cx(0, w * e.val));
        for (const auto& y : yx) M[y.node][y.node] += y.y;
        if (iNode >= 0) M[iNode][n] += i;
        for (int c = 0; c < n; ++c) {   // Gaussian elimination, partial pivoting
            int pv = c; for (int r = c + 1; r < n; ++r) if (std::abs(M[r][c]) > std::abs(M[pv][c])) pv = r;
            if (pv != c) for (int j = 0; j <= n; ++j) std::swap(M[c][j], M[pv][j]);
            for (int r = c + 1; r < n; ++r) { const Cx f = M[r][c] / M[c][c]; if (f != Cx(0)) for (int j = c; j <= n; ++j) M[r][j] -= f * M[c][j]; }
        }
        for (int r = n - 1; r >= 0; --r) { Cx a = M[r][n]; for (int j = r + 1; j < n; ++j) a -= M[r][j] * V[j]; V[r] = a / M[r][r]; }
    }
    // the output for a unit source
    Cx transfer(double w, std::initializer_list<Y> yx = {}) const { Cx V[NMAX]; solve(w, 1.0, yx, -1, 0.0, V); return V[out]; }
    // the impedance into node k, the source (if any) at 0 V
    Cx zin(double w, int k, std::initializer_list<Y> yx = {}) const { Cx V[NMAX]; solve(w, 0.0, yx, k, 1.0, V); return V[k]; }
};


// kT/q at ngspice's default temperature (27 C, 300.15 K), the temperature the netlist runs at: the J201's gate junctions and the Clip
// LEDs. (fid05) Until then 0.025852 (300 K): the LEDs' Is was set from it for 1.8 V at 10 mA, so in the engine each LED sat 0.8-0.9 mV
// under ngspice's at every current (1.7 % of current at a given voltage); rhythm.py sets the LEDs' Is from this value too
constexpr double VT = 0.0258649170;
// (v0.5 final, NaN poisoning: the audit after Rindu) a solver handed a non-finite input or state poisons its own state and
// returns NaN, so a diverged stage reaches the engine's output and the divergence guard (which resets the engine and counts the trip).
// The bracketed solvers' bisection fallback turned a NaN into a finite answer (every comparison with NaN false: the bracket closed on
// its lower end), so a poisoned stage played on silently forever with no guard trip. Finite inputs: the same arithmetic, bit-identical
constexpr double kNaN = std::numeric_limits<double>::quiet_NaN();
inline bool fin(double x) { return std::isfinite(x); }
// all of them finite, by one test on their sum (a NaN or an Inf anywhere leaves it non-finite; volts, amperes and coulombs never overflow it)
template <class... T> inline bool finAll(T... x) { return std::isfinite((x + ...)); }
inline bool finJ(const rootstock::dsp::Bdf2Junction<rootstock::dsp::j201::Junctions>& j) { return finAll(j.qa, j.qb, j.va, j.vb, j.vc); }

// ---------------------------------------------------------------- two doubles at a time (2026-12-24, speed)
// two lanes, by the compiler's own vectors (NEON, SSE2, WebAssembly's simd128 where the build allows it); plain pairs elsewhere
#if defined(__clang__) || defined(__GNUC__)
typedef double D2 __attribute__((vector_size(16)));
inline D2 d2(double a, double b) { return D2{a, b}; }
#else
struct D2 { double v[2]; double operator[](int i) const { return v[i]; } };
inline D2 d2(double a, double b) { return {{a, b}}; }
inline D2 operator+(D2 a, D2 b) { return {{a.v[0] + b.v[0], a.v[1] + b.v[1]}}; }
inline D2 operator-(D2 a, D2 b) { return {{a.v[0] - b.v[0], a.v[1] - b.v[1]}}; }
inline D2 operator*(D2 a, D2 b) { return {{a.v[0] * b.v[0], a.v[1] * b.v[1]}}; }
#endif
inline D2 d2(double a) { return d2(a, a); }
inline D2 load2(const double* p) { return d2(p[0], p[1]); }

// Rootstock's FastParkerSkellern<Card> for two devices at once (2026-12-24, speed): the same tables (its constructor's recipe: S(u) and
// q(u) = 1 / sp(u) on cells of 1/16 in u, the knee h(a) on cells of 1/64 to a = 4 and in 1 / a from there) and the same formulas, so the
// same current and slopes (over the plane: within 2e-18 A and S of Rootstock's); S and q sit side by side
template <class Card> struct FastChannel {
    static constexpr int CELLS = 1280, FINE = 256, TAIL = 64;
    alignas(64) double u[CELLS][8];
    double fine[FINE][4], tail[TAIL][4];
    double kT = 16 / Card::vst, kT0 = (-Card::vto / Card::vst + 40) * 16, iVst = 1 / Card::vst, iK = 1 / (Card::xi * (Card::vbi - Card::vto)), lam = Card::lambda;
    double cc = std::sqrt(1 + Card::z), tS = TAIL * cc * 4, iRBK = 1 / (std::sqrt(Card::beta) * Card::xi * (Card::vbi - Card::vto));
    static void hermite(double y0, double m0, double y1, double m1, double* c, int st) { c[0] = y0; c[st] = m0; c[2 * st] = 3 * (y1 - y0) - 2 * m0 - m1; c[3 * st] = 2 * (y0 - y1) + m0 + m1; }
    FastChannel() {
        const double rb = std::sqrt(Card::beta), Z = Card::z;
        auto knot = [&](double x, double* y) {
            double sp, sg; rootstock::dsp::jfet_detail::softplusAndLogistic(x, sp, sg);
            const double g = Card::vst * sp, dg = Card::vst * sg, r = g * iK, o = 1 + r, P = (1 + 2 * r) / (o * o), dP = -2 * r / (o * o * o), rP = std::sqrt(P);
            y[0] = rb * rP * g; y[1] = rb * (rP * dg + g * 0.5 / rP * dP * dg * iK); y[2] = 1 / sp; y[3] = -sg / (sp * sp);
        };
        double a[4], b[4]; const double h = 1.0 / 16; knot(-40, a);
        for (int k = 0; k < CELLS; ++k) {
            knot(-40 + double(k) / 16 + h, b); hermite(a[0], a[1] * h, b[0], b[1] * h, u[k], 2); hermite(a[2], a[3] * h, b[2], b[3] * h, u[k] + 1, 2);
            for (int j = 0; j < 4; ++j) a[j] = b[j];
        }
        auto hk = [&](double x0, double& d) { const double x = cc * x0, p = std::sqrt((x + 1) * (x + 1) + Z), m = std::sqrt((x - 1) * (x - 1) + Z); d = 0.5 * cc * ((x + 1) / p - (x - 1) / m); return 2 * x / (p + m); };
        for (int k = 0; k < FINE; ++k) { const double w = 1.0 / 64; double d0, d1; const double y0 = hk(k * w, d0), y1 = hk(k * w + w, d1); hermite(y0, d0 * w, y1, d1 * w, fine[k], 1); }
        auto ht = [&](double t, double& d) { const double P = std::sqrt((1 + t) * (1 + t) + Z * t * t), M = std::sqrt((1 - t) * (1 - t) + Z * t * t), q = P + M; d = -2 / (q * q) * (((1 + t) + Z * t) / P + (Z * t - (1 - t)) / M); return 2 / q; };
        for (int k = 0; k < TAIL; ++k) { const double w = 1 / tS; double d0, d1; const double y0 = ht(k / tS, d0), y1 = ht((k + 1) / tS, d1); hermite(y0, d0 * w, y1, d1 * w, tail[k], 1); }
    }
    // the knee and its slope
    inline void knee(double a, double& h, double& dh) const {
        if (a < 4) { const double x = a * 64; const int k = (int)x; const double g = x - k, g2 = g * g; const double* e = fine[k]; h = (e[0] + e[1] * g) + g2 * (e[2] + e[3] * g); dh = ((e[1] + 2 * e[2] * g) + 3 * e[3] * g2) * 64; return; }
        const double z = 1 / (cc * a), x = z * tS; int k = (int)x; if (k >= TAIL) k = TAIL - 1; const double g = x - k, g2 = g * g; const double* e = tail[k];
        h = (e[0] + e[1] * g) + g2 * (e[2] + e[3] * g); dh = -((e[1] + 2 * e[2] * g) + 3 * e[3] * g2) * tS * cc * z * z;
    }
    // two devices' currents and slopes, each vds >= 0; false if either sits outside the u table
    inline bool eval2(D2 vgs, D2 vds, D2& id, D2& gm, D2& gds) const {
        const D2 t = vgs * d2(kT) + d2(kT0);
        if (!(t[0] >= 0 && t[0] < CELLS && t[1] >= 0 && t[1] < CELLS && vds[0] >= 0 && vds[1] >= 0)) return false;
        const int i = (int)t[0], j = (int)t[1]; const double *c = u[i], *e = u[j]; const D2 f = t - d2(i, j), f2 = f * f, fi = d2(f[0]), fj = d2(f[1]);
        const D2 a1 = load2(c + 2), a2 = load2(c + 4), a3 = load2(c + 6), b1 = load2(e + 2), b2 = load2(e + 4), b3 = load2(e + 6), fi2 = d2(f2[0]), fj2 = d2(f2[1]);
        const D2 y = (load2(c) + a1 * fi) + (a2 + a3 * fi) * fi2, z = (load2(e) + b1 * fj) + (b2 + b3 * fj) * fj2;
        const D2 dy = (a1 + (a2 + a2) * fi) + d2(3.0) * a3 * fi2, dz = (b1 + (b2 + b2) * fj) + d2(3.0) * b3 * fj2, g = d2(16 * iVst);
        const D2 S = d2(y[0], z[0]), is = d2(y[1], z[1]) * d2(iVst) + d2(iK), dS = d2(dy[0], dz[0]) * g, dq = d2(dy[1], dz[1]) * g * d2(iVst), a = vds * is;
        double h0, h1, k0, k1; knee(a[0], h0, k0); knee(a[1], h1, k1);
        const D2 h = d2(h0, h1), dh = d2(k0, k1), one = d2(1.0), l = one + d2(lam) * vds, S2 = S * S, r = S * d2(iRBK), w = one + r * (d2(4.0) * r - d2(2.0)), wr = d2(8.0) * r - d2(2.0), o = one - h;
        const D2 he = h * o, i0 = S2 * (h + he * w), k = S2 * (one + w * (o - h)) * dh;   // k: dI0/da
        id = i0 * l;
        gm = l * (d2(2.0) * S * dS * (h + he * w) + k * vds * dq + S2 * he * wr * dS * d2(iRBK));
        gds = l * k * is + d2(lam) * i0;
        return true;
    }
};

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
    // the channel's drain current for vds >= 0 (the stages here never reverse it)
    static double chId(double vgs, double vds) {
        const double vov = vgs - Vto;
        if (vov <= 0 || vds <= 0) return 0;
        const double cl = 1 + Lambda * vds;
        return vds >= vov ? Beta * vov * vov * cl : Beta * vds * (2 * vov - vds) * cl;
    }
    // the same current with its partial derivatives (gm = d id / d vgs, gds = d id / d vds), for the analytic Newtons
    static inline double chIdd(double vgs, double vds, double& gm, double& gds) {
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
    static inline double curvBoundVds(double, double, double, double, double) { return 1e300; }
#else
    // Rootstock's fast path (v0.3.0): the same device from two tables built exactly at start-up (about 92 kB, one instance), within
    // 6.2e-8 of the exact model's current; gm and gds are the exact slopes of what it computes, so the Newtons see a consistent
    // Jacobian. JK_EXACT_JFET=1 evaluates the exact model (ParkerSkellern, ngspice's level 2) instead. (fid05, rootstock 4f500b1: the
    // knee runs on in 1/a with no truncation and the u cells are 1/16; the 4.5e-7 tables' error, periodic in the cell and cut at the
    // knee's end, put false harmonics 30 dB over the true ones at the clean speaker; now 15 dB or more under them in every band)
#if JK_EXACT_JFET
    static inline const rootstock::dsp::ParkerSkellern ps{JK_CARD_EXACT};
#else
    static inline const rootstock::dsp::FastParkerSkellern<JK_CARD> ps{};
    static inline const FastChannel<JK_CARD> fc{};   // the same, for two devices at once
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
    // (2026-12-24, speed) a bound on the channel's second derivative, times vds, along a step that moves vgs by a and vds by b (forward
    // region), from the slopes at the point: over the whole plane (Vov -0.5..1.5 V, Vds 2 mV..30 V, central differences) |d2I/dVgs2|
    // <= 2.27 Beta, |d2I/dVgs dVds| <= 1.01 gm / Vds and |d2I/dVds2| <= 4.86 gds / Vds. A Newton step leaves half of it times the
    // step squared, over the residual's slope, to first order
    static inline double curvBoundVds(double gm, double gds, double vds, double a, double b) {
        return a * a * (2.7 * Beta) * vds + 2.2 * std::abs(a * b) * gm + 5.0 * b * b * gds;
    }
    static constexpr double VstLn2 = JK_CARD::vst * 0.69314718055994531;
    static constexpr double CurvSat = 2 * Beta * rootstock::dsp::ParkerSkellern::kCurvatureFactor;
    // the channel's drain current at its own (intrinsic) nodes (any vds: reverse mode as SPICE), with no shortcuts: cutoff is no
    // longer exactly zero
    static inline double chId(double vgs, double vds) { return ps.id(vgs, vds); }
    // the same current with its partial derivatives (gm = d id / d vgs, gds = d id / d vds), for the analytic Newtons
    static inline double chIdd(double vgs, double vds, double& gm, double& gds) { const auto e = ps.eval(vgs, vds); gm = e.gm; gds = e.gds; return e.id; }
#endif
    // (fid05) THE CARD'S OHMIC RESISTANCES. j201_ps.lib's J201MX (the netlist's J201, as the vendor card j201.lib) has Rd = Rs = 1 ohm in
    // series with the channel (Rd d di 1, Rs s si 1). chId / chIdd are the channel at its intrinsic nodes; id / idd take the TERMINALS'
    // voltages: I = chId(vgs - RS I, vds - (RD + RS) I), one Newton step from the channel's current at the terminals (the step contracts
    // by gm RS + gds (RD + RS), about 1e-3, and the residual's curvature in I is the channel's times RS^2: the step leaves under 1e-16 A),
    // and the terminal slopes gm / (1 + gm RS + gds (RD + RS)), gds / (the same). The per-sample solvers (JStage::tickCap,
    // LongTailPair::tickZdfCap) fold RS and RD into their own linear source and drain equations instead (exact, at no cost); every other
    // caller (operating points, the limiter's VCR, the small-signal model) reads these. Until fid05 the channel took the terminals'
    // voltages: the stages ran 0.02-0.09 % over ngspice's gain (0.25 % by the speaker)
    static constexpr double RD = 1.0, RS = 1.0, RDS = RD + RS;
    // the same from a near guess ip of that current (the last iterate's): one evaluation, the step's error the channel's curvature times
    // (RS (i - ip))^2
    static inline double iddFrom(double vgs, double vds, double ip, double& gm, double& gds) {
        double g1, d1; const double i1 = chIdd(vgs - RS * ip, vds - RDS * ip, g1, d1), k = 1 / (1 + RS * g1 + RDS * d1);
        gm = g1 * k; gds = d1 * k; return ip + (i1 - ip) * k;
    }
    static inline double idd(double vgs, double vds, double& gm, double& gds) {
        double g0, d0; const double i0 = chIdd(vgs, vds, g0, d0);
        double g1, d1; const double i1 = chIdd(vgs - RS * i0, vds - RDS * i0, g1, d1);
        const double k = 1 / (1 + RS * g1 + RDS * d1);
        gm = g1 * k; gds = d1 * k; return i0 + (i1 - i0) * k;
    }
    static inline double id(double vgs, double vds) { double gm, gds; return idd(vgs, vds, gm, gds); }
    // (fid05) the netlist's gate diodes (J201XGS, J201XGD) at ngspice's 27 C; until fid05 the junctions ran at 0.025852 (300 K)
    static constexpr double VT = jk::VT;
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
// (hardware/spice/j201_ps.lib: Cjo 3.002 pF gate-source and 4.06 pF gate-drain, M 0.3876, Vj 0.5 V, Fc 0.5): Rootstock's junction.h
// (v0.5.0; docs/techniques/junction-capacitance.md there). Junction: SPICE's diode charge per unit Cjo (exact, and a Hermite table within
// 1e-9 Cjo V whose derivative is its capacitance). JCap: one junction in a per-sample solve, BDF2 (Gear-2, ngspice's method=gear; L-stable,
// so a junction behind a stiff source settles in a sample instead of ringing at Nyquist, and second-order accurate in band), linearized
// about a predicted voltage and re-linearized about the solution until it moves less than TOL_V (Newton on the charge).
using Junction = rootstock::dsp::DepletionCharge<rootstock::dsp::j201::Junctions>;
#ifndef JK_NO_JCAP
#define JK_NO_JCAP 0
#endif
struct ChargeCells {
    using Q = rootstock::dsp::DepletionCharge<rootstock::dsp::j201::Junctions>;
    alignas(32) double c[Q::N][4];
    ChargeCells() {
        for (int i = 0; i < Q::N; ++i) {
            const double h = i < Q::N1 ? Q::H1 : Q::H2, q0 = Q::tab.q[i], m0 = Q::tab.c[i] * h, m1 = Q::tab.c[i + 1] * h, dq = Q::tab.q[i + 1] - q0;
            c[i][0] = q0; c[i][1] = m0; c[i][2] = 3 * dq - 2 * m0 - m1; c[i][3] = m0 + m1 - 2 * dq;
        }
    }
};
struct JCap : rootstock::dsp::Bdf2Junction<rootstock::dsp::j201::Junctions> {
    void prepare(double cjo, double fs) { Bdf2Junction::prepare(JK_NO_JCAP ? 0 : cjo, fs); static const ChargeCells t; cells = &t; }   // JK_NO_JCAP=1: the junctions without charge (for A/B)
    const ChargeCells* cells = nullptr;   // (built by prepare, not at load: Rootstock's table has to exist first)
};

// both junctions of one JFET linearized together (Bdf2Junction::at's arithmetic, side by side). The charge and capacitance come from
// Rootstock's own table, its cells' cubics worked out ahead: per cell q0, m0, a2, a3 in the cell's fraction, so
// q = q0 + x (m0 + x (a2 + x a3)) and c = (m0 + x (2 a2 + 3 x a3)) / h. Off the table (under -40 V, over Fc Vj): Rootstock's calls
inline void at2(JCap& a, JCap& b, double va, double vb) {
    using Q = ChargeCells::Q;
    if (!(va > Q::V0 && va < Q::VF && vb > Q::V0 && vb < Q::VF)) { a.at(va); b.at(vb); return; }
    const bool la = va < Q::V1, lb = vb < Q::V1;
    const double ha = la ? 1 / Q::H1 : 1 / Q::H2, hb = lb ? 1 / Q::H1 : 1 / Q::H2;
    const double sa = la ? (va - Q::V0) * (1 / Q::H1) : (va - Q::V1) * (1 / Q::H2) + Q::N1, sb = lb ? (vb - Q::V0) * (1 / Q::H1) : (vb - Q::V1) * (1 / Q::H2) + Q::N1;
    const int ia = std::min((int)sa, Q::N - 1), ib = std::min((int)sb, Q::N - 1); const double *ca = a.cells->c[ia], *cb = b.cells->c[ib];
    const D2 x = d2(sa - ia, sb - ib), v = d2(va, vb), c0 = d2(a.c0, b.c0), k = d2(a.k), a3 = d2(ca[3], cb[3]), a2 = d2(ca[2], cb[2]), m0 = d2(ca[1], cb[1]);
    const D2 xa = x * a3, q = c0 * (d2(ca[0], cb[0]) + x * (m0 + x * (a2 + xa))), c = c0 * d2(ha, hb) * (m0 + x * (a2 + a2 + d2(3.0) * xa));
    const D2 g = d2(1.5) * c * k, h = (d2(1.5) * (q - c * v) - d2(2.0) * d2(a.qa, b.qa) + d2(0.5) * d2(a.qb, b.qb)) * k;
    a.vp = va; a.qp = q[0]; a.cp = c[0]; a.g = g[0]; a.h = h[0]; b.vp = vb; b.qp = q[1]; b.cp = c[1]; b.g = g[1]; b.h = h[1];
}
inline void predict2(JCap& a, JCap& b) { at2(a, b, 3 * a.va - 3 * a.vb + a.vc, 3 * b.va - 3 * b.vb + b.vc); }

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
        // (2026-12-16, ANTRIEB) a Newton step under tol is converged even when it lands on the bracket's edge: x has just become that
        // edge, so the strict test below sent a converged root to the bracket's middle and the search began again (the power pair's
        // gate clamp at rth 2.3 ohm, all on 10: 80 iterations, unconverged)
        if (d != 0 && std::abs(n - x) < tol) return std::clamp(n, lo, hi);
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
inline double diodeString(double voc, double rt, double isUp, double nvtUp, double isDn, double nvtDn, double rsUp = 0, double rsDn = 0) {
    // rsUp / rsDn: the diodes' own series resistance each way (added to the external rt for that direction's solve)
    const bool up = voc >= 0; const double is = up ? isUp : isDn, nvt = up ? nvtUp : nvtDn, av = std::abs(voc);
    rt += up ? rsUp : rsDn; const double k = rt * is;
    const double x = std::min(av + k - nvt * lambertW(std::log(k / nvt) + (av + k) / nvt), av);
    const double i = x / nvt < 30 ? is * std::expm1(x / nvt) : (av - x) / rt;
    return up ? i : -i;
}

// the same string solved by Newton on the drop across the diodes, x + rt is expm1(x/nvt) = |voc| (convex, rising), from last
// sample's drop, bracketed in [0, |voc|]; stops after a step under 1e-13 V; one exponential a step instead of Lambert's W's logs
// (2026-12-24, speed) from the quadratic extrapolation of the drop, each way its own external resistance (the diodes' own in it), and a step
// whose leftover error (h''/h' <= 1/nvt: step^2 / (2 nvt)) is under 1e-10 V is final. Past the root by many nvt the exponential's Newton
// comes down one nvt a step, so a point where the diodes would carry over 3x the whole current goes to where they carry just that
struct DiodeStringSolver {
    double x1 = 0, x2 = 0, x3 = 0;   // the last samples' drops, signed
    int unsolved = 0;                // solves that ran out of steps (Engine::unsolved)
    void reset() { x1 = x2 = x3 = 0; }
    inline double solve(double voc, double rtUp, double rtDn, double isUp, double nvtUp, double isDn, double nvtDn) {
        if (!finAll(voc, x1, x2, x3)) { x1 = x2 = x3 = kNaN; return kNaN; }
        const bool up = voc >= 0; const double is = up ? isUp : isDn, nvt = up ? nvtUp : nvtDn, rt = up ? rtUp : rtDn, sg = up ? 1.0 : -1.0, av = std::abs(voc), k = rt * is, inv = 1 / nvt;
        double lo = 0, hi = av, x = std::clamp(sg * (3 * (x1 - x2) + x3), lo, hi), e = 0;
        bool ok = false;
        JK_COUNT(8);
        for (int it = 0; it < 60; ++it) {
            JK_COUNT(9);
            e = std::exp(x * inv); const double h = x + k * (e - 1) - av, dh = 1 + k * inv * e;
            if (h > 0) hi = x; else lo = x;
            double n = k * (e - 1) > 3 * av ? nvt * std::log1p(av / k) : x - h / dh; const double sn = std::abs(n - x); const bool fine = sn * sn * inv < 1e-10;
            if (!fine && !(n >= lo && n <= hi)) n = 0.5 * (lo + hi);
            const bool done = fine || std::abs(n - x) < 1e-13; x = n; if (done) { ok = true; break; }
        }
        if (!ok) { ++unsolved; x1 = x2 = x3 = 0; return diodeString(voc, 0, isUp, nvtUp, isDn, nvtDn, rtUp, rtDn); }
        x3 = x2; x2 = x1; x1 = sg * x;
        return sg * (av - x) / rt;   // the resistor's current, the diodes' by KCL
    }
    inline double solve(double voc, double rt, double isUp, double nvtUp, double isDn, double nvtDn) { return solve(voc, rt, rt, isUp, nvtUp, isDn, nvtDn); }
};

// ---------------------------------------------------------------- gate conduction
// a gate fed from a Thevenin source (vth, rth): the J201 gate junction conducts once forward-biased against the source.
// Solve (vth - vg)/rth = Ig(vg - vs) by bracketed Newton (monotone; always converges).
// an upper bound on the clamped gate: Ig >= Is (e^(v / N VT) - 1) >= (vth - vs) / rth >= (vth - g) / rth there, so the residual
// below is <= 0 (vth itself when the source sits at or above it)
inline double gateHi(double vth, double rth, double vs) {
    if (!(vth > vs)) return vth;
    return std::min(vth, vs + J201::N * J201::VT * std::min(std::log1p((vth - vs) / (rth * J201::Is)), 80.0));
}
inline double gateClamp(double vth, double rth, double vs) {
    if (!(fin(vth) && fin(vs))) return kNaN;
    if (J201::ig(vth - vs) * rth < 1e-9) return vth;
    // (vth - g)/rth - Ig(g - vs) falls as g rises
    const double hi = gateHi(vth, rth, vs);
    return solve1([&](double g) { return (vth - g) / rth - J201::ig(g - vs); }, std::min(vth, vs) - 1, hi, std::min(hi, vs + 0.5), 1e-10, 1e-7);
}
// the same clamp with an exact early-out: below a forward bias vOff (gateOff(rth), worked out once per knob move) the gate surely
// draws under 1e-9 V / rth, which is the test gateClamp makes with the junction's two exponentials and a power, so the answer is
// the same without evaluating them
inline double gateOff(double rth, double from = 1) {   // the largest bias at which Ig rth is still under 1e-9
    // Newton from the bias at which the diffusion term alone draws that much (above the root, the current convex: it comes down onto
    // the root), a handful of steps; bisection should it not settle (Ig rises with the bias)
    // (from: the last cutoff, when a knob has moved rth a little; the root is the same to 1e-15 V from either side)
    double v = std::abs(from) < 0.6 ? from : J201::N * J201::VT * std::log1p(1e-9 / (rth * J201::Is));
    if (v > 0 && v < 0.6) for (int it = 0; it < 30; ++it) {
        double sl; const double f = J201::igd(v, sl) * rth - 1e-9, d = f / (sl * rth); v -= d;
        if (std::abs(d) < 1e-13) return v - 1e-6;   // a margin: between it and the threshold gateClamp's own test decides
        if (!(v > -1 && v < 1)) break;
    }
    double lo = -1, hi = 1;
    for (int it = 0; it < 80; ++it) { const double m = 0.5 * (lo + hi); if (J201::ig(m) * rth < 1e-9) lo = m; else hi = m; }
    return lo - 1e-6;
}
// a cutoff that follows a moving resistance: any bias under the true cutoff will do (from there the clamp's own test decides), and the
// cutoff rises as the resistance falls, so the one worked out for a slightly larger resistance serves until the pot leaves its range
struct GateOff {
    double r = 0, v = 0;
    double at(double rth) { if (!(rth <= r && rth >= 0.85 * r)) { r = 1.08 * rth; v = gateOff(r, v == 0 ? 1 : v); } return v; }
};
inline double gateClamp(double vth, double rth, double vs, double vOff) { if (!(fin(vth) && fin(vs))) return kNaN; if (vth - vs < vOff) return vth; JK_COUNT(10); return gateClamp(vth, rth, vs); }
// a gate's clamp with the exact early-out and, when it conducts, Newton with the junction's analytic slope from the last
// conducting sample's gate voltage, bracketed as gateClamp's; stops after a step under 1e-10 V (gateClamp's tolerance)
struct GateClamp {
    double vOff = 0, g = 0, dvs = 0, vsL = 0; bool was = false; int unsolved = 0;   // dvs: the clamped gate's slope against the source voltage (0 while it doesn't conduct)
    inline double operator()(double vth, double rth, double vs) {
        dvs = 0;
        if (!finAll(vth, vs, g)) { was = false; g = 0; return kNaN; }
        if (vth - vs < vOff) { was = false; return vth; }
        if (vth - vs < vOff + 0.15 && J201::ig(vth - vs) * rth < 1e-9) { was = false; return vth; }   // (0.15 V over it the junction carries 18x that: past any rth here)
        JK_COUNT(10);
        // (2026-12-16, ANTRIEB) the bracket's top is also the junction voltage at which the diffusion term alone carries the most
        // current the source can give, (vth - vs) / rth (gateHi): a warm start from a sample whose source sat volts higher began
        // there, in the junction's clipped exponential, and came down one N VT a step (the power pair at rth 2.3 ohm, all on 10)
        double lo = std::min(vth, vs) - 1, hi = gateHi(vth, rth, vs), x = was ? std::clamp(vs + (g - vsL), lo, hi) : std::min(hi, vs + 0.5);
        const double ir = 1 / rth;
        for (int it = 0; it < 60; ++it) {
            JK_COUNT(11);
            double sl; const double h = (vth - x) * ir - J201::igd(x - vs, sl);
            if (h > 0) lo = x; else hi = x;
            double n = x + h / (ir + sl);
            // (2026-12-16, ANTRIEB) SPICE's junction limiting (pnjlim): from the shallow side Newton throws the junction volts past the
            // root into the exponential, and from there it comes back one N VT a step (a gate overdriven by volts took over 60 steps:
            // the Drive stage at Drive 10, all on 10). A forward step past 2 N VT is taken as the logarithm of its ratio instead
            if (const double nvt = J201::N * J201::VT, vj = x - vs; n - x > 2 * nvt && n - vs > 0.6) n = vj > 0 ? x + nvt * std::log(1 + (n - x) / nvt) : vs + nvt * std::log((n - vs) / nvt);
            // (2026-12-24, speed) a step is final when what it leaves (the junction's curvature: half its square over N VT) is under 1e-11 V
            const double sn = std::abs(n - x); const bool fine = sn * sn < 2e-11 * J201::N * J201::VT;
            if (!fine && !(n > lo && n < hi)) n = 0.5 * (lo + hi);   // (as the Drive stage's loop: an edge bisects)
            if (fine || std::abs(n - x) < 1e-10 || hi - lo < 1e-10) { g = n; vsL = vs; was = true; dvs = sl / (ir + sl); return n; }
            x = n;
        }
        ++unsolved; was = false; const double v = gateClamp(vth, rth, vs); { double sl; J201::igd(v - vs, sl); dvs = sl / (ir + sl); } return v;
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
    // (probe, UH20_TUNE) one part's spread: its pinch-off moved by dVto and its current scaled by kB (a square-law Beta; Parker-Skellern's
    // channel depends on vgs - Vto, so moving vgs by -dVto moves its Vto exactly); the release build reads the card as written
#if UH20_TUNE
    double dVto = 0, kB = 1;
    inline double jxchId(double g, double d) const { return kB * J201::chId(g - dVto, d); }
    inline double jxchIdd(double g, double d, double& gm, double& gds) const { const double i = J201::chIdd(g - dVto, d, gm, gds); gm *= kB; gds *= kB; return kB * i; }
    inline double jxid(double g, double d) const { return kB * J201::id(g - dVto, d); }
    inline double jxidd(double g, double d, double& gm, double& gds) const { const double i = J201::idd(g - dVto, d, gm, gds); gm *= kB; gds *= kB; return kB * i; }
#else
    static inline double jxchId(double g, double d) { return J201::chId(g, d); }
    static inline double jxchIdd(double g, double d, double& gm, double& gds) { return J201::chIdd(g, d, gm, gds); }
    static inline double jxid(double g, double d) { return J201::id(g, d); }
    static inline double jxidd(double g, double d, double& gm, double& gds) { return J201::idd(g, d, gm, gds); }
#endif
    static constexpr double TOL_I = 1e-10;   // tickLin's last step (A): quadratic convergence leaves the root within ~1e-16 A
    Network<3> src;
    JCap cgs, cgd;            // (round 7) the junction capacitances, gate-source and gate-drain
    double igate = 0, igj = 0;   // this sample's current from the gate's network into the gate (junction + both capacitances), the junction's part
    inline double poison() { id = idPrev = idPrev2 = vd = vs = igate = igj = kNaN; return kNaN; }
    inline bool stateFin() const { return finAll(id, idPrev, idPrev2, cgs.qa, cgs.qb, cgs.va, cgs.vb, cgs.vc, cgd.qa, cgd.qb, cgd.va, cgd.vb, cgd.vc); }
    long passes = 0, extra = 0;  // tickCap's solves and its re-linearizations (statistics)
    // (2026-12-17, UH-20 C3) series feedback into the source: the source network's driven node (node 0, through srcRs) is a voltage
    // linear in this sample's drain voltage, v = fbC + fbK vd, and the source itself is node srcNode. Solved delay-free: the source row
    // gains vs's dependence on vd (Vi_vs fbK), so the 3 x 3 system below takes one more term. fbK = fbC = 0, srcRs = 0, srcNode = 0:
    // the plain stage, bit for bit (every added term is an exact zero)
    double fbK = 0, fbC = 0, srcRs = 0; int srcNode = 0;
    void build(double fs) { src.rs = srcRs; src.inj = srcNode; src.out = srcNode; src.build(fs); cgs.prepare(J201::Cgs0, fs); cgd.prepare(J201::Cgd0, fs); }
    double vsFor(double I) const { return src.injV(0) + src.Zi * I; }
    double vgBias = 0;           // the gate's DC (its network's return): 0 V for every stage but one biased up
    void settle() {   // DC: capacitors open, no drain load current, the gate at vgBias (every gate here returns through its network)
        double lo = 0, hi = Vdd / Rd;
        for (int it = 0; it < 70; ++it) { const double m = 0.5 * (lo + hi); src.initDC(0, m); const double sv = vsFor(m), d = Vdd - Rd * m;
            if (jxid(vgBias - sv, d - sv) > m) lo = m; else hi = m; }
        id = idPrev = idPrev2 = 0.5 * (lo + hi); src.initDC(0, id); vs = vsFor(id); vd = vd0 = Vdd - Rd * id;
        cgs.rest(vgBias - vs); cgd.rest(vgBias - vd); igate = igj = 0;   // (v0.5) the junctions rest at the gate's own bias (they rested as if it sat at 0 V: the Drive stage, biased +0.7 V, stepped 36 mV at start)
    }
    // (round 7) the stage with its junction capacitances and its gate's network, delay-free: the gate's source is its network's Thevenin
    // (vth, rth); the source node is src (vs = s0 + z i, i the current into it: the channel's, the junction's and Cgs's); the drain is Rd
    // to Vdd loaded by i = G vd - J, and Cgd's current joins it. With each capacitance a conductance and a current this sample (JCap),
    // the gate, source and drain voltages are linear in the channel current I and the junction's current Ig, so the stage is one
    // equation in I while the gate does not conduct (vgs = a0 + aI I, vds = b0 + bI I: tickLin's Newton with these slopes), and, while
    // it does, the same equation with the junction's current solved for each trial I (the gate clamp against the Thevenin a0 + aI I,
    // -aG: Ig = (a0 + aI I - vgs) / -aG). Then the charges are re-linearized about the solution until it stays put (JCap::TOL_V).
    // Returns the drain voltage; igate is the current to inject back into the gate's network (process(.., -igate)).
    int unsolved = 0;   // solves that ran out of steps (Engine::unsolved)
    inline double tickCap(double vth, double rth, double G, double J, GateClamp& gc) {
        if (G != gLast) { gLast = G; igdC = 1 / (1 / Rd + G); }
        const double s0 = src.injV(fbC), z = src.Zi, igd = igdC, vdk = (Vdd / Rd + J) * igd, mp = -src.Vi_vs * fbK;   // mp: the source row's vd term
        if (!(finAll(vth, G, J, s0, Vdd, mp) && stateFin())) return poison();
        predict2(cgs, cgd); ++passes; JK_COUNT(0);
        double I = std::clamp(3 * (id - idPrev) + idPrev2, 0.0, IMAX), Ig = 0, vgN = 0, vsN = 0, vdN = 0;
        for (int pass = 0; pass < 8; ++pass) {
            // rows (vg, vs, vd): gate  vg + rth (iS + iD) = vth - rth Ig;  source  vs - z iS = s0 + z (I + Ig);  drain  vd - igd iD = vdk - igd I
            // M = [[a, b, c], [d, e, p], [f, 0, g]] (p = mp: 0 but under source feedback): its inverse is the adjugate over det, one reciprocal
            const double gS = cgs.g, hS = cgs.h, gD = cgd.g, hD = cgd.h;
            const double ma = 1 + rth * (gS + gD), mb = -rth * gS, mc = -rth * gD, md = -z * gS, me = 1 + z * gS, mf = -igd * gD, mg = 1 + igd * gD;
            const double idet = 1 / (ma * me * mg - mb * md * mg - mc * me * mf + mb * mp * mf);
            // rows of the inverse for vg, vs, vd
            const double Gg = me * mg * idet, Gs = -mb * mg * idet, Gd = (mb * mp - mc * me) * idet;
            const double Sg = (mp * mf - md * mg) * idet, Ss = (ma * mg - mc * mf) * idet, Sd = (mc * md - ma * mp) * idet;
            const double Dg = -me * mf * idet, Ds = mb * mf * idet, Dd = (ma * me - mb * md) * idet;
            const double rg = vth - rth * (hS + hD), rs_ = s0 + z * hS, rd_ = vdk + igd * hD;
            const double g0 = Gg * rg + Gs * rs_ + Gd * rd_, sv0 = Sg * rg + Ss * rs_ + Sd * rd_, d0 = Dg * rg + Ds * rs_ + Dd * rd_;
            const double gI = Gs * z - Gd * igd, sI = Ss * z - Sd * igd, dI = Ds * z - Dd * igd;     // the RHS for I: (0, z, -igd)
            const double gG = -Gg * rth + Gs * z, sG = -Sg * rth + Ss * z, dG = -Dg * rth + Ds * z;  // for Ig: (-rth, z, 0)
            const double a0 = g0 - sv0, aI = gI - sI, aG = gG - sG, b0 = d0 - sv0, bI = dI - sI, bG = dG - sG, rG = -aG;
            // (fid05) the channel and the gate junction sit at the intrinsic nodes, behind the card's Rs and Rd: Rs carries I + Ig, Rd
            // carries I, so the intrinsic vgs = a0 + (aI - RS) I + (aG - RS) Ig and vds = b0 + (bI - RS - RD) I + (bG - RS) Ig
            const double aIc = aI - J201::RS, bIc = bI - J201::RDS, bGc = bG - J201::RS, rGc = rG + J201::RS;
            bool on = gc.was;   // the gate conducted at the last sample: start with its path
            for (int path = 0; path < 2; ++path) {
                double lo = 0, hi = IMAX; Ig = 0;
                if (!on) {
                    const double zE = -aIc, dE = -bIc;   // tickLin's z and dvds: the source's and the drain's slopes against I
                    for (int it = 0; it < 40; ++it) {
                        JK_COUNT(1);
                        double gm, gds; const double vgs = a0 + aIc * I, vds = b0 + bIc * I, f = jxchIdd(vgs, vds, gm, gds) - I;
                        if (f > 0) lo = I; else hi = I;
                        const double df = gm * aIc + gds * bIc - 1;
                        double n = I - f / df; if (!(n >= lo && n <= hi)) n = 0.5 * (lo + hi);
                        const double step = std::abs(n - I); bool fine;
                        if constexpr (J201::SquareLaw) {   // tickLin's provably safe exit (see there), with these slopes
                            const double vov = vgs - J201::Vto;
                            const bool sat = vov > 2 * zE * step && vds - vov > 2 * dE * step;
                            const double curv = 2 * J201::Beta * (zE * zE * (1 + J201::Lambda * vds) + 2 * zE * vov * J201::Lambda * dE);
                            fine = sat && curv * step * step < -2e-17 * df;
                        } else {
                            // (2026-12-24, speed) by the channel's curvature bound, anywhere in the plane: the error left (half of this) is
                            // under 1e-12 A (50 nV at the drain, 140 dB and more under a signal fast enough to leave it), with the step small against the bound's own variation. (The exit for
                            // the saturated region alone never held with the measured card's knee: every sample took two steps)
                            fine = 4 * dE * step < vds && zE * step < 0.01 && J201::curvBoundVds(gm, gds, vds, zE, dE) * step * step < -1e-12 * df * vds;
                        }
                        I = n;
                        if (fine || step < TOL_I || hi - lo < TOL_I) break;
                        if (it == 39) ++unsolved;
                    }
                    // does the gate conduct at this solution? (the clamp's own test, on the open-circuit bias against -aG)
                    const double vb = a0 + aIc * I;
                    if (vb < gc.vOff || J201::ig(vb) * rGc < 1e-9) { gc.was = false; gc.dvs = 0; break; }
                    on = true; continue;
                }
                // (2026-12-24, speed) the channel's current and the junction's voltage by one Newton together, from the extrapolated bias
                // (the loop below, its fallback, solves the junction inside every step of the current): SPICE's junction limiting on the
                // forward step, and a step is final when what it leaves is under 1e-12 A by the channel's curvature bound and under
                // 1e-11 V by the junction's (half the step squared over N VT)
                {
                    const double iG = 1 / rGc, nvt = J201::N * J201::VT, pI = bIc + bGc * aIc * iG, bx = bGc * iG; bool ok = false;
                    double Ij = I, x = cgs.vp - J201::RS * (I + igj), sl = 0;
                    if (x > 0.75) x = 0.75;
                    for (int it = 0; it < 10; ++it) {
                        JK_COUNT(1); JK_COUNT(12);
                        const double igx = (a0 + aIc * Ij - x) * iG, vds = b0 + bIc * Ij + bGc * igx;
                        double gm, gds; const double f1 = jxchIdd(x, vds, gm, gds) - Ij, f2 = J201::igd(x, sl) - igx;
                        const double f1I = gds * pI - 1, f1x = gm - gds * bx, f2I = -aIc * iG, f2x = sl + iG, id_ = 1 / (f1I * f2x - f1x * f2I);
                        double dx = (f1 * f2I - f2 * f1I) * id_, dI = (f2 * f1x - f1 * f2x) * id_;
                        if (dx > 2 * nvt && x + dx > 0.6) { dx = x > 0 ? nvt * std::log(1 + dx / nvt) : nvt * std::log((x + dx) / nvt) - x; dI = -(f1 + f1x * dx) / f1I; }
                        const double dV = pI * dI - bx * dx, adV = std::abs(dV);
                        x += dx; Ij += dI;
                        if (!(Ij >= 0 && Ij <= IMAX && x < 1.5)) break;
                        if (dx * dx < 2e-11 * nvt && 4 * adV < vds && J201::curvBoundVds(gm, gds, vds, dx, dV) < -1e-12 * f1I * vds) { ok = true; break; }
                    }
                    if (ok) { I = Ij; const double drop = a0 + aIc * I - x; Ig = drop * iG; gc.g = x; gc.was = drop >= 1e-9; gc.dvs = sl / (iG + sl); break; }
                }
                double w1 = 1e300, w2 = 1e300;   // the bracket's widths one and two steps ago
                for (int it = 0; it < 60; ++it) {
                    JK_COUNT(1);
                    const double vb = a0 + aIc * I, x = gc(vb, rGc, 0), k = gc.dvs;
                    Ig = (vb - x) / rGc;
                    double gm, gds; const double vds = b0 + bIc * I + bGc * Ig, f = jxchIdd(x, vds, gm, gds) - I;
                    if (f > 0) lo = I; else hi = I;
                    const double df = gm * aIc * (1 - k) + gds * (bIc + bGc * aIc * k / rGc) - 1;
                    // (2026-12-16, ANTRIEB) a step that lands back on an edge of the bracket (an earlier iterate) bisects: with the edges
                    // allowed, Newton went from one edge to the other and back for all 60 iterations when the gate's clamp switched
                    // between them (the Drive stage at Drive 10, all on 10). A converged step is kept as before
                    double n = I - f / df; if (!(std::abs(n - I) < TOL_I && n >= lo && n <= hi) && !(n > lo && n < hi)) n = 0.5 * (lo + hi);
                    // (2026-12-24) two steps that have not halved the bracket, from the eighth on, bisect: across the gate's knee Newton can
                    // jump from edge to edge, a sliver of the bracket a step (Drive near 10, full-scale picks: it ran out of steps volts from
                    // the solution, and the next pass over the charges had to find it)
                    if (it >= 8 && hi - lo > 0.5 * w2 && !(std::abs(n - I) < TOL_I)) n = 0.5 * (lo + hi);
                    w2 = w1; w1 = hi - lo;
                    const bool done = std::abs(n - I) < TOL_I || hi - lo < TOL_I; I = n;
                    if (done) { const double vb2 = a0 + aIc * I, x2 = gc(vb2, rGc, 0); Ig = (vb2 - x2) / rGc; break; }
                    if (it == 59) ++unsolved;
                }
                break;
            }
            vgN = g0 + gI * I + gG * Ig; vsN = sv0 + sI * I + sG * Ig; vdN = d0 + dI * I + dG * Ig;
            const double vgs = vgN - vsN, vgd = vgN - vdN;
            if (cgs.near(vgs) && cgd.near(vgd)) break;
            if (pass == 7) ++unsolved;
            at2(cgs, cgd, vgs, vgd); ++extra; JK_COUNT(2);
        }
        const double vgs = vgN - vsN, vgd = vgN - vdN, iS = cgs.i(vgs), iD = cgd.i(vgd);
        cgs.commit(vgs); cgd.commit(vgd);
        igj = Ig; igate = Ig + iS + iD;
        idPrev2 = idPrev; idPrev = id; id = I; vd = vdN; vs = vsN; src.process(fbC + fbK * vdN, I + Ig + iS);
        return vd;
    }
    // (2026-12-24, speed) two independent stages side by side: tickCap's arithmetic for the sample it nearly always is (the gate open,
    // the channel forward, the charges where they were predicted, Newton done within three steps by tickCap's own error bound). A stage
    // whose sample is not that one leaves its state untouched and goes through tickCap alone, so the result never depends on the pairing
    struct In { double vth, rth, G, J; };
    static inline void tickCap2(JStage& A, const In& a, GateClamp& ga, JStage& B, const In& b, GateClamp& gb) {
#if !JK_LEVEL1 && !JK_EXACT_JFET && !UH20_TUNE
        if (a.G != A.gLast) { A.gLast = a.G; A.igdC = 1 / (1 / A.Rd + a.G); }
        if (b.G != B.gLast) { B.gLast = b.G; B.igdC = 1 / (1 / B.Rd + b.G); }
        const D2 s0 = d2(A.src.injV(A.fbC), B.src.injV(B.fbC)), z = d2(A.src.Zi, B.src.Zi), igd = d2(A.igdC, B.igdC), vth = d2(a.vth, b.vth), rth = d2(a.rth, b.rth), one = d2(1.0);
        const D2 vdk = d2(A.Vdd / A.Rd + a.J, B.Vdd / B.Rd + b.J) * igd, mp = d2(-A.src.Vi_vs * A.fbK, -B.src.Vi_vs * B.fbK);
        const D2 chk = s0 + vth + vdk + mp + d2(A.id, B.id) + d2(A.idPrev, B.idPrev) + d2(A.idPrev2, B.idPrev2) + load2(&A.cgs.qa) + load2(&B.cgs.qa) + load2(&A.cgd.qa) + load2(&B.cgd.qa)
                     + load2(&A.cgs.va) + load2(&B.cgs.va) + load2(&A.cgd.va) + load2(&B.cgd.va) + d2(A.cgs.vc + A.cgd.vc, B.cgs.vc + B.cgd.vc);
        if (!ga.was && !gb.was && fin(chk[0] + chk[1])) {
            predict2(A.cgs, A.cgd); predict2(B.cgs, B.cgd);
            const D2 gS = d2(A.cgs.g, B.cgs.g), hS = d2(A.cgs.h, B.cgs.h), gD = d2(A.cgd.g, B.cgd.g), hD = d2(A.cgd.h, B.cgd.h), nil = d2(0.0);
            const D2 ma = one + rth * (gS + gD), mb = nil - rth * gS, mc = nil - rth * gD, md = nil - z * gS, me = one + z * gS, mf = nil - igd * gD, mg = one + igd * gD;
            const D2 det = ma * me * mg - mb * md * mg - mc * me * mf + mb * mp * mf; const D2 idet = d2(1 / det[0], 1 / det[1]);
            const D2 Gg = me * mg * idet, Gs = nil - mb * mg * idet, Gd = (mb * mp - mc * me) * idet;
            const D2 Sg = (mp * mf - md * mg) * idet, Ss = (ma * mg - mc * mf) * idet, Sd = (mc * md - ma * mp) * idet;
            const D2 Dg = nil - me * mf * idet, Ds = mb * mf * idet, Dd = (ma * me - mb * md) * idet;
            const D2 rg = vth - rth * (hS + hD), rs_ = s0 + z * hS, rd_ = vdk + igd * hD;
            const D2 g0 = Gg * rg + Gs * rs_ + Gd * rd_, sv0 = Sg * rg + Ss * rs_ + Sd * rd_, d0 = Dg * rg + Ds * rs_ + Dd * rd_;
            const D2 gI = Gs * z - Gd * igd, sI = Ss * z - Sd * igd, dI = Ds * z - Dd * igd;
            const D2 a0 = g0 - sv0, b0 = d0 - sv0, aIc = gI - sI - d2(J201::RS), bIc = dI - sI - d2(J201::RDS);
            D2 I = d2(3.0) * (d2(A.id, B.id) - d2(A.idPrev, B.idPrev)) + d2(A.idPrev2, B.idPrev2);
            I = d2(std::clamp(I[0], 0.0, IMAX), std::clamp(I[1], 0.0, IMAX));
            const D2 zE = d2(std::abs(aIc[0]), std::abs(aIc[1])), dE = d2(std::abs(bIc[0]), std::abs(bIc[1]));
            const D2 q0 = zE * zE * d2(2.7 * J201::Beta), q1 = d2(2.2) * zE * dE, q2 = d2(5.0) * dE * dE;
            bool oa = false, ob = false;
            for (int it = 0; it < 3 && !(oa && ob); ++it) {
                D2 i, gm, gds; const D2 vds = b0 + bIc * I;
                if (!J201::fc.eval2(a0 + aIc * I, vds, i, gm, gds)) { oa = ob = false; break; }
                const D2 df = gm * aIc + gds * bIc - one, f = i - I, dn = d2(f[0] / df[0], f[1] / df[1]), s2 = dn * dn;
                I = I - dn;
                const D2 lhs = (q0 * vds + q1 * gm + q2 * gds) * s2, rhs = d2(-1e-12) * df * vds, e1 = d2(16.0) * dE * dE * s2, v2 = vds * vds, e2 = zE * zE * s2;
                oa = lhs[0] < rhs[0] && e1[0] < v2[0] && e2[0] < 1e-4 && I[0] >= 0 && I[0] <= IMAX;
                ob = lhs[1] < rhs[1] && e1[1] < v2[1] && e2[1] < 1e-4 && I[1] >= 0 && I[1] <= IMAX;
            }
            const D2 vb = a0 + aIc * I, vg = g0 + gI * I, vs = sv0 + sI * I, vd = d0 + dI * I, vgs = vg - vs, vgd = vg - vd;
            const D2 iS = gS * vgs + hS, iD = gD * vgd + hD;
            auto commit = [&](JStage& X, GateClamp& gc, int l) {
                gc.dvs = 0; X.cgs.commit(vgs[l]); X.cgd.commit(vgd[l]); ++X.passes; JK_COUNT(0); JK_COUNT(13);
                X.igj = 0; X.igate = iS[l] + iD[l]; X.idPrev2 = X.idPrev; X.idPrev = X.id; X.id = I[l]; X.vd = vd[l]; X.vs = vs[l];
                X.src.process(X.fbC + X.fbK * vd[l], I[l] + iS[l]);
            };
            oa = oa && vb[0] < ga.vOff && A.cgs.near(vgs[0]) && A.cgd.near(vgd[0]); ob = ob && vb[1] < gb.vOff && B.cgs.near(vgs[1]) && B.cgd.near(vgd[1]);
            if (oa) commit(A, ga, 0);
            if (ob) commit(B, gb, 1);
            if (oa && ob) return;
            if (!oa) A.tickCap(a.vth, a.rth, a.G, a.J, ga);
            if (!ob) B.tickCap(b.vth, b.rth, b.G, b.J, gb);
            return;
        }
#endif
        A.tickCap(a.vth, a.rth, a.G, a.J, ga); B.tickCap(b.vth, b.rth, b.G, b.J, gb);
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
        if (!(fin(vth) && fin(G) && fin(J) && fin(s0) && stateFin())) return poison();
        double lo = 0, hi = IMAX, I = std::clamp(id, lo, hi);
        for (int it = 0; it < 60; ++it) {
            const double sv = s0 + z * I, vg = gateClamp(vth, rth, sv);
            double sl; J201::igd(vg - sv, sl); const double kg = sl / (1 / rth + sl);
            double gm, gds; const double vgs = vg - sv, vds = vdk - I * igd - sv, f = jxidd(vgs, vds, gm, gds) - I;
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
        if (!(fin(vg) && fin(G) && fin(J) && fin(s0) && stateFin())) return poison();
        // start: the current extrapolated (quadratic) from the last three samples, inside the bracket
        double lo = 0, hi = IMAX, I = std::clamp(3 * (id - idPrev) + idPrev2, lo, hi);
        const double dvds = igd + z;
        JK_COUNT(0);
        for (int it = 0; it < 40; ++it) {
            JK_COUNT(1);
            double gm, gds; const double sv = s0 + z * I, vgs = vg - sv, vds = vdk - I * igd - sv, f = jxidd(vgs, vds, gm, gds) - I;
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
            auto F = [&](const double* y, double* r) { const double sv = vsFor(y[0]); r[0] = (jxid(vg - sv, y[1] - sv) - y[0]) * 1e4; r[1] = ((Vdd - y[1]) / Rd - y[0] - load(y[1])) * 1e4; };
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
        const double I = solve1([&](double i) { const double sv = vsFor(i), d = vdOf(i); return jxid(vg - sv, d - sv) - i; }, 0.0, imax, id, 1e-14, 1e-11);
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
    int unsolved = 0;                  // passes of tickZdfCap that ran out of steps, and solves that ran out of passes (Engine::unsolved)
    double iinj = 0;   // current injected into the tail node from outside (the UH-20's Sag transconductor): the pair carries less
    void settle() {
        double x[3] = {-0.2, 2.5e-4, 2.5e-4}; const double sc[3] = {1.0, 1e-4, 1e-4};
        auto F = [&](const double* y, double* r) { const double d1 = Vp - Rd * y[1], dd = Vp - Rd * y[2];
            r[0] = (J201::id(-y[0], d1 - y[0]) - y[1]) * 1e4; r[1] = (J201::id(-y[0], dd - y[0]) - y[2]) * 1e4; r[2] = (y[1] + y[2] - (y[0] - Vn) / Rt) * 1e4; };
        newton<3>(F, x, sc, 200); vt = vtPrev = vtPrev2 = x[0]; i1 = x[1]; i2 = x[2]; d2 = d20 = Vp - Rd * i2; d1 = Vp - Rd * i1;
        // (round 7) the junction capacitances at rest (both gates at 0 V: gate 1 returns through 100k, gate 2 through the feedback's 4.7k)
        c1s.rest(-vt); c1d.rest(-d1); c2s.rest(-vt); c2d.rest(-d2); igate1 = igate2 = igj1 = 0; lm.xa = lm.xb = lm.xc = 0;
        i1p = i1pp = i1; i2p = i2pp = i2; d2p = d2pp = d2;
    }
    // (round 7) the junction capacitances: side 1's gate to the tail and to its drain, side 2's the same
    JCap c1s, c1d, c2s, c2d;
    double d1 = 0, igate1 = 0, igate2 = 0, igj1 = 0, i1p = 0, i1pp = 0, i2p = 0, i2pp = 0, d2p = 0, d2pp = 0;   // (and the last samples', for the start)   // drain 1; the currents from gate 1's and gate 2's networks into the gates; gate 1's junction's part
    long cExtra = 0;
    // (2026-12-13) tickZdfCap's bounds and budget: the band (V) its iterates of drain 2 and the LM3886's integrator may leave the range
    // the circuit can reach by (a Newton step may need to pass outside it, the solution never lies there); its re-linearization passes,
    // each of up to 24 iterations (8 passes until 2026-12-13; the 8x-hot burst's hardest samples take about 160 iterations in all). A
    // sample that converged in the old budget from a start inside the range, never leaving the band, solves bit for bit as before
    static constexpr double Y_BAND = 1.0, X_BAND = 1.0;
    static constexpr int PASSES = 32;
    // a pass's steps (2026-12-24: 24 until then): the tail moves half a volt a step at most, and a full-scale hard-edged pick throws gate 1
    // up to 15 V between two inner samples; 24 steps ended some passes on the way there (the later passes finished the solve). From
    // HALF on, half steps: they end a circle, should Newton ever go round in one
    static constexpr int STEPS = 96, HALF = 48;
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
    // smoothly (softRail, knee kr) with the integrator held within SR/W = 19 mV of the output (W = 1/ns: no wind-up), which tops it
    // out 0.817 kr inside the rails, as the netlist's macro (fid05: this said "at the rails"); backward Euler in the pair's
    // Newton (the closed loop's pole is stiff at the sample rate: Euler's L-stability, and its in-band error is under 0.01 dB).
    // Its differential input e = kY d2 + kD1 d1 + c0 - kO vo (round 7b: a difference amplifier between drain 2 and a reference that
    // follows drain 1 below a fraction of a hertz, so the coupling is DC; see the engine); drain 1 carries a linear load i = G1 d1 - J1.
    // lm.macro false: the ideal stage, vo = rail((kY d2 + c0) / kO) (only where kD1 = 0).
    // (2026-12-17, the ngrun singular audit) WL = 2 pi GBW / a0: the part's finite open-loop DC gain, the netlist's leak R = a0 / (2 pi GBW C)
    // across its integrator (x' gains -WL x; aol.py's a0, the sheet's typical); 0 = the old infinite DC gain
    struct LmMacro { bool macro = false; double T = 0, SR = 19e6, GBW = 8e6, W = 1e9, WL = 0, xa = 0, xb = 0, xc = 0; };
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
        const bool mac = lm.macro; const double ta = 2 * 3.14159265358979323846 * lm.GBW / lm.SR, tS = lm.T * lm.SR, tW = lm.T * lm.W, tL = lm.T * lm.WL;
        if (!(finAll(vth1, r1, G, J, fbD, fbS, G1, J1, kD1, c0, lo, hi, Vp, Vn, iinj) && finAll(vt, vtPrev, vtPrev2, i1, i1p, i1pp, i2, i2p, i2pp, d2, d2p, d2pp, d1, lm.xa, lm.xb, lm.xc)
              && finJ(c1s) && finJ(c1d) && finJ(c2s) && finJ(c2d))) {
            vt = vtPrev = vtPrev2 = i1 = i1p = i1pp = i2 = i2p = i2pp = d2 = d2p = d2pp = d1 = igate1 = igate2 = igj1 = lm.xa = lm.xb = lm.xc = kNaN; vo = kNaN; return kNaN;
        }
        predict2(c1s, c1d); predict2(c2s, c2d);
        // the start: every unknown extrapolated (quadratic) from its last three samples, within what the circuit can reach (drain 2
        // between the pair's rails, the integrator between the LM3886's: after a step the extrapolation lands up to three steps past it)
        // (2026-12-13, the latch) The iterates stay in a band around that range (Y_BAND, X_BAND below; the netlist's drain 2 never
        // leaves the pair's rails, and the macro's integrator never gets more than C SR / Gaw = 19 mV past its output): a sample whose
        // gate 1 jumps 15-25 V (an 8x-hot pluck burst at Master 10, the makeup at its +/-13.5 V swing one inner sample to the next)
        // sent them to the output's rail and drain 2 hundreds of volts past the supply, where the 24 iterations ran out; that
        // unconverged state was committed (the junction capacitances' charge, the integrator), the next samples could not converge from
        // it, and drain 2 ran off to -1e17 V with the speaker held at its rail for good (ngspice, the same drive at the pair's coupling:
        // the circuit recovers in 0.5 s)
        double t = std::clamp(3 * (vt - vtPrev) + vtPrev2, Vn, Vp), x1 = std::clamp(3 * (i1 - i1p) + i1pp, 0.0, 4e-3), x2 = std::clamp(3 * (i2 - i2p) + i2pp, 0.0, 4e-3);
        double y = std::clamp(3 * (d2 - d2p) + d2pp, Vn, Vp);
        double xo = std::clamp(3 * (lm.xa - lm.xb) + lm.xc, lo, hi);   // the integrator, extrapolated (quadratic)
        const double yLo = Vn - Y_BAND, yHi = Vp + Y_BAND, xLo = lo - X_BAND, xHi = hi + X_BAND;
        double g1 = 0, dd1 = 0, g2 = 0, ig1 = 0;
        bool conv = false, settled = false;   // settled: the last step under 100x the tolerances (a 2-cycle across gate 1's early-out, below)
        JK_COUNT(3);
        for (int pass = 0; pass < PASSES; ++pass) {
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
            for (int it = 0; it < STEPS; ++it) {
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
                // (fid05) each channel behind the card's Rs and Rd: its intrinsic vgs and vds are less RS and RS + RD times its current
                // (the gate junctions stay referred to the terminals: gate 1's conduction moves them by RS x its microamps)
                const double R1 = J201::chIdd(g1 - t - J201::RS * x1, dd1 - t - J201::RDS * x1, gm1, gds1) - x1;
                double R2 = J201::chIdd(g2 - t - J201::RS * x2, y - t - J201::RDS * x2, gm2, gds2) - x2;
                const double i1s = gS1 * (g1 - t) + hS1, i2s = gS2 * (g2 - t) + hS2, i2d = gD2 * (g2 - y) + hD2;
                const double R3 = x1 + x2 + ig1 + i1s + i2s - (t - Vn) * irt + iinj, R4 = y - A2 + B2 * x2 - B2 * i2d;
                const double R1t = gm1 * (dg1T - 1) + gds1 * (dd1T - 1), R1i = gm1 * dg1I + gds1 * dd1I - 1 - gm1 * J201::RS - gds1 * J201::RDS, R1x = gm1 * dg1X + gds1 * dd1X, R1y = gm1 * dg1Y + gds1 * dd1Y;
                // R2's slope against i2 is -k2 (k2 = 1 + gm2 RS + gds2 (RS + RD)): di2 = (R2 + R2t dt + R2y dy + R2x dx) / k2, so R2 and its
                // other slopes are carried divided by k2
                const double ik2 = 1 / (1 + gm2 * J201::RS + gds2 * J201::RDS);
                const double R2t = (gm2 * (dg2T - 1) - gds2) * ik2, R2y = (gm2 * dg2Y + gds2) * ik2, R2x = gm2 * dg2X * ik2; R2 *= ik2;
                const double R3t = dig1T + gS1 * (dg1T - 1) + gS2 * (dg2T - 1) - irt, R3i = 1 + dig1I + gS1 * dg1I;
                const double R3y = dig1Y + gS1 * dg1Y + gS2 * dg2Y, R3x = dig1X + gS1 * dg1X + gS2 * dg2X;
                const double R4t = -B2 * gD2 * dg2T, R4y = 1 - B2 * gD2 * (dg2Y - 1), R4x = -B2 * gD2 * dg2X;
                // R5 = x - xa - T SR tanh(a e) + T W (x - vo) + T WL x, e = kY y + kD1 d1 + c0 - kO vo
                double R5 = 0, R5t = 0, R5i = 0, R5y = 0, R5x = 1, thA = 0;
                if (mac) {
                    const double th = tanhExact(ta * (kY * y + kD1 * dd1 + c0 - kO * vo)), q = tS * ta * (1 - th * th); thA = std::abs(th);
                    R5 = xo - lm.xa - tS * th + tW * (xo - vo) + tL * xo;
                    R5t = -q * kD1 * dd1T; R5i = -q * kD1 * dd1I; R5y = -q * (kY + kD1 * dd1Y); R5x = 1 - q * (kD1 * dd1X - kO * voX) + tW * (1 - voX) + tL;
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
                // (2026-12-24, speed) every row is linear but the two channels, gate 1's junction, the tanh and the output's knee, so what a
                // Newton step leaves is their curvature times its square: the channels' by J201's bound (under 1e-11 A each), the junction's
                // half its step squared over N VT (under 1e-9 V), the tanh's under tS (|th| + |s|) s^2, s the step of its argument, and the
                // knee's tW s^2 / 2 kr (each under 1e-8 V of the integrator). Such a step, inside every bound the general one below keeps, is
                // final, and the nodes follow it along their slopes
                if (mac) {
                    const double sg1 = dg1T * dt + dg1I * d1, sd1 = dd1T * dt + dd1I * d1, sg2 = dg2T * dt + dg2Y * dy + dg2X * dx, xn = xo + dx, yn = y + dy, tn = t + dt, x1n = x1 + d1, x2n = x2 + d2_;
                    const double a1 = sg1 - dt - J201::RS * d1, b1_ = sd1 - dt - J201::RDS * d1, a2 = sg2 - dt - J201::RS * d2_, b2_ = dy - dt - J201::RDS * d2_, v1 = dd1 - t, v2 = y - t;
                    const double sA = ta * (kY * dy + kD1 * sd1 - kO * voX * dx), aA = std::abs(sA), sj = sg1 - dt;
                    if (std::abs(a1) < 0.01 && std::abs(a2) < 0.01 && 4 * std::abs(b1_) < v1 && 4 * std::abs(b2_) < v2
                        && J201::curvBoundVds(gm1, gds1, v1, a1, b1_) < 1e-11 * v1 && J201::curvBoundVds(gm2, gds2, v2, a2, b2_) < 1e-11 * v2 && tS * (thA + aA) * sA * sA < 1e-8
                        && (k == 0 || sj * sj < 2e-9 * J201::N * J201::VT) && (xo > hi - kr) == (xn > hi - kr) && (xo < lo + kr) == (xn < lo + kr) && (sl == 1 || tW * sl * dx * dx < 2e-8 * kr * R5x)
                        && std::abs(dt) < 0.5 && std::abs(dx) < 2 && tn > Vn && tn < Vp && x1n >= 0 && x1n <= 4e-3 && x2n >= 0 && x2n <= 4e-3 && yn > yLo && yn < yHi && xn > xLo && xn < xHi) {
                        ig1 += dig1T * dt + dig1I * d1; g1 += sg1; dd1 += sd1; g2 += sg2; vo = sl == 1 ? xn : rail(xn, sl);
                        t = tn; x1 = x1n; x2 = x2n; y = yn; xo = xn; zIt += it + 1; conv = true; break;
                    }
                }
                if (!std::isfinite(dt) || !std::isfinite(d1) || !std::isfinite(d2_) || !std::isfinite(dy) || !std::isfinite(dx)) { dt = d1 = d2_ = dy = dx = 0; }
                // (2026-12-24) a channel whose drain is under its source runs backward (a pick throws the gates, and the junctions' charges the
                // drain, volts in one inner sample): its current is negative then, tens of mA at the high rates. Held at 0, the pass could not end
                const bool r1 = dd1 < t, r2 = y < t;
                { const double lim = std::max(std::max(std::abs(dt) / 0.5, std::max(std::abs(dy), std::abs(dx)) / 2.0), std::max(std::abs(d1) / (r1 ? 5e-4 + 0.5 * std::abs(x1) : 5e-4), std::abs(d2_) / (r2 ? 5e-4 + 0.5 * std::abs(x2) : 5e-4))); if (lim > 1) { dt /= lim; d1 /= lim; d2_ /= lim; dy /= lim; dx /= lim; }
                  if (it >= HALF) { dt *= 0.5; d1 *= 0.5; d2_ *= 0.5; dy *= 0.5; dx *= 0.5; } }   // a trust region
                const double tn = std::clamp(t + dt, Vn, Vp), x1n = std::clamp(x1 + d1, r1 ? -1.0 : 0.0, 4e-3), x2n = std::clamp(x2 + d2_, r2 ? -1.0 : 0.0, 4e-3), yn = std::clamp(y + dy, yLo, yHi), xn = std::clamp(xo + dx, xLo, xHi);
                const bool done = std::abs(tn - t) < 1e-7 && std::abs(x1n - x1) < 1e-10 && std::abs(x2n - x2) < 1e-10 && std::abs(dy) < 1e-7 && std::abs(dx) < 1e-7;
                settled = std::abs(tn - t) < 1e-5 && std::abs(x1n - x1) < 1e-8 && std::abs(x2n - x2) < 1e-8 && std::abs(dy) < 1e-5 && std::abs(dx) < 1e-5;
                t = tn; x1 = x1n; x2 = x2n; y = yn; xo = xn;
                if (done) { zIt += it + 1; conv = true; break; }
            }
            if (!conv) { ++unsolved; double k, sl; nodes(t, x1, y, xo, k, sl); }   // converged: the last iteration's nodes, within its last step (1e-7 V)
            // (2026-12-13) done only when this pass converged as well: a pass that ran out of iterations with the charges still near
            // their linearization used to end the solve there, however far from a solution. A pass that ran out settled is accepted, as
            // before: gate 1's clamp at its early-out (GateClamp: under 1 nV of drop it carries no current) puts a step of under 1 nA in
            // the tail's KCL, and Newton can cycle across it a few microvolts wide
            if ((conv || settled) && c1s.near(g1 - t) && c1d.near(g1 - dd1) && c2s.near(g2 - t) && c2d.near(g2 - y)) break;
            if (pass == PASSES - 1) { ++unsolved; t = vt; x1 = i1; x2 = i2; y = d2; xo = lm.xa; double k, sl; nodes(t, x1, y, xo, k, sl); break; }   // no solution: the last sample's stands
            at2(c1s, c1d, g1 - t, g1 - dd1); at2(c2s, c2d, g2 - t, g2 - y); ++cExtra; JK_COUNT(6);
        }
        ++zN; if (!conv) { ++zFail; JK_COUNT(5); }
        const double i1s = c1s.i(g1 - t), i1d = c1d.i(g1 - dd1), i2s = c2s.i(g2 - t), i2d = c2d.i(g2 - y);
        c1s.commit(g1 - t); c1d.commit(g1 - dd1); c2s.commit(g2 - t); c2d.commit(g2 - y);
        igj1 = ig1; igate1 = ig1 + i1s + i1d; igate2 = i2s + i2d;
        vtPrev2 = vtPrev; vtPrev = vt; vt = t; i1pp = i1p; i1p = i1; i1 = x1; i2pp = i2p; i2p = i2; i2 = x2; d2pp = d2p; d2p = d2; d2 = y; d1 = dd1;
        lm.xc = lm.xb; lm.xb = lm.xa; lm.xa = xo;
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
