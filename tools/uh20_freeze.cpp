// TEST ONLY: the amp with everything that remembers the playing held still, for the sanity suite's onset check. The engine is the shipped one,
// untouched: this program reaches its states from outside, and neither the plug-in nor the browser build contains it.
//   uh20_freeze in.f32 out.f32 samplerate picks.txt [mode=normal|freeze|ladder] [key=value ...]
//     picks.txt: one onset per line, "sample period" (both in samples at the host rate); onsets at least 0.4 s apart
//     freeze: around each onset (60 ms before it to 320 ms after) every slow state stands at its own mean from 150 to 300 ms after the onset, as the
//             normal render has it; out.f32 is that render from 20 ms before the onset on, and the normal render between the onsets
//             (a detector's or a control's state is held flat; a capacitor the signal runs through keeps its ripple: it stands at that mean plus what the
//             normal render has there less its own mean over one period around the instant, so a steady note is left as it is)
//     ladder: the same with the states held where they are at each of a row of instants t; prints, per onset and t, the level around t (Hann, 36 ms or
//             four periods) with the states of t less the level with the settled ones: the gain that moved, with the wave the same in both
//     normal: the shipped engine's render, sample by sample
//     burst=N1,N2,PERIOD with mode=freeze: no onsets; every state is held from the start at its mean over samples N1 to N2 of the normal render, a capacitor's ripple kept as above over PERIOD samples
//     states: with burst=N1,N2,P and up=DB: is the list complete? Two engines play the input, one with samples N1 to N2 louder by up. From N2 on every listed state of
//             the second is set to the first's, sample by sample, and every number in the engine object is compared. What the burst moved must be down to 1 % of
//             its first difference 75 to 95 ms after it (a state faster than about 15 ms), or to 1e-5 of its own size (0.0001 dB); one that isn't is a slow state missing from the list, and is printed.
//             drop=NAME leaves a listed state out, to prove that it is found. (The resampling filters' delay lines lie outside the object; they are finite, under 1 ms.)
//   Held: the Drive limiter's detector and control, Sag's detector and the rails it moves, the reservoirs, the source capacitors of Q1, Q2 and Q3, and every
//   coupling and bias capacitor slower than 15 ms (mode=states checks that none is missing). Left alone: filters of the signal itself that are faster (tone
//   stack, shelves, Presence, the speaker, the cabinet's 101 Hz resonance) and the junction capacitances.
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <limits>
#include <memory>
#include <string>
#include <vector>
#define private public
#include "../source/dsp/UH20Engine.h"
#undef private
using Eng = uh20::Engine;
static constexpr size_t FLAT = 6;   // the first six are held flat
template <class F> static void states(Eng& e, F&& f) {   // every held state, by name
    f("limiter detector", e.lenv); f("limiter smoothing", e.lsm); f("limiter control", e.lVc); f("Sag sense", e.isense); f("Sag control", e.dsag); f("Sag rail", e.dsagF);
    f("limiter makeup coupling", e.lcc); f("limiter input", e.lN.st[0]); f("reservoir +", e.vposR); f("reservoir -", e.vnegR);
    f("input coupling", e.rN0.st[0]); f("Volume coupling", e.rN1.st[1]); f("stack middle 205n", e.rN1.st[5]); f("Master coupling", e.rN3.st[0]); f("Drive coupling", e.dN.st[0]);
    f("Q1 source", e.q1.src.st[1]); f("Q2 source", e.q2.src.st[0]); f("Q3 source", e.q3.src.st[0]);
    f("blend clean", e.rf1); f("blend Drive", e.rfd); f("Clip coupling", e.ccin.z1); f("Clip mix coupling", e.cxc.z1);
    f("Q3 inverter", e.c3m); f("Clip summer 68u", e.c3vC2); f("shelf coupling", e.bref); f("shelf gain leg", e.bsg.lp); f("Presence coupling", e.pbk);
    f("pair reference", e.dref.hist); f("pair coupling", e.cpl.st[1]); f("feedback 1.33u", e.fb.st[1]); f("feedback 1.57u", e.fb.st[2]); f("LM3886 leg", e.lmc);
    double x = e.lvP - e.lhv; const double x0 = x; f("limiter makeup leg", x); e.lhv += x0 - x;   // (its slow part: the input less the high-passed one)
}
// numbers that keep an old value and are no states of the circuit: where a clamped gate's solver starts from (its last answer), and the Bright capacitor behind its
// open switch (390 pF on 1 GOhm). mode=states shows how much the output changes when they are carried over: it must be nothing
template <class F> static void notStates(Eng& e, F&& f) {
    for (auto* c : {&e.gc1, &e.gcD, &e.gc2, &e.gc3, &e.gcL}) { f(c->g); f(c->vsL); }
    if (!e.p.bright) f(e.rN1.st[3]);
}
static std::vector<float> rd(const char* n) { std::vector<float> x; FILE* f = std::fopen(n, "rb"); if (!f) std::exit(2); float t; while (std::fread(&t, 4, 1, f) == 1) x.push_back(t); std::fclose(f); return x; }
int main(int argc, char** argv) {
    if (argc < 5) { std::fprintf(stderr, "usage: uh20_freeze in.f32 out.f32 sr picks.txt [mode=normal|freeze|ladder] [k=v ...]\n"); return 1; }
    uh20::Params p; const double sr = std::atof(argv[3]); std::string mode = "freeze", drop; double up = 24; long b1 = -1, b2 = -1, bP = 1;
    const std::vector<std::pair<const char*, double uh20::Params::*>> K = {{"volume", &uh20::Params::volume}, {"treble", &uh20::Params::treble}, {"middle", &uh20::Params::middle}, {"bass", &uh20::Params::bass},
        {"presence", &uh20::Params::presence}, {"clip", &uh20::Params::clip}, {"jubilee", &uh20::Params::clip}, {"sag", &uh20::Params::sag}, {"master", &uh20::Params::master}, {"drive", &uh20::Params::drive}, {"trim", &uh20::Params::trimDb}, {"involts", &uh20::Params::inputVolts}};
    for (int i = 5; i < argc; ++i) {
        const std::string a = argv[i]; const auto q = a.find('='); auto bad = [&] { std::fprintf(stderr, "uh20_freeze: '%s'\n", a.c_str()); std::exit(3); }; if (q == std::string::npos) bad();
        const std::string k = a.substr(0, q), v = a.substr(q + 1); if (k == "mode") { mode = v; if (v != "normal" && v != "freeze" && v != "ladder" && v != "states") bad(); continue; }
        if (k == "drop") { drop = v; continue; }
        if (k == "burst") { if (std::sscanf(v.c_str(), "%ld,%ld,%ld", &b1, &b2, &bP) != 3) bad(); continue; }
        char* end = nullptr; const double d = std::strtod(v.c_str(), &end); if (end == v.c_str() || *end) bad();
        if (k == "up") { up = d; continue; }
        if (k == "bright") p.bright = d > 0.5; else if (k == "shift") p.shift = d > 0.5; else if (k == "output") p.output = (int)d;
        else { bool ok = false; for (auto& m : K) if (k == m.first) { p.*m.second = d; ok = true; } if (!ok) bad(); }
    }
    const std::vector<float> x = rd(argv[1]); const long n = (long)x.size(); std::vector<float> out(x.size());
    struct Pick { long at, P; }; std::vector<Pick> pk; if (b1 < 0) { FILE* f = std::fopen(argv[4], "r"); if (!f) return 2; long a, P; while (std::fscanf(f, "%ld %ld", &a, &P) == 2) pk.push_back({a, std::max(P, 1L)}); std::fclose(f); }
    auto E = std::make_unique<Eng>(); E->setParams(p); E->prepare(sr); std::vector<const char*> nm; states(*E, [&](const char* s, double&) { nm.push_back(s); }); const size_t S = nm.size(); using Row = std::vector<double>;
    auto one = [&](Eng& e, long i) { float v = x[(size_t)i]; e.process(&v, 1); return v; };
    auto hold = [&](Eng& e, const Row& r) { size_t j = 0; states(e, [&](const char*, double& s) { s = r[j++]; }); };
    auto rec = [&](Eng& e, Row& r) { r.resize(S); size_t j = 0; states(e, [&](const char*, double& s) { r[j++] = s; }); };
    // the row to hold at sample s (tr: the normal render's rows from sample a; at: the onset, where the running mean stops from either side) for the target m
    using Rows = std::vector<Row>;
    auto running = [&](const Rows& tr, long at, long P) {   // each state's mean over one period around each sample
        const long N = (long)tr.size(), h = std::max((long)(0.005 * sr), P / 2); Rows c((size_t)N + 1, Row(S, 0.0)), m((size_t)N, Row(S)); for (long s = 0; s < N; ++s) for (size_t j = 0; j < S; ++j) c[(size_t)s + 1][j] = c[(size_t)s][j] + tr[(size_t)s][j];
        for (long s = 0; s < N; ++s) { const long lo = std::max(s < at ? 0L : at, s - h), hi = std::min(s < at ? at : N, s + h + 1); for (size_t j = 0; j < S; ++j) m[(size_t)s][j] = (c[(size_t)hi][j] - c[(size_t)lo][j]) / (hi - lo); }
        return m; };
    auto held = [&](const Row& m, const Row& now, const Row& mid) { Row r(m); for (size_t j = FLAT; j < S; ++j) r[j] += now[j] - mid[j]; return r; };
    int un = 0; auto ms = [&](double t) { return (long)(t * sr / 1000 + 0.5); };
    if (mode == "states") {   // is every slow state on the list? (above)
        if (b1 < 0) { std::fprintf(stderr, "uh20_freeze: mode=states needs burst=\n"); return 3; }
        if (!drop.empty() && std::none_of(nm.begin(), nm.end(), [&](const char* q) { return drop == q; })) { std::fprintf(stderr, "uh20_freeze: no state '%s'\n", drop.c_str()); return 3; }
        auto B = std::make_unique<Eng>(*E), C = std::make_unique<Eng>(*E); double dC = 0, eA = 0; const size_t W = sizeof(Eng) / sizeof(double); std::vector<double> d0(W, 0.0), d1(W, 0.0), big(W, 0.0), u(W), v(W); std::vector<char> gap(W, 0); const double g = std::pow(10.0, up / 20);
        const long early = b2 + ms(5), from = b2 + ms(75), to = std::min(n, b2 + ms(95)); if (to - from < ms(10)) { std::fprintf(stderr, "uh20_freeze: the input ends too soon after the burst\n"); return 3; }
        for (long i = 0; i < to; ++i) {
            if (i >= b2) { Row q; rec(*E, q); size_t j = 0; for (Eng* g_ : {B.get(), C.get()}) { j = 0; states(*g_, [&](const char* k, double& z) { if (drop != k) z = q[j]; ++j; }); }
                std::vector<double> ns; notStates(*E, [&](double& z) { ns.push_back(z); }); j = 0; notStates(*C, [&](double& z) { z = ns[j++]; }); }
            float a = x[(size_t)i], b = i >= b1 && i < b2 ? (float)(a * g) : a; E->process(&a, 1); float c = b; B->process(&b, 1); C->process(&c, 1); out[(size_t)i] = b; if (i >= b2) { dC = std::max(dC, (double)std::abs(b - c)); eA = std::max(eA, (double)std::abs(a)); }
            if (i == b1 - 1) { std::memcpy(u.data(), (const void*)E.get(), W * sizeof(double)); std::memcpy(v.data(), (const void*)B.get(), W * sizeof(double)); for (size_t k = 0; k < W; ++k) gap[k] = std::memcmp(&u[k], &v[k], sizeof(double)) != 0; }   // before the burst both engines are the same: a word that differs is the gap between two members, not a number of the engine
            const bool e0 = i >= b2 && i < early, e1 = i >= from; if ((!e0 && !e1) || i % 4) continue;
            std::memcpy(u.data(), (const void*)E.get(), W * sizeof(double)); std::memcpy(v.data(), (const void*)B.get(), W * sizeof(double)); auto& d = e0 ? d0 : d1;
            for (size_t k = 0; k < W; ++k) { const double p = u[k], q = v[k]; if (!std::isfinite(p) || !std::isfinite(q) || std::abs(p) > 1e15 || std::abs(q) > 1e15) continue; d[k] = std::max(d[k], std::abs(p - q)); big[k] = std::max(big[k], std::max(std::abs(p), std::abs(q))); }
        }
        const char* base = (const char*)E.get(); std::vector<std::pair<long, const char*>> at; states(*E, [&](const char* k, double& z) { if ((const char*)&z >= base && (const char*)&z < base + sizeof(Eng)) at.push_back({(long)((const char*)&z - base) / 8, k}); });
        notStates(*E, [&](double& z) { const size_t k = (size_t)((const char*)&z - base) / 8; d0[k] = 0; });
        size_t seen = 0, slow = 0; std::vector<std::pair<double, size_t>> L; for (size_t k = 0; k < W; ++k) { if (d0[k] <= 1e-6 * big[k] || d0[k] < 1e-15 || gap[k]) continue; ++seen; if (d1[k] > 0.01 * d0[k] && d1[k] > 1e-5 * big[k]) { ++slow; L.push_back({d1[k] / d0[k], k}); } }
        std::sort(L.rbegin(), L.rend()); std::printf("states held %zu%s%s, numbers moved by the burst %zu, still off after 75 ms %zu\n", S - (drop.empty() ? 0 : 1), drop.empty() ? "" : ", left out: ", drop.c_str(), seen, slow); std::printf("not states: carried over they change the output by %.2g of the note\n", dC / eA);
        std::printf("held:"); for (auto* k : nm) if (drop != k) std::printf(" %s;", k); std::printf("\n");
        for (size_t q = 0; q < std::min<size_t>(L.size(), 12); ++q) { const long k = (long)L[q].second; const char* near = "?"; long best = 1L << 40; for (auto& a : at) if (std::labs(a.first - k) < best) { best = std::labs(a.first - k); near = a.second; }
            std::printf("slow %.4f of its first difference, word %ld (%ld from '%s'), %.3g of %.3g\n", L[q].first, k, best, near, d1[(size_t)k], big[(size_t)k]); }
        un = E->unsolved() + B->unsolved();
    } else if (b1 >= 0) {   // the guard's steady note
        auto H = std::make_unique<Eng>(*E); Row m(S, 0.0); Rows tr((size_t)n); for (long i = 0; i < n; ++i) { rec(*E, tr[(size_t)i]); one(*E, i); if (i >= b1 && i < b2) for (size_t j = 0; j < S; ++j) m[j] += tr[(size_t)i][j] / (b2 - b1); }
        const Rows mid = running(tr, 0, bP); for (long i = 0; i < n; ++i) { hold(*H, held(m, tr[(size_t)i], mid[(size_t)i])); out[(size_t)i] = one(*H, i); } un = E->unsolved() + H->unsolved();
    } else {
        long i = 0;
        for (const Pick& q : pk) {
            const long a = std::max(0L, q.at - ms(60)), w = std::max(0L, q.at - ms(20)), z = std::min(n, q.at + ms(320)); if (a < i) { std::fprintf(stderr, "uh20_freeze: onsets too close at %ld\n", q.at); return 3; }
            for (; i < a; ++i) out[(size_t)i] = one(*E, i);
            const auto E0 = std::make_unique<Eng>(*E); Rows tr((size_t)(z - a)); for (; i < z; ++i) { rec(*E, tr[(size_t)(i - a)]); out[(size_t)i] = one(*E, i); }
            if (mode == "normal") continue;
            auto mean = [&](long u, long v) { Row m(S, 0.0); u = std::clamp(u, a, z - 1); v = std::clamp(v, u + 1, z); for (long s = u; s < v; ++s) for (size_t j = 0; j < S; ++j) m[j] += tr[(size_t)(s - a)][j] / (v - u); return m; };
            const Rows mid = running(tr, q.at - a, q.P);
            auto run = [&](const Row& m, long to) { auto H = std::make_unique<Eng>(*E0); std::vector<float> y((size_t)(to - a)); for (long s = a; s < to; ++s) { hold(*H, held(m, tr[(size_t)(s - a)], mid[(size_t)(s - a)])); y[(size_t)(s - a)] = one(*H, s); } un += H->unsolved(); return y; };
            const Row set = mean(q.at + ms(150), q.at + ms(300)); const auto yf = run(set, z);
            if (mode == "freeze") { for (long s = w; s < z; ++s) out[(size_t)s] = yf[(size_t)(s - a)]; continue; }
            const long F = std::max(ms(36), 4 * q.P); auto lev = [&](const std::vector<float>& y, long c) { double e = 0, g = 0; for (long s = -F / 2; s < F / 2; ++s) { const long k = c + s - a; if (k < 0 || k >= (long)y.size()) continue; const double h = 0.5 + 0.5 * std::cos(2 * uh20::kPi * s / F); e += h * y[(size_t)k] * (double)y[(size_t)k]; g += h; } return 10 * std::log10(e / g + 1e-20); };
            for (long t = 4; t < 285; t += t < 24 ? 4 : t < 80 ? 8 : t < 150 ? 14 : 24) {
                const long c = q.at + ms((double)t), h = std::max(ms(1), std::min(q.P / 2, ms((double)t))); const auto y = run(mean(c - h, c + h), std::min(z, c + F / 2 + 1));
                std::printf("%ld %ld %.4f\n", q.at, t, lev(y, c) - lev(yf, c));
            }
            std::fflush(stdout);
        }
        for (; i < n; ++i) out[(size_t)i] = one(*E, i);
        un += E->unsolved();
    }
    FILE* o = std::fopen(argv[2], "wb"); if (!o) return 2; std::fwrite(out.data(), 4, out.size(), o); std::fclose(o); if (un) { std::fprintf(stderr, "uh20_freeze: %d solves ran out of steps\n", un); return 4; } return 0;
}
