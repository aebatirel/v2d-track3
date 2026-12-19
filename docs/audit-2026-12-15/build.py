#!/usr/bin/env python3
"""Builds the architecture audit page (index.html next to this file). Run: python3 build.py

Every number on the page comes from the repositories' own records (see the Sources section of the page).
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from svgkit import WARN, esc  # noqa: E402
import figures  # noqa: E402
import charts  # noqa: E402

TL = json.load(open(os.path.join(HERE, 'data', 'subs_timeline.json')))

M = '<span class="ev" title="measured">M</span>'
D = '<span class="ev" title="measured on public episodes against mocap">D</span>'
E = '<span class="ev ee" title="estimate">E</span>'

CSS = r"""
:root{--bg:#ffffff;--text:#191919;--muted:#666666;--line:#e3e3e0;--band:#f5f5f2;--tile:#f7f7f4;
--c1:#257de0;--c2:#f47230;--c3:#00b894;--o-fill:#e9f2fd;--o-stroke:#257de0;--n-fill:#f1f1ee;--n-stroke:#a3a3a0;
--x-fill:#fdf0e7;--x-stroke:#f47230;--g-stroke:#d23c3c;--arrow:#6d6d6a;--code:#f1f1ee;--good:#008a17;--bad:#c0392b}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#191919;--text:#efefef;--muted:#9c9c9c;
--line:#333331;--band:#222220;--tile:#222220;--c1:#338ced;--c2:#e76624;--c3:#00a888;--o-fill:#15273b;
--o-stroke:#338ced;--n-fill:#262624;--n-stroke:#5f5f5c;--x-fill:#33241b;--x-stroke:#e76624;--g-stroke:#eb6263;
--arrow:#a3a3a0;--code:#262624;--good:#0aac23;--bad:#eb6263}}
:root[data-theme=dark]{--bg:#191919;--text:#efefef;--muted:#9c9c9c;--line:#333331;--band:#222220;--tile:#222220;
--c1:#338ced;--c2:#e76624;--c3:#00a888;--o-fill:#15273b;--o-stroke:#338ced;--n-fill:#262624;--n-stroke:#5f5f5c;
--x-fill:#33241b;--x-stroke:#e76624;--g-stroke:#eb6263;--arrow:#a3a3a0;--code:#262624;--good:#0aac23;--bad:#eb6263}
*{box-sizing:border-box}
html{background:var(--bg);color:var(--text)}
body{margin:0;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:1120px;margin:0 auto;padding:28px 24px 80px}
header.top{display:flex;justify-content:space-between;gap:16px;align-items:flex-start}
.eyebrow{font-size:13px;color:var(--muted);letter-spacing:.02em;margin:0 0 6px}
h1{font-size:30px;line-height:1.2;margin:0 0 12px;max-width:30ch}
h2{font-size:22px;margin:56px 0 10px;padding-top:8px;border-top:1px solid var(--line)}
h3{font-size:17px;margin:28px 0 8px}
p,li{max-width:78ch}
p.lede{font-size:18px;color:var(--text);max-width:72ch}
.muted{color:var(--muted)}
a{color:var(--c1)}
code{font:13.5px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--code);padding:1px 4px;
border-radius:4px}
nav.toc{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:14px;margin:18px 0 8px}
nav.toc a{text-decoration:none}
button.theme{font:13px system-ui;border:1px solid var(--line);background:var(--tile);color:var(--text);
border-radius:6px;padding:5px 10px;cursor:pointer;white-space:nowrap}
.ev{display:inline-block;font:600 10px/1 system-ui;border:1px solid var(--muted);color:var(--muted);border-radius:3px;
padding:2px 3px;margin-left:3px;vertical-align:1px}
.ev.ee{border-style:dashed}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px;margin:18px 0}
.tile{background:var(--tile);border-radius:10px;padding:14px 16px}
.tile .big{font-size:26px;font-weight:650;line-height:1.15;font-variant-numeric:tabular-nums}
.tile .lab{font-size:13.5px;color:var(--muted);margin-top:4px}
.tile.warn .big{color:var(--bad)}
figure{margin:22px 0 26px}
figcaption{font-size:13.5px;color:var(--muted);margin-top:8px;max-width:95ch}
.figscroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
svg.dg,svg.ch{display:block;width:100%;height:auto}
.dg .band{fill:var(--band)}
.dg .bandt{font:600 11px system-ui;letter-spacing:.06em;fill:var(--muted)}
.dg .b{stroke-width:1.3}
.dg .b-o{fill:var(--o-fill);stroke:var(--o-stroke)}
.dg .b-n,.dg .b-m{fill:var(--n-fill);stroke:var(--n-stroke)}
.dg .edge{fill:var(--o-stroke)}
.dg .b-x{fill:var(--x-fill);stroke:var(--x-stroke)}
.dg .b-g{fill:var(--bg);stroke:var(--g-stroke);stroke-dasharray:5 4}
.dg .b-a{fill:var(--bg);stroke:var(--muted)}
.dg .b-d{fill:var(--bg);stroke:var(--muted)}
.dg .b-u{fill:var(--bg);stroke:var(--n-stroke);stroke-dasharray:4 3}
.dg .bdg{fill:var(--text)}
.dg .bdgt{font:700 10.5px system-ui;fill:var(--bg)}
.dg .bt{font:600 12.5px system-ui;fill:var(--text)}
.dg .bs{font:11px system-ui;fill:var(--muted)}
.dg .pt{font:11px system-ui;fill:var(--text)}
.dg .al{font:italic 11px system-ui;fill:var(--muted)}
.dg .dv{font:600 11px system-ui;fill:var(--text)}
.dg .dvn{font:600 11px system-ui;fill:var(--text)}
.dg .ar{fill:none;stroke:var(--arrow);stroke-width:1.4}
.dg .dash{stroke-dasharray:5 4}
.dg .ah{fill:var(--arrow)}
.dg .jn{fill:var(--arrow)}
.ch .grid{stroke:var(--line);stroke-width:1}
.ch .axis{font:11px system-ui;fill:var(--muted)}
.ch .ann{font:12px system-ui;fill:var(--text)}
.ch .annb{font-weight:650}
.ch .val{font:600 12px system-ui;fill:var(--text);font-variant-numeric:tabular-nums}
.ch .grp{font:600 13px system-ui;fill:var(--text)}
.ch .ln1{fill:none;stroke:var(--c1);stroke-width:2}
.ch .pt1{fill:var(--c1);stroke:var(--bg);stroke-width:2}
.ch .ln2{fill:none;stroke:var(--c2);stroke-width:2}
.ch .ln3{fill:none;stroke:var(--c3);stroke-width:2}
.ch .segb{fill:var(--band)}
.ch .ln1.thin{stroke-width:1.5}
.ch .ln2.dash{stroke-dasharray:5 4}
.ch .ln3.thin{stroke-width:1.5}
.ch .pt2s{fill:var(--c2)}
pre.code{font:12.5px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--code);padding:10px 14px;
border-radius:6px;overflow-x:auto;margin:8px 0 14px;max-width:100%}
.ch .pt2{fill:var(--c2);stroke:var(--bg);stroke-width:2}
.ch .pt0{fill:var(--muted);stroke:var(--bg);stroke-width:2}
.ch .bar1{fill:var(--c1)}
.ch .stem{stroke:var(--line);stroke-width:2}
.ch .ci{stroke:var(--muted);stroke-width:2;stroke-linecap:round}
.ch .ref{stroke:var(--muted);stroke-width:1.2;stroke-dasharray:4 4}
.ch .lead{stroke:var(--muted);stroke-width:1}
.ch .brk{fill:none;stroke:var(--line);stroke-width:1.2}
.hit{fill:transparent;cursor:default;outline:none}
.hit:hover,.hit:focus{fill:var(--text);fill-opacity:.05}
#tip{position:fixed;z-index:10;pointer-events:none;max-width:380px;background:var(--bg);color:var(--text);
border:1px solid var(--line);border-radius:8px;padding:8px 10px;font:12.5px/1.45 system-ui;white-space:pre-line;
box-shadow:0 4px 18px rgba(0,0,0,.14);display:none}
table{border-collapse:collapse;width:100%;font-size:14px;margin:10px 0 6px}
th,td{text-align:left;vertical-align:top;padding:7px 10px 7px 0;border-bottom:1px solid var(--line)}
th{font-size:12.5px;color:var(--muted);font-weight:600}
table.num td{font-variant-numeric:tabular-nums}
.tw{overflow-x:auto}
details.tv{margin:4px 0 0;font-size:14px}
details.tv summary{cursor:pointer;color:var(--muted)}
.legend{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13px;color:var(--muted);margin:6px 0 0}
.sw{display:inline-block;width:22px;height:13px;border-radius:3px;vertical-align:-2px;margin-right:6px;
border:1.3px solid}
.sw.o{background:var(--o-fill);border-color:var(--o-stroke)}
.sw.m{background:var(--n-fill);border-color:var(--n-stroke);box-shadow:inset 4px 0 0 var(--o-stroke)}
.sw.n{background:var(--n-fill);border-color:var(--n-stroke)}
.sw.x{background:var(--x-fill);border-color:var(--x-stroke)}
.sw.g{background:var(--bg);border-color:var(--g-stroke);border-style:dashed}
.sw.u{background:var(--bg);border-color:var(--n-stroke);border-style:dashed}
.lsw{display:inline-block;width:20px;height:0;border-top:2.5px solid;vertical-align:4px;margin-right:6px}
.lsw.l1{border-color:var(--c1)}.lsw.l2{border-color:var(--c2)}.lsw.l3{border-color:var(--c3)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:28px}
@media (max-width:820px){.two{grid-template-columns:1fr}h1{font-size:25px}}
.pts{list-style:none;padding:0;margin:0}
.pts li{margin:0 0 14px;padding-left:14px;border-left:3px solid var(--c1)}
.pts li b{display:block}
.pts.sec li{border-left-color:var(--c2)}
.st{font-weight:600;white-space:nowrap}
.st.ok{color:var(--good)}.st.no{color:var(--bad)}.st.sim{color:var(--muted)}
.call{background:var(--tile);border-radius:10px;padding:14px 18px;margin:16px 0}
.call p{margin:6px 0}
footer{margin-top:60px;font-size:13px;color:var(--muted)}
"""

JS = r"""
(function(){
  var tip=document.getElementById('tip');
  function show(e,el){tip.textContent=el.getAttribute('data-tip');tip.style.display='block';move(e,el)}
  function move(e,el){var x,y;if(e&&e.clientX!==undefined){x=e.clientX;y=e.clientY}else{var r=el.getBoundingClientRect();
    x=r.left+r.width/2;y=r.top}var w=tip.offsetWidth,h=tip.offsetHeight;var L=x+14,T=y+14;
    if(L+w>window.innerWidth-8)L=x-w-14;if(T+h>window.innerHeight-8)T=y-h-14;tip.style.left=Math.max(8,L)+'px';
    tip.style.top=Math.max(8,T)+'px'}
  function hide(){tip.style.display='none'}
  document.querySelectorAll('[data-tip]').forEach(function(el){
    el.addEventListener('pointerenter',function(e){show(e,el)});
    el.addEventListener('pointermove',function(e){move(e,el)});
    el.addEventListener('pointerleave',hide);
    el.addEventListener('focus',function(){show(null,el)});
    el.addEventListener('blur',hide);
  });
  var b=document.getElementById('theme');var root=document.documentElement;
  var modes=['auto','light','dark'];var i=0;
  b.addEventListener('click',function(){i=(i+1)%3;var m=modes[i];
    if(m==='auto')root.removeAttribute('data-theme');else root.setAttribute('data-theme',m);
    b.textContent='Theme: '+m});
})();
"""


FIGNO = [0]


def withleg(chart, items):
    """A line legend right under the chart, above its table toggle."""
    i = chart.index('<details')
    return chart[:i] + charts.line_legend(items) + chart[i:]


def fig(svg, cap, legend=False):
    lg = ('<div class="legend"><span><i class="sw o"></i>our code</span><span><i class="sw m"></i>open model, '
          'our rules around it</span><span><i class="sw n"></i>open tool or model, as shipped</span><span>'
          '<i class="sw x"></i>kit input, service or person</span>' + (
              '<span><i class="sw u"></i>open source, not used</span>' if legend == 'u' else
              '<span><i class="sw g"></i>ground truth</span>') + '</div>') if legend else ''
    FIGNO[0] += 1
    cap = cap.replace('Figure #.', f'Figure {FIGNO[0]}.', 1)
    return f'<figure>{svg}{lg}<figcaption>{cap}</figcaption></figure>'


SUCCESS = [
    ('Simulation study (v2d_demo): fresh randomised scenes', [
        ('Pick and place a cup, default', 299, 300, 'sim', 'three runs of 100; depth camera; retries on'),
        ('Pick and place, calibration error doubled', 90, 100, 'sim', ''),
        ('Cup from a moving conveyor', 99, 100, 'sim', 'belt speed 2-5 cm/s, unknown to the robot'),
        ("Carry with Roman's planner", 98, 100, 'sim', 'the same 100 cups for all three carry modes'),
        ('Carry learned from the video', 98, 100, 'sim', ''),
        ("Carry copying the human's path", 21, 100, 'sim', 'the reason we transfer numbers, not paths'),
        ('Pour', 100, 100, 'sim', ''),
        ('Lid off and back on (v2)', 98, 100, 'sim', 'v1 scored 90/100'),
        ('Two slotted boards', 99, 100, 'sim', '195/200 over two further fresh seed ranges'),
        ('Plate into a dish-rack slot', 98, 100, 'sim', 'library version; 2 failures were perception'),
    ]),
    ('Home-kit programs on the simulated arm (fitted servo model)', [
        ('Webcam pick and place', 93, 100, 'sim', 'focal length estimated; 94/100 with the lens known'),
        ('Lid on pot: the other session\'s program', 99, 100, 'sim', 'lid_home, fresh seeds 29000+'),
        ('Lid on pot: the program run on the real arm', 6, 8, 'sim',
         'with the pause above the pot; 5/8 without it; a later --no-pause re-run gave 2/8'),
        ('Plate into rack, brim grasp', 90, 100, 'sim', 'other session; rack slots facing the robot'),
        ('Plate into rack, side pinch, owner layout', 3, 12, 'sim', 'the least proven skill; random layouts 3/8'),
        ('Pour beads into a cup', 90, 100, 'sim', 'pour_home, other session'),
        ('Rice into the pot', 6, 6, 'sim', "owner's cup and a straight cup"),
        ('Cup into cup', 11, 12, 'sim', "owner's cups; 9/12 with a straight cup"),
        ('Cup move with a centring push', 36, 36, 'sim', 'without the push: 25/36 and 28/36'),
        ('Mug into basket, handle forward', 77, 100, 'sim', 'mug_home, other session'),
    ]),
    ('Programs written by language models (simulated, final seeds)', [
        ('Qwen 4 35B-A3B writes the lid program', 50, 100, 'sim',
         'best model result; self-hosted on one RTX PRO 6000, $2.69'),
        ('Gemma 4 31B writes the slot program', 18, 100, 'sim',
         'protocol v2b; its pour, lid and mug programs scored 0/100; references 99-100/100'),
    ]),
    ('Real SO-101 arm', [
        ('Bowl into or out of the tray, 8 Dec', 9, 11, 'real',
         '9-16 mm off target (one at 49 mm, still in the tray); 1 missed grasp; 1 stall stop, fixed after'),
        ('Plate lifted by the side pinch, 13 Dec', 4, 4, 'real', ''),
        ('Plate left in the slot, 13 Dec', 2, 4, 'real', 'runs 7-8 stayed, leaning on the next divider, none upright; '
         'runs 5-6 were let go 7 mm above the floor and fell flat (Appendix C)'),
        ('Lid put on the pot unaided, 13 Dec evening', 0, 8, 'real',
         'run 2 reached the pot with help; runs 4-7 bus dropouts from a failing gripper servo; runs 8-9 on a '
         'weaker 5 V arm'),
    ]),
]


def build():
    FIGNO[0] = 0
    gl = figures.fig_grasplock()
    c = figures.fig_contest()
    lt = figures.fig_latest()
    pr = figures.fig_process()
    rr = figures.fig_realrun()
    lr = figures.fig_lerobot()
    EX = json.load(open(os.path.join(HERE, 'data', 'example_ep11.json')))
    EXR = list(csv.DictReader(open(os.path.join(HERE, 'data', 'example_ep11_stream.csv'))))
    exf = figures.fig_example(EX)
    EXP = json.load(open(os.path.join(HERE, 'data', 'example_plate.json')))
    EXPR = list(csv.DictReader(open(os.path.join(HERE, 'data', 'example_plate_stream.csv'))))
    pf = figures.fig_plate(EXP)
    RV = json.load(open(os.path.join(HERE, 'data', 'review_2026_12_18.json')))
    op = figures.fig_ops()

    h = []
    h.append('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
             '<meta name="viewport" content="width=device-width,initial-scale=1">'
             '<title>Video to robot: architecture audit</title>'
             '<meta name="claude:search" content="Architecture audit of the Imitation.Tech video-to-robot work: the '
             'NVIDIA V2D Challenge Track 3 pipeline (perception, reference, meshes, learners, GT-free choice), what '
             'moved the score, costs, and the December SO-101 pipeline in MuJoCo and on the real arm.">'
             f'<style>{CSS}</style></head><body><main>')

    # ---- header
    h.append('<header class="top"><div><p class="eyebrow">Imitation.Tech · audit for Roman and the team · '
             '15 Dec 2026</p><h1>From human video to robot motion: what we built, what worked, and why</h1></div>'
             '<button class="theme" id="theme" type="button">Theme: auto</button></header>')
    h.append('<p class="lede">One core runs through all of it: our perception turns a head-camera video of a person '
             'into object motion. In the NVIDIA V2D Challenge (Track 3, 20 Oct – 6 Nov) that motion trained two '
             'simulated robot hands per episode. Since 2 Dec it drives an SO-101 arm, in MuJoCo at scale and on the '
             'owner\'s real arm.</p>')
    h.append(f'<p class="muted" style="font-size:14px">Evidence labels: {M} measured, {D} measured on public '
             f'episodes against mocap, {E} estimate. Hover a chart point for its numbers.</p>')
    h.append('<nav class="toc"><a href="#glance">1 At a glance</a><a href="#contest">2 Contest architecture</a>'
             '<a href="#audit">3 Module audit</a><a href="#score">4 What moved the score</a>'
             '<a href="#latest">5 Latest architecture</a><a href="#lerobot">5 · LeRobot links</a><a href="#arm">6 Real arm vs simulation</a>'
             '<a href="#special">7 What made it work</a><a href="#cost">8 Compute and cost</a>'
             '<a href="#limits">9 Limits and next steps</a><a href="#appendix">A · One skill end to end</a><a href="#appendix-b">B · The plate</a><a href="#appendix-c">C · Review of 18 Dec</a></nav>')

    # ---- 1 glance
    h.append('<h2 id="glance">1. At a glance</h2><div class="tiles">')
    tiles = [
        ('0.575 → 0.886', f'contest AUC, first to best of 26 uploads (24 Oct – 3 Nov) {M}', ''),
        ('7th of the field', f'rank sum 45 on 3 Nov; 8th (56) at the close on 6 Nov {M}', ''),
        ('CD-O 4th', f'mesh accuracy board, 0.239 cm, on 3 Nov (from 18th on 31 Oct) {M}', ''),
        ('≈ $330–500', f'GPU rent for the whole contest {E}; $376 measured by 30 Oct {M}', ''),
        ('9 robot hands', f'followed our episode-27 reference after the contest, AUC 0.947–0.982 {M}', ''),
        ('299 / 300', f'SO-101 cup pick and place in MuJoCo, fresh random scenes, CPU, $0 {M}', ''),
        ('9 of 11', f'real SO-101 bowl moves finished on 8 Dec: webcam, planner, no learning {M}', ''),
        ('Not yet', f'lid and plate on the real arm (13 Dec): plate lifted 4/4, left in the slot 2/4, leaning; lid 0 of 8 runs, '
                    f'gripper servo failed {M}', 'warn'),
    ]
    for big, lab, cls in tiles:
        h.append(f'<div class="tile {cls}"><div class="big">{big}</div><div class="lab">{lab}</div></div>')
    h.append('</div>')

    # ---- 2 contest architecture
    h.append('<h2 id="contest">2. Contest architecture: V2D Track 3, final state (3 Nov)</h2>')
    h.append('<p><b>The task.</b> Each episode is a short head-mounted stereo video of a person handling one or two '
             'kitchen objects. For each of the 20 eval episodes we had to rebuild the objects\' meshes, estimate '
             'their 6-DoF paths from the video, and train a policy for two floating Sharpa hands in NVIDIA\'s '
             'FlashCHORD simulator so that the simulated objects follow those paths. Kaggle scores the simulated '
             'object paths against hidden mocap on six boards; a team\'s rank is the sum of its six board ranks. '
             'The 20 public episodes come with mocap and scans, for development only.</p>')
    h.append(fig(c.svg(900), 'Figure #. Modules as boxes, information passed on the arrows. Everything above the '
                 'bottom band runs on eval episodes without ground truth; mocap and scans enter only through the '
                 'public development loop, and only as scores. Band titles say where each stage ran; each perception box ends '
                 'with its device and measured speed (public ep12, one RTX PRO 6000). Learner B is broken '
                 'down step by step in the next figure.'))
    h.append('<p><b>How one eval episode moves through it.</b> Perception (minutes on one GPU) gives object tracks, '
             'head poses and hand joints. <code>mkref</code> turns them into a <i>reference</i>: per-frame object '
             'poses plus robot-hand targets that never sink into the table or the objects. The mesh lane gives three '
             'different meshes for three jobs: a tracking template, a submitted mesh, and a carved collision copy '
             'that only the simulator sees. Two learners train policies against the reference (1.5–4.5 h of GPU '
             'each); the official evaluator rolls them out; a ground-truth-free score, <code>sim_vs_ref</code>, '
             'picks the learner, seed and draw for each episode; the packer uploads.</p>')
    h.append('<h3>Where perception runs, and how fast</h3>')
    h.append('<p>Perception is a batch job that runs <b>offline</b>, after the video is recorded, once per episode. '
             'Two of its models need a GPU; the rest runs on the CPU. Times are for public episode 12 (181 frames, '
             '8.9 s of video) unless noted.</p>')
    h.append('<div class="tw"><table><thead><tr><th>Step</th><th>Runs on</th><th>Speed</th><th>Notes</th></tr>'
             '</thead><tbody>')
    for r in [
        ('Depth: FoundationStereo, half resolution', 'GPU', f'0.27 s per frame; 54 s for ep12 {M}',
         'the bottleneck; never tried on CPU'),
        ('Frame-0 detection: SAM2, DINOv2, Grounding DINO', 'GPU', 'frame 0 only; again only when the guard '
         're-detects', 'not timed on its own; inside the 96 s'),
        ('Tracking: FoundationPose', 'GPU (needs CUDA)', f'about 20 frames per second {M}',
         'register on frame 0, then track every frame'),
        ('Head motion: SIFT keyframes + stereo PnP', 'CPU (OpenCV)', 'inside the 96 s',
         f'a room-map alternative ran at 0.057 s per frame plus 1.24 s per keyframe: ~22 CPU-min for all 20 eval '
         f'clips {M}'),
        ('Track guard, identity rule', 'CPU', 'small', 'a re-registration it triggers runs FoundationPose on the '
         'GPU'),
        ('Hands: MediaPipe 0.10.14 + stereo lift', 'CPU', f'about 50 s per episode {M}', 'uses the cached depth; '
         'own Python environment'),
        ('<b>Whole perception, ep12</b>', 'one RTX PRO 6000 + its CPU', f'<b>96 s</b>, about 11× slower than '
         f'real time {M}', 'AUC 0.997 against mocap on this run'),
        ('All of it with hands, 16 public episodes', 'one GPU box', f'2–2.5 min per episode; 43 min, ≈ $1.1 for '
         f'the box {M}', ''),
        ('3 eval episodes from raw video', 'one GPU box', f'18 min, about 6 min per episode {M}',
         'spoon-heavy episodes'),
    ]:
        h.append('<tr>' + ''.join(f'<td>{x}</td>' for x in r) + '</tr>')
    h.append('</tbody></table></div>')
    h.append('<p><b>Could it run live?</b> Not as built. Depth alone takes 0.27 s per frame against 0.05 s between '
             'frames, and some steps use later frames (the track guard\'s bridge, the hands\' gap filling and '
             'smoothing). FoundationPose tracking alone, at about 20 frames per second, is close to the video\'s '
             '20.25. A live version would need a faster depth step and causal filters; that is untested '
             f'{E}.</p>')
    h.append('<p><b>On the SO-101 it is the other way round.</b> The GPU perception runs once per human video, '
             'offline, to extract the skill numbers. On the robot, perception at run time is CPU-only: on a 4-core '
             '2.1 GHz cloud CPU with no GPU, one camera look took 61–232 ms (median, per task) and one control step '
             f'0.07–0.24 ms (median) {M}. The home kit runs on the owner\'s laptop with a USB webcam and no '
             'GPU.</p>')
    h.append('<h3>Learner B, the grasp lock, step by step</h3>')
    h.append('<p>Plain RL has to discover a grip by trial and error, and on many objects it never found one. The '
             'grasp lock builds the grip first, the way a person would: take the human\'s grasp, fit it to the '
             'object, test variations in physics until one holds under pushes, then keep that grip fixed while the '
             'hand carries the object along the path seen in the video. RL then only polishes the result.</p>')
    h.append(fig(gl.svg(860), 'Figure #. Code: <code>contact_retarget.py</code> (step 2), '
                 '<code>grasp_lock.py</code> (3, 5), <code>grasp_evolve.py</code> (4), <code>wrist_ilc.py</code> '
                 '(the lag fix in 5); the replay is a zero-action rollout in the evaluator\'s physics. Every candidate '
                 'grasp in step 4 is one world of a single batched simulation, so a generation costs one rollout. '
                 'Only our own reference is read; no ground truth.'))
    h.append('<div class="tw"><table><thead><tr><th>What we measured</th><th>Result</th></tr></thead><tbody>'
             f'<tr><td>Dust pan, public ep39 (5 evaluations)</td><td>grasp lock 0.958 ± 0.002 vs standard RL '
             f'0.802 ± 0.280, with 3.5× fewer steps {D}</td></tr>'
             f'<tr><td>Sweeper and pan, public ep18</td><td>0.957 ± 0.002 {D}</td></tr>'
             f'<tr><td>The search alone, ep39 (CMA-ES, no RL)</td><td>zero-action replay 0.176 → 0.877 in about 14 '
             f'CPU-min, vs 0.826 for standard RL {D}</td></tr>'
             f'<tr><td>Does the replay predict the end result?</td><td>yes: zero-action ≥ 0.5 ended ≥ 0.73 after '
             f'fine-tuning (8 of 8); below 0.36 ended ≤ 0.43 (10 of 10) {M}</td></tr>'
             f'<tr><td>Spoon (10 of 20 eval episodes): wrap grasp, stiffer wrist, fine-tune</td><td>eval 3: 0.968 '
             f'over 5 repeats; eval 35: 0.978; plain RL reached at most 0.41 (scored against our own reference) '
             f'{M}</td></tr>'
             f'<tr><td>Where it lost</td><td>boards ep24 0.241 ± 0.125; cup ep12 0.868 ± 0.122 (1 rollout in 5 '
             f'fails); weak on plates, boards and tools {D}</td></tr>'
             f'<tr><td>On the eval set (pack 3)</td><td>chosen per episode by the GT-free rule: grasp lock kept evals '
             f'8, 14, 16, 20; standard RL won 1, 19, 25, 28, 30 {M}</td></tr>'
             '</tbody></table></div>')
    h.append('<p class="muted" style="font-size:14px">Two cautions from the record. The physics is chaotic: a change '
             'of 1e-5 in a grasp moved one score from 0.37 to anywhere in 0.18–0.44, so each candidate runs as four '
             'jittered copies in a fresh environment every generation. And the stiffer kp 400 wrist used for the '
             'spoon is an embodiment change that needs disclosure; no owner confirmation of it was recorded.</p>')

    # ---- 3 audit table
    h.append('<h2 id="audit">3. Module audit: what each element is built on, and what we added</h2>')
    h.append('<p>Most models are open source. The table separates what came in a box from what we built around it, '
             'with the measured effect of our part.</p>')
    rows = [
        ('Depth', 'FoundationStereo (NVIDIA), half resolution', 'chose stereo over the kit baseline\'s mono depth',
         f'error budget: careful stereo 0.889 vs rough mono 0.531 AUC {D}; ep12 0.997 AUC in 96 s on Vast {D}'),
        ('Frame-0 detection', 'SAM2 proposals, DINOv2 features, Grounding DINO', 'grey renders of our meshes, 3-D size '
         'gate, compactness prior, Hungarian match, reach and on-table rules; G-DINO only as a soft 0.2 term',
         f'correct public instances 78 → 97 of 116, none lost {D}; ep26 0.065 → 0.988 {D}'),
        ('Identity of look-alikes', '–', 'board knob darkness rule (<code>identity_fix.py</code>)',
         f'ep24 0.029 → 0.706 {D}; without it naming eval 25 was a coin flip {M}'),
        ('6-DoF tracking', 'FoundationPose, register then track', 'our meshes as templates; settings fixed by '
         'public tests', f'median 0.3–2.3 cm when detection is right: the most accurate part of the stack {D}'),
        ('Track guard and bridge', '–', 'flag tracks that sink 2 cm under the table; re-register, re-detect or '
         'bridge a one-frame jump', f'fires on exactly the 3 known public failures and no good track; ep0 lid '
         f'0.496 → 0.964 {D}; eval 14 failed draws 4/10 → 1/10 {M}'),
        ('Head motion', 'OpenCV SIFT, stereo PnP', 'keyframe visual odometry',
         f'camera drift p95 2–9 mm on 19 of 20 eval clips (against a room map) {M}'),
        ('Hands', 'MediaPipe 0.10.14, NVIDIA E2S retargeter', 'colour camera a instead of grey; stereo lift to 3-D',
         f'two-hand frames 173/181 on colour vs ~0 on grey {D}; weak while gripping'),
        ('Reference (<code>mkref</code>)', '–', 'table plane, contact-anchored retargeting, onset anchor, support '
         'fill and arc foot', f'penetration p95 20.1 → 6.0 mm {D}; pitcher stands: ep21 0.657 → 0.772 {D}'),
        ('Meshes', 'TSDF fusion; SAM 3D, Hunyuan3D-2.1, TRELLIS.2, Pixal3D-MV, TripoSG', 'our tracks for fusion; '
         'lathe and primitive fits; best-of-N; choice by registration', f'CD-O 0.405 → 0.239 cm, rank 18th → 4th, '
         f'for ≈$22 of generation {M}; meshes alone +0.046 AUC {M}'),
        ('Collision copy', 'CoACD', 'carve slots and nests back out of the hulls, simulator copy only',
         f'CoACD inflates 2.9–12.6 mm {D}; carving +0.022 AUC (pack 4) {M}'),
        ('Learner A: standard', 'FlashCHORD FlashSAC RL, MuJoCo-Warp', 'FDR-style rewards (128-point object match), '
         'VOC inertia fix, njmax 1024', f'ep12 0.790 → 0.891 {D}; ep35 0.105 → 0.289 and 2× faster {D}; '
         f'njmax +0.020 board {M}'),
        ('Learner B: grasp lock', 'CMA-ES', 'designed wrap grasp searched per hold, locked, then 40–70M RL steps',
         f'ep39 0.958 vs 0.802 standard, 3.5× fewer steps {D}; weak on plates, boards, tools'),
        ('GT-free choice', 'kit ADD metric', '<code>sim_vs_ref</code>, pre-registered rules, +0.02 swap bar, '
         'multi-draw confirmation', f'r = 0.997 with the hidden-style score on 27 public policies; 63/63 pairs '
         f'ranked right when 0.02 apart {D}'),
        ('Packing, ops', 'Vast.ai, Hugging Face Hub', 'packer with <code>no_oracle</code> guard, one uploader, '
         'self-destroying boxes, stall watchdog', f'26 uploads; 135 machines, 246 GPU-h by 30 Oct {M}'),
    ]
    h.append('<div class="tw"><table><thead><tr><th>Module</th><th>Built on (open source or kit)</th>'
             '<th>Our part</th><th>Measured effect of our part</th></tr></thead><tbody>')
    for r in rows:
        h.append('<tr>' + ''.join(f'<td>{x}</td>' for x in r) + '</tr>')
    h.append('</tbody></table></div>')

    # ---- 4 score
    h.append('<h2 id="score">4. What moved the score</h2>')
    h.append(fig(charts.score_chart(TL), 'Figure #. Board AUC of all 26 uploads in order. Each board keeps a '
                 'team\'s best entry, so 12d and 13h–13j, built for the mesh board (CD-O), cost nothing on AUC. '
                 'RPE went 12.58 → 2.21 cm and MPPE 8.66 → 1.80 cm over the same uploads.'))
    h.append('<h3>The levers, by measured AUC gain</h3>')
    h.append(fig(charts.levers_chart(), 'Figure #. Pack 3 alone gave two thirds of all gains. It fixed gross '
                 'failures (objects tracked onto the wrist, swapped look-alike boards, a falling pitcher, a learner '
                 'that failed on some objects), not centimetre precision.'))
    h.append('<div class="call"><p><b>Four lessons the numbers support.</b></p><ul>'
             '<li><b>Read the scorer first.</b> The kit registers our mesh to the hidden scan and aligns the scene '
             'once, at frame 0. We learned this fully on 2 Nov; mesh-only changes then gave +0.04 AUC without '
             'retraining.</li>'
             '<li><b>Gross failures first.</b> One pack of failure fixes gave +0.206; about 20 later GT-free '
             'perception refinements all failed their gates.</li>'
             '<li><b>The remaining error is bias, not noise.</b> By 3 Nov all 20 rollouts passed the success '
             'thresholds against our own references; the board\'s remaining failures were reference-vs-truth '
             'offsets of about 2–3 cm. Smoothing cannot remove bias.</li>'
             '<li><b>Noise decides small swaps.</b> Per-swap board noise was about ±0.008, so a change needed '
             'a +0.02 GT-free gain and a multi-draw confirmation before upload.</li></ul></div>')
    h.append('<h3>How a change reached the board</h3>')
    h.append(fig(pr.svg(860), 'Figure #. The process that kept eval episodes clean. Ground truth stops at the '
                 'band boundary. Retrains with new meshes passed this gate 1 time in 7; about 20 perception ideas '
                 'stopped at it.'))

    # ---- 5 latest
    h.append('<h2 id="latest">5. Latest architecture: video to an SO-101 arm (December)</h2>')
    h.append('<p>The contest learned a new policy for every episode. The SO-101 work turns that around: the video '
             'gives a few <i>numbers</i> per skill (where on the object to grasp, how high to lift, how long to '
             'lower), and a program written once uses them. The program, the planner and the checks are tested on '
             'hundreds of randomised simulated scenes, then run on the real arm with one webcam.</p>')
    h.append(fig(lt.svg(900), 'Figure #. The top band reuses the contest perception unchanged. Left: the simulation '
                 'study, where the harness is the only code that reads the simulator\'s true poses. Right: the home '
                 'kit; the same planner and executor drive either the real arm or a simulated arm whose servo model '
                 'was fitted to the real arm\'s logs.', legend=True))
    h.append('<h3>What changed from the contest</h3><div class="tw"><table><thead><tr><th></th>'
             '<th>Contest (Oct – Nov)</th><th>Now (Dec)</th></tr></thead><tbody>')
    for a, b, cc in [
        ('What the video gives', 'a full reference path for the hands and objects to imitate',
         'a handful of object-relative numbers per skill, checked against mocap'),
        ('Robot', 'two floating dexterous hands, simulated', 'SO-101, 5 joints and a gripper; simulated and real'),
        ('Control', 'an RL policy trained per episode, 1.5–4.5 h of GPU',
         'a readable program with a planner; no training; CPU'),
        ('Sensing at run time', 'none: the policy replays its reference', 'a camera at run time (depth in sim, one '
         'webcam at home); grip, lift and touch checks; retries'),
        ('Ground truth', 'mocap, only for public scoring', 'simulator truth, read only by the harness; the real '
         'arm has none'),
        ('Cost per task', '≈ $2.4–3.3 of GPU per policy', '$0 per simulated trial; ~15 min of one-time calibration'),
    ]:
        h.append(f'<tr><td><b>{a}</b></td><td>{b}</td><td>{cc}</td></tr>')
    h.append('</tbody></table></div>')
    h.append('<h3 id="lerobot">Where the V2D work meets LeRobot</h3>')
    h.append('<p>LeRobot is used at one layer only: the arm. Its usual path is to teleoperate a leader arm, record a '
             'dataset, train a policy and run it. Our video replaces that path. A person\'s video is the '
             'demonstration, our perception does the recording, a few numbers are kept instead of trained weights, '
             'and a written program drives the arm. Both paths end by handing the arm the same thing: LeRobot\'s '
             'action dict, in LeRobot\'s units, checked against LeRobot\'s calibration file.</p>')
    h.append(fig(lr.svg(900), 'Figure #. Numbered dots are the connection points in the table below. Dashed '
                 'boxes are LeRobot parts we do not use. A LeRobot policy would hand its actions to the same arm '
                 'layer that our executor uses.', legend='u'))
    h.append('<div class="tw"><table><thead><tr><th>#</th><th>Connection</th><th>What crosses it</th>'
             '<th>Code (so101-viz, <code>v2d_demo/home</code>)</th><th>Evidence</th></tr></thead><tbody>')
    for n, a, b, cc, d in [
        (1, 'Joint map', 'our planner works in the MuJoCo model\'s radians; LeRobot reads and takes degrees (0 = '
         'middle of the calibrated range) and the gripper as 0–100', '<code>rig.JointMap</code>; step 1 measures '
         'sign and zero per joint, or <code>calib_from_poses.py</code> sets them', 'on the owner\'s arm the map is '
         'the identity by design (LeRobot degrees = model angles); only the gripper got its own range, 5.8–89.3. '
         f'{M} With it the bowl runs set down 9–16 mm from the target'),
        (2, 'Arm interface', 'connect, read, send, torque, disconnect. Reads and sends LeRobot\'s dict '
         '(<code>shoulder_pan.pos</code> … <code>gripper.pos</code>); every command is clipped to 8° from where '
         'the joint is, as LeRobot\'s <code>max_relative_target</code>', '<code>rig.RealArm</code>, '
         '<code>rawarm.RawArm</code>, <code>simrig.SimArm</code>', 'the same executor drives the real arm, the '
         'simulated arm and LeRobot\'s class, unchanged'),
        (3, 'LeRobot\'s driver', '<code>SO101Follower(use_degrees=True, max_relative_target=8)</code>, chosen with '
         '<code>--backend lerobot</code>', '<code>rig.RealArm</code>', f'{M} run end to end in simulation (row 6). '
         'The logged real-arm runs of 8 and 13 Dec used <code>--backend raw</code>'),
        (4, 'Calibration file', '<code>lerobot-calibrate</code> writes motor ids and range min/max to '
         '<code>so_follower/&lt;id&gt;.json</code>; both backends read it', '<code>rawarm.CAL</code>; LeRobot '
         'itself', 'the owner\'s <code>my_follower.json</code> on every real run; <code>my_convert.json</code> '
         'for the converted spare arm'),
        (5, 'Robot model', 'the official SO-101 MJCF <code>so101_new_calib.xml</code> (TheRobotStudio, via '
         '<code>robot_descriptions</code>); its zero is LeRobot\'s calibration pose', '<code>rig.arm_spec</code>, '
         '<code>sim/scene.py</code>', 'why the identity map in row 1 works: <code>lerobot-calibrate</code> against '
         'this model gives the same zero and directions'),
        (6, 'LeRobot check', 'the whole kit through LeRobot 0.7.0\'s own <code>SO101Follower</code>, with a fake '
         'serial bus on the simulated arm and off-centre fake calibration', '<code>test_lerobot.py</code>',
         f'{M} reads within 0.05°; a 30° request clipped to 8°; 5 of 5 runs placed 3–11 mm (seeds 500–504); a '
         'fresh LeRobot 0.7.0 install passed 3 of 3 on 8 Dec'),
    ]:
        h.append(f'<tr><td><b>{n}</b></td><td><b>{a}</b></td><td>{b}</td><td>{cc}</td><td>{d}</td></tr>')
    h.append('</tbody></table></div>')
    h.append('<p><b>Why the real runs bypass LeRobot\'s driver.</b> Its <code>connect()</code> switches the motors '
             'off and on while it configures them, so an arm not resting on its stops drops. Its '
             '<code>disconnect()</code> switches them off, so an arm stopped mid-air falls. It also caps the '
             'gripper at 50 % torque, with an overload guard that trips when the jaws squeeze. <code>RawArm</code> '
             'keeps LeRobot\'s units, calibration file and 8° clip, but never drops torque. While carrying, it '
             'raises the gripper cap to 85 % in RAM only, so a power cycle restores it.</p>')
    h.append('<div class="two"><div><h3>Not used from LeRobot</h3><ul>'
             '<li>Teleoperation and the leader arm. The leader arm served only as a spare body for the follower\'s '
             'jaws after gripper servo 6 failed.</li>'
             '<li><code>lerobot-record</code> and <code>LeRobotDataset</code>. Our runs are logged as JSON, not in '
             'LeRobot\'s format.</li>'
             '<li>Policies and training: ACT, Diffusion, SmolVLA, π0.</li>'
             '<li>Its camera classes. The webcam comes in through a Chrome tab, because the terminal on the owner\'s '
             'Mac had no camera permission.</li></ul></div>'
             '<div><h3>Where it could connect next (untested ideas)</h3><ul>'
             '<li><b>Log runs as <code>LeRobotDataset</code> episodes.</b> The executor already streams joints at '
             '30 Hz and the webcam sees every run, so each simulated or real run could become training data. '
             '<i>Test:</i> train ACT on simulated program runs of one skill, then compare its success with the '
             'program\'s on fresh seeds.</li>'
             '<li><b>Wrap a program as a LeRobot policy</b> (<code>select_action</code>), so LeRobot\'s record and '
             'eval tools can run it next to learned policies. <i>Test:</i> the wrapped program should score the '
             'same as the native one in simulation.</li>'
             '<li><b>Demonstrations without teleoperation.</b> One human video plus a program gives hundreds of '
             'successful simulated runs (pick-place 299/300), a dataset no one had to teleoperate. <i>This is '
             'falsified if</i> a policy trained on it fails on the real arm where the program succeeds.</li>'
             '</ul></div></div>')
    h.append('<h3>One kitchen program on the real arm, step by step</h3>')
    h.append(fig(rr.svg(860), 'Figure #. <code>./lid</code>, <code>./plate</code>, <code>./pour</code> and '
                 '<code>./cup</code> all run this way. Touch sensing (step 7) is used where the hand goes down onto '
                 'something: the knob, the pot rim, the table before a pinch, the slot. Ctrl-C stops the arm where '
                 'it is, with the jaws still closed.'))

    # ---- 6 arm vs sim
    h.append('<h2 id="arm">6. What ran on the real arm, and what only in simulation</h2>')
    h.append('<div class="tw"><table><thead><tr><th>Task</th><th>Simulation</th><th>Real SO-101</th>'
             '<th>Status</th></tr></thead><tbody>')
    for t, s, r, st, cls in [
        ('Cup pick and place, conveyor (v2d_demo)', '299/300; conveyor 99/100', '–', 'simulation only', 'sim'),
        ('Pour, lid off/on, slotted boards, plate into rack (v2d_demo)', '100, 98, 99, 98 of 100', '–',
         'simulation only', 'sim'),
        ('Webcam pick and place (home kit)', '93/100', 'became the bowl mover', '', 'sim'),
        ('Bowl into or out of the tray', '–', '9 of 11 done, 9–16 mm off; 1 missed grasp; 1 stall stop (8 Dec)',
         'works on the real arm', 'ok'),
        ('Lid onto the pot', 'our program 6/8; the other session\'s 99/100', '0 of 8 evening runs unaided; run 2 with help; '
         'gripper servo failed (13 Dec)', 'not yet', 'no'),
        ('Plate into the rack', 'side pinch 3/12; brim grasp 90/100', 'lifted 4 of 4; 2 of 4 stayed in the slot, leaning, none upright (13 Dec)',
         'not yet', 'no'),
        ('Pour; rice into the pot', '90/100; 6/6', 'not run', 'simulation only', 'sim'),
        ('Cup into cup; cup move', '11/12; 36/36', 'not run', 'simulation only', 'sim'),
        ('Mug into basket', '77/100 (other session)', 'not run', 'simulation only', 'sim'),
        ('Programs written by an LLM', 'best 50/100 (Qwen 4, lid); references 99–100/100', '–', 'research test',
         'sim'),
    ]:
        h.append(f'<tr><td>{t}</td><td>{s}</td><td>{r}</td><td><span class="st {cls}">{st}</span></td></tr>')
    h.append('</tbody></table></div>')
    h.append(fig(charts.success_chart(SUCCESS), 'Figure #. Each row is one frozen program on its own scenes, so '
                 'rows are not a league table. Small samples get wide intervals: 6/8 and 2/4 say little on their '
                 'own. "Other session" marks programs on the original branch; the rest are on the home-kit '
                 'branch.'))
    h.append('<h3>What the real arm taught us</h3><ul>'
             '<li><b>The servos trail the stream by about 0.25 s at speed 0.8.</b> The first stall check stopped a '
             'good run; it now compares each joint with where the path was over the last 0.35 s.</li>'
             '<li><b>The stock simulator moved differently from the arm.</b> A servo model fitted to the bowl-run '
             'logs (speed and acceleration caps, stick-slip) tracks the encoders within 0.21° RMS against 1.44° '
             'for the official model, and reproduces the visible wiggle (0.36 mm sim vs 0.37 mm real).</li>'
             '<li><b>One overhead webcam cannot judge height to a few mm.</b> The first lid run closed the jaws '
             'about 1 cm above the knob. The arm now comes down slowly and feels for contact instead.</li>'
             '<li><b>Hardware limits are real.</b> An untimed firm grip (13 minutes during a pause) likely killed the '
             'gripper servo; its current spikes then corrupted the shared bus. The spare arm on 5 V was too '
             'weak.</li></ul>')

    # ---- 7 special
    h.append('<h2 id="special">7. What made it work: our strongest points</h2>')
    h.append('<p>The models themselves are open source. What we can defend is the method around them: measure the '
             'scorer, check ourselves without ground truth, fix gross failures first, and keep every claim tied to a '
             'measured number.</p><div class="two"><div><h3>In the contest</h3><ul class="pts">')
    for b, t in [
        ('We measured the scorer before building.', 'Public mocap, perturbed and scored with the official code, set '
         'the priorities: continuity before precision, stereo before mono (0.889 vs 0.531). Later, knowing that the '
         'kit registers our mesh to the hidden scan turned mesh choice into +0.046 AUC with no retraining.'),
        ('A ground-truth-free self-check we could trust.', 'sim_vs_ref ranks policies like the hidden score '
         '(r = 0.997, 63 of 63 pairs), so learner, seed and draw were chosen per eval episode without mocap.'),
        ('Gross failures first, with guards that fire only on failures.', 'The track guard fired on exactly the '
         'three known public failures and on no good track; with the knob identity rule and the rebuilt '
         'references, pack 3 gave +0.206.'),
        ('We read the simulator, not just tuned it.', 'A silent contact-buffer overflow (6–8 million warnings) cost '
         'one episode its grasps: one setting gave +0.020. The assist controller used mean inertia and diverged on '
         'the spoon: fixed, training ran 2× faster. Carving only the simulator\'s collision copy gave +0.022.'),
        ('Two learners, picked per episode by a rule fixed in advance.', 'Standard RL for tools and boards; a '
         'searched, locked grasp for grippable objects with 3.5× fewer steps.'),
        ('Discipline against noise.', 'Pre-registered gates, a +0.02 swap bar and multi-draw confirmation kept '
         'lucky draws off the board; GT-informed mesh choices were approved and disclosed.'),
        ('A robot-independent reference.', 'After the close, nine different hands followed the same episode-27 '
         'reference at AUC 0.947–0.982 (public episode; physics used the scans).'),
        ('Cheap.', f'The whole contest cost about $330–500 of GPU {E}; one policy about $2.4–3.3.'),
    ]:
        h.append(f'<li><b>{b}</b>{t}</li>')
    h.append('</ul></div><div><h3>On the SO-101</h3><ul class="pts sec">')
    for b, t in [
        ('Numbers, not a path to copy.', 'Copying the human\'s carry path succeeded 21/100; the planner and the '
         'motion learned from the video 98/100 each. The extracted numbers match mocap: lift peak 0.000 m off, '
         'pick-to-place distance +2 mm.'),
        ('Honest about where success comes from.', 'An ablation shows the video\'s numbers do not change the '
         'success rate; the robot-side skill does. We do not claim "learned from one video".'),
        ('Frozen, readable programs with an independent harness.', 'Each program is 152–172 lines on a 274-line '
         'library. Only the harness reads the simulator\'s truth; every rate is on fresh seeds with a Wilson '
         'interval.'),
        ('A simulator that matches the real arm.', 'The servo model fitted to real logs is 0.21° RMS from the '
         'encoders (stock 1.44°), so home-kit programs are tested on the arm the owner actually has.'),
        ('Touch without force sensors.', 'A position-controlled hand that stops following its target down by 3 mm, '
         'and stays still, has touched something.'),
        ('A real arm from one webcam.', 'About 15 minutes of calibration; the bowl mover finished 9 of 11 runs on '
         'its first day, with no learning and no LLM.'),
        ('Fast and free to test.', 'Control step median 0.07–0.24 ms, p99 ≤ 4.8 ms; all simulation on CPU at $0.'),
    ]:
        h.append(f'<li><b>{b}</b>{t}</li>')
    h.append('</ul></div></div>')
    h.append('<h3>One reference, nine robot hands</h3>')
    h.append(fig(charts.hands_chart(), 'Figure #. After the close we trained other hands on the same episode-27 '
                 'reference (public episode; the physics used the object scans). All nine kept the pot within 3 cm '
                 'and 30° in 5 of 5 runs; the plain Franka gripper let the pot slip until rubber pads were added.'))
    h.append('<div class="call"><p><b>What is not special, said plainly.</b> As research the contest method rated '
             'about 1.5–2 of 5 in our own review: an integration of open models. The December industrial review '
             'found related published systems (RESET, Agentic RSR, CaTS and others). Claims to avoid: "first", '
             '"industrial-grade", success rates in the 99.x % range on the real arm. What we can claim is the '
             'evidence discipline and a working video-to-program path with acceptance numbers.</p></div>')
    h.append('<h3>The infrastructure that made it cheap</h3>')
    h.append(fig(op.svg(860), 'Figure #. Every rental was planned and costed first, ran from a commit, wrote only '
                 'to the private store, and destroyed itself. Interruptible boxes at about half price were dropped '
                 'for training after preemptions within about 10 minutes.'))

    # ---- 8 cost
    h.append('<h2 id="cost">8. Compute and cost</h2>')
    h.append('<div class="tw"><table><thead><tr><th>Step</th><th>Runs on</th><th>Time</th><th>Cost</th></tr>'
             '</thead><tbody>')
    for r in [
        ('<b>Contest, per eval episode</b>', '', '', ''),
        ('Perception (depth, detection, tracking, hands)', 'RTX PRO 6000', f'ep12: 96 s {M}; 0.27 s per frame for '
         f'depth (Colab)', f'inside an eval box: $3–6 per 3 episodes {M}'),
        ('Reference (<code>mkref</code>), most meshes, choice', 'CPU', 'seconds to minutes', '$0'),
        ('Grasp search (CMA-ES)', 'CPU', f'14 CPU-min (ep39) {M}', '$0'),
        ('Standard learner, 250M steps', 'RTX PRO 6000, ~45k steps/s', f'3.5–4.5 h per box, 2 seeds {M}',
         f'≈ $5.5 per episode {M}'),
        ('Grasp lock + 40–70M fine-tune', 'RTX PRO 6000', '', f'$3.2–4 per 2 seeds {M}'),
        ('Pack build', 'CPU or GPU', '', f'$0.5–1.5 {M}'),
        ('<b>Contest, totals</b>', '', '', ''),
        ('Full 20-episode rerun with packing', 'Vast GPU', 'one night', f'≈ $50 {M}'),
        ('Generated mesh pools (G2, G3, R)', 'H200 NVL, $3.90–4.03/h', '', f'$21.73 {M}'),
        ('Everything to 30 Oct', '135 machines, 246 GPU-h', '≥158 trainings, ≈23.6 B sim steps',
         f'$376.40: GPU $344.49, downloads $18.27, disk $12.67, uploads $0.97 {M}'),
        ('Everything, 20 Oct – 3 Nov', 'Vast', '', f'≈ $330–500 {E}'),
        ('AI agent sessions (list price, not a bill)', '', '', f'main $1,371; builder $1,289; mesh lane $2,219; '
         f'embodiment $349; others $2–105 each {M}'),
        ('<b>SO-101 (December)</b>', '', '', ''),
        ('All simulation studies, home-kit simulators, servo fit', 'CPU', 'control step 0.07–0.24 ms median; '
         'camera look 61–232 ms', f'$0 {M}'),
        ('LLM program-writing test', 'Gemini and OpenRouter free tiers; one RTX PRO 6000 for Qwen', '1.67 GPU-h '
         'for Qwen', f'$0; $2.69 for the Qwen run {M}'),
        ('Real-arm runs', 'owner\'s laptop, SO-101, USB webcam', '~30 s per pick and place', 'one gripper servo '
         'lost'),
    ]:
        h.append('<tr>' + ''.join(f'<td>{x}</td>' for x in r) + '</tr>')
    h.append('</tbody></table></div>')
    h.append('<p class="muted" style="font-size:14px">No source gives a single project total for the contest: the '
             'ledger rows overlap, hence the range. The AI session figures are list-price estimates from the '
             'session records and are larger than the GPU spend.</p>')

    # ---- 9 limits
    h.append('<h2 id="limits">9. Limits, open issues and next steps</h2><div class="two"><div><h3>Contest</h3><ul>'
             '<li>Top 3 was not reached: on 6 Nov we needed +0.049 AUC, two more SP-SR episodes and four more '
             'MP-SR episodes.</li>'
             '<li>The remaining error is reference bias of about 2–3 cm (frame-0 tilt, a pitcher\'s unseen base, a '
             'half-frame delay). No GT-free signal we built could see it.</li>'
             '<li>FoundationPose is accurate but chaotic under small input changes, and a policy is tied to the '
             'collision shape it trained on.</li>'
             '<li>The best CD-O meshes were picked from generated pools with public scans; approved by the owner and '
             'disclosed on every upload.</li></ul></div><div><h3>SO-101</h3><ul>'
             '<li>Replace the gripper servo (12 V STS3215) and cap the firm grip\'s duration before the next run.</li>'
             '<li>Lid: hover bias of 7–8 mm; the pause correction is refused by <code>replan_lower</code>; '
             '<code>--aim</code> is the workaround. Then re-run lid and plate with touch sensing on the real '
             'arm.</li>'
             '<li>Pour and the cup programs have not run on the real arm yet.</li>'
             '<li>Two lid programs exist under the same file names on two branches (6/8 vs 99/100 in simulation); '
             'merge or choose one.</li>'
             '<li>Language models do not yet write these programs reliably (best 50/100); the hand-written '
             'references score 99–100/100.</li></ul></div></div>')

    # ---- sources
    # ---- appendix A: one skill end to end
    sk, tk, plx, exe = EX['skill'], EX['task'], EX['plan'], EX['executed']
    res = exe['result']
    h_cm, w_cm, rim_cm = plx['det']['height'] * 100, plx['det']['width'] * 100, plx['rim'] * 100
    h.append('<h2 id="appendix">Appendix A. One skill end to end: from the video\'s tracks to the arm\'s '
             'commands</h2>')
    h.append('<p>This follows one skill through every hand-off, with the real files at each step: public episode '
             '11, where a person sets a beige cup into a blue cup. Steps 1–3 are the files as committed in so101-viz. '
             f'Steps 4–6 were re-run here on 15 Dec: the home kit\'s own end-to-end test on its simulated rig (seed '
             f'{EX["seed"]}, CPU, {EX["wall_s"]:.0f} s), with every command recorded.</p>')
    h.append(fig(exf.svg(900), 'Figure #. The data flow for one skill. Each box shows the values that cross to the '
                 'next. The mocap check (dashed) reads ground truth after extraction; nothing in steps 1–6 reads '
                 'it.', legend=True))
    fr = EX['tracks']['sample_frames']['25']
    pos = [round(fr['beige_cup_T'][i][3], 3) for i in range(3)]
    h.append('<h3>Step 1 · The tracks our perception produced</h3>')
    h.append('<p>Our contest perception (Figure 1) read only the episode\'s head-camera video. It saved each cup\'s '
             'pose in every frame (a 4×4 matrix: rotation and position in metres, in the camera frame of frame 0) '
             'and the right hand\'s 21 joints. Here is the grasp frame:</p>')
    h.append('<pre class="code">frame 25 (1.25 s)\n'
             f'beige_cup   position  {pos[0]:.3f}  {pos[1]:.3f}  {pos[2]:.3f} m   (+ 3×3 rotation)\n'
             f'thumb tip             {fr["thumb_tip"][0]:.3f}  {fr["thumb_tip"][1]:.3f}  {fr["thumb_tip"][2]:.3f} m\n'
             f'index tip             {fr["index_tip"][0]:.3f}  {fr["index_tip"][1]:.3f}  {fr["index_tip"][2]:.3f} m'
             '</pre>')
    h.append(fig(withleg(charts.track_chart(EX), [(1, 'beige cup: height above where it stood'), (2, 'hand (midpoint of thumb and index tips) to the cup centre')]), 'Figure #. The two curves the extractor finds its events on, computed '
                 'with its own code. Hover for each frame\'s values. MediaPipe lost the hand in the last two frames.'))
    es = sk['events_s']
    h.append('<h3>Step 2 · The rules that turn tracks into numbers</h3>')
    h.append('<p><code>extract_demo.py</code> moves everything into a task frame: origin at the container, z up, '
             'x towards it. It then finds the events with fixed rules, written before looking at the robot side, '
             'and compared with mocap only afterwards:</p>')
    h.append('<div class="tw"><table><thead><tr><th>Event</th><th>Rule</th><th>Video</th><th>Mocap, after</th>'
             '</tr></thead><tbody>')
    for a, b, c, d in [
        ('Lift', 'the cup is 1 cm above where it stood and moves faster than 10 cm/s', f'{es["lift"]:.2f} s', '1.25 s'),
        ('Grasp', 'the frame before the lift', f'{es["grasp"]:.2f} s', '–'),
        ('Hand at the cup', 'the hand comes within 1 cm of its holding distance', f'{es["approach_end"]:.2f} s', '–'),
        ('Peak', 'the cup\'s highest point', f'{es["peak"]:.2f} s, {sk["lift"]["peak_m"] * 100:.1f} cm',
         '1.85 s, 20.6 cm'),
        ('Set down', 'after the peak, the cup stays under 5 cm/s for 5 frames', f'{es["set_down"]:.2f} s',
         '3.50 s'),
        ('Let go', 'the hand moves 1.5 cm past its holding distance', f'{es["release"]:.2f} s', '–'),
    ]:
        h.append(f'<tr><td><b>{a}</b></td><td>{b}</td><td>{c}</td><td>{d}</td></tr>')
    h.append('</tbody></table></div>')
    h.append('<p>Lengths are then divided by the cup\'s height H (17.4 cm, from our reconstructed mesh), so they '
             'carry over to an object of any size. Two examples: the grasp at 1.07 H means fingertips just above '
             'the rim, and the cup\'s bottom cleared the 16.7 cm container by 0.227 H (3.9 cm). The set-down is '
             '0.45 s late against mocap because the container\'s track rises while the cup hides it.</p>')
    h.append('<h3>Step 3 · The skill file</h3>')
    show = {k: sk[k] for k in ('events_s', 'grasp', 'lift', 'place', 'phases_s')}
    js = json.dumps(show, indent=1, ensure_ascii=False)
    h.append('<p><code>demo_ep11.json</code> (26 KB), as committed. Rerunning the extractor here gave an identical '
             'file in 0.1 s. Not shown: the cup, hand and container paths, 137 samples each, in cup heights.</p>')
    h.append(f'<pre class="code">{esc(js)}</pre>')
    h.append('<h3>Step 4 · The program reads it</h3>')
    h.append('<p>Both programs, the MuJoCo study (<code>sim/pick_place.py</code>) and the home kit\'s planner '
             '(<code>home/planner.py</code>), read the file through one function (docstring and comments '
             'trimmed):</p>')
    h.append('<pre class="code">' + esc("""def task_from_demo(demo, time_scale=1.0):
    return dict(
        grasp_high=demo['grasp']['height_on_cup_over_H'] > 0.6,
        rim_clearance_over_H=demo['lift']['clearance_over_container_rim_over_H'],
        place_offset_over_D=demo['place']['offset_xy_over_D'],
        descent_speed=demo['place']['descent_speed_mps_last_5cm'],
        close_s=demo['phases_s']['close'] * time_scale,
        release_wait_s=demo['phases_s']['release_wait'] * time_scale,
        lower_s_per_m=demo['phases_s']['lower'] / max(demo['lift']['peak_m'], 1e-3))""") + '</pre>')
    lift_cm = rim_cm + tk['rim_clearance_over_H'] * h_cm
    gs = [s_ for s_ in exe['segments'] if s_['name'] == 'grasp'][0]
    h.append('<div class="tw"><table><thead><tr><th>Skill number</th><th>Becomes</th><th>In this run (a '
             f'{h_cm:.1f} cm cylinder, {w_cm:.1f} cm wide)</th></tr></thead><tbody>')
    for a, b, c in [
        ('grasp at 1.07 H', '<code>grasp_high = True</code>', 'grasp as high as is safe. A tall object held at its '
         'top swings, so the pads stop just above the middle: centred '
         f'{plx["grasp"]["tcp"][2] * 100:.1f} cm up'),
        ('rim clearance 0.227 H', '<code>lift_h = rim + 0.227 × h</code>', f'{rim_cm:.0f} + 0.227 × {h_cm:.1f} = '
         f'{lift_cm:.1f} cm; the planned carry peaks at {plx["carry_features"]["peak_z_m"] * 100:.1f} cm'),
        ('close 0.40 s', 'jaw closing time', f'0.40 s, doubled at the default half speed; the grasp segment lasts '
         f'{gs["t1"] - gs["t0"]:.2f} s with a 0.3 s hold'),
        ('release wait 0.45 s', 'pause before opening', '0.45 s, 0.9 s at half speed'),
        ('cup path, frames 24–79', 'the learned carry (<code>DemoMotion</code>)', 'the shape in the chart of step 5: '
         'progress, height and timing'),
        ('place offset, lowering time', 'MuJoCo study only', 'not read by the home planner'),
        ('descent speed 0.067 m/s; grasp azimuth 76.7°, approach elevation −0.2°', 'recorded, read by neither program',
         'a 5-joint arm can only reach along its own radius, so the azimuth cannot transfer'),
    ]:
        h.append(f'<tr><td><b>{a}</b></td><td>{b}</td><td>{c}</td></tr>')
    h.append('</tbody></table></div>')
    h.append('<h3>Step 5 · The plan: the video\'s carry, reshaped for this object</h3>')
    h.append('<p>The planner keeps the shape of the person\'s carry and pins its ends to the new start and goal. It '
             'scales heights below the container rim by the rim height, and heights above it by the object\'s '
             'height. Time keeps the person\'s proportions. Here the whole carry is slowed from 2.75 s to '
             f'{plx["carry_T"]:.1f} s so the object stays under the arm\'s speed limit. On that scale the two '
             'curves almost coincide:</p>')
    h.append(fig(withleg(charts.carry_chart(EX), [(1, 'video, episode 11'), (3, 'robot plan, seed 1')]), 'Figure #. Video: the beige cup from the grasp to '
                 'the set-down (frames 24–79). Robot: the planned path of the object\'s bottom for seed 1, before '
                 'it is turned into joint angles. The ends differ on purpose: the video\'s cup ends nested 3.6 cm '
                 'up inside the container, the robot\'s on the table.'))
    keys = exe['keys']
    pick = [0, gs['i0'], next(i for i, r in enumerate(EXR) if r['segment'] == 'carry' and float(r['t_s']) >= 15.5),
            len(EXR) - 1]
    J6 = ['shoulder_pan.pos', 'shoulder_lift.pos', 'elbow_flex.pos', 'wrist_flex.pos', 'wrist_roll.pos', 'gripper.pos']
    r0 = EXR[0]
    call = ("send_action({" + ", ".join(f"'{kk}': {float(r0[kk]):.2f}" for kk in J6[:3]) + ",\n             "
            + ", ".join(f"'{kk}': {float(r0[kk]):.2f}" for kk in J6[3:]) + "})")
    h.append('<h3>Step 6 · The commands</h3>')
    h.append(f'<p>The executor samples the plan at 30 Hz and converts each joint angle to LeRobot units with the '
             f'joint map (Figure 7, point 1). It then calls <code>send_action</code>: {exe["n_commands"]:,} times '
             'over 35.8 s at half speed. The first call:</p>')
    h.append('<pre class="code">' + esc(call) + '</pre>')
    h.append('<div class="tw"><table class="num"><thead><tr><th>Time s</th><th>Segment</th>'
             + ''.join(f'<th>{kk.replace(".pos", "")}</th>' for kk in J6) + '</tr></thead><tbody>')
    for i in pick:
        r = EXR[i]
        h.append(f'<tr><td>{float(r["t_s"]):.2f}</td><td>{r["segment"]}</td>'
                 + ''.join(f'<td>{float(r[kk]):.2f}</td>' for kk in J6) + '</tr>')
    h.append('</tbody></table></div>')
    h.append(fig(withleg(charts.stream_chart(EXR, EX), [(1, 'shoulder_lift.pos'), (2, 'elbow_flex.pos'), (3, 'wrist_flex.pos')]), 'Figure #. Hover for the full action dict at any half second. The '
                 'simulated rig hides an awkward calibration on purpose: joints offset by about 4°, some directions '
                 'flipped, and here a gripper scale that runs from closed (about 90) to open (about 48). Step 1 of '
                 'the kit measured all of it before the arm moved. On the owner\'s arm the map is the identity and '
                 '0 % is closed.'))
    h.append(f'<p><b>Result.</b> {M} The cylinder was set down {res["place_err_mm"]:.1f} mm from the target, '
             f'upright. The detection was {res["det_err_mm"]:.1f} mm off and the worst joint lag '
             f'{max(res["max_tracking_err_deg"]):.1f}°. Seeds 1–12 run today all succeeded (4 cylinders, 8 boxes); '
             'the kit\'s own 100-scene run scored 93/100. This skill has not driven the real arm. On the real arm '
             'the same chain ran on 13 Dec for the lid, from <code>skill_lid.json</code> through '
             '<code>lidplan.py</code>; it seated the lid in 0 of 8 evening runs unaided (section 6).</p>')
    h.append('<p class="muted" style="font-size:14px">Reproduce: in so101-viz <code>v2d_demo/</code>, '
             '<code>python3 extract_demo.py</code>; then, from this repository, <code>MUJOCO_GL=egl python '
             'docs/audit-2026-12-15/appendix/make_example.py --v2d-demo &lt;so101-viz&gt;/v2d_demo</code>. It writes '
             '<code>data/example_ep11.json</code> and <code>data/example_ep11_stream.csv</code>.</p>')

    # ---- appendix B: the plate
    pm, hd, pp, pe = EXP['skill_main'], EXP['hdepic'], EXP['plan'], EXP['executed']
    V = EXP['v2d']
    pres, sp, su = pe['result'], pe['sim_path'], pp['skill_used']
    Dp = pp['plate']['diameter']
    pk = lambda e: V[e]['peak_above_rest_m'] / V[e]['dish_height_m']
    h.append('<h2 id="appendix-b">Appendix B. The plate: the same chain, compared with a real plate</h2>')
    h.append('<p>The V2D challenge has no plate episode. The plate skill (<code>skill_rack.json</code>) therefore '
             'comes from the three nearest ones, where a person puts a dish into the same dish rack: a pot (episode '
             '27) and a cup (episodes 12 and 13). On 12 Dec we also tracked a real plate going into a rack, from an '
             'egocentric video in HD-EPIC (licence CC BY-NC 4.0, non-commercial). That plate is a check: no program '
             'reads it. Steps 1–3 are the files as committed; the extractor, re-run here, rebuilt '
             '<code>skill_rack.json</code> byte for byte in 1 s. Steps 4–6 were re-run here on 15 Dec: the kit\'s '
             f'plate test on its simulated rig (seed {EXP["seed"]}, brim grasp, CPU, {EXP["wall_s"]:.0f} s), with '
             'every command recorded.</p>')
    h.append(fig(pf.svg(900), 'Figure #. The data flow for the plate. D is the dish\'s height; for a plate standing '
                 'on its edge, its diameter. The HD-EPIC plate (right) is compared with the skill file after the '
                 'fact; it feeds nothing.', legend=True))
    h.append('<h3>The carry: people and robot plan</h3>')
    h.append('<p>Unlike the cup in Appendix A, the plate program does not replay a carry path. It reads four '
             'numbers from the skill file and builds its own path around them (table below). So the curves differ '
             'in shape, not only in size:</p><ul>'
             f'<li>The robot lifts the plate and turns it up first, 90 % turned by {pp["turn_done_share"] * 100:.0f} % '
             'of the carry. The people turn while they carry: 90 % turned by '
             f'{min(V[e]["turn_window_over_carry"][1] for e in V) * 100:.0f}–'
             f'{max(V[e]["turn_window_over_carry"][1] for e in V) * 100:.0f} %.</li>'
             f'<li>It carries the plate flat at {pp["peak_over_D"]:.2f} D above its final place: high enough to '
             'clear a plate already standing in the rack, plus the skill\'s 0.53 D. The V2D pot and cups peaked at '
             f'{min(pk(e) for e in V):.2f}–{max(pk(e) for e in V):.2f} D; '
             f'the real plate at {hd["peak_centre_above_rest_over_D"]:.2f} D.</li>'
             f'<li>It stops above the slot ({pp["hover_over_D"]:.2f} D up, '
             f'{su["hover_clearance_over_dish_height"]["here_mm"]:.1f} mm over the fins), waits, then lowers it at '
             'half the videos\' last-descent speed (a quarter when run at half speed).</li>'
             f'<li>It is slower: {pp["carry_s"]:.1f} s from lift to set-down at the plan\'s full speed, '
             f'{sp["carry_s"]:.1f} s at the default half speed. The V2D people took '
             f'{min(V[e]["carry_s"] for e in V):.1f}–{max(V[e]["carry_s"] for e in V):.2f} s, the real plate '
             f'{hd["carry_s"]:.1f} s.</li></ul>')
    h.append(fig(withleg(charts.plate_chart(EXP), [
        (1, 'V2D videos: pot (ep 27) and cups (ep 12, 13), the skill\'s source'),
        (2, 'real plate, HD-EPIC (dashed: not measured)'), (3, f'robot plan, seed {EXP["seed"]} (brim grasp)')]),
        'Figure #. Height of the dish\'s centre above where it finally stands in the rack, in dish heights D (pot '
        f'13.1 cm, cups 16.7 cm, the HD-EPIC plate {hd["diameter_m"] * 100:.1f} cm, the simulated plate '
        f'{Dp * 100:.1f} cm). HD-EPIC: the dots are the {len(hd["points"])} frames where the plate\'s whole outline '
        'is in view; the bracket is the range over the slot, from the palm. V2D lines: 21 samples per carry, so their '
        'drawn peaks can sit a little under the labelled ones. Shaded: the robot\'s segments. Hover for each '
        'curve\'s value.'))
    h.append('<h3>The numbers side by side</h3>')
    f2 = lambda x: f'{x:.2f}'
    rows = [
        ('Dish height D', [f'{V[e]["dish_height_m"] * 100:.1f} cm' for e in V], '–',
         f'{hd["diameter_m"] * 100:.1f} cm', f'{Dp * 100:.1f} cm'),
        ('Lift to set-down', [f'{V[e]["carry_s"]:.2f} s' for e in V], '–', f'{hd["carry_s"]:.1f} s',
         f'{pp["carry_s"]:.1f} s (run: {sp["carry_s"]:.1f} s)'),
        ('Highest, above the rest', [f2(pk(e)) + ' D' for e in V], 'not kept',
         f'{hd["peak_centre_above_rest_over_D"]:.2f} D', f'{pp["peak_over_D"]:.2f} D'),
        ('Over the spot, above the rest', [f'{V[e]["hover_above_rest_m"] / V[e]["dish_height_m"]:.2f} D'
                                           if V[e]['hover_above_rest_m'] > 0.03 else '– (not separable)' for e in V],
         '–', f'{hd["hover_over_D"][0]:.2f}–{hd["hover_over_D"][1]:.2f} D', f'{pp["hover_over_D"]:.2f} D'),
        ('90 % turned, share of the carry', [f'{V[e]["turn_window_over_carry"][1] * 100:.0f} %' for e in V],
         f'{pm["turn_end_over_carry"] * 100:.0f} % (not read)', 'not measured', f'{pp["turn_done_share"] * 100:.0f} %'),
        ('Last descent', [f'{V[e]["final_descent_speed_mps"]:.3f} m/s' if V[e]['hover_above_rest_m'] > 0.03
                          else '–' for e in V], f'{pm["final_descent_speed_mps"]} m/s',
         f'{hd["final_descent_speed_mps"]["low"]:.2f}–{hd["final_descent_speed_mps"]["high"]:.2f} m/s',
         f'{su["final_descent_speed_mps"]["plan_mps"]:.4f} m/s (run: {su["final_descent_speed_mps"]["run_mps"]:.4f})'),
        ('Wait before letting go', [f'{V[e]["release_wait_s"]:.2f} s' for e in V], f'{pm["release_wait_s"]} s',
         f'{hd["release_wait_s"]["low"]}–{hd["release_wait_s"]["high"]} s',
         f'{su["release_wait_s"]["plan_s"]} s (run: {su["release_wait_s"]["run_s"]} s)'),
    ]
    h.append('<div class="tw"><table><thead><tr><th></th>' + ''.join(f'<th>V2D ep {e}, {V[e]["dish"].split("_")[1]}</th>'
                                                                     for e in V)
             + '<th>Skill file (median)</th><th>Real plate, HD-EPIC</th><th>Robot plan (run at half speed)</th></tr></thead><tbody>')
    for name, vv, skc, hdc, rbc in rows:
        h.append(f'<tr><td><b>{name}</b></td>' + ''.join(f'<td>{x}</td>' for x in vv)
                 + f'<td>{skc}</td><td>{hdc}</td><td>{rbc}</td></tr>')
    h.append('</tbody></table></div>')
    h.append(f'<p class="muted" style="font-size:14px">"Run" is the simulated execution at the default half speed. '
             'Episode 13\'s cup was lowered beside its spot, then shifted and re-seated, so its last descent is not '
             'separable; the extractor leaves it out of the descent numbers. HD-EPIC numbers are bracketed where the '
             'hand covers the plate.</p>')
    h.append('<h3>What the planner does with each number</h3>')
    cc = su['clearance_at_enter_over_dish_height']
    h.append('<div class="tw"><table><thead><tr><th>Skill number</th><th>Becomes (<code>plateplan.py</code>)</th>'
             f'<th>In this run ({Dp * 100:.1f} cm plate)</th></tr></thead><tbody>')
    for a, b, c in [
        (f'clearance at entry {pm["clearance_at_enter_over_dish_height"]} D', 'carry height: the plate\'s lowest '
         'point this far over the rack\'s top (35, 20 or 12 mm if out of reach)',
         f'{pm["clearance_at_enter_over_dish_height"]} × {Dp * 1000:.0f} = {cc["here_mm"]} mm over a plate already '
         f'standing in the rack ({pp["rack_top_over_floor_mm"]} mm over the floor); within reach'),
        (f'hover {pm["hover_clearance_over_dish_height"]} D', 'stop with the plate\'s lowest point this far over the '
         'fins (at least 8 mm), wait 0.5 s', f'{su["hover_clearance_over_dish_height"]["here_mm"]:.1f} mm'),
        (f'last descent {pm["final_descent_speed_mps"]} m/s', 'insert speed, halved in the plan',
         f'{su["final_descent_speed_mps"]["plan_mps"] * 100:.2f} cm/s; '
         f'{su["final_descent_speed_mps"]["run_mps"] * 100:.2f} cm/s at half speed'),
        (f'wait {pm["release_wait_s"]} s', 'wait in the slot before opening, doubled',
         f'{su["release_wait_s"]["plan_s"]} s; {su["release_wait_s"]["run_s"]} s at half speed'),
        ('peak clearance, turn window and turn done, last 5 cm, peak speed', 'recorded, read by neither plate '
         'planner', 'the plan turns the plate during the lift and keeps the carry flat'),
    ]:
        h.append(f'<tr><td><b>{a}</b></td><td>{b}</td><td>{c}</td></tr>')
    h.append('</tbody></table></div>')
    # commands at four moments
    tset = pp['segment_t']['turn_up'][0] + pp['carry_s']
    t_set_run = next(s_['t0'] for s_ in pe['segments'] if s_['name'] == 'insert') + 2 * (tset - pp['segment_t']['insert'][0])
    seg_end = lambda n: next(s_['i1'] for s_ in pe['segments'] if s_['name'] == n) - 1
    pick = [(0, 'first command'), (seg_end('grasp'), 'brim held'), (seg_end('carry'), 'above the slot'),
            (next(i for i, r in enumerate(EXPR) if float(r['t_s']) >= t_set_run), 'set down'), (len(EXPR) - 1, 'last command')]
    J6 = ['shoulder_pan.pos', 'shoulder_lift.pos', 'elbow_flex.pos', 'wrist_flex.pos', 'wrist_roll.pos', 'gripper.pos']
    h.append(f'<p>The executor sends {pe["n_commands"]:,} LeRobot action dicts over '
             f'{float(EXPR[-1]["t_s"]):.1f} s, five of them here. This simulated rig hides its own calibration: its '
             'gripper reads about 100 closed and 65 open. The program closes fully on the brim, which tells a brim '
             'from nothing, then eases to 91.6 to hold it.</p>')
    h.append('<div class="tw"><table class="num"><thead><tr><th>Time s</th><th>Moment</th>'
             + ''.join(f'<th>{kk.replace(".pos", "")}</th>' for kk in J6) + '</tr></thead><tbody>')
    for i, lab in pick:
        r = EXPR[i]
        h.append(f'<tr><td>{float(r["t_s"]):.2f}</td><td>{lab}</td>'
                 + ''.join(f'<td>{float(r[kk]):.2f}</td>' for kk in J6) + '</tr>')
    h.append('</tbody></table></div>')
    h.append(f'<p><b>Result.</b> {M} In the simulated run the plate stands in the free slot, leaning '
             f'{pres["lean_deg"]:.0f}°, its edge on the floor. The simulated plate stayed a median '
             f'{sp["median_diff_from_plan_mm"]:.0f} mm from its planned height over the carry. The largest gap, '
             f'{sp["max_diff_from_plan_mm"]:.0f} mm, is on the steep turn-up: there the plate ran about '
             f'{abs(sp["best_shift_s"]):.1f} s ahead of the plan (allowing for that, the largest gap is '
             f'{sp["max_diff_at_best_shift_mm"]:.0f} mm). The kit\'s own 100-scene run of this program placed 90 of 100 '
             '(section 6).</p>')
    h.append('<p><b>On the real arm</b> (13 Dec) the plate ran with the other plate planner, the side pinch '
             '(<code>sideplan.py</code>, for a rack whose dividers point at the robot). It reads only the last descent '
             'and the wait from the same skill file; its carry height is a fixed 32 mm over the rack. It lifted the '
             'plate 4 of 4 times. Two plates stayed in the slot, leaning on the next divider, and two fell flat after '
             'being let go above the slot floor; none stood upright. Those runs, as run, are charted in Appendix C.</p>')
    h.append('<p><b>What the real plate changed: nothing yet.</b> No program number was changed; '
             '<code>skill_rack.json</code> stays at version 1. The HD-EPIC plate agrees with the skill on the wait '
             f'({hd["release_wait_s"]["low"]}–{hd["release_wait_s"]["high"]} s against {pm["release_wait_s"]} s) and '
             f'its bracket for the last descent ({hd["final_descent_speed_mps"]["low"]:.2f}–'
             f'{hd["final_descent_speed_mps"]["high"]:.2f} m/s) contains the skill\'s {pm["final_descent_speed_mps"]} '
             'm/s. It differs on '
             'height and speed: this person carried the plate lower and 3–6 times faster than the V2D pot and cups. '
             'One plate from one person is not enough to change a skill. That video also gave neither the rack\'s '
             'top (its points merge with the other plates) nor the turn (the plate\'s orientation was not '
             'estimated).</p>')
    h.append('<p class="muted" style="font-size:14px">Reproduce: in so101-viz <code>v2d_demo/</code>, '
             '<code>python3 extract_rack.py --meshes &lt;v2d-track3&gt;/meshes/library_v2</code>; then, from this '
             'repository, <code>MUJOCO_GL=egl python docs/audit-2026-12-15/appendix/make_plate_example.py --v2d-demo '
             '&lt;so101-viz&gt;/v2d_demo</code>. It writes <code>data/example_plate.json</code> and '
             '<code>data/example_plate_stream.csv</code>. The HD-EPIC numbers are from '
             '<code>v2d_demo/hdepic/results/plate1_*_v1.json</code>; the video itself is not in git.</p>')

    # ---- appendix C: review of 18 Dec
    sn = RV['snap']
    sb = [r for r in sn['seeds'] if r['mode'] == 'base']
    sf = [r for r in sn['seeds'] if r['mode'] == 'fix']
    snapped = [r for r in sb if r['approach_max_speed_change_deg_s'] > 30]
    J = sn['seed1_join']
    RR = {r['run']: r for r in RV['real']}
    rng = lambda v, f='{:.0f}': f.format(min(v)) + '–' + f.format(max(v))
    pe_d = max(abs(a['place_err_mm'] - c['place_err_mm']) for a, c in zip(sb, sf))
    pl_w = [r['worst_speed_change_deg_s'] for r in sn['plate_seeds']]
    h.append('<h2 id="appendix-c">Appendix C. Review of 18 Dec: the joins, the end of the carry, the real plate</h2>')
    h.append('<p>On 18 Dec Roman went through this page in a call. He asked about two charts, Figures 15 and 17, and '
             'proposed a different way to represent motion. This appendix answers with measurements. It ran on CPU in '
             f'a cloud session ({sn["wall_s"] / 60:.0f} min, $0) on so101-viz commit <code>86b9dcc</code>. No kit file '
             'was changed.</p>')
    h.append('<h3>C.1 The steps in Figure 15</h3>')
    h.append('<p>Most of what looks sharp in Figure 15 is planned: short, fast moves between stops, on a 36 s axis. '
             'Examples are the descent onto the cup and the set-down. Two consecutive commands never differ by more '
             'than 1.5° in any joint. But Roman\'s suspicion that the pieces do not click together is right at one '
             'join.</p>')
    h.append(f'<p>{M} A joint move brings the hand above the cup; a straight move then takes it down. At that join, '
             f'in {len(snapped)} of 12 seeds, two joints step {rng([r["approach_max_speed_change_deg_s"] / 100 for r in snapped], "{:.1f}")}° '
             'in a single 10 ms plan sample, starting from rest. In seed 1 the hand moves 1.85 mm. The cause: the joint '
             'move ends at an IK solution that trades up to 2 mm of position for orientation on this 5-joint arm. The '
             'straight move starts from where the hand actually is, not from the point that solution aimed at, so its '
             'first IK step redoes that trade in one tick. The planner already avoids the same jump after its tracked '
             'moves (<code>start_point</code>), but not after a joint move.</p>')
    h.append(fig(withleg(charts.snap_chart(RV), [
        (1, 'as committed'), (2, 'with the fix: start from the point the joint move was solved for')]),
        'Figure #. The fastest arm joint\'s speed around the join, seed 1, in the 100 Hz plan. The shaded part is the '
        'joint move. The spike is one sample wide. Hover for the values.'))
    h.append('<div class="tw"><table class="num"><thead><tr><th>Seed</th>'
             + ''.join(f'<th>{r["seed"]}</th>' for r in sb) + '</tr></thead><tbody>'
             '<tr><td>Largest one-sample speed change in the approach, as committed (°/s)</td>'
             + ''.join(f'<td>{r["approach_max_speed_change_deg_s"]:.0f}</td>' for r in sb) + '</tr>'
             '<tr><td>The same, with the fix (°/s)</td>'
             + ''.join(f'<td>{r["approach_max_speed_change_deg_s"]:.0f}</td>' for r in sf) + '</tr>'
             '<tr><td>Placement error, as committed / with the fix (mm)</td>'
             + ''.join(f'<td>{a["place_err_mm"]:.1f} / {c["place_err_mm"]:.1f}</td>' for a, c in zip(sb, sf))
             + '</tr></tbody></table></div>')
    h.append(f'<p><b>The fix, tested in simulation.</b> {M} With the fix, after a joint move to an IK solution, the '
             'planner remembers the point that solution was aimed at, and the next straight move starts from there. '
             'For this test it was applied as a patch at run time. Over the same 12 seeds, the largest one-sample speed change in the '
             f'approach falls from {rng([r["approach_max_speed_change_deg_s"] for r in snapped])} °/s to '
             f'{rng([r["approach_max_speed_change_deg_s"] for r in sf])} °/s. All 12 still place the cup, and placement '
             f'moves by at most {pe_d:.1f} mm. The remaining changes, up to 27 °/s, were not traced. The brim-grasp plate '
             f'plans have no such snap: their worst is {rng(pl_w, "{:.1f}")} °/s (seeds 23000–23005). The fix is not '
             'committed in so101-viz yet, and the kit\'s 100-scene test should be re-run when it is.</p>')
    h.append('<p>Low-pass filtering the commands, as suggested in the call, would also hide the snap. But it delays '
             'every move and blurs the timing at contact and near obstacles. Fixing the join is better. A filter '
             'remains a reasonable last guard in the executor.</p>')

    h.append('<h3>C.2 The end of the carry (Figure 17) and the real plate runs</h3>')
    h.append('<p>Roman read Figure 17 as the robot leaving motion pending at the end, where people spread it out. In '
             'the simulated brim grasp the turn is done early (90 % by 15 % of the carry). What is left for the end is '
             'planned: a stop above the slot, a wait, and a slow insert. The real side-pinch runs of 13 Dec, exported '
             'since Appendix B was written, show the same thing more strongly. They hold the plate flat over the '
             f'rack from about 40 % of the carry ({rng([RR[k]["hover_D"] for k in RR], "{:.2f}")} D above its final rest '
             'while hovering) and do all the lowering in the last 15 %.</p>')
    h.append(fig(withleg(charts.real_plate_chart(RV, EXP), [
        (1, 'real arm, runs 7 and 8: stayed in the slot, leaning'), (2, 'real arm, runs 5 and 6: fell flat'),
        (3, 'simulated brim-grasp plan (Figure 17)')]),
        'Figure #. Height of the plate\'s centre above where it ends up in the slot, in plate diameters D (10.3 cm '
        'real, 11.8 cm simulated), as run on 13 Dec. It is the forward kinematics of the measured joints, with the '
        'plate held as the kit models it, logged at 6 Hz. The operator\'s pause above the slot is removed. Shaded: '
        'run 8\'s segments; the other runs\' boundaries differ by at most 6 % of the carry. Below zero, the plate lies flat on the table '
        'before it is turned up.'))
    grip = {5: 'pinch 10 mm under the rim', 6: 'same, grasp tilted 35°', 7: 'pinch 13 mm under the rim, set deeper',
            8: 'same as run 7'}
    h.append('<div class="tw"><table class="num"><thead><tr><th>Run</th><th>Grip</th><th>Peak (D)</th>'
             '<th>90 % turned at</th><th>Hover (D)</th><th>Operator pause</th><th>Lift to set-down</th>'
             '<th>Plate\'s lowest point vs slot floor at release</th><th>After release</th></tr></thead><tbody>')
    after = {5: 'tipped over about 3 s later', 6: 'fell flat 0.5 s later', 7: 'stayed, leaning', 8: 'stayed, leaning'}
    for k in (5, 6, 7, 8):
        r = RR[k]
        h.append(f'<tr><td>{k}</td><td>{grip[k]}</td><td>{r["peak_D"]:.2f}</td><td>{r["turned_90_share"] * 100:.0f} %</td>'
                 f'<td>{r["hover_D"]:.2f}</td><td>{r["pause_s"]:.1f} s</td><td>{r["carry_s"]:.1f} s</td>'
                 f'<td>{r["release_lowest_minus_floor_mm"]:+.1f} mm'.replace('-', '−') + f'</td><td>{after[k]}</td></tr>')
    h.append('</tbody></table></div>')
    h.append(f'<p class="muted" style="font-size:14px">Times are at the default half speed. Runs 1–3 (brim grasp) '
             'missed the grasp. In run 4 the pinch held, but a wrong grip threshold let go. Release height is the '
             'kit\'s model of the plate in the hand against the rack file\'s floor guess. Source: the export on so101-viz branch '
             '<code>claude/plate-real-export-2026-12-15</code> (<code>numbers.csv</code>, <code>events.csv</code>, '
             'films).</p>')
    h.append(f'<p>{M} <b>The outcome was decided by the release height, not by the path.</b> In runs 5 and 6 the jaws '
             'opened with the plate about 7 mm above the slot floor, and it fell. In runs 7 and 8 it was lowered until its lowest point '
             'was 4 mm below the floor guess, and it stayed in the slot, leaning on the next divider. <b>Correction:</b> '
             'earlier versions of this page said "seated 0 of 4". By the films, 2 of 4 stayed in the slot and none '
             'stood upright. Sections 1 and 6 now say so.</p>')
    tm = [v for r in RR.values() for s_, v in r['tracking_mm'].items() if s_ in ('grasp', 'turn_up', 'carry', 'hover', 'insert', 'release')]
    tf = [v for r in RR.values() for s_, v in r['tracking_mm'].items() if s_ in ('approach', 'return')]
    h.append(f'<p>{M} The arm followed its commands closely. Between grasp and release, the hand was a median '
             f'{rng([v["median"] for v in tm], "{:.1f}")} mm off per segment, at most {max(v["max"] for v in tm):.1f} mm. '
             f'Only in the fast approach and return moves did it trail by up to {max(v["max"] for v in tf):.0f} mm, '
             'which is servo lag. These are joint readings through the arm\'s model, so calibration error does not '
             'show here.</p>')
    h.append('<p><b>Spreading the motion, as Roman suggests</b> (a hypothesis). Start lowering during the carry, and '
             'blend the hover into the insert with the kit\'s <code>flow()</code>, which the plate plans do not use. '
             'The test: the plate simulator, 100 seeds, blended against the current plan, comparing success, time, '
             'plate lean and contact with the fins. The risks are the plate swinging at the slot and a diagonal '
             'descent clipping a fin. The release height above matters more and should be fixed first.</p>')

    h.append('<h3>C.3 Dynamical systems and the other ideas</h3>')
    h.append('<p>Roman proposed representing motions as dynamical systems, from Aude Billard\'s group at EPFL, and '
             'asked whether that is worth doing. Our reading of the sources, and the test that would decide each '
             'idea:</p>')
    h.append('<div class="tw"><table><thead><tr><th>Idea</th><th>What the sources show</th><th>Where it would fit '
             'here</th><th>Limits for us</th><th>Test that would decide</th></tr></thead><tbody>')
    for row in [
        ('Motions as dynamical systems (SEDS, LPV-DS)',
         'A motion learned from a few demonstrations as a time-invariant system that provably converges to its '
         'target from any start. It costs a few matrix products per tick, so CPU is enough. The same group used it to '
         'catch thrown objects.',
         'As the form of each library primitive (carry, hover, insert), in place of a few numbers and fixed curves. '
         'It re-targets on its own if the slot is re-detected mid-carry.',
         'It reacts only with live feedback, and our runs plan once, then play. Joins between primitives still need '
         'care (C.1). Grasping and seating need force, and the SO-101 reads only position and load. It converges '
         'precisely to a wrong target if perception or calibration is off, which is what failed on 13 Dec.',
         'Fit an LPV-DS to the V2D carry tracks and run it closed-loop in the kit\'s simulator against the current '
         'planner, on the same seeds, with start offsets and a slot moved mid-carry. Compare success, jerk and '
         'time.'),
        ('Nearest-neighbour action look-up',
         'VINN (2021): look-up on good visual features competes with trained policies. MCNN (2024) combines '
         'memory look-up with a network. The paper mentioned in the call was not identified.',
         'Choosing a skill and its numbers from our demonstrations, on CPU. The skill files already work like a '
         'look-up.',
         'It needs demonstrations close to the new scene. We have few per skill.',
         'Leave one V2D episode out, look it up from the others, and compare with the skill chosen by hand.'),
        ('Smoothing a learned policy\'s output',
         'Real-time chunking (Physical Intelligence, 2025): averaging overlapping action chunks gives smooth but '
         'poor actions; fixing the join between chunks works better.',
         'The same lesson as C.1, if a learned policy is added later.',
         'Our planner is not a chunked policy today.', '–'),
        ('Kalman filter for drift and wear',
         'Standard state estimation; we did not check it against a specific robotics paper.',
         'Tracking joint offsets and backlash between calibrations from where a camera sees the hand.',
         'It needs a camera view of the hand good to about 1 mm.',
         'Log the camera\'s hand position against forward kinematics over a session and fit offsets online. Does '
         'the hover error fall below 2 mm?'),
        ('Low-pass filter on the commands', '–', 'A last guard in the executor.',
         'It delays every move and blurs timing at contact.',
         'Filter the 30 Hz stream at a few Hz in simulation; measure placement and contact timing.'),
    ]:
        h.append('<tr>' + ''.join(f'<td>{"<b>" + x + "</b>" if i == 0 else x}</td>' for i, x in enumerate(row)) + '</tr>')
    h.append('</tbody></table></div>')
    h.append('<p class="muted" style="font-size:14px">Sources: Khansari-Zadeh and Billard, <a '
             'href="https://infoscience.epfl.ch/record/166322">Learning stable nonlinear dynamical systems with '
             'Gaussian mixture models</a>, IEEE T-RO 2011 (SEDS). Figueroa and Billard, <a '
             'href="https://proceedings.mlr.press/v87/figueroa18a.html">A physically-consistent Bayesian non-parametric '
             'mixture model for dynamical system learning</a>, CoRL 2018 (LPV-DS; code: <a '
             'href="https://github.com/nbfigueroa/phys-gmm">phys-gmm</a>). Kim, Shukla and Billard, <a '
             'href="https://infoscience.epfl.ch/record/198748">Catching objects in flight</a>, IEEE T-RO 2014. Pari et '
             'al., <a href="https://arxiv.org/abs/2112.01511">The surprising effectiveness of representation learning '
             'for visual imitation</a>, 2021 (VINN). Sridhar et al., <a '
             'href="https://www.seas.upenn.edu/~dineshj/publication/sridhar-2024-memoryconsistent/sridhar-2024-memoryconsistent.pdf">'
             'Memory-consistent neural networks for imitation learning</a>, 2024. Black, Galliker and Levine, <a '
             'href="https://arxiv.org/abs/2506.07339">Real-time execution of action chunking flow policies</a>, '
             '2025.</p>')
    h.append('<p class="muted" style="font-size:14px">Reproduce: from this repository, <code>MUJOCO_GL=egl python '
             'docs/audit-2026-12-15/appendix/make_review.py --v2d-demo &lt;so101-viz&gt;/v2d_demo --export '
             '&lt;so101-viz&gt;/v2d_demo/results/plate_real_2026-12-13 --out docs/audit-2026-12-15/data</code>, '
             'with the export branch checked out for the second path. It writes '
             '<code>data/review_2026_12_18.json</code>. Notes and smaller scripts: '
             '<code>docs/audit-2026-12-15/review-2026-12-18/</code>.</p>')

    h.append('<h2 id="sources">Sources</h2><p class="muted" style="font-size:14px">'
             'Contest: <code>aebatirel/v2d-track3</code>, branch <code>claude/charming-goldberg-glc1xi</code> '
             '(journey report of 6 Nov, sections 1–14; the upload timeline; STATUS of 27 Nov with the nine-hand '
             'showcase); briefing of 30 Oct on <code>main</code>; December notes on '
             '<code>claude/sharp-hawking-6an1uy</code>. SO-101: <code>aebatirel/so101-viz</code>, branches '
             '<code>claude/home-kit-2026-12-13</code> (<code>v2d_demo/README.md</code>, '
             '<code>v2d_demo/home/README.md</code>, <code>results/owner_arm_2026-12-08</code>, '
             '<code>results/2026-12-13_real_arm_run.md</code>, <code>results/2026-12-13_summary.md</code>, '
             '<code>results/servo_fit</code>; for the LeRobot links <code>home/rig.py</code>, <code>rawarm.py</code>, '
             '<code>simrig.py</code>, <code>test_lerobot.py</code>, <code>kitrun.py</code>, <code>auto.py</code>) and <code>claude/sharp-hawking-6an1uy</code> (<code>llm_test</code>, '
             '<code>results/*_home</code>, <code>results/rack</code>). Appendix A: so101-viz commit <code>86b9dcc</code> '
             '(<code>data/ep11_video_outputs.npz</code>, <code>demo_ep11.json</code>, <code>check_vs_mocap_ep11.json</code>, '
             '<code>extract_demo.py</code>, <code>sim/pick_place.py</code>, <code>sim/demo_motion.py</code>, '
             '<code>home/planner.py</code>, <code>executor.py</code>, <code>test_in_sim.py</code>, '
             '<code>simrig.py</code>), re-run with <code>docs/audit-2026-12-15/appendix/make_example.py</code>. Appendix B: the same commit (<code>data/ep27_*, ep12_*, ep13_*.npz</code>, <code>extract_rack.py</code>, <code>skill_rack.json</code>, <code>hdepic/</code>, <code>home/plateplan.py</code>, <code>sideplan.py</code>, <code>plate.py</code>, <code>plate_sim.py</code>), re-run with <code>appendix/make_plate_example.py</code>. Appendix C: the same commit and the branch <code>claude/plate-real-export-2026-12-15</code> (<code>7e407e1</code>, <code>v2d_demo/results/plate_real_2026-12-13/</code>), re-run with <code>appendix/make_review.py</code>. The Adeept arm is in no repository and is '
             'not covered. Page source: <code>docs/audit-2026-12-15/</code> in v2d-track3.</p>')
    h.append('<footer>Built 15 Dec 2026 from the repositories\' own records; Appendix C added 19 Dec. No new '
             'experiments were run for this page, apart from the re-runs in Appendices A and B and the simulated '
             'tests in Appendix C.</footer></main><div id="tip" role="tooltip"></div>')
    h.append(f'<script>{JS}</script></body></html>')
    return ''.join(h)


if __name__ == '__main__':
    page = build()
    out = os.path.join(HERE, 'index.html')
    open(out, 'w').write(page)
    print(f'wrote {out}: {len(page):,} bytes')
    for w in WARN:
        print('WARN', w)
