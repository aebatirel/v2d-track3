#!/bin/bash
# N1e: hand-triggered recovery with masked-depth registration inside perc2 (HAND_RECOVER=1;
# docs/research/grasp-vision-2026-12-03/stepN1e_prereg.md). Owner, about 15:39 UTC: "Go ahead" (about $1-2).
# Stream A: ep 23 with HAND_GUARD (G1 MediaPipe hands) + HAND_RECOVER=1, then video_fit, the world-frame check,
#           identity_fix and mkref v2c (VARIANT hgrec).
# Stream B (in parallel on the same GPU): no-harm pass on the 16 other public episodes with hands, same configuration;
#           each compared with the stored step-3 v2 track (separation events, max pose differences).
# Launch with SETUP=none:  ops/vast.sh SETUP=none create <offer> <run> 'bash ops/jobs/handrecover.sh'
# NEEDS AN RTX PRO 6000 (sm_120 env snapshot). Outputs: /content/results/handrecover/ep<N>/, /content/refs/perc2hgrec/ep23/.
# Retry (16:02 UTC) after run 20261205-handrecover-696629c lost its GPU mid-run (CUDA "unspecified launch failure",
# then no device in nvidia-smi): NOHARM limited to the episodes not yet done; a lost GPU stops the job at once
# (marker /content/gpu_lost); stream A skips its later steps if perc2 left no poses.npz (the first run's mkref re-ran
# perception and overwrote the ep 23 log). pipeline/ code unchanged from 696629c.
. /content/v2d-track3/ops/box/lib.sh
set -u
P=$REPO_DIR/pipeline; J=/content/job.log; O=/content/results/handrecover; mkdir -p $O
GS=$REPO_DIR/docs/research/grasp-vision-2026-12-03/scripts
LIB=$REPO_DIR/meshes/library_v2; SNAP=${SNAP:-pt2.11-cu130-py313-20261020}; TRK=${TRK:-20261204-meshtrack2-3c18f06}
NOHARM=${NOHARM:-"0 2 11 13 21 22 24 26 31 39 40 41 42 43 44 45"}
hands_src() { [ "$1" = 24 ] && echo runs/20261024-w1-37cc551/refs/perc2mck/ep24 || echo runs/20261025-g1-022fece/refs/perc2m/ep$1; }
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
t0=$(date +%s); el() { echo "$(( ($(date +%s) - t0) / 60 )) min"; }
log "handrecover code $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD); no-harm [$NOHARM]" >> $J
# host check (16:35 UTC, after box 64262519 ran ~100x slow on CPU: 158 s to read ep 23's frames, a 2000^2 matmul
# unfinished after 70 s): a slow host exits at once (the box then destroys itself)
B=$(timeout 120 python3 - 2>&1 <<'PY'
import time
t = time.time(); s = sum(i * i for i in range(5 * 10 ** 6)); a = time.time() - t
try:
    import numpy as np
    x = np.random.rand(1500, 1500); t = time.time(); [x @ x for _ in range(3)]; b = time.time() - t
except ImportError:
    b = -1.0
print(f'{a:.2f} {b:.2f}')
PY
) || B="timeout"
log "host check: python loop / numpy matmul seconds: $B" >> $J
case "$B" in timeout|*rror*) log "SLOW HOST: exiting" >> $J; exit 1;; esac
python3 -c "import sys; a, b = map(float, sys.argv[1:3]); sys.exit(0 if a <= 3 and b <= 10 else 1)" $B || { log "SLOW HOST: exiting" >> $J; exit 1; }

label "hrec: env"
bash $OPS/fetch_env.sh $SNAP > /content/setup.log 2>&1 || {
  log "parallel env fetch FAILED ($(tail -2 /content/setup.log | tr '\n' ' ')); trying store.sh restore-env" >> $J
  bash $OPS/store.sh restore-env $SNAP >> /content/setup.log 2>&1 || { log "env restore FAILED" >> $J; exit 1; }; }
