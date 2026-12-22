"""pen.py's real-arm path, end to end, with no hardware (in the style of the kit's test_lid_real.py): `pen.py
--check`, the dry run, cancelling, the full two-round session on sheet V and on sheet W, a missed holder, Ctrl-C in
the middle of round 1 followed by `--rest --execute`, and starting away from rest.

    python test_pen_real.py              # all scenarios (run from the kit's v2d_demo folder, or set V2D_DEMO)
    python test_pen_real.py full_v miss  # some of them

The real code runs from pen.main() down: argument parsing, the file checks, the arm lock, rawarm.RawArm over the
kit's fake Feetech bus (home/mockarm.py), the planner with the joint ranges from the servo calibration, the
executor, the grip checks and firm grip, the touch-off, the photo measurement, the round-2 re-plan, give-back and
the fold. Fake: the servos (they follow their goals; no gravity), the clock, the owner at the prompts, and what the
pen draws. The "real" arm is the model moved by a hidden offset (TRUE_SHIFT: x, y, z of the pen, metres), so the
touch-off and the corrections have something to find; the owner answers the touch-off from the true pen height,
and each photo is synth.photo() of the ink the true pen left (where its free tip would be below the paper).

The calibration is the owner's as committed in the kit (results/owner_arm_2026-12-08: joint_map.json,
rest_pose.json, the LeRobot servo calibration my_follower.json).

What it cannot tell: the real grip on the printed holder, the pen's slide and drag, the servos' errors (the
simulated sessions, pen.py --sim, cover those with the kit's fitted servo model), the real photo.
"""
import builtins
import contextlib
import glob
import io
import json
import os
import shutil
import sys
import tempfile
import time
import traceback

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pen_kin as K  # noqa: E402  (puts the kit on the path)
import pen_layout as PL  # noqa: E402
from home import mockarm  # noqa: E402

OWNER = os.path.join(K.KIT, 'results', 'owner_arm_2026-12-08')
TRUE_SHIFT = (0.0015, -0.0010, 0.012)      # the real pen vs the model: 1.5 mm in x, -1 mm in y, 12 mm higher


