#!/bin/bash
# N2b fix B: occlusion-aware second tracking pass in perc2 (MASK_OTHERS=1; docs/research/grasp-vision-2026-12-03/
# stepN2b_B_prereg.md). Owner, about 19:40 UTC: "go ahead". Same configuration as N1f (HAND_GUARD + HAND_RECOVER=1 +
# REC_CONTINUE=1 REC_BACK=6 FP_SEED=0; no-hands episodes FP_SEED=0 alone) plus MASK_OTHERS=1, on the 13 public episodes
# with more than one object (single-object episodes are unchanged by construction). Base = the stored N1f outputs (ep 18:
# step 3 v2); scoring on CPU. Stream A: ep 23 (+ identity_fix). Stream B: ep 11 first, then the rest.
# Launch with SETUP=none:  ops/vast.sh SETUP=none create <offer> <run> 'bash ops/jobs/n2b_mask.sh'
# NEEDS AN RTX PRO 6000 (sm_120 env snapshot). Outputs: /content/results/n2b/ep<N>/.
. /content/v2d-track3/ops/box/lib.sh
set -u
P=$REPO_DIR/pipeline; J=/content/job.log; O=/content/results/n2b; mkdir -p $O
LIB=$REPO_DIR/meshes/library_v2; SNAP=${SNAP:-pt2.11-cu130-py313-20261020}
N1FRUN=${N1FRUN:-20261205-n1f-54eb9c4}; TRK=${TRK:-20261204-meshtrack2-3c18f06}
EPS_B=${EPS_B:-"11 0 2 12 13 18 21 22 24 26 27 31"}; NOHANDS="12 18 27"
N1F="REC_CONTINUE=1 REC_BACK=6 FP_SEED=0"
hands_src() { [ "$1" = 24 ] && echo runs/20261024-w1-37cc551/refs/perc2mck/ep24 || echo runs/20261025-g1-022fece/refs/perc2m/ep$1; }
base_src() { [ "$1" = 18 ] && echo runs/$TRK/results/meshtrack/v2/ep18/poses.npz || echo runs/$N1FRUN/results/n1f/ep$1/poses.npz; }
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
t0=$(date +%s); el() { echo "$(( ($(date +%s) - t0) / 60 )) min"; }
log "n2b code $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD); eps [23 | $EPS_B]" >> $J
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

label "n2b: env"
bash $OPS/fetch_env.sh $SNAP > /content/setup.log 2>&1 || {
  log "parallel env fetch FAILED ($(tail -2 /content/setup.log | tr '\n' ' ')); trying store.sh restore-env" >> $J
  bash $OPS/store.sh restore-env $SNAP >> /content/setup.log 2>&1 || { log "env restore FAILED" >> $J; exit 1; }; }
log "env: $(grep -a 'ENV-RESTORE-OK' /content/setup.log | tr '\n' ' ') ($(el))" >> $J
. /venv/main/bin/activate 2> /dev/null || true
label "n2b: data"
bash $P/fetch_data.sh >> /content/setup.log 2>&1
log "data: $(tail -1 /content/setup.log | cut -c1-150) ($(el))" >> $J
ensure_gdino $J

fetch_ep() {   # hands, depth cache, base track of episode $1
  local ep=$1
  mkdir -p /content/hands/ep$ep /content/cache/depth/ep$ep /content/base/ep$ep
  case " $NOHANDS " in *" $ep "*) ;; *)
    bash $OPS/fetch_file.sh $(hands_src $ep)/hands.npz /content/hands/ep$ep/hands.npz >> /content/setup_$ep.log 2>&1;; esac
  bash $OPS/fetch_file.sh cache/depth/public/ep$ep/depths_fs0.5.npy /content/cache/depth/ep$ep/depths_fs0.5.npy >> /content/setup_$ep.log 2>&1
  bash $OPS/fetch_file.sh $(base_src $ep) /content/base/ep$ep/poses.npz >> /content/setup_$ep.log 2>&1
}
run_ep() {     # N1f configuration + MASK_OTHERS=1 on episode $1; difference from the base track
  local ep=$1 D=$O/ep$1 s=$(date +%s); mkdir -p $D
  ln -sf /content/cache/depth/ep$ep/depths_fs0.5.npy $D/depths_fs0.5.npy
  case " $NOHANDS " in
    *" $ep "*) ( env KF_MIN=120 EP=$ep OUT=$D SPLIT=public MESH_DIR=$LIB FP_SEED=0 MASK_OTHERS=1 python $P/perc2.py > $D/log.txt 2>&1 );;
    *) ( env KF_MIN=120 EP=$ep OUT=$D SPLIT=public MESH_DIR=$LIB HAND_GUARD=/content/hands/ep$ep/hands.npz HAND_RECOVER=1 $N1F \
           MASK_OTHERS=1 python $P/perc2.py > $D/log.txt 2>&1 );;
  esac; local rc=$?
  if [ $rc -ne 0 ] && ! nvidia-smi -L > /dev/null 2>&1; then
    touch /content/gpu_lost; log "GPU LOST after ep$ep (rc=$rc)" >> $J
  fi
  python - $D /content/base/ep$ep/poses.npz > $D/vs_base.json 2>> $D/vs_base.log <<'PY'
