"""The diagrams of the audit page: two architectures (contest, latest) and three sub-step flows."""
from svgkit import Fig


def fig_contest():
    f = Fig('c', 1080, 980, 'Contest architecture, V2D Track 3, as of the final packs on 3 Nov 2026. Input video goes '
            'through perception (depth, frame-0 detection, FoundationPose tracking, track guard, visual odometry, '
            'hands), then the reference builder and the mesh lane, then two learners in NVIDIA FlashCHORD, then the '
            'official evaluator, a ground-truth-free choice and the packer to Kaggle. Ground truth is used only in the '
            'public development loop.')
    # bands
    f.band(8, 8, 212, 332, 'Input (kit)')
    f.band(232, 8, 840, 332, 'Perception: perc2 (one GPU + CPU, offline)')
    f.band(232, 352, 840, 204, 'Reference and meshes (CPU)')
    f.band(232, 568, 840, 140, 'Training (Vast GPU)', 'end')
    f.band(232, 720, 840, 128, 'Choice and submission', 'end')
    f.band(8, 860, 1064, 110, 'Public development loop: 20 episodes with mocap')
    f.band(8, 352, 212, 496, 'Key')

    # input
    f.box(24, 40, 180, 156, 'Stereo grey pair', ['cameras b and c', '7.5 cm baseline', '20.25 fps',
                                                  '~260 frames per episode'], 'x')
    f.box(24, 218, 180, 58, 'Colour camera a', ['used for the hands'], 'x')
    f.box(24, 292, 180, 36, 'Names, slot order', [], 'x')

    # perception row a
    f.box(256, 40, 150, 74, 'FoundationStereo', ['metric depth from the', 'stereo pair, half res.', '§GPU · 0.27 s/frame'],
          'n')
    f.box(446, 40, 206, 74, 'Frame-0 detector', ['SAM2 proposals × DINOv2', '3-D size gate, Hungarian match',
                                                 '§GPU · frame 0 only'], 'm')
    f.box(692, 40, 150, 74, 'FoundationPose', ['register, then track;', 'templates: our meshes',
                                               '§GPU · ~20 frames/s'], 'n')
    f.box(882, 40, 178, 74, 'Track guard + identity', ['below-table check, knob', 'rule; re-register or bridge',
                                                       '§CPU; re-register on GPU'], 'o')
    f.arrow([(406, 77), (443, 77)], 'depth', 424.5, 71, anchor='middle')
    f.arrow([(652, 77), (689, 77)], 'masks', 670.5, 71, anchor='middle')
    f.arrow([(842, 77), (879, 77)], 'poses', 860.5, 71, anchor='middle')
    # perception rows b, c
    f.box(256, 136, 330, 60, 'Visual odometry', ['SIFT keyframes + stereo PnP → head pose per frame',
                                                 '§CPU · OpenCV'], 'o')
    f.box(256, 218, 330, 58, 'Hands', ['MediaPipe on camera a; stereo lift; E2S retarget',
                                       '§CPU · ~50 s per episode'], 'm')
    # input arrows
    f.arrow([(204, 77), (253, 77)], 'frames', 229, 71, anchor='middle')
    f.arrow([(204, 166), (253, 166)], 'frames', 229, 160, anchor='middle')
    f.arrow([(204, 247), (253, 247)], 'colour', 229, 241, anchor='middle')
    # perception outputs
    f.arrow([(586, 166), (616, 166), (616, 381)], 'head poses', 622, 205)
    f.arrow([(586, 247), (596, 247), (596, 381)], 'hand joints', 590, 330, anchor='end')
    f.text(256, 298, 'All offline, after recording. Ep12 (181 frames, 8.9 s of', 'dvn')
    f.text(256, 312, 'video): 96 s on one RTX PRO 6000, ~11× slower than real time', 'dvn')
    f.arrow([(971, 114), (971, 318), (636, 318), (636, 381)], 'object 6-DoF tracks', 800, 312, anchor='middle')
    f.arrow([(880, 318), (880, 381)], 'tracks + depth', 886, 348)
    f.dot(880, 318)

    # reference and meshes
    f.box(256, 384, 400, 74, 'mkref: builds the reference', ['table plane (RANSAC); support fill, arc foot',
                                                             'fingertips snapped to object surfaces',
                                                             'grasp onset anchored to object motion'], 'o')
    f.pill(256, 478, 400, 'reference: object poses + hand targets per frame')
    f.arrow([(456, 458), (456, 475)])
    f.box(690, 384, 370, 74, 'Mesh lane', ['TSDF fusion along our tracks; lathe, primitives',
                                           'generated pools: SAM 3D, TRELLIS.2, Hunyuan3D',
                                           'best-of-N choice; also the tracking templates'], 'o')
    f.box(690, 478, 176, 62, 'Collision copy', ['CoACD hulls, then', 'carve slots and nests'], 'o')
    f.box(884, 478, 176, 62, 'Submitted mesh', ['CD-O board; the kit', 'registers it to the scan'], 'a')
    f.arrow([(778, 458), (778, 475)])
    f.arrow([(972, 458), (972, 475)])

    # training
    f.box(256, 598, 200, 74, 'Standard learner', ['FDR rewards: 128-point match', 'VOC inertia fix; njmax 1024',
                                                  '250M steps, 2 seeds'], 'o')
    f.text(466, 640, 'or', 'al', 'middle')
    f.box(476, 598, 200, 74, 'Grasp lock + fine-tune', ['CMA-ES grasp search', 'lock, then 40-70M steps',
                                                        'best on grippable objects'], 'o')
    f.box(760, 598, 300, 74, 'FlashCHORD (NVIDIA kit)', ['MuJoCo-Warp: 4,096 worlds, ~45k steps/s',
                                                         'two floating Sharpa hands; FlashSAC RL',
                                                         'training assist (VOC) annealed to 0'], 'n')
    f.arrow([(356, 502), (356, 595)])
    f.arrow([(576, 502), (576, 595)], 'target to follow', 362, 534)
    f.arrow([(800, 540), (800, 595)], 'collision hulls', 806, 562)
    f.arrow([(676, 635), (757, 635)], 'train in', 716.5, 629, anchor='middle', both=True)

    # choice and submission
    f.arrow([(576, 672), (576, 690), (356, 690)], head=False)
    f.dot(356, 690)
    f.arrow([(356, 672), (356, 749)], 'policies', 362, 714)
    f.box(256, 752, 200, 74, 'Official evaluator', ['1 world, no assist', 'repeat draws per policy'], 'n')
    f.box(500, 752, 250, 74, 'GT-free choice', ['sim_vs_ref: rollout vs our reference',
                                                'pre-registered rules; +0.02 bar',
                                                'learner and seed per episode'], 'o')
    f.box(804, 752, 124, 74, 'Packer', ['rollouts + meshes', 'no_oracle guard', 'one uploader'], 'o')
    f.box(948, 752, 112, 74, 'Kaggle', ['6 boards;', 'rank = sum of', 'board ranks'], 'x')
    f.arrow([(456, 789), (497, 789)], 'draws', 476.5, 783, anchor='middle')
    f.arrow([(750, 789), (801, 789)], 'chosen', 775.5, 783, anchor='middle')
    f.arrow([(928, 789), (945, 789)])

    # development loop
    f.box(24, 894, 230, 60, 'Ground truth', ['mocap poses + scans, public only', 'scoring reads it; inference never'],
          'g')
    f.box(300, 894, 240, 60, 'Score vs mocap', ['same pipeline on public episodes', 'kit scorer, registered AUC'], 'o')
    f.box(590, 894, 250, 60, 'Rules, frozen first', ['pre-registered pass/fail gates', 'never tuned on eval results'],
          'o')
    f.box(880, 894, 180, 60, 'Integrity guard', ['tools/no_oracle.py', 'blocks GT reads'], 'o')
    f.arrow([(254, 924), (297, 924)], dashed=True)
    f.arrow([(540, 924), (587, 924)])
    f.arrow([(715, 894), (715, 872), (625, 872), (625, 829)], 'frozen rules', 721, 887, dashed=True)

    # key
    ky = 384
    for kind, lab in [('o', 'our code'), ('m', 'open model, our rules'), ('n', 'open tool, as shipped'),
                      ('x', 'kit input or service'), ('g', 'ground truth'), ('a', 'artefact handed on')]:
        f.raw(f'<rect x="24" y="{ky}" width="30" height="18" rx="4" class="b b-{kind}"/>')
        if kind == 'm':
            f.raw(f'<rect x="25" y="{ky + 1}" width="5" height="16" rx="2" class="edge"/>')
        f.text(64, ky + 13, lab, 'bs')
        ky += 28
    f.arrow([(24, ky + 9), (54, ky + 9)])
    f.text(64, ky + 13, 'data flow', 'bs')
    ky += 28
    f.arrow([(24, ky + 9), (54, ky + 9)], dashed=True)
    f.text(64, ky + 13, 'scoring or rules only', 'bs')
    ky += 44
    f.text(24, ky, 'Where it runs', 'bt')
    for i, s in enumerate(['GPU (Vast RTX PRO 6000):', 'perception, training,', 'evaluation draws',
                           'CPU: references, most', 'meshes, choice, packing', 'H200: generated meshes']):
        f.text(24, ky + 20 + 15 * i + (8 if i >= 3 else 0) + (8 if i >= 5 else 0), s, 'bs')
    return f


