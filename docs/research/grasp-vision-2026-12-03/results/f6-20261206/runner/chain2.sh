#!/bin/bash
until grep -q "QDONE /tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp/f6/runner/jobs.txt" /tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp/f6/queue.log; do sleep 10; done
cd /tmp/claude-0/-home-user-v2d-track3/fba5b3dd-eab9-5fea-8215-3e84b3d3efdb/scratchpad/grasp/f6 && P=3 bash runner/runq6.sh runner/jobs2.txt
