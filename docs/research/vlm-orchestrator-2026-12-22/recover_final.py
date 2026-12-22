"""One-off fix (2026-12-22): run_vlm.py final (before commit with 'abspath(a.run)') passed a relative --out to
sim.run_trials, which runs in the kit's folder, so the final trials were written to <kit>/<run>/final and the
state recorded 0/0. The trials themselves ran once, on the right seeds and program. This moves them into the run
folder and records the final from them; nothing is re-run.

    python recover_final.py runs/<cond>/<model>/<task>/rep1
"""
import json
import os
import shutil
import sys

from run_vlm import KIT

run = sys.argv[1].rstrip('/')
src = os.path.join(KIT, run, 'final')
dst = os.path.join(os.path.abspath(run), 'final')
state = json.load(open(f'{run}/state.json'))
assert state.get('final', {}).get('n') == 0, 'final already recorded'
assert not os.path.exists(dst), 'final folder already in the run'
shutil.move(src, dst)
res = sorted((json.loads(l) for l in open(f'{dst}/trials.jsonl')), key=lambda x: x['seed'])
assert [r['seed'] for r in res] == list(range(93200, 93200 + len(res))), 'unexpected seeds'
k = sum(r['success'] for r in res)
state['final'].update(success=k, n=len(res), failures={l: sum(r['failure'] == l for r in res if not r['success'])
                                                     for l in {r['failure'] for r in res if not r['success']}},
                      note='trials moved from the kit folder by recover_final.py (path bug); not re-run')
json.dump(state, open(f'{run}/state.json', 'w'), indent=1)
print(f'{run}: final {k}/{len(res)}', state['final']['failures'])
