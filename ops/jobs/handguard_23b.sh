#!/bin/bash
# N1b: candidate dump + grip-consistency acceptance on public ep 23 (docs/research/grasp-vision-2026-12-03/
# stepN1b_prereg.md). Owner, 13:11 UTC: "Do whats neccesary" after the N1 result and the ~$0.4 plan.
# One perc2 arm, grip/ep23: library_v2, TRACK_GUARD=1, HAND_GUARD = the G1 MediaPipe hands, HAND_GUARD_GRIP=1 (accept a
# re-detection only if the wrist sits on it within 5 cm of where it sat during the hold), GUARD_DUMP=1 (every 3rd frame
# of the 100 after the separation, register each of the 8 best proposals and save it to guard_dump.npz; analysis only,
# the track does not change). FoundationPose registration starts from scratch for each mask, so the dump does not
# depend on the arm's tracking state. Then video_fit, identity_fix, the world-frame check and mkref v2c.
# Launch with SETUP=none:  ops/vast.sh SETUP=none create <offer> <run> 'bash ops/jobs/handguard_23b.sh'
# NEEDS AN RTX PRO 6000 (sm_120 env snapshot). Outputs: /content/results/handguard/grip/ep23/ and
# /content/refs/perc2hggrip/ep23/ -> HF store runs/<run_id>/.
. /content/v2d-track3/ops/box/lib.sh
set -u
P=$REPO_DIR/pipeline; J=/content/job.log; O=/content/results/handguard; mkdir -p $O
GS=$REPO_DIR/docs/research/grasp-vision-2026-12-03/scripts
LIB=$REPO_DIR/meshes/library_v2; SNAP=${SNAP:-pt2.11-cu130-py313-20261020}; TRK=${TRK:-20261204-meshtrack2-3c18f06}
ep=23; HS=runs/20261025-g1-022fece/refs/perc2m/ep23
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
t0=$(date +%s); el() { echo "$(( ($(date +%s) - t0) / 60 )) min"; }
log "handguard_23b code $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD)" >> $J

label "hg23b: env"
bash $OPS/fetch_env.sh $SNAP > /content/setup.log 2>&1 || {
  log "parallel env fetch FAILED ($(tail -2 /content/setup.log | tr '\n' ' ')); trying store.sh restore-env" >> $J
  bash $OPS/store.sh restore-env $SNAP >> /content/setup.log 2>&1 || { log "env restore FAILED" >> $J; exit 1; }; }
log "env: $(grep -a 'ENV-RESTORE-OK' /content/setup.log | tr '\n' ' ') ($(el))" >> $J
. /venv/main/bin/activate 2> /dev/null || true
label "hg23b: data"
bash $P/fetch_data.sh >> /content/setup.log 2>&1
log "data: $(tail -1 /content/setup.log | cut -c1-150) ($(el))" >> $J
ensure_gdino $J
pip install -q fast_simplification manifold3d >> $J 2>&1 || true
mkdir -p /content/hands/ep$ep /content/cache/depth/ep$ep /content/step3/ep$ep
for f in hands.npz hands_refined.npz; do bash $OPS/fetch_file.sh $HS/$f /content/hands/ep$ep/$f >> /content/setup.log 2>&1; done
bash $OPS/fetch_file.sh cache/depth/public/ep$ep/depths_fs0.5.npy /content/cache/depth/ep$ep/depths_fs0.5.npy >> /content/setup.log 2>&1
bash $OPS/fetch_file.sh runs/$TRK/results/meshtrack/v2/ep$ep/poses.npz /content/step3/ep$ep/poses.npz >> /content/setup.log 2>&1
log "ep$ep inputs: hands $(ls /content/hands/ep$ep/*.npz 2> /dev/null | wc -l)/2, depth $([ -s /content/cache/depth/ep$ep/depths_fs0.5.npy ] && echo ok || echo MISSING)" >> $J

D=$O/grip/ep$ep; mkdir -p $D; ln -sf /content/cache/depth/ep$ep/depths_fs0.5.npy $D/depths_fs0.5.npy
label "hg23b: perc2 grip+dump"
s=$(date +%s)
( KF_MIN=120 EP=$ep OUT=$D SPLIT=public MESH_DIR=$LIB HAND_GUARD=/content/hands/ep$ep/hands.npz HAND_GUARD_GRIP=1 GUARD_DUMP=1 \
    python $P/perc2.py > $D/log.txt 2>&1 ); rc=$?
vf=$(python $GS/video_fit.py $ep $D $LIB $D/video_fit.json 3 2>> $D/video_fit.log | tail -1 | cut -c1-200)
wc=$(python -c "import numpy as np; a=np.load('$D/poses.npz')['world_T_cam']; b=np.load('/content/step3/ep$ep/poses.npz')['world_T_cam']; n=min(len(a),len(b)); print('world_T_cam max diff %.2e over %d frames' % (abs(a[:n]-b[:n]).max(), n))" 2>&1 | tail -1)
python $P/identity_fix.py /content/t3/v/ep${ep}_c.mp4 /content/t3/calib.json $D $REPO_DIR/meshes/library_v3/wooden_piece_1.glb \
  $REPO_DIR/meshes/library_v3/wooden_piece_2.glb >> $D/identity_fix.log 2>&1 || log "identity_fix FAILED" >> $J
log "hg23b grip ep$ep rc=$rc $(( $(date +%s) - s )) s; $wc; dump $(grep -a 'guard dump' $D/log.txt | cut -c1-80); guard $(python -c "import json; g=json.load(open('$D/track_guard.json')); print({k: v for k, v in g.items() if k != 'hand_guard'}, [e for e in g.get('hand_guard', []) if e['event'] != 'candidate'])" 2>&1 | cut -c1-500); idfix $(tr -d '\n ' < $D/identity_fix.json 2> /dev/null | cut -c1-120); video_fit $vf" >> $J
rm -f $D/det_f*.npz
bash $OPS/store.sh push-run > /dev/null 2>&1 || true

label "hg23b: mkref"
export MESH_DIR=$LIB ASSETS=/content/assets
python $P/make_assets.py $MESH_DIR $ASSETS >> $J 2>&1 || { log "make_assets FAILED" >> $J; exit 1; }
R=/content/refs/perc2hggrip/ep$ep; mkdir -p $R; cp /content/hands/ep$ep/*.npz $R/
s=$(date +%s)
( export PERC=perc2 VARIANT=hggrip PDIR=$D MKREF_ARGS="--wrist_cost 3.0" STOP_AFTER=reference SPLIT=public STEPS=0
  bash $P/pipeline_ep.sh $ep ) > /content/refs_grip_ep$ep.log 2>&1
log "refs grip ep$ep rc=$? in $(( ($(date +%s) - s) / 60 )) min: $(grep -a 'reference:\|qa_ref\|FAILED' /content/refs_grip_ep$ep.log | cut -c1-200 | tr '\n' ' ')" >> $J
cp /content/refs_grip_ep$ep.log $R/pipeline_log.txt 2> /dev/null
rm -f $D/depths_fs0.5.npy
log "handguard_23b done ($(el))" >> $J
bash $OPS/store.sh push-run > /dev/null 2>&1 || true
