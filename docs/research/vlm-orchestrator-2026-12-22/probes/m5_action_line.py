"""Milestone 5 diagnosis, not a score: the programs the runner refused only because their ACTION line stood inside the code block,
run with that line removed on the 3 practice scenes.  python3 probes/m5_action_line.py  ->  results/m5_action_line/"""
import glob
import json
import os
import re
import subprocess
import sys
os.nice(19)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import drive_m5 as D                                                       # noqa: E402
import run_vlm as V                                                        # noqa: E402
OUT = f'{HERE}/results/m5_action_line'
os.makedirs(OUT, exist_ok=True)
os.environ.update(OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', LP_NUM_THREADS='1', MUJOCO_GL='egl', PYTHONDONTWRITEBYTECODE='1')
rows = []
for task, cond in D.CELLS:
    for k in D.reps((task, cond)):
        d = f'{D.cell_dir((task, cond))}/rep{k}'
        if D.status(d) != 'counted':
            continue
        for p in sorted(glob.glob(d + '/program_*.py'), key=lambda p: int(re.findall(r'(\d+)\.py', p)[0])):
            i = int(re.findall(r'(\d+)\.py', p)[0])
            s, fb = open(p).read(), f'{d}/feedback_{i}.txt'
            if not (re.search(r'^\s*\**ACTION\b', s, re.M) and os.path.exists(fb) and 'was not run' in open(fb).read()):
                continue
            name = f'{task}_{cond}_rep{k}_{i:02d}'
            prog, out = f'{OUT}/{name}.py', f'{OUT}/{name}'
            open(prog, 'w').write(re.sub(r'^\s*\**ACTION\b.*$', '', s, flags=re.M))
            if not os.path.exists(f'{out}/summary.json'):
                subprocess.run([sys.executable, f'{HERE}/run_trials4.py', '--task', f'{V.SEALED_DIR[task]}/{task}.py', '--program', prog, '--n', '3',
                                '--seed0', str(V.SEEDS[task]['practice']), '--workers', '3', '--out', out, '--api', 'v2', '--time_limit',
                                str(V.TIME_LIMIT), '--wall_limit', str(V.WALL_LIMIT)], cwd=HERE, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
            try:
                z = json.load(open(f'{out}/summary.json'))
                rows.append(dict(program=name, success=z['successes'], n=z['n'], failures={a: b for a, b in z['failures'].items() if b}))
            except OSError:
                rows.append(dict(program=name, error='no summary'))
            print(rows[-1], flush=True)
            json.dump(rows, open(f'{OUT}/results.json', 'w'), indent=1)
print('ALL', len(rows), 'programs,', sum(r.get('success', 0) for r in rows), 'successes', flush=True)
