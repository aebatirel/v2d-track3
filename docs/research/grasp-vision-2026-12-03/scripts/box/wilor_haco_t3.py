"""WiLoR hand meshes + HACO dense hand contact on Track 3 colour video (ego_cam_a), every frame, every detected hand.

Runs on the GPU box only: third-party model code (WiLoR: CC-BY-NC-ND; HACO: CC BY-NC-SA checkpoints), which the owner
allowed on the rented box on 2026-12-03 (pilot P1, MANO stage; README §6-§7, tests C1-C3). Inference only: reads the
colour video and nothing else from the episode (no parquet, no ground truth).

Per colour frame j (0-based decode order; parquet / stereo frame k pairs with j = k + 1, A_OFFSET):
  1. WiLoR's YOLO hand detector (conf >= --conf, as in both demos); every detection is kept (up to --max-det, most
     confident first), with its side (0 left, 1 right) and box (x1 y1 x2 y2, pixels of the video frame).
  2. WiLoR (full precision, no --fast) on each box, crop built exactly like WiLoR's ViTDetDataset (rescale 2.0, square
     crop, anti-alias blur), except that the blur runs on a sub-image around the box (margin 4 sigma + 2 px, the
     filter's support), not the whole 2028 x 1520 frame. Saved: vertices (778) and 21 joints in camera axes, centred
     as WiLoR outputs them (x mirrored for left hands, as in the demo), pred_cam (s, tx, ty; tx sign-corrected as in
     the demo), the crop box centre / size, and the raw MANO parameters (rotation matrices; for left hands in the
     mirrored right-hand space). No camera intrinsics are used here: the metric translation is computed on CPU with the
     real K_a (and, as variant B, from our stereo hand joints).
  3. HACO (default backbone hamer, threshold get_contact_thres -> 0.52) on the same detector box expanded x2.0
     (cfg.DATASET.ho_big_bbox_expand_ratio, as draw_landmarks_on_image_simple in HACO's demo), crop by HACO's own
     augmentation_contact(..., 'test'). HACO is a right-hand model and its demo only scores the most confident right
     hand; here left hands are mirrored (enforce_flip=True) and scored too [I: the usual right-hand-model treatment;
     MANO left and right share vertex indices up to the mirror]. Saved: contact probability (sigmoid, float16) and
     the demo's binary mask (probability > threshold, then connected components < 20 vertices removed on the
     watertight right-hand faces).
Outputs (--out): ep{N}.npz per video (arrays over detections, see `save`), mano_aux.npz once (MANO right faces,
watertight faces, dominant skinning joint per vertex; MANO-derived: HF store only, never git), log lines per episode.
Usage: python wilor_haco_t3.py --wilor DIR --haco DIR --haco-ckpt CKPT --out DIR VIDEO [VIDEO ...] [--max-frames N]"""
import argparse
import os
import sys
import time
import types
from collections import defaultdict, deque
from pathlib import Path

import cv2
import numpy as np
import torch


