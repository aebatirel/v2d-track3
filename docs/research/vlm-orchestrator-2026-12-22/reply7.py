"""Milestone 7: read a model's reply so that a misplaced ACTION line costs nothing (milestone 5 lost 75 of 358 replies to it).

parse(text) -> (code or None, action or None, notes). The ACTION line counts wherever it stands: outside the code block, inside it (also
commented out or in bold); it is taken out of the program, line numbers kept. Outside wins over inside, the last one wins within each.
explain(problems) adds to the pre-run check's findings what to change.

python3 reply7.py --audit : every stored reply of milestones 4 and 5, old reading against new (H21)."""
import re
import sys

LINE = re.compile(r'^[ \t]*(?:#+[ \t]*)?[*_`>]*ACTION[*_`]*\W{0,4}(TEST|SUBMIT)\b[ \t*_`.!]*$', re.I | re.M)
BLOCK = re.compile(r'```(?:python|py)?[ \t]*\n(.*?)```', re.S)


def parse(text):
    text = text or ''
    blocks = BLOCK.findall(text)
    blocks = [b for b in blocks if 'def run' in b] or blocks
    code, notes = (blocks[-1] if blocks else None), []
    outside = re.findall(r'ACTION\W{0,3}\s*(TEST|SUBMIT)\b', re.sub(r'```.*?```', '', text, flags=re.S), flags=re.I)
    inside = []
    if code is not None:
        inside = LINE.findall(code)
        if inside:
            code = LINE.sub('', code)
            notes.append('Your ACTION line stood inside the code block; it was read and taken out. Put it after the block.')
    acts = outside or inside
    return code, (acts[-1].upper() if acts else None), notes


def explain(problems):
    """One more line per finding that has a usual cause."""
    out = []
    for p in problems:
        if re.search(r"name '(TEST|SUBMIT|ACTION)'", p):
            p += ". The code block holds only the program: put the line 'ACTION: TEST' or 'ACTION: SUBMIT' after it"
        elif 'invalid syntax' in p and re.search(r'ACTION|```', p):
            p += '. The code block holds only Python: put everything else after it'
        out.append(p)
    return out


def audit():
    import glob
    import json
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [here]
    import precheck
    import run_vlm as V
    n = fixed = same = changed = 0
    bad = []
    for d in sorted(glob.glob(f'{here}/runs/text_v[45]*/*/*/rep*')):
        cond = d.split('/runs/')[1].split('/')[0]
        if cond not in V.CONDS:
            continue
        for f in sorted(glob.glob(f'{d}/response_*.json')):
            text = V.response_text(json.load(open(f))) if hasattr(V, 'response_text') else json.load(open(f))['choices'][0]['message'].get('content')
            old_c, old_a = V.extract_code(text), V.parse_action(text)
            new_c, new_a, _ = parse(text)
            n += 1
            if old_c is None or new_c is None:
                assert (old_c is None) == (new_c is None), f
                same += 1
                continue
            lib = V.LIBS[cond][0]
            old_p, new_p = (V.check3(c) + precheck.check(c, lib) for c in (old_c, new_c))
            hit = any(re.search(r"'(TEST|SUBMIT|ACTION)'", p) for p in old_p) or (old_p and LINE.search(old_c))
            if hit:
                fixed += 1
                left = [p for p in new_p if re.search(r"'(TEST|SUBMIT|ACTION)'", p)]
                if left:
                    bad.append((f, left))
                elif new_a is None:
                    bad.append((f, 'no action read'))
            elif (bool(old_p), old_a) == (bool(new_p), new_a) or (old_a is None and new_a is not None and bool(old_p) == bool(new_p)):
                same += 1
                if old_a != new_a:
                    changed += 1
                    print('action now read:', f.split('/runs/')[1], old_a, '->', new_a)
            else:
                bad.append((f, old_p, new_p, old_a, new_a))
    print(f'{n} replies; refused for the ACTION line {fixed}, all others {same} (verdict kept; action newly read in {changed}); counter-examples {len(bad)}')
    for b in bad[:10]:
        print('  ', b)


if __name__ == '__main__' and '--audit' in sys.argv:
    audit()
