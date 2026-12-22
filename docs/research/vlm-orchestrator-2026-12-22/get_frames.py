"""Frames for conditions C2/C3 (PLAN.md): N frames evenly spaced over a public episode's head-camera video.

    python get_frames.py --episode 11 --cam a --n 12 --out frames/ep11_cam_a

Downloads huggingface.co/datasets/nvidia/video_to_data_challenge track_3/public/videos/chunk-000/
observation.images.ego_cam_<cam>/episode_<NNNNNN>.mp4 (CC-BY-4.0) to a cache outside the repo, writes 640 px wide
JPEGs and frames.json (frame indices, times, sha256). Reads only the video: no parquet, no mocap.
"""
import argparse
import hashlib
import json
import os
import urllib.request

import cv2
import numpy as np

URL = ('https://huggingface.co/datasets/nvidia/video_to_data_challenge/resolve/main/track_3/public/videos/chunk-000/'
       'observation.images.ego_cam_{cam}/episode_{ep:06d}.mp4')

ap = argparse.ArgumentParser()
ap.add_argument('--episode', type=int, required=True)
ap.add_argument('--cam', default='a')
ap.add_argument('--n', type=int, default=12)
ap.add_argument('--width', type=int, default=640)
ap.add_argument('--out', required=True)
ap.add_argument('--cache', default=os.path.expanduser('~/.cache/v2d_videos'))
a = ap.parse_args()
os.makedirs(a.cache, exist_ok=True)
os.makedirs(a.out, exist_ok=True)
url = URL.format(cam=a.cam, ep=a.episode)
vid = os.path.join(a.cache, f'ep{a.episode}_cam_{a.cam}.mp4')
if not os.path.exists(vid):
    urllib.request.urlretrieve(url, vid)
cap = cv2.VideoCapture(vid)
n_frames, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS)
idx = np.linspace(0, n_frames - 1, a.n).round().astype(int)
out = dict(source=url, video_sha256=hashlib.sha256(open(vid, 'rb').read()).hexdigest(), n_frames=n_frames,
           fps=fps, frames=[])
for k, i in enumerate(idx):
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
    ok, img = cap.read()
    if not ok:
        raise SystemExit(f'could not read frame {i}')
    h, w = img.shape[:2]
    img = cv2.resize(img, (a.width, round(h * a.width / w)), interpolation=cv2.INTER_AREA)
    path = os.path.join(a.out, f'frame_{k:02d}.jpg')
    cv2.imwrite(path, img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    out['frames'].append(dict(file=os.path.basename(path), frame=int(i), t_s=round(i / fps, 2),
                              sha256=hashlib.sha256(open(path, 'rb').read()).hexdigest()))
json.dump(out, open(os.path.join(a.out, 'frames.json'), 'w'), indent=1)
print(f'{len(idx)} frames of {n_frames} at {fps} fps, {img.shape[1]}x{img.shape[0]} -> {a.out}')
