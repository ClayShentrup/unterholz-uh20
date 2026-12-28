#!/bin/bash
# Builds the command-line engines and the tests, stamps them, and fails loudly: any cmake error (an unknown target name included)
# stops the script with a non-zero status; every binary it builds is then stamped (amp_sanity.py --stamp: <binary>.stamp, a SHA-256
# over the spec's engine_sources) and checked against the checkout (tools/check_fresh.py), so nothing is measured on a binary a failed
# or skipped build left behind. The suite, reference_check and every measurement script refuse a binary whose stamp does not match.
#   tools/build.sh                      the default targets: uh20_cli uh20_cli_ref32 uh20_cli_os1 uh20_tests uh20_tests_reference
#   tools/build.sh uh20_cli uh20_tests  just these
#   PY=/path/to/python tools/build.sh   the Python with numpy for the stamp (default python3)
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
cd "$(dirname "$0")/.."
TARGETS=("$@")
if [ ${#TARGETS[@]} -eq 0 ]; then TARGETS=(uh20_cli uh20_cli_ref32 uh20_cli_os1 uh20_tests uh20_tests_reference); fi
[ -f build/CMakeCache.txt ] || cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
if ! cmake --build build -j "${JOBS:-4}" --target "${TARGETS[@]}"; then
    echo "BUILD FAILED: cmake --build --target ${TARGETS[*]}" >&2; exit 1
fi
BINS=(); for t in "${TARGETS[@]}"; do BINS+=("build/$t"); done
"${PY:-python3}" tools/amp_sanity.py --stamp "${BINS[@]}" --spec tests/sanity/uh20.json
python3 tools/check_fresh.py "${BINS[@]}"
echo "built, stamped and fresh: ${TARGETS[*]}"