def fig_latest():
    f = Fig('l', 1080, 618, 'Latest architecture, December 2026: a human video goes through the contest perception '
            'and an extractor into skill files. A simulation study in MuJoCo runs task programs on an action library '
            'with a harness that alone reads true poses. The home kit runs kitchen programs on the real SO-101 with '
            'one webcam: finders, planner, person, executor with touch sensing, and the same code on a simulated arm '
            'with a servo model fitted to the real arm.')
    f.band(8, 8, 1064, 184, 'From video to skill numbers (once per skill, offline; perception on a GPU)')
    f.box(24, 40, 160, 74, 'Human video (V2D)', ['head camera; ep. 11', 'cup into cup; 4 more', 'for other skills'],
          'x')
    f.box(244, 40, 210, 74, 'Contest perception', ['FoundationStereo + perc2', 'FoundationPose 6-DoF tracks',
                                                   'MediaPipe hands, 3-D lift'], 'm')
    f.box(514, 40, 236, 74, 'extract_demo / extract_skills', ['finds events: grasp, lift, set-down',
                                                              'numbers relative to the objects',
                                                              'same code for every skill'], 'o')
    f.box(810, 40, 250, 74, 'Skill files (JSON)', ['grasp at 1.07 H; lift rim + 0.227 H',
                                                   'lowering 2.1 s; release wait 0.45 s',
                                                   'pour tilt, lid lift, slot angle'], 'a')
    f.arrow([(184, 77), (241, 77)], 'frames', 212.5, 71, anchor='middle')
    f.arrow([(454, 77), (511, 77)])
    f.text(482.5, 71, 'tracks', 'al', 'middle')
    f.text(482.5, 92, '+ hands', 'al', 'middle')
    f.arrow([(750, 77), (807, 77)], 'numbers', 778.5, 71, anchor='middle')
    f.box(514, 132, 236, 46, 'Mocap check, after', ['lift peak 0.000 m off; distance +2 mm'], 'g')
    f.arrow([(632, 114), (632, 129)], dashed=True)

    f.band(8, 206, 496, 404, 'Simulation study (MuJoCo, CPU, $0)', 'end')
    f.band(516, 206, 556, 404, 'Home kit: real SO-101 + webcam (laptop CPU)')
    # skill numbers into both
    f.arrow([(850, 114), (850, 198), (134, 198), (134, 235)], 'skill numbers', 140, 222)
    f.arrow([(1000, 114), (1000, 235)], 'carry model, numbers', 994, 222, anchor='end')

    # simulation study
    f.box(24, 238, 220, 62, 'Task programs run(r, sk)', ['pick-place, conveyor, pour, lid,',
                                                         'slot, rack, mug; 152-172 lines'], 'o')
    f.box(284, 238, 204, 62, 'LLM program writer (test)', ['Gemma, Qwen, Nemotron', 'write run(r, sk) from API'],
          'x')
    f.arrow([(284, 269), (247, 269)], 'code', 265.5, 263, anchor='middle')
    f.box(24, 322, 220, 76, 'Action library v2', ['perceive, grasp, carry,', 'place, check, retry', '274 lines'], 'o')
    f.box(284, 322, 204, 76, 'Carry motion', ["Roman's FMM + DS + barrier", 'or learned from the video',
                                              'DLS IK + sag correction'], 'o')
    f.arrow([(134, 300), (134, 319)])
    f.arrow([(244, 353), (281, 353)], 'carry', 262.5, 347, anchor='middle')
    f.box(24, 420, 220, 62, 'Simulated camera', ['depth only: table plane,', 'RANSAC rim and handle'], 'o')
    f.box(284, 420, 204, 62, 'MuJoCo SO-101', ['official MJCF,', 'STS3215 servo model'], 'n')
    f.arrow([(134, 420), (134, 401)], 'cup pose', 140, 414)
    f.arrow([(386, 398), (386, 417)], 'joint targets', 392, 412)
    f.arrow([(284, 451), (247, 451)], 'depth', 265.5, 445, anchor='middle')
    f.box(24, 504, 464, 62, 'Harness: scores every trial', ['randomises cup size, mass, friction, pose, camera error',
                                                            'only code that reads true poses; fresh seeds; Wilson CI'],
          'o')
    f.arrow([(386, 482), (386, 501)], 'true pose', 392, 496, dashed=True)
    f.pill(24, 578, 464, 'pick-place 299/300 · pour 100/100 · slot 99/100', 22)

    # home kit
    f.box(532, 238, 116, 76, 'Webcam', ['Chrome tab', '(browsercam)'], 'x')
    f.box(692, 238, 150, 76, 'Finders', ['colour + lightnorm', 'outline → table x, y', 'lid and pot fits'], 'o')
    f.box(886, 238, 170, 76, 'Kitchen planner', ['lid, plate, pour, cup', 'IK, min-jerk, blended',
                                                 'checks every 10 ms'], 'o')
    f.arrow([(648, 276), (689, 276)], 'frame', 668.5, 270, anchor='middle')
    f.arrow([(842, 276), (883, 276)], 'x, y', 862.5, 270, anchor='middle')
    f.box(532, 338, 310, 62, 'Calibration (once, ~15 min)', ['joint map; camera from 13 arm poses + ChArUco',
                                                             'marker page re-checks it at every start'], 'o')
    f.arrow([(767, 338), (767, 317)], 'camera model', 773, 331)
    f.box(886, 338, 170, 62, 'Person', ['types yes to start;', 'hover correction, mm'], 'x')
    f.arrow([(971, 314), (971, 335)], 'preview', 977, 329)
    f.box(692, 422, 364, 76, 'Executor', ['30 Hz stream; stall check on every tick',
                                          'touch: hand lags its target 3 mm and stops',
                                          'grip check; one blended motion'], 'o')
    f.arrow([(971, 400), (971, 419)], 'go', 977, 413)
    f.box(532, 422, 110, 76, 'Real SO-101', ['LeRobot', 'follower,', 'STS3215'], 'x')
    f.arrow([(692, 446), (645, 446)], 'targets', 667, 440, anchor='middle')
    f.arrow([(642, 476), (689, 476)], 'joints', 667, 490, anchor='middle')
    f.box(532, 518, 524, 62, 'Same code on a simulated arm',
          ['lid_sim, plate_side_sim, pour_sim, cup_sim; mockarm tests',
           "servo model fitted to the real arm's logs: 0.21° RMS (stock 1.44°)"], 'o')
    f.arrow([(874, 498), (874, 515)], 'or', 880, 510)
    f.arrow([(587, 498), (587, 515)], 'run logs', 593, 510, dashed=True)
    return f


