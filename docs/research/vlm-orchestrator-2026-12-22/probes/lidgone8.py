"""Diagnosis: Gemma's toybox rep2 program on v6, what see() makes of the lid against the true poses."""
import sys, numpy as np, importlib.util, mujoco
sys.path[:0]=['.','probes']; import primitives7 as PR, importlib; lib6=importlib.import_module(sys.argv[2])
seed=int(sys.argv[1]); s,m,d,r,ev,raw=PR.start('toybox',seed)
names=[m.body(i).name for i in range(m.nbody) if m.body_jntnum[i] and m.jnt_type[m.body_jntadr[i]]==0]
os_=lib6.see; osp=lib6._split_known; k=[0]
def split(r_,o,log=None):
    out=osp(r_,o,log); st=lib6._state(r_); c=lib6._cells(o['P'])
    print('   blob',np.round(o['center'],3),round(o['length'],3),round(o['width'],3),'z',round(float(o['P'][:,2].min()),3),round(o['top'],3),'n',len(o['P']),'known',{i:(len(q['cells']),round(len(q['cells']&c)/max(1,len(q['cells'])),2)) for i,q in (st.get('known',{}) if st else {}).items()},'->',[(np.round(b['center'],3).tolist(),round(b['length'],3),round(b['width'],3),round(b['top'],3),b['n']) for b in out]); return out
lib6._split_known=split
def see(*a,**kw):
    print('see t',round(r.t,2)); print('  true',{b:PR.pose(m,d,b)[0].round(3).tolist()+[round(PR.pose(m,d,b)[2])] for b in names}); o=os_(*a,**kw)
    print('  parts',[(p.id,p.kind,p.center.round(3).tolist(),round(p.top,3)) for p in o.parts]); k[0]+=1
    rgb,P=raw.look() if False else (None,None); return o
lib6.see=see
sp=importlib.util.spec_from_file_location('p',sys.argv[3]); p=importlib.util.module_from_spec(sp); sp.loader.exec_module(p); p.see=see
print(p.run(r,{}))
