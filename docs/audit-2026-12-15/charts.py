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


# ---------------------------------------------------------------------------------------------------- appendix
def _lines(xy_lists):
    """polyline point strings, split where a value is missing"""
    out, cur = [], []
    for x, y in xy_lists:
        if y is None:
            if len(cur) > 1:
                out.append(cur)
            cur = []
        else:
            cur.append(f'{x:.1f},{y:.1f}')
    if len(cur) > 1:
        out.append(cur)
    return [' '.join(c) for c in out]


def track_chart(ex):
    """The two curves extract_demo.py reads its events from, with the events it found."""
    tr, sk = ex['tracks'], ex['skill']
    t, cup, hand = tr['t'], tr['cup_height_cm'], tr['hand_to_cup_cm']
    W, H = 1040, 340
    ml, mr, mt, mb = 56, 24, 52, 44
    pw, ph = W - ml - mr, H - mt - mb
    t1, y1 = t[-1], 60.0
    X = lambda v: ml + pw * v / t1
    Y = lambda v: mt + ph * (1 - v / y1)
    p = []
    for v in range(0, 61, 10):
        p.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>')
        p.append(f'<text x="{ml - 8}" y="{Y(v) + 4:.1f}" class="axis" text-anchor="end">{v}</text>')
    for v in range(0, 7):
        p.append(f'<text x="{X(v):.1f}" y="{H - mb + 18}" class="axis" text-anchor="middle">{v} s</text>')
    p.append(f'<text x="16" y="{mt + ph / 2}" class="axis" text-anchor="middle" '
             f'transform="rotate(-90 16 {mt + ph / 2})">cm</text>')
    es = sk['events_s']
    marks = [('hand at the cup', es['approach_end'], 0), (f'grasp {es["grasp"]:.2f} · lift {es["lift"]:.2f} s',
                                                           es['grasp'], 1),
             ('peak', es['peak'], 0), ('set down', es['set_down'], 0), ('let go', es['release'], 1)]
    for lab, v, row in marks:
        p.append(f'<line x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{mt - (24 if row == 0 else 10):.1f}" y2="{H - mb}" '
                 f'class="ref"/>')
        s = lab if '·' in lab else f'{lab} {v:.2f} s'
        anchor = 'start' if '·' in lab or lab == 'let go' else 'middle'
        dx = 4 if anchor == 'start' else 0
        p.append(f'<text x="{X(v) + dx:.1f}" y="{mt - (28 if row == 0 else 14):.1f}" class="ann" '
                 f'text-anchor="{anchor}">{esc(s)}</text>')
    for s in _lines([(X(a), Y(b)) for a, b in zip(t, cup)]):
        p.append(f'<polyline points="{s}" class="ln1"/>')
    for s in _lines([(X(a), None if b is None else Y(b)) for a, b in zip(t, hand)]):
        p.append(f'<polyline points="{s}" class="ln2"/>')
    # direct labels
    ipk = max(range(len(cup)), key=lambda i: cup[i])
    p.append(f'<text x="{X(1.95):.1f}" y="{Y(cup[ipk] + 2):.1f}" class="ann">cup height, peak '
             f'<tspan class="annb">{cup[ipk]:.1f} cm</tspan></text>')
    hold = sk['grasp']['hand_to_cup_hold_m'] * 100
    p.append(f'<text x="{X(3.0):.1f}" y="{Y(hold + 2):.1f}" class="ann">held at '
             f'<tspan class="annb">{hold:.1f} cm</tspan></text>')
    p.append(f'<text x="{X(5.45):.1f}" y="{Y(47):.1f}" class="ann">hand to cup centre</text>')
    # hover: one strip per frame
    step = pw / len(t)
    evf = {v: k.replace('_', ' ') for k, v in sk['events_frame'].items()}
    for i, (a, b, c) in enumerate(zip(t, cup, hand)):
        tip = (f'frame {i} · {a:.2f} s' + (f' · {evf[i]}' if i in evf else '') + f'\ncup height {b:.1f} cm\n'
               + (f'hand to cup {c:.1f} cm' if c is not None else 'hand not seen'))
        p.append(f'<rect x="{X(a) - step / 2:.1f}" y="{mt}" width="{step:.2f}" height="{ph}" class="hit" '
                 f'tabindex="-1" data-tip="{esc(tip)}"/>')
    rows = ''.join(f'<tr><td>{i}</td><td>{a:.2f}</td><td>{b:.1f}</td><td>{"–" if c is None else f"{c:.1f}"}</td>'
                   f'<td>{esc(evf.get(i, ""))}</td></tr>' for i, (a, b, c) in enumerate(zip(t, cup, hand)))
    table = ('<details class="tv"><summary>All 137 frames as a table</summary><div class="tw"><table class="num">'
             '<thead><tr><th>Frame</th><th>Time s</th><th>Cup height cm</th><th>Hand to cup cm</th><th>Event</th>'
             f'</tr></thead><tbody>{rows}</tbody></table></div></details>')
    return _svg(W, H, 'Episode 11 tracks over 6.8 s: the beige cup rises from the table to 20.6 cm at 1.85 s and '
                'comes down into the blue cup by 3.95 s; the hand closes to about 11 cm from the cup centre at 0.9 s '
                'and moves away at 4.4 s. Dashed lines mark the events the extractor found.', ''.join(p), 720) + table


