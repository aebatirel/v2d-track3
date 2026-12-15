"""The charts of the audit page. Each returns HTML: an SVG with hover tooltips (data-tip) and a table view."""
from svgkit import esc, wilson

PACKS = ['1', '2', '3', '4', '5', '6', '7', '9a+', '9b', '10', '11', '12b', '12c', '12d', '13', '13b', '12e', '13e',
         '13f', '13f1', '13p', '13p2', '14p', '13h', '13i', '13j']
DAYS = [(0, 0, '24 Oct'), (1, 2, '25 Oct'), (3, 5, '26 Oct'), (6, 7, '30-31 Oct'), (8, 10, '1 Nov'),
        (11, 22, '2 Nov'), (23, 25, '3 Nov')]


def _svg(w, h, label, body, minw=640):
    return (f'<div class="figscroll"><svg class="ch" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}" '
            f'style="min-width:{minw}px">{body}</svg></div>')


def score_chart(tl):
    W, H = 1040, 362
    ml, mr, mt, mb = 56, 24, 24, 66
    pw, ph = W - ml - mr, H - mt - mb
    n = len(tl)
    xs = [ml + pw * i / (n - 1) for i in range(n)]
    y0, y1 = 0.5, 0.96

    def Y(v):
        return mt + ph * (1 - (v - y0) / (y1 - y0))

    p = []
    for v in (0.5, 0.6, 0.7, 0.8, 0.9):
        p.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>')
        p.append(f'<text x="{ml - 8}" y="{Y(v) + 4:.1f}" class="axis" text-anchor="end">{v:.1f}</text>')
    p.append(f'<text x="16" y="{mt + ph / 2}" class="axis" text-anchor="middle" '
             f'transform="rotate(-90 16 {mt + ph / 2})">AUC on the board</text>')
    # third place at close
    yr = Y(0.93486)
    p.append(f'<line x1="{ml}" x2="{W - mr}" y1="{yr:.1f}" y2="{yr:.1f}" class="ref"/>')
    p.append(f'<text x="{W - mr}" y="{yr - 6:.1f}" class="ann" text-anchor="end">3rd place at the close (6 Nov): '
             f'0.935</text>')
    pts = ' '.join(f'{x:.1f},{Y(float(r["auc"])):.1f}' for x, r in zip(xs, tl))
    p.append(f'<polyline points="{pts}" class="ln1"/>')
    for x, r in zip(xs, tl):
        p.append(f'<circle cx="{x:.1f}" cy="{Y(float(r["auc"])):.1f}" r="4.5" class="pt1"/>')
    # annotations (selective)
    a = []
    x0, yv = xs[0], Y(0.57468)
    a.append(f'<text x="{x0 + 8:.1f}" y="{yv + 20:.1f}" class="ann">first upload 0.575</text>')
    x2, y2 = xs[2], Y(0.78893)
    a.append(f'<line x1="{x2:.1f}" y1="{y2 + 6:.1f}" x2="{x2 + 14:.1f}" y2="{Y(0.70) - 12:.1f}" class="lead"/>')
    a.append(f'<text x="{x2 + 17:.1f}" y="{Y(0.70):.1f}" class="ann">Pack 3: references rebuilt, second learner,'
             f'</text><text x="{x2 + 17:.1f}" y="{Y(0.70) + 14:.1f}" class="ann">board identities fixed: '
             f'<tspan class="annb">+0.206</tspan></text>')
    x10, y10 = xs[10], Y(0.83921)
    a.append(f'<line x1="{x10:.1f}" y1="{y10 + 6:.1f}" x2="{x10 - 4:.1f}" y2="{Y(0.765) - 10:.1f}" class="lead"/>')
    a.append(f'<text x="{x10 - 6:.1f}" y="{Y(0.765):.1f}" class="ann" text-anchor="end">11: eval 10 retrained at '
             f'njmax 1024: <tspan class="annb">+0.020</tspan></text>')
    x16, y16 = xs[16], Y(0.86905)
    a.append(f'<line x1="{x16:.1f}" y1="{y16 + 6:.1f}" x2="{x16 + 4:.1f}" y2="{Y(0.79) - 12:.1f}" class="lead"/>')
    a.append(f'<text x="{x16 + 6:.1f}" y="{Y(0.79):.1f}" class="ann">12e: meshes chosen for the scan '
             f'registration</text><text x="{x16 + 6:.1f}" y="{Y(0.79) + 14:.1f}" class="ann">(Tier B, disclosed): '
             f'<tspan class="annb">+0.029</tspan> on its base 12d</text>')
    x22, y22 = xs[22], Y(0.88571)
    a.append(f'<text x="{x22:.1f}" y="{y22 - 12:.1f}" class="ann" text-anchor="middle">14p: best, '
             f'<tspan class="annb">0.886</tspan></text>')
    p.extend(a)
    # x axis: pack names and day brackets
    yb = H - mb
    for x, lab in zip(xs, PACKS):
        p.append(f'<text x="{x:.1f}" y="{yb + 16}" class="axis" text-anchor="middle">{esc(lab)}</text>')
    for i0, i1, lab in DAYS:
        xa, xb = xs[i0] - 12, xs[i1] + 12
        p.append(f'<path d="M{xa:.1f},{yb + 24} v5 H{xb:.1f} v-5" class="brk"/>')
        p.append(f'<text x="{(xa + xb) / 2:.1f}" y="{yb + 44}" class="axis" text-anchor="middle">{lab}</text>')
    # hover targets
    for x, r, lab in zip(xs, tl, PACKS):
        cdo = f' · CD-O {float(r["cd-o"]):.3f} cm' if r.get('cd-o') else ''
        tip = (f'Pack {lab} · {r["date"]} UTC\nAUC {float(r["auc"]):.4f} · SP-SR {float(r["sp-sr"]):.2f} · '
               f'MP-SR {float(r["mp-sr"]):.2f}\nRPE {float(r["rpe"]):.2f} cm · MPPE {float(r["mppe"]):.2f} cm{cdo}\n'
               f'{r["desc"]}')
        p.append(f'<circle cx="{x:.1f}" cy="{Y(float(r["auc"])):.1f}" r="13" class="hit" tabindex="0" '
                 f'data-tip="{esc(tip)}"/>')
    rows = ''.join(f'<tr><td>{esc(lab)}</td><td>{esc(r["date"][:10])}</td><td>{float(r["auc"]):.4f}</td>'
                   f'<td>{float(r["sp-sr"]):.2f}</td><td>{float(r["mp-sr"]):.2f}</td><td>{float(r["rpe"]):.2f}</td>'
                   f'<td>{float(r["mppe"]):.2f}</td><td>{float(r["cd-o"]):.3f}</td></tr>' if r.get('cd-o') else
                   f'<tr><td>{esc(lab)}</td><td>{esc(r["date"][:10])}</td><td>{float(r["auc"]):.4f}</td>'
                   f'<td>{float(r["sp-sr"]):.2f}</td><td>{float(r["mp-sr"]):.2f}</td><td>{float(r["rpe"]):.2f}</td>'
                   f'<td>{float(r["mppe"]):.2f}</td><td>–</td></tr>' for lab, r in zip(PACKS, tl))
    table = ('<details class="tv"><summary>All 26 uploads as a table</summary><div class="tw"><table class="num">'
             '<thead><tr><th>Pack</th><th>Date</th><th>AUC</th><th>SP-SR</th><th>MP-SR</th><th>RPE cm</th>'
             f'<th>MPPE cm</th><th>CD-O cm</th></tr></thead><tbody>{rows}</tbody></table></div></details>')
    return _svg(W, H, 'Board AUC for each of the 26 uploads, 24 Oct to 3 Nov 2026, rising from 0.575 to 0.886; '
                'third place at the close was 0.935.', ''.join(p), 760) + table


