#!/bin/bash
# F2 runner: run.sh G EP DT OUTNAME [flags: --torsion --settle --loop]
G=$1; ep=$2; dt=$3; o=$4; shift 4; PY=/workspace/v2d/robotic_grounding/flash_chord/.venv/bin/python
H=$G/cpu2/arms/ep${ep}_copied/processed/sequence_id=t3_ep0$ep/robot_name=sharpa_wave
if [ $ep = 39 ]; then GG="46"; else GG="16 34"; fi
cd /home/user/v2d-track3 && OMP_NUM_THREADS=1 $PY pipeline/franka_grasp.py --scene $G/franka/scene/ep$ep.npz --ref $H/ref_gl_ilc.parquet --gl $H/ref_gl_grasp_lock.json \
  --pm $G/cpu2/pm_targets_ep$ep.json --hand_dir $G/franka/menagerie_panda --g $GG --dt $dt --out $G/f2/$o "$@"
