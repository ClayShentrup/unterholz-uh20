// makeup_probe in.f32 out.f32 sr k=v...: the engine (UH20_TUNE, UH20_PROBE, UH20_PROBE_GATE) on in.f32 (48 kHz, the CLI's input scale);
// writes per sample, float32: the speaker, the Drive J201's gate, the limiter's makeup output (about ground). The makeup's supply and rest
// come from the environment (LMLO / LMHI / LMREST, the engine's TUNE overrides), so makeup_headroom.py runs the same build with the
// rails at the regulators' minimums and wide open. Built by hardware/verify/build.sh.
// SPDX-License-Identifier: AGPL-3.0-or-later
#define UH20_PROBE_GATE 1
#include "../../source/dsp/UH20Engine.h"
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
static bool setKnob(uh20::Params& p, const std::string& k, double v) {
    if (k == "volume") p.volume = v; else if (k == "treble") p.treble = v; else if (k == "middle") p.middle = v; else if (k == "bass") p.bass = v;
    else if (k == "presence") p.presence = v; else if (k == "clip") p.clip = v; else if (k == "sag") p.sag = v; else if (k == "master") p.master = v;
    else if (k == "bright") p.bright = v > 0.5; else if (k == "shift") p.shift = v > 0.5; else if (k == "drive") p.drive = v;
    else return false;
    return true;
}
int main(int argc, char** argv) {
    if (argc < 4) { std::fprintf(stderr, "usage: makeup_probe in.f32 out.f32 sr k=v...\n"); return 1; }
    const double sr = std::atof(argv[3]); std::vector<float> x;
    { FILE* f = std::fopen(argv[1], "rb"); if (!f) return 2; float t; while (std::fread(&t, 4, 1, f) == 1) x.push_back(t); std::fclose(f); }
    uh20::Params p;
    for (int i = 4; i < argc; ++i) {
        const std::string a = argv[i]; const auto e = a.find('='); char* end = nullptr;
        const double v = e == std::string::npos ? 0 : std::strtod(a.c_str() + e + 1, &end);
        if (e == std::string::npos || e == 0 || end == a.c_str() + e + 1 || *end != 0 || !setKnob(p, a.substr(0, e), v)) { std::fprintf(stderr, "makeup_probe: bad argument '%s'\n", a.c_str()); return 3; }
    }
    uh20::Engine eng; eng.setParams(p); eng.prepare(sr); FILE* o = std::fopen(argv[2], "wb"); if (!o) return 2;
    for (float s : x) { float r[3]; r[0] = (float)eng.tick(s); r[1] = (float)eng.pr[1]; r[2] = (float)eng.pr[9]; std::fwrite(r, 4, 3, o); }
    std::fclose(o);
}
