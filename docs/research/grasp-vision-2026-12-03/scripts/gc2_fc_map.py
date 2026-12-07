"""GC2 (stepGC2_prereg.md): the FC arm's per-hold pull region from the IMAGE type: Hands23's per-hold class in G2's
g2_type.json (h23; image-only, no labels, no ground truth): power -> 'obman' (fingertips + palm), else -> 'tips'.
Usage: gc2_fc_map.py G2_TYPE.json OUT.json"""
import json
import sys
from collections import Counter

H = json.load(open(sys.argv[1]))['holds']
m = {f"{h['ep']}:{h['hand']}:{h['object']}:{h['frames'][0]}": ('obman' if h.get('h23') == 'power' else 'tips') for h in H}
json.dump(m, open(sys.argv[2], 'w'), indent=1)
print(len(m), Counter(m.values()))