def fig_process():
    f = Fig('p', 1080, 196, 'How a change reached the leaderboard: hypothesis, CPU check, public A/B scored against '
            'mocap, a gate fixed in advance; then on eval episodes without ground truth: GPU run, GT-free check over '
            'many draws with a +0.02 bar, upload. The board result feeds the next hypothesis.')
    f.band(8, 8, 604, 150, 'Public episodes: mocap allowed')
    f.band(622, 8, 450, 150, 'Eval episodes: no ground truth')
    steps = [('Hypothesis', ['written down with', 'the test that', 'would falsify it'], 'o'),
             ('CPU check, $0', ['replay stored', 'dumps; kit scorer', 'on public data'], 'o'),
             ('Public A/B', ['several seeds,', 'leave-one-out;', 'mocap scores it'], 'o'),
             ('Gate set first', ['pass/fail rule', 'fixed before', 'the eval run'], 'o'),
             ('Eval run (GPU)', ['same recipe on', 'eval episodes;', 'self-destroying box'], 'o'),
             ('GT-free check', ['sim_vs_ref over', 'many draws;', '+0.02 swap bar'], 'o'),
             ('Upload', ['one uploader;', 'board read once', 'per pack'], 'x')]
    xs = [16 + i * 153 for i in range(7)]
    for x, (t, ls, k) in zip(xs, steps):
        f.box(x, 40, 132, 76, t, ls, k)
    for a, b in zip(xs, xs[1:]):
        f.arrow([(a + 132, 78), (b - 3, 78)])
    f.arrow([(1000, 116), (1000, 176), (82, 176), (82, 119)], 'the board result feeds the next hypothesis', 541, 171,
            dashed=True, anchor='middle')
    return f


