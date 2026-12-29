#!/bin/bash
# Amendment 21: bash gate_over.sh <out>   slot and pour 75400-699, all 14 tasks x 10, random joint moves 21-24; noise 1x, library changed8
HERE=$(cd "$(dirname "$0")" && pwd); U=$HERE/../../unseen-tasks-2026-12-2; mkdir -p $1; export O=$(cd $1 && pwd) HERE YIELD_N=15 FORCE_NOISE=1 OMP_NUM_THREADS=1; unset NOSLIP GRIP_N SINK SELF_CAL LIMIT_OFF SELF_FREE DIP_LOW OVER
{ for s in 21 22 23 24; do echo stress $s; done
  for x in rack:74 pour:70 lid:71 slot:72 mug:73 tower:75 drawer:76 sorter:77; do echo ${x%:*} ${x#*:}380 10; done
  for t in 5-a/hob 5-a/bottle 5-b/toolcaddy 5-b/driverstand 4/ring_stacker 4/bridge; do echo $U$t.py 78780 10; done
  for s in $(seq 75400 20 75680); do echo slot $s 20; echo pour $s 20; done; } | xargs -P4 -L1 bash -c 'if [ $0 = stress ]; then python3 $HERE/self_stress.py $1 100 > $O/stress_$1.txt 2>/dev/null; else python3 $HERE/push_force.py panda changed8 $0 $1 $2 > $O/$(basename $0 .py)_$1.txt 2>/dev/null; fi'
echo DONE
