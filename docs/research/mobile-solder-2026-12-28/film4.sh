#!/bin/bash
# bash film4.sh <old runs> <new runs> <out.mp4> "<panel>:<knock time> ..." [at the same time]    one part per knock, then joined
cd "$(dirname "$0")"; export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; w=$(mktemp -d); i=0
for a in $4; do printf '%02d %s %s\n' $i ${a%:*} ${a#*:}; i=$((i + 1)); done | xargs -P ${5:-2} -L 1 bash -c 'python3 film4.py '$1'/$1 '$2'/$1 $1 '$w'/$0.mp4 $2'
for f in $w/*.mp4; do echo "file $f"; done > $w/l.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i $w/l.txt -c copy -movflags +faststart $3 && rm -r $w; ffprobe -v error -show_entries format=duration,size -of csv=p=0 $3
