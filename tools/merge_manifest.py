#!/usr/bin/env python3
"""把各大國的清單片段併進主分支的 regions.json：merge_manifest.py <regions.json> <片段.json>…"""
import json, sys
p = sys.argv[1]; d = json.load(open(p)); new = [r for f in sys.argv[2:] for r in json.load(open(f))]
cs = {r['country'] for r in new}
d['regions'] = [r for r in d['regions'] if r.get('country') not in cs] + new
json.dump(d, open(p, 'w'), ensure_ascii=False, separators=(',', ':')); print(len(d['regions']), 'regions')
