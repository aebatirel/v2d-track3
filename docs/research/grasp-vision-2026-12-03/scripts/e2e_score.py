"""Verdicts of stepE2E_prereg.md from the per-episode outputs of e2e_run.sh (pressure_map.py), pooled with
pressure_map.summarise(). Written 2026-12-05 ~10:42 UTC, before any fresh episode other than 0 / 11 / 13 had finished.
- H-e2e1: share of holds (fresh split) whose object is tracked by step 1's hold label (path error <= 20 mm) >= 0.85.
- H-e2e2: pooled H-pm on tracked holds: feasibility agreement >= 0.95 and Spearman rho(Fmin) >= 0.80.
Descriptive:
- dev ep 24 alone;
- the step 1 baseline for comparison (step 1 per-episode files given with --base);
- hold coverage under step A's centroid-aware label (paths.json of the same tracks, if given).
Usage: python e2e_score.py OUT.json --fresh pm_ep0.json ... [--dev pm_ep24.json] [--base step1_ep0.json ...]
       [--paths PATHS.json SET]"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pressure_map as pm  # noqa: E402


def args():
    a, cur, out = sys.argv[2:], None, {'fresh': [], 'dev': [], 'base': [], 'paths': []}
    for x in a:
        if x.startswith('--'):
            cur = x[2:]
        else:
            out[cur].append(x)
    return out


def pool(files):
    H, R = [], []
    for f in files:
        d = json.load(open(f))
        H += d['holds']; R += d['per_frame']
    return H, R


def block(files):
    H, R = pool(files)
    s = pm.summarise(H, R)
    return {'holds': len(H), 'tracked_holds': sum(bool(h['tracked']) for h in H),
            'share_tracked': round(sum(bool(h['tracked']) for h in H) / len(H), 3) if H else None,
            'untracked': [(h['episode'], h['object'], h['hand'], h['path_error_mm']) for h in H if not h['tracked']],
            'lifted_frames': sum(bool(r.get('lifted')) for r in R), 'H-pm': s.get('H-pm'), 'H-mu': s.get('H-mu')}, H


def main():
    a = args(); out = sys.argv[1]
    res = {}
    res['fresh'], H = block(a['fresh'])
    if a['dev']:
        res['dev24'], _ = block(a['dev'])
    if a['base']:
        res['step1_baseline'], _ = block(a['base'])
    if a['paths']:
        P = json.load(open(a['paths'][0])); st = a['paths'][1]
        lab = {(t['episode'], t['object']): t['tracked'] for t in P['tracks'] if t['set'] == st}
        known = [h for h in H if (h['episode'], h['object']) in lab]
        res['centroid_label'] = {'holds_labelled': len(known), 'tracked': sum(lab[(h['episode'], h['object'])] for h in known)}
    f = res['fresh']; hp = f['H-pm'] or {}
    res['verdict'] = {
        'H-e2e1': 'not falsified' if (f['share_tracked'] or 0) >= 0.85 else 'falsified',
        'H-e2e2': 'not falsified' if (hp.get('feasibility_agreement') or 0) >= 0.95 and (hp.get('spearman_Fmin_mu1') or 0) >= 0.80
        else 'falsified'}
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))


if __name__ == '__main__':
    main()
