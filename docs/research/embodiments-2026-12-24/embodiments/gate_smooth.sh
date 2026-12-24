#!/bin/bash
# Amendment 2: stop-and-go against smooth UR5e on the same fresh scenes. bash gate_smooth.sh 600 results/smooth1
HERE=$(cd "$(dirname "$0")" && pwd); O=$1; OUT=$2
bash $HERE/batchm.sh $O 20 $OUT "ur5e ur5e_smooth" mug tower lid slot pour drawer sorter rack
LIBR=changed SUF=_changedlib bash $HERE/batchm.sh $O 20 $OUT "ur5e ur5e_smooth" rack
echo GATE_DONE
