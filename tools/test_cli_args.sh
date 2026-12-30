#!/bin/bash
# (2026-12-14, the guard) the CLI refuses a knob argument it cannot fully parse, and echoes what it applied.
# usage: tools/test_cli_args.sh path/to/uh20_cli   (ctest: uh20_cli_args)
set -u
CLI="$1"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
head -c 19200 /dev/zero > "$T/in.f32" || exit 1   # 4800 float zeros
fail=0
expect() {   # expect STATUS "description" args...
    local want=$1 what=$2; shift 2
    "$CLI" "$T/in.f32" "$T/out.f32" 48000 "$@" 2> "$T/err"; local got=$?
    if [ "$got" -ne "$want" ]; then echo "FAIL  $what: exit $got, wanted $want ($(head -c 200 "$T/err"))"; fail=1; else echo "pass  $what"; fi
}
expect 3 "several settings in one argument (zsh's unsplit \$B)" "volume=5 treble=4.4"
expect 3 "trailing text after the number" "volume=5x"
expect 3 "an unknown knob" "bogus=1"
expect 3 "no value" "volume="
expect 3 "not name=value" "volume"
expect 3 "a move with trailing text in its time" "drive@0.1s=5"
expect 0 "separate settings" volume=5 treble=4.4 drive@0.05=3
grep -q "uh20_cli applied: volume=5 treble=4.4 drive@0.05=3" "$T/err" && echo "pass  the applied settings are echoed" || { echo "FAIL  the echo: $(cat "$T/err")"; fail=1; }
exit $fail
