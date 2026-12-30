// ant_laws: ANTRIEB's modules as the engine reads them (hardware/DESIGN.md, "ANTRIEB on plain pots"), one JSON line per knob position
// 0..10 in 0.01 steps: DRV-P's share, the pan (DRV-B), DOP (DRV-O), the threshold (DRV-T), the bass trim (BT-AN with LAUT's BT_LA) and
// the pad's depth (PAD-D with LAUT's PAD-V) at Volume 0..10 in half steps. antrieb_pots.py engine compares them with spice/pots.py.
// SPDX-License-Identifier: AGPL-3.0-or-later
#include "../../source/dsp/UH20Engine.h"
#include <cstdio>
using namespace uh20;
int main() {
    Engine e;
    for (int i = 0; i <= 1000; ++i) {
        const double x = i * 0.01; Params k; k.drive = x; k.volume = 5; const Params q = Engine::toCircuit(k);
        std::printf("{\"x\": %.4f, \"d\": %.12g, \"dv\": %.12g, \"dw\": %.12g, \"dop\": %.12g, \"vth\": %.12g", x, q.drive, e.drivePot(q),
                    Engine::driveBlend(q), e.drivePad(q), e.limThreshold(q));
        std::printf(", \"bt\": [");
        for (int v = 0; v <= 20; ++v) std::printf("%s%.9g", v ? ", " : "", Engine::bassTrimRV(v * 0.5) * Engine::bassTrimRD(q.drive) / (Engine::bassTrimRV(v * 0.5) + Engine::bassTrimRD(q.drive)));
        std::printf("], \"pad\": [");
        for (int v = 0; v <= 20; ++v) { Params r = q; r.volume = v * 0.5; std::printf("%s%.9g", v ? ", " : "", Engine::padDb(r)); }
        std::printf("]}\n");
    }
}
