"""After the last seam: how far the belief is off, how fast the iron moves, how hard the foot is pushed. endrun.py <run dirs>"""
import sys,json,numpy as np; sys.path.insert(0,'.')
from drift import wrong
for f in sys.argv[1:]:
    Z=np.load(f+'/run.npz'); t=Z['t']; st=Z['state']; k=np.nonzero(np.isin(st,['solder','back','hold','touch']))[0][-1]; W=np.hypot(*wrong(Z).T); s=json.load(open(f+'/score.json'))
    b=Z['base']; c,sn=np.cos(b[:,2]) if b.shape[1]>2 else 1,0; r=1000*(Z['tip'][:,:2]-b[:,:2]); v=np.hypot(*np.gradient(1000*Z['tip'][:,:2],axis=0).T)*50
    q=slice(k+50,None); print('%-14s after %.0f s for %.0f s: belief off up to %.0f mm, iron up to %.0f mm/s, jolt up to %.1f, cart moved %.0f mm, tip from foot x %.0f..%.0f y %.0f..%.0f mm | maps %s %s'%(f[-14:],t[k],t[-1]-t[k],W[q].max(),np.percentile(v[q],99.8),Z['jolt'][q].max(),1000*np.ptp(b[len(t)-100:,0]),r[q][:,0].min(),r[q][:,0].max(),r[q][:,1].min(),r[q][:,1].max(),s.get('light',{}).get('new_maps') if isinstance(s.get('light'),dict) else '',(s['fault'] or '')[:30]))
