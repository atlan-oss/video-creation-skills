"""The scope lock of a demo, for the terminal and desktop recorders (cdp_lib.mjs has the same rule for web takes).
<demo>/scope.json is written by new_demo.sh when the user names one product; without it, or with "recording" other than "on",
nothing starts. {"recording": "on", "surface": "cli" | "desktop" | "web", "product": "<one program, app or address>"}"""
import json, os, sys

def refuse(m): sys.stderr.write(f'refused: {m}\n'); sys.exit(4)

def load(start, surface):
    """-> (product, demo folder); exits 4 unless recording was turned on for exactly this kind of product"""
    d = os.path.abspath(start); d = d if os.path.isdir(d) else os.path.dirname(d); f = None
    for _ in range(4):
        if os.path.isfile(os.path.join(d, 'scope.json')): f = os.path.join(d, 'scope.json'); break
        d = os.path.dirname(d)
    if not f: refuse(f'no scope.json for {start}. Recording is off until the user names one product for this demo (new_demo.sh --url, --app or --cmd writes it).')
    try: s = json.load(open(f))
    except ValueError: refuse(f'{f} is not valid JSON')
    if not isinstance(s, dict) or s.get('recording') != 'on': refuse(f'recording is off for this demo ("recording" is not "on" in {f}). The user turns it on by naming the product.')
    if s.get('surface') != surface: refuse(f'{f} allows a {s.get("surface") or "(none)"} demo, not a {surface} one')
    p = s.get('product')
    if not isinstance(p, str) or not p.strip(): refuse(f'{f} names no product')
    return p.strip(), os.path.dirname(f)

SPEC = {'num': lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e5, 'str': lambda v: isinstance(v, str) and len(v) <= 8000,
        'bool': lambda v: isinstance(v, bool), 'nums': lambda v: isinstance(v, list) and all(SPEC['num'](x) for x in v),
        'strs': lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v), 'any': lambda v: True}
def check(o, spec, where, err):
    """exact keys and types: {"key": "str!"} ("!" = required); a nested dict or a one-item list of a dict checks its members"""
    if not isinstance(o, dict): err.append(f'{where}: must be an object, not {type(o).__name__}'); return
    for k in o:
        if k not in spec and k != '_note': err.append(f'{where}: unknown key "{k}" (allowed: {", ".join(spec)})')
    for k, ty in spec.items():
        v = o.get(k); need = isinstance(ty, str) and ty.endswith('!')
        if v is None:
            if need: err.append(f'{where}: "{k}" is missing')
        elif isinstance(ty, dict): check(v, ty, f'{where} {k}', err)
        elif isinstance(ty, list):
            if not isinstance(v, list): err.append(f'{where}: "{k}" must be a list')
            else: [check(x, ty[0], f'{where} {k}[{i}]', err) for i, x in enumerate(v)]
        elif not SPEC[ty.rstrip('!')](v): err.append(f'{where}: "{k}" has the wrong type')

def steps(lst, actions, common, where, err):
    if not isinstance(lst, list): err.append(f'{where} must be a list of steps'); return
    for i, s in enumerate(lst):
        d = s.get('do') if isinstance(s, dict) else None
        if d not in actions: err.append(f'{where} {i}: unknown action {json.dumps(d)} (allowed: {", ".join(actions)})')
        else: check(s, {'do': 'str!', **common, **actions[d]}, f'{where} {i} ({d})', err)
