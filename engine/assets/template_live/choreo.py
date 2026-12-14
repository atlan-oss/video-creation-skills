#!/usr/bin/env python3
"""EXAMPLE (a budgeting web app's help page: accordions, a tab, an export menu): replace S with your own steps. Generic
finders (acc, tab, btn, roleTab, leaf, row, node, jsonKey, fileRow, menuItem, moveRow) are in choreo_lib.js. Rehearse
with scripts/rehearse.mjs before any take.
timeline.json -> choreo.js: one in-page script that drives the live page on the narration's clock.
Actions are keyed to spoken words, like the explainer engine's data-at refs. Run: python3 choreo.py > choreo.js
choreo_lib.js is found through $VIDEO_CREATION_SKILLS_SCRIPTS (or $SK), else engine/choreo_lib.js in the video folder, else the plugin's
engine/scripts/ relative to this file."""
import json, os, re

def find_lib():
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.environ.get('VIDEO_CREATION_SKILLS_SCRIPTS'), os.environ.get('SK'), os.path.join(here, 'engine'),
              os.path.join(here, '..', '..', 'scripts')):
        if d and os.path.isfile(os.path.join(d, 'choreo_lib.js')): return os.path.join(d, 'choreo_lib.js')
    raise SystemExit('choreo.py: choreo_lib.js not found; set VIDEO_CREATION_SKILLS_SCRIPTS to the plugin\'s engine/scripts folder')

t = json.load(open('timeline.json')); L = {l['id']: l for l in t['lines']}
norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
def at(ref, d=0.0):
    i, _, w = ref.partition('@'); l = L[i]
    if not w: return l['start'] + d
    hits = [x for x in l['words'] if norm(x['w']).startswith(norm(w))]
    assert hits, f'no word {ref}'
    return hits[0]['s'] + d
# (time, js statement)
S = [
 (0.0,  "show()"),
 (at('t1_1@budget'), "move(acc('How it works'), 0.25, 0.5)"),
 (at('t1_2@sorts'), "move(acc('How it works'), 0.2, 1.4)"),
 (at('t1_2@flags'), "move(acc('How it works'), 0.55, 1.6)"),
 (at('t2_0', -0.6), "click(acc('Categories'))"),
 (at('t2_1@groceries'), "moveRow('Categories', 3)"),
 (at('t3_0', -0.6), "click(acc('Rules'))"),
 (at('t3_1@rent'), "moveRow('Rules', 1)"),
 (at('t3_1@savings'), "moveRow('Rules', 2)"),
 (at('t3_2@alert'), "moveRow('Rules', 4)"),
 (at('t4_0', -0.6), "click(acc('Before you start'))"),
 (at('t4_0@bank'), "moveRow('Before you start', 1)"),
 (at('t4_0@currency'), "moveRow('Before you start', 2)"),
 (at('t5_0', -0.5), "click(tab('History'))"),
 (at('t5_1@month'), "move(fileRow('March'), 0.3, 0.5)"),
 (at('t6_0', -0.5), "click(document.querySelector('header button.bg-primary, button.bg-primary'))"),
 (at('t6_0@csv', 0.1), "move(menuItem('Export CSV'), 0.4, 0.5)"),
 (at('t6_0@pdf'), "move(menuItem('Export PDF'), 0.4, 0.5)"),
 (at('t6_0@share'), "move(menuItem('Share link'), 0.4, 0.5)"),
]
# Per page. hideText / hideAfterHeading only take effect when the user asked for redaction (choreo_lib.js); otherwise choose
# what to visit instead.
DEMO_CFG = {'mainSelector': 'main'}
lib = 'window.__demoCfg = ' + json.dumps(DEMO_CFG) + ';\n' + open(find_lib()).read()
steps = ',\n'.join(f'  [{int(round(s*1000))}, () => {{ {js}; }}]' for s, js in sorted(S))
print(lib + f"\nwindow.__choreo = [\n{steps}\n];\nwindow.__go();")
