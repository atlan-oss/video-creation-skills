#!/usr/bin/env python3
"""Where is this video, and what comes next? Read-only. usage: where.py <dir>

Prints the seven workflow steps (SKILL.md "Workflow"; detail in references/workflow.md) as done / stale / todo from the files in <dir>, then YOU ARE AT,
DO NEXT (the exact command) and HUMAN CHECK (what a person must look at before moving on). Open a reply about an
unfinished video with its YOU ARE AT line.

A step is stale when a file it was built from changed after it: beats.json newer than the voice, the stage newer than the
render, the render newer than its review. Fix the step that owns the problem, then everything after it re-runs. The
files' own times decide and the human checks stay conversational (the story review, the voice pick, the critic).
"""
import glob, json, os, sys

if len(sys.argv) != 2 or sys.argv[1].startswith('-'):
    sys.exit(__doc__)
D = os.path.abspath(sys.argv[1]); SK = '$SK'
if not os.path.isdir(D):
    sys.exit(f'{D}: no such folder (step 1: brief.py infer, then step 2 scaffolds it)')
P = lambda *a: os.path.join(D, *a)
mt = lambda p: os.path.getmtime(p) if os.path.exists(p) else 0
newest = lambda pats: max([mt(f) for p in pats for f in glob.glob(P(p))] or [0])
jl = lambda p: json.load(open(p)) if os.path.exists(p) else {}

brief = jl(P('brief.json')) or jl(os.path.join(os.path.dirname(D), 'brief.json'))
stage = os.path.exists(P('stage.html')) or os.path.exists(P('gen_stage.py')) or os.path.exists(P('launch.json'))
live = os.path.exists(P('live.json')) or os.path.exists(P('scenario.json')) or os.path.exists(P('steps.json'))
beats = jl(P('beats.json')).get('beats', [])
mp4s = [f for f in glob.glob(P('out', '*.mp4')) if not f.endswith('.music.mp4')]
video = max(mp4s, key=mt) if mp4s else ''
review = jl(P('review.json'))
fb = jl(P('feedback.json')); notes = fb.get('items', fb) if isinstance(fb, dict) else fb
undecided = [n for n in (notes if isinstance(notes, list) else []) if isinstance(n, dict) and n.get('status') == 'verified' and not n.get('promoted')]
open_notes = [n for n in (notes if isinstance(notes, list) else []) if isinstance(n, dict) and n.get('status') not in ('verified', 'closed')]

rows = []   # (step, title, state, do_next, human_check)
def row(n, title, done, stale, nxt, check):
    rows.append((n, title, 'stale' if done and stale else 'done' if done else 'todo', nxt, check))

row(1, 'Intake', bool(brief) or stage or live, False,   # an older project without brief.json counts once it is scaffolded
   
    f'python3 {SK}/brief.py infer "<request>" --out <parent>/draft.json (a type the user names wins; else brief.py route <draft> --source <file> picks it from the content); ask at most 3 questions',
    'audience, platform and source are right (the user accepted the guesses or answered)')
row(2, 'Scaffold', stage or live, False,
    f'{SK}/new_video.sh {D} --from draft.json ...  or  {SK}/new_demo.sh {D} --surface web|desktop|cli|story',
    'the type and look fit the request (concept explainers: the diagram look)')
story_ok = bool(beats) and all(b.get('q') and b.get('value') and b.get('next') for b in beats)
row(3, 'Script', story_ok, False,
    f'fill q / value / next per beat, then python3 {SK}/check_story.py {D}; story review by a fresh subagent',
    'the user has read the say lines (no voice before that); a fresh reader learned what each beat promises')