def carry_chart(ex):
    """The video's carry profile and the robot plan's, in the units the planner maps between."""
    tr, sk, pl = ex['tracks'], ex['skill'], ex['plan']
    i0, i1 = sk['events_frame']['grasp'] - 1, sk['events_frame']['set_down']
    Hv, rimv = sk['cup_height_m'] * 100, sk['container_height_m'] * 100
    zv = tr['cup_height_cm'][i0:i1 + 1]
    zr = [z * 100 for z in pl['object_path_z']]
    hr, rimr = pl['det']['height'] * 100, pl['rim'] * 100
    nu = lambda z, rim, h: z / rim if z < rim else 1 + (z - rim) / h
    uv = [i / (len(zv) - 1) for i in range(len(zv))]
    ur = [i / (len(zr) - 1) for i in range(len(zr))]
    nv = [nu(z, rimv, Hv) for z in zv]
    nr = [nu(z, rimr, hr) for z in zr]
    W, H = 1040, 320
    ml, mr, mt, mb = 96, 24, 24, 46
    pw, ph = W - ml - mr, H - mt - mb
    y0, y1 = -0.05, 1.35
    X = lambda v: ml + pw * v
    Y = lambda v: mt + ph * (1 - (v - y0) / (y1 - y0))
    p = []
    for v, lab in [(0, 'table'), (0.5, 'half the rim'), (1, 'container rim'), (1.25, 'rim + 0.25 cup')]:
        p.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>')
        p.append(f'<text x="{ml - 8}" y="{Y(v) + 4:.1f}" class="axis" text-anchor="end">{lab}</text>')
    for v in (0, 0.25, 0.5, 0.75, 1):
        p.append(f'<text x="{X(v):.1f}" y="{H - mb + 18}" class="axis" text-anchor="middle">{int(v * 100)} %</text>')
    p.append(f'<text x="{ml + pw / 2}" y="{H - 6}" class="axis" text-anchor="middle">share of the carry time, from '
             f'grasp to set-down</text>')
    p.append(f'<polyline points="{" ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in zip(uv, nv))}" class="ln1"/>')
    p.append(f'<polyline points="{" ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in zip(ur, nr))}" class="ln3"/>')
    kv, kr = max(range(len(nv)), key=lambda i: nv[i]), max(range(len(nr)), key=lambda i: nr[i])
    p.append(f'<text x="{X(uv[kv]) + 14:.1f}" y="{Y(nv[kv]) - 10:.1f}" class="ann">peaks: video rim + '
             f'<tspan class="annb">{nv[kv] - 1:.3f}</tspan> cup heights at {uv[kv] * 100:.0f} %; robot plan rim + '
             f'<tspan class="annb">{nr[kr] - 1:.3f}</tspan> at {ur[kr] * 100:.0f} %</text>')
    at = lambda u, us, ns: ns[min(range(len(us)), key=lambda i: abs(us[i] - u))]
    p.append(f'<text x="{X(0.60):.1f}" y="{Y(at(0.60, ur, nr)) - 14:.1f}" class="ann">'
             f'robot plan, seed 1: {hr:.1f} cm cylinder, rim {rimr:.0f} cm</text>')
    p.append(f'<text x="{X(1.0):.1f}" y="{Y(at(1.0, uv, nv)) + 20:.1f}" class="ann" text-anchor="end">video, '
             f'episode 11: {Hv:.1f} cm cup, rim {rimv:.1f} cm</text>')
    # hover: 21 strips
    for k in range(21):
        u = k / 20
        a = min(range(len(uv)), key=lambda i: abs(uv[i] - u))
        b = min(range(len(ur)), key=lambda i: abs(ur[i] - u))
        tip = (f'{u * 100:.0f} % of the carry\nvideo: cup {zv[a]:.1f} cm up ({nv[a]:.2f})\n'
               f'robot plan: object {zr[b]:.1f} cm up ({nr[b]:.2f})')
        p.append(f'<rect x="{X(u) - pw / 40:.1f}" y="{mt}" width="{pw / 20:.1f}" height="{ph}" class="hit" '
                 f'tabindex="-1" data-tip="{esc(tip)}"/>')
    rows = ''
    for k in range(11):
        u = k / 10
        a = min(range(len(uv)), key=lambda i: abs(uv[i] - u))
        b = min(range(len(ur)), key=lambda i: abs(ur[i] - u))
        rows += (f'<tr><td>{u * 100:.0f} %</td><td>{zv[a]:.1f}</td><td>{nv[a]:.2f}</td><td>{zr[b]:.1f}</td>'
                 f'<td>{nr[b]:.2f}</td></tr>')
    table = ('<details class="tv"><summary>The two curves as a table</summary><div class="tw"><table class="num">'
             '<thead><tr><th>Carry</th><th>Video cm</th><th>Video, scaled</th><th>Robot plan cm</th>'
             f'<th>Robot plan, scaled</th></tr></thead><tbody>{rows}</tbody></table></div></details>')
    return _svg(W, H, 'Carry height profile of the video and of the robot plan, on the planner\'s scale (table 0, '
                'container rim 1, above it in cup heights). The two curves lie almost on top of each other; both '
                'peak about 0.23 cup heights above the rim at a quarter of the carry.', ''.join(p), 720) + table


