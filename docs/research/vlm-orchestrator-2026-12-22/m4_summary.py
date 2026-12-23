"""Milestone 4 summary: per session (task, condition) the replies, dev scores, the best reply, the final score with
its Wilson 95 % interval and failure labels, tokens and model time, and which library names the best program uses."""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
M = 'gemini__gemma-4-31b-it'
# (task, condition, rep, counted): tower and sorter on text_v4 rep1 were stopped by HTTP 429 (ABORTED.md); rep2 counts
SESSIONS = [('tower', 'text_v4', 2, True), ('drawer', 'text_v4', 1, True), ('sorter', 'text_v4', 2, True),
            ('rack', 'text_v4', 1, True), ('tower', 'text_v32', 1, True), ('drawer', 'text_v32', 1, True),
            ('sorter', 'text_v32', 1, True), ('tower', 'text_v4', 1, False), ('sorter', 'text_v4', 1, False)]
NAMES = ['see', 'pick_for', 'put', 'place_at', 'place_on', 'place_in', 'place_aside', 'place_in_slot', 'place_in_gap',
         'pour_plan', 'pour_into', 'reorient', 'look_held', 'outline_circle', 'drop_robot', 'turn_to', 'across',
         'check_in', 'plan_grasp', 'pick', 'grab', 'carry', 'move_object', 'lower', 'let_go', 'tilt_pose', 'r.insert',
         'r.follow', 'r.move_line', 'r.reach', 'r.look', 'objects', 'check_holding']


def wilson(k, n, z=1.96):
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (c - h), 1), round(100 * (c + h), 1)


def main():
    rows = []
    for task, cond, rep, counted in SESSIONS:
        d = f'{HERE}/runs/{cond}/{M}/{task}/rep{rep}'
        if not os.path.exists(f'{d}/state.json'):
            rows.append(dict(task=task, cond=cond, rep=rep, missing=True))
            continue
        s = json.load(open(f'{d}/state.json'))
        reps = [(r['reply'], r.get('action'), r.get('success'), r.get('n'), r.get('failures'), r.get('note'))
                for r in s['replies']]
        best = s.get('best_reply')
        uses = []
        if best:
            src = open(f'{d}/program_{best}.py').read()
            uses = [n for n in NAMES if re.search(r'(?<![\w.])' + re.escape(n) + r'\(', src)]
            lines = len(src.splitlines())
        fin = s.get('final')
        rows.append(dict(task=task, cond=cond, rep=rep, counted=counted, replies=len(s['replies']), tests=s.get('tests'), submits=s.get('submits'),
                         best=best, dev=[(k, a, ok, n) for k, a, ok, n, *_ in reps if a == 'SUBMIT'],
                         final=fin and (fin['success'], fin['n'], wilson(fin['success'], fin['n']), fin['failures']),
                         tokens=(s.get('tokens_in'), s.get('tokens_out')), model_min=s.get('model_wall_s') and
                         round(s['model_wall_s'] / 60, 1), stopped=s.get('stopped'), uses=uses,
                         lines=lines if best else None, finished=s.get('finished')))
    json.dump(rows, sys.stdout, indent=1, default=str)
    print()


if __name__ == '__main__':
    main()
