#!/usr/bin/env python3
"""Story contract lint for beats.json (adopted from the build-product-demo registry skill). usage: check_story.py <videoDir> [--strict]

Every beat answers one viewer question, says why the answer matters to *this* viewer, and gives the reason the next beat
follows. Write them before the script; a beat that can't fill all three has no job and should go. Fields per beat:
  "q":     the one question this beat answers for the viewer          ("What do I need before I start?")
  "value": why the answer matters to them, in their words             ("Only query history access is required")
  "next":  why the next beat follows (the last beat: why it ends here)
  "plain": {"M C P": "a connection to your warehouse"}   optional: how each technical term is translated for the viewer
Technical terms spoken without a "plain" entry are flagged: say the user's action and outcome first, the mechanism only if
it helps. Warnings by default; --strict exits 1 so a build can refuse.

More checks:
  SAY       (hard, voice.py refuses to voice) a spoken line holds a raw id, a file name, snake_case, a path, a version string or
            an all-caps acronym that the pronunciation dictionaries (assets/pronunciations.json, $KOKORO_DIR's, the project's)
            don't know: Kokoro reads those letter by letter or wrongly. Say what it is ("the CSAT metric", "the skill file").
  PLUMBING  (warning; critic Story caps at 3) a beat or spotlight spends its time on tooling mechanics (permissions, prompts,
            allowlists, modes, flags, config, install, setup) when the brief is not about them (reviewers found
            plumbing crowds out the point). Narration stays on the viewer's question, the choice, the definition and why it matters.
            brief.json "plumbing_ok": true, or a beat's "plumbing_ok": true, accepts.
  THREAD    (hard: build_video.sh refuses a video render) the video follows ONE concrete example, brief.json "subject" (the
            metric, table, skill or question the product scenes show; "CSAT|CSAT Responses" lists aliases). It must be named
            in the hook (the title, the first beat's lines or the first scene's text) AND in a later beat or scene (or the
            demo's live*.json). A reviewed video's hook said "revenue" and its demo showed CSAT: the thread broke. No subject on a type
            that shows the product is a warning. brief.json "thread_ok": true accepts (say why in "_note").
  DLOOK     (warning) on the diagram look, every diagram beat (all but the first and last, the intro and outro cards;
            "card": true marks another card beat) records its diagram look and why, written with the beats, before the
            stage: "dlook": "annotated" | "product" | "shapes" | "boxes" (or "shapes+product", the payoff switch) and
            "dlook_why": the scenario that picks it (references/engine.md "Choosing a diagram look"). A stage scene whose
            data-dlook differs from its beat's dlook is flagged too: the scenario picks the look, never habit.
"""
import json, os, re, sys

JARGON = [r'\bM C P\b', r'\bMCP\b', r'\bA P I\b', r'\bAPI\b', r'\bS D K\b', r'\bC L I\b', r'\bI D\b', r'\bJSON\b', r'\bjason\b',
          r'\byammel\b', r'\bYAML\b', r'\bR2RML\b', r'\bSPARQL\b', r'\bsparkle\b', r'\bendpoint', r'\bschema\b', r'\bruntime\b',
          r'\bpayload', r'\bwebhook', r'\bOAuth\b', r'\btoken\b', r'\bJDBC\b', r'\bD D L\b', r'\buvx\b', r'\benv(ironment)? variables?\b']

HERE = os.path.dirname(os.path.abspath(__file__))
def known_words(d):
    """every whole word the pronunciation dictionaries respell (skill, $KOKORO_DIR, project)"""
    out = set()
    for p in [os.path.join(HERE, '..', 'assets', 'pronunciations.json'), os.path.join(os.environ.get('KOKORO_DIR', ''), 'pronunciations.json'),
              os.path.join(d, 'pronunciations.json')]:
        try: out |= {k for k in json.load(open(p)) if not k.startswith('_')}
        except Exception: pass
    return out

SAYBAD = [(r'\b\w+_\w+\b', 'snake_case or an id (say what it is)'), (r'\b[\w-]+\.(md|json|py|sql|yaml|yml|csv|html|js|ts|txt|png|mp4)\b', 'a file name'),
          (r'(?<!\w)[/~][\w./-]+', 'a path'), (r'\bv?\d+\.\d+\.\d+\b', 'a version string'), (r'\b(?=\w*\d)(?=\w*[a-z])[a-z0-9]{8,}\b', 'an id'),
          (r'--\w+', 'a CLI flag')]