STREAM_KEYS = ['shoulder_lift.pos', 'elbow_flex.pos', 'wrist_flex.pos']


def stream_chart(rows, ex):
    """The executor's commands, in LeRobot units, for the three joints that lift and lower."""
    segs = []
    for s_ in ex['executed']['segments']:
        if s_['name'] == 'grasp_hold' and segs:
            segs[-1] = dict(segs[-1], t1=s_['t1'])
        else:
            segs.append(dict(s_))
    W, H = 1040, 340
    ml, mr, mt, mb = 56, 120, 40, 44
    pw, ph = W - ml - mr, H - mt - mb
    t = [float(r['t_s']) for r in rows]
    t1, y0, y1 = t[-1], -100, 100
    X = lambda v: ml + pw * v / t1
    Y = lambda v: mt + ph * (1 - (v - y0) / (y1 - y0))
    p = []
    names = dict(approach='approach', grasp='grasp', grasp_hold='', carry='carry, set down, let go',
                 **{'return': 'return'})
    for i, s in enumerate(segs):
        if i % 2 == 0:
            p.append(f'<rect x="{X(s["t0"]):.1f}" y="{mt}" width="{X(s["t1"]) - X(s["t0"]):.1f}" height="{ph}" '
                     f'class="segb"/>')
        if names.get(s['name']):
            xm = (X(s['t0']) + X(s['t1'])) / 2
            p.append(f'<text x="{xm:.1f}" y="{mt - 10}" class="ann" text-anchor="middle">{names[s["name"]]}</text>')
    for v in range(-100, 101, 50):
        p.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>')
        p.append(f'<text x="{ml - 8}" y="{Y(v) + 4:.1f}" class="axis" text-anchor="end">{v}°</text>')
    for v in range(0, 36, 5):
        p.append(f'<text x="{X(v):.1f}" y="{H - mb + 18}" class="axis" text-anchor="middle">{v} s</text>')
    for k, cls in zip(STREAM_KEYS, ('ln1', 'ln2', 'ln3')):
        pts = ' '.join(f'{X(a):.1f},{Y(float(r[k])):.1f}' for a, r in list(zip(t, rows))[::2])
        p.append(f'<polyline points="{pts}" class="{cls}"/>')
    # direct labels at the right end, kept apart
    ends = sorted(((float(rows[-1][k]), k) for k in STREAM_KEYS))
    ys, last = [], -1e9
    for v, k in ends[::-1]:
        y = max(Y(v) + 4, last + 15)
        ys.append((y, k))
        last = y
    for y, k in ys:
        p.append(f'<text x="{W - mr + 8}" y="{y:.1f}" class="ann">{k}</text>')
    # hover: every 0.5 s, the full action dict
    keys = ['shoulder_pan.pos', 'shoulder_lift.pos', 'elbow_flex.pos', 'wrist_flex.pos', 'wrist_roll.pos',
            'gripper.pos']
    for k in range(int(t1 * 2) + 1):
        tt = k / 2
        i = min(range(len(t)), key=lambda j: abs(t[j] - tt))
        r = rows[i]
        tip = f'{float(r["t_s"]):.2f} s · {r["segment"].replace("_", " ")}\n' + '\n'.join(
            f'{kk}: {float(r[kk]):.2f}' for kk in keys)
        p.append(f'<rect x="{X(tt) - pw / t1 / 4:.1f}" y="{mt}" width="{pw / t1 / 2:.2f}" height="{ph}" class="hit" '
                 f'tabindex="-1" data-tip="{esc(tip)}"/>')
    body = ''
    for k in range(int(t1) + 1):
        i = min(range(len(t)), key=lambda j: abs(t[j] - k))
        r = rows[i]
        body += (f'<tr><td>{float(r["t_s"]):.2f}</td><td>{esc(r["segment"].replace("_", " "))}</td>'
                 + ''.join(f'<td>{float(r[kk]):.2f}</td>' for kk in keys) + '</tr>')
    table = ('<details class="tv"><summary>One command per second as a table (all 1,057 in '
             '<code>docs/audit-2026-12-15/data/example_ep11_stream.csv</code>)</summary><div class="tw">'
             '<table class="num"><thead><tr><th>Time s</th><th>Segment</th>'
             + ''.join(f'<th>{esc(kk)}</th>' for kk in keys) + f'</tr></thead><tbody>{body}</tbody></table></div>'
             '</details>')
    return _svg(W, H, 'The executor\'s commands over 35.8 s, in LeRobot degrees, for shoulder lift, elbow flex and '
                'wrist flex, with the segments approach, grasp, carry and return shaded.', ''.join(p), 720) + table


