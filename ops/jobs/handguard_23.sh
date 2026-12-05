#!/bin/bash
# N1: re-track public ep 23 with the hand guard (pipeline/hand_guard.py inside perc2, env HAND_GUARD). Pre-registration:
# docs/research/grasp-vision-2026-12-03/stepN1_prereg.md. Owner go-ahead needed for the stated cost before launch.
# Arms (one box, same code and depth, so the guard's effect is not confused with run-to-run GPU noise):
#   off/ep23  perc2 as in step 3's v2 arm (library_v2, TRACK_GUARD=1 default), no hand guard: the reproduction baseline
#   on/ep23   the same plus HAND_GUARD = the G1 MediaPipe hands of ep 23
#   on/ep24   control: board pair, offline replay predicts no trigger (hands of run 20261024-w1-37cc551)
# Then per arm: video_fit (GT-free fit to stereo depth), identity_fix (boards), a world-frame check against the step-3
# track's camera trajectory (the hands are in that world), and mkref v2c (as refs_v2.sh) for both ep 23 arms (ep 24
# only if its guard fired). Mocap is read only later, on the agent's CPU.
# Launch with SETUP=none:  ops/vast.sh SETUP=none create <offer> <run> 'bash ops/jobs/handguard_23.sh'
# NEEDS AN RTX PRO 6000 (sm_120 env snapshot; see meshtrack.sh for the failed RTX 4090).
# Outputs: /content/results/handguard/<arm>/ep<N>/ and /content/refs/perc2hg<arm>/ep23/ -> HF store runs/<run_id>/.
. /content/v2d-track3/ops/box/lib.sh
set -u
P=$REPO_DIR/pipeline; J=/content/job.log; O=/content/results/handguard; mkdir -p $O
GS=$REPO_DIR/docs/research/grasp-vision-2026-12-03/scripts
LIB=$REPO_DIR/meshes/library_v2; SNAP=${SNAP:-pt2.11-cu130-py313-20261020}
TRK=${TRK:-20261204-meshtrack2-3c18f06}
hands_src() { [ "$1" = 24 ] && echo runs/20261024-w1-37cc551/refs/perc2mck/ep24 || echo runs/20261025-g1-022fece/refs/perc2m/ep$1; }
ARMS=${ARMS:-"off:23 on:23 on:24"}
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
t0=$(date +%s); el() { echo "$(( ($(date +%s) - t0) / 60 )) min"; }
log "handguard code $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD), arms [$ARMS]" >> $J

label "handguard: env"
bash $OPS/fetch_env.sh $SNAP > /content/setup.log 2>&1 || {
  log "parallel env fetch FAILED ($(tail -2 /content/setup.log | tr '\n' ' ')); trying store.sh restore-env" >> $J
  bash $OPS/store.sh restore-env $SNAP >> /content/setup.log 2>&1 || { log "env restore FAILED" >> $J; exit 1; }; }
log "env: $(grep -a 'ENV-RESTORE-OK' /content/setup.log | tr '\n' ' ') ($(el))" >> $J
. /venv/main/bin/activate 2> /dev/null || true
label "handguard: data"
bash $P/fetch_data.sh >> /content/setup.log 2>&1
log "data: $(tail -1 /content/setup.log | cut -c1-150) ($(el))" >> $J
ensure_gdino $J
pip install -q fast_simplification manifold3d >> $J 2>&1 || true

label "handguard: inputs"
for ep in 23 24; do
  mkdir -p /content/hands/ep$ep /content/cache/depth/ep$ep /content/step3/ep$ep
  for f in hands.npz hands_refined.npz; do bash $OPS/fetch_file.sh $(hands_src $ep)/$f /content/hands/ep$ep/$f >> /content/setup.log 2>&1; done
  bash $OPS/fetch_file.sh cache/depth/public/ep$ep/depths_fs0.5.npy /content/cache/depth/ep$ep/depths_fs0.5.npy >> /content/setup.log 2>&1
  bash $OPS/fetch_file.sh runs/$TRK/results/meshtrack/v2/ep$ep/poses.npz /content/step3/ep$ep/poses.npz >> /content/setup.log 2>&1
  log "ep$ep inputs: hands $(ls /content/hands/ep$ep/*.npz 2> /dev/null | wc -l)/2, depth $([ -s /content/cache/depth/ep$ep/depths_fs0.5.npy ] && echo ok || echo MISSING), step-3 track $([ -s /content/step3/ep$ep/poses.npz ] && echo ok || echo MISSING)" >> $J
