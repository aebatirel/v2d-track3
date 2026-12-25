"""Protocol v3 runner (PLAN.md): a VLM writes a task program on library v3 (lib3/API_v3.md), in so101-viz
llm_test/run_llm2.py's v2b loop (compact context; TEST on 3 practice scenes, SUBMIT on 20 development scenes; the
best submission scored once on 100 final scenes), with v3 seeds, v3 specs, the v3 static check and, for the video
conditions, frames of the demo video sent as images.

    python run_vlm.py count --model gemini/gemma-4-31b-it --task mug --cond video_sk
    python run_vlm.py dev   --model gemini/gemma-4-31b-it --task mug --cond text --rep 1
    python run_vlm.py final --run runs/text/gemini__gemma-4-31b-it/mug/rep1

Conditions: text (C1: the written spec + sk), video_sk (C2: goal-only spec + frames + sk without task_in_video),
video (C3: goal-only spec + frames, no sk); milestone 2 (PLAN.md): text (T) and video_goal (V: scene facts + frames,
no goal, no scoring rules, no sk; the feedback hides the judge: a failed scene reads 'did not end as in the
demonstration' unless the program itself returned the label, crashed or ran out of time). Everything is saved under runs/<cond>/<model>/<task>/rep<k>/: the prompt,
every request, raw response, program, check, trials and the feedback sent back. The model sees only the feedback
text: scorer result fields and a trace of its own program's logged events (diagnostics=False: no ground truth).

Milestone 4: condition text_v4 (task text, library v4: lib4/API_v4.md, specs4/common4.md); the held-out tasks
tower, drawer, sorter are task modules outside the kit (sealed/m4_tasks/<task>.py, run by run_trials4.py with
harness4.py; their texts are specs4/<task>.md; sk is empty). text_v32 on them is the v3.2 control.

Milestone 5 (PLAN.md): conditions text_v5 (library v5: lib5/API_v5.md, specs5/common5.md) and text_v4c (the v4
control: text_v4 unchanged, library v4 frozen at a72a16a8). Both run the pre-run check (precheck.py) against their
own library after the static check: a program that fails either is not run (it costs a reply, not a TEST or a
SUBMIT). The held-out tasks toybox, bridge (near) and stove, corner (far) are sealed/m5_tasks/<task>.py, run as the
milestone 4 ones; their texts are specs5/<task>.md; sk is empty.
"""
import argparse
import base64
import concurrent.futures
import fcntl
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.environ.get('V2D_DEMO', '/home/user/aebatirel/so101-home/v2d_demo')
sys.path[:0] = [f'{KIT}/llm_test', KIT]
import check_program                                   # noqa: E402
import precheck                                        # noqa: E402
import reply7                                                  # noqa: E402
from run_llm import MAX_TOKENS, TIME_LIMIT, WALL_LIMIT, _from_gemini, _program_frames, extract_code, slug  # noqa: E402
from run_llm2 import (GEMINI_GAP_S, MAX_REPLIES, MAX_SUBMITS, MAX_TESTS, N_DEV, N_FINAL, N_PRACTICE,  # noqa: E402
                      TRACE_LINES, budget_line, compact_messages, feedback_submit, feedback_test, history_line,
                      parse_action)
from actions2.watch import summary                     # noqa: E402

SEEDS = {'mug': dict(practice=93000, dev=93100, final=93200),      # PLAN.md; never used for anything else
         'pour': dict(practice=90000, dev=90100, final=90200),
         'lid': dict(practice=91000, dev=91100, final=91200),
         'slot': dict(practice=92000, dev=92100, final=92200),
         'rack': dict(practice=94000, dev=94100, final=94200),       # milestone 3, held out
         'tower': dict(practice=95000, dev=95100, final=95200),      # milestone 4, held out (sealed builder)
         'drawer': dict(practice=96000, dev=96100, final=96200),
         'sorter': dict(practice=97000, dev=97100, final=97200),
         'toybox': dict(practice=98000, dev=98100, final=98200),     # milestone 5, held out: near 1
         'bridge': dict(practice=99000, dev=99100, final=99200),     # near 2
         'stove': dict(practice=86000, dev=86100, final=86200),      # far 1
         'corner': dict(practice=87000, dev=87100, final=87200)}     # far 2
