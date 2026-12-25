"""Tables of milestone 8. python3 m8_report.py gates <suffix ...>   |   python3 m8_report.py sessions   (H24-H26)   |   mine [suffix]   (my programs)"""
import collections
import glob
import json
import os
import sys
import numpy as np
from m7_report import fails, rows, wilson

M = 'gemini__gemma-4-31b-it'
ORDER = 'toybox bridge stove corner tower drawer sorter rack mug lid slot pour'.split()


def gates(suffixes):
    print('| task | ' + ' | '.join(f'{s}: success | time, s | failures (scene)' for s in suffixes) + ' |')
    tot = {s: [0, 0] for s in suffixes}
    for t in ORDER:
        cells = []
        for s in suffixes:
            R = rows(f'results/m8/{t}_{s}/trials.jsonl')
            if not R:
                cells.append('- | - | -')
                continue
            ok = [r for r in R.values() if r['success']]
            tot[s][0] += len(ok)
            tot[s][1] += len(R)
            bad = ', '.join(f"{r['failure']} ({k})" for k, r in sorted(R.items()) if not r['success']) or '-'
            cells.append(f"{len(ok)}/{len(R)} | {np.median([r['motion']['motion_s'] for r in ok]) if ok else float('nan'):.1f} | {bad}")
        print(f'| {t} | ' + ' | '.join(cells) + ' |')
    print('| **total** | ' + ' | '.join(f'**{a}/{b}** | | ' for a, b in tot.values()) + '|')


def sessions():
    tasks = list(json.load(open('m8_tasks.json')))
    label = dict(zip(tasks, ('near 1', 'near 2', 'far 1', 'far 2')))
    cell, tok = {}, collections.Counter()
    print('| task | condition | session | replies | tests | dev scores of the SUBMITs | final /100 (95 %) | failures in the final | tokens in + out, k |')
    for t in tasks:
        for c in ('text_v61', 'text_v5r'):
            for d in sorted(glob.glob(f'runs/{c}/{M}/{t}/rep*'), key=lambda d: int(d.rsplit('rep', 1)[1])):
                try:
                    st = json.load(open(f'{d}/state.json'))
                except (OSError, ValueError):
                    continue
                n_in, n_out = st.get('tokens_in', 0), st.get('tokens_out', 0)
                tok['in'] += n_in
                tok['out'] += n_out
                aborted = os.path.exists(f'{d}/ABORTED.md') or st.get('stopped')
                if 'finished' not in st and not aborted:
                    continue
                devs = [f"{r['result']['success']}" if isinstance(r.get('result'), dict) and 'success' in r['result'] else str(r.get('success', '?'))
                        for r in st['replies'] if r.get('action') == 'SUBMIT']
                f = st.get('final')
                if aborted:
                    fin = 'aborted, not counted'
                elif f:
                    fin = f"{f['success']} ({wilson(f['success'], f['n'])})"
                    cell.setdefault((t, c), []).append(100 * f['success'] / f['n'])
                elif st.get('best_reply') is None:
                    fin = '0 (nothing submitted)'
                    cell.setdefault((t, c), []).append(0.0)
                else:
                    fin = 'final still to run'
                bad = '-' if not f else ', '.join(f'{v} {k}' for k, v in sorted(f['failures'].items(), key=lambda x: -x[1])) or '-'
                print(f"| {t} ({label[t]}) | {c} | {os.path.basename(d)} | {len(st['replies'])} | {st.get('tests')} | {', '.join(devs) or '-'} | {fin} | {bad} | "
                      f"{n_in / 1000:.0f} + {n_out / 1000:.0f} |")
    m = {k: float(np.mean(v)) for k, v in cell.items()}
    print()
    for (t, c), v in cell.items():
        print(f'{t} {c}: {[round(x) for x in v]} mean {m[t, c]:.1f}')
    pair = lambda ts, c: np.mean([m.get((t, c), np.nan) for t in ts])
    near, far = tasks[:2], tasks[2:]
    print(f"near: v6.1 {pair(near, 'text_v61'):.1f} (H24: >= 50, falsified < 20), v5r {pair(near, 'text_v5r'):.1f}, difference "
          f"{pair(near, 'text_v61') - pair(near, 'text_v5r'):.1f} (H25: >= 20, falsified < 5)")
    print(f"far: v6.1 {pair(far, 'text_v61'):.1f} (H26: >= 20, falsified at 0), v5r {pair(far, 'text_v5r'):.1f}")
    print(f"tokens: {tok['in'] / 1e6:.2f} M in, {tok['out'] / 1e6:.2f} M out")


def mine(suffix='final'):
    print('| task | scenes | success (95 %) | median time of the successes, s | failures (scene) |\n|---|---|---|---|---|')
    for t in ('jar', 'slidebox', 'chest', 'bottle'):
        R = rows(f'results/m8new/{t}_{suffix}/trials.jsonl')
        ok = [r for r in R.values() if r['success']]
        bad = ', '.join(f"{r['failure']} ({k})" for k, r in sorted(R.items()) if not r['success']) or '-'
        print(f"| {t} | {min(R)}-{max(R)} | {len(ok)}/{len(R)} ({wilson(len(ok), len(R))}) | {np.median([r['motion']['motion_s'] for r in ok]):.1f} | {bad} |")


if __name__ == '__main__':
    {'mine': lambda: mine(*sys.argv[2:]), 'gates': lambda: gates(sys.argv[2:]), 'sessions': sessions}[sys.argv[1]]()
