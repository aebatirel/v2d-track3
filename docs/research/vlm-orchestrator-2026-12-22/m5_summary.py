"""Milestone 5 summary (PLAN.md, milestone 5, "Runs and predictions"): every session of the two conditions
(text_v5, text_v4c) on the four held-out tasks and rack, counted or not (ABORTED.md, or stopped by the runner);
per counted session the replies, dev SUBMIT scores, best reply, final (Wilson 95 %), tokens and model time; per
cell the mean of its sessions' finals (a session that never submitted scores 0), the spread and the selected final
(the session with the best dev score, later on ties); the hypotheses H11-H14; and the trap counts (pre-run check
catches per reply, v5 argument checks and other exceptions in crashed trials, refusals by their stated reason).

    python3 m5_summary.py > results/m5_summary.json      (prints a readable digest to stderr)
"""
import collections
import glob
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
M = 'gemini__gemma-4-31b-it'
CELLS = [('toybox', 'text_v5'), ('toybox', 'text_v4c'), ('bridge', 'text_v5'), ('bridge', 'text_v4c'),
         ('stove', 'text_v5'), ('stove', 'text_v4c'), ('corner', 'text_v5'), ('corner', 'text_v4c'),
         ('rack', 'text_v5')]
NEAR, FAR = ('toybox', 'bridge'), ('stove', 'corner')
NAMES = ['see', 'pick_for', 'put', 'place_at', 'place_on', 'place_in', 'place_aside', 'place_in_slot', 'place_in_gap',
         'place_in_opening', 'openings', 'fits', 'protrusions', 'slide', 'pour_plan', 'pour_into', 'reorient',
         'look_held', 'outline_circle', 'drop_robot', 'turn_to', 'across', 'check_in', 'plan_grasp', 'pick', 'grab',
         'carry', 'move_object', 'lower', 'let_go', 'tilt_pose', 'r.insert', 'r.follow', 'r.move_line', 'r.reach',
         'r.move_joints', 'r.look', 'objects', 'check_holding', 'free_spot']


def wilson(k, n, z=1.96):
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (c - h), 1), round(100 * (c + h), 1)


def trial_files(d):
    return sorted(glob.glob(f'{d}/test_*/trials.jsonl') + glob.glob(f'{d}/dev_*/trials.jsonl'))


def error_kind(r):
    """For a crashed trial: 'v5 range check', 'v5 type check', or the exception's class name."""
    e = r.get('error') or ''
    m = re.match(r"(\w+)\(", e)
    cls = m.group(1) if m else 'unknown'
    if cls == 'ValueError' and 'is outside its range: it is in' in e:
        return 'v5 range check'
    if cls == 'TypeError' and re.search(r'must be (one number|a number|an? \w+)|is one part, not a list', e):
        return 'v5 type check'
    return cls


def session(d):
    s = json.load(open(f'{d}/state.json')) if os.path.exists(f'{d}/state.json') else {}
    aborted = os.path.exists(f'{d}/ABORTED.md') or 'finished' not in s or bool(s.get('stopped'))
    reps = s.get('replies', [])
    best = s.get('best_reply')
    uses, lines = [], None
    if best:
        src = open(f'{d}/program_{best}.py').read()
        uses = [n for n in NAMES if re.search(r'(?<![\w.])' + re.escape(n) + r'\(', src)]
        lines = len(src.splitlines())
    fin = s.get('final')
    crashes, refusals = collections.Counter(), collections.Counter()
    for f in trial_files(d):
        for l in open(f):
            r = json.loads(l)
            if r.get('failure') == 'crash':
                crashes[error_kind(r)] += 1
            for e in (r.get('log') or {}).get('events', []):
                if e.get('ev') == 'refusal':
                    refusals[f"{e.get('what')}:{e.get('label')}"] += 1
    pre = [r for r in reps if r.get('precheck')]
    return dict(dir=os.path.relpath(d, HERE), counted=not aborted, stopped=s.get('stopped'),
                replies=len(reps), tests=s.get('tests'), submits=s.get('submits'), best=best,
                dev=[r.get('success') for r in reps if r.get('action') == 'SUBMIT' and r.get('success') is not None],
                best_dev=max([r['success'] for r in reps if r.get('action') == 'SUBMIT' and r.get('success') is not None],
                             default=None),
                final=None if not fin else dict(success=fin['success'], n=fin['n'], wilson=wilson(fin['success'], fin['n']),
                                               failures=fin['failures']),
                final_score=(fin['success'] if fin else (0 if best is None and not aborted else None)),
                static_fails=sum(1 for r in reps if r.get('violations')),
                shortened=sum(1 for r in reps if r.get('request_shortened')),
                precheck_fails=len(pre), precheck_items=[x for r in pre for x in r['precheck']],
                no_code=sum(1 for r in reps if r.get('action') is None),
                crashes=dict(crashes), refusals=dict(refusals),
                tokens_in=s.get('tokens_in'), tokens_out=s.get('tokens_out'),
                model_min=s.get('model_wall_s') and round(s['model_wall_s'] / 60, 1),
                started=s.get('started'), finished=s.get('finished'), code_version=s.get('code_version'),
                uses=uses, lines=lines)


