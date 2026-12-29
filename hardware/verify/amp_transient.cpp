// amp_transient AMP CLIP DRIVE: runs the UH-20 engine (8x, 384 kHz) on a 220 Hz sine of AMP volts with the rest of the panel at the
// studio-clean settings (env VOLUME, MASTER override those two; optional BURST: the first 0.1 s at BURST x AMP; TSTART: first time printed, default 0.3 s; SAG) and prints the nodes ../spice/rhythm.py writes: time, first stage drain (Drive's drain when Drive is on),
// Q3 drain, pair output, speaker. Build: clang++ -std=c++20 -O2 -I../../extern/rootstock/include amp_transient.cpp -o amp_transient
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>
#define private public
#include "../../source/dsp/UH20Engine.h"
#undef private
using namespace uh20;
int main(int argc, char** argv) {
    if (argc < 4) { std::fprintf(stderr, "usage: amp_transient AMP CLIP DRIVE\n"); return 1; }
    Params p; p.output = 1; p.master = 6.5; p.treble = 3; p.middle = 7; p.bass = 5; p.clip = std::atof(argv[2]); p.drive = std::atof(argv[3]);   // the netlist's panel (rhythm.py)
    const double AMP = std::atof(argv[1]), BURST = argc > 4 ? std::atof(argv[4]) : 1, T0 = argc > 5 ? std::atof(argv[5]) : 0.3;
    p.sag = argc > 6 ? std::atof(argv[6]) : 0;
    p.presence = argc > 7 ? std::atof(argv[7]) : 5;
    const double FQ = argc > 8 ? std::atof(argv[8]) : 220;
    p.shift = argc > 9 && std::atof(argv[9]) > 0.5;
    if (const char* v = std::getenv("VOLUME")) p.volume = std::atof(v);   // VOLUME / MASTER: the edge checks at hot settings
    if (const char* v = std::getenv("MASTER")) p.master = std::atof(v);
    Engine e; e.CRES = 1e3; e.setParams(p); e.prepare(48000);   // stiff reservoirs, as in the netlist's ideal supply
    const double FSI = e.FSI;
    for (int i = 0; i < (int)(0.5 * FSI); ++i) {
        const double t = i / FSI; e.amp(AMP * (t < 0.1 ? BURST : 1) * std::sin(2 * kPi * FQ * t));
        if (t >= T0) std::printf("%.9e %.6f %.6f %.6f %.6f\n", t, e.qd.vd, e.q3.vd, e.ltp.d2, e.vout);
    }
}
