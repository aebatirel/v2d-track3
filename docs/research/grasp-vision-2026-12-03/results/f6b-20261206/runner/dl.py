import json, os, sys, subprocess, urllib.parse
base = 'https://huggingface.co/api/datasets/aebatirel/v2d-store/tree/main/'
res = 'https://huggingface.co/datasets/aebatirel/v2d-store/resolve/main/'
out = sys.argv[1]
for p in sys.argv[2:]:
    d = json.loads(subprocess.run(['curl', '-s', '-H', 'Authorization: Bearer dummy', base + p + '?recursive=true'], capture_output=True, text=True).stdout)
    files = [x for x in d if x['type'] == 'file']
    for x in files:
        dst = os.path.join(out, x['path']); os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst) and os.path.getsize(dst) == x['size']: continue
        r = subprocess.run(['curl', '-sfL', '-H', 'Authorization: Bearer dummy', '-o', dst, res + urllib.parse.quote(x['path'])])
        if r.returncode or os.path.getsize(dst) != x['size']: print('FAIL', x['path'])
    print(p, len(files), 'files')