def cell(task, cond):
    ds = sorted(glob.glob(f'{HERE}/runs/{cond}/{M}/{task}/rep*'), key=lambda p: int(p.rsplit('rep', 1)[1]))
    ss = [session(d) for d in ds]
    c = [x for x in ss if x['counted']]
    scores = [x['final_score'] for x in c if x['final_score'] is not None]
    sel = max(c, key=lambda x: (-1 if x['best_dev'] is None else x['best_dev'], x['dir'])) if c else None
    return dict(task=task, cond=cond, sessions=ss, counted=len(c), finals=scores,
                mean=round(sum(scores) / len(scores), 1) if scores else None,
                median=sorted(scores)[len(scores) // 2] if scores else None,
                spread=(min(scores), max(scores)) if scores else None,
                selected=sel and dict(dir=sel['dir'], best_dev=sel['best_dev'], final=sel['final_score']))


def main():
    cells = {f'{t}/{c}': cell(t, c) for t, c in CELLS}

    def mean_of(tasks, cond):
        v = [cells[f'{t}/{cond}']['mean'] for t in tasks]
        return None if any(x is None for x in v) else round(sum(v) / len(v), 1)
    near5, near4, far5 = mean_of(NEAR, 'text_v5'), mean_of(NEAR, 'text_v4c'), mean_of(FAR, 'text_v5')
    rack = cells['rack/text_v5']['median']
    hyp = dict(
        H11=dict(near_v5=near5, holds=None if near5 is None else near5 >= 50,
                 falsified=None if near5 is None else near5 < 20),
        H12=dict(diff=None if None in (near5, near4) else round(near5 - near4, 1),
                 holds=None if None in (near5, near4) else near5 - near4 >= 30,
                 falsified=None if None in (near5, near4) else near5 - near4 < 10),
        H13=dict(far_v5=far5, holds=None if far5 is None else far5 < 20, falsified=None if far5 is None else far5 >= 35),
        H14=dict(rack_v5_median=rack, holds=None if rack is None else rack >= 90,
                 falsified=None if rack is None else rack < 75))
    traps = {}
    for cond in ('text_v5', 'text_v4c'):
        ss = [x for k, v in cells.items() if v['cond'] == cond for x in v['sessions'] if x['counted']]
        cr, rf, kinds = collections.Counter(), collections.Counter(), collections.Counter()
        for x in ss:
            cr.update(x['crashes'])
            rf.update(x['refusals'])
            for it in x['precheck_items']:
                kinds[('ACTION line inside the code block' if re.search(r"name '(TEST|SUBMIT)' is not defined", it) else
                       'undefined name' if 'is not defined' in it else 'unknown keyword' if 'unexpected keyword' in it
                       else 'robot API' if 'robot API' in it else 'arguments' if 'argument' in it else 'other')] += 1
        traps[cond] = dict(sessions=len(ss), replies=sum(x['replies'] for x in ss),
                           precheck_fails=sum(x['precheck_fails'] for x in ss), precheck_kinds=dict(kinds),
                           shortened_requests=sum(x['shortened'] for x in ss),
                           static_fails=sum(x['static_fails'] for x in ss), crashed_trials=dict(cr),
                           refusals=dict(rf), tokens_in=sum(x['tokens_in'] or 0 for x in ss),
                           tokens_out=sum(x['tokens_out'] or 0 for x in ss),
                           model_min=round(sum(x['model_min'] or 0 for x in ss), 1))
    out = dict(cells=cells, hypotheses=hyp, traps=traps)
    json.dump(out, sys.stdout, indent=1, default=str)
    print()
    for k, v in cells.items():
        print(f"{k:18s} counted {v['counted']}  finals {v['finals']}  mean {v['mean']}  selected {v['selected']}",
              file=sys.stderr)
    print(json.dumps(hyp), file=sys.stderr)
    print(json.dumps(traps, indent=1), file=sys.stderr)


if __name__ == '__main__':
    main()
