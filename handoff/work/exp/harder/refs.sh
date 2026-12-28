#!/bin/bash
# refs.sh : the four public recordings as WAV. refs/: the first 20 s (touch*.py, drvknob.py), refs_full/: whole (vpicks.py). Needs ffmpeg and the preamp branch at $UH20_WORK/m050/pre
set -e; cd "$UH20_WORK/exp/harder"; mkdir -p refs refs_full; R="$UH20_WORK/m050/pre/docs/play/recordings"
for z in puzzle:the-puzzle-remains-lead shape:shape-of-the-almost-rhythm chorus:shape-of-the-almost-chorus-lead red:red-rocks-riff; do
  ffmpeg -loglevel error -y -i "$R/${z#*:}.opus" -t 20 -ac 1 -ar 48000 -c:a pcm_f32le refs/${z%:*}.wav
  ffmpeg -loglevel error -y -i "$R/${z#*:}.opus" -ac 1 -ar 48000 -c:a pcm_f32le refs_full/${z#*:}.wav; done; ls refs refs_full
