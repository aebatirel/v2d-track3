#!/bin/bash
# Steps 2 + 3 of docs/research/grasp-vision-2026-12-03/tracking-physics-ideas.md (owner go-ahead 2026-12-04 ~21:55 UTC,
# "you can go ahead with your steps", for the stated $1.3-2.3). Pre-registration: step3_prereg.md there.
# (3) Re-track the 20 public episodes once per tracking-template mesh variant (ARMS; meshes/variants_20261204, built by
#     scripts/mesh_variants.py), each with today's perc2 defaults (on-table rule, gated re-proposal, TRACK_GUARD=1), and
#     score each track's fit to its own stereo depth (scripts/video_fit.py; no ground truth). Mocap is read only later,
#     on the agent's CPU, by scripts/traj_decomp.py.
# (2) mkref references (variant mc, as gcp_refs_fresh.sh) for public episodes 0 and 11 on the v2 arm's new tracks, with
#     the G1 MediaPipe hands reused (hands do not depend on the object track).
# Launch with SETUP=none:  ops/vast.sh SETUP=none create <offer> <run> 'bash ops/jobs/meshtrack.sh'
# NEEDS AN RTX PRO 6000 (96 GB, sm_120). Box 64145216, an RTX 4090, failed on 2026-12-04 for two reasons. The env
# snapshot is compiled with TORCH_CUDA_ARCH_LIST=12.0 only (nvdiffrast CUDA error 209; rebuilt by hand on the box with
# CPATH=.../site-packages/nvidia/cu13/include). After that rebuild, perc2 ran out of GPU memory on 24 GB (episode 0).
# Outputs: /content/results/meshtrack/<arm>/ep<N>/ (poses.npz, poses_world_vo.npz, log.txt, video_fit.json; depth and
# detection dumps removed) and /content/refs/perc2mc/ep{0,11}/ -> HF store runs/<run_id>/.
. /content/v2d-track3/ops/box/lib.sh
set -u
P=$REPO_DIR/pipeline; J=/content/job.log; O=/content/results/meshtrack; mkdir -p $O
GS=$REPO_DIR/docs/research/grasp-vision-2026-12-03/scripts
EPS=${EPS:-"0 11 2 12 13 18 21 22 23 24 26 27 31 39 40 41 42 43 44 45"}
ARMS=${ARMS:-"v2:$REPO_DIR/meshes/library_v2 v5mix:$REPO_DIR/meshes/variants_20261204/v5mix obb:$REPO_DIR/meshes/variants_20261204/obb"}
V5EPS=${V5EPS:-"11 12 13 18 21 22 26 27 31 39 40"}   # episodes with a v5 object (blue / beige cup, pan, sweeper, rack, pitcher)
REF_EPS=${REF_EPS:-"0 11"}; SRC=${SRC:-20261025-g1-022fece}; SNAP=${SNAP:-pt2.11-cu130-py313-20261020}
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
t0=$(date +%s); el() { echo "$(( ($(date +%s) - t0) / 60 )) min"; }
log "meshtrack code $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD), episodes [$EPS], arms [${ARMS//$REPO_DIR\//}]" >> $J

label "meshtrack: env"
bash $OPS/fetch_env.sh $SNAP > /content/setup.log 2>&1 || {
  log "parallel env fetch FAILED ($(tail -2 /content/setup.log | tr '\n' ' ')); trying store.sh restore-env" >> $J
  bash $OPS/store.sh restore-env $SNAP >> /content/setup.log 2>&1 || { log "env restore FAILED" >> $J; exit 1; }; }
log "env: $(grep -a 'ENV-RESTORE-OK' /content/setup.log | tr '\n' ' ') ($(el))" >> $J
. /venv/main/bin/activate 2> /dev/null || true
label "meshtrack: data"
bash $P/fetch_data.sh >> /content/setup.log 2>&1
log "data: $(tail -1 /content/setup.log | cut -c1-150) ($(el))" >> $J
ensure_gdino $J
pip install -q fast_simplification manifold3d >> $J 2>&1 || true

