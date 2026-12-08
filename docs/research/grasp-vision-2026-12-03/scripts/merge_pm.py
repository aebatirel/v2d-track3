"""Pool the per-episode outputs of pressure_map.py (step 1, step1_prereg.md) with its own summarise() and verdict().
Writes OUT_DIR/summary.json: definitions, summary, verdicts, per-hold records, and descriptive tables: per-object
physics, load share by label and essential-label rates. These hold scalars only. Per-frame records stay in the HF
store, and the contact dumps (MANO-derived) never go to git.
Usage: python merge_pm.py OUT_DIR ep0.json ep11.json ..."""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pressure_map as pm  # noqa: E402


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    Hs, Rs = [], []
    for f in sys.argv[2:]:
        d = json.load(open(f))
        Hs += d['holds']
        Rs += d['per_frame']
    s = pm.summarise(Hs, Rs)
    v = pm.verdict(s)
    tracked = {(h['episode'], h['object']) for h in Hs if h['tracked']}
    R = [r for r in Rs if r.get('lifted') and (r['ep'], r['object']) in tracked and 'A' in r]
    per_obj = {}
    for o in sorted({r['object'] for r in R}):
        Ro = [r for r in R if r['object'] == o]
        F = [r['A']['Fmin_mu1'] for r in Ro if r['A']['feasible']]
        share = defaultdict(list)
        ess = defaultdict(int)
        for r in Ro:
            if r['A']['feasible']:
                for L, x in r['A']['share'].items():
                    share[L].append(x)
                for L in r['A'].get('essential', []):
                    ess[L] += 1
        nf = sum(r['A']['feasible'] for r in Ro)
        both = [r for r in Ro if 'A_D' in r]
        per_obj[o] = {'lifted_frames': len(Ro), 'feasible_mu1': round(nf / len(Ro), 3),
                      'Fmin_mu1_N_per_kg_median': round(float(np.median(F)), 1) if F else None,
                      'Fmin_mu1_N_per_kg_p90': round(float(np.percentile(F, 90)), 1) if F else None,
                      'load_share_mean': {L: round(float(np.sum(x) / nf), 3) for L, x in
                                          sorted(share.items(), key=lambda kv: -np.sum(kv[1]))} if nf else {},
                      'essential_rate': {L: round(c / nf, 3) for L, c in sorted(ess.items(), key=lambda kv: -kv[1])} if nf else {},
                      'feasibility_agreement_D': round(float(np.mean([r['A']['feasible'] == r['A_D']['feasible'] for r in both])), 3) if both else None}
    res = {'definitions': pm.__doc__.split('Usage:')[0], 'summary': s, 'verdict': v, 'per_object': per_obj,
           'holds': Hs}
    json.dump(res, open(out / 'summary.json', 'w'), indent=1)
    print(json.dumps({'verdict': v, 'summary': s, 'per_object': per_obj}, indent=1))


if __name__ == '__main__':
    main()
