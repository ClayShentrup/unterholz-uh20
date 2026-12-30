#include "../../source/dsp/UH20Engine.h"
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <algorithm>
// drive_traj in.f32 moves.txt sr out.txt: the engine (UH20_PROBE build) on in.f32 with Drive moves handled as the CLI does (64-sample
// blocks; moves.txt lines "drive SECONDS VALUE", SECONDS -1 for the start); writes per output sample the circuit's Drive position d (after
// the knob's glide) and the speaker voltage, for drive_sweep.py
struct Mv { long at; std::string k; double v; };
int main(int argc, char** argv) {
    double sr = atof(argv[3]); std::vector<float> x; { FILE* f = fopen(argv[1], "rb"); float t; while (fread(&t, 4, 1, f) == 1) x.push_back(t); fclose(f); }
    uh20::Params p; std::vector<Mv> mv; { FILE* f = fopen(argv[2], "r"); char k[64]; double at, v; while (fscanf(f, "%63s %lf %lf", k, &at, &v) == 3) { if (at < 0) p.drive = v; else mv.push_back({(long)(at * sr + 0.5), k, v}); } fclose(f); }
    uh20::Engine e; e.setParams(p); e.prepare(sr); size_t m = 0; long n = x.size(); FILE* o = fopen(argv[4], "w");
    for (long s = 0; s < n; s += 64) {
        bool moved = false; while (m < mv.size() && mv[m].at <= s) { p.drive = mv[m].v; ++m; moved = true; } if (moved) e.setParams(p);
        for (long i = s; i < std::min(n, s + 64); ++i) { e.tick(x[i]); fprintf(o, "%.9g %.9g\n", e.p.drive, e.pr[6]); }
    }
    fclose(o);
}
