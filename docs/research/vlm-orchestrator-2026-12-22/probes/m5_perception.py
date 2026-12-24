"""Milestone 5: why the scored programs return 'perception' (reads finished finals only; ground truth used for diagnosis).
python3 probes/m5_perception.py <task> <rep> ..."""
import collections
import json
import os
import sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]
for t, k in zip(A[::2], A[1::2]):
    R = [json.loads(x) for x in open(f'{HERE}/runs/text_v5/gemini__gemma-4-31b-it/{t}/rep{k}/final/trials.jsonl')]
    P = [r for r in R if r['failure'] == 'perception']
    c, kinds = collections.Counter(), collections.Counter()
    for r in P:
        s = [e for e in r['log']['events'] if e['ev'] == 'see'][-1]
        want = 2 if r.get('toy_in') is True else 3                      # the block in the box is not a part of its own
        c['fewer parts seen than there are' if s['n'] < want else 'all parts seen'] += 1
        if s['n'] >= want:
            kinds[tuple(sorted(p['kind'] for p in s['parts']))] += 1
    print(t, 'rep', k, 'perception', len(P), dict(c), '| kinds when all are seen:', kinds.most_common(3))
    if t == 'toybox':                                                    # where place_aside put the lid
        n = collections.Counter()
        for r in R:
            ev = r['log'].get('events', [])
            pa = [e for e in ev if e['ev'] == 'place_aside' and e.get('ok')]
            see = [e for e in ev if e['ev'] == 'see']
            if not pa or not see:
                n['no lid set-down'] += 1
                continue
            x, y = pa[-1]['xy']
            q = [p for p in see[0]['parts'] if p['kind'] == 'block']
            d = min([((p['center'][0] - x) ** 2 + (p['center'][1] - y) ** 2) ** .5 for p in q] or [9])
            n['spot under 5.0 cm from the block (they must overlap)' if d < 0.050 else 'spot clear of the block' if d > 0.082 else 'may touch the block'] += 1
            n[f"{pa[-1]['dist'] * 100:.0f} cm from the box"] += 1
        print('   lid set-down, all 100 scenes:', dict(n))
