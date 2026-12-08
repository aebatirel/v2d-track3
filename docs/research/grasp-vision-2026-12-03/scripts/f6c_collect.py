"""F6c verdicts (stepF6c_prereg.md). Held-out eval episodes, GT-free: every score compares against OUR reference; eval
episodes have no ground truth we may read and none is read.
Usage: f6c_collect.py F6C_DIR F6B_SCORES.json OUT.json
  F6C_DIR: holds.json and runs4/<TAG>_ep<N>_h<phase>/scores.json, TAG C6 (contact squeeze) or P6 (patch squeeze).
  F6B_SCORES.json: results/f6b-20261206/scores.json (the seen G2 / G4 / G5 grips on the six eval pots).
Cells: a (tag, episode, hold, arm) outcome. A cell is UNSEEN if its episode is not one of F6b's six, or if it is G1 on one
of the six and its grip differs from every grip F6b rolled out on that hold. A grip is identified by
(F_min, width, approach_up, other-object overlap) at selection, which does not depend on the human pair."""
import json, math, os, sys

W, F6B, OUT = sys.argv[1:4]
SEEN = {1, 3, 5, 6, 8, 28}; ARMS = ('G1', 'G2', 'G4', 'G5'); TAGS = ('C6', 'P6'); OK = 6
H = json.load(open(f'{W}/holds.json')); B = json.load(open(F6B))
gid = lambda s: None if s is None else (s.get('Fmin_N'), s.get('width_mm'), s.get('approach_up'), s.get('pen_other_mm'))


def wilson(k, n, z=1.96):
    if n == 0: return None
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


rows = []
for ep in sorted(H, key=int):
    for h in H[ep]:
        if not h['included']: continue
        o = h['object']; r = dict(ep=int(ep), phase=h['phase'], object=o, g=h['g'], ref_rise_cm=h['ref_rise_cm'],
                                  thumb_index=h['thumb_index'], seen_ep=int(ep) in SEEN)
        b = B.get(f'E6_ep{ep}_h{h["phase"]}')
        r['f6b'] = {} if b is None else {a: dict(id=gid(b['holds'][0]['arms'].get(a)), on_path=b['arms'][a][o]['on_path'])
                                         for a in ('G2', 'G4', 'G5') if a in b['holds'][0]['arms'] and o in b['arms'].get(a, {})}
        for t in TAGS:
            f = f'{W}/runs4/{t}_ep{ep}_h{h["phase"]}/scores.json'; S = json.load(open(f)) if os.path.exists(f) else None
            r[t] = None if S is None else {}
            if S is None: continue
            hs = S['holds'][0]; r[t + '_cand'] = {k: hs['cand_stats'].get(k) for k in ('kept', 'load_feasible', 'thin_kept')}
            for a in ARMS:
                s = hs['arms'].get(a); m = S['arms'].get(a, {})
                if s is None or not m or o not in m: r[t][a] = None; continue
                r[t][a] = dict(on_path=m[o]['on_path'], lift=m[o]['lift'], id=gid(s), thin=s.get('thin'), Fmin_N=s.get('Fmin_N'),
                               Fmin_q_N=s.get('Fmin_q_N'), F_N=s.get('F_N'), width_mm=s.get('width_mm'), D_cm=s.get('D_cm'))
        rows.append(r)


def unseen(r, a, t='C6'):
    c = (r.get(t) or {}).get(a)
    if c is None: return False
    if not r['seen_ep']: return True
    return a == 'G1' and all(c['id'] != v['id'] for v in r['f6b'].values())


U = [r for r in rows if not r['seen_ep']]
V = {}
# C1, the part rule: unseen contact cells, one count per distinct grip per hold
grips = []
for r in rows:
    seen_ids = set()
    for a in ARMS:
        if not unseen(r, a): continue
        c = r['C6'][a]
        if c['id'] in seen_ids or c['thin'] is None: continue
        seen_ids.add(c['id']); grips.append(dict(ep=r['ep'], phase=r['phase'], object=r['object'], arm=a, thin=c['thin'], on_path=c['on_path']))
body = [x for x in grips if x['thin'] is False]; thin = [x for x in grips if x['thin'] is True]
kb = sum(x['on_path'] >= OK for x in body); kt = sum(x['on_path'] >= OK for x in thin)
rb = kb / len(body) if body else None; rt = kt / len(thin) if thin else None
V['C1_part_rule'] = dict(body=[len(body), kb, rb and round(rb, 3), wilson(kb, len(body))],
                         thin=[len(thin), kt, rt and round(rt, 3), wilson(kt, len(thin))],
                         verdict='untestable' if len(body) < 3 or len(thin) < 3 else ('not falsified' if rb > rt else 'falsified'))
