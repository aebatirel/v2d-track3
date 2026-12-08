"""Open the Hands23 checkpoint safely and write the copy demo.py loads.

The file came over a link whose TLS certificate had expired (2025-05-08). The owner accepted that download on
2026-12-04. It is opened ONLY with torch's weights-only unpickler, which accepts tensors and plain containers and runs
no code. If that load is refused, the only retry allows numpy's array reconstructors, still with the weights-only
unpickler; anything else stops the run.

The tensors are then checked against the Hands23 model built from the repo config: every parameter name and shape
must match. A wrong or tampered file would almost certainly fail this check.

The output is a new file holding only {'model': {name: tensor}}, written here. demo.py loads this copy, never the
downloaded one.
Usage (cwd = the hands23_detector repo): python h23_weights.py RAW.pth CLEAN.pth REPORT.json"""
import argparse
import json
import os
import sys

import torch

raw, clean, report = sys.argv[1:4]
rep = {'torch': torch.__version__}
try:
    ck = torch.load(raw, map_location='cpu', weights_only=True)
    rep['loader'] = 'weights_only'
except Exception as e:  # noqa: BLE001
    rep['weights_only_error'] = str(e)[:2000]
    import numpy as np
    core = getattr(np, '_core', None) or np.core
    allow = [core.multiarray._reconstruct, core.multiarray.scalar, np.ndarray, np.dtype] + \
            [type(np.dtype(t)) for t in ('float16', 'float32', 'float64', 'int32', 'int64', 'uint8', 'bool')]
    with torch.serialization.safe_globals(allow):
        ck = torch.load(raw, map_location='cpu', weights_only=True)
    rep['loader'] = 'weights_only + numpy array reconstructors'
sd = ck['model'] if isinstance(ck, dict) and 'model' in ck else ck
rep['other_top_level_keys'] = sorted(str(k) for k in ck if k != 'model') if isinstance(ck, dict) else []
sd = {(k[7:] if k.startswith('module.') else k): (v if isinstance(v, torch.Tensor) else torch.as_tensor(v))
      for k, v in sd.items()}

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.getcwd())   # the hands23 repo (demo, hodetector, utils)
import demo  # noqa: E402  (registers the Hands23 ROI heads; cwd = repo)
from detectron2.modeling import build_model  # noqa: E402

cfg = demo.set_cfg(argparse.Namespace(config_file='./faster_rcnn_X_101_32x8d_FPN_3x_Hands23.yaml', model_weights=clean,
                                      hand_thresh=0.7, first_obj_thresh=0.5, second_obj_thresh=0.3, hand_rela=0.3,
                                      obj_rela=0.7))
msd = build_model(cfg).state_dict()
missing = [k for k in msd if k not in sd]
unexpected = [k for k in sd if k not in msd]
shape = [k for k in msd if k in sd and tuple(msd[k].shape) != tuple(sd[k].shape)]
rep.update({'model_keys': len(msd), 'checkpoint_tensors': len(sd), 'missing': missing, 'unexpected': unexpected,
            'shape_mismatch': shape, 'parameters': int(sum(v.numel() for v in sd.values()))})
ok = not missing and not shape
rep['architecture_match'] = ok
json.dump(rep, open(report, 'w'), indent=1)
print(json.dumps({k: (v if not isinstance(v, list) or len(v) < 20 else f'{len(v)} items') for k, v in rep.items()},
                 indent=1))
if not ok:
    sys.exit('Hands23 checkpoint does not match the model built from the config: not used')
torch.save({'model': sd}, clean)
print('wrote', clean)
