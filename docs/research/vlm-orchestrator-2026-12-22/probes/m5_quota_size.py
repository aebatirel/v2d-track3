"""Milestone 5: does the Gemini API admit a Gemma request on its characters / 4 against 16,000 per minute?
Holds the cross-run call queue, waits for a full minute without calls, and sends a refused request (23,386 tokens,
64,532 characters) cut to 63,800 characters (predicted: accepted), then, after another quiet 65 s, uncut (predicted:
refused). Output capped at 16 tokens: not session samples. Prints only counts and codes."""
import fcntl, json, os, sys, time, urllib.error
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import run_vlm as R
M = 'gemini/gemma-4-31b-it'
msgs = json.load(open(f'{HERE}/runs/text_v5/gemini__gemma-4-31b-it/bridge/rep1/request_11.json'))
n = lambda ms: sum(len(m['content']) for m in ms)
cut = json.loads(json.dumps(msgs)); k = n(msgs) - 63800; t = cut[-1]['content']; mid = len(t) // 2
cut[-1]['content'] = t[:mid] + t[mid + k:]
with open(f'{HERE}/runs/.last_call_{R.slug(M)}', 'a+') as f:
    fcntl.flock(f, fcntl.LOCK_EX)
    for name, ms in (('cut', cut), ('uncut', msgs)):
        f.seek(0); time.sleep(max(0, float(f.read() or 0) + 65 - time.time()))
        b = R._body(ms, []); b['generationConfig']['maxOutputTokens'] = 16
        t0 = time.time()
        try:
            u = R._post(M, 'generateContent', b).get('usageMetadata', {}); res = f"ACCEPTED, {u.get('promptTokenCount')} tokens"
        except urllib.error.HTTPError as e:
            res = f'REFUSED {e.code}'
        f.seek(0); f.truncate(); f.write(str(t0)); f.flush()
        print(time.strftime('%T', time.gmtime(t0)), name, n(ms), 'characters:', res, flush=True)
    fcntl.flock(f, fcntl.LOCK_UN)
