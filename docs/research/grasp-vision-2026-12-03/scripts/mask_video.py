"""Step C, box side (2026-12-05): ground-truth-free object masks on the colour camera a, for the masked fit score
(stepC_prereg.md). No track and no mesh are used, so the masks are the same for every mesh arm.

- Object names (slot order only) from the public parquet, as perc2.py reads them. The pose field is not read.
- Frame-0 prompts: Grounding DINO tiny (det_rules.GroundingDino, prompt = det_rules.prompt(name)) on camera-a frame
  A_OFFSET (= stereo frame 0, det_rules.A_OFFSET), top 5 boxes per name. One box per object: the combination with the
  highest summed score among those whose boxes overlap pairwise by IoU < 0.5.
- SAM2.1 hiera-large video predictor at SCALE of camera a (2028 x 1520 -> 1014 x 760), one box prompt per object on that
  frame, propagated forward through the episode. No re-prompting.
- Output OUT/masks.npz: masks (n_frames, n_objects, H, W) bit-packed on the last axis, for stereo frames 0..N-1 (camera-a
  frame k + A_OFFSET); names; scale. OUT/prompts.json: boxes, scores, choice. OUT/f0.jpg: frame-0 overlay (store
  only).
Usage: python mask_video.py EP OUT_DIR [SCALE=0.5]   (data under /content/t3 as fetch_data.sh lays it out)"""
import itertools
import json
import os
import shutil
import sys
import tempfile
import time

import cv2
import numpy as np
import pyarrow.parquet as pq
import torch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'pipeline'))
import det_rules  # noqa: E402

EP, OUT = int(sys.argv[1]), sys.argv[2]
SCALE = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
D = os.environ.get('T3', '/content/t3')
os.makedirs(OUT, exist_ok=True)
t0 = time.time()
log = lambda *a: print(f'[{time.time() - t0:7.1f}s]', *a, flush=True)  # noqa: E731

names = [o['name'] for o in pq.read_table(f'{D}/ep{EP}.parquet', columns=['observation.objects'])
         .column('observation.objects')[0].as_py()]
n_stereo = pq.read_metadata(f'{D}/ep{EP}.parquet').num_rows
cap = cv2.VideoCapture(f'{D}/v/ep{EP}_a.mp4')
frames = []
while True:
    ok, f = cap.read()
    if not ok:
        break
    frames.append(f)
A0 = det_rules.A_OFFSET
N = min(n_stereo, len(frames) - A0)
log('episode', EP, 'objects', names, 'camera-a frames', len(frames), 'stereo rows', n_stereo, 'used', N)

# frame-0 prompts
gd = det_rules.GroundingDino('cuda')
det = gd(cv2.cvtColor(frames[A0], cv2.COLOR_BGR2RGB), names)


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


best, choice = -1, None
for c in itertools.product(*[range(len(det[n]['boxes'])) for n in names]):
    bx = [det[n]['boxes'][i] for n, i in zip(names, c)]
    if any(iou(bx[i], bx[j]) >= 0.5 for i in range(len(bx)) for j in range(i + 1, len(bx))):
        continue
    s = sum(det[n]['scores'][i] for n, i in zip(names, c))
    if s > best:
        best, choice = s, c
if choice is None:
    choice = tuple(0 for _ in names)
boxes = {n: det[n]['boxes'][i] for n, i in zip(names, choice)}
log('prompts', {n: [round(v) for v in boxes[n]] + [round(det[n]['scores'][i], 3)] for n, i in zip(names, choice)})
json.dump({'episode': EP, 'names': names, 'a_offset': A0, 'scale': SCALE, 'detections': det,
           'choice': dict(zip(names, choice)), 'boxes': boxes}, open(f'{OUT}/prompts.json', 'w'), indent=1)
del gd
torch.cuda.empty_cache()

# SAM2 video propagation
tmp = tempfile.mkdtemp(prefix=f'a{EP}_')
H, W = int(round(frames[0].shape[0] * SCALE)), int(round(frames[0].shape[1] * SCALE))
for j in range(N):
    cv2.imwrite(f'{tmp}/{j:05d}.jpg', cv2.resize(frames[j + A0], (W, H), interpolation=cv2.INTER_AREA),
                [cv2.IMWRITE_JPEG_QUALITY, 95])
del frames
from sam2.build_sam import build_sam2_video_predictor  # noqa: E402
pred = build_sam2_video_predictor('configs/sam2.1/sam2.1_hiera_l.yaml', '/content/ckpt/sam2.1_hiera_large.pt', device='cuda')
M = np.zeros((N, len(names), H, W), bool)
with torch.inference_mode(), torch.autocast('cuda', dtype=torch.bfloat16):
    st = pred.init_state(video_path=tmp, offload_video_to_cpu=True)
    for i, n in enumerate(names):
        pred.add_new_points_or_box(st, frame_idx=0, obj_id=i + 1, box=np.array(boxes[n], np.float32) * SCALE)
    for fi, ids, logits in pred.propagate_in_video(st):
        for oi, lg in zip(ids, logits):
            M[fi, int(oi) - 1] = (lg[0] > 0).float().cpu().numpy()
shutil.rmtree(tmp, ignore_errors=True)
area = M.reshape(N, len(names), -1).mean(-1)
log('mask area share, median per object', dict(zip(names, np.round(np.median(area, 0), 4).tolist())),
    'empty frames', dict(zip(names, (area == 0).sum(0).tolist())))
np.savez_compressed(f'{OUT}/masks.npz', masks=np.packbits(M, axis=-1), shape=np.array(M.shape), names=np.array(names),
                    scale=SCALE, a_offset=A0)
cap = cv2.VideoCapture(f'{D}/v/ep{EP}_a.mp4')
for _ in range(A0 + 1):
    ok, f0 = cap.read()
vis = cv2.resize(f0, (W, H))
cols = [(0, 0, 255), (0, 255, 0), (255, 0, 0), (0, 255, 255)]
for i, n in enumerate(names):
    vis[M[0, i]] = (0.5 * vis[M[0, i]] + 0.5 * np.array(cols[i % 4])).astype(np.uint8)
    b = (np.array(boxes[n]) * SCALE).astype(int)
    cv2.rectangle(vis, tuple(b[:2]), tuple(b[2:]), cols[i % 4], 2)
    cv2.putText(vis, n, (b[0], max(12, b[1] - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, cols[i % 4], 1)
cv2.imwrite(f'{OUT}/f0.jpg', vis)
log('done', M.shape)
