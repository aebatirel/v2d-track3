"""Small SVG helpers for the audit page (docs/audit-2026-12-15/build.py).

Boxes are styled by the page's CSS classes, so the figures follow the light and dark themes:
  kind 'o' = our code, 'n' = open-source model or tool used as shipped, 'm' = open model with our rules around it,
  'x' = kit input, external service or person, 'g' = ground truth (dashed), 'a' = artefact handed on,
  'd' = data pill, 'u' = open-source part we do not use (dashed grey).
"""
import html
import math

WARN = []
TITLE_PX = 7.0   # average advance of a 12.5 px semibold title character
LINE_PX = 5.75   # average advance of an 11 px body character
PILL_PX = 6.1    # average advance of an 11 px label character


def esc(s):
    return html.escape(str(s), quote=True)


class Fig:
    def __init__(self, fid, w, h, label):
        self.fid, self.w, self.h, self.label = fid, w, h, label
        self.parts = []

    def raw(self, s):
        self.parts.append(s)

    def text(self, x, y, s, cls='bs', anchor='start', rot=None):
        tr = f' transform="rotate({rot} {x} {y})"' if rot is not None else ''
        self.parts.append(f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}"{tr}>{esc(s)}</text>')

    def band(self, x, y, w, h, title, anchor='start'):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" class="band"/>')
        if title:
            tx = x + 16 if anchor == 'start' else x + w - 16
            self.text(tx, y + 19, title.upper(), 'bandt', anchor)

    def box(self, x, y, w, h, title, lines=(), kind='n'):
        if TITLE_PX * len(title) > w - 16:
            WARN.append(f'{self.fid}: title too wide: {title!r} ({len(title)} chars in {w}px)')
        for ln in lines:
            if (6.4 if ln.startswith('§') else LINE_PX) * len(ln.lstrip('§')) > w - (22 if kind == 'm' else 16):
                WARN.append(f'{self.fid}: line too wide: {ln!r} ({len(ln)} chars in {w}px)')
        if lines and 35 + 14 * (len(lines) - 1) + 4 > h:
            WARN.append(f'{self.fid}: box too short for its lines: {title!r}')
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" class="b b-{kind}"/>')
        if kind == 'm':
            self.parts.append(f'<rect x="{x + 1}" y="{y + 1}" width="5" height="{h - 2}" rx="2" class="edge"/>')
        tx = x + (14 if kind == 'm' else 10)
        self.text(tx, y + 19, title, 'bt')
        for i, ln in enumerate(lines):
            if ln.startswith('§'):
                self.text(tx, y + 35 + 14 * i, ln[1:], 'dv')
            else:
                self.text(tx, y + 35 + 14 * i, ln, 'bs')

    def pill(self, x, y, w, s, h=24):
        if PILL_PX * len(s) > w - 16:
            WARN.append(f'{self.fid}: pill too narrow: {s!r}')
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}" class="b b-d"/>')
        self.text(x + w / 2, y + h / 2 + 4, s, 'pt', 'middle')

    def arrow(self, pts, label=None, lx=None, ly=None, dashed=False, anchor='start', head=True, both=False):
        d = ' '.join(f'{x},{y}' for x, y in pts)
        cls = 'ar dash' if dashed else 'ar'
        me = f' marker-end="url(#ah-{self.fid})"' if head else ''
        ms = f' marker-start="url(#ah-{self.fid})"' if both else ''
        self.parts.append(f'<polyline points="{d}" class="{cls}"{me}{ms}/>')
        if label:
            labels = [label] if isinstance(label, str) else list(label)
            for i, s in enumerate(labels):
                self.text(lx, ly + 13 * i, s, 'al', anchor)

    def badge(self, x, y, n):
        """A numbered connection point, referenced from the page's table."""
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="9" class="bdg"/>')
        self.text(x, y + 3.8, str(n), 'bdgt', 'middle')

    def dot(self, x, y):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="2.6" class="jn"/>')

    def svg(self, minw=None):
        mw = minw or min(self.w, 860)
        defs = (f'<defs><marker id="ah-{self.fid}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" '
                f'markerHeight="7" orient="auto-start-reverse"><path d="M0,0.8 L9.5,5 L0,9.2 z" class="ah"/></marker></defs>')
        return (f'<div class="figscroll"><svg class="dg" viewBox="0 0 {self.w} {self.h}" role="img" '
                f'aria-label="{esc(self.label)}" style="min-width:{mw}px">{defs}{"".join(self.parts)}</svg></div>')


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - hw), min(1.0, c + hw)