class World:
    """The fake arm, the owner and the calibration folder for one scenario."""

    def __init__(self, tmp, shift=TRUE_SHIFT, holder=True, start_at_rest=True):
        import pen
        from home import auto, kitrun, rawarm, rimgrasp
        from home.rig import JointMap, Kin
        self.tmp, self.shift, self.holder_fits = tmp, np.asarray(shift, float), holder
        self.calib = os.path.join(tmp, 'home_calib')
        os.makedirs(self.calib)
        for f in ('joint_map.json', 'camera.json', 'rest_pose.json'):
            shutil.copy(os.path.join(OWNER, 'calib', f), self.calib)
        caldir = os.path.join(tmp, 'lerobot_cal')
        os.makedirs(caldir)
        shutil.copy(os.path.join(OWNER, 'lerobot_calibration', 'my_follower.json'), caldir)
        cal_fmt = os.path.join(caldir, '{}.json')
        rawarm.CAL = rimgrasp.LEROBOT_CAL = kitrun.LEROBOT_CAL = cal_fmt
        pen.Clock = auto.Clock = mockarm.FakeClock
        self.port = os.path.join(tmp, 'tty.usbmodemFAKE')
        open(self.port, 'w').close()
        self.jm = jm = JointMap.load(os.path.join(self.calib, 'joint_map.json'))
        self.kin = kin = Kin()
        self.pk = K.PenKin(K.Holder(), rimgrasp.real_limits(jm, 'my_follower'))
        q_rest = np.array(json.load(open(os.path.join(self.calib, 'rest_pose.json')))['q'])
        if not start_at_rest:
            q_rest = q_rest + np.radians([0, 40, -40, 0, 0, 0])
        self.bus = mockarm.FakeBus({})
        mockarm.install(self.bus)
        conv = self.conv = rawarm.RawArm(self.port, 'my_follower')
        act = jm.to_action(q_rest)
        self.bus.__init__({conv.ids[m]: conv.to_ticks(m, act[m + '.pos']) for m in rawarm.MOTORS})
        pct = jm.to_action(np.r_[q_rest[:5], kin.q_for_gap(self.pk.h.jaw_gap)])['gripper.pos']
        self.holder_tick = conv.to_ticks('gripper', pct)
        self.holder = 'out'                  # out / in (between the jaws)
        self.strokes, self.cur = [], []
        self.photos = 0
        self.seen = {}
        self.bus.floor = self._pen               # called after every goal write: the pen draws (never blocks)

    # ---- the true pen
    def q_now(self):
        from home import rawarm
        act = {f'{m}.pos': self.conv.to_units(m, self.bus.reg[self.conv.ids[m]][56]) for m in rawarm.MOTORS}
        return self.jm.to_q(act)

    def true_pen(self, q):
        """(free tip height, mark on the paper) of the real pen at the model pose q."""
        tip, u = self.pk.fk(q[:K.N_ARM])
        tip = tip + self.shift
        z = float((tip + (self.pk.h.slack - K.PRELOAD) * u)[2])
        mark = tip + (K.Z_PAPER - tip[2]) / u[2] * u
        return z, mark[:2]

    def _pen(self, pos):
        if self.holder != 'in':
            return False
        act = {f'{m}.pos': self.conv.to_units(m, pos[self.conv.ids[m]]) for m in ('shoulder_pan', 'shoulder_lift',
                                                                                 'elbow_flex', 'wrist_flex',
                                                                                 'wrist_roll', 'gripper')}
        z, mark = self.true_pen(self.jm.to_q(act))
        if z <= 0:
            self.cur.append(PL.page_of(mark))
        elif self.cur:
            self.strokes.append(np.array(self.cur))
            self.cur = []
        return False

    def photo(self, sheet):
        if self.cur:
            self.strokes.append(np.array(self.cur))
            self.cur = []
        import synth
        self.photos += 1
        img, _ = synth.photo(sheet, [s for s in self.strokes if len(s) > 1], np.random.default_rng(self.photos))
        p = os.path.join(self.tmp, f'photo{self.photos}.jpg')
        cv2.imwrite(p, img, [cv2.IMWRITE_JPEG_QUALITY, 92])
        return p

    # ---- the owner at the prompts
    def owner(self, overrides=()):
        """An input() that answers like the owner; overrides: [(text in the prompt, answer or exception)], each used
        once, checked first."""
        over = list(overrides)
        prompts = []

        def answer(prompt=''):
            prompts.append(prompt)
            for k, (key, a) in enumerate(over):
                if key in prompt:
                    over.pop(k)
                    if callable(a) and not (isinstance(a, type) and issubclass(a, BaseException)):
                        a = a(prompt)
                    if isinstance(a, type) and issubclass(a, BaseException):
                        raise a
                    return a
            if prompt.strip().startswith('Start:') or 'The arm will move' in prompt:
                return 'yes'
            if 'Put the holder in' in prompt:
                if self.holder_fits:
                    self.holder = 'in'
                    self.bus.jaw_stop_tick = self.holder_tick
                return ''
            if 'Let go of it' in prompt:
                self.seen['holding'] = dict(grip=self.bus.gripper_regs(), torque=self.torque())
                return ''
            if prompt.strip().startswith('[touch-off'):
                z, _ = self.true_pen(self.q_now())
                return 't' if z <= 0 else ''
            if 'Drag the photo' in prompt:
                return self.photo(self.sheet)
            if 'Hold the holder' in prompt:
                return ''
            if 'Take the holder out' in prompt:
                self.holder = 'out'
                self.bus.jaw_stop_tick = None
                return ''
            raise AssertionError(f'unexpected prompt: {prompt!r}')
        answer.prompts = prompts
        return answer

    def args(self, *extra):
        return ['pen', '--calib-dir', self.calib, '--port', self.port, *extra]

    def run(self, argv, overrides=(), sheet='V'):
        import pen
        self.sheet = sheet
        before = set(glob.glob(os.path.join(self.calib, 'runs', '*', 'run.json')))
        ask = self.owner(overrides)
        old_input, old_argv = builtins.input, sys.argv
        builtins.input, sys.argv = ask, argv
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                try:
                    code = pen.main()
                except SystemExit as e:
                    code = e.code
        finally:
            builtins.input, sys.argv = old_input, old_argv
        new = sorted(set(glob.glob(os.path.join(self.calib, 'runs', '*', 'run.json'))) - before)
        log = json.load(open(new[-1])) if new else None
        return code, out.getvalue(), log, ask.prompts

    def torque(self):
        return [self.bus.torque_on(i) for i in range(1, 7)]

    def at_rest(self):
        q_rest = np.array(json.load(open(os.path.join(self.calib, 'rest_pose.json')))['q'])
        return float(np.degrees(np.abs(self.q_now()[:5] - q_rest[:5]).max()))


def expect(cond, what):
    if not cond:
        raise AssertionError(what)


