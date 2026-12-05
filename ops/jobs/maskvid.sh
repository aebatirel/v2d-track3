#!/bin/bash
# Step C of the 2026-12-05 next steps (owner: "Okay go ahead with all", GPU about $1-2 as stated). Pre-registration:
# docs/research/grasp-vision-2026-12-03/stepC_prereg.md.
# Ground-truth-free object masks on the colour camera a for the 20 public episodes of step 3
# (scripts/mask_video.py: Grounding DINO frame-0 box per object name, then SAM2.1 video propagation). No tracking here:
# the 45 step-3 tracks are rendered and scored against these masks on the agent's CPU afterwards.
# Launch with SETUP=none:  ops/vast.sh SETUP=none create <offer> <run> 'bash ops/jobs/maskvid.sh'
# GPU: any sm_120 card (the env snapshot is built for sm_120); SAM2-L on ~400 frames at 1014 x 760 fits in 32 GB.
# Outputs: /content/results/masks/ep<N>/ (masks.npz, prompts.json, f0.jpg, log.txt) -> HF store runs/<run_id>/.
. /content/v2d-track3/ops/box/lib.sh
set -u
J=/content/job.log; O=/content/results/masks; mkdir -p $O
GS=$REPO_DIR/docs/research/grasp-vision-2026-12-03/scripts
EPS=${EPS:-"0 11 2 12 13 18 21 22 23 24 26 27 31 39 40 41 42 43 44 45"}
SNAP=${SNAP:-pt2.11-cu130-py313-20261020}
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
t0=$(date +%s); el() { echo "$(( ($(date +%s) - t0) / 60 )) min"; }
log "maskvid code $(cat $REPO_DIR/COMMIT 2> /dev/null || git -C $REPO_DIR rev-parse HEAD), episodes [$EPS]" >> $J

label "maskvid: env"
bash $OPS/fetch_env.sh $SNAP > /content/setup.log 2>&1 || {
  log "parallel env fetch FAILED ($(tail -2 /content/setup.log | tr '\n' ' ')); trying store.sh restore-env" >> $J
  bash $OPS/store.sh restore-env $SNAP >> /content/setup.log 2>&1 || { log "env restore FAILED" >> $J; exit 1; }; }
log "env: $(grep -a 'ENV-RESTORE-OK' /content/setup.log | tr '\n' ' ') ($(el))" >> $J
. /venv/main/bin/activate 2> /dev/null || true
label "maskvid: data"
bash $REPO_DIR/pipeline/fetch_data.sh >> /content/setup.log 2>&1
log "data: $(tail -1 /content/setup.log | cut -c1-150) ($(el))" >> $J
ensure_gdino $J
mkdir -p /content/ckpt
[ -s /content/ckpt/sam2.1_hiera_large.pt ] || curl -sSL -o /content/ckpt/sam2.1_hiera_large.pt \
  https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_large.pt
python -c "import sam2, torch; print('sam2 ok', torch.cuda.get_device_name(0), torch.cuda.get_arch_list())" >> $J 2>&1

for ep in $EPS; do
  label "maskvid ep$ep"
  D=$O/ep$ep; mkdir -p $D; s=$(date +%s)
  python $GS/mask_video.py $ep $D 0.5 > $D/log.txt 2>&1; rc=$?
  log "maskvid ep$ep rc=$rc $(( $(date +%s) - s )) s; $(grep -a 'prompts\|mask area' $D/log.txt | cut -c1-260 | tr '\n' ' ')" >> $J
  bash $OPS/store.sh push-run > /dev/null 2>&1 || true
done
log "maskvid done: $(ls $O/ep*/masks.npz 2> /dev/null | wc -l) episodes ($(el))" >> $J
bash $OPS/store.sh push-run > /dev/null 2>&1 || true
