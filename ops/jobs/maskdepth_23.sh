#!/bin/bash
# N1d: masked-depth FoundationPose registration of the carried board on public ep 23
# (docs/research/grasp-vision-2026-12-03/stepN1d_prereg.md). Owner, 14:00 UTC: "Go ahead" with the ~$0.35-0.45 check.
# Registers raw wooden_piece_1's dumped proposals (N1b guard_dump.npz) from the split / unsplit masks built by
# scripts/n1d_prep.py (HF store inputs/n1d-20261205/n1d_masks.npz), in four arms (A control, B mask-only split,
# C split + masked depth, D unsplit + masked depth). GT-free; no mocap on the box.
# Launch with SETUP=none:  ops/vast.sh SETUP=none create <offer> <run> 'bash ops/jobs/maskdepth_23.sh'
# NEEDS AN RTX PRO 6000 (sm_120 env snapshot). Output: /content/results/maskdepth/ep23/ -> HF store runs/<run_id>/.
. /content/v2d-track3/ops/box/lib.sh
set -u
J=/content/job.log; O=/content/results/maskdepth/ep23; mkdir -p $O
GS=$REPO_DIR/docs/research/grasp-vision-2026-12-03/scripts
SNAP=${SNAP:-pt2.11-cu130-py313-20261020}; ep=23
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
t0=$(date +%s); el() { echo "$(( ($(date +%s) - t0) / 60 )) min"; }
log "maskdepth_23 code $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD)" >> $J

label "n1d: env"
bash $OPS/fetch_env.sh $SNAP > /content/setup.log 2>&1 || {
  log "parallel env fetch FAILED ($(tail -2 /content/setup.log | tr '\n' ' ')); trying store.sh restore-env" >> $J
  bash $OPS/store.sh restore-env $SNAP >> /content/setup.log 2>&1 || { log "env restore FAILED" >> $J; exit 1; }; }
log "env: $(grep -a 'ENV-RESTORE-OK' /content/setup.log | tr '\n' ' ') ($(el))" >> $J
. /venv/main/bin/activate 2> /dev/null || true
label "n1d: data"
bash $REPO_DIR/pipeline/fetch_data.sh >> /content/setup.log 2>&1
log "data: $(tail -1 /content/setup.log | cut -c1-150) ($(el))" >> $J
mkdir -p /content/cache/depth/ep$ep /content/inputs
bash $OPS/fetch_file.sh cache/depth/public/ep$ep/depths_fs0.5.npy /content/cache/depth/ep$ep/depths_fs0.5.npy >> /content/setup.log 2>&1
bash $OPS/fetch_file.sh inputs/n1d-20261205/n1d_masks.npz /content/inputs/n1d_masks.npz >> /content/setup.log 2>&1
log "inputs: depth $([ -s /content/cache/depth/ep$ep/depths_fs0.5.npy ] && echo ok || echo MISSING), masks $([ -s /content/inputs/n1d_masks.npz ] && echo ok || echo MISSING) ($(el))" >> $J

label "n1d: register"
s=$(date +%s)
( EP=$ep OUT=$O MASKS=/content/inputs/n1d_masks.npz DEPTH=/content/cache/depth/ep$ep/depths_fs0.5.npy \
    MESH=$REPO_DIR/meshes/library_v2/wooden_piece_1.glb python $GS/n1d_register.py > $O/log.txt 2>&1 ); rc=$?
log "n1d register rc=$rc $(( $(date +%s) - s )) s: $(tail -1 $O/log.txt | cut -c1-200)" >> $J
cp /content/inputs/n1d_masks.npz $O/ 2> /dev/null
bash $OPS/store.sh push-run > /dev/null 2>&1 || true
log "maskdepth_23 done ($(el))" >> $J