LEVERS = [('Pack 3: references rebuilt, a second learner, board identities fixed', 0.206),
          ('Submitted meshes changed on the pose boards (registration to the scan)', 0.046),
          ('Policy retrains and training fixes (njmax 1024 alone: +0.020)', 0.024),
          ("Carving the simulator's collision copies (pack 4)", 0.022),
          ('Reference repairs and lift-window retrains', 0.010),
          ('Detection fix and seed picks (pack 2)', 0.008)]


def levers_chart():
    W, rh, top = 1000, 46, 6
    H = top + rh * len(LEVERS) + 4
    bw = 720
    p = []
    for i, (lab, v) in enumerate(LEVERS):
        y = top + i * rh
        w = bw * v / 0.21
        p.append(f'<text x="0" y="{y + 13}" class="ann">{esc(lab)}</text>')
        p.append(f'<path d="M0,{y + 20} H{w - 4:.1f} a4,4 0 0 1 4,4 v8 a4,4 0 0 1 -4,4 H0 z" class="bar1"/>')
        p.append(f'<text x="{w + 8:.1f}" y="{y + 32}" class="val">+{v:.3f}</text>')
        p.append(f'<rect x="0" y="{y}" width="{W}" height="{rh - 4}" class="hit" tabindex="0" '
                 f'data-tip="{esc(lab)}\nAUC gain on the board: +{v:.3f}"/>')
    return _svg(W, H, 'AUC gain by lever: pack 3 +0.206, meshes +0.046, policy retrains +0.024, carving +0.022, '
                'reference repairs +0.010, detection and seeds +0.008.', ''.join(p), 640)


HANDS = [('Dex3', 0.982), ('Shadow', 0.977), ('Allegro', 0.975), ('Inspire', 0.973), ('LEAP', 0.970),
         ('Barrett', 0.969), ('Sharpa (the contest hand)', 0.966), ("D'Claw", 0.958),
         ('Franka gripper + rubber pads', 0.947), ('Franka gripper, plain', 0.648)]


