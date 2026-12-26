"""Tables of milestone 9 (PLAN.md, H28-H31). python3 m9_report.py gates <dir ...>  |  sessions  |  errors <cond ...>  (H31, and which calls the programs use)"""
import collections
import glob
import json
import os
import re
import sys
import numpy as np
from m7_report import rows, wilson

M = 'gemini__gemma-4-31b-it'
ORDER = 'toybox bridge stove corner tower drawer sorter rack mug lid slot pour slidebox chest bottle'.split()
TASKS, CONDS = ('slidebox', 'chest', 'bottle'), ('text_v7', 'text_v7x')


def gates(dirs):
    print('| task | ' + ' | '.join(f'{s}: success | time, s | failures (scene)' for s in dirs) + ' |')
    print('|---|' + '---|---|---|' * len(dirs))
    tot = {s: [0, 0] for s in dirs}
    for t in ORDER:
        cells = []
        for s in dirs:
            R = rows(f'{s}/{t}/trials.jsonl') if os.path.exists(f'{s}/{t}/trials.jsonl') else {}
            if not R:
                cells.append('- | - | -')
                continue
            ok = [r for r in R.values() if r['success']]
            if t not in TASKS:
                tot[s][0] += len(ok)
                tot[s][1] += len(R)
            bad = ', '.join(f"{r['failure']} ({k})" for k, r in sorted(R.items()) if not r['success']) or '-'
            cells.append(f"{len(ok)}/{len(R)} | {np.median([r['motion']['motion_s'] for r in ok]) if ok else float('nan'):.1f} | {bad}")
        print(f'| {t} | ' + ' | '.join(cells) + ' |')
    print('| **the 12 older** | ' + ' | '.join(f'**{a}/{b}** | | ' for a, b in tot.values()) + '|')


def dirs(c, t):
    return sorted(glob.glob(f'runs/{c}/{M}/{t}/rep*'), key=lambda d: int(d.rsplit('rep', 1)[1]))


def sessions():
    cell, tok = {}, collections.Counter()
    print('| task | condition | session | replies | tests | dev scores of the SUBMITs | final /100 (95 %) | failures in the final | tokens in + out, k |\n|' + '---|' * 9)
    for t in TASKS:
        for c in CONDS:
            for d in dirs(c, t):
                try:
                    st = json.load(open(f'{d}/state.json'))
                except (OSError, ValueError):
                    continue
                n_in, n_out = st.get('tokens_in', 0), st.get('tokens_out', 0)
                tok['in'] += n_in
                tok['out'] += n_out
                aborted = os.path.exists(f'{d}/ABORTED.md') or st.get('stopped')
                devs = [str(r.get('success', '?')) for r in st['replies'] if r.get('action') == 'SUBMIT']
                f = st.get('final')
                if aborted:
                    fin = 'aborted, not counted'
                elif 'finished' not in st:
                    fin = 'running'
                elif f:
                    fin = f"{f['success']} ({wilson(f['success'], f['n'])})"
                    cell.setdefault((t, c), []).append(100 * f['success'] / f['n'])
                elif st.get('best_reply') is None:
                    fin = '0 (nothing submitted)'
                    cell.setdefault((t, c), []).append(0.0)
                else:
                    fin = 'final still to run'
                bad = '-' if not f else ', '.join(f'{v} {k}' for k, v in sorted(f['failures'].items(), key=lambda x: -x[1])) or '-'
                print(f"| {t} | {c} | {os.path.basename(d)} | {len(st['replies'])} | {st.get('tests')} | {', '.join(devs) or '-'} | {fin} | {bad} | {n_in / 1000:.0f} + {n_out / 1000:.0f} |")
    m = {k: float(np.mean(v)) for k, v in cell.items()}
    print()
    for (t, c), v in cell.items():
        print(f'{t} {c}: {[round(x) for x in v]} mean {m[t, c]:.1f}')
    a, b = (np.mean([m.get((t, c), np.nan) for t in TASKS]) for c in CONDS)
    one = [x for (t, c), v in cell.items() if c == 'text_v7x' for x in v]
    print(f'H28: v7 mean {a:.1f} (>= 30; falsified if all sessions 0)\nH29: best v7x session {max(one, default=0):.0f} (>= 20; falsified if all 0)\n'
          f'H30: v7 - v7x {a - b:.1f} (>= 20; falsified < 5)')
    print(f"tokens: {tok['in'] / 1e6:.2f} M in, {tok['out'] / 1e6:.2f} M out")


def errors(conds):
    """H31: programs that ran (TEST or SUBMIT) and hit an error of their own in at least one scene; the time limit is no such error."""
    ran = bad = 0
    kinds, use, n_prog = collections.Counter(), collections.Counter(), 0
    for c in conds:
        for d in glob.glob(f'runs/{c}/{M}/*/rep*'):
            if os.path.exists(f'{d}/ABORTED.md'):
                continue
            for p in glob.glob(f'{d}/program_*.py'):
                n_prog += 1
                s = open(p).read()
                for w in ('move_along', 'about_hinge', 'along_track', 'place_upright', 'r.follow', 'tilt_pose', 'plan_grasp', 'check=', 'reorient(', 'slide('):
                    use[w] += w in s
            for f in glob.glob(f'{d}/test_*/trials.jsonl') + glob.glob(f'{d}/dev_*/trials.jsonl'):
                R = [json.loads(x) for x in open(f)]
                E = [r for r in R if r.get('failure') == 'crash' or (r.get('error') and 'TimeoutError' not in str(r.get('error')))]
                E = [r for r in E if 'TimeoutError' not in str(r.get('error'))]
                ran += 1
                bad += bool(E)
                for k in {re.sub(r'[\d.\-]+', '#', str(r.get('error')))[:110] for r in E}:
                    kinds[k] += 1
    print(f'{" + ".join(conds)}: {bad} of {ran} programs that ran hit a program error ({100 * bad / max(ran, 1):.0f} %; H31: <= 10 %, falsified >= 20 %)')
    print(f'{n_prog} programs written; with:', dict(use))
    for k, v in kinds.most_common(12):
        print('  ', v, k)


if __name__ == '__main__':
    {'gates': lambda: gates(sys.argv[2:]), 'sessions': sessions, 'errors': lambda: errors(sys.argv[2:] or CONDS)}[sys.argv[1]]()
