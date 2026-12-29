"""grow.py <version names>: how far the belief is wrong after so many seconds without a used picture (mm, all blind stretches of the moments)."""
import sys,glob,numpy as np
T=[.5,1,1.5,2,2.5,3,3.5,4]
for v in sys.argv[1:]:
    D={x:[] for x in T}; per={}
    for p in sorted(glob.glob('s/%s/*/run.npz'%v)):
        Z=np.load(p); t,E,b,tu=Z['t'],Z['est'],Z['base'][:,:2],Z['turn']; see=Z['trust'][:,0]&(Z['usable']>.3)
        q0=np.median(E[:,2]-tu); R=np.array([[np.cos(q0),np.sin(q0)],[-np.sin(q0),np.cos(q0)]]); d=1000*(E[:,:2]@R.T-b); g=see
        ref=np.median(d[g],0) if g.sum()>20 else np.median(d[:20],0)
        i=0
        while i<len(t):
            if see[i]: i+=1; continue
            j=i
            while j+1<len(t) and not see[j+1]: j+=1
            for x in T:
                k=i+int(round((x-.25)*50))
                if k<=j: D[x].append(np.hypot(*(d[k]-ref)))
            if (j-i)*.02+.25>1.5: per[p.split('/')[-2]+'@%.1f'%t[i]]=(round((j-i)*.02+.25,1),round(np.hypot(*(d[i:j+1]-ref).T).max(),1),*np.round(d[j]-ref,1).tolist())
            i=j+1
    print(v,' | '.join('%.1f s: n %d rms %.1f median %.1f max %.1f'%(x,len(a),np.sqrt(np.mean(np.square(a))),np.median(a),max(a)) for x,a in D.items() if a))
    if '-v' in sys.argv or len(sys.argv)==2: print('   ',per)
