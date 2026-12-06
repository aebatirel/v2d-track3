#!/bin/bash
# After the box run: fetch ep18/24/39 + mano_aux.npz from the store (scratchpad only; MANO-derived, never git), then
# score C1/C3 and C2/P3. Usage: bash fetch_score.sh <RUN_ID> <TAG>
set -eu
RUN=$1; TAG=$2
S=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp
PY=$S/venv/bin/python; R=/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts
BOX=$S/mano/box/$RUN; mkdir -p $BOX $S/mano/out/$TAG
export HF_TOKEN=hf_dummy_proxy_replaces
for f in ep18.npz ep24.npz ep39.npz mano_aux.npz; do
  [ -s $BOX/wilor_haco/$f ] || $PY -I -c "
import sys, huggingface_hub as h
h.hf_hub_download('aebatirel/v2d-store', f'runs/{sys.argv[1]}/results/gcp_p1_mano/wilor_haco/{sys.argv[2]}', repo_type='dataset', local_dir=sys.argv[3])
" $RUN $f $S/mano/box/dl
  [ -s $BOX/wilor_haco/$f ] || { mkdir -p $BOX/wilor_haco; mv $S/mano/box/dl/runs/$RUN/results/gcp_p1_mano/wilor_haco/$f $BOX/wilor_haco/; }
done
ls -la $BOX/wilor_haco
cd $S/mano/out/$TAG
$PY $R/score_c1_mano.py --box $BOX/wilor_haco --inputs $S/mano/inputs.json --gt $S/t3/track_3/public \
  --meshes $S/t3mesh/track_3/public/mesh --out c1_score.json --dump dump 2>&1 | tail -40
$PY $R/score_c2_lp.py --dump dump --inputs $S/mano/inputs.json --gt $S/t3/track_3/public \
  --meshes $S/t3mesh/track_3/public/mesh --out c2_score.json \
  --egotac $S/p1/runs/20261203-gcpP1-7819f8a/results/gcp_p1/egotac/t3 2>&1 | tail -60
