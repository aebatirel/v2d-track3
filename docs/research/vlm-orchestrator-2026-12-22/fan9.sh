#!/bin/bash
# One task, n scenes in 4 lanes side by side, then one line per scene and the total. Usage: bash fan9.sh <out dir> <task> <first seed> <n> [program]
cd "$(dirname "$0")"; export MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
o=$1; t=$2; s=$3; n=$4; prog=programs7/$t.py; [ -f programs9/$t.py ] && prog=programs9/$t.py; prog=${5:-$prog}
task=kit:$t; for m in m4 m5 m8; do [ -f ../../../sealed/${m}_tasks/$t.py ] && task=../../../sealed/${m}_tasks/$t.py; done
mkdir -p $o; k=$(( (n + 3) / 4 ))
for i in 0 1 2 3; do a=$(( i * k )); m=$(( n - a < k ? n - a : k )); [ $m -gt 0 ] || continue
  timeout 1700 python3 run_trials9.py --robot smooth --task $task --program $prog --n $m --seed0 $(( s + a )) --workers 1 --wall_limit 1800 --out $o/l$i > $o/l$i.log 2>&1 & done; wait
cat $o/l?/trials.jsonl > $o/trials.jsonl
python3 - $o/trials.jsonl <<'P'
import json, sys
R = sorted((json.loads(l) for l in open(sys.argv[1])), key=lambda d: d['seed'])
skip = ('log', 'traceback', 'motion', 'success', 'failure', 'seed', 'block_final', 'attempts_path_grasp', 'attempts_pick', 'error')
for d in R:
    print(d['seed'], 'ok  ' if d['success'] else 'FAIL', d.get('failure') or '', (d.get('error') or '')[:150], ' '.join(f'{k}={v}' for k, v in d.items() if k not in skip)[:230])
print('TOTAL', sum(d['success'] for d in R), '/', len(R))
P
