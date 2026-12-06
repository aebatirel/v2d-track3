"""Write every --stride-th frame of each video as JPEG (<out>/<prefix><stem>_f<frame:06d>.jpg; frame = index in the
video). Hands23 reads image folders. Usage: python extract_frames.py --stride 6 --out DIR VIDEO [VIDEO ...]"""
import argparse
from pathlib import Path

import cv2

ap = argparse.ArgumentParser()
ap.add_argument('--stride', type=int, required=True)
ap.add_argument('--out', required=True)
ap.add_argument('--prefix', default='')
ap.add_argument('videos', nargs='+')
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
for v in a.videos:
    cap, i, n = cv2.VideoCapture(v), 0, 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        if i % a.stride == 0:
            cv2.imwrite(str(out / f'{a.prefix}{Path(v).stem}_f{i:06d}.jpg'), fr, [cv2.IMWRITE_JPEG_QUALITY, 92])
            n += 1
        i += 1
    print(v, 'frames', i, 'written', n, flush=True)