def line_legend(items):
    """HTML legend for line charts: (series number 1-3, label)."""
    return '<div class="legend">' + ''.join(f'<span><i class="lsw l{n}"></i>{esc(lab)}</span>' for n, lab in items) + '</div>'


def plate_chart(ex):
    """Appendix B: dish centre height above its own rest in the rack, in dish heights, over the carry: the three V2D
    episodes behind skill_rack.json, the HD-EPIC plate (measured frames only), and the robot plan."""
    v2d, hd, pl = ex['v2d'], ex['hdepic'], ex['plan']
    pp = pl['path']
    W, H = 1040, 380
    ml, mr, mt, mb = 104, 24, 34, 46
    pw, ph = W - ml - mr, H - mt - mb
    y0, y1 = -0.65, 2.15
    X = lambda v: ml + pw * v
    Y = lambda v: mt + ph * (1 - (v - y0) / (y1 - y0))
    poly = lambda us, vs: ' '.join(f'{X(a):.1f},{Y(b):.1f}' for a, b in zip(us, vs))
    p = []
    # the robot's segments, shaded behind everything
    segn = [('turn_up', 'robot: turn up'), ('carry', 'robot: carry over the rack'), ('hover', 'down to hover, wait'),
            ('insert', 'insert')]
    for k, (n, lab) in enumerate(segn):
        a, b = pl['segment_share'][n]
        b = min(b, 1.0)
        if k % 2 == 0:
            p.append(f'<rect x="{X(a):.1f}" y="{mt}" width="{X(b) - X(a):.1f}" height="{ph}" class="segb"/>')
        p.append(f'<text x="{(X(a) + X(b)) / 2:.1f}" y="{mt - 10}" class="axis" text-anchor="middle">{lab}</text>')
    for v in (-0.5, 0, 0.5, 1, 1.5, 2):
        lab = 'rest, in the slot' if v == 0 else f'{v:+g} D'.replace('-', '−')
        p.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>')
        p.append(f'<text x="{ml - 8}" y="{Y(v) + 4:.1f}" class="axis" text-anchor="end">{lab}</text>')
    for v in (0, 0.25, 0.5, 0.75, 1):
        p.append(f'<text x="{X(v):.1f}" y="{H - mb + 18}" class="axis" text-anchor="middle">{int(v * 100)} %</text>')
    p.append(f'<text x="{ml + pw / 2}" y="{H - 6}" class="axis" text-anchor="middle">share of the carry time, from '
             f'lift to set-down</text>')
    # V2D episodes: thin lines
    for ep, e in v2d.items():
        p.append(f'<polyline points="{poly(e["s"], e["rise_over_D"])}" class="ln1 thin"/>')
    # robot plan
    p.append(f'<polyline points="{poly(pp["share"], pp["rise_over_D"])}" class="ln3"/>')
    # HD-EPIC: measured frames solid with dots, the gaps dashed, the hover bracketed
    pts = hd['points']
    meas = [q for q in pts if q['share'] > 0.05]
    p.append(f'<polyline points="{poly([pts[0]["share"], meas[0]["share"]], [pts[0]["rise_over_D"], meas[0]["rise_over_D"]])}" '
             f'class="ln2 dash"/>')
    p.append(f'<polyline points="{poly([meas[-1]["share"], 1.0], [meas[-1]["rise_over_D"], 0.0])}" class="ln2 dash"/>')
    p.append(f'<polyline points="{poly([q["share"] for q in meas], [q["rise_over_D"] for q in meas])}" class="ln2"/>')
    for q in pts:
        p.append(f'<circle cx="{X(q["share"]):.1f}" cy="{Y(q["rise_over_D"]):.1f}" r="3" class="pt2s"/>')
    p.append(f'<circle cx="{X(1.0):.1f}" cy="{Y(0):.1f}" r="3" class="pt2s"/>')
    lo, hi = hd['hover_over_D']
    xb = X(hd['over_spot_share'])
    p.append(f'<path d="M{xb + 5:.1f},{Y(lo):.1f} H{xb + 9:.1f} V{Y(hi):.1f} H{xb + 5:.1f}" class="brk"/>')
    # direct labels in free space
    ep27 = v2d['27']
    k27 = max(range(len(ep27['s'])), key=lambda i: ep27['rise_over_D'][i])
    p.append(f'<text x="{X(ep27["s"][k27]):.1f}" y="{Y(ep27["rise_over_D"][k27]) - 9:.1f}" class="ann" '
             f'text-anchor="middle">V2D pot, ep 27: <tspan class="annb">{ep27["peak_above_rest_m"] / ep27["dish_height_m"]:.2f} D</tspan></text>')
    p.append(f'<text x="{X(0.30):.1f}" y="{Y(1.22):.1f}" class="ann">V2D cups, ep 12 and 13: peaks '
             f'<tspan class="annb">{v2d["12"]["peak_above_rest_m"] / v2d["12"]["dish_height_m"]:.2f}</tspan> and '
             f'<tspan class="annb">{v2d["13"]["peak_above_rest_m"] / v2d["13"]["dish_height_m"]:.2f} D</tspan></text>')
    p.append(f'<text x="{X(0.245):.1f}" y="{Y(pl["peak_over_D"]) - 26:.1f}" class="ann">robot plan, flat at '
             f'<tspan class="annb">{pl["peak_over_D"]:.2f} D</tspan></text>')
    kh = max(range(len(meas)), key=lambda i: meas[i]['rise_over_D'])
    p.append(f'<text x="{X(0.25):.1f}" y="{Y(0.06):.1f}" class="ann">real plate, HD-EPIC: peak '
             f'<tspan class="annb">{meas[kh]["rise_over_D"]:.2f} D</tspan></text>')
    p.append(f'<text x="{xb + 14:.1f}" y="{Y((lo + hi) / 2) + 4:.1f}" class="axis">hand covers it</text>')

    def near(us, vs, u, tol):
        i = min(range(len(us)), key=lambda j: abs(us[j] - u))
        return vs[i] if abs(us[i] - u) <= tol else None

    def hd_at(u):
        v = near([q['share'] for q in meas], [q['rise_over_D'] for q in meas], u, 0.012)
        if v is not None:
            return f'{v:.2f} D (frame {next(q["frame"] for q in meas if q["rise_over_D"] == v)})'
        if u < 0.012:
            return f'{pts[0]["rise_over_D"]:.2f} D (frame {pts[0]["frame"]})'
        if u < meas[0]['share']:
            return 'not measured (the lens edge cuts the outline)'
        if u > 0.99:
            return '0 (set down)'
        return f'not measured (the hand covers it); {lo:.2f}–{hi:.2f} D over the spot'

    for k in range(21):
        u = k / 20
        rob = near(pp['share'], pp['rise_over_D'], u, 0.02)
        seg = near(pp['share'], pp['segment'], u, 0.02)
        tip = (f'{u * 100:.0f} % of the carry\n'
               + '\n'.join(f'V2D {v2d[e]["dish"].replace("_", " ")}, ep {e}: {near(v2d[e]["s"], v2d[e]["rise_over_D"], u, 0.03):.2f} D'
                           for e in v2d)
               + f'\nHD-EPIC plate: {hd_at(u)}\nrobot plan: {rob:.2f} D ({seg.replace("_", " ")})')
        p.append(f'<rect x="{X(u) - pw / 40:.1f}" y="{mt}" width="{pw / 20:.1f}" height="{ph}" class="hit" '
                 f'tabindex="-1" data-tip="{esc(tip)}"/>')
    rows = ''
    for k in range(11):
        u = k / 10
        hdv = hd_at(u)
        rows += (f'<tr><td>{u * 100:.0f} %</td>'
                 + ''.join(f'<td>{near(v2d[e]["s"], v2d[e]["rise_over_D"], u, 0.03):.2f}</td>' for e in v2d)
                 + f'<td>{esc(hdv.split(" (")[0] if hdv[0] in "-0123456789" else "–")}</td>'
                 f'<td>{near(pp["share"], pp["rise_over_D"], u, 0.02):.2f}</td></tr>')
    table = ('<details class="tv"><summary>The curves as a table (dish heights D above the rest)</summary>'
             '<div class="tw"><table class="num"><thead><tr><th>Carry</th>'
             + ''.join(f'<th>V2D ep {e}</th>' for e in v2d)
             + f'<th>HD-EPIC plate</th><th>Robot plan</th></tr></thead><tbody>{rows}</tbody></table></div></details>')
    return _svg(W, H, 'Height of the dish\'s centre above where it ends up in the rack, in dish heights, over the '
                'carry: three V2D videos (a pot and two cups), the real plate from HD-EPIC (measured frames only), '
                f'and the robot plan. The robot lifts and turns first, carries flat at {pl["peak_over_D"]:.2f} D, '
                'stops above the slot and lowers slowly; the people turn while moving.',
                ''.join(p), 720) + table