def fig_realrun():
    f = Fig('r', 1080, 262, 'One kitchen program on the real arm, step by step: check the arm, find the camera from '
            'the marker page, find the objects, plan the whole task, the person says yes; then stream at 30 Hz, feel '
            'for touches, close and check the grip, pause above the target for a correction, let go and look again.')
    f.band(8, 8, 1064, 120, 'Before anything moves')
    f.band(8, 142, 1064, 112, 'Moving (half speed by default)', 'end')
    row1 = [('1 Arm at rest?', ['reads the six joints;', 'refuses if not at rest;', 'takes a picture'], 'o'),
            ('2 Where is the camera', ['marker page on the table:', 'σ about 2 mm; else the', 'saved reference picture'],
             'o'),
            ('3 Find the objects', ['room light taken out', '(lightnorm); colour', 'outlines → table x, y'], 'o'),
            ('4 Plan the whole task', ['IK on a model arm; one', 'blended min-jerk path;', 'checks every 10 ms'], 'o'),
            ('5 Person says yes', ['sees the plan drawn', 'on the picture;', '--dry stops here'], 'x')]
    row2 = [('6 Stream at 30 Hz', ['each tick: read six', 'joints, send the next', 'target, check stalls'], 'o'),
            ('7 Feel for the touch', ['hand 3 mm behind its', 'target and still: stop,', 'shift the rest of plan'],
             'o'),
            ('8 Close and check', ['jaw gap after closing:', 'holding or empty?', 'empty → stop'], 'o'),
            ('9 Pause above target', ['person: Enter, or a', 'correction in mm', '(along, across)'], 'x'),
            ('10 Let go, look again', ['back to rest, motors', 'off; picture after;', 'run log saved'], 'o')]
    xs = [16 + i * 216 for i in range(5)]
    for x, (t, ls, k) in zip(xs, row1):
        f.box(x, 36, 188, 76, t, ls, k)
    for x, (t, ls, k) in zip(xs, row2):
        f.box(x, 170, 188, 76, t, ls, k)
    for a, b in zip(xs, xs[1:]):
        f.arrow([(a + 188, 74), (b - 3, 74)])
        f.arrow([(a + 188, 208), (b - 3, 208)])
    f.arrow([(978, 112), (978, 135), (110, 135), (110, 167)])
    return f


