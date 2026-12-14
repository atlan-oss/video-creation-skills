#!/usr/bin/env python3
"""Feedback ledger: one row per user note, kept in <videoDir>/feedback.json, so a fixed issue can't quietly come back and
every version says what changed.

usage: ledger.py <videoDir>                       list the items and flag any not verified
       ledger.py <videoDir> add "<user's words>" [--units t3,stage.html] [--kind local|structural]
       ledger.py <videoDir> set <id> fixed|verified|no_change [--fix "..."] [--render out/x.mp4 --at 41.2,88] [--reason "..."]
       ledger.py <videoDir> promote                 verified notes not yet promoted, each with a suggested rule and file
       ledger.py <videoDir> promote <id> --rule "..." [--where house-rules|tone] [--kit <kitDir>]
                                                    write the rule (with the reviewer's words and the date) into the
                                                    brand kit's house-rules.md (default) or tone.md, log it in the kit's
                                                    CHANGELOG.md, mark the note promoted
       ledger.py <videoDir> promote <id> --no       the note stays local to this video (marked, never asked again)

Promote: after every review round, show the user the promote list as ONE question ("make these permanent?"), each note in
the reviewer's own words with the suggested rule and a default; promote only what they say yes to. Rules land in the ACTIVE
BRAND KIT, never in the plugin (its folder is read-only once installed): the kit is --kit, else the folder named by
<videoDir>/engine/brand.json "kit", else brand.py resolve. house-rules.md gets the rule above its marker line; tone.md
(how the brand sounds: wording, voice, pronunciation) gets it under "## Promoted rules". The plugin reads both before every
script and review, so a promoted rule applies to every later video made with that kit.

Item: {id, version, note (the user's own words), kind, units (beats/files/clips touched), fix (smallest unit changed),
       status: open | fixed | verified | no_change, verified: {render, at: [seconds], evidence}, reason (for no_change)}
"fixed" is not done: an item is done when the change was checked in the rendered video (frames at the given times) or
closed with a reason. Two "structural" notes (wrong order, unclear value, repeated proof, padded runtime) mean: stop
patching and re-plan the beats (q / value / next) before more edits or paid voice.
"""
import argparse, datetime, hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brand

MARK = '<!-- promoted rules land above this line (ledger.py promote) -->'
FILES = {'house-rules': 'house-rules.md', 'tone': 'tone.md'}
TONE_HINT = r'pronounc|accent|wording|word choice|\btone\b|sounds? (like|too)|jargon|phrase|say it|banned|voice (sounds|reads)'


def kit_root(a, d):
    k = os.path.expanduser(a.kit) if a.kit else brand.active_kit(d)
    if not k or not os.path.isfile(os.path.join(k, 'brand.json')):
        sys.exit('promote: no brand kit (checked --kit, engine/brand.json "kit", brand.py resolve). Run the brand-kit skill '
                 'first, or pass --kit <kitDir>: promoted rules live in the kit, never in the plugin.')
    return os.path.abspath(k)


def suggest(x):
    text = f"{x['note']} {x.get('fix', '')}"
    where = 'tone' if re.search(TONE_HINT, text, re.I) else 'house-rules'
    if x.get('fix'):
        rule = x['fix'].strip().rstrip('.'); rule = rule[0].upper() + rule[1:] + '.'
    else:   # no fix recorded: a draft for the agent to rewrite as an instruction before asking
        rule = f"Avoid: {x['note'].strip().rstrip('.')}."
    return rule, where


def append_rule(root, where, line):
    p = os.path.join(root, FILES[where])
    s = open(p).read() if os.path.exists(p) else f'# {FILES[where][:-3]}\n'
    if where == 'house-rules':
        if MARK not in s: s = s.rstrip('\n') + '\n\n' + MARK + '\n'      # a hand-edited kit lost its marker: restore it
        s = s.replace(MARK, line + '\n' + MARK)
    else:
        if '\n## Promoted rules' not in s: s = s.rstrip('\n') + '\n\n## Promoted rules\nAdded by `ledger.py promote` after a review round; newest last.\n'
        s = s.rstrip('\n') + '\n' + line + '\n'
    open(p, 'w').write(s)
    return p


