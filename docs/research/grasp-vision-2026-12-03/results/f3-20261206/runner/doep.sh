#!/bin/bash
# doep.sh EP: hold list for one prepared episode, then its R0/R70/RS rollouts (one at a time)
G=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp; ep=$1
cd /home/user/v2d-track3 && python3 docs/research/grasp-vision-2026-12-03/scripts/f3_holds.py $G/f3/holds_ep$ep.json \
  $ep:$(ls -d $G/f3/arms/ep${ep}_copied/processed/*/robot_name=sharpa_wave):$G/f3/pm_targets_ep$ep.json > $G/f3/holds_ep$ep.log 2>&1 || { echo "$(date -u +%FT%TZ) HOLDS FAIL ep$ep" >> $G/f3/runs/queue.log; exit 1; }
python3 $G/f3/mkjobs.py $G/f3/holds_ep$ep.json 0.01 > $G/f3/jobs_ep$ep.txt
cd $G/f3 && P=1 bash runq.sh $G/f3/jobs_ep$ep.txt
