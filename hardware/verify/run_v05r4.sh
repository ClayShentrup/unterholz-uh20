#!/bin/sh
# the round-4 checks of the engine against ngspice (compare.py AMP CLIP DRIVE [BURST TSTART [SAG [PRESENCE [FREQ [SHIFT]]]]])
for args in "0.02 0 0 1 0.3 0 2 3000" "0.1 10 0" "0.3 10 0" "0.1 5 3" "0.1 10 8" "0.1 0 1.5" "0.1 0 8" "0.1 0 0 1 0.3 0 5 100 1" "0.1 0 8 1 0.3 0 5 100 1" "0.1 0 8 1 0.1 10" "0.3 0 0 1 0.1 10"; do
  echo "== $args"; python3 compare.py $args | grep -v "first-node"
done
