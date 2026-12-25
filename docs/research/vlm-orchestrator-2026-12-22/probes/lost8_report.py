"""Interim or final view of lost8.sh runs: python3 probes/lost8_report.py <results/m8/lost_*...>"""
import json, sys, collections
for d in sys.argv[1:]:
    T=[json.loads(l) for l in open(f'{d}/run/trials.jsonl')]; print(d,'success',sum(t['success'] for t in T),'/',len(T),dict(collections.Counter(t['failure'] for t in T if not t['success'])))
    ev=collections.Counter(e['ev'] for t in T for e in t['log']['events'] if e['ev'] in ('landed_off','carry_lower','rest_is_a_part','unexplained_points')); print('  events',dict(ev))
    for t in T:
        if t['success']: continue
        E=t['log']['events']; ref=[e.get('detail') for e in E if e['ev']=='refusal']
        print('  ',t['seed'],t['failure'],'|',(ref[-1] or '')[:170] if ref else '','| last look',[p['kind'] for p in [e for e in E if e['ev']=='see'][-1]['parts']])