def hands_chart():
    W, rh, top, lc = 900, 26, 8, 220
    x0, x1, v0, v1 = lc, W - 70, 0.6, 1.0
    H = top + rh * len(HANDS) + 34

    def X(v):
        return x0 + (x1 - x0) * (v - v0) / (v1 - v0)

    p = []
    for v in (0.6, 0.7, 0.8, 0.9, 1.0):
        p.append(f'<line x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{top}" y2="{top + rh * len(HANDS)}" class="grid"/>')
        p.append(f'<text x="{X(v):.1f}" y="{top + rh * len(HANDS) + 16}" class="axis" text-anchor="middle">'
                 f'{v:.1f}</text>')
    for i, (lab, v) in enumerate(HANDS):
        y = top + i * rh + rh / 2
        p.append(f'<text x="{lc - 12}" y="{y + 4:.1f}" class="ann" text-anchor="end">{esc(lab)}</text>')
        p.append(f'<line x1="{X(v0):.1f}" x2="{X(v):.1f}" y1="{y:.1f}" y2="{y:.1f}" class="stem"/>')
        cls = 'pt0' if v < 0.9 else 'pt1'
        p.append(f'<circle cx="{X(v):.1f}" cy="{y:.1f}" r="5" class="{cls}"/>')
        p.append(f'<text x="{X(v) + 10:.1f}" y="{y + 4:.1f}" class="val">{v:.3f}</text>')
        res = '0/5 runs kept the pot (it slid out of the pinch)' if v < 0.9 else '5/5 runs within 3 cm and 30°'
        p.append(f'<rect x="0" y="{y - rh / 2:.1f}" width="{W}" height="{rh}" class="hit" tabindex="0" '
                 f'data-tip="{esc(lab)}\nAUC vs mocap on public ep27: {v:.3f}\n{res}"/>')
    p.append(f'<text x="{(x0 + x1) / 2:.1f}" y="{H - 2}" class="axis" text-anchor="middle">AUC against mocap, '
             f'public episode 27 (pot flipped into the dish rack), 5 official runs each</text>')
    return _svg(W, H, 'Nine robot hands followed the same reference on episode 27 with AUC 0.947 to 0.982; the '
                'plain Franka gripper reached 0.648.', ''.join(p), 640)


def success_chart(groups):
    """groups: [(title, [(label, k, n, 'sim'|'real', note), ...]), ...]"""
    W, lc = 1000, 400
    x0, x1 = lc, W - 90
    rh, gh = 22, 30
    nrows = sum(len(r) for _, r in groups)
    H = 40 + gh * len(groups) + rh * nrows + 30

    def X(v):
        return x0 + (x1 - x0) * v

    p = []
    # legend
    p.append(f'<circle cx="{x0 + 6}" cy="12" r="5" class="pt1"/><text x="{x0 + 16}" y="16" class="ann">'
             'simulation</text>')
    p.append(f'<rect x="{x0 + 101}" y="7" width="10" height="10" class="pt2"/><text x="{x0 + 118}" y="16" '
             'class="ann">real arm</text>')
    p.append(f'<line x1="{x0 + 190}" x2="{x0 + 214}" y1="12" y2="12" class="ci"/><text x="{x0 + 220}" y="16" '
             'class="ann">95 % Wilson interval</text>')
    y = 36
    body_top = y
    gridlines = []
    for title, rows in groups:
        p.append(f'<text x="0" y="{y + 20}" class="grp">{esc(title)}</text>')
        y += gh
        for lab, k, n, kind, note in rows:
            cy = y + rh / 2
            lo, hi = wilson(k, n)
            v = k / n
            p.append(f'<text x="{lc - 12}" y="{cy + 4:.1f}" class="ann" text-anchor="end">{esc(lab)}</text>')
            p.append(f'<line x1="{X(lo):.1f}" x2="{X(hi):.1f}" y1="{cy:.1f}" y2="{cy:.1f}" class="ci"/>')
            if kind == 'real':
                p.append(f'<rect x="{X(v) - 5:.1f}" y="{cy - 5:.1f}" width="10" height="10" class="pt2"/>')
            else:
                p.append(f'<circle cx="{X(v):.1f}" cy="{cy:.1f}" r="5" class="pt1"/>')
            p.append(f'<text x="{x1 + 12}" y="{cy + 4:.1f}" class="val">{k}/{n}</text>')
            tip = f'{lab}\n{k}/{n} = {100 * v:.0f} % (95 % CI {100 * lo:.0f}-{100 * hi:.0f} %)' + (
                f'\n{note}' if note else '')
            p.append(f'<rect x="0" y="{y:.1f}" width="{W}" height="{rh}" class="hit" tabindex="0" '
                     f'data-tip="{esc(tip)}"/>')
            y += rh
    for v in (0, 0.25, 0.5, 0.75, 1.0):
        gridlines.append(f'<line x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{body_top}" y2="{y}" class="grid"/>')
        gridlines.append(f'<text x="{X(v):.1f}" y="{y + 16}" class="axis" text-anchor="middle">{int(v * 100)} %'
                         f'</text>')
    return _svg(W, y + 24, 'Success rates with 95 % intervals: simulation studies, home-kit programs on a simulated '
                'arm, LLM-written programs, and the real arm.', ''.join(gridlines + p), 720)
