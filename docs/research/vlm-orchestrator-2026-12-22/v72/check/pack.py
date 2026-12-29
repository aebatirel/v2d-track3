"""The runs in short, for git: one line per run (task, scene, solved, fingerprint of everything but the wall time). python3 pack.py <folder of runs> <out.tsv>"""
import hashlib,json,sys
sys.argv=[sys.argv[0]]+sys.argv[1:]
src=open(__file__.replace('pack.py','same.py')).read(); exec(src[:src.index('A,B=')])
with open(sys.argv[2],'w') as f:
    f.write('task\tscene\tsolved\tfailure\tfingerprint\n')
    for (t,s),x in sorted(load(sys.argv[1]).items()): f.write(f"{t}\t{s}\t{int(x['success'])}\t{x.get('failure') or ''}\t{hashlib.sha256(json.dumps(strip(x),sort_keys=True,default=str).encode()).hexdigest()[:16]}\n")
