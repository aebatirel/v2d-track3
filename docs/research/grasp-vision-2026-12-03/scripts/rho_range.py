"""N4 (post-hoc, descriptive): is the low within-episode rho(Fmin) on eps 22 / 44 a range effect?
Per episode: rho, spread of the true-object Fmin (IQR, p90/p10), and absolute agreement (median |log(ours/D)|)."""
import json, sys, numpy as np
from scipy.stats import spearmanr
W = sys.argv[1]; out = {}
for ep in (0, 11, 13, 22, 23, 26, 40, 41, 42, 43, 44, 45):
    d = json.load(open(f'{W}/pm_ep{ep}.json'))
    R = [r for r in d['per_frame'] if 'A' in r and 'A_D' in r and r['A']['feasible'] and r['A_D']['feasible']]
    a = np.array([r['A']['Fmin_mu1'] for r in R]); b = np.array([r['A_D']['Fmin_mu1'] for r in R])
    lr = np.log(a / b)
    out[ep] = {'pairs': len(R), 'rho': round(float(spearmanr(a, b)[0]), 3), 'D_median': round(float(np.median(b)), 2),
               'D_iqr': round(float(np.subtract(*np.percentile(b, [75, 25]))), 2),
               'D_p90_over_p10': round(float(np.percentile(b, 90) / np.percentile(b, 10)), 2),
               'ours_iqr': round(float(np.subtract(*np.percentile(a, [75, 25]))), 2),
               'abs_log_ratio_median': round(float(np.median(np.abs(lr))), 3),
               'within_20pct': round(float(np.mean(np.abs(lr) <= np.log(1.2))), 3),
               'objects': sorted({r['object'] for r in R})}
    print(ep, out[ep])
eps = list(out); rr = [out[e]['rho'] for e in eps]; sp = [out[e]['D_p90_over_p10'] for e in eps]
print('rho vs true spread (p90/p10) across episodes: Spearman %.2f' % spearmanr(rr, sp)[0])
json.dump(out, open(sys.argv[2], 'w'), indent=1)
