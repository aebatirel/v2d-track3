#!/bin/bash
# Amendment 15: bash gate_turn.sh <out> <noise level> <lib> <all|ds>   all: the 14 tasks x 20 (7T960-979, 70660-679) and driverstand 70680-699; ds: driverstand 70660-699, 78200-259
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; export O=$(cd $1 && pwd) HERE YIELD_N=15 FORCE_NOISE=$2 L=$3 W=$4 OMP_NUM_THREADS=1; U=$HERE/../../unseen-tasks-2026-12-2; unset NOSLIP GRIP_N SINK SELF_CAL LIMIT_OFF
{ if [ $W = ds ]; then for h in 70660 70670 70680 70690 78200 78210 78220 78230 78240 78250; do echo ${U}5-b/driverstand.py $h; done; else
  for h in 0 10; do for x in rack:74 pour:70 lid:71 slot:72 mug:73 tower:75 drawer:76 sorter:77; do echo ${x%:*} $((${x#*:}960 + h)); done
  for t in 5-a/hob 5-a/bottle 5-b/toolcaddy 5-b/driverstand 4/ring_stacker 4/bridge; do echo $U$t.py $((70660 + h)); done; done
  for h in 20 30; do echo ${U}5-b/driverstand.py $((70660 + h)); done; fi
} | xargs -P4 -L1 bash -c 'python3 $HERE/push_force.py panda $L $0 $1 10 > $O/$(basename $0 .py)_$1.txt 2> /dev/null'
echo DONE
