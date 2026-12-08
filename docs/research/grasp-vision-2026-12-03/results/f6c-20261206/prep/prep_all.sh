#!/bin/bash
export W=$G/f6c SPY=$G/venv/bin/python KIT=$G/n1f/dry/kit/v2d_submission_kit
echo "10 14 15 16 19 20 25 30 32 33 35 36 37 38" | tr ' ' '\n' | xargs -P 2 -I{} bash /home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts/f6e_prep.sh {}
echo "$(date -u +%FT%TZ) ALLDONE" >> $G/f6c/prep.log
