"""F8a verdicts (stepF8a_prereg.md). Development holds; every score compares against OUR reference.
Usage: f8a_collect.py G PLAN.json F7_SCORES.json OUT.json
  G: scratch root with f3/ f4/ prep dirs holding runs4/K8_ep<N>_h<p>/scores.json (census arms C<i>)."""
import json, os, sys
G, PLAN, F7S, OUT = sys.argv[1:5]
P = json.load(open(PLAN)); F7 = json.load(open(F7S)); OK = 6; POTS = {27, 41, 42, 44, 45}
DET = {'ep27_h0': 58, 'ep40_h0': 12, 'ep42_h0': 366, 'ep44_h0': 12}
rows, tot, succ, det, missing = [], {}, {}, [], []
for k, v in P.items():
    f = f'{G}/{v["W"]}/runs4/K8_{k}/scores.json'
    if not os.path.exists(f): missing.append(k); continue
    S = json.load(open(f)); o = S['holds'][0]['object']
    on = {c['i']: S['arms'].get(f'C{c["i"]}', {}).get(o, {}).get('on_path') for c in v['tie']}
    if any(x is None for x in on.values()): missing.append(k); continue
    r = dict(hold=k, object=o, pot=v['ep'] in POTS, n_tie=len(on), on_path={str(i): n for i, n in on.items()},
             random=round(sum(on.values()) / len(on), 3), random_success=round(sum(n >= OK for n in on.values()) / len(on), 3))
    srt = sorted(on.values(), reverse=True)
    for rule, i in v['picks'].items():
        r[rule] = on[i]; r[rule + '_rank'] = 1 + srt.index(on[i])          # 1 = best (ties share the best rank)
    rows.append(r)
    if k in DET:
        k7 = [x for x in F7 if x.endswith(f'_Q9_{k}')][0]; f7 = F7[k7]['arms']['G5'][o]['on_path']
        if on[DET[k]] != f7: det.append((k, DET[k], f7, on[DET[k]]))
for sub, sel in (('all', lambda r: True), ('non_pot', lambda r: not r['pot'])):
    R = [r for r in rows if sel(r)]
    tot[sub] = {rule: round(sum(r[rule] for r in R), 3) for rule in ('order', 'com', 'fmin_q', 'random')}
    succ[sub] = {rule: sum(r[rule] >= OK for r in R) for rule in ('order', 'com', 'fmin_q')} | {'random': round(sum(r['random_success'] for r in R), 2)}
    tot[sub]['holds'] = len(R)
V = {}
a = tot['all']; n = tot['non_pot']
V['T1a_com_gt_order'] = dict(com=a['com'], order=a['order'], verdict='not falsified' if a['com'] > a['order'] else 'falsified')
V['T1a_nonpot_com_gt_order'] = dict(com=n['com'], order=n['order'], verdict='not falsified' if n['com'] > n['order'] else 'falsified')
V['T1b_com_gt_random'] = dict(com=a['com'], random=a['random'], verdict='not falsified' if a['com'] > a['random'] else 'falsified')
V['T1c_fminq_lt_com'] = dict(fmin_q=a['fmin_q'], com=a['com'], verdict='not falsified' if a['fmin_q'] < a['com'] else 'falsified')
e44 = [r for r in rows if r['hold'] == 'ep44_h0']
if e44:
    # Correction 2026-12-07: the pre-registration used 74 as F7's total, but 74 is F7's total over F6a's 21 holds, which
    # exclude ep 44. F7's G5 total over its own 22 Q9 holds (19 with a candidate) is computed here from F7's scores (80).
    # The pre-registered threshold 71 (= 74 - 3) is kept and reported; the matching threshold on the right baseline is 77.
    f7t = sum(x['on_path'] for k7, v7 in F7.items() if '_Q9_' in k7 and isinstance(v7['arms'].get('G5'), dict)
              for x in v7['arms']['G5'].values() if isinstance(x, dict) and 'on_path' in x)
    e44f7 = [x['on_path'] for k7, v7 in F7.items() if k7.endswith('_Q9_ep44_h0') for x in v7['arms']['G5'].values()][0]
    t = f7t - e44f7 + e44[0]['com']
    V['T1d_no_harm_with_pair'] = dict(total=t, F7=f7t, F7_ep44=e44f7, threshold_prereg=71, threshold_same_margin=f7t - 3,
                                      prereg_text_baseline_wrong='74 (F6a 21 holds, no ep 44)',
                                      verdict='not falsified' if t >= 71 and t >= f7t - 3 else 'falsified')
V['determinism_mismatches'] = det; V['missing'] = missing
V['decision'] = ('adopt --tiebreak com' if not det and not missing and all(V[x]['verdict'] == 'not falsified' for x in
                 ('T1a_com_gt_order', 'T1b_com_gt_random', 'T1d_no_harm_with_pair') if x in V) and 'T1d_no_harm_with_pair' in V
                 else 'keep the default')
print(json.dumps(V, indent=1)); print('totals', json.dumps(tot)); print('successes', json.dumps(succ))
for r in rows:
    print(f"{r['hold']:<8} {r['object']:<15} tie {r['n_tie']:>2} | order {r['order']} (#{r['order_rank']}) com {r['com']} (#{r['com_rank']}) "
          f"fmin_q {r['fmin_q']} (#{r['fmin_q_rank']}) random {r['random']} | all {sorted(r['on_path'].values(), reverse=True)}")
json.dump(dict(verdicts=V, totals=tot, successes=succ, rows=rows), open(OUT, 'w'), indent=1)
