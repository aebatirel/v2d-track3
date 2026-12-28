#!/bin/bash
# Amendment 16: bash gate_turn2.sh <out> <noise level> <lib>   the 14 tasks x 20 (7T980-999, the six 78500-519), driverstand and bridge x 40
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; export O=$(cd $1 && pwd) HERE YIELD_N=15 FORCE_NOISE=$2 L=$3 OMP_NUM_THREADS=1; U=$HERE/../../unseen-tasks-2026-12-2; unset NOSLIP GRIP_N SINK SELF_CAL LIMIT_OFF
{ for h in 0 10; do for x in rack:74 pour:70 lid:71 slot:72 mug:73 tower:75 drawer:76 sorter:77; do echo ${x%:*} $((${x#*:}980 + h)); done
  for t in 5-a/hob 5-a/bottle 5-b/toolcaddy 5-b/driverstand 4/ring_stacker 4/bridge; do echo $U$t.py $((78500 + h)); done; done
  for h in 20 30; do echo ${U}5-b/driverstand.py $((78500 + h)); echo ${U}4/bridge.py $((78500 + h)); done
} | xargs -P4 -L1 bash -c 'python3 $HERE/push_force.py panda $L $0 $1 10 > $O/$(basename $0 .py)_$1.txt 2> /dev/null'
echo DONE
