"""Builds data/en_content.json from the tools/en_*.py banks."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from en_riddles import RIDDLES
from en_emoji import EMOJI
from en_facts import FACTS
from en_wyr import WYR
from en_words import WORDS
seen = set(); emo = []
for e, a, c, m, g in EMOJI:
    if a.lower() in seen: continue
    seen.add(a.lower()); emo.append(dict(id=f'E{len(emo)+1:03d}', emoji=e, ans=a, cat=c, mean=m, g=g))
words = []; seenw = set()
for cat, (h, ws) in WORDS.items():
    for w in ws.split():
        if w not in seenw: seenw.add(w); words.append(dict(w=w, c=cat, h=h))
out = dict(
    riddles=[dict(id=f'R{i+1:03d}', q=q, a=a, g=g) for i, (q, a, g) in enumerate(RIDDLES)],
    emoji=emo,
    facts=[dict(s=s, t=bool(t), e=e) for s, t, e in FACTS],
    wyr=[dict(a=a, b=b) for a, b in WYR],
    words=words)
p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'en_content.json')
json.dump(out, open(p, 'w', encoding='utf8'), ensure_ascii=False, indent=0)
print({k: len(v) for k, v in out.items()})
