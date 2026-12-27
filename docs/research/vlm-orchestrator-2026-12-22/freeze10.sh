#!/bin/bash
# Retry option and library v7.1: hashes of everything the measurement on the fresh scenes uses. bash freeze10.sh write | check
cd "$(dirname "$0")"
F="v71/lib7/__init__.py v71/lib7/core.py v71/lib7/paths.py v71/lib7/arm_home_voxels.json keep_going.py jobs.py run_trials10.py retry10.sh gates10.sh compare_retry.py judge10.py save10.sh $(ls checks/*.py programs_jobs/*.py)"
case "$1" in write) sha256sum $F > results/retry/freeze.sha256; wc -l results/retry/freeze.sha256;; check) sha256sum --quiet -c results/retry/freeze.sha256 && echo "frozen files unchanged";; esac
