// Offline test harness: uh20_cli in.f32 out.f32 samplerate key=value ...  (raw float32 mono in/out)
//   key@seconds=value  moves a knob while rendering, as a host's automation does: the renderer runs in 64-sample blocks and
//                      sets the parameters at the start of the first block at or after that time (the plug-in sets them once per
//                      host block, with no smoothing)
//   smooth=0           bypasses every parameter smoother (knob glides, switch fades, Clip's gang ramps): amp-sanity's knob_snap
//   led_sym=1|2        TEST ONLY: Clip's LED string made symmetric (1: one LED each way, kept through c0 for clip_wide's continuity; 2: the LED pair each way), the sanity suite's
//                      counterfactual for the even-order step; the plug-in has no such setting
//   clip_cap=DB        TEST ONLY: the LEDs' drive offset at Clip 10 over the drive law (dB) in place of the shipped one (the sanity
//                      suite's clip_ceiling: Clip's hold-legal ceiling)
//   clip_sym=1         TEST ONLY: a point-symmetric clipper (the positive string each way and the LEDs' bias at 0 V), the counterfactual the
//                      suite compares Clip's even-order share against
//   limiter=1          TEST ONLY: prints the Drive limiter's largest gain reduction over the render (limiter_gr_db, read every 64 samples) and the
//                      share of the signal that comes through it (memory_check.py)
//   inputs=2           the input file is two channels interleaved (L R), taken as the plug-in takes them (L)
//   an unknown name, a malformed value or an argument without '=' exits with status 3 (a typo'd knob never renders the default)
//   uh20_cli --presets prints the plug-in's factory presets as JSON (it has none: one amp, one voice, named by its knobs)
#include "../source/dsp/UH20Engine.h"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <limits>
#include <vector>
static bool setKnob(uh20::Params& p, const std::string& k, double v) {
    if (k == "volume") p.volume = v; else if (k == "treble") p.treble = v; else if (k == "middle") p.middle = v; else if (k == "bass") p.bass = v;
    else if (k == "presence") p.presence = v; else if (k == "clip" || k == "jubilee") p.clip = v; else if (k == "sag") p.sag = v; else if (k == "reverb" || k == "hall") p.reverb = v; else if (k == "master") p.master = v;
    else if (k == "bright") p.bright = v > 0.5; else if (k == "shift") p.shift = v > 0.5; else if (k == "output") p.output = (int)v;
    else if (k == "trim") p.trimDb = v; else if (k == "drive") p.drive = v; else if (k == "involts") p.inputVolts = v;
    else return false;
    return true;
}
int main(int argc, char** argv) {
    if (argc == 2 && !std::strcmp(argv[1], "--presets")) { std::printf("[]\n"); return 0; }
    if (argc < 4) { std::fprintf(stderr, "usage: uh20_cli in.f32 out.f32 sr [k=v...] [k@seconds=v...] [block=N] | uh20_cli --presets\n"); return 1; }
    uh20::Params p; double sr = std::atof(argv[3]); int inputs = 1; long block = 0; bool snap = false, readLim = false; double limGr = 0; int ledSym = 0; bool clipSym = false, clipStrings = true; double clipCap = std::numeric_limits<double>::quiet_NaN();
    struct Move { long at; std::string k; double v; };
    std::vector<Move> moves;
    std::string applied;   // (2026-12-14) every setting as applied, echoed to stderr: a driver can check it got what it asked for
    for (int i = 4; i < argc; ++i) {
        std::string a = argv[i]; auto e = a.find('=');
        auto bad = [&](const char* why) { std::fprintf(stderr, "uh20_cli: %s: '%s'\n", why, a.c_str()); std::exit(3); };
        if (e == std::string::npos || e == 0) bad("not name=value");
        std::string k = a.substr(0, e); char* end = nullptr; const double v = std::strtod(a.c_str() + e + 1, &end);
        if (end == a.c_str() + e + 1 || *end != 0) bad("not a number");
        const auto at = k.find('@');
        if (at != std::string::npos) {
            uh20::Params probe; char* te = nullptr; const double ts = std::strtod(k.c_str() + at + 1, &te);
            if (te == k.c_str() + at + 1 || *te != 0 || !setKnob(probe, k.substr(0, at), v)) bad("unknown knob or time in a move");
            moves.push_back({(long)(ts * sr + 0.5), k.substr(0, at), v}); continue;
        }
        if (k == "inputs") { inputs = (int)v; applied += " inputs=" + std::to_string(inputs); continue; }
        if (k == "limiter") { readLim = v > 0.5; if (readLim && block == 0) block = 64; continue; }
        if (k == "smooth") { snap = v < 0.5; applied += snap ? " smooth=0" : " smooth=1"; continue; }   // smooth=0: every parameter smoother bypassed (amp-sanity's knob_snap)
        if (k == "block") { block = std::max(1L, (long)v); applied += " block=" + std::to_string(block); continue; }
        if (k == "clip_cap") { if (!(v > -40 && v < 40)) bad("clip_cap is a drive offset in dB, -40..40"); clipCap = v; continue; }   // TEST ONLY: Clip's ceiling
        if (k == "clip_sym") { if (v != 0 && v != 1) bad("clip_sym is 0 or 1"); clipSym = v == 1; continue; }   // TEST ONLY: a point-symmetric clipper
        if (k == "clip_strings") { if (v != 0 && v != 1) bad("clip_strings is 0 or 1"); clipStrings = v == 1; continue; }   // TEST ONLY: 0 = Clip's diode strings lifted out (the suite's strings-idle gate)
        if (k == "led_sym") { if (v != 0 && v != 1 && v != 2) bad("led_sym is 0, 1 or 2"); ledSym = (int)v; continue; }   // TEST ONLY: symmetric LED strings   // N-sample blocks, setParams before each (as processBlock does)
        if (!setKnob(p, k, v)) bad("unknown argument");
        char buf[96]; std::snprintf(buf, sizeof buf, " %s=%.9g", k.c_str(), v); applied += buf;
    }
    // (2026-12-14, the guard) a knob argument that is not exactly name=number already stops the run above (exit 3: in zsh an
    // unquoted variable holding several settings arrives as ONE argument, 'volume=5 treble=4.4', and strtod alone would apply 5 and
    // drop the rest); here the run records what it applied (moves included) so a driving script can assert it
    for (const auto& m : moves) { char buf[128]; std::snprintf(buf, sizeof buf, " %s@%.9g=%.9g", m.k.c_str(), m.at / sr, m.v); applied += buf; }
    std::fprintf(stderr, "uh20_cli applied:%s\n", applied.c_str());
    std::stable_sort(moves.begin(), moves.end(), [](const Move& a, const Move& b) { return a.at < b.at; });
    FILE* f = std::fopen(argv[1], "rb"); if (!f) return 2;
    std::vector<float> x; float t; while (std::fread(&t, 4, 1, f) == 1) x.push_back(t); std::fclose(f);
    if (inputs == 2) {   // interleaved L R, taken as the plug-in takes a stereo input: its first channel
        std::vector<float> l(x.size() / 2); for (size_t i = 0; i < l.size(); ++i) l[i] = x[2 * i]; x.swap(l);
    }
    uh20::Engine eng; eng.setSnapSmoothing(snap); eng.setLedSymmetricForTest(ledSym); if (clipSym) eng.setClipSymmetricForTest(true); eng.setClipCapForTest(clipCap); if (!clipStrings) eng.setClipStringsForTest(false); eng.setParams(p); eng.prepare(sr);
    if (moves.empty() && block == 0) eng.process(x.data(), (int)x.size());
    else {   // moves land at the first block at or after their time
        const long B = block > 0 ? block : 64, n = (long)x.size(); size_t m = 0;
        for (long s = 0; s < n; s += B) {
            bool moved = false;
            while (m < moves.size() && moves[m].at <= s) { setKnob(p, moves[m].k, moves[m].v); ++m; moved = true; }
            if (moved || block > 0) eng.setParams(p);
            eng.process(x.data() + s, (int)std::min(B, n - s));
            if (readLim) limGr = std::max(limGr, eng.limiterReductionDb());
        }
    }
    FILE* o = std::fopen(argv[2], "wb"); std::fwrite(x.data(), 4, x.size(), o); std::fclose(o);
    if (readLim) std::fprintf(stderr, "limiter_gr_db=%.3f limiter_share=%.3f\n", limGr, eng.limiterShare());
    std::fprintf(stderr, "unsolved=%d\nguard_trips=%d\n", eng.unsolved(), eng.guardTrips());   // guard_trips: amp-sanity's guard_report
    if (eng.unsolved()) { std::fprintf(stderr, "uh20_cli: %d solves ran out of steps: the render is not to be trusted\n", eng.unsolved()); return 4; }
    return 0;
}
