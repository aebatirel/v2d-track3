#!/bin/bash
# CPU2b runs (stepCPU2b_prereg.md, 2026-12-05 about 21:01 UTC, amendment ~21:04). CPU only, GT-free.
# A4: copied wrist + finger IK onto the pressure points, uniform 0.4; A5: the same + per-finger flexion force squeeze on
# reached fingers. A0 is CPU2's copied arm. Each arm: tools/cpu_glock_zero.sh, then CPU1's 8-copy rescore per hold.
# Usage: cpu2b_run.sh CPU2_DIR OUT_DIR "EPS"      (CPU2_DIR holds arms/ep<N>_copied and pm_targets_ep<N>.json)
# Env: FCD, SPY, KIT; /content/refs/sf/ep<N> linked.
# 2026-12-05 ~21:53 UTC fix: the episode length was read with the system python3, which has no pyarrow, so it came
# out empty and --f1 became -1: the rescores scored frame 0 to hold end + 20, not frame 0 to the end as
# pre-registered. Now read with the FlashCHORD venv python, and the script stops if it is empty.
set -u
C2=$1; O=$2; EPS=${3:-"39 18"}; mkdir -p $O
FCD=${FCD:-/workspace/v2d/robotic_grounding/flash_chord}; export FCD PY=$FCD/.venv/bin/python
REPO=$(cd "$(dirname "$0")/../../../.." && pwd); GE=$REPO/tools/grasp_evolve.py
export EMB=sharpa_hands_mid DEV=cpu OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
GA="--single_hand 1 --mcp_first 1 --close 10 --palm_clear -0.001 --wrap_where_held 1 --snap 1 --approach_cm 15 --onset_anchor 1"
log() { echo "$(date -u +%FT%TZ) $*" >> $O/run.log; }
log "code $(git -C $REPO rev-parse --short HEAD); eps $EPS"
hive() { echo processed/sequence_id=t3_ep0$1/robot_name=sharpa_wave; }
for ep in $EPS; do
  IN=/content/refs/sf/ep$ep/$(hive $ep)/ref_sf.parquet; GLJ=$C2/arms/ep${ep}_copied/$(hive $ep)/ref_gl_grasp_lock.json
  N=$($PY -c "import pyarrow.parquet as pq, numpy as np; print(len(np.array(pq.read_table('$IN').column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3)))")
[ -n "$N" ] || { echo "episode length unreadable" >&2; exit 1; }
  for v in "none" "force_flex"; do
    s=$(date +%s); ( cd $FCD && FC=$FCD $PY $REPO/pipeline/pressure_grasp.py $IN $GLJ $C2/pm_targets_ep$ep.json $O/tpl_ep${ep}_$v.json \
        --wrist fixed --squeeze $v --rounds 6 --iters 30 ) > $O/tpl_ep${ep}_$v.log 2>&1
    log "pressure_grasp ep$ep fixed $v rc=$? $(( $(date +%s) - s )) s"
  done
  for arm in "cik:--templates $O/tpl_ep${ep}_none.json --template_squeeze 0.4" "cikf:--templates $O/tpl_ep${ep}_force_flex.json"; do
    nm=${arm%%:*}; ex=${arm#*:}; s=$(date +%s)
    bash $REPO/tools/cpu_glock_zero.sh $IN $O/arms/ep${ep}_$nm "$GA $ex" > /dev/null 2>&1
    log "arm ep$ep $nm rc=$? $(( $(date +%s) - s )) s: $(grep -E 'sim_vs_ref|FAIL' $O/arms/ep${ep}_$nm/run.log | tr '\n' ' ')"
    D=$O/arms/ep${ep}_$nm/$(hive $ep); NP=$(python3 -c "import json; print(len(json.load(open('$D/ref_gl_grasp_lock.json'))['phases']))")
    for k in $(seq 0 $(( NP - 1 ))); do
      s=$(date +%s)
      ( cd $FCD && $PY $GE $D/ref_gl_ilc.parquet $D/ref_gl_grasp_lock.json $O/rescore_ep${ep}_${nm}_p$k.json --phase $k --rescore 8 \
          --theta_zero --pop 8 --jitter 0.005 --from0 --f1 $(( N - 1 )) --all_objects --seed 1 ) > $O/rescore_ep${ep}_${nm}_p$k.log 2>&1
      log "rescore ep$ep $nm phase $k rc=$? $(( $(date +%s) - s )) s: $(grep -a '"rescore"' $O/rescore_ep${ep}_${nm}_p$k.log | tail -1 | cut -c1-300)"
    done
  done
done
log "CPU2b DONE"