# C2, body-first over the human pair (unseen episodes, contact)
pairs = [(r['ep'], r['phase'], r['C6']['G5']['on_path'], r['C6']['G1']['on_path']) for r in U
         if r.get('C6') and r['C6'].get('G1') and r['C6'].get('G5') and r['C6']['G1']['id'] != r['C6']['G5']['id']]
s5 = sum(p[2] for p in pairs); s1 = sum(p[3] for p in pairs)
V['C2_body_first_vs_pair'] = dict(holds=pairs, G5=s5, G1=s1, verdict='untestable' if not pairs else ('not falsified' if s5 > s1 else 'falsified'))
# C3 / C4, patch squeeze (unseen episodes, G5)
g5 = [(r['ep'], r['phase'], (r.get('C6') or {}).get('G5'), (r.get('P6') or {}).get('G5')) for r in U]
ran = [x for x in g5 if x[2] is not None and x[3] is not None]
tc = sum(x[2]['on_path'] for x in ran); tp = sum(x[3]['on_path'] for x in ran)
big = [(x[0], x[1], x[2]['on_path'], x[3]['on_path']) for x in ran if x[2]['on_path'] >= OK and x[2]['on_path'] - x[3]['on_path'] >= 3]
miss = [(x[0], x[1]) for x in g5 if (x[2] is None) != (x[3] is None)]
V['C3_patch_no_harm'] = dict(contact=tc, patch=tp, big_losses=big, one_sided_missing=miss,
                             verdict='untestable' if not ran else ('not falsified' if tp >= tc - 3 and not big else 'falsified'))
V['C4_patch_helps'] = dict(contact=tc, patch=tp, changed=[(x[0], x[1], x[2]['on_path'], x[3]['on_path']) for x in ran if x[2]['on_path'] != x[3]['on_path']],
                           verdict='untestable' if not ran else ('not falsified' if tp > tc else 'falsified'))
# Descriptive
D = {}
fin = [x[3] for x in g5 if x[3] is not None]
D['final_pipeline_G5_patch_unseen'] = dict(holds=len(fin), on_path_copies=sum(c['on_path'] for c in fin), copies=8 * len(fin),
                                           holds_ge6=sum(c['on_path'] >= OK for c in fin), holds_ge6_wilson=wilson(sum(c['on_path'] >= OK for c in fin), len(fin)),
                                           lift_copies=sum(c['lift'] for c in fin))
D['totals_unseen'] = {t: {a: sum(((r.get(t) or {}).get(a) or {}).get('on_path', 0) for r in U) for a in ARMS} for t in TAGS}
D['G1_seen_eps'] = [(r['ep'], r['phase'], r['object'], unseen(r, 'G1'), *[((r.get(t) or {}).get('G1') or {}).get('on_path') for t in TAGS]) for r in rows if r['seen_ep']]
det = []
for r in rows:
    if not r['seen_ep'] or not r.get('C6'): continue
    for a in ('G2', 'G4', 'G5'):
        c = r['C6'].get(a)
        if c is None: continue
        for v in r['f6b'].values():
            if v['id'] == c['id'] and v['on_path'] != c['on_path']: det.append((r['ep'], r['phase'], a, v['on_path'], c['on_path']))
D['determinism_mismatches_seen'] = det
D['pair_coverage'] = dict(included=len(rows), thumb_index=sum(r['thumb_index'] for r in rows),
                          G1_selected=sum(1 for r in rows if (r.get('C6') or {}).get('G1') is not None))
print(json.dumps(V, indent=1)); print(json.dumps(D, indent=1))
for r in rows:
    def f(t, a):
        c = (r.get(t) or {}).get(a)
        return '-' if c is None else f"{c['on_path']}({c['lift']}){'t' if c['thin'] else 'b' if c['thin'] is False else '?'}"
    print(f"ep{r['ep']:>2} h{r['phase']} {r['object']:<18} g {r['g']:>3} pair {int(r['thumb_index'])} {'SEEN' if r['seen_ep'] else '    '} | "
          + ' | '.join(f"{t} " + ' '.join(f"{a} {f(t, a)}" for a in ARMS) for t in TAGS)
          + f" | F C6/P6 G5 {((r.get('C6') or {}).get('G5') or {}).get('F_N')}/{((r.get('P6') or {}).get('G5') or {}).get('F_N')}")
json.dump(dict(verdicts=V, descriptive=D, grips_C1=grips, rows=rows), open(OUT, 'w'), indent=1)
