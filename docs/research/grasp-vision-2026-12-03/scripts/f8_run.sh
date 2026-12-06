#!/bin/bash
# F8 runner: f4_run.sh with the reference given by REFDIR (default: the grasp-lock ILC reference, as f4_run.sh).
# Usage: [REFDIR=$G/f8b] f8_run.sh W EP PHASE GFRAME DT TAG [flags]; with REFDIR, --ref is $REFDIR/ep<EP>_ref_sc.parquet.
W=$1; ep=$2; ph=$3; g=$4; dt=$5; tag=$6; shift 6; PY=/workspace/v2d/robotic_grounding/flash_chord/.venv/bin/python
H=$(ls -d $W/arms/ep${ep}_copied/processed/*/robot_name=sharpa_wave | head -1); mkdir -p $W/runs4
REF=$H/ref_gl_ilc.parquet; [ -n "$REFDIR" ] && REF=$REFDIR/ep${ep}_ref_sc.parquet
cd /home/user/v2d-track3 && OMP_NUM_THREADS=1 $PY pipeline/franka_grasp.py --scene $W/scene/ep$ep.npz --ref $REF \
  --gl $H/ref_gl_grasp_lock.json --pm $W/pm_targets_ep$ep.json --hand_dir $(dirname $W)/franka/menagerie_panda --holds $ph --g $g --dt $dt \
  --out $W/runs4/${tag}_ep${ep}_h$ph "$@" > $W/runs4/${tag}_ep${ep}_h$ph.log 2>&1
