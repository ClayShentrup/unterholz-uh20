#!/bin/bash
# Builds the verify binaries (amp_transient for compare.py, drive_traj for drive_sweep.py, clip_ctl for rhythm.py's Clip parts and gain_total.py, play_engine for playtable_check.py, makeup_probe for opamp_headroom.py, ant_laws for antrieb_pots.py) and stamps them, as tools/build.sh does the
# CLIs: compare.py and drive_sweep.py refuse a binary whose stamp does not match the checkout (tools/check_fresh.py).
#   PY=/path/to/python hardware/verify/build.sh
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
cd "$(dirname "$0")"
c++ -std=c++20 -O2 -I../../extern/rootstock/include amp_transient.cpp -o amp_transient
c++ -std=c++20 -O3 -DNDEBUG -DUH20_PROBE=1 -I../../extern/rootstock/include drive_traj.cpp -o drive_traj
c++ -std=c++20 -O2 -I../../extern/rootstock/include clip_ctl.cpp -o clip_ctl
c++ -std=c++20 -O2 -I../../extern/rootstock/include play_engine.cpp -o play_engine
c++ -std=c++20 -O3 -DNDEBUG -DUH20_TUNE=1 -DUH20_PROBE=1 -I../../extern/rootstock/include makeup_probe.cpp -o makeup_probe
c++ -std=c++20 -O2 -I../../extern/rootstock/include ant_laws.cpp -o ant_laws
cd ../.. && "${PY:-python3}" tools/amp_sanity.py --stamp hardware/verify/amp_transient hardware/verify/drive_traj hardware/verify/clip_ctl hardware/verify/play_engine hardware/verify/makeup_probe hardware/verify/ant_laws --spec tests/sanity/uh20.json
python3 tools/check_fresh.py hardware/verify/amp_transient hardware/verify/drive_traj hardware/verify/clip_ctl hardware/verify/play_engine hardware/verify/makeup_probe hardware/verify/ant_laws && echo "built, stamped and fresh: amp_transient drive_traj clip_ctl play_engine makeup_probe ant_laws"
