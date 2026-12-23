#!/bin/bash
# Milestone 4: re-runs (rep2) of the two text_v4 sessions that the runner of 162714f4 stopped on HTTP 429
# (tower: before any submission; sorter: at reply 10), on the fixed runner (b485e18b: 429 retries queue up).
# Same protocol, prompts, seeds and budgets. Then their finals.
cd "$(dirname "$0")"
M=gemini/gemma-4-31b-it
echo "start $(date -u +%FT%TZ) repo $(git rev-parse --short HEAD)"
printf '%s\n' tower sorter |
  xargs -P 2 -I{} bash -c 'python3 -u run_vlm.py dev --model '$M' --task {} --cond text_v4 --rep 2 > runs/dev_{}_text_v4_rep2.log 2>&1; echo "dev {} text_v4 rep2 ended $(date -u +%TZ): $(tail -n 1 runs/dev_{}_text_v4_rep2.log)"'
for t in tower sorter; do
  python3 -u run_vlm.py final --run runs/text_v4/gemini__gemma-4-31b-it/$t/rep2 > runs/final_${t}_text_v4_rep2.log 2>&1
  echo "final $t text_v4 rep2 ended $(date -u +%TZ): $(tail -n 1 runs/final_${t}_text_v4_rep2.log)"
done
echo "all done $(date -u +%FT%TZ)"
