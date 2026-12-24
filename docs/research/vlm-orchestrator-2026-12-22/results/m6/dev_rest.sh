cd "$(dirname "$0")/../.."
bash gates6.sh smooth dev3 100 "tower:95000 drawer:96000 sorter:97000 rack:94000 mug:93000 lid:91000 slot:92000 pour:90000" >> results/m6/dev3_smooth.txt 2>&1
bash gates6.sh kit dev1 100 "rack:94000 mug:93000 lid:91000 slot:92000 pour:90000" >> results/m6/dev1_kit.txt 2>&1