def fig_ops():
    f = Fig('o', 1080, 200, 'One rental box: owner go-ahead, Vast API, box setup from a commit, the job with '
            'checkpoints to the private Hugging Face store, a stall watchdog, and the agent session that commits '
            'summaries to git.')
    f.band(8, 8, 1064, 186, 'One rental box, from go-ahead to self-destruction')
    steps = [('Owner go-ahead', ['plan and expected', 'cost stated first'], 'x'),
             ('Vast API', ['RTX PRO 6000 box;', 'HTTPS only, no SSH'], 'n'),
             ('Box setup', ['clone repo at a commit;', 'dataset + weights', 'by setup script'], 'o'),
             ('Job', ['train, evaluate or', 'build meshes; a', 'checkpoint ~3.7 min'], 'o'),
             ('HF store (private)', ['checkpoints, rollouts,', 'logs; never git'], 'n'),
             ('Agent session', ['pulls summaries;', 'commits scores and', 'code to git'], 'o')]
    xs = [20 + i * 178 for i in range(6)]
    for x, (t, ls, k) in zip(xs, steps):
        f.box(x, 40, 154, 76, t, ls, k)
    for a, b in zip(xs, xs[1:]):
        f.arrow([(a + 154, 78), (b - 3, 78)])
    f.box(554, 140, 350, 44, 'Stall watchdog', ['no new log line or checkpoint for ~30 min → save, destroy'], 'o')
    f.arrow([(631, 116), (631, 137)], 'watches', 637, 131)
    f.text(24, 156, 'Every box destroys itself when its job ends;', 'bs')
    f.text(24, 171, 'a stopped Vast box would still bill storage.', 'bs')
    return f


def fig_grasplock():
    f = Fig('g', 1080, 222, 'The grasp-lock learner, per hold of each hand: copy the human hand to the robot hand, snap '
            'the fingertips onto the object, pick the grasp and hold the wrist fixed in the object frame, run a '
            'randomised search for a stable hold in many parallel simulated worlds, lock the best grasp so the hand '
            'carries the object along its path and check it in a replay, then fine-tune with RL. If the object falls '
            'in the replay, the hold is re-planned where it lies.')
    f.band(8, 8, 1064, 206, 'Learner B, for every hold of each hand')
    steps = [('1 Copy the hand', ['MediaPipe 3-D hand →', 'E2S retarget: Sharpa', 'wrist + 22 finger joints',
                                  'every frame'], 'm', ['the bigger robot hand', 'sat 16-20 mm in objects']),
             ('2 Snap to the object', ['tips within 2.5 cm are', 'projected onto surface;', 'solve wrist + fingers,',
                                       'no penetration'], 'o', ['penetration p95', '20.1 → 6.0 mm']),
             ('3 Pick and hold', ['grasp frame: hand most', 'on the object; wrist', 'fixed in object frame;',
                                  'fingers squeeze 0.4 rad'], 'o', ['long objects get a built', 'wrap grasp instead']),
             ('4 Randomised search', ['CMA-ES on wrist offset,', 'rotation, finger joints;', '64 × 4 jittered worlds,',
                                      '20 generations'], 'o', ['fitness: object vs our', 'reference; no mocap']),
             ('5 Lock and carry', ['best grasp baked in;', 'wrist rides with the', 'object along its path;',
                                   'replay checks the hold'], 'o', ['lift feed-forward m·g/kp;', 'wrist lag fixed (ILC)']),
             ('6 RL fine-tune', ['FlashSAC from this', 'reference: 40-70M', 'steps (standard 250M)'], 'm',
              ['finishes a working hold;', 'cannot rescue a bad one'])]
    xs = [16 + i * 178 for i in range(6)]
    for x, (t, ls, k, notes) in zip(xs, steps):
        f.box(x, 62, 158, 90, t, ls, k)
        for i, s in enumerate(notes):
            f.text(x + 4, 174 + 14 * i, s, 'al')
    for a, b in zip(xs, xs[1:]):
        f.arrow([(a + 158, 107), (b - 3, 107)])
    f.arrow([(xs[4] + 79, 62), (xs[4] + 79, 44), (xs[2] + 79, 44), (xs[2] + 79, 59)],
            'object fell in the replay: re-plan the hold where it lies', (xs[2] + xs[4]) / 2 + 79, 38, dashed=True,
            anchor='middle')
    return f


