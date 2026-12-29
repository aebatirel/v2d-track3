#!/bin/bash
# Amendment 18: bash gate_self2.sh <out> <noise> <lib> <all|mug>   the 14 tasks x 20 (7T340-359, the six 78740-759) and mug 73380-439; mug: only its 60 scenes
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; export O=$(cd $1 && pwd) HERE YIELD_N=15 FORCE_NOISE=$2 L=$3 OMP_NUM_THREADS=1; U=$HERE/../../unseen-tasks-2026-12-2; unset NOSLIP GRIP_N SINK SELF_CAL LIMIT_OFF ${KEEP:-SELF_FREE}
{ for h in 73380 73390 73400 73410 73420 73430; do echo mug $h; done
  [ $4 = all ] && for h in 0 10; do for x in rack:74 pour:70 lid:71 slot:72 tower:75 drawer:76 sorter:77; do echo ${x%:*} $((${x#*:}340 + h)); done
  for t in 5-a/hob 5-a/bottle 5-b/toolcaddy 5-b/driverstand 4/ring_stacker 4/bridge; do echo $U$t.py $((78740 + h)); done; done
} | xargs -P4 -L1 bash -c 'python3 $HERE/push_force.py panda $L $0 $1 10 > $O/$(basename $0 .py)_$1.txt 2> /dev/null'
echo DONE