def sc_check(w):
    code, out, _, _ = w.run(w.args('--check'))
    expect(code == 0 and '[!!]' not in out, f'--check returned {code}:\n{out}')
    expect(not any(w.torque()) and w.bus.n_goal_writes == 0, '--check moved the arm')
    return out.strip().splitlines()[-1]


def sc_dry(w):
    code, out, log, _ = w.run(w.args('--sheet', 'W'))
    expect(log and log['result'] == 'dry_run' and code == 0, f'result {log and log.get("result")}:\n{out}')
    expect(not any(w.torque()) and w.bus.n_goal_writes == 0, 'the dry run moved or switched on a servo')
    expect(not log['plan']['problems'], log['plan']['problems'])
    return f'plan ok in {log["plan"]["s"]} s: rounds {[k for k in log["plan"] if k.startswith("items")]}'


def sc_cancel(w):
    for ans in ('no', KeyboardInterrupt, EOFError):
        code, out, log, _ = w.run(w.args('--sheet', 'V', '--execute'), [('Start:', ans)])
        expect(log['result'] == 'cancelled' and 'Traceback' not in out, f'{ans}: {log["result"]}\n{out}')
    expect(w.bus.n_goal_writes == 0 and not any(w.torque()), 'moved or left motors on after a cancel')
    return 'no / Ctrl-C / Ctrl-D: cancelled, no goal sent, motors off'


def full(w, sheet):
    code, out, log, prompts = w.run(w.args('--sheet', sheet, '--execute'), sheet=sheet)
    ex = log.get('execution', {})
    expect(log['result'] == 'done' and code == 0 and 'Traceback' not in out, f'result {log["result"]}:\n{out}')
    h = w.seen.get('holding')
    expect(h and all(h['torque']) and h['grip'][48] != mockarm.LEROBOT_GRIP[48], f'grip while holding: {h}')
    higher = [t['higher_mm'] for t in ex['touch_off']]
    expect(all(abs(x - 1000 * w.shift[2]) <= 1.5 for x in higher), f'touch-off found {higher} mm, true '
                                                                   f'{1000 * w.shift[2]:.0f}')
    r1, r2 = log['photo1'], log['photo2']
    expect(r1['corrections']['crosses_found'] == r1['corrections']['crosses_total'], r1['corrections'])
    cop = {k: v['median_abs_mm'] for k, v in r2['round2']['copies'].items()}
    expect(cop and all(v is not None and v < 0.25 for v in cop.values()), f'round-2 copies: {cop}')
    expect(r2['round2']['slip_ok'], f'slip check: {r2["round2"]["max_slip_mm"]}')
    expect(not any(w.torque()) and w.at_rest() < 1.0, f'end: torque {w.torque()}, {w.at_rest():.1f} deg from rest')
    expect(w.bus.gripper_regs() == mockarm.LEROBOT_GRIP, f'gripper registers left as {w.bus.gripper_regs()}')
    expect(w.holder == 'out', 'the holder was not taken out')
    run = os.path.dirname(log['photo1_path'])
    kept = [os.path.basename(f) for f in sorted(glob.glob(os.path.join(run, 'photo*')))]
    expect({'photo1.jpg', 'photo1_r1.json', 'photo2.jpg', 'photo2_r2.json'} <= set(kept), f'run folder: {kept}')
    n_touch = sum(p.strip().startswith('[touch-off') for p in prompts)
    return (f'done; touch-off {higher} mm (true {1000 * w.shift[2]:.0f}) in {n_touch} steps; round-1 lines '
            f'{ {k: v["median_abs_mm"] for k, v in r1["lines"].items()} if "lines" in r1 else "" }; copies {cop} mm; '
            f'slip {r2["round2"]["max_slip_mm"]} mm; back at rest, motors off')


def sc_full_v(w):
    return full(w, 'V')


def sc_full_w(w):
    return full(w, 'W')


