"""metal.py <names in s/>: iron on the metal beside the seam, in the air, pauses, over all moments of a version"""
import sys,glob,numpy as np; from drift import pauses,wrong
for v in sys.argv[1:]:
    T={2:0,3:0,4:0}; n=0; W=[]; P=[]; hold=0; B=[]; run=0; so=0
    for f in [f's/{v}/{l}_{m}/run.npz' for l in (1,3,22,24) for m in (20,50,80,110,140,170,200)]:
        Z=np.load(f); on=Z['work']&(Z['force']>.4)&(Z['tip'][:,2]<.7012); e=1000*Z['err']; run+=1; W.append((e[on].max() if on.any() else 0,f.split('/')[-2]))
        for k in T: T[k]+=(on&(e>k)).sum()*.02
        i=np.nonzero(on&(e>3))[0]; n+=len(np.split(i,np.nonzero(np.diff(i)>25)[0]+1)) if len(i) else 0
        P+=pauses(Z); hold+=np.isin(Z['state'],['hold','back']).sum()*.02; so+=(Z['state']=='solder').sum()*.02; B.append(np.hypot(*wrong(Z).T).max() if len(Z['t'])>300 else 0)
    s=np.array([p[2] for p in P]); W.sort(reverse=True)
    print(f"{v}: {run} moments | on the metal over 2 / 3 / 4 mm: {T[2]:.2f} / {T[3]:.2f} / {T[4]:.2f} s, over 3 mm in {n} places, worst {', '.join('%.1f (%s)'%w for w in W[:4])} | air: {len(P)} pauses, 95 % {np.percentile(s,95):.1f}, worst {s.max():.1f}, over 1 cm {(s>10).sum()}, fastest {max(p[3] for p in P):.0f} mm/s | paused {hold:.0f} s, soldering {so:.0f} s")