def say_problems(b, known):
    out = []
    for x in b.get('beats', []):
        for i, l in enumerate(x.get('lines', [])):
            say = l.get('say', ''); lid = f"{x['id']}_{i}"
            if l.get('say_ok'): continue
            for pat, what in SAYBAD:
                for m in re.finditer(pat, say, re.I if 'a-z' not in pat else 0):
                    out.append(f'{lid}: "{m.group(0)}" is {what}: Kokoro reads it literally')
            for m in re.finditer(r"\b[A-Z][A-Z0-9]{1,}s?\b", say):
                w = m.group(0)
                if w in known or w.rstrip('s') in known or w in ('I', 'A', 'OK'): continue
                out.append(f'{lid}: acronym "{w}" is not in the pronunciation dictionary: spell it ("A R R"), say the words, or add it to assets/pronunciations.json')
    return list(dict.fromkeys(out))

PLUMB = r'\b(permission|permissions|prompts? for|approval prompts?|allow ?list|allowlist|bypass|read-only tools|auto mode|plan mode|flags?|config(uration)?|install(ed|ing)?|set ?up|settings|policy file|mcp server|api key|login|log in)\b'
def plumbing(b, brief, spots=()):
    if brief.get('plumbing_ok'): return []
    out = []
    for x in b.get('beats', []):
        if x.get('plumbing_ok'): continue
        say = ' '.join(l.get('say', '') for l in x.get('lines', []))
        hits = sorted({m.group(0).lower() for m in re.finditer(PLUMB, say, re.I)})
        if hits: out.append(f"{x['id']}: talks tooling mechanics ({', '.join(hits)}): keep the beat on the viewer's question, the choice and why it matters (or brief \"plumbing_ok\": true)")
    for sp in spots:
        lab = sp.get('label') or sp.get('text') or ''
        if re.search(PLUMB + r'|\bno prompts?\b', lab, re.I): out.append(f'spotlight "{lab}": calls out tooling mechanics; spotlight what the viewer came for')
    return out

PRODUCTLESS = {'concept-explainer', 'humorous-explainer'}
def _text(h):
    h = re.sub(r'<!--.*?-->|<style.*?</style>|<script.*?</script>', ' ', h, flags=re.S)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', h))
def thread(d, b, brief):
    """the hook and the product scenes name the same example (brief "subject"); returns (hard, warn)"""
    if brief.get('thread_ok'): return [], []
    subj = [x.strip() for x in str(brief.get('subject') or '').split('|') if x.strip()]
    if not subj:
        return [], ([] if brief.get('type') in PRODUCTLESS or brief.get('look') == 'diagram' or not brief else
                    ['THREAD brief has no "subject": name the one example the product scenes show (a metric, table, skill), and use it in the hook'])
    beats = b.get('beats', []); first = beats[0]['id'] if beats else ''
    say = lambda x: ' '.join(f"{l.get('say', '')} {l.get('cap', '')}" for l in x.get('lines', []))
    hook, rest = [brief.get('title', ''), brief.get('kicker', ''), brief.get('hook_stake', '')], []
    for x in beats: (hook if x['id'] == first else rest).append(say(x))
    sp = os.path.join(d, 'stage.html')
    if os.path.exists(sp):
        for ids, body in re.findall(r'<section[^>]*?data-beats="([^"]*)"[^>]*>(.*?)</section>', open(sp).read(), re.S):
            (hook if first in re.split(r'[\s,]+', ids) else rest).append(_text(body))
    for dd in (d, os.path.join(d, '..', 'demo'), os.path.join(d, 'demo')):
        if os.path.isdir(dd):
            for f in os.listdir(dd):
                if f.startswith('live') and f.endswith('.json'): rest.append(open(os.path.join(dd, f)).read())
    has = lambda txt: any(re.search(r'(?<!\w)' + re.escape(w) + r'(?!\w)', ' '.join(txt), re.I) for w in subj)
    s_ = '|'.join(subj); hard = []
    if not has(hook): hard.append(f'THREAD the hook (title "{brief.get("title", "")}", first beat, first scene) never names the subject "{s_}": '
                                  'open on the example the product scenes show, not a different one (a revenue hook over a CSAT demo)')
    if not has(rest): hard.append(f'THREAD no beat or scene after the hook names the subject "{s_}": the product and proof must show that same example')
    # a music-only reel opens on the claim, not the example (its hook is type, not a spoken problem): THREAD warns there
    if brief.get('type') == 'reel' or brief.get('voice') is False:
        return [], [h.replace('THREAD', 'THREAD (reel, warning)', 1) for h in hard]
    return hard, []

