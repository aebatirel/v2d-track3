"""GL scoring (stepGL_prereg.md, frozen before any label existed). Grasp labels of the 47 G2 holds from two blinded
model passes (and the owner's, if given) vs the pressure map's palm share (G2). No ground truth is read.

coarse4 per label: 'other' if view is not_visible or contact is not prehensile (non-prehensile, hook, no contact),
else power_class (power / intermediate / precision; 'other' if missing).
Consensus = the coarse4 class where both passes agree, else 'disagree'.
Reliability gate: Cohen's kappa, pass 1 vs pass 2, coarse4 over all 47 holds; < 0.40 -> H-G2c INVALID.
H-G2c: on tracked holds with a palm share and consensus in {power, intermediate, precision}: AUROC(palm share; power vs
intermediate + precision) >= 0.65 -> not falsified, else falsified; INVALID if a class has < 3 holds.
Descriptive: per-pass AUROC, label distributions (what grasp types occur), agreement with Hands23 and with our class.
Owner labels (optional OWNER.json, same format): if >= 10 holds, owner-vs-model agreement and H-G2c on owner labels.
Usage: gl_score.py IDMAP.json G2_TYPE.json PASS1.json PASS2.json OUT.json [OWNER.json]"""
import json
import sys
from collections import Counter

import numpy as np

IDM, G2, P1, P2, OUT = sys.argv[1:6]
OWN = sys.argv[6] if len(sys.argv) > 6 else None
idm = json.load(open(IDM)); g2 = json.load(open(G2))['holds']
row = {(r['ep'], r['hand'], r['object'], tuple(r['frames'])): r for r in g2}
L1, L2 = json.load(open(P1)), json.load(open(P2))
LO = json.load(open(OWN)) if OWN else {}
CL = ('power', 'intermediate', 'precision')


def coarse(l):
    if not l or l.get('view') == 'not_visible' or l.get('contact') != 'prehensile':
        return 'other'
    return l.get('power_class') if l.get('power_class') in CL else 'other'


def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b); cats = sorted(set(a) | set(b))
    po = float(np.mean(a == b)); pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in cats)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def auroc(lab, sc):
    lab, sc = np.asarray(lab, bool), np.asarray(sc, float); P, N = sc[lab], sc[~lab]
    return None if len(P) == 0 or len(N) == 0 else round(float(np.mean([(p > n) + 0.5 * (p == n) for p in P for n in N])), 3)


def test(cls_of):
    use = [(hid, r) for hid, r in R if r['tracked'] and r['palm'] is not None and cls_of(hid) in CL]
    lab = [cls_of(h) == 'power' for h, _ in use]; sc = [r['palm'] for _, r in use]
    npw, nng = sum(lab), len(lab) - sum(lab)
    return dict(n=len(use), power=npw, not_power=nng, auroc=auroc(lab, sc), invalid_small=min(npw, nng) < 3)


R = []
for hid, v in sorted(idm.items()):
    r = row[(v['ep'], v['hand'], v['object'], tuple(v['frames']))]
    R.append((hid, r))
ids = [h for h, _ in R]
c1 = {h: coarse(L1.get(h)) for h in ids}; c2 = {h: coarse(L2.get(h)) for h in ids}
cons = {h: c1[h] if c1[h] == c2[h] else 'disagree' for h in ids}
k12 = kappa([c1[h] for h in ids], [c2[h] for h in ids])
t = test(lambda h: cons[h])
V = ('INVALID: pass agreement kappa < 0.40' if k12 is None or k12 < 0.40 else
     'INVALID: < 3 holds in a class' if t['invalid_small'] else
     'not falsified' if t['auroc'] >= 0.65 else 'falsified')
dist = {}
for nm, L in (('pass1', L1), ('pass2', L2)):
    dist[nm] = dict(contact=Counter(L[h].get('contact') for h in ids if h in L),
                    coarse4=Counter(coarse(L.get(h)) for h in ids),
                    feix=Counter(str(L[h].get('feix')) for h in ids if h in L),
                    view=Counter(L[h].get('view') for h in ids if h in L),
                    confidence=Counter(L[h].get('confidence') for h in ids if h in L))
byobj = {}
for h, r in R:
    byobj.setdefault(r['object'], Counter())[cons[h]] += 1
h23 = [(cons[h], r['h23']) for h, r in R if r['h23'] and cons[h] in CL]
ours = [(cons[h], r['ours']) for h, r in R if r['ours'] and cons[h] in CL + ('other',)]
S = dict(holds=len(ids), labelled_pass1=sum(h in L1 for h in ids), labelled_pass2=sum(h in L2 for h in ids),
         kappa_pass1_pass2_coarse4=k12,
         kappa_pass1_pass2_contact=kappa([str(L1.get(h, {}).get('contact')) for h in ids], [str(L2.get(h, {}).get('contact')) for h in ids]),
         feix_exact_agreement=round(float(np.mean([L1.get(h, {}).get('feix') == L2.get(h, {}).get('feix') for h in ids])), 3),
         consensus=Counter(cons.values()),
         H_G2c=dict(t, verdict=V),
         per_pass=dict(pass1=test(lambda h: c1[h]), pass2=test(lambda h: c2[h])),
         vs_hands23=dict(n=len(h23), agreement=round(float(np.mean([(a == 'power') == (b == 'power') for a, b in h23])), 3) if h23 else None,
                         kappa=kappa(['power' if a == 'power' else 'other' for a, _ in h23], ['power' if b == 'power' else 'other' for _, b in h23]) if h23 else None),
         vs_ours=dict(n=len(ours), kappa=kappa(['power' if a == 'power' else 'other' for a, _ in ours], ['power' if b == 'power' else 'other' for _, b in ours]) if ours else None),
         distribution=dist, consensus_by_object=byobj)
if LO:
    co = {h: coarse(LO[h]) for h in ids if h in LO}
    S['owner'] = dict(n=len(co), agree_consensus=round(float(np.mean([co[h] == cons[h] for h in co])), 3) if co else None,
                      kappa_vs_pass1=kappa([co[h] for h in co], [c1[h] for h in co]) if co else None)
    if len(co) >= 10:
        S['owner']['H_G2c_owner'] = test(lambda h: co.get(h))
print(json.dumps(S, indent=1, default=dict))
json.dump(dict(summary=S, holds={h: dict(pass1=L1.get(h), pass2=L2.get(h), owner=LO.get(h), coarse1=c1[h], coarse2=c2[h],
                                         consensus=cons[h], palm=r['palm'], h23=r['h23'], ours=r['ours'], tracked=r['tracked'],
                                         ep=r['ep'], hand=r['hand'], object=r['object'], frames=r['frames'])
                                 for h, r in R}), open(OUT, 'w'), indent=1, default=dict)
