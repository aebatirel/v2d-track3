#!/bin/bash
# N1g: held-out, ground-truth-free check of perc2's hand-triggered recovery on the 20 EVAL episodes
# (docs/research/grasp-vision-2026-12-03/stepN1g_prereg.md). Eval episodes have no ground truth; nothing here is tuned
# on them. Owner, about 18:30 UTC: "okay we have 10 bucks go crazy".
# Per episode (two streams on one GPU):
#   - perc2 SPLIT=eval with HAND_GUARD (MediaPipe hands of the 24 Oct eval runs) + HAND_RECOVER=1 + $CONF;
#   - VO check: world_T_cam against the 24 Oct eval run's perc2 poses (the hands are in that run's world frame);
#   - if a recovery event accepted frames: a base run (FP_SEED=0 only; equal to the observe-only main loop) and
#     video_fit (GT-free) of both.
# Launch with SETUP=none:  ops/vast.sh SETUP=none create <offer> <run> 'bash ops/jobs/n1g_eval.sh'
# NEEDS AN RTX PRO 6000 (sm_120 env snapshot). Outputs: /content/results/n1g/{ep<N>,base/ep<N>}/.
. /content/v2d-track3/ops/box/lib.sh
set -u
P=$REPO_DIR/pipeline; J=/content/job.log; O=/content/results/n1g; mkdir -p $O/base
GS=$REPO_DIR/docs/research/grasp-vision-2026-12-03/scripts
LIB=$REPO_DIR/meshes/library_v2; SNAP=${SNAP:-pt2.11-cu130-py313-20261020}
CONF=${CONF:-"REC_CONTINUE=1 REC_BACK=6 FP_SEED=0"}
EPS_A=${EPS_A:-"1 3 5 6 8 10 14 15 16 19"}; EPS_B=${EPS_B:-"20 25 28 30 32 33 35 36 37 38"}
src_run() { case $1 in 1|3|5) echo 20261024-evA-664e5fd;; 6|8|10) echo 20261024-evB-664e5fd;; 14|15|16) echo 20261024-evC-664e5fd;;
  19|20|25) echo 20261024-evD-664e5fd;; 28|30|32) echo 20261024-evE-664e5fd;; 33|35|36) echo 20261024-evF-38877d0;;
  37) echo 20261024-evG-664e5fd;; 38) echo 20261024-ev2-2c1e4dd;; esac; }
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
t0=$(date +%s); el() { echo "$(( ($(date +%s) - t0) / 60 )) min"; }
log "n1g code $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD); conf [$CONF]; eps [$EPS_A | $EPS_B]" >> $J
# host check (as handrecover.sh / n1f.sh): a slow host exits at once (the box then destroys itself)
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

label "n1g: env"
bash $OPS/fetch_env.sh $SNAP > /content/setup.log 2>&1 || {
  log "parallel env fetch FAILED ($(tail -2 /content/setup.log | tr '\n' ' ')); trying store.sh restore-env" >> $J
  bash $OPS/store.sh restore-env $SNAP >> /content/setup.log 2>&1 || { log "env restore FAILED" >> $J; exit 1; }; }