# ---------------------------------------------------------------------------------------------------- appendix C
def snap_chart(rv):
    """Appendix C: the fastest arm joint's speed around the join from the joint move to the straight move above the
    cup (seed 1, 100 Hz plan), as committed and with the start-point fix."""
    b, f = rv['snap']['trace']['base'], rv['snap']['trace']['fix']
    J = rv['snap']['seed1_join']
    W, H = 1040, 330
    ml, mr, mt, mb = 64, 24, 30, 46
    pw, ph = W - ml - mr, H - mt - mb
    x0, x1, y0, y1 = 2.6, 4.6, 0, 100
    X = lambda v: ml + pw * (v - x0) / (x1 - x0)
    Y = lambda v: mt + ph * (1 - (v - y0) / (y1 - y0))
    poly = lambda ts, vs: ' '.join(f'{X(a):.1f},{Y(c):.1f}' for a, c in zip(ts, vs))
    p = []
    tj = J['t_s']
    p.append(f'<rect x="{X(x0):.1f}" y="{mt}" width="{X(tj - 0.005) - X(x0):.1f}" height="{ph}" class="segb"/>')
    p.append(f'<text x="{(X(x0) + X(tj)) / 2:.1f}" y="{mt - 10}" class="axis" text-anchor="middle">joint move to '
             'above the cup (ends at rest)</text>')
    p.append(f'<text x="{(X(tj) + X(x1)) / 2:.1f}" y="{mt - 10}" class="axis" text-anchor="middle">straight move down '
             'to the pre-grasp</text>')
    for v in (0, 25, 50, 75, 100):
        p.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>')
        p.append(f'<text x="{ml - 8}" y="{Y(v) + 4:.1f}" class="axis" text-anchor="end">{v}°/s</text>')
    for k in range(5):
        v = x0 + 0.5 * k
        p.append(f'<text x="{X(v):.1f}" y="{H - mb + 18}" class="axis" text-anchor="middle">{v:.1f} s</text>')
    p.append(f'<text x="{ml + pw / 2}" y="{H - 6}" class="axis" text-anchor="middle">plan time, seed 1 (the plan runs '
             'at 100 Hz; the arm gets it at half speed)</text>')
    p.append(f'<polyline points="{poly(b["t"], b["fastest_joint_deg_s"])}" class="ln1"/>')
    p.append(f'<polyline points="{poly(f["t"], f["fastest_joint_deg_s"])}" class="ln2"/>')
    pk = max(b['fastest_joint_deg_s'])
    dl = J['after'][1] - J['before'][1]
    de = J['after'][2] - J['before'][2]
    p.append(f'<text x="{X(tj) + 10:.1f}" y="{Y(pk) + 12:.1f}" class="ann">one 10 ms sample, from rest: shoulder lift '
             f'<tspan class="annb">{dl:+.2f}°</tspan>, elbow <tspan class="annb">{de:+.2f}°</tspan>'.replace('-', '−')
             + '</text>')
    p.append(f'<text x="{X(tj) + 10:.1f}" y="{Y(pk) + 28:.1f}" class="ann">({pk:.0f}°/s for one sample); with the fix '
             'the arm stays at rest</text>')
    for i in range(len(b['t'])):
        t = b['t'][i]
        tip = (f'{t:.2f} s\nas committed: {b["fastest_joint_deg_s"][i]:.1f}°/s\nwith the fix: '
               f'{f["fastest_joint_deg_s"][i]:.1f}°/s')
        w = pw / (len(b['t']) - 1)
        p.append(f'<rect x="{X(t) - w / 2:.1f}" y="{mt}" width="{w:.1f}" height="{ph}" class="hit" tabindex="-1" '
                 f'data-tip="{esc(tip)}"/>')
    rows = ''
    ix = [i for i in range(len(b['t'])) if round(b['t'][i] * 100) % 20 == 0 or abs(b['t'][i] - tj) < 0.025]
    for i in ix:
        rows += (f'<tr><td>{b["t"][i]:.2f}</td><td>{b["fastest_joint_deg_s"][i]:.1f}</td>'
                 f'<td>{f["fastest_joint_deg_s"][i]:.1f}</td></tr>')
    table = ('<details class="tv"><summary>The curves as a table (°/s)</summary><div class="tw"><table class="num">'
             '<thead><tr><th>Plan time s</th><th>As committed</th><th>With the fix</th></tr></thead>'
             f'<tbody>{rows}</tbody></table></div></details>')
    return _svg(W, H, 'Speed of the fastest arm joint around the join between the joint move and the straight move '
                f'above the cup, seed 1. As committed, one sample jumps to {pk:.0f} degrees per second from rest; with '
                'the start-point fix the arm stays at rest through the join.', ''.join(p), 720) + table