def fig_lerobot():
    f = Fig('r', 1080, 432, "How the V2D work meets LeRobot. Top: LeRobot's usual path (teleoperate a leader arm, "
            'record a dataset, train a policy, run it), which we do not use. Middle: our path (human video, contest '
            'perception, skill numbers, a written program and executor). Right: both end at the same arm layer: '
            "LeRobot's data shape, its calibration file, and either LeRobot's SO101Follower or our raw servo "
            "backend. Bottom: test_lerobot.py runs LeRobot's own code on a simulated serial bus.")
    cols = [24, 192, 360, 528]
    # LeRobot's usual path (unused)
    f.band(8, 8, 692, 128, "LeRobot's usual path (dashed: we do not use it)")
    f.band(712, 8, 360, 286, 'Arm layer: where both meet LeRobot')
    for x, (t, ls) in zip(cols, [
            ('Teleop, leader arm', ['a person steers a twin', 'arm (SO101Leader)', 'lerobot-teleoperate']),
            ('LeRobotDataset', ['lerobot-record: joint', 'angles + camera frames', 'parquet + mp4, HF Hub']),
            ('Train a policy', ['lerobot-train: ACT,', 'Diffusion, SmolVLA, π0', '§GPU · per task']),
            ('Policy at run time', ['select_action(obs):', 'camera frames + joints', '→ next joint targets'])]):
        f.box(x, 40, 150, 80, t, ls, 'u')
    for x in cols[:3]:
        f.arrow([(x + 150, 80), (x + 165, 80)], dashed=True)
    f.arrow([(678, 64), (725, 64)], dashed=True)
    # role of each column
    for x, s in zip(cols, ['DEMONSTRATION', 'RECORDING', 'KEPT AS', 'DRIVES THE ARM']):
        f.text(x + 75, 155, s, 'bandt', 'middle')
    # our path (used)
    f.band(8, 166, 692, 128, 'Our path: V2D video to the SO-101 (used)')
    for x, (t, ls, k) in zip(cols, [
            ('Human video (V2D)', ['a person, no robot;', 'head camera, stereo', '5 public episodes'], 'x'),
            ('Contest perception', ['perc2: depth, 6-DoF', 'object tracks, hands', '§GPU · offline, once'], 'm'),
            ('Skill files (JSON)', ['extract_demo / skills:', 'object-relative numbers', '§CPU · no training'], 'a'),
            ('Program + executor', ['planner: IK, min-jerk;', 'webcam finders; 30 Hz', 'stall + touch checks'],
             'o')]):
        f.box(x, 198, 150, 80, t, ls, k)
    for x in cols[:3]:
        f.arrow([(x + 150, 238), (x + 165, 238)])
    f.arrow([(678, 248), (706, 248), (706, 92), (725, 92)])
    f.badge(706, 166, 1)
    f.text(697, 189, 'joint map', 'al', 'end')
    # the arm layer, where both meet LeRobot
    f.box(728, 40, 196, 76, 'Arm interface', ["LeRobot's data shape:", 'joint.pos in degrees,',
                                              'gripper 0-100; 8° clip'], 'm')
    f.badge(924, 40, 2)
    f.box(940, 40, 116, 76, 'Calibration', ['lerobot-calibrate', '→ <id>.json:', 'ids, ranges'], 'a')
    f.badge(1056, 40, 4)
    f.box(728, 136, 158, 90, 'SO101Follower', ['--backend lerobot', 'LeRobot 0.7.0 as is;', 'reads the same file',
                                                'checked in sim (5/5)'], 'n')
    f.badge(886, 136, 3)
    f.box(898, 136, 158, 90, 'RawArm (ours)', ['--backend raw (default):', 'every real-arm run', 'Feetech SDK, sync read',
                                                'torque never dropped'], 'o')
    f.arrow([(807, 116), (807, 133)])
    f.arrow([(912, 116), (912, 133)])
    f.arrow([(998, 116), (998, 133)])
    f.box(728, 246, 328, 40, 'SO-101 arm: 6 Feetech STS3215 servos', [], 'x')
    f.arrow([(807, 226), (807, 243)])
    f.arrow([(977, 226), (977, 243)])
    # the check without hardware
    f.band(8, 306, 1064, 118, "Checked without the arm: test_lerobot.py runs LeRobot's own code on a simulated bus")
    f.box(24, 338, 180, 76, 'Program + executor', ['the same code as on', 'the real arm'], 'o')
    f.box(244, 338, 200, 76, 'SO101Follower', ['LeRobot 0.7.0, unchanged:', 'units, calibration, clip'], 'n')
    f.badge(444, 338, 6)
    f.box(484, 338, 200, 76, 'FakeSerialBus (ours)', ['stands in for the servo bus;', 'off-centre fake calibration'],
          'o')
    f.box(724, 338, 170, 76, 'Simulated arm', ['SimArm in MuJoCo:', 'so101_new_calib.xml', 'raw encoder ticks'], 'o')
    f.badge(894, 338, 5)
    f.box(930, 338, 126, 76, 'Result', ['reads within 0.05°', '8° clip holds', '5/5 placed 3–11 mm'], 'a')
    f.arrow([(204, 376), (241, 376)], 'dict', 222.5, 370, anchor='middle')
    f.arrow([(444, 376), (481, 376)], 'ticks', 462.5, 370, anchor='middle')
    f.arrow([(684, 376), (721, 376)], both=True)
    f.arrow([(894, 376), (927, 376)])
    return f


