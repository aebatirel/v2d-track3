# post-hoc (not pre-registered): H-mask3's AUROC restricted to objects with a valid mask; and which tracks drive it
import json, sys, numpy as np
mk, sc, pa, ck = [json.load(open(f)) for f in sys.argv[1:5]]
mi = {(r['arm'], r['episode'], r['object']): r['masked_iou'] for r in mk['tracks']}
lab = {(t['set'].replace('meshtrack_', ''), t['episode'], t['object']): t['tracked'] for t in pa['tracks'] if t['set'].startswith('meshtrack')}
valid = {(r['episode'], r['object']): r['valid'] for r in ck['objects']}
T = []
for r in sc['tracks']:
    a, e, o = r['arm'], r['episode'], r['object']
    m = mi.get((a, e, o), mi.get(('v2', e, o)) if a == 'v5mix' else None)
    l = lab.get((a, e, o), lab.get(('v2', e, o)) if a == 'v5mix' else None)
    T.append(dict(arm=a, ep=e, obj=o, m=m, vf=r['video_fit'], tr=l, valid=valid.get((e, o), False), path=r['path_mm']))
def au(X, key):
    pos = [1 - x[key] for x in X if not x['tr']]; neg = [1 - x[key] for x in X if x['tr']]
    return round(float(np.mean([(p > q) + 0.5 * (p == q) for p in pos for q in neg])), 3) if pos and neg else None
V = [x for x in T if x['valid']]
out = {'all': {'n': len(T), 'untracked': sum(not x['tr'] for x in T), 'masked': au(T, 'm'), 'video_fit': au(T, 'vf')},
       'valid_mask_only': {'n': len(V), 'untracked': sum(not x['tr'] for x in V), 'masked': au(V, 'm'), 'video_fit': au(V, 'vf')},
       'tracked_but_masked_below_0.3': sorted([(x['arm'], x['ep'], x['obj'], x['m'], x['valid']) for x in T if x['tr'] and x['m'] < 0.3]),
       'untracked_with_masked_above_0.5': sorted([(x['arm'], x['ep'], x['obj'], x['m'], x['valid'], x['path']) for x in T if not x['tr'] and x['m'] > 0.5])}
json.dump(out, open(sys.argv[5], 'w'), indent=1); print(json.dumps(out, indent=1))
