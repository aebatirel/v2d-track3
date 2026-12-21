"""Top-view preview of the two sheets of the pen-trace plan, in the robot frame (from pen_predict.py's layout and
reach results). Not the printable sheet: a picture for the plan.

Usage: python preview_sheets.py   (reads results/pen_predict.json, writes figures/sheets_preview.png)
"""
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, 'results', 'pen_predict.json')))
SC = 3.0                                   # px per mm
X0, X1, Y0, Y1 = -0.08, 0.335, -0.165, 0.165
W, H = int((Y1 - Y0) * 1000 * SC), int((X1 - X0) * 1000 * SC)
INK, BLUE, GREY, RED, SHEET = (25, 25, 30), (30, 90, 200), (150, 150, 160), (215, 80, 60), (250, 250, 247)


def px(x, y):
    return ((Y1 - y) * 1000 * SC, (X1 - x) * 1000 * SC)       # robot's left (+y) on the picture's left, x up


def font(sz):
    try:
        return ImageFont.load_default(size=sz)
    except TypeError:
        return ImageFont.load_default()


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def panel(sheet):
    img = Image.new('RGB', (W, H + 70), (232, 232, 228))
    d = ImageDraw.Draw(img)
    d.rectangle([*px(0.32, 0.1485), *px(0.11, -0.1485)], fill=SHEET, outline=GREY, width=2)
    d.rectangle([*px(0.0258, 0.0555), *px(-0.0698, -0.0555)], fill=(205, 205, 210), outline=GREY, width=2)
    d.text(px(-0.02, 0.03), 'robot base', fill=INK, font=font(26))
    d.line([*px(0.0258, 0), *px(0.11, 0)], fill=GREY, width=2)
    d.text((px(0.07, 0)[0] + 8, px(0.07, 0)[1] - 14), '84 mm', fill=INK, font=font(24))
    if sheet == 'V':
        for x, y, ok in R['reach_vertical_grid']['points']:
            if not ok and 0.11 <= x <= 0.32:
                c = px(x, y)
                d.ellipse([c[0] - 4, c[1] - 4, c[0] + 4, c[1] + 4], fill=RED)
    s = R['setup']
    lines = s['sheets'][sheet]
    gap, off = s['cross_gap_mm'] / 1000, s['copy_offset_mm'] / 1000
    lay = R['layout']

    def cross(p, t, col=INK):
        n = np.array([-t[1], t[0]])
        for v in (t, n):
            d.line([*px(*(p - 0.004 * v)), *px(*(p + 0.004 * v))], fill=col, width=3)
    for name, ln in lines.items():
        p0, p1 = np.array(ln['p0'], float), np.array(ln['p1'], float)
        t = unit(p1 - p0)
        n = np.array([-t[1], t[0]])
        d.line([*px(*p0), *px(*p1)], fill=BLUE, width=5)
        side = lay[f'{sheet}/{name}'].get('copy_side_mm', 12.0) / 1000
        q0, q1 = p0 + n * side, p1 + n * side
        for k in range(12):                                     # the round-2 copy, dashed
            a_, b_ = q0 + (q1 - q0) * k / 12, q0 + (q1 - q0) * (k + 0.5) / 12
            d.line([*px(*a_), *px(*b_)], fill=GREY, width=4)
        cross(p0 - gap * t, t)
        cross(p1 + gap * t, t)
        lab = p0 + (p1 - p0) * 0.5 - np.sign(side) * n * 0.012      # on the side away from the copy
        d.text(px(*lab), name, fill=INK, font=font(28), anchor='mm')
    if sheet == 'V':
        for p in s['corners_v']:
            cross(np.array(p, float), np.array([1.0, 0]))
    title = ('Sheet V: pen vertical' if sheet == 'V' else 'Sheet W: pen along the torch axis (45° work, 10° push)')
    d.rectangle([0, H, W, H + 70], fill=(255, 255, 255))
    d.text((16, H + 18), title, fill=INK, font=font(30))
    return img


if __name__ == '__main__':
    a, b = panel('V'), panel('W')
    key = Image.new('RGB', (2 * W + 20, 60), (255, 255, 255))
    k = ImageDraw.Draw(key)
    k.line([20, 30, 70, 30], fill=BLUE, width=5)
    k.text((80, 17), 'line, drawn uncorrected (round 1)', fill=INK, font=font(24))
    for i in range(3):
        k.line([520 + i * 22, 30, 532 + i * 22, 30], fill=GREY, width=4)
    k.text((590, 17), 'copy, drawn corrected (round 2)', fill=INK, font=font(24))
    k.line([1000, 30, 1024, 30], fill=INK, width=3)
    k.line([1012, 18, 1012, 42], fill=INK, width=3)
    k.text((1036, 17), 'cross', fill=INK, font=font(24))
    k.ellipse([1150, 24, 1162, 36], fill=RED)
    k.text((1172, 17), 'out of reach for a vertical pen', fill=INK, font=font(24))
    out = Image.new('RGB', (2 * W + 20, H + 70 + 60), (255, 255, 255))
    out.paste(a, (0, 0))
    out.paste(b, (W + 20, 0))
    out.paste(key, (0, H + 70))
    os.makedirs(os.path.join(HERE, 'figures'), exist_ok=True)
    p = os.path.join(HERE, 'figures', 'sheets_preview.png')
    out.save(p, optimize=True)
    print(p, out.size)
