# The retry option: keep working until the job is done

When a step fails, the robot looks again and carries on, instead of stopping. **Off by default**: without `--retry` a program runs exactly as before.

## Switch it on
```bash
python3 run_trials10.py --lib v71 --retry 3 --check checks/chest.py --task <task.py> --program <program.py> --n 20 --seed0 84600 --out <dir>
```
- `--retry N`: up to N more tries after the first (0: off). With it on a scene has 180 s of simulated time instead of 60 s.
- `--check file`: the goal as the camera sees it, `check(r, scene, first_scene)` returning None (done), a label, or (label, part). Without it only failures that the program reports itself, and parts that
  are not where they were put, are noticed.
- `--lib v71`: library v7.1. Leave it out for the frozen v7.
- `--lib v72`: library v7.2, the newest (`v72/CHANGES.md`). The same as v7.1 on the SO-101 and the UR5e; needed for a Franka.

## Two ways to use it
1. **An unchanged program** (`keep_going.py`). After a failure the robot puts down what it holds, folds away and takes a new photo. Steps whose result still holds are kept and not done again. An action that
   came undone (a block off its place, a lid not shut) is done again by itself. Then the program goes on from where it stopped. If that brings nothing new and the scene looks like the start, it begins again
   from nothing; if it does not look like the start, it stops and says why.
2. **A new program as a list of jobs** (`jobs.py`, examples in `programs_jobs/`). Each job says how to see that it is done and how to do it; the robot does the first job that is not done, looks, and goes on
   until all are done:
   ```python
   def run(r, sk, tries=1):
       return work(r, [Job('cube in the chest', cube_in, put_cube), Job('lid shut', shut, shut_lid)], tries)
   ```

## What it cannot do
- Repair a request that cannot work: asked again, it fails again. Those need a better program or a better library.
- Undo damage: a box pushed out of reach stays there. It then stops and reports it.
- Know the goal by itself: somebody has to write the check. The checks here were written by hand from the task text. Whether a model can write them is not tested.
- Go on after a crash of the program (an empty search result handed to the library, for instance): not built yet.

## Measured (600 fresh scenes, Gemma's six unchanged programs, simulation; `results/README.md`, last section)
| library | off | `--retry 3` |
|---|---|---|
| v7 | 445 | 501 |
| v7.1 | 562 | 578 |

On v7.1: 17 failures cured, 1 solved scene lost, about 1 s more per scene on average. My three programs as jobs: 297 of 300.
