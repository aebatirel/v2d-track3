#!/bin/bash
# The test on new panels, once: bash test_light.sh <out dir>    18 runs, 4 at a time (about 70 minutes)
cd "$(dirname "$0")"; export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; o=$1; c="--shake 1 --light 1"
mkdir -p $o/arm3 $o/arm2 $o/nopause $o/nolaser $o/noimu $o/nocamera
{ for l in 13 14 15 16; do echo "$l $o/arm3/$l $c --arm 3 --save_views"; done
  for l in 13 14 15 16; do echo "$l $o/nopause/$l $c --arm 3 --off pause"; done
  for l in 13 14 15 16; do echo "$l $o/arm2/$l $c --arm 2"; done
  for l in 13 14; do echo "$l $o/nolaser/$l $c --arm 3 --off laser"; echo "$l $o/noimu/$l $c --arm 3 --off imu"; echo "$l $o/nocamera/$l $c --arm 3 --blind 40 10"; done; } |
xargs -P 4 -L 1 bash -c 'python3 sim.py "$@" > $2.log 2>&1' _
