#!/bin/bash
# setup_decks.sh : writes this machine's paths into the four stored SPICE decks (d43 = the block as it is, d41 = the circuit before R186, which only the old-circuit scans read)
set -e; for f in "$UH20_WORK"/m050/proof/d4*/*/power_thump/*.cir; do sed "s|@UH20_WORK@|$UH20_WORK|g" "$f" > "$f.n" && mv "$f.n" "$f"; done; grep -c "$UH20_WORK" "$UH20_WORK"/m050/proof/d4*/*/power_thump/*.cir
