#!/bin/bash
# F4 runner (stepF4_prereg.md): one grasp-lock hold of one episode, that hold's gripper alone.
# Usage: f4_run.sh W EP PHASE GFRAME DT TAG [flags: --arms G1,G2,G3 | --F_fixed 70 | --close_speed 0.05 ...]
# W is the prep dir (F3: $G/f3, F4 fresh episodes: $G/f4); outputs go to $W/runs4/<TAG>_ep<EP>_h<PHASE>.
W=$1; ep=$2; ph=$3; g=$4; dt=$5; tag=$6; shift 6; PY=/workspace/v2d/robotic_grounding/flash_chord/.venv/bin/python
H=$(ls -d $W/arms/ep${ep}_copied/processed/*/robot_name=sharpa_wave | head -1); mkdir -p $W/runs4
cd /home/user/v2d-track3 && OMP_NUM_THREADS=1 $PY pipeline/franka_grasp.py --scene $W/scene/ep$ep.npz --ref $H/ref_gl_ilc.parquet \
  --gl $H/ref_gl_grasp_lock.json --pm $W/pm_targets_ep$ep.json --hand_dir $(dirname $W)/franka/menagerie_panda --holds $ph --g $g --dt $dt \
  --out $W/runs4/${tag}_ep${ep}_h$ph "$@" > $W/runs4/${tag}_ep${ep}_h$ph.log 2>&1
