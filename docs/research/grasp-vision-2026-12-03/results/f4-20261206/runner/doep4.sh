#!/bin/bash
# doep4.sh EP: F4 fresh-hold list for one prepared episode (f3_holds.py), then its rollouts (one at a time):
#   F  = 2 ms, --arms G1,G2,G3 (H1 outcome = G1; H3c = G3 vs G1);  FC = 10 ms, --arms G1,G2,G3 --close_speed 0.05 (descriptive)
G=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp; ep=$1; W=$G/f4
cd /home/user/v2d-track3 && python3 docs/research/grasp-vision-2026-12-03/scripts/f3_holds.py $W/holds_ep$ep.json \
  $ep:$(ls -d $W/arms/ep${ep}_copied/processed/*/robot_name=sharpa_wave):$W/pm_targets_ep$ep.json > $W/holds_ep$ep.log 2>&1 || { echo "$(date -u +%FT%TZ) HOLDS FAIL ep$ep" >> $W/queue.log; exit 1; }
python3 -c "
import json; H=json.load(open('$W/holds_ep$ep.json'))
for ep, rows in H.items():
    for r in rows:
        if r['included']:
            print(f\"$W {ep} {r['phase']} {r['g']} 0.002 F --arms G1,G2,G3\")
            print(f\"$W {ep} {r['phase']} {r['g']} 0.01 FC --arms G1,G2,G3 --close_speed 0.05\")
" > $W/jobs_ep$ep.txt
P=1 bash $W/runq4.sh $W/jobs_ep$ep.txt