def real_plate_chart(rv, ex):
    """Appendix C: the real side-pinch plate runs 5-8 as run (13 Dec), height above the final rest in plate
    diameters over the share of the carry (operator pause removed), with the simulated brim-grasp plan of Figure 17."""
    runs = {r['run']: r for r in rv['real']}
    pp = ex['plan']['path']
    W, H = 1040, 380
    ml, mr, mt, mb = 104, 24, 34, 46
    pw, ph = W - ml - mr, H - mt - mb
    y0, y1 = -1.05, 1.75
    X = lambda v: ml + pw * v
    Y = lambda v: mt + ph * (1 - (v - y0) / (y1 - y0))
    poly = lambda us, vs: ' '.join(f'{X(a):.1f},{Y(c):.1f}' for a, c in zip(us, vs))
    p = []
    s8 = runs[8]['segment_start_share']
    segs = [(0.0, s8['carry'], 'turn up'), (s8['carry'], s8['hover'], 'carry over the rack'),
            (s8['hover'], s8['insert'], 'hover'), (s8['insert'], 1.0, 'insert')]
    for k, (a, c, lab) in enumerate(segs):
        if k % 2 == 0:
            p.append(f'<rect x="{X(a):.1f}" y="{mt}" width="{X(c) - X(a):.1f}" height="{ph}" class="segb"/>')
        p.append(f'<text x="{(X(a) + X(c)) / 2:.1f}" y="{mt - 10}" class="axis" text-anchor="middle">{lab}</text>')
    for v in (-1, -0.5, 0, 0.5, 1, 1.5):
        lab = 'rest, in the slot' if v == 0 else f'{v:+g} D'.replace('-', '−')
        p.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>')
        p.append(f'<text x="{ml - 8}" y="{Y(v) + 4:.1f}" class="axis" text-anchor="end">{lab}</text>')
    for v in (0, 0.25, 0.5, 0.75, 1):
        p.append(f'<text x="{X(v):.1f}" y="{H - mb + 18}" class="axis" text-anchor="middle">{int(v * 100)} %</text>')
    p.append(f'<text x="{ml + pw / 2}" y="{H - 6}" class="axis" text-anchor="middle">share of the carry time, from '
             'lift to set-down (operator pause removed)</text>')
    p.append(f'<polyline points="{poly(pp["share"], pp["rise_over_D"])}" class="ln3 thin"/>')
    for k, cls in ((5, 'ln2'), (6, 'ln2'), (7, 'ln1'), (8, 'ln1')):
        p.append(f'<polyline points="{poly(runs[k]["share"], runs[k]["height_D"])}" class="{cls}"/>')
    p.append(f'<text x="{X(0.47):.1f}" y="{Y(0.9) - 10:.1f}" class="ann">runs 7, 8: stayed in the slot, leaning '
             f'(peaks <tspan class="annb">{runs[7]["peak_D"]:.2f}</tspan>, <tspan class="annb">{runs[8]["peak_D"]:.2f} D</tspan>)</text>')
    p.append(f'<text x="{X(0.47):.1f}" y="{Y(0.77) + 20:.1f}" class="ann">runs 5, 6: fell flat (peaks '
             f'<tspan class="annb">{runs[5]["peak_D"]:.2f}</tspan>, <tspan class="annb">{runs[6]["peak_D"]:.2f} D</tspan>)</text>')
    p.append(f'<text x="{X(0.42):.1f}" y="{Y(ex["plan"]["peak_over_D"]) - 10:.1f}" class="ann">simulated brim grasp '
             f'(Figure 17), flat at <tspan class="annb">{ex["plan"]["peak_over_D"]:.2f} D</tspan></text>')

    def near(us, vs, u, tol=0.03):
        i = min(range(len(us)), key=lambda j: abs(us[j] - u))
        return vs[i] if abs(us[i] - u) <= tol else None

    fmt = lambda v: '–' if v is None else f'{v:.2f}'
    for k in range(21):
        u = k / 20
        tip = (f'{u * 100:.0f} % of the carry\n'
               + '\n'.join(f'run {n}: {fmt(near(runs[n]["share"], runs[n]["height_D"], u))} D' for n in (5, 6, 7, 8))
               + f'\nsimulated plan: {fmt(near(pp["share"], pp["rise_over_D"], u))} D')
        p.append(f'<rect x="{X(u) - pw / 40:.1f}" y="{mt}" width="{pw / 20:.1f}" height="{ph}" class="hit" '
                 f'tabindex="-1" data-tip="{esc(tip)}"/>')
    rows = ''
    for k in range(11):
        u = k / 10
        rows += (f'<tr><td>{u * 100:.0f} %</td>'
                 + ''.join(f'<td>{fmt(near(runs[n]["share"], runs[n]["height_D"], u))}</td>' for n in (5, 6, 7, 8))
                 + f'<td>{fmt(near(pp["share"], pp["rise_over_D"], u))}</td></tr>')
    table = ('<details class="tv"><summary>The curves as a table (plate diameters D above the rest)</summary>'
             '<div class="tw"><table class="num"><thead><tr><th>Carry</th><th>Run 5</th><th>Run 6</th><th>Run 7</th>'
             f'<th>Run 8</th><th>Simulated plan</th></tr></thead><tbody>{rows}</tbody></table></div></details>')
    return _svg(W, H, 'Height of the real plate above where it ends up in the slot, in plate diameters, over the carry, '
                'for real-arm runs 5 to 8 on 13 December, with the simulated plan of Figure 17. The real side pinch '
                'carries the plate flat at about 0.8 to 0.9 D from 40 percent of the carry and does all the lowering '
                'in the last 15 percent.', ''.join(p), 720) + table
