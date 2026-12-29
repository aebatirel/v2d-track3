#!/bin/bash
# The test of 2026-12-29 on panels 21-24, once: bash test_knock.sh <folder with the arm of 28 December> <out dir>    16 runs, 4 at a time
# old = arm3.py of commit d45c7180 with today's sim.py (the scoring is the same for both); f = a flash around every knock
export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; new=$(cd "$(dirname "$0")"; pwd); old=$1; out=$2; mkdir -p $out
for c in new_f old_f new old; do for l in 21 22 23 24; do echo "$c $l"; done; done | xargs -P 4 -L 1 bash -c '
c=$0; l=$1; d='$new'; [ ${c%_f} = old ] && d='$old'; k=""; [ ${c%_f} != $c ] && k="--flash_knocks 1"; cd $d; mkdir -p '$out'/$c; python3 sim.py $l '$out'/$c/$l --shake 1 --arm 3 --light 1 --save_views $k > '$out'/$c/$l.log 2>&1'
