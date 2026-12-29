"""Table of gate_yield.sh runs: python3 push_table.py <dir> [<dir without the reflex>]"""
import glob, json, statistics as st, sys
def read(d):
    T = {}
    for p in sorted(glob.glob(d + '/*.txt')):
        for l in open(p):
            r = json.loads(l); T.setdefault(r['task'], {})[r['seed']] = r
    return T
A = [read(d) for d in sys.argv[1:]]
print('| task |' + ''.join(' success | worst 10 ms push (N) | worst 50 ms average | scenes over 40 N (50 ms) |' for _ in A) + '\n|---|' + '---|---|---|---|' * len(A))
for t in sorted(A[0]):
    print(f'| {t} |' + ''.join((lambda R: f" {sum(r['ok'] for r in R)}/{len(R)} | {max(r['peak'] for r in R):.0f} | {max(r['peak50'] for r in R):.0f} | {sum(r['peak50'] > 40 for r in R)} |")(list(X.get(t, {}).values())) if X.get(t) else ' - | - | - | - |' for X in A))
for X in A:
    R = [r for t in X.values() for r in t.values()]
    print(f"\n{sum(r['ok'] for r in R)}/{len(R)} scenes; {sum(sum(r['ok'] for r in t.values()) >= .9 * len(t) for t in X.values())} of {len(X)} tasks at 90 %; 50 ms push <= 40 N in {sum(r['peak50'] <= 40 for r in R)}, worst {max(r['peak50'] for r in R):.0f} N; crashes {sum(r['error'] is not None for r in R)}")
    print('failures:', sorted((r['task'], r['seed'], r['failure']) for r in R if not r['ok']))
    print('over 40 N:', sorted((r['task'], r['seed'], r['peak50'], r['top'][0][2] if r['top'] else '') for r in R if r['peak50'] > 40))
    if all('self_n' in r for r in R): print(f"arm against itself: {sum(r['self_n'] > 0 for r in R)} scenes, hardest {max(r['self_n'] for r in R)} N; own links nearer than 5 mm in {sum(r['self_mm'] < 5 for r in R)}, nearest {min(r['self_mm'] for r in R):.1f} mm", sorted((r['task'], r['seed'], r['self_mm']) for r in R if r['self_mm'] < 5)[:12])
