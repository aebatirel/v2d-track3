"""Sheets V and W of the pen trace as vector PDFs (A4 landscape, print at 100 %), and the same drawing as a raster
(render_sheet) for the synthetic photos that test measure.py.

On each sheet:
  - the target lines and crosses in cyan, so the black ink separates from them in a photo; the round-2 copies 12 mm
    to one side, also cyan, labelled "copy"
  - four ArUco markers (DICT_4X4_50, 18 mm; V: ids 40-43, W: 44-47) that measure.py rectifies the photo with
  - a 100 mm ruler along the left edge: check it after printing (as for the kit's marker page)
  - which edge goes toward the robot, and the centre tick of that edge

Usage: python make_sheets.py [--out sheets]     writes sheet_V.pdf, sheet_W.pdf and PNG previews
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pen_layout as PL  # noqa: E402

CYAN = (0, 170, 235)          # RGB: dark enough to find in a photo, far from black in the red channel
GREY = (110, 110, 110)
BLACK = (0, 0, 0)
TARGET_W = 0.35               # mm, printed line width
LABEL_OFF = 0.010          # m: labels and direction arrows from their line
TEXT_AT = dict(V=(32.0, 160.0), W=(196.0, 96.0))      # top-left of the instructions block (page mm)
TEXT_W = dict(V=230.0, W=72.0)


def aruco_bits(mid):
    """The marker's 6 x 6 cells (1 = black), border included."""
    import cv2
    d = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, PL.ARUCO_DICT))
    img = cv2.aruco.generateImageMarker(d, int(mid), 6, borderBits=1)
    return (img < 128).astype(int)


def primitives(sheet):
    """The drawing as a list of ('line', a, b, width, rgb) / ('rect', a, b, rgb) / ('text', at, size, str, rgb), all
    in page mm."""
    P = []
    pg = PL.page_of
    # markers
    for mid, c in PL.marker_corners(sheet).items():
        bits = aruco_bits(mid)
        s = PL.MARKER_MM / 6
        u0, v0 = c[0]
        for r in range(6):
            for k in range(6):
                if bits[r, k]:
                    P.append(('rect', (u0 + k * s, v0 + r * s), (u0 + (k + 1) * s, v0 + (r + 1) * s), BLACK))
    # lines and their copies
    for copy in (False, True):
        for ln in PL.lines(sheet, copy):
            a, b = pg(ln['p0']), pg(ln['p1'])
            P.append(('line', tuple(a), tuple(b), TARGET_W, CYAN))
            # label beside the line, 30 % along it, on the side away from the other copy, with an arrow giving the
            # direction it is drawn in; LABEL_OFF away, so that a round-1 line drawn up to ~6 mm off its target is
            # still clear of them (measure.py skips line stations next to printed marks)
            side = PL.COPY_SIDE[sheet][ln['base']] * (1 if copy else -1)
            at = ln['p0'] + 0.3 * (ln['p1'] - ln['p0']) + side * LABEL_OFF * ln['n']
            lab = f'{ln["base"]} copy' if copy else ln['base']
            P.append(('text', tuple(pg(at) + np.array([-3.0, -1.3])), 2.6, lab, GREY))
            a0 = ln['p0'] + 0.62 * (ln['p1'] - ln['p0']) + side * LABEL_OFF * ln['n']
            a1 = a0 + 0.008 * ln['t']
            t = PL.page_vec(ln['t']) / 1000
            n = np.array([-t[1], t[0]])
            P.append(('line', tuple(pg(a0)), tuple(pg(a1)), 0.25, GREY))
            for sgn in (1, -1):
                P.append(('line', tuple(pg(a1)), tuple(pg(a1) - 2.0 * t + sgn * 1.1 * n), 0.25, GREY))
    # crosses
    for c in PL.crosses(sheet):
        for a, b in PL.strokes(c['P'], c['t'], '+', PL.TARGET_HALF):
            P.append(('line', tuple(pg(a)), tuple(pg(b)), TARGET_W, CYAN))
        # (no names by the corner crosses: a cross drawn 8 mm off landed on its label, which hid a stroke)
    # ruler: 0..100 mm with ticks every 5 mm
    r = PL.RULER
    P.append(('line', (r['u'], r['v0']), (r['u'], r['v1']), 0.3, BLACK))
    for i in range(21):
        v = r['v0'] + 5 * i
        L = 4.0 if i % 2 == 0 else 2.0
        P.append(('line', (r['u'], v), (r['u'] + L, v), 0.3, BLACK))
    P.append(('text', (r['u'] + 5, r['v0'] + 1), 2.4, '0', BLACK))
    P.append(('text', (r['u'] + 5, r['v1'] + 1), 2.4, '100 mm', BLACK))
    # near edge (toward the robot): centre tick
    P.append(('line', (PL.PAGE_W / 2, PL.PAGE_H - 9), (PL.PAGE_W / 2, PL.PAGE_H - 3), 0.4, BLACK))
    # instructions
    u, v = TEXT_AT[sheet]
    what = dict(V='pen vertical', W='pen along the torch axis (45 deg work angle, 10 deg push)')[sheet]
    words = [f'Pen trace, sheet {sheet}: {what}.',
             'Print at 100 % (actual size): the ruler must measure 100 mm.',
             'This long edge toward the robot, 84 mm in front of the base\'s front face;',
             'the tick at its middle on the arm\'s straight-ahead line. Tape all four edges.',
             'Cyan: targets. The arm draws each line once, its crosses 6 mm beyond its ends,',
             'then a corrected copy on the cyan copy line. Markers: keep them clean and in view.']
    if sheet == 'W':
        words = [f'Pen trace, sheet W:', 'pen along the torch axis', '(45 deg work angle, 10 deg push).',
                 'Print at 100 %: the ruler', 'must measure 100 mm.', 'Bottom edge toward the robot,',
                 '84 mm in front of the base;', 'its middle tick on the arm\'s', 'straight-ahead line.',
                 'Tape all four edges.', 'Cyan: targets. Keep the', 'markers clean and in view.']
    for i, w in enumerate(words):
        P.append(('text', (u, v + 3.6 * i), 2.6 if i else 3.0, w, BLACK if i == 0 else GREY))
    return P


