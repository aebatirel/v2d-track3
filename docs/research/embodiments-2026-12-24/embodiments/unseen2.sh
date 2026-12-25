#!/bin/bash
# Amendment 4: bash unseen2.sh <out> <workers> folder:task:seed0 ...   smooth UR5e and the SO-101 on the same scenes
HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p $1; O=$(cd $1 && pwd); W=$2; shift 2; unset NOSLIP UR_PADS UR_BASE LIB LIBR
for x in "$@"; do IFS=: read f t s <<< "$x"; U=$HERE/../../$f
  for r in ur5e_smooth so101; do echo "python3 $HERE/run_motion.py --robot $r --task $U/$t.py --program $U/${t}_prog.py --n 20 --seed0 $s --workers 1 --out $O/${r}_$t > $O/${r}_$t.log 2>&1"; done
done | xargs -P $W -d '\n' -I{} bash -c '{}'
echo DONE