def fig_example(ex):
    """Appendix: one skill (public episode 11) from the tracks to the arm, with the real values at each hand-off."""
    sk, pl, ev = ex['skill'], ex['plan'], ex['executed']
    h_cm, w_cm = pl['det']['height'] * 100, pl['det']['width'] * 100
    rim_cm = pl['rim'] * 100
    lift_cm = rim_cm + ex['task']['rim_clearance_over_H'] * h_cm
    res = ev['result']
    f = Fig('e', 1080, 316, 'Appendix data flow for public episode 11: the tracks file from our perception, the '
            'extractor, the skill file, the mocap check after it, then on the robot: task_from_demo, the planner for '
            'one simulated cylinder, the executor streaming LeRobot action dicts at 30 Hz, and the simulated arm.')
    xs, w = [24, 294, 564, 834], 222
    f.band(8, 8, 1064, 140, 'From the video: once per skill, offline')
    f.box(xs[0], 40, w, 104, '1 · Tracks file (.npz)',
          ['two cups: 137 × 4×4 poses', 'right hand: 137 × 21 × 3 joints',
           'camera frame at frame 0, metres', '§from perc2 on a GPU; 20 fps'], 'a')
    f.box(xs[1], 40, w, 104, '2 · extract_demo.py', ['task frame: container at 0, z up',
                                                       'events found by fixed rules',
                                                       'lengths in cup heights H (17.4 cm)', '§CPU · 0.1 s'], 'o')
    f.box(xs[2], 40, w, 104, '3 · Skill file (JSON)',
          [f'grasp at {sk["grasp"]["height_on_cup_over_H"]} H (at the rim)',
           f'lift {sk["lift"]["clearance_over_container_rim_over_H"]} H over the container rim',
           f'close {sk["phases_s"]["close"]:.2f} s; wait {sk["phases_s"]["release_wait"]:.2f} s to let go',
           'cup path from grasp to set-down'], 'a')
    f.box(xs[3], 40, w, 104, 'Mocap check, after', ['lift peak 0.206 m; mocap 0.206 m', 'peak time 1.85 s; mocap 1.85 s',
                                                     'set-down 0.45 s later than mocap', 'never read by steps 1-6'], 'g')
    for i in range(3):
        lab = ['arrays', 'JSON', 'check'][i]
        f.arrow([(xs[i] + w, 92), (xs[i + 1] - 3, 92)], lab, (xs[i] + w + xs[i + 1]) / 2, 86, dashed=(i == 2),
                anchor='middle')
    f.band(8, 168, 1064, 140, 'On the robot: every run, CPU (here the kit\'s simulated rig, seed 1)', 'end')
    f.box(xs[0], 200, w, 104, '4 · task_from_demo()', ['the home planner reads 4 numbers', 'grasp high: True',
                                                       'rim clearance 0.227 H', 'close 0.40 s; release wait 0.45 s',
                                                       ], 'o')
    f.box(xs[1], 200, w, 104, '5 · plan_pick_place()', [f'object: {h_cm:.1f} cm tall, {w_cm:.1f} cm wide',
                                                         f'lift to {lift_cm:.1f} cm = {rim_cm:.0f} + 0.227 × {h_cm:.1f}',
                                                         f'learned carry: {pl["carry_T"]:.1f} s, peak '
                                                         f'{pl["carry_features"]["peak_z_m"] * 100:.1f} cm',
                                                         '4 segments of 100 Hz joint angles'], 'o')
    f.box(xs[2], 200, w, 104, '6 · Executor', ['30 Hz, half speed (the default)',
                                               f'{ev["n_commands"]:,} LeRobot action dicts',
                                               "{'shoulder_pan.pos': -4.39, …,",
                                               " 'gripper.pos': 90.0}"], 'o')
    f.box(xs[3], 200, w, 104, 'Arm (simulated rig)', ['answers like SO101Follower',
                                                      f'placed {res["place_err_mm"]:.1f} mm from the target',
                                                      f'upright (tilt {res["tilt_deg"]:.0f}°)',
                                                      f'worst joint lag {max(res["max_tracking_err_deg"]):.1f}°'], 'x')
    f.arrow([(675, 144), (675, 158), (135, 158), (135, 197)])
    f.text(141, 190, 'load_demo()', 'al')
    for i, lab in enumerate(['task', 'joints', 'action']):
        f.arrow([(xs[i] + w, 252), (xs[i + 1] - 3, 252)], lab, (xs[i] + w + xs[i + 1]) / 2, 246, anchor='middle')
    return f


