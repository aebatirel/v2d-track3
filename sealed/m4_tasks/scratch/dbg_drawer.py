import sys
sys.path.insert(0, '/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import numpy as np, mujoco, cv2
import harness4
seed = int(sys.argv[1])
out = '/tmp/claude-0/s/075597499440/scratchpad/dbgd'
class Rec:
    size = (960, 720)
    def begin(self, m, d, rb):
        self.m, self.d, self.rb = m, d, rb
        self.r = mujoco.Renderer(m, 480, 640); self.k = 0; self.last = None
    def hook(self, rb):
        self.k += 1
        if self.k % 50 == 0 and 2.0 < rb.t < 5.0:
            m, d = self.m, self.d
            tcp = d.site_xpos[m.site('tcp').id]
            kn = d.geom_xpos[m.geom('knob').id]
            pf = d.geom_xpos[m.geom('pad_fixed').id]; pm = d.geom_xpos[m.geom('pad_moving').id]
            con = [(m.geom(c.geom1).name, m.geom(c.geom2).name) for c in d.contact[:d.ncon]]
            con = [c for c in con if 'pad' in c[0] or 'pad' in c[1] or 'palm' in c[0] or 'palm' in c[1] or 'knob' in c]
            print(f't={rb.t:.2f} tcp={np.round(tcp,4)} knob={np.round(kn,4)} padF={np.round(pf,4)} padM={np.round(pm,4)} gap={rb.gap_now():.4f} con={con}')
        if abs(rb.t - 4.0) < 0.005:
            for cam in ('cam', 'view'):
                self.r.update_scene(self.d, camera=cam); cv2.imwrite(f'{out}_{cam}.png', self.r.render()[:, :, ::-1])
    def end(self, result): pass
res = harness4.run_trial('/home/user/v2d-track3/sealed/m4_tasks/drawer.py', seed, '/home/user/v2d-track3/sealed/m4_tasks/oracle_drawer.py', recorder=Rec(), oracle=True, time_limit=60)
res.pop('log'); print(res)
