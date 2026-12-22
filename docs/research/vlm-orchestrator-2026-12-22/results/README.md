# Results

## Gate (library v3.0, before any model run)

`gate_mug_dev/`: `programs3/mug.py` on the mug development seeds 93100-93119 (cloud CPU, 4 workers, $0).
Command (from so101-viz `v2d_demo`):

    MUJOCO_GL=egl PYTHONPATH=$PWD:<this folder> python -m sim.run_trials --task mug_lib --n 20 --seed0 93100 \
      --workers 4 --out <this folder>/results/gate_mug_dev --opt 'program="<this folder>/programs3/mug.py"' \
      strict=true time_limit=60 wall_limit=180 diagnostics=false 'api="v2"'

[M] 20/20 succeeded; placement error median 13.1 mm, handle error median 0.7 deg. The gate (>= 18/20) is passed;
the library is frozen as v3.0 at the commit that adds this file.
