#!/bin/bash
# Fetch the Hands23 outputs of a run from the store (scratchpad only: result.json is 3 MB for Track 3 and 21 MB for
# Track 2, so it stays in the store) and score them. Needs the public Track 3 parquets / meshes and the P1 SOMA-X and
# EgoTac outputs in the scratchpad, as for the MANO stage. Usage: bash fetch_score.sh <RUN_ID>
set -eu
RUN=$1
S=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp
PY=$S/venv/bin/python; R=/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts
P1=$S/p1/runs/20261203-gcpP1-7819f8a/results/gcp_p1
OUT=$S/h23run/score; mkdir -p $OUT
export HF_TOKEN=hf_dummy_proxy_replaces HF_HUB_DISABLE_PROGRESS_BARS=1
for d in t3 t2; do
  $PY -I -c "
import sys, huggingface_hub as h
h.hf_hub_download('aebatirel/v2d-store', f'runs/{sys.argv[1]}/results/gcp_p1_hands23/hands23/{sys.argv[2]}/result.json',
                  repo_type='dataset', local_dir=sys.argv[3])" $RUN $d $S/h23run
done
H=$S/h23run/runs/$RUN/results/gcp_p1_hands23/hands23
cd $OUT
# pre-registered (2026-12-04, before any Hands23 output)
$PY $R/score_t3_hands23.py --hands23 $H/t3/result.json --t3 $S/t3/track_3/public --inputs $S/mano/inputs.json \
  --meshes $S/t3mesh/track_3/public/mesh --out t3_hands23_score.json 2>&1 | tail -20
# pre-registered (2026-12-03)
$PY $R/score_t2_vision.py --soma $P1/soma_t2_v2 --egotac $P1/egotac/t2 --hands23 $H/t2/result.json \
  --out t2_vision_h23.json 2>&1 | tail -30
# POST-HOC checks, written after the results
$PY $R/diag_t2_hands23_baselines.py --soma $P1/soma_t2_v2 --hands23 $H/t2/result.json --out t2_hands23_baselines.json
$PY $R/diag_far_hands_table.py --box $S/mano/box/20261204-gcpP1mano2-717e879/wilor_haco --hands23 $H/t3/result.json \
  --inputs $S/mano/inputs.json --gt $S/t3/track_3/public --meshes $S/t3mesh/track_3/public/mesh \
  --out diag_far_hands_table.json | tail -20
