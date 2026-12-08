"""G3 H12-S and G4 verdicts (stepG_prereg.md, frozen 2026-12-07 09:38 UTC). Sharpa hand, CPU, GT-free.
Holds: ep39 p0 (dust pan, right), ep18 p0 (dust pan, left), ep18 p1 (sweeper, right). Arms: C (CPU1's copied + search,
already run), S (pressure-map contact IK seed), T (power wrap at the human's place), U (power wrap at the COM, no human).
Score = the 8-copy rescore mean of the arm's final baked reference, per phase (as CPU1).
H12-S1: S > C + 0.05 on >= 2 of 3 holds. H12-S2: T > U + 0.05 on >= 2 of 3. G4: T reaches C's final best search
fitness with >= 3x fewer evaluated candidates ((gen + 1) x 32) than C on >= 2 of 3 holds.
Usage: g_sharpa_collect.py CPU1_DIR G_DIR OUT.json"""
import json
import sys
from pathlib import Path

C1, GD, OUT = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
HOLDS = [(39, 0, 'dust pan R'), (18, 0, 'dust pan L'), (18, 1, 'sweeper R')]
POP = 32


def rescore(log):
    try:
        L = [l for l in open(log, errors='replace') if '"rescore"' in l]
        return json.loads(L[-1]) if L else None
    except FileNotFoundError:
        return None


def search(js):
    try:
        d = json.load(open(js))
    except FileNotFoundError:
        return None
    return dict(best=d['best']['fit'], best_gen=d['best']['gen'], unedited=d['generations'][0].get('unedited'),
                curve=[g['best'] for g in d['generations']], gens=len(d['generations']))


def evals_to(curve, target):
    run = -1e9
    for g, b in enumerate(curve):
        run = max(run, b)
        if run >= target - 1e-12:
            return (g + 1) * POP
    return None


rows, V = [], {}
for ep, k, nm in HOLDS:
    r = dict(hold=f'ep{ep}_p{k}', name=nm)
    for arm in 'CSTU':
        if arm == 'C':
            rs, se = rescore(C1 / f'rescore_ep{ep}_cpu_p{k}.log'), search(C1 / f'search_ep{ep}_p{k}.json')
        else:
            rs, se = rescore(GD / f'rescore_{arm}_ep{ep}_p{k}.log'), search(GD / f'search_{arm}_ep{ep}_p{k}.json')
        r[arm] = None if rs is None else rs['mean']
        r[arm + '_copies'] = None if rs is None else rs['copies']
        r[arm + '_search'] = se
    cb = r['C_search']['best'] if r['C_search'] else None
    r['C_evals'] = evals_to(r['C_search']['curve'], cb) if cb is not None else None
    r['T_evals'] = evals_to(r['T_search']['curve'], cb) if (cb is not None and r['T_search']) else None
    rows.append(r)
done = all(r[a] is not None for r in rows for a in 'CSTU')
n_s1 = sum(r['S'] is not None and r['C'] is not None and r['S'] > r['C'] + 0.05 for r in rows)
n_s2 = sum(r['T'] is not None and r['U'] is not None and r['T'] > r['U'] + 0.05 for r in rows)
n_g4 = sum(r['T_evals'] is not None and r['C_evals'] is not None and 3 * r['T_evals'] <= r['C_evals'] for r in rows)
V = dict(complete=done,
         H12_S1=dict(holds_S_beats_C=n_s1, verdict=('not falsified' if n_s1 >= 2 else 'falsified') if done else 'incomplete'),
         H12_S2=dict(holds_T_beats_U=n_s2, verdict=('not falsified' if n_s2 >= 2 else 'falsified') if done else 'incomplete'),
         G4=dict(holds_T_3x_faster=n_g4, verdict=('not falsified' if n_g4 >= 2 else 'falsified') if done else 'incomplete'))
print(json.dumps(V, indent=1))
for r in rows:
    print(f"{r['hold']} {r['name']:<11} | C {r['C']} S {r['S']} T {r['T']} U {r['U']} | search best C "
          f"{r['C_search'] and round(r['C_search']['best'], 3)} S {r['S_search'] and round(r['S_search']['best'], 3)} "
          f"T {r['T_search'] and round(r['T_search']['best'], 3)} U {r['U_search'] and round(r['U_search']['best'], 3)} | "
          f"evals to C's best: C {r['C_evals']} T {r['T_evals']}")
json.dump(dict(verdicts=V, rows=rows), open(OUT, 'w'), indent=1)
