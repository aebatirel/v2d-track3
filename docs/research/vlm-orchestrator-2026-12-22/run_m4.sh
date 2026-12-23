#!/bin/bash
# Milestone 4 (PLAN.md): seven dev sessions of Gemma 4 31B, task text: the three held-out tasks (tower, drawer,
# sorter; built sealed) on library v4 and on v3.2 (control), and rack on v4. Four at a time (the model calls are
# serialized by run_vlm.py's cross-run gap; the trials' compute limit is wall-clock, so the CPUs are not
# oversubscribed). Then each best submission is scored once on its 100 final seeds, one after another.
cd "$(dirname "$0")"
M=gemini/gemma-4-31b-it
REP=${REP:-1}
echo "start $(date -u +%FT%TZ) repo $(git rev-parse --short HEAD)"
printf '%s\n' tower:text_v4 drawer:text_v4 sorter:text_v4 rack:text_v4 tower:text_v32 drawer:text_v32 sorter:text_v32 |
  xargs -P 4 -I{} bash -c 't=$(echo {} | cut -d: -f1); c=$(echo {} | cut -d: -f2); python3 -u run_vlm.py dev --model '$M' --task $t --cond $c --rep '$REP' > runs/dev_${t}_${c}_rep'$REP'.log 2>&1; echo "dev $t $c ended $(date -u +%TZ): $(tail -n 1 runs/dev_${t}_${c}_rep'$REP'.log)"'
for tc in tower:text_v4 drawer:text_v4 sorter:text_v4 rack:text_v4 tower:text_v32 drawer:text_v32 sorter:text_v32; do
  t=${tc%%:*}; c=${tc##*:}
  python3 -u run_vlm.py final --run runs/$c/gemini__gemma-4-31b-it/$t/rep$REP > runs/final_${t}_${c}_rep$REP.log 2>&1
  echo "final $t $c ended $(date -u +%TZ): $(tail -n 1 runs/final_${t}_${c}_rep$REP.log)"
done
echo "all done $(date -u +%FT%TZ)"