done

for a in $ARMS; do
  arm=${a%%:*}; ep=${a#*:}; D=$O/$arm/ep$ep; mkdir -p $D
  DEP=/content/cache/depth/ep$ep/depths_fs0.5.npy; [ -s $DEP ] && ln -sf $DEP $D/depths_fs0.5.npy
  HG=""; [ $arm = on ] && HG=/content/hands/ep$ep/hands.npz
  label "handguard $arm ep$ep: perc2"
  s=$(date +%s)
  ( KF_MIN=120 EP=$ep OUT=$D SPLIT=public MESH_DIR=$LIB HAND_GUARD=$HG python $P/perc2.py > $D/log.txt 2>&1 ); rc=$?
  vf=$(python $GS/video_fit.py $ep $D $LIB $D/video_fit.json 3 2>> $D/video_fit.log | tail -1 | cut -c1-200)
  # world frame: the hands live in the step-3 track's world; perc2's VO must reproduce it
  wc=$(python -c "import numpy as np; a=np.load('$D/poses.npz')['world_T_cam']; b=np.load('/content/step3/ep$ep/poses.npz')['world_T_cam']; n=min(len(a),len(b)); print('world_T_cam max diff %.2e over %d frames' % (abs(a[:n]-b[:n]).max(), n))" 2>&1 | tail -1)
  python $P/identity_fix.py /content/t3/v/ep${ep}_c.mp4 /content/t3/calib.json $D $REPO_DIR/meshes/library_v3/wooden_piece_1.glb \
    $REPO_DIR/meshes/library_v3/wooden_piece_2.glb >> $D/identity_fix.log 2>&1 || log "$arm ep$ep: identity_fix FAILED" >> $J
  log "handguard $arm ep$ep rc=$rc $(( $(date +%s) - s )) s; $wc; guard $(tr -d '\n ' < $D/track_guard.json 2> /dev/null | cut -c1-400); idfix $(tr -d '\n ' < $D/identity_fix.json 2> /dev/null | cut -c1-120); video_fit $vf" >> $J
  rm -f $D/det_f*.npz
  bash $OPS/store.sh push-run > /dev/null 2>&1 || true
done

export MESH_DIR=$LIB ASSETS=/content/assets
python $P/make_assets.py $MESH_DIR $ASSETS >> $J 2>&1 || { log "make_assets FAILED" >> $J; exit 1; }
one() {   # $1 arm, $2 episode: mkref v2c on that arm's identity-fixed track, hands from hands_src
  local arm=$1 ep=$2 s=$(date +%s) R=/content/refs/perc2hg$1/ep$2
  mkdir -p $R; cp /content/hands/ep$ep/*.npz $R/
  ( export PERC=perc2 VARIANT=hg$arm PDIR=$O/$arm/ep$ep MKREF_ARGS="--wrist_cost 3.0" STOP_AFTER=reference SPLIT=public STEPS=0
    bash $P/pipeline_ep.sh $ep ) > /content/refs_${arm}_ep$ep.log 2>&1
  log "refs $arm ep$ep rc=$? in $(( ($(date +%s) - s) / 60 )) min: $(grep -a 'reference:\|qa_ref\|FAILED' /content/refs_${arm}_ep$ep.log | cut -c1-200 | tr '\n' ' ')" >> $J
  cp /content/refs_${arm}_ep$ep.log $R/pipeline_log.txt 2> /dev/null
}
label "handguard: mkref"
pids=()
for a in $ARMS; do
  arm=${a%%:*}; ep=${a#*:}
  if [ $ep != 23 ] && ! grep -q '"separated"' $O/$arm/ep$ep/track_guard.json 2> /dev/null; then
    log "refs $arm ep$ep skipped: the guard did not fire (track as step 3 up to GPU noise)" >> $J; continue
  fi
  one $arm $ep & pids+=($!)
done
[ ${#pids[@]} -gt 0 ] && wait "${pids[@]}"
for a in $ARMS; do rm -f $O/${a%%:*}/ep${a#*:}/depths_fs0.5.npy; done
log "handguard done: $(ls /content/refs/perc2hg*/ep*/processed/*/*/*.parquet 2> /dev/null | wc -l) references ($(el))" >> $J
bash $OPS/store.sh push-run > /dev/null 2>&1 || true