def write_pdf(sheet, path):
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfgen import canvas
    k = 72 / 25.4
    W, H = landscape(A4)
    c = canvas.Canvas(path, pagesize=(W, H))
    c.setTitle(f'Pen trace sheet {sheet}')
    c.setLineCap(0)
    xy = lambda p: (p[0] * k, H - p[1] * k)
    for pr in primitives(sheet):
        if pr[0] == 'line':
            _, a, b, w, rgb = pr
            c.setStrokeColorRGB(*(x / 255 for x in rgb))
            c.setLineWidth(w * k)
            c.line(*xy(a), *xy(b))
        elif pr[0] == 'rect':
            _, a, b, rgb = pr
            c.setFillColorRGB(*(x / 255 for x in rgb))
            x0, y1 = xy(a)
            x1, y0 = xy(b)
            c.rect(x0, y0, x1 - x0, y1 - y0, stroke=0, fill=1)
        else:
            _, at, size, s, rgb = pr
            c.setFillColorRGB(*(x / 255 for x in rgb))
            c.setFont('Helvetica', size * k * 1.35)
            c.drawString(at[0] * k, H - at[1] * k - size * k, s)
    c.showPage()
    c.save()


def _fill_rect(acc, a, b, px_mm):
    """Add an axis-aligned rectangle (page mm) to a coverage image: each pixel's exact covered fraction, pixel i
    centred on i / px_mm (the convention cv2's lines and warps use), so the markers land where the lines say they
    are. Coverage adds up, so cells that share an edge leave no seam."""
    x0, y0 = np.asarray(a, float) * px_mm
    x1, y1 = np.asarray(b, float) * px_mm
    i0, i1 = int(np.floor(x0 + 0.5)), int(np.ceil(x1 - 0.5))
    j0, j1 = int(np.floor(y0 + 0.5)), int(np.ceil(y1 - 0.5))
    i0, j0 = max(i0, 0), max(j0, 0)
    i1, j1 = min(i1, acc.shape[1] - 1), min(j1, acc.shape[0] - 1)
    xs, ys = np.arange(i0, i1 + 1), np.arange(j0, j1 + 1)
    cx = np.clip(np.minimum(xs + 0.5, x1) - np.maximum(xs - 0.5, x0), 0, 1)
    cy = np.clip(np.minimum(ys + 0.5, y1) - np.maximum(ys - 0.5, y0), 0, 1)
    acc[j0:j1 + 1, i0:i1 + 1] += cy[:, None] * cx[None, :]


