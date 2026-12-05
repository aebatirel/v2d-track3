#!/bin/bash
# End-to-end pressure map on the newest tracks (stepE2E_prereg.md; written 2026-12-05 ~10:25 UTC, after that
# pre-registration and before any reference of the run exists; it changes no definition). One episode per call:
# - reference: runs/20261205-refsv2-7a819df/refs/perc2v2c/ep<N>/ (eps 0 and 11: the step 2 references,
#   runs/20261204-meshtrack2-3c18f06/refs/perc2mc/ep<N>/);
# - poses: the board-fixed track of the same run (results/idfix/ep<N>/poses.npz) when the box wrote one, else the step 3
#   v2 track (runs/20261204-meshtrack2-3c18f06/results/meshtrack/v2/ep<N>/poses.npz). The fix renamed the boards in the
#   track itself before mkref, so the diagnostic needs no --gt_alias;
# - hands: the G1 MediaPipe hands (dev 24: the 24 Oct hands), as step 1.
# Then pressure_map.py (inference as step 1) writes $W/pm_ep<N>.json.
# Usage: W=<scratch> PY=<python> BOX=<WiLoR/HACO dir> GT=<T3 public> SCANS=<scan root> bash e2e_run.sh <ep>
set -u
ep=$1; HERE=$(cd "$(dirname "$0")" && pwd); LIB=$(cd "$HERE/../../../.." && pwd)/meshes/library_v2
$PY -I - "$W" $ep <<'PYEOF' || { echo "ep$ep: inputs not available"; exit 1; }
import json, sys
import huggingface_hub as h
W, ep = sys.argv[1], int(sys.argv[2])
REPO, RUN, TRK = 'aebatirel/v2d-store', '20261205-refsv2-7a819df', '20261204-meshtrack2-3c18f06'
api = h.HfApi()
rrun, var = (TRK, 'perc2mc') if ep in (0, 11) else (RUN, 'perc2v2c')
seq = f'runs/{rrun}/refs/{var}/ep{ep}/processed/sequence_id=t3_ep{ep:03d}/robot_name=sharpa_wave'
pq = [f.path for f in api.list_repo_tree(REPO, path_in_repo=seq, repo_type='dataset') if f.path.endswith('.parquet')]
assert pq, 'no reference parquet'
get = lambda p: h.hf_hub_download(REPO, p, repo_type='dataset', local_dir=f'{W}/in')  # noqa: E731
ref = get(pq[0])
try:
    poses = get(f'runs/{RUN}/results/idfix/ep{ep}/poses.npz'); src = 'board-fixed'
except Exception:
    poses = get(f'runs/{TRK}/results/meshtrack/v2/ep{ep}/poses.npz'); src = 'v2'
hands = get('runs/20261024-w1-37cc551/refs/perc2mck/ep24/hands.npz' if ep == 24 else f'runs/20261025-g1-022fece/refs/perc2m/ep{ep}/hands.npz')
json.dump({str(ep): {'ref': ref, 'hands': hands, 'poses': poses, 'poses_source': src}}, open(f'{W}/e2e_ep{ep}.json', 'w'), indent=1)
print(f'ep{ep}: inputs ok ({src}; {pq[0].rsplit("/", 1)[1]})')
PYEOF
OMP_NUM_THREADS=${THREADS:-2} $PY $HERE/pressure_map.py --box $BOX --split $W/e2e_ep$ep.json --gt $GT --scans $SCANS \
  --lib $LIB --scan_fit --out $W/pm_ep$ep.json > $W/pm_ep$ep.log 2>&1 && echo "ep$ep: done" || echo "ep$ep: pressure map FAILED"