def fig_plate(ex):
    """Appendix B: the plate skill from the V2D tracks to the arm, and where the HD-EPIC plate sits (a check only)."""
    m, pl, ev = ex['skill_main'], ex['plan'], ex['executed']
    D_mm = pl['plate']['diameter'] * 1000
    u = pl['skill_used']
    res, sp = ev['result'], ev['sim_path']
    f = Fig('p', 1080, 316, 'Appendix B data flow for the plate: tracks of public episodes 27, 12 and 13 from our '
            'perception, extract_rack.py, the skill file skill_rack.json, the HD-EPIC plate as a comparison only; '
            'then on the robot: the four numbers the planner reads, plan_plate for one simulated plate, the executor '
            'streaming LeRobot action dicts, and the simulated arm.')
    xs, w = [24, 294, 564, 834], 222
    f.band(8, 8, 1064, 140, 'From the videos: once per skill, offline')
    f.box(xs[0], 40, w, 104, '1 · Tracks files (.npz)',
          ['V2D pot (ep 27), cups (ep 12, 13)', 'dish and rack poses, hand joints', 'camera frame, metres',
           '§from perc2 on a GPU; 20 fps'], 'a')
    f.box(xs[1], 40, w, 104, '2 · extract_rack.py', ['rack frame: its floor and top, z up',
                                                       'events: lift, over spot, set down',
                                                       'heights in dish heights D', '§CPU · 1 s; rebuilt identical'],
          'o')
    f.box(xs[2], 40, w, 104, '3 · skill_rack.json',
          [f'carry {m["clearance_at_enter_over_dish_height"]} D over the rack top',
           f'hover {m["hover_clearance_over_dish_height"]} D over the rack',
           f'last descent {m["final_descent_speed_mps"]} m/s',
           f'wait {m["release_wait_s"]} s before letting go'], 'a')
    hd = ex['hdepic']
    f.box(xs[3], 40, w, 104, 'HD-EPIC plate (check)', [f'a real {hd["diameter_m"] * 100:.1f} cm plate, Aria video',
                                                        'SAM 2 masks + Aria SLAM, CPU',
                                                        f'peak {hd["peak_centre_above_rest_over_D"]:.2f} D above its rest',
                                                        'read by no program'], 'x')
    for i in range(3):
        lab = ['arrays', 'JSON', 'check'][i]
        f.arrow([(xs[i] + w, 92), (xs[i + 1] - 3, 92)], lab, (xs[i] + w + xs[i + 1]) / 2, 86, dashed=(i == 2),
                anchor='middle', both=(i == 2))
    f.band(8, 168, 1064, 140, f'On the robot: every run, CPU (here the kit\'s simulated rig, seed {ex["seed"]})',
           'end')
    f.box(xs[0], 200, w, 104, '4 · load_skill()', ['the brim grasp reads 4 numbers', 'the side pinch reads 2:',
                                                   'last descent and wait', 'peak, turn timing: not read'], 'o')
    f.box(xs[1], 200, w, 104, '5 · plan_plate()', [f'plate {D_mm / 10:.1f} cm across (ruler)',
                                                   f'carry: bottom {u["clearance_at_enter_over_dish_height"]["here_mm"]} mm '
                                                   f'over the rack',
                                                   f'hover: {u["hover_clearance_over_dish_height"]["here_mm"]:.1f} mm '
                                                   f'over the fins',
                                                   f'{len(pl["segments"])} segments, 100 Hz joint angles'], 'o')
    f.box(xs[2], 200, w, 104, '6 · Executor (plate.py)', ['30 Hz, half speed (the default)',
                                                          f'{ev["n_commands"]:,} LeRobot action dicts',
                                                          'grip checked after grasp, turn',
                                                          f'insert at {u["final_descent_speed_mps"]["run_mps"] * 100:.1f}'
                                                          f' cm/s, wait {u["release_wait_s"]["run_s"]:.1f} s'], 'o')
    f.box(xs[3], 200, w, 104, 'Arm (simulated rig)', ['answers like SO101Follower',
                                                      'plate standing in the free slot',
                                                      f'leaning {res["lean_deg"]:.0f}°, edge on the floor',
                                                      f'median {sp["median_diff_from_plan_mm"]:.0f} mm from the plan'],
          'x')
    f.arrow([(675, 144), (675, 158), (135, 158), (135, 197)])
    f.text(141, 190, 'skill_rack.json["main"]', 'al')
    for i, lab in enumerate(['numbers', 'joints', 'action']):
        f.arrow([(xs[i] + w, 252), (xs[i + 1] - 3, 252)], lab, (xs[i] + w + xs[i + 1]) / 2, 246, anchor='middle')
    return f
