# Milestone 5: test of run_vlm.queued_post against a simulated shared quota; run: python3 probes/m5_test_queue.py
# 1 real minute = 1 s here. A shared bucket (refill 16000 per s, cap 24000) plays the server.
import fcntl, io, json, multiprocessing as mp, os, sys, time, urllib.error, tempfile
sys.path.insert(0, '/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22')
import run_vlm as R
T = tempfile.mkdtemp(); os.makedirs(T + '/runs'); R.HERE = T
R.TPM = 16000 * 60; R.ADMIT_S = 0.15; R.RETRY_429_S = -1.6
def bucket(need):
    with open(T + '/bucket', 'a+') as f:
        fcntl.flock(f, fcntl.LOCK_EX); f.seek(0); x = f.read(); now = time.time()
        lvl, t = json.loads(x) if x else (24000, now)
        lvl = min(24000, lvl + (now - t) * 16000); ok = lvl >= need
        f.seek(0); f.truncate(); f.write(json.dumps([lvl - need * ok, now])); f.flush()
    return ok
def post(model, method, body, timeout=900):
    n = body['n']
    if n < 0: time.sleep(0.3); raise urllib.error.HTTPError('u', 503, 'busy', {}, io.BytesIO(b'busy'))
    if not bucket(n):
        raise urllib.error.HTTPError('u', 429, 'q', {}, io.BytesIO(b'{"quotaId": "TPM", "retryDelay": "0.2s"}'))
    time.sleep(1.5); return dict(n=n)
R._post = post
def run(name, n, k, q):
    for i in range(k):
        t = time.time(); out, t0 = R.queued_post('gemini/x', dict(n=n), n, gap=1.03); q.put((name, i, t0, round(t0 - t, 1)))
if __name__ == '__main__':
    q = mp.Queue(); t0 = time.time()
    ps = [mp.Process(target=run, args=a + (q,)) for a in (('big23k', 23386, 5), ('a17k', 17000, 5), ('b15k', 15000, 5), ('c20k', 20000, 5))]
    [p.start() for p in ps]; [p.join(50) for p in ps]
    ev = sorted([q.get() for _ in range(q.qsize())], key=lambda e: e[2])
    print('done', len(ev), 'of 20 in', round(time.time() - t0, 1), 's; exit codes', [p.exitcode for p in ps])
    print('min gap between starts', round(min(b[2] - a[2] for a, b in zip(ev, ev[1:])), 2)); print([e[0] for e in ev])
    try: R.queued_post('gemini/y', dict(n=-1), 100, gap=0)
    except urllib.error.HTTPError as e: print('503 reaches call_model:', e.code)
    R.MAX_429 = 2
    try: R.queued_post('gemini/z', dict(n=30000), 30000, gap=0)
    except SystemExit as e: print('over the cap:', e)
    a = time.time(); R.queued_post('gemini/z', dict(n=100), 100, gap=0); print('lock free after the stop:', round(time.time() - a, 1), 's')
