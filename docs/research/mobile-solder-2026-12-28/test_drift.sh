#!/bin/bash
# The test of the dead reckoning on panels 25-28, once: bash test_drift.sh <folder with the arm before it> <out dir>    24 runs, 4 at a time, about 80 minutes
# old = arm2.py and arm3.py of commit 27136c01 with today's sim.py. long = a flash of 4.5 s every 30 s, whatever happens there; knock = a flash around every knock; usual = the usual harsh light
export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; new=$(cd "$(dirname "$0")"; pwd); old=$1; out=$2; mkdir -p $out
for c in long knock usual; do for a in new old; do for l in 25 26 27 28; do echo "$c $a $l"; done; done; done | xargs -P 4 -L 1 bash -c '
c=$0; a=$1; l=$2; d='$new'; [ $a = old ] && d='$old'; k=""; [ $c = knock ] && k="--flash_knocks 1"; [ $c = long ] && k="--arcs $(for t in $(seq 25 30 265); do echo -n "$t 4.5 "; done)"
cd $d; mkdir -p '$out'/${a}_$c; python3 sim.py $l '$out'/${a}_$c/$l --shake 1 --arm 3 --light 1 --save_views $k > '$out'/${a}_$c/$l.log 2>&1'; echo done > $out/done
