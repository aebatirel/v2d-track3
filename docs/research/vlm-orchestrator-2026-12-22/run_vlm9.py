"""Milestone 9 runner (PLAN.md, "Milestone 9"): run_vlm.py unchanged (frozen for milestone 8), with two conditions more, the final scenes of milestone 9
(+400..499), run_trials9.py (the program's robot is robot9.Robot9) and precheck7.py.

- text_v7x: library v7 without its general step, document lib7x/API_v7x.md (worked examples of the low level);
- text_v7:  library v7 with it, document lib7/API_v7.md (the same examples, the step and its example).

    python run_vlm9.py dev --model gemini/gemma-4-31b-it --task slidebox --cond text_v7 --rep 1;    python run_vlm9.py final --run runs/text_v7/<model>/<task>/rep1
"""
import argparse
import os

import precheck7
import run_vlm as V

HERE = os.path.dirname(os.path.abspath(__file__))
NEW = ('text_v7', 'text_v7x')
for c, lib in zip(NEW, ('lib7', 'lib7x')):
    V.CONDS[c] = ('{task}.md', 'full', f'common{lib[3:]}.md')
    V.COMMON_DIR[f'common{lib[3:]}.md'] = 'specs7'
    V.LIBS[c] = (lib, f'{lib}/API_v{lib[3:]}.md', f'API_v{lib[3:]}.md')
    for t in (V.PRECHECK, V.SMOOTH, V.READ7):
        t.add(c)
for t in ('slidebox', 'chest', 'bottle'):
    V.SEEDS[t] = dict(V.SEEDS[t], final=V.M8_TASKS[t] + 400)       # never used before
V.precheck = precheck7
_run = V.subprocess.run


class _Sub:
    """run_vlm's subprocess, with run_trials6.py read as run_trials9.py."""
    STDOUT = V.subprocess.STDOUT

    def __getattr__(self, k):
        return getattr(_real, k)

    @staticmethod
    def run(cmd, *a, **k):
        cmd = [f'{HERE}/run_trials9.py' if str(x) == f'{HERE}/run_trials6.py' else x for x in cmd]
        return _run(cmd, *a, **k)


_real = V.subprocess
V.subprocess = _Sub()

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('count', 'dev'):
        p = sub.add_parser(name)
        p.add_argument('--model', required=True)
        p.add_argument('--task', required=True, choices=['slidebox', 'chest', 'bottle'])
        p.add_argument('--cond', required=True, choices=NEW)
        p.add_argument('--rep', type=int, default=1)
    f = sub.add_parser('final')
    f.add_argument('--run', required=True)
    a = ap.parse_args()
    {'count': V.count, 'dev': V.dev, 'final': V.final}[a.cmd](a)
