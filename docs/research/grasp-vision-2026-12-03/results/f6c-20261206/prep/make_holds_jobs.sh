#!/bin/bash
# F6c: hold list (f3_holds.py --no_pm, all 20 eval episodes, F6c pm targets) and the job list (C6, P6 per included hold).
G=$G; W=$G/f6c
S=/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts
SPEC=""; for ep in 1 3 5 6 8 10 14 15 16 19 20 25 28 30 32 33 35 36 37 38; do
  H=$(ls -d $W/arms/ep${ep}_copied/processed/*/robot_name=sharpa_wave | head -1); SPEC="$SPEC $ep:$H:$W/pm_targets_ep$ep.json"; done
$G/venv/bin/python $S/f3_holds.py --no_pm $W/holds.json $SPEC > $W/holds.log 2>&1 || { echo holds FAILED; exit 1; }
$G/venv/bin/python - <<PY
import json
H = json.load(open('$W/holds.json')); L = []
for ep in sorted(H, key=int):
    for h in H[ep]:
        if not h['included']: continue
        b = f"$W {ep} {h['phase']} {h['g']} 0.002"
        L += [f"{b} C6 --arms G1,G2,G4,G5", f"{b} P6 --arms G1,G2,G4,G5 --squeeze_model patch"]
open('$W/jobs.txt', 'w').write('\n'.join(L) + '\n'); print(len(L), 'jobs')
PY
