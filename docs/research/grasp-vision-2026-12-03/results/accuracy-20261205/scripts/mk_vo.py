import sys, numpy as np
P = np.load(sys.argv[1]); W = P['world_T_cam'].astype(float)
np.savez(sys.argv[2], **{k[6:]: np.stack([W[i] @ P[k][i].astype(float) for i in range(len(W))]) for k in P.files if k.startswith('cam_T_')})
