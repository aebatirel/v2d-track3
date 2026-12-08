"""GL (stepGL_prereg.md): per-hold image sheets for blinded grasp-type labelling of the 47 G2 holds.
Inputs are inference-side only: the hold list (hand, object, frames) of g2_type.json, the public ego_cam_a video, and
Hands23 hand boxes (location only; its grasp class is NOT used or shown). No ground truth.

Per hold: 3 frames at 20 / 50 / 80 % of the hold (parquet frame k -> video frame k + 1, as G2's A_OFFSET), each cropped
around the holding hand (the Hands23 box of that side on the nearest sampled frame within 12 frames, square, 2.2x the
box, at least 360 px; fallback = the image half on that side), plus the middle frame in full with the crop drawn.
Hold ids are shuffled (seed 0) so the sheet order does not follow episodes. The id -> hold map is written outside the
labelling folder.
Usage: gl_frames.py G2_TYPE.json H23_RESULT.json VIDEO_DIR LABEL_DIR MAP.json"""
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np

G2, H23, VD, OUT, MAP = sys.argv[1:6]
OUT = Path(OUT); OUT.mkdir(parents=True, exist_ok=True)
FR = (0.2, 0.5, 0.8)
A_OFFSET = 1
holds = json.load(open(G2))['holds']
boxes = {}
for im in json.load(open(H23))['images']:
    m = re.match(r'ep(\d+)_a_f(\d+)\.jpg', Path(im['file_name']).name)
    if m:
        for p in im['predictions']:
            boxes.setdefault((int(m[1]), p['hand_side']), []).append((int(m[2]), [float(x) for x in p['hand_bbox']],
                                                                      float(p['hand_pred_score'])))


def frame(cap, j):
    cap.set(cv2.CAP_PROP_POS_FRAMES, j); ok, im = cap.read()
    return im if ok else None


def crop_box(ep, side, j, W, H):
    C = [b for b in boxes.get((ep, side), []) if abs(b[0] - j) <= 12]
    if not C:
        return None
    f, (x1, y1, x2, y2), _ = min(C, key=lambda b: (abs(b[0] - j), -b[2]))
    cx, cy, s = (x1 + x2) / 2, (y1 + y2) / 2, max(2.2 * max(x2 - x1, y2 - y1), 360)
    s = min(s, H); x0 = int(np.clip(cx - s / 2, 0, W - s)); y0 = int(np.clip(cy - s / 2, 0, H - s))
    return x0, y0, int(s)


rng = np.random.default_rng(0); order = rng.permutation(len(holds)); idmap = {}
for n, i in enumerate(order):
    h = holds[i]; hid = f'H{n + 1:02d}'; ep, s0, s1 = int(h['ep']), *h['frames']
    side = 'left_hand' if h['hand'] == 'l' else 'right_hand'
    cap = cv2.VideoCapture(str(Path(VD) / f'episode_{ep:06d}.mp4')); N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    js = [min(N - 1, int(round(s0 + f * (s1 - s0))) + A_OFFSET) for f in FR]
    tiles, rects, fb = [], [], 0
    for j in js:
        im = frame(cap, j); H_, W_ = im.shape[:2]
        r = crop_box(ep, side, j, W_, H_)
        if r is None:
            fb += 1; s = H_; x0 = 0 if side == 'left_hand' else W_ - s; r = (max(0, min(x0, W_ - s)), 0, s)
        x0, y0, s = r; rects.append(r)
        t = cv2.resize(im[y0:y0 + s, x0:x0 + s], (400, 400), interpolation=cv2.INTER_AREA)
        cv2.putText(t, f'{int(100 * FR[len(tiles)])}% of hold', (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        tiles.append(t)
    mid = frame(cap, js[1]); x0, y0, s = rects[1]
    cv2.rectangle(mid, (x0, y0), (x0 + s, y0 + s), (0, 255, 255), 6)
    ctx = cv2.resize(mid, (1200, int(1200 * mid.shape[0] / mid.shape[1])), interpolation=cv2.INTER_AREA)
    sheet = np.vstack([np.hstack(tiles), ctx])
    cv2.imwrite(str(OUT / f'{hid}.jpg'), sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
    idmap[hid] = dict(ep=ep, hand=h['hand'], object=h['object'], frames=[s0, s1], video_frames=js, src=h['src'],
                      tracked=h['tracked'], crop_fallbacks=fb)
    cap.release()
json.dump(idmap, open(MAP, 'w'), indent=1)
json.dump({hid: dict(object=v['object'].replace('_', ' '), hand='left' if v['hand'] == 'l' else 'right',
                     seconds=round((v['frames'][1] - v['frames'][0]) / 20.25, 1)) for hid, v in idmap.items()},
          open(OUT / 'holds.json', 'w'), indent=1)
print(len(idmap), 'sheets;', sum(v['crop_fallbacks'] > 0 for v in idmap.values()), 'with a crop fallback')