SEALED4 = os.path.abspath(f'{HERE}/../../../sealed/m4_tasks')
SEALED5 = os.path.abspath(f'{HERE}/../../../sealed/m5_tasks')
M4_TASKS = {'tower', 'drawer', 'sorter'}
M5_TASKS = {'toybox', 'bridge', 'stove', 'corner'}
SEALED8 = os.path.abspath(f'{HERE}/../../../sealed/m8_tasks')      # milestone 8; m8_tasks.json: {name: seed block}, written after the freeze
M8_TASKS = json.load(open(f'{HERE}/m8_tasks.json')) if os.path.exists(f'{HERE}/m8_tasks.json') else {}
SEEDS.update({t: dict(practice=b, dev=b + 100, final=b + 300) for t, b in M8_TASKS.items()})     # finals +300: PLAN.md, milestone 8
NEW_TASKS = M4_TASKS | M5_TASKS | set(M8_TASKS)                   # task modules outside the kit: run_trials4.py, sk = {}
SEALED_DIR = {**{t: SEALED4 for t in M4_TASKS}, **{t: SEALED5 for t in M5_TASKS}, **{t: SEALED8 for t in M8_TASKS}}
SPEC_DIR = {**{t: 'specs4' for t in M4_TASKS}, **{t: 'specs5' for t in M5_TASKS}, **{t: 'specs8' for t in M8_TASKS}}     # else specs3
COMMON_DIR = {'common.md': 'specs3', 'common_video_goal.md': 'specs3', 'common4.md': 'specs4', 'common5.md': 'specs5',
              'common6.md': 'specs6', 'common61.md': 'specs61', 'common5r.md': 'specs61'}
# condition: (task spec, sk mode, common part)
CONDS = {'text': ('{task}.md', 'full', 'common.md'), 'video_sk': ('{task}_video.md', 'no_task_name', 'common.md'),
         'video': ('{task}_video_only.md', None, 'common.md'),
         'video_goal': ('{task}_video_goal.md', None, 'common_video_goal.md'),
         'text_v32': ('{task}.md', 'full', 'common.md'),    # milestone 3: as text, on library v3.2
         'text_v4': ('{task}.md', 'full', 'common4.md'),    # milestone 4: as text, on library v4
         'text_v5': ('{task}.md', 'full', 'common5.md'),    # milestone 5: as text, on library v5
         'text_v4c': ('{task}.md', 'full', 'common4.md'),   # milestone 5: the v4 control (text_v4 + pre-run check)
         'text_v6': ('{task}.md', 'full', 'common6.md'),    # milestone 7: library v6, smooth robot, reply7's reading
         'text_v61': ('{task}.md', 'full', 'common61.md'),  # milestone 8: library v6.1, else as text_v6
         'text_v5r': ('{task}.md', 'full', 'common5r.md')}  # milestone 8, the control: library v5, else as text_v61
LIBS = {'text_v4': ('lib4', 'lib4/API_v4.md', 'API_v4.md'),   # (module, doc, its name); other conditions: v3
        'text_v5': ('lib5', 'lib5/API_v5.md', 'API_v5.md'),
        'text_v4c': ('lib4', 'lib4/API_v4.md', 'API_v4.md'),
        'text_v6': ('lib6', 'lib6/API_v6.md', 'API_v6.md'),
        'text_v61': ('lib61', 'lib61/API_v61.md', 'API_v61.md'),
        'text_v5r': ('lib5', 'lib5/API_v5.md', 'API_v5.md')}
PRECHECK = {'text_v5', 'text_v4c', 'text_v6', 'text_v61', 'text_v5r'}     # conditions that run the pre-run check against their library
SMOOTH = {'text_v6', 'text_v61', 'text_v5r'}                              # conditions on the smooth robot (run_trials6.py, every task through harness4)
READ7 = {'text_v6', 'text_v61', 'text_v5r'}                               # conditions whose replies reply7 reads: a misplaced ACTION line costs nothing
LIB_V3 = ('lib3', 'lib3/API_v3.md', 'API_v3.md')
HIDE_JUDGE = {'video_goal'}
FRAMES = {'mug': 'frames/ep11_cam_a', 'lid': 'frames/ep2_cam_a', 'pour': 'frames/ep21_cam_a',
          'slot': 'frames/ep24_cam_a'}
GEMINI = 'https://generativelanguage.googleapis.com/v1beta/models/{}:{}'
PY = sys.executable
BASE_MODULES = set(check_program.ALLOWED_MODULES)
check_program.ALLOWED_MODULES = BASE_MODULES | {'lib3'}


