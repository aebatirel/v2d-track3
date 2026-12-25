import sys, numpy as np, pickle
sys.path[:0]=['.','probes']; import primitives7 as PR, lib6
seed=int(sys.argv[1]); s,m,d,r,ev,raw=PR.start('stove',seed)
old=lib6._surface; calls=[]
def probe(o,rgb):
    out=old(o,rgb); P=o['P']
    if o['length']>0.07 and o['width']>0.07:
        k=lib6._rack(o); calls.append((o,rgb))
        print('  surface',None if out is None else len(out),'size',round(o['length'],3),round(o['width'],3),'top',round(o['top'],3),'n',len(P),'rack',None if k is None else dict(wall=round(k['wall_top'],3),floor=round(k['floor'],4),fins=len(k['fins']),pitch=round(k['pitch'],3)),'box',lib6._open_box(o) is not None)
    return out
lib6._surface=probe
import importlib.util
sp=importlib.util.spec_from_file_location('p','programs6/stove.py'); p=importlib.util.module_from_spec(sp); sp.loader.exec_module(p)
print(seed,p.run(r,{}),[(q['kind'],q['color']) for q in [e for e in ev if e['ev']=='see'][1]['parts']])
pickle.dump(calls,open(f'{sys.argv[2]}/calls_{seed}.pkl','wb'))
