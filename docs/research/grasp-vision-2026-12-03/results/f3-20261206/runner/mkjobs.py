import json, sys
# mkjobs.py HOLDS.json DT [TAGPREFIX] -> job lines for runq.sh (included holds x R0/R70/RS)
H = json.load(open(sys.argv[1])); dt = sys.argv[2]; pre = sys.argv[3] if len(sys.argv) > 3 else ''
F = {'R0': '', 'R70': '--F_fixed 70', 'RS': '--torsion --settle'}
for ep, rows in H.items():
    for r in rows:
        if r['included']:
            for t, f in F.items(): print(f"{ep} {r['phase']} {r['g']} {dt} {pre}{t} {f}".strip())
