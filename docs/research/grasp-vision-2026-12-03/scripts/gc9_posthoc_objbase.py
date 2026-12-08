# post-hoc (GC9): how much of the held-out kappa could object identity alone give? per-object majority coarse class
# over TRAIN trials -> TEST trials. Aggregates only.
# Usage: gc9_posthoc_objbase.py FEAT_CACHE FEIX_CSV SCRIPTS_DIR
import csv, sys
from collections import Counter
import numpy as np
sys.path.insert(0, sys.argv[3]); from gc9_classifier import kappa
z = np.load(sys.argv[1]); tax = {int(r['feix_id']): r['power_class'].lower() for r in csv.DictReader(open(sys.argv[2]))}
sel = z['sel']; key = np.array([f'{s}/{t}' for s, t in zip(z['seq'], z['trial'])])
T = {}
for k, s, o, c in zip(key[sel], z['subject'][sel], z['obj'][sel], z['cls'][sel]):
    T.setdefault(k, (int(s), int(o), tax[int(c)]))
tr = [v for v in T.values() if v[0] % 5]; te = [v for v in T.values() if v[0] % 5 == 0]
maj = {o: Counter(c for s, oo, c in tr if oo == o).most_common(1)[0][0] for o in {v[1] for v in tr}}
glob = Counter(c for _, _, c in tr).most_common(1)[0][0]
p = [maj.get(o, glob) for _, o, _ in te]; y = [c for _, _, c in te]
print('objects', len(maj), 'test trials', len(te), 'object-majority kappa', kappa(p, y), 'acc', round(float(np.mean(np.array(p) == np.array(y))), 3))