def promote(a, d, items):
    cand = [x for x in items if x['status'] == 'verified' and not x.get('promoted')]
    if not a.args:
        if not cand: print('promote: nothing to ask (no verified note without a decision)'); return
        print('Ask the user ONCE: "make these permanent?" Show each note in their words, the rule (rewrite drafts as an instruction) and the default; never promote without their yes.')
        for x in cand:
            r, w = suggest(x)
            print(f'\n{x["id"]}  they said: "{x["note"]}"\n  suggested rule: {r}\n  goes in: the brand kit\'s {FILES[w]}   default: {"yes" if x.get("fix") else "no (local to this video)"}'
                  f'\n  yes: ledger.py {a.dir} promote {x["id"]} --rule "{r}" --where {w}\n  no:  ledger.py {a.dir} promote {x["id"]} --no')
        return
    x = next((i for i in items if i['id'] == a.args[0]), None)
    if not x: sys.exit(f'{a.args[0]}: no such note')
    if x.get('promoted'): sys.exit(f'{x["id"]}: already decided ({x["promoted"]["status"]})')
    today = datetime.date.today().isoformat()
    if a.no:
        x['promoted'] = {'status': 'local', 'date': today}; print(f'{x["id"]}: local to this video'); return
    if x['status'] != 'verified': sys.exit(f'{x["id"]} is {x["status"]}: verify the fix in a render before promoting it')
    if not a.rule: sys.exit('promote needs --rule "<the rule sentence>" (or --no)')
    where = a.where or suggest(x)[1]
    if where not in FILES: sys.exit(f'--where {where}: use house-rules (default) or tone')
    root = kit_root(a, d); video = os.path.basename(os.path.abspath(d))
    quote = x['note'].replace('"', "'"); said = x.get('date') or today
    p = append_rule(root, where, f'- {a.rule} ({said}, the reviewer: "{quote}"; {video} {x["id"]})' + (f' Fix that proved it: {x["fix"]}.' if x.get('fix') else ''))
    cl = os.path.join(root, 'CHANGELOG.md')
    if not os.path.exists(cl):
        open(cl, 'w').write('# Changelog\n\nBrand kit changes, oldest first. `ledger.py <video> promote` appends the rules it promotes.\n')
    with open(cl, 'a') as f:
        f.write(f'\n- **{today}** promoted to {FILES[where]}: {a.rule} The reviewer: "{quote}" (source: {video} {x["id"]}).\n')
    x['promoted'] = {'status': 'rule', 'rule': a.rule, 'where': where, 'kit': root, 'date': today}
    print(f'{x["id"]}: promoted to {p} and logged in {cl}')

def load(d):
    p = os.path.join(d, 'feedback.json')
    return p, (json.load(open(p)) if os.path.exists(p) else {'schema_version': 1, 'items': []})

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('dir'); ap.add_argument('cmd', nargs='?', default='list'); ap.add_argument('args', nargs='*')
    ap.add_argument('--units', default=''); ap.add_argument('--kind', default='local'); ap.add_argument('--fix', default='')
    ap.add_argument('--render', default=''); ap.add_argument('--at', default=''); ap.add_argument('--reason', default=''); ap.add_argument('--version', default='')
    ap.add_argument('--rule', default=''); ap.add_argument('--where', default=''); ap.add_argument('--no', action='store_true'); ap.add_argument('--kit', default='')
    a = ap.parse_args(); p, L = load(a.dir); items = L['items']
    if a.cmd == 'add':
        i = {'id': f"fb-{len(items) + 1:03d}", 'version': a.version, 'date': datetime.date.today().isoformat(), 'note': a.args[0],
             'kind': a.kind, 'units': [u for u in a.units.split(',') if u], 'fix': '', 'status': 'open'}
        items.append(i); print('added', i['id'])
    elif a.cmd == 'set':
        i = next(x for x in items if x['id'] == a.args[0]); i['status'] = a.args[1]
        if a.fix: i['fix'] = a.fix
        if a.args[1] == 'verified':
            if not (a.render and a.at): sys.exit('verified needs --render and --at (the frames you checked)')
            r = os.path.join(a.dir, a.render)
            i['verified'] = {'render': a.render, 'render_sha256_12': hashlib.sha256(open(r, 'rb').read()).hexdigest()[:12] if os.path.exists(r) else '',
                             'at': [float(t) for t in a.at.split(',')], 'date': datetime.date.today().isoformat()}
        if a.args[1] == 'no_change':
            if not a.reason: sys.exit('no_change needs --reason');
            i['reason'] = a.reason
    elif a.cmd == 'promote':
        promote(a, a.dir, items)
        if a.args: json.dump(L, open(p, 'w'), indent=1)
        return 0
    if a.cmd in ('add', 'set'): json.dump(L, open(p, 'w'), indent=1)
    openi = [x for x in items if x['status'] not in ('verified', 'no_change')]
    for x in items: print(f"{x['id']} [{x['status']:9}] {x.get('kind', 'local'):10} {x['note'][:90]}" + (f"  (promoted: {x['promoted']['status']})" if x.get('promoted') else ''))
    structural = [x for x in items if x.get('kind') == 'structural' and x['status'] == 'open']
    if len(structural) >= 2: print('ledger: 2+ open structural notes: re-plan the beats (q / value / next) before patching')
    print(f"ledger: {len(items)} item(s), {len(openi)} not verified")
    undecided = [x for x in items if x['status'] == 'verified' and not x.get('promoted')]
    if undecided: print(f"ledger: {len(undecided)} verified note(s) not yet offered as rules: ledger.py {a.dir} promote")
    return 1 if openi else 0

if __name__ == '__main__':
    sys.exit(main())
