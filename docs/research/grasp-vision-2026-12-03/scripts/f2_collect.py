"""F2 table: per condition, arm and hold, the 8-copy mean (worst-2), on path / lift counts and the held object's own
AUC; plus the primary hypotheses' verdicts. Usage: f2_collect.py F2_DIR DT_TAG [OUT.json [F1_RESULTS_DIR]]
Without a T0S0C0 run for DT_TAG, the baseline is F1's scores_<DT_TAG>_ep*.json (identical code path, F1 v2)."""
import json, sys, os
import numpy as np
d, tag = sys.argv[1], sys.argv[2]
CONDS = ['T0S0C0', 'T1S0C0', 'T0S1C0', 'T0S0C1', 'T1S1C0', 'T1S0C1', 'T0S1C1', 'T1S1C1']
HOLDS = [(39, 'mini_dust_pan', 'ep39 pan'), (18, 'mini_dust_pan', 'ep18 pan'), (18, 'mini_sweeper', 'ep18 sweeper')]
R = {}
for c in CONDS:
    for ep, o, lab in HOLDS:
        f = f'{d}/{tag}_{c}_ep{ep}/scores.json'
        if c == 'T0S0C0' and not os.path.exists(f) and len(sys.argv) > 4: f = f'{sys.argv[4]}/scores_{tag}_ep{ep}.json'
        if not os.path.exists(f): continue
        S = json.load(open(f))
        for arm, r in S['arms'].items():
            if o not in r: continue
            x = r[o]; own = float(np.mean([cp['per_object'][o] for cp in x['copies']]))
            R.setdefault(c, {}).setdefault(arm, {})[lab] = dict(mean=x['mean'], worst2=x['worst2'], on_path=x['on_path'], lift=x['lift'],
                                                               own_auc=round(own, 3), loop_frames_median=(int(np.median([cp.get('loop_frames', 0) for cp in x['copies']])) if 'loop_frames' in x['copies'][0] else None))
for c in CONDS:
    if c not in R: continue
    for arm in ('G0', 'G1', 'G2'):
        if arm not in R[c]: continue
        print(f'{c} {arm}: ' + ' | '.join(f'{lab} {v["mean"]:.3f} ({v["worst2"]:.3f}) on {v["on_path"]}/8 lift {v["lift"]} own {v["own_auc"]:.3f}' for lab, v in R[c][arm].items()))
b = R.get('T0S0C0', {}).get('G1', {})
assert len(b) == 3, 'no T0S0C0 / F1 baseline for this step'
def on(c, lab): return R.get(c, {}).get('G1', {}).get(lab, {}).get('on_path')
V = {}
if 'T1S0C0' in R: V['H-T'] = 'falsified' if all(on('T1S0C0', l) <= 2 for l in ('ep39 pan', 'ep18 pan')) else 'not falsified'
if 'T0S1C0' in R: V['H-S'] = 'falsified' if on('T0S1C0', 'ep39 pan') + on('T0S1C0', 'ep18 pan') <= 1 else 'not falsified'
if 'T0S0C1' in R: V['H-C'] = 'not falsified' if all(R['T0S0C1']['G1'][l]['mean'] > b[l]['mean'] + 0.05 for l in b) else 'falsified'
if 'T1S1C1' in R: V['H-ALL'] = 'not falsified' if all(on('T1S1C1', l) >= 6 for l in b) else 'falsified'
print('VERDICTS', V)
if len(sys.argv) > 3: json.dump(dict(table=R, verdicts=V), open(sys.argv[3], 'w'), indent=1)