def use_lib(cond):
    """The static check allows the condition's library only (lib3, or lib4 under text_v4)."""
    check_program.ALLOWED_MODULES = BASE_MODULES | {LIBS.get(cond, LIB_V3)[0]}


def check3(src):
    return check_program.check(src, api='v2')          # v2 rules; the condition's library (and actions2) importable


def prompt(task, cond):
    spec_file, sk_mode, common_file = CONDS[cond]
    common = open(f'{HERE}/{COMMON_DIR[common_file]}/{common_file}').read()
    _, api_file, api_name = LIBS.get(cond, LIB_V3)
    api = open(f'{HERE}/{api_file}').read()
    spec = open(f'{HERE}/{SPEC_DIR.get(task, "specs3")}/{spec_file.format(task=task)}').read()
    user = f'{common}\n\n---\n\n# {api_name}\n\n{api}\n\n---\n\n{spec}\n\n---\n\n'
    if sk_mode:
        sk = {} if task in NEW_TASKS else json.load(open(f'{KIT}/skill_{task}.json'))['main']
        if sk_mode == 'no_task_name':
            sk = {k: v for k, v in sk.items() if k != 'task_in_video'}
        user += f'# `sk` for this task (JSON)\n\n```json\n{json.dumps(sk, separators=(",", ":"))}\n```\n\n'
    user += 'Write the program now.'
    frames = None
    if '[[FRAMES]]' in user:
        d = f'{HERE}/{FRAMES[task]}'
        meta = json.load(open(f'{d}/frames.json'))
        frames = [(f['t_s'], f'{d}/{f["file"]}') for f in meta['frames']]
    return [dict(role='user', content=user)], frames


def _parts(text, frames):
    if '[[FRAMES]]' not in text:
        return [dict(text=text)]
    a, b = text.split('[[FRAMES]]', 1)
    parts = [dict(text=a)]
    for t, path in frames:
        parts += [dict(text=f'Frame at t = {t:.2f} s:'),
                  dict(inline_data=dict(mime_type='image/jpeg', data=base64.b64encode(open(path, 'rb').read()).decode()))]
    return parts + [dict(text=b)]


def _body(messages, frames):
    return dict(contents=[dict(role='model' if m['role'] == 'assistant' else 'user', parts=_parts(m['content'], frames))
                          for m in messages], generationConfig=dict(maxOutputTokens=MAX_TOKENS))


