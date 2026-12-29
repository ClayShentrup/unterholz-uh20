// clip_ctl k=v ...: Clip's pot networks at a panel setting (source/dsp/UH20Engine.h clipController), as JSON: the amp's small-signal gain
// at Clip 0 g_total_db (the jack to the speaker, gainTotalDb) and per band h_db (STACK_F), the LEDs' drive at Clip 10 led10_db (dB), the
// drive gdrv and the return gmk as realised, each module's wiper (u_d CLIP-D, u_r CLIP-R, u_x CLIP-X, u_h CLIP-H, u_b CLIP-B, x_s
// SUMME-B) and the networks' parts (pots); the crunch bass trim's two modules bt_rv and bt_rd, the Q2 -> Q3 pad's bottom pad_r and its V / D leg pad_vd_r (ohms)
// and C3's feedback c3_beta. hardware/spice/rhythm.py writes the netlist's Clip parts from these, so the netlist and the engine agree
// SPDX-License-Identifier: AGPL-3.0-or-later
#include "../../source/dsp/UH20Engine.h"
#include <cstdio>
#include <cstring>
#include <string>
using namespace uh20;
int main(int argc, char** argv) {
    Params k;
    for (int i = 1; i < argc; ++i) {
        char key[64]; double v; if (sscanf(argv[i], "%63[^=]=%lf", key, &v) != 2) continue;
        if (!strcmp(key, "volume")) k.volume = v; else if (!strcmp(key, "treble")) k.treble = v; else if (!strcmp(key, "middle")) k.middle = v;
        else if (!strcmp(key, "bass")) k.bass = v; else if (!strcmp(key, "presence")) k.presence = v; else if (!strcmp(key, "master")) k.master = v;
        else if (!strcmp(key, "drive")) k.drive = v; else if (!strcmp(key, "clip")) k.clip = v; else if (!strcmp(key, "sag")) k.sag = v; else if (!strcmp(key, "bright")) k.bright = v > 0.5; else if (!strcmp(key, "shift")) k.shift = v > 0.5;
    }
    Engine e; const Params q = Engine::toCircuit(k); const auto c = e.clipController(q);
    std::complex<double> H[Engine::NSTK]; e.acGain(q, H); std::string hb; for (int i = 0; i < Engine::NSTK; ++i) { char b[32]; snprintf(b, sizeof b, "%s%.6f", i ? ", " : "", 20 * std::log10(std::abs(H[i]))); hb += b; }
    using CP = Engine::ClipPots; const double pr = Engine::padR(q), ph = CP::HR + 2 * CP::RE;
    printf("{\"g_total_db\": %.9g, \"h_db\": [%s], \"led10_db\": %.9g, \"gdrv\": %.12g, \"gmk\": %.12g, \"hold_db\": %.12g, \"bias_v\": %.12g, \"rth_b\": %.12g, "
           "\"g_law\": %.12g, \"u_x\": %.12g, \"k_x\": %.12g, \"clx_g\": %.12g, \"u_d\": %.12g, \"u_r\": %.12g, \"u_h\": %.12g, \"u_b\": %.12g, \"x_s\": %.12g, \"bt_rv\": %.12g, \"bt_rd\": %.12g, \"pad_r\": %.12g, \"pad_vd_r\": %.12g, \"up_db\": %.12g, \"c3_beta\": %.12g, "
           "\"pots\": {\"re\": %.9g, \"dr\": %.9g, \"da\": %.9g, \"dw\": %.9g, \"dg\": %.9g, \"rr\": %.9g, \"rf\": %.9g, \"rw\": %.9g, \"rg\": %.9g, \"hr\": %.9g, \"br\": %.9g, \"sr\": %.9g, \"su\": %.9g, \"ss\": %.9g, \"vref\": %.9g, \"xr\": %.9g, \"cx\": %.9g, \"xf\": %.9g, \"xn\": %.9g, \"xend\": %.9g}}\n",
           e.gainTotalDb(q), hb.c_str(), e.ledDrive10Db(q), c.gDrv, c.gMk, 20 * std::log10(c.hold), c.biasV, c.rthB,
           e.clipGain(q) * std::pow(10.0, e.ledShare(q) * e.clipTrimDb(q) / 20), c.uX, c.kX, CP::clxGain(), c.uD, c.uR, c.uH, c.uB, c.xS, Engine::bassTrimRV(q.volume), Engine::bassTrimRD(q.drive), pr, pr * ph / (ph - pr), Engine::upShare() * e.clipTrimDb(q), e.c3BetaFor(q),
           CP::RE, CP::DR, CP::DA, CP::DW, CP::DG, CP::RR, CP::RF, CP::RW, CP::RG, CP::HR, CP::BR, CP::SR, CP::SU, CP::SS, CP::VREF, CP::XR, CP::CX, CP::XF, CP::XN, CP::XEND);
}
