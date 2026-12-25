#!/bin/bash
# t.sh <task> <program.py> <n> <seed0> <out name>: run_trials4 with the oracle interface, 2 workers
T=/home/user/v2d-track3/sealed/m8_tasks
cd /tmp
OMP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 python3 /home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/run_trials4.py \
  --task $T/$1.py --program $2 --oracle --n $3 --seed0 $4 --workers 2 --out $T/scratch/$5