log "env: $(grep -a 'ENV-RESTORE-OK' /content/setup.log | tr '\n' ' ') ($(el))" >> $J
. /venv/main/bin/activate 2> /dev/null || true
label "hrec: data"
bash $P/fetch_data.sh >> /content/setup.log 2>&1
log "data: $(tail -1 /content/setup.log | cut -c1-150) ($(el))" >> $J
ensure_gdino $J
pip install -q fast_simplification manifold3d >> $J 2>&1 || true

fetch_ep() {   # hands, depth cache, step-3 track of episode $1
  local ep=$1
  mkdir -p /content/hands/ep$ep /content/cache/depth/ep$ep /content/step3/ep$ep
  for f in hands.npz hands_refined.npz; do bash $OPS/fetch_file.sh $(hands_src $ep)/$f /content/hands/ep$ep/$f >> /content/setup_$ep.log 2>&1; done
  bash $OPS/fetch_file.sh cache/depth/public/ep$ep/depths_fs0.5.npy /content/cache/depth/ep$ep/depths_fs0.5.npy >> /content/setup_$ep.log 2>&1
  bash $OPS/fetch_file.sh runs/$TRK/results/meshtrack/v2/ep$ep/poses.npz /content/step3/ep$ep/poses.npz >> /content/setup_$ep.log 2>&1
}
run_ep() {     # perc2 with the hand guard (observe) + recovery on episode $1; compare with step 3
  local ep=$1 D=$O/ep$1 s=$(date +%s); mkdir -p $D
  ln -sf /content/cache/depth/ep$ep/depths_fs0.5.npy $D/depths_fs0.5.npy
  ( KF_MIN=120 EP=$ep OUT=$D SPLIT=public MESH_DIR=$LIB HAND_GUARD=/content/hands/ep$ep/hands.npz HAND_RECOVER=1 \
      python $P/perc2.py > $D/log.txt 2>&1 ); local rc=$?
  if [ $rc -ne 0 ] && ! nvidia-smi -L > /dev/null 2>&1; then
    touch /content/gpu_lost; log "GPU LOST after ep$ep (rc=$rc): $(nvidia-smi -L 2>&1 | head -2 | tr '\n' ' ')" >> $J
  fi
  python - $D /content/step3/ep$ep/poses.npz > $D/noharm.json 2>> $D/noharm.log <<'PY'
import json, sys, numpy as np
D, S = sys.argv[1], sys.argv[2]
a, b = np.load(f'{D}/poses.npz'), np.load(S)
n = min(len(a['world_T_cam']), len(b['world_T_cam']))
objs = [k[6:] for k in a.files if k.startswith('cam_T_')]
g = json.load(open(f'{D}/track_guard.json'))
out = {'frames': n, 'world_T_cam_max_diff': float(abs(a['world_T_cam'][:n] - b['world_T_cam'][:n]).max()),
       'max_translation_diff_mm': {o: float(1000 * np.linalg.norm(a[f'cam_T_{o}'][:n, :3, 3] - b[f'cam_T_{o}'][:n, :3, 3], axis=1).max()) for o in objs if f'cam_T_{o}' in b.files},
       'frames_over_1mm': {o: int((1000 * np.linalg.norm(a[f'cam_T_{o}'][:n, :3, 3] - b[f'cam_T_{o}'][:n, :3, 3], axis=1) > 1).sum()) for o in objs if f'cam_T_{o}' in b.files},
       'separations': [e for e in g.get('hand_guard', []) if e['event'] == 'separated'], 'recover': g.get('hand_recover', [])}
print(json.dumps(out))
PY
  log "hrec ep$ep rc=$rc $(( $(date +%s) - s )) s: $(cut -c1-400 $D/noharm.json)" >> $J
  rm -f $D/det_f*.npz
}

