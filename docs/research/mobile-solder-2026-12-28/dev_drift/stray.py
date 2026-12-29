"""How far the lifted iron strays: stray.py [-v] <run dirs>. For every pause: greatest distance of the true tip from the spot where it goes on afterwards, greatest speed in the air, hardest push at the foot."""
import sys,numpy as np
def pauses(p):
    Z=np.load(p+'/run.npz'); t,st,tip=Z['t'],Z['state'],1000*Z['tip'][:,:2]; h=np.isin(st,['hold','back']); out=[]; i=0
    see=Z['trust'][:,0]&(Z['usable']>.3)
    while i<len(t):
        if not h[i]: i+=1; continue
        j=i
        while j+1<len(t) and h[j+1]: j+=1
        a=min(i+15,j)                                                  # 0.3 s to go back to before the spot
        end=st[min(j+1,len(t)-1)]=='solder' and j+1<len(t)
        G=tip[j]; d=np.hypot(*(tip[a:j+1]-G).T); v=np.hypot(*np.gradient(tip[max(0,i-2):j+1],axis=0).T)*50 if j-i>3 else np.zeros(1)
        b=~see[i:j+1]; n=m=0
        for x in b: n=n+1 if x else 0; m=max(m,n)
        k=slice(a,j+1); kn=Z['jolt'][k]
        out.append((t[i],t[j]-t[i],m*.02,d.max(),np.percentile(v,99.5),kn.max(),end,Z['tip'][i+int(np.argmax(np.r_[np.zeros(a-i),d])),2]*1000-700))
        i=j+1
    return np.array(out,float).reshape(-1,8)
if __name__=='__main__':
    v='-v' in sys.argv; A=[]
    for p in [a for a in sys.argv[1:] if a!='-v']:
        P=pauses(p); A.append(P)
        if v:
            for r in P[P[:,3]>8]: print(p[-9:],'pause at %.1f s for %.1f s, blind %.1f s: strayed %.0f mm (height %.1f mm), up to %.0f mm/s, foot %.1f m/s2%s'%(*r[:4],r[7],*r[4:6],'' if r[6] else '  (ends otherwise)'))
    A=np.vstack(A); f=lambda x:' '.join('%d'%(A[:,3]>k).sum() for k in x)
    print('%d pauses, %.0f s | strayed: median %.1f, 95 %% %.1f, worst %.1f mm; >5/10/20/40 mm: %s | speed in the air 95 %% %.0f, worst %.0f mm/s | foot worst %.1f m/s2'%(len(A),A[:,1].sum(),np.median(A[:,3]),np.percentile(A[:,3],95),A[:,3].max(),f((5,10,20,40)),np.percentile(A[:,4],95),A[:,4].max(),A[:,5].max()))
