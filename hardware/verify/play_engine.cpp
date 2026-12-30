// play_engine PHRASE DRIVE VOLUME MASTER GAIN T0 T1 MODE: the engine on a recording (raw float32 mono, 48 kHz) from its start to T1 s,
// at the reference tone (Params' defaults), Clip 0, Sag 0, the AMP output, DRIVE the ANTRIEB knob, x GAIN on the file.
//   MODE 0: as tools/uh20_playtable renders (process() at 48 kHz, the converters, the supply's reservoirs): prints the output's samples
//           (one per line, the plug-in's units) from T0
//   MODE 1: the circuit (amp() at the internal 384 kHz, stiff reservoirs as the netlist's ideal supply, as amp_transient), the file
//           joined linearly as ngspice's PWL, x 1.6 V at full scale (Params::inputVolts): prints time, the speaker (vout) from T0
// Build: hardware/verify/build.sh. Used by playtable_check.py.
// SPDX-License-Identifier: AGPL-3.0-or-later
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
    if (argc < 9) { std::fprintf(stderr, "usage: play_engine PHRASE DRIVE VOLUME MASTER GAIN T0 T1 MODE\n"); return 1; }
    std::vector<float> x; { FILE* f = std::fopen(argv[1], "rb"); if (!f) return 2; float t; while (std::fread(&t, 4, 1, f) == 1) x.push_back(t); std::fclose(f); }
    Params p; p.drive = std::atof(argv[2]); p.volume = std::atof(argv[3]); p.master = std::atof(argv[4]); p.clip = 0; p.sag = 0; p.output = 1;
    const double G = std::atof(argv[5]), T0 = std::atof(argv[6]), T1 = std::atof(argv[7]); const int mode = std::atoi(argv[8]);
    const double FS = 48000; const int n = std::min((int)x.size(), (int)std::lround(T1 * FS));
    Engine e;
    if (mode == 0) {
        e.setParams(p); e.prepare(FS); std::vector<float> y(n); for (int i = 0; i < n; ++i) y[i] = (float)(x[i] * G);
        e.process(y.data(), n);
        for (int i = (int)std::lround(T0 * FS); i < n; ++i) std::printf("%.9e\n", y[i]);
    } else {
        e.CRES = 1e3; e.setParams(p); e.prepare(FS); const double FSI = e.FSI;
        for (long i = 0; i < (long)(T1 * FSI); ++i) {
            const double t = i / FSI, u = t * FS; const int k = (int)u; const double a = u - k;
            const double xin = k + 1 < (int)x.size() ? (x[k] * (1 - a) + x[k + 1] * a) : 0.0;
            e.amp(xin * G * p.inputVolts);
            if (t >= T0) std::printf("%.9e %.6f\n", t, e.vout);
        }
    }
}