# ---- stream A: ep 23 ----
streamA() {
  local ep=23 D=$O/ep23
  fetch_ep 23
  log "ep23 inputs: hands $(ls /content/hands/ep23/*.npz 2> /dev/null | wc -l)/2, depth $([ -s /content/cache/depth/ep23/depths_fs0.5.npy ] && echo ok || echo MISSING)" >> $J
  run_ep 23
  [ -s $D/poses.npz ] || { log "ep23 perc2 FAILED (no poses.npz): stream A stops; $(grep -a -m3 'Error' $D/log.txt | cut -c1-200 | tr '\n' ' ')" >> $J
                           bash $OPS/store.sh push-run > /dev/null 2>&1 || true; return 1; }
  vf=$(python $GS/video_fit.py 23 $D $LIB $D/video_fit.json 3 2>> $D/video_fit.log | tail -1 | cut -c1-200)
  python $P/identity_fix.py /content/t3/v/ep23_c.mp4 /content/t3/calib.json $D $REPO_DIR/meshes/library_v3/wooden_piece_1.glb \
    $REPO_DIR/meshes/library_v3/wooden_piece_2.glb >> $D/identity_fix.log 2>&1 || log "ep23 identity_fix FAILED" >> $J
  log "ep23: recover $(python -c "import json; print(json.load(open('$D/track_guard.json')).get('hand_recover'))" 2>&1 | cut -c1-400); idfix $(tr -d '\n ' < $D/identity_fix.json 2> /dev/null | cut -c1-120); video_fit $vf" >> $J
  bash $OPS/store.sh push-run > /dev/null 2>&1 || true
  export MESH_DIR=$LIB ASSETS=/content/assets
  python $P/make_assets.py $MESH_DIR $ASSETS >> $J 2>&1 || { log "make_assets FAILED" >> $J; return 1; }
  local R=/content/refs/perc2hgrec/ep23 s=$(date +%s); mkdir -p $R; cp /content/hands/ep23/*.npz $R/
  ( export PERC=perc2 VARIANT=hgrec PDIR=$D MKREF_ARGS="--wrist_cost 3.0" STOP_AFTER=reference SPLIT=public STEPS=0
    bash $P/pipeline_ep.sh 23 ) > /content/refs_hgrec_ep23.log 2>&1
  log "refs hgrec ep23 rc=$? in $(( ($(date +%s) - s) / 60 )) min: $(grep -a 'reference:\|qa_ref\|FAILED' /content/refs_hgrec_ep23.log | cut -c1-200 | tr '\n' ' ')" >> $J
  cp /content/refs_hgrec_ep23.log $R/pipeline_log.txt 2> /dev/null
  rm -f $D/depths_fs0.5.npy /content/cache/depth/ep23/depths_fs0.5.npy
}
label "hrec: ep23 + no-harm"
streamA > /content/streamA.log 2>&1 &
pidA=$!

# ---- stream B: no-harm episodes (prefetch the next episode while the current one runs) ----
set -- $NOHARM
fetch_ep $1
while [ $# -gt 0 ]; do
  [ -e /content/gpu_lost ] && { log "GPU lost: stream B stops before ep$1" >> $J; break; }
  ep=$1; shift
  [ $# -gt 0 ] && { fetch_ep $1 & pf=$!; } || pf=""
  label "hrec: no-harm ep$ep"
  run_ep $ep
  rm -f $O/ep$ep/depths_fs0.5.npy /content/cache/depth/ep$ep/depths_fs0.5.npy
  [ -n "$pf" ] && wait $pf
  bash $OPS/store.sh push-run > /dev/null 2>&1 || true
done
label "hrec: waiting for ep23"
while kill -0 $pidA 2> /dev/null; do [ -e /content/gpu_lost ] && { log "GPU lost: stopping stream A" >> $J; pkill -f perc2.py; kill $pidA; break; }; sleep 20; done
wait $pidA; log "stream A rc=$? ($(el))" >> $J
log "handrecover done: no-harm $(grep -l '"separations": \[\]' $O/ep*/noharm.json 2> /dev/null | wc -l) episodes without separation ($(el))" >> $J
bash $OPS/store.sh push-run > /dev/null 2>&1 || true
