#!/usr/bin/env python3
"""Blind eval of the intent rubric (references/intent.md) against assets/intent_cases.json.

usage: intent_eval.py prompt [--heldout]      print the rubric + the cases (no answers) for a fresh classifier model
       intent_eval.py score <answers.json>   score {"c01": "tutorial", ...} (or [{"id":..,"type":..}]); exit 1 on a miss
       intent_eval.py keywords               score the keyword hint (brief.py infer) on the same cases, for comparison
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); SK = os.path.dirname(HERE)
CASES = json.load(open(os.path.join(SK, 'assets', 'intent_cases.json')))['cases']
TYPES = list(json.load(open(os.path.join(SK, 'assets', 'layouts', 'styles.json')))['styles'])


def prompt(only_heldout=False):
    rub = open(os.path.join(SK, 'references', 'intent.md')).read().split('## 4. Record it')[0]
    lines = [rub, '## Classify these requests',
             f'Valid types: {", ".join(TYPES)}. Answer with JSON only: {{"<id>": "<type>", ...}}.', '']
    for c in [c for c in CASES if c.get('heldout') or not only_heldout]:
        lines.append(f'- {c["id"]}: "{c["request"]}"' + (f' (attached content: {c["source"]})' if c.get('source') else ''))
    return '\n'.join(lines)


def score(ans):
    if isinstance(ans, list): ans = {a['id']: a['type'] for a in ans}
    miss = 0
    for c in [c for c in CASES if c['id'] in ans] if len(ans) < len(CASES) else CASES:
        got = ans.get(c['id']); ok = got == c['type']; miss += not ok
        print(('ok  ' if ok else 'MISS'), f'{c["id"]} {got or "-":20}' + ('' if ok else f' want {c["type"]:20}') + f' <- {c["request"]}')
    n = len(ans) if len(ans) < len(CASES) else len(CASES); print(f'intent: {n - miss}/{n}')
    return miss


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'prompt'
    if cmd == 'prompt': print(prompt('--heldout' in sys.argv))
    elif cmd == 'score':
        t = open(sys.argv[2]).read(); t = t[t.find('{') if t.find('{') >= 0 and (t.find('[') < 0 or t.find('{') < t.find('[')) else t.find('['):]
        sys.exit(1 if score(json.loads(t[:max(t.rfind('}'), t.rfind(']')) + 1])) else 0)
    elif cmd == 'keywords':
        sys.path.insert(0, HERE); import brief
        score({c['id']: brief.infer(c['request'])['type'] for c in CASES})