def remove_small_components(mask, faces, min_size=20):  # HACO lib/utils/demo_utils.py, without its mediapipe import
    v2f = defaultdict(list)
    for i, f in enumerate(faces):
        for v in f:
            v2f[v].append(i)
    seen = np.zeros(len(mask), bool)
    keep = np.zeros(len(mask), bool)
    for v in range(len(mask)):
        if seen[v] or not mask[v]:
            continue
        q, comp = deque([v]), []
        while q:
            c = q.popleft()
            if seen[c] or not mask[c]:
                continue
            seen[c] = True
            comp.append(c)
            for fi in v2f[c]:
                for nb in faces[fi]:
                    if not seen[nb] and mask[nb]:
                        q.append(nb)
        if len(comp) >= min_size:
            keep[comp] = True
    return keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('videos', nargs='+')
    ap.add_argument('--wilor', required=True)
    ap.add_argument('--haco', required=True)
    ap.add_argument('--haco-ckpt', required=True)
    ap.add_argument('--haco-backbone', default='hamer')
    ap.add_argument('--out', required=True)
    ap.add_argument('--conf', type=float, default=0.3)
    ap.add_argument('--max-det', type=int, default=4)
    ap.add_argument('--rescale', type=float, default=2.0)
    ap.add_argument('--max-frames', type=int, default=0, help='smoke test: stop after N frames per video')
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    dev = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    wil, hac = os.path.abspath(a.wilor), os.path.abspath(a.haco)

    # ---- WiLoR (relative ./mano_data paths: build it from inside its repo) ----
    os.chdir(wil)
    sys.path.insert(0, wil)
    os.environ.setdefault('PYOPENGL_PLATFORM', 'egl')  # what wilor/utils/renderer.py sets before its own import
    try:
        import pyrender  # noqa: F401  (imported by wilor.utils; never used here)
    except Exception as e:  # headless box without a usable GL: a stub is enough, nothing is rendered
        print(f'pyrender import failed ({e!r}); using a stub module', flush=True)
        stub = types.ModuleType('pyrender')
        stub.__getattr__ = lambda name: type(name, (), {})
        sys.modules['pyrender'] = stub
    from skimage.filters import gaussian
    from ultralytics import YOLO
    from wilor.datasets.utils import convert_cvimg_to_tensor, expand_to_aspect_ratio, generate_image_patch_cv2
    from wilor.models import load_wilor
    model, mcfg = load_wilor(checkpoint_path=f'{wil}/pretrained_models/wilor_final.ckpt',
                             cfg_path=f'{wil}/pretrained_models/model_config.yaml')
    model = model.to(dev).eval()
    detector = YOLO(f'{wil}/pretrained_models/detector.pt')
    IMG = mcfg.MODEL.IMAGE_SIZE
    BBOX_SHAPE = mcfg.MODEL.get('BBOX_SHAPE', None)
    MEAN, STD = 255. * np.array(mcfg.MODEL.IMAGE_MEAN), 255. * np.array(mcfg.MODEL.IMAGE_STD)
    FOCAL = mcfg.EXTRA.FOCAL_LENGTH

    # ---- HACO (relative data/base_data paths, read at import and construction: build it from inside its repo) ----
    os.chdir(hac)
    sys.path.insert(0, hac)
    from lib.core.config import cfg, update_config
    update_config(backbone_type=a.haco_backbone, exp_dir=str(out / 'haco_log'))
    from lib.models.model import HACO
    from lib.utils.contact_utils import get_contact_thres
    from lib.utils.human_models import mano
    from lib.utils.preprocessing import augmentation_contact
    from torchvision.transforms import Normalize
    haco = HACO().to(dev)
    ck = torch.load(a.haco_ckpt, map_location=dev)
    print('HACO load_state_dict:', haco.load_state_dict(ck['state_dict']), flush=True)
    haco.eval()
    norm = Normalize(mean=cfg.MODEL.img_mean, std=cfg.MODEL.img_std)
    thr = get_contact_thres(a.haco_backbone)
    wt_faces = np.asarray(mano.watertight_face['right'])
    expand = cfg.DATASET.ho_big_bbox_expand_ratio
    if not (out / 'mano_aux.npz').exists():
        lw = mano.layer['right'].lbs_weights.detach().cpu().numpy()
        np.savez_compressed(out / 'mano_aux.npz', faces_right=np.asarray(mano.face['right']), faces_watertight=wt_faces,
                            dominant_joint=lw.argmax(1).astype(np.int8), lbs_weights=lw.astype(np.float32),
                            joint_names=np.array(mano.orig_joints_name))
    print(f'models ready on {dev}; HACO threshold {thr}, box expand {expand}', flush=True)

    def wilor_items(img_bgr, boxes, right):
        """WiLoR ViTDetDataset.__getitem__, with the anti-alias blur applied to a sub-image (same pixels in the crop)."""
        items = []
        H, W = img_bgr.shape[:2]
        for b, r in zip(boxes, right):
            c = (b[2:4] + b[0:2]) / 2.0
            scale = a.rescale * (b[2:4] - b[0:2]) / 200.0
            size = expand_to_aspect_ratio(scale * 200, target_aspect_ratio=BBOX_SHAPE).max()
            ds = size / IMG / 2.0
            src, cx, cy = img_bgr, c[0], c[1]
            if ds > 1.1:
                sig = (ds - 1) / 2
                m = int(np.ceil(4 * sig)) + 2
                x0, y0 = max(0, int(cx - size / 2) - m), max(0, int(cy - size / 2) - m)
                x1, y1 = min(W, int(cx + size / 2) + m + 1), min(H, int(cy + size / 2) + m + 1)
                src = gaussian(img_bgr[y0:y1, x0:x1], sigma=sig, channel_axis=2, preserve_range=True)
                cx, cy = cx - x0, cy - y0
            patch, _ = generate_image_patch_cv2(src, cx, cy, size, size, IMG, IMG, r == 0, 1.0, 0,
                                                border_mode=cv2.BORDER_CONSTANT)
            t = convert_cvimg_to_tensor(patch[:, :, ::-1])
            for ch in range(3):
                t[ch] = (t[ch] - MEAN[ch]) / STD[ch]
            items.append((t, c, size))
        return items

    for vp in a.videos:
        name = Path(vp).name.split('_a.mp4')[0]
        dst = out / f'{name}.npz'
        if dst.exists() and not a.max_frames:
            print(name, 'exists, skipped', flush=True)
            continue
        t0 = time.time()
        cap = cv2.VideoCapture(vp)
        fps = cap.get(cv2.CAP_PROP_FPS)
        R = defaultdict(list)
        j = 0
        while True:
            ok, img = cap.read()
            if not ok or (a.max_frames and j >= a.max_frames):
                break
            H, W = img.shape[:2]
            det = detector(img, conf=a.conf, verbose=False)[0]
            if len(det.boxes):
                bx = det.boxes.xyxy.cpu().numpy().astype(np.float32)
                cf = det.boxes.conf.cpu().numpy().astype(np.float32)
                sd = det.boxes.cls.cpu().numpy().astype(np.int8)
                o = np.argsort(-cf)[:a.max_det]
                bx, cf, sd = bx[o], cf[o], sd[o]
                items = wilor_items(img, bx, sd)
                batch = {'img': torch.stack([torch.as_tensor(t) for t, _, _ in items]).float().to(dev),
                         'right': torch.as_tensor(sd, dtype=torch.float32, device=dev),
                         'box_center': torch.as_tensor(np.stack([c for _, c, _ in items]), dtype=torch.float32, device=dev),
                         'box_size': torch.as_tensor([s for _, _, s in items], dtype=torch.float32, device=dev),
                         'img_size': torch.as_tensor([[W, H]] * len(items), dtype=torch.float32, device=dev)}
                with torch.no_grad():
                    wo = model(batch)
                mult = (2 * batch['right'] - 1)
                pc = wo['pred_cam'].clone()
                pc[:, 1] = mult * pc[:, 1]
                V = wo['pred_vertices'].float().clone()
                J = wo['pred_keypoints_3d'].float().clone()
                V[:, :, 0] *= mult[:, None]
                J[:, :, 0] *= mult[:, None]
                mp = wo['pred_mano_params']
                rgb = img[:, :, ::-1]
                crops = []
                for b in bx:   # HACO crop: detector box -> [x, y, w, h] expanded about its centre (demo)
                    w, h = b[2] - b[0], b[3] - b[1]
                    ccx, ccy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                    crops.append([ccx - 0.5 * expand * w, ccy - 0.5 * expand * h, expand * w, expand * h])
                hin = []
                for hb, s in zip(crops, sd):
                    ci, *_ = augmentation_contact(rgb.copy(), hb, 'test', enforce_flip=bool(s == 0))
                    hin.append(norm(torch.from_numpy(ci.transpose(2, 0, 1) / 255.0)).float())
                with torch.no_grad():
                    ho = haco({'input': {'image': torch.stack(hin).to(dev)}}, mode='test')
                prob = ho['contact_out'].sigmoid().float().cpu().numpy()
                for i in range(len(bx)):
                    R['frame'].append(j)
                    R['side'].append(sd[i])
                    R['conf'].append(cf[i])
                    R['box'].append(bx[i])
                    R['verts'].append(V[i].cpu().numpy())
                    R['joints'].append(J[i].cpu().numpy())
                    R['pred_cam'].append(pc[i].float().cpu().numpy())
                    R['crop_center'].append(items[i][1].astype(np.float32))
                    R['crop_size'].append(np.float32(items[i][2]))
                    R['global_orient'].append(mp['global_orient'][i].float().cpu().numpy())
                    R['hand_pose'].append(mp['hand_pose'][i].float().cpu().numpy())
                    R['betas'].append(mp['betas'][i].float().cpu().numpy())
                    R['haco_prob'].append(prob[i].astype(np.float16))
                    R['haco_mask'].append(remove_small_components(prob[i] > thr, wt_faces, 20))
            j += 1
        cap.release()
        n = len(R['frame'])
        arr = {k: np.stack(v) if n else np.zeros(0) for k, v in R.items()}
        np.savez_compressed(dst if not a.max_frames else out / f'smoke_{name}.npz', n_frames=j, fps=fps,
                            img_size=np.array([W, H]), wilor_focal=FOCAL, wilor_img=IMG, haco_threshold=thr,
                            haco_backbone=a.haco_backbone, **arr)
        hm = arr['haco_mask'].sum(1) if n else np.zeros(0)
        print(f'{name}: {j} frames, {n} detections (left {int((arr["side"] == 0).sum()) if n else 0}), '
              f'frames with a hand {len(set(R["frame"]))}, HACO contact vertices per hand p50 '
              f'{float(np.median(hm)) if n else 0:.0f}, hands with any contact {float((hm > 0).mean()) if n else 0:.2f}, '
              f'{time.time() - t0:.0f} s', flush=True)


if __name__ == '__main__':
    main()
