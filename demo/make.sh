#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
"${FFMPEG:-ffmpeg}" -v error -loop 1 -framerate 6 -t 2 -i quiet.png \
 -loop 1 -framerate 6 -t 2 -i phone.png -loop 1 -framerate 6 -t 5 -i scene.png \
 -filter_complex '[0:v][1:v][2:v]concat=n=3:v=1:a=0,scale=1280:720,format=yuv420p' \
 -c:v libx264 -g 6 -threads 3 -y Redbox.mp4