log "env: $(grep -a 'ENV-RESTORE-OK' /content/setup.log | tr '\n' ' ') ($(el))" >> $J
. /venv/main/bin/activate 2> /dev/null || true
label "n1g: data"
bash $P/fetch_data.sh >> /content/setup.log 2>&1
log "data: $(tail -1 /content/setup.log | cut -c1-150) ($(el))" >> $J
mkdir -p /content/kit && ( cd /content/kit && [ -d v2d_submission_kit ] || { curl -sSL -o kit.zip \
  https://nvidia-isaac.github.io/video_to_data/v2d_challenge/assets/v2d_submission_kit.zip && unzip -q -o kit.zip; } )
[ -s /content/kit/v2d_submission_kit/data/track_3_evaluation_objects.json ] && log "kit roster ok" >> $J || { log "kit roster MISSING" >> $J; exit 1; }
ensure_gdino $J

fetch_ep() {   # hands, depth cache and the 24 Oct eval run's poses of eval episode $1
  local ep=$1 r=$(src_run $1)
  mkdir -p /content/hands/ep$ep /content/cache/depth/ep$ep /content/old/ep$ep
  bash $OPS/fetch_file.sh runs/$r/refs/perc2mck/ep$ep/hands.npz /content/hands/ep$ep/hands.npz >> /content/setup_$ep.log 2>&1
  bash $OPS/fetch_file.sh cache/depth/eval/ep$ep/depths_fs0.5.npy /content/cache/depth/ep$ep/depths_fs0.5.npy >> /content/setup_$ep.log 2>&1
  bash $OPS/fetch_file.sh runs/$r/perc2/ep$ep/poses.npz /content/old/ep$ep/poses.npz >> /content/setup_$ep.log 2>&1
}
summary() {    # $1 = episode dir, $2 = old poses: VO difference, separations, recovery events (one JSON line)
  python - $1 $2 2>&1 <<'PY'
import json, os, sys, numpy as np
D, S = sys.argv[1], sys.argv[2]
a = np.load(f'{D}/poses.npz')
vo = None
if os.path.exists(S):
    b = np.load(S); n = min(len(a['world_T_cam']), len(b['world_T_cam']))
    vo = float(abs(a['world_T_cam'][:n] - b['world_T_cam'][:n]).max())
g = json.load(open(f'{D}/track_guard.json')) if os.path.exists(f'{D}/track_guard.json') else {}
print(json.dumps({'frames': len(a['world_T_cam']), 'vo_max_diff_vs_oct24': vo,
                  'separations': [e for e in g.get('hand_guard', []) if e['event'] == 'separated'], 'recover': g.get('hand_recover', [])}))
PY
}
run_ep() {     # $1 = episode; recovery run, then (if an event accepted frames) the base run and video_fit of both
  local ep=$1 D=$O/ep$1 s=$(date +%s); mkdir -p $D
  [ -s /content/hands/ep$ep/hands.npz ] && [ -s /content/cache/depth/ep$ep/depths_fs0.5.npy ] || { log "n1g ep$ep: inputs MISSING" >> $J; return 1; }
  ln -sf /content/cache/depth/ep$ep/depths_fs0.5.npy $D/depths_fs0.5.npy
  ( env KF_MIN=120 EP=$ep OUT=$D SPLIT=eval MESH_DIR=$LIB HAND_GUARD=/content/hands/ep$ep/hands.npz HAND_RECOVER=1 $CONF \
      python $P/perc2.py > $D/log.txt 2>&1 ); local rc=$?
  if [ $rc -ne 0 ] && ! nvidia-smi -L > /dev/null 2>&1; then
    touch /content/gpu_lost; log "GPU LOST after ep$ep (rc=$rc)" >> $J
  fi
  summary $D /content/old/ep$ep/poses.npz > $D/n1g_summary.json
  log "n1g ep$ep rc=$rc $(( $(date +%s) - s )) s: $(cut -c1-500 $D/n1g_summary.json)" >> $J
  if python -c "import json,sys; j=json.load(open(sys.argv[1])); sys.exit(0 if any(e.get('accepted') for e in j['recover']) else 1)" $D/n1g_summary.json 2> /dev/null; then
    local Bd=$O/base/ep$ep; mkdir -p $Bd; ln -sf /content/cache/depth/ep$ep/depths_fs0.5.npy $Bd/depths_fs0.5.npy
    ( env KF_MIN=120 EP=$ep OUT=$Bd SPLIT=eval MESH_DIR=$LIB FP_SEED=0 python $P/perc2.py > $Bd/log.txt 2>&1 )
    VF_FRAMES=1 python $GS/video_fit.py $ep $D $LIB $D/video_fit.json 1 >> $D/video_fit.log 2>&1
    VF_FRAMES=1 python $GS/video_fit.py $ep $Bd $LIB $Bd/video_fit.json 1 >> $Bd/video_fit.log 2>&1
    log "n1g ep$ep: base and video_fit done: rec $(tr -d '\n ' < $D/video_fit.json 2> /dev/null | cut -c1-300); base $(tr -d '\n ' < $Bd/video_fit.json 2> /dev/null | cut -c1-300)" >> $J
    rm -f $Bd/depths_fs0.5.npy $Bd/det_f*.npz
  fi
  rm -f $D/depths_fs0.5.npy $D/det_f*.npz /content/cache/depth/ep$ep/depths_fs0.5.npy
}
stream() {     # $@ = episodes, one after another (prefetch the next while the current one runs)
  set -- "$@"; fetch_ep $1
  while [ $# -gt 0 ]; do
    [ -e /content/gpu_lost ] && { log "GPU lost: stream stops before ep$1" >> $J; break; }
    ep=$1; shift
    [ $# -gt 0 ] && { fetch_ep $1 & pf=$!; } || pf=""
    label "n1g: ep$ep"
    run_ep $ep
    [ -n "$pf" ] && wait $pf
    bash $OPS/store.sh push-run > /dev/null 2>&1 || true
  done
}
label "n1g: eval episodes"
stream $EPS_A > /content/streamA.log 2>&1 &
pidA=$!
stream $EPS_B > /content/streamB.log 2>&1
while kill -0 $pidA 2> /dev/null; do [ -e /content/gpu_lost ] && { log "GPU lost: stopping stream A" >> $J; pkill -f perc2.py; kill $pidA; break; }; sleep 20; done
wait $pidA
log "n1g done: $(ls $O/ep*/n1g_summary.json 2> /dev/null | wc -l) episodes; $(grep -l '"separations": \[\]' $O/ep*/n1g_summary.json 2> /dev/null | wc -l) without separation ($(el))" >> $J
bash $OPS/store.sh push-run > /dev/null 2>&1 || true
