#!/bin/bash
# Milestone 8, H27: Gemma's toybox programs rep2 and rep4 (milestone 5) on development scenes +100..139. Usage: bash lost8.sh <lib6|lib61> <tag> <rep2|rep4>
set -u
cd "$(dirname "$0")"
dir=results/m8/lost_$2_$3; mkdir -p $dir
sed "s/\blib6\b/$1/g" results/m7/swap/toybox_$3_lib6/program.py > $dir/program.py
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 timeout 7200 python3 run_trials6.py --robot smooth --task ../../../sealed/m5_tasks/toybox.py \
  --program $dir/program.py --n 40 --seed0 98100 --workers 1 --wall_limit 180 --time_limit 60 --out $dir/run > $dir/run.log 2>&1
python3 - $dir/run/trials.jsonl $1 $3 <<'P'
import json, sys, collections
T=[json.loads(l) for l in open(sys.argv[1])]; lost=[]
for t in T:
    sees=[e for e in t['log']['events'] if e['ev']=='see']; put=next((e['t'] for e in t['log']['events'] if e['ev']=='put'),None)
    after=[e for e in sees if put is not None and e['t']>put]
    if any('lid' not in [p['kind'] for p in e['parts']] for e in after[:2]): lost.append(t['seed'])
print(sys.argv[2],sys.argv[3],'success',sum(t['success'] for t in T),'/',len(T),dict(collections.Counter(t['failure'] for t in T if not t['success'])),'lid lost',len(lost),lost)
P
