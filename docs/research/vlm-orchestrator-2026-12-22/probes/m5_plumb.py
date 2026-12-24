"""Milestone 5 plumbing check (after the freeze, before any model run): each new task's 3 practice scenes through
run_vlm.run_trials with the look-only programs on v5 and v4, then the feedback text a TEST would send, and the
pre-run check on both programs.

    python3 probes/m5_plumb.py > results/m5_plumbing.txt
"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.argv = sys.argv[:1]
import run_vlm as R                                   # noqa: E402

OUT = os.environ.get('PLUMB_OUT', '/tmp/m5_plumb')
os.makedirs(OUT, exist_ok=True)
for task in sorted(R.M5_TASKS):
    for lib, cond in (('5', 'text_v5'), ('4', 'text_v4c')):
        prog = f'{HERE}/probes/m5_plumb_v{lib}.py'
        R.use_lib(cond)
        src = open(prog).read()
        print(f'== {task} / {cond}: static {R.check3(src)}, pre-run {R.precheck.check(src, R.LIBS[cond][0])}')
        res, rc = R.run_trials(task, prog, R.SEEDS[task]['practice'], R.N_PRACTICE, f'{OUT}/{task}_{cond}')
        print(f'   returncode {rc}; ' + '; '.join(f"seed {r['seed']}: {r['success']} {r['failure']} "
                                                 f"{r.get('wall_s')} s" for r in res))
        for r in res:
            ev = [e for e in r.get('log', {}).get('events', []) if e['ev'] == 'plumb']
            print(f"   seed {r['seed']} kinds {ev[0]['kinds'] if ev else None}")
        print('   feedback (TEST):')
        print('\n'.join('     | ' + l for l in R.feedback_test(res, R.TRACE_LINES['compact']['test']).splitlines()[:40]))
