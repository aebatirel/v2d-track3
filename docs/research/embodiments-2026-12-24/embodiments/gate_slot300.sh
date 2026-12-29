#!/bin/bash
# Amendment 20: bash gate_slot300.sh <out>   slot 79600-79899, noise 1x, library changed8
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; export O=$(cd $1 && pwd) HERE YIELD_N=15 FORCE_NOISE=1 OMP_NUM_THREADS=1; unset NOSLIP GRIP_N SINK SELF_CAL LIMIT_OFF SELF_FREE DIP_LOW
seq 79600 10 79890 | xargs -P4 -I{} bash -c 'python3 $HERE/push_force.py panda changed8 slot {} 10 > $O/slot_{}.txt 2> /dev/null'
echo DONE