DLOOKS = ('annotated', 'product', 'shapes', 'boxes')
def dlook(d, b, brief):
    """every diagram beat names its look and why; the stage's data-dlook agrees (engine.md "Choosing a diagram look")"""
    beats = b.get('beats', [])
    on = brief.get('look') == 'diagram' or any('dlook' in x for x in beats)
    if not on or len(beats) < 3: return []
    out, want = [], {}
    for x in beats[1:-1]:
        if x.get('card') or x.get('dlook') == 'none': continue
        lk = str(x.get('dlook') or '').strip()
        if not lk:
            out.append(f"DLOOK {x['id']}: no \"dlook\" + \"dlook_why\": pick annotated | product | shapes | boxes by the scenario (engine.md \"Choosing a diagram look\")")
            continue
        parts = lk.split('+')
        if any(p not in DLOOKS for p in parts) or len(parts) > 2 or (len(parts) == 2 and parts[1] != 'product'):
            out.append(f'DLOOK {x["id"]}: "{lk}" is not a look (annotated | product | shapes | boxes; the one hybrid is "<look>+product", the payoff switch)')
        if not str(x.get('dlook_why') or '').strip():
            out.append(f'DLOOK {x["id"]}: dlook "{lk}" has no "dlook_why": say which scenario picks it')
        want[x['id']] = lk
    sp = os.path.join(d, 'stage.html')
    if os.path.exists(sp) and want:
        for ids, attrs in re.findall(r'<section[^>]*?data-beats="([^"]*)"([^>]*)>', open(sp).read()):
            m = re.search(r'data-dlook="([^"]*)"', attrs); got = m.group(1) if m else None
            for i in re.split(r'[\s,]+', ids):
                if i in want and got and got != want[i]:
                    out.append(f'DLOOK {i}: beats.json says "{want[i]}" but the stage scene is data-dlook="{got}": rebuild the scene in the chosen look, or update dlook / dlook_why')
    return out

def main():
    d = sys.argv[1]; strict = '--strict' in sys.argv
    b = json.load(open(os.path.join(d, 'beats.json'))); warn = []
    for x in b['beats']:
        miss = [f for f in ('q', 'value', 'next') if not str(x.get(f, '')).strip()]
        if miss: warn.append(f"{x['id']}: missing {', '.join(miss)}")
        say = ' '.join(l['say'] for l in x.get('lines', [])); plain = x.get('plain', {})
        for pat in JARGON:
            for m in re.finditer(pat, say, re.I):
                term = m.group(0)
                if not any(term.lower() in k.lower() or k.lower() in term.lower() for k in plain):
                    warn.append(f"{x['id']}: technical term '{term}' has no plain translation (add \"plain\" or rephrase)")
    brief = {}
    for bp in (os.path.join(d, 'brief.json'), os.path.join(d, '..', 'brief.json')):
        if os.path.exists(bp): brief = json.load(open(bp)); break
    spots = []
    for lp in [os.path.join(d, f) for f in os.listdir(d) if f.startswith('live') and f.endswith('.json')]:
        try: spots += json.load(open(lp)).get('spotlights', []) or []
        except Exception: pass
    warn += [f'PLUMBING {w}' for w in plumbing(b, brief, spots)]
    th, tw = thread(d, b, brief); warn += tw
    warn += dlook(d, b, brief)
    hard = [f'SAY {w}' for w in say_problems(b, known_words(d))] + th
    # the same finding on several beats prints once with every beat id ("DLOOK b2 b3 b4: no ..."): same findings, fewer lines
    grp = {}
    for w in dict.fromkeys(hard + warn):
        m = re.match(r'([A-Z][A-Z0-9-]*) ([^\s:]+): (.*)$', w, re.S)
        k = (m.group(1), m.group(3)) if m else (w, None)
        grp.setdefault(k, []).append(m.group(2) if m else None)
    for (c, msg), ids in grp.items(): print('story:', f"{c} {' '.join(ids)}: {msg}" if msg is not None else c)
    print(f"story: {len(b['beats'])} beats, {len(set(warn))} warning(s), {len(hard)} spoken-line problem(s)")
    return 1 if hard or (strict and warn) else 0

if __name__ == '__main__':
    sys.exit(main())