refs() {   # mkref for one episode on the v2 arm's track (as gcp_refs_fresh.sh one())
  local ep=$1 s=$(date +%s) D=$O/v2/ep$1
  mkdir -p /content/refs/perc2mc/ep$ep
  for f in hands.npz hands_refined.npz; do
    bash $OPS/fetch_file.sh runs/$SRC/refs/perc2m/ep$ep/$f /content/refs/perc2mc/ep$ep/$f >> $J 2>&1
  done
  ( export PERC=perc2 VARIANT=mc PDIR=$D MKREF_ARGS="--wrist_cost 3.0" STOP_AFTER=reference SPLIT=public STEPS=0
    export MESH_DIR=$REPO_DIR/meshes/library_v2 ASSETS=/content/assets; bash $P/pipeline_ep.sh $ep ) > /content/refs_ep$ep.log 2>&1
  log "refs ep$ep rc=$? in $(( ($(date +%s) - s) / 60 )) min: $(grep -a 'reference:\|qa_ref\|FAILED' /content/refs_ep$ep.log | cut -c1-200 | tr '\n' ' ')" >> $J
  cp /content/refs_ep$ep.log /content/refs/perc2mc/ep$ep/pipeline_log.txt 2> /dev/null
}

for ep in $EPS; do
  label "meshtrack ep$ep: depth"
  DEP=/content/cache/depth/ep$ep/depths_fs0.5.npy
  bash $OPS/fetch_file.sh cache/depth/public/ep$ep/depths_fs0.5.npy $DEP >> $J 2>&1
  [ -s $DEP ] || log "meshtrack ep$ep: no stored depth (perc2 computes it, slower)" >> $J
  for a in $ARMS; do
    arm=${a%%:*}; M=${a#*:}; D=$O/$arm/ep$ep; mkdir -p $D
    if [ $arm = v5mix ] && [[ " $V5EPS " != *" $ep "* ]] && [ -s $O/v2/ep$ep/poses.npz ]; then
      # no v5 object here: v5mix's meshes are byte-identical copies of library_v2 (checked 2026-12-04), so reuse v2
      cp -r $O/v2/ep$ep/. $D/ && echo "reused v2 (identical meshes)" > $D/SAME_AS_V2
      log "meshtrack ep$ep v5mix = v2 (identical meshes, not re-tracked)" >> $J; continue
    fi
    [ -s $DEP ] && ln -sf $DEP $D/depths_fs0.5.npy
    label "meshtrack ep$ep $arm"
    s=$(date +%s)
    ( KF_MIN=120 EP=$ep OUT=$D SPLIT=public MESH_DIR=$M python $P/perc2.py > $D/log.txt 2>&1 ); rc=$?
    vf=$(python $GS/video_fit.py $ep $D $M $D/video_fit.json 3 2>> $D/video_fit.log | tail -1 | cut -c1-200)
    log "meshtrack ep$ep $arm rc=$rc $(( $(date +%s) - s )) s; video_fit $vf" >> $J
    rm -f $D/depths_fs0.5.npy $D/det_f*.npz
  done
  if [[ " $REF_EPS " == *" $ep "* ]]; then
    [ -d /content/assets ] || MESH_DIR=$REPO_DIR/meshes/library_v2 python $P/make_assets.py $REPO_DIR/meshes/library_v2 /content/assets >> $J 2>&1
    [ -s $DEP ] && ln -sf $DEP $O/v2/ep$ep/depths_fs0.5.npy
    refs $ep
    rm -f $O/v2/ep$ep/depths_fs0.5.npy
  fi
  rm -f $DEP
  bash $OPS/store.sh push-run > /dev/null 2>&1 || true
done
log "meshtrack done: $(ls $O/*/ep*/poses.npz 2> /dev/null | wc -l) tracks, $(ls /content/refs/perc2mc/ep*/processed/*/*/*.parquet 2> /dev/null | wc -l) references ($(el))" >> $J
bash $OPS/store.sh push-run > /dev/null 2>&1 || true
