#!/bin/bash
# kk.sh <code dir> <out dir> <until> "<layout:seed ...>" <procs> [options]: practice, knocks every 5 s, each in a flash
export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; cd $1; mkdir -p $2; C=$1; o=$2; u=$3; L=$4; P=$5; shift 5; x="$*"
for a in $L; do echo $a; done | xargs -P $P -I{} bash -c 'a={}; l=${a%:*}; s=${a#*:}; python3 /tmp/claude-0/s/075597499440/scratchpad/li/kd.py '$C' 0 0 $s $l '$o'/$l"_"$s --until '$u' --shake 1 --arm 3 --light 1 --flash_knocks 1 '"$x"' > '$o'/$l"_"$s.log 2>&1'
