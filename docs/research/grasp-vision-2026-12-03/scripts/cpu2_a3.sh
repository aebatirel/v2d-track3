#!/bin/bash
# CPU2 arm A3 (stepCPU2_prereg.md): CPU1's search protocol run from a CPU2 arm's built reference (its own grasp lock
# report), phase by phase with the best edit baked, then CPU1's 8-copy rescore per hold. CPU only, GT-free.
# Usage: cpu2_a3.sh ARM_DIR EP OUT_DIR     (ARM_DIR from cpu2_run.sh, e.g. arms/ep18_ikforce)
# 2026-12-05 ~21:53 UTC fix: the episode length was read with the system python3, which has no pyarrow, so it came
# out empty and --f1 became -1: the rescores scored frame 0 to hold end + 20, not frame 0 to the end as
# pre-registered. Now read with the FlashCHORD venv python, and the script stops if it is empty.
set -u
ARM=$1; ep=$2; O=$3; mkdir -p $O
FCD=${FCD:-/workspace/v2d/robotic_grounding/flash_chord}; PY=$FCD/.venv/bin/python
REPO=$(cd "$(dirname "$0")/../../../.." && pwd); GE=$REPO/tools/grasp_evolve.py
export EMB=sharpa_hands_mid DEV=cpu OMP_NUM_THREADS=${OMP_NUM_THREADS:-2}
H=processed/sequence_id=t3_ep0$ep/robot_name=sharpa_wave; GL=$ARM/$H/ref_gl_grasp_lock.json
log() { echo "$(date -u +%FT%TZ) $*" >> $O/run.log; }
log "code $(git -C $REPO rev-parse --short HEAD); arm $ARM ep $ep"
N=$($PY -c "import pyarrow.parquet as pq, numpy as np; print(len(np.array(pq.read_table('$ARM/$H/ref_gl_ilc.parquet').column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3)))")
[ -n "$N" ] || { echo "episode length unreadable" >&2; exit 1; }
NP=$(python3 -c "import json; print(len(json.load(open('$GL'))['phases']))")
cur=$ARM/$H/ref_gl_ilc.parquet
for k in $(seq 0 $(( NP - 1 ))); do
  s=$(date +%s)
  ( cd $FCD && $PY $GE $cur $GL $O/search_p$k.json --phase $k --pop 32 --robust 4 --jitter 0.005 --gens 20 \
      --sigma_pos 0.03 --sigma_fin 0.3 --all_objects --keep_env --seed 0 --bake $O/search_p$k.parquet ) > $O/search_p$k.log 2>&1
  log "search phase $k rc=$? $(( $(date +%s) - s )) s: $(python3 -c "import json; d=json.load(open('$O/search_p$k.json')); g=d['generations']; print('window', d['window'], 'unedited', g[0].get('unedited'), 'best', d['best']['fit'], 'gen', d['best']['gen'], 'of', len(g))" 2>&1 | tail -1)"
  if [ -s $O/search_p$k.parquet ]; then
    t=$O/trees/p$k; mkdir -p $t/$H; cp -f $O/search_p$k.parquet $t/$H/ref.parquet; ln -sfn $(readlink -f $ARM/reconstructed_stage) $t/reconstructed_stage
    cur=$t/$H/ref.parquet
  fi
done
for k in $(seq 0 $(( NP - 1 ))); do
  s=$(date +%s)
  ( cd $FCD && $PY $GE $cur $GL $O/rescore_p$k.json --phase $k --rescore 8 --theta_zero --pop 8 --jitter 0.005 --from0 \
      --f1 $(( N - 1 )) --all_objects --seed 1 ) > $O/rescore_p$k.log 2>&1
  log "rescore phase $k rc=$? $(( $(date +%s) - s )) s: $(grep -a '"rescore"' $O/rescore_p$k.log | tail -1 | cut -c1-300)"
done
log "A3 DONE"
