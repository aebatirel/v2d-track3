#!/bin/bash
# Fresh-split scoring of the pre-registered hand-fit test (fit_prereg.md), one episode at a time as the box's
# references reach the store (written 2026-12-04 ~21:12 UTC, after the pre-registration commit 4faaf70; it changes
# no definition). Per episode: fetch the reference parquet of run 20261204-refsfresh-4b37922 and the G1 poses / hands,
# write fresh_ep<N>.json, run score_fit.py with the frozen setting. merge_fresh.py then pools all episodes with
# score_fit.summarise() and verdict().
# Usage: bash fresh_run.sh <scratch dir> <ep> [<ep> ...]   (needs $PY with huggingface_hub, torch, trimesh)
set -u
W=$1; shift; HERE=$(cd "$(dirname "$0")" && pwd)
RUN=20261204-refsfresh-4b37922; SRC=20261025-g1-022fece; CFG='{"w2d": 4.0, "tcap_mm": 30}'
for ep in "$@"; do
  $PY -I - "$W" $ep $RUN $SRC <<'PYEOF' || { echo "ep$ep: inputs not available"; continue; }
import json, sys
import huggingface_hub as h
W, ep, run, src = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
api = h.HfApi()
seq = f'runs/{run}/refs/perc2mc/ep{ep}/processed/sequence_id=t3_ep{ep:03d}/robot_name=sharpa_wave'
pq = [f.path for f in api.list_repo_tree('aebatirel/v2d-store', path_in_repo=seq, repo_type='dataset') if f.path.endswith('.parquet')]
assert pq, 'no reference parquet yet'
ref = h.hf_hub_download('aebatirel/v2d-store', pq[0], repo_type='dataset', local_dir=f'{W}/in')
get = lambda p: h.hf_hub_download('aebatirel/v2d-store', f'runs/{src}/{p}', repo_type='dataset', local_dir=f'{W}/in')
spec = {str(ep): {'ref': ref, 'hands': get(f'refs/perc2m/ep{ep}/hands.npz'), 'poses': get(f'perc2m/ep{ep}/poses.npz')}}
json.dump(spec, open(f'{W}/fresh_ep{ep}.json', 'w'), indent=1)
print(f'ep{ep}: inputs ok ({pq[0].rsplit("/", 1)[1]})')
PYEOF
  OMP_NUM_THREADS=${THREADS:-2} $PY $HERE/score_fit.py --box $BOX --split $W/fresh_ep$ep.json --gt $GT --meshes $MESHES \
    --out $W/fit_fresh_ep$ep.json --cfg "$CFG" > $W/fit_fresh_ep$ep.log 2>&1 && echo "ep$ep: scored" || echo "ep$ep: scoring FAILED"
done