def sc_later(w):
    """Round 1 alone, then round 2 in a second run from its saved measurement (the sheet left in place)."""
    code, out, log, _ = w.run(w.args('--sheet', 'V', '--execute', '--round', '1'))
    expect(log['result'] == 'done' and code == 0, f'round 1: {log["result"]}\n{out}')
    meas = os.path.join(os.path.dirname(log['photo1_path']), 'photo1_r1.json')
    expect(os.path.exists(meas) and not any(w.torque()) and w.at_rest() < 1.0, 'round 1 did not end at rest')
    w.strokes, w.cur = [s for s in w.strokes], []
    code, out, log, _ = w.run(w.args('--sheet', 'V', '--execute', '--round', '2', '--measured', meas))
    expect(log['result'] == 'done' and code == 0 and 'Traceback' not in out, f'round 2: {log["result"]}\n{out}')
    cop = {k: v['median_abs_mm'] for k, v in log['photo2']['round2']['copies'].items()}
    expect(cop and all(v is not None and v < 0.25 for v in cop.values()), f'round-2 copies: {cop}')
    return f'round 1, then round 2 from {os.path.basename(meas)}: copies {cop} mm, slip ' \
           f'{log["photo2"]["round2"]["max_slip_mm"]} mm'


def sc_miss(w):
    """The holder never gets between the jaws: they close on nothing twice; the arm holds at the tool pose; --rest
    folds it back."""
    code, out, log, _ = w.run(w.args('--sheet', 'V', '--execute'))
    expect(log['result'] == 'stopped_check' and 'not gripped at its width twice' in out, f'{log["result"]}\n{out}')
    expect('the holder is not gripped' in out and all(w.torque()), out)
    code, out, _, _ = w.run(w.args('--rest', '--execute'))
    expect(code == 0 and 'the jaws are empty' in out and 'motors off' in out, out)
    expect(not any(w.torque()) and w.at_rest() < 1.0, f'after --rest: {w.torque()}, {w.at_rest():.1f} deg')
    return 'nothing gripped twice: stopped at the tool pose; --rest folded back, motors off'


def sc_stop(w):
    """Ctrl-C 20 s into round 1 (the pen on the paper or between strokes): the arm holds there with the holder;
    --rest --execute lifts the pen along its axis, brings the holder to the tool pose, opens, folds back."""
    def arm_interrupt(prompt):
        w.bus.interrupt_after = 2000
        return 'yes'
    code, out, log, _ = w.run(w.args('--sheet', 'V', '--execute'), [('Draw round 1', arm_interrupt)])
    expect(log['result'] == 'stopped' and 'Traceback' not in out and '--rest --execute' in out, out)
    expect(all(w.torque()) and w.holder == 'in', f'after the stop: torque {w.torque()}, holder {w.holder}')
    z, _ = w.true_pen(w.q_now())
    n = w.bus.n_goal_writes
    code, out, log, _ = w.run(w.args('--sheet', 'V', '--execute'))          # a new run from here is refused
    expect(isinstance(code, str) and '--rest --execute' in code and w.bus.n_goal_writes == n, f'{code}\n{out}')
    code, out, _, _ = w.run(w.args('--check'))
    expect('[!!] the arm is at rest' in out, out)
    code, out, _, prompts = w.run(w.args('--rest', '--execute'))
    expect(code == 0 and 'the holder is taken to be in' in out and 'motors off' in out, out)
    expect(w.holder == 'out' and not any(w.torque()) and w.at_rest() < 1.0,
           f'after --rest: holder {w.holder}, torque {w.torque()}, {w.at_rest():.1f} deg from rest')
    return (f'stopped with the free tip at {1000 * z:+.1f} mm; a new run and --check refuse; --rest: pen up, holder '
            f'out, folded, motors off')


def sc_not_at_rest(w):
    code, out, log, _ = w.run(w.args('--sheet', 'V', '--execute'))
    expect(isinstance(code, str) and '--rest --execute' in code and w.bus.n_goal_writes == 0, code)
    return code


SCENARIOS = dict(check=(sc_check, {}), dry=(sc_dry, {}), cancel=(sc_cancel, {}), full_v=(sc_full_v, {}),
                 full_w=(sc_full_w, dict(shift=(-0.001, 0.0015, -0.004))), later=(sc_later, {}),
                 miss=(sc_miss, dict(holder=False)),
                 stop=(sc_stop, {}), notrest=(sc_not_at_rest, dict(start_at_rest=False)))


def main():
    names = sys.argv[1:] or list(SCENARIOS)
    fails = 0
    for name in names:
        fn, kw = SCENARIOS[name]
        tmp = tempfile.mkdtemp(prefix=f'pen_{name}_')
        t0 = time.time()
        try:
            w = World(tmp, **kw)
            msg = fn(w)
            print(f'PASS {name:8s} ({time.time() - t0:5.1f} s) {msg}', flush=True)
        except Exception:
            fails += 1
            print(f'FAIL {name:8s} ({time.time() - t0:5.1f} s)\n{traceback.format_exc()}', flush=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f'{len(names) - fails}/{len(names)} passed')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
