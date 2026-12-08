#!/bin/bash
# F3 runner (stepF3_prereg.md): one grasp-lock hold of one fresh episode, G1 only, that hold's gripper alone.
# Usage: f3_run.sh G EP PHASE GFRAME DT TAG [flags: --F_fixed 70 | --torsion --settle]
G=$1; ep=$2; ph=$3; g=$4; dt=$5; tag=$6; shift 6; PY=/workspace/v2d/robotic_grounding/flash_chord/.venv/bin/python
H=$G/f3/arms/ep${ep}_copied/processed/sequence_id=t3_ep$(printf %03d $ep)/robot_name=sharpa_wave
cd /home/user/v2d-track3 && OMP_NUM_THREADS=1 $PY pipeline/franka_grasp.py --scene $G/f3/scene/ep$ep.npz --ref $H/ref_gl_ilc.parquet \
  --gl $H/ref_gl_grasp_lock.json --pm $G/f3/pm_targets_ep$ep.json --hand_dir $G/franka/menagerie_panda --holds $ph --g $g --dt $dt \
  --arms G1 --out $G/f3/runs/${tag}_ep${ep}_h$ph "$@" > $G/f3/runs/${tag}_ep${ep}_h$ph.log 2>&1