import json, os, sys, numpy as np
D, S = sys.argv[1], sys.argv[2]
a, b = np.load(f'{D}/poses.npz'), np.load(S)
n = min(len(a['world_T_cam']), len(b['world_T_cam']))
objs = [k[6:] for k in a.files if k.startswith('cam_T_')]
g = json.load(open(f'{D}/track_guard.json')) if os.path.exists(f'{D}/track_guard.json') else {}
print(json.dumps({'frames': n, 'world_T_cam_max_diff': float(abs(a['world_T_cam'][:n] - b['world_T_cam'][:n]).max()),
                  'max_translation_diff_mm': {o: round(float(1000 * np.linalg.norm(a[f'cam_T_{o}'][:n, :3, 3] - b[f'cam_T_{o}'][:n, :3, 3], axis=1).max()), 2) for o in objs if f'cam_T_{o}' in b.files},
                  'mask_others': g.get('mask_others'), 'recover': g.get('hand_recover', [])}))
PY
  log "n2b ep$ep rc=$rc $(( $(date +%s) - s )) s: $(cut -c1-500 $D/vs_base.json)" >> $J
  rm -f $D/det_f*.npz
}
streamA() {
  local D=$O/ep23
  fetch_ep 23
  run_ep 23
  [ -s $D/poses.npz ] && python $P/identity_fix.py /content/t3/v/ep23_c.mp4 /content/t3/calib.json $D $REPO_DIR/meshes/library_v3/wooden_piece_1.glb \
    $REPO_DIR/meshes/library_v3/wooden_piece_2.glb >> $D/identity_fix.log 2>&1 || log "ep23 identity_fix FAILED" >> $J
  log "ep23 idfix $(tr -d '\n ' < $D/identity_fix.json 2> /dev/null | cut -c1-120)" >> $J
  rm -f $D/depths_fs0.5.npy /content/cache/depth/ep23/depths_fs0.5.npy
  bash $OPS/store.sh push-run > /dev/null 2>&1 || true
}
label "n2b: ep23 + others"
streamA > /content/streamA.log 2>&1 &
pidA=$!
set -- $EPS_B
fetch_ep $1
while [ $# -gt 0 ]; do
  [ -e /content/gpu_lost ] && { log "GPU lost: stream B stops before ep$1" >> $J; break; }
  ep=$1; shift
  [ $# -gt 0 ] && { fetch_ep $1 & pf=$!; } || pf=""
  label "n2b: ep$ep"
  run_ep $ep
  rm -f $O/ep$ep/depths_fs0.5.npy /content/cache/depth/ep$ep/depths_fs0.5.npy
  [ -n "$pf" ] && wait $pf
  bash $OPS/store.sh push-run > /dev/null 2>&1 || true
done
label "n2b: waiting for ep23"
while kill -0 $pidA 2> /dev/null; do [ -e /content/gpu_lost ] && { log "GPU lost: stopping stream A" >> $J; pkill -f perc2.py; kill $pidA; break; }; sleep 20; done
wait $pidA; log "stream A rc=$? ($(el))" >> $J
log "n2b done: $(ls $O/ep*/poses.npz 2> /dev/null | wc -l) episodes ($(el))" >> $J
bash $OPS/store.sh push-run > /dev/null 2>&1 || true
