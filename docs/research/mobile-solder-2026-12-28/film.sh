#!/bin/bash
# bash film.sh <run dir> <layout> <out.mp4>    four parts at the same time, then joined
cd "$(dirname "$0")"; export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1; w=$(mktemp -d)
for p in 0 1 2 3; do python3 film.py $1 $2 $p 4 $w & done; wait
for p in 0 1 2 3; do echo "file $w/part_0$p.mp4"; done > $w/l.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i $w/l.txt -c copy -movflags +faststart $3 && rm -r $w; ffprobe -v error -show_entries format=duration,size -of csv=p=0 $3
