#!/bin/bash
# Milestone 5 gates: my programs5/ on the dev-gate seeds of all 8 dev tasks (PLAN.md, milestone 5).
# Usage: bash gates5.sh <suffix>   (outputs results/gate_<task>_dev_v5<suffix>/ and .log). This container, $0.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
KIT=/home/user/aebatirel/so101-home/v2d_demo
SUF=${1:-}
sha256sum "$HERE/lib5/__init__.py" > "$HERE/results/gates_v5${SUF}_lib5.sha256"
for ts in mug:93100 lid:91100 slot:92100 pour:90100 rack:94100; do
  t=${ts%%:*}; s=${ts##*:}; out=$HERE/results/gate_${t}_dev_v5${SUF}
  (cd "$KIT" && MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$KIT:$HERE timeout 7200 python3 -m sim.run_trials \
    --task ${t}_lib --n 20 --seed0 $s --workers 4 --out "$out" --opt "program=\"$HERE/programs5/$t.py\"" \
    strict=true time_limit=60 wall_limit=180 diagnostics=false 'api="v2"') > "$out.log" 2>&1
  echo "$t done: $(python3 -c "import json; s=json.load(open('$out/summary.json')); print(s.get('successes'), '/', s.get('n'), s.get('failures'))" 2>&1)"
done
for ts in tower:95100 drawer:96100 sorter:97100; do
  t=${ts%%:*}; s=${ts##*:}; out=$HERE/results/gate_${t}_dev_v5${SUF}
  (cd "$HERE" && MUJOCO_GL=egl PYTHONDONTWRITEBYTECODE=1 timeout 7200 python3 run_trials4.py \
    --task ../../../sealed/m4_tasks/$t.py --program programs5/$t.py --n 20 --seed0 $s --workers 4 --out "$out") > "$out.log" 2>&1
  echo "$t done: $(python3 -c "import json; s=json.load(open('$out/summary.json')); print(s.get('successes'), '/', s.get('n'), s.get('failures'))" 2>&1)"
done
echo ALL_GATES_DONE