def render_sheet(sheet, px_mm=10.0, text=True):
    """The sheet as a BGR image, px_mm pixels per mm (page coordinates: pixel (u, v) * px_mm)."""
    import cv2
    W, H = int(round(PL.PAGE_W * px_mm)), int(round(PL.PAGE_H * px_mm))
    img = np.full((H, W, 3), 255, np.uint8)
    acc = np.zeros((H, W), np.float32)
    sh = 4
    f = lambda p: (int(round(p[0] * px_mm * 16)), int(round(p[1] * px_mm * 16)))
    for pr in primitives(sheet):
        if pr[0] == 'line':
            _, a, b, w, rgb = pr
            cv2.line(img, f(a), f(b), rgb[::-1], max(1, int(round(w * px_mm))), cv2.LINE_AA, sh)
        elif pr[0] == 'rect':
            _, a, b, rgb = pr
            assert tuple(rgb) == tuple(BLACK), 'only black rectangles are drawn'
            _fill_rect(acc, a, b, px_mm)
        elif text:
            _, at, size, s, rgb = pr
            cv2.putText(img, s, (int(at[0] * px_mm), int((at[1] + size) * px_mm)), cv2.FONT_HERSHEY_SIMPLEX,
                        size * px_mm / 22, rgb[::-1], max(1, int(px_mm / 8)), cv2.LINE_AA)
    a = np.clip(acc, 0, 1)[..., None]
    img = np.round(img * (1 - a) + np.array(BLACK[::-1], np.float32) * a).astype(np.uint8)
    return img


def overlaps(sheet, margin=2.0):
    """Pairs of things on the sheet closer than margin (mm): markers, ruler and text blocks against the targets."""
    boxes = []
    for mid, c in PL.marker_corners(sheet).items():
        boxes.append((f'marker {mid}', c.min(0) - 1.5, c.max(0) + 1.5))
    r = PL.RULER
    boxes.append(('ruler', np.array([r['u'] - 1, r['v0'] - 1]), np.array([r['u'] + 18, r['v1'] + 4])))
    u, v = TEXT_AT[sheet]
    n = 6 if sheet == 'V' else 12
    boxes.append(('text', np.array([u, v]), np.array([u + TEXT_W[sheet], v + 3.6 * n + 1])))
    targets = []
    for copy in (False, True):
        for ln in PL.lines(sheet, copy):
            a, b = PL.page_of(ln['p0']), PL.page_of(ln['p1'])
            targets.append((ln['name'], np.minimum(a, b) - 4, np.maximum(a, b) + 4))
    for c in PL.crosses(sheet):
        p = PL.page_of(c['P'])
        targets.append((c['name'], p - 6, p + 6))
    bad = []
    for nb, a0, a1 in boxes:
        for nt, b0, b1 in targets:
            if np.all(a0 - margin < b1) and np.all(b0 < a1 + margin):
                bad.append((nb, nt))
    for c in PL.crosses(sheet) + [dict(P=ln['p0']) for ln in PL.lines(sheet, True)]:
        p = PL.page_of(c['P'])
        if p[0] < 8 or p[1] < 8 or p[0] > PL.PAGE_W - 8 or p[1] > PL.PAGE_H - 8:
            bad.append(('page edge', c.get('name', 'copy')))
    return bad


if __name__ == '__main__':
    import cv2
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'sheets'))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for sh in ('V', 'W'):
        bad = overlaps(sh)
        if bad:
            raise SystemExit(f'sheet {sh}: too close: {bad}')
        write_pdf(sh, os.path.join(a.out, f'sheet_{sh}.pdf'))
        cv2.imwrite(os.path.join(a.out, f'sheet_{sh}_preview.png'), render_sheet(sh, 4.0))
        print(f'{a.out}/sheet_{sh}.pdf: print at 100 %; the ruler must measure 100 mm')
