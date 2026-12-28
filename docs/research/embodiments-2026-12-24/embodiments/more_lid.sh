#!/bin/bash
# Amendment 14, addition: bash more_lid.sh <out> <lib>   lid and toolcaddy, seeds 78000-78099, noise 1x
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; export O=$(cd $1 && pwd) HERE YIELD_N=15 FORCE_NOISE=1 L=$2 OMP_NUM_THREADS=1; unset NOSLIP GRIP_N SINK SELF_CAL LIMIT_OFF
for h in $(seq 78000 10 78090); do echo lid $h; echo $HERE/../../unseen-tasks-2026-12-25-b/toolcaddy.py $h; done | xargs -P4 -L1 bash -c 'python3 $HERE/push_force.py panda $L $0 $1 10 > $O/$(basename $0 .py)_$1.txt 2> /dev/null'
echo DONE
