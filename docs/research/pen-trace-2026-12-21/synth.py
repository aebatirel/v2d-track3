"""Synthetic phone photos of a drawn sheet, with the true ink known: measure_test.py and pen.py --sim use them.

photo(sheet, strokes, rng): the sheet (make_sheets.render_sheet), the ink strokes drawn on it (polylines in page mm,
0.4 mm wide, near-black), then seen by a phone camera from roughly above: a random perspective (tilt up to TILT_DEG,
turned up to TURN_DEG, the page filling 75-88 % of the frame's width), uneven light, blur, sensor noise and JPEG.
"""
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pen_layout as PL  # noqa: E402
from make_sheets import render_sheet  # noqa: E402

RENDER_PX_MM = 16.0
INK_BGR = (38, 34, 30)
INK_W_MM = 0.40
TILT_DEG = 10.0
TURN_DEG = 6.0
IMG_W, IMG_H = 4032, 3024


def draw_ink(img, strokes, px_mm, width_mm=INK_W_MM):
    """Multiply the ink in (it darkens the cyan as well as the paper)."""
    mask = np.zeros(img.shape[:2], np.uint8)
    for pl in strokes:
        pts = np.round(np.asarray(pl, float) * px_mm * 16).astype(np.int32)
        if len(pts) >= 2:
            cv2.polylines(mask, [pts], False, 255, max(1, int(round(width_mm * px_mm))), cv2.LINE_AA, 4)
    a = (mask.astype(np.float32) / 255)[..., None]
    ink = np.array(INK_BGR, np.float32)[None, None]
    return (img.astype(np.float32) * (1 - a) + np.minimum(img.astype(np.float32), ink) * a).astype(np.uint8)


def camera_quad(rng, w=IMG_W, h=IMG_H):
    """Where the page's corners land in the photo: a pinhole camera above the page, tilted and turned."""
    fill = rng.uniform(0.75, 0.88)
    f = 0.9 * w                                       # a phone's main camera: ~70 deg across
    Wm, Hm = PL.PAGE_W, PL.PAGE_H
    Z = f * Wm / (fill * w)                           # distance (mm) at which the page fills `fill` of the width
    tx, ty = np.radians(rng.uniform(-TILT_DEG, TILT_DEG, 2))
    tz = np.radians(rng.uniform(-TURN_DEG, TURN_DEG))
    Rx = np.array([[1, 0, 0], [0, np.cos(tx), -np.sin(tx)], [0, np.sin(tx), np.cos(tx)]])
    Ry = np.array([[np.cos(ty), 0, np.sin(ty)], [0, 1, 0], [-np.sin(ty), 0, np.cos(ty)]])
    Rz = np.array([[np.cos(tz), -np.sin(tz), 0], [np.sin(tz), np.cos(tz), 0], [0, 0, 1]])
    R = Rz @ Ry @ Rx
    corners = np.array([[0, 0, 0], [Wm, 0, 0], [Wm, Hm, 0], [0, Hm, 0]], float) - [Wm / 2, Hm / 2, 0]
    cam = (corners @ R.T) + [rng.uniform(-8, 8), rng.uniform(-8, 8), Z]
    uv = f * cam[:, :2] / cam[:, 2:3] + [w / 2, h / 2]
    return uv


def photo(sheet, strokes, rng, blur=None, noise=None, jpeg=90, light=True, page_img=None):
    """A synthetic photo (BGR) of the sheet with the ink strokes (page mm polylines), and the page->photo homography
    (page mm -> px)."""
    page = page_img if page_img is not None else render_sheet(sheet, RENDER_PX_MM, text=True)
    page = draw_ink(page, strokes, RENDER_PX_MM)
    quad = camera_quad(rng)
    src = np.array([[0, 0], [PL.PAGE_W, 0], [PL.PAGE_W, PL.PAGE_H], [0, PL.PAGE_H]], float)
    H_mm = cv2.getPerspectiveTransform(src.astype(np.float32), quad.astype(np.float32))
    S = np.diag([1 / RENDER_PX_MM, 1 / RENDER_PX_MM, 1.0])
    H_px = H_mm @ S
    table = np.zeros((IMG_H, IMG_W, 3), np.uint8)
    table[:] = (70, 95, 120)
    img = cv2.warpPerspective(page, H_px, (IMG_W, IMG_H), dst=table, flags=cv2.INTER_AREA,
                              borderMode=cv2.BORDER_TRANSPARENT)
    img = img.astype(np.float32)
    if light:
        yy, xx = np.mgrid[0:IMG_H, 0:IMG_W].astype(np.float32)
        g = 0.82 + 0.18 * (np.cos(rng.uniform(0, 2 * np.pi)) * xx / IMG_W + np.sin(rng.uniform(0, 2 * np.pi)) * yy / IMG_H)
        img *= np.clip(g, 0.6, 1.1)[..., None]
        img *= rng.uniform(0.92, 1.05, 3)[None, None]            # white balance
    s = rng.uniform(0.8, 1.6) if blur is None else blur
    img = cv2.GaussianBlur(img, (0, 0), s)
    img += rng.normal(0, rng.uniform(2, 5) if noise is None else noise, img.shape).astype(np.float32)
    img = np.clip(img, 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, jpeg])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR), H_mm
