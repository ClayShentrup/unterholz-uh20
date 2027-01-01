// uh20_tests — short synthetic signals, each aimed at one property of the UH-20 engine, plus golden input/output pairs.
//   uh20_tests              run everything (exit code 1 on any failure)
//   uh20_tests --update     rewrite tests/golden/*.f32 from the current engine (only when the sound is meant to change)
// SPDX-License-Identifier: AGPL-3.0-or-later
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <array>
#include <tuple>
#include <functional>
#include <limits>
#include <algorithm>
#include <initializer_list>
#define private public   // the tests reach into the circuit
#include "../source/dsp/UH20Engine.h"
#include "../source/dsp/UH20Migrate.h"
#undef private

using namespace uh20;
static int failures = 0;
static void check(bool ok, const char* name, const char* fmt, double value, double limit) {
    std::printf("  %s  %-52s ", ok ? "pass" : "FAIL", name);
    std::printf(fmt, value, limit); std::printf("\n");
    if (!ok) ++failures;
}
static double db(double r) { return 10 * std::log10(r + 1e-300); }

// ---------------------------------------------------------------- signals
static const double FS = 48000;
// a guitar-like part: plucked strings (Karplus-Strong) on E2 A3 E4 B4 E5, deterministic
static std::vector<float> plucks(double seconds, double peak = 0.5) {
    const int n = (int)(seconds * FS); std::vector<double> y(n, 0.0); unsigned r = 12345;
    const double notes[5] = {82.41, 220.0, 329.63, 493.88, 659.26};
    for (int k = 0; k < 5; ++k) {
        const int start = (int)(k * 0.06 * FS), len = (int)std::lround(FS / notes[k]);
        std::vector<double> buf(len); for (auto& b : buf) { r = r * 1664525u + 1013904223u; b = ((r >> 8) / 16777216.0 - 0.5); }
        int p = 0;
        for (int i = start; i < n; ++i) { const int q = (p + 1) % len; const double v = buf[p]; buf[p] = 0.4985 * (buf[p] + buf[q]); p = q; y[i] += v; }
    }
    double m = 0; for (double v : y) m = std::max(m, std::abs(v));
    std::vector<float> out(n); for (int i = 0; i < n; ++i) out[i] = (float)(y[i] / m * peak); return out;
}
static std::vector<float> sine(double f, double dbfs, double seconds) {
    std::vector<float> s((size_t)(seconds * FS)); const double a = std::pow(10.0, dbfs / 20);
    for (size_t i = 0; i < s.size(); ++i) s[i] = (float)(a * std::sin(2 * kPi * f * i / FS)); return s;
}
// (v0.5 final, from Rindu's review) every test starts its engine here: setParams, then prepare, then the applied setting read back.
// A test that set its knobs after prepare without ticking through the glide would run at the defaults and pass for nothing; a
// mismatch is counted and fails the run at the end (one line per distinct failure, so the log stays readable)
static int startMismatches = 0;
static void start(Engine& e, const Params& want) {
    e.setParams(want); e.prepare(FS);
    Params exp = Engine::toCircuit(want);   // the engine holds the circuit's positions (the Drive pot law; Treble and Middle as knobs since 2026-12-13)
    if (!(e.p == exp) && startMismatches++ < 5)
        std::printf("  FAIL  an engine did not start at its setting (drive %.3f / %.3f, volume %.3f / %.3f, clip %.3f / %.3f)\n", e.p.drive, exp.drive, e.p.volume, exp.volume, e.p.clip, exp.clip);
}
struct Out { std::vector<double> L, R; };
static Out render(const Params& p, const std::vector<float>& in, double scale = 1.0) {
    Engine e; start(e, p); Out o; o.L.resize(in.size());
    for (size_t i = 0; i < in.size(); ++i) o.L[i] = e.tick(in[i] * scale);
    o.R = o.L; return o;
}
static double rms(const std::vector<double>& v, size_t a = 0, size_t b = 0) { if (!b) b = v.size(); double s = 0; for (size_t i = a; i < b; ++i) s += v[i] * v[i]; return std::sqrt(s / (double)(b - a)); }
static double residualDb(const std::vector<double>& a, const std::vector<double>& b, double bScale = 1) {
    double e = 0, s = 0; for (size_t i = 0; i < a.size(); ++i) { const double d = a[i] - b[i] * bScale; e += d * d; s += a[i] * a[i]; } return db(e / s);
}
// spectrum helpers: share of the energy (20 Hz - 16 kHz) that is not at a harmonic of f (aliasing, subharmonics, noise),
// or (harm) the energy in the harmonics above f relative to f itself (THD)
static double inharmonicDb(const std::vector<double>& y, size_t from, double f, bool harm = false) {
    const int N = 32768; std::vector<std::complex<double>> X(N);
    for (int i = 0; i < N; ++i) { const double w = 0.42 - 0.5 * std::cos(2 * kPi * i / (N - 1)) + 0.08 * std::cos(4 * kPi * i / (N - 1)); X[i] = y[from + i] * w; }
    for (int i = 1, j = 0; i < N; ++i) { int bit = N >> 1; for (; j & bit; bit >>= 1) j ^= bit; j ^= bit; if (i < j) std::swap(X[i], X[j]); }
    for (int len = 2; len <= N; len <<= 1) {
        const std::complex<double> wl = std::polar(1.0, -2 * kPi / len);
        for (int i = 0; i < N; i += len) { std::complex<double> w = 1; for (int k = 0; k < len / 2; ++k) { const auto u = X[i + k], v = X[i + k + len / 2] * w; X[i + k] = u + v; X[i + k + len / 2] = u - v; w *= wl; } }
    }
    double all = 0, off = 0, fund = 0, over = 0;
    for (int k = 1; k < N / 2; ++k) {
        const double fr = k * FS / N; if (fr < 20 || fr > 16000) continue;
        const double p = std::norm(X[k]); all += p;
        const double h = std::round(fr / f); if (std::abs(fr - h * f) > 6 * FS / N) off += p; else if (h == 1) fund += p; else over += p;
    }
    return harm ? db(over / fund) : db(off / all);
}
static Params P(std::initializer_list<std::pair<const char*, double>> kv) {
    Params p;
    for (auto& [k, v] : kv) {
        const std::string s = k;
        if (s == "volume") p.volume = v; else if (s == "treble") p.treble = Engine::trebleKnobFor(v); else if (s == "middle") p.middle = Engine::middleKnobFor(v); else if (s == "bass") p.bass = v;
        else if (s == "presence") p.presence = v; else if (s == "clip" || s == "jubilee") p.clip = v; else if (s == "sag") p.sag = v; else if (s == "master") p.master = v;
        else if (s == "bright") p.bright = v > 0.5; else if (s == "shift") p.shift = v > 0.5; else if (s == "output") p.output = (int)v;
        else if (s == "drive") p.drive = Engine::driveKnobFor(v);   // (v0.5 final) the tests name the circuit's positions (Drive d, Treble and Middle on
        // the stack pots' own laws); the knob is the inverse of each custom taper
    }
    return p;
}
static Params all10(double drive) { return P({{"drive", drive}, {"volume", 10}, {"treble", 10}, {"middle", 10}, {"bass", 10}, {"presence", 10}, {"clip", 10}, {"sag", 10}, {"master", 10}, {"bright", 1}, {"shift", 1}}); }
static Params all0(double drive) { return P({{"drive", drive}, {"volume", 0}, {"treble", 0}, {"middle", 0}, {"bass", 0}, {"presence", 0}, {"clip", 0}, {"sag", 0}, {"master", 0}}); }

