#!/bin/bash
# Milestone 2 (PLAN.md): six dev sessions (lid, slot, pour x text, video_goal), three at a time, then each best
# submission scored once on its 100 final seeds, one task after another.
cd "$(dirname "$0")"
M=gemini/gemma-4-31b-it
echo "start $(date -u +%FT%TZ) repo $(git rev-parse --short HEAD)"
printf '%s\n' "lid text" "lid video_goal" "slot text" "slot video_goal" "pour text" "pour video_goal" |
  xargs -P 3 -L 1 bash -c 'python3 -u run_vlm.py dev --model '$M' --task $0 --cond $1 --rep 1 > runs/dev_${0}_${1}_rep1.log 2>&1; echo "dev $0 $1 ended $(date -u +%TZ): $(tail -n 1 runs/dev_${0}_${1}_rep1.log)"'
for t in lid slot pour; do for c in text video_goal; do
  r=runs/$c/gemini__gemma-4-31b-it/$t/rep1
  python3 -u run_vlm.py final --run $r > runs/final_${t}_${c}_rep1.log 2>&1
  echo "final $t $c ended $(date -u +%TZ): $(tail -n 1 runs/final_${t}_${c}_rep1.log)"
done; done
echo "all done $(date -u +%FT%TZ)"
