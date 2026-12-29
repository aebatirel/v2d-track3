#!/bin/bash
# Amendment 19: bash gate_dip.sh <out> <noise> <lib> <all|slot>   the 14 tasks x 20 (7T360-379, the six 78760-779) and slot 72380-419; slot: only its 60 scenes
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; export O=$(cd $1 && pwd) HERE YIELD_N=15 FORCE_NOISE=$2 L=$3 OMP_NUM_THREADS=1; U=$HERE/../../unseen-tasks-2026-12-2; unset NOSLIP GRIP_N SINK SELF_CAL LIMIT_OFF ${KEEP:-DIP_LOW}
{ for h in 72360 72370 72380 72390 72400 72410; do echo slot $h; done
  [ $4 = all ] && for h in 0 10; do for x in rack:74 pour:70 lid:71 mug:73 tower:75 drawer:76 sorter:77; do echo ${x%:*} $((${x#*:}360 + h)); done
  for t in 5-a/hob 5-a/bottle 5-b/toolcaddy 5-b/driverstand 4/ring_stacker 4/bridge; do echo $U$t.py $((78760 + h)); done; done
} | xargs -P4 -L1 bash -c 'python3 $HERE/push_force.py panda $L $0 $1 10 > $O/$(basename $0 .py)_$1.txt 2> /dev/null'
echo DONE