// ---------------------------------------------------------------- golden input/output pairs
// frozen = recorded by an earlier release and never rewritten. v0.5 gave the knobs new laws (smooth level laws for LAUT, SUMME and
// ANTRIEB; audio tapers for HÖHEN, MITTEN and TIEFEN; Presence both ways from 5; TIEF's depth network), so the v0.2.0 / v0.3.0 files,
// recorded at settings that now mean other positions, were rewritten on purpose; what stays frozen is v041_puzzle, v0.4.1 at the
// puzzle remains' settings (Volume 5, Treble 3, Middle 7, Bass 5, Presence 6, Master 6.5, REC), which v0.5 must reproduce at the
// same circuit positions on its own knobs (Volume 5, Treble 5.114, Middle 8.233, Bass 5.124, Presence 5, Master 7.841: the defaults).
static double frozenGain(const Params& p) { return (p.output == 1 ? 2.0 : 0.5) / Engine::VFS; }
struct Golden { const char* name; Params p; double seconds; bool frozen; };
static std::string goldenDir() {
    std::string f = __FILE__; const size_t s = f.find_last_of("/\\"); return (s == std::string::npos ? std::string(".") : f.substr(0, s)) + "/golden/";
}

int main(int argc, char** argv) {
    if (argc == 9 && !std::strcmp(argv[1], "--migrate")) {   // volume treble middle bass presence master trim of a v0.4.x session -> what it loads as (tools/session_migration.py check)
        migrate::Panel p; double* k[] = {&p.volume, &p.treble, &p.middle, &p.bass, &p.presence, &p.master, &p.trim}; for (int i = 0; i < 7; ++i) *k[i] = std::atof(argv[i + 2]);
        p = migrate::panelFrom04(p); std::printf("{\"volume\": %.3f, \"treble\": %.3f, \"middle\": %.3f, \"bass\": %.3f, \"presence\": %.3f, \"master\": %.3f, \"trim\": %.3f}\n", p.volume, p.treble, p.middle, p.bass, p.presence, p.master, p.trim); return 0;
    }
    const bool update = argc > 1 && !std::strcmp(argv[1], "--update");
    const std::vector<Golden> golden = {
        {"rhythm_clean", Params{}, 0.3, false},
        {"rhythm_clip", P({{"clip", 6}, {"sag", 5}}), 0.3, false},
        {"rhythm_pushed", P({{"volume", 9}, {"master", 9}, {"sag", 8}}), 0.3, false},
        {"rhythm_clip_sag0", P({{"clip", 6}}), 0.3, false},
        {"rhythm_pushed_sag0", P({{"volume", 9}, {"master", 9}}), 0.3, false},
        {"rhythm_bright_shift_amp", P({{"bright", 1}, {"shift", 1}, {"output", 1}}), 0.3, false},
        {"drive_edge", P({{"drive", 2}}), 0.3, false},
        {"drive_lead", P({{"drive", 8}, {"clip", 5}, {"sag", 5}}), 0.3, false},
    };
    if (update) {
        for (auto& g : golden) {
            if (g.frozen) continue;
            const Out o = render(g.p, plucks(g.seconds)); std::vector<float> f; for (double v : o.L) f.push_back((float)v);
            FILE* h = std::fopen((goldenDir() + g.name + ".f32").c_str(), "wb"); if (!h) { std::printf("cannot write %s\n", g.name); return 1; }
            std::fwrite(f.data(), 4, f.size(), h); std::fclose(h); std::printf("wrote golden/%s.f32\n", g.name);
        }
        return 0;
    }

    std::printf("golden input/output pairs (plucked strings; any change to the sound shows up here)\n");
    for (auto& g : golden) {
        FILE* h = std::fopen((goldenDir() + g.name + ".f32").c_str(), "rb");
        if (!h) { check(false, g.name, "missing golden file%.0f%.0f", 0, 0); continue; }
        std::vector<float> f; float t; while (std::fread(&t, 4, 1, h) == 1) f.push_back(t); std::fclose(h);
        const Out o = render(g.p, plucks(g.seconds)); double e = 0, s = 0; const double k = g.frozen ? frozenGain(g.p) : 1.0;
        for (size_t i = 0; i < o.L.size() && i < f.size(); ++i) { const double d = o.L[i] - f[i] * k; e += d * d; s += (double)f[i] * k * f[i] * k; }
        if (f.size() != o.L.size()) e = s;
        check(db(e / s) < -100, (std::string("matches golden/") + g.name).c_str(), "%.1f dB (limit %.0f)", db(e / s), -100);
    }

    // (2026-11-29) the v0.4.1 puzzle-mapping checks are gone: we dropped the constraint (the song gets new knob settings for the final plug-in)

    std::printf("a v0.4.x session loads at the settings that sound like it\n");
    {
        using namespace migrate; const Panel d = panelFrom04(Panel{}); Panel b; b.treble = 4; b.presence = 6; b = panelFrom04(b);
        check(std::abs(d.treble - 4.4) < 0.1 && std::abs(d.presence - 5) < 0.1 && std::abs(d.volume - 5) < 0.1 && std::abs(d.master - 7.8) < 0.1, "the old defaults: Treble 4.4, Presence 5", "Treble %.2f, Presence %.2f", d.treble, d.presence);
        check(std::abs(b.treble - 5.7) < 0.15 && std::abs(b.presence - 4.8) < 0.15, "Treble 4 / Presence 6: 5.7 / 4.8", "Treble %.2f, Presence %.2f", b.treble, b.presence);
        double worst = 0;   // every setting maps inside the knobs' travel
        for (int i = 0; i <= 100; ++i) for (int j = 0; j <= 100; ++j) {
            Panel q; q.treble = q.volume = q.bass = i / 10.0; q.presence = q.master = q.middle = j / 10.0; const Panel r = panelFrom04(q);
            for (double v : {r.volume, r.treble, r.middle, r.bass, r.presence, r.master}) worst = std::max(worst, std::max(-v, v - 10.0));
        }
        check(worst <= 0, "every setting lands on the knobs", "%.3f outside (limit %.0f)", worst, 0);
    }

    std::printf("every solver converges: a 1 ppm change at the input moves the output by about -120 dB\n");
    {
        const auto x = plucks(1.0);
        for (auto& [name, p] : std::vector<std::pair<const char*, Params>>{{"rhythm", Params{}}, {"rhythm, clip 10", P({{"clip", 10}})},
                 {"all on 10, drive 0", all10(0)}, {"drive 5", P({{"drive", 5}})}, {"drive 10, clip 8, sag 8", P({{"drive", 10}, {"clip", 8}, {"sag", 8}})}, {"all on 10", all10(10)}}) {
            const Out a = render(p, x), b = render(p, x, 1 + 1e-6);
            check(residualDb(a.L, b.L) < -95, name, "%.1f dB (limit %.0f)", residualDb(a.L, b.L), -95);
        }
    }

    std::printf("hard high notes stay clean: steady sine, share of energy off its harmonics (subharmonics, aliasing)\n");
    for (auto& [name, p, f, lim] : std::vector<std::tuple<const char*, Params, double, double>>{
             {"rhythm, clip 10, 2637 Hz", P({{"clip", 10}}), 2637.0, -55.0},
             {"rhythm, clip 10, 4186 Hz", P({{"clip", 10}}), 4186.0, -50.0},
             {"rhythm, 4186 Hz (aliasing budget)", Params{}, 4186.0, -55.0},
             {"drive 7, 4186 Hz (aliasing budget)", P({{"drive", 7}}), 4186.0, -35.0},
             {"drive 10, clip 8, 2637 Hz", P({{"drive", 10}, {"clip", 8}}), 2637.0, -36.0},
             {"drive 10, clip 8, 4186 Hz", P({{"drive", 10}, {"clip", 8}}), 4186.0, -30.0}}) {
        const Out o = render(p, sine(f, -6, 2.0)); const double v = inharmonicDb(o.L, (size_t)(1.2 * FS), f);
        check(v < lim, name, "%.1f dB (limit %.0f)", v, lim);
    }

    std::printf("exact solvers\n");
    {
        const double VT = 0.02585, ISLED = 0.01 / std::exp(1.8 / (2.0 * VT)); double worst = 0;
        for (double rt : {4700.0, 59700.0 + 220, 59700.0 + 100e3, 59700.0 + 470e3}) for (double vo = -60; vo <= 60; vo += 0.0013) {
            const double nvt = (vo >= 0 ? 2.0 : 4.0) * VT, av = std::abs(vo), k = rt * ISLED;
            const double x = std::min(av + k - nvt * jk::lambertW(std::log(k / nvt) + (av + k) / nvt), av);
            worst = std::max(worst, std::abs(av - x - k * std::expm1(x / nvt)));
        }
        check(worst < 1e-6, "Clip LEDs: KVL error over -60..60 V", "%.2g V (limit %.0g)", worst, 1e-6);
    }
    {   // the analytic solvers the engine runs (JfetKit.h: tickLin, tickFast, GateClamp, DiodeStringSolver) find the same roots as
        // the general ones the reference engine runs, sample after sample, from the same states, over a hard, noisy drive
        unsigned r = 777; auto rnd = [&] { r = r * 1664525u + 1013904223u; return (r >> 8) / 16777216.0 - 0.5; };
        const double fs = 384000; double wStage = 0, wPair = 0, wGate = 0, wLed = 0;
        for (int cfg = 0; cfg < 3; ++cfg) {
            jk::JStage a; a.Vdd = 18; a.Rd = cfg == 0 ? 68e3 : 47e3; a.src.clear();
            if (cfg == 0) { a.src.R(0, 1, 3300); a.src.R(1, -1, 1500); a.src.C(1, -1, 0.68e-6); } else if (cfg == 1) { a.src.R(0, -1, 2200); a.src.C(0, -1, 22e-6); } else a.src.R(0, -1, 1500);
            a.build(fs); a.settle(); jk::JStage b = a; const double G = cfg == 1 ? 1 / 100e3 : 0;
            for (int i = 0; i < 200000; ++i) {   // the gate driven through 10k, clamped as in the engine
                const double vg = jk::gateClamp(2.5 * std::sin(2 * kPi * 330 * i / fs) * (0.5 + rnd()) + 0.3 * rnd(), 10e3, b.vs), J = G * 9 + 1e-5 * rnd();
                const double va = a.tickLin(vg, G, J), vb = b.tick(vg, [&](double v) { return G * v - J; });
                wStage = std::max(wStage, std::abs(va - vb));
            }
        }
        {
            jk::LongTailPair a; a.settle(); jk::LongTailPair b = a; const double G = 1 / 47e3;
            for (int i = 0; i < 200000; ++i) {
                const double g1 = 6 * std::sin(2 * kPi * 220 * i / fs) * (0.5 + rnd()), g2 = 0.5 * rnd(), J = G * a.d20 + 2e-5 * rnd();
                a.iinj = b.iinj = 1e-4 * (0.5 + 0.5 * std::sin(2 * kPi * 3 * i / fs));
                wPair = std::max(wPair, std::abs(a.tickFast(g1, g2, G, J) - b.tick(g1, g2, G, J)));
            }
        }
        {
            jk::GateClamp c; double rth = 1e3;
            for (int i = 0; i < 200000; ++i) {
                if (i % 50000 == 0) { rth = i ? rth * 10 : 1e3; c.vOff = jk::gateOff(rth); }   // 1k .. 1M, the gates' sources here
                const double vs = 0.6 + 0.3 * rnd(), vth = vs + 3 * std::sin(2 * kPi * 500 * i / fs) + 0.2 * rnd();
                wGate = std::max(wGate, std::abs(c(vth, rth, vs) - jk::gateClamp(vth, rth, vs)));
            }
        }
        {
            jk::DiodeStringSolver d; const double VT = jk::VT, IS1 = 0.01 / std::exp(1.8 / (2 * VT)), IS2 = 0.01 / std::exp(3.6 / (4 * VT));
            for (double rt : {4700.0, 6800.0 + 220, 6800.0 + 47e3}) for (int i = 0; i < 100000; ++i) {
                const double voc = 20 * std::sin(2 * kPi * 400 * i / fs) * (0.5 + rnd());
                const double a = d.solve(voc, rt, IS1, 2 * VT, IS2, 4 * VT), b = jk::diodeString(voc, rt, IS1, 2 * VT, IS2, 4 * VT);
                wLed = std::max(wLed, std::abs(a - b) * rt);
            }
        }
        check(wStage < 1e-9, "J201 stage: analytic Newton = general solver", "%.2g V (limit %.0g)", wStage, 1e-9);
        check(wPair < 1e-9, "long-tailed pair: analytic Newton = general solver", "%.2g V (limit %.0g)", wPair, 1e-9);
        check(wGate < 1e-9, "gate clamp: early-out and analytic Newton = general", "%.2g V (limit %.0g)", wGate, 1e-9);
        check(wLed < 1e-9, "Clip LEDs: Newton = Lambert W (current x resistance)", "%.2g V (limit %.0g)", wLed, 1e-9);
    }
    {   // (round 7) the stage with its junction capacitances (tickCap: linearized charges, re-linearized to TOL_V; the gate's clamp and
        // network solved with it) against a general Newton on every node with the exact BDF2 charge law, from the same states, over a
        // hard noisy drive that makes the gate conduct
        unsigned r = 4242; auto rnd = [&] { r = r * 1664525u + 1013904223u; return (r >> 8) / 16777216.0 - 0.5; };
        const double fs = 384000; double worst = 0; long extra = 0, n = 0;
        for (int cfg = 0; cfg < 3; ++cfg) {
            jk::JStage a; a.Vdd = 18; a.Rd = cfg == 0 ? 68e3 : 47e3; a.src.clear();
            if (cfg == 0) { a.src.R(0, 1, 3300); a.src.R(1, -1, 1500); a.src.C(1, -1, 0.68e-6); } else if (cfg == 1) { a.src.R(0, -1, 2200); a.src.C(0, -1, 22e-6); } else a.src.R(0, -1, 1500);
            a.build(fs); a.settle(); jk::GateClamp gc; const double rth = cfg == 0 ? 1e3 : (cfg == 1 ? 50e3 : 100e3); gc.vOff = jk::gateOff(rth);
            const double G = cfg == 1 ? 1 / 100e3 : 0;
            for (int i = 0; i < 100000; ++i) {
                const double vth = 2.5 * std::sin(2 * kPi * 330 * i / fs) * (0.5 + rnd()) + 0.3 * rnd(), J = G * 9 + 1e-5 * rnd();
                // the general solve: unknowns vg, vs, vd, I, Ig; exact charges from the states before this sample. (fid05) As the netlist's
                // J201MX: the channel and the gate junction at the intrinsic nodes, behind Rs (carrying I + Ig) and Rd (carrying I); the
                // junction capacitances at the terminals, as the engine has them
                const double s0 = a.src.injV(0), z = a.src.Zi, qa1 = a.cgs.qa, qb1 = a.cgs.qb, qa2 = a.cgd.qa, qb2 = a.cgd.qb, Rd = a.Rd;
                auto ic = [&](double c0, double v, double qa, double qb) { double c; return (1.5 * c0 * jk::Junction::q(v, c) - 2 * qa + 0.5 * qb) * fs; };
                auto F = [&](const double* x, double* f) {
                    // (the junction's current where it is under 1e-9 V / rth, its reverse leakage included, taken as zero: the clamp's own convention)
                    const double vg = x[0], vs = x[1], vd = x[2], I = x[3], Ig = x[4], vsi = vs + jk::J201::RS * (I + Ig), vdi = vd - jk::J201::RD * I;
                    const double ig0 = jk::J201::ig(vg - vsi), igl = ig0 * (rth + jk::J201::RS) < 1e-9 ? 0 : ig0;
                    const double iS = ic(jk::J201::Cgs0, vg - vs, qa1, qb1), iD = ic(jk::J201::Cgd0, vg - vd, qa2, qb2);
                    f[0] = ((vth - vg) / rth - Ig - iS - iD) * 1e4;
                    f[1] = vs - s0 - z * (I + Ig + iS);
                    f[2] = ((18 - vd) / Rd + iD - I - (G * vd - J)) * 1e4;
                    f[3] = (jk::J201::chId(vg - vsi, vdi - vsi) - I) * 1e4;
                    f[4] = (igl - Ig) * 1e4;
                };
                const double vd = a.tickCap(vth, rth, G, J, gc);
                double x[5] = {vth - rth * a.igate, a.vs, vd, a.id, a.igj}; const double sc[5] = {1, 1, 1, 1e-4, 1e-4};
                jk::newton<5>(F, x, sc, 60, 1e-13, false);
                worst = std::max(worst, std::abs(x[2] - vd));
            }
            extra += a.extra; n += a.passes;
        }
        check(worst < 1e-6, "J201 stage with junction caps: tickCap = general Newton", "%.2g V (limit %.0g)", worst, 1e-6);
        std::printf("        (re-linearizations: %ld in %ld solves)\n", extra, n);
    }

    std::printf("power section\n");
    for (double pres : {0.0, 5.0, 10.0}) for (double mas : {3.0, 10.0}) {   // the feedback loop settles after an impulse at every setting
        Engine e; start(e, P({{"presence", pres}, {"master", mas}, {"output", 1}}));
        const int n = (int)(0.6 * e.FSI); double s1 = 0, s2 = 0; int m = 0;
        for (int i = 0; i < n; ++i) { e.amp(i == 800 ? 0.2 : 0.0); if (i > n / 2) { s1 += e.vout; s2 += e.vout * e.vout; ++m; } }
        const double v = std::sqrt(std::max(s2 / m - s1 * s1 / m / m, 0.0)) + std::abs(s1 / m);
        char nm[80]; std::snprintf(nm, sizeof nm, "loop settles: presence %.0f, master %.0f", pres, mas);
        check(v < 1e-3, nm, "%.2g V (limit %.0g)", v, 1e-3);
    }
    {   // Sag (v0.5, a source impedance on the pair's rails): a hard note at Master 10 browns out by a dB or few at Sag 10, a very soft
        // one barely changes, and once the hard playing stops the supply has recovered
        auto run = [&](double sag, double amp) {
            Engine e; start(e, P({{"volume", 8}, {"master", 10}, {"sag", sag}, {"output", 1}}));
            std::vector<double> y; for (int i = 0; i < (int)(2.5 * FS); ++i) y.push_back(e.tick((i < 1.5 * FS ? amp : 0.003) * std::sin(2 * kPi * 110 * i / FS)));
            return y;
        };
        const auto h0 = run(0, 0.3), h10 = run(10, 0.3), s0 = run(0, 0.003), s10 = run(10, 0.003);
        const size_t a = (size_t)(1.0 * FS), b = (size_t)(1.5 * FS), c = (size_t)(2.2 * FS), d = (size_t)(2.5 * FS);
        const double hard = 20 * std::log10(rms(h10, a, b) / rms(h0, a, b)), soft = 20 * std::log10(rms(s10, a, b) / rms(s0, a, b));
        const double back = 20 * std::log10(rms(h10, c, d) / rms(h0, c, d));
        check(hard < -2.0 && hard > -7.0, "Sag 10 browns out a hard note at Master 10 by 2 to 7 dB", "%.2f dB vs Sag 0", hard, -1.0);
        check(std::abs(soft) < 0.5, "Sag 10 leaves very soft playing alone", "%.2f dB vs Sag 0 (limit %.1f)", std::abs(soft), 0.5);
        check(std::abs(back) < 0.5, "Sag 10: the supply has recovered 0.7 s after the hard playing stops", "%.2f dB vs Sag 0 (limit %.1f)", std::abs(back), 0.5);
    }
    {   // the reservoir model: the droop follows a hard attack within a few milliseconds and recovers in tens of milliseconds once the
        // load goes; the pair's resting output does not move with it (its drain rail falls by Rd / 2 Rt of its tail rail's rise)
        Engine e; start(e, P({{"volume", 8}, {"master", 10}, {"sag", 10}, {"output", 1}}));
        const int n = (int)(1.2 * FS); std::vector<double> d(n); double peak = 0;
        for (int i = 0; i < n; ++i) { e.tick((i < 0.6 * FS ? 0.3 : 0.0) * std::sin(2 * kPi * 110 * i / FS)); d[i] = e.dsag; peak = std::max(peak, e.dsag); }
        int t90 = 0; while (t90 < n && d[t90] < 0.9 * d[(int)(0.5 * FS)]) ++t90;
        const double ms90 = 1e3 * t90 / FS;
        // (round 4) the reservoir gives way through 33k (with the 100k recovery in parallel: 25 ms), 90% in under 70 ms: a 10 ms droop
        // landed mostly inside the pick's first 30 ms and left Sag under the suite's level-matched effect floor at every quarter
        check(ms90 < 70, "Sag droop: 90% of its settled value within 70 ms of a hard note", "%.1f ms (limit %.0f)", ms90, 70);
        // the recovery on its own (the amp's output after a hard stop has a slow settling swing of its own, at Sag 0 too, which the
        // supply rightly follows): a 5 V droop with the amp silent comes back with Rr C
        Engine g; start(g, P({{"sag", 10}, {"output", 1}})); g.dsag = 5; int k = 0;
        while (k < (int)FS && g.dsag > 5 * std::exp(-1.0)) { g.tick(0); ++k; }
        const double tau = 1e3 * k / FS;
        check(tau > 30 && tau < 150, "Sag recovery: the droop's time constant with the amp silent is 30-150 ms", "%.1f ms", tau, 150);
        Engine f; start(f, P({{"volume", 8}, {"master", 10}, {"sag", 10}, {"output", 1}}));
        f.ltp.Vn = -Engine::LTP_V + 4; f.ltp.Vp = Engine::LTP_V - f.sp.kP * 4; const double d0 = f.ltp.d20; f.ltp.settle();
        check(std::abs(f.ltp.d2 - d0) < 0.15, "Sag: the pair's resting output stays put with its rails 4 V down", "%.3f V moved (limit %.2f)", std::abs(f.ltp.d2 - d0), 0.15);
    }
    {   // (v0.5 final, amp-sanity's walks) SUMME out of 0 glides like any other move: the level law is 0 at 0, and a one-pole glide crossed
        // its steep start in a quarter of a millisecond (from 0 the level rose within 1 ms, from 0.3 over 11 ms: +43 dB of HF share). The HF
        // share (above 4 kHz, re the broadband level, 2 ms frames) in the 20 ms after a jump to 7.84 may not exceed the same jump's from 0.3 by 3 dB.
        // (v0.5 final) a move out of silence is judged on the HF level itself, frame by frame (dB re full scale): with
        // the glides' staircase gone (rebuilds every sample) both moves' HF is at the engine's floor, -130 dB, and the share of a frame 28 dB
        // down out of 0 reads that floor 28 dB higher than under a louder frame; a move while playing keeps the share
        struct Hf { double level, share, settledShare; };
        auto hfShare = [&](double m0) {
            Engine e; Params p = P({{"master", m0}, {"output", 1}}); start(e, p);
            Biquad h1, h2; h1.hp2(4000, 0.5412, FS); h2.hp2(4000, 1.3066, FS);
            const int n0 = (int)(0.5 * FS), fl = (int)(0.002 * FS); std::vector<double> hl, sh, lv; double eh = 0, eb = 0; int k = 0;
            for (int i = 0; i < n0 + (int)(0.1 * FS); ++i) {
                if (i == n0) { p.master = 7.8; e.setParams(p); }
                const double y = e.tick(0.1 * std::sin(2 * kPi * 196 * i / FS) + 0.1 * std::sin(2 * kPi * 247 * i / FS)), hy = h2.process(h1.process(y));
                if (i >= n0) { eh += hy * hy; eb += y * y; if (++k == fl) { hl.push_back(db(eh / fl)); sh.push_back(db(eh / (eb + 1e-30))); lv.push_back(db(eb / fl)); eh = eb = 0; k = 0; } }
            }
            // the first 20 ms's frames: the HF level (dB re full scale); the HF share of those within 40 dB of the settled level (as
            // amp-sanity's walk metric); and the settled share (the last 20 ms)
            Hf r{-300, -300, -300}; for (size_t j = 0; j < 10 && j < sh.size(); ++j) { r.level = std::max(r.level, hl[j]); if (lv[j] > lv.back() - 40) r.share = std::max(r.share, sh[j]); }
            for (size_t j = sh.size() - 10; j < sh.size(); ++j) r.settledShare = std::max(r.settledShare, sh[j]);
            return r;
        };
        const Hf s0 = hfShare(0), s3 = hfShare(0.3);
        // out of silence (SUMME 0): the HF level against the move from 0.3; while playing (from 0.3): the HF share against the settled share
        check(s0.level <= s3.level + 3, "SUMME 0 -> 7.8 glides like 0.3 -> 7.8 (HF level)", "%.1f dB over the move from 0.3 (limit %.0f)", s0.level - s3.level, 3);
        check(s3.share <= s3.settledShare + 3, "SUMME 0.3 -> 7.8 adds no HF share while playing", "%.1f dB over the settled share (limit %.0f)", s3.share - s3.settledShare, 3);
    }
    {   // Clip (v0.5, a character knob) takes over the clipping without adding gain: for a soft note far below every knee, Clip 10
        // renders what Clip 0 does (the drive G and its return 1 / G cancel; the hold, its makeup and the jacks' makeup are pure gains: round 10c), at clean and hot settings alike
        for (auto& [nm, base] : std::vector<std::pair<const char*, Params>>{{"clean", Params{}}, {"volume 8", P({{"volume", 8}})}, {"drive 8", P({{"drive", 8}})}}) {
            Params a = base, b = base; a.output = b.output = 1; b.clip = 10;
            Params bi = b; bi.drive = Engine::driveTaper(b.drive);   // the helper reads the circuit's position (setParams applies the pot law)
            const Out oa = render(a, sine(196, -66, 1.2)), ob = render(b, sine(196, -66, 1.2));
            // (C3) the hold is Q3's own series feedback, its lost gain made up by the summer ahead of the bass shelf and MK's x2; the
            // pad no longer moves with Clip, so nothing linear stands between the two but clipSmallSignalGain (1 at Clip 10's drive)
            double e = 0, r = 0; for (size_t i = (size_t)(0.6 * FS); i < oa.L.size(); ++i) { const double d = ob.L[i] / Engine().clipSmallSignalGain(bi) - oa.L[i]; e += d * d; r += oa.L[i] * oa.L[i]; }
            const double res = 10 * std::log10(e / r + 1e-30);
            check(res < -40, (std::string("Clip 10 is gain-neutral for a soft note at ") + nm).c_str(), "%.1f dB residual against Clip 0 (limit -40)", res, -40);
        }
        // ... and at a hot setting the LEDs take the peaks: a hard pick at Drive 8 drives them to their knee (the LED node's negative
        // peak at or past the negative pair's knee, cp.VK: 2.61 V at Rs 4.7k since c0; it was 1.45 V, a single LED's, though the negative
        // side has always been the pair), while at the clean defaults a medium pick leaves them out
        auto ledPeak = [&](Params p, double a) { p.output = 1; Engine e; start(e, p); double pk = 0;
            for (int i = 0; i < (int)(1.2 * FS); ++i) { e.tick(a * std::sin(2 * kPi * 196 * i / FS)); if (i > 0.6 * FS) pk = std::max(pk, -e.ledV); } return pk; };
        const double hot = ledPeak(P({{"drive", 8}, {"clip", 10}}), 0.25), cl = ledPeak(P({{"clip", 10}}), 0.1);
        check(hot > 0.9 * Engine().cp.VK, "Clip 10 at Drive 8: a hard pick reaches the LEDs' knee", "%.2f V at the LED node (knee %.2f V)", hot, Engine().cp.VK);
        check(cl < Engine().cp.VK, "Clip 10 at the clean defaults: a medium pick stays under the LEDs' knee", "%.2f V at the LED node (knee %.2f V)", cl, Engine().cp.VK);
    }
    std::printf("behaviour\n");
    for (int ch = 0; ch < 2; ++ch) for (int which = 0; which < 6; ++which) {
        if (which == 4 && ch == 0) continue;
        Engine e; Params p = P({{"drive", ch ? 6.0 : 0.0}, {"clip", 4}}); start(e, p);
        double prev = 0, normal = 0, atMove = 0;
        for (int i = 0; i < 96000; ++i) {
            if (i == 48123) { if (which == 0) p.treble += 0.2; else if (which == 1) p.clip += 0.3; else if (which == 2) p.master += 0.1; else if (which == 3) p.presence += 0.2; else if (which == 4) p.drive += 0.2; else p.sag += 2; e.setParams(p); }
            const double y = e.tick(0.3 * std::sin(2 * kPi * 110 * i / FS)), st = std::abs(y - prev); prev = y;
            if (i > 24000 && i < 48000) normal = std::max(normal, st); if (i >= 48123 && i < 48200) atMove = std::max(atMove, st);
        }
        const char* kn[6] = {"treble", "clip", "master", "presence", "drive", "sag"};
        check(atMove / normal < 2.5, (std::string(ch ? "drive 6: a " : "drive 0: a ") + kn[which] + " nudge mid-note does not click").c_str(), "%.2fx a normal step (limit %.1f)", atMove / normal, 2.5);
    }
    {   // the Drive switch, moved while a note sounds (0 -> 3 and 3 -> 0): no click, no thump
        for (int dir = 0; dir < 2; ++dir) {
            Engine e; Params p = P({{"drive", dir ? 3.0 : 0.0}}); start(e, p);
            double prev = 0, normal = 0, atMove = 0;
            for (int i = 0; i < 96000; ++i) {
                if (i == 48123) { p.drive = dir ? 0.0 : 3.0; e.setParams(p); }
                const double y = e.tick(0.1 * std::sin(2 * kPi * 220 * i / FS)), st = std::abs(y - prev); prev = y;
                if ((i > 24000 && i < 48000) || i > 72000) normal = std::max(normal, st); if (i >= 48123 && i < 72000) atMove = std::max(atMove, st);
            }
            check(atMove / normal < 1.5, dir ? "switching Drive off mid-note does not click" : "switching Drive on mid-note does not click",
                  "%.2fx the larger steady step before or after (limit %.1f)", atMove / normal, 1.5);
        }
    }
    {   // no blocking: a 0 dBFS strum then a quiet sustained note; in v0.3.0 the Drive stage's gate charged its coupling capacitor and
        // cut the stage off for tens of milliseconds. Every 10 ms frame after the strum must stay within 6 dB of the settled level.
        std::vector<float> x = plucks(0.25, 1.0); x.resize((size_t)(2.0 * FS), 0.f);
        for (size_t i = (size_t)(0.25 * FS); i < x.size(); ++i) x[i] = (float)(0.03 * std::sin(2 * kPi * 196 * i / FS));
        for (double d : {6.0, 8.0, 10.0}) for (int out = 0; out < 2; ++out) {
            const Out o = render(P({{"drive", d}, {"output", out}}), x); const double settled = rms(o.L, (size_t)(1.5 * FS), o.L.size());
            double worst = 0; for (size_t i = (size_t)(0.26 * FS); i + 480 <= o.L.size(); i += 480) worst = std::min(worst, 20 * std::log10(rms(o.L, i, i + 480) / settled));
            char nm[96]; std::snprintf(nm, sizeof nm, "drive %.0f, %s: no dropout after a 0 dBFS strum", d, out ? "AMP" : "REC");
            check(worst > -6, nm, "deepest frame %.1f dB under the settled level (limit %.0f)", worst, -6);
        }
    }
    {   // Drive gives a smooth rise in saturation: harmonic share of a 110 Hz note grows steadily with the knob
        double prev = -1e9; bool mono = true; std::string seq;
        for (double d : {0.0, 1.0, 3.0, 5.0, 7.0, 10.0}) {
            const Out o = render(P({{"drive", d}, {"output", 1}}), sine(110, -30, 2.0)); const double h = inharmonicDb(o.L, (size_t)(1.2 * FS), 110, true);
            mono = mono && h > prev - 0.5; prev = h; char b[32]; std::snprintf(b, sizeof b, "%s%.0f", seq.empty() ? "" : " ", h); seq += b;
        }
        check(mono, ("Drive 0 .. 10 adds harmonics steadily (" + seq + " dB)").c_str(), "%.0f%.0f", 0, 0);
    }
    {
        std::vector<float> burst = plucks(1.0, 4.0); burst.resize((size_t)(4 * FS), 0.f);
        for (int ch = 0; ch < 2; ++ch) for (int hi = 0; hi < 2; ++hi) {
            const Params pp = hi ? all10(ch ? 10 : 0) : all0(ch ? 0.5 : 0); const Out o = render(pp, burst); double peak = 0; bool finite = true;
            for (double v : o.L) { finite = finite && std::isfinite(v); peak = std::max(peak, std::abs(v)); }
            const std::string nm = std::string(hi ? "all on 10" : "all on 0") + (ch ? (hi ? ", drive 10" : ", drive 0.5") : ", drive 0");
            check(finite && peak < 20, (nm + ": 8x-hot input stays finite and bounded").c_str(), "peak %.2f (limit %.0f)", finite ? peak : 1e9, 20);
            const double tail = rms(o.L, (size_t)(3.5 * FS), o.L.size());
            check(tail < 1e-5, (nm + ": silent 2.5 s after the playing stops").c_str(), "rms %.2g (limit %.0g)", tail, 1e-5);
        }
        // (2026-12-13) the same burst next to all on 10, where until then it latched the power section's solver (an unconverged
        // sample left drain 2 hundreds of volts past the supply, and the speaker sat at its rail for good; the netlist recovers):
        // all on 10 itself had passed by luck
        for (int k = 0; k < 5; ++k) {
            Params pp = all10(0); const char* nm = "";
            if (k == 0) { pp.middle = 9.5; nm = "all on 10 but middle 9.5"; }
            else if (k == 1) { pp.presence = 9.5; nm = "all on 10 but presence 9.5"; }
            else if (k == 2) { pp.master = 9.9; nm = "all on 10 but master 9.9"; }
            else if (k == 3) { pp.bright = false; nm = "all on 10 but bright off"; }
            else { pp.volume = 9; pp.master = 8; pp.sag = 0; pp.bright = false; nm = "all on 10 but volume 9, master 8, sag 0, bright off"; }
            const Out o = render(pp, burst); const double tail = rms(o.L, (size_t)(3.5 * FS), o.L.size());
            check(tail < 1e-5, (std::string(nm) + ", drive 0: silent 2.5 s after the 8x-hot burst").c_str(), "rms %.2g (limit %.0g)", tail, 1e-5);
        }
    }

    // (v0.5) the converters' FIR stage under 32 kHz (FirHalfband, as Rindu 2.2.0's): linear phase (symmetric taps), flat to 0.4535 fs,
    // 100 dB from 0.5465 fs, up and down a whole 2M host samples, reported as latency; off (the IIR cascade alone) from 32 kHz up
    {
        FirHalfband f; f.design(100); const int M = f.M, N = 2 * M; double sym = 0;
        for (int k = 0; k < N; ++k) sym = std::max(sym, std::abs(f.h1[(size_t)k] - f.h1[(size_t)(N - 1 - k)]));
        double pass = 0, stop = -400;
        for (int i = 0; i <= 2000; ++i) {
            const double fr = i / 2000.0, w = 2 * kPi * fr / 2;
            double re = 0.5 * std::cos(w * 2 * M), im = -0.5 * std::sin(w * 2 * M);
            for (int k = 0; k < N; ++k) { const int m = 2 * k + 1; re += f.h1[(size_t)k] * std::cos(w * m); im -= f.h1[(size_t)k] * std::sin(w * m); }
            const double g = 20 * std::log10(std::max(1e-30, std::hypot(re, im)));
            if (fr <= 0.4535) pass = std::max(pass, std::abs(g)); else if (fr >= 0.5465) stop = std::max(stop, g);
        }
        check(sym < 1e-15 && pass < 0.001, "converter FIR: linear phase, flat to 0.4535 fs", "%.5f dB passband ripple (limit %.3f)", pass, 0.001);
        check(stop <= -100, "converter FIR: 100 dB from 0.5465 fs", "%.1f dB (limit %.0f)", stop, -100);
        const int n = 800; std::vector<double> x(n), y(n); double err = 0;
        for (int i = 0; i < n; ++i) { const double u = i - 150.0, v = 0.4 * kPi * u; x[i] = 0.4 * (u == 0 ? 1 : std::sin(v) / v) * std::exp(-u * u / 800); }
        for (int i = 0; i < n; ++i) { double a, b; f.up(x[i], a, b); y[i] = f.down(a, b); }
        for (int i = 0; i + 2 * M < n; ++i) err = std::max(err, std::abs(y[i + 2 * M] - x[i]));
        check(err < 1e-5, "converter FIR: up and down = a delay of exactly 2M samples", "%.2g max error (limit %.0e)", err, 1e-5);
        int bad = 0;
        for (double rate : {8000.0, 11025.0, 16000.0, 22050.0, 32000.0, 44100.0, 48000.0, 96000.0}) {
            Engine e; e.setParams(Params{}); e.prepare(rate);
            if (e.latencySamples() != (rate < Engine::kFirBelow ? 2 * M : 0) || e.firOn != (rate < Engine::kFirBelow)) ++bad;
        }
        check(bad == 0, "latency: the FIR stage's 2M host samples under 32 kHz, 0 above", "%.0f rate(s) wrong (limit %.0f)", bad, 0);
    }
    // (2026-12-24) every solve finds its solution within its steps, the hardest input included: plucked strings at full scale, no attack.
    // Until then the pair's passes ran out on the way (all at 10) and the Drive stage's Newton jumped from edge to edge of its bracket
    {
        const std::vector<float> x = plucks(1.0, 1.0); int pair = 0, stage = 0;
        const Params ps[2] = {P({{"volume", 10}, {"treble", 10}, {"middle", 10}, {"bass", 10}, {"presence", 10}, {"master", 10}, {"sag", 10}, {"clip", 10}, {"drive", 10}}),
                              P({{"volume", 9}, {"treble", 10}, {"middle", 0.4}, {"bass", 7}, {"presence", 10}, {"master", 7.5}, {"sag", 1.6}, {"clip", 1.4}, {"bright", 1}, {"shift", 1}})};
        for (const Params& p : ps) { Engine e; start(e, p); for (float v : x) e.tick(v); pair += e.unsolved(); }
        { Engine e; e.setParams(ps[1]); e.prepare(192000); for (size_t i = 0; i < 9600; ++i) e.tick(x[i]); pair += e.unsolved(); }   // (the charges move a drain furthest there)
        for (int k = 0; k < 12; ++k) {   // (each a single solve in a few thousand samples: a dozen settings)
            Engine e; start(e, P({{"drive", 10}, {"volume", 1 + 0.8 * k}, {"treble", k * 7 % 11}, {"bright", k & 1}, {"shift", (k >> 1) & 1}}));
            for (size_t i = 0; i < 14400; ++i) e.tick(x[i]); stage += e.unsolved();
        }
        check(pair == 0, "full-scale picks: the pair's solves end within their steps", "%.0f ran out (limit %.0f)", pair, 0);
        check(stage == 0, "full-scale picks, Drive 10: every solve ends within its steps", "%.0f ran out (limit %.0f)", stage, 0);
    }
    check(startMismatches == 0, "every test's engine started at its setting", "%.0f mismatches (limit %.0f)", startMismatches, 0);
    std::printf(failures ? "\n%d FAILED\n" : "\nall passed\n", failures);
    {   // (v0.5 final, NaN poisoning: the audit after Rindu) a NaN poked into any solver's state or input reaches the output,
        // trips the divergence guard (counted in guardTrips), and the engine recovers: before, the bracketed solvers' bisection turned a
        // NaN into a finite answer, and a poisoned stage played on finite and silent with no trip
        const double NaN = std::numeric_limits<double>::quiet_NaN();
        const std::vector<float> x = plucks(1.6);
        const Params p = P({{"drive", 5}, {"clip", 5}, {"sag", 5}, {"presence", 7}, {"bass", 7}});
        const int N = (int)x.size(), K = (int)(0.4 * FS);
        auto run = [&](std::function<void(Engine&)> poke, std::vector<double>& y) { Engine e; start(e, p); y.assign(N, 0); int t0 = 0;
            for (int i = 0; i < N; ++i) { if (i == K) { t0 = e.guardTrips(); poke(e); } y[i] = e.tick(x[i]); } return e.guardTrips() - t0; };
        std::vector<double> y0; run([](Engine&) {}, y0);
        const std::vector<std::pair<const char*, std::function<void(Engine&)>>> pokes = {
            {"Q1's current", [&](Engine& e) { e.q1.id = NaN; }}, {"Q2's source network", [&](Engine& e) { e.q2.src.st[0] = NaN; }},
            {"the Drive stage's current", [&](Engine& e) { e.qd.id = NaN; }}, {"Q3's junction", [&](Engine& e) { e.q3.cgs.va = NaN; }},
            {"the pair's tail", [&](Engine& e) { e.ltp.vt = NaN; }}, {"the loop amplifier's integrator", [&](Engine& e) { e.ltp.lm.xa = NaN; }},
            {"the stack's network", [&](Engine& e) { e.rN1.st[0] = NaN; }}, {"the limiter's node", [&](Engine& e) { e.lv = NaN; }},
            {"Sag's droop", [&](Engine& e) { e.dsag = NaN; }}, {"Sag's droop at the pair", [&](Engine& e) { e.dsagF = NaN; }}, {"Clip's bias", [&](Engine& e) { e.cbias = NaN; }},
            {"the input gain", [&](Engine& e) { e.ivs = NaN; }}, {"the output gain", [&](Engine& e) { e.gcur = NaN; }},
            {"the LM3886's integrator", [&](Engine& e) { e.lmx = NaN; }}, {"the LM3886's DC block", [&](Engine& e) { e.lmc = NaN; }}, {"the LM3886's noise-gain capacitor", [&](Engine& e) { e.lmn = NaN; }}, {"Q2's trimmer node", [&](Engine& e) { e.vt2 = NaN; }}, {"Q3's trimmer node", [&](Engine& e) { e.vt3 = NaN; }}, {"a preamp supply filter", [&](Engine& e) { e.dp1 = NaN; }}, {"the pair's supply filter", [&](Engine& e) { e.dpp = NaN; }},
            {"the Sallen-Key", [&](Engine& e) { e.sks1 = NaN; }},
            {"the reference", [&](Engine& e) { e.dref.hist = NaN; }}, {"Clip's drain reference", [&](Engine& e) { e.c3m = NaN; }}, {"the summer's capacitor", [&](Engine& e) { e.c3vC2 = NaN; }}};
        double worst = -300; int silent = 0, nonfinite = 0;
        for (auto& [name, f] : pokes) {
            std::vector<double> y; const int tr = run(f, y);
            for (double v : y) if (!std::isfinite(v)) ++nonfinite;
            double d = 0, r = 0; for (int i = N - (int)(0.3 * FS); i < N; ++i) { d += (y[i] - y0[i]) * (y[i] - y0[i]); r += y0[i] * y0[i]; }
            if (tr < 1) { ++silent; std::printf("    no guard trip after poking %s\n", name); }
            worst = std::max(worst, db(d / r));
        }
        check(silent == 0, "NaN in any state reaches the guard (counted)", "%.0f state(s) did not (limit %.0f)", silent, 0);
        check(nonfinite == 0, "NaN in any state never reaches the host", "%.0f non-finite output samples (limit %.0f)", nonfinite, 0);
        check(worst < -30, "the engine recovers from a NaN within a second", "%.1f dB residual 0.9-1.2 s after (limit %.0f)", worst, -30);
    }
    // a network's voltage read ahead of its step (injV, outV: what a stage's solver works from) counts every state: K = 1 .. KMAX capacitors in a ladder, the
    // output read ahead against the step's own (2026-12-26: a seventh state, added to run(), was missing from dot(), and Q2 was solved without one capacitor's charge)
    {
        using Net = jk::Network<9>; double worst = -300;
        for (int k = 1; k <= Net::KMAX; ++k) {
            Net n; n.rs = 1e3; n.inj = 1;
            for (int i = 0; i < 8; ++i) n.R(i, i + 1, 1e3 * (i + 1));
            n.R(8, -1, 1e5); for (int i = 0; i < k; ++i) n.C(8 - i, -1, 1e-9 * (i + 1));
            n.out = 8; n.build(FS);
            double e = 0, r = 0;
            for (int i = 0; i < 2000; ++i) { const double v = std::sin(0.3 * i), c = 1e-5 * std::cos(0.11 * i), ahead = n.outV(v, c), y = n.process(v, c); e += (ahead - y) * (ahead - y); r += y * y; }
            worst = std::max(worst, db(e / r));
        }
        check(worst < -200, "a network read ahead of its step counts every state", "%.1f dB off the step's own output (limit %.0f)", worst, -200);
    }
    // the slow parts behind the stages (2026-12-26): the 100 ohm + 220 uF supply filters and the trimmers' nodes the gates of Q2 and Q3 return to. At rest every filter
    // drops its own stage's current x 100 ohm; driven hard, Q3's gate charges its trimmer's 100 uF, which comes back with 2.42k x 100 uF = 0.24 s once the coupling capacitor has settled
    {
        static uh20::Engine e; uh20::Params p; p.volume = 10; p.drive = 10; p.master = 10; e.setParams(p); e.prepare(48000);
        const double rest = std::max({std::abs(18 - e.q1.Vdd - 100 * e.iDd1()), std::abs(18 - e.q2.Vdd - 100 * (e.q2.Vdd - e.q2.vd) / e.q2.Rd), std::abs(18 - e.q3.Vdd - 100 * (e.q3.Vdd - e.q3.vd) / e.q3.Rd)});
        check(rest < 1e-6 && e.dp1 > 0.03, "each preamp supply rests at what its filter leaves it", "%.1e V off (limit %.0e)", rest, 1e-6);
        const int n = (int)(0.1 * e.FSI); for (int i = 0; i < n; ++i) e.amp(0.8 * std::sin(2 * uh20::kPi * 196 * i / e.FSI));
        const double hard = e.vt3; for (int i = 0; i < (int)(0.2 * e.FSI); ++i) e.amp(0);      // first the coupling capacitor gives its charge back through the pad, the other way: 0.33 mV down becomes 0.27 up. After 0.2 s the node is alone
        const double v0 = e.vt3; for (int i = 0; i < (int)(0.2417 * e.FSI); ++i) e.amp(0);
        check(hard < -1e-4 && v0 > 3e-5 && std::abs(e.vt3 / v0 - std::exp(-1.0)) < 0.05, "Q3's trimmer node charges with a hard note and lets go in 0.24 s", "%.3f of its charge left after one time constant (e^-1 = %.3f)", e.vt3 / v0, std::exp(-1.0));
    }
    // (v0.6) HALL analog spring reverb (Accutronics 9EB3C1B): dry bypass parity, monotonic spring tail, click-free 0 <-> 10 glides,
    // multi-rate stability (8 kHz - 192 kHz), and NaN-poisoning guard recovery
    std::printf("HALL spring reverb\n");
    {
        const auto burst = [&] {
            std::vector<float> s((size_t)(2.2 * FS), 0.f);
            auto pl = plucks(0.35, 0.35);
            for (size_t i = 0; i < pl.size(); ++i) s[i] = pl[i];
            return s;
        }();
        Params p0;
        const Out o0 = render(p0, burst);
        double prevTail = 0.0;
        bool monoOk = true;
        double tail5 = 0.0, tail10 = 0.0, late10 = 0.0;
        for (double h : {2.5, 5.0, 7.5, 10.0}) {
            Params ph = p0; ph.reverb = h;
            const Out oh = render(ph, burst);
            const double t = rms(oh.L, (size_t)(0.6 * FS), (size_t)(1.1 * FS));
            if (!(t > prevTail * 1.25)) monoOk = false;
            prevTail = t;
            if (h == 5.0) tail5 = t;
            if (h == 10.0) { tail10 = t; late10 = rms(oh.L, (size_t)(1.6 * FS), (size_t)(2.1 * FS)); }
        }
        const double tail0 = rms(o0.L, (size_t)(0.6 * FS), (size_t)(1.1 * FS));
        check(monoOk && db((tail5 * tail5) / (tail0 * tail0 + 1e-30)) > 20.0 && db((late10 * late10) / (tail10 * tail10 + 1e-30)) < -10.0,
              "HALL 2.5..10 adds monotonic decaying spring tail", "tail10=%.1f dBFS, 1s decay=%.1f dB", db(tail10 * tail10), db((late10 * late10) / (tail10 * tail10 + 1e-30)));

        // click-free 0 -> 0.1, 0 -> 10, 10 -> 0 in silence and on 440 Hz tone
        auto glidePeakSil = [&](double a, double b) {
            auto ep = std::make_unique<Engine>(); auto& e = *ep; Params p; p.reverb = a; start(e, p);
            double pk = 0.0;
            for (int i = 0; i < (int)(0.4 * FS); ++i) {
                if (i == (int)(0.1 * FS)) { p.reverb = b; e.setParams(p); }
                const double y = e.tick(0.0);
                if (i >= (int)(0.09 * FS)) pk = std::max(pk, std::abs(y));
            }
            return pk;
        };
        const double silPk = std::max({glidePeakSil(0.0, 0.1), glidePeakSil(0.0, 10.0), glidePeakSil(10.0, 0.0)});
        check(silPk < 1e-6, "HALL 0 <-> 10 glides silently in silence", "%.1e peak (limit %.0e)", silPk, 1e-6);

        auto glideD2Tone = [&](double a, double b) {
            auto ep = std::make_unique<Engine>(); auto& e = *ep; Params p; p.reverb = a; start(e, p);
            const auto s = sine(440.0, -16.0, 0.6);
            std::vector<double> y(s.size());
            for (size_t i = 0; i < s.size(); ++i) {
                if (i == (size_t)(0.3 * FS)) { p.reverb = b; e.setParams(p); }
                y[i] = e.tick(s[i]);
            }
            double base = 0.0, move = 0.0;
            for (size_t i = (size_t)(0.15 * FS); i < (size_t)(0.29 * FS); ++i) base = std::max(base, std::abs(y[i] - 2 * y[i - 1] + y[i - 2]));
            for (size_t i = (size_t)(0.295 * FS); i < (size_t)(0.35 * FS); ++i) move = std::max(move, std::abs(y[i] - 2 * y[i - 1] + y[i - 2]));
            return move / std::max(base, 1e-12);
        };
        const double toneRatio = std::max({glideD2Tone(0.0, 0.1), glideD2Tone(0.0, 10.0), glideD2Tone(10.0, 0.0)});
        check(toneRatio < 2.0, "HALL 0 <-> 10 glides click-free on a ringing tone", "%.2fx step (limit %.1f)", toneRatio, 2.0);

        // multi-rate stability & finite tail across 8 kHz - 192 kHz
        int badRates = 0;
        for (double r : {8000.0, 16000.0, 22050.0, 32000.0, 44100.0, 48000.0, 88200.0, 96000.0, 192000.0}) {
            auto ep = std::make_unique<Engine>(); auto& e = *ep; Params p; p.reverb = 7.0; e.setParams(p); e.prepare(r);
            double tailE = 0.0; int tailN = 0; bool ok = true;
            const int N = (int)(0.45 * r), endBurst = (int)(0.12 * r), tStart = (int)(0.22 * r);
            for (int i = 0; i < N; ++i) {
                const double x = i < endBurst ? 0.2 * std::sin(2 * kPi * 220.0 * i / r) : 0.0;
                const double y = e.tick(x);
                if (!std::isfinite(y)) ok = false;
                if (i >= tStart) { tailE += y * y; ++tailN; }
            }
            if (!ok || e.guardTrips() != 0 || std::sqrt(tailE / std::max(1, tailN)) < 1e-3) ++badRates;
        }
        check(badRates == 0, "HALL stays finite with spring tail across 8-192 kHz", "%.0f rate(s) failed (limit %.0f)", badRates, 0);

        // NaN poisoning inside springRev triggers guard and recovers cleanly
        {
            const double NaN = std::numeric_limits<double>::quiet_NaN();
            auto ep = std::make_unique<Engine>(); auto& e = *ep; Params p; p.reverb = 6.0; start(e, p);
            const auto x = plucks(0.8);
            int trips = 0, nonfin = 0;
            for (size_t i = 0; i < x.size(); ++i) {
                if (i == (size_t)(0.2 * FS)) { trips = e.guardTrips(); e.springRev.crvVc_ = NaN; }
                const double y = e.tick(x[i]);
                if (!std::isfinite(y)) ++nonfin;
            }
            check((e.guardTrips() - trips) >= 1 && nonfin == 0, "HALL NaN state triggers guard and stays finite", "%.0f trip(s), %.0f non-finite", (double)(e.guardTrips() - trips), (double)nonfin);
        }
    }
    return failures ? 1 : 0;
}
