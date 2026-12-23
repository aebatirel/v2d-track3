#!/bin/bash
# Milestone 3 (PLAN.md): three dev sessions on library v3.2 (rack held out; pour and slot now dev tasks), all at
# once, then each best submission scored once on its 100 final seeds, one task after another.
cd "$(dirname "$0")"
M=gemini/gemma-4-31b-it
REP=${REP:-1}
echo "start $(date -u +%FT%TZ) repo $(git rev-parse --short HEAD)"
printf '%s\n' rack pour slot |
  xargs -P 3 -I{} bash -c 'python3 -u run_vlm.py dev --model '$M' --task {} --cond text_v32 --rep '$REP' > runs/dev_{}_text_v32_rep'$REP'.log 2>&1; echo "dev {} ended $(date -u +%TZ): $(tail -n 1 runs/dev_{}_text_v32_rep'$REP'.log)"'
for t in rack pour slot; do
  python3 -u run_vlm.py final --run runs/text_v32/gemini__gemma-4-31b-it/$t/rep$REP > runs/final_${t}_text_v32_rep$REP.log 2>&1
  echo "final $t ended $(date -u +%TZ): $(tail -n 1 runs/final_${t}_text_v32_rep$REP.log)"
done
echo "all done $(date -u +%FT%TZ)"
