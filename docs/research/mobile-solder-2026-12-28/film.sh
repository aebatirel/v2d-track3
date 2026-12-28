#!/bin/bash
# [FILM=film2.py] bash film.sh <run dir> <layout> <out.mp4>    20 parts, four at the same time, then joined
cd "$(dirname "$0")"; export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1; w=$(mktemp -d)
seq 0 19 | xargs -P 4 -I{} python3 ${FILM:-film.py} $1 $2 {} 20 $w
for p in $(seq -w 0 19); do echo "file $w/part_$p.mp4"; done > $w/l.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i $w/l.txt -c copy -movflags +faststart $3 && rm -r $w; ffprobe -v error -show_entries format=duration,size -of csv=p=0 $3