def _post(model, method, body, timeout=900):
    if not model.startswith('gemini/'):
        raise SystemExit('only the gemini/ route is wired for images in this runner')
    req = urllib.request.Request(GEMINI.format(model.split('/', 1)[1], method), data=json.dumps(body).encode(),
                                 method='POST', headers={'x-goog-api-key': 'proxy-injected',
                                                         'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as f:
        return json.loads(f.read())


def call_model(model, messages, frames, log_path):
    """One model call, sent in its turn in the cross-run queue (queued_post, which also retries HTTP 429). Other
    errors: 6 attempts, each in a new turn, as before."""
    body = _body(messages, frames)
    tokens = sum(len(p.get('text', '')) for c in body['contents'] for p in c['parts']) / CHARS_PER_TOKEN
    for attempt in range(6):
        t0 = time.time()
        try:
            raw, t0 = queued_post(model, body, tokens)
            out = _from_gemini(raw, model)
            if not model.split('/', 1)[1].startswith('gemma'):
                out['usage'].update(cost=None, cost_note='not computed: check the provider bill')
            out['_wall_s'] = round(time.time() - t0, 1)
            json.dump(out, open(log_path, 'w'), indent=1)
            return out
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, RuntimeError, json.JSONDecodeError,
                ConnectionError, http.client.HTTPException) as e:    # a dropped connection: retry too
            detail = e.read().decode()[:500] if isinstance(e, urllib.error.HTTPError) else str(e)[:500]
            code = getattr(e, 'code', None)
            print(f'  model call failed (attempt {attempt + 1}): {code} {detail}', flush=True)
            if code in (400, 401, 402, 403, 404):
                raise SystemExit(f'model call refused: {code} {detail}')
            time.sleep(min(300, 15 * 2 ** attempt))
    raise SystemExit('model call failed 6 times')


TPM = 16000             # Gemma's input tokens per minute (the 429 message's quotaValue, 2026-12-24)
CHARS_PER_TOKEN = 2.8   # measured on this experiment's requests: 2.8 (compact) to 3.3 (first)
ADMIT_S = 12            # a refusal (429) comes back within about a second; no answer after this: admitted
MAX_429 = 12
MAX_REQUEST_CHARS = 63000   # the API admits a Gemma request on its characters / 4 against 16,000 per minute, so one
                        # above ~64,000 characters is always refused (probes/m5_quota_size.py, 2026-12-24)
RETRY_429_S = 30        # wait at least this long after a refusal, before the same request tries again


def fit_messages(build, feedback, lines):
    """The request, with its trace excerpts shortened (5 lines at a time) only when it would be above
    MAX_REQUEST_CHARS. `feedback(n)` is the feedback text with n trace lines. If 5 lines are still too many, the
    middle of the feedback is cut out and marked. Returns (messages, lines used, characters cut)."""
    size = lambda ms: sum(len(m['content']) for m in ms)
    for n in range(lines, 4, -5):
        msgs = build(feedback(n))
        if size(msgs) <= MAX_REQUEST_CHARS:
            return msgs, n, 0
    fb, mark = feedback(n), '\n[... part of the feedback was cut here: the request was too long ...]\n'
    cut = min(len(fb), size(msgs) - MAX_REQUEST_CHARS + len(mark))
    a = (len(fb) - cut) // 2
    return build(fb[:a] + mark + fb[a + cut:]), n, cut


def queued_post(model, body, tokens, gap=GEMINI_GAP_S):
    """Send one request in its turn; returns (the answer, its start time). The turn is a file lock shared by every
    run on this machine, because the input-token quota is per minute and per model. Starts are at least `gap` s
    apart, longer after a request bigger than the quota refills in `gap`.
    A request refused with 429 KEEPS its turn: it waits the server's retry delay and tries again before any other
    run may send. (Until 2026-12-24 a refused request went back into the queue; smaller requests of the other runs
    then used up the quota first, and a 23k-token request was refused 7 times in a row.)"""
    os.makedirs(f'{HERE}/runs', exist_ok=True)
    pool = concurrent.futures.ThreadPoolExecutor(1)
    with open(f'{HERE}/runs/.last_call_{slug(model)}', 'a+') as f:

        def stamp(t):
            f.seek(0)
            f.truncate()
            f.write(str(t))
            f.flush()

        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            f.seek(0)
            time.sleep(max(0.0, float(f.read().strip() or 0) + gap - time.time()))
            for n in range(1, MAX_429 + 2):
                t = time.time()
                fut = pool.submit(_post, model, 'generateContent', body)
                stamp(t + max(0.0, tokens * 60 / TPM - gap))
                concurrent.futures.wait([fut], timeout=ADMIT_S)
                err = fut.exception() if fut.done() else None
                if getattr(err, 'code', None) != 429:
                    break
                detail = err.read().decode()
                lim = re.search(r'"quotaId": "([^"]+)"', detail)
                sec = re.search(r'"retryDelay": "([0-9.]+)s"', detail)
                wait = max(float(sec.group(1)) if sec else 0.0, RETRY_429_S) + 2
                print(f'  model call refused (429, try {n}, ~{tokens:.0f} tokens): '
                      f'{lim.group(1) if lim else detail[:300]}; keeps its turn, again in {wait:.0f} s', flush=True)
                if n > MAX_429:
                    raise SystemExit(f'model call failed: 429 {n} times')
                time.sleep(wait)
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
    return fut.result(), t



def run_trials(task, program, seed0, n, out, cond=None):
    if cond in SMOOTH:
        path = f'{SEALED_DIR[task]}/{task}.py' if task in NEW_TASKS else f'kit:{task}'
        cmd = [PY, f'{HERE}/run_trials6.py', '--robot', 'smooth', '--task', path, '--program', os.path.abspath(program),
               '--n', str(n), '--seed0', str(seed0), '--workers', str(min(4, n)), '--out', out, '--api', 'v2',
               '--time_limit', str(TIME_LIMIT), '--wall_limit', str(WALL_LIMIT)]
        env = dict(os.environ, MUJOCO_GL='egl', PYTHONDONTWRITEBYTECODE='1')
        with open(out + '.log', 'w') as lf:
            p = subprocess.run(cmd, cwd=HERE, env=env, stdout=lf, stderr=subprocess.STDOUT,
                               timeout=n * WALL_LIMIT / min(4, n) + 600)
        res = [json.loads(l) for l in open(f'{out}/trials.jsonl')] if os.path.exists(f'{out}/trials.jsonl') else []
        return sorted(res, key=lambda x: x['seed']), p.returncode
    if task in NEW_TASKS:                              # outside the kit: harness4 via run_trials4 (same robot API)
        cmd = [PY, f'{HERE}/run_trials4.py', '--task', f'{SEALED_DIR[task]}/{task}.py', '--program', os.path.abspath(program),
               '--n', str(n), '--seed0', str(seed0), '--workers', str(min(4, n)), '--out', out, '--api', 'v2',
               '--time_limit', str(TIME_LIMIT), '--wall_limit', str(WALL_LIMIT)]
        env = dict(os.environ, MUJOCO_GL='egl', PYTHONDONTWRITEBYTECODE='1')
        with open(out + '.log', 'w') as lf:
            p = subprocess.run(cmd, cwd=HERE, env=env, stdout=lf, stderr=subprocess.STDOUT,
                               timeout=n * WALL_LIMIT / min(4, n) + 600)
        res = [json.loads(l) for l in open(f'{out}/trials.jsonl')] if os.path.exists(f'{out}/trials.jsonl') else []
        return sorted(res, key=lambda x: x['seed']), p.returncode
    cmd = [PY, '-m', 'sim.run_trials', '--task', f'{task}_lib', '--n', str(n), '--seed0', str(seed0), '--workers',
           str(min(4, n)), '--out', out, '--opt', f'program={json.dumps(os.path.abspath(program))}', 'strict=true',
           f'time_limit={TIME_LIMIT}', f'wall_limit={WALL_LIMIT}', 'diagnostics=false', 'api="v2"']
    env = dict(os.environ, MUJOCO_GL='egl', PYTHONPATH=f'{KIT}:{HERE}', PYTHONDONTWRITEBYTECODE='1')
    with open(out + '.log', 'w') as lf:
        p = subprocess.run(cmd, cwd=KIT, env=env, stdout=lf, stderr=subprocess.STDOUT,
                           timeout=n * WALL_LIMIT / min(4, n) + 600)
    res = [json.loads(l) for l in open(f'{out}/trials.jsonl')] if os.path.exists(f'{out}/trials.jsonl') else []
    return sorted(res, key=lambda x: x['seed']), p.returncode


WRAP = '''"""Runner's wrapper (condition video_goal): runs the model's program and logs what it returned, so that the
feedback can tell the program's own failure labels from the judge's. Logging changes nothing in the scene."""
import importlib.util

_spec = importlib.util.spec_from_file_location('model_program', {path!r})
_prog = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_prog)


def run(r, sk, **options):
    out = _prog.run(r, sk, **options)
    r.log('program_returned', label=None if out is None else str(out)[:40])
    return out
'''
OWN = {'crash', 'time_limit', 'wall_limit'}       # the program's own run, not the judge


def shown(r):
    """What a hidden-judge condition may say about a scene: None (success), the program's own label (returned,
    crash, time), or 'not as in the demonstration'."""
    if r['success']:
        return None
    if r['failure'] in OWN:
        return r['failure']
    ev = r.get('log', {}).get('events', [])
    ret = next((e for e in reversed(ev) if e.get('ev') == 'program_returned'), None)
    if ret is not None and ret.get('label') is not None:
        return f"your program returned '{ret['label']}'"
    return 'did not end as in the demonstration'


def _scene_v(r, label, max_lines):
    out = [f'\n{label}: ' + ('ENDED AS IN THE DEMONSTRATION' if r['success'] else shown(r))]
    tb = _program_frames(r.get('traceback'))
    if tb:
        out.append(f'Traceback:\n```\n{tb[-1500:]}\n```')
    if r.get('error') and r['failure'] in OWN:
        out.append(f"Error: {r['error'][:300]}")
    ev = [e for e in r.get('log', {}).get('events', []) if e.get('ev') != 'program_returned']
    out.append(f'Trace of your run ({len(ev)} logged events):\n```\n{summary(ev, max_lines=max_lines)}\n```')
    return out


def feedback_test_v(res, max_lines):
    k = sum(r['success'] for r in res)
    lines = [f'TEST on the {len(res)} practice scenes: {k}/{len(res)} ended as in the demonstration.']
    for i, r in enumerate(res):
        lines += _scene_v(r, f'Practice scene {i + 1}', max_lines)
    return '\n'.join(lines)


def feedback_submit_v(res, max_lines):
    n, k = len(res), sum(r['success'] for r in res)
    labels = {}
    for r in res:
        if not r['success']:
            labels[shown(r)] = labels.get(shown(r), 0) + 1
    lines = [f'SUBMIT on the {n} development scenes: {k}/{n} ended as in the demonstration.']
    if labels:
        lines.append('Others: ' + ', '.join(f'{c} x {l}' for l, c in sorted(labels.items(), key=lambda x: -x[1])))
    tbs = []
    for r in res:
        tb = _program_frames(r.get('traceback'))
        if tb and tb not in tbs:
            tbs.append(tb)
    for tb in tbs[:2]:
        lines.append(f'\nTraceback (one of the crashes):\n```\n{tb[-1500:]}\n```')
    fails = [r for r in res if not r['success'] and r['failure'] != 'crash']
    shown_, seen = [], set()
    for r in fails:
        if shown(r) not in seen:
            shown_.append(r)
            seen.add(shown(r))
    shown_ += [r for r in fails if r not in shown_]
    for r in shown_[:3]:
        lines += _scene_v(dict(r, traceback=None), f'Development scene {r["seed"]}', max_lines)
    return '\n'.join(lines)


def _rev(path):
    try:
        return subprocess.run(['git', '-C', path, 'rev-parse', '--short', 'HEAD'], capture_output=True,
                              text=True).stdout.strip()
    except OSError:
        return None


def count(a):
    """Input tokens of the first request and of a full-size compact request (the gate program and a SUBMIT
    feedback made from the gate's trials), with Gemini's countTokens (free)."""
    use_lib(a.cond)
    first, frames = prompt(a.task, a.cond)
    like = a.task if os.path.exists(f'{HERE}/programs3/{a.task}.py') else 'lid'   # held-out tasks: lid's sizes
    code = open(f'{HERE}/programs3/{like}.py').read()
    gate = next(g for g in (f'gate_{like}_dev', f'gate_{like}_dev_v31', f'gate_{like}_dev_v32') if os.path.exists(f'{HERE}/results/{g}'))
    res = [json.loads(l) for l in open(f'{HERE}/results/{gate}/trials.jsonl')]
    res[0] = dict(res[0], success=False, failure='dropped')      # so the feedback carries a failed scene's trace
    fbf = feedback_submit_v if a.cond in HIDE_JUDGE else feedback_submit
    fb = fbf(res, TRACE_LINES['compact']['submit']) + budget_line(3, 2, 6)
    hist = [f'- reply {k}: TEST 1/3 (unreachable 2)' for k in range(1, 6)]
    big = compact_messages(first, hist, code, 5, fb, 6)
    for name, msgs in (('first', first), ('compact', big)):
        n = _post(a.model, 'countTokens', dict(contents=_body(msgs, frames)['contents']))
        print(f'{a.cond} {name}: {n.get("totalTokens")} input tokens')


def dev(a):
    out = f'{HERE}/runs/{a.cond}/{slug(a.model)}/{a.task}/rep{a.rep}'
    nl = TRACE_LINES['compact']
    if os.path.exists(f'{out}/state.json'):
        raise SystemExit(f'{out} exists: runs are never overwritten')
    os.makedirs(out, exist_ok=True)
    use_lib(a.cond)
    first, frames = prompt(a.task, a.cond)
    hide = a.cond in HIDE_JUDGE

    def wrap(path):
        w = os.path.join(os.path.dirname(path), 'wrap_' + os.path.basename(path))
        open(w, 'w').write(WRAP.format(path=os.path.abspath(path)))
        return w

    history, last_code, last_code_reply, fb, fb_lines, lines = [], None, None, '', None, nl['test']
    sd = SEEDS[a.task]
    state = dict(model=a.model, task=a.task, cond=a.cond, rep=a.rep, protocol='v3 (v2b loop)',
                 seeds=dict(sd, n_practice=N_PRACTICE, n_dev=N_DEV), frames=frames and [f[1] for f in frames],
                 library=LIBS.get(a.cond, LIB_V3)[0], robot='smooth' if a.cond in SMOOTH else 'kit', replies=[], started=time.strftime('%Y-%m-%d %H:%M:%S'),
                 code_version=dict(repo=_rev(HERE), kit=_rev(KIT)))
    json.dump(first, open(f'{out}/prompt.json', 'w'), indent=1)
    tests = submits = 0
    for k in range(1, MAX_REPLIES + 1):
        print(f'[{a.model} {a.task} {a.cond} rep{a.rep}] reply {k}: calling the model', flush=True)
        msgs, used, cut = fit_messages(lambda t: compact_messages(first, history, last_code, last_code_reply, t, k),
                                       fb_lines or (lambda n: fb), lines)
        shortened = dict(trace_lines=used, of=lines, cut_chars=cut) if used < lines or cut else None
        if shortened:
            print(f'  request {k} was above {MAX_REQUEST_CHARS} characters: trace lines {lines} -> {used}, cut {cut}',
                  flush=True)
        json.dump(msgs, open(f'{out}/request_{k}.json', 'w'), indent=1)
        try:
            resp = call_model(a.model, msgs, frames, f'{out}/response_{k}.json')
        except SystemExit as e:
            state['stopped'] = f'reply {k}: {e}'
            print(f'  stopped: {e}', flush=True)
            break
        msg = resp['choices'][0]['message']
        text = msg.get('content') or ''
        finish = resp['choices'][0].get('finish_reason')
        usage = resp.get('usage', {})
        if a.cond in READ7:
            code, asked, read_notes = reply7.parse(text)
        else:
            code, asked, read_notes = extract_code(text), parse_action(text), []
        rep = dict(reply=k, usage=usage, finish=finish, wall_s=resp['_wall_s'], provider=resp.get('provider'),
                   action_asked=asked)
        if shortened:
            rep['request_shortened'] = shortened
        note, fb_lines, lines = ''.join(f'{x}\n' for x in read_notes), None, nl['test']
        if read_notes:
            rep['read_notes'] = read_notes
        if code is None and finish == 'length':
            fb = (f'Your reply was cut off at the output limit ({MAX_TOKENS} tokens; reasoning counts toward it) '
                  'before it contained a complete program. Reason more briefly and reply with the complete program '
                  'in one ```python block and an ACTION line.')
            rep.update(action=None, note='cut off at the output limit, no code')
        elif code is None:
            fb = 'Your reply had no ```python code block. Reply with the complete program in one ```python block.'
            rep.update(action=None, note='no code')
        else:
            path = f'{out}/program_{k}.py'
            open(path, 'w').write(code)
            last_code, last_code_reply = code, k
            v = check3(code)
            rep['violations'] = v
            pv = []
            if not v and a.cond in PRECHECK:
                try:
                    pv = precheck.check(code, LIBS[a.cond][0])
                except Exception as e:                  # the check must never be the failure
                    rep['precheck_error'] = f'{type(e).__name__}: {e}'[:300]
                rep['precheck'] = pv
            action = asked or ('TEST' if a.cond in READ7 and tests < MAX_TESTS else 'SUBMIT')
            if action == 'TEST' and tests >= MAX_TESTS:
                action, note = 'SUBMIT', note + 'No tests left, so this was run as a SUBMIT.\n'
            rep['action'] = action
            if a.cond in READ7:
                v, pv = reply7.explain(v), reply7.explain(pv)
            if v:
                fb = ('Your program was not run: it failed the static check.\n' +
                      '\n'.join(f'- {x}' for x in v) + '\n\nSend the complete corrected program.')
                rep.update(note='static check failed')
            elif pv:
                fb = ('Your program was not run: the pre-run check found calls that would fail (it reads the program '
                      'without running it; this cost a reply, not a test or a submission).\n' +
                      '\n'.join(f'- {x}' for x in pv) + '\n\nSend the complete corrected program.')
                rep.update(note='pre-run check failed')
            elif action == 'TEST':
                tests += 1
                res, rc = run_trials(a.task, wrap(path) if hide else path, sd['practice'], N_PRACTICE,
                                     f'{out}/test_{k}', a.cond)
                rep.update(success=sum(r['success'] for r in res), n=len(res), returncode=rc,
                           failures=[r['failure'] for r in res])
                if hide:
                    rep['shown'] = [shown(r) for r in res]
                make = feedback_test_v if hide else feedback_test
                fb_lines, lines = (lambda n, res=res, make=make: make(res, n)), nl['test']
                fb = fb_lines(lines)
            else:
                submits += 1
                res, rc = run_trials(a.task, wrap(path) if hide else path, sd['dev'], N_DEV, f'{out}/dev_{k}', a.cond)
                ok = sum(r['success'] for r in res)
                rep.update(success=ok, n=len(res), returncode=rc,
                           failures={l: sum(r['failure'] == l for r in res if not r['success'])
                                     for l in {r['failure'] for r in res if not r['success']}})
                if hide:
                    rep['shown'] = {l: sum(shown(r) == l for r in res if not r['success'])
                                    for l in {shown(r) for r in res if not r['success']}}
                make = feedback_submit_v if hide else feedback_submit
                fb_lines = lambda n, res=res, make=make, note=note: note + make(res, n)        # noqa: E731
                lines = nl['submit']
                fb = fb_lines(lines)
                note = ''
        tail = budget_line(tests, submits, k)
        if fb_lines:
            fb_lines = lambda n, make=fb_lines, note=note, tail=tail: note + make(n) + tail     # noqa: E731
        fb = note + fb + tail
        open(f'{out}/feedback_{k}.txt', 'w').write(fb)
        state['replies'].append(rep)
        hrep = dict(rep, violations=rep['precheck']) if rep.get('precheck') else rep    # 'pre-run check failed'
        history.append(history_line(dict(hrep, failures=rep['shown']) if 'shown' in rep else hrep))
        state.update(tests=tests, submits=submits)
        json.dump(state, open(f'{out}/state.json', 'w'), indent=1)
        print(f'  reply {k}: {rep.get("action")} {rep.get("success")}/{rep.get("n", "-")}  tokens in '
              f'{usage.get("prompt_tokens")} out {usage.get("completion_tokens")}', flush=True)
        if (rep.get('action') == 'SUBMIT' and rep.get('success') == N_DEV) or submits >= MAX_SUBMITS:
            break
    scored = [r for r in state['replies'] if r.get('action') == 'SUBMIT' and r.get('success') is not None]
    best = max(scored, key=lambda r: (r['success'], r['reply'])) if scored else None
    state.update(best_reply=best and best['reply'], finished=time.strftime('%Y-%m-%d %H:%M:%S'),
                 tokens_in=sum((r['usage'] or {}).get('prompt_tokens') or 0 for r in state['replies']),
                 tokens_out=sum((r['usage'] or {}).get('completion_tokens') or 0 for r in state['replies']),
                 model_wall_s=round(sum(r.get('wall_s') or 0 for r in state['replies']), 1))
    json.dump(state, open(f'{out}/state.json', 'w'), indent=1)
    print(f'done: {tests} tests, {submits} submissions, best reply {state["best_reply"]}', flush=True)


def final(a):
    a.run = os.path.abspath(a.run)          # run_trials runs in the kit's folder: a relative --out lands there
    state = json.load(open(f'{a.run}/state.json'))
    if state.get('best_reply') is None:
        raise SystemExit('no submission was scored')
    if os.path.exists(f'{a.run}/final'):
        raise SystemExit('final already run: fresh seeds are scored once')
    prog = f'{a.run}/program_{state["best_reply"]}.py'
    res, rc = run_trials(state['task'], prog, SEEDS[state['task']]['final'], N_FINAL, f'{a.run}/final', state['cond'])
    k = sum(r['success'] for r in res)
    state['final'] = dict(success=k, n=len(res), returncode=rc, program=os.path.basename(prog),
                          failures={l: sum(r['failure'] == l for r in res if not r['success'])
                                    for l in {r['failure'] for r in res if not r['success']}})
    json.dump(state, open(f'{a.run}/state.json', 'w'), indent=1)
    print(f'final: {k}/{len(res)}', state['final']['failures'])


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('count', 'dev'):
        p = sub.add_parser(name)
        p.add_argument('--model', required=True)
        p.add_argument('--task', required=True, choices=sorted(SEEDS))
        p.add_argument('--cond', required=True, choices=sorted(CONDS))
        p.add_argument('--rep', type=int, default=1)
    f = sub.add_parser('final')
    f.add_argument('--run', required=True)
    a = ap.parse_args()
    {'count': count, 'dev': dev, 'final': final}[a.cmd](a)
