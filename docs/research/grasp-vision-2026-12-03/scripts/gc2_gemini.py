"""GC2 option 3 (stepGC2_prereg.md): grasp labels for the 47 GL holds from Gemini, a model family other than GL's
labellers. Per hold one independent API call with exactly what GL's labellers had: the frozen guide (gl_label_guide.md,
unchanged), the hold's holds.json entry (object, hand, seconds) and the hold's sheet image. No labels, no results, no
ground truth. A malformed answer is re-requested once (logged). The API key is injected by the network proxy.
Output: {"labels": {hid: label}, "meta": {...model version, tokens per call, retries...}} in GL's label format.
Usage: gc2_gemini.py GUIDE.md LABEL_DIR OUT.json [--model gemini-pro-latest] [--reverse] [--workers 4]"""
import argparse
import base64
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

URL = 'https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent'
ALLOWED = dict(view={'clear', 'partial', 'not_visible'},
               contact={'prehensile', 'non_prehensile_palm', 'non_prehensile_fingers', 'hook', 'no_contact'},
               power_class={'power', 'intermediate', 'precision', None}, opposition={'palm', 'pad', 'side', None},
               thumb={'abducted', 'adducted', 'not_in_contact', 'not_visible'}, confidence={'high', 'medium', 'low'})


def ask(model, guide, hid, entry, img):
    text = (f"You are labelling the grasp in one hold, following the guide below exactly.\n\n=== GUIDE ===\n{guide}\n"
            f"=== END OF GUIDE ===\n\nThe hold (its entry in holds.json): {json.dumps({hid: entry})}\n"
            f"The attached image is this hold's sheet, {hid}.jpg.\n"
            f"Answer with exactly one JSON object keyed by \"{hid}\", whose value has exactly the guide's fields: "
            "view, contact, power_class, opposition, thumb, feix, confidence, note.")
    body = {'contents': [{'role': 'user', 'parts': [{'text': text},
                                                    {'inline_data': {'mime_type': 'image/jpeg', 'data': img}}]}],
            'generationConfig': {'responseMimeType': 'application/json'}}
    req = urllib.request.Request(URL.format(model), data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': 'dummy'})
    for k in range(4):
        try:
            r = json.load(urllib.request.urlopen(req, timeout=300)); break
        except Exception as e:  # transient network / rate errors: back off
            if k == 3:
                raise
            time.sleep(10 * 2 ** k); err = str(e)[:200]  # noqa: F841
    t = ''.join(p.get('text', '') for p in r['candidates'][0]['content']['parts'] if not p.get('thought'))
    return t, r.get('usageMetadata', {}), r.get('modelVersion')


def check(t, hid):
    try:
        d = json.loads(t)
        if isinstance(d, list) and len(d) == 1:  # the model sometimes wraps the object in a one-element list
            d = d[0]
        lab = d[hid] if hid in d else d
        ok = all(lab.get(k) in v for k, v in ALLOWED.items()) and (lab.get('feix') is None or int(lab['feix']) in range(1, 34))
        return (lab, None) if ok else (lab, 'value outside the guide')
    except Exception as e:
        return None, f'parse: {str(e)[:80]}'


def one(a, guide, holds, hid):
    img = base64.b64encode((Path(a.label_dir) / f'{hid}.jpg').read_bytes()).decode()
    log = []
    for attempt in range(2):
        t, u, mv = ask(a.model, guide, hid, holds[hid], img)
        lab, err = check(t, hid)
        log.append(dict(attempt=attempt, usage=u, model_version=mv, error=err))
        if err is None:
            break
    return hid, lab if err is None else None, log


def main():
    p = argparse.ArgumentParser()
    for k in ('guide', 'label_dir', 'out'):
        p.add_argument(k)
    p.add_argument('--model', default='gemini-pro-latest')
    p.add_argument('--reverse', action='store_true')
    p.add_argument('--workers', type=int, default=4)
    a = p.parse_args()
    guide = Path(a.guide).read_text(); holds = json.load(open(Path(a.label_dir) / 'holds.json'))
    ids = sorted(holds, reverse=a.reverse); t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        res = list(ex.map(lambda h: one(a, guide, holds, h), ids))
    labels = {h: l for h, l, _ in res}; logs = {h: g for h, _, g in res}
    tok = {k: sum(x['usage'].get(k, 0) or 0 for g in logs.values() for x in g)
           for k in ('promptTokenCount', 'candidatesTokenCount', 'thoughtsTokenCount')}
    meta = dict(model=a.model, model_versions=sorted({x['model_version'] for g in logs.values() for x in g if x['model_version']}),
                order='reverse' if a.reverse else 'sorted', seconds=round(time.time() - t0), calls=sum(len(g) for g in logs.values()),
                retried=[h for h, g in logs.items() if len(g) > 1], failed=[h for h, l in labels.items() if l is None],
                tokens=tok, per_call=logs)
    json.dump(dict(labels=labels, meta=meta), open(a.out, 'w'), indent=1)
    print(json.dumps({k: v for k, v in meta.items() if k != 'per_call'}))


if __name__ == '__main__':
    main()
