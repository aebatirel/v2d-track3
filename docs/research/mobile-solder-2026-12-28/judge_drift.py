"""Were the predictions P1-P5 of 2026-12-29 (docs/work-log.md, written before the test) right? python3 judge_drift.py <scores.json of score_drift.py>. Prints the verdicts and the table for the report."""
import json
import sys

S = json.load(open(sys.argv[1]))
C, n, o = ('long', 'knock', 'usual'), {c: S['new_' + c] for c in ('long', 'knock', 'usual')}, {c: S['old_' + c] for c in ('long', 'knock', 'usual')}
say = lambda name, parts: print(f"{name}: {'HELD' if all(ok for ok, _ in parts) else 'FAILED'}  " + '; '.join(('' if ok else 'NOT: ') + t for ok, t in parts))
a, b = n['long']['belief_rms_worst_n']['2'], o['long']['belief_rms_worst_n']['2']
say('P1', [(a[0] <= 5, f'after 2 s {a[0]} mm (at most 5)'), (a[0] <= .5 * b[0], f'old arm {b[0]} (at most half)')])
x, y = (sum(q[c]['stray_over_1cm'] for c in C[:2]) for q in (n, o))
w = max(n[c]['stray_worst'] for c in C[:2])
say('P2', [(x <= 4, f'{x} strays over 1 cm (at most 4)'), (x <= y / 4, f'old arm {y} (at most a quarter)'), (w <= 25, f'worst {w} mm (at most 25)')])
v, f = max(n[c]['fastest_mm_s'] for c in C), max(n[c]['foot_m_s2'] for c in C)
say('P3', [(v <= 250, f'fastest {v} mm/s (at most 250)'), (f <= 9, f'foot {f} m/s2 (at most 9)')])
p = [(all(n[c]['seams'] == '16/16' for c in C), 'seams ' + ', '.join(n[c]['seams'] for c in C)), (max(n[c]['metal_worst'] for c in C) <= 5.5, f"largest error on the metal {max(n[c]['metal_worst'] for c in C)} mm (at most 5.5)")]
for c in C:
    p += [(n[c]['soldered'] >= 99.85, f"{c}: soldered {n[c]['soldered']} % (at least 99.85, old {o[c]['soldered']})"), (n[c]['beside_s']['3'] <= o[c]['beside_s']['3'] + .5, f"over 3 mm {n[c]['beside_s']['3']} s, old {o[c]['beside_s']['3']} (at most 0.5 more)"),
          (n[c]['pause_s_per_panel'] <= o[c]['pause_s_per_panel'], f"pauses {n[c]['pause_s_per_panel']} s, old {o[c]['pause_s_per_panel']}")]
say('P4', p)
e = max(n[c]['after_work_belief_mm_iron_mm_s_foot_m_s2'][1] for c in C)
say('P5', [(not any(n[c]['faults'] for c in C), 'no program error' if not any(n[c]['faults'] for c in C) else str([n[c]['faults'] for c in C])), (e <= 350, f'iron after the last seam {e} mm/s (at most 350)')])
print('\n| | Belief off after 1 / 2 / 3 s blind (rms) | Lifted iron strayed over 1 cm | Worst stray | Fastest in the air | Hardest push at the foot | Soldered | Largest error on the metal / time over 3 mm | Pauses per panel |\n|---|---|---|---|---|---|---|---|---|')
for c, t in zip(C, ('**Long flashes**, 4.5 s every 30 s', '**A flash at every knock**', '**Usual harsh light**')):
    for q, k in ((n, 'new arm'), (o, 'old arm')):
        q = q[c]
        r = ' / '.join(f"{q['belief_rms_worst_n'][h][0]:.1f}" if h in q['belief_rms_worst_n'] else '-' for h in '123')
        print(f"| {t + ', ' if k == 'new arm' else ''}{k} | {r} mm | {q['stray_over_1cm']} of {q['pauses']} | {q['stray_worst']:.0f} mm | {q['fastest_mm_s'] / 1000:.2f} m/s | {q['foot_m_s2']:.1f} m/s2 | {q['seams'].replace('/', ' of ')} seams, {q['soldered']:.2f} % | {q['metal_worst']} mm / {q['beside_s']['3']:.1f} s | {q['pause_s_per_panel']:.0f} s |")
