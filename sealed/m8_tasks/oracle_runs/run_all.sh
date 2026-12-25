#!/bin/bash
# The reported oracle runs: 3 practice and 20 dev seeds of each task. run_all.sh [task ...]
R=/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py
T=/home/user/v2d-track3/sealed/m8_tasks
export OMP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1
cd /tmp
declare -A S=([jar]=88000 [slidebox]=89000 [chest]=84000 [bottle]=85000)
for t in ${@:-jar slidebox chest bottle}; do
  python3 $R --task $T/$t.py --program $T/oracle_$t.py --oracle --n 3 --seed0 ${S[$t]} --workers 2 --out $T/oracle_runs/${t}_practice > $T/oracle_runs/${t}_practice.log 2>&1
  python3 $R --task $T/$t.py --program $T/oracle_$t.py --oracle --n 20 --seed0 $((${S[$t]} + 100)) --workers 2 --out $T/oracle_runs/${t}_dev > $T/oracle_runs/${t}_dev.log 2>&1
  for k in practice dev; do python3 -c "
import json; d = json.load(open('$T/oracle_runs/${t}_$k/summary.json')); print('$t $k', d['successes'], '/', d['n'], d['failures'], d['other_failures'])"; done
done
