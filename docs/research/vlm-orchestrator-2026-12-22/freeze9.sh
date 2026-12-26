#!/bin/bash
# Milestone 9 freeze: hashes of everything a session or a final uses. bash freeze9.sh write | check
cd "$(dirname "$0")"
F="lib7/__init__.py lib7/core.py lib7/paths.py lib7/API_v7.md lib7/arm_home_voxels.json lib7x/__init__.py lib7x/API_v7x.md specs7/common7.md specs7/common7x.md robot9.py precheck7.py precheck.py reply7.py
smooth6.py run_vlm.py run_vlm9.py run_trials9.py run_trials4.py harness4.py drive_m9.py drive_m5.py specs8/slidebox.md specs8/chest.md specs8/bottle.md $(ls examples7/*.py programs7/*.py programs9/*.py)"
case "$1" in write) sha256sum $F > results/m9/freeze.sha256; wc -l results/m9/freeze.sha256;; check) sha256sum --quiet -c results/m9/freeze.sha256 && echo "frozen files unchanged";; esac
