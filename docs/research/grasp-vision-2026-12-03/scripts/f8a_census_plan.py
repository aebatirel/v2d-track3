"""F8a census plan (stepF8a_prereg.md), from selection only (no outcomes): per development hold, the G5 tie set in the
no-pair condition and the pick of each tie-break rule. Scalars only; no human-pair data (run with --no_pair).
Usage: f8a_census_plan.py G OUT.json JOBS.txt
  G: scratch root with f3/ f4/ prep dirs holding runs4/N8_ep<N>_h<p>/cands_h0.json (order tie-break) and NC_ (COM)."""
import glob, json, os, sys
G, OUT, JOBS = sys.argv[1:4]
plan, jobs = {}, []
for d in sorted(glob.glob(f'{G}/f[34]/runs4/N8_ep*_h*')):
    if not os.path.isdir(d): continue
    C = json.load(open(f'{d}/cands_h0.json'))
    if not C: continue
    W = d.split('/runs4/')[0]; ep, h = os.path.basename(d)[5:].split('_h')
    CN = json.load(open(d.replace('/N8_', '/NC_') + '/cands_h0.json'))
    g5 = [c for c in C if 'G5' in c['arms']][0]; g5c = [c for c in CN if 'G5' in c['arms']][0]
    fo = [c for c in C if c['Fmin'] is not None and c['pen_other_mm'] <= 2.0]
    pool = [c for c in fo if not c['thin']] if not g5['thin'] else fo
    tie = [c for c in pool if abs(c['Fmin'] - g5['Fmin']) < 1e-6]
    if len(tie) < 2: continue
    q = lambda c: c['Fmin_q'] if c['Fmin_q'] is not None else float('inf')
    picks = dict(order=g5['i'], com=g5c['i'], fmin_q=min(tie, key=lambda c: (q(c), c['i']))['i'])
    assert picks['com'] == min(tie, key=lambda c: (c['com_dist_mm'], c['i']))['i'] or len({c['com_dist_mm'] for c in tie}) < len(tie)
    key = f'ep{ep}_h{h}'
    plan[key] = dict(W=os.path.basename(W), ep=int(ep), phase=int(h), Fmin=g5['Fmin'], picks=picks,
                     tie=[{k: c[k] for k in ('i', 'width_mm', 'approach_up', 'Fmin_q', 'com_dist_mm', 'thin')} for c in tie])
    ids = ','.join(str(c['i']) for c in tie); arms = ','.join(f'C{c["i"]}' for c in tie)
    g = json.load(open(f'{d}/scores.json'))['holds'][0]['g']
    jobs.append(f'{W} {ep} {h} {g} 0.002 K8 --arms {arms} --squeeze_model patch --no_pair --cand_arms {ids}')
json.dump(plan, open(OUT, 'w'), indent=1); open(JOBS, 'w').write('\n'.join(jobs) + '\n')
print(len(plan), 'holds', sum(len(v['tie']) for v in plan.values()), 'tied candidates')
for k, v in plan.items(): print(k, len(v['tie']), v['picks'])
