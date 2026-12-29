"""Where the pressed iron was more than 1 mm beside the seam, and why: python3 beside.py <run dirs>. Diagnostics after a run; reads the true positions."""
import numpy as np, sys
for d in sys.argv[1:]:
    Z=np.load(d+'/run.npz'); t,e,st=Z['t'],1000*Z['err'],Z['state']; pr=Z['work']&(Z['force']>.4)&(Z['tip'][:,2]<.7012); off=1000*Z['off']; j=Z['jolt']; arc=Z['arc']
    bad=pr&(e>1); P=Z['pauses']
    print('==',d[-22:],'pressed %.0f s, beside %.1f s'%(pr.sum()*.02,bad.sum()*.02),{str(s):round(float((bad&(st==s)).sum()*.02),1) for s in np.unique(st[bad])})
    # solder state: does the arm know (off>.8 mm) or not (belief wrong), in a flash, near a jolt in the last 1 s, just after coming back
    jl=np.array([j[max(0,i-50):i+1].max() for i in range(len(j))]); al=np.array([arc[max(0,i-40):i+1].max() for i in range(len(arc))])
    back=np.zeros(len(t),bool)
    for p in P:
        if np.isfinite(p[3]): back|=(t>p[3]-.35)&(t<p[3]+.6)
    s=bad&(st=='solder')
    def c(m): return round(float((s&m).sum()*.02),1)
    print('   while soldering: arm knows it (belief >0.6 mm off) %.1f, does not know %.1f | in or right after a flash %.1f | jolt within 1 s %.1f | none of them %.1f | within .6 s after coming back %.1f'%(c(off>.6),c(off<=.6),c(al>0),c((jl>1.6)&(al==0)),c((jl<=1.6)&(al==0)),c(back)))
    # how large
    print('   1-1.5 mm %.1f s, 1.5-2.5 %.1f s, >2.5 %.1f s'%tuple(((bad&(e>a)&(e<=b)).sum()*.02) for a,b in ((1,1.5),(1.5,2.5),(2.5,99))))