novoice = jl(P('beats.json')).get('voice') is False   # a reel: music only, beats timed by music.json
voiced = os.path.exists(P('timeline.json')) and (novoice or glob.glob(P('clips_kokoro', '*.wav')) or glob.glob(P('clips', '*.mp3')))
row(4, 'Music' if novoice else 'Voice', bool(voiced), mt(P('beats.json')) > mt(P('timeline.json')) + 1 or (novoice and mt(P('music.json')) > mt(P('timeline.json')) + 1),
    f'python3 {SK}/timeline.py {D}  (voice-free: beats from music.json bars; python3 {SK}/beatmap.py show {D})' if novoice else
    f'{SK}/voice.py {D}   (ElevenLabs: --engine eleven --voice <id>, then --approve <hash> after the user agrees to the cost)',
    'the sections land where the picture changes (beatmap.py show); the user heard the arranged bed' if novoice else
    'the user picked the voice by ear; any spend was approved; names and numbers sound right')
if stage:
    built = bool(video); src = max(mt(P('stage.html')), mt(P('timeline.json')), newest(['engine/*.js', 'engine/*.css']))
    stills = mt(P('out', 'sheet.png'))
    nxt = (f'{SK}/build_video.sh {D} stills  (look at out/sheet.png), then {SK}/build_video.sh {D} video in the background'
           if stills < src else f'{SK}/build_video.sh {D} video   (run_in_background)')
    row(5, 'Build', built, built and src > mt(video) + 1, nxt,
        'out/sheet.png and final_sheet.sh read cleanly: nothing cut, nothing overlapping, lint clean')
else:
    takes = glob.glob(P('raw', '*.mp4')) or glob.glob(P('*.cast'))
    row(5, 'Record', bool(video), bool(video) and newest(['raw/*.mp4', 'live.json', 'edl.json']) > mt(video) + 1,
        f'rehearse until no MISSING / OFFSCREEN / LATE, take, then python3 {SK}/assemble_live.py {D}' if takes or live else
        'explore, write steps.json (a fixed list of actions, no script) keyed to the spoken words (references/live-demo.md)',
        'the take logs show 0 MISSING / OFFSCREEN / LATE; the screen is there before each line')
rv = review.get('video') or ''
gates = review.get('gates', {})
fails = [g for g, v in gates.items() if isinstance(v, dict) and v.get('status') == 'fail']
reviewed = bool(review) and video and os.path.basename(rv) == os.path.basename(video)
row(6, 'Review', bool(reviewed) and not fails and not open_notes, bool(review) and mt(P('review.json')) < mt(video),
    (f'fix {", ".join(fails)} (references/fixing.md), re-render, ' if fails else '') +
    (f'close {len(open_notes)} open note(s) in feedback.json, ' if open_notes else '') +
    f'python3 {SK}/review.py {D}, then a NEW critic (references/critic.md) and compare.py pair' +
    (f'; endings sheet: python3 {SK}/endings.py {D} --sheet' if brief.get('type') in ('launch', 'reel') else '') +
    (f'; ask about {len(undecided)} note(s): python3 {SK}/ledger.py {D} promote' if undecided else ''),
    'every gate passes, every critic row >= 4, at least as good as the nearest baseline side by side' +
    ('; the user picked an ending from out/endings_sheet.png' if brief.get('type') in ('launch', 'reel') else '') +
    ('; the user answered "make these permanent?" for the verified notes' if undecided else ''))
exported = brief.get('exported') or glob.glob(P('export', '*.mp4'))
row(7, 'Export', bool(exported), bool(exported) and video and mt(video) > newest(['export/*.mp4']) + 1,
    f'{SK}/export.sh {D} <out-folder>', 'the user watched the exported MP4 itself, not a preview')

print(f'{os.path.basename(D)}  ({brief.get("type", "?")}, {"stage" if stage else "recording" if live else "not scaffolded"})')
for n, t, st, _, _ in rows:
    print(f'  {"[x]" if st == "done" else "[!]" if st == "stale" else "[ ]"} {n} {t:9s} {st}')
cur = next((r for r in rows if r[2] != 'done'), None)
if not cur:
    print('\nAll steps done. A new video gets its own folder.'); sys.exit(0)
n, t, st, nxt, check = cur
print(f'\nYOU ARE AT: step {n} {t}' + (' (stale: a file it was built from changed after it)' if st == 'stale' else ''))
print(f'  DO NEXT: {nxt}')
print(f'  HUMAN CHECK: {check}')
