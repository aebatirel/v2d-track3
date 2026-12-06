#!/bin/bash
# auto4.sh: for each fresh episode, wait for its prep "DONE" line, then run doep4.sh. Ends after ALLDONE.
G=/tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp
left="2 12 21 27 31"
while [ -n "$(echo $left)" ]; do
  for ep in $left; do
    if grep -q " ep$ep DONE" $G/f4/prep.log; then bash $G/f4/doep4.sh $ep; left=$(echo $left | tr ' ' '\n' | grep -vx $ep | tr '\n' ' '); fi
  done
  if grep -q ALLDONE $G/f4/prep.log; then
    for ep in $left; do echo "$(date -u +%FT%TZ) PREP MISSING ep$ep" >> $G/f4/queue.log; done; break; fi
  sleep 20
done
echo "$(date -u +%FT%TZ) AUTODONE" >> $G/f4/queue.log
