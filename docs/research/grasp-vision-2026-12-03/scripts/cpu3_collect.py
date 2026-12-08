import json, glob, os, sys
G = sys.argv[1]; out = {}
for f in sorted(glob.glob(f'{G}/cpu3/detail/detail_ep*_p*.log') + glob.glob(f'{G}/cpu3/detail/b/detail_ep*_p*.log')):
    L = open(f).read().splitlines()
    rs = [json.loads(l) for l in L if l.startswith('{"rescore"')]; ds = [json.loads(l) for l in L if l.startswith('{"detail"')]
    if not rs: print('MISSING', f); continue
    r = rs[-1]; d = ds[-1]['detail']; c = sorted(r['copies']); win = [l for l in L if l.startswith('setup')][0].split('window ')[1].split(' (')[0]
    k = os.path.basename(f)[7:-4]
    out[k] = dict(mean=r['mean'], worst2=round((c[0] + c[1]) / 2, 4), exact=r['exact'], copies=r['copies'], window=win,
                  hold_rise_max_cm=[x['hold_rise_max_cm'] for x in d], hold_add_cm_median=[x['hold_add_cm_median'] for x in d],
                  height_err_cm_median=[x['lift_err_cm_median'] for x in d])
json.dump(out, open(f'{G}/cpu3/fullwindow_scores.json', 'w'), indent=1)
for k, v in out.items(): print(k, v['window'], 'mean', v['mean'], 'w2', v['worst2'], 'exact', v['exact'], 'rise', v['hold_rise_max_cm'])
