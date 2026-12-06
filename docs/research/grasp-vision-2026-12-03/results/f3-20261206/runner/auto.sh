#!/bin/bash
# auto.sh: for each remaining episode, wait for its prep "DONE" line, then run doep.sh (holds + rollouts). Ends after ALLDONE.
G=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp
left="22 23 24 26 41 42 43 44 45"
while [ -n "$(echo $left)" ]; do
  for ep in $left; do
    if grep -q " ep$ep DONE" $G/f3/prep.log; then bash $G/f3/doep.sh $ep; left=$(echo $left | tr ' ' '\n' | grep -vx $ep | tr '\n' ' '); fi
  done
  if grep -q ALLDONE $G/f3/prep.log; then
    for ep in $left; do echo "$(date -u +%FT%TZ) PREP MISSING ep$ep" >> $G/f3/runs/queue.log; done; break; fi
  sleep 20
done
echo "$(date -u +%FT%TZ) AUTODONE" >> $G/f3/runs/queue.log
