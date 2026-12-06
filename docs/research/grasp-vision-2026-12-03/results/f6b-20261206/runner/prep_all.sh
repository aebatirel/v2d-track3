#!/bin/bash
export W=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp/f6e SPY=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp/venv/bin/python KIT=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp/n1f/dry/kit/v2d_submission_kit
echo "1 3 5 6 8 28" | tr ' ' '\n' | xargs -P 1 -I{} bash /home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts/f6e_prep.sh {}
echo "$(date -u +%FT%TZ) ALLDONE" >> /tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp/f6e/prep.log
