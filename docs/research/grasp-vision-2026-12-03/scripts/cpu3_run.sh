#!/bin/bash
# CPU3 runs (stepCPU3_prereg.md, 2026-12-05 about 21:27 UTC). CPU only, GT-free.
# Per episode: load_grasp.py (seeds: our reference hand and CPU2's contact-IK wrist; descriptive evals of earlier grasps)
# -> A6 (template, uniform 0.4) and A7 (template + grasp lock --force_design 1 --sf 2 --f_min 4) via tools/cpu_glock_zero.sh
# -> CPU1's 8-copy rescore per hold.
# Usage: cpu3_run.sh CPU2_DIR CPU2B_DIR OCT_RUN_DIR OUT_DIR EP     (OCT_RUN_DIR = runs/20261024-ev3-2c1e4dd)
# 2026-12-05 ~21:53 UTC fix: the episode length was read with the system python3, which has no pyarrow, so it came
# out empty and --f1 became -1: the rescores scored frame 0 to hold end + 20, not frame 0 to the end as
# pre-registered. Now read with the FlashCHORD venv python, and the script stops if it is empty.
set -u
C2=$1; C2B=$2; OCT=$3; O=$4; ep=$5; mkdir -p $O
FCD=${FCD:-/workspace/v2d/robotic_grounding/flash_chord}; export FCD PY=$FCD/.venv/bin/python
REPO=$(cd "$(dirname "$0")/../../../.." && pwd); GE=$REPO/tools/grasp_evolve.py
export EMB=sharpa_hands_mid DEV=cpu OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
GA="--single_hand 1 --mcp_first 1 --close 10 --palm_clear -0.001 --wrap_where_held 1 --snap 1 --approach_cm 15 --onset_anchor 1"
L=$O/run_ep$ep.log; log() { echo "$(date -u +%FT%TZ) $*" >> $L; }
H=processed/sequence_id=t3_ep0$ep/robot_name=sharpa_wave; IN=/content/refs/sf/ep$ep/$H/ref_sf.parquet; GLJ=$C2/arms/ep${ep}_copied/$H/ref_gl_grasp_lock.json
log "code $(git -C $REPO rev-parse --short HEAD); ep $ep"
N=$($PY -c "import pyarrow.parquet as pq, numpy as np; print(len(np.array(pq.read_table('$IN').column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3)))")
[ -n "$N" ] || { echo "episode length unreadable" >&2; exit 1; }
s=$(date +%s)
( cd $FCD && FC=$FCD $PY $REPO/pipeline/load_grasp.py $IN $GLJ $O/tpl_ep$ep.json --seed_tpl $C2/tpl_ep${ep}_none.json \
    --eval copied=$C2/arms/ep${ep}_copied/$H/ref_gl_ilc.parquet ikforce=$C2/arms/ep${ep}_ikforce/$H/ref_gl_ilc.parquet \
           cik=$C2B/arms/ep${ep}_cik/$H/ref_gl_ilc.parquet gpu=$OCT/refs/glock/ep$ep/$H/ref_gl_ilc.parquet ) > $O/tpl_ep$ep.log 2>&1
log "load_grasp rc=$? $(( $(date +%s) - s )) s"
for arm in "lg:--templates $O/tpl_ep$ep.json --template_squeeze 0.4" "lgfd:--templates $O/tpl_ep$ep.json --force_design 1 --sf 2 --f_min 4"; do
  nm=${arm%%:*}; ex=${arm#*:}; s=$(date +%s)
  bash $REPO/tools/cpu_glock_zero.sh $IN $O/arms/ep${ep}_$nm "$GA $ex" > /dev/null 2>&1
  log "arm ep$ep $nm rc=$? $(( $(date +%s) - s )) s: $(grep -E 'sim_vs_ref|FAIL' $O/arms/ep${ep}_$nm/run.log | tr '\n' ' ')"
  D=$O/arms/ep${ep}_$nm/$H; NP=$(python3 -c "import json; print(len(json.load(open('$D/ref_gl_grasp_lock.json'))['phases']))")
  for k in $(seq 0 $(( NP - 1 ))); do
    s=$(date +%s)
    ( cd $FCD && $PY $GE $D/ref_gl_ilc.parquet $D/ref_gl_grasp_lock.json $O/rescore_ep${ep}_${nm}_p$k.json --phase $k --rescore 8 \
        --theta_zero --pop 8 --jitter 0.005 --from0 --f1 $(( N - 1 )) --all_objects --seed 1 ) > $O/rescore_ep${ep}_${nm}_p$k.log 2>&1
    log "rescore ep$ep $nm phase $k rc=$? $(( $(date +%s) - s )) s: $(grep -a '"rescore"' $O/rescore_ep${ep}_${nm}_p$k.log | tail -1 | cut -c1-300)"
  done
done
log "CPU3 ep$ep DONE"
