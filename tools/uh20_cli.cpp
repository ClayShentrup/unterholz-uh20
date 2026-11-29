// Offline test harness: uh20_cli in.f32 out.f32 samplerate key=value ...  (raw float32 mono in/out)
//   key@seconds=value  moves a knob while rendering, as a host's automation does: the renderer runs in 64-sample blocks and
//                      sets the parameters at the start of the first block at or after that time (the plug-in sets them once per
//                      host block, with no smoothing)
//   inputs=2           the input file is two channels interleaved (L R), taken as the plug-in takes them (L)
//   uh20_cli --presets prints the plug-in's factory presets as JSON (it has none: one amp, one voice, named by its knobs)
#include "../source/dsp/UH20Engine.h"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
static bool setKnob(uh20::Params& p, const std::string& k, double v) {
    if (k == "volume") p.volume = v; else if (k == "treble") p.treble = v; else if (k == "middle") p.middle = v; else if (k == "bass") p.bass = v;
    else if (k == "presence") p.presence = v; else if (k == "clip" || k == "jubilee") p.clip = v; else if (k == "sag") p.sag = v; else if (k == "master") p.master = v;
    else if (k == "bright") p.bright = v > 0.5; else if (k == "shift") p.shift = v > 0.5; else if (k == "output") p.output = (int)v;
    else if (k == "trim") p.trimDb = v; else if (k == "drive") p.drive = v; else if (k == "involts") p.inputVolts = v;
    else return false;
    return true;
}
int main(int argc, char** argv) {
    if (argc == 2 && !std::strcmp(argv[1], "--presets")) { std::printf("[]\n"); return 0; }
    if (argc < 4) { std::fprintf(stderr, "usage: uh20_cli in.f32 out.f32 sr [k=v...] [k@seconds=v...] [block=N] | uh20_cli --presets\n"); return 1; }
    uh20::Params p; double sr = std::atof(argv[3]); int inputs = 1; long block = 0;
    struct Move { long at; std::string k; double v; };
    std::vector<Move> moves;
    for (int i = 4; i < argc; ++i) {
        std::string a = argv[i]; auto e = a.find('='); std::string k = a.substr(0, e); double v = std::atof(a.c_str() + e + 1);
        const auto at = k.find('@');
        if (at != std::string::npos) { moves.push_back({(long)(std::atof(k.c_str() + at + 1) * sr + 0.5), k.substr(0, at), v}); continue; }
        if (k == "inputs") { inputs = (int)v; continue; }
        if (k == "block") { block = std::max(1L, (long)v); continue; }   // N-sample blocks, setParams before each (as processBlock does)
        setKnob(p, k, v);
    }
    std::stable_sort(moves.begin(), moves.end(), [](const Move& a, const Move& b) { return a.at < b.at; });
    FILE* f = std::fopen(argv[1], "rb"); if (!f) return 2;
    std::vector<float> x; float t; while (std::fread(&t, 4, 1, f) == 1) x.push_back(t); std::fclose(f);
    if (inputs == 2) {   // interleaved L R, taken as the plug-in takes a stereo input: its first channel
        std::vector<float> l(x.size() / 2); for (size_t i = 0; i < l.size(); ++i) l[i] = x[2 * i]; x.swap(l);
    }
    uh20::Engine eng; eng.setParams(p); eng.prepare(sr);
    if (moves.empty() && block == 0) eng.process(x.data(), (int)x.size());
    else {   // moves land at the first block at or after their time
        const long B = block > 0 ? block : 64, n = (long)x.size(); size_t m = 0;
        for (long s = 0; s < n; s += B) {
            bool moved = false;
            while (m < moves.size() && moves[m].at <= s) { setKnob(p, moves[m].k, moves[m].v); ++m; moved = true; }
            if (moved || block > 0) eng.setParams(p);
            eng.process(x.data() + s, (int)std::min(B, n - s));
        }
    }
    FILE* o = std::fopen(argv[2], "wb"); std::fwrite(x.data(), 4, x.size(), o); std::fclose(o);
    return 0;
}
